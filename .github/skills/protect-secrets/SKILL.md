---
name: protect-secrets
description: Keep API keys, tokens, passwords, private keys and confidential information out of this public repository and its website. Use before every commit, push or deploy, when adding a script, embed, API, config file or screenshot, when asked whether anything sensitive is exposed, or when a secret may have leaked.
---

# Protect secrets

This repository is public, and so is every commit in its history. A secret is exposed from the moment it is pushed, even if the next commit removes it.

## Before every commit and every deploy

```bash
python3 .github/skills/protect-secrets/scripts/scan_secrets.py
```

It reads the files git would commit, what is staged, and every commit that is not pushed yet. It says where a secret is, but never prints it. If it fails, stop and go to [When something is found](#when-something-is-found).

It recognizes known formats and values that look random. It cannot recognize a password in a sentence, or read text inside images and PDFs. So once it passes, read the changes yourself with `git diff origin/master`, which covers committed and staged work, and look at every image you add.

`make deploy` runs the same scan and stops if it fails.

## Rules

- **This website cannot keep a secret.** It has no server, so every visitor can read everything it uses. If a feature needs a private key, do not add it. Tell the user, and suggest a way that needs no key, or a service that keeps the key on its own server.
- **Never write a secret down**: not in a file, a commit message, a command or a reply. If the user pastes one, do not repeat it.
- **Keep credentials for local tools outside the repository**, in the system keychain or an environment variable. `.gitignore` covers the usual files, but only as a safety net.
- **Stage files by name.** `git add -A` also picks up files that nobody meant to publish. Anything outside a folder that starts with a dot is served on bazaga.ai too.
- **Unannounced work is confidential too**: internal Microsoft links, code names, and results or dates that are not public yet. [update-profile](../update-profile/SKILL.md) says how to check.
- **Some values are public on purpose**: the Google Analytics ID (`G-…`), the email address and the `integrity` hashes.

## When something is found

**Only in a file.** Take it out and scan again.

**In a commit that is not pushed.** Removing it in a new commit is not enough, because both would be published.

1. Take it out of the files.
2. Run `git reset --soft origin/master`. This undoes every unpushed commit and keeps all the changes.
3. Commit them again in the same pieces, with the same messages, and scan again.
4. If you were publishing, go back to step 1 of [publish-site](../publish-site/SKILL.md), because the reset also undoes a merge of `gh-pages`.
5. Tell the user what you rebuilt and why. The secret was not exposed, so it needs revoking only if it was shared some other way.

**Already pushed.** Treat it as stolen. Tell the user at once what it is and where, so that they can revoke it with the provider. Then remove it from the files in a normal commit. Do not rewrite the history: a revoked secret is useless, and copies of the old commits stay around anyway.

**A false alarm.** Tell the user why it is harmless, and make the pattern in [scan_secrets.py](scripts/scan_secrets.py) more precise.

If GitHub blocks a push because it contains a secret, handle it the same way. Never use the link that bypasses the block.

To find out whether anything has ever leaked, add `--history`. It reads every commit on every branch.

## Commits made by hand

A skill only guides agents. To make git run the scan before every commit on this computer, the user can install it once as a hook. Offer it, but do not install it unasked.

```bash
ln -s ../../.github/skills/protect-secrets/scripts/scan_secrets.py .git/hooks/pre-commit
```
