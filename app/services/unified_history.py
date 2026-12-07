"""A read-only union of Kokoro and Qwen jobs, globally filtered and paginated."""
from . import qwen_jobs

UNION = """SELECT 'kokoro' AS engine,id,text,voice,status,format,created_at FROM jobs
UNION ALL SELECT 'qwen' AS engine,id,text,COALESCE(profile_name,'Mi voz (referencia manual)') AS voice,
status,format,created_at FROM qwen_jobs"""


def qwen_size(imports,job):
    if job["status"] != "completed":
        return None
    try:
        if job["format"] not in ("wav","mp3"):
            return None
        path=qwen_jobs.folder(imports,job["id"])/("cloned."+job["format"])
        return path.stat().st_size if path.is_file() else None
    except (OSError,ValueError):
        return None


def list_entries(store,query,status,fmt,voice,engine,page,size):
    where=[]
    params=[]
    for key,value in (("status",status),("format",fmt),("engine",engine)):
        if value:
            where.append(key+"=?")
            params.append(value)
    if voice:
        where.append("engine='kokoro' AND voice=?")
        params.append(voice)
    if query:
        where.append("(instr(casefold(text),casefold(?))>0 OR instr(casefold(voice),casefold(?))>0)")
        params.extend([query,query])
    clause=" WHERE "+" AND ".join(where) if where else ""
    with store.connect() as conn:
        total=conn.execute("SELECT count(*) FROM ("+UNION+")"+clause,params).fetchone()[0]
        pages=max(1,(total+size-1)//size)
        page=min(max(1,page),pages)
        rows=conn.execute("SELECT engine,id FROM ("+UNION+")"+clause+
            " ORDER BY created_at DESC,engine,id DESC LIMIT ? OFFSET ?",(*params,size,(page-1)*size)).fetchall()
    return [dict(row) for row in rows],total,page,pages


def statistics(store,imports):
    stats=store.statistics()
    with store.connect() as conn:
        counts={row[0]:row[1] for row in conn.execute("SELECT status,count(*) FROM qwen_jobs GROUP BY status")}
        completed=[dict(row) for row in conn.execute("SELECT id,status,format FROM qwen_jobs WHERE status='completed'")]
    sizes=[qwen_size(imports,row) for row in completed]
    stats["total"]+=sum(counts.values())
    stats["completed"]+=counts.get("completed",0)
    stats["active"]+=counts.get("queued",0)+counts.get("running",0)
    stats["failed"]+=counts.get("failed",0)
    stats["canceled"]+=counts.get("canceled",0)
    stats["audio_bytes"]+=sum(n for n in sizes if n is not None)
    stats["missing_files"]+=sum(n is None for n in sizes)
    return stats
