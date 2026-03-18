###https://servicodados.ibge.gov.br/api/docs/localidades
#DATASET_URL = "https://dados.antt.gov.br/dataset/monitriip-bilhetes-de-passagem"
from pathlib import Path
from urllib.parse import urljoin
import re
import requests
from bs4 import BeautifulSoup


DATASET_URL = "https://dados.antt.gov.br/dataset/monitriip-bilhetes-de-passagem"
DESTINO = Path("/home/julia/IBMEC/PROJETOSIV/projetocd4/TrabalhoVoos/data/bronze/bilhetes_passagem")
TIMEOUT = 60

def listar_csvs_2025():
    response = requests.get(DATASET_URL, timeout=TIMEOUT)
    response.raise_for_status()
    soup = BeautifulSoup(response.text, "html.parser")
    links = soup.find_all("a", href=True)
    encontrados = {}

    for link in links:
        href = link["href"].strip()
        href_lower = href.lower()
        # Queremos links de download dos csvs de 2025
        if ".csv" not in href_lower:
            continue
        if "2025" not in href_lower:
            continue
        if "venda_passagem_" not in href_lower:
            continue
        url_absoluta = urljoin(DATASET_URL, href)
        # extrai nome do arquivo no padrão venda_passagem_MM_2025.csv
        match = re.search(r"(venda_passagem_\d{2}_2025\.csv)", url_absoluta, re.IGNORECASE)
        if not match:
            continue
        nome_arquivo = match.group(1)
        # deduplica
        encontrados[nome_arquivo] = url_absoluta

    return dict(sorted(encontrados.items()))

def baixar_arquivo(url, destino_arquivo):
    with requests.get(url, stream=True, timeout=TIMEOUT) as response:
        response.raise_for_status()

        with open(destino_arquivo, "wb") as f:
            for chunk in response.iter_content(chunk_size=1024 * 1024):
                if chunk:
                    f.write(chunk)
def main():
    DESTINO.mkdir(parents=True, exist_ok=True)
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
if __name__ == "__main__":
    main()

