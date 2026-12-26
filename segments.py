#!/usr/bin/env python3
"""Đọc từng đoạn văn (mỗi dòng một file) bằng một giọng SaydiVoice bất kỳ."""
import json, os, time
from pathlib import Path
import requests
from make_video import ENDPOINT, ffprobe_duration

def speak(text, voice):
    fmt = "wav"
    for attempt in range(8):
        r = requests.post(ENDPOINT, headers={"Authorization": f"Bearer {os.environ['SAYDI_API_KEY']}"}, timeout=240,
                          json={"model": "tts-1", "voice": voice, "input": text, "response_format": fmt})
        if r.status_code == 429 or r.status_code >= 500:
            try: wait = float(r.headers.get("Retry-After", "10"))
            except ValueError: wait = 10
            time.sleep(min(65, max(3, wait))); continue
        if not r.ok and fmt == "wav":
            fmt = "mp3"; continue
        if not r.ok:
            raise SystemExit(f"SaydiVoice {r.status_code}: {r.text[:300]}")
        got = r.headers.get("X-OV-Voice", "")
        if got and got != voice:
            raise SystemExit(f"Voice mismatch: {got}")
        ctype = r.headers.get("Content-Type", "").lower()
        if "audio/" not in ctype:
            raise SystemExit(f"Expected audio, got {ctype}")
        return r.content, "wav" if r.content[:4] == b"RIFF" else "mp3", r.headers.get("X-OV-Chars", "?")
    raise SystemExit("Rate limited")

voice = os.environ["VOICE_ID"]; out = Path("output"); out.mkdir(exist_ok=True); info = []
for i, line in enumerate([l.strip() for l in os.environ["NARRATION"].splitlines() if l.strip()], 1):
    data, ext, chars = speak(line, voice); p = out / f"{i:02}.{ext}"; p.write_bytes(data)
    info.append({"file": p.name, "text": line, "duration": round(ffprobe_duration(p), 3), "charged": chars}); print(info[-1])
(out / "segments.json").write_text(json.dumps({"voice": voice, "segments": info}, ensure_ascii=False, indent=1), encoding="utf-8")
