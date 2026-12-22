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
        "records": dict,           # {"male": int | None, "female": int | None}
        "related": list[str],      # Lista de slugs de exercícios relacionados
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
    1. Reutilizar a função comum fetch(url) da Pessoa 1 (User-Agent, pausa de 1s
       entre pedidos e cache em JSON).
    2. Identificar as tabelas de padrões pelo cabeçalho:
       ["BW", "Beg.", "Nov.", "Int.", "Adv.", "Elite"]
       - 1.ª tabela encontrada -> standards_male
       - 2.ª tabela encontrada -> standards_female
    3. Se a página não tiver recordes mundiais, devolver None em vez de falhar.
    4. Em "related", filtrar apenas links /strength-standards/{slug} e excluir
       o próprio exercício, duplicados e links que terminem em /lb ou /kg.
    5. Este formato de retorno é compatível com enrich_exercise() (Pessoa 3).
================================================================================
"""

# Modular desing:

import re
from bs4 import BeautifulSoup
import requests

BASE_URL = "https://strengthlevel.com/strength-standards"
EXPECTED_HEADERS = ["BW", "Beg.", "Nov.", "Int.", "Adv.", "Elite"]
LEVEL_KEYS = ["bodyweight_lb", "Beginner", "Novice", "Intermediate", "Advanced", "Elite"]

def _parse_float(value: str) -> float | None:
    """Converte uma string numérica (ex.: '1,250' ou '110') para float."""
    cleaned = value.replace(",", "").strip()
    match = re.search(r"\d+(?:\.\d+)?", cleaned)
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
    """Localiza e extrai as tabelas de padrões masculina e feminina pelo cabeçalho."""
    matched_tables = []

    for table in soup.find_all("table"):
        first_row = table.find("tr")
        if first_row is not None:
            headers = [
                cell.get_text(" ", strip=True)
                for cell in first_row.find_all(["th", "td"])
            ]
            if headers[:6] == EXPECTED_HEADERS:
                matched_tables.append(table)

    standards_male = (
        _parse_standards_table(matched_tables[0]) if len(matched_tables) >= 1 else []
    )
    standards_female = (
        _parse_standards_table(matched_tables[1]) if len(matched_tables) >= 2 else []
    )
    return standards_male, standards_female

def _extract_records(soup):
    pass
    return

def _extract_related_slugs(soup, current_slug):
    pass
    return


