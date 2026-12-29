#!/usr/bin/env python3
"""
Weekly automated updater for PruthviVERSE.
Fetches public entertainment/fandom RSS feeds, matches stories to PruthviVERSE realms,
and injects new dispatches into index.html (deduplicated by title).
"""

import datetime
import html
import json
import re
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INDEX_PATH = ROOT / "index.html"

FEEDS = [
    "https://www.comicsbeat.com/feed/",
    "https://www.themarysue.com/feed/",
    "https://reactormag.com/feed/",
]

REALM_KEYWORDS = {
    "spiderverse": ["spider-verse", "spiderverse", "miles morales", "beyond the spider-verse", "prowler"],
    "dc": ["batman", "superman", "gotham", "dcu", "dc studios", "supergirl", "clayface", "justice league"],
    "marvel": ["marvel", "avengers", "doomsday", "secret wars", "doctor doom", "mcu", "x-men", "spider-man"],
    "starwars": ["star wars", "ahsoka", "andor", "mandalorian", "jedi", "sith", "lucasfilm", "mortis"],
    "dune": ["dune", "arrakis", "messiah", "villeneuve", "atreides", "fremen"],
    "lotr": ["lord of the rings", "tolkien", "gollum", "middle-earth", "rings of power", "shire"],
    "strangerthings": ["stranger things", "hawkins", "upside down", "vecna", "duffer"],
}


def detect_realm(text: str) -> str | None:
    low = text.lower()
    for realm, keywords in REALM_KEYWORDS.items():
        if any(kw in low for kw in keywords):
            return realm
    return None


def clean_text(raw: str) -> str:
    txt = re.sub(r"<[^>]+>", " ", raw or "")
    txt = html.unescape(txt)
    return re.sub(r"\s+", " ", txt).strip()


def fetch_candidates(max_items: int = 4) -> list[dict]:
    found = []
    for url in FEEDS:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "PruthviVERSE-Bot/1.0"})
            with urllib.request.urlopen(req, timeout=12) as resp:
                data = resp.read()
            root = ET.fromstring(data)
            for item in root.findall(".//item")[:20]:
                title = clean_text(item.findtext("title", ""))
                desc = clean_text(item.findtext("description", ""))
                link = clean_text(item.findtext("link", ""))
                if not title:
                    continue
                realm = detect_realm(f"{title} {desc}")
                if not realm:
                    continue
                found.append({
                    "realm": realm,
                    "title": title[:115],
                    "excerpt": (desc[:155] + "…") if len(desc) > 155 else (desc or title),
                    "link": link,
                })
                if len(found) >= max_items:
                    return found
        except Exception as exc:
            print(f"Skipping {url}: {exc}")
    return found


def main() -> None:
    content = INDEX_PATH.read_text(encoding="utf-8")
    candidates = fetch_candidates(max_items=4)
    if not candidates:
        print("No matching realm dispatches found.")
        return

    today = datetime.date.today().strftime("%b %d, %Y")
    new_blocks = []
    for idx, c in enumerate(candidates):
        if c["title"] in content:
            continue
        uid = f"d_auto_{datetime.date.today().strftime('%Y%m%d')}_{idx}"
        block = {
            "id": uid,
            "realm": c["realm"],
            "type": "News & Spec",
            "title": c["title"],
            "excerpt": c["excerpt"],
            "content": [
                c["excerpt"],
                f"Automated weekly dispatch curated on {today}. Source: {c['link']}",
            ],
            "author": "PruthviVERSE Bot",
            "authorRole": "Weekly Archivist",
            "readTime": "2 min",
            "timeAgo": today,
            "upvotes": 1,
            "spoiler": False,
            "linkedWiki": [],
            "comments": [],
        }
        new_blocks.append("      " + json.dumps(block, ensure_ascii=False))

    if not new_blocks:
        print("All fetched dispatches already exist in index.html.")
        return

    marker = "    const SEED_DISPATCHES = ["
    assert marker in content, "Could not find SEED_DISPATCHES in index.html"
    replacement = marker + "\n" + ",\n".join(new_blocks) + ","
    updated = content.replace(marker, replacement, 1)
    INDEX_PATH.write_text(updated, encoding="utf-8")
    print(f"Added {len(new_blocks)} new weekly dispatches.")


if __name__ == "__main__":
    main()
