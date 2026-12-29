#!/usr/bin/env python3
"""Đọc từng đoạn văn (mỗi dòng một file) bằng một giọng SaydiVoice bất kỳ."""
import json, os, time
from pathlib import Path
import requests
from make_video import ENDPOINT, ffprobe_duration

def list_voices():
    r = requests.get("https://voice.saydi.ai/api/samples", params={"lang": "vi"}, timeout=30,
                     headers={"Authorization": f"Bearer {os.environ['SAYDI_API_KEY']}"})
    return r.json() if r.ok else []

def speak(text, voice, speed=1.0):
    fmt = "wav"
    for attempt in range(8):
        r = requests.post(ENDPOINT, headers={"Authorization": f"Bearer {os.environ['SAYDI_API_KEY']}"}, timeout=240,
                          json={"model": os.getenv("TTS_MODEL", "tts-1-hd"), "voice": voice, "input": text, "response_format": fmt, "speed": speed})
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
    # Mỗi dòng có thể mở đầu bằng "tốc độ|" hoặc "tốc độ|voice_id|", ví dụ "0.85|Nội dung".
    parts = line.split("|"); speed = float(parts[0]) if len(parts) > 1 else 1.0
    v = parts[1] if len(parts) > 2 else voice; line = parts[-1].strip()
    data, ext, chars = speak(line, v, speed); p = out / f"{i:03}.{ext}"; p.write_bytes(data)
    info.append({"file": p.name, "text": line, "voice": v, "speed": speed, "duration": round(ffprobe_duration(p), 3), "charged": chars}); print(info[-1])
(out / "voices.json").write_text(json.dumps(list_voices(), ensure_ascii=False, indent=1), encoding="utf-8")
(out / "segments.json").write_text(json.dumps({"voice": voice, "segments": info}, ensure_ascii=False, indent=1), encoding="utf-8")
