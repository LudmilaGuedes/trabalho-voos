"""
plot_atrasos.py
===============
Quinta etapa do pipeline. Gera gráficos interativos (HTML) a partir do
CSV consolidado de atrasos (camada analytics).

Gráficos gerados:
  1. Distribuição de motivo de atraso (clima vs logística) — pizza + barras
  2. Correlação clima x atraso (chuva, vento, temperatura) — scatter + boxplot
  3. Atrasos por período do dia — barras agrupadas

Saída:
  data/analytics/graficos/
    01_motivo_atraso.html
    02_correlacao_clima.html
    03_periodo_dia.html

Dependências:
  pip install pandas plotly
"""

import logging
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots

# ── Configurações ─────────────────────────────────────────────────────────────

ANALYTICS_DIR = Path(__file__).resolve().parent.parent / "data" / "gold" / "analytics"
GRAFICOS_DIR  = ANALYTICS_DIR / "graficos"
ARQUIVO_CSV   = ANALYTICS_DIR / "viagens_com_atraso.csv"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
log = logging.getLogger("plot_atrasos")


# ── Utilitários ───────────────────────────────────────────────────────────────

def salvar(fig, nome: str):
    destino = GRAFICOS_DIR / nome
    fig.write_html(str(destino))
    log.info(f"  ✓ Salvo: {destino}")


# ── Gráfico 1: Motivo de atraso ───────────────────────────────────────────────

def plot_motivo_atraso(df: pd.DataFrame):
    log.info("Gerando gráfico 1: motivo de atraso...")

    # Contagens
    total        = len(df)
    sem_atraso   = (~df["houve_atraso"]).sum()
    clima        = (df["motivo_atraso"] == "clima").sum()
    logistica    = (df["motivo_atraso"] == "logística").sum()

    df_pizza = pd.DataFrame({
        "Categoria": ["Sem atraso", "Atraso — clima", "Atraso — logística"],
        "Viagens":   [sem_atraso, clima, logistica],
    })

    fig = make_subplots(
        rows=1, cols=2,
        specs=[[{"type": "pie"}, {"type": "bar"}]],
        subplot_titles=["Proporção geral", "Atrasos por motivo (absoluto)"],
    )

    # Pizza
    fig.add_trace(
        go.Pie(
            labels=df_pizza["Categoria"],
            values=df_pizza["Viagens"],
            hole=0.4,
            marker_colors=["#2ecc71", "#3498db", "#e74c3c"],
            textinfo="percent+label",
        ),
        row=1, col=1,
    )

    # Barras — só atrasos
    df_barras = df_pizza[df_pizza["Categoria"] != "Sem atraso"]
    fig.add_trace(
        go.Bar(
            x=df_barras["Categoria"],
            y=df_barras["Viagens"],
            marker_color=["#3498db", "#e74c3c"],
            text=df_barras["Viagens"].apply(lambda v: f"{v:,}"),
            textposition="outside",
        ),
        row=1, col=2,
    )

    fig.update_layout(
        title_text=f"Motivo dos Atrasos — {total:,} viagens analisadas",
        title_font_size=18,
        showlegend=False,
        height=500,
    )

    salvar(fig, "01_motivo_atraso.html")


# ── Gráfico 2: Correlação clima x atraso ─────────────────────────────────────

def plot_correlacao_clima(df: pd.DataFrame):
    log.info("Gerando gráfico 2: correlação clima x atraso...")

    df_plot = df[df["houve_atraso"].notna()].copy()
    df_plot["Atraso"] = df_plot["houve_atraso"].map({True: "Com atraso", False: "Sem atraso"})

    variaveis = [
        ("precipitacao_mm", "Precipitação (mm)"),
        ("chuva_mm",        "Chuva (mm)"),
        ("vento_max_kmh",   "Vento máximo (km/h)"),
        ("temp_media_c",    "Temperatura média (°C)"),
    ]

    fig = make_subplots(
        rows=2, cols=2,
        subplot_titles=[titulo for _, titulo in variaveis],
    )

    cores = {"Com atraso": "#e74c3c", "Sem atraso": "#2ecc71"}
    posicoes = [(1, 1), (1, 2), (2, 1), (2, 2)]

    for (col, titulo), (row, col_idx) in zip(variaveis, posicoes):
        df_valido = df_plot[df_plot[col].notna()]

        for categoria, cor in cores.items():
            valores = df_valido[df_valido["Atraso"] == categoria][col]
            fig.add_trace(
                go.Box(
                    y=valores,
                    name=categoria,
                    marker_color=cor,
                    boxmean=True,
                    showlegend=(row == 1 and col_idx == 1),  # legenda só no primeiro
                ),
                row=row, col=col_idx,
            )

    fig.update_layout(
        title_text="Distribuição de Variáveis Climáticas: Com vs Sem Atraso",
        title_font_size=18,
        height=700,
        boxmode="group",
    )

    salvar(fig, "02_correlacao_clima.html")


# ── Gráfico 3: Atrasos por período do dia ────────────────────────────────────

def plot_periodo_dia(df: pd.DataFrame):
    log.info("Gerando gráfico 3: atrasos por período do dia...")

    ordem = ["madrugada", "manhã", "tarde", "noite"]

    # Total e atrasados por período
    df_grp = (
        df[df["periodo_dia"].notna()]
        .groupby("periodo_dia")
        .agg(
            total        =("houve_atraso", "count"),
            atrasados    =("houve_atraso", "sum"),
            clima        =("motivo_atraso", lambda x: (x == "clima").sum()),
            logistica    =("motivo_atraso", lambda x: (x == "logística").sum()),
        )
        .reindex(ordem)
        .reset_index()
    )
    df_grp["pct_atraso"] = (df_grp["atrasados"] / df_grp["total"] * 100).round(1)

    fig = make_subplots(
        rows=1, cols=2,
        subplot_titles=[
            "% de viagens com atraso por período",
            "Atrasos por motivo e período",
        ],
    )

    # Barras de percentual
    fig.add_trace(
        go.Bar(
            x=df_grp["periodo_dia"],
            y=df_grp["pct_atraso"],
            marker_color=["#9b59b6", "#f39c12", "#e67e22", "#2c3e50"],
            text=df_grp["pct_atraso"].apply(lambda v: f"{v}%"),
            textposition="outside",
            name="% atraso",
        ),
        row=1, col=1,
    )

    # Barras empilhadas clima vs logística
    fig.add_trace(
        go.Bar(
            x=df_grp["periodo_dia"],
            y=df_grp["clima"],
            name="Clima",
            marker_color="#3498db",
        ),
        row=1, col=2,
    )
    fig.add_trace(
        go.Bar(
            x=df_grp["periodo_dia"],
            y=df_grp["logistica"],
            name="Logística",
            marker_color="#e74c3c",
        ),
        row=1, col=2,
    )

    fig.update_layout(
        title_text="Atrasos por Período do Dia",
        title_font_size=18,
        barmode="stack",
        height=500,
    )

    salvar(fig, "03_periodo_dia.html")


# ── Execução ──────────────────────────────────────────────────────────────────

def gerar_graficos(analytics_dir: Path = ANALYTICS_DIR):
    arquivo = analytics_dir / "viagens_com_atraso.csv"

    if not arquivo.exists():
        log.error(f"Arquivo não encontrado: {arquivo}\nExecute o analyze_atrasos.py primeiro.")
        return

    log.info(f"Lendo {arquivo.name}...")
    df = pd.read_csv(arquivo, encoding="utf-8", low_memory=False)
    log.info(f"  {len(df):,} linhas carregadas.")

    graficos_dir = analytics_dir / "graficos"
    graficos_dir.mkdir(parents=True, exist_ok=True)

    # Injeta o diretório de saída nas funções via closure
    global GRAFICOS_DIR
    GRAFICOS_DIR = graficos_dir

    plot_motivo_atraso(df)
    plot_correlacao_clima(df)
    plot_periodo_dia(df)

    log.info(f"Concluído. Gráficos salvos em: {graficos_dir.resolve()}")


if __name__ == "__main__":
    gerar_graficos()