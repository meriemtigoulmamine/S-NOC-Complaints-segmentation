#!/usr/bin/env python3
"""
Test script for locally deployed vLLM models — pure HTTP calls (requests),
no vllm engine imports.

Endpoints:
  Qwen2.5-7B-Instruct : https://qwen-2.majesteye.com     -> /v1/chat/completions
  sqlcoder-7b         : https://sqlcoder.majesteye.com   -> /v1/completions (no chat template!)
  Gemma-E4B-it        : https://gemma-e4b.majesteye.com  -> /v1/chat/completions

Usage:
  python test_vllm_models.py
  python test_vllm_models.py --model qwen
  python test_vllm_models.py --model sqlcoder
  python test_vllm_models.py --model gemma
"""

import argparse
import json
import sys
import time

import requests

# Per-request HTTP timeout in seconds.
TIMEOUT = 60

# Hardcoded API key used by all three vLLM servers.
VLLM_API_KEY = "me-e445d8c2eb68551c1c37a587"

QWEN_URL     = "https://qwen-2.majesteye.com"
SQLCODER_URL = "https://sqlcoder.majesteye.com"
GEMMA_URL    = "https://gemma-e4b.majesteye.com"

# Registry of the three deployed vLLM endpoints: base URL, served model id,
# and API style ("chat" -> /v1/chat/completions, "completion" -> /v1/completions).
MODELS = {
    "qwen": {
        "base_url": QWEN_URL,
        "model_name": "Qwen/Qwen2.5-7B-Instruct-AWQ",
        "type": "chat",
        "api_key": VLLM_API_KEY,
    },
    "sqlcoder": {
        "base_url": SQLCODER_URL,
        "model_name": "TheBloke/sqlcoder-7B-AWQ",
        "type": "completion",
        "api_key": VLLM_API_KEY,
    },
    "gemma": {
        "base_url": GEMMA_URL,
        "model_name": "google/gemma-4-E4B-it",
        "type": "chat",
        "api_key": VLLM_API_KEY,
    },
}


def auth_headers(api_key: str) -> dict:
    # Return an Authorization header only when a key is provided.
    if not api_key:
        return {}
    return {"Authorization": f"Bearer {api_key}"}

# Defog's structured prompt format for sqlcoder
SQLCODER_PROMPT_TEMPLATE = """### Task
Generate a SQL query to answer [QUESTION]{question}[/QUESTION]

### Database Schema
The query will run on a database with the following schema:
{schema}

### Answer
Given the database schema, here is the SQL query that [QUESTION]{question}[/QUESTION]
[SQL]
"""

# Sample schema used in sqlcoder prompts when none is provided.
DEFAULT_SCHEMA = """CREATE TABLE employees (
    id INTEGER PRIMARY KEY,
    name VARCHAR(100),
    department VARCHAR(50),
    salary DECIMAL(10,2),
    hire_date DATE
);"""


def check_health(base_url: str, api_key: str = "") -> bool:
    """vLLM exposes GET /health returning 200 if the server is up.
    /health is usually unauthenticated, but we send the key anyway in case
    it's proxied behind something that checks it too."""
    try:
        r = requests.get(f"{base_url}/health", headers=auth_headers(api_key), timeout=5)
        return r.status_code == 200
    except requests.exceptions.RequestException as e:
        print(f"  [health check failed] {e}")
        return False


def list_models(base_url: str, api_key: str = ""):
    try:
        r = requests.get(f"{base_url}/v1/models", headers=auth_headers(api_key), timeout=10)
        r.raise_for_status()
        return r.json()
    except requests.exceptions.RequestException as e:
        print(f"  [models list failed] {e}")
        return None


def test_chat_model(key: str, cfg: dict, prompt: str = "What is the capital of Tunisia? Answer in one sentence."):
    base_url = cfg["base_url"]
    model_name = cfg["model_name"]
    api_key = cfg.get("api_key", "")

    print(f"\n{'='*60}")
    print(f"Testing: {model_name}  ({base_url})")
    print(f"{'='*60}")

    if not check_health(base_url, api_key):
        print("  ❌ Server not reachable / unhealthy — skipping")
        return False

    models_info = list_models(base_url, api_key)
    if models_info:
        served = [m.get("id") for m in models_info.get("data", [])]
        print(f"  Served model id(s): {served}")

    # Standard OpenAI-style chat payload; low temperature keeps answers deterministic.
    payload = {
        "model": model_name,
        "messages": [
            {"role": "user", "content": prompt}
        ],
        "temperature": 0.2,
        "max_tokens": 200,
    }

    start = time.time()
    try:
        r = requests.post(
            f"{base_url}/v1/chat/completions",
            headers={"Content-Type": "application/json", **auth_headers(api_key)},
            json=payload,
            timeout=TIMEOUT,
        )
        elapsed = time.time() - start
        r.raise_for_status()
        data = r.json()

        content = data["choices"][0]["message"]["content"]
        usage = data.get("usage", {})

        print(f"  ✅ Success ({elapsed:.2f}s)")
        print(f"  Prompt: {prompt}")
        print(f"  Response: {content.strip()}")
        print(f"  Tokens: prompt={usage.get('prompt_tokens')}, "
              f"completion={usage.get('completion_tokens')}, "
              f"total={usage.get('total_tokens')}")
        return True

    except requests.exceptions.HTTPError as e:
        print(f"  ❌ HTTP error: {e}")
        print(f"  Response body: {r.text[:500]}")
        return False
    except requests.exceptions.RequestException as e:
        print(f"  ❌ Request failed: {e}")
        return False
    except (KeyError, IndexError, json.JSONDecodeError) as e:
        print(f"  ❌ Unexpected response format: {e}")
        print(f"  Raw response: {r.text[:500]}")
        return False


def test_sqlcoder(key: str, cfg: dict, question: str = "What is the average salary by department?",
                   schema: str = DEFAULT_SCHEMA):
    """
    sqlcoder-7b has NO chat template — must hit /v1/completions with a raw
    prompt string in Defog's structured format, not /v1/chat/completions.
    """
    base_url = cfg["base_url"]
    model_name = cfg["model_name"]
    api_key = cfg.get("api_key", "")

    print(f"\n{'='*60}")
    print(f"Testing: {model_name}  ({base_url})  [completions endpoint]")
    print(f"{'='*60}")

    if not check_health(base_url, api_key):
        print("  ❌ Server not reachable / unhealthy — skipping")
        return False

    models_info = list_models(base_url, api_key)
    if models_info:
        served = [m.get("id") for m in models_info.get("data", [])]
        print(f"  Served model id(s): {served}")

    prompt = SQLCODER_PROMPT_TEMPLATE.format(question=question, schema=schema)

    # Raw completion payload (no chat template); greedy decoding (temp 0).
    payload = {
        "model": model_name,
        "prompt": prompt,
        "temperature": 0.0,
        "max_tokens": 200,
        "stop": ["```", ";"],  # sqlcoder tends to run on; stop at first statement end
    }

    start = time.time()
    try:
        r = requests.post(
            f"{base_url}/v1/completions",
            headers={"Content-Type": "application/json", **auth_headers(api_key)},
            json=payload,
            timeout=TIMEOUT,
        )
        elapsed = time.time() - start
        r.raise_for_status()
        data = r.json()

        text = data["choices"][0]["text"]
        usage = data.get("usage", {})

        sql = text.strip()
        # Ensure the generated SQL ends with a semicolon (vLLM may omit it).
        if not sql.rstrip().endswith(";"):
            sql = sql.rstrip() + ";"

        print(f"  ✅ Success ({elapsed:.2f}s)")
        print(f"  Question: {question}")
        print(f"  Generated SQL:\n    {sql}")
        print(f"  Tokens: prompt={usage.get('prompt_tokens')}, "
              f"completion={usage.get('completion_tokens')}, "
              f"total={usage.get('total_tokens')}")
        return True

    except requests.exceptions.HTTPError as e:
        print(f"  ❌ HTTP error: {e}")
        print(f"  Response body: {r.text[:500]}")
        return False
    except requests.exceptions.RequestException as e:
        print(f"  ❌ Request failed: {e}")
        return False
    except (KeyError, IndexError, json.JSONDecodeError) as e:
        print(f"  ❌ Unexpected response format: {e}")
        print(f"  Raw response: {r.text[:500]}")
        return False


def main():
    parser = argparse.ArgumentParser(description="Test locally deployed vLLM models over HTTP")
    parser.add_argument("--model", choices=["qwen", "sqlcoder", "gemma", "all"], default="all")
    parser.add_argument("--prompt", help="Custom prompt for chat models")
    parser.add_argument("--question", help="Custom NL question for sqlcoder")
    args = parser.parse_args()

    # "all" expands to every model registered in MODELS.
    targets = MODELS.keys() if args.model == "all" else [args.model]

    results = {}
    for key in targets:
        cfg = MODELS[key]
        if cfg["type"] == "chat":
            ok = test_chat_model(key, cfg, prompt=args.prompt or "What is the capital of Tunisia? Answer in one sentence.")
        else:
            ok = test_sqlcoder(key, cfg, question=args.question or "What is the average salary by department?")
        results[key] = ok

    print(f"\n{'='*60}")
    print("SUMMARY")
    print(f"{'='*60}")
    for key, ok in results.items():
        status = "✅ PASS" if ok else "❌ FAIL"
        print(f"  {MODELS[key]['model_name']:25s} {status}")

    # Exit code 1 if any model failed — lets scripts/CI react to failures.
    sys.exit(0 if all(results.values()) else 1)


if __name__ == "__main__":
    main()

