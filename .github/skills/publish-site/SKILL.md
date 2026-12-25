---
name: publish-site
description: Publish bazaga.ai and confirm that the live site serves the change. Use when asked to deploy, publish, push, ship or go live, when the live site looks out of date or unstyled after a change, or to roll a deploy back.
---

# Publish the site

`make deploy` scans for secrets, pushes `master`, then force-pushes it to `gh-pages`. GitHub Pages serves that branch at bazaga.ai, behind Cloudflare, about a minute later. There is no staging site: whatever is committed becomes public.

Publish only when the user asks for it. If they asked for a change but not for a deploy, make the change, show it, and stop there.

## Steps

1. **See what would go out.**

   ```bash
   git fetch origin
   git status --short                                 # uncommitted changes are not published
   git log --oneline --stat origin/gh-pages..master   # commits and files this deploy adds
   git log --oneline master..origin/gh-pages          # must print nothing
   ```

   If the last command prints anything, stop. `gh-pages` is the default branch on GitHub, so a pull request merged there never reaches `master`, and the force-push would erase it. Bring it in with `git merge origin/gh-pages`, or ask the user if it is unclear whether it should stay.

2. **Check the site, and scan for secrets.** Fix every FAIL, and decide on each WARN.

   ```bash
   python3 .github/skills/check-site/scripts/check_site.py
   python3 .github/skills/protect-secrets/scripts/scan_secrets.py
   ```

   If the scan finds something, follow [protect-secrets](../protect-secrets/SKILL.md) before going on. If CSS, JavaScript or layout changed, run `node .github/skills/check-site/scripts/browser.mjs audit` as well.

3. **Commit on `master`.** Stage files by name so that nothing unrelated slips in. Write a short imperative subject about what changes for visitors, in the style of `git log --oneline`.

4. **Deploy** with `make deploy`. It scans again, now including the new commits, and stops before pushing if it finds a secret.

5. **Confirm that it is live.** A successful push does not prove it. This waits up to ten minutes (`--timeout` changes that) and compares every published file with the commit:

   ```bash
   python3 .github/skills/publish-site/scripts/verify_live.py
   ```

   If you ran the browser audit in step 2, repeat it with `--live`.

6. **Tell the user** what is live, the commit, and anything you could not confirm.

## If something looks wrong

| Symptom | Cause and fix |
| --- | --- |
| New text with old styles or behavior | CSS, JavaScript and images are cached for four hours, but HTML for only ten minutes. Bump the `?v=` key of the changed file in every page that uses it, and deploy again. |
| `verify_live.py` times out | It ends with the state of the GitHub Pages build. If the build failed, open the link and read its log. If it succeeded or is still running, run the script again. If none has started, check [GitHub's status](https://www.githubstatus.com). |
| A shared link shows the old card or text | The social network has its own cache. LinkedIn's can be refreshed with its [Post Inspector](https://www.linkedin.com/post-inspector/). |

## Roll back

```bash
git revert --no-edit <commit>
python3 .github/skills/check-site/scripts/check_site.py
make deploy
python3 .github/skills/publish-site/scripts/verify_live.py
```

Always revert. Never rewrite commits that are already pushed.
