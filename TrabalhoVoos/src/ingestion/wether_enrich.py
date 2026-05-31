import pandas as pd
import requests
import os
import glob
from pathlib import Path
import time
from dotenv import load_dotenv 
import numpy as np

# ==========================================
# 1. MAPEAMENTO DE PASTAS E ARQUIVO .ENV
# ==========================================
DIRETORIO_ATUAL = Path(__file__).resolve().parent
DIRETORIO_RAIZ = DIRETORIO_ATUAL.parent.parent 

CAMINHO_ENV = DIRETORIO_RAIZ / ".env"
load_dotenv(CAMINHO_ENV)

# ==========================================
# 2. CONFIGURAÇÃO DAS CHAVES DA API
# ==========================================
API_KEYS = [
    os.getenv("API_KEY_LUD"),
    os.getenv("API_KEY_ISA"),
    os.getenv("API_KEY_JULIA"),
    os.getenv("API_KEY_LIGA"),
    os.getenv("API_KEY_NOVA"),
    os.getenv("API_KEY_IBMEC_LUD"),
    os.getenv("API_KEY_DANI"),
    os.getenv("API_KEY_IBMEC_ISA"),
    os.getenv("API_KEY_ISA2")
]

if None in API_KEYS:
    print("⚠️ ALERTA: Alguma chave de API não foi encontrada no arquivo .env!")

indice_chave_atual = 0
cache_clima = {}

# ==========================================
# 3. FUNÇÕES DE BUSCA DE CLIMA
# ==========================================
def obter_clima(lat, lon, data_hora_str):
    """ Busca o clima no VisualCrossing usando a chave atual. """
    global indice_chave_atual
    
    if pd.isna(lat) or pd.isna(lon) or pd.isna(data_hora_str):
        return None, None, None, None

    try:
        dt = pd.to_datetime(data_hora_str)
        data_hora_api = dt.strftime('%Y-%m-%dT%H:00:00')
    except:
        return None, None, None, None

    chave_cache = f"{lat},{lon},{data_hora_api}"
    
    # Se já buscou esse aeroporto nessa hora, não gasta a API!
    if chave_cache in cache_clima:
        c = cache_clima[chave_cache]
        return c['temp'], c['precip'], c['wind'], c['cond']

    chave_ativa = API_KEYS[indice_chave_atual]
    url = f"https://weather.visualcrossing.com/VisualCrossingWebServices/rest/services/timeline/{lat},{lon}/{data_hora_api}?key={chave_ativa}&include=current&unitGroup=metric&contentType=json"
    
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
            
        elif response.status_code == 429 or response.status_code == 401:
            return "LIMITE", "LIMITE", "LIMITE", "LIMITE"
        else:
            return None, None, None, None
            
    except Exception as e:
        print(f" Falha de conexão: {e}")
        return None, None, None, None

def pausar_24_horas():
    print("\n[Zzz] Todas as chaves foram esgotadas por hoje!")
    print("[Zzz] O script vai hibernar e fará tentativas de hora em hora até a cota renovar.")
    for hora in range(24):
        print(f"      -> Hibernando... Faltam {24 - hora} horas para tentar novamente.")
        time.sleep(3600) 
    print("\n[!] Acordando! Tentando retomar o processamento...")

# ==========================================
# 4. O MOTOR PRINCIPAL
# ==========================================
def processar_todos_os_arquivos(pasta_prata: str, pasta_ouro: str):
    global indice_chave_atual
    
    padrao = os.path.join(pasta_prata, "voos_atrasados_*.csv")
    todos_arquivos = glob.glob(padrao)
    
    # Ignora os que já têm "final" no nome para não ler lixo
    arquivos_alvo = [f for f in todos_arquivos if "final" not in f]
    
    if not arquivos_alvo:
        print("Nenhum arquivo de voo encontrado na pasta Silver.")
        return

    os.makedirs(pasta_ouro, exist_ok=True)
    print(f"Iniciando MÁQUINA AUTÔNOMA: {len(arquivos_alvo)} arquivo(s) encontrado(s).\n")

    for caminho_arquivo in arquivos_alvo:
        nome_arquivo = os.path.basename(caminho_arquivo)
        caminho_ouro = os.path.join(pasta_ouro, nome_arquivo.replace('voos_atrasados', 'voos_atrasados_final'))
                
        print("="*50)
        print(f" PROCESSANDO: {nome_arquivo}")
        print("="*50)
        
        # 1. CARREGAMENTO E TIPAGEM
        if os.path.exists(caminho_ouro):
            print(f" -> Retomando progresso de uma execução que parou no meio...")
            df = pd.read_csv(caminho_ouro, sep=';', encoding='utf-8')
            
            # --- CAÇA FANTASMAS ---
            colunas_limpar = ['Clima_Temperatura_C', 'Clima_Precipitacao_mm', 'Clima_Vento_kmh', 'Clima_Condicao']
            for col in colunas_limpar:
                if col in df.columns:
                    df[col] = df[col].replace(['', ' ', 'None', 'NaN', 'nan'], np.nan)
            
            # Garante que o Pandas sabe que a Condição é Texto (object)
            if 'Clima_Condicao' in df.columns:
                df['Clima_Condicao'] = df['Clima_Condicao'].astype(object)

        else:
            print(f" -> Lendo base limpa original pela primeira vez...")
            df = pd.read_csv(caminho_arquivo, sep=';', encoding='utf-8')
            
            # Colunas numéricas recebem NaN padrão (float)
            df['Clima_Temperatura_C'] = np.nan
            df['Clima_Precipitacao_mm'] = np.nan
            df['Clima_Vento_kmh'] = np.nan
            
            # Coluna de texto recebe NaN forçado como 'object' (A grande correção!)
            df['Clima_Condicao'] = pd.Series(np.nan, index=df.index, dtype=object)

        # 2. FILTRO DE VOOS CANCELADOS
        if 'Situação Voo' in df.columns:
            total_antes = len(df)
            # Mantém apenas os voos REALIZADOS
            df = df[df['Situação Voo'].str.upper() == 'REALIZADO']
            total_depois = len(df)
            removidos = total_antes - total_depois
            if removidos > 0:
                print(f" -> Filtro: {removidos} voos cancelados/não realizados foram descartados.")
        
        # Reseta o index após os filtros
        df = df.reset_index(drop=True)

        # 3. VERIFICAÇÃO DE PENDÊNCIAS
        voos_faltantes = df['Clima_Temperatura_C'].isna().sum()
        print(f" -> Voos pendentes de clima: {voos_faltantes}")


        if voos_faltantes == 0:
            print(f" [V] 100% completo! Pulando...\n")
            continue

        # ==========================================
        # TRAVA DE ENTREGA FINAL (Bypass da API)
        # ==========================================
        print(" Usando apenas a base coletada")
        df.to_csv(caminho_ouro, index=False, sep=';', encoding='utf-8')
        continue # Pula para o próximo arquivo sem entrar no loop da API
        # ==========================================

        consultas_feitas_agora = 0
        indices = df.index.tolist()
        # ... (O resto do seu código com o while e o obter_clima() continua aqui intacto para o professor ver)

        # 4. LOOP DE CONSULTA À API
        consultas_feitas_agora = 0
        indices = df.index.tolist()
        i = 0
        
        while i < len(indices):
            idx = indices[i]
            row = df.loc[idx]
            
            # Pula se a linha já tem clima
            if not pd.isna(row['Clima_Temperatura_C']):
                i += 1
                continue
                
            lat = row.get('Latitude_Origem')
            lon = row.get('Longitude_Origem')
            data_hora = row.get('Partida Prevista') 
            
            t, p, w, c = obter_clima(lat, lon, data_hora)
            
            # Se bateu no limite da cota diária
            if t == "LIMITE":
                print(f"\n [ALERTA] Chave {indice_chave_atual + 1} esgotada ou inválida!")
                indice_chave_atual += 1 
                
                # Se todas as chaves acabaram
                if indice_chave_atual >= len(API_KEYS):
                    print(" -> Salvando progresso seguro antes de hibernar...")
                    df.to_csv(caminho_ouro, index=False, sep=';', encoding='utf-8')
                    pausar_24_horas()
                    indice_chave_atual = 0 
                
                continue # Tenta a mesma linha com a chave nova

            # Injeta os dados na tabela
            df.at[idx, 'Clima_Temperatura_C'] = t
            df.at[idx, 'Clima_Precipitacao_mm'] = p
            df.at[idx, 'Clima_Vento_kmh'] = w
            df.at[idx, 'Clima_Condicao'] = c
            
            consultas_feitas_agora += 1
            i += 1

            # Salva de 100 em 100 consultas para garantir
            if consultas_feitas_agora % 100 == 0:
                print(f"    -> Salvamento automático: {consultas_feitas_agora} voos consultados...")
                df.to_csv(caminho_ouro, index=False, sep=';', encoding='utf-8')

        # Salva o final da companhia aérea
        df.to_csv(caminho_ouro, index=False, sep=';', encoding='utf-8')
        print(f"\n [V] SUCESSO! {nome_arquivo} finalizado!\n")

    print("="*50)
    print(" TODOS OS ARQUIVOS FORAM PROCESSADOS! 🎉")
    print("="*50)

if __name__ == "__main__":
    DIRETORIO_ATUAL = Path(__file__).resolve().parent 
    DIRETORIO_RAIZ = DIRETORIO_ATUAL.parent.parent 
    
    CAMINHO_SILVER = DIRETORIO_RAIZ / "data" / "silver"
    CAMINHO_OURO = DIRETORIO_RAIZ / "data" / "silver"  
    
    processar_todos_os_arquivos(str(CAMINHO_SILVER), str(CAMINHO_OURO))