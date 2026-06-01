from flask import Flask, render_template, jsonify, request
import pandas as pd
import joblib
import requests
import unicodedata
from pathlib import Path
from datetime import datetime, date, timedelta
import math
import re

app = Flask(__name__)

BASE_DIR = Path(__file__).resolve().parent

CAMINHO_AERODROMOS = BASE_DIR / "TrabalhoVoos" / "data" / "silver" / "aerodromos_publicos.csv"
CAMINHO_MODELO = BASE_DIR / "TrabalhoVoos" / "data" / "gold" / "modelo_atrasos.pkl"
CAMINHO_MODELO_ONIBUS = BASE_DIR / "TrabalhoVoos" / "data" / "gold" / "modelo_atrasos_onibus.pkl"

URL_MUNICIPIOS = "https://raw.githubusercontent.com/kelvins/Municipios-Brasileiros/main/csv/municipios.csv"

UF_MAP = {
    11: "RO", 12: "AC", 13: "AM", 14: "RR", 15: "PA",
    16: "AP", 17: "TO", 21: "MA", 22: "PI", 23: "CE",
    24: "RN", 25: "PB", 26: "PE", 27: "AL", 28: "SE",
    29: "BA", 31: "MG", 32: "ES", 33: "RJ", 35: "SP",
    41: "PR", 42: "SC", 43: "RS", 50: "MS", 51: "MT",
    52: "GO", 53: "DF",
}

RAIO_TERRA = 6371.0
_df_municipios = None

print("CSV:", CAMINHO_AERODROMOS)
print("CSV EXISTE?", CAMINHO_AERODROMOS.exists())
print("MODELO VOOS:", CAMINHO_MODELO)
print("MODELO VOOS EXISTE?", CAMINHO_MODELO.exists())
print("MODELO ONIBUS:", CAMINHO_MODELO_ONIBUS)
print("MODELO ONIBUS EXISTE?", CAMINHO_MODELO_ONIBUS.exists())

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


def validar_data_permitida(data_hora):
    hoje = date.today()
    limite = hoje + timedelta(days=15)
    data_escolhida = data_hora.date()

    if data_escolhida < hoje:
        return False, "A data não pode ser anterior ao dia de hoje."

    if data_escolhida > limite:
        return False, "A previsão só pode ser feita até 15 dias para frente."

    return True, None


def _normalizar(texto: str) -> str:
    return "".join(
        c for c in unicodedata.normalize("NFD", texto.lower())
        if unicodedata.category(c) != "Mn"
    )


def _carregar_municipios() -> pd.DataFrame:
    global _df_municipios

    if _df_municipios is None:
        df = pd.read_csv(URL_MUNICIPIOS)
        df.columns = df.columns.str.lower().str.strip()
        df["uf"] = df["codigo_uf"].map(UF_MAP)
        df = df[["nome", "latitude", "longitude", "uf"]].dropna().copy()
        df["nome_norm"] = df["nome"].apply(_normalizar)
        _df_municipios = df.reset_index(drop=True)

    return _df_municipios


def _buscar_municipio(df_mun: pd.DataFrame, nome: str, uf: str):
    candidatos = df_mun[
        (df_mun["nome_norm"] == _normalizar(nome)) &
        (df_mun["uf"] == uf.upper())
    ]

    return candidatos.iloc[0] if not candidatos.empty else None


def _haversine_km(lat1, lon1, lat2, lon2) -> float:
    lat1, lon1, lat2, lon2 = map(
        math.radians,
        [lat1, lon1, lat2, lon2]
    )

    dlat = lat2 - lat1
    dlon = lon2 - lon1

    a = (
        math.sin(dlat / 2) ** 2 +
        math.cos(lat1) *
        math.cos(lat2) *
        math.sin(dlon / 2) ** 2
    )

    return 2 * RAIO_TERRA * math.asin(math.sqrt(a))


def _classificar_periodo(hora: int) -> str:
    if 5 <= hora < 12:
        return "manhã"

    if 12 <= hora < 18:
        return "tarde"

    return "noite"


def converter_grau_decimal(valor):
    if pd.isna(valor):
        return None

    texto = str(valor).strip()
    padrao = r"(\d+)°(\d+)'([\d,\.]+)\"?([NSEW])"
    match = re.search(padrao, texto)

    if not match:
        try:
            return float(texto.replace(",", "."))
        except Exception:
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
            "longitude": row["lon_decimal"],
        })

    return sorted(aeroportos, key=lambda x: x["nome"])


def buscar_clima_api(lat, lon, data_hora):
    hoje = date.today()
    data_alvo = data_hora.date()
    dias_diff = (data_alvo - hoje).days

    if dias_diff < 0:
        return None

    if dias_diff > 15:
        return None

    url = "https://api.open-meteo.com/v1/forecast"

    params = {
        "latitude": lat,
        "longitude": lon,
        "hourly": "temperature_2m,precipitation,wind_speed_10m",
        "start_date": data_alvo.strftime("%Y-%m-%d"),
        "end_date": data_alvo.strftime("%Y-%m-%d"),
        "timezone": "auto",
    }

    resposta = requests.get(url, params=params, timeout=15)
    resposta.raise_for_status()

    dados = resposta.json()
    hora_alvo = data_hora.hour

    return {
        "temp": dados["hourly"]["temperature_2m"][hora_alvo],
        "chuva": dados["hourly"]["precipitation"][hora_alvo],
        "vento": dados["hourly"]["wind_speed_10m"][hora_alvo],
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
        "principal_motivo": "Clima e logística",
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

        data_valida, erro_data = validar_data_permitida(data_hora)

        if not data_valida:
            return jsonify({"erro": erro_data}), 400

        aeroportos_lista = carregar_aeroportos()
        aeroporto_origem = next(
            (a for a in aeroportos_lista if a["codigo"] == origem),
            None
        )

        if not aeroporto_origem:
            return jsonify({"erro": "Aeroporto de origem não encontrado."}), 404

        lat = aeroporto_origem["latitude"]
        lon = aeroporto_origem["longitude"]

        if lat is None or lon is None or math.isnan(lat) or math.isnan(lon):
            return jsonify({"erro": "Aeroporto sem latitude/longitude válida."}), 400

        if not CAMINHO_MODELO.exists():
            return jsonify({"erro": f"Modelo não encontrado em {CAMINHO_MODELO}"}), 500

        clima = buscar_clima_api(lat, lon, data_hora)

        if clima is None:
            return jsonify({"erro": "Não foi possível obter previsão do clima para essa data."}), 400

        modelo = joblib.load(CAMINHO_MODELO)

        input_df = pd.DataFrame([{
            "ICAO Empresa Aérea": companhia,
            "ICAO Aeródromo Origem": origem,
            "Clima_Precipitacao_mm": clima["chuva"],
            "Clima_Vento_kmh": clima["vento"],
            "Clima_Temperatura_C": clima["temp"],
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
            "clima": clima,
        })

    except Exception as e:
        return jsonify({"erro": str(e)}), 500


@app.route("/api/prever-onibus", methods=["POST"])
def prever_onibus():
    try:
        dados = request.get_json()

        origem_nome = (dados.get("origem_nome") or "").strip()
        origem_uf = (dados.get("origem_uf") or "").strip().upper()
        destino_nome = (dados.get("destino_nome") or "").strip()
        destino_uf = (dados.get("destino_uf") or "").strip().upper()
        data = dados.get("data")
        hora = dados.get("hora")

        if not all([origem_nome, origem_uf, destino_nome, destino_uf, data, hora]):
            return jsonify({"erro": "Preencha todos os campos."}), 400

        data_hora = datetime.strptime(f"{data} {hora}", "%Y-%m-%d %H:%M")

        data_valida, erro_data = validar_data_permitida(data_hora)

        if not data_valida:
            return jsonify({"erro": erro_data}), 400

        df_mun = _carregar_municipios()

        origem = _buscar_municipio(df_mun, origem_nome, origem_uf)
        destino = _buscar_municipio(df_mun, destino_nome, destino_uf)

        if origem is None:
            return jsonify({"erro": f"Município '{origem_nome}/{origem_uf}' não encontrado."}), 404

        if destino is None:
            return jsonify({"erro": f"Município '{destino_nome}/{destino_uf}' não encontrado."}), 404

        dist_km = _haversine_km(
            origem["latitude"],
            origem["longitude"],
            destino["latitude"],
            destino["longitude"],
        )

        periodo_dia = _classificar_periodo(data_hora.hour)

        clima = buscar_clima_api(
            origem["latitude"],
            origem["longitude"],
            data_hora
        )

        if clima is None:
            return jsonify({"erro": "Não foi possível obter previsão do clima para essa data."}), 400

        if not CAMINHO_MODELO_ONIBUS.exists():
            return jsonify({"erro": f"Modelo de ônibus não encontrado em {CAMINHO_MODELO_ONIBUS}"}), 500

        modelo = joblib.load(CAMINHO_MODELO_ONIBUS)

        input_df = pd.DataFrame([{
            "nu_linha": None,
            "tipo_viagem": None,
            "sentido_linha": None,
            "uf_destino": destino_uf,
            "dist_municipio_km": round(dist_km, 2),
            "periodo_dia": periodo_dia,
            "temp_media_c": clima["temp"],
            "precipitacao_mm": clima["chuva"],
            "chuva_mm": clima["chuva"],
            "vento_max_kmh": clima["vento"],
        }])

        atraso = max(0, float(modelo.predict(input_df)[0]))

        if atraso < 10:
            status = "Baixo risco de atraso"
        elif atraso < 30:
            status = "Atenção: possível atraso moderado"
        else:
            status = "Alto risco de atraso"

        return jsonify({
            "origem": f"{origem['nome']}/{origem_uf}",
            "destino": f"{destino['nome']}/{destino_uf}",
            "distancia_km": round(dist_km, 1),
            "periodo_dia": periodo_dia,
            "atraso_minutos": round(atraso, 1),
            "status": status,
            "clima": clima,
        })

    except Exception as e:
        return jsonify({"erro": str(e)}), 500


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000, debug=True)