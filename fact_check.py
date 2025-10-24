import os
import re
import json
from typing import Tuple, List, Dict, Any

import os
from openai import OpenAI

EMBED_MODEL = os.environ.get("EMBED_MODEL", "text-embedding-3-small")
OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY")
_client = OpenAI(api_key=OPENAI_API_KEY) if OPENAI_API_KEY else None

from supabase import create_client
from config import SUPABASE_URL, SUPABASE_KEY, TOP_K  # expects these in config/.env

# init supabase client
if not SUPABASE_URL or not SUPABASE_KEY:
    raise RuntimeError("Please set SUPABASE_URL and SUPABASE_KEY in config / environment.")
sb = create_client(SUPABASE_URL, SUPABASE_KEY)

# filter out greetings / trivially short lines
_SHORT_RE = re.compile(
    r"^\s*(hi|hello|hey|thanks?|ok|okay|understood|yes|no|hmm|mmh|bye|good (morning|afternoon|evening))\b",
    re.I,
)

def _rpc_match_text(query_text: str, k: int):
    """
    Hybrid retrieval:
    1) Try lexical RPC (match_aviara_text) with a few common param names.
    2) If we have an embedding client, try vector RPC (match_aviara) with a few param names.
    Returns [] if nothing works.
    """
    # --- 1) lexical first ---
    # Adjust the function name if yours is different (e.g., match_aviara_lexical)
    LEX_FN = "match_aviara_text"
    lexical_param_variants = (
        {"query_text": query_text, "match_count": k},
        {"q": query_text, "match_count": k},
        {"query": query_text, "match_count": k},           # some folks call it 'query'
        {"match_count": k, "query_text": query_text},      # alt order
        {"match_count": k, "q": query_text},
        {"match_count": k, "query": query_text},
    )
    for params in lexical_param_variants:
        try:
            res = sb.rpc(LEX_FN, params).execute()
            rows = getattr(res, "data", None)
            if rows:
                return rows
        except Exception as e:
            # Optional: print(f"[lexical RPC fail] {LEX_FN} {params} -> {e}")
            pass

    # --- 2) vector fallback ---
    VEC_FN = "match_aviara"
    if _client is not None and query_text.strip():
        try:
            emb = _client.embeddings.create(
                model=EMBED_MODEL, input=[query_text]
            ).data[0].embedding
        except Exception as e:
            # Optional: print(f"[embed fail] {e}")
            emb = None

        if emb is not None:
            vector_param_variants = (
                {"query": emb, "match_count": k},                # matches your working call
                {"query_embedding": emb, "match_count": k},      # common alt name
                {"match_count": k, "query": emb},
                {"match_count": k, "query_embedding": emb},
            )
            for params in vector_param_variants:
                try:
                    res = sb.rpc(VEC_FN, params).execute()
                    rows = getattr(res, "data", None)
                    if rows:
                        return rows
                except Exception as e:
                    # Optional: print(f"[vector RPC fail] {VEC_FN} {params} -> {e}")
                    pass

    return []

def _lexical_fallback(query_text: str, k: int) -> List[Dict[str, Any]]:
    """
    Pure lexical fallback over 'aviara' if RPCs are missing/unavailable.
    """
    q = query_text.strip()
    if not q:
        return []
    try:
        res = (
            sb.table("aviara")
            .select("id,condition,description,source,source_url")
            .or_(f"description.ilike.%{q}%,condition.ilike.%{q}%")
            .limit(k)
            .execute()
        )
        rows = getattr(res, "data", None)
        return rows or []
    except Exception:
        return []

def _retrieve_evidence(stmt: str, k: int) -> List[Dict[str, Any]]:
    rows = _rpc_match_text(stmt, k)
    return rows if rows else _lexical_fallback(stmt, k)

def _format_citation(row: Dict[str, Any]) -> str:
    src = row.get("source") or row.get("source_url") or "DB"
    rid = row.get("id", "0")
    cond = row.get("condition") or ""
    return f"DB: row id {rid} — {cond} ({src})"

def _extract_best_snippet(row: Dict[str, Any]) -> str:
    if row.get("description"):
        return str(row["description"])
    for fld in ("symptoms", "risk_factors", "prevention", "causes"):
        if row.get(fld):
            v = row[fld]
            return v if isinstance(v, str) else json.dumps(v)
    return str(row.get("condition", ""))

def _simple_verdict_from_evidence(stmt: str, rows: List[Dict[str, Any]]) -> Tuple[str, str]:
    """
    Lightweight heuristic: TRUE if exact substring or shared numeric token; else UNSURE.
    """
    s_norm = re.sub(r"\s+", " ", (stmt or "").strip().lower())
    if not rows:
        return "UNSURE", "No relevant DB excerpts found."
    claim_nums = re.findall(r"\d+", s_norm)
    for r in rows:
        snippet = _extract_best_snippet(r).lower()
        if not snippet:
            continue
        if s_norm in snippet:
            return "TRUE", f"Exact match found in DB row {r.get('id','')}."
        if claim_nums:
            for n in claim_nums:
                if n in snippet:
                    return "TRUE", f"Numeric match ({n}) in DB row {r.get('id','')}."
    return "UNSURE", "Evidence found but no exact corroboration; human review recommended."

def check_statement(stmt: str, history: str = "") -> Tuple[str, str, str]:
    stmt = (stmt or "").strip()
    if not stmt:
        return "UNSURE", "DB: row id 0", "Empty statement."
    if len(stmt.split()) < 3 or _SHORT_RE.match(stmt):
        return "UNSURE", "DB: row id 0", "Filtered (greeting or very short utterance)."

    rows = _retrieve_evidence(stmt, k=TOP_K)
    if not rows:
        return "UNSURE", "DB: row id 0", "The database does not contain evidence for this statement."

    citations = "; ".join([_format_citation(r) for r in rows[:3]])
    verdict, explanation = _simple_verdict_from_evidence(stmt, rows)

    snippets = " | ".join([_extract_best_snippet(r)[:250] for r in rows[:3]])
    explanation = (explanation + " Evidence snippets: " + snippets).strip()
    return verdict, citations, explanation