---
name: update-profile
description: Update what bazaga.ai says about Adrián's work. Use when asked to add news, announce a model, product, talk or award, refresh download counts or other numbers, change a job title, or edit the bio, experience or any other text, including llms.txt and the search and social metadata that must match it.
---

# Update the profile

The same fact often appears in several places, and readers can check it. Get the facts right first, then change every place that states them.

Start from what is published. Pull requests merged on GitHub land on `gh-pages`, not on `master`:

```bash
git pull && git merge origin/gh-pages   # normally "Already up to date."
```

## 1. Establish the facts

- **Check every number, date and status against a primary source**, such as the model card, the official announcement or the proceedings, even when the user supplied it. If they disagree, use the source, and tell the user what differs.
- **Use only public information.** If you cannot find a public source for something, ask before putting it on the site.
- **Say exactly what Adrián did.** A team releases a model ("we released"); he leads its post-training ("I led its post-training"). Never add or inflate a role, result or award.
- **Keep planned, rolling out and shipped apart.** Use the word the source supports.
- **Choose wording that stays true**: "passed 30,000 downloads", or "30,000+ downloads in just over five weeks". Round down.
- **Quote exactly**, and link to the source.
- **If part of a request does not hold up**, make the rest of the change and leave that part as it was. Tell the user why, and what would settle it.

For a model on Hugging Face, start here. The model page shows downloads for the last 30 days, which is easy to mistake for the total:

```bash
python3 .github/skills/update-profile/scripts/hf_stats.py microsoft/Aion-1.0-Instruct-2.3B
```

For what has reached Windows, use Microsoft's [release history for AI components](https://learn.microsoft.com/en-us/windows/release-health/ai-components-release-information) and its [developer documentation](https://learn.microsoft.com/en-us/windows/ai/apis/phi-silica).

## 2. Change every place that states them

Search for the current wording or number before relying on this table, for example `grep -nE '30,000|30K' index.html llms.txt`.

| Change | Where |
| --- | --- |
| Any news | A new `.rx-news-item` in `#rx-news` in `index.html`, in date order with the newest first |
| A model release, or a milestone worth leading with | News, plus in `index.html`: the hero announcement (`.rx-announce`), the bio (`#about`), the model's card (`#impact`), the current job (`#experience`), the meta description, `og:description`, `twitter:description`, and the structured data (`Person` description and the model's own entry). In `llms.txt`: the summary, "Current role" and "Model releases" |
| A new number for something already covered | Every mention outside the news. A milestone worth announcing gets its own news item |
| Job title | `jobTitle` in the structured data of `index.html` first. The checks then list every other place that still has the old title. Also add news, extend the title history in `#experience` and `llms.txt`, and use [update-social-card](../update-social-card/SKILL.md) |
| Awards, education or service | Its section in `index.html`, and "Background" in `llms.txt` if it is covered there |
| A paper | Use [add-publication](../add-publication/SKILL.md) |
| Any visible text | That page's `<lastmod>` in `sitemap.xml` |

News items are a dated record. Add a new one when things move on, and edit an old one only if it was wrong when it was written.

## 3. Write it well

- First person: "I" for his own work, "we" for what a team released. Plain, specific sentences. Facts and numbers do the persuading, so leave out hype and superlatives.
- "The Aion Instruct model family" is the family, and "Aion 1.0 Instruct" is the released model. It has "open weights"; it is not "open source".
- US spelling (modeling, license). Curly quotes and apostrophes in HTML (’ “ ”), straight ones in `llms.txt`. No em dashes in visible text.
- Avoid repeating a phrase from one section in the next.
- Keep each news bullet to about 115 characters, so that it fits on one line on desktop.

```html
        <div class="rx-news-item">
          <div class="rx-news-date">November 2026</div>
          <div class="rx-news-body"><strong>The news in one sentence.</strong> One sentence of context with <a href="https://example.com" target="_blank" rel="noopener noreferrer">the main link</a>.<ul><li>A supporting fact.</li><li>His own part in it.</li></ul></div>
        </div>
```

## 4. Check it

```bash
python3 .github/skills/check-site/scripts/check_site.py
node .github/skills/check-site/scripts/browser.mjs shot --out /tmp/news.png --selector "#rx-news .rx-news-item" --pad 12
```

Look at each section you changed on desktop and on a phone (`--width 390`), once in the dark theme (`--theme dark`). If your own wording leaves a single word on its last line, adjust it.

Finish by telling the user what changed, and where the facts differ from what they told you. Publishing is a separate step: see [publish-site](../publish-site/SKILL.md).
