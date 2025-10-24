# File: config.py

import os
from dotenv import load_dotenv

load_dotenv()

# audio / recording
SAMPLERATE    = 16000      # 16 kHz
CHUNK_SECONDS = 15         # 15 s per chunk
RECORDINGS_DIR = "recordings"

# ASR
PARAKEET_MODEL = "nvidia/parakeet-tdt-0.6b-v2"

# fact‑checking
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
OPENAI_MODEL   = os.getenv("OPENAI_MODEL", "gpt-3.5-turbo")

# storage
DATABASE_URL   = "sqlite:///doctor.db"
SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")

# app-specific settings
TOP_K = int(os.getenv("TOP_K", 5))  # fallback default
