# src/musr_case/config.py
from __future__ import annotations  # allow modern typing features
import os                          # read environment variables
from dataclasses import dataclass  # simple config container

# Try to load a local .env if python-dotenv is installed (optional).
try:                                # attempt import (won't crash if missing)
    from dotenv import load_dotenv  # lazy import
    load_dotenv()                   # load variables from .env into process env
except Exception:                   # if dotenv isn't installed, ignore silently
    pass                            # we still read os.environ directly

@dataclass                         # define a small immutable-like config struct
class Config:
    # LLM routing (groq | openai | ollama | mock); we only wire groq+mock here
    LLM_PROVIDER: str = os.environ.get("LLM_PROVIDER", "mock").strip().lower()
    # Groq credentials + default model
    GROQ_API_KEY: str = os.environ.get("GROQ_API_KEY", "").strip()
    GROQ_MODEL: str = os.environ.get("GROQ_MODEL", "llama3-70b-8192").strip()
    # Basic generation knobs (kept small for determinism)
    MAX_TOKENS: int = int(os.environ.get("MAX_TOKENS", "512"))
    TEMPERATURE: float = float(os.environ.get("TEMPERATURE", "0.2"))

# Create a singleton config instance to import elsewhere
cfg = Config()                      # external code does: from musr_case.config import cfg

print(f"[Config] Using LLM provider: {cfg.LLM_PROVIDER} (model={cfg.GROQ_MODEL})")
