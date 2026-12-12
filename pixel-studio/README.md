# pixel-studio

A free, home-made pixel theme for the profile README. `generate.py` draws every
image as an animated SVG (dark and light versions) from your public GitHub data
and the current weather in Rome, and the workflow in `.github/workflows/pixel-studio.yml`
redraws them every 3 hours and pushes them to the `output` branch.

## Setup (once)

1. Copy these files into the `raj-ch017/raj-ch017` repository and push to `main`.
2. In the repo: **Settings > Actions > General > Workflow permissions** → *Read and write permissions*.
3. **Actions > Pixel Studio > Run workflow**. When it finishes, the `output` branch
   exists and the README images appear.

Optional: to count private contributions too, create a classic token with the
`read:user` scope and save it as the repository secret `STUDIO_TOKEN`.

## Changing things

Everything you would want to edit is in `config.json`: the about-card lines, the
journey stops, which repos get project cards, the section headers and icons, the
toolkit slots, the city for the weather, and languages to leave off the shelf.

Preview locally without calling any API:

    python pixel-studio/generate.py --sample some-saved-data.json --out dist

(`--dump data.json` on a live run saves data you can reuse as a sample.)

GitHub turns off scheduled workflows in a repo with no activity for 60 days; if the
images stop updating, run the workflow once by hand.

## Credits

Text is drawn from the outlines of Press Start 2P and VT323 (SIL Open Font License,
see `fonts/`). `tools/extract_glyphs.py` rebuilds `fonts/glyphs.json` if you swap fonts.
