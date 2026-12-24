# README visuals

The profile README uses the look of [ghassen.io](https://ghassen.io): rounded colour tiles
(royal blue `#2447e6`, sun yellow `#ffd24a`, tangerine `#ff7a45`, sky `#8fd0ff`, ink `#17152b`)
and the Open Runde typeface.

## `profile/` (what the README shows)

Every picture is one self-contained SVG. GitHub shows a README picture without letting it load
anything else, so the font (subset to the letters used) and the screenshots are embedded.
Motion is plain CSS inside the SVG and stops for people who ask for reduced motion.

- `hero-light.svg`, `hero-dark.svg`: the banner. The dark one shows Fukuoka at dusk.
- `<product>-light.svg`, `<product>-dark.svg`: one tile per product, 640 x 440. The README shows
  them 419 px wide, so two sit side by side on a desktop and they stack on a phone.
- `stat-*.svg`, `button-*.svg`, `icon-*.svg`: the four figures, the link buttons and the heading marks.

## `src/` (what they are built from)

- `build.py` writes everything in `profile/`. Run `python3 assets/src/build.py`
  (needs `pip install fonttools brotli pillow`). Texts, colours and layout are in that file.
- `fonts/`: Open Runde, under the SIL Open Font License (`OFL-Open-Runde.txt`).
- `art/`: the miniature of Fukuoka, by day and at dusk (generated artwork).
- `work/`: product icons and screenshots, the same ones ghassen.io shows.

## Earlier visuals, kept for reference

`ghassen-builder-cover.png`, `ink-*.svg` and `profile-banner.png` belong to earlier versions of
the README and are no longer shown.
