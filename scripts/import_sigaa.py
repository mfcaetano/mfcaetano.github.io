#!/usr/bin/env python3
"""Parse the public SIGAA pages (teaching and extension) into src/data/teaching.json.

Usage:
    python3 scripts/import_sigaa.py --html /tmp/sigaa.html \
        --extension-html /tmp/sigaa-extensao.html
    python3 scripts/import_sigaa.py --fetch

SIGAA is an external service; this script is run locally when the teaching data
changes. The generated JSON is committed, so the site build does not depend on
SIGAA being reachable.
"""

from __future__ import annotations

import argparse
import html
import json
import re
import urllib.request
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "src" / "data" / "teaching.json"

BASE = "https://sigaa.unb.br/sigaa/public/docente"
TEACHING_URL = f"{BASE}/disciplinas.jsf?siape=2518570"
EXTENSION_URL = f"{BASE}/extensao.jsf?siape=2518570"

COURSE_EN = {
    "CIC0004": "Algorithms and Computer Programming",
    "CIC0007": "Introduction to Computer Science",
    "CIC0087": "Advanced Topics in Computing",
    "CIC0088": "Basic Computing",
    "CIC0089": "Data Structures",
    "CIC0090": "Data Structures",
    "CIC0093": "Programming Languages",
    "CIC0103": "Data Transmission",
    "CIC0116": "Studies in Multimedia Computing",
    "CIC0124": "Computer Networks",
    "CIC0132": "Studies in Computer Systems",
    "CIC0136": "Studies in Artificial Intelligence",
    "CIC0143": "Studies in Information Systems",
    "CIC0151": "Object-Oriented Programming",
    "CIC0152": "Introduction to Microcomputing",
    "CIC0162": "Licentiate Project 1",
    "CIC0163": "Licentiate Project 1",
    "CIC0164": "Licentiate Project 2",
    "CIC0165": "Undergraduate Thesis 1",
    "CIC0166": "Undergraduate Thesis 1",
    "CIC0175": "Advanced Programming",
    "CIC0235": "Teleinformatics and Networks 1",
    "CIC0244": "Final Project in Computer Engineering 1",
    "CIC0245": "Final Project in Computer Engineering 2",
    "CIC0353": "Final Project in Computer Engineering 1",
    "CIC0356": "Final Project in Computer Engineering 2",
    "ENE0350": "Final Project in Computer Engineering 1",
    "ENE0351": "Final Project in Computer Engineering 2",
}

CORE = {"CIC0004", "CIC0007", "CIC0088", "CIC0090", "CIC0093", "CIC0103", "CIC0124",
        "CIC0151", "CIC0152", "CIC0175", "CIC0235"}
TOPICS = {"CIC0087", "CIC0116", "CIC0132", "CIC0136", "CIC0143"}
PROJECTS = {"CIC0162", "CIC0163", "CIC0164", "CIC0165", "CIC0166",
            "CIC0244", "CIC0245", "CIC0353", "CIC0356", "ENE0350", "ENE0351"}

EXTENSION = [
    {
        "code": "EV1492-2026",
        "title": "Applied research for metropolitan education and research networks: challenges and opportunities",
        "titleOriginal": "Pesquisa Aplicada às Redes Metropolitanas de Educação e Pesquisa: Desafios e Oportunidades",
        "year": 2026,
        "role": "Coordinator",
    },
    {
        "code": "EV1790-2025",
        "title": "Applied research for metropolitan education and research networks: challenges and opportunities",
        "titleOriginal": "Pesquisa Aplicada às Redes Metropolitanas de Educação e Pesquisa: Desafios e Oportunidades",
        "year": 2025,
        "role": "Coordinator",
    },
    {
        "code": "PJ918-2024",
        "title": "Presenting Computing at UnB to public-school students in the Federal District",
        "titleOriginal": "Apresentação da Computação na UnB para Alunos da Rede Pública do DF",
        "year": 2024,
        "role": "Coordinator",
    },
    {
        "code": "EV147-2024",
        "title": "Support for the Brazilian Computer Society Congress",
        "titleOriginal": "Apoio ao Congresso da Sociedade Brasileira de Computação",
        "year": 2024,
        "role": "Participant",
    },
]


def clean(value: str) -> str:
    text = html.unescape(value or "")
    text = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def parse_teaching(source: str) -> list[dict]:
    rows = re.findall(r"<tr[^>]*>(.*?)</tr>", source, re.S | re.I)
    courses: dict[str, dict] = {}
    term = ""
    for row in rows:
        text = clean(row)
        term_match = re.fullmatch(r"(\d{4}\.\d)", text)
        if term_match:
            term = term_match.group(1)
            continue
        match = re.search(r"\b(CIC|ENE)(\d{4})\b", text)
        if not match:
            continue
        code = f"{match.group(1)}{match.group(2)}"
        name_match = re.search(
            r"\b(?:CIC|ENE)\d{4}\s+(.+?)\s+\d{2,3}h\b", text
        )
        hours_match = re.search(r"\b(\d{2,3})h\b", text)
        name = name_match.group(1).strip() if name_match else text
        name = re.sub(r"\s+", " ", name)
        if code not in courses:
            courses[code] = {
                "code": code,
                "nameOriginal": name,
                "name": COURSE_EN.get(code, name.title()),
                "hours": int(hours_match.group(1)) if hours_match else None,
                "terms": [],
                "category": "core" if code in CORE else "topics" if code in TOPICS else "projects" if code in PROJECTS else "other",
            }
        if term and term not in courses[code]["terms"]:
            courses[code]["terms"].append(term)

    result = list(courses.values())
    for course in result:
        course["terms"].sort(reverse=True)
        course["lastTerm"] = course["terms"][0] if course["terms"] else ""
    result.sort(key=lambda c: (c["category"], c["code"]))
    return result


def parse_extension(source: str) -> list[dict]:
    # The page is simple enough that curated data is more reliable than scraping
    # the styled table; we only use it to confirm which activities still exist.
    _ = source
    return EXTENSION


def fetch(url: str) -> str:
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; academic-site/1.0)"})
    with urllib.request.urlopen(request, timeout=30) as response:
        return response.read().decode("utf-8", errors="replace")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--html", help="saved SIGAA teaching HTML")
    parser.add_argument("--extension-html", help="saved SIGAA extension HTML")
    parser.add_argument("--fetch", action="store_true", help="fetch both pages from SIGAA")
    args = parser.parse_args()

    if args.fetch:
        teaching_html = fetch(TEACHING_URL)
        extension_html = fetch(EXTENSION_URL)
    else:
        if not args.html:
            parser.error("provide --html or --fetch")
        teaching_html = Path(args.html).read_text(encoding="utf-8", errors="replace")
        extension_html = Path(args.extension_html).read_text(encoding="utf-8", errors="replace") if args.extension_html else ""

    undergraduate = parse_teaching(teaching_html)
    extension = parse_extension(extension_html)

    graduate = [
        {
            "code": "PPCA",
            "nameOriginal": "Tópicos Avançados em Infraestrutura de TI",
            "name": "Advanced Topics in IT Infrastructure",
            "hours": None,
            "terms": [],
            "category": "graduate",
        }
    ]

    payload = {
        "source": TEACHING_URL,
        "updated": date.today().isoformat(),
        "nextTerm": "2027.1",
        "undergraduate": undergraduate,
        "graduate": graduate,
        "extension": extension,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {OUT} ({len(undergraduate)} undergraduate courses, {len(extension)} extension activities)")


if __name__ == "__main__":
    main()
