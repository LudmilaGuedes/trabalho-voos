import pandas as pd
import os
import glob
from pathlib import Path

# ==========================================
# 1. MAPEAMENTO DE PASTAS E CARREGAMENTO
# ==========================================
DIRETORIO_ATUAL = Path(__file__).resolve().parent
DIRETORIO_RAIZ = DIRETORIO_ATUAL.parent.parent

CAMINHO_GOLD = DIRETORIO_RAIZ / "data" / "gold" / "dashboard_master_atrasos_2025.csv"
CAMINHO_BRONZE = DIRETORIO_RAIZ / "data" / "bronze"

print("1. Carregando base Gold com voos atrasados...")
df_gold = pd.read_csv(str(CAMINHO_GOLD), sep=";", encoding="utf-8")

print("2. Lendo base Bronze com todos os voos...")
arquivos_bronze = glob.glob(os.path.join(str(CAMINHO_BRONZE), "Voos_2025_*.csv"))

lista_bronze = []

colunas_necessarias = [
    "ICAO Empresa Aérea",
    "ICAO Aeródromo Origem",
    "Código Autorização (DI)",
    "Código Tipo Linha"
]

for arquivo in arquivos_bronze:
    try:
        df_b = pd.read_csv(
            arquivo,
            sep=";",
            skiprows=1,
            encoding="utf-8",
            usecols=lambda c: c in colunas_necessarias
        )
    except UnicodeDecodeError:
        df_b = pd.read_csv(
            arquivo,
            sep=";",
            skiprows=1,
            encoding="latin1",
            usecols=lambda c: c in colunas_necessarias
        )

    if "Código Autorização (DI)" in df_b.columns:
        df_b = df_b[df_b["Código Autorização (DI)"].astype(str) == "0"]

    if "Código Tipo Linha" in df_b.columns:
        df_b = df_b[df_b["Código Tipo Linha"] == "N"]

    lista_bronze.append(df_b)

df_bronze = pd.concat(lista_bronze, ignore_index=True)

# ==========================================
# 2. CÁLCULO DOS PESOS POR COMPANHIA
# ==========================================
print("3. Calculando pesos por companhia aérea...")

total_cia = df_bronze["ICAO Empresa Aérea"].value_counts().rename("Total_Voos")
atrasos_cia = df_gold["ICAO Empresa Aérea"].value_counts().rename("Atrasos")

df_cia = pd.concat([total_cia, atrasos_cia], axis=1).fillna(0)
df_cia = df_cia[df_cia["Total_Voos"] >= 10].copy()
df_cia["Risco_%"] = (df_cia["Atrasos"] / df_cia["Total_Voos"]) * 100
df_cia = df_cia.sort_values("Risco_%", ascending=False)

# ==========================================
# 3. CÁLCULO DOS PESOS POR AEROPORTO
# ==========================================
print("4. Calculando pesos por aeroporto...")

total_aero = df_bronze["ICAO Aeródromo Origem"].value_counts().rename("Total_Voos")
atrasos_aero = df_gold["ICAO Aeródromo Origem"].value_counts().rename("Atrasos")

df_aero = pd.concat([total_aero, atrasos_aero], axis=1).fillna(0)
df_aero = df_aero[df_aero["Total_Voos"] >= 10].copy()
df_aero["Risco_%"] = (df_aero["Atrasos"] / df_aero["Total_Voos"]) * 100
df_aero = df_aero.sort_values("Risco_%", ascending=False)

# ==========================================
# 4. PEGAR LATITUDE E LONGITUDE DO DASHBOARD MASTER
# ==========================================
print("5. Adicionando latitude e longitude dos aeroportos...")

df_lat_long = (
    df_gold[
        [
            "ICAO Aeródromo Origem",
            "Latitude_Origem",
            "Longitude_Origem"
        ]
    ]
    .dropna()
    .drop_duplicates(subset=["ICAO Aeródromo Origem"])
)

df_aero = df_aero.reset_index().rename(columns={"index": "ICAO Aeródromo Origem"})

df_aero = df_aero.merge(
    df_lat_long,
    on="ICAO Aeródromo Origem",
    how="left"
)

df_aero = df_aero.rename(columns={
    "Latitude_Origem": "Latitude",
    "Longitude_Origem": "Longitude"
})

# ==========================================
# 5. EXPORTAÇÃO DOS PESOS
# ==========================================
print("6. Salvando arquivos finais...")

pasta_pesos = DIRETORIO_RAIZ / "data" / "gold"

df_cia = df_cia.reset_index().rename(columns={"index": "ICAO Empresa Aérea"})

df_cia.to_csv(
    pasta_pesos / "pesos_companhias.csv",
    sep=";",
    index=False,
    encoding="utf-8"
)

df_aero.to_csv(
    pasta_pesos / "pesos_aeroportos.csv",
    sep=";",
    index=False,
    encoding="utf-8"
)

print("\n[V] SUCESSO!")
print(f"Arquivo gerado: {pasta_pesos / 'pesos_companhias.csv'}")
print(f"Arquivo gerado: {pasta_pesos / 'pesos_aeroportos.csv'}")