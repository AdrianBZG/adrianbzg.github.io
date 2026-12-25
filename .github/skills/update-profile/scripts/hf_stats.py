#!/usr/bin/env python3
"""Current facts about a Hugging Face model, for copy that quotes its numbers.

    python3 .github/skills/update-profile/scripts/hf_stats.py microsoft/Aion-1.0-Instruct-2.3B

Standard library only, Python 3.9+.
"""
import datetime as dt
import json
import sys
import urllib.error
import urllib.parse
import urllib.request

API = "https://huggingface.co/api/models"


def get(path, **params):
    query = urllib.parse.urlencode(params, doseq=True)
    request = urllib.request.Request(f"{API}{path}?{query}", headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def day(date):
    return f"{date.day} {date:%B %Y}"


def main():
    if len(sys.argv) != 2 or "/" not in sys.argv[1]:
        sys.exit(__doc__.strip())
    model, owner = sys.argv[1], sys.argv[1].split("/")[0]
    try:
        info = get(f"/{model}", **{"expand[]": ["createdAt", "downloads", "downloadsAllTime", "likes", "cardData", "childrenModelCount"]})
        kinds = {kind: count for kind, count in info["childrenModelCount"].items() if count}
        own = sum(len(get("", author=owner, filter=f"base_model:{kind}:{model}", limit=100)) for kind in kinds)
    except urllib.error.HTTPError as error:
        sys.exit(f"Hugging Face returned {error.code} for {model}. Check the name, and that the model is public.")

    today, released = dt.datetime.now(dt.timezone.utc).date(), dt.date.fromisoformat(info["createdAt"][:10])
    weeks, days = divmod((today - released).days, 7)
    print(f"{model} on {day(today)}")
    print(f"  released   {day(released)}, {weeks} weeks and {days} days ago")
    print(f"  downloads  {info['downloadsAllTime']:,} in total")
    print(f"             {info['downloads']:,} in the last 30 days, which is the only figure the model page shows")
    print(f"  community  {sum(kinds.values()) - own} models built on it, not counting {owner}'s own ({', '.join(f'{count} {kind}' for kind, count in kinds.items()) or 'none'} listed)")
    print(f"  likes      {info['likes']:,}")
    print(f"  license    {(info.get('cardData') or {}).get('license', 'not stated')}")


if __name__ == "__main__":
    main()
