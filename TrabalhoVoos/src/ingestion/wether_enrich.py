import pandas as pd
import requests
import os
from pathlib import Path
import time

API_KEY = "H35ES6DJHZ4TVC2LU2LNJTS67" #Lud
#API_KEY = "4TF3MFXATKVEMAQSQK887UAD6" #isa}
#API_KEY = "CVGENRZCXKGZZUZMQR9G7VS57" #Julia
#API_KEY = "997L4GLZCSG8GG525CQUD5L4X" #liga


cache_clima = {}

def obter_clima(lat, lon, data_hora_str):
    if pd.isna(lat) or pd.isna(lon) or pd.isna(data_hora_str):
        return None, None, None, None

    try:
        dt = pd.to_datetime(data_hora_str)
        data_hora_api = dt.strftime('%Y-%m-%dT%H:00:00')
    except:
        return None, None, None, None

    chave_cache = f"{lat},{lon},{data_hora_api}"
    
    if chave_cache in cache_clima:
        c = cache_clima[chave_cache]
        return c['temp'], c['precip'], c['wind'], c['cond']

    url = f"https://weather.visualcrossing.com/VisualCrossingWebServices/rest/services/timeline/{lat},{lon}/{data_hora_api}?key={API_KEY}&include=current&unitGroup=metric&contentType=json"
    
    try:
        response = requests.get(url, timeout=10)
        
        if response.status_code == 200:
            dados = response.json()
            condicoes_atuais = dados.get('currentConditions', {})
            
            temp = condicoes_atuais.get('temp')
            precip = condicoes_atuais.get('precip')
            wind = condicoes_atuais.get('windspeed')
            cond = condicoes_atuais.get('conditions')
            
            cache_clima[chave_cache] = {'temp': temp, 'precip': precip, 'wind': wind, 'cond': cond}
            time.sleep(0.2) 
            return temp, precip, wind, cond
            
        elif response.status_code == 429:
            print("\n [ALERTA] Limite diário da API atingido!")
            return "LIMITE", "LIMITE", "LIMITE", "LIMITE"
        else:
            return None, None, None, None
            
    except Exception as e:
        print(f" Falha de conexão: {e}")
        return None, None, None, None

def processar_arquivo_unico(caminho_prata: str, output_folder: str):
    if not os.path.exists(caminho_prata):
        print(f"Erro: O arquivo {caminho_prata} não foi encontrado!")
        return

    os.makedirs(output_folder, exist_ok=True)
    nome_arquivo = os.path.basename(caminho_prata)
    caminho_ouro = os.path.join(output_folder, nome_arquivo.replace('voos_atrasados', 'voos_atrasados_final'))
    
    # ==========================================
    # LÓGICA INTELIGENTE DE RETOMADA (CHECKPOINT)
    # ==========================================
    if os.path.exists(caminho_ouro):
        print(f"Arquivo Gold encontrado! Retomando de onde parou...")
        df = pd.read_csv(caminho_ouro, sep=';', encoding='utf-8')
    else:
        print(f"Iniciando novo processamento a partir da camada Silver...")
        df = pd.read_csv(caminho_prata, sep=';', encoding='utf-8')
        # Cria as colunas vazias para preencher depois
        df['Clima_Temperatura_C'] = None
        df['Clima_Precipitacao_mm'] = None
        df['Clima_Vento_kmh'] = None
        df['Clima_Condicao'] = None

    total_voos = len(df)
    voos_faltantes = df['Clima_Temperatura_C'].isna().sum()
    
    print(f"Total de voos no arquivo: {total_voos}")
    print(f"Voos que ainda precisam consultar o clima: {voos_faltantes}\n")

    if voos_faltantes == 0:
        print(" [V] Todos os voos deste arquivo já possuem dados de clima!")
        return

    consultas_feitas_agora = 0

    for index, row in df.iterrows():
        # Se a linha já tem temperatura preenchida, PULA para economizar a API!
        if not pd.isna(row['Clima_Temperatura_C']):
            continue
            
        lat = row.get('Latitude_Origem')
        lon = row.get('Longitude_Origem')
        data_hora = row.get('Partida Prevista') 
        
        t, p, w, c = obter_clima(lat, lon, data_hora)
        
        # Se a API bloquear, salva o que já fizemos e encerra
        if t == "LIMITE" or t == "ERRO":
            print(f"-> Salvando o progresso feito até a linha {index}...")
            df.to_csv(caminho_ouro, index=False, sep=';', encoding='utf-8')
            print("-> Rode o script amanhã para continuar de onde parou.")
            return

        # Preenche os dados na linha exata
        df.at[index, 'Clima_Temperatura_C'] = t
        df.at[index, 'Clima_Precipitacao_mm'] = p
        df.at[index, 'Clima_Vento_kmh'] = w
        df.at[index, 'Clima_Condicao'] = c
        consultas_feitas_agora += 1

        # A cada 100 consultas, faz um "salvamento rápido" de segurança
        if consultas_feitas_agora % 100 == 0:
            print(f" Progresso salvo em disco: {consultas_feitas_agora} novas requisições feitas...")
            df.to_csv(caminho_ouro, index=False, sep=';', encoding='utf-8')

    # Salva o resultado final quando tudo terminar 100%
    df.to_csv(caminho_ouro, index=False, sep=';', encoding='utf-8')
    print(f"\n [V] SUCESSO! Arquivo 100% finalizado e salvo na Gold: {caminho_ouro}")

if __name__ == "__main__":
    DIRETORIO_ATUAL = Path(__file__).resolve().parent 
    DIRETORIO_RAIZ = DIRETORIO_ATUAL.parent.parent 
    
    # Pode trocar ACN por GLO, TAM ou AZU dependendo do arquivo que quiser rodar
    ARQUIVO_ALVO = DIRETORIO_RAIZ / "data" / "silver" / "voos_atrasados_TAM.csv"
    CAMINHO_GOLD = DIRETORIO_RAIZ / "data" / "silver"
    
    processar_arquivo_unico(str(ARQUIVO_ALVO), str(CAMINHO_GOLD))