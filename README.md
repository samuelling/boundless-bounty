# Boundless Bounty

Live at **https://linglab.org/boundless-bounty/**

A heap of crumpled paper towels carrying a year of writing, sculpted in Blender, set on the Nahant headland beside a Gaussian splat scan of the family and a scan of a Nahant granite outcrop. In the viewer, the family holds together from where the phone was. Step around her and she comes apart into ink. Sound is wind and distant surf, generated live in the browser.

## What's here

| Path | What it is |
| --- | --- |
| `index.html` | The viewer: a WebGL2 splat renderer with no dependencies, guided steps, orbit/pinch controls, and generated wind and wave sound |
| `data/scene.spz` | The merged scene for the web (colour only, no view-dependent shading), about 1.86M splats |
| `data/layers.bin.gz` | One byte per splat: 0 family, 1 her, 2 outcrop, 3 paper, 4 ink |
| `data/scene.json` | Camera vantages, her position and the witness direction |
| `downloads/boundless-bounty-merged.spz` | The same merge, keeping the family scan's view-dependent colour, for SuperSplat, Scaniverse, etc. |
| `sculpt/` | The Blender file (textures packed) and a still render of the heap as photographed |
| `pipeline/` | Everything that built the heap and the merge (below) |

## Pipeline

1. `crumple.c`: crumples a 28 × 25 cm sheet with a position-based cloth sim (a hand squeezing to an ellipsoid, then letting go, with self-collision). Twelve unique wads are in `wads/`, built with the parameters in `wads/jobs.txt`.
2. `hand.py`: generates pseudo-cursive pen lines per sheet (not real words) and draws the ink masks (`tex/ink_*.png`, `tex/strokes.pkl`).
3. `build.py`: Blender (`pip install bpy`) builds the heap in a kraft bag against the found painting, then renders and saves the .blend. Usage: `python3 build.py out.blend out.png [samples] [width]`. It also writes `pile.npz` with the wad transforms.
4. `heap2splat.py`: turns the same wads, layout and pen lines into gaussians: one flat splat per paper quad, plus thin ink splats laid along every stroke. They're lit for the low afternoon sun read from the shadows in the family scan.
5. `merge.py`: places the heap (3.5× scale) and the cropped outcrop on the headland, in the family scan's frame, and tags her splats.
6. `spz.py` is a minimal .spz reader/writer. `splatrender.c` is a CPU splat renderer used for previews.

The original two scans aren't in the repo on their own. They're only inside the merged files.

The painting's face in the Blender scene is reconstructed from the slivers visible in the photo, so it isn't the real painting.
