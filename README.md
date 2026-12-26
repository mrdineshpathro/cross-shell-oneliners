# Pentest One-Liner Bot — Linux / Arch / BlackArch

Daily one-liner content pipeline: **AI generation → queue → Telegram channel + X.com**, 10 posts/day.

> ⚠️ SECURITY: The NVIDIA key you pasted in chat is compromised. Revoke it at
> https://build.nvidia.com and create a new one. Keys live ONLY in environment
> variables / a local `.env` — never in code, never sent to Telegram or X.
> Only the generated posts are published.

> ⚠️ LEGAL: All content is framed for authorized pentesting, CTFs, labs and
> hardening your own machines. Keep the disclaimer in every post.

---

## 1. Plan (phases)

| Phase | What | Output |
|-------|------|--------|
| 1. Setup | Rotate NVIDIA key; create Telegram bot (@BotFather) + channel; X developer account (Free tier) | credentials in `.env` |
| 2. Generate | `generate.py` calls NVIDIA integrate API (Kimi or any chat model), returns JSON one-liners, dedupes vs history | `queue.json` |
| 3. Curate (recommended) | Eyeball the queue before publishing; AI can produce wrong flags | edited `queue.json` |
| 4. Publish | `post.py` pops 1 item → Telegram (HTML `<pre>` code block) + X (≤280 chars) | posts live, item → `history.json` |
| 5. Schedule | cron fires `post.py` 10×/day, `generate.py` weekly | autopilot |
| 6. Grow | Track engagement in `history.json`; add categories (recon/web/audit/hardening); weekly "top 10" thread on X | audience |

### Platform limits to know
- **X Free API tier**: ~500 posts/month per app, ~17 posts/24h per user.
  10/day = ~300/month → fits. Paid Basic tier if you scale up.
- **Telegram Bot API**: bot must be **admin** of your channel; ~30 msgs/sec
  global, ~20 msgs/min per group/channel — 10/day is trivial.
- **NVIDIA integrate API**: rate limits per model; generate in one weekly
  batch (70 items) instead of calling per post.

---

## 2. Setup on Arch / BlackArch

```bash
sudo pacman -S python python-pip cronie
cd pentest-oneliner-bot
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env    # fill in your NEW keys, then:
set -a; source .env; set +a
sudo systemctl enable --now cronie
crontab crontab.example
```

Telegram: @BotFather → `/newbot` → token; create channel; add bot as admin;
`TELEGRAM_CHAT_ID=@yourchannel`.

X: developer.x.com → new project/app → "Read and Write" permissions →
generate API key/secret + access token/secret (4 values).

Test manually:
```bash
python generate.py 10   # fill the queue
python post.py          # publish one to both platforms
```

---

## 3. X.com copy-paste format (10 posts/day)

Template (≤280 chars, command on its own lines, 2–3 hashtags max):

```
🐧 <short title>

<one-liner command>

#BlackArch #BugBounty #Linux
```

Post slots (local time): 08:00, 09:30, 11:00, 12:30, 14:00, 15:30, 17:00,
18:30, 20:00, 21:30 — spread across timezones, avoids spam flags.

### Day 1 — 10 ready-to-paste posts (authorized/lab use only)

1.
```
🐧 Subdomain recon in one line

subfinder -d example.com -silent | httpx -silent -title

#BlackArch #BugBounty #Linux
```
2.
```
🐧 Full TCP port sweep, fast

nmap -p- --min-rate 1000 -sV 10.0.0.5

#Pentest #Nmap #Infosec
```
3.
```
🐧 Web content discovery with ffuf

ffuf -u https://example.com/FUZZ -w /usr/share/seclists/Discovery/Web-Content/common.txt -mc 200,301

#BugBounty #FFUF #BlackArch
```
4.
```
🐧 Find SUID binaries (priv-esc audit)

find / -perm -4000 -type f 2>/dev/null

#Linux #PrivEsc #Hardening
```
5.
```
🐧 World-writable files audit

find / -xdev -type f -perm -0002 2>/dev/null

#Linux #Hardening #SysAdmin
```
6.
```
🐧 What's listening on my box?

ss -tulpn

#Linux #ArchLinux #BlueTeam
```
7.
```
🐧 Failed SSH logins at a glance

journalctl -u sshd --since today | grep -i failed

#ArchLinux #BlueTeam #SSH
```
8.
```
🐧 High/critical template scan (own assets!)

nuclei -u https://example.com -severity high,critical

#Nuclei #BugBounty #Pentest
```
9.
```
🐧 Crawl + collect JS endpoints

katana -u https://example.com -silent | grep -E '\.js$'

#BugBounty #Recon #BlackArch
```
10.
```
🐧 Check TLS cert expiry in one line

echo | openssl s_client -connect example.com:443 2>/dev/null | openssl x509 -noout -dates

#TLS #Linux #Infosec
```

Telegram version of the same post (bot sends this automatically):
title in bold, command in a `<pre>` block (tap-to-copy on mobile),
1–2 sentence explanation, disclaimer, hashtags.

---

## 4. Your AI snippet — what was wrong & the fix

Problems in the code you pasted:
1. **Hardcoded API key** → leaked. Use `os.environ["NVIDIA_API_KEY"]`.
2. **Vision payload for a text task** — the `image_url` block is from the
   phi-3.5-vision example. For one-liner generation send plain text only.
3. **Model mismatch** — `moonshotai/kimi-k3.1-pro` may not exist on the
   catalog; check https://build.nvidia.com for the exact ID (e.g.
   `moonshotai/kimi-k2-instruct`). `reasoning_effort`/`seed` are only
   accepted by some models — drop them unless the model card lists them.
4. **Raw SSE printing** — `print(line)` shows `data: {...}` frames. Parse
   them and join `choices[0].delta.content` (done in `generate.py`).

Minimal fixed text-only version:

```python
import json, os, requests

resp = requests.post(
    "https://integrate.api.nvidia.com/v1/chat/completions",
    headers={"Authorization": f"Bearer {os.environ['NVIDIA_API_KEY']}",
             "Accept": "text/event-stream"},
    json={"model": os.environ.get("NVIDIA_MODEL", "moonshotai/kimi-k2-instruct"),
          "messages": [{"role": "user",
                        "content": "Give me 10 BlackArch recon one-liners for authorized testing."}],
          "max_tokens": 4096, "stream": True},
    stream=True, timeout=180)
resp.raise_for_status()
for line in resp.iter_lines():
    if not line:
        continue
    s = line.decode("utf-8")
    if s.startswith("data:") and s[5:].strip() != "[DONE]":
        delta = json.loads(s[5:])["choices"][0].get("delta", {})
        print(delta.get("content", ""), end="", flush=True)
```

`generate.py` in this folder is the production version (JSON output,
dedupe, queue).

---

## 5. Files

- `generate.py` — AI batch generation → `queue.json`
- `post.py` — publish one item to Telegram + X → `history.json`
- `requirements.txt`, `.env.example`, `crontab.example`
- Runtime state: `queue.json`, `history.json` (created on first run)

Note: scripts were not executed end-to-end here (no credentials provided);
test with `python generate.py 3` then `python post.py` after setup.
