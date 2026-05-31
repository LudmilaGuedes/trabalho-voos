import sys
from pathlib import Path

# ==========================================
# 0. CONFIGURAÇÃO DE CAMINHOS
# ==========================================

BASE_DIR = Path(__file__).resolve().parent.parent
SRC_DIR = BASE_DIR / "src"
sys.path.append(str(SRC_DIR))

CAMINHO_BRONZE = BASE_DIR / "data" / "bronze"
CAMINHO_SILVER = BASE_DIR / "data" / "silver"
CAMINHO_GOLD = BASE_DIR / "data" / "gold"

# ==========================================
# IMPORTAÇÕES DOS MÓDULOS
# ==========================================
# 1. Ingestion
from ingestion.extract_antt import executar_download
from ingestion.wether_enrich import processar_todos_os_arquivos

# 2. Transformation
from transformation.clean_aerodromos import clean_airports_data
from transformation.clean_voos import clean_flights_data

# Ônibus
from transformation.municipios_viagens import processar_todos as processar_municipios
from transformation.clima_viagens_onibus import processar_todos as processar_clima_onibus

# 3. Machine Learning (Novos Módulos)
# Assumindo que você salvou eles na pasta 'transformation' conforme sua imagem
from transformation.treinar_modelo_voos import treinar_modelo as treinar_ml_voos
from transformation.treinar_modelo_onibus import treinar_modelo as treinar_ml_onibus
from transformation.testar_modelo_onibus import main as avaliar_ml_onibus

# 4. Analytics
from analytics.analise_viagens_voos import analise_visual_voos
from analytics.analise_viagens_onibus import processar_todos as analisar_onibus
from analytics.analise_viagens_onibus import analise_visual_onibus

def rodar_pipeline_completo():
    print("="*60)
    print(" INICIANDO PIPELINE DE DADOS E IA COMPLETO")
    print("="*60)

    try:
        # ---------------------------------------------------------
        # FASE 1: INGESTÃO (EXTRAÇÃO PARA BRONZE)
        # ---------------------------------------------------------
        print("\n[FASE 1] INGESTÃO DE DADOS...")
        
        print("-> Baixando dados da ANTT (Ônibus)...")
        executar_download(download_dir=CAMINHO_BRONZE)
        
        print("-> Buscando clima para Voos (API Visual Crossing)...")
        processar_todos_os_arquivos(pasta_prata=str(CAMINHO_SILVER), pasta_ouro=str(CAMINHO_GOLD))
        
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

        # Caso tenha essa função definida em algum outro lugar do seu código
        # print("-> Classificando Atrasos Finais...")
        # construir_tabela_dashboard(str(CAMINHO_SILVER), str(CAMINHO_GOLD))

        # ---------------------------------------------------------
        # FASE 3: MACHINE LEARNING (TREINAMENTO E AVALIAÇÃO)
        # ---------------------------------------------------------
        print("\n[FASE 3] MACHINE LEARNING (CRIANDO OS CÉREBROS)...")
        
        print("-> Treinando Modelo de Voos...")
        treinar_ml_voos()
        
        print("\n-> Treinando Modelo de Ônibus...")
        treinar_ml_onibus()
        
        print("\n-> Avaliando Precisão do Modelo de Ônibus...")
        avaliar_ml_onibus()

        # ---------------------------------------------------------
        # FASE 4: ANALYTICS (DASHBOARDS)
        # ---------------------------------------------------------
        print("\n[FASE 4] ANALYTICS E VISUALIZAÇÕES...")
        print("-> Analisando dados de Ônibus...")
        analisar_onibus()
        analise_visual_onibus()

        print("-> Analisando dados de Voos...")
        analise_visual_voos()

        print("\n" + "="*60)
        print(" PIPELINE FINALIZADO COM SUCESSO! DADOS E MODELOS PRONTOS NA GOLD.")
        print("="*60)

    except Exception as e:
        print("\n" + "="*60)
        print(f" ERRO FATAL NO PIPELINE: {e}")
        print("="*60)

if __name__ == "__main__":
    rodar_pipeline_completo()