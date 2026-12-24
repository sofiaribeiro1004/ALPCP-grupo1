"""Comandos CLI para consultar exercícios da API wger."""

import json
import re
import csv
from collections import Counter

import requests
import typer

app = typer.Typer(
    help="Aplicação de linha de comandos para consultar a API de exercícios wger"
)
API_URL = "https://wger.de/api/v2/exerciseinfo/"
HEADERS = {"User-Agent": "ALPCD-TP1-GrupoPruebas/1.0"}


def get_exerciseinfo() -> list[dict[str, object]]:
    """Obtém todos os exercícios da API, seguindo a paginação."""
    exercises: list[dict[str, object]] = []
    next_url: str | None = API_URL
    parameters: dict[str, str | int] | None = {
        "limit": 100,
        "ordering": "-id",
        "language": 2,
    }

    # O campo «next» indica a página seguinte; os parâmetros só se enviam
    # no primeiro pedido.
    while next_url is not None:
        # Converte falhas HTTP e de JSON em mensagens claras para o utilizador.
        try:
            response = requests.get(
                next_url, params=parameters, headers=HEADERS
            )
            response.raise_for_status()
            payload = response.json()
        except requests.exceptions.RequestException as error:
            typer.echo(f"Erro de ligação à API wger: {error}", err=True)
            raise typer.Exit(code=1) from error
        except ValueError as error:
            typer.echo(
                "A API wger devolveu uma resposta JSON inválida.", err=True
            )
            raise typer.Exit(code=1) from error

        if not isinstance(payload, dict) or not isinstance(
            payload.get("results"), list
        ):
            typer.echo("A API wger devolveu uma estrutura inesperada.", err=True)
            raise typer.Exit(code=1)

        page_next = payload.get("next")
        if not isinstance(page_next, (str, type(None))):
            typer.echo("A API wger devolveu dados de paginação inválidos.", err=True)
            raise typer.Exit(code=1)

        exercises.extend(
            exercise
            for exercise in payload["results"]
            if isinstance(exercise, dict)
        )
        next_url = page_next
        parameters = None

    return exercises

@app.command(name="list-categories")
def _get_list_of_all_categories() -> None:
    """Obtém a lista de todas as categorias de exercícios disponíveis."""
    # Mantém o tratamento de erros da API consistente com o pedido de exercícios.
    try:
        response = requests.get("https://wger.de/api/v2/exercisecategory/", headers=HEADERS)
        response.raise_for_status()
        payload = response.json()
    except requests.exceptions.RequestException as error:
        typer.echo(f"Erro de ligação à API wger: {error}", err=True)
        raise typer.Exit(code=1) from error
    except ValueError as error:
        typer.echo("A API wger devolveu uma resposta JSON inválida.", err=True)
        raise typer.Exit(code=1) from error

    if not isinstance(payload, dict) or not isinstance(payload.get("results"), list):
        typer.echo("A API wger devolveu uma estrutura inesperada.", err=True)
        raise typer.Exit(code=1)

    categories: list[str] = []
    for category in payload["results"]:
        if not isinstance(category, dict):
            continue
        name = category.get("name")
        if isinstance(name, str) and name.strip():
            categories.append(name)
    typer.echo(json.dumps(categories, indent=4, ensure_ascii=False))


def _get_name(exercise: dict[str, object]) -> str:
    """Devolve o nome em inglês ou Unknown se não estiver disponível."""
    translations = exercise.get("translations")
    if isinstance(translations, list):
        for translation in translations:
            if not isinstance(translation, dict):
                continue
            translated_description = translation.get("name")
            if (
                translation.get("language") == 2
                and isinstance(translated_description, str)
                and translated_description.strip()
            ):
                return translated_description
    return "Unknown"


def _get_category(exercise: dict[str, object]) -> str:
    """Devolve o nome da categoria ou «Unknown» se não estiver disponível."""
    category = exercise.get("category")
    if isinstance(category, dict):
        name = category.get("name")
        if isinstance(name, str) and name.strip():
            return name
    return "Unknown"


def _get_muscles(exercise: dict[str, object]) -> list[str]:
    """Devolve os nomes em inglês dos músculos disponíveis."""
    muscles = exercise.get("muscles")
    if not isinstance(muscles, list):
        return []

    names: list[str] = []
    for muscle in muscles:
        if not isinstance(muscle, dict):
            continue
        name = muscle.get("name_en") or muscle.get("name")
        if isinstance(name, str) and name.strip():
            names.append(name)
    return names


def _get_equipment(exercise: dict[str, object]) -> list[str]:
    """Devolve os nomes do equipamento ou «No equipment» se indisponível."""
    equipment = exercise.get("equipment")
    if not isinstance(equipment, list):
        return ["No equipment"]

    names: list[str] = []
    for item in equipment:
        if not isinstance(item, dict):
            continue
        name = item.get("name")
        if isinstance(name, str) and name.strip():
            names.append(name)
    return names or ["No equipment"]

# Alínea A.

@app.command()
def top(
    n: int = typer.Argument(
        ..., help="Número de exercícios mais recentes a apresentar"
    ),
) -> None:
    """Apresenta os N exercícios mais recentes."""
    final_results: list[dict[str, object]] = []
    for exercise in get_exerciseinfo()[:n]:
        final_results.append(
            {
                "name": _get_name(exercise),
                "category": _get_category(exercise),
                "equipment": _get_equipment(exercise),
            }
        )

    typer.echo(json.dumps(final_results, indent=4, ensure_ascii=False))

# Alínea B.

@app.command()
def search(search: str, limit: int) -> None:
    """Procura exercícios por categoria ou músculo em todos os dados da API."""
    search_lower = search.casefold()
    final_results: list[dict[str, object]] = []
    for exercise in get_exerciseinfo():
        if len(final_results) >= limit:
            break

        category = _get_category(exercise)
        muscles = _get_muscles(exercise)
        searchable_values = [category, *muscles]

        if any(search_lower in value.casefold() for value in searchable_values):
            final_results.append(
                {
                    "name": _get_name(exercise),
                    "category": category,
                    "muscles": muscles,
                    "equipment": _get_equipment(exercise),
                }
            )
    if len(final_results) < limit:
        typer.echo(
            f"Foram encontrados {len(final_results)} resultados para a pesquisa "
            f"{search}.",
            err=True
        )
        
    typer.echo(json.dumps(final_results, indent=4, ensure_ascii=False))


# Alínea C.

@app.command(name="type")
def _get_type_exercise_by_id(exercise_id: int) -> None:
    """Determina o tipo de esforço do exercício com o identificador indicado."""
    exercise = next(
        (
            item
            for item in get_exerciseinfo()
            if item.get("id") == exercise_id
        ),
        None,
    )
    if exercise is None:
        typer.echo(
            f"Não foi encontrado nenhum exercício com o ID {exercise_id}.",
            err=True,
        )
        raise typer.Exit(code=1)

    # Reutiliza a classificação comum para evitar regras duplicadas.
    effort_type = _classify_effort(exercise)
    category = _get_category(exercise).casefold()
    muscles = _get_muscles(exercise)

    typer.echo(
        f"Tipo de esforço determinado para o exercício com o ID {exercise_id}: "
        f"{effort_type}. Categoria: {category}, músculos envolvidos: {len(muscles)}."
    )

def _get_description(exercise: dict[str, object]) -> str:
    """Devolve a descrição do exercício em inglês."""
    for translation in exercise.get("translations", []):
        if translation.get("language") == 2:
            return translation.get("description_source") or ""
    return ""

def _matches_search(exercise: dict[str, object], term: str) -> bool:
    """Verifica se o termo aparece na categoria ou nos músculos."""
    searchable_values = [_get_category(exercise), *_get_muscles(exercise)]
    return any(term in value.casefold() for value in searchable_values)

def _classify_effort(exercise: dict[str, object]) -> str:
    """Classifica o esforço como cardio, compound, isolated ou other."""
    category = _get_category(exercise).casefold()
    muscles = _get_muscles(exercise)
    description = _get_description(exercise)

    # Dá prioridade ao cardio, identificado pela categoria ou pela descrição.
    if category == "cardio" or re.search(
        r"\b(cardio|aerobic|running|jogging|cycling|sprint|hiit|burpees?)\b",
        description,
        re.IGNORECASE,
    ):
        return "cardio"

    # As expressões regulares não dependem de maiúsculas ou minúsculas.
    if re.search(
        r"\b(compound|multi-joint)\b", description, re.IGNORECASE
    ) or len(muscles) >= 3:
        return "compound"
    if re.search(
        r"\b(isolated|isolation|single-joint)\b", description, re.IGNORECASE
    ) or len(muscles) == 1:
        return "isolated"
    return "other"

# Alínea D.
# Estes padrões reconhecem variantes da escrita do equipamento nas descrições.
EQUIPMENT_PATTERNS = {
    "barbell": re.compile(r"\bbarbells?\b", re.IGNORECASE),
    "dumbbell": re.compile(r"\bdumb[- ]?bells?\b", re.IGNORECASE),
    "cable": re.compile(r"\b(?:cables?|pulleys?)\b", re.IGNORECASE),
    "machine": re.compile(r"\bmachines?\b", re.IGNORECASE),
    "bodyweight": re.compile(r"\b(?:body[- ]?weight|own weight)\b", re.IGNORECASE),
    "kettlebell": re.compile(r"\bkettle[- ]?bells?\b", re.IGNORECASE),
    "bench": re.compile(r"\bbench(?:es)?\b", re.IGNORECASE),
    "resistance band": re.compile(r"\b(?:resistance )?bands?\b", re.IGNORECASE),
    "ez bar": re.compile(r"\bez[- ]?(?:curl[- ]?)?bars?\b", re.IGNORECASE),
    "pull-up bar": re.compile(r"\b(?:pull|chin)[- ]?up bars?\b", re.IGNORECASE),
}

def _count_equipment(exercises: list[dict[str, object]]) -> list[dict[str, int]]:
    """Contabiliza as menções a cada equipamento nas descrições dos exercícios."""
    counter = Counter()
    for exercise in exercises:
        description = _get_description(exercise)
        for equipment_name, pattern in EQUIPMENT_PATTERNS.items():
            occurrences = len(pattern.findall(description))
            if occurrences:
                counter[equipment_name] += occurrences
    # Ordena os equipamentos por número decrescente de ocorrências.
    return [{name: count} for name, count in counter.most_common()]

@app.command()
def equipment(
    category: str = typer.Argument(..., help="Nome da categoria, por exemplo, chest"),
) -> None:
    """Conta menções a equipamento nas descrições dos exercícios de uma categoria."""
    all_exercises = get_exerciseinfo()
    selected = [
        exercise
        for exercise in all_exercises
        if _get_category(exercise).casefold() == category.casefold()
    ]
    if not selected:
        available = sorted({_get_category(e) for e in all_exercises} - {"Unknown"})
        typer.echo(
            f'Categoria "{category}" não encontrada. ',
            f"Categorias disponíveis: {', '.join(available)}",
            err=True,
        )
        raise typer.Exit(code=1)

    typer.echo(json.dumps(_count_equipment(selected), indent=4))

# Alínea E.
def _build_workout(
    exercises: list[dict[str, object]], groups: list[str], effort: str, n: int
) -> dict[str, list[dict[str, object]]]:
    """Escolhe até N exercícios do tipo pedido para cada grupo."""
    plan: dict[str, list[dict[str, object]]] = {}
    for group in groups:
        selected: list[dict[str, object]] = []
        for exercise in exercises:
            if len(selected) >= n:
                break
            # Reutiliza os critérios de pesquisa e classificação já definidos.
            if not _matches_search(exercise, group):
                continue
            effort_type = _classify_effort(exercise)
            if effort != "any" and effort_type != effort:
                continue
            selected.append(
                {
                    "id": exercise.get("id"),
                    "name": _get_name(exercise),
                    "type": effort_type,
                    "category": _get_category(exercise),
                    "muscles": _get_muscles(exercise),
                    "equipment": _get_equipment(exercise),
                }
            )
        if not selected:
            typer.echo(
                f"Aviso: não foram encontrados exercícios para «{group}».",
                err=True,
            )
        plan[group] = selected
    return plan

def _export_csv(plan: dict[str, list[dict[str, object]]], path: str) -> int:
    """Exporta o plano para CSV e devolve o número de registos escritos."""
    fields = ["group", "id", "name", "type", "category", "muscles", "equipment"]
    records = 0
    with open(path, "w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        for group, exercises in plan.items():
            for exercise in exercises:
                writer.writerow(
                    exercise | {
                        "group": group,
                        # Junta as listas, pois cada célula guarda um valor textual.
                        "muscles": "; ".join(exercise["muscles"]),
                        "equipment": "; ".join(exercise["equipment"]),
                    }
                )
                records += 1
    return records

@app.command()
def workout(
    groups: str = typer.Argument(
        ...,
        help="Músculos ou categorias separados por vírgulas, por exemplo, biceps,back",
    ),
    effort: str = typer.Argument(..., help="Tipo de esforço: compound, isolated ou any"),
    n: int = typer.Argument(
        ..., min=1, help="Número máximo de exercícios por músculo ou categoria"
    ),
    csv: str | None = None,
) -> None:
    """Gera um plano de treino personalizado."""
    effort = effort.casefold()
    if effort not in ("compound", "isolated", "any"):
        typer.echo("O tipo de esforço deve ser: compound, isolated ou any.", err=True)
        raise typer.Exit(code=1)

    group_list = [g.strip().casefold() for g in groups.split(",") if g.strip()]
    if not group_list:
        typer.echo("Indique pelo menos um músculo ou uma categoria.", err=True)
        raise typer.Exit(code=1)

    # Obtém os dados uma única vez e reutiliza-os em todos os grupos.
    plan = _build_workout(get_exerciseinfo(), group_list, effort, n)

    if csv:
        try:
            records = _export_csv(plan, csv)
        except OSError as error:
            typer.echo(
                f"Não foi possível escrever o ficheiro {csv}: {error}",
                err=True,
            )
            raise typer.Exit(code=1) from error
        typer.echo(f"Ficheiro exportado: {csv} ({records} registos).")
    else:
        typer.echo(json.dumps(plan, indent=4, ensure_ascii=False))

if __name__ == "__main__":
    app()