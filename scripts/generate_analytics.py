
#!/usr/bin/env python3
"""
GitHub Analytics - João Mendes

Gera um painel SVG personalizado usando a API pública do GitHub.

Características:
- Cards individuais de estatísticas.
- Linguagens com barras horizontais.
- Identidade visual Premium Dark + Blue.
- Atualização automática pelo GitHub Actions.
- Código organizado e comentado para facilitar manutenção.

Não utiliza bibliotecas externas.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request

from collections import Counter
from datetime import datetime, timezone
from html import escape
from pathlib import Path


# ============================================================
# CONFIGURAÇÕES GERAIS
# ============================================================

USERNAME = os.environ.get(
    "GITHUB_USERNAME",
    "joaomendes21"
)

TOKEN = os.environ.get("GITHUB_TOKEN", "")

OUTPUT = Path("images/github-analytics.svg")


# ============================================================
# IDENTIDADE VISUAL - PREMIUM BLUE
# ============================================================

BG = "#0D1117"
CARD = "#111C2D"
BORDER = "#233B5D"

BLUE = "#58A6FF"
BLUE_LIGHT = "#79C0FF"

TEXT = "#E6EDF3"
MUTED = "#8B9BB4"

LANG_COLORS = {
    "JavaScript": "#F1E05A",
    "TypeScript": "#3178C6",
    "Python": "#3572A5",
    "HTML": "#E34C26",
    "CSS": "#563D7C",
    "Dart": "#00B4AB",
    "Java": "#B07219",
    "C#": "#178600",
    "C++": "#F34B7D",
    "PHP": "#4F5D95",
    "Go": "#00ADD8",
    "Ruby": "#701516",
    "Kotlin": "#A97BFF",
    "Swift": "#F05138",
}


# ============================================================
# COMUNICAÇÃO COM A API DO GITHUB
# ============================================================

def api(path: str):
    """
    Consulta um endpoint da API do GitHub.

    O token é fornecido pelo GitHub Actions.
    Não coloque tokens diretamente neste código.
    """

    url = "https://api.github.com" + path

    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "joaomendes21-github-analytics",
    }

    if TOKEN:
        headers["Authorization"] = f"Bearer {TOKEN}"

    request = urllib.request.Request(
        url,
        headers=headers
    )

    with urllib.request.urlopen(
        request,
        timeout=30
    ) as response:

        return json.loads(
            response.read().decode("utf-8")
        )


# ============================================================
# BUSCAR REPOSITÓRIOS
# ============================================================

def get_repositories():
    """
    Busca os repositórios pertencentes ao usuário.

    A paginação permite consultar até 1.000 repositórios.
    """

    repositories = []

    page = 1

    while page <= 10:

        batch = api(
            f"/users/{USERNAME}/repos"
            f"?type=owner&per_page=100"
            f"&sort=updated&page={page}"
        )

        if not batch:
            break

        repositories.extend(batch)

        if len(batch) < 100:
            break

        page += 1

    return repositories


# ============================================================
# ELEMENTOS SVG
# ============================================================

def svg_text(
    x,
    y,
    value,
    size=16,
    color=TEXT,
    weight=400,
    anchor="start"
):
    """
    Cria um elemento de texto SVG.
    """

    return (
        f'<text x="{x}" y="{y}" '
        f'fill="{color}" '
        f'font-size="{size}" '
        f'font-weight="{weight}" '
        f'font-family="Inter, Segoe UI, Arial, sans-serif" '
        f'text-anchor="{anchor}">'
        f'{escape(str(value))}'
        f'</text>'
    )


def rounded_rect(
    x,
    y,
    width,
    height,
    fill=CARD,
    stroke="none",
    radius=16
):
    """
    Cria um retângulo com bordas arredondadas.
    """

    return (
        f'<rect x="{x}" y="{y}" '
        f'width="{width}" height="{height}" '
        f'rx="{radius}" fill="{fill}" '
        f'stroke="{stroke}" stroke-width="1"/>'
    )


# ============================================================
# CONSTRUIR O PAINEL DE ESTATÍSTICAS
# ============================================================

def build_svg(
    user,
    repositories,
    language_totals,
    recent_commits
):
    """
    Monta o painel completo de Analytics.

    Os números são obtidos diretamente da API.
    """

    public_repos = int(
        user.get("public_repos", len(repositories))
    )

    followers = int(user.get("followers", 0))
    following = int(user.get("following", 0))

    stars = sum(
        int(repo.get("stargazers_count", 0))
        for repo in repositories
    )

    forks = sum(
        int(repo.get("forks_count", 0))
        for repo in repositories
    )

    total_bytes = sum(language_totals.values())

    languages = sorted(
        language_totals.items(),
        key=lambda item: item[1],
        reverse=True
    )[:6]

    width = 960
    height = 690

    parts = [

        # Estrutura principal
        (
            f'<svg xmlns="http://www.w3.org/2000/svg" '
            f'width="{width}" height="{height}" '
            f'viewBox="0 0 {width} {height}">'
        ),

        # Fundo e borda
        rounded_rect(
            1, 1,
            width - 2,
            height - 2,
            BG,
            BORDER,
            22
        ),

        # Cabeçalho
        svg_text(
            32, 48,
            USERNAME.upper(),
            13,
            BLUE,
            700
        ),

        svg_text(
            32, 82,
            "GitHub Analytics",
            29,
            TEXT,
            700
        ),

        svg_text(
            width - 32,
            48,
            "DADOS DO PERFIL",
            12,
            MUTED,
            600,
            "end"
        ),

        # Indicador de atualização
        (
            f'<circle cx="{width - 42}" '
            f'cy="76" r="5" fill="#3FB950"/>'
        ),

        svg_text(
            width - 56,
            81,
            "ATUALIZADO",
            11,
            MUTED,
            600,
            "end"
        ),
    ]


    # ========================================================
    # CARDS SUPERIORES
    # ========================================================

    cards = [

        ("REPOSITÓRIOS", public_repos, "públicos"),

        ("ESTRELAS", stars, "recebidas"),

        ("SEGUIDORES", followers, "no GitHub"),

        (
            "COMMITS RECENTES",
            recent_commits,
            "eventos públicos visíveis"
        ),
    ]

    card_y = 112
    card_width = 204
    card_height = 112
    gap = 16

    for index, (label, value, note) in enumerate(cards):

        x = 32 + index * (card_width + gap)

        parts.append(
            rounded_rect(
                x,
                card_y,
                card_width,
                card_height,
                CARD,
                BORDER,
                14
            )
        )

        parts.append(
            svg_text(
                x + 17,
                card_y + 29,
                label,
                11,
                MUTED,
                700
            )
        )

        parts.append(
            svg_text(
                x + 17,
                card_y + 72,
                value,
                32,
                BLUE_LIGHT,
                700
            )
        )

        parts.append(
            svg_text(
                x + 17,
                card_y + 94,
                note,
                11,
                MUTED,
                400
            )
        )


    # ========================================================
    # PAINEL DE LINGUAGENS
    # ========================================================

    panel_y = 248

    parts.append(
        rounded_rect(
            32,
            panel_y,
            570,
            390,
            CARD,
            BORDER,
            16
        )
    )

    parts.append(
        svg_text(
            56,
            panel_y + 38,
            "Linguagens mais utilizadas",
            19,
            TEXT,
            700
        )
    )

    parts.append(
        svg_text(
            56,
            panel_y + 62,
            "Distribuição por tamanho dos arquivos",
            11,
            MUTED
        )
    )

    if languages and total_bytes:

        y = panel_y + 112

        for name, amount in languages:

            percentage = (
                amount / total_bytes
            ) * 100

            color = LANG_COLORS.get(
                name,
                BLUE
            )

            # Nome da linguagem
            parts.append(
                svg_text(
                    56,
                    y,
                    name,
                    14,
                    TEXT,
                    600
                )
            )

            # Porcentagem
            parts.append(
                svg_text(
                    576,
                    y,
                    f"{percentage:.1f}%",
                    13,
                    BLUE_LIGHT,
                    600,
                    "end"
                )
            )

            # Fundo da barra
            parts.append(
                rounded_rect(
                    56,
                    y + 14,
                    520,
                    10,
                    "#26364E",
                    "none",
                    5
                )
            )

            # Barra proporcional
            bar_width = max(
                2,
                520 * percentage / 100
            )

            parts.append(
                rounded_rect(
                    56,
                    y + 14,
                    bar_width,
                    10,
                    color,
                    "none",
                    5
                )
            )

            y += 48

    else:

        parts.append(
            svg_text(
                56,
                panel_y + 120,
                "Ainda não há dados de linguagens disponíveis.",
                14,
                MUTED
            )
        )


    # ========================================================
    # RESUMO DO PERFIL
    # ========================================================

    side_x = 622
    side_width = 306

    parts.append(
        rounded_rect(
            side_x,
            panel_y,
            side_width,
            390,
            CARD,
            BORDER,
            16
        )
    )

    parts.append(
        svg_text(
            side_x + 24,
            panel_y + 38,
            "Resumo do perfil",
            19,
            TEXT,
            700
        )
    )

    details = [

        (
            "ANO DE CRIAÇÃO",
            (user.get("created_at") or "----")[:4]
        ),

        ("SEGUINDO", following),

        ("FORKS RECEBIDOS", forks),

        (
            "REPOSITÓRIOS COM ESTRELAS",
            sum(
                1 for repo in repositories
                if repo.get("stargazers_count", 0) > 0
            )
        ),
    ]

    y = panel_y + 92

    for label, value in details:

        parts.append(
            svg_text(
                side_x + 24,
                y,
                label,
                10,
                MUTED,
                700
            )
        )

        parts.append(
            svg_text(
                side_x + 24,
                y + 25,
                value,
                20,
                BLUE_LIGHT,
                700
            )
        )

        y += 70


    # ========================================================
    # RODAPÉ
    # ========================================================

    parts.append(
        rounded_rect(
            32,
            658,
            896,
            1,
            BORDER,
            "none",
            0
        )
    )

    parts.append(
        svg_text(
            32,
            677,
            "JOAOMENDES21 · BUILDING THE FUTURE",
            10,
            MUTED,
            600
        )
    )

    generated = datetime.now(
        timezone.utc
    ).strftime("%Y-%m-%d %H:%M UTC")

    parts.append(
        svg_text(
            928,
            677,
            f"Gerado em {generated}",
            10,
            MUTED,
            400,
            "end"
        )
    )

    parts.append("</svg>")

    return "\n".join(parts)


# ============================================================
# EXECUÇÃO PRINCIPAL
# ============================================================

def main():

    print("Iniciando GitHub Analytics...")

    # Buscar dados do perfil
    user = api(
        f"/users/{USERNAME}"
    )

    # Buscar repositórios
    repositories = get_repositories()

    # Acumular linguagens
    language_totals = Counter()

    for repo in repositories:

        # Ignorar repositórios derivados
        if repo.get("fork"):
            continue

        try:

            languages = api(
                f"/repos/{repo['full_name']}/languages"
            )

            language_totals.update(
                languages
            )

        except (
            urllib.error.URLError,
            urllib.error.HTTPError
        ):

            print(
                f"Não foi possível consultar: {repo['name']}"
            )


    # ========================================================
    # COMMITS RECENTES
    # ========================================================

    recent_commits = 0

    try:

        events = api(
            f"/users/{USERNAME}/events/public?per_page=100"
        )

        for event in events:

            if event.get("type") == "PushEvent":

                recent_commits += len(
                    event.get(
                        "payload",
                        {}
                    ).get(
                        "commits",
                        []
                    )
                )

    except (
        urllib.error.URLError,
        urllib.error.HTTPError
    ):

        print(
            "Não foi possível consultar os eventos públicos."
        )


    # ========================================================
    # GERAR SVG
    # ========================================================

    OUTPUT.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    svg = build_svg(
        user,
        repositories,
        language_totals,
        recent_commits
    )

    OUTPUT.write_text(
        svg,
        encoding="utf-8"
    )

    print(
        f"Analytics gerado com sucesso: {OUTPUT}"
    )


if __name__ == "__main__":
    main()
