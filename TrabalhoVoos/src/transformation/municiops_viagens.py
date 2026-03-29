"""
====================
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

BRONZE_DIR = Path("/home/julia/IBMEC/PROJETOSIV/projetocd4/TrabalhoVoos/data/bronze")
SILVER_DIR = Path("/home/julia/IBMEC/PROJETOSIV/projetocd4/TrabalhoVoos/data/silver")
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
    lats: np.ndarray,
    lons: np.ndarray,
    df_mun: pd.DataFrame,
    tree: cKDTree,
) -> pd.DataFrame:
    """
    Para cada par (lat, lon), encontra o município mais próximo.

    Retorna DataFrame com colunas:
      municipio_destino, uf_destino, dist_municipio_km
    """
    coords_rad = np.radians(np.column_stack([lats, lons]))
    dist_rad, indices = tree.query(coords_rad, k=1, workers=-1)

    dist_km = dist_rad * RAIO_TERRA_KM

    municipios = df_mun.iloc[indices][["nome_municipio", "uf"]].reset_index(drop=True)
    municipios.columns = ["municipio_destino", "uf_destino"]
    municipios["dist_municipio_km"] = np.round(dist_km, 2)

    # Invalida registros com GPS muito distante de qualquer município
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
    O CSV da ANTT usa vírgula como separador decimal nas colunas lat/long.
    Ex: '-16,638671' → -16.638671
    """
    for col in ["latitude", "longitude"]:
        if df[col].dtype == object:
            df[col] = (
                df[col]
                .str.strip()
                .str.replace(",", ".", regex=False)
                .astype(float)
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


# ── Processamento em lote ─────────────────────────────────────────────────────

def processar_todos():
    arquivos = sorted(glob.glob(str(BRONZE_DIR / "viagem_regular_*.csv")))

    if not arquivos:
        log.error(
            f"Nenhum arquivo encontrado em {BRONZE_DIR.resolve()}.\n"
            "Execute o extract_antt.py primeiro."
        )
        return

    log.info(f"{len(arquivos)} arquivo(s) encontrado(s) na camada bronze.")

    # Carrega municípios e constrói a KD-Tree uma única vez para todos os arquivos
    df_mun = carregar_municipios()
    tree   = construir_kdtree(df_mun)

    SILVER_DIR.mkdir(parents=True, exist_ok=True)

    total_novos = 0
    for caminho in arquivos:
        nome    = Path(caminho).name
        destino = SILVER_DIR / nome.replace("viagem_regular_", "viagem_enriquecida_")

        if destino.exists():
            log.info(f"Já processado: {nome} — pulando.")
            continue

        log.info(f"Processando: {nome}")
        try:
            df = pd.read_csv(
                caminho,
                encoding="latin1",
                sep=";",
                on_bad_lines="skip",
                low_memory=False,
            )

            # Fallback: tenta vírgula se só veio 1 coluna (separador diferente)
            if df.shape[1] == 1:
                df = pd.read_csv(
                    caminho,
                    encoding="latin1",
                    sep=",",
                    on_bad_lines="skip",
                    low_memory=False,
                )

            df = enriquecer(df, df_mun, tree)
            df.to_csv(destino, index=False, encoding="utf-8")

            log.info(f"  ✓ {len(df):,} linhas salvas em {destino.name}")
            total_novos += 1

        except Exception as e:
            log.error(f"  ✗ Erro ao processar {nome}: {e}", exc_info=True)

    log.info(f"Concluído. {total_novos} arquivo(s) novo(s) gerado(s).")
    log.info(f"Camada silver: {SILVER_DIR.resolve()}")


# ── Execução ──────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    processar_todos()


