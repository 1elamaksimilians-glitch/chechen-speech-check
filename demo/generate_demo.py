"""Create an original, non-speech smoke-test dataset. No external files required."""
from pathlib import Path
import json
import math
import struct
import wave

ROOT = Path(__file__).resolve().parent
ITEMS = [
    ('01', 'Demo: \u04cf\u0430 / \u04cf\u0431', '\u04cf\u0431'),
    ('02', 'fixture, dummy text', 'fixture'),
    ('03', '\U0001f9ea \u04c0 - fixture', '\u04c0'),
]
def tone(path, frequency):
    rate = 16000
    n = rate // 2
    fade = rate // 50
    frames = bytearray()
    for i in range(n):
        envelope = min(1.0, i / fade, (n - 1 - i) / fade)
        sample = round(3000 * envelope * math.sin(2 * math.pi * frequency * i / rate))
        frames.extend(struct.pack("<h", sample))
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(frames)
def main():
    items = []
    for i, (id_, text, target) in enumerate(ITEMS):
        a, b = f"a_{id_}.wav", f"b_{id_}.wav"
        tone(ROOT / a, 300 + 50 * i)
        tone(ROOT / b, 470 + 50 * i)
        start = text.index(target)
        items.append({"id": id_, "text": text, "target_start": start,
                      "target_end": start + len(target), "audio_a": a, "audio_b": b})
    (ROOT / "manifest.json").write_text(json.dumps({"schema_version": 1, "items": items},
        ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("Created 3 synthetic non-speech A/B pairs (not linguistic evidence).")
if __name__ == "__main__":
    main()
