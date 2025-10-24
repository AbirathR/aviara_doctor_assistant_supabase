import os, textwrap
from dotenv import load_dotenv
from supabase import create_client
from openai import OpenAI

load_dotenv()
SUPABASE_URL  = os.environ["SUPABASE_URL"]
SUPABASE_KEY  = os.environ["SUPABASE_KEY"]
OPENAI_API_KEY = os.environ["OPENAI_API_KEY"]
EMBED_MODEL   = os.environ.get("EMBED_MODEL", "text-embedding-3-small")
TOP_K         = int(os.environ.get("TOP_K", "5"))

sb = create_client(SUPABASE_URL, SUPABASE_KEY)
client = OpenAI(api_key=OPENAI_API_KEY)

query = "chest pain after eating"
emb = client.embeddings.create(model="text-embedding-3-small", input=[query]).data[0].embedding
res = sb.rpc("match_aviara", {"query": emb, "match_count": 5}).execute()
print(res.data)