# -*- coding: utf-8 -*-
"""
merge_sounds.py

Merges a batch of sound files from a folder into a single audio file,
inserting silence of a configurable duration between them, and saves a
list of objects with each track's name, start time and end time in the
merged track.

The JSON format matches the SoundManager schema from the starfall script:
    {
        "url": "...",
        "items": {
            "tone_1": {"Start": 0.0, "End": 0.65},
            "tone_2": {"Start": 0.7, "End": 1.45},
            ...
        }
    }

Item keys are track names (strings), just like in Lua tables.
Optionally, the same list can be exported as a Lua table (--lua).

Dependencies:
    pip install pydub
    + ffmpeg in PATH (required for mp3/ogg and other formats; wav works without it)
    + optionally: pip install imageio-ffmpeg (bundled ffmpeg, used if ffmpeg is not in PATH)

Usage:
    python merge_sounds.py --input ./sounds --output merged.mp3 --gap 1.0
"""

import argparse
import json
import sys
from pathlib import Path

try:
    from pydub import AudioSegment
except ImportError:
    sys.exit("pydub is not installed. Install it with: pip install pydub")

# If ffmpeg is not in PATH, fall back to the binary bundled with
# imageio-ffmpeg (pip install imageio-ffmpeg). That package does not ship
# ffprobe, while pydub always calls it to detect bit depth — so we patch
# mediainfo_json to make pydub use the default pcm_s16le decoding instead.
try:
    import imageio_ffmpeg
    AudioSegment.converter = imageio_ffmpeg.get_ffmpeg_exe()
    import pydub.audio_segment
    pydub.audio_segment.mediainfo_json = lambda *a, **kw: None
except ImportError:
    pass

# ------------------------- Default settings -------------------------

INPUT_DIR = "./sounds"        # folder with source sounds
OUTPUT_AUDIO = "./merged.mp3" # final merged audio file
OUTPUT_JSON = "./merged.json" # file with the list of objects
GAP_SECONDS = 0.5             # duration of silence between sounds
OUTPUT_FORMAT = "mp3"         # format of the final file (mp3, wav, ogg...)
AUDIO_EXTS = {".wav", ".mp3", ".ogg", ".flac", ".m4a", ".aac", ".wma"}


def load_sounds(input_dir: Path, exclude=None, skip_files=None):
    """Loads all audio files from a folder, sorted by name.

    exclude   - file names (case-insensitive) to skip.
    skip_files - paths that must never be used as input (e.g. the output file).
    """
    exclude = {e.lower() for e in (exclude or [])}
    skip = {Path(p).resolve() for p in (skip_files or [])}
    files = sorted(
        p for p in input_dir.iterdir()
        if p.is_file() and p.suffix.lower() in AUDIO_EXTS
        and p.name.lower() not in exclude and p.resolve() not in skip
    )
    if not files:
        sys.exit(f"No audio files {AUDIO_EXTS} found in {input_dir}")

    sounds = []
    for path in files:
        try:
            # Pass the format explicitly so pydub does not call ffprobe
            # (which is not bundled with imageio-ffmpeg).
            seg = AudioSegment.from_file(path, format=path.suffix.lower().lstrip("."))
        except Exception as e:
            print(f"  [!] Skipped {path.name}: {e}")
            continue
        sounds.append((path.stem, seg))
        print(f"  [+] {path.name}: {len(seg) / 1000:.2f} s")
    if not sounds:
        sys.exit("Failed to load any sounds.")
    return sounds


def merge(sounds, gap_seconds: float):
    """
    Concatenates the sounds, inserting `gap_seconds` of silence between them.

    Returns:
        merged - the resulting AudioSegment
        items  - dict for JSON/Lua: {"track_name": {"Start": ..., "End": ...}, ...}
    """
    gap = AudioSegment.silent(duration=int(gap_seconds * 1000))
    merged = AudioSegment.empty()
    items = {}

    for name, seg in sounds:
        start = len(merged) / 1000.0
        merged += seg
        end = len(merged) / 1000.0
        # Key is the track name; on duplicates append a _2, _3... suffix.
        key = name
        n = 2
        while key in items:
            key = f"{name}_{n}"
            n += 1
        items[key] = {
            "Start": round(start, 3),
            "End": round(end, 3),
        }
        # Silence between sounds (none after the last one).
        if len(items) < len(sounds):
            merged += gap

    return merged, items


def main():
    parser = argparse.ArgumentParser(
        description="Merge sounds into one file + JSON/Lua list with timings"
    )
    parser.add_argument("--input", "-i", default=INPUT_DIR, help="folder with source sounds")
    parser.add_argument("--output", "-o", default=OUTPUT_AUDIO, help="path to the final audio file")
    parser.add_argument("--json", "-j", default=OUTPUT_JSON, help="path to the JSON file with the list of objects")
    parser.add_argument("--gap", "-g", type=float, default=GAP_SECONDS,
                        help="silence between sounds in seconds (default: %(default)s)")
    parser.add_argument("--format", "-f", default=OUTPUT_FORMAT,
                        help="format of the final file: mp3/wav/ogg (default: %(default)s)")
    parser.add_argument("--exclude", "-e", nargs="*", default=[],
                        help="file names to exclude")
    parser.add_argument("--lua", default=None,
                        help="optional: path to a .lua file with the list as a Lua table")
    args = parser.parse_args()

    input_dir = Path(args.input)
    if not input_dir.is_dir():
        sys.exit(f"Folder not found: {input_dir}")

    print(f"Looking for sounds in {input_dir} ...")
    sounds = load_sounds(input_dir, exclude=args.exclude, skip_files=[args.output])

    print(f"\nMerging {len(sounds)} sounds (gap {args.gap} s) ...")
    merged, items = merge(sounds, args.gap)

    out_audio = Path(args.output)
    out_audio.parent.mkdir(parents=True, exist_ok=True)
    merged.export(out_audio, format=args.format)
    print(f"Audio saved: {out_audio} (length {len(merged) / 1000:.2f} s)")

    out_json = Path(args.json)
    out_json.parent.mkdir(parents=True, exist_ok=True)
    data = {"url": str(out_audio), "items": items}
    out_json.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"JSON saved:  {out_json}")

    # Optional: export the list as a Lua table.
    if args.lua:
        out_lua = Path(args.lua)
        out_lua.parent.mkdir(parents=True, exist_ok=True)
        lines = ["local items = {"]
        for key, v in items.items():
            lines.append(
                f'    ["{key}"] = {{Start = {v["Start"]}, End = {v["End"]}}},'
            )
        lines.append("}")
        out_lua.write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(f"Lua saved:   {out_lua}")

    print("\nDone. JSON content preview:")
    print(json.dumps(data, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()