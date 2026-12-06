"""Read confirmed reference clips without changing the existing database."""
import sqlite3
from pathlib import Path
from . import segments


def list_references(store):
    # Read-only SQLite URI: a missing DB must not create an empty one.
    uri = Path(store.database.db).resolve().as_uri() + "?mode=ro"
    from contextlib import closing
    with closing(sqlite3.connect(uri, uri=True)) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute("""SELECT s.*, i.source_name FROM voice_segments s
            JOIN voice_imports i ON i.id=s.import_id
            WHERE i.status='completed' AND s.review='approved'
              AND s.transcript_status='completed' AND s.transcript_confirmed=1
              AND length(trim(s.transcript))>0
            ORDER BY s.import_id,s.start_frame""").fetchall()
    result = []
    for row in rows:
        item = dict(row)
        duration = (item["end_frame"]-item["start_frame"])/segments.RATE
        if not 3 <= duration <= 12 or not store.path(item["import_id"]).is_file():
            continue
        item["duration"] = duration
        result.append(item)
    return result


def choose_reference(store, clip_id=None):
    rows = list_references(store)
    if clip_id:
        rows = [row for row in rows if row["id"] == clip_id]
    if not rows:
        raise ValueError("No hay referencias aprobadas y confirmadas disponibles.")
    # Prefer usable duration and activity; this is NOT a voice quality or similarity score.
    return max(rows, key=lambda row: (row["duration"] >= 6,
        row["active_ratio"]-10*row["clipped_ratio"], -abs(row["duration"]-9)))
