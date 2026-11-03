---
name: film-cut
description: Turn any long real-estate video — pre-construction development film, resale/existing building tour, area or neighborhood film, single-listing video, or a buyer/investor talk — into a ~60-second cut for a landing page hero, ads or social. Keeps the original voice and music in whole sentences, lays the best shots over it, and adds an end card (e.g. "Limited Inventory Available", "Schedule a Private Tour") typeset to match the film's own titles. Use when someone shares a .mov/.mp4 and asks for a short version, a 1-minute cut, a hero video, a teaser, or "un corte de 1 minuto". / Corta cualquier video inmobiliario (pre-construcción, resale, zona, propiedad, comprador) a ~60 s guiado por la voz original, con tarjeta final.
---

# film-cut

Make a short cut that sounds like the original film, not a montage with chopped speech.
The **audio decides the edit**: pick whole spoken sentences (with their music bed), then choose picture to lay over them.

## Requirements (check first, install if missing)

```bash
brew install ffmpeg whisper-cpp
python3 -c "import PIL" || brew install python pillow   # Homebrew Python refuses pip --user
```

The first transcription downloads the whisper `small` model (~490 MB, multilingual) to `~/.cache/film-cut/`.
Scripts live next to this file in `scripts/`. Use `SKILL_DIR` for this skill's folder.
Put all work in a new folder per film, e.g. `film-work/<project>/`, never inside the source folder.

## Inputs to confirm with the user (one short message, only what's unknown)

- Master file path.
- Video type (see table below) — infer it from the film and the request; ask only if unclear.
- Target length (default 60 s; ±5 s is acceptable if a sentence needs it, say so).
- End card text, if any. Offer the type's suggestion; default: none.
- Whose voice leads (default: the main narrator who opens/closes the film).

## Video types — story arc and end card

| Type | Typical source | Arc for the cut (audio + picture) | Suggested end card |
|---|---|---|---|
| **Pre-construction** (new development) | Developer brand film, renders + lifestyle | Place/city hook → developer & vision → building exterior → interiors → amenities/service → closing tagline + logo | `Limited Inventory Available` · `Now Selling` · `Private Presentations by Appointment` |
| **Resale / existing building** | Building tour, drone, amenity walk-through | Arrival/exterior → lobby → a residence with view → amenities → neighborhood → building name | `Residences Available Now` · `Schedule a Private Tour` |
| **Area / neighborhood** | City/neighborhood film, drone, lifestyle | Skyline/water hook → streets & culture → dining/shopping → beaches/parks → "why live here" line | `Discover <Area>` · `Find Your Home in <Area>` |
| **Single property / listing** | Listing video, agent walk-through | Hero exterior/view → entry → living → kitchen → primary suite → outdoor/pool → address | `<Price> · <Beds>/<Baths>` (only if supplied) · `Schedule a Showing` |
| **Buyer-focused** (buyer guide, investor pitch, agent to camera) | Agent or expert talking to camera | Problem/opportunity → 2–3 key points → proof (numbers, results) → call to action | `Book a Free Consultation` · `Get the Buyer's Guide` |

Never invent prices, sizes, availability or numbers for the card — use only what the user gives you.
Use the film's own language for the card (English film → English card) unless the user asks otherwise; offer a second version in Spanish when the audience is bilingual.

## Audio mode — pick from the transcript

- **Voice-led** (narrator or agent speaks): default; the workflow below.
- **Interview-led** (several people, no narrator): pick 3–4 strong single sentences from different speakers and show each speaker on screen while they talk (picture synced to that audio), with b-roll between.
- **Music-only** (transcript empty or only `[MUSIC]`): one continuous audio segment of the target length — usually the film's ending (it resolves musically) or the opening; picture is a montage that follows the arc. Cut on the music's phrase changes when you can see them in the picture's cuts.

## Workflow

1. **Analyze**
   `python3 "$SKILL_DIR/scripts/analyze.py" "<master>" film-work/<project>`
   Produces `sheet_N.jpg` (6x6 contact sheets, one frame every 4 s; `sheets.txt` maps a cell to seconds), `cuts.txt` (hard cuts only), `transcript.tsv` (start/end/text).

2. **Read it.** View every contact sheet with Read. Read `transcript.tsv` in full. Identify:
   - the narrator's lines vs interviewees (the opening and closing voice is usually the narrator);
   - the hook (opening line about the city/place), the brand promise, one concrete luxury detail, and the closing line (usually ends in the tagline);
   - where the logo and tagline cards appear at the end (sample frames there: `ffmpeg -ss <t> -i master -frames:v 1 x.png`) and where the picture fades to black.

3. **Write the EDL** (`film-work/<project>/edl.json`):
   - `audio`: 3–5 segments of **whole sentences**. A segment starts at a line's start and ends at or before the next line's start (whisper times are ±0.2 s; never end inside a word). Read the stitched text aloud in your head — it must make sense as one paragraph. Prefer segments whose last words connect to the next segment's first words ("…enjoying a legendary lifestyle / and the famed butler service…").
   - Let the last audio segment run continuously through the film's own logo/tagline card and into the music tail, so the ending sounds composed.
   - `video`: shots of 2–4 s, chosen from the contact sheets to illustrate what is being said (city → building exterior → interiors → service/lifestyle → amenities → closing). Keep the original synced picture where it already matches (e.g. the opening). Avoid shots of other people talking while the narrator speaks. Stay 0.3 s away from a hard cut in `cuts.txt` to avoid single-frame flashes.
   - The sum of `video` durations + `end_card.dur` **must equal** the sum of `audio` durations (render.py refuses otherwise).
   - `end_card`: black card after the film's last picture fades out. Use `match` to measure the film's own title (e.g. the tagline) so size, colour and height are identical.

4. **Render** `python3 "$SKILL_DIR/scripts/render.py" film-work/<project>/edl.json`

5. **Verify** `python3 "$SKILL_DIR/scripts/verify.py" film-work/<project>/<output>.mp4`
   Read the transcript it prints: every sentence complete, no fragments, the paragraph reads naturally. View the `_sheet.jpg`: no flash frames, no wrong shots, end card legible. Fix the EDL and re-render until both are clean. You cannot hear the music: tell the user the splices are hard cuts with micro-fades and ask them to listen for jumps.

6. **Deliver** the MP4 (and the end-card PNG) to the user with: final duration, the transcript of what is heard, and any assumption (whose voice, what was dropped).

## EDL format

```json
{
  "master": "/abs/path/Film.mov",
  "output": "project-60s.mp4",
  "size": [1920, 1080],
  "fps": "24000/1001",
  "audio": [ {"in": 0.0, "dur": 18.4}, {"in": 72.05, "dur": 7.3} ],
  "video": [ {"in": 0.0, "dur": 18.4}, {"in": 168.5, "dur": 4.0} ],
  "end_card": {
    "text": "Limited Inventory Available",
    "dur": 3.5,
    "font": "cormorant-garamond",
    "match": {"at": 380.5, "text": "Your Tagline Here"}
  },
  "fade_in": 0.6, "video_fade_out": 1.0, "audio_fade_out": 2.0
}
```

- `fps` must be the master's `r_frame_rate` from `probe.json`.
- `end_card.font` is a Fontsource id (e.g. `cormorant-garamond`, `playfair-display`, `jost`); or pass `font_file`. Without `match`, set `size`, `color` `[r,g,b]` and optional `top` (y of the cap top). Use `\n` for two lines.
- `match.band` (fraction of height, default `[0.3, 0.7]`) and `match.threshold` (default 450, sum of RGB) tune title detection.
- `examples/waterfront-tower.json` is a real, approved EDL from a pre-construction film (6:30 → 65 s; names removed). `match.text` must be the tagline exactly as it appears in your film.

## Pitfalls already solved — don't reintroduce them

- Don't build ffmpeg commands in zsh loops (no word-splitting; `$s:end` triggers a modifier). The Python scripts avoid this.
- Homebrew ffmpeg has no `drawtext`: text is a Pillow PNG overlaid on a black card.
- Don't use `-ss/-t` input options for the audio segments; render.py uses `atrim` on one input so lengths are exact.
- Don't cut the master's mix in the middle of speech. If the user wants music only, ask the producer for the M&E stem instead.
- Never commit the master or renders to git (`*.mov`, `*.mp4`).
