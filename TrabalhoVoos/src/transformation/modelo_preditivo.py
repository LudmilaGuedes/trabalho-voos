import pandas as pd
import requests
import time
from pathlib import Path
from datetime import datetime

# ==========================================
# 1. CARREGAMENTO DAS TABELAS DE PESOS
# ==========================================
DIRETORIO_ATUAL = Path(__file__).resolve().parent
DIRETORIO_RAIZ = DIRETORIO_ATUAL.parent.parent

CAMINHO_PESOS_CIA = DIRETORIO_RAIZ / "data" / "gold" / "pesos_companhias.csv"
CAMINHO_PESOS_AERO = DIRETORIO_RAIZ / "data" / "gold" / "pesos_aeroportos.csv"

df_cia = pd.read_csv(
    CAMINHO_PESOS_CIA,
    sep=";",
    index_col="ICAO Empresa Aérea"
)

df_aero = pd.read_csv(
    CAMINHO_PESOS_AERO,
    sep=";",
    index_col="ICAO Aeródromo Origem"
)

RISCO_MEDIO_AERO = df_aero["Risco_%"].mean()
RISCO_MEDIO_CIA = df_cia["Risco_%"].mean()


# ==========================================
# 2. CONSULTA CLIMÁTICA - OPEN METEO
# ==========================================
def buscar_previsao_climatica(aero, data_hora_voo):

    if aero not in df_aero.index:
        raise ValueError(f"Aeroporto {aero} não encontrado.")

    latitude = df_aero.loc[aero, "Latitude"]
    longitude = df_aero.loc[aero, "Longitude"]

    if pd.isna(latitude) or pd.isna(longitude):
        raise ValueError(f"Aeroporto {aero} sem latitude/longitude.")

    data_voo = data_hora_voo.strftime("%Y-%m-%d")

    url = "https://api.open-meteo.com/v1/forecast"

    parametros = {
        "latitude": latitude,
        "longitude": longitude,
        "hourly": "temperature_2m,precipitation,wind_speed_10m",
        "temperature_unit": "celsius",
        "wind_speed_unit": "kmh",
        "precipitation_unit": "mm",
        "timezone": "auto",
        "start_date": data_voo,
        "end_date": data_voo
    }

    resposta = requests.get(url, params=parametros, timeout=10)
    resposta.raise_for_status()

    dados = resposta.json()

    df_clima = pd.DataFrame(dados["hourly"])

    df_clima["time"] = pd.to_datetime(df_clima["time"])

    indice_mais_proximo = (
        (df_clima["time"] - data_hora_voo)
        .abs()
        .idxmin()
    )

    clima = df_clima.loc[indice_mais_proximo]

    return {
        "data_hora": clima["time"],
        "temperatura": clima["temperature_2m"],
        "chuva": clima["precipitation"],
        "vento": clima["wind_speed_10m"]
    }


# ==========================================
# 3. MOTOR PREDITIVO
# ==========================================
def calcular_probabilidade_atraso(
    cia,
    aero,
    temp,
    chuva,
    vento
):

    probabilidade = 2.0

    # Peso companhia
    if cia in df_cia.index:
        probabilidade += df_cia.loc[cia, "Risco_%"]
    else:
        probabilidade += RISCO_MEDIO_CIA

    # Peso aeroporto
    if aero in df_aero.index:
        probabilidade += df_aero.loc[aero, "Risco_%"]
    else:
        probabilidade += RISCO_MEDIO_AERO

    # Regras climáticas
    if chuva > 0 and chuva < 5:
        probabilidade += 10

    elif chuva >= 5:
        probabilidade += 45

    if vento > 20 and vento < 35:
        probabilidade += 15

    elif vento >= 35:
        probabilidade += 50

    if temp < 5:
        probabilidade += 5

    return min(probabilidade, 99.0)


# ==========================================
# 4. INTERFACE TERMINAL
# ==========================================
def assistente_interativo():

    print("=" * 60)
    print(" MODELO PREDITIVO DE ATRASOS")
    print("=" * 60)

    cia = input(
        "1. Companhia Aérea (ex: AZU, GLO, TAM): "
    ).strip().upper()

    aero = input(
        "2. Aeroporto de Origem (ex: SBRJ, SBGL, SBGR): "
    ).strip().upper()

    # ======================================
    # DATA
    # ======================================
    data_voo = input(
        "3. Data da viagem (AAAA-MM-DD): "
    ).strip()

    # ======================================
    # HORÁRIO
    # ======================================
    hora_voo = input(
        "4. Horário da viagem (HH:MM): "
    ).strip()

    try:

        data_hora_voo = datetime.strptime(
            f"{data_voo} {hora_voo}",
            "%Y-%m-%d %H:%M"
        )

    except ValueError:

        print("\n[ERRO] Data ou horário inválido.")
        print("Exemplo correto:")
        print("Data: 2026-05-12")
        print("Hora: 14:30")

        return

    # ======================================
    # CONSULTA CLIMA
    # ======================================
    try:

        print("\nConsultando previsão climática...")

        clima = buscar_previsao_climatica(
            aero,
            data_hora_voo
        )

        temp = clima["temperatura"]
        chuva = clima["chuva"]
        vento = clima["vento"]

        print(
            f"\nClima previsto:"
            f"\nTemperatura: {temp:.1f}°C"
            f"\nChuva: {chuva:.1f} mm"
            f"\nVento: {vento:.1f} km/h"
        )

    except Exception as erro:

        print(
            f"\n[ERRO] Falha ao consultar clima: {erro}"
        )

        return

    # ======================================
    # CÁLCULO
    # ======================================
    print("\nCalculando risco...")
    time.sleep(1)

    risco = calcular_probabilidade_atraso(
        cia,
        aero,
        temp,
        chuva,
        vento
    )

    # ======================================
    # CLASSIFICAÇÃO
    # ======================================
    if risco < 15:
        nivel = "🟢 BAIXO"

    elif risco < 50:
        nivel = "🟡 MODERADO"

    else:
        nivel = "🔴 ALTO / SEVERO"

    # ======================================
    # RESULTADO FINAL
    # ======================================
    print("\n" + "=" * 60)
    print(" RESULTADO DA PREDIÇÃO")
    print("=" * 60)

    print(f"Companhia: {cia}")
    print(f"Aeroporto: {aero}")

    print(
        f"Data/Hora da viagem: "
        f"{data_hora_voo.strftime('%d/%m/%Y %H:%M')}"
    )

    print(f"Temperatura prevista: {temp:.1f} °C")
    print(f"Chuva prevista: {chuva:.1f} mm")
    print(f"Vento previsto: {vento:.1f} km/h")

    print(f"\nNÍVEL DE RISCO: {nivel}")

    print(
        f"PROBABILIDADE DE ATRASO: "
        f"{risco:.1f}%"
    )

    print("=" * 60)


# ==========================================
# EXECUÇÃO
# ==========================================
if __name__ == "__main__":
    assistente_interativo()