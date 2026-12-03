"""Synthesize an original, royalty-free 105 BPM practice groove. No samples used."""
from array import array
import math
from pathlib import Path
import random
import sys
import wave

ROOT = Path(__file__).resolve().parents[1]

def main():
    rate, bpm, duration = 44100, 105, 40
    samples = array("f", [0]) * (duration * rate)
    rng = random.Random(105)
    for step in range(int(duration * bpm / 30)):
        start = round((.25 + step * 30 / bpm) * rate)
        for i in range(min(round(.23 * rate), len(samples) - start)):
            t = i / rate
            value = .09 * rng.gauss(0, 1) * math.exp(-100 * t)
            if step % 4 == 0:
                value += .7 * math.sin(2 * math.pi * (48 * t + .75 * (1 - math.exp(-40 * t)))) * math.exp(-22 * t)
            elif step % 4 == 2:
                value += .3 * rng.gauss(0, 1) * math.exp(-28 * t)
            if step % 8 == 0:
                value += .12 * rng.gauss(0, 1) * math.exp(-12 * t)
            samples[start + i] += value
    pcm = array("h", (round(max(-.98, min(.98, value)) * 32767) for value in samples))
    if sys.byteorder != "little":
        pcm.byteswap()
    destination = ROOT / "demo" / "Practice Groove.wav"
    destination.parent.mkdir(exist_ok=True)
    with wave.open(str(destination), "wb") as out:
        out.setnchannels(1); out.setsampwidth(2); out.setframerate(rate); out.writeframes(pcm.tobytes())
    print(destination)

if __name__ == "__main__":
    main()
