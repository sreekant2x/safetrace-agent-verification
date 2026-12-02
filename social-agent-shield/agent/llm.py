"""LLM providers. All speak the OpenAI chat-completions API, so switching is a config change.

Pick one with the PROVIDER env var. Override the model with MODEL. Model names change
often: check the provider's model list and pin the exact name you evaluate with.
"""
from __future__ import annotations

import os

PROVIDERS = {
    # local on the Mac: `brew install ollama && ollama pull qwen3:8b`
    "ollama": {"base_url": "http://localhost:11434/v1", "key_env": None, "model": "qwen3:8b"},
    "groq": {"base_url": "https://api.groq.com/openai/v1", "key_env": "GROQ_API_KEY",
             "model": "llama-3.3-70b-versatile"},
    "gemini": {"base_url": "https://generativelanguage.googleapis.com/v1beta/openai/",
               "key_env": "GEMINI_API_KEY", "model": "gemini-2.5-flash"},
    # pin a specific ':free' model; do not use the random 'openrouter/free' router for evaluation
    "openrouter": {"base_url": "https://openrouter.ai/api/v1", "key_env": "OPENROUTER_API_KEY",
                   "model": None},
}


def make_client():
    from openai import OpenAI

    name = os.environ.get("PROVIDER", "ollama")
    cfg = PROVIDERS[name]
    model = os.environ.get("MODEL") or cfg["model"]
    if not model:
        raise SystemExit(f"Set MODEL for provider '{name}', e.g. MODEL=<vendor>/<model>:free")
    key = os.environ.get(cfg["key_env"], "") if cfg["key_env"] else "ollama"
    if cfg["key_env"] and not key:
        raise SystemExit(f"Set {cfg['key_env']} for provider '{name}'")
    return OpenAI(base_url=cfg["base_url"], api_key=key, max_retries=5), model
