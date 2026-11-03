#!/usr/bin/env python3
"""Check a rendered cut: stream durations, a contact sheet, and a transcript of what is actually heard.

Usage: verify.py <cut.mp4> [--lang auto]
"""
import argparse, json, os, subprocess

from analyze import ensure_model


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cut")
    ap.add_argument("--lang", default="auto")
    a = ap.parse_args()
    base = os.path.splitext(a.cut)[0]
    info = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,duration",
                                      "-of", "json", a.cut], check=True, capture_output=True, text=True).stdout)
    for s in info["streams"]:
        print(f"{s['codec_type']}: {float(s['duration']):.2f}s")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", a.cut, "-vf", "fps=1/2.5,scale=300:-1,tile=6x5",
                    "-frames:v", "1", base + "_sheet.jpg"], check=True)
    print("contact sheet:", base + "_sheet.jpg")
    wav = base + "_16k.wav"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", a.cut, "-vn", "-ac", "1", "-ar", "16000", wav], check=True)
    out = subprocess.run(["whisper-cli", "-m", ensure_model(), "-f", wav, "-l", a.lang, "-np"],
                         check=True, capture_output=True, text=True).stdout
    os.remove(wav)
    print("heard:")
    print(out.strip())


if __name__ == "__main__":
    main()
