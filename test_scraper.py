"""
================================================================================
TAREFA DA PESSOA 2 (YEIDMAN) — Função scrape_exercise(slug)
================================================================================

OBJETIVO:
    Fazer scraping da página individual de um exercício em Strength Level:
    https://strengthlevel.com/strength-standards/{slug}

ENTRADA:
- slug (str): identificador do exercício no URL (ex.: "bench-press").

SAÍDA (dicionário Python):
    {
        "name": str,               # Nome limpo do exercício (sem "Standards")
        "slug": str,               # Mesmo slug recebido como argumento
        "standards_male": list,    # Lista de dicionários (peso corporal e níveis M)
        "standards_female": list,  # Lista de dicionários (peso corporal e níveis F)
        "related": list[str],      # Lista de slugs únicos de exercícios relacionados
    }

ESTRUTURA DE CADA LINHA EM standards_male / standards_female:
    {
        "bodyweight_lb": float,
        "Beginner": float,
        "Novice": float,
        "Intermediate": float,
        "Advanced": float,
        "Elite": float,
    }

NOTAS DE IMPLEMENTAÇÃO E REGRAS:
1. A função é atualmente autónoma (usa requests.get com User-Agent próprio e
       raise_for_status()). Na integração final, poderá ser ligada à função
       comum fetch(url) da Pessoa 1.
2. Identificar as tabelas de padrões dentro dos respetivos contentores
       <div class="tab">, confirmando o género através do título em
       <h4 class="tab-title"> ("Male" / "Female"), e validando o cabeçalho:
       ["BW", "Beg.", "Nov.", "Int.", "Adv.", "Elite"]
   - Evita trocar ou misturar dados em exercícios com tabelas adicionais ou
     com apenas um género disponível.
3. Os valores são extraídos em lb (unidades padrão servidas sem cookies).
4. Em "related", os slugs são extraídos a partir dos botões
       <a class="button is-fullwidth exerciseitem__button">, filtrando apenas
       links /strength-standards/{slug} e excluindo o próprio exercício,
       duplicados e links que terminem em /lb ou /kg.
5. O campo "records" foi omitido por não estar atualmente disponível na página
       do exercício em strengthlevel.com.
6. Este formato de retorno é compatível com enrich_exercise() (Pessoa 3).
================================================================================
"""

# Modular desing:

import re
from bs4 import BeautifulSoup
import requests

BASE_URL = "https://strengthlevel.com/strength-standards"
HEADERS = {"User-Agent": "ALPCD-TP2-GrupoPruebas/1.0"}
EXPECTED_HEADERS = ["BW", "Beg.", "Nov.", "Int.", "Adv.", "Elite"]
LEVEL_KEYS = ["bodyweight_lb", "Beginner", "Novice", "Intermediate", "Advanced", "Elite"]

def _parse_float(value: str) -> float | None:
    """Converte uma string numérica (ex.: '1,250' ou '110') para float."""
    cleaned = value.replace(",", "").strip()
    match = re.search(r"[-]?\d+(?:\.\d+)?", cleaned)
    return float(match.group(0)) if match else None

def _extract_name(soup: BeautifulSoup, slug: str) -> str:
    """Extrai o nome limpo do exercício a partir do <h1>."""
    heading = soup.find("h1")
    if heading is None:
        return slug.replace("-", " ").title()

    raw_name = heading.get_text(" ", strip=True)
    # Remove sufixos como "Strength Standards", "Standards (lb)" ou "Standards (kg)"
    clean_name = re.sub(
        r"\s+(?:Strength\s+)?Standards(?:\s*\([^)]+\))?$",
        "",
        raw_name,
        flags=re.IGNORECASE,
    ).strip()
    return clean_name or slug.replace("-", " ").title()


def _parse_standards_table(table) -> list[dict[str, float]]:
    """Converte uma tabela HTML (BW, Beg., Nov., Int., Adv., Elite) numa lista de dicts."""
    rows_data: list[dict[str, float]] = []

    for row in table.find_all("tr"):
        cells = [cell.get_text(" ", strip=True) for cell in row.find_all(["td", "th"])]
        # Ignora cabeçalhos ou linhas com menos de 6 colunas
        if len(cells) < 6 or cells[:6] == EXPECTED_HEADERS:
            continue

        numeric_values = [_parse_float(cell) for cell in cells[:6]]
        if all(val is not None for val in numeric_values):
            rows_data.append(
                dict(zip(LEVEL_KEYS, numeric_values))  
            )

    return rows_data

def _extract_standards_tables(
    soup: BeautifulSoup,
) -> tuple[list[dict[str, float]], list[dict[str, float]]]:
    """Localiza as tabelas masculina e feminina dentro dos respetivos <div class='tab'>."""
    standards_male: list[dict[str, float]] = []
    standards_female: list[dict[str, float]] = []

    for tab in soup.find_all("div", class_="tab"):
        title_tag = tab.find("h4", class_="tab-title")
        if title_tag is not None:
            tab_label = title_tag.get_text(strip=True).lower()

            if tab_label in {"male", "female"}:
                matched_table = None
                for table in tab.find_all("table"):
                    first_row = table.find("tr")
                    if first_row is not None:
                        headers = [
                            cell.get_text(" ", strip=True)
                            for cell in first_row.find_all(["th", "td"])
                        ]
                        if headers[:6] == EXPECTED_HEADERS:
                            matched_table = table

                if matched_table is not None:
                    parsed_rows = _parse_standards_table(matched_table)
                    if tab_label == "male":
                        standards_male = parsed_rows
                    elif tab_label == "female":
                        standards_female = parsed_rows

    return standards_male, standards_female

def _extract_records(soup):
    pass
    return

def _extract_related_slugs(soup: BeautifulSoup, current_slug: str) -> list[str]:
    """Extrai slugs únicos de exercícios relacionados a partir dos botões da página."""
    related: list[str] = []
    seen: set[str] = {current_slug}

    for anchor in soup.find_all(
        "a", href=True, class_="button is-fullwidth exerciseitem__button"
    ):
        href = anchor["href"].split("#")[0].rstrip("/")
        match = re.search(r"/strength-standards/([a-z0-9-]+)$", href)

        if match is not None:
            candidate = match.group(1)
            # Ignora unidades (/lb, /kg), o próprio exercício e duplicados
            if candidate not in {"lb", "kg"} and candidate not in seen:
                seen.add(candidate)
                related.append(candidate)

    return related


def scrape_exercise(slug: str) -> dict:
    """Obtém os strength standards e exercícios relacionados para um dado slug.

    Parâmetros:
        slug: identificador do exercício no URL (ex.: "bench-press").

    Retorna:
        Dicionário com as chaves: name, slug, standards_male, standards_female
        e related.
    """
    clean_slug = slug.strip().strip("/").lower()
    url = f"{BASE_URL}/{clean_slug}"

    from scraper import fetch  # Importa a função fetch do módulo scraper (TEMPORAL)
    html = fetch(url)
    soup = BeautifulSoup(html, "lxml")
    standards_male, standards_female = _extract_standards_tables(soup)

    return {
        "name": _extract_name(soup, clean_slug),
        "slug": clean_slug,
        "standards_male": standards_male,
        "standards_female": standards_female,
        "related": _extract_related_slugs(soup, clean_slug),
    }

if __name__ == "__main__":
    resultado = scrape_exercise("pull-ups")
    print("name:", resultado["name"])
    print("slug:", resultado["slug"])
    print("male rows:", len(resultado["standards_male"]), "| first:", resultado["standards_male"][0])
    print("female rows:", len(resultado["standards_female"]), "| first:", resultado["standards_female"][0])
    print("related:", resultado["related"])