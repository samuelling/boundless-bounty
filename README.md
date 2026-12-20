# Boundless Bounty

Live at **https://linglab.org/boundless-bounty/**

A roll of 365 paper-towel sheets, one written a day. Tap the roll to tear a sheet off: it comes up to your hand to read. Tap again and it is gathered into the fist, kneaded into a ball and thrown at the foot of a leaning canvas, where it lands, rolls and settles under real physics. The wads behave as paper towel, not paper: scrunched loose and open instead of packed tight, light enough to fall slowly, and grippy enough to cling to each other and to the canvas, so the heap stacks steep. Each throw is aimed at wherever the heap is furthest short of the photographed form (a ridge that starts low on the floor and climbs like a wave to a crest high against the canvas), and physics decides where the wad actually ends up. Pieces can tumble when something lands on them or is pulled out. Tap any piece in the pile to pick it up and open it again. "Auto" tears and throws for you at a speed you set, and the scrubber jumps to any number of sheets. Sound is the sea, generated live in the browser.

**One view** makes the pile perspective-bound: it holds together only from where you first stood. Move around it and every piece comes apart into scraps flung along the sight lines from that spot; ⌂ flies you back to where it holds.

The painting on the canvas is invented (worked up from the slivers visible in the photo), not a copy of the real one.

## The writing

The **text** button chooses what is written on the sheets:

- **Placeholder nonsense** (the default): **`data/pages.txt`**, plain text, one page per day in order, pages separated by a line containing only `---`. Line breaks inside a page are kept (poems stay as lines; long lines wrap). Replace that file with the real pages and nothing else needs to change. If there are fewer than 365 pages they repeat.
- **Ling Lab papers**: `data/pages-papers.txt`, short passages from 51 of the lab's papers (2004 to 2026, oldest first, about seven sheets a paper, each signed with its authors and year). `?text=papers` opens with it. Built by `pipeline/roll/papers_pages.py` from the PDFs linked on the lab's publications page.
- **Your own text**: any visitor can pick or drop a plain text file. It is read in their browser, cut into sheets (at `---` lines if it has them, otherwise about 80 words a sheet) and never leaves their device. Nothing is uploaded or shared.

## The drop box (for collecting the real pages)

`drop/` is a small Cloudflare Worker: a private page where the writer can drag in all his days of text (any files, up to 95 MB each, or pasted text). It is write-only: once signed in you can send files, but nothing on the page can list or read them back. Files land in the private R2 bucket `boundless-bounty-drop`, under `uploads/<date>/`.

Signing in takes two things: a passphrase, and a 6-digit code from an authenticator app. The first sign-in with the passphrase walks through adding the drop box to the app (QR code); from then on both are required. Five wrong tries lock it for 15 minutes, and a code can't be reused.

It deploys from GitHub (workflow **Deploy drop box**) once two repository secrets exist:

1. `CLOUDFLARE_API_TOKEN`: make one at https://dash.cloudflare.com/profile/api-tokens from the "Edit Cloudflare Workers" template, then `gh secret set CLOUDFLARE_API_TOKEN -R samuelling/boundless-bounty`.
2. `DROP_PASSPHRASE`: a passphrase of 12+ characters that you make up, `gh secret set DROP_PASSPHRASE -R samuelling/boundless-bounty`.

Then run the workflow (`gh workflow run drop.yml -R samuelling/boundless-bounty`); its summary shows the page's address. To start the authenticator setup over, delete `_auth/totp.json` from the bucket. To change the passphrase, change the secret and run the workflow again.

## What's here

| Path | What it is |
| --- | --- |
| `index.html` | The piece: a WebGL2 renderer with no dependencies. `?n=200` starts with 200 sheets torn; `?auto=0.8` starts in auto at that speed (0 to 1); `?persp` starts in one view; `?text=papers` starts with the lab papers |
| `data/pages.txt`, `data/pages-papers.txt` | The writing (see above) |
| `painting.jpg` | The invented painting on the canvas |
| `data/frames.bin.gz` | Crumple animations for 12 sheets: 19 keyframes each, from flat to wad, from a cloth simulation of a hand grabbing the middle, gathering and kneading |
| `data/layout.json` | Each day's wad shape, size and pen colour. Where it lands is not stored: the page throws it and lets physics decide |
| `fonts/` | Caveat, the handwriting font (SIL Open Font License) |
| `drop/` | The drop box Worker (above) |
| `pipeline/roll/` | `crumple_hand.c` (the crumple simulation, parameters in `jobs.txt`), `layout.py` (packs the keyframes, writes the placeholder pages), `papers_pages.py` and `papers.tsv` (the lab-papers pages) |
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
