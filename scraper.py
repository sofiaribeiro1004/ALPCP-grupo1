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
EXPECTED_HEADERS = ["BW", "Beg.", "Nov.", "Int.", "Adv.", "Elite"]
LEVEL_KEYS = [
    "bodyweight_lb",
    "Beginner",
    "Novice",
    "Intermediate",
    "Advanced",
    "Elite",
]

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


# ypale
def _parse_float(value: str) -> float | None:
    """Converte uma string numérica (ex.: '1,250' ou '110') para float."""
    cleaned = value.replace(",", "").strip()
    match = re.search(r"[-]?\d+(?:\.\d+)?", cleaned)
    return float(match.group(0)) if match else None


# ypale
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

# ypale
def _get_row_cells(row, limit: int = 6) -> list[str]:
    """Extrai o texto limpo das primeiras `limit` células (th/td) de uma linha."""
    return [
        cell.get_text(" ", strip=True)
        for cell in row.find_all(["th", "td"])[:limit]
    ]

# ypale
def _parse_standards_table(table) -> list[dict[str, float]]:
    """Converte uma tabela HTML (BW, Beg., Nov., Int., Adv., Elite) numa lista de dicts."""
    rows_data: list[dict[str, float]] = []

    for row in table.find_all("tr"):
        cells = _get_row_cells(row)
        if len(cells) < 6 or cells == EXPECTED_HEADERS:
            continue

        numeric_values = [_parse_float(cell) for cell in cells[:6]]
        if all(val is not None for val in numeric_values):
            rows_data.append(dict(zip(LEVEL_KEYS, numeric_values)))

    return rows_data

# ypale
def _extract_standards_tables(
    soup: BeautifulSoup,
) -> tuple[list[dict[str, float]], list[dict[str, float]]]:
    """Localiza as tabelas masculina e feminina dentro dos respectivos <div class='tab'>."""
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
                    if (
                        first_row is not None
                        and _get_row_cells(first_row) == EXPECTED_HEADERS
                    ):
                        matched_table = table

                if matched_table is not None:
                    parsed_rows = _parse_standards_table(matched_table)
                    if tab_label == "male":
                        standards_male = parsed_rows
                    elif tab_label == "female":
                        standards_female = parsed_rows

    return standards_male, standards_female

# ypale
def _extract_records(soup):
    pass
    return

# ypale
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


# ---------------------------------------------------------------------
# Alíneas (cada pessoa implementa a sua; o formato do resultado é fixo)
# ---------------------------------------------------------------------

def scrape_index() -> list[dict[str, str]]:
    """a) Lista os exercícios da página principal de strength standards.

    Returns:
        Lista de dicionários, um por exercício:
        [{"slug": "bench-press", "name": "Bench Press", "equipment": "Barbell"}, ...]
    """
    soup = BeautifulSoup(fetch(BASE_URL), "lxml")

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

# ypale
def _is_not_found(soup: BeautifulSoup) -> bool:
    """Verifica se a página devolveu 'Page Not Found' ou redirecionou para a capa."""
    title_tag = soup.find("h1", class_="title")
    if title_tag is not None:
        title_text = title_tag.get_text(" ", strip=True).casefold()
        if "page not found" in title_text:
            return True
        if title_text == "weightlifting strength standards":
            return True
    return False

# ypale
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

    html = fetch(url)
    soup = BeautifulSoup(html, "lxml")

    if _is_not_found(soup):
        raise ValueError(f"Exercício '{clean_slug}' não encontrado no site.")

    standards_male, standards_female = _extract_standards_tables(soup)

    return {
        "name": _extract_name(soup, clean_slug),
        "slug": clean_slug,
        "standards_male": standards_male,
        "standards_female": standards_female,
        "related": _extract_related_slugs(soup, clean_slug),
    }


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
    resultado = ex.copy()
    slug = find_slug(ex, index)
    if slug is None:
        resultado["coverage"] = False
        return resultado

    if slug not in standards_cache:
        raise KeyError(f"falta '{slug}' na cache: chamar fill_cache() primeiro")

    dados = standards_cache[slug]
    resultado["coverage"] = True
    resultado["strengthlevel_slug"] = slug
    resultado["standards_male"] = dados["standards_male"]
    resultado["standards_female"] = dados["standards_female"]
    return resultado


NIVEIS = ["Beginner", "Novice", "Intermediate", "Advanced", "Elite"]
LB_POR_KG = 2.20462

# Nome do equipamento (wger ou site) -> palavra usada para comparar.
# O que não está aqui (por exemplo "Bench") é ignorado.
EQUIPAMENTO = {
    "barbell": "barbell",
    "sz-bar": "barbell",
    "dumbbell": "dumbbell",
    "cable": "cable",
    "cable machine": "cable",
    "machine": "machine",
    "kettlebell": "kettlebell",
    "resistance band": "band",
    "pull-up bar": "bodyweight",
    "bodyweight": "bodyweight",
    "none (bodyweight exercise)": "bodyweight",
}

# Palavras que não mudam o exercício: "Barbell Biceps Curl" é "Barbell Curl".
IGNORAR = {"bicep", "with", "the", "a", "on", "custom", "hd"}
SINONIMOS = {"sz": "ez", "bb": "barbell", "db": "dumbbell"}

# Atleta usado para mostrar os níveis. "cargas_kg" é opcional: {slug: kg}.
ATLETA_REFERENCIA = {"sexo": "male", "peso_kg": 80, "cargas_kg": {}}


def palavras(nome: str) -> set[str]:
    """Devolve o conjunto de palavras de um nome, em minúsculas e no singular.

    Exemplo: "Barbell Biceps Curls" -> {"barbell", "curl"}
    """
    resultado = set()
    for palavra in re.findall(r"[a-z0-9]+", nome.lower()):
        # Tira o "s" do plural ("curls" -> "curl"), mas não estraga "press".
        if len(palavra) > 1 and palavra.endswith("s") and not palavra.endswith("ss"):
            palavra = palavra[:-1]
        if palavra in SINONIMOS:
            palavra = SINONIMOS[palavra]
        if palavra not in IGNORAR:
            resultado.add(palavra)
    return resultado


def normalizar_equipamento(nome: str) -> str | None:
    """Converte o nome de um equipamento na palavra usada para comparar.

    Exemplo: "Barbell (27)" -> "barbell". Devolve None se não for conhecido.
    """
    nome = nome.lower().strip()
    if nome in EQUIPAMENTO:
        return EQUIPAMENTO[nome]
    # Tira o que está entre parênteses e a palavra "exercises".
    nome = re.sub(r"\([^)]*\)", "", nome)
    nome = re.sub(r"\bexercises?\b", "", nome).strip()
    return EQUIPAMENTO.get(nome)


def chaves(nome: str, equipamentos: list[str]) -> list[set[str]]:
    """Devolve as chaves de um exercício: palavras do nome + equipamento.

    Se o nome já disser o equipamento, é esse que conta. Se não, há uma
    chave por cada equipamento conhecido (nenhuma, se não se conhecer).
    """
    base = palavras(nome)
    for equipamento in EQUIPAMENTO.values():
        if equipamento in base:
            return [base]

    resultado = []
    for item in equipamentos:
        equipamento = normalizar_equipamento(item)
        if equipamento is not None:
            resultado.append(base | {equipamento})
    return resultado


def find_slug(ex: dict, index: list[dict]) -> str | None:
    """Procura no índice o exercício igual a `ex` e devolve o seu slug.

    Só aceita chaves iguais, para "Cable Fly" não passar por "Dumbbell Fly".
    Se não se conhecer o equipamento, compara só os nomes.
    Devolve None se não encontrar.
    """
    chaves_ex = chaves(ex["name"], ex.get("equipment", []))
    for item in index:
        chaves_item = chaves(item["name"], [item["equipment"]])
        if chaves_ex and chaves_item:
            igual = chaves_item[0] in chaves_ex
        else:
            igual = palavras(item["name"]) == palavras(ex["name"])
        if igual:
            return item["slug"]
    return None


def flatten_plan(plan: dict[str, list[dict]]) -> list[dict]:
    """Junta o plano do workout (grupo -> exercícios) numa lista sem repetidos."""
    treino = []
    for exercicios in plan.values():
        for ex in exercicios:
            if ex not in treino:
                treino.append(ex)
    return treino


def fill_cache(exercicios: list[dict], index: list[dict],
               standards_cache: dict, scrape=None) -> None:
    """Vai buscar ao site as tabelas que ainda não estão na cache.

    Faz só um pedido por slug. `scrape` é a função que lê um exercício;
    se não for indicada, usa scrape_exercise (nos testes usa-se outra).
    """
    if scrape is None:
        scrape = scrape_exercise
    for ex in exercicios:
        slug = find_slug(ex, index)
        if slug is not None and slug not in standards_cache:
            standards_cache[slug] = scrape(slug)


def linha_mais_proxima(standards: list[dict], peso_lb: float) -> dict:
    """Devolve a linha da tabela com o peso corporal mais próximo de peso_lb."""
    melhor = standards[0]
    for linha in standards:
        distancia = abs(linha["bodyweight_lb"] - peso_lb)
        if distancia < abs(melhor["bodyweight_lb"] - peso_lb):
            melhor = linha
    return melhor


def get_level(standards: list[dict], peso_lb: float, carga_lb: float) -> str:
    """Devolve o nível de quem pesa `peso_lb` e levanta `carga_lb`.

    Abaixo do primeiro nível devolve "Below Beginner".
    """
    linha = linha_mais_proxima(standards, peso_lb)
    atingido = "Below Beginner"
    for nivel in NIVEIS:
        if carga_lb >= linha[nivel]:
            atingido = nivel
    return atingido


def exercicio_wger(exercise: dict) -> dict:
    """Converte um exercício da API wger no formato do enunciado."""
    from fitcli import _get_category, _get_equipment, _get_muscles, _get_name

    return {
        "id": exercise.get("id"),
        "name": _get_name(exercise),
        "category": _get_category(exercise),
        "muscles": _get_muscles(exercise),
        "equipment": _get_equipment(exercise),
    }


def treino_wger(exercicios_wger: list[dict], index: list[dict],
                maximo: int = 10, sem_cobertura: int = 2) -> list[dict]:
    """Constrói um treino real com exercícios da API wger.

    Escolhe `sem_cobertura` exercícios que não existem no site e, até ao
    `maximo`, exercícios que existem (sem repetir o slug), para mostrar os
    dois casos de coverage.
    """
    com_cobertura = maximo - sem_cobertura
    com = []
    sem = []
    slugs_usados = set()
    for exercise in exercicios_wger:
        ex = exercicio_wger(exercise)
        if ex["name"] == "Unknown":
            continue
        slug = find_slug(ex, index)
        if slug is None:
            if len(sem) < sem_cobertura:
                sem.append(ex)
        elif slug not in slugs_usados and len(com) < com_cobertura:
            com.append(ex)
            slugs_usados.add(slug)
    return com + sem


def show_levels(enriquecidos: list[dict], atleta: dict, index: list[dict]) -> None:
    """Mostra os níveis de cada exercício para um atleta de referência.

    As cargas aparecem em kg. Nos exercícios de peso corporal o site usa lb
    adicionais ou repetições, por isso esses valores não são convertidos.
    """
    peso_lb = atleta["peso_kg"] * LB_POR_KG
    peso_corporal = set()
    for item in index:
        if normalizar_equipamento(item["equipment"]) == "bodyweight":
            peso_corporal.add(item["slug"])

    print(f"Atleta de referência: {atleta['sexo']}, {atleta['peso_kg']} kg "
          f"({peso_lb:.0f} lb)\n")

    for ex in enriquecidos:
        print(f"[{ex['id']}] {ex['name']}")
        if not ex["coverage"]:
            print("    sem dados no strengthlevel.com (coverage: False)\n")
            continue

        slug = ex["strengthlevel_slug"]
        tabela = ex["standards_" + atleta["sexo"]]
        if not tabela:
            print(f"    {slug}: a página não tem tabela de níveis\n")
            continue

        linha = linha_mais_proxima(tabela, peso_lb)
        valores = []
        for nivel in NIVEIS:
            if slug in peso_corporal:
                valores.append(f"{nivel} {linha[nivel]:g}")
            else:
                valores.append(f"{nivel} {linha[nivel] / LB_POR_KG:.0f}")

        if slug in peso_corporal:
            unidade = "valores do site: lb adicionais ou repetições"
        else:
            unidade = "kg para 1 repetição"
        print(f"    {slug}: {' | '.join(valores)} ({unidade})")

        carga = atleta["cargas_kg"].get(slug)
        if carga is not None:
            nivel = get_level(tabela, peso_lb, carga * LB_POR_KG)
            print(f"    com {carga} kg, o atleta é {nivel}")
        print()


def validar_scrape_exercise() -> None:
    """Executa a validação manual antiga de scrape_exercise()."""
    try:
        resultado = scrape_exercise("sofia-press")
    except ValueError as err:
        print("Erro esperado ao validar:", err)
        return

    print("name:", resultado["name"])
    print("slug:", resultado["slug"])
    print(
        "male rows:",
        len(resultado["standards_male"]),
        "| first:",
        resultado["standards_male"][0] if resultado["standards_male"] else None,
    )
    print(
        "female rows:",
        len(resultado["standards_female"]),
        "| first:",
        resultado["standards_female"][0] if resultado["standards_female"] else None,
    )
    print("related:", resultado["related"])


def main() -> None:
    """Aplica a alínea c) a um treino real construído com a API wger.

    O índice e as tabelas ficam em cache/ para não repetir pedidos ao site.
    """
    from fitcli import get_exerciseinfo

    index = load_cache("cache/index.json")
    if index is None:
        index = scrape_index()
        save_cache(index, "cache/index.json")

    treino = treino_wger(get_exerciseinfo(), index)
    if len(treino) < 5:
        raise ValueError(f"Só encontrei {len(treino)} exercícios para o treino.")

    standards_cache = load_cache("cache/standards.json")
    if standards_cache is None:
        standards_cache = {}
    fill_cache(treino, index, standards_cache)
    save_cache(standards_cache, "cache/standards.json")

    enriquecidos = []
    for ex in treino:
        enriquecidos.append(enrich_exercise(ex, index, standards_cache))
    show_levels(enriquecidos, ATLETA_REFERENCIA, index)


if __name__ == "__main__":
    import sys

    try:
        main()
    except requests.RequestException as erro:
        print(f"Erro ao aceder ao strengthlevel.com: {erro}", file=sys.stderr)
        sys.exit(1)
    except (ValueError, NotImplementedError) as erro:
        print(f"Erro: {erro}", file=sys.stderr)
        sys.exit(1)
