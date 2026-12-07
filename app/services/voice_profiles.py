"""Named reusable references. Never duplicate audio or train model weights."""
import uuid
from . import qwen_references

MAX_PROFILES = 100


def initialize(conn):
    conn.execute("""CREATE TABLE IF NOT EXISTS voice_profiles (
        id TEXT PRIMARY KEY, name TEXT NOT NULL, description TEXT NOT NULL DEFAULT '',
        clip_id TEXT NOT NULL, is_default INTEGER NOT NULL DEFAULT 0,
        created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
    )""")
    conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS voice_profile_default ON voice_profiles(is_default) WHERE is_default=1")


def list_profiles(store, refs=None):
    if refs is None:
        refs = qwen_references.list_references(store)
    by_id = {ref["id"]: ref for ref in refs}
    with store.database.connect() as conn:
        rows = conn.execute("SELECT * FROM voice_profiles ORDER BY is_default DESC, name COLLATE NOCASE").fetchall()
    result = []
    for row in rows:
        item = dict(row)
        ref = by_id.get(item["clip_id"])
        item["available"] = ref is not None
        item["source_name"] = ref["source_name"] if ref else None
        item["duration"] = ref["duration"] if ref else None
        result.append(item)
    return result


def save(store, data, profile_id=None):
    if not isinstance(data, dict):
        raise ValueError("Datos inválidos.")
    name, description, clip_id = data.get("name"), data.get("description", ""), data.get("reference")
    default = data.get("is_default", False)
    if not isinstance(name, str) or not 1 <= len(name.strip()) <= 80:
        raise ValueError("Escribe un nombre de 1 a 80 caracteres.")
    if not isinstance(description, str) or len(description) > 400 or type(default) is not bool:
        raise ValueError("Descripción o preferencia inválida.")
    if data.get("authorized") is not True or not isinstance(clip_id, str) or not clip_id:
        raise ValueError("Selecciona una referencia autorizada.")
    ref = qwen_references.choose_reference(store, clip_id)
    with store.database.connect() as conn:
        conn.execute("BEGIN IMMEDIATE")
        current = conn.execute("""SELECT s.review,s.transcript_status,s.transcript_confirmed,s.transcript,i.status
            FROM voice_segments s JOIN voice_imports i ON i.id=s.import_id WHERE s.id=?""",(clip_id,)).fetchone()
        if not current or current["review"]!="approved" or current["transcript_status"]!="completed" or not current["transcript_confirmed"] or current["transcript"]!=ref["transcript"] or current["status"]!="completed":
            raise ValueError("La referencia cambió; vuelve a seleccionarla.")
        if profile_id and not conn.execute("SELECT 1 FROM voice_profiles WHERE id=?", (profile_id,)).fetchone():
            raise ValueError("Perfil no encontrado.")
        if not profile_id and conn.execute("SELECT count(*) FROM voice_profiles").fetchone()[0] >= MAX_PROFILES:
            raise ValueError("Se alcanzó el límite de 100 perfiles.")
        existing = conn.execute("SELECT id,name FROM voice_profiles").fetchall()
        if any(row["id"]!=profile_id and row["name"].casefold()==name.strip().casefold() for row in existing):
            raise ValueError("Ya existe un perfil con ese nombre.")
        if default:
            conn.execute("UPDATE voice_profiles SET is_default=0 WHERE is_default=1")
        if profile_id:
            conn.execute("UPDATE voice_profiles SET name=?,description=?,clip_id=?,is_default=? WHERE id=?",
                         (name.strip(),description.strip(),clip_id,int(default),profile_id))
        else:
            profile_id=str(uuid.uuid4())
            conn.execute("INSERT INTO voice_profiles(id,name,description,clip_id,is_default) VALUES(?,?,?,?,?)",
                         (profile_id,name.strip(),description.strip(),clip_id,int(default)))
    return profile_id


def delete(store, profile_id):
    with store.database.connect() as conn:
        return conn.execute("DELETE FROM voice_profiles WHERE id=?", (profile_id,)).rowcount == 1
