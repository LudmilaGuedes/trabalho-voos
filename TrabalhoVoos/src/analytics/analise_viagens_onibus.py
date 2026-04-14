"""
analise_viagens_onibus.py
==================
Quarta etapa do pipeline. Lê todos os arquivos da camada gold (viagens
enriquecidas com município e clima), calcula atrasos e classifica o
motivo de cada atraso (clima ou logística).

Lógica de atraso:
  - houve_atraso = True quando data_inicio_viagem > data_hora_programada

Lógica de motivo:
  - Agrupa por (dia, período do dia)
  - Se >65% das viagens do grupo atrasaram E não houve clima adverso
    → motivo = logística
  - Caso contrário → motivo = clima
  - Viagens sem atraso → motivo = None

Períodos do dia:
  - manhã     : 05:00 – 11:59
  - tarde     : 12:00 – 17:59
  - noite     : 18:00 – 04:59


Clima adverso (thresholds ajustáveis):
  - precipitacao_mm > 5
  - chuva_mm        > 5
  - vento_max_kmh   > 50

Saída:
  - Um único CSV consolidado em:
    data/analytics/viagens_com_atraso.csv

Dependências:
  pip install pandas numpy
"""

import glob
import logging
from pathlib import Path

import numpy as np
import pandas as pd

# ── Configurações ─────────────────────────────────────────────────────────────

GOLD_DIR      = Path(__file__).resolve().parent.parent.parent / "data" / "gold"
ANALYTICS_DIR = Path(__file__).resolve().parent.parent.parent / "data" / "gold" /"analytics"

# Thresholds de clima adverso
LIMIAR_PRECIPITACAO_MM = 5.0
LIMIAR_CHUVA_MM        = 5.0
LIMIAR_VENTO_KMPH      = 35.0

# Limiar de atraso por grupo para classificar como logística
LIMIAR_PCT_ATRASO = 0.65

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
log = logging.getLogger("analyze_atrasos")


# ── Período do dia ────────────────────────────────────────────────────────────

def classificar_periodo(dt):
    if pd.isna(dt):
        return None
    h = dt.hour + dt.minute / 60
    if 5 <= h < 12:
        return "manhã"
    elif 12 <= h < 18:
        return "tarde"
    else:
        return "noite"
    

# ── Cálculo de atraso e motivo ────────────────────────────────────────────────

def calcular_atrasos(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()

    # ── Datas ──────────────────────────────────────────────────────────────────
    df["data_hora_programada"] = pd.to_datetime(
        df["data_viagem_programada"].astype(str) + " " + df["hora_viagem_programada"].astype(str),
        dayfirst=True,
        errors="coerce",
    )
    df["data_inicio_viagem"] = pd.to_datetime(
        df["data_inicio_viagem"], dayfirst=True, errors="coerce"
    )

    # ── Atraso binário ─────────────────────────────────────────────────────────
    df["houve_atraso"] = df["data_inicio_viagem"] > df["data_hora_programada"]

    # ── Período do dia e data ──────────────────────────────────────────────────
    df["periodo_dia"] = df["data_inicio_viagem"].apply(classificar_periodo)
    df["data_apenas"] = df["data_inicio_viagem"].dt.date

    # ── Clima adverso ──────────────────────────────────────────────────────────
    df["clima_adverso"] = (
        (df["precipitacao_mm"] > LIMIAR_PRECIPITACAO_MM) |
        (df["chuva_mm"]        > LIMIAR_CHUVA_MM)        |
        (df["vento_max_kmh"]   > LIMIAR_VENTO_KMPH)
    ).fillna(False)

    # ── Agrupamento por dia + período ──────────────────────────────────────────
    grupos = (
        df.groupby(["data_apenas", "periodo_dia"])
        .agg(
            total_viagens     =("houve_atraso", "count"),
            viagens_atrasadas =("houve_atraso", "sum"),
            clima_adverso_grp =("clima_adverso", "any"),
        )
        .reset_index()
    )
    grupos["pct_atraso"] = grupos["viagens_atrasadas"] / grupos["total_viagens"]
    grupos["atraso_logistica_grp"] = (
        (grupos["pct_atraso"] > LIMIAR_PCT_ATRASO) &
        (~grupos["clima_adverso_grp"])
    )

    # ── Join de volta ao df ────────────────────────────────────────────────────
    df = df.merge(
        grupos[["data_apenas", "periodo_dia", "pct_atraso", "atraso_logistica_grp"]],
        on=["data_apenas", "periodo_dia"],
        how="left",
    )

    # ── Motivo do atraso ───────────────────────────────────────────────────────
    df["motivo_atraso"] = None
    atrasou = df["houve_atraso"] == True
    df.loc[atrasou & df["atraso_logistica_grp"],  "motivo_atraso"] = "logística"
    df.loc[atrasou & ~df["atraso_logistica_grp"], "motivo_atraso"] = "clima"

    # ── Remove colunas auxiliares ──────────────────────────────────────────────
    df = df.drop(columns=["data_apenas", "atraso_logistica_grp", "clima_adverso"])

    return df


# ── Processamento em lote ─────────────────────────────────────────────────────
def processar_todos(gold_dir: Path = GOLD_DIR, analytics_dir: Path = ANALYTICS_DIR):
    arquivos = sorted(glob.glob(str(gold_dir / "viagem_clima_*.csv")))

    if not arquivos:
        log.error(
            f"Nenhum arquivo encontrado em {gold_dir.resolve()}.\n"
            "Execute o enrich_clima.py primeiro."
        )
        return

    log.info(f"{len(arquivos)} arquivo(s) encontrado(s) na camada gold.")
    analytics_dir.mkdir(parents=True, exist_ok=True)

    destino = analytics_dir / "viagens_com_atraso.csv"

    fragmentos = []
    for caminho in arquivos:
        nome = Path(caminho).name
        log.info(f"Processando: {nome}")
        try:
            df = pd.read_csv(caminho, encoding="utf-8", low_memory=False)
            df = calcular_atrasos(df)
            fragmentos.append(df)
            log.info(f"  ✓ {len(df):,} linhas processadas.")
        except Exception as e:
            log.error(f"  ✗ Erro ao processar {nome}: {e}", exc_info=True)

    if not fragmentos:
        log.error("Nenhum arquivo foi processado com sucesso.")
        return

    df_final = pd.concat(fragmentos, ignore_index=True)
    df_final.to_csv(destino, index=False, encoding="utf-8")

    total   = len(df_final)
    atrasou = df_final["houve_atraso"].sum()
    logist  = (df_final["motivo_atraso"] == "logística").sum()
    clima   = (df_final["motivo_atraso"] == "clima").sum()

    log.info("=" * 50)
    log.info(f"Total de viagens   : {total:,}")
    log.info(f"Com atraso         : {atrasou:,} ({atrasou/total*100:.1f}%)")
    log.info(f"  → Logística      : {logist:,}")
    log.info(f"  → Clima          : {clima:,}")
    log.info(f"Salvo em           : {destino}")

    log.info("=" * 50)

# ── Análise Visual ────────────────────────────────────────────────────────────

def classificar_clima_grupo(row):
    """Classifica condição climática com base nos indicadores numéricos."""
    if pd.notna(row.get("chuva_mm")) and row["chuva_mm"] > 5:
        return "Chuva"
    elif pd.notna(row.get("precipitacao_mm")) and row["precipitacao_mm"] > 5:
        return "Chuva"
    elif pd.notna(row.get("vento_max_kmh")) and row["vento_max_kmh"] > 35:
        return "Vento Forte"
    elif pd.notna(row.get("temp_media_c")) and row["temp_media_c"] > 0:
        return "Nublado"
    else:
        return "Céu Limpo"


def analise_visual_onibus(analytics_dir: Path = ANALYTICS_DIR):
    import matplotlib.pyplot as plt
    import seaborn as sns
    import statsmodels.api as sm

    CAMINHO = analytics_dir / "viagens_com_atraso.csv"
    if not CAMINHO.exists():
        log.error(f"Arquivo não encontrado: {CAMINHO}. Execute processar_todos() primeiro.")
        return

    log.info("Carregando dados para análise visual...")
    df = pd.read_csv(CAMINHO, encoding="utf-8", low_memory=False)

    # ── Preparação de colunas ──────────────────────────────────────────────────
    df["data_hora_programada"] = pd.to_datetime(df["data_hora_programada"], errors="coerce")
    df["data_inicio_viagem"]   = pd.to_datetime(df["data_inicio_viagem"],   errors="coerce")

    # Tempo de atraso em minutos (apenas quem atrasou)
    df["minutos_atraso"] = (
        (df["data_inicio_viagem"] - df["data_hora_programada"])
        .dt.total_seconds()
        .div(60)
        .clip(lower=0)
    )
    df.loc[~df["houve_atraso"], "minutos_atraso"] = np.nan

    # Grupo climático
    df["clima_grupo"] = df.apply(classificar_clima_grupo, axis=1)

    # Período do dia (garante coluna mesmo se já existir)
    if "periodo_dia" not in df.columns:
        df["periodo_dia"] = df["data_inicio_viagem"].apply(classificar_periodo)

    sns.set_theme(style="whitegrid", palette="muted")

    # ── 1. Estatísticas gerais do tempo de atraso ──────────────────────────────
    log.info("1. Estatísticas gerais")
    print("\n=== Estatísticas Gerais — Tempo de Atraso (minutos) ===")
    print(df["minutos_atraso"].describe().round(2).to_string())

    # ── 2. Box plot: linhas vs atraso ──────────────────────────────────────────
    log.info("2. Box plot linhas vs atraso")
    top_linhas = (
        df[df["houve_atraso"]]
        .groupby("nu_linha")["minutos_atraso"]
        .median()
        .nlargest(15)
        .index
    )
    df_box = df[df["nu_linha"].isin(top_linhas)].copy()
    df_box["nu_linha"] = df_box["nu_linha"].astype(str)

    fig, ax = plt.subplots(figsize=(14, 6))
    sns.boxplot(
        data=df_box,
        x="nu_linha",
        y="minutos_atraso",
        order=[str(l) for l in top_linhas],
        ax=ax,
        showfliers=False,
    )
    ax.set_title("Distribuição do Atraso por Linha (Top 15 medianas)", fontsize=13)
    ax.set_xlabel("Linha")
    ax.set_ylabel("Atraso (min)")
    plt.xticks(rotation=45)
    plt.tight_layout()
    #plt.savefig(analytics_dir / "boxplot_linhas_atraso.png", dpi=150)
    plt.show()

    # ── 3. Atrasos por clima ───────────────────────────────────────────────────
    log.info("3. Atraso por clima")
    clima_atraso = (
        df.groupby("clima_grupo")["minutos_atraso"]
        .mean()
        .dropna()
        .sort_values(ascending=False)
    )

    fig, ax = plt.subplots(figsize=(8, 5))
    clima_atraso.plot(kind="bar", ax=ax, color=sns.color_palette("coolwarm", len(clima_atraso)))
    ax.set_title("Atraso Médio por Condição Climática", fontsize=13)
    ax.set_xlabel("Condição")
    ax.set_ylabel("Atraso médio (min)")
    plt.xticks(rotation=30)
    plt.tight_layout()
    #plt.savefig(analytics_dir / "barras_clima_atraso.png", dpi=150)
    plt.show()

    # ── 4. Atrasos por período do dia ──────────────────────────────────────────
    log.info("4. Atraso por período do dia")
    ordem_periodo = ["manhã", "tarde", "noite"]
    periodo_atraso = (
        df.groupby("periodo_dia")["minutos_atraso"]
        .mean()
        .reindex(ordem_periodo)
        .dropna()
    )

    fig, ax = plt.subplots(figsize=(7, 5))
    periodo_atraso.plot(kind="bar", ax=ax, color=["#4C9BE8", "#F4A261", "#264653"])
    ax.set_title("Atraso Médio por Período do Dia", fontsize=13)
    ax.set_xlabel("Período")
    ax.set_ylabel("Atraso médio (min)")
    plt.xticks(rotation=0)
    plt.tight_layout()
    #plt.savefig(analytics_dir / "barras_periodo_atraso.png", dpi=150)
    plt.show()

    # ── 5. Matriz de correlação: indicadores climáticos vs atraso ─────────────
    log.info("5. Matriz de correlação")
    cols_corr = ["minutos_atraso", "temp_media_c", "precipitacao_mm", "chuva_mm", "vento_max_kmh"]
    cols_corr = [c for c in cols_corr if c in df.columns]
    df_corr = df[cols_corr].dropna(how="all")

    corr = df_corr.corr()

    fig, ax = plt.subplots(figsize=(8, 6))
    sns.heatmap(
        corr,
        annot=True,
        fmt=".2f",
        cmap="coolwarm",
        center=0,
        square=True,
        ax=ax,
        linewidths=0.5,
    )
    ax.set_title("Matriz de Correlação — Clima vs Atraso", fontsize=13)
    plt.tight_layout()
    #plt.savefig(analytics_dir / "heatmap_correlacao.png", dpi=150)
    plt.show()

    # ── 6. Regressão linear: indicadores climáticos → minutos de atraso ───────
    log.info("6. Regressão linear")
    regressores = ["temp_media_c", "precipitacao_mm", "chuva_mm", "vento_max_kmh"]
    regressores = [c for c in regressores if c in df.columns]

    df_reg = df[["minutos_atraso"] + regressores].dropna()

    if df_reg.empty or df_reg["minutos_atraso"].isna().all():
        log.warning("Dados insuficientes para regressão (sem viagens com atraso).")
    else:
        X = sm.add_constant(df_reg[regressores])
        y = df_reg["minutos_atraso"]
        modelo = sm.OLS(y, X).fit()

        print("\n=== Regressão Linear — Indicadores Climáticos → Atraso (min) ===")
        print(modelo.summary())

        # Gráfico de coeficientes
        coefs = modelo.params.drop("const")
        erros = modelo.bse.drop("const")

        fig, ax = plt.subplots(figsize=(8, 5))
        ax.barh(coefs.index, coefs.values, xerr=erros.values, color="#457B9D", ecolor="#E63946")
        ax.axvline(0, color="black", linewidth=0.8, linestyle="--")
        ax.set_title("Coeficientes da Regressão Linear (OLS)", fontsize=13)
        ax.set_xlabel("Coeficiente (impacto em minutos de atraso)")
        plt.tight_layout()
        #plt.savefig(analytics_dir / "regressao_coeficientes.png", dpi=150)
        plt.show()

    log.info("Análise visual concluída. Gráficos salvos em: %s", analytics_dir)