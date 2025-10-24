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

def embed(text: str):
    resp = client.embeddings.create(model=EMBED_MODEL, input=[text])
    return resp.data[0].embedding

def run_query(q: str, rpc_name: str = "match_aviara", k: int = TOP_K):
    print(f"\n=== Query: {q!r} (top {k}) ===")
    vec = embed(q)
    # Try both (arg order sometimes differs across setups)
    for args in ({"query": vec, "match_count": k}, {"match_count": k, "query": vec}):
        try:
            res = sb.rpc(rpc_name, args).execute()
            rows = getattr(res, "data", None) or res or []
            if rows:
                break
        except Exception as e:
            print(f"[rpc {rpc_name}] call failed with args {list(args.keys())}: {e}")
            rows = []
    print(f"rows: {len(rows)}")
    for i, r in enumerate(rows, 1):
        rid      = r.get("id")
        cond     = r.get("condition") or "(no condition)"
        desc     = r.get("description") or ""
        sim      = r.get("similarity")
        sim_str  = f"{sim:.4f}" if isinstance(sim, (int, float)) else "n/a"
        print(f"{i:2d}. id={rid}  sim={sim_str}  condition={cond}")
        if desc:
            print("    " + textwrap.shorten(desc.replace("\n"," "), width=140, placeholder="…"))

if __name__ == "__main__":
    # A few sanity queries – change to whatever you care about
    tests = [
        "burning chest after meals with sour taste in mouth",   # GERD-ish
        "fever, cough, shortness of breath",                    # respiratory
        "yellow nasal discharge and facial pressure",           # sinus
        "severe headache thunderclap sudden worst",             # SAH-ish
    ]
    for t in tests:
        run_query(t, rpc_name="match_aviara", k=TOP_K)