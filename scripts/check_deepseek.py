"""
Is DeepSeek answering? (16 Nov 2026) - checks the account balance and makes three tiny calls the way the app does.
Uses DEEPSEEK_API_KEY from .env (Mac) or the environment (server). The key itself is never printed.
Cost: well under $0.001. The result is also saved to deepseek-check-result.txt next to this project's README.

    Mac:     double-click CHECK-DEEPSEEK.command
    Server:  set -a; . /etc/notesynth.env; set +a; .venv/bin/python scripts/check_deepseek.py
"""
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import httpx  # noqa: E402

from notesynth.config import DEEPSEEK_API_KEY, DEEPSEEK_BASE_URL, LLM_MODEL  # noqa: E402

OUT = []


def say(line=""):
    print(line, flush=True)
    OUT.append(line)


def call(client, label, body):
    t = time.monotonic()
    try:
        r = client.post("/chat/completions", json=body)
    except Exception as e:
        say(f"  {label}: COULDN'T CONNECT - {type(e).__name__}: {e}")
        return
    secs = time.monotonic() - t
    if r.status_code != 200:
        say(f"  {label}: FAILED - HTTP {r.status_code} after {secs:.1f} s: {r.text[:300]}")
        return
    j = r.json()
    text = (j["choices"][0]["message"].get("content") or "").strip()
    u = j.get("usage") or {}
    say(f"  {label}: OK in {secs:.1f} s - answer: {text[:80]!r} "
        f"({u.get('prompt_tokens', '?')} tokens in, {u.get('completion_tokens', '?')} out)")


def main():
    say(f"DeepSeek check - {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC")
    if not DEEPSEEK_API_KEY:
        say("No DEEPSEEK_API_KEY found (.env on the Mac, /etc/notesynth.env on the server).")
        return
    model = LLM_MODEL or "deepseek-flash"
    say(f"Server: {DEEPSEEK_BASE_URL} · model: {model} · key: ...{DEEPSEEK_API_KEY[-4:]} (last 4 characters only)")
    client = httpx.Client(base_url=DEEPSEEK_BASE_URL, timeout=120,
                          headers={"Authorization": f"Bearer {DEEPSEEK_API_KEY}"})
    say("")
    say("1. Account balance")
    try:
        r = client.get("/user/balance")
        if r.status_code == 200:
            b = r.json()
            say(f"  available for calls: {b.get('is_available')}")
            for x in b.get("balance_infos", []):
                say(f"  {x.get('currency')}: total {x.get('total_balance')} "
                    f"(topped up {x.get('topped_up_balance')}, granted {x.get('granted_balance')})")
        else:
            say(f"  FAILED - HTTP {r.status_code}: {r.text[:300]}")
    except Exception as e:
        say(f"  COULDN'T CONNECT - {type(e).__name__}: {e}")
    say("")
    say("2. Three tiny calls, the way the app makes them")
    msg = [{"role": "user", "content": "Reply with the single word: ready"}]
    call(client, "plain answer, no thinking", {"model": model, "messages": msg, "max_tokens": 20,
                                               "reasoning_effort": "none"})
    call(client, "JSON answer (class notes style)", {
        "model": model, "max_tokens": 200, "reasoning_effort": "none", "response_format": {"type": "json_object"},
        "messages": [{"role": "user", "content": 'Return JSON {"claims": [{"text": "TCP uses a handshake.", '
                                                 '"cites": [1]}]} exactly.'}]})
    call(client, "with thinking (how the class notes are written)", {"model": model, "messages": msg, "max_tokens": 2000})
    say("")
    say("What it means: all OK -> DeepSeek is fine, the problem is elsewhere. HTTP 402 -> balance too low. "
        "HTTP 401 -> the key is wrong or was revoked. HTTP 429 -> too many calls, wait. Couldn't connect -> network.")
    try:
        (ROOT / "deepseek-check-result.txt").write_text("\n".join(OUT) + "\n")
        print(f"\nSaved to {ROOT / 'deepseek-check-result.txt'}")
    except Exception:
        pass


if __name__ == "__main__":
    main()
