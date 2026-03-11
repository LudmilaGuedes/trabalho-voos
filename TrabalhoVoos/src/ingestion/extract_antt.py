from pathlib import Path
from urllib.parse import urljoin
import re

import requests
from bs4 import BeautifulSoup


DATASET_URL = "https://dados.antt.gov.br/dataset/linhas-acordadas-mercosul"
DESTINO = Path("/home/julia/IBMEC/PROJETOSIV/projetocd4/TrabalhoVoos/data/bronze")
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

        if not href_lower.endswith(".csv"):
            continue

        if "2025" not in href_lower:
            continue

        if "linhas-acordadas-mercosul" not in href_lower:
            continue

        url_absoluta = urljoin(DATASET_URL, href)
        nome_arquivo = url_absoluta.split("/")[-1]

        match = re.search(r"-(\d{2})-2025\.csv$", nome_arquivo.lower())
        if not match:
            continue

        mes = int(match.group(1))
        encontrados[mes] = {
            "mes": mes,
            "nome_arquivo": nome_arquivo,
            "url": url_absoluta,
        }

    return [encontrados[mes] for mes in sorted(encontrados)]


def baixar_arquivo(url, destino_arquivo):
    with requests.get(url, stream=True, timeout=TIMEOUT) as response:
        response.raise_for_status()
        with open(destino_arquivo, "wb") as f:
            for chunk in response.iter_content(chunk_size=8192):
                if chunk:
                    f.write(chunk)


def main():
    DESTINO.mkdir(parents=True, exist_ok=True)

    arquivos = listar_csvs_2025()

    if not arquivos:
        print("Nenhum CSV de 2025 encontrado.")
        return

    print(f"{len(arquivos)} arquivo(s) encontrado(s):")
    for item in arquivos:
        print(f"- mês {item['mes']:02d}: {item['nome_arquivo']}")

    for item in arquivos:
        caminho = DESTINO / item["nome_arquivo"]

        if caminho.exists():
            print(f"[já existe] {caminho.name}")
            continue

        print(f"[baixando] {item['nome_arquivo']}")
        baixar_arquivo(item["url"], caminho)
        print(f"[ok] {caminho}")

    print("Concluído.")


if __name__ == "__main__":
    main()