#!/usr/bin/env python3
"""Render a voice-led cut from an EDL JSON. See SKILL.md for the EDL format.

Usage: render.py <edl.json>
Audio comes from whole spoken segments of the master (atrim on one input); picture comes from
independent video segments laid over it. Total picture (+ end card) must equal total audio.
"""
import json, os, subprocess, sys, tempfile, urllib.request

CACHE = os.path.expanduser("~/.cache/film-cut")
FONT_URL = "https://cdn.jsdelivr.net/fontsource/fonts/{id}@latest/latin-{weight}-normal.ttf"


def font_path(cfg):
    if cfg.get("font_file"):
        return cfg["font_file"]
    fid, weight = cfg.get("font", "cormorant-garamond"), cfg.get("weight", 400)
    os.makedirs(CACHE, exist_ok=True)
    p = os.path.join(CACHE, f"{fid}-{weight}.ttf")
    if not os.path.exists(p):
        urllib.request.urlretrieve(FONT_URL.format(id=fid, weight=weight), p)
    return p


def match_title(master, card, fp, w, h):
    """Measure a title already burned into the master so the end card uses the same size, colour and height."""
    from PIL import Image, ImageFont
    m = card["match"]
    with tempfile.TemporaryDirectory() as d:
        frame = os.path.join(d, "f.png")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(m["at"]), "-i", master,
                        "-frames:v", "1", "-vf", f"scale={w}:{h}", frame], check=True)
        im = Image.open(frame).convert("RGB")
    thr = m.get("threshold", 450)
    y0, y1 = int(h * m.get("band", [0.3, 0.7])[0]), int(h * m.get("band", [0.3, 0.7])[1])
    px = [(x, y) for y in range(y0, y1) for x in range(w) if sum(im.getpixel((x, y))) > thr]
    if not px:
        sys.exit(f"match: no title pixels found at {m['at']}s; adjust 'at', 'band' or 'threshold'")
    xs, ys = [p[0] for p in px], [p[1] for p in px]
    width = max(xs) - min(xs)
    size = 20
    while True:
        b = ImageFont.truetype(fp, size).getbbox(m["text"])
        if b[2] - b[0] >= width:
            break
        size += 1
    cols = [im.getpixel(p) for p in px[::10]]
    color = [sum(c[i] for c in cols) // len(cols) for i in range(3)]
    print(f"matched title: size {size}px, colour {color}, top y {min(ys)}")
    return size, color, min(ys)


def make_card(master, card, w, h, out):
    from PIL import Image, ImageDraw, ImageFont
    fp = font_path(card)
    size, color, top = card.get("size", 90), card.get("color", [242, 240, 238]), card.get("top")
    if card.get("match"):
        size, color, top = match_title(master, card, fp, w, h)
    f = ImageFont.truetype(fp, size)
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    lines = card["text"].split("\n")
    lh = int(size * 1.25)
    y = top if top is not None else (h - lh * len(lines)) // 2
    for line in lines:
        b = f.getbbox(line)
        d.text(((w - (b[2] - b[0])) // 2 - b[0], y - b[1]), line, font=f, fill=tuple(color) + (255,))
        y += lh
    im.save(out)


def main():
    edl_path = sys.argv[1]
    e = json.load(open(edl_path))
    base = os.path.dirname(os.path.abspath(edl_path))
    master, out = e["master"], os.path.join(base, e.get("output", "cut.mp4"))
    w, h = e.get("size", [1920, 1080])
    fps = e.get("fps", "24000/1001")
    card = e.get("end_card")
    vtot = sum(s["dur"] for s in e["video"]) + (card["dur"] if card else 0)
    atot = sum(s["dur"] for s in e["audio"])
    if abs(vtot - atot) > 0.05:
        sys.exit(f"picture {vtot:.2f}s != audio {atot:.2f}s; fix the EDL so they match")

    args, fc, labels = [], [], []
    for i, s in enumerate(e["video"]):
        args += ["-ss", str(s["in"]), "-t", str(s["dur"]), "-i", master]
        fc.append(f"[{i}:v]scale={w}:{h},setsar=1,fps={fps}[v{i}]")
        labels.append(f"[v{i}]")
    n = len(e["video"])
    args += ["-i", master]
    ai = n
    if card:
        png = os.path.join(base, card.get("png", "end-card.png"))
        make_card(master, card, w, h, png)
        args += ["-loop", "1", "-t", str(card["dur"]), "-i", png]
        fc.append(f"color=c=black:s={w}x{h}:r={fps}:d={card['dur']}[bk]")
        fc.append(f"[{n + 1}:v]format=rgba,fade=t=in:st={card.get('fade_in_at', 0.4)}:d={card.get('fade_in', 0.9)}:alpha=1[txt]")
        fc.append("[bk][txt]overlay=0:0:shortest=1,setsar=1,format=yuv420p[vcard]")
        labels.append("[vcard]")
    alabels = []
    for k, s in enumerate(e["audio"]):
        a, d = s["in"], s["dur"]
        fc.append(f"[{ai}:a]atrim=start={a}:end={a + d},asetpts=PTS-STARTPTS,"
                  f"afade=t=in:d=0.04,afade=t=out:st={d - 0.06:.3f}:d=0.06[a{k}]")
        alabels.append(f"[a{k}]")
    vfo, afo = e.get("video_fade_out", 1.0), e.get("audio_fade_out", 2.0)
    fc.append(f"{''.join(labels)}concat=n={len(labels)}:v=1:a=0,"
              f"fade=t=in:st=0:d={e.get('fade_in', 0.6)},fade=t=out:st={atot - vfo:.3f}:d={vfo}[vo]")
    fc.append(f"{''.join(alabels)}concat=n={len(alabels)}:v=0:a=1,"
              f"afade=t=in:d=0.4,afade=t=out:st={atot - afo:.3f}:d={afo}[ao]")
    cmd = ["ffmpeg", "-v", "error", "-y", *args, "-filter_complex", ";".join(fc),
           "-map", "[vo]", "-map", "[ao]", "-t", f"{atot:.3f}",
           "-c:v", "libx264", "-preset", "slow", "-crf", str(e.get("crf", 20)), "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", out]
    subprocess.run(cmd, check=True)
    print(f"wrote {out} ({atot:.1f}s)")


if __name__ == "__main__":
    main()
