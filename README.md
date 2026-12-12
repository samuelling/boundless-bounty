# Boundless Bounty

Live at **https://linglab.org/boundless-bounty/**

A heap of crumpled paper towels carrying a year of writing, one piece a day, sculpted in Blender.

The page plays as a slow film (about three and a half minutes):

1. It opens on the Blender still of the heap as photographed, which dissolves into the same heap alone, life size.
2. The heap swells, then multiplies exponentially from its 41 pieces to 365, forming a mountain of crumpled paper in the shape of a scanned Nahant granite outcrop (enlarged 4.2×). At every moment it is a complete, solid, smaller copy of that form: pieces join in an order that keeps them evenly spread, over a body that swells with them.
3. The camera circles by itself and backs away as the mountain grows. Drag to take over; "drift" hands it back.

Sound is wind and distant surf, generated live in the browser.

**At Nahant:** add `?nahant` to the address for the version set on the headland, with the Gaussian splat scans of the family and the outcrop. There the family holds together from where the phone was, and away from that arc she comes apart into ink.

## What's here

| Path | What it is |
| --- | --- |
| `index.html` | The viewer: a WebGL2 splat renderer with no dependencies, the film's clock and camera, and the generated sound. Add `?t=120` to jump to that second |
| `still.jpg` | The Blender still the film opens on |
| `data/scene.spz` | The scene with the Nahant scans (`?nahant`), about 2.56M splats, colour only. Opens in SuperSplat etc., where it shows the mountain fully grown |
| `data/paper.spz`, `data/paper_meta.bin.gz` | The paper alone (about 1.25M splats): what the main page loads |
| `data/meta.bin.gz` | Two bytes per splat: layer (0 family, 1 her, 2 outcrop, 3 paper, 4 ink, 6 the solid body) and piece id (0 = the photographed heap) |
| `data/wads.bin.gz` | Per piece: centre and its place in the joining order |
| `data/scene.json` | Pivot, opening camera, her position and the witness direction |
| `sculpt/` | The Blender file (textures packed) and the still render |
| `pipeline/` | Everything that built the heap and the merge (below) |

## Pipeline

1. `crumple.c`: crumples a 28 × 25 cm sheet with a position-based cloth sim (a hand squeezing to an ellipsoid, then letting go, with self-collision). Twelve unique wads are in `wads/`, built with the parameters in `wads/jobs.txt`.
2. `hand.py`: generates pseudo-cursive pen lines per sheet (not real words) and draws the ink masks (`tex/ink_*.png`, `tex/strokes.pkl`).
3. `build.py`: Blender (`pip install bpy`) builds the heap in a kraft bag against the found painting, then renders and saves the .blend. Usage: `python3 build.py out.blend out.png [samples] [width]`. It also writes `pile.npz` with the wad transforms.
4. `heap2splat.py`: turns the same wads, layout and pen lines into gaussians: one flat splat per paper quad, plus thin ink splats laid along every stroke. They're lit for the low afternoon sun read from the shadows in the family scan.
5. `merge2.py`: places the heap and the cropped outcrop on the headland in the family scan's frame, builds the 324-piece paper mountain on the outcrop's enlarged height field, pushes the scan's near sky out to a distant dome, and tags her splats.
6. `spz.py` is a minimal .spz reader/writer. `splatrender.c` is a CPU splat renderer used for previews.

The original two scans aren't in the repo on their own. They're only inside the merged files.

The painting's face in the Blender scene is reconstructed from the slivers visible in the photo, so it isn't the real painting.
