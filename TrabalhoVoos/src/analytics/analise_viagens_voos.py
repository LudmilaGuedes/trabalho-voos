import logging
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
#import statsmodels.api as sm

# ── Configurações ─────────────────────────────────────────────────────────────
BASE_DIR = Path(__file__).resolve().parent.parent.parent
DATA_FILE = BASE_DIR / "data" / "gold" / "dashboard_master_atrasos_2025.csv"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
log = logging.getLogger("analise_voos")


# ── Funções auxiliares ────────────────────────────────────────────────────────
def classificar_atraso(x):
    if x <= 15:
        return "Leve"
    elif x <= 120:
        return "Moderado"
    else:
        return "Grave"

def classificar_clima(cond):
    cond = str(cond).lower()
    if "rain" in cond:
        return "Chuva"
    elif "storm" in cond:
        return "Tempestade"
    elif "cloud" in cond or "overcast" in cond:
        return "Nublado"
    else:
        return "Céu limpo"

def periodo_dia(hora):
    if 5 <= hora < 12:
        return "Manhã"
    elif 12 <= hora < 18:
        return "Tarde"
    else:
        return "Noite"


# ── Análise Visual ────────────────────────────────────────────────────────────
def analise_visual_voos():
    if not DATA_FILE.exists():
        log.error(f"Arquivo não encontrado: {DATA_FILE}")
        return

    log.info("Carregando dados de voos...")
    df = pd.read_csv(DATA_FILE, sep=";")

    # Preparação de colunas
    df["Partida Real"] = pd.to_datetime(df["Partida Real"], errors="coerce")
    df["hora"] = df["Partida Real"].dt.hour
    df["dia_semana"] = df["Partida Real"].dt.day_name()
    df["mes"] = df["Partida Real"].dt.month

    df["categoria_atraso"] = df["Atraso_Saida_Minutos"].apply(classificar_atraso)
    df["clima_grupo"] = df["Clima_Condicao"].apply(classificar_clima)
    df["periodo"] = df["hora"].apply(periodo_dia)

    sns.set_theme(style="whitegrid", palette="muted")

    # 1. Estatísticas gerais
    log.info("1. Estatísticas gerais")
    print("\n=== Estatísticas Gerais — Tempo de Atraso (minutos) ===")
    print(df["Atraso_Saida_Minutos"].describe().round(2).to_string())

    # 2. Boxplot por companhia
    log.info("2. Boxplot por companhia aérea")
    fig, ax = plt.subplots(figsize=(14, 6))
    sns.boxplot(
        data=df,
        x="ICAO Empresa Aérea",
        y="Atraso_Saida_Minutos",
        ax=ax,
        showfliers=False,
    )
    ax.set_title("Distribuição do Atraso por Companhia Aérea", fontsize=13)
    ax.set_xlabel("Companhia")
    ax.set_ylabel("Atraso (min)")
    plt.xticks(rotation=45)
    plt.tight_layout()
    plt.show()

    # 3. Heatmap de atrasos por companhia
    log.info("3. Heatmap atrasos por companhia")
    companhia_atraso = pd.crosstab(df["ICAO Empresa Aérea"], df["categoria_atraso"])
    plt.figure(figsize=(10, 6))
    sns.heatmap(companhia_atraso, annot=True, fmt="d", cmap="YlOrRd")
    plt.title("Distribuição de atrasos por companhia aérea")
    plt.ylabel("Companhia")
    plt.xlabel("Categoria de atraso")
    plt.show()

    # 4. Atraso por clima
    log.info("4. Atraso por clima")
    clima_atraso = df.groupby("clima_grupo")["Atraso_Saida_Minutos"].mean().sort_values(ascending=False)
    clima_atraso.plot(kind="bar", color=sns.color_palette("coolwarm", len(clima_atraso)))
    plt.title("Atraso Médio por Condição Climática")
    plt.ylabel("Atraso médio (min)")
    plt.xticks(rotation=30)
    plt.tight_layout()
    plt.show()

    # 5. Correlação
    log.info("5. Correlação clima vs atraso")
    cols_corr = ["Atraso_Saida_Minutos", "Clima_Temperatura_C", "Clima_Vento_kmh", "hora"]
    corr = df[cols_corr].corr()
    plt.figure(figsize=(8, 6))
    sns.heatmap(corr, annot=True, fmt=".2f", cmap="coolwarm", center=0, square=True, linewidths=0.5)
    plt.title("Matriz de Correlação — Clima vs Atraso")
    plt.tight_layout()
    plt.show()

    # 6. Regressão linear
    log.info("6. Regressão linear")
    df_reg = df[["Atraso_Saida_Minutos", "Clima_Temperatura_C", "Clima_Vento_kmh"]].dropna()
    if df_reg.empty:
        log.warning("Dados insuficientes para regressão.")
    else:
        X = sm.add_constant(df_reg[["Clima_Temperatura_C", "Clima_Vento_kmh"]])
        y = df_reg["Atraso_Saida_Minutos"]
        modelo = sm.OLS(y, X).fit()

        print("\n=== Regressão Linear — Indicadores Climáticos → Atraso (min) ===")
        print(modelo.summary())

        coefs = modelo.params.drop("const")
        erros = modelo.bse.drop("const")

        fig, ax = plt.subplots(figsize=(8, 5))
        ax.barh(coefs.index, coefs.values, xerr=erros.values, color="#457B9D", ecolor="#E63946")
        ax.axvline(0, color="black", linewidth=0.8, linestyle="--")
        ax.set_title("Coeficientes da Regressão Linear (OLS)", fontsize=13)
        ax.set_xlabel("Coeficiente (impacto em minutos de atraso)")
        plt.tight_layout()
        plt.show()

    log.info("Análise visual concluída.")


if __name__ == "__main__":
    analise_visual_voos()
