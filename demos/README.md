# The demos site

GitHub Pages serves this repository as it is, from `main`: https://hagopjay.github.io/x3d.nVidia/. There is no build step. The front page reads `demos/demos.json`, newest first; the first entry gets the big picture.

## Add a demo

1. Put the scene where it belongs, for example `scenes/nvidia/NAME.x3d`. Keep it under about 10 MB and say so on the page if it needs a strong graphics card.
2. Add an entry at the top of `demos` in `demos.json`, and take it off `next` if it was there. Without a `page` it opens in `view.html`.
3. From a folder whose `node_modules` has playwright: `ONLY=NAME node tools/demo_check.mjs --pictures`. It opens the demo as Pages would, reports missing files and errors, and takes the picture.
4. `pytest tests/test_demos.py`. It fails if a scene in `scenes/` is in no demo and not under `not_shown` with a reason.

| Field | Meaning |
|---|---|
| `id`, `title`, `blurb`, `by`, `picture` | the card; `by` says what NVIDIA had to do with it, plainly, even when that is nothing yet |
| `scenes` | files from the top of the repository; two or more with a `title` become keys |
| `about`, `proof`, `credit` | under the scene: what is known, the receipt, whose data it is |
| `camera` | `from` and `to`, for a scene with no Viewpoint of its own |
| `parts` | true: clicking a Shape shows its MetadataSet (name, material, density) |
| `page` | a folder with its own `index.html`, when a demo needs more than `view.html` |

`x_ite/` is X_ITE 16.9.3 (MIT), unchanged, without its source, debug builds and KTX texture decoder. Kept here so the demos do not depend on another site. To renew it, copy the same files from the npm package and run the check on every demo.
