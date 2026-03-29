"""
ANTT Monitriip - Downloader de Viagens Regulares
=================================================
Faz scraping do portal de dados abertos da ANTT e baixa automaticamente
os arquivos CSV de viagens regulares a partir de 2024.

Modos de uso:
  python antt_downloader.py               # Baixa todos os arquivos de 2024+
  python antt_downloader.py --monitor     # Fica monitorando e baixa novos arquivos
  python antt_downloader.py --ano 2024    # Baixa apenas arquivos de um ano específico

Dependências:
  pip install requests beautifulsoup4 schedule
"""

import os
import re
import time
import argparse
import hashlib
import json
import logging
from datetime import datetime
from pathlib import Path

import requests
from bs4 import BeautifulSoup


# ── Configurações ─────────────────────────────────────────────────────────────

BASE_URL = "https://dados.antt.gov.br/dataset/monitriip-servico-regular-viagens"
DOWNLOAD_DIR = Path("/home/julia/IBMEC/PROJETOSIV/projetocd4/TrabalhoVoos/data/bronze")
STATE_FILE = Path("./antt_state.json")   # rastreia arquivos já baixados
ANO_MINIMO = 2024                        # filtro: apenas arquivos a partir deste ano
CHECK_INTERVAL_MINUTES = 60             # intervalo de verificação no modo --monitor

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
log = logging.getLogger("antt_downloader")

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (compatible; ANTT-Downloader/1.0; "
        "+https://github.com/seu-usuario/antt-downloader)"
    )
}

# ── Utilitários ───────────────────────────────────────────────────────────────

def carregar_estado() -> dict:
    """Carrega o registro de arquivos já baixados."""
    if STATE_FILE.exists():
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}


def salvar_estado(estado: dict):
    """Persiste o registro de arquivos baixados."""
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(estado, f, indent=2, ensure_ascii=False)


def sha256_arquivo(caminho: Path) -> str:
    """Calcula o hash SHA-256 de um arquivo para verificar integridade."""
    h = hashlib.sha256()
    with open(caminho, "rb") as f:
        for bloco in iter(lambda: f.read(65536), b""):
            h.update(bloco)
    return h.hexdigest()


def extrair_ano_mes(nome_arquivo: str):
    """
    Extrai (ano, mes) do nome do arquivo.
    Exemplo: 'viagem_regular_12_2024.csv' → (2024, 12)
    Retorna (None, None) se não conseguir extrair.
    """
    match = re.search(r"viagem_regular_(\d{2})_(\d{4})", nome_arquivo)
    if match:
        mes = int(match.group(1))
        ano = int(match.group(2))
        return ano, mes
    return None, None


# ── Scraping ──────────────────────────────────────────────────────────────────

def buscar_links_csv(ano_minimo: int = ANO_MINIMO) -> list[dict]:
    """
    Acessa a página da ANTT e extrai todos os links de download de CSV
    cujo ano seja >= ano_minimo.

    Retorna lista de dicts:
      { "titulo": "Jan24 - ...", "url": "https://...", "nome_arquivo": "viagem_regular_01_2024.csv" }
    """
    log.info("Acessando página da ANTT...")
    try:
        resp = requests.get(BASE_URL, headers=HEADERS, timeout=30)
        resp.raise_for_status()
    except requests.RequestException as e:
        log.error(f"Erro ao acessar a página: {e}")
        return []

    soup = BeautifulSoup(resp.text, "html.parser")
    arquivos = []

    # Cada recurso CSV aparece como um <li> com link de "Baixar"
    for link in soup.find_all("a", href=True):
        href = link["href"]
        # Links de download seguem o padrão /download/viagem_regular_MM_YYYY.csv
        if "/download/viagem_regular_" in href and href.endswith(".csv"):
            nome_arquivo = href.split("/download/")[-1]
            ano, mes = extrair_ano_mes(nome_arquivo)

            if ano is None or ano < ano_minimo:
                continue

            url_completa = href if href.startswith("http") else f"https://dados.antt.gov.br{href}"

            arquivos.append({
                "titulo": link.get_text(strip=True) or nome_arquivo,
                "url": url_completa,
                "nome_arquivo": nome_arquivo,
                "ano": ano,
                "mes": mes,
            })

    # Remove duplicatas (mesmo arquivo pode aparecer em múltiplos links)
    vistos = set()
    unicos = []
    for a in arquivos:
        if a["nome_arquivo"] not in vistos:
            vistos.add(a["nome_arquivo"])
            unicos.append(a)

    # Ordena cronologicamente
    unicos.sort(key=lambda x: (x["ano"], x["mes"]))
    log.info(f"Encontrados {len(unicos)} arquivos a partir de {ano_minimo}.")
    return unicos


# ── Download ──────────────────────────────────────────────────────────────────

def baixar_arquivo(info: dict, estado: dict) -> bool:
    """
    Baixa um arquivo CSV se ainda não foi baixado.
    Retorna True se o download foi realizado, False se já existia.
    """
    nome = info["nome_arquivo"]
    destino = DOWNLOAD_DIR / nome

    # Verifica se já foi baixado anteriormente
    if nome in estado and destino.exists():
        log.debug(f"Já baixado: {nome} — pulando.")
        return False

    log.info(f"Baixando: {nome}  ({info['url']})")
    try:
        with requests.get(info["url"], headers=HEADERS, stream=True, timeout=120) as r:
            r.raise_for_status()
            total = int(r.headers.get("Content-Length", 0))
            baixado = 0
            DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)

            with open(destino, "wb") as f:
                for chunk in r.iter_content(chunk_size=131072):  # 128 KB
                    f.write(chunk)
                    baixado += len(chunk)

            tamanho_mb = baixado / 1_048_576
            log.info(f"  ✓ {nome} — {tamanho_mb:.1f} MB")

        # Registra no estado
        estado[nome] = {
            "url": info["url"],
            "baixado_em": datetime.now().isoformat(),
            "tamanho_bytes": baixado,
            "sha256": sha256_arquivo(destino),
            "ano": info["ano"],
            "mes": info["mes"],
        }
        salvar_estado(estado)
        return True

    except requests.RequestException as e:
        log.error(f"  ✗ Erro ao baixar {nome}: {e}")
        if destino.exists():
            destino.unlink()  # remove arquivo incompleto
        return False


# ── Fluxos principais ─────────────────────────────────────────────────────────

def executar_download(ano_minimo: int = ANO_MINIMO):
    """Baixa todos os arquivos disponíveis a partir do ano_minimo."""
    estado = carregar_estado()
    arquivos = buscar_links_csv(ano_minimo)

    if not arquivos:
        log.warning("Nenhum arquivo encontrado.")
        return

    novos = 0
    for info in arquivos:
        if baixar_arquivo(info, estado):
            novos += 1

    log.info(f"Concluído. {novos} arquivo(s) novo(s) baixado(s).")
    log.info(f"Arquivos salvos em: {DOWNLOAD_DIR.resolve()}")


# ── CLI ───────────────────────────────────────────────────────────────────────
def main():
    global DOWNLOAD_DIR, ANO_MINIMO

    parser = argparse.ArgumentParser(
        description="Downloader automático de dados de viagens regulares da ANTT."
    )
    parser.add_argument(
        "--ano",
        type=int,
        default=ANO_MINIMO,
        help=f"Ano mínimo para download (padrão: {ANO_MINIMO}).",
    )
    parser.add_argument(
        "--output",
        type=str,
        default=str(DOWNLOAD_DIR),
        help=f"Pasta de destino dos arquivos (padrão: {DOWNLOAD_DIR}).",
    )

    args = parser.parse_args()

    DOWNLOAD_DIR = Path(args.output)
    ANO_MINIMO = args.ano

    executar_download(args.ano)


if __name__ == "__main__":
    main()

