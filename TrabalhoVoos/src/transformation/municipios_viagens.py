"""
====================
municipios_viagens.py
Enriquece os CSVs de viagens da ANTT (camada bronze) com o município
de destino de cada viagem, usando as coordenadas lat/long que representam
o PONTO DE FIM da viagem.

O município é determinado pelo vizinho mais próximo via KD-Tree,
usando distância Haversine como métrica.

Saída (camada silver/):
  Mesmo CSV com 3 colunas adicionadas:
    - municipio_destino  : nome do município mais próximo ao ponto de fim
    - uf_destino         : sigla do estado
    - dist_municipio_km  : distância em km entre o ponto GPS e o centroide do município

Dependências:
  pip install pandas numpy scipy
"""

import glob
import logging
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

# ── Configurações ─────────────────────────────────────────────────────────────

BRONZE_DIR = Path(__file__).resolve().parent.parent.parent / "data" / "bronze"
SILVER_DIR = Path(__file__).resolve().parent.parent.parent / "data" / "silver"
URL_GEO          = "https://raw.githubusercontent.com/kelvins/Municipios-Brasileiros/main/csv/municipios.csv"
DISTANCIA_MAX_KM = 150.0   # acima disso, considera coordenada inválida (GPS ruim)
RAIO_TERRA_KM    = 6371.0

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
log = logging.getLogger("enrich_municipios")


# ── Municípios e KD-Tree ──────────────────────────────────────────────────────

def carregar_municipios() -> pd.DataFrame:
    log.info("Carregando dataset de municípios...")
    df = pd.read_csv(URL_GEO)
    df.columns = df.columns.str.lower().str.strip()

    # De-para codigo_uf → sigla
    uf_map = {
        11: "RO", 12: "AC", 13: "AM", 14: "RR", 15: "PA",
        16: "AP", 17: "TO", 21: "MA", 22: "PI", 23: "CE",
        24: "RN", 25: "PB", 26: "PE", 27: "AL", 28: "SE",
        29: "BA", 31: "MG", 32: "ES", 33: "RJ", 35: "SP",
        41: "PR", 42: "SC", 43: "RS", 50: "MS", 51: "MT",
        52: "GO", 53: "DF",
    }
    df["uf"] = df["codigo_uf"].map(uf_map)

    df = df[["codigo_ibge", "nome", "latitude", "longitude", "uf"]].copy()
    df = df.dropna(subset=["latitude", "longitude"]).reset_index(drop=True)
    df = df.rename(columns={"nome": "nome_municipio"})

    log.info(f"  {len(df)} municípios carregados.")
    return df


def construir_kdtree(df_mun: pd.DataFrame) -> cKDTree:
    """
    Constrói KD-Tree com coordenadas em radianos.
    A distância retornada pelo query é em radianos — multiplicar por RAIO_TERRA_KM
    dá a distância em km (aproximação válida para distâncias curtas).
    """
    coords_rad = np.radians(df_mun[["latitude", "longitude"]].values)
    return cKDTree(coords_rad)


# ── Resolução de municípios via KD-Tree ───────────────────────────────────────
def resolver_municipios(
    lats,
    lons,
    df_mun: pd.DataFrame,
    tree: cKDTree,
) -> pd.DataFrame:

    def para_float(s):
        if not isinstance(s, np.ndarray) or s.dtype == object:
            s = pd.to_numeric(
                pd.Series(s, dtype=str).str.replace(",", ".", regex=False),
                errors="coerce",
            ).values
        return s.astype(np.float64)

    lats = para_float(lats)
    lons = para_float(lons)

    # diagnóstico — remover depois que funcionar
    nan_lats = np.isnan(lats).sum()
    nan_lons = np.isnan(lons).sum()
    if nan_lats > 0 or nan_lons > 0:
        log.warning(f"  NaN após conversão: {nan_lats} lats, {nan_lons} lons")
    else:
        log.info(f"  Conversão OK — amostra: lat={lats[:3]}, lon={lons[:3]}")

    coords_rad = np.radians(np.column_stack([lats, lons]))
    dist_rad, indices = tree.query(coords_rad, k=1, workers=-1) 
    #-1 quantas threads paralelas serão usadas para executar a busca do vizinho mais próximo: 
# -1 é = use todos os núcleos de CPU disponíveis na máquina

    dist_km = dist_rad * RAIO_TERRA_KM

    municipios = df_mun.iloc[indices][["nome_municipio", "uf"]].reset_index(drop=True)
    municipios.columns = ["municipio_destino", "uf_destino"]
    municipios["dist_municipio_km"] = np.round(dist_km, 2)

    invalidos = dist_km > DISTANCIA_MAX_KM
    if invalidos.sum() > 0:
        log.warning(
            f"  {invalidos.sum()} registros com coordenadas a >{DISTANCIA_MAX_KM} km "
            "de qualquer município — provavelmente GPS inválido. Serão marcados como NaN."
        )
        municipios.loc[invalidos, ["municipio_destino", "uf_destino", "dist_municipio_km"]] = np.nan

    return municipios


# ── Limpeza das coordenadas ───────────────────────────────────────────────────
def limpar_coordenadas(df: pd.DataFrame) -> pd.DataFrame:
    """
    Normaliza os nomes das colunas e converte lat/long para float.
    Lida com vírgula como separador decimal e variações de nome de coluna.
    """
    # Normaliza todos os nomes de coluna: minúsculo + sem espaços
    df.columns = df.columns.str.lower().str.strip()

    # Mapeia possíveis variações de nome para o padrão esperado
    renomear = {}
    for col in df.columns:
        if col in ("lat", "latitude", "lat_fim", "latitude_fim", "latitude_destino"):
            renomear[col] = "latitude"
        elif col in ("lon", "long", "longitude", "lon_fim", "longitude_fim", "longitude_destino"):
            renomear[col] = "longitude"
    df = df.rename(columns=renomear)

    for col in ["latitude", "longitude"]:
        if col not in df.columns:
            log.warning(f"Coluna '{col}' não encontrada. Colunas disponíveis: {list(df.columns)}")
            df[col] = np.nan
            continue

        if df[col].dtype == object:
            df[col] = (
                df[col]
                .str.strip()
                .str.replace(",", ".", regex=False)
                .pipe(pd.to_numeric, errors="coerce")  # NaN em vez de explodir
            )

    return df
# ── Enriquecimento de um arquivo ──────────────────────────────────────────────

def enriquecer(df: pd.DataFrame, df_mun: pd.DataFrame, tree: cKDTree) -> pd.DataFrame:
    """
    Adiciona municipio_destino, uf_destino e dist_municipio_km ao DataFrame.
    A lat/long representa o ponto de FIM da viagem.
    """
    df = limpar_coordenadas(df.copy())

    mask_valida  = df["latitude"].notna() & df["longitude"].notna()
    df_valido    = df[mask_valida].copy()
    df_invalido  = df[~mask_valida].copy()

    log.info(f"  Resolvendo municípios para {len(df_valido):,} registros...")

    resultado = resolver_municipios(
        df_valido["latitude"].values,
        df_valido["longitude"].values,
        df_mun,
        tree,
    )

    df_valido["municipio_destino"] = resultado["municipio_destino"].values
    df_valido["uf_destino"]        = resultado["uf_destino"].values
    df_valido["dist_municipio_km"] = resultado["dist_municipio_km"].values

    # Registros sem coordenada ficam com NaN nas novas colunas
    df_invalido["municipio_destino"] = np.nan
    df_invalido["uf_destino"]        = np.nan
    df_invalido["dist_municipio_km"] = np.nan

    df_final = (
        pd.concat([df_valido, df_invalido], ignore_index=True)
        .sort_values("codigo_viagem")
        .reset_index(drop=True)
    )

    return df_final

## Separador dos arquivos csv

def detectar_separador(caminho: str) -> str:
    """Lê as primeiras linhas do arquivo para detectar o separador."""
    with open(caminho, encoding="latin1") as f:
        amostra = f.read(4096)
    return ";" if amostra.count(";") > amostra.count(",") else ","


def ler_csv(caminho: str) -> pd.DataFrame:
    """Lê o CSV detectando automaticamente o separador."""
    sep = detectar_separador(caminho)
    log.info(f"  Separador detectado: '{sep}'")
    return pd.read_csv(
        caminho,
        encoding="latin1",
        sep=sep,
        on_bad_lines="skip",
        low_memory=False,
    )

# ── Processamento em lote ─────────────────────────────────────────────────────
def processar_todos(bronze_dir: Path = BRONZE_DIR, silver_dir: Path = SILVER_DIR):
    arquivos = sorted(glob.glob(str(bronze_dir / "viagem_regular_*.csv")))

    if not arquivos:
        log.error(
            f"Nenhum arquivo encontrado em {bronze_dir.resolve()}.\n"
            "Execute o extract_antt.py primeiro."
        )
        return

    log.info(f"{len(arquivos)} arquivo(s) encontrado(s) na camada bronze.")

    df_mun = carregar_municipios()
    tree   = construir_kdtree(df_mun)

    silver_dir.mkdir(parents=True, exist_ok=True)

    total_novos = 0
    for caminho in arquivos:
        nome    = Path(caminho).name
        destino = silver_dir / nome.replace("viagem_regular_", "viagem_enriquecida_")

        if destino.exists():
            log.info(f"Já processado: {nome} — pulando.")
            continue

        log.info(f"Processando: {nome}")
        try:
            df = ler_csv(caminho)  # ← substitui o bloco duplo de leitura

            df = enriquecer(df, df_mun, tree)
            df.to_csv(destino, index=False, encoding="utf-8")

            log.info(f"  ✓ {len(df):,} linhas salvas em {destino.name}")
            total_novos += 1

        except Exception as e:
            log.error(f"  ✗ Erro ao processar {nome}: {e}", exc_info=True)

    log.info(f"Concluído. {total_novos} arquivo(s) novo(s) gerado(s).")
    log.info(f"Camada silver: {silver_dir.resolve()}")


