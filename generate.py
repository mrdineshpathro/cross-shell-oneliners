"""Generate pentesting one-liners with the NVIDIA integrate API and queue them.

Run:  python generate.py [count]
Reads NVIDIA_API_KEY from the environment. Never hardcode keys.
"""
import json
import os
import re
import sys

import requests

API_URL = "https://integrate.api.nvidia.com/v1/chat/completions"
MODEL = os.environ.get("NVIDIA_MODEL", "moonshotai/kimi-k2-instruct")
QUEUE_FILE = os.path.join(os.path.dirname(__file__), "queue.json")
HISTORY_FILE = os.path.join(os.path.dirname(__file__), "history.json")

SYSTEM_PROMPT = (
    "You are a security educator writing daily one-liner tips for Linux, "
    "Arch Linux and BlackArch users. Only produce commands for LEGAL, "
    "AUTHORIZED use: recon on your own assets, CTFs, lab targets, hardening "
    "and auditing of your own machine. No destructive payloads, no malware, "
    "no persistence/backdoors, no attacks on third-party systems. "
    "Use real tools available in the BlackArch/Arch repos or AUR "
    "(nmap, httpx, subfinder, ffuf, nuclei, katana, ss, find, journalctl, etc.). "
    "Use example.com or 10.0.0.0/8 lab addresses as placeholders."
)

USER_PROMPT_TMPL = (
    "Generate {n} distinct pentesting/hardening one-liners. "
    "Return ONLY a JSON array, no markdown fences. Each item must have keys: "
    '"title" (max 60 chars), "command" (a single shell line, max 150 chars), '
    '"explanation" (1-2 sentences), "tags" (array of 2-4 hashtags like '
    '#BlackArch #BugBounty #Linux #Infosec), "category" '
    "(recon|web|audit|hardening|networking). Avoid duplicates of: {seen}"
)


def load_json(path):
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    return []


def save_json(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def stream_completion(messages, max_tokens=8192):
    key = os.environ.get("NVIDIA_API_KEY")
    if not key:
        sys.exit("Set NVIDIA_API_KEY in the environment first.")
    headers = {
        "Authorization": f"Bearer {key}",
        "Accept": "text/event-stream",
        "Content-Type": "application/json",
    }
    payload = {
        "model": MODEL,
        "messages": messages,
        "max_tokens": max_tokens,
        "temperature": 0.7,
        "stream": True,
    }
    resp = requests.post(API_URL, headers=headers, json=payload,
                         stream=True, timeout=180)
    resp.raise_for_status()
    parts = []
    for line in resp.iter_lines():
        if not line:
            continue
        text = line.decode("utf-8")
        if not text.startswith("data:"):
            continue
        data = text[5:].strip()
        if data == "[DONE]":
            break
        chunk = json.loads(data)
        delta = chunk["choices"][0].get("delta", {})
        if delta.get("content"):
            parts.append(delta["content"])
    return "".join(parts)


def extract_items(raw):
    match = re.search(r"\[.*\]", raw, re.S)
    if not match:
        raise ValueError("Model did not return a JSON array:\n" + raw[:500])
    items = json.loads(match.group(0))
    required = {"title", "command", "explanation", "tags", "category"}
    return [i for i in items if required.issubset(i)]


def main():
    count = int(sys.argv[1]) if len(sys.argv) > 1 else 10
    queue = load_json(QUEUE_FILE)
    history = load_json(HISTORY_FILE)
    seen = {i["command"] for i in queue + history}
    recent = "; ".join(list(seen)[-30:]) or "nothing yet"
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": USER_PROMPT_TMPL.format(n=count, seen=recent)},
    ]
    raw = stream_completion(messages)
    fresh = [i for i in extract_items(raw) if i["command"] not in seen]
    queue.extend(fresh)
    save_json(QUEUE_FILE, queue)
    print(f"Queued {len(fresh)} new one-liners ({len(queue)} total in queue).")


if __name__ == "__main__":
    main()
