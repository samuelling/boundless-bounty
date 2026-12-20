# Boundless Bounty

Live at **https://linglab.org/boundless-bounty/**

A roll of 365 paper-towel sheets, one written a day. Tap the roll to tear a sheet off: it comes up to your hand to read. Tap again and it crumples and is thrown on the pile, which builds into a wave about 1.1 m tall, modelled on the photographed heap. Tap any piece in the pile to open it back up. "Auto" tears and throws for you at a speed you set, and the scrubber jumps to any number of sheets. Sound is the sea, generated live in the browser.

## The writing

The text is placeholder nonsense for now. It lives in **`data/pages.txt`**: plain text, one page per day in order, pages separated by a line containing only `---`. Line breaks inside a page are kept (poems stay as lines; long lines wrap). Replace that file with the real pages and nothing else needs to change. If there are fewer than 365 pages they repeat.

## What's here

| Path | What it is |
| --- | --- |
| `index.html` | The piece: a WebGL2 renderer with no dependencies. `?n=200` starts with 200 sheets torn; `?auto=0.8` starts in auto at that speed (0 to 1) |
| `data/pages.txt` | The writing (see above) |
| `data/frames.bin.gz` | Crumple animations for 12 sheets: 14 keyframes each, from flat to wad, from a cloth simulation |
| `data/layout.json` | Where each day's piece lands, its shape, pen colour and when it gets buried |
| `fonts/` | Caveat, the handwriting font (SIL Open Font License) |
| `pipeline/roll/` | `crumple_frames.c` (the simulation, parameters in `jobs.txt`) and `layout.py` (packs the keyframes, deposits the 365 pieces into the wave, writes the placeholder pages) |
| `film.html` | The earlier version: a self-running film of the heap growing into a paper mountain (`film.html?nahant` sets it on the Nahant headland with the splat scans). Its files are `still.jpg`, `data/scene.spz`, `data/paper.spz`, `data/*meta.bin.gz`, `data/wads.bin.gz`, `data/scene.json` |
| `sculpt/` | The Blender file and still render of the heap as photographed |

## Pipeline for the earlier film

1. `crumple.c`: crumples a 28 × 25 cm sheet with a position-based cloth sim (a hand squeezing to an ellipsoid, then letting go, with self-collision). Twelve unique wads are in `wads/`, built with the parameters in `wads/jobs.txt`.
2. `hand.py`: generates pseudo-cursive pen lines per sheet (not real words) and draws the ink masks (`tex/ink_*.png`, `tex/strokes.pkl`).
3. `build.py`: Blender (`pip install bpy`) builds the heap in a kraft bag against the found painting, then renders and saves the .blend. Usage: `python3 build.py out.blend out.png [samples] [width]`. It also writes `pile.npz` with the wad transforms.
4. `heap2splat.py`: turns the same wads, layout and pen lines into gaussians: one flat splat per paper quad, plus thin ink splats laid along every stroke. They're lit for the low afternoon sun read from the shadows in the family scan.
5. `merge2.py`: places the heap and the cropped outcrop on the headland in the family scan's frame, builds the 324-piece paper mountain on the outcrop's enlarged height field, pushes the scan's near sky out to a distant dome, and tags her splats.
6. `spz.py` is a minimal .spz reader/writer. `splatrender.c` is a CPU splat renderer used for previews.

The original two scans aren't in the repo on their own. They're only inside the merged files.

The painting's face in the Blender scene is reconstructed from the slivers visible in the photo, so it isn't the real painting.
