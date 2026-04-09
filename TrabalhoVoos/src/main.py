import sys
from pathlib import Path

# ==========================================
# 0. CONFIGURAÇÃO DE CAMINHOS
# ==========================================
# Garante que o Python ache as pastas ingestion, transformation e analytics
BASE_DIR = Path(__file__).resolve().parent.parent
SRC_DIR = BASE_DIR / "src"
sys.path.append(str(SRC_DIR))

CAMINHO_BRONZE = BASE_DIR / "data" / "bronze"
CAMINHO_SILVER = BASE_DIR / "data" / "silver"
CAMINHO_GOLD = BASE_DIR / "data" / "gold"

# ==========================================
# IMPORTAÇÕES DOS SEUS MÓDULOS
# ==========================================
# 1. Ingestion
from ingestion.extract_antt import executar_download
from ingestion.wether_enrich import processar_todos_os_arquivos

# 2. Transformation
from transformation.clean_aerodromos import clean_airports_data
from transformation.clean_voos import clean_flights_data
from transformation.municipios_viagens import processar_todos as processar_municipios
from transformation.clima_viagens_onibus import processar_todos as processar_clima_onibus
from transformation.classificar_atraso import construir_tabela_dashboard

# 3. Analytics
from analytics.analise_viagens_onibus import processar_todos as analisar_onibus
from analytics.analise_viagens_voos import analise_voos

def rodar_pipeline_completo():
    print("="*60)
    print(" 🚀 INICIANDO PIPELINE DE DADOS COMPLETO")
    print("="*60)

    try:
        # ---------------------------------------------------------
        # FASE 1: INGESTÃO (EXTRAÇÃO PARA BRONZE)
        # ---------------------------------------------------------
        print("\n[FASE 1] INGESTÃO DE DADOS...")
        
        # Pode deixar a ANTT e o Visual Crossing ligados se quiser que ele baixe:
        print("-> Baixando dados da ANTT (Ônibus)...")
        executar_download(download_dir=CAMINHO_BRONZE)
        
        print("-> Buscando clima para Voos (API Visual Crossing)...")
        processar_todos_os_arquivos(pasta_prata=str(CAMINHO_SILVER), pasta_ouro=str(CAMINHO_GOLD))
        
        # (Não coloque a função baixar_dados_anac() aqui, pois você já fez na mão)
        # ---------------------------------------------------------
        # FASE 2: TRANSFORMAÇÃO (BRONZE -> SILVER -> GOLD)
        # ---------------------------------------------------------
        print("\n[FASE 2] TRANSFORMAÇÃO E LIMPEZA...")
        print("-> Limpando Aeródromos...")
        clean_airports_data(
            str(CAMINHO_BRONZE / "aerodromos.csv"),
            str(CAMINHO_SILVER / "aerodromos_publicos.csv")
        )

        print("-> Limpando Voos...")
        clean_flights_data(
            str(CAMINHO_BRONZE),
            str(CAMINHO_SILVER / "aerodromos_publicos.csv"),
            str(CAMINHO_SILVER)
        )

        print("-> Enriquecendo Ônibus com Municípios...")
        processar_municipios(bronze_dir=CAMINHO_BRONZE, silver_dir=CAMINHO_SILVER)

        print("-> Enriquecendo Ônibus com Clima...")
        processar_clima_onibus(silver_dir=CAMINHO_SILVER, gold_dir=CAMINHO_GOLD)

        print("-> Classificando Atrasos Finais...")
        construir_tabela_dashboard(str(CAMINHO_SILVER), str(CAMINHO_GOLD))

        # ---------------------------------------------------------
        # FASE 3: ANALYTICS (GOLD)
        # ---------------------------------------------------------
        print("\n[FASE 3] ANALYTICS...")
        print("-> Analisando dados de Ônibus...")
        analisar_onibus()

        print("-> Analisando dados de Voos...")
        analise_voos()

        print("\n" + "="*60)
        print(" ✅ PIPELINE FINALIZADO COM SUCESSO! DADOS PRONTOS NA GOLD.")
        print("="*60)

    except Exception as e:
        print("\n" + "="*60)
        print(f" ❌ ERRO FATAL NO PIPELINE: {e}")
        print("="*60)

if __name__ == "__main__":
    rodar_pipeline_completo()