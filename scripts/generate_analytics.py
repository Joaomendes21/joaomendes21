#!/usr/bin/env python3
"""
GitHub Analytics 2.0 - João Mendes

Gera um painel SVG com estatísticas do GitHub:
- Repositórios públicos e privados autorizados pelo token.
- Estrelas, commits totais e commits dos últimos 90 dias.
- Dias ativos e projetos com atividade recente.
- Linguagens mais utilizadas.
- Classificação de atividade: C, B, A, A+, S, SS ou SSS.

Código dividido em funções pequenas e comentadas para facilitar
a leitura, a manutenção e futuras melhorias.
Dependências: somente a biblioteca padrão do Python.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.parse
import urllib.request

from collections import Counter
from datetime import datetime, timedelta, timezone
from html import escape
from pathlib import Path


# ============================================================
# CONFIGURAÇÕES GERAIS
# ============================================================

USERNAME = os.environ.get("GITHUB_USERNAME", "joaomendes21")
TOKEN = os.environ.get("GH_STATS_TOKEN") or os.environ.get("GITHUB_TOKEN", "")
PRIVATE_TOKEN = os.environ.get("GH_STATS_TOKEN", "")
OUTPUT = Path("images/github-analytics.svg")

ACTIVITY_DAYS = 90
MAX_COMMIT_PAGES_PER_REPO = 100  # Até 10.000 commits por repositório.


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
GREEN = "#3FB950"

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
    """Consulta a API REST do GitHub e converte a resposta JSON."""

    url = "https://api.github.com" + path
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "joaomendes21-github-analytics",
    }

    # O token vem dos Secrets do GitHub Actions.
    # Nunca coloque credenciais diretamente neste arquivo.
    if TOKEN:
        headers["Authorization"] = f"Bearer {TOKEN}"

    request = urllib.request.Request(url, headers=headers)

    with urllib.request.urlopen(request, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))


# ============================================================
# BUSCAR REPOSITÓRIOS
# ============================================================

def get_repositories():
    """
    Busca os repositórios pertencentes ao usuário.

    Só usa /user/repos quando GH_STATS_TOKEN (token pessoal) foi
    configurado. O GITHUB_TOKEN automático do Actions é limitado ao
    repositório atual e não deve ser confundido com um token pessoal.

    Sem GH_STATS_TOKEN, usa o endpoint público do perfil, como fazia
    a versão anterior do painel. Assim, a atualização pública funciona
    sem exigir a criação de um novo segredo.
    """

    repositories = []
    page = 1

    while True:
        if PRIVATE_TOKEN:
            path = (
                f"/user/repos?affiliation=owner"
                f"&per_page=100&page={page}&sort=updated"
            )
        else:
            path = (
                f"/users/{USERNAME}/repos?type=owner"
                f"&per_page=100&page={page}&sort=updated"
            )

        batch = api(path)

        if not batch:
            break

        # /user/repos pode listar repositórios de outras afiliações.
        # Mantemos apenas os que pertencem ao próprio usuário.
        for repo in batch:
            owner = repo.get("owner", {}).get("login", "").lower()
            if owner == USERNAME.lower():
                repositories.append(repo)

        if len(batch) < 100:
            break

        page += 1

    return repositories


# ============================================================
# COMMITS E ATIVIDADE
# ============================================================

def parse_commit_date(commit):
    """Lê a data do autor do commit, tratando valores ausentes."""

    raw_date = (
        commit.get("commit", {})
        .get("author", {})
        .get("date")
    )

    if not raw_date:
        return None

    try:
        return datetime.fromisoformat(raw_date.replace("Z", "+00:00"))
    except ValueError:
        return None


def get_commit_statistics(repositories):
    """
    Conta commits associados ao usuário nos repositórios próprios.

    Também mede, nos últimos 90 dias:
    - Quantidade de commits recentes.
    - Dias diferentes com pelo menos um commit.
    - Quantidade de repositórios com atividade.

    O filtro author do GitHub depende da associação do e-mail do
    commit à conta. Commits sem essa associação podem não aparecer.
    """

    activity_start = datetime.now(timezone.utc) - timedelta(days=ACTIVITY_DAYS)

    total_commits = 0
    recent_commits = 0
    active_days = set()
    active_repositories = 0

    for repo in repositories:
        full_name = repo.get("full_name")
        if not full_name:
            continue

        repo_recent = 0
        page = 1

        while page <= MAX_COMMIT_PAGES_PER_REPO:
            query = urllib.parse.urlencode({
                "author": USERNAME,
                "per_page": 100,
                "page": page,
            })

            try:
                commits = api(f"/repos/{full_name}/commits?{query}")
            except urllib.error.HTTPError as error:
                # Repositórios vazios podem retornar HTTP 409.
                # Uma falha isolada não deve interromper o painel.
                print(
                    f"Aviso: falha ao consultar {full_name}: "
                    f"HTTP {error.code}"
                )
                break
            except urllib.error.URLError as error:
                print(f"Aviso: conexão indisponível em {full_name}: {error}")
                break

            if not commits:
                break

            total_commits += len(commits)

            for item in commits:
                commit_date = parse_commit_date(item)

                if commit_date and commit_date >= activity_start:
                    recent_commits += 1
                    repo_recent += 1
                    active_days.add(commit_date.date())

            if len(commits) < 100:
                break

            page += 1

        if repo_recent:
            active_repositories += 1

    return {
        "total": total_commits,
        "recent": recent_commits,
        "active_days": len(active_days),
        "active_repositories": active_repositories,
    }


# ============================================================
# LINGUAGENS DE PROGRAMAÇÃO
# ============================================================

def get_language_totals(repositories):
    """Soma bytes por linguagem e ignora repositórios derivados."""

    totals = Counter()

    for repo in repositories:
        if repo.get("fork"):
            continue

        full_name = repo.get("full_name")
        if not full_name:
            continue

        try:
            totals.update(api(f"/repos/{full_name}/languages"))
        except (urllib.error.URLError, urllib.error.HTTPError) as error:
            print(f"Aviso: linguagens indisponíveis em {full_name}: {error}")

    return totals


# ============================================================
# CLASSIFICAÇÃO DE ATIVIDADE
# ============================================================

def calculate_rank(stats):
    """
    Calcula uma classificação de atividade baseada nos últimos 90 dias.

    Pontuação máxima: 100 pontos.
    - Commits recentes: até 40 pontos.
    - Dias ativos: até 40 pontos.
    - Repositórios ativos: até 20 pontos.

    A classificação mede consistência e atividade no GitHub.
    Não é uma avaliação absoluta de habilidade ou senioridade.
    """

    commit_points = min(stats["recent"] / 100, 1) * 40
    consistency_points = min(stats["active_days"] / 45, 1) * 40
    project_points = min(stats["active_repositories"] / 5, 1) * 20

    score = round(commit_points + consistency_points + project_points)

    # Limites do ranking: do nível mais alto ao nível inicial.
    levels = [
        (90, "SSS", "Elite"),
        (78, "SS", "Excelente"),
        (65, "S", "Muito forte"),
        (52, "A+", "Avançado"),
        (40, "A", "Consistente"),
        (20, "B", "Em evolução"),
        (0, "C", "Iniciante"),
    ]

    for minimum, label, description in levels:
        if score >= minimum:
            return {
                "score": score,
                "label": label,
                "description": description,
            }

    return {"score": score, "label": "C", "description": "Iniciante"}


# ============================================================
# ELEMENTOS SVG REUTILIZÁVEIS
# ============================================================

def svg_text(x, y, value, size=16, color=TEXT, weight=400, anchor="start"):
    """Cria texto SVG escapando caracteres especiais."""

    return (
        f'<text x="{x}" y="{y}" fill="{color}" '
        f'font-size="{size}" font-weight="{weight}" '
        f'font-family="Inter, Segoe UI, Arial, sans-serif" '
        f'text-anchor="{anchor}">{escape(str(value))}</text>'
    )


def rounded_rect(x, y, width, height, fill=CARD, stroke="none", radius=16):
    """Cria um retângulo SVG com cantos arredondados."""

    return (
        f'<rect x="{x}" y="{y}" width="{width}" height="{height}" '
        f'rx="{radius}" fill="{fill}" stroke="{stroke}" stroke-width="1"/>'
    )


def add_stat_card(parts, x, y, label, value, note, value_color=BLUE_LIGHT):
    """Desenha um card compacto de estatística."""

    parts.append(rounded_rect(x, y, 290, 88, CARD, BORDER, 14))
    parts.append(svg_text(x + 17, y + 25, label, 11, MUTED, 700))
    parts.append(svg_text(x + 17, y + 61, value, 27, value_color, 700))
    parts.append(svg_text(x + 273, y + 61, note, 10, MUTED, 500, "end"))


# ============================================================
# PAINEL DE LINGUAGENS
# ============================================================

def add_language_panel(parts, language_totals):
    """Desenha barras proporcionais para as seis linguagens principais."""

    x, y, width, height = 32, 316, 570, 390

    parts.append(rounded_rect(x, y, width, height, CARD, BORDER, 16))
    parts.append(svg_text(56, y + 38, "Linguagens mais utilizadas", 19, TEXT, 700))
    parts.append(svg_text(56, y + 62, "Distribuição por tamanho dos arquivos", 11, MUTED))

    total_bytes = sum(language_totals.values())
    languages = sorted(
        language_totals.items(),
        key=lambda item: item[1],
        reverse=True
    )[:6]

    if not languages or not total_bytes:
        parts.append(
            svg_text(56, y + 120, "Ainda não há dados de linguagens disponíveis.", 14, MUTED)
        )
        return

    current_y = y + 112

    for name, amount in languages:
        percentage = amount / total_bytes * 100
        color = LANG_COLORS.get(name, BLUE)

        parts.append(svg_text(56, current_y, name, 14, TEXT, 600))
        parts.append(
            svg_text(576, current_y, f"{percentage:.1f}%", 13, BLUE_LIGHT, 600, "end")
        )

        # Trilha de fundo e barra proporcional.
        parts.append(rounded_rect(56, current_y + 14, 520, 10, "#26364E", "none", 5))
        bar_width = max(2, 520 * percentage / 100)
        parts.append(
            rounded_rect(56, current_y + 14, bar_width, 10, color, "none", 5)
        )

        current_y += 48


# ============================================================
# RESUMO DO PERFIL
# ============================================================

def add_profile_panel(parts, user, repositories, stats):
    """Desenha informações complementares do perfil."""

    x, y, width, height = 622, 316, 306, 390
    parts.append(rounded_rect(x, y, width, height, CARD, BORDER, 16))
    parts.append(svg_text(x + 24, y + 38, "Resumo do perfil", 19, TEXT, 700))

    public_repos = sum(1 for repo in repositories if repo.get("visibility") == "public")
    private_repos = sum(1 for repo in repositories if repo.get("visibility") == "private")
    forks = sum(int(repo.get("forks_count", 0)) for repo in repositories)

    details = [
        ("ANO DE CRIAÇÃO", (user.get("created_at") or "----")[:4]),
        ("REPOSITÓRIOS PÚBLICOS", public_repos),
        ("REPOSITÓRIOS PRIVADOS", private_repos),
        ("DIAS ATIVOS (90 DIAS)", stats["active_days"]),
        ("PROJETOS ATIVOS (90 DIAS)", stats["active_repositories"]),
        ("FORKS RECEBIDOS", forks),
    ]

    current_y = y + 82

    for label, value in details:
        parts.append(svg_text(x + 24, current_y, label, 9, MUTED, 700))
        parts.append(svg_text(x + 24, current_y + 20, value, 17, BLUE_LIGHT, 700))
        current_y += 49


# ============================================================
# MONTAGEM DO SVG COMPLETO
# ============================================================

def build_svg(user, repositories, language_totals, stats, rank):
    """Monta o painel final mantendo a identidade visual original."""

    public_repos = sum(1 for repo in repositories if repo.get("visibility") == "public")
    private_repos = sum(1 for repo in repositories if repo.get("visibility") == "private")
    stars = sum(int(repo.get("stargazers_count", 0)) for repo in repositories)

    width, height = 960, 760

    parts = [
        (
            f'<svg xmlns="http://www.w3.org/2000/svg" '
            f'width="{width}" height="{height}" viewBox="0 0 {width} {height}">'
        ),
        rounded_rect(1, 1, width - 2, height - 2, BG, BORDER, 22),

        # Cabeçalho.
        svg_text(32, 45, USERNAME.upper(), 13, BLUE, 700),
        svg_text(32, 79, "GitHub Analytics 2.0", 29, TEXT, 700),
        svg_text(width - 32, 45, "PAINEL DE DESEMPENHO", 12, MUTED, 600, "end"),
        f'<circle cx="{width - 42}" cy="76" r="5" fill="{GREEN}"/>',
        svg_text(width - 56, 81, "DADOS ATUALIZADOS", 11, MUTED, 600, "end"),
    ]

    # Seis indicadores principais em duas linhas.
    cards = [
        ("REPOSITÓRIOS", len(repositories), f"{public_repos} públicos · {private_repos} privados", BLUE_LIGHT),
        ("ESTRELAS", stars, "recebidas", BLUE_LIGHT),
        ("COMMITS TOTAIS", stats["total"], "histórico consultado", BLUE_LIGHT),
        ("COMMITS RECENTES", stats["recent"], "últimos 90 dias", BLUE_LIGHT),
        ("DIAS ATIVOS", stats["active_days"], "últimos 90 dias", BLUE_LIGHT),
        ("CLASSIFICAÇÃO", rank["label"], f'{rank["score"]}/100 pontos', "#F1C40F"),
    ]

    positions = [
        (32, 104), (335, 104), (638, 104),
        (32, 204), (335, 204), (638, 204),
    ]

    for card, (x, y) in zip(cards, positions):
        label, value, note, color = card
        add_stat_card(parts, x, y, label, value, note, color)

    add_language_panel(parts, language_totals)
    add_profile_panel(parts, user, repositories, stats)

    # Rodapé.
    parts.append(rounded_rect(32, 730, 896, 1, BORDER, "none", 0))
    parts.append(
        svg_text(32, 749, "JOAOMENDES21 · BUILDING THE FUTURE", 10, MUTED, 600)
    )

    generated = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    parts.append(svg_text(928, 749, f"Gerado em {generated}", 10, MUTED, 400, "end"))
    parts.append("</svg>")

    return "\n".join(parts)


# ============================================================
# EXECUÇÃO PRINCIPAL
# ============================================================

def main():
    """Coordena a coleta, os cálculos e a geração do arquivo SVG."""

    print("Iniciando GitHub Analytics 2.0...")

    if not PRIVATE_TOKEN:
        print(
            "INFO: GH_STATS_TOKEN não configurado. "
            "O painel será gerado com os repositórios públicos, "
            "sem impedir a atualização."
        )

    # 1. Informações básicas do perfil.
    user = api(f"/users/{USERNAME}")

    # 2. Repositórios próprios que o token consegue acessar.
    repositories = get_repositories()
    print(f"Repositórios encontrados: {len(repositories)}")

    # 3. Histórico de commits e atividade recente.
    stats = get_commit_statistics(repositories)
    print(
        f'Commits: {stats["total"]} no total; '
        f'{stats["recent"]} nos últimos {ACTIVITY_DAYS} dias.'
    )

    # 4. Distribuição das linguagens.
    language_totals = get_language_totals(repositories)

    # 5. Classificação de atividade.
    rank = calculate_rank(stats)
    print(f'Classificação: {rank["label"]} ({rank["score"]}/100)')

    # 6. Gera e salva o SVG usado pelo README.
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)

    svg = build_svg(user, repositories, language_totals, stats, rank)
    OUTPUT.write_text(svg, encoding="utf-8")

    print(f"Analytics gerado com sucesso: {OUTPUT}")


if __name__ == "__main__":
    main()
