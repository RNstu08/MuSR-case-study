# src/musr_case/llm.py
from __future__ import annotations               # modern typing
from typing import Optional                      # optional types
from musr_case.config import cfg                 # import our config singleton

class LLMError(RuntimeError):                    # simple custom error
    pass                                         # used for clear exceptions


class LLMClient:
    """Tiny wrapper that currently supports Groq + a mock fallback."""

    def __init__(self) -> None:                  # initializer for the client
        self.provider = cfg.LLM_PROVIDER         # read provider from config
        self._groq = None                        # placeholder for Groq client

        if self.provider == "groq":              # if user chose Groq
            try:
                from groq import Groq            # import official Groq SDK
            except Exception as e:               # if import fails
                raise LLMError("Install groq: pip install groq") from e
            if not cfg.GROQ_API_KEY:             # require API key
                raise LLMError("GROQ_API_KEY is empty; set it in .env")
            # Initialize Groq client
            self._groq = Groq(api_key=cfg.GROQ_API_KEY)  # keep client handle

        elif self.provider == "mock":            # for deterministic demos/tests
            pass                                 # nothing to init
        else:                                    # unsupported providers in this minimal file
            raise LLMError(f"Unsupported provider '{self.provider}'. Use groq or mock.")

    def generate_text(self, prompt: str, system: Optional[str] = None) -> str:
        """Return a single text string from the chosen provider."""
        if self.provider == "mock":              # deterministic path (no network)
            # Return the prompt's last line transformed into a bland sentence:
            last = (prompt.strip().splitlines() or [""])[-1]  # get last line
            return f"(mock) {last[:200]}"        # echo-like mock for testing

        if self.provider == "groq":              # actual network call
            # Build messages for Chat Completions API
            messages = []                        # list of {role, content}
            if system:                           # optional system instruction
                messages.append({"role": "system", "content": system})
            messages.append({"role": "user", "content": prompt})  # main user prompt

            # Call Groq chat completions
            resp = self._groq.chat.completions.create(
                model=cfg.GROQ_MODEL,            
                messages=messages,               # array of message dicts
                temperature=cfg.TEMPERATURE,     # sampling temperature
                max_tokens=cfg.MAX_TOKENS,       # token cap
            )
            # Extract the text from the first choice
            return resp.choices[0].message.content or ""  # guard empty

        # Should never reach here
        raise LLMError("LLM provider misconfigured")      # defensive


# ---------------------------------------------------------------------
# Unified accessor: return an LLMClient, or a mock fallback if misconfigured
# ---------------------------------------------------------------------
def get_llm() -> LLMClient:
    """
    Factory that returns an LLM client.
    - If Groq is correctly configured, returns LLMClient(provider="groq").
    - If not, falls back to a minimal mock client so the repo still runs.
    """
    try:
        return LLMClient()          # try real client
    except Exception:
        # fallback: inline mock that echoes prompts
        class _Mock:
            def generate_text(self, prompt: str, system: str = None) -> str:
                return f"(mock) {prompt[:60]}..."
            def generate_json(self, prompt: str, json_schema: dict | None = None):
                return {"mock": True, "prompt": prompt[:60]}
        return _Mock()
