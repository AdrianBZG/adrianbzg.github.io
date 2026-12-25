#!/usr/bin/env python3
"""Static checks for bazaga.ai. Standard library only, Python 3.9+.

    python3 .github/skills/check-site/scripts/check_site.py           # offline, instant
    python3 .github/skills/check-site/scripts/check_site.py --links   # also test external links

FAIL means broken or out of step, and exits 1. WARN needs a person to decide.
"""
import argparse
import datetime as dt
import json
import re
import subprocess
import sys
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
DEPLOYED = "origin/gh-pages"
HOME, PAPERS, ERROR = PAGES = ["index.html", "research/index.html", "404.html"]
CARD = "assets/img/og-card-1200x630"
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}
# Venues the bio and page descriptions list by name. A paper at one of them must show up there too.
HEADLINE_VENUES = {"NeurIPS", "ICLR", "ICML", "ACL", "EMNLP", "NAACL", "COLM", "AAAI", "TMLR", "JMLR"}
# Papers whose published version has a different title from the one on arXiv. The site uses the published title.
RETITLED = {"2104.07010"}

failures = warnings = 0


def check(problems, label):
    """Pass when `problems` is empty; otherwise fail and list them."""
    global failures
    problems = [p for p in problems if p]
    failures += bool(problems)
    print(("FAIL  " if problems else "PASS  ") + label)
    for problem in problems:
        print(f"        {problem}")


def warn(message):
    global warnings
    warnings += 1
    print(f"WARN  {message}")


class Node:
    def __init__(self, tag, attrs, parent):
        self.tag, self.attrs, self.parent, self.children = tag, attrs, parent, []

    def walk(self):
        yield self
        for child in self.children:
            if isinstance(child, Node):
                yield from child.walk()

    def all(self, tag=None, cls=None):
        return [n for n in self.walk() if (not tag or n.tag == tag) and (not cls or n.has_class(cls))]

    def texts(self, tag=None, cls=None):
        return [" ".join(n.text().split()) for n in self.all(tag, cls)]

    def text(self):
        return "".join(c if isinstance(c, str) else c.text() for c in self.children)

    def has_class(self, name):
        return name in (self.attrs.get("class") or "").split()

    def inside(self, name):
        node = self.parent
        while node and not node.has_class(name):
            node = node.parent
        return bool(node)


class Page(HTMLParser):
    """A small DOM, plus any markup errors met while building it."""

    def __init__(self, source):
        super().__init__(convert_charrefs=True)
        self.source, self.errors = source, []
        self.root = self.open = Node("#root", {}, None)
        self.feed(source)
        if self.open is not self.root:
            self.errors.append(f"<{self.open.tag}> is never closed")

    def handle_starttag(self, tag, attrs):
        node = Node(tag, dict(attrs), self.open)
        self.open.children.append(node)
        if tag not in VOID:
            self.open = node

    def handle_startendtag(self, tag, attrs):
        self.open.children.append(Node(tag, dict(attrs), self.open))

    def handle_endtag(self, tag):
        if tag in VOID:
            return
        if self.open.tag == tag:
            self.open = self.open.parent
        else:
            self.errors.append(f"line {self.getpos()[0]}: unexpected </{tag}>, <{self.open.tag}> is open")

    def handle_data(self, data):
        self.open.children.append(data)

    def all(self, tag=None, cls=None):
        return self.root.all(tag, cls)

    def texts(self, tag=None, cls=None):
        return self.root.texts(tag, cls)

    def meta(self, name):
        return next((n.attrs.get("content", "") for n in self.all("meta") if name in (n.attrs.get("name"), n.attrs.get("property"))), "")

    def graph(self, kind):
        """The first structured-data node of this type, or an empty dict."""
        for script in self.all("script"):
            if script.attrs.get("type") == "application/ld+json":
                for node in json.loads(script.text())["@graph"]:
                    if node["@type"] == kind:
                        return node
        return {}


def first(items):
    return items[0] if items else ""


def visible_text(page):
    return " ".join(first(page.all("main")).text().split()) if page.all("main") else ""


def read(path):
    return (ROOT / path).read_text(encoding="utf-8")


def deployed(path):
    """The file as last published, or None if it (or the remote branch) doesn't exist."""
    run = subprocess.run(["git", "show", f"{DEPLOYED}:{path}"], cwd=ROOT, capture_output=True)
    return run.stdout if run.returncode == 0 else None


def check_history():
    run = subprocess.run(["git", "rev-list", "--count", f"HEAD..{DEPLOYED}"], cwd=ROOT, capture_output=True, text=True)
    if run.returncode:
        warn(f"{DEPLOYED} is not available, so changes since the last deploy were not checked: run git fetch origin")
        return
    missing = int(run.stdout)
    check([missing and f"{DEPLOYED} has {missing} commit(s) that this branch lacks, and deploying would erase them: git merge {DEPLOYED}"], "this branch includes everything already published")


def check_markup(name, page, home):
    ids = [n.attrs["id"] for n in page.all() if "id" in n.attrs]
    problems = page.errors + [f'id "{i}" is used more than once' for i in sorted(set(ids)) if ids.count(i) > 1]
    problems += [f"expected one <{tag}>, found {len(page.all(tag))}" for tag in ("main", "h1") if len(page.all(tag)) != 1]
    for img in page.all("img"):
        src = img.attrs.get("src")
        if "alt" not in img.attrs:
            problems.append(f"{src} has no alt attribute")
        if not (img.attrs.get("width") and img.attrs.get("height")) and not img.inside("rx-card-media"):
            problems.append(f"{src} has no width and height, so the page jumps when it loads")
    for link in page.all("a"):
        href = link.attrs.get("href") or ""
        if link.attrs.get("target") == "_blank" and "noopener" not in (link.attrs.get("rel") or ""):
            problems.append(f"{href} opens a new tab without rel=noopener")
        if link.all("strong") or link.all("em"):
            problems.append(f"the link to {href} looks like plain text: put <strong> or <em> around the link, not inside it")
        path, _, anchor = href.partition("#")
        target = {"": page, "/": home}.get(path)
        if anchor and target and not any(n.attrs.get("id") == anchor for n in target.all()):
            problems.append(f"{href} points at a section that doesn't exist")
    own_urls = re.sub(r"https?://(?!bazaga\.ai/)[^\s\"']+", "", page.source)
    problems += [f"{p} does not exist" for p in sorted(set(re.findall(r"/(assets/[^\s\"'?#,)]+)", own_urls))) if not (ROOT / p).exists()]
    check(problems, f"{name}: markup, images, links and assets")


def check_shared_parts(pages):
    problems = []
    for label, part in {
        "navigation": lambda p: [n.text().strip() or n.tag for n in p.all(cls="nav-link")],
        "footer": lambda p: re.search(r"<footer.*?</footer>", p.source, re.S).group(0),
    }.items():
        problems += [f"{name} has a different {label} from {HOME}" for name in PAGES[1:] if part(pages[name]) != part(pages[HOME])]
    check(problems, "navigation and footer match on all pages")


def check_cache_keys(pages):
    problems, keys = [], {}
    for name, page in pages.items():
        for asset, key in re.findall(r"/(assets/[^\s\"'?#,)]+)(?:\?v=(\d+))?", page.source):
            keys.setdefault(asset, {}).setdefault(key or "none", set()).add(name)
    live_html = "".join((deployed(name) or b"").decode() for name in PAGES)
    for asset, used in sorted(keys.items()):
        if len(used) > 1:
            problems.append(f"{asset} has different ?v= keys: " + ", ".join(f"{k} in {'/'.join(sorted(v))}" for k, v in used.items()))
        old, key = deployed(asset), next(iter(used))
        if old is not None and (ROOT / asset).exists() and old != (ROOT / asset).read_bytes():
            if re.search(re.escape(asset) + (r"(?!\?v=)" if key == "none" else rf"\?v={key}\b"), live_html):
                problems.append(f"{asset} changed but its URL did not, so visitors keep the cached copy for four hours: bump ?v= everywhere it is used")
    check(problems, "changed assets have a new cache key")


def check_publications(pages, llms):
    page, problems = pages[PAPERS], []
    listed = page.graph("ItemList")
    names, shown = [i["item"]["name"] for i in listed["itemListElement"]], page.texts(cls="rx-pub-title")
    if names != shown:
        mismatch = next((pair for pair in zip(names, shown) if pair[0] != pair[1]), f"{len(names)} and {len(shown)} papers")
        problems.append(f"structured data and page differ: {mismatch}")
    if [i["position"] for i in listed["itemListElement"]] != list(range(1, len(names) + 1)) or listed["numberOfItems"] != len(names):
        problems.append("structured data positions or numberOfItems are wrong")
    heading, years = None, []
    for node in page.all():
        if node.has_class("rx-year-head"):
            heading = node.text().strip()
            years.append(heading)
        elif node.has_class("rx-pub-year") and node.text().strip() != heading:
            problems.append(f"a {node.text().strip()} paper is listed under {heading}")
    if years != sorted(set(years), reverse=True):
        problems.append(f"year headings are not newest first: {years}")
    count = re.search(r"full list of (\d+) publications", llms)
    if not count or int(count.group(1)) != len(shown):
        problems.append(f"llms.txt should say 'full list of {len(shown)} publications'")
    for card in pages[HOME].all(cls="rx-paper"):
        link = first([n.attrs["href"] for n in card.all("a")])
        problems += [f"the homepage card for {link} is missing from {where}" for where, text in ((PAPERS, page.source), ("llms.txt", llms)) if link not in text]
    bio = next((t for t in pages[HOME].texts("p") if "work published at" in t), "")
    places = {"index.html bio": bio, "llms.txt background": "\n".join(re.findall(r"^- Published at.*", llms, re.M)),
              "research description": page.meta("description"), "research og:description": page.meta("og:description")}
    badges = page.texts(cls="rx-badge")
    for venue in sorted(HEADLINE_VENUES):
        if any(re.match(rf"{venue}\b(?!-W)", badge) for badge in badges):  # workshops (ICLR-W) do not count
            problems += [f"{venue} is missing from the {where}" for where, text in places.items() if not re.search(rf"\b{venue}\b", text)]
    check(problems, f"publications agree everywhere ({len(shown)} papers)")


def check_role(pages, llms):
    home, title = pages[HOME], pages[HOME].graph("Person").get("jobTitle", "")
    places = {
        "index.html <title>": first(home.texts("title")),
        "index.html og:title": home.meta("og:title"),
        "index.html og:description": home.meta("og:description"),
        "index.html og:image:alt": home.meta("og:image:alt"),
        "index.html structured data (profile name)": home.graph("ProfilePage").get("name", ""),
        "index.html structured data (person description)": home.graph("Person").get("description", ""),
        "index.html hero": first(home.texts(cls="rx-hero-role")),
        "index.html photo alt text": first([n.attrs.get("alt", "") for n in home.all("img") if n.inside("rx-hero-photo")]),
        "index.html about": first(home.texts(cls="rx-lead")),
        "index.html experience": first(home.texts(cls="rx-exp-role")),
        "research/index.html structured data": pages[PAPERS].graph("Person").get("jobTitle", ""),
        "research/index.html og:image:alt": pages[PAPERS].meta("og:image:alt"),
        "404.html description": pages[ERROR].meta("description"),
        "social card": read(f"{CARD}.svg"),
        "llms.txt": llms, "README.md": read("README.md"), "robots.txt": read("robots.txt"),
    }
    check([f"missing from {where}" for where, text in places.items() if title not in text], f'current role is "{title}" everywhere')


def check_metadata(pages):
    problems = []
    for name in (HOME, PAPERS):
        page = pages[name]
        for field in ("title", "description", "image"):
            if page.meta(f"og:{field}") != page.meta(f"twitter:{field}"):
                problems.append(f"{name}: og:{field} and twitter:{field} differ")
        if page.texts("title")[0] != page.meta("og:title"):
            problems.append(f"{name}: <title> and og:title differ")
        if not 50 <= len(page.meta("description")) <= 170:
            problems.append(f"{name}: description is {len(page.meta('description'))} characters, aim for 120 to 160")
    check(problems, "search and social metadata")
    svg, png = deployed(f"{CARD}.svg"), deployed(f"{CARD}.png")
    if svg and svg != (ROOT / f"{CARD}.svg").read_bytes() and png == (ROOT / f"{CARD}.png").read_bytes():
        check(["the SVG changed but the PNG did not: use the update-social-card skill"], "social card export")


def check_dates(pages):
    today = dt.date.today()
    dates = [dt.datetime.strptime(t, "%B %Y").date() for t in pages[HOME].texts(cls="rx-news-date")]
    check([] if dates == sorted(dates, reverse=True) else ["news items are not newest first"], "news is newest first")
    problems, ns = [], {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    old = (deployed("sitemap.xml") or b"").decode()
    for url in ET.fromstring(read("sitemap.xml")).findall("s:url", ns):
        loc, modified = url.find("s:loc", ns).text, url.find("s:lastmod", ns).text
        if dt.date.fromisoformat(modified) > today:
            problems.append(f"{loc} was last modified in the future ({modified})")
        name = loc.replace("https://bazaga.ai/", "") + "index.html"
        before = deployed(name)
        if before and visible_text(Page(before.decode())) != visible_text(pages[name]) and f"{loc}</loc>\n<lastmod>{modified}<" in old and modified != today.isoformat():
            warn(f"{name} has new content, but its sitemap.xml lastmod is still {modified}")
    check(problems, "sitemap.xml")
    if f"© {today.year}" not in pages[HOME].source:
        warn(f"the footer does not say © {today.year}")


def check_titles(page):
    """Compare the title of every paper that links to arXiv with the one arXiv has."""
    ours = {}
    for entry in page.all(cls="rx-pub"):
        link = first([n.attrs["href"] for n in entry.all("a") if "arxiv.org/abs/" in n.attrs.get("href", "")])
        if link:
            ours[link.rsplit("/", 1)[1]] = first(entry.texts(cls="rx-pub-title"))
    try:
        with urllib.request.urlopen(f"https://export.arxiv.org/api/query?max_results={len(ours)}&id_list={','.join(ours)}", timeout=30) as response:
            feed = ET.fromstring(response.read())
    except (OSError, ET.ParseError) as error:
        warn(f"could not compare paper titles with arXiv ({error})")
        return
    different, ns = 0, {"a": "http://www.w3.org/2005/Atom"}
    for entry in feed.findall("a:entry", ns):
        number = re.sub(r"v\d+$", "", entry.find("a:id", ns).text.rsplit("/", 1)[1])
        theirs = " ".join(entry.find("a:title", ns).text.split())
        if number not in RETITLED and re.findall(r"\w+", ours.get(number, "").casefold()) != re.findall(r"\w+", theirs.casefold()):
            different += 1
            warn(f"{number} has another title on arXiv, so check which one was published\n        arXiv: {theirs}\n        site:  {ours.get(number)}")
    if not different:
        check([], f"paper titles match arXiv ({len(ours)})")


def check_links(pages, llms):
    links = {}
    for name, page in pages.items():
        for node in page.all("a"):
            if (node.attrs.get("href") or "").startswith("http"):
                links.setdefault(node.attrs["href"], set()).add(name)
    for url in re.findall(r"\((https?://[^)\s]+)\)", llms):
        links.setdefault(url, set()).add("llms.txt")

    def fetch(url):
        agent = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0 Safari/537.36"
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": agent}), timeout=30) as response:
                return url, response.status
        except urllib.error.HTTPError as error:
            return url, error.code
        except Exception as error:
            return url, type(error).__name__

    with ThreadPoolExecutor(8) as pool:
        results = list(pool.map(fetch, links))
    check([f"{status} {url} ({', '.join(sorted(links[url]))})" for url, status in results if status in (404, 410)], f"external links ({len(links)})")
    for url, status in results:
        if status not in (200, 404, 410):
            warn(f"could not check {url} ({status}); some sites block scripts, so open it in a browser")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--links", action="store_true", help="also request every external link and compare paper titles with arXiv")
    args = parser.parse_args()
    pages, llms = {name: Page(read(name)) for name in PAGES}, read("llms.txt")
    for name, page in pages.items():
        check_markup(name, page, pages[HOME])
    check_shared_parts(pages)
    check_history()
    check_cache_keys(pages)
    check_publications(pages, llms)
    check_role(pages, llms)
    check_metadata(pages)
    check_dates(pages)
    if args.links:
        check_titles(pages[PAPERS])
        check_links(pages, llms)
    print(f"\n{failures} failed, {warnings} to review")
    sys.exit(bool(failures))


if __name__ == "__main__":
    main()
