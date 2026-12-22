#!/usr/bin/env python3
"""Kontrola polarni zare na YouTube livestreamu (zdarma, OpenCV)."""
import os
import subprocess
import sys
import time

import cv2
import numpy as np
import requests

VIDEO_ID = "ccTVAhJU5lg"
STREAM_URL = f"https://www.youtube.com/live/{VIDEO_ID}"
THUMB_URLS = [
    f"https://i.ytimg.com/vi/{VIDEO_ID}/maxresdefault_live.jpg",
    f"https://i.ytimg.com/vi/{VIDEO_ID}/hqdefault_live.jpg",
]
STATE_FILE = "state/last_alert.txt"
FRAME_FILE = "frame.jpg"
COOLDOWN = 30 * 60

MAX_BRIGHTNESS = 160   # nad touto jasnosti je to den, nekontroluje se
GREEN_RATIO = 0.05     # podil zelenych pixelu, od ktereho posilame upozorneni


def grab_live_frame():
    """Opravdovy snimek z zivého videa. Vraci bytes, nebo None."""
    try:
        url = subprocess.check_output(
            ["yt-dlp", "-g", "-f", "best[height<=720]/best", STREAM_URL],
            text=True, timeout=90, stderr=subprocess.STDOUT,
        ).strip().splitlines()[-1]
        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-i", url,
             "-frames:v", "1", "-q:v", "3", FRAME_FILE],
            check=True, timeout=90,
        )
        with open(FRAME_FILE, "rb") as f:
            data = f.read()
        return data if len(data) > 5000 else None
    except subprocess.CalledProcessError as e:
        print("Zivy snimek selhal:", (e.output or str(e))[-400:])
    except Exception as e:
        print(f"Zivy snimek selhal: {e}")
    return None


def grab_thumbnail():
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

    frame = grab_live_frame()
    source = "zivy snimek"
    if frame is None:
        print("Pouzivam nahled streamu (zivy snimek se nepodaril).")
        frame = grab_thumbnail()
        source = "NAHLED streamu (muze byt stary)"
    if frame is None:
        sys.exit("Zadny snimek se nepodarilo ziskat.")
    print(f"Zdroj snimku: {source}")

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
            "Message": f"Zelena zabira {ratio:.1%} oblohy. Zdroj: {source}.",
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
