---
name: update-social-card
description: Update the image that appears when bazaga.ai is shared on LinkedIn, X, Slack or in messages (the Open Graph card). Use when the job title, headline topics, photo or site colors change, or when a link preview looks wrong or out of date.
---

# Update the social card

The card is drawn in `assets/img/og-card-1200x630.svg` and shared as a PNG with the same name.

1. **Edit the SVG.** Each line of text is placed by hand and does not wrap, so keep lines short enough to stay clear of the portrait. Update `<desc>` to match. Colors are the dark theme's, written out in full.

2. **Export a draft and look at it.**

   ```bash
   node .github/skills/check-site/scripts/browser.mjs card --out /tmp/card.png
   ```

   This fails if a line runs into the portrait. It uses Inter, the site's own font, so the result is the same on every machine.

3. **Export the real one** by running the command again without `--out`.

4. **Bump the `?v=` key** on every reference, because social networks cache images by URL. There are six, in the Open Graph and Twitter tags of two pages and in the structured data:

   ```bash
   grep -n "og-card-1200x630.png" index.html research/index.html
   ```

5. **Update `og:image:alt` and `twitter:image:alt`** in both pages if the wording changed.

6. **Run** `python3 .github/skills/check-site/scripts/check_site.py`. It fails if the PNG was not exported, a key was missed, or the job title differs from the rest of the site.

After publishing with [publish-site](../publish-site/SKILL.md), refresh LinkedIn's copy with its [Post Inspector](https://www.linkedin.com/post-inspector/).
