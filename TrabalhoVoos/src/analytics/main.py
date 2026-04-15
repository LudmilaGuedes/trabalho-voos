from analytics.analise_viagens_onibus import processar_todos
from analytics.analise_viagens_onibus import analise_visual_onibus
from analytics.analise_viagens_voos import  analise_visual_voos

def main():
    print("Iniciando pipeline de análises\n")

    try:
        # Análise de ônibus
        print("Analisando dados de ônibus")
        processar_todos()
        analise_visual_onibus()

        # Análise de voos
        print("Analisando dados de voos")
        analise_visual_voos()

        print("\n Análises finalizadas")

    except Exception as e:
        print(f"\n Erro na análise: {e}")


if __name__ == "__main__":
    main()