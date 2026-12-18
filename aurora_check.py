#!/usr/bin/env python3
"""Jednorazova kontrola polarni zare na YouTube livestreamu (zdarma, OpenCV)."""
import os
import sys
import time

import cv2
import numpy as np
import requests

VIDEO_ID = "ccTVAhJU5lg"
THUMB_URLS = [
    f"https://i.ytimg.com/vi/{VIDEO_ID}/maxresdefault_live.jpg",
    f"https://i.ytimg.com/vi/{VIDEO_ID}/hqdefault_live.jpg",
]
STREAM_URL = f"https://www.youtube.com/live/{VIDEO_ID}"
STATE_FILE = "state/last_alert.txt"
COOLDOWN = 30 * 60

MAX_BRIGHTNESS = 160   # nad touto prumernou jasnosti je to den, nekontroluje se
GREEN_RATIO = 0.005    # podil zelenych pixelu, od ktereho posilame upozorneni


def get_frame():
    for url in THUMB_URLS:
        try:
            r = requests.get(url, timeout=30, headers={"User-Agent": "Mozilla/5.0"})
            if r.ok and len(r.content) > 5000:
                return r.content
        except requests.RequestException as e:
            print(f"Chyba stahovani {url}: {e}")
    return None


def green_ratio(jpeg_bytes):
    img = cv2.imdecode(np.frombuffer(jpeg_bytes, np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        return None
    sky = img[: int(img.shape[0] * 0.6)]
    hsv = cv2.cvtColor(sky, cv2.COLOR_BGR2HSV)

    brightness = float(hsv[:, :, 2].mean())
    print(f"Jas snimku: {brightness:.0f}")
    if brightness > MAX_BRIGHTNESS:
        print("Je svetlo, nekontroluji.")
        return None

    green = cv2.inRange(hsv, (40, 60, 60), (90, 255, 255))
    ratio = np.count_nonzero(green) / green.size
    print(f"Podil zelene: {ratio:.2%}")
    return ratio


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
        sys.exit("Snimek se nepodarilo ziskat.")

    ratio = green_ratio(frame)
    if ratio is None or ratio <= GREEN_RATIO:
        return
    if time.time() - last_alert_time() <= COOLDOWN:
        print("Cekam na konec pauzy mezi upozornenimi.")
        return

    requests.put(
        f"https://ntfy.sh/{topic}",
        data=frame,
        headers={
            "Filename": "snimek.jpg",
            "Title": "Zelena na obloze!",
            "Message": f"Zelena barva zabira {ratio:.1%} oblohy. Mozna polarni zare.",
            "Priority": "high",
            "Tags": "sparkles",
            "Click": STREAM_URL,
        },
        timeout=30,
    )
    os.makedirs("state", exist_ok=True)
    with open(STATE_FILE, "w") as f:
        f.write(str(time.time()))
    print("Upozorneni odeslano.")


if __name__ == "__main__":
    main()
