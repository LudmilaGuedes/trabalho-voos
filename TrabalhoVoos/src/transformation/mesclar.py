import pandas as pd
import os
import glob
from pathlib import Path

def mesclar_dados_todas_empresas():
    print("="*60)
    print(" 🧵 OPERAÇÃO COSTURA EM MASSA: TODAS AS COMPANHIAS")
    print("="*60)

    # 1. Configuração de Caminhos
    DIRETORIO_ATUAL = Path(__file__).resolve()
    DIRETORIO_RAIZ = DIRETORIO_ATUAL.parent.parent.parent 
    PASTA_SILVER = DIRETORIO_RAIZ / "data" / "silver"

    # 2. Encontrar todos os arquivos com clima salvo
    padrao_salvos = os.path.join(str(PASTA_SILVER), "voos_atrasados_salvos_*.csv")
    arquivos_salvos = glob.glob(padrao_salvos)

    if not arquivos_salvos:
        print("❌ Erro: Nenhum arquivo antigo com clima encontrado.")
        print("Certifique-se de que eles estão nomeados como 'voos_atrasados_salvos_CIA.csv'")
        return

    print(f"🔍 Encontrados {len(arquivos_salvos)} arquivo(s) com dados de clima para reaproveitar.\n")

    # Variáveis para o relatório final
    total_geral_voos = 0
    total_geral_recuperados = 0
    total_geral_pendentes = 0

    # 3. Loop de Processamento para cada Companhia
    for caminho_antigo in arquivos_salvos:
        nome_antigo = os.path.basename(caminho_antigo)
        
        # Extrai a sigla da empresa (ex: remove 'voos_atrasados_salvos_' e '.csv' para sobrar só 'ACN')
        empresa = nome_antigo.replace("voos_atrasados_salvos_", "").replace(".csv", "")
        
        caminho_novo = PASTA_SILVER / f"voos_atrasados_{empresa}.csv" 
        caminho_saida = PASTA_SILVER / f"voos_atrasados_final_{empresa}.csv"

        print(f"✈️  Processando Companhia: {empresa}")

        if not os.path.exists(caminho_novo):
            print(f"   ⚠️  Arquivo NOVO base não encontrado ({caminho_novo.name}). Pulando...\n")
            continue

        # Carregamento dos Dados
        df_novo = pd.read_csv(caminho_novo, sep=';', encoding='utf-8')
        df_antigo = pd.read_csv(caminho_antigo, sep=';', encoding='utf-8')

        # Seleção de colunas para o cruzamento
        colunas_chave = ['ICAO Empresa Aérea', 'ICAO Aeródromo Origem', 'Partida Prevista']
        colunas_clima = [
            'Clima_Temperatura_C', 
            'Clima_Precipitacao_mm', 
            'Clima_Vento_kmh', 
            'Clima_Condicao'
        ]

        # Evita erros caso o arquivo antigo tenha colunas duplicadas ou falte alguma
        colunas_presentes = [col for col in colunas_clima if col in df_antigo.columns]
        df_antigo_resumo = df_antigo[colunas_chave + colunas_presentes].drop_duplicates(subset=colunas_chave)

        # Execução do MERGE (A "Costura")
        df_final = pd.merge(df_novo, df_antigo_resumo, on=colunas_chave, how='left')

        # Salvamento do Resultado
        df_final.to_csv(caminho_saida, index=False, sep=';', encoding='utf-8')

        # Estatísticas individuais
        voos_totais = len(df_final)
        voos_recuperados = df_final['Clima_Temperatura_C'].notna().sum() if 'Clima_Temperatura_C' in df_final.columns else 0
        voos_pendentes = voos_totais - voos_recuperados

        print(f"   ✔️  Merge concluído: {voos_recuperados} recuperados | {voos_pendentes} novos pendentes.\n")

        # Soma para o relatório final
        total_geral_voos += voos_totais
        total_geral_recuperados += voos_recuperados
        total_geral_pendentes += voos_pendentes

    # 4. Relatório Final Consolidado
    print("="*60)
    print(f"🏆 RESUMO GERAL DA COSTURA")
    print("="*60)
    print(f"📦 Total de voos nas tabelas     : {total_geral_voos}")
    print(f"♻️  Tokens da API economizados    : {total_geral_recuperados}")
    print(f"☁️  Voos na fila do próximo script: {total_geral_pendentes}")
    print("="*60)
    print("Pronto! Agora você pode rodar o script de buscar clima (wether enrich)!")

if __name__ == "__main__":
    mesclar_dados_todas_empresas()