"""
analyze_atrasos.py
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
  - noite     : 18:00 – 00:59
  - madrugada : 01:00 – 04:59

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

GOLD_DIR      = Path("/home/julia/IBMEC/PROJETOSIV/projetocd4/TrabalhoVoos/data/gold")
ANALYTICS_DIR = Path("/home/julia/IBMEC/PROJETOSIV/projetocd4/TrabalhoVoos/data/analytics")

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
    elif 18 <= h < 24 or 0 <= h < 1:
        return "noite"
    else:
        return "madrugada"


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

def processar_todos():
    arquivos = sorted(glob.glob(str(GOLD_DIR / "viagem_clima_*.csv")))

    if not arquivos:
        log.error(
            f"Nenhum arquivo encontrado em {GOLD_DIR.resolve()}.\n"
            "Execute o enrich_clima.py primeiro."
        )
        return

    log.info(f"{len(arquivos)} arquivo(s) encontrado(s) na camada gold.")
    ANALYTICS_DIR.mkdir(parents=True, exist_ok=True)

    destino = ANALYTICS_DIR / "viagens_com_atraso.csv"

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

    total    = len(df_final)
    atrasou  = df_final["houve_atraso"].sum()
    logist   = (df_final["motivo_atraso"] == "logística").sum()
    clima    = (df_final["motivo_atraso"] == "clima").sum()

    log.info("=" * 50)
    log.info(f"Total de viagens   : {total:,}")
    log.info(f"Com atraso         : {atrasou:,} ({atrasou/total*100:.1f}%)")
    log.info(f"  → Logística      : {logist:,}")
    log.info(f"  → Clima          : {clima:,}")
    log.info(f"Salvo em           : {destino}")
    log.info("=" * 50)


# ── Execução ──────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    processar_todos()