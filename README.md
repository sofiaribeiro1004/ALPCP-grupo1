# ALPCD 2026/27 – Grupo 1

Trabalho prático de ALPCD, em duas partes:

- **TP1 – `fitcli.py`**: ferramenta de linha de comandos que consulta a API
  pública [wger](https://wger.de/api/v2/) e cria planos de treino.
- **TP2 – `scraper.py`**: web scraping do
  [strengthlevel.com](https://strengthlevel.com/strength-standards) para
  juntar aos exercícios do plano de treino os níveis de força de referência.

## Instalação

É preciso Python 3.10 ou mais recente.

```console
python -m pip install requests typer beautifulsoup4 lxml
```

## Estrutura do repositório

| Ficheiro | Conteúdo |
|---|---|
| `fitcli.py` | Comandos do TP1 (alíneas A a E) |
| `scraper.py` | Funções de scraping do TP2 (alíneas a, b e c) |
| `.gitignore` | Ficheiros que não vão para o git (`__pycache__/`, páginas `.html` de teste e a pasta `cache/`) |

---

## TP1 – `fitcli.py`

Os exercícios são obtidos com `get_exerciseinfo()`, que pede páginas de 100
registos em inglês (`language=2`), ordenados do mais recente para o mais
antigo, e segue o campo `next` até à última página. Se houver um erro de
ligação, uma resposta JSON inválida ou uma estrutura inesperada, o programa
mostra uma mensagem no canal de erros e termina com código 1.

Os resultados abaixo são exemplos: os exercícios mudam consoante os dados da
API.

Para ver a ajuda de todos os comandos:

```console
python fitcli.py --help
```

### `list-categories`

Mostra, em JSON, os nomes de todas as categorias de exercícios.

```console
python fitcli.py list-categories
[
    "Abs",
    "Arms",
    "Back",
    "Calves",
    "Cardio",
    "Chest",
    "Legs",
    "Shoulders"
]
```

### A) `top N`

Mostra os N exercícios mais recentes, com nome, categoria e equipamento.

```console
python fitcli.py top 1
[
    {
        "name": "Example exercise",
        "category": "Chest",
        "equipment": ["Dumbbell"]
    }
]
```

### B) `search TERMO LIMITE`

Procura exercícios cuja categoria ou músculos contenham o termo, sem
distinguir maiúsculas de minúsculas, até ao limite indicado. Se houver menos
resultados do que o limite, mostra um aviso no canal de erros.

```console
python fitcli.py search chest 1
[
    {
        "name": "Example exercise",
        "category": "Chest",
        "muscles": ["Pectoralis major"],
        "equipment": ["Dumbbell"]
    }
]
```

### C) `type ID`

Classifica o esforço do exercício com o identificador indicado:

- `cardio`: a categoria é Cardio, ou a descrição fala em cardio, aerobic,
  running, jogging, cycling, sprint, HIIT ou burpees;
- `compound`: a descrição diz compound ou multi-joint, ou o exercício trabalha
  3 ou mais músculos;
- `isolated`: a descrição diz isolated, isolation ou single-joint, ou o
  exercício trabalha 1 músculo;
- `other`: nos restantes casos.

```console
python fitcli.py type 123
Tipo de esforço determinado para o exercício com o ID 123: isolated. Categoria: arms, músculos envolvidos: 1.
```

Se o identificador não existir, mostra um erro e termina com código 1.

### D) `equipment CATEGORIA`

Conta quantas vezes cada equipamento é mencionado nas descrições dos
exercícios de uma categoria, do mais para o menos mencionado. Os equipamentos
são reconhecidos com expressões regulares (`EQUIPMENT_PATTERNS`), que aceitam
singular e plural e escritas com ou sem hífen (por exemplo, `dumbbell`,
`dumb-bells`).

```console
python fitcli.py equipment chest
[
    {
        "dumbbell": 12
    },
    {
        "barbell": 8
    },
    {
        "bench": 5
    }
]
```

Se a categoria não existir, mostra a lista de categorias disponíveis e termina
com código 1.

### E) `workout GRUPOS ESFORÇO N [--csv FICHEIRO]`

Cria um plano de treino com até N exercícios para cada grupo (músculo ou
categoria, separados por vírgulas) e para o tipo de esforço pedido
(`compound`, `isolated` ou `any`). Reutiliza a pesquisa da alínea B e a
classificação da alínea C. Para cada grupo sem exercícios, mostra um aviso.

```console
python fitcli.py workout biceps,back any 1
{
    "biceps": [
        {
            "id": 2780,
            "name": "Manual Self-Resisted Biceps Curl",
            "type": "isolated",
            "category": "Arms",
            "muscles": ["Biceps"],
            "equipment": ["none (bodyweight exercise)"]
        }
    ],
    "back": [
        ...
    ]
}
```

Com `--csv`, o plano é gravado num ficheiro em vez de ser mostrado:

```console
python fitcli.py workout biceps,back any 2 --csv plano.csv
Ficheiro exportado: plano.csv (4 registos).
```

O CSV tem as colunas `group`, `id`, `name`, `type`, `category`, `muscles` e
`equipment`. Quando há vários músculos ou equipamentos, ficam na mesma célula,
separados por `; `.

---

## TP2 – `scraper.py`

### Regras de scraping

Todos os pedidos ao site passam pela função `fetch(url)`, que:

- envia um User-Agent que identifica o trabalho
  (`ALPCD-TP2-UMinho/1.0 (trabalho académico)`);
- espera pelo menos 1 segundo entre pedidos;
- chama `raise_for_status()`, para que uma página com erro (404, 500, ...)
  não seja tratada como se estivesse certa.

Verificámos o [`robots.txt`](https://strengthlevel.com/robots.txt) do site a
26/12/2026. Permite o acesso a todo o site (`User-agent: *` / `Allow: /`) e
não define um tempo mínimo entre pedidos. Mantemos a pausa de 1 segundo, como
pede o enunciado.

Para não repetir pedidos, os resultados podem ser guardados em JSON com
`save_cache(data, caminho)` e lidos com `load_cache(caminho)`, que devolve
`None` se o ficheiro não existir. A pasta `cache/` não vai para o git.

As páginas são lidas com o BeautifulSoup e o leitor `lxml`, mais rápido e
tolerante a HTML mal formado. Tem de ser instalado à parte (ver Instalação).

### a) `scrape_index()`

Lê a página principal das strength standards e devolve a lista dos exercícios
disponíveis (64, à data de 24/12/2026), cada um com o slug (o identificador no
endereço), o nome e o tipo de equipamento.

```python
>>> import scraper
>>> exercicios = scraper.scrape_index()
>>> len(exercicios)
64
>>> exercicios[0]
{'slug': 'bench-press', 'name': 'Bench Press', 'equipment': 'Barbell'}
```

Como funciona: a página tem uma lista com um título `<h3>` por equipamento
(Barbell, Bodyweight, Dumbbell, Machine, Cable), seguido de uma lista `<ul>`
com os links dos exercícios. A função percorre cada título, lê a lista que vem
a seguir e tira o slug de cada link com a expressão regular
`/strength-standards/([a-z0-9-]+)$`. Se a lista não for encontrada (por
exemplo, se o site mudar), lança um `ValueError` com uma mensagem clara.

### b) `scrape_exercise(slug)`

<!-- A COMPLETAR quando a alínea b) estiver no scraper.py: exemplo real e explicação. -->

Lê a página de um exercício
(`https://strengthlevel.com/strength-standards/<slug>`) e devolve:

```python
{
    "name": "Bench Press",
    "slug": "bench-press",
    "standards_male": [
        {"bodyweight_lb": 110.0, "Beginner": 60.0, "Novice": 90.0,
         "Intermediate": 128.0, "Advanced": 172.0, "Elite": 221.0},
        ...
    ],
    "standards_female": [...],
    "records": {},            # vazio se a página não tiver recordes
    "related": ["squat", "deadlift", ...]
}
```

### c) `enrich_exercise(ex, index, standards_cache)`

Junta a um exercício da wger (TP1) os níveis de força do strengthlevel. Devolve
uma cópia do exercício, sem alterar o original:

- se o exercício estiver no índice da alínea a), acrescenta `"coverage": True`,
  o `strengthlevel_slug`, o `standards_male` e o `standards_female`;
- se não estiver, acrescenta só `"coverage": False`.

Correspondência de nomes: os nomes não são iguais nos dois sites. Cada nome é
transformado num conjunto de palavras, em minúsculas, no singular e sem as que
não mudam o exercício (por exemplo, "biceps" ou "custom"), a que se junta o
equipamento. Só há correspondência se os dois conjuntos forem iguais:

- "Barbell Biceps Curl" e "Barbell Curl" dão `{barbell, curl}`: coincidem;
- "Cable Fly" e "Dumbbell Fly" não coincidem, por isso "Cable Fly" fica com
  `"coverage": False`.

Cache: `standards_cache` é um dicionário slug -> resultado de
`scrape_exercise()`. A função `fill_cache()` preenche-o, com um só pedido por
exercício.

Atleta de referência: homem de 80 kg, com cargas de exemplo de nível Elite
(`ATLETA_REFERENCIA`). Usa-se a linha da tabela com o peso corporal mais próximo
e o nível é o mais alto cuja carga o atleta atinge.

Ao correr o `scraper.py`, a função é aplicada a um treino de até 10 exercícios
recentes da wger: 8 com cobertura e 2 sem. Exemplo, com parte do resultado:

```console
python scraper.py
Atleta de referência: male, 80 kg (176 lb)

[2751] Hip Thrust (Custom)
    hip-thrust: Beginner 59 | Novice 99 | Intermediate 152 | Advanced 217 | Elite 290 (kg para 1 repetição)
    com 291 kg, o atleta é Elite

[2783] Péndulo Supino
    não está no índice do strengthlevel.com (coverage: False)
```

Os valores do site estão em libras e são mostrados em kg. Nos exercícios de peso
corporal, como as Pull Ups, mantêm-se em libras e são o peso a somar ao do corpo;
um valor negativo é a ajuda de que a pessoa precisa.

Testes da alínea c), sem acesso à internet:

```console
python -m pip install pytest
python -m pytest test_enrich.py
```