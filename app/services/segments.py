"""Local energy-based reference candidates, not speaker or speech identification."""
from array import array
import io
import math
import sys
import uuid
import wave
import logging

log = logging.getLogger(__name__)
RATE = 24000
FRAME = RATE // 10
MAX_CLIPS = 40


def initialize(conn):
    conn.execute("""CREATE TABLE IF NOT EXISTS voice_analysis (
        import_id TEXT PRIMARY KEY, status TEXT NOT NULL, error TEXT)""")
    conn.execute("""CREATE TABLE IF NOT EXISTS voice_segments (
        id TEXT PRIMARY KEY, import_id TEXT NOT NULL, start_frame INTEGER NOT NULL,
        end_frame INTEGER NOT NULL, active_ratio REAL NOT NULL, rms_db REAL NOT NULL,
        clipped_ratio REAL NOT NULL, peak INTEGER NOT NULL,
        review TEXT NOT NULL DEFAULT 'pending')""")
    conn.execute("CREATE INDEX IF NOT EXISTS segment_import_idx ON voice_segments(import_id)")


def pcm(data):
    samples = array("h")
    samples.frombytes(data)
    if sys.byteorder != "little":
        samples.byteswap()
    return samples


def dbfs(mean_square):
    return 10 * math.log10(max(mean_square, 1) / (32768 ** 2))


def scan(path):
    """Read 100 ms windows; trim long silent gaps; propose 3–12 second candidates."""
    frames = []
    with wave.open(str(path), "rb") as wav:
        if (wav.getnchannels(), wav.getsampwidth(), wav.getframerate()) != (1, 2, RATE):
            raise ValueError("WAV incompatible.")
        if wav.getnframes() > RATE * 7200:
            raise ValueError("Grabación demasiado larga.")
        while data := wav.readframes(FRAME):
            samples = pcm(data)
            n = len(samples)
            squares = sum(s*s for s in samples)
            frames.append((n, squares, sum(abs(s) >= 32760 for s in samples), max(map(abs, samples))))
    if not frames:
        return []
    levels = [dbfs(sq/n) for n,sq,_,_ in frames]
    noise = sorted(levels)[len(levels)//5]
    threshold = max(-48, min(-30, noise + 9))
    active = [level >= threshold for level in levels]
    # Join activity across gaps up to 600 ms; end on quiet windows when possible.
    spans = []
    start = last = None
    for i, flag in enumerate(active):
        if not flag:
            continue
        if start is None:
            start = i
        elif i-last > 7:
            spans.append((start,last+1))
            start = i
        last = i
    if start is not None:
        spans.append((start,last+1))
    # Merge nearby short spans without exceeding 12 seconds.
    merged = []
    for a,b in spans:
        if merged and a-merged[-1][1] <= 15 and b-merged[-1][0] <= 120:
            merged[-1] = (merged[-1][0],b)
        else:
            merged.append((a,b))
    candidates = []
    for a,b in merged:
        while a < b:
            end = min(b,a+120)
            if end < b:
                quiet = [i for i in range(a+70,end) if not active[i]]
                if quiet:
                    end = quiet[-1]+1
            part = frames[a:end]
            n = sum(f[0] for f in part)
            ratio = sum(active[a:end]) / len(part)
            rms = dbfs(sum(f[1] for f in part)/n)
            clipped = sum(f[2] for f in part)/n
            peak = max(f[3] for f in part)
            if n >= RATE*3 and ratio >= .55 and rms >= -45 and clipped <= .01:
                candidates.append(dict(start_frame=a*FRAME,end_frame=a*FRAME+n,
                    active_ratio=ratio,rms_db=round(rms,1),clipped_ratio=clipped,peak=peak))
            a = end
    ranked = sorted(candidates,key=lambda c:(c["active_ratio"]-c["clipped_ratio"]*10,
                    -abs(c["rms_db"]+20)),reverse=True)[:MAX_CLIPS]
    return sorted(ranked,key=lambda c:c["start_frame"])


def enqueue(store, item_id):
    with store.database.connect() as conn:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute("SELECT status FROM voice_imports WHERE id=?", (item_id,)).fetchone()
        if not row or row[0] != "completed" or not store.path(item_id).is_file():
            raise ValueError("La pista extraída no está disponible.")
        old = conn.execute("SELECT status FROM voice_analysis WHERE import_id=?", (item_id,)).fetchone()
        if old and old[0] in ("queued","running","completed"):
            raise ValueError("La grabación ya está en análisis o tiene candidatos.")
        conn.execute("INSERT INTO voice_analysis(import_id,status,error) VALUES(?,'queued',NULL) "
                     "ON CONFLICT(import_id) DO UPDATE SET status='queued',error=NULL",(item_id,))


def recover(store):
    with store.database.connect() as conn:
        conn.execute("UPDATE voice_analysis SET status='failed',error='Análisis interrumpido; vuelve a analizar.' WHERE status='running'")


def process_analysis(store):
    with store.database.connect() as conn:
        conn.execute("BEGIN IMMEDIATE")
        row=conn.execute("SELECT import_id FROM voice_analysis WHERE status='queued' ORDER BY rowid LIMIT 1").fetchone()
        if not row:
            return False
        item_id=row[0]
        conn.execute("UPDATE voice_analysis SET status='running' WHERE import_id=?",(item_id,))
    try:
        clips=scan(store.path(item_id))
        with store.database.connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            for c in clips:
                conn.execute("""INSERT INTO voice_segments(id,import_id,start_frame,end_frame,active_ratio,rms_db,clipped_ratio,peak)
                    VALUES(?,?,?,?,?,?,?,?)""",(str(uuid.uuid4()),item_id,c["start_frame"],c["end_frame"],c["active_ratio"],c["rms_db"],c["clipped_ratio"],c["peak"]))
            conn.execute("UPDATE voice_analysis SET status='completed',error=NULL WHERE import_id=?",(item_id,))
    except Exception as exc:
        log.error("Análisis fallido: %s (%s)",item_id,type(exc).__name__)
        with store.database.connect() as conn:
            conn.execute("UPDATE voice_analysis SET status='failed',error='No se pudo analizar el WAV. Comprueba que existe y es válido.' WHERE import_id=?",(item_id,))
    return True


def get_analysis(store,item_id):
    with store.database.connect() as conn:
        state=conn.execute("SELECT status,error FROM voice_analysis WHERE import_id=?",(item_id,)).fetchone()
        clips=[dict(row) for row in conn.execute("SELECT * FROM voice_segments WHERE import_id=? ORDER BY start_frame",(item_id,))]
    return dict(state) if state else {"status":"not_started","error":None},clips


def get_clip(store,clip_id):
    with store.database.connect() as conn:
        row=conn.execute("SELECT * FROM voice_segments WHERE id=?",(clip_id,)).fetchone()
        return dict(row) if row else None


def review(store,clip_id,value):
    if value not in ("pending","approved","rejected"):
        raise ValueError("Revisión inválida.")
    with store.database.connect() as conn:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute("SELECT review,transcript_status FROM voice_segments WHERE id=?", (clip_id,)).fetchone()
        if not row:
            return False
        if row["transcript_status"] in ("queued","running") and value != "approved":
            raise ValueError("Espera a que termine la transcripción o cancela los pendientes.")
        if value != "approved":
            conn.execute("UPDATE voice_segments SET review=?,transcript_confirmed=0 WHERE id=?", (value,clip_id))
        else:
            conn.execute("UPDATE voice_segments SET review=? WHERE id=?", (value,clip_id))
        return True


def clip_wav(store,clip):
    """Render a trimmed reference on demand; peak target -3 dB, gain limited to +12 dB."""
    with wave.open(str(store.path(clip["import_id"])),"rb") as wav:
        wav.setpos(clip["start_frame"])
        samples=pcm(wav.readframes(clip["end_frame"]-clip["start_frame"]))
    if not samples:
        raise ValueError("Fragmento vacío.")
    peak=max(map(abs,samples))
    gain=min(10**(.6), 32767*10**(-3/20)/max(1,peak))
    # A brief fade avoids clicks at cuts.
    fade=min(240,len(samples)//2)
    for i,sample in enumerate(samples):
        factor=min(1,(i+1)/max(1,fade),(len(samples)-i)/max(1,fade))
        samples[i]=max(-32768,min(32767,round(sample*gain*factor)))
    if sys.byteorder!="little":
        samples.byteswap()
    out=io.BytesIO()
    with wave.open(out,"wb") as wav:
        wav.setparams((1,2,RATE,0,"NONE","not compressed"))
        wav.writeframes(samples.tobytes())
    return out.getvalue()
