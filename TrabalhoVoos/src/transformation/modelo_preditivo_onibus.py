import unicodedata
import pandas as pd
import joblib
import requests
import numpy as np
from pathlib import Path
from datetime import datetime

DIRETORIO_RAIZ = Path(__file__).resolve().parent.parent.parent
CAMINHO_MODELO = DIRETORIO_RAIZ / "data" / "gold" / "modelo_atrasos_onibus.pkl"

URL_GEO      = "https://raw.githubusercontent.com/kelvins/Municipios-Brasileiros/main/csv/municipios.csv"
RAIO_TERRA   = 6371.0

UF_MAP = {
    11: "RO", 12: "AC", 13: "AM", 14: "RR", 15: "PA",
    16: "AP", 17: "TO", 21: "MA", 22: "PI", 23: "CE",
    24: "RN", 25: "PB", 26: "PE", 27: "AL", 28: "SE",
    29: "BA", 31: "MG", 32: "ES", 33: "RJ", 35: "SP",
    41: "PR", 42: "SC", 43: "RS", 50: "MS", 51: "MT",
    52: "GO", 53: "DF",
}


# ── Utilitários ───────────────────────────────────────────────────────────────

def normalizar(texto: str) -> str:
    """Remove acentos e converte para minúsculas para comparação."""
    return "".join(
        c for c in unicodedata.normalize("NFD", texto.lower())
        if unicodedata.category(c) != "Mn"
    )


def haversine_km(lat1, lon1, lat2, lon2) -> float:
    lat1, lon1, lat2, lon2 = map(np.radians, [lat1, lon1, lat2, lon2])
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    a = np.sin(dlat / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin(dlon / 2) ** 2
    return 2 * RAIO_TERRA * np.arcsin(np.sqrt(a))


def classificar_periodo(hora: int) -> str:
    if 5 <= hora < 12:
        return "manhã"
    elif 12 <= hora < 18:
        return "tarde"
    return "noite"


# ── Carregamento de municípios ────────────────────────────────────────────────

def carregar_municipios() -> pd.DataFrame:
    print("Carregando dataset de municípios...")
    df = pd.read_csv(URL_GEO)
    df.columns = df.columns.str.lower().str.strip()
    df["uf"] = df["codigo_uf"].map(UF_MAP)
    df = df[["nome", "latitude", "longitude", "uf"]].dropna().copy()
    df["nome_norm"] = df["nome"].apply(normalizar)
    return df.reset_index(drop=True)


def buscar_municipio(df_mun: pd.DataFrame, nome: str, uf: str = None):
    """
    Retorna a linha do município que melhor corresponde ao nome informado.
    Se houver mais de um município com o mesmo nome, filtra por UF.
    Retorna None se não encontrar.
    """
    nome_norm = normalizar(nome)
    candidatos = df_mun[df_mun["nome_norm"] == nome_norm]

    if candidatos.empty:
        return None

    if len(candidatos) > 1 and uf:
        filtrado = candidatos[candidatos["uf"] == uf.upper()]
        if not filtrado.empty:
            return filtrado.iloc[0]

    return candidatos.iloc[0]


def pedir_municipio(df_mun: pd.DataFrame, rotulo: str):
    """Pede nome (e UF se necessário) até encontrar o município."""
    while True:
        nome = input(f"Município de {rotulo} (ex: Campinas): ").strip()
        candidatos = df_mun[df_mun["nome_norm"] == normalizar(nome)]

        if candidatos.empty:
            print(f"  Município '{nome}' não encontrado. Tente novamente.")
            continue

        if len(candidatos) > 1:
            print(f"  '{nome}' existe em mais de um estado:")
            for _, row in candidatos.iterrows():
                print(f"    {row['nome']} — {row['uf']}")
            uf = input("  Informe a UF (ex: SP): ").strip().upper()
            mun = buscar_municipio(df_mun, nome, uf)
            if mun is None:
                print("  UF não encontrada para esse município. Tente novamente.")
                continue
        else:
            mun = candidatos.iloc[0]

        return mun


# ── API de clima ──────────────────────────────────────────────────────────────

def buscar_clima_api(lat: float, lon: float, data_hora: datetime) -> dict | None:
    url = "https://api.open-meteo.com/v1/forecast"
    params = {
        "latitude":   lat,
        "longitude":  lon,
        "hourly":     "temperature_2m,precipitation,wind_speed_10m",
        "start_date": data_hora.strftime("%Y-%m-%d"),
        "end_date":   data_hora.strftime("%Y-%m-%d"),
        "timezone":   "auto",
    }
    try:
        r = requests.get(url, params=params, timeout=10)
        r.raise_for_status()
        dados = r.json()
        h = data_hora.hour
        return {
            "temp_media_c":    dados["hourly"]["temperature_2m"][h],
            "precipitacao_mm": dados["hourly"]["precipitation"][h],
            "chuva_mm":        dados["hourly"]["precipitation"][h],
            "vento_max_kmh":   dados["hourly"]["wind_speed_10m"][h],
        }
    except Exception as e:
        print(f"[Aviso] API de clima indisponível: {e}")
        print("O modelo usará as médias históricas para as variáveis climáticas.\n")
        return None


# ── Previsão ──────────────────────────────────────────────────────────────────

def prever_atraso():
    if not CAMINHO_MODELO.exists():
        print(f"Erro: modelo não encontrado em {CAMINHO_MODELO}")
        print("Execute 'python treinar_modelo_onibus.py' primeiro.")
        return

    modelo   = joblib.load(CAMINHO_MODELO)
    df_mun   = carregar_municipios()

    print("\n--- PREVISÃO DE ATRASOS — ÔNIBUS ANTT ---\n")

    # ── Entradas do usuário ────────────────────────────────────────────────────
    origem  = pedir_municipio(df_mun, "origem")
    destino = pedir_municipio(df_mun, "destino")

    while True:
        data_str = input("Data da viagem (AAAA-MM-DD): ").strip()
        hora_str = input("Hora de saída  (HH:MM): ").strip()
        try:
            data_hora = datetime.strptime(f"{data_str} {hora_str}", "%Y-%m-%d %H:%M")
            break
        except ValueError:
            print("Formato inválido. Use AAAA-MM-DD e HH:MM.\n")

    # ── Derivações ─────────────────────────────────────────────────────────────
    uf_destino      = destino["uf"]
    dist_municipio  = haversine_km(
        origem["latitude"],  origem["longitude"],
        destino["latitude"], destino["longitude"],
    )
    periodo_dia     = classificar_periodo(data_hora.hour)

    # ── Clima via API (coordenadas da origem) ──────────────────────────────────
    clima = buscar_clima_api(origem["latitude"], origem["longitude"], data_hora)

    # ── Montagem do input (nu_linha/tipo_viagem/sentido_linha → imputados) ─────
    input_df = pd.DataFrame([{
        # features numéricas sem informação → None → SimpleImputer usa mediana do treino
        "nu_linha":          None,
        "tipo_viagem":       None,
        "sentido_linha":     None,
        # features derivadas
        "uf_destino":        uf_destino,
        "dist_municipio_km": round(dist_municipio, 2),
        "periodo_dia":       periodo_dia,
        # clima (None se API falhou → imputado pela mediana)
        "temp_media_c":      clima["temp_media_c"]    if clima else None,
        "precipitacao_mm":   clima["precipitacao_mm"] if clima else None,
        "chuva_mm":          clima["chuva_mm"]        if clima else None,
        "vento_max_kmh":     clima["vento_max_kmh"]   if clima else None,
    }])

    try:
        previsao = max(0, modelo.predict(input_df)[0])

        print(f"\n{'=' * 45}")
        print(f"  {origem['nome']} ({origem['uf']}) → {destino['nome']} ({uf_destino})")
        print(f"  Distância: {dist_municipio:.1f} km | Período: {periodo_dia}")
        print(f"  Saída: {data_hora.strftime('%d/%m/%Y %H:%M')}")
        if clima:
            print(f"  Clima: {clima['temp_media_c']}°C | "
                  f"Chuva: {clima['chuva_mm']} mm | "
                  f"Vento: {clima['vento_max_kmh']} km/h")
        else:
            print("  Clima: médias históricas (API indisponível)")
        print(f"\n  ESTIMATIVA DE ATRASO: {previsao:.1f} minutos")
        print(f"{'=' * 45}")
    except Exception as e:
        print(f"\nErro ao rodar o modelo: {e}")


if __name__ == "__main__":
    prever_atraso()
