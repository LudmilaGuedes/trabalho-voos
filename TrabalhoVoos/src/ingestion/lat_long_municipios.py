import pandas as pd
import requests
import requests_cache
from retry_requests import retry
from unidecode import unidecode
import time

# =========================
# 1) LEITURA E TRATAMENTO
# =========================
#ajustar para fazer isso com todos os arquivos de vendas de passagens

url_geo = "https://raw.githubusercontent.com/kelvins/Municipios-Brasileiros/main/csv/municipios.csv"
df_lat_long = pd.read_csv(url_geo)

df = pd.read_csv(
    "/home/julia/IBMEC/PROJETOSIV/projetocd4/TrabalhoVoos/data/bronze/bilhetes_passagem/venda_passagem_01_2025.csv",
    encoding="latin-1",
    sep=";"
).copy()

df[["Cidade_origem", "Estado_origem"]] = df["ponto_origem_viagem"].str.split("/", expand=True)
df[["Cidade_destino", "Estado_destino"]] = df["ponto_destino_viagem"].str.split("/", expand=True)

colunas_bilhete = ["mes_viagem", "Cidade_destino", "Cidade_origem", "quantidade_bilhetes"]
colunas_municipio = ["nome", "latitude", "longitude"]

df_bilhetes = df[colunas_bilhete].copy()
df_geo = df_lat_long[colunas_municipio].copy()

def normalizar_texto(serie):
    return (
        serie.astype(str)
        .str.strip()
        .str.upper()
        .apply(unidecode)
    )

df_bilhetes["Cidade_origem"] = normalizar_texto(df_bilhetes["Cidade_origem"])
df_bilhetes["Cidade_destino"] = normalizar_texto(df_bilhetes["Cidade_destino"])
df_geo["nome"] = normalizar_texto(df_geo["nome"])

df_bilhetes["mes_viagem"] = pd.to_datetime(df_bilhetes["mes_viagem"], format="%m/%Y", errors="coerce")
df_bilhetes = df_bilhetes[
    (df_bilhetes["mes_viagem"] >= "2025-01-01") &
    (df_bilhetes["mes_viagem"] < "2026-01-01")
].copy()

# =========================
# 2) MERGE GEO ORIGEM/DESTINO
# =========================

df_final = df_bilhetes.merge(
    df_geo,
    left_on="Cidade_origem",
    right_on="nome",
    how="left"
).rename(columns={
    "nome": "geo_origem",
    "latitude": "lat_origem",
    "longitude": "lon_origem"
})

df_final = df_final.merge(
    df_geo,
    left_on="Cidade_destino",
    right_on="nome",
    how="left",
    suffixes=("", "_dest")
).rename(columns={
    "nome": "geo_destino",
    "latitude": "lat_destino",
    "longitude": "lon_destino"
})

# =========================
# 3) VALIDAR NULOS
# =========================

nulos_origem = df_final[df_final["geo_origem"].isna()]
print("Cidades de origem sem coordenada:")
print(nulos_origem["Cidade_origem"].value_counts())

nulos_destino = df_final[df_final["geo_destino"].isna()]
print("Cidades de destino sem coordenada:")
print(nulos_destino["Cidade_destino"].value_counts())

# =========================
# 4) SESSÃO + RATE LIMIT + CACHE
# =========================
cache_session = requests_cache.CachedSession(".cache", expire_after=3600)
session = retry(cache_session, retries=3, backoff_factor=0.5)

url_clima = "https://archive-api.open-meteo.com/v1/archive"

# cache em memória para não repetir consulta idêntica
cache_clima = {}

# controla intervalo mínimo entre chamadas reais
ULTIMA_REQUISICAO = 0
INTERVALO_MINIMO = 2.5  # segundos entre chamadas

def esperar_rate_limit():
    global ULTIMA_REQUISICAO
    agora = time.time()
    decorrido = agora - ULTIMA_REQUISICAO

    if decorrido < INTERVALO_MINIMO:
        time.sleep(INTERVALO_MINIMO - decorrido)

    ULTIMA_REQUISICAO = time.time()

def coletar_clima_diario(lat, lon, start_date, end_date, max_tentativas=6):
    chave = (round(float(lat), 5), round(float(lon), 5), start_date, end_date)

    if chave in cache_clima:
        return cache_clima[chave].copy()

    params = {
        "latitude": lat,
        "longitude": lon,
        "start_date": start_date,
        "end_date": end_date,
        "daily": "temperature_2m_mean,precipitation_sum,rain_sum,wind_speed_10m_max",
        "timezone": "America/Sao_Paulo"
    }

    for tentativa in range(1, max_tentativas + 1):
        try:
            esperar_rate_limit()
            resp = session.get(url_clima, params=params, timeout=60)

            if resp.status_code == 429:
                espera = min(10 * tentativa, 60)
                print(f"429 para lat={lat}, lon={lon}. Esperando {espera}s...")
                time.sleep(espera)
                continue

            resp.raise_for_status()
            data = resp.json()

            if "daily" not in data or "time" not in data["daily"]:
                raise ValueError(f"Resposta sem bloco daily para lat={lat}, lon={lon}")

            daily = data["daily"]

            df_clima = pd.DataFrame({
                "date": pd.to_datetime(daily["time"]),
                "latitude": float(lat),
                "longitude": float(lon),
                "temperature_2m_mean": daily["temperature_2m_mean"],
                "precipitation_sum": daily["precipitation_sum"],
                "rain_sum": daily["rain_sum"],
                "wind_speed_10m_max": daily["wind_speed_10m_max"]
            })

            cache_clima[chave] = df_clima.copy()
            return df_clima

        except requests.exceptions.RequestException as e:
            espera = min(5 * tentativa, 30)
            print(f"Erro de requisição em lat={lat}, lon={lon}: {e}. Tentando novamente em {espera}s...")
            time.sleep(espera)

        except Exception as e:
            print(f"Erro inesperado em lat={lat}, lon={lon}: {e}")
            break

    print(f"Falha definitiva para lat={lat}, lon={lon}")
    return pd.DataFrame(columns=[
        "date",
        "latitude",
        "longitude",
        "temperature_2m_mean",
        "precipitation_sum",
        "rain_sum",
        "wind_speed_10m_max"
    ])

# =========================
# 5) CLIMA ORIGEM
# =========================
coords_origem = (
    df_final[["lat_origem", "lon_origem"]]
    .dropna()
    .drop_duplicates()
    .reset_index(drop=True)
)

lista_clima_origem = []

for i, row in coords_origem.iterrows():
    print(f"Origem {i+1} de {len(coords_origem)}")

    clima = coletar_clima_diario(
        lat=row["lat_origem"],
        lon=row["lon_origem"],
        start_date="2025-01-01",
        end_date="2025-12-31"
    )

    if not clima.empty:
        clima = clima.rename(columns={
            "latitude": "lat_origem",
            "longitude": "lon_origem"
        })
        lista_clima_origem.append(clima)

if lista_clima_origem:
    clima_origem_diario = pd.concat(lista_clima_origem, ignore_index=True)
    clima_origem_diario["mes_viagem"] = clima_origem_diario["date"].values.astype("datetime64[M]")

    clima_origem_mensal = (
        clima_origem_diario
        .groupby(["lat_origem", "lon_origem", "mes_viagem"], as_index=False)
        .agg({
            "temperature_2m_mean": "mean",
            "precipitation_sum": "sum",
            "rain_sum": "sum",
            "wind_speed_10m_max": "max"
        })
        .rename(columns={
            "temperature_2m_mean": "temp_media_origem",
            "precipitation_sum": "precipitacao_total_origem",
            "rain_sum": "chuva_total_origem",
            "wind_speed_10m_max": "vento_max_origem"
        })
    )
else:
    clima_origem_mensal = pd.DataFrame(columns=[
        "lat_origem", "lon_origem", "mes_viagem",
        "temp_media_origem", "precipitacao_total_origem",
        "chuva_total_origem", "vento_max_origem"
    ])

# =========================
# 6) CLIMA DESTINO
# =========================

coords_destino = (
    df_final[["lat_destino", "lon_destino"]]
    .dropna()
    .drop_duplicates()
    .reset_index(drop=True)
)

lista_clima_destino = []

for i, row in coords_destino.iterrows():
    print(f"Destino {i+1} de {len(coords_destino)}")

    clima = coletar_clima_diario(
        lat=row["lat_destino"],
        lon=row["lon_destino"],
        start_date="2025-01-01",
        end_date="2025-12-31"
    )

    if not clima.empty:
        clima = clima.rename(columns={
            "latitude": "lat_destino",
            "longitude": "lon_destino"
        })
        lista_clima_destino.append(clima)

if lista_clima_destino:
    clima_destino_diario = pd.concat(lista_clima_destino, ignore_index=True)
    clima_destino_diario["mes_viagem"] = clima_destino_diario["date"].values.astype("datetime64[M]")

    clima_destino_mensal = (
        clima_destino_diario
        .groupby(["lat_destino", "lon_destino", "mes_viagem"], as_index=False)
        .agg({
            "temperature_2m_mean": "mean",
            "precipitation_sum": "sum",
            "rain_sum": "sum",
            "wind_speed_10m_max": "max"
        })
        .rename(columns={
            "temperature_2m_mean": "temp_media_destino",
            "precipitation_sum": "precipitacao_total_destino",
            "rain_sum": "chuva_total_destino",
            "wind_speed_10m_max": "vento_max_destino"
        })
    )
else:
    clima_destino_mensal = pd.DataFrame(columns=[
        "lat_destino", "lon_destino", "mes_viagem",
        "temp_media_destino", "precipitacao_total_destino",
        "chuva_total_destino", "vento_max_destino"
    ])

# =========================
# 7) MERGE FINAL
# =========================

df_final["mes_viagem"] = df_final["mes_viagem"].values.astype("datetime64[M]")

df_final = df_final.merge(
    clima_origem_mensal,
    on=["lat_origem", "lon_origem", "mes_viagem"],
    how="left"
)

df_final = df_final.merge(
    clima_destino_mensal,
    on=["lat_destino", "lon_destino", "mes_viagem"],
    how="left"
)

print("Shape final:", df_final.shape)
print(df_final.head())
df_bilhetes.to_csv('dados_clima_viagens_onibus')