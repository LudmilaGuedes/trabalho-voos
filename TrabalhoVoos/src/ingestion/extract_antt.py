from pathlib import Path
from urllib.parse import urljoin
import re

import requests
from bs4 import BeautifulSoup


DATASET_URL = "https://dados.antt.gov.br/dataset/monitriip-servico-regular-viagens"
DESTINO = Path("/home/julia/IBMEC/PROJETOSIV/projetocd4/TrabalhoVoos/data/bronze")
TIMEOUT = 60
ANO_FILTRO = 2024  #none para baixar tudo

HEADERS = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) Python requests downloader"
}

MESES_PT = {
    "jan": 1,
    "fev": 2,
    "mar": 3,
    "abr": 4,
    "mai": 5,
    "jun": 6,
    "jul": 7,
    "ago": 8,
    "set": 9,
    "out": 10,
    "nov": 11,
    "dez": 12,
}


def extrair_mes_ano(texto: str):
    texto = texto.strip().lower()

    # tenta padrão tipo "Jan24", "Fev20", etc.
    match = re.search(r"\b(jan|fev|mar|abr|mai|jun|jul|ago|set|out|nov|dez)(\d{2})\b", texto)
    if match:
        mes = MESES_PT[match.group(1)]
        ano = 2000 + int(match.group(2))
        return mes, ano

    # tenta padrão de nome de arquivo: viagem_regular_01_2024.csv
    match = re.search(r"viagem_regular_(\d{2})_(\d{4})\.csv", texto)
    if match:
        mes = int(match.group(1))
        ano = int(match.group(2))
        return mes, ano

    return None, None


def listar_recursos_csv(ano_filtro=None):
    response = requests.get(DATASET_URL, headers=HEADERS, timeout=TIMEOUT)
    response.raise_for_status()

    soup = BeautifulSoup(response.text, "html.parser")
    links = soup.find_all("a", href=True)

    recursos = {}

    for link in links:
        texto_link = " ".join(link.get_text(" ", strip=True).split())
        href = link["href"].strip()

        if "Viagens do Serviço Regular" not in texto_link:
            continue

        if "CSV" not in texto_link.upper():
            continue

        # ignora o dicionário e outros recursos
        if "Dicionário" in texto_link:
            continue

        url_info = urljoin(DATASET_URL, href)

        # entra na página do recurso para pegar a URL final de download
        r = requests.get(url_info, headers=HEADERS, timeout=TIMEOUT)
        r.raise_for_status()
        soup_recurso = BeautifulSoup(r.text, "html.parser")

        download_url = None

        # primeiro tenta capturar a linha "URL:" da página do recurso
        texto_recurso = soup_recurso.get_text("\n", strip=True)
        match_download = re.search(
            r"https://dados\.antt\.gov\.br/[^\s]+/download/[^\s]+\.csv",
            texto_recurso,
            flags=re.IGNORECASE,
        )
        if match_download:
            download_url = match_download.group(0)

        # fallback: procura links .csv
        if not download_url:
            for a in soup_recurso.find_all("a", href=True):
                href2 = a["href"].strip()
                if href2.lower().endswith(".csv") or "/download/" in href2.lower():
                    download_url = urljoin(url_info, href2)
                    break

        if not download_url:
            print(f"[ignorado] não foi possível achar download para: {texto_link}")
            continue

        nome_arquivo = download_url.split("/")[-1]
        mes, ano = extrair_mes_ano(texto_link)

        if ano is None or mes is None:
            mes, ano = extrair_mes_ano(nome_arquivo)

        if ano is None or mes is None:
            print(f"[ignorado] não foi possível identificar mês/ano: {texto_link}")
            continue

        if ano_filtro is not None and ano != ano_filtro:
            continue

        chave = (ano, mes)
        recursos[chave] = {
            "ano": ano,
            "mes": mes,
            "titulo": texto_link,
            "nome_arquivo": nome_arquivo,
            "url_info": url_info,
            "url_download": download_url,
        }

    return [recursos[chave] for chave in sorted(recursos)]


def baixar_arquivo(url, destino_arquivo: Path):
    with requests.get(url, headers=HEADERS, stream=True, timeout=TIMEOUT) as response:
        response.raise_for_status()
        with open(destino_arquivo, "wb") as f:
            for chunk in response.iter_content(chunk_size=1024 * 1024):
                if chunk:
                    f.write(chunk)


def main():
    DESTINO.mkdir(parents=True, exist_ok=True)
<<<<<<< Updated upstream

    arquivos = listar_recursos_csv(ano_filtro=ANO_FILTRO)

    if not arquivos:
        msg = "Nenhum CSV encontrado."
        if ANO_FILTRO is not None:
            msg = f"Nenhum CSV encontrado para {ANO_FILTRO}."
        print(msg)
        return

    print(f"{len(arquivos)} arquivo(s) encontrado(s):")
    for item in arquivos:
        print(f"- {item['ano']}-{item['mes']:02d}: {item['nome_arquivo']}")

    for item in arquivos:
        caminho = DESTINO / item["nome_arquivo"]

        if caminho.exists():
            print(f"[já existe] {caminho.name}")
            continue

        print(f"[baixando] {item['ano']}-{item['mes']:02d} -> {item['nome_arquivo']}")
        baixar_arquivo(item["url_download"], caminho)
        print(f"[ok] {caminho}")

    print("Concluído.")


=======
    arquivos = listar_csvs_2025()
    if not arquivos:
        raise RuntimeError("Nenhum CSV de 2025 foi encontrado na página do dataset.")
    print(f"{len(arquivos)} arquivo(s) encontrado(s):")
    for nome, url in arquivos.items():
        print(f" - {nome}")
        print(f"   {url}")
    for nome, url in arquivos.items():
        caminho_saida = DESTINO / nome
        print(f"\nBaixando {nome}...")
        baixar_arquivo(url, caminho_saida)
        print(f"Salvo em: {caminho_saida}")
    print("\nDownload concluído.")
>>>>>>> Stashed changes
if __name__ == "__main__":
    main()