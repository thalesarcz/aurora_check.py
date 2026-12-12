#!/usr/bin/env python3
"""Jednorázová kontrola polární záře na YouTube livestreamu (pro GitHub Actions)."""
import base64
import os
import sys
import time

import anthropic
import requests

VIDEO_ID = "ccTVAhJU5lg"
THUMB_URLS = [
    f"https://i.ytimg.com/vi/{VIDEO_ID}/maxresdefault_live.jpg",
    f"https://i.ytimg.com/vi/{VIDEO_ID}/hqdefault_live.jpg",
]
STREAM_URL = f"https://www.youtube.com/live/{VIDEO_ID}"
STATE_FILE = "state/last_alert.txt"
COOLDOWN = 30 * 60
MODEL = "claude-haiku-5-5"

PROMPT = (
    "Toto je snímek z živého webkamerového přenosu noční oblohy. "
    "Je na něm viditelná polární záře (zelené, růžové či fialové "
    "světlé pásy, oblouky nebo závoje na obloze)? Nepleť si ji s "
    "mraky, světly města, měsícem ani odlesky v objektivu. "
    "Odpověz jen jedním slovem: ANO, NE, nebo NEJISTE."
)


def get_frame():
    for url in THUMB_URLS:
        try:
            r = requests.get(url, timeout=30, headers={"User-Agent": "Mozilla/5.0"})
            if r.ok and len(r.content) > 5000:
                return r.content
        except requests.RequestException as e:
            print(f"Chyba stahování {url}: {e}")
    return None


def last_alert_time():
    try:
        with open(STATE_FILE) as f:
            return float(f.read().strip())
    except Exception:
        return 0.0


def main():
    topic = os.environ["NTFY_TOPIC"]
    frame = get_frame()
    if not frame:
        sys.exit("Snímek se nepodařilo získat.")

    client = anthropic.Anthropic()
    msg = client.messages.create(
        model=MODEL,
        max_tokens=10,
        messages=[{
            "role": "user",
            "content": [
                {"type": "image", "source": {
                    "type": "base64", "media_type": "image/jpeg",
                    "data": base64.standard_b64encode(frame).decode()}},
                {"type": "text", "text": PROMPT},
            ],
        }],
    )
    answer = msg.content[0].text.strip().upper()
    print(f"Claude: {answer}")

    if answer.startswith("ANO") and time.time() - last_alert_time() > COOLDOWN:
        requests.post(
            f"https://ntfy.sh/{topic}",
            data="Na sledovaném streamu je vidět polární záře!".encode("utf-8"),
            headers={"Title": "Polární záře!", "Priority": "high",
                     "Tags": "sparkles", "Click": STREAM_URL},
            timeout=15,
        )
        os.makedirs("state", exist_ok=True)
        with open(STATE_FILE, "w") as f:
            f.write(str(time.time()))
        print("Upozornění odesláno.")


if __name__ == "__main__":
    main()
