#!/usr/bin/env python3
"""Import public data from a Lattes CV XML export into the site's JSON files.

The raw XML is never copied into the repository. Only the fields listed here
are emitted, and a privacy guard refuses to write CPF, RG, birth date or the
personal e-mail address.

Usage:
    python3 scripts/import_lattes.py --xml ~/dados/lattes.xml
"""

from __future__ import annotations

import argparse
import html
import json
import re
import unicodedata
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUT = ROOT / "src" / "data"

def collect_sensitive_values(root: ET.Element) -> set[str]:
    """Read the values that must never reach the generated JSON.

    They come from the XML itself, so the repository never needs to store CPF,
    RG, birth date or the personal e-mail address.
    """
    general = root.find("DADOS-GERAIS")
    values: set[str] = set()
    if general is None:
        return values
    for key in ("CPF", "NUMERO-IDENTIDADE", "NUMERO-DO-PASSAPORTE", "DATA-NASCIMENTO"):
        value = attr(general, key)
        if value:
            values.add(value)
    for address in general.findall("ENDERECO"):
        for email in re.findall(r"[\w.+-]+@[\w.-]+", attr(address, "ELETRONICO")):
            if not email.lower().endswith("@unb.br"):
                values.add(email)
    return {value for value in values if len(value) >= 5}


# --------------------------------------------------------------------------- #
# text helpers
# --------------------------------------------------------------------------- #

def clean(value: str | None) -> str:
    if not value:
        return ""
    text = html.unescape(html.unescape(value))
    text = unicodedata.normalize("NFC", text)
    text = text.replace("\xa0", " ").replace("\u200b", "")
    text = re.sub(r"[ \t\r\n]+", " ", text)
    return text.strip()


def attr(el: ET.Element | None, key: str, default: str = "") -> str:
    if el is None:
        return default
    return clean(el.get(key, default))


def year_of(value: str) -> int | None:
    match = re.search(r"(19|20)\d{2}", value or "")
    return int(match.group(0)) if match else None


def slugify(value: str, max_len: int = 60) -> str:
    text = unicodedata.normalize("NFKD", value)
    text = "".join(c for c in text if not unicodedata.combining(c))
    text = text.lower()
    text = re.sub(r"[^a-z0-9]+", "-", text).strip("-")
    return text[:max_len].strip("-") or "item"


def month_label(value: str) -> str:
    match = re.fullmatch(r"(\d{4})-(\d{2})", value or "")
    if not match:
        return value or ""
    months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
              "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    year, month = match.groups()
    return f"{months[int(month) - 1]} {year}"


def span(start: str, end: str, current: bool) -> str:
    start_label = month_label(start) if start else ""
    if current or not end:
        return f"{start_label} – present" if start_label else "Present"
    end_label = month_label(end)
    if start_label and end_label:
        return f"{start_label} – {end_label}"
    return start_label or end_label


def join_nonempty(*values: str) -> str:
    return "".join(v for v in values if v)


def bib_name(full: str) -> str:
    """Return a BibTeX-friendly "Surname, Given" name.

    Lattes author names are inconsistent: some arrive as "SURNAME, GIVEN",
    others as "Given Surname", and Brazilian names may end in Filho/Neto/Júnior.
    """
    name = clean(full)
    if not name:
        return ""
    if "," in name:
        return name
    parts = [p for p in name.split(" ") if p]
    if len(parts) <= 1:
        return parts[0]
    surname_start = len(parts) - 1
    if parts[-1].lower() in {"filho", "neto", "junior", "júnior", "jr"} and len(parts) >= 2:
        surname_start = len(parts) - 2
    if surname_start > 0 and parts[surname_start - 1].lower() in {"de", "da", "do", "das", "dos"}:
        surname_start -= 1
    return f"{' '.join(parts[surname_start:])}, {' '.join(parts[:surname_start])}"


def first_significant_word(title: str) -> str:
    stop = {"a", "an", "the", "on", "of", "for", "in", "to", "and", "with",
            "um", "uma", "o", "a", "os", "as", "de", "do", "da", "em", "para"}
    for word in re.findall(r"[A-Za-z0-9]+", title):
        if word.lower() not in stop:
            return word.lower()
    return "paper"


# --------------------------------------------------------------------------- #
# profile
# --------------------------------------------------------------------------- #

DEGREE_TRANSLATIONS = {
    "DOUTORADO": "PhD",
    "MESTRADO": "MSc",
    "GRADUACAO": "BSc",
}

THESIS_EN = {
    "Uma Abordagem de Controle de Acesso ao Meio Para Redes de Acesso Dinâmico com Múltiplos Canais Ortogonais":
        "A Medium Access Control Approach for Dynamic Access Networks with Multiple Orthogonal Channels",
    "Uma Abordagem Colaborativa de Cache em Redes Ad Hoc":
        "A Collaborative Cache Approach in Ad Hoc Networks",
    "Um Modelo de Implementação de Semântica de Cache em Ambiente Móvel Sem-Fio.":
        "A Model for Implementing Cache Semantics in a Mobile Wireless Environment",
}

ROLE_TRANSLATIONS = {
    "Professor Associado I": "Associate Professor",
    "Professor Adjunto I": "Adjunct Professor I",
    "Professor Adjunto II": "Adjunct Professor II",
    "Professor Adjunto III": "Adjunct Professor III",
    "Professor Adjunto IV": "Adjunct Professor IV",
    "Professor Assistente": "Assistant Professor",
    "Professor Substituto": "Substitute Professor",
    "Pesquisador Visitante": "Visiting Researcher",
    "Pesquisador": "Researcher",
    "Coordenador Técnico": "Technical Coordinator",
    "Analista de Sistemas Sênior": "Senior Systems Analyst",
    "Estagiário": "Intern",
    "Programador desenvolvedor": "Software Developer",
    "Revisor de periódico": "Journal Reviewer",
    "Recadastramento de contas/Desenvolvedor": "Intern / Developer",
    "Analista de Sistemas / Administrador de Rede": "Systems Analyst / Network Administrator",
    "aluno pesquisador": "Student Researcher",
}


def role_family(role: str) -> str:
    role = clean(role)
    if "Associado" in role:
        return "Associate Professor"
    if "Adjunto" in role:
        return "Adjunct Professor"
    if "Assistente" in role:
        return "Assistant Professor"
    if "Substituto" in role:
        return "Substitute Professor"
    if "Visitante" in role:
        return "Visiting Researcher"
    if "Coordenador" in role:
        return "Technical Coordinator"
    if "Analista" in role:
        return "Senior Systems Analyst" if ("Sênior" in role or "Senior" in role) else "Systems Analyst / Network Administrator"
    if "Estagi" in role:
        return "Intern"
    if "Revisor" in role:
        return "Journal Reviewer"
    if "Pesquisador" in role:
        return "Researcher"
    return ROLE_TRANSLATIONS.get(role, role) or role


def build_profile(cur: ET.Element) -> dict:
    general = cur.find("DADOS-GERAIS")
    data = general.find("DADOS-GERAIS") if general is None else general

    updated_raw = attr(cur, "DATA-ATUALIZACAO")
    updated = (
        f"{updated_raw[4:8]}-{updated_raw[2:4]}-{updated_raw[0:2]}"
        if re.fullmatch(r"\d{8}", updated_raw)
        else ""
    )

    # formation ------------------------------------------------------------
    formation = []
    academic = data.find("FORMACAO-ACADEMICA-TITULACAO")
    if academic is not None:
        for el in academic:
            if el.tag not in {"GRADUACAO", "MESTRADO", "DOUTORADO"}:
                continue
            if attr(el, "STATUS-DO-CURSO") != "CONCLUIDO":
                continue
            degree = DEGREE_TRANSLATIONS.get(el.tag, el.tag)
            thesis = attr(el, "TITULO-DA-DISSERTACAO-TESE") or attr(el, "TITULO-DO-TRABALHO-DE-CONCLUSAO-DE-CURSO")
            formation.append({
                "degree": degree,
                "course": attr(el, "NOME-CURSO"),
                "courseEn": {
                    "Bacharelado em Ciências da Computação": "Computer Science",
                    "Ciência da Computação": "Computer Science",
                    "Informática": "Computer Science",
                }.get(attr(el, "NOME-CURSO"), attr(el, "NOME-CURSO")),
                "institution": attr(el, "NOME-INSTITUICAO"),
                "year": attr(el, "ANO-DE-CONCLUSAO"),
                "thesis": THESIS_EN.get(thesis, thesis),
                "thesisOriginal": thesis,
                "advisor": attr(el, "NOME-COMPLETO-DO-ORIENTADOR") or attr(el, "NOME-DO-ORIENTADOR"),
            })

    # raw appointments -----------------------------------------------------
    raw_roles = []
    for institution in data.findall("ATUACOES-PROFISSIONAIS/ATUACAO-PROFISSIONAL"):
        inst = attr(institution, "NOME-INSTITUICAO")
        for link in institution.findall("VINCULOS"):
            role = (
                attr(link, "OUTRO-ENQUADRAMENTO-FUNCIONAL-INFORMADO")
                or attr(link, "OUTRO-VINCULO-INFORMADO")
                or attr(link, "ENQUADRAMENTO-FUNCIONAL")
            )
            if not role or role.upper() == "LIVRE":
                role = attr(link, "TIPO-DE-VINCULO") or inst
            family = role_family(role)
            if family == role:
                role = ROLE_TRANSLATIONS.get(role, role)
            else:
                role = family
            start = join_nonempty(
                attr(link, "ANO-INICIO"),
                f"-{attr(link, 'MES-INICIO').zfill(2)}" if attr(link, "MES-INICIO") else "",
            )
            end = join_nonempty(
                attr(link, "ANO-FIM"),
                f"-{attr(link, 'MES-FIM').zfill(2)}" if attr(link, "MES-FIM") else "",
            )
            current = not end
            details = attr(link, "OUTRAS-INFORMACOES")
            raw_roles.append({
                "institution": inst,
                "role": role,
                "family": family,
                "start": start,
                "end": end,
                "current": current,
                "details": details,
            })

    # group roles by institution + family so the CV has a readable timeline
    grouped: dict[tuple[str, str], dict] = {}
    for item in raw_roles:
        if item["family"] == "Journal Reviewer":
            continue
        key = (item["institution"], item["family"])
        current = grouped.get(key)
        if current is None:
            grouped[key] = {**item}
        else:
            if item["start"] and (not current["start"] or item["start"] < current["start"]):
                current["start"] = item["start"]
            if item["end"] and (not current["end"] or item["end"] > current["end"]):
                current["end"] = item["end"]
            current["current"] = current["current"] or item["current"]
            if item["details"] and item["details"] not in current["details"]:
                current["details"] = join_nonempty(current["details"], " ", item["details"]).strip()

    positions = []
    for item in grouped.values():
        institution = item["institution"]
        role = item["family"]
        if institution == "Universidade de Brasília" and role == "Researcher":
            institution = "University of Brasília — CDT"
        positions.append({
            "role": role,
            "institution": {
                "Universidade de Brasília": "University of Brasília",
                "Universidade Federal de Santa Catarina": "Federal University of Santa Catarina",
                "Università di Bologna": "University of Bologna",
                "Banco do Estado de Santa Catarina": "Banco do Estado de Santa Catarina (BESC)",
                "Politec Informática - Matriz": "Politec Informática",
                "Cluster Computing": "Cluster Computing",
                "Science Publications": "Science Publications",
                "COMPUTER COMMUNICATIONS": "Computer Communications",
            }.get(institution, institution),
            "start": item["start"],
            "end": item["end"],
            "current": item["current"],
            "period": span(item["start"], item["end"], item["current"]),
        })
    positions.sort(key=lambda p: (not p["current"], p["start"]), reverse=False)
    positions.sort(key=lambda p: (p["current"], p["start"]), reverse=True)

    # awards ---------------------------------------------------------------
    awards = []
    award_translations = {
        "Prêmio de melhor artigo no 6th International Workshop on Parallel and Distributed Algorithms and Applications":
            "Best Paper Award, 6th International Workshop on Parallel and Distributed Algorithms and Applications",
        "Prêmio de Menção Honrosa de Artigo Científico":
            "Honorable Mention for Scientific Paper",
        "Professor Homenageado das Turmas de 2022.1 dos cursos de graduação do Instituto de Exatas: Engenharia de Computação, Computação e Ciência da Computação":
            "Honored Professor, 2022.1 graduating classes (Computer Engineering, Computing, Computer Science)",
        "Melhor Artigo em 2o lugar no 16º Workshop de Computação Aplicada à Gestão do Meio Ambiente e Recursos Naturais (WCAMA 2025)":
            "Second Best Paper, 16th Workshop on Applied Computing for Environmental Management and Natural Resources (WCAMA 2025)",
    }
    for award in data.findall("PREMIOS-TITULOS/PREMIO-TITULO"):
        title = attr(award, "NOME-DO-PREMIO-OU-TITULO")
        awards.append({
            "title": award_translations.get(title, title),
            "titleOriginal": title,
            "entity": attr(award, "NOME-DA-ENTIDADE-PROMOTORA"),
            "year": attr(award, "ANO-DA-PREMIACAO"),
        })

    # languages ------------------------------------------------------------
    languages = []
    language_names = {"PT": "Portuguese", "EN": "English", "ES": "Spanish", "FR": "French", "DE": "German"}
    proficiency = {"BEM": "Fluent", "RAZOAVELMENTE": "Intermediate", "POUCO": "Basic"}
    for lang in data.findall("IDIOMAS/IDIOMA"):
        code = attr(lang, "IDIOMA")
        languages.append({
            "name": language_names.get(code, code),
            "native": code == "PT",
            "reading": proficiency.get(attr(lang, "PROFICIENCIA-DE-LEITURA"), ""),
            "writing": proficiency.get(attr(lang, "PROFICIENCIA-DE-ESCRITA"), ""),
            "speaking": proficiency.get(attr(lang, "PROFICIENCIA-DE-FALA"), ""),
        })

    areas = []
    area_translations = {
        "Redes de Computadores": "Computer Networks",
        "Linguagens de Programação": "Programming Languages",
        "Arquitetura de Sistemas de Computação": "Computer Systems Architecture",
    }
    for area in data.findall("AREAS-DE-ATUACAO/AREA-DE-ATUACAO"):
        name = attr(area, "NOME-DA-SUB-AREA-DO-CONHECIMENTO") or attr(area, "NOME-DA-AREA-DO-CONHECIMENTO")
        if name:
            areas.append(area_translations.get(name, name))

    # current administrative roles ----------------------------------------
    roles = []
    for unit in data.findall("ATUACOES-PROFISSIONAIS/ATUACAO-PROFISSIONAL"):
        for item in unit.findall("ATIVIDADES-DE-DIRECAO-E-ADMINISTRACAO/DIRECAO-E-ADMINISTRACAO"):
            if attr(item, "FLAG-PERIODO") != "ATUAL":
                continue
            role = attr(item, "CARGO-OU-FUNCAO")
            role_en = {
                "Subchefe do Departamento de Ciência da Computação":
                    "Deputy Head, Department of Computer Science",
                "Chefe do Departamento de Ciência da Computação":
                    "Head, Department of Computer Science",
            }.get(role, role)
            start = join_nonempty(
                attr(item, "ANO-INICIO"),
                f"-{attr(item, 'MES-INICIO').zfill(2)}" if attr(item, "MES-INICIO") else "",
            )
            roles.append({
                "role": role_en,
                "roleOriginal": role,
                "unit": attr(item, "NOME-UNIDADE"),
                "start": start,
                "end": "2028" if "Subchefe" in role else "",
                "period": "2026–2028" if "Subchefe" in role else month_label(start),
            })

    return {
        "name": "Marcos F. Caetano",
        "displayName": "Marcos F. Caetano, PhD",
        "givenName": "Marcos",
        "familyName": "Caetano",
        "shortName": "Caetano",
        "citationName": "M. F. Caetano",
        "title": "Associate Professor",
        "department": "Department of Computer Science",
        "institution": "University of Brasília",
        "institutionShort": "UnB",
        "location": "Brasília, DF, Brazil",
        "email": "mfcaetano@unb.br",
        "lattesId": "4932411097202754",
        "lattesUrl": "http://lattes.cnpq.br/4932411097202754",
        "lattesUpdated": updated,
        "orcid": "0000-0003-0833-5609",
        "orcidUrl": "https://orcid.org/0000-0003-0833-5609",
        "scholarUrl": "https://scholar.google.com.br/citations?hl=en&user=lVD8PjYAAAAJ",
        "github": "mfcaetano",
        "githubUrl": "https://github.com/mfcaetano",
        "sigaaUrl": "https://sigaa.unb.br/sigaa/public/docente/disciplinas.jsf?siape=2518570",
        "photo": "/images/caetano-800.jpg",
        "photoSmall": "/images/caetano-400.jpg",
        "photoWebp": "/images/caetano-800.webp",
        "areas": list(dict.fromkeys(areas)),
        "languages": languages,
        "formation": formation,
        "positions": positions,
        "roles": roles,
        "awards": awards,
        "badge": "Deputy Head, CIC · 2026–2028",
        "tagline": "Networks, 5G/6G, and applied machine learning",
    }


# --------------------------------------------------------------------------- #
# publications
# --------------------------------------------------------------------------- #

TYPE_RANK = {"journal": 0, "conference": 1, "chapter": 2, "book": 3}


def normalize_author(name: str) -> str:
    lowered = name.lower()
    if "caetano" in lowered and "marcos" in lowered:
        return "Marcos F. Caetano"
    return name


def authors_of(el: ET.Element, key: str = "NOME-COMPLETO-DO-AUTOR") -> list[str]:
    authors = [normalize_author(attr(a, key)) for a in el.findall("AUTORES")]
    return [a for a in authors if a]


def make_bibtex(entry: dict) -> str:
    kind = {
        "journal": "article",
        "conference": "inproceedings",
        "chapter": "incollection",
        "book": "book",
    }[entry["type"]]
    lines = [f"@{kind}{{{entry['bibkey']},"]
    if entry["authors"]:
        field = "editor" if entry["type"] == "book" else "author"
        lines.append(f"  {field} = {{{' and '.join(bib_name(a) for a in entry['authors'])}}},")
    lines.append(f"  title = {{{{{entry['title']}}}}},")
    if entry["type"] == "journal":
        lines.append(f"  journal = {{{entry['venue']}}},")
    elif entry["type"] in {"conference", "chapter"}:
        lines.append(f"  booktitle = {{{entry['venue']}}},")
    if entry.get("volume"):
        lines.append(f"  volume = {{{entry['volume']}}},")
    if entry.get("number"):
        lines.append(f"  number = {{{entry['number']}}},")
    if entry.get("pages"):
        lines.append(f"  pages = {{{entry['pages'].replace('-', '--')}}},")
    lines.append(f"  year = {{{entry['year']}}},")
    if entry.get("publisher"):
        lines.append(f"  publisher = {{{entry['publisher']}}},")
    if entry.get("isbn"):
        lines.append(f"  isbn = {{{entry['isbn']}}},")
    if entry.get("doi"):
        lines.append(f"  doi = {{{entry['doi']}}},")
    lines.append("}")
    return "\n".join(lines)


def build_publications(root: ET.Element) -> list[dict]:
    entries: list[dict] = []
    bibliography = root.find("PRODUCAO-BIBLIOGRAFICA")
    if bibliography is None:
        return entries

    def add(entry: dict) -> None:
        entry = {k: v for k, v in entry.items() if v not in ("", None, [])}
        entry["year"] = int(entry["year"]) if str(entry.get("year", "")).isdigit() else entry.get("year")
        entry["typeRank"] = TYPE_RANK[entry["type"]]
        entries.append(entry)

    for item in bibliography.findall("ARTIGOS-PUBLICADOS/ARTIGO-PUBLICADO"):
        basic = item.find("DADOS-BASICOS-DO-ARTIGO")
        detail = item.find("DETALHAMENTO-DO-ARTIGO")
        add({
            "type": "journal",
            "title": attr(basic, "TITULO-DO-ARTIGO"),
            "year": attr(basic, "ANO-DO-ARTIGO"),
            "venue": attr(detail, "TITULO-DO-PERIODICO-OU-REVISTA"),
            "authors": authors_of(item),
            "volume": attr(detail, "VOLUME"),
            "number": attr(detail, "NUMERO"),
            "pages": join_nonempty(attr(detail, "PAGINA-INICIAL"), "-" if attr(detail, "PAGINA-FINAL") else "", attr(detail, "PAGINA-FINAL")),
            "doi": attr(basic, "DOI"),
            "isbn": attr(detail, "ISBN"),
            "publisher": attr(detail, "NOME-DA-EDITORA"),
        })

    for item in bibliography.findall("TRABALHOS-EM-EVENTOS/TRABALHO-EM-EVENTOS"):
        basic = item.find("DADOS-BASICOS-DO-TRABALHO")
        detail = item.find("DETALHAMENTO-DO-TRABALHO")
        add({
            "type": "conference",
            "title": attr(basic, "TITULO-DO-TRABALHO"),
            "year": attr(basic, "ANO-DO-TRABALHO"),
            "venue": attr(detail, "NOME-DO-EVENTO"),
            "authors": authors_of(item),
            "volume": attr(detail, "VOLUME"),
            "pages": join_nonempty(attr(detail, "PAGINA-INICIAL"), "-" if attr(detail, "PAGINA-FINAL") else "", attr(detail, "PAGINA-FINAL")),
            "doi": attr(basic, "DOI"),
            "publisher": attr(detail, "NOME-DA-EDITORA"),
            "city": attr(detail, "CIDADE-DO-EVENTO"),
        })

    for item in bibliography.findall("LIVROS-E-CAPITULOS/LIVROS-PUBLICADOS-OU-ORGANIZADOS/LIVRO-PUBLICADO-OU-ORGANIZADO"):
        basic = item.find("DADOS-BASICOS-DO-LIVRO")
        detail = item.find("DETALHAMENTO-DO-LIVRO")
        add({
            "type": "book",
            "title": attr(basic, "TITULO-DO-LIVRO"),
            "year": attr(basic, "ANO"),
            "venue": attr(detail, "NOME-DA-EDITORA") or attr(basic, "TIPO"),
            "authors": authors_of(item),
            "isbn": attr(detail, "ISBN"),
            "publisher": attr(detail, "NOME-DA-EDITORA"),
            "doi": attr(basic, "DOI"),
        })

    for item in bibliography.findall("LIVROS-E-CAPITULOS/CAPITULOS-DE-LIVROS-PUBLICADOS/CAPITULO-DE-LIVRO-PUBLICADO"):
        basic = item.find("DADOS-BASICOS-DO-CAPITULO")
        detail = item.find("DETALHAMENTO-DO-CAPITULO")
        add({
            "type": "chapter",
            "title": attr(basic, "TITULO-DO-CAPITULO-DO-LIVRO"),
            "year": attr(basic, "ANO"),
            "venue": attr(detail, "TITULO-DO-LIVRO"),
            "authors": authors_of(item),
            "pages": join_nonempty(attr(detail, "PAGINA-INICIAL"), "-" if attr(detail, "PAGINA-FINAL") else "", attr(detail, "PAGINA-FINAL")),
            "isbn": attr(detail, "ISBN"),
            "publisher": attr(detail, "NOME-DA-EDITORA"),
            "doi": attr(basic, "DOI"),
        })

    # stable order + unique BibTeX keys
    entries.sort(key=lambda e: (-(e["year"] or 0), e["typeRank"], slugify(e["title"])))
    seen: Counter[str] = Counter()
    for entry in entries:
        first_author = entry["authors"][0] if entry["authors"] else "caetano"
        surname = first_author.split(",")[0] if "," in first_author else bib_name(first_author).split(",")[0]
        base = f"{slugify(surname, 24)}{entry['year']}{first_significant_word(entry['title'])}"
        seen[base] += 1
        entry["bibkey"] = base if seen[base] == 1 else f"{base}{chr(96 + seen[base])}"
        entry["id"] = f"{entry['type']}-{entry['year']}-{slugify(entry['title'], 70)}"
        entry["bibtex"] = make_bibtex(entry)
    return entries


# --------------------------------------------------------------------------- #
# projects, supervisions, service
# --------------------------------------------------------------------------- #

NATURE_EN = {
    "PESQUISA": "Research",
    "EXTENSAO": "Extension",
    "OUTRA": "Other",
}

ORIENTATION_LEVEL = {
    "TRABALHO_DE_CONCLUSAO_DE_CURSO_GRADUACAO": "Undergraduate thesis",
    "TRABALHO_DE_CONCLUSAO_DE_CURSO_ESPECIALIZACAO": "Specialization thesis",
    "TRABALHO_DE_CONCLUSAO_DE_CURSO_MESTRADO": "MSc thesis",
    "TRABALHO_DE_CONCLUSAO_DE_CURSO_DOUTORADO": "PhD dissertation",
    "INICIACAO_CIENTIFICA": "Scientific initiation",
    "MONOGRAFIA_DE_CONCLUSAO_DE_CURSO_APERFEICOAMENTO_E_ESPECIALIZACAO": "Specialization monograph",
}


def build_projects(root: ET.Element) -> list[dict]:
    projects = []
    for item in root.iter("PROJETO-DE-PESQUISA"):
        project_title = attr(item, "NOME-DO-PROJETO")
        identifier = f"p{year_of(attr(item, 'ANO-INICIO'))}-{slugify(project_title, 60)}"
        team = []
        for member in item.findall("EQUIPE-DO-PROJETO/INTEGRANTES-DO-PROJETO"):
            team.append({
                "name": normalize_author(attr(member, "NOME-COMPLETO")),
                "coordinator": attr(member, "FLAG-RESPONSAVEL") == "SIM",
            })
        funders = []
        for funder in item.findall("FINANCIADORES-DO-PROJETO/FINANCIADOR-DO-PROJETO"):
            name = attr(funder, "NOME-INSTITUICAO")
            if name:
                funders.append(name)
        status_raw = attr(item, "SITUACAO")
        self_member = next((m for m in team if "Caetano" in m["name"]), None)
        projects.append({
            "id": identifier,
            "title": project_title,
            "start": year_of(attr(item, "ANO-INICIO")),
            "end": year_of(attr(item, "ANO-FIM")),
            "status": "ongoing" if status_raw == "EM_ANDAMENTO" and (year_of(attr(item, "ANO-FIM")) or 9999) >= date.today().year else "completed",
            "nature": NATURE_EN.get(attr(item, "NATUREZA"), attr(item, "NATUREZA")),
            "description": attr(item, "DESCRICAO-DO-PROJETO"),
            "team": team,
            "teamSize": len(team),
            "funders": list(dict.fromkeys(funders)),
            "role": "Coordinator" if self_member and self_member["coordinator"] else "Member",
        })
    projects.sort(key=lambda p: (p["status"] != "ongoing", -(p["start"] or 0), p["title"]))
    return projects


def build_supervisions(root: ET.Element) -> dict:
    concluded = []
    container = root.find("OUTRA-PRODUCAO/ORIENTACOES-CONCLUIDAS")
    if container is not None:
        for item in container:
            basic = next((c for c in item if c.tag.startswith("DADOS-BASICOS")), None)
            detail = next((c for c in item if c.tag.startswith("DETALHAMENTO")), None)
            concluded.append({
                "year": year_of(attr(basic, "ANO")),
                "title": attr(basic, "TITULO"),
                "student": attr(detail, "NOME-DO-ORIENTADO"),
                "institution": attr(detail, "NOME-DA-INSTITUICAO"),
                "course": attr(detail, "NOME-DO-CURSO"),
                "level": ORIENTATION_LEVEL.get(attr(basic, "NATUREZA"), attr(basic, "NATUREZA")),
                "natureRaw": attr(basic, "NATUREZA"),
            })

    ongoing = []
    container = root.find("DADOS-COMPLEMENTARES/ORIENTACOES-EM-ANDAMENTO")
    if container is not None:
        for item in container:
            basic = next((c for c in item if c.tag.startswith("DADOS-BASICOS")), None)
            detail = next((c for c in item if c.tag.startswith("DETALHAMENTO")), None)
            tag = item.tag
            level = "MSc dissertation" if "MESTRADO" in tag else "PhD dissertation" if "DOUTORADO" in tag else "In progress"
            ongoing.append({
                "year": year_of(attr(basic, "ANO")),
                "title": attr(basic, "TITULO-DO-TRABALHO"),
                "student": attr(detail, "NOME-DO-ORIENTANDO"),
                "institution": attr(detail, "NOME-INSTITUICAO"),
                "course": attr(detail, "NOME-CURSO"),
                "level": level,
            })

    concluded.sort(key=lambda x: (-(x["year"] or 0), x["student"]))
    ongoing.sort(key=lambda x: (-(x["year"] or 0), x["student"]))
    return {"concluded": concluded, "ongoing": ongoing}


def build_service(root: ET.Element) -> dict:
    program_committees = []
    consultancies = []
    for item in root.iter("TRABALHO-TECNICO"):
        basic = item.find("DADOS-BASICOS-DO-TRABALHO-TECNICO")
        detail = item.find("DETALHAMENTO-DO-TRABALHO-TECNICO")
        title = attr(basic, "TITULO-DO-TRABALHO-TECNICO")
        year = year_of(attr(basic, "ANO"))
        nature = attr(basic, "NATUREZA")
        if "Comitê de Programa" in title:
            name = re.sub(r"^Membro do Comitê de Programa do\s+", "", title)
            program_committees.append({"year": year, "name": name, "raw": title})
        elif nature == "CONSULTORIA" or "Consultoria" in title:
            consultancies.append({
                "year": year,
                "title": title,
                "institution": attr(detail, "INSTITUICAO"),
            })
    program_committees.sort(key=lambda x: (-(x["year"] or 0), x["name"].lower()))

    organizing = []
    for item in root.iter("ORGANIZACAO-DE-EVENTO"):
        basic = item.find("DADOS-BASICOS-DA-ORGANIZACAO-DE-EVENTO")
        detail = item.find("DETALHAMENTO-DA-ORGANIZACAO-DE-EVENTO")
        organizing.append({
            "year": year_of(attr(basic, "ANO")),
            "title": attr(basic, "TITULO"),
            "kind": attr(basic, "TIPO"),
            "city": attr(detail, "CIDADE"),
            "institution": attr(detail, "INSTITUICAO-PROMOTORA"),
        })
    organizing.sort(key=lambda x: (-(x["year"] or 0), x["title"].lower()))

    # journal reviewing
    reviewers = []
    for unit in root.findall("DADOS-GERAIS/ATUACOES-PROFISSIONAIS/ATUACAO-PROFISSIONAL"):
        for link in unit.findall("VINCULOS"):
            role = attr(link, "OUTRO-VINCULO-INFORMADO") or attr(link, "OUTRO-ENQUADRAMENTO-FUNCIONAL-INFORMADO")
            if "Revisor de periódico" in role:
                reviewers.append({
                    "journal": attr(unit, "NOME-INSTITUICAO"),
                    "since": year_of(attr(link, "ANO-INICIO")),
                })
    # the Lattes export lists some journals as separate "institutions"
    reviewers = [r for r in reviewers if r["journal"]]

    # university service
    service_translations = {
        "Presidente da Comissão de Infraestrutura de Redes e TI do Departamento de Ciência da Computação":
            "Chair, Network and IT Infrastructure Committee, Department of Computer Science",
        "Membro da Comissão de Seleção do Programa de Pós-Graduação em Computação Aplicada (PPCA)":
            "Member, PPCA Graduate Admissions Committee",
        "Membro da Comissão de Finanças do CIC":
            "Member, Department of Computer Science Finance Committee",
        "Presidente da Comissão de Infraestrutura do Prédio CIC/EST e Módulo 14":
            "Chair, CIC/EST Building and Module 14 Infrastructure Committee",
        "Membro da Comissão de Finanças do Departamento de Ciência da Computação.":
            "Member, Department of Computer Science Finance Committee",
        "Membro da Comissão de Seleção de Aluno Regular no Programa de Pós-Graduação de Computação Aplicada":
            "Member, PPCA Regular Student Admissions Committee",
        "Membro da Comissão de Criação do Doutorado no Programa de Pós-Graduação de Computação Aplicada":
            "Member, PPCA Doctoral Program Creation Committee",
        "Representante Docente do Departamento de Ciência da Computação no NDE do curso de Engenharia da Computação":
            "Faculty representative, NDE of the Computer Engineering program",
        "Membro da Comissão de Evasão do Instituto de Ciências Exatas":
            "Member, Institute of Exact Sciences Student Retention Committee",
        "Presidente da Comissão de Infraestrutura de TI do Departamento de Ciência da Computação.":
            "Chair, Department of Computer Science IT Infrastructure Committee",
        "Membro da Comissão de Finanças do Programa de Pós-Graduação em Computação Aplicada (PPCA)":
            "Member, PPCA Finance Committee",
    }
    university_service = []
    for unit in root.findall("DADOS-GERAIS/ATUACOES-PROFISSIONAIS/ATUACAO-PROFISSIONAL"):
        for item in unit.findall("ATIVIDADES-DE-CONSELHO-COMISSAO-E-CONSULTORIA/CONSELHO-COMISSAO-E-CONSULTORIA"):
            description = attr(item, "ESPECIFICACAO")
            start = join_nonempty(
                attr(item, "ANO-INICIO"),
                f"-{attr(item, 'MES-INICIO').zfill(2)}" if attr(item, "MES-INICIO") else "",
            )
            end = join_nonempty(
                attr(item, "ANO-FIM"),
                f"-{attr(item, 'MES-FIM').zfill(2)}" if attr(item, "MES-FIM") else "",
            )
            current = attr(item, "FLAG-PERIODO") == "ATUAL"
            university_service.append({
                "description": service_translations.get(description, description),
                "descriptionOriginal": description,
                "start": start,
                "end": end,
                "current": current,
                "period": span(start, end, current),
            })
    university_service.sort(key=lambda x: (not x["current"], x["start"]))

    # examination boards
    boards = []
    board_labels = {
        "PARTICIPACAO-EM-BANCA-DE-GRADUACAO": "Undergraduate",
        "PARTICIPACAO-EM-BANCA-DE-APERFEICOAMENTO-ESPECIALIZACAO": "Specialization",
        "PARTICIPACAO-EM-BANCA-DE-MESTRADO": "MSc",
        "PARTICIPACAO-EM-BANCA-DE-DOUTORADO": "PhD",
        "PARTICIPACAO-EM-BANCA-DE-EXAME-QUALIFICACAO": "Qualification",
    }
    container = root.find("DADOS-COMPLEMENTARES/PARTICIPACAO-EM-BANCA-TRABALHOS-CONCLUSAO")
    if container is not None:
        for item in container:
            level = board_labels.get(item.tag, item.tag)
            basic = next((c for c in item if c.tag.startswith("DADOS-BASICOS")), None)
            detail = next((c for c in item if c.tag.startswith("DETALHAMENTO")), None)
            boards.append({
                "year": year_of(attr(basic, "ANO")),
                "level": level,
                "title": attr(basic, "TITULO"),
                "candidate": attr(detail, "NOME-DO-CANDIDATO"),
                "institution": attr(detail, "NOME-INSTITUICAO"),
                "course": attr(detail, "NOME-CURSO"),
            })
    boards.sort(key=lambda x: (-(x["year"] or 0), x["level"], x["candidate"]))
    board_counts = dict(Counter(b["level"] for b in boards))

    return {
        "programCommittees": program_committees,
        "consultancies": consultancies,
        "organizingCommittees": organizing,
        "reviewers": sorted({r["journal"] for r in reviewers}),
        "universityService": university_service,
        "examinationBoards": boards,
        "examinationCounts": board_counts,
    }


# --------------------------------------------------------------------------- #
# main
# --------------------------------------------------------------------------- #

def privacy_check(payload: str, out: Path, sensitive: set[str]) -> None:
    problems = [value for value in sensitive if value in payload]
    if problems:
        raise SystemExit(f"privacy guard: {len(problems)} sensitive value(s) found in {out}")


def write_json(path: Path, data, sensitive: set[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    privacy_check(payload, path, sensitive)
    path.write_text(payload, encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--xml", required=True, help="path to the Lattes XML export")
    parser.add_argument("--out", default=str(DEFAULT_OUT), help="output directory for JSON files")
    args = parser.parse_args()

    xml_path = Path(args.xml).expanduser()
    out = Path(args.out)
    raw = xml_path.read_bytes().decode("iso-8859-1")
    root = ET.fromstring(raw)
    sensitive = collect_sensitive_values(root)

    profile = build_profile(root)
    publications = build_publications(root)
    projects = build_projects(root)
    supervisions = build_supervisions(root)
    service = build_service(root)

    journals = sum(1 for p in publications if p["type"] == "journal")
    conferences = sum(1 for p in publications if p["type"] == "conference")
    chapters = sum(1 for p in publications if p["type"] == "chapter")
    books = sum(1 for p in publications if p["type"] == "book")

    counts = {
        "publications": len(publications),
        "journals": journals,
        "conferences": conferences,
        "chapters": chapters,
        "books": books,
        "projects": len(projects),
        "ongoingProjects": sum(1 for p in projects if p["status"] == "ongoing"),
        "supervisions": len(supervisions["concluded"]),
        "ongoingSupervisions": len(supervisions["ongoing"]),
        "examinationBoards": len(service["examinationBoards"]),
        "awards": len(profile["awards"]),
        "software": len(list(root.iter("SOFTWARE"))),
        "programCommittees": len(service["programCommittees"]),
    }

    meta = {
        "source": "Lattes CV",
        "lattesId": profile["lattesId"],
        "updated": profile["lattesUpdated"],
        "generated": date.today().isoformat(),
        "counts": counts,
    }

    write_json(out / "profile.json", profile, sensitive)
    write_json(out / "publications.json", publications, sensitive)
    write_json(out / "projects.json", projects, sensitive)
    write_json(out / "supervisions.json", supervisions, sensitive)
    write_json(out / "service.json", service, sensitive)
    write_json(out / "meta.json", meta, sensitive)

    # BibTeX bundle
    bib = "\n\n".join(p["bibtex"] for p in publications if p.get("bibtex"))
    (out / "publications.bib").write_text(bib + "\n", encoding="utf-8")

    report = [
        "# Lattes import report",
        "",
        f"- XML: `{xml_path}`",
        f"- Lattes ID: {profile['lattesId']}",
        f"- Lattes updated: {profile['lattesUpdated']}",
        f"- Generated: {meta['generated']}",
        "",
        "## Counts",
        "",
        "| Item | Count |",
        "|---|---:|",
        *[f"| {key} | {value} |" for key, value in counts.items()],
        "",
        "## Privacy guard",
        "",
        f"Checked against {len(sensitive)} sensitive value(s) read from the XML; none reached the generated JSON.",
        "",
    ]
    report_path = ROOT / "reports" / "import-report.md"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text("\n".join(report), encoding="utf-8")

    print(json.dumps(counts, indent=2, ensure_ascii=False))
    print(f"wrote {out} and {report_path}")


if __name__ == "__main__":
    main()
