# scripts/test_groq.py
from __future__ import annotations
from musr_case.llm import LLMClient                     # our wrapper
from musr_case.config import cfg                        # to see which provider is selected

def main() -> None:
    print("provider:", cfg.LLM_PROVIDER)                # should print 'groq'
    llm = LLMClient()                                   # will raise if groq not configured
    out = llm.generate_text(
        prompt="Reply with a JSON array of two short strings about taxes.",
        system="Be concise and return only JSON."
    )
    print("raw:", out[:400])                            # show a slice

if __name__ == "__main__":
    main()
