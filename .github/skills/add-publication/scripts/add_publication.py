#!/usr/bin/env python3
"""Add a paper to the publications page. Standard library only, Python 3.9+.

    python3 .github/skills/add-publication/scripts/add_publication.py paper.json
    python3 .github/skills/add-publication/scripts/add_publication.py --replace paper.json

Writes the visible entry and the structured data in research/index.html, renumbers the list,
and updates the paper count in llms.txt. New papers go first within their year. With --replace,
the entry with the same URL or title is removed first, for a preprint that has been accepted.
Example input ("venue_line", "url", "code" and "image" are optional):

    {
      "title": "Learning to Reason Over Time: Timeline Self-Reflection for Improved Temporal Reasoning in Language Models",
      "authors": ["Adrián Bazaga", "Rexhina Blloshmi", "Bill Byrne", "Adrià de Gispert"],
      "year": 2025,
      "badge": "ACL",
      "venue": "Association for Computational Linguistics (ACL)",
      "venue_line": "Association for Computational Linguistics (ACL), Main",
      "journal": false,
      "category": "reasoning",
      "url": "https://arxiv.org/abs/2504.05258",
      "code": "https://github.com/AdrianBZG/TISER",
      "image": "/assets/img/research/papers/tiser.png"
    }

"venue_line" is the text shown under the authors, when it says more than "venue": the track, an
award, or "Preprint" for a paper whose venue is "arXiv preprint". "journal" is true for a journal.
"""
import json
import re
import sys
from html import escape, unescape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
PAGE, LLMS = ROOT / "research/index.html", ROOT / "llms.txt"
OWNER = "Adrián Bazaga"
CATEGORIES = {"geometric", "post-training", "reasoning", "science", "structured", "other"}
ITEM = '        { "@type": "ListItem", "position": '
NEW_TAB = 'target="_blank" rel="noopener noreferrer"'


def same_paper(paper, title, url):
    return title.casefold() == paper["title"].casefold() or bool(url and url == paper.get("url"))


def listed_items(page):
    """The structured-data entries as text, with the span of the page they occupy."""
    start = page.index('"itemListElement": [\n', page.index('"@id": "https://bazaga.ai/research/#publications",')) + len('"itemListElement": [\n')
    end = page.index("\n      ]", start)
    return re.split(r",\n(?=" + re.escape(ITEM) + ")", page[start:end]), start, end


def parse(item):
    return json.loads(item)["item"]


def is_listed(page, paper):
    return any(same_paper(paper, parse(item)["name"], parse(item).get("url")) for item in listed_items(page)[0])


def remove(page, paper):
    items, start, end = listed_items(page)
    page = page[:start] + ",\n".join(item for item in items if not same_paper(paper, parse(item)["name"], parse(item).get("url"))) + page[end:]
    for entry in re.findall(r'        <div class="rx-pub" .*?\n        </div>\n', page, re.S):
        title = re.search(r'<div class="rx-pub-title">(?:<a href="([^"]*)"[^>]*>)?(.*?)(?:</a>)?</div>', entry)
        if same_paper(paper, unescape(title.group(2)), unescape(title.group(1) or "")):
            page = page.replace(entry, "", 1)
    return re.sub(r'        <h2 class="rx-year-head">\d+</h2>\n\n?(?=        <h2|      </div>)', "", page)


def validate(paper, page, replacing):
    problems = [f'"{key}" is missing' for key in ("title", "authors", "year", "badge", "venue", "journal", "category") if paper.get(key) in (None, "", [])]
    if problems:
        return problems
    if paper["authors"].count(OWNER) != 1:
        problems.append(f'"authors" must list "{OWNER}" once, spelled exactly like that')
    if paper["category"] not in CATEGORIES:
        problems.append(f'"category" must be one of: {", ".join(sorted(CATEGORIES))}')
    problems += [f'"{key}" must start with https://' for key in ("url", "code") if paper.get(key) and not paper[key].startswith("https://")]
    if paper.get("image") and not (ROOT / paper["image"].lstrip("/")).exists():
        problems.append(f'{paper["image"]} does not exist: add the figure first')
    if is_listed(page, paper) != replacing:
        problems.append("no listed paper has this title or URL, so there is nothing to replace" if replacing else "this paper is already listed: use --replace to update it")
    return problems


def structured_data(paper):
    quote = lambda value: json.dumps(str(value), ensure_ascii=False)
    lines = ['"@type": "ScholarlyArticle"', f'"name": {quote(paper["title"])}', f'"datePublished": {quote(paper["year"])}']
    if paper.get("url"):
        lines.append(f'"url": {quote(paper["url"])}')
    if paper.get("image"):
        lines.append(f'"image": {quote("https://bazaga.ai/" + paper["image"].lstrip("/"))}')
    people = ['{ "@id": "https://bazaga.ai/#person" }' if name == OWNER else f'{{ "@type": "Person", "name": {quote(name)} }}' for name in paper["authors"]]
    lines.append('"author": [\n            ' + ",\n            ".join(people) + "\n          ]")
    lines.append(f'"isPartOf": {{ "@type": "{"Periodical" if paper["journal"] else "CreativeWork"}", "name": {quote(paper["venue"])} }}')
    return ITEM + '0, "item": {\n          ' + ",\n          ".join(lines) + "\n        }}"


def visible_entry(paper):
    title = escape(paper["title"], quote=False)
    if paper.get("url"):
        title = f'<a href="{escape(paper["url"])}" {NEW_TAB}>{title}</a>'
    authors = ", ".join(f'<span class="rx-me">{name}</span>' if name == OWNER else escape(name, quote=False) for name in paper["authors"])
    links = ""
    if paper.get("url"):
        label = '<i class="ai ai-arxiv"></i> arXiv' if "arxiv.org" in paper["url"] else '<i class="fas fa-file-alt"></i> Paper'
        links += f'<a href="{escape(paper["url"])}" {NEW_TAB}>{label}</a>'
    if paper.get("code"):
        links += f'<a href="{escape(paper["code"])}" {NEW_TAB}><i class="fab fa-github"></i> Code</a>'
    return "\n".join(filter(None, [
        f'        <div class="rx-pub" data-category="{paper["category"]}">',
        f'          <div class="rx-pub-venue"><span class="rx-badge">{escape(paper["badge"])}</span><span class="rx-pub-year">{paper["year"]}</span></div>',
        "          <div>",
        f'            <div class="rx-pub-title">{title}</div>',
        f'            <div class="rx-pub-authors">{authors}</div>',
        f'            <div class="rx-pub-venue-line">{escape(paper.get("venue_line") or paper["venue"], quote=False)}</div>',
        links and f'            <div class="rx-link-btns">{links}</div>',
        "          </div>",
        "        </div>",
    ])) + "\n"


def add_structured_data(page, paper):
    items, start, end = listed_items(page)
    newer = sum(int(parse(item)["datePublished"]) > paper["year"] for item in items)
    items.insert(newer, structured_data(paper))
    items = [re.sub(r'("position": )\d+', rf"\g<1>{number}", item, count=1) for number, item in enumerate(items, 1)]
    page = page[:start] + ",\n".join(items) + page[end:]
    return re.sub(r'("numberOfItems": )\d+', rf"\g<1>{len(items)}", page, count=1), newer + 1, len(items)


def add_visible_entry(page, paper):
    heading = '        <h2 class="rx-year-head">{}</h2>\n'
    entry, years = visible_entry(paper), [int(y) for y in re.findall(r'<h2 class="rx-year-head">(\d+)</h2>', page)]
    if paper["year"] in years:
        spot = heading.format(paper["year"])
        return page.replace(spot, spot + entry, 1)
    group, older = heading.format(paper["year"]) + entry, [y for y in years if y < paper["year"]]
    if older:
        spot = heading.format(max(older))
        return page.replace(spot, group + "\n" + spot, 1)
    end = page.index("      </div>\n    </div>\n  </section>", page.index('<div class="rx-pub-list">'))
    return page[:end] + "\n" + group + page[end:]


def main():
    arguments = sys.argv[1:]
    replacing = "--replace" in arguments
    if replacing:
        arguments.remove("--replace")
    if len(arguments) != 1 or arguments[0].startswith("-"):
        sys.exit(__doc__.strip())
    paper, page = json.loads(Path(arguments[0]).read_text(encoding="utf-8")), PAGE.read_text(encoding="utf-8")
    problems = validate(paper, page, replacing)
    if problems:
        sys.exit("Nothing was changed:\n  " + "\n  ".join(problems))
    if replacing:
        page = remove(page, paper)
    page, position, total = add_structured_data(add_visible_entry(page, paper), paper)
    llms, counted = re.subn(r"full list of \d+ publications", f"full list of {total} publications", LLMS.read_text(encoding="utf-8"))
    if not counted:
        sys.exit("Nothing was changed: llms.txt no longer says 'full list of N publications'")
    PAGE.write_text(page, encoding="utf-8")
    LLMS.write_text(llms, encoding="utf-8")
    print(f"{'Replaced; now' if replacing else 'Added as'} paper {position} of {total}, under {paper['year']}. Continue with the steps in SKILL.md.")


if __name__ == "__main__":
    main()
