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
        default="./data/bronze",
        help="Pasta de destino dos arquivos (padrão: ./data/bronze).",
    )
    args = parser.parse_args()

    executar_download(
        ano_minimo=args.ano,
        download_dir=Path(args.output),
    )


if __name__ == "__main__":
    main()