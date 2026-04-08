from pathlib import Path
from transformation.clean_aerodromos import clean_airports_data
from transformation.clean_voos import clean_flights_data
from transformation.municipios_viagens import processar_todos as processar_municipios
from transformation.clima_viagens import processar_todos as processar_clima
from transformation.classificar_atraso import construir_tabela_dashboard
from transformation.rel_onibus_municipios import processar_relacao_onibus

def main():
    print("Iniciando pipeline de transformacao\n")

    try:
        # Caminhos base
        BASE_DIR = Path(__file__).resolve().parent.parent.parent

        CAMINHO_BRONZE = BASE_DIR / "data" / "bronze"
        CAMINHO_SILVER = BASE_DIR / "data" / "silver"
        CAMINHO_GOLD = BASE_DIR / "data" / "gold"

        # Aerodromos 
        print("Limpando aeródromos")
        clean_airports_data(
            str(CAMINHO_BRONZE / "aerodromos.csv"),
            str(CAMINHO_SILVER / "aerodromos_publicos.csv")
        )

        # Voos 
        print("Processando voos")
        clean_flights_data(
            str(CAMINHO_BRONZE),
            str(CAMINHO_SILVER / "aerodromos_publicos.csv"),
            str(CAMINHO_SILVER)
        )

        # Municipios 
        print("Enriquecendo com municípios")
        processar_municipios()

        # Dados de Onibus 
        print("Processando dados de ônibus")
        processar_relacao_onibus()

        # Clima 
        print("Enriquecendo com clima")
        processar_clima()

        # Classificacao final 
        print("Classificando atrasos")
        construir_tabela_dashboard(
            str(CAMINHO_SILVER),
            str(CAMINHO_GOLD)
        )

        print("\n Pipeline de transformação finalizado com sucesso!")

    except Exception as e:
        print(f"\n Erro na transformação: {e}")


if __name__ == "__main__":
    main()