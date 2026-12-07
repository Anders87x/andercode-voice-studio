"""Read-only studio overview: historical counts and measured processing times."""
import shutil
from . import unified_history, qwen_jobs, voice_profiles, transcriptions
from ..engines import kokoro_engine


def overview(store,imports):
    stats=unified_history.statistics(store,imports)
    engines=[]
    with store.connect() as conn:
        for key,name,table in (("kokoro","Kokoro","jobs"),("qwen","Qwen3-TTS","qwen_jobs")):
            row=conn.execute(f"""SELECT count(*) AS total,
                count(CASE WHEN status='completed' THEN 1 END) AS completed,
                count(CASE WHEN status='completed' AND elapsed_seconds IS NOT NULL THEN 1 END) AS measured,
                avg(CASE WHEN status='completed' THEN elapsed_seconds END) AS average_seconds
                FROM {table}""").fetchone()
            engines.append(dict(row,engine=key,name=name))
        recordings=conn.execute("SELECT count(*) FROM voice_imports WHERE status='completed'").fetchone()[0]
        confirmed=conn.execute("""SELECT count(*) FROM voice_segments
            WHERE review='approved' AND transcript_status='completed' AND transcript_confirmed=1""").fetchone()[0]
        recent=[dict(row) for row in conn.execute("SELECT engine,id,substr(text,1,100) AS text,voice,status,format,created_at FROM ("+
            unified_history.UNION+") ORDER BY created_at DESC,engine,id DESC LIMIT 6")]
    profiles=voice_profiles.list_profiles(imports)
    default=next((p["name"] for p in profiles if p["available"] and p["is_default"]),None)
    return dict(stats=stats,engines=engines,recordings=recordings,confirmed=confirmed,
        profiles=len(profiles),available_profiles=sum(p["available"] for p in profiles),default_profile=default,recent=recent,
        availability={"kokoro":kokoro_engine.dependencies_present(),"qwen":qwen_jobs.available(),
            "whisper":transcriptions.available(),"ffmpeg":bool(shutil.which("ffmpeg"))})
