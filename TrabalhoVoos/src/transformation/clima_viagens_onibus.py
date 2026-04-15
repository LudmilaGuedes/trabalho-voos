"""
clima_viagens_onibus.py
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
import signal

# ── Configurações ─────────────────────────────────────────────────────────────

SILVER_DIR       = Path(__file__).resolve().parent.parent.parent / "data" / "silver"
GOLD_DIR         = Path(__file__).resolve().parent.parent.parent / "data" / "gold"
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
    tries=3, #até 3 tentativas
    delay=1, #com 1s de espera 
    backoff=2, #dobranco a cada falha 
)(cache_session.get)

# Cache em memória para evitar consultas duplicadas dentro da mesma execução
_cache_memoria: dict = {}

# Controle de rate limit >> timestamp da ultima chamada à API 
_ultima_requisicao: float = 0.0

#calcula quanto tempo passou desde a última requisição
def _esperar_rate_limit():
    global _ultima_requisicao
    decorrido = time.time() - _ultima_requisicao
    if decorrido < INTERVALO_MIN_S:
        time.sleep(INTERVALO_MIN_S - decorrido)
    _ultima_requisicao = time.time()


# ── Consulta climática: API  ────────────────────────────────────────────────────────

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
    #Cria uma chave única para o grupo que está sendo consultado e adiciona essa chave em memória. Se esse resultado já foi consultado em outra execução ele retorna o que está em cache
    chave = (round(lat, 4), round(lon, 4), start_date, end_date)
    if chave in _cache_memoria:
        return _cache_memoria[chave].copy()

    #parâmetros da requisição GET 
    params = {
        "latitude": lat,
        "longitude": lon,
        "start_date": start_date,
        "end_date": end_date,
        "daily": "temperature_2m_mean,precipitation_sum,rain_sum,wind_speed_10m_max", #são as variáveis climáticas 
        "timezone": "America/Sao_Paulo",
    }
    #define os nomes das colunas caso a consulta da API retorne vazia 
    colunas_vazias = ["date", "temperature_2m_mean", "precipitation_sum",
                      "rain_sum", "wind_speed_10m_max"]

    for tentativa in range(1, MAX_TENTATIVAS + 1):
        try:
            _esperar_rate_limit()
            resp = cache_session.get(URL_CLIMA, params=params, timeout=60)

            if resp.status_code == 429: ## too many requests 
                espera = min(10 * tentativa, 60) #espera progressiva para tentar de novo (10-60s)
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
def enriquecer_clima(df: pd.DataFrame, destino: Path = None) -> pd.DataFrame:

    df = df.copy()

    for col in ["latitude", "longitude"]:
        if df[col].dtype == object:
            df[col] = df[col].str.replace(",", ".").astype(float) #corrige coordenadas que usam , ao invés de . 

    df["_data_fim"] = pd.to_datetime(
        df["data_fim_viagem"], dayfirst=True, errors="coerce"
    ).dt.normalize()

    #Cria colunas de coordenadas arredondadas para agrupamento 
    df["_lat_r"] = df["latitude"].round(4)
    df["_lon_r"] = df["longitude"].round(4)
    df["_mes"]   = df["_data_fim"].dt.to_period("M")

    #inicializa as 4 colunas de clima que vão ser preenchidas 
    df["temp_media_c"]    = np.nan
    df["precipitacao_mm"] = np.nan
    df["chuva_mm"]        = np.nan
    df["vento_max_kmh"]   = np.nan

    #grupos das lat/long/mês para as requisições de API 
    grupos = (
        df[df["_data_fim"].notna() & df["_lat_r"].notna()]
        .groupby(["_lat_r", "_lon_r", "_mes"])
        .size()
        .reset_index()[["_lat_r", "_lon_r", "_mes"]]
    )

    total = len(grupos)
    log.info(f"  {total} grupos únicos (lat, lon, mês) para consultar.")

    CHECKPOINT_A_CADA = 500  # salva a cada 500 grupos
   # Handler para salvar ao interromper

    def salvar_e_sair(sig, frame):
        if destino:
            log.warning("Interrupção detectada — salvando checkpoint final...")
            df_parcial = df.drop(columns=["_data_fim", "_lat_r", "_lon_r", "_mes"], errors="ignore")
            df_parcial.to_csv(destino, index=False, encoding="utf-8")
            log.info(f" Salvo em {destino}")
        raise SystemExit(0)

    signal.signal(signal.SIGINT, salvar_e_sair)   # Ctrl+C
    signal.signal(signal.SIGTERM, salvar_e_sair)  # kill

    for i, row in grupos.iterrows():
        lat   = row["_lat_r"]
        lon   = row["_lon_r"]
        mes   = row["_mes"]
        start = str(mes.start_time.date())
        end   = str(mes.end_time.date())

        log.info(f"  [{i+1}/{total}] lat={lat}, lon={lon}, período={start} → {end}")

        #consulta a API para o mês inteiro 
        df_clima = coletar_clima_diario(lat, lon, start, end)

        if df_clima.empty:
            continue

        mascara = (
            (df["_lat_r"] == lat) &
            (df["_lon_r"] == lon) &
            (df["_mes"]   == mes)
        )


    #join entre as datas das viagens deste grupo e os dados climáticos do mês, cruzando pelo dia exato.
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

        # Checkpoint periódico
        if destino and (i + 1) % CHECKPOINT_A_CADA == 0:
            df_parcial = df.drop(columns=["_data_fim", "_lat_r", "_lon_r", "_mes"])
            df_parcial.to_csv(destino, index=False, encoding="utf-8")
            log.info(f"  💾 Checkpoint salvo ({i+1}/{total} grupos)")

    df = df.drop(columns=["_data_fim", "_lat_r", "_lon_r", "_mes"]) #remoção das colunas auxiliares dos grupos 
    return df


# ── Processamento em lote ─────────────────────────────────────────────────────
def processar_todos(silver_dir: Path = SILVER_DIR, gold_dir: Path = GOLD_DIR):
    arquivos = sorted(glob.glob(str(silver_dir / "viagem_enriquecida_*.csv")))

    if not arquivos:
        log.error(
            f"Nenhum arquivo encontrado em {silver_dir.resolve()}.\n"
            "Execute o municipios_viagens.py primeiro."
        )
        return

    log.info(f"{len(arquivos)} arquivo(s) encontrado(s) na camada silver.")
    gold_dir.mkdir(parents=True, exist_ok=True)

    total_novos = 0
    for caminho in arquivos:
        nome    = Path(caminho).name
        destino = gold_dir / nome.replace("viagem_enriquecida_", "viagem_clima_")

        if destino.exists():
            log.info(f"Já processado: {nome} — pulando.")
            continue

        log.info(f"Processando: {nome}")
        try:
            df = pd.read_csv(caminho, encoding="utf-8", low_memory=False)
            df = enriquecer_clima(df,destino=destino)
            df.to_csv(destino, index=False, encoding="utf-8")
            log.info(f"  ✓ {len(df):,} linhas salvas em {destino.name}")
            total_novos += 1

        except Exception as e:
            log.error(f"  ✗ Erro ao processar {nome}: {e}", exc_info=True)

    log.info(f"Concluído. {total_novos} arquivo(s) novo(s) gerado(s).")
    log.info(f"Camada gold: {gold_dir.resolve()}")
