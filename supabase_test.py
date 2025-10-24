# supabase_test.py
import os
from dotenv import load_dotenv

load_dotenv()

# env vars expected:
# SUPABASE_URL, SUPABASE_SERVICE_KEY (or SUPABASE_ANON_KEY), optional FACT_TABLE

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_SERVICE_KEY") or os.getenv("SUPABASE_ANON_KEY")
TABLE = os.getenv("FACT_TABLE", "aviara")

if not SUPABASE_URL or not SUPABASE_KEY:
    raise SystemExit("Please set SUPABASE_URL and SUPABASE_SERVICE_KEY (or SUPABASE_ANON_KEY) in .env")

try:
    # new-style client
    from supabase import create_client
    client = create_client(SUPABASE_URL, SUPABASE_KEY)
    resp = client.table(TABLE).select("id,condition,description").limit(3).execute()
except Exception as e:
    # fallback: use REST endpoint with requests
    import requests
    url = SUPABASE_URL.rstrip("/") + f"/rest/v1/{TABLE}?select=id,condition,description&limit=3"
    headers = {"apikey": SUPABASE_KEY, "Authorization": f"Bearer {SUPABASE_KEY}"}
    r = requests.get(url, headers=headers)
    print("Using requests fallback to REST endpoint")
    print("requests status_code:", r.status_code)
    print("requests text (first 1000 chars):", r.text[:1000])
    raise SystemExit

# robust inspection / printing (works across client versions)
print("==== response repr ====")
print(repr(resp))

print("\n==== helpful fields (if present) ====")
for attr in ("data", "error", "status_code", "status", "status_text", "count"):
    if hasattr(resp, attr):
        print(f"{attr}:", getattr(resp, attr))

# as a convenience, print data length and a pretty sample
data = getattr(resp, "data", None)
if data is not None:
    try:
        print("\nrows returned:", len(data))
    except Exception:
        pass
    print("first row (json):", data[0] if len(data) else None)
