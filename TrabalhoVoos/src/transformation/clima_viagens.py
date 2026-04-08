"""
enrich_clima.py
===============
Terceira etapa do pipeline. Enriquece os CSVs de viagens da camada silver
com dados climáticos do dia exato de cada viagem, na coordenada do ponto
de fim (latitude/longitude já presentes nos dados da ANTT).

Fonte climática: Open-Meteo Archive API (gratuita, sem chave de API)
  https://archive-api.open-meteo.com/v1/archive

Estratégia de consulta:
  - Agrupa viagens por (lat, lon, mês) para minimizar chamadas à API
  - Busca dados diários para o mês inteiro de cada grupo
  - Faz join da data exata da viagem com o clima daquele dia
  - Resultado: um valor climático único por viagem

Colunas adicionadas:
  - temp_media_c        : temperatura média do dia (°C)
  - precipitacao_mm     : precipitação total do dia (mm)
  - chuva_mm            : chuva total do dia (mm)
  - vento_max_kmh       : velocidade máxima do vento no dia (km/h)

Dependências:
  pip install pandas numpy requests requests-cache retry
"""

import glob
import logging
import time
from pathlib import Path

import numpy as np
import pandas as pd
import requests
import requests_cache
from retry import retry as retry_decorator

# ── Configurações ─────────────────────────────────────────────────────────────

SILVER_DIR       = Path("/home/julia/IBMEC/PROJETOSIV/projetocd4/TrabalhoVoos/data/silver")
GOLD_DIR         = Path("/home/julia/IBMEC/PROJETOSIV/projetocd4/TrabalhoVoos/data/gold")
URL_CLIMA        = "https://archive-api.open-meteo.com/v1/archive"
INTERVALO_MIN_S  = 2.5   # segundos mínimos entre chamadas reais à API
MAX_TENTATIVAS   = 6
CACHE_EXPIRE_S   = 3600  # 1 hora de cache em disco

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
log = logging.getLogger("enrich_clima")

# ── Sessão com cache em disco + retry automático ──────────────────────────────

cache_session = requests_cache.CachedSession(".cache_clima", expire_after=CACHE_EXPIRE_S)

# retry_decorator decora o método .get da sessão
_get_com_retry = retry_decorator(
    requests.exceptions.RequestException,
    tries=3,
    delay=1,
    backoff=2,
)(cache_session.get)

# Cache em memória para evitar consultas duplicadas dentro da mesma execução
_cache_memoria: dict = {}

# Controle de rate limit
_ultima_requisicao: float = 0.0


def _esperar_rate_limit():
    global _ultima_requisicao
    decorrido = time.time() - _ultima_requisicao
    if decorrido < INTERVALO_MIN_S:
        time.sleep(INTERVALO_MIN_S - decorrido)
    _ultima_requisicao = time.time()


# ── Consulta climática ────────────────────────────────────────────────────────

def coletar_clima_diario(
    lat: float,
    lon: float,
    start_date: str,
    end_date: str,
) -> pd.DataFrame:
    """
    Retorna DataFrame diário com dados climáticos para o período solicitado.

    Parâmetros:
        lat, lon    : coordenadas do ponto de fim da viagem
        start_date  : primeiro dia do período (YYYY-MM-DD)
        end_date    : último dia do período  (YYYY-MM-DD)

    Retorna colunas: date, temperature_2m_mean, precipitation_sum,
                     rain_sum, wind_speed_10m_max
    """
    chave = (round(lat, 4), round(lon, 4), start_date, end_date)
    if chave in _cache_memoria:
        return _cache_memoria[chave].copy()

    params = {
        "latitude": lat,
        "longitude": lon,
        "start_date": start_date,
        "end_date": end_date,
        "daily": "temperature_2m_mean,precipitation_sum,rain_sum,wind_speed_10m_max",
        "timezone": "America/Sao_Paulo",
    }

    colunas_vazias = ["date", "temperature_2m_mean", "precipitation_sum",
                      "rain_sum", "wind_speed_10m_max"]

    for tentativa in range(1, MAX_TENTATIVAS + 1):
        try:
            _esperar_rate_limit()
            resp = cache_session.get(URL_CLIMA, params=params, timeout=60)

            if resp.status_code == 429:
                espera = min(10 * tentativa, 60)
                log.warning(f"Rate limit (429) para lat={lat}, lon={lon}. Aguardando {espera}s...")
                time.sleep(espera)
                continue

            resp.raise_for_status()
            data = resp.json()

            if "daily" not in data or "time" not in data["daily"]:
                raise ValueError(f"Resposta sem bloco 'daily' para lat={lat}, lon={lon}")

            daily = data["daily"]
            df = pd.DataFrame({
                "date":                   pd.to_datetime(daily["time"]),
                "temperature_2m_mean":    daily["temperature_2m_mean"],
                "precipitation_sum":      daily["precipitation_sum"],
                "rain_sum":               daily["rain_sum"],
                "wind_speed_10m_max":     daily["wind_speed_10m_max"],
            })

            _cache_memoria[chave] = df.copy()
            return df

        except requests.exceptions.RequestException as e:
            espera = min(5 * tentativa, 30)
            log.warning(f"Erro de requisição (tentativa {tentativa}): {e}. Retry em {espera}s...")
            time.sleep(espera)

        except Exception as e:
            log.error(f"Erro inesperado em lat={lat}, lon={lon}: {e}")
            break

    log.error(f"Falha definitiva para lat={lat}, lon={lon} ({start_date} → {end_date})")
    return pd.DataFrame(columns=colunas_vazias)


# ── Enriquecimento climático de um DataFrame ──────────────────────────────────

def enriquecer_clima(df: pd.DataFrame) -> pd.DataFrame:
    """
    Adiciona colunas climáticas ao DataFrame de viagens.

    Estratégia:
      1. Converte data_fim_viagem para date
      2. Agrupa por (lat arredondada, lon arredondada, mês) → 1 chamada por grupo
      3. Faz join pela data exata → 1 valor climático por viagem
    """
    df = df.copy()

    # Garante que latitude/longitude são float
    for col in ["latitude", "longitude"]:
        if df[col].dtype == object:
            df[col] = df[col].str.replace(",", ".").astype(float)

    # Extrai a data do fim da viagem
    df["_data_fim"] = pd.to_datetime(
        df["data_fim_viagem"], dayfirst=True, errors="coerce"
    ).dt.normalize()

    # Arredonda coordenadas para reduzir grupos (4 casas ≈ ~11 m de precisão)
    df["_lat_r"] = df["latitude"].round(4)
    df["_lon_r"] = df["longitude"].round(4)
    df["_mes"]   = df["_data_fim"].dt.to_period("M")

    # Inicializa colunas de saída
    df["temp_media_c"]    = np.nan
    df["precipitacao_mm"] = np.nan
    df["chuva_mm"]        = np.nan
    df["vento_max_kmh"]   = np.nan

    # Grupos únicos de (lat, lon, mês) com coordenadas válidas
    grupos = (
        df[df["_data_fim"].notna() & df["_lat_r"].notna()]
        .groupby(["_lat_r", "_lon_r", "_mes"])
        .size()
        .reset_index()[["_lat_r", "_lon_r", "_mes"]]
    )

    total = len(grupos)
    log.info(f"  {total} grupos únicos (lat, lon, mês) para consultar.")

    for i, row in grupos.iterrows():
        lat   = row["_lat_r"]
        lon   = row["_lon_r"]
        mes   = row["_mes"]
        start = str(mes.start_time.date())
        end   = str(mes.end_time.date())

        log.info(f"  [{i+1}/{total}] lat={lat}, lon={lon}, período={start} → {end}")

        df_clima = coletar_clima_diario(lat, lon, start, end)

        if df_clima.empty:
            continue

        # Máscara das viagens deste grupo
        mascara = (
            (df["_lat_r"] == lat) &
            (df["_lon_r"] == lon) &
            (df["_mes"]   == mes)
        )

        # Join pela data exata dentro do grupo
        df_grupo = df[mascara][["_data_fim"]].copy()
        df_grupo = df_grupo.merge(
            df_clima.rename(columns={"date": "_data_fim"}),
            on="_data_fim",
            how="left",
        )

        df.loc[mascara, "temp_media_c"]    = df_grupo["temperature_2m_mean"].values
        df.loc[mascara, "precipitacao_mm"] = df_grupo["precipitation_sum"].values
        df.loc[mascara, "chuva_mm"]        = df_grupo["rain_sum"].values
        df.loc[mascara, "vento_max_kmh"]   = df_grupo["wind_speed_10m_max"].values

    # Remove colunas auxiliares
    df = df.drop(columns=["_data_fim", "_lat_r", "_lon_r", "_mes"])

    return df


# ── Processamento em lote ─────────────────────────────────────────────────────

def processar_todos():
    arquivos = sorted(glob.glob(str(SILVER_DIR /"viagem_enriquecida_*.csv")))
                                    #"viagem_enriquecida_01_2024.csv")))


                             
    if not arquivos:
        log.error(
            f"Nenhum arquivo encontrado em {SILVER_DIR.resolve()}.\n"
            "Execute o enrich_municipios.py primeiro."
        )
        return

    log.info(f"{len(arquivos)} arquivo(s) encontrado(s) na camada silver.")
    GOLD_DIR.mkdir(parents=True, exist_ok=True)

    total_novos = 0
    for caminho in arquivos:
        nome    = Path(caminho).name
        destino = GOLD_DIR / nome.replace("viagem_enriquecida_", "viagem_clima_")

        if destino.exists():
            log.info(f"Já processado: {nome} — pulando.")
            continue

        log.info(f"Processando: {nome}")
        try:
            df = pd.read_csv(caminho, encoding="utf-8", low_memory=False)
            df = enriquecer_clima(df)
            df.to_csv(destino, index=False, encoding="utf-8")
            log.info(f"  ✓ {len(df):,} linhas salvas em {destino.name}")
            total_novos += 1

        except Exception as e:
            log.error(f"  ✗ Erro ao processar {nome}: {e}", exc_info=True)

    log.info(f"Concluído. {total_novos} arquivo(s) novo(s) gerado(s).")
    log.info(f"Camada gold: {GOLD_DIR.resolve()}")


# ── Execução ──────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    processar_todos()

