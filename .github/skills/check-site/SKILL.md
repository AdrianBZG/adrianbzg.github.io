---
name: check-site
description: Check bazaga.ai for problems. Use before publishing, after any edit, when asked to test, review or audit the site, to find what is broken or out of date, or to take screenshots of it on a phone, on desktop or in dark mode.
---

# Check the site

| What | Command | Takes |
| --- | --- | --- |
| Markup, links between pages, cache keys, and facts that must agree across files | `python3 .github/skills/check-site/scripts/check_site.py` | 1 second |
| The same, plus every external link, and paper titles against arXiv | `python3 .github/skills/check-site/scripts/check_site.py --links` | 5 seconds |
| Accessibility, phone menu, section links, themes and layout, in a real browser | `node .github/skills/check-site/scripts/browser.mjs audit` | 30 seconds |
| The same, on the published site | `node .github/skills/check-site/scripts/browser.mjs audit --live` | 30 seconds |
| A screenshot | `node .github/skills/check-site/scripts/browser.mjs shot --out /tmp/page.png` | 5 seconds |

Run the first after every edit. Add the audit when CSS, JavaScript or layout changed. Both exit with 1 when something fails. For screenshots, `--selector`, `--path`, `--theme`, `--width`, `--full` and `--hover` choose what to capture. `:has()` finds one particular item: `--selector '.rx-news-item:has(a[href*="2402.07309"])'` is the news item that links to that paper. Save screenshots outside the repository.

The browser commands serve the working tree themselves, so no local server is needed. They require Node 22 or later and Edge, Chrome or Chromium.

## Reading the results

- **FAIL** is broken or out of step. Fix the site, not the check, unless the check is wrong.
- **WARN** needs a decision. A link that "could not be checked" usually blocks scripts, so open it in a browser before calling it broken. If a paper has another title on arXiv, look up the published version. When that really has its own title, add the paper to `RETITLED` in [check_site.py](scripts/check_site.py).
- The audit leaves out two findings that are deliberate choices. They are listed with the reason in `ACCEPTED`, at the top of [browser.mjs](scripts/browser.mjs).
- Neither tool can tell whether a page looks good or a claim is true. Look at screenshots, and check facts at the source.

## Is everything still current?

When asked whether the site is up to date:

1. Run `check_site.py --links`.
2. Look for wording with a shelf life, and check each claim at its source:

   ```bash
   grep -noE "\b(now|currently|rolling out|coming|planned|preview)\b[^.<]{0,60}" index.html llms.txt
   ```

3. For each model that the site quotes numbers for, compare them with [hf_stats.py](../update-profile/scripts/hf_stats.py).
4. Report what is out of date, with sources. Make the changes with [update-profile](../update-profile/SKILL.md).

## Adding a check

When a bug gets past both tools and could come back, add a small check for it. Prove that the check fails on the broken version before relying on it: one that has never failed may be testing nothing.
