#!/usr/bin/env python3
"""Jednorázová kontrola polární záře na YouTube livestreamu (zdarma, OpenCV)."""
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

MAX_BRIGHTNESS = 160    # nad touto průměrnou jasností je to "den", nekontroluje se
COLOR_RATIO = 0.03     # podíl zelených/fialových pixelů, od kterého hlásíme záři


def get_frame():
    for url in THUMB_URLS:
        try:
            r = requests.get(url, timeout=30, headers={"User-Agent": "Mozilla/5.0"})
            if r.ok and len(r.content) > 5000:
                return r.content
        except requests.RequestException as e:
            print(f"Chyba stahování {url}: {e}")
    return None


def is_aurora(jpeg_bytes):
    img = cv2.imdecode(np.frombuffer(jpeg_bytes, np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        return False
    sky = img[: int(img.shape[0] * 0.6)]
    hsv = cv2.cvtColor(sky, cv2.COLOR_BGR2HSV)

    brightness = float(hsv[:, :, 2].mean())
    print(f"Jas snímku: {brightness:.0f}")
    if brightness > MAX_BRIGHTNESS:
        print("Je světlo, nekontroluji.")
        return False

    green = cv2.inRange(hsv, (40, 60, 60), (90, 255, 255))
    purple = cv2.inRange(hsv, (125, 50, 60), (165, 255, 255))
    ratio = (np.count_nonzero(green) + np.count_nonzero(purple)) / green.size
    print(f"Podíl barev záře: {ratio:.2%}")
    return ratio > COLOR_RATIO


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

    if is_aurora(frame) and time.time() - last_alert_time() > COOLDOWN:
        requests.post(
            f"https://ntfy.sh/{topic}",
            data="Na sledovaném streamu je možná vidět polární záře!".encode("utf-8"),
            headers={"Title": "Polární záře?", "Priority": "high",
                     "Tags": "sparkles", "Click": STREAM_URL},
            timeout=15,
        )
        os.makedirs("state", exist_ok=True)
        with open(STATE_FILE, "w") as f:
            f.write(str(time.time()))
        print("Upozornění odesláno.")


if __name__ == "__main__":
    main()
