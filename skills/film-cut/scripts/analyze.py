#!/usr/bin/env python3
"""Analyze a master film: probe, contact sheets with a time legend, hard cuts, and a timestamped transcript.

Usage: analyze.py <master> <workdir> [--step 4] [--lang auto]
Writes into <workdir>: probe.json, sheet_N.jpg + sheets.txt (cell -> seconds), cuts.txt, transcript.tsv
"""
import argparse, json, os, re, shutil, subprocess, sys, urllib.request

MODEL_URL = "https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-small.bin"
CACHE = os.path.expanduser("~/.cache/film-cut")


def run(cmd, **kw):
    return subprocess.run(cmd, check=True, capture_output=True, text=True, **kw)


def need(tool, hint):
    if not shutil.which(tool):
        sys.exit(f"missing '{tool}': {hint}")


def probe(master):
    out = run(["ffprobe", "-v", "error", "-show_entries",
               "format=duration:stream=codec_type,codec_name,width,height,r_frame_rate,channels",
               "-of", "json", master]).stdout
    return json.loads(out)


def sheets(master, work, step, duration):
    cols, rows = 6, 6
    per = cols * rows
    n = int(duration // step) + 1
    count = (n + per - 1) // per
    run(["ffmpeg", "-v", "error", "-y", "-i", master, "-vf",
         f"fps=1/{step},scale=300:-1,tile={cols}x{rows}", "-frames:v", str(count),
         os.path.join(work, "sheet_%d.jpg")])
    with open(os.path.join(work, "sheets.txt"), "w") as f:
        f.write(f"# cell (row, col) is 0-based; time = ((sheet-1)*{per} + row*{cols} + col) * {step}s\n")
        for s in range(1, count + 1):
            f.write(f"sheet_{s}.jpg: {(s - 1) * per * step:.0f}s .. {min(s * per * step, duration):.0f}s\n")
    return count


def cuts(master, work):
    p = subprocess.run(["ffmpeg", "-hide_banner", "-i", master, "-an", "-vf",
                        "scale=320:-1,select='gt(scene,0.3)',showinfo", "-f", "null", "-"],
                       capture_output=True, text=True)
    times = re.findall(r"pts_time:([0-9.]+)", p.stderr)
    with open(os.path.join(work, "cuts.txt"), "w") as f:
        f.write("\n".join(times) + "\n")
    return len(times)


def ensure_model():
    need("whisper-cli", "brew install whisper-cpp")
    os.makedirs(CACHE, exist_ok=True)
    model = os.path.join(CACHE, "ggml-small.bin")
    if not os.path.exists(model):
        print("downloading whisper model (~490 MB) to", model, file=sys.stderr)
        urllib.request.urlretrieve(MODEL_URL, model + ".part")
        os.rename(model + ".part", model)
    return model


def transcribe(master, work, lang):
    model = ensure_model()
    wav = os.path.join(work, "audio16k.wav")
    run(["ffmpeg", "-v", "error", "-y", "-i", master, "-vn", "-ac", "1", "-ar", "16000", wav])
    base = os.path.join(work, "transcript")
    run(["whisper-cli", "-m", model, "-f", wav, "-l", lang, "-osrt", "-of", base, "-np"])
    rows = []
    for block in open(base + ".srt").read().strip().split("\n\n"):
        lines = block.splitlines()
        if len(lines) < 3:
            continue
        a, b = [ts(x) for x in lines[1].split(" --> ")]
        rows.append((a, b, " ".join(lines[2:]).strip()))
    with open(os.path.join(work, "transcript.tsv"), "w") as f:
        f.write("start\tend\ttext\n")
        for a, b, t in rows:
            f.write(f"{a:.2f}\t{b:.2f}\t{t}\n")
    return len(rows)


def ts(s):
    h, m, rest = s.strip().replace(",", ".").split(":")
    return int(h) * 3600 + int(m) * 60 + float(rest)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("master")
    ap.add_argument("workdir")
    ap.add_argument("--step", type=float, default=4.0, help="seconds between contact-sheet frames")
    ap.add_argument("--lang", default="auto", help="whisper language: auto, en, es, ...")
    a = ap.parse_args()
    need("ffmpeg", "brew install ffmpeg")
    os.makedirs(a.workdir, exist_ok=True)
    info = probe(a.master)
    json.dump(info, open(os.path.join(a.workdir, "probe.json"), "w"), indent=2)
    duration = float(info["format"]["duration"])
    print(f"duration {duration:.1f}s")
    print(f"sheets {sheets(a.master, a.workdir, a.step, duration)} (see sheets.txt)")
    print(f"hard cuts {cuts(a.master, a.workdir)} (cuts.txt; dissolves are not detected)")
    print(f"transcript lines {transcribe(a.master, a.workdir, a.lang)} (transcript.tsv)")


if __name__ == "__main__":
    main()
