import pandas as pd
import os
from pathlib import Path

def analisar_dados_acn():
    print("="*50)
    print(" 🔎 INVESTIGAÇÃO DE DADOS: COMPANHIA ACN")
    print("="*50)

    # 1. Ajuste de Caminhos
    DIRETORIO_ATUAL = Path(__file__).resolve()
    DIRETORIO_RAIZ = DIRETORIO_ATUAL.parent.parent.parent
    
    CAMINHO_ARQUIVO = DIRETORIO_RAIZ / "data" / "silver" / "voos_atrasados_final_ACN.csv"

    # 2. Carregar o arquivo
    if not os.path.exists(CAMINHO_ARQUIVO):
        print(f"❌ Erro: O arquivo não foi encontrado em:\n{CAMINHO_ARQUIVO}")
        return

    print("Carregando arquivo...\n")
    df = pd.read_csv(CAMINHO_ARQUIVO, sep=';', encoding='utf-8')

    # 3. Fazer as contagens
    total_voos = len(df)
    
    # Voos que saíram adiantados ou exatamente no horário (transformamos em 0)
    voos_pontuais = len(df[df['Atraso_Saida_Minutos'] == 0])
    
    # Voos que atrasaram um pouquinho (o que antes era jogado fora)
    voos_atraso_leve = len(df[(df['Atraso_Saida_Minutos'] > 0) & (df['Atraso_Saida_Minutos'] <= 60)])
    
    # Voos que atrasaram muito (a sua regra antiga do projeto)
    voos_atraso_grave = len(df[df['Atraso_Saida_Minutos'] > 60])

    voos_novos_adicionados = voos_pontuais + voos_atraso_leve

    # 4. Mostrar Resultados
    print(f"📊 RESUMO DA BASE 'ACN':")
    print(f"Total de voos na tabela: {total_voos}")
    print("-" * 50)
    print(f"🟢 Voos Pontuais (0 min)           : {voos_pontuais}")
    print(f"🟡 Atrasos Leves (1 a 60 min)      : {voos_atraso_leve}")
    print(f"🔴 Atrasos Graves (> 60 min)       : {voos_atraso_grave} (Estes eram os únicos que você tinha antes!)")
    print("-" * 50)
    
    # Cálculo de porcentagem para você ter noção do impacto
    porcentagem_novos = (voos_novos_adicionados / total_voos) * 100
    print(f"📈 IMPACTO DA MUDANÇA:")
    print(f"Você adicionou {voos_novos_adicionados} voos 'novos' ao modelo.")
    print(f"Isso representa {porcentagem_novos:.1f}% da base atual da ACN!\n")

if __name__ == "__main__":
    analisar_dados_acn()