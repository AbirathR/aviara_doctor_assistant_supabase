# create_embeddings.py
import os, time
from supabase import create_client
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

SUPABASE_URL   = os.environ["SUPABASE_URL"]
SUPABASE_KEY   = os.environ["SUPABASE_KEY"]
OPENAI_API_KEY = os.environ["OPENAI_API_KEY"]
EMBED_MODEL    = os.environ.get("EMBED_MODEL", "text-embedding-3-small")
BATCH          = int(os.environ.get("EMBED_BATCH", "64"))

# REFRESH_ALL accepts 1/true/yes (case-insensitive)
REFRESH_ALL = str(os.environ.get("REFRESH_ALL", "0")).strip().lower() in ("1", "true", "yes")

sb = create_client(SUPABASE_URL, SUPABASE_KEY)
client = OpenAI(api_key=OPENAI_API_KEY)

# Columns we’ll select (must include id)
COLUMNS = [
    "id",
    "condition",
    "description",
    "symptoms_structured",
    "prevention",
    "causes",
    "risk_factors",
    "complications",
    "emergency",
    "severity_level",
    "onset_type",
    "specialty",
]

def normalize_rows(rows):
    """Ensure list of dicts."""
    out = []
    for r in rows or []:
        if isinstance(r, dict):
            out.append(r)
        else:
            # If ever a tuple, map in order (rare)
            out.append(dict(zip(COLUMNS, r)))
    return out

def build_doc_text(row: dict) -> str:
    parts = []
    for f in COLUMNS:
        if f == "id":
            continue
        v = row.get(f)
        if not v:
            continue
        if isinstance(v, list):
            parts.append(" ; ".join(str(x) for x in v if x))
        else:
            parts.append(str(v))
    text = " ||| ".join(parts)
    return text[:3000]

def fetch_next_batch(limit: int, offset: int = 0):
    """
    If REFRESH_ALL -> page through the entire table (ignore embedding NULL).
    Else            -> fetch only rows where embedding is NULL.
    """
    q = sb.table("aviara").select(", ".join(COLUMNS))
    if not REFRESH_ALL:
        q = q.is_("embedding", None)
    q = q.limit(limit)
    if REFRESH_ALL:
        q = q.offset(offset)

    res = q.execute()
    rows = getattr(res, "data", None) or []
    rows = normalize_rows(rows)
    print(f"[fetch] refresh_all={REFRESH_ALL} offset={offset} -> {len(rows)} rows")
    return rows

def main():
    print(f"Starting embedding creation (batch size = {BATCH}, refresh_all={REFRESH_ALL})")
    total = 0
    offset = 0

    while True:
        rows = fetch_next_batch(BATCH, offset)
        if not rows:
            print("No more rows to embed. Done.")
            break

        texts = [build_doc_text(r) for r in rows]
        # drop empty docs (and don’t advance offset incorrectly)
        pairs = [(r, t) for r, t in zip(rows, texts) if t.strip()]
        empty_ct = len(rows) - len(pairs)
        if empty_ct:
            print(f"[warn] {empty_ct} empty rows in this page; skipping them")
        if not pairs:
            # advance if we’re paging the whole table
            if REFRESH_ALL:
                offset += len(rows)
            time.sleep(0.1)
            continue

        try:
            resp = client.embeddings.create(
                model=EMBED_MODEL,
                input=[t for _, t in pairs],
            )
        except Exception as e:
            print("Embedding API error, backing off:", repr(e))
            time.sleep(2.0)
            continue

        for (row, _text), item in zip(pairs, resp.data):
            rid = row.get("id")
            if rid is None:
                print(f"[warn] row without id keys={list(row.keys())}; skipping write")
                continue
            sb.table("aviara").update({"embedding": item.embedding}).eq("id", rid).execute()
            print("Wrote embedding for id=", rid)
            total += 1

        # only move the paging window if we’re refreshing all rows
        if REFRESH_ALL:
            offset += len(rows)

        time.sleep(0.15)

    print("Total written:", total)

if __name__ == "__main__":
    main()
