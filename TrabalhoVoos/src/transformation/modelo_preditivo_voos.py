import pandas as pd
import joblib
import requests
from pathlib import Path
from datetime import datetime
import os

# Pega o caminho do script atual (ex: C:/Ludmila/.../TrabalhoVoos/src/script.py)
CAMINHO_SCRIPT = Path(__file__).resolve()

# Sobe APENAS UMA pasta para sair de 'src' e chegar na raiz do projeto ('TrabalhoVoos')
DIRETORIO_RAIZ = CAMINHO_SCRIPT.parent.parent.parent

# Se a sua pasta 'data' está direto em 'TrabalhoVoos', o caminho correto deve ser:
CAMINHO_MODELO = DIRETORIO_RAIZ / "data" / "gold" / "modelo_atrasos.pkl"

def buscar_clima_api(lat, lon, data_hora):
    url = "https://api.open-meteo.com/v1/forecast"
    params = {
        "latitude": lat, "longitude": lon,
        "hourly": "temperature_2m,precipitation,wind_speed_10m",
        "start_date": data_hora.strftime("%Y-%m-%d"),
        "end_date": data_hora.strftime("%Y-%m-%d"),
        "timezone": "auto"
    }
    try:
        r = requests.get(url, params=params)
        r.raise_for_status() # Força erro se o status não for 200
        dados = r.json()
        
        # Pega o índice da hora mais próxima
        hora_alvo = data_hora.hour
        return {
            "temp": dados["hourly"]["temperature_2m"][hora_alvo],
            "chuva": dados["hourly"]["precipitation"][hora_alvo],
            "vento": dados["hourly"]["wind_speed_10m"][hora_alvo]
        }
    except Exception as e:
        print(f"\n[Erro na API de Clima]: Não foi possível obter dados meteorológicos. Detalhes: {e}")
        return None

def prever_atraso():
    if not os.path.exists(CAMINHO_MODELO):
        print(f"Erro: O modelo .pkl não foi encontrado em: {CAMINHO_MODELO}")
        print("Rode o treinar_modelo.py primeiro!")
        return

    # Carrega o modelo
    modelo = joblib.load(CAMINHO_MODELO)

    print("\n--- PREVISÃO DE ATRASOS FLIGHTS ---")
    cia = input("Companhia (ex: AZU): ").upper().strip()
    aero = input("Aeroporto (ex: SBGL): ").upper().strip()
    data_str = input("Data (AAAA-MM-DD): ")
    hora_str = input("Hora (HH:MM): ")
    
    try:
        data_hora = datetime.strptime(f"{data_str} {hora_str}", "%Y-%m-%d %H:%M")
    except ValueError:
        print("Formato de data ou hora inválido!")
        return

    # Exemplo Galeão fixo
    lat, lon = -22.81, -43.25 
    
    clima = buscar_clima_api(lat, lon, data_hora)
    if not clima:
        return # Interrompe se a API falhar

    # Prepara os dados para o modelo
    # IMPORTANTE: Garanta que seu modelo saiba lidar com as colunas de texto abaixo!

    input_df = pd.DataFrame([{
        'ICAO Empresa Aérea': cia,
        'ICAO Aeródromo Origem': aero,
        'Clima_Precipitacao_mm': clima['chuva'],
        'Clima_Vento_kmh': clima['vento'],
        'Clima_Temperatura_C': clima['temp']  
    }])
    try:
        previsao_minutos = modelo.predict(input_df)[0]
        
        print(f"\nResultado para {cia} em {aero}:")
        print(f"Clima: {clima['temp']}°C, Chuva: {clima['chuva']}mm, Vento: {clima['vento']}km/h")
        print(f"ESTIMATIVA DE ATRASO: {max(0, previsao_minutos):.1f} minutos.")
    except Exception as e:
        print(f"\nErro ao rodar o modelo: {e}")
        print("Dica: Verifique se as colunas de texto (CIA e Aeroporto) foram tratadas com Encoder no seu modelo.")

if __name__ == "__main__":
    prever_atraso()