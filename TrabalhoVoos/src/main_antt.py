import argparse
from pathlib import Path
from ingestion.extract_antt import executar_download, ANO_MINIMO
from transformation.clima_viagens_onibus import processar_todos as enriquecer_clima
from transformation.plot_atrasos import gerar_graficos
from transformation.municipios_viagens import processar_todos as enriquecer_municipios
from analytics.analise_viagens_onibus import processar_todos as analisar_atrasos



def main():
    parser = argparse.ArgumentParser(
        description="Pipeline de dados da ANTT."
    )
    subparsers = parser.add_subparsers(dest="comando", required=True)

    # ── download ───────────────────────────────────────────────────────────
    p_download = subparsers.add_parser(
        "download",
        help="Baixa os CSVs de viagens regulares da ANTT (bronze).",
    )
    p_download.add_argument("--ano", type=int, default=ANO_MINIMO,
        help=f"Ano mínimo para download (padrão: {ANO_MINIMO}).")
    p_download.add_argument("--output", type=str, default="./data/bronze",
        help="Pasta de destino dos arquivos (padrão: ./data/bronze).")

    # ── enrich ─────────────────────────────────────────────────────────────
    p_enrich = subparsers.add_parser(
        "enrich",
        help="Enriquece os CSVs da camada bronze com município de destino (silver).",
    )
    p_enrich.add_argument("--bronze", type=str, default="./data/bronze",
        help="Pasta com os CSVs brutos (padrão: ./data/bronze).")
    p_enrich.add_argument("--silver", type=str, default="./data/silver",
        help="Pasta de saída dos CSVs enriquecidos (padrão: ./data/silver).")

    # ── clima ──────────────────────────────────────────────────────────────
    p_clima = subparsers.add_parser(
    "clima",
    help="Enriquece os CSVs da camada silver com dados climáticos (gold).",
    )
    p_clima.add_argument("--silver", type=str, default="/home/julia/IBMEC/PROJETOSIV/projetocd4/TrabalhoVoos/data/silver",
        help="Pasta com os CSVs enriquecidos (padrão: ./data/silver).")
    p_clima.add_argument("--gold", type=str, default="/home/julia/IBMEC/PROJETOSIV/projetocd4/TrabalhoVoos/data/gold",
        help="Pasta de saída dos CSVs com clima (padrão: ./data/gold).")

    # ── atrasos ────────────────────────────────────────────────────────────
    p_atrasos = subparsers.add_parser(
        "atrasos",
        help="Calcula atrasos e classifica motivos (analytics).",
    )
    p_atrasos.add_argument("--gold", type=str, default="./data/gold",
        help="Pasta com os CSVs com clima (padrão: ./data/gold).")
    p_atrasos.add_argument("--analytics", type=str, default="./data/gold/analytics",
        help="Pasta de saída do CSV consolidado (padrão: ./data/gold/analytics).")


# ── graficos ───────────────────────────────────────────────────────────
    p_graficos = subparsers.add_parser(
        "graficos",
        help="Gera gráficos interativos HTML a partir dos dados de atraso (analytics).",
    )
    p_graficos.add_argument(
        "--analytics",
        type=str,
        default="./data/gold/analytics",
        help="Pasta com o CSV de atrasos (padrão: ./data/gold/analytics).",
    )

    # ── parse único no final ───────────────────────────────────────────────
    args = parser.parse_args()

    if args.comando == "download":
        executar_download(ano_minimo=args.ano, download_dir=Path(args.output))
    elif args.comando == "enrich":
        enriquecer_municipios(bronze_dir=Path(args.bronze), silver_dir=Path(args.silver))
    elif args.comando == "clima":
        enriquecer_clima(silver_dir=Path(args.silver), gold_dir=Path(args.gold))
    elif args.comando == "atrasos":
        analisar_atrasos(gold_dir=Path(args.gold), analytics_dir=Path(args.analytics))
    elif args.comando == "graficos":
        gerar_graficos(analytics_dir=Path(args.analytics))

if __name__ == "__main__":
    main()