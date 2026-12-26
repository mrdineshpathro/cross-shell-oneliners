"""Pop one one-liner from queue.json and post it to Telegram and/or X.

Env vars:
  TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID (e.g. @yourchannel)
  X_API_KEY, X_API_SECRET, X_ACCESS_TOKEN, X_ACCESS_SECRET  (optional)
"""
import html
import json
import os
from datetime import datetime, timezone

import requests

BASE = os.path.dirname(__file__)
QUEUE_FILE = os.path.join(BASE, "queue.json")
HISTORY_FILE = os.path.join(BASE, "history.json")
DISCLAIMER = "For authorized testing / lab use only."


def load_json(path):
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    return []


def save_json(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def telegram_text(item):
    tags = " ".join(item["tags"])
    return (
        f"🐧 <b>{html.escape(item['title'])}</b>\n\n"
        f"<pre>{html.escape(item['command'])}</pre>\n\n"
        f"{html.escape(item['explanation'])}\n\n"
        f"⚠️ {DISCLAIMER}\n{html.escape(tags)}"
    )


def x_text(item):
    tags = " ".join(item["tags"][:3])
    body = f"🐧 {item['title']}\n\n{item['command']}\n\n{tags}"
    if len(body) <= 280:
        return body
    # Trim the title first, then hashtags, to keep the command intact.
    body = f"🐧 {item['command']}\n\n{tags}"
    if len(body) <= 280:
        return body
    return f"🐧 {item['command'][:250]}\n\n#Pentest #Linux"


def post_telegram(item):
    token = os.environ.get("TELEGRAM_BOT_TOKEN")
    chat = os.environ.get("TELEGRAM_CHAT_ID")
    if not token or not chat:
        print("Telegram not configured, skipping.")
        return False
    resp = requests.post(
        f"https://api.telegram.org/bot{token}/sendMessage",
        json={"chat_id": chat, "text": telegram_text(item),
              "parse_mode": "HTML", "disable_web_page_preview": True},
        timeout=30,
    )
    resp.raise_for_status()
    print("Posted to Telegram.")
    return True


def post_x(item):
    if not os.environ.get("X_API_KEY"):
        print("X not configured, skipping.")
        return False
    import tweepy
    client = tweepy.Client(
        consumer_key=os.environ["X_API_KEY"],
        consumer_secret=os.environ["X_API_SECRET"],
        access_token=os.environ["X_ACCESS_TOKEN"],
        access_token_secret=os.environ["X_ACCESS_SECRET"],
    )
    client.create_tweet(text=x_text(item))
    print("Posted to X.")
    return True


def main():
    queue = load_json(QUEUE_FILE)
    if not queue:
        print("Queue empty. Run: python generate.py 10")
        return
    item = queue.pop(0)
    posted_tg = post_telegram(item)
    posted_x = post_x(item)
    item["posted_at"] = datetime.now(timezone.utc).isoformat()
    item["posted_to"] = [p for p, ok in
                         (("telegram", posted_tg), ("x", posted_x)) if ok]
    history = load_json(HISTORY_FILE)
    history.append(item)
    save_json(HISTORY_FILE, history)
    save_json(QUEUE_FILE, queue)
    print(f"Remaining in queue: {len(queue)}")


if __name__ == "__main__":
    main()
