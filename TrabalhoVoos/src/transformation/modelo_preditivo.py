import pandas as pd
import joblib
import requests
from pathlib import Path
from datetime import datetime

# Configurações de Caminhos
DIRETORIO_RAIZ = Path(__file__).resolve().parent.parent
CAMINHO_MODELO = DIRETORIO_RAIZ / "data" / "gold" / "modelo_atrasos.pkl"

def buscar_clima_api(lat, lon, data_hora):
    # (Mantive sua lógica de busca no Open-Meteo, ela é excelente!)
    url = "https://api.open-meteo.com/v1/forecast"
    params = {
        "latitude": lat, "longitude": lon,
        "hourly": "temperature_2m,precipitation,wind_speed_10m",
        "start_date": data_hora.strftime("%Y-%m-%d"),
        "end_date": data_hora.strftime("%Y-%m-%d"),
        "timezone": "auto"
    }
    r = requests.get(url, params=params)
    dados = r.json()
    # Pega o índice da hora mais próxima
    hora_alvo = data_hora.hour
    return {
        "temp": dados["hourly"]["temperature_2m"][hora_alvo],
        "chuva": dados["hourly"]["precipitation"][hora_alvo],
        "vento": dados["hourly"]["wind_speed_10m"][hora_alvo]
    }

def prever_atraso():
    if not os.path.exists(CAMINHO_MODELO):
        print("Erro: O modelo .pkl não foi encontrado. Rode o treinar_modelo.py primeiro!")
        return

    # Carrega o cérebro salvo
    modelo = joblib.load(CAMINHO_MODELO)

    print("\n--- SEM ATRASO (PREVISÃO ML) ---")
    cia = input("Companhia (ex: AZU): ").upper().strip()
    aero = input("Aeroporto (ex: SBGL): ").upper().strip()
    data_str = input("Data (AAAA-MM-DD): ")
    hora_str = input("Hora (HH:MM): ")
    
    data_hora = datetime.strptime(f"{data_str} {hora_str}", "%Y-%m-%d %H:%M")

    # Aqui você precisaria de uma tabela de lat/lon de aeroportos 
    # (Pode usar a que já tinha na Silver ou fixar as principais para teste)
    lat, lon = -22.81, -43.25 # Exemplo Galeão
    
    clima = buscar_clima_api(lat, lon, data_hora)

    # Prepara os dados para o modelo
    input_df = pd.DataFrame([{
        'ICAO Empresa Aérea': cia,
        'ICAO Aeródromo Origem': aero,
        'Clima_Precipitacao_mm': clima['chuva'],
        'Clima_Vento_kmh': clima['vento'],
        'Clima_Temperatura_c': clima['temp']
    }])

    previsao_minutos = modelo.predict(input_df)[0]
    
    print(f"\nResultado para {cia} em {aero}:")
    print(f"Clima: {clima['temp']}°C, Chuva: {clima['chuva']}mm, Vento: {clima['vento']}km/h")
    print(f"ESTIMATIVA DE ATRASO: {max(0, previsao_minutos):.1f} minutos.")

if __name__ == "__main__":
    prever_atraso()