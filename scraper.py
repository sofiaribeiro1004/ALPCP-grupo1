"""Web scraping do strengthlevel.com (TP2).

Base comum usada por todas as alíneas:
- fetch(): pedidos ao site com as boas práticas do enunciado
  (User-Agent, raise_for_status() e pausa de 1 segundo entre pedidos);
- load_cache() / save_cache(): guardar resultados em JSON para não
  repetir pedidos ao site.

Alíneas:
- a) scrape_index()
- b) scrape_exercise(slug)
- c) enrich_exercise(ex, index, standards_cache)
"""

import json
import re
import time
from pathlib import Path

import requests
from bs4 import BeautifulSoup

BASE_URL = "https://strengthlevel.com/strength-standards"
HEADERS = {"User-Agent": "ALPCD-TP2-UMinho/1.0 (trabalho académico)"}
PAUSA_SEGUNDOS = 1.0

# Momento do último pedido; serve para garantir a pausa entre pedidos.
_ultimo_pedido = 0.0


def fetch(url: str) -> str:
    """Faz um pedido GET ao site e devolve o HTML da página.

    Cumpre as regras do enunciado:
    - envia um User-Agent identificativo (HEADERS);
    - espera até ter passado PAUSA_SEGUNDOS desde o pedido anterior;
    - chama raise_for_status(), que lança requests.HTTPError se a
      resposta for um erro (404, 500, ...).

    Args:
        url: endereço completo da página.

    Returns:
        O HTML da página, em texto.

    Raises:
        requests.RequestException: erro de ligação ou erro HTTP.
    """
    global _ultimo_pedido
    espera = PAUSA_SEGUNDOS - (time.monotonic() - _ultimo_pedido)
    if espera > 0:
        time.sleep(espera)

    try:
        response = requests.get(url, headers=HEADERS, timeout=30)
    finally:
        # Conta como pedido mesmo que tenha falhado.
        _ultimo_pedido = time.monotonic()

    response.raise_for_status()
    return response.text


def load_cache(path: str | Path) -> dict | list | None:
    """Lê um ficheiro de cache em JSON.

    Args:
        path: caminho do ficheiro.

    Returns:
        O conteúdo do ficheiro, ou None se o ficheiro não existir.
    """
    path = Path(path)
    if not path.exists():
        return None
    with open(path, encoding="utf-8") as file:
        return json.load(file)


def save_cache(data: dict | list, path: str | Path) -> None:
    """Guarda dados num ficheiro JSON (cria as pastas se for preciso).

    Args:
        data: o que guardar (dicionário ou lista).
        path: caminho do ficheiro.
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as file:
        json.dump(data, file, indent=4, ensure_ascii=False)


# ---------------------------------------------------------------------
# Alíneas (cada pessoa implementa a sua; o formato do resultado é fixo)
# ---------------------------------------------------------------------

def scrape_index() -> list[dict[str, str]]:
    """a) Lista os exercícios da página principal de strength standards.

    Returns:
        Lista de dicionários, um por exercício:
        [{"slug": "bench-press", "name": "Bench Press", "equipment": "Barbell"}, ...]
    """
    soup = BeautifulSoup(fetch(BASE_URL), "html.parser")

    # A lista simples (sem JavaScript) está dentro desta caixa:
    # um <h3> com a categoria, seguido de um <ul> com os exercícios.
    caixa = soup.find("div", id="exerciseSelectorNoJs")
    if caixa is None:
        raise ValueError("Não encontrei a lista de exercícios na página.")

    exercicios = []
    for titulo in caixa.find_all("h3"):
        equipamento = titulo.get_text(strip=True)
        lista = titulo.find_next_sibling("ul")
        if lista is None:
            continue
        for link in lista.find_all("a", href=True):
            # "/strength-standards/bench-press" -> "bench-press"
            encontrado = re.search(r"/strength-standards/([a-z0-9-]+)$", link["href"])
            if encontrado:
                exercicios.append({
                    "slug": encontrado.group(1),
                    "name": link.get_text(strip=True),
                    "equipment": equipamento,
                })
    return exercicios


def scrape_exercise(slug: str) -> dict:
    """b) Extrai os strength standards de um exercício.

    Args:
        slug: identificador do exercício no URL, ex: "bench-press".

    Returns:
        {
            "name": "Bench Press",
            "slug": "bench-press",
            "standards_male": [{"bodyweight_lb": 110.0, "Beginner": 60.0,
                                "Novice": 90.0, "Intermediate": 128.0,
                                "Advanced": 172.0, "Elite": 221.0}, ...],
            "standards_female": [...],
            "records": {"male": 739, "female": 451},   # {} se não houver
            "related": ["squat", "deadlift", ...],
        }
    """
    raise NotImplementedError("Alínea b): Pessoa 2")


def enrich_exercise(ex: dict, index: list[dict], standards_cache: dict) -> dict:
    """c) Junta os dados do strengthlevel a um exercício da wger.

    Args:
        ex: exercício da wger (id, name, category, muscles, equipment).
        index: resultado de scrape_index().
        standards_cache: dicionário slug -> resultado de scrape_exercise().

    Returns:
        Uma cópia de ex com "coverage": True e os campos
        "strengthlevel_slug", "standards_male" e "standards_female";
        ou com "coverage": False se o exercício não existir no índice.
    """
    raise NotImplementedError("Alínea c): Pessoa 3")