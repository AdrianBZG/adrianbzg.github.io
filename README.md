# bazaga.ai

Personal research website of **Adrián Bazaga** — Principal Research Scientist, Tech Lead (SLM) and Post-Training Lead at Microsoft, PhD from the University of Cambridge.

Live at **[bazaga.ai](https://bazaga.ai)**.

## Overview

A fast, responsive static site with two pages:

- **Home** — [`index.html`](index.html): hero, about, research themes with paper figures, production impact (Aion / Mu), selected publications, news, experience, awards, and academic service.
- **Publications** — [`research/index.html`](research/index.html): the full publication list with links to papers and code.

Light and dark themes are supported, and the homepage **News** section is data-driven.

## Structure

```
index.html                 # homepage
research/index.html        # full publications list
404.html                   # error page
CNAME                      # custom domain (bazaga.ai)
sitemap.xml, robots.txt, llms.txt
assets/
  css/redesign.css         # site design system (layered over main.css)
  js/                      # theme.js + dark_mode.js (themes), common.js
  img/                     # photo, paper figures, product images, social-card SVG and PNG
  files/thesis.pdf         # PhD thesis
.github/skills/            # skills for coding agents (not served by GitHub Pages)
```

## Local preview

The site is plain static HTML with no build step:

```bash
make preview            # serves at http://127.0.0.1:4000
# or: python3 -m http.server 4000
```

## Editing

- **Content / layout** — edit `index.html` and `research/index.html` directly.
- **Styling** — edit [`assets/css/redesign.css`](assets/css/redesign.css). Cloudflare caches CSS and JS for four hours, so when you change either, bump its `?v=` key in all three pages.
- **Announcement** — the highlighted link in the hero is the `.rx-announce` block in `index.html`. Edit it for the next big release, or delete it.
- **News** — add a `.rx-news-item` block to the `#rx-news` timeline in `index.html`, newest first. It is static HTML so that crawlers and link previews can read it.
- **SEO** — each page carries its own `<title>`, meta description, Open Graph/Twitter tags and JSON-LD. Update the JSON-LD `Person` block in `index.html` when your role changes, and add new papers to the `ItemList` in `research/index.html`.
- **Social card** — edit `assets/img/og-card-1200x630.svg`, then export it to `assets/img/og-card-1200x630.png` with `node .github/skills/check-site/scripts/browser.mjs card`. It is referenced by every page's `og:image`.

## Deployment

Hosted on **GitHub Pages**, served directly from the `gh-pages` branch (no build or CI step). Day-to-day work happens on `master`; `make deploy` scans for secrets, pushes `master` and force-mirrors it to `gh-pages`:

```bash
make deploy
```

## Agent skills

[`.github/skills/`](.github/skills) teaches coding agents such as GitHub Copilot how this site is maintained, in the open [Agent Skills](https://agentskills.io) format. Agents load a skill by themselves when a task matches it.

| Skill | Covers |
| --- | --- |
| [update-profile](.github/skills/update-profile/SKILL.md) | News, releases, numbers, role changes and other text |
| [add-publication](.github/skills/add-publication/SKILL.md) | New papers and accepted preprints |
| [edit-design](.github/skills/edit-design/SKILL.md) | Styles, layout, themes and navigation |
| [update-social-card](.github/skills/update-social-card/SKILL.md) | The image shown when the site is shared |
| [check-site](.github/skills/check-site/SKILL.md) | Checks, browser audit and screenshots |
| [protect-secrets](.github/skills/protect-secrets/SKILL.md) | Keeping credentials and confidential information out of files and commits |
| [publish-site](.github/skills/publish-site/SKILL.md) | Deploying, confirming the result and rolling back |

Their scripts need no packages and work by hand too:

```bash
python3 .github/skills/check-site/scripts/check_site.py         # quick checks
node .github/skills/check-site/scripts/browser.mjs audit        # accessibility, navigation and themes in a real browser
python3 .github/skills/protect-secrets/scripts/scan_secrets.py  # is a secret about to be published?
python3 .github/skills/publish-site/scripts/verify_live.py      # is the last deploy live?
```

## Credits

Originally bootstrapped from the [al-folio](https://github.com/alshedivat/al-folio) Jekyll theme by Maruan Al-Shedivat, since rebuilt as a bespoke static site.

The [GRIP thumbnail](assets/img/research/papers/grip.svg) reproduces [Figure 3 of *Get a GRIP, this will be a long TRIP: A Quantifiable Long-Range Framework for Verifying Over-squashing*](https://arxiv.org/html/2610.03556v1#S5.F3) by Ferran Hernandez Caralt, Simon Heilig, Adrián Bazaga, Asja Fischer, Moshe Eliasof and Pietro Liò. The original arXiv SVG is unchanged and licensed under [CC BY-NC-ND 4.0](https://creativecommons.org/licenses/by-nc-nd/4.0/).

The [Hugging Face logo](assets/img/huggingface.svg) is a trademark of Hugging Face, used to link to the model page ([brand assets](https://huggingface.co/brand)).

## License

Code is released under the [MIT License](LICENSE). Site content and images © Adrián Bazaga.
