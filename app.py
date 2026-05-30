from flask import Flask, render_template, jsonify, request
import pandas as pd
import joblib
import requests
from pathlib import Path
from datetime import datetime
import math
import re

app = Flask(__name__)

# Caminho da pasta onde está o app.py: PROJETOCD4
BASE_DIR = Path(__file__).resolve().parent

# Como a pasta data está dentro de TrabalhoVoos:
CAMINHO_AERODROMOS = BASE_DIR / "TrabalhoVoos" / "data" / "silver" / "aerodromos_publicos.csv"
CAMINHO_MODELO = BASE_DIR / "TrabalhoVoos" / "data" / "gold" / "modelo_atrasos.pkl"

print("CSV:", CAMINHO_AERODROMOS)
print("CSV EXISTE?", CAMINHO_AERODROMOS.exists())
print("MODELO:", CAMINHO_MODELO)
print("MODELO EXISTE?", CAMINHO_MODELO.exists())

COMPANHIAS = [
    {"codigo": "ABJ", "nome": "ABJ - Abaeté Aviação"},
    {"codigo": "ACN", "nome": "ACN - Azul Conecta"},
    {"codigo": "AZU", "nome": "AZU - Azul Linhas Aéreas"},
    {"codigo": "CQB", "nome": "CQB - Central Aérea"},
    {"codigo": "GLO", "nome": "GLO - GOL Linhas Aéreas"},
    {"codigo": "PAM", "nome": "PAM - MAP Linhas Aéreas"},
    {"codigo": "PTB", "nome": "PTB - Voepass Linhas Aéreas"},
    {"codigo": "TAM", "nome": "TAM - LATAM Airlines Brasil"},
]

def converter_grau_decimal(valor):
    if pd.isna(valor):
        return None

    texto = str(valor).strip()
    padrao = r"(\d+)°(\d+)'([\d,\.]+)\"?([NSEW])"
    match = re.search(padrao, texto)

    if not match:
        try:
            return float(texto.replace(",", "."))
        except:
            return None

    graus = float(match.group(1))
    minutos = float(match.group(2))
    segundos = float(match.group(3).replace(",", "."))
    direcao = match.group(4)

    decimal = graus + minutos / 60 + segundos / 3600

    if direcao in ["S", "W"]:
        decimal = -decimal

    return decimal


def carregar_aeroportos():
    df = pd.read_csv(CAMINHO_AERODROMOS, sep=";", encoding="utf-8")

    df = df.dropna(subset=["Código OACI", "Nome", "Município", "UF"])
    df["lat_decimal"] = df["Latitude"].apply(converter_grau_decimal)
    df["lon_decimal"] = df["Longitude"].apply(converter_grau_decimal)

    aeroportos = []

    for _, row in df.iterrows():
        codigo = str(row["Código OACI"]).strip().upper()

        aeroportos.append({
            "codigo": codigo,
            "nome": f'{codigo} - {row["Nome"]} - {row["Município"]}/{row["UF"]}',
            "latitude": row["lat_decimal"],
            "longitude": row["lon_decimal"]
        })

    return sorted(aeroportos, key=lambda x: x["nome"])


def buscar_clima_api(lat, lon, data_hora):
    url = "https://api.open-meteo.com/v1/forecast"

    params = {
        "latitude": lat,
        "longitude": lon,
        "hourly": "temperature_2m,precipitation,wind_speed_10m",
        "start_date": data_hora.strftime("%Y-%m-%d"),
        "end_date": data_hora.strftime("%Y-%m-%d"),
        "timezone": "auto"
    }

    r = requests.get(url, params=params, timeout=15)
    r.raise_for_status()

    dados = r.json()
    hora_alvo = data_hora.hour

    return {
        "temp": dados["hourly"]["temperature_2m"][hora_alvo],
        "chuva": dados["hourly"]["precipitation"][hora_alvo],
        "vento": dados["hourly"]["wind_speed_10m"][hora_alvo]
    }


@app.route("/")
def home():
    return render_template("index.html")


@app.route("/health")
def health():
    return jsonify({"status": "ok", "app": "SemAtraso"}), 200


@app.route("/api/resumo")
def resumo():
    return jsonify({
        "voos_analisados": 12500,
        "onibus_analisados": 8300,
        "atrasos_detectados": 2140,
        "principal_motivo": "Clima e logística"
    })


@app.route("/api/companhias")
def companhias():
    return jsonify(COMPANHIAS)


@app.route("/api/aeroportos")
def aeroportos():
    return jsonify(carregar_aeroportos())


@app.route("/api/prever", methods=["POST"])
def prever():
    try:
        dados = request.get_json()

        companhia = dados.get("companhia")
        origem = dados.get("origem")
        destino = dados.get("destino")
        data = dados.get("data")
        hora = dados.get("hora")

        if not all([companhia, origem, destino, data, hora]):
            return jsonify({"erro": "Preencha todos os campos."}), 400

        data_hora = datetime.strptime(f"{data} {hora}", "%Y-%m-%d %H:%M")

        aeroportos_lista = carregar_aeroportos()
        aeroporto_origem = next((a for a in aeroportos_lista if a["codigo"] == origem), None)

        if not aeroporto_origem:
            return jsonify({"erro": "Aeroporto de origem não encontrado."}), 404

        lat = aeroporto_origem["latitude"]
        lon = aeroporto_origem["longitude"]

        if lat is None or lon is None or math.isnan(lat) or math.isnan(lon):
            return jsonify({"erro": "Aeroporto sem latitude/longitude válida."}), 400

        if not CAMINHO_MODELO.exists():
            return jsonify({"erro": f"Modelo não encontrado em {CAMINHO_MODELO}"}), 500

        clima = buscar_clima_api(lat, lon, data_hora)
        modelo = joblib.load(CAMINHO_MODELO)

        input_df = pd.DataFrame([{
            "ICAO Empresa Aérea": companhia,
            "ICAO Aeródromo Origem": origem,
            "Clima_Precipitacao_mm": clima["chuva"],
            "Clima_Vento_kmh": clima["vento"],
            "Clima_Temperatura_C": clima["temp"]
        }])

        previsao = modelo.predict(input_df)[0]
        atraso = max(0, float(previsao))

        if atraso < 10:
            status = "Baixo risco de atraso"
        elif atraso < 30:
            status = "Atenção: possível atraso moderado"
        else:
            status = "Alto risco de atraso"

        return jsonify({
            "companhia": companhia,
            "origem": origem,
            "destino": destino,
            "atraso_minutos": round(atraso, 1),
            "status": status,
            "clima": clima
        })

    except Exception as e:
        return jsonify({"erro": str(e)}), 500


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000, debug=True)