"""
main.py
=======
Pipeline de ingestão de dados.
Executa o download dos dados da ANTT (ônibus) e o enriquecimento
climático dos voos (Visual Crossing API).

Uso:
  python -m ingestion.main
"""

from pathlib import Path
from ingestion.extract_antt import executar_download
from ingestion.wether_enrich import processar_todos_os_arquivos

def main():
    print("Iniciando pipeline de ingestão\n")

    BASE_DIR      = Path(__file__).resolve().parent.parent.parent
    CAMINHO_BRONZE = BASE_DIR / "data" / "bronze"
    CAMINHO_SILVER = BASE_DIR / "data" / "silver"
    CAMINHO_GOLD   = BASE_DIR / "data" / "gold"

    try:
        # Ônibus — download dos CSVs da ANTT
        print("Baixando dados de viagens regulares (ANTT)...")
        executar_download(download_dir=CAMINHO_BRONZE)

        # Voos — enriquecimento climático via Visual Crossing
        print("\nEnriquecendo voos com dados climáticos...")
        processar_todos_os_arquivos(
            pasta_prata=str(CAMINHO_SILVER),
            pasta_ouro=str(CAMINHO_GOLD),
        )

        print("\n✓ Pipeline de ingestão finalizado com sucesso!")

    except Exception as e:
        print(f"\n✗ Erro na ingestão: {e}")


if __name__ == "__main__":
    main()