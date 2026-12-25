---
name: edit-design
description: Change how bazaga.ai looks or behaves. Use for CSS, layout, spacing, colors, fonts, dark mode, the navigation, the footer, the 404 page, new components, and visual bugs on phones, on desktop or in one theme.
---

# Edit the design

The site is plain HTML and CSS with a little jQuery. There is no build step and there are no templates.

Start from what is published. Pull requests merged on GitHub land on `gh-pages`, not on `master`:

```bash
git pull && git merge origin/gh-pages   # normally "Already up to date."
```

## How it fits together

- **Styles** load in this order: Bootstrap 4, MDBootstrap, `main.css` (the compiled al-folio theme) and `redesign.css`. Make every change in `redesign.css`, and leave `main.css` alone.
- **Colors** are `--rx-*` variables with one set of values for light and one under `html[data-theme="dark"]`. Use the variables instead of raw colors, so that both themes keep working. The accent is repeated in `--global-theme-color` and `--global-hover-color`, and drawn into the [social card](../update-social-card/SKILL.md).
- **Shared markup**: the navigation, the footer and the asset links are copied into `index.html`, `research/index.html` and `404.html`. Change all three, and make sure that whatever a shared link points to exists on each.
- **Breakpoints**: 860px for one column, 767px for the phone menu, 520px for small phones.
- **Scripts**: `theme.js` runs in the `<head>` so that the page never flashes the wrong theme. `theme.js` and `dark_mode.js` have Windows line endings; keep them, or the whole file shows up as changed.

## Traps

- **The older stylesheets often win.** `.rx-page h3` and `.rx-service p` outrank a single class, and MDBootstrap uses `!important`. If a rule seems to be ignored, look at the computed style, then raise the specificity with `.rx-page`.
- **MDBootstrap assumes a light background.** It hardcodes a black menu icon, for example. Check anything that comes from it in dark mode.
- **Text needs a contrast of 4.5:1 and icons 3:1, under the mouse too.** `--rx-accent` on `--rx-accent-soft` falls short in the light theme, so use `--rx-accent-strong` there. On a solid accent background, use `--rx-on-accent`: white falls short in the dark theme.
- **`<strong>` and `<em>` inside a link take the text color**, so the link looks like plain text. Put them around the link instead.
- **The navbar is fixed and 56px high.** `scroll-padding-top` on `html` keeps section headings clear of it. Change the two together.
- **Every image needs `width` and `height`.** Without them the page moves as images load, and section links land in the wrong place.
- **CSS, JavaScript and images are cached for four hours.** After changing one, bump its `?v=` key in all three pages. A renamed image needs no key.

## Settled choices

These are deliberate. Ask before changing them: links in text are marked by color alone, the 404 page sends visitors home after three seconds, and Google Analytics stays on every page.

## Check it

Look at the change before calling it done, on desktop and on a phone, in both themes:

```bash
node .github/skills/check-site/scripts/browser.mjs shot --out /tmp/light.png --selector "#impact"
node .github/skills/check-site/scripts/browser.mjs shot --out /tmp/phone.png --selector "#impact" --width 390 --theme dark
node .github/skills/check-site/scripts/browser.mjs audit
python3 .github/skills/check-site/scripts/check_site.py
```

Add `--hover "<selector>"` to a screenshot to see elements as they look under the mouse. If you fixed a bug that the audit missed and that could come back, add a small check for it: see [check-site](../check-site/SKILL.md).
