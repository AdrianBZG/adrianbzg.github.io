---
name: add-publication
description: Add a paper to bazaga.ai, or update one that has been accepted. Use when the user mentions a new paper, preprint, acceptance or publication, or shares an arXiv, DOI, OpenReview or proceedings link for the site.
---

# Add a publication

One paper touches about ten places across four files. A script writes the publications page, and the checks catch files that disagree. Neither notices that a news item or homepage card is missing, so follow every step.

Start from what is published. Pull requests merged on GitHub land on `gh-pages`, not on `master`:

```bash
git pull && git merge origin/gh-pages   # normally "Already up to date."
```

## 1. Get the details from the source

Open the arXiv, DOI or proceedings page. Take the exact title, every author in order, the venue, the year and the code link from there, not from memory. If the versions differ, use the published one.

**Confirm the acceptance and its track** in the proceedings or on OpenReview, because a comment on arXiv often leaves the track out. If it is Findings or a workshop, tell the user before writing the entry. If there is no public source yet, ask before announcing it.

Leave the venue wording of papers that are already listed as it is, unless the user asks to change it.

**Ask whether it belongs in the selected works** on the homepage, unless the user already said.

## 2. Add the figure, if it goes on the homepage

Put it in `assets/img/research/papers/`, under 200 KB. Changing the format to WebP is fine. Check the paper's license before changing anything else, and if it requires attribution, credit the figure under "Credits" in `README.md`, as the GRIP figure is.

## 3. Write the publications page

Put the details in a JSON file outside the repository. The top of [add_publication.py](scripts/add_publication.py) shows the format.

```bash
python3 .github/skills/add-publication/scripts/add_publication.py /tmp/paper.json
python3 .github/skills/add-publication/scripts/add_publication.py --replace /tmp/paper.json   # a listed preprint was accepted
```

This updates `research/index.html` and the count in `llms.txt`.

| | `badge` | `venue_line` |
| --- | --- | --- |
| Main conference | `ACL` | `Association for Computational Linguistics (ACL), Main` |
| Findings | `ACL` | `Association for Computational Linguistics (ACL), Findings` |
| Workshop | `ICLR-W` | not needed if `venue` ends in "Workshop" |
| Preprint | `arXiv` | `Preprint`, with `venue` set to `arXiv preprint` |

## 4. Update the rest

- **News** in `index.html`: a new item in `#rx-news`, in date order with the newest first. Follow the October 2026 item: the title in quotes linking to the paper, the venue in bold, then the code link.
- **Venue lists**, if this is his first paper there: the bio in `#about`, "Published at" in `llms.txt`, and in `research/index.html` the meta description, `og:description` and `twitter:description`. The first is near its length limit, so shorten its wording if you need the room.
- **Selected works**: copy an existing `.rx-paper` card in `#research` into the theme that fits. A new paper normally goes first. Set the image's `width` and `height` to its natural size, and describe the figure in `alt`. Add a line under "Selected publications" in `llms.txt`. If the paper was already there as a preprint, update both.
- **`<lastmod>`** in `sitemap.xml`, for each page that changed.

## 5. Check it

```bash
python3 .github/skills/check-site/scripts/check_site.py --links
node .github/skills/check-site/scripts/browser.mjs shot --out /tmp/card.png --selector '.rx-paper:has(a[href*="2402.07309"])'
node .github/skills/check-site/scripts/browser.mjs shot --out /tmp/entry.png --path /research/ --selector '.rx-pub:has(a[href*="2402.07309"])'
```

Replace the number with the paper's own. Look at the news item too, and at the card on a phone with `--width 390`.

Publishing is a separate step: see [publish-site](../publish-site/SKILL.md).
