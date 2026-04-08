import argparse
from pathlib import Path
from ingestion.extract_antt import executar_download, ANO_MINIMO
from transformation.municiops_viagens import processar_todos


def main():
    parser = argparse.ArgumentParser(
        description="Pipeline de dados da ANTT."
    )
    subparsers = parser.add_subparsers(dest="comando", required=True)

    # ── Subcomando: download ───────────────────────────────────────────────
    p_download = subparsers.add_parser(
        "download",
        help="Baixa os CSVs de viagens regulares da ANTT (bronze).",
    )
    p_download.add_argument(
        "--ano",
        type=int,
        default=ANO_MINIMO,
        help=f"Ano mínimo para download (padrão: {ANO_MINIMO}).",
    )
    p_download.add_argument(
        "--output",
        type=str,
        default="./data/bronze",
        help="Pasta de destino dos arquivos (padrão: ./data/bronze).",
    )

    # ── Subcomando: enrich ─────────────────────────────────────────────────
    p_enrich = subparsers.add_parser(
        "enrich",
        help="Enriquece os CSVs da camada bronze com município de destino (silver).",
    )
    p_enrich.add_argument(
        "--bronze",
        type=str,
        default="./data/bronze",
        help="Pasta com os CSVs brutos (padrão: ./data/bronze).",
    )
    p_enrich.add_argument(
        "--silver",
        type=str,
        default="./data/silver",
        help="Pasta de saída dos CSVs enriquecidos (padrão: ./data/silver).",
    )

    args = parser.parse_args()

    if args.comando == "download":
        executar_download(
            ano_minimo=args.ano,
            download_dir=Path(args.output),
        )
    elif args.comando == "enrich":
        processar_todos(
            bronze_dir=Path(args.bronze),
            silver_dir=Path(args.silver),
        )


if __name__ == "__main__":
    main()