from pathlib import Path
import matplotlib.pyplot as plt
import statsmodels.api as sm
import seaborn as sns
import pandas as pd


def analise_voos():
    print("Iniciando análise de voos")

    # 1. Caminho
    BASE_DIR = Path(__file__).resolve().parent.parent.parent
    CAMINHO = BASE_DIR / "data" / "gold" / "dashboard_master_atrasos_2025.csv"

    # 2. Funções auxiliares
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

    # 3. Carregar dados
    df = pd.read_csv(CAMINHO, sep=";")

    df["Partida Real"] = pd.to_datetime(df["Partida Real"])
    df["hora"] = df["Partida Real"].dt.hour
    df["dia_semana"] = df["Partida Real"].dt.day_name()
    df["mes"] = df["Partida Real"].dt.month

    df["categoria_atraso"] = df["Atraso_Saida_Minutos"].apply(classificar_atraso)
    df["clima_grupo"] = df["Clima_Condicao"].apply(classificar_clima)
    df["periodo"] = df["hora"].apply(periodo_dia)

    # 4. Estatísticas
    print("Estatísticas Gerais")
    print(df["Atraso_Saida_Minutos"].describe())

    # 5. Companhia
    ranking = df.groupby("ICAO Empresa Aérea")["Atraso_Saida_Minutos"].mean().sort_values(ascending=False)
    print(ranking)

    df.boxplot(column="Atraso_Saida_Minutos", by="ICAO Empresa Aérea")
    plt.show()

    # 5.1 Heatmap de companhias por atraso
    companhia_atraso = pd.crosstab(df["ICAO Empresa Aérea"], df["categoria_atraso"])
    plt.figure(figsize=(10, 6))
    sns.heatmap(companhia_atraso, annot=True, fmt="d", cmap="YlOrRd")
    plt.title("Distribuição de atrasos por companhia aérea")
    plt.ylabel("Companhia")
    plt.xlabel("Categoria de atraso")
    plt.show()

    # 6. Clima
    df.groupby("clima_grupo")["Atraso_Saida_Minutos"].mean().plot(kind="bar")
    plt.title("Atraso por clima")
    plt.show()

    # 7. Correlação
    sns.heatmap(df[[
        "Atraso_Saida_Minutos",
        "Clima_Temperatura_C",
        "Clima_Vento_kmh",
        "hora"
    ]].corr(), annot=True)

    plt.show()

    # 8. Regressão
    df_reg = df[[
        "Atraso_Saida_Minutos",
        "Clima_Temperatura_C",
        "Clima_Vento_kmh"
    ]].fillna(df.mean(numeric_only=True))

    X = sm.add_constant(df_reg[["Clima_Temperatura_C", "Clima_Vento_kmh"]])
    y = df_reg["Atraso_Saida_Minutos"]

    modelo = sm.OLS(y, X).fit()
    print(modelo.summary())

    if __name__ == "__main__": 
        analise_voos()

