import pandas as pd
import glob
import os
from pathlib import Path

def classificar_motivo_atraso(row):
    """
    Motor de regras de negócio para classificar a causa raiz do atraso
    baseado exclusivamente na triangulação do clima vs tempo.
    """
    precip = row['Clima_Precipitacao_mm']
    vento = row['Clima_Vento_kmh']
    cond = str(row['Clima_Condicao']).lower()

    # Se a API falhou ou não encontrou os dados daquele voo
    if pd.isna(precip) or pd.isna(vento):
        return "Sem Dados de Clima (Não Classificado)"

    # REGRA 1: CLIMA SEVERO (Tempestade, Neve, Chuva Forte ou Ventania)
    if precip >= 5.0 or vento >= 35.0 or "storm" in cond or "snow" in cond:
        return "Clima Adverso Severo"
    
    # REGRA 2: LOGÍSTICA / OPERACIONAL (Tempo Perfeito)
    elif precip == 0.0 and vento < 20.0 and ("clear" in cond or "partially cloudy" in cond):
        return "Falha Logística/Operacional (Companhia Aérea ou Aeroporto)"
        
    # REGRA 3: EFEITO CASCATA / TRÁFEGO AÉREO LENTO (Chuva fina, Nublado)
    else:
        return "Tráfego Aéreo / Efeito Cascata Climático"

def construir_tabela_dashboard(pasta_entrada: str, pasta_saida: str):
    """
    Junta todos os ficheiros particionados das companhias aéreas, 
    classifica o motivo e gera a tabela master final na pasta Gold.
    """
    # Procura todos os ficheiros 'atrasados_final_*.csv' na pasta de entrada
    padrao = os.path.join(pasta_entrada, "atrasados_final_*.csv")
    lista_arquivos = glob.glob(padrao)
    
    if not lista_arquivos:
        print("Erro: Nenhum ficheiro finalizado foi encontrado na pasta de entrada!")
        return

    print(f"A montar o Dashboard Master com {len(lista_arquivos)} ficheiros de companhias aéreas...")
    
    dataframes = []
    for arquivo in lista_arquivos:
        df = pd.read_csv(arquivo, sep=';', encoding='utf-8')
        dataframes.append(df)

    # Une todos (GLO, TAM, AZU, etc) numa única tabela mestre
    tabelao_mestre = pd.concat(dataframes, ignore_index=True)
    total_voos = len(tabelao_mestre)
    print(f"Total de voos muito atrasados consolidados: {total_voos}")

    # Aplica o nosso motor de classificação linha por linha
    print("A classificar os motivos raízes dos atrasos...")
    tabelao_mestre['Motivo_Raiz_Classificado'] = tabelao_mestre.apply(classificar_motivo_atraso, axis=1)

    # ==========================================
    # RESUMO ANALÍTICO NO TERMINAL
    # ==========================================
    resumo = tabelao_mestre['Motivo_Raiz_Classificado'].value_counts()
    print("\n--- 📊 RESULTADO DA CLASSIFICAÇÃO ---")
    print(resumo.to_string())
    print("-------------------------------------\n")

    # ==========================================
    # GUARDAR NA CAMADA GOLD
    # ==========================================
    # Garante que a pasta 'gold' é criada se não existir
    os.makedirs(pasta_saida, exist_ok=True)

    caminho_final = os.path.join(pasta_saida, "dashboard_master_atrasos_2025.csv")
    tabelao_mestre.to_csv(caminho_final, index=False, sep=';', encoding='utf-8')
    
    print(f"[V] Tabela Mestre pronta para o BI guardada com sucesso em: {caminho_final}")

if __name__ == "__main__":
    DIRETORIO_ATUAL = Path(__file__).resolve().parent 
    DIRETORIO_RAIZ = DIRETORIO_ATUAL.parent.parent 
    
    # A pasta onde os ficheiros separados por companhia estão guardados
    CAMINHO_ENTRADA = DIRETORIO_RAIZ / "data" / "silver" 
    
    # A pasta final onde o tabelão será guardado
    CAMINHO_SAIDA = DIRETORIO_RAIZ / "data" / "gold"
    
    construir_tabela_dashboard(str(CAMINHO_ENTRADA), str(CAMINHO_SAIDA))