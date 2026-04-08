# cli.py

import argparse
from pathlib import Path

from ingestion.extract_antt import executar_download, ANO_MINIMO


def main():
    parser = argparse.ArgumentParser(
        description="Downloader automático de dados da ANTT."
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
        default="./data",
        help="Pasta de destino dos arquivos.",
    )

    args = parser.parse_args()

    download_dir = Path(args.output)

    executar_download(
        download_dir=download_dir,
        ano_minimo=args.ano
    )


if __name__ == "__main__":
    main()