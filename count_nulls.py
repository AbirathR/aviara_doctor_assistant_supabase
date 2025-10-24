import os
from dotenv import load_dotenv
from supabase import create_client
load_dotenv()
sb = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_KEY"])
table = os.environ.get("TABLE_NAME","aviara")

# count rows (limit is required by API, so fetch enough and count locally)
total = sb.table(table).select("id", count="exact").limit(1).execute().count
nulls = sb.table(table).select("id", count="exact").is_("embedding", None).limit(1).execute().count
print("total rows:", total)
print("rows with embedding NULL:", nulls)

# peek a few ids with NULL embedding (if any)
if nulls:
    sample = sb.table(table).select("id").is_("embedding", None).limit(10).execute().data
    print("sample NULL ids:", [r["id"] for r in sample])
