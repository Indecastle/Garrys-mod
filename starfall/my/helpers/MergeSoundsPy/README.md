# soundManager

The `merge_sounds.py` script merges a batch of sounds from a folder into a
single audio file, inserting silence between them (0.5 second by default,
configurable), and creates a JSON list of objects: track name, start time
and end time in the merged track.

The JSON format is compatible with the `SoundManager` schema from the
starfall script (`url` + `items` with `Start`/`End`), so it can be used
directly in `SoundManager:new(...)`. Optionally, the list can also be
exported as a Lua table.

## Dependencies

```
pip install pydub audioop-lts
```

- `audioop-lts` is required for Python 3.13+, where the `audioop` module was removed.
- ffmpeg is needed in PATH for mp3/ogg; not needed for wav.
- If ffmpeg is not in PATH, install `pip install imageio-ffmpeg` — the script
  will automatically use its bundled binary.

## Usage

```
python merge_sounds.py -i ./sounds -o merged.mp3 -j merged.json -g 1.0
```

| Parameter | Default | Description |
|---|---|---|
| `-i, --input` | `./sounds` | folder with source sounds |
| `-o, --output` | `./merged.mp3` | final audio file |
| `-j, --json` | `./merged.json` | JSON file with the list of objects |
| `-g, --gap` | `0.5` | silence between sounds, in seconds |
| `-f, --format` | `mp3` | format of the final file (mp3/wav/ogg) |
| `-e, --exclude` | — | file names to exclude |
| `--lua` | — | optional: path to a .lua file with the list as a Lua table |

The `sounds/` folder contains test tone examples.

## JSON result example

```json
{
  "url": "merged.mp3",
  "items": {
    "tone_1": { "Start": 0.0, "End": 0.8 },
    "tone_2": { "Start": 1.8, "End": 2.9 },
    "tone_3": { "Start": 3.9, "End": 5.3 }
  }
}
```

## Lua result example (`--lua merged.lua`)

```lua
local items = {
    ["tone_1"] = {Start = 0.0, End = 0.8},
    ["tone_2"] = {Start = 1.8, End = 2.9},
    ["tone_3"] = {Start = 3.9, End = 5.3},
}
```

## Using the result in starfall

```lua
local sounds = SoundManager:new("https://.../merged.mp3", items, 500)
sounds:playRandom(chip():getPos())
```