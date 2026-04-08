import pandas as pd
import requests
import os
import glob
from pathlib import Path
import time
from dotenv import load_dotenv 

# ==========================================
# 1. MAPEAMENTO DE PASTAS E ARQUIVO .ENV
# ==========================================
DIRETORIO_ATUAL = Path(__file__).resolve().parent
DIRETORIO_RAIZ = DIRETORIO_ATUAL.parent.parent 

# Diz ao Python onde o arquivo .env está escondido (na raiz do projeto)
CAMINHO_ENV = DIRETORIO_RAIZ / ".env"
load_dotenv(CAMINHO_ENV)

# ==========================================
# LISTA DE CHAVES DA API (RODÍZIO)
# ==========================================
# Agora as chaves são puxadas com segurança usando os.getenv()
API_KEYS = [
    os.getenv("API_KEY_LUD"),
    os.getenv("API_KEY_ISA"),
    os.getenv("API_KEY_JULIA"),
    os.getenv("API_KEY_LIGA")
]

# Verifica se alguma chave não foi carregada (ajuda a evitar erros)
if None in API_KEYS:
    print("⚠️ ALERTA: Alguma chave de API não foi encontrada no arquivo .env!")

# Variável global para controlar qual chave estamos usando no momento
indice_chave_atual = 0
cache_clima = {}

# ... (O resto do seu código obter_clima, pausar_24_horas, etc, continua igualzinho a partir daqui) ...

def obter_clima(lat, lon, data_hora_str):
    """
    Busca o clima usando a chave de API atual.
    """
    global indice_chave_atual
    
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
            # 429 = Limite diário | 401 = Chave não autorizada/inválida
            return "LIMITE", "LIMITE", "LIMITE", "LIMITE"
        else:
            return None, None, None, None
            
    except Exception as e:
        print(f" Falha de conexão: {e}")
        return None, None, None, None

def pausar_24_horas():
    """
    Pausa o script por 24 horas quando todas as chaves se esgotam.
    """
    print("\n[Zzz] Todas as chaves foram esgotadas por hoje!")
    print("[Zzz] O script vai hibernar e fará tentativas de hora em hora até a cota renovar.")
    
    # Pausa por 24 horas (exibindo uma mensagem a cada hora para você saber que não travou)
    for hora in range(24):
        print(f"      -> Hibernando... Faltam {24 - hora} horas para tentar novamente.")
        time.sleep(3600) # Dorme por 3600 segundos (1 hora)
        
    print("\n[!] Acordando! Tentando retomar o processamento com as chaves renovadas...")

def processar_todos_os_arquivos(pasta_prata: str, pasta_ouro: str):
    """
    Encontra todos os arquivos na Silver e processa um por um automaticamente.
    """
    global indice_chave_atual
    
    # Busca todos os arquivos CSV na pasta prata
    padrao = os.path.join(pasta_prata, "voos_atrasados_*.csv")
    todos_arquivos = glob.glob(padrao)
    
    # Filtra para não ler arquivos que já têm "_final" no nome (caso estejam na mesma pasta)
    arquivos_alvo = [f for f in todos_arquivos if "final" not in f]
    
    if not arquivos_alvo:
        print("Nenhum arquivo de voo encontrado para processar.")
        return

    os.makedirs(pasta_ouro, exist_ok=True)
    
    print(f"Iniciando MÁQUINA AUTÔNOMA: {len(arquivos_alvo)} arquivo(s) encontrado(s) na fila.\n")

    for caminho_arquivo in arquivos_alvo:
        nome_arquivo = os.path.basename(caminho_arquivo)
        caminho_ouro = os.path.join(pasta_ouro, nome_arquivo.replace('voos_atrasados', 'voos_atrasados_final'))
                
        print(f"==================================================")
        print(f" PROCESSANDO: {nome_arquivo}")
        print(f"==================================================")
        
        if os.path.exists(caminho_ouro):
            print(f" -> Retomando progresso do arquivo Gold existente...")
            df = pd.read_csv(caminho_ouro, sep=';', encoding='utf-8')
        else:
            print(f" -> Lendo base Silver original...")
            df = pd.read_csv(caminho_arquivo, sep=';', encoding='utf-8')
            df['Clima_Temperatura_C'] = None
            df['Clima_Precipitacao_mm'] = None
            df['Clima_Vento_kmh'] = None
            df['Clima_Condicao'] = None

        voos_faltantes = df['Clima_Temperatura_C'].isna().sum()
        print(f" -> Voos pendentes de clima: {voos_faltantes}")

        if voos_faltantes == 0:
            print(f" [V] Arquivo {nome_arquivo} já está 100% completo! Pulando para o próximo...\n")
            continue

        consultas_feitas_agora = 0
        indices = df.index.tolist()
        i = 0
        
        # Usamos um loop 'while' em vez de 'for' para conseguirmos REPETIR a mesma linha caso a chave acabe
        while i < len(indices):
            idx = indices[i]
            row = df.loc[idx]
            
            # Se já tem clima, pula a linha
            if not pd.isna(row['Clima_Temperatura_C']):
                i += 1
                continue
                
            lat = row.get('Latitude_Origem')
            lon = row.get('Longitude_Origem')
            data_hora = row.get('Partida Prevista') 
            
            t, p, w, c = obter_clima(lat, lon, data_hora)
            
            # SE A CHAVE ATUAL ESTOUROU
            if t == "LIMITE":
                print(f"\n [ALERTA] Chave {indice_chave_atual + 1} esgotada ou inválida!")
                indice_chave_atual += 1 # Muda para a próxima chave
                
                # Se todas as chaves acabaram
                if indice_chave_atual >= len(API_KEYS):
                    print(" -> Salvando progresso seguro antes de hibernar...")
                    df.to_csv(caminho_ouro, index=False, sep=';', encoding='utf-8')
                    
                    pausar_24_horas()
                    indice_chave_atual = 0 # Depois de acordar, volta pra primeira chave
                
                # 'continue' faz o loop tentar a MESMA linha (idx) de novo, mas agora com a nova chave!
                continue 

            # Preenche os dados na linha exata
            df.at[idx, 'Clima_Temperatura_C'] = t
            df.at[idx, 'Clima_Precipitacao_mm'] = p
            df.at[idx, 'Clima_Vento_kmh'] = w
            df.at[idx, 'Clima_Condicao'] = c
            
            consultas_feitas_agora += 1
            i += 1 # Avança para a próxima linha

            # Salvamento automático a cada 100 consultas
            if consultas_feitas_agora % 100 == 0:
                print(f"    -> Salvamento automático: {consultas_feitas_agora} voos consultados com sucesso...")
                df.to_csv(caminho_ouro, index=False, sep=';', encoding='utf-8')

        # Salva o arquivo finalizado
        df.to_csv(caminho_ouro, index=False, sep=';', encoding='utf-8')
        print(f"\n [V] SUCESSO! {nome_arquivo} foi finalizado!\n")

    print("==================================================")
    print(" 🎉 TODOS OS ARQUIVOS FORAM PROCESSADOS COM SUCESSO! 🎉")
    print("==================================================")

if __name__ == "__main__":
    DIRETORIO_ATUAL = Path(__file__).resolve().parent 
    DIRETORIO_RAIZ = DIRETORIO_ATUAL.parent.parent 
    
    # Apenas aponta para as pastas, o script acha os arquivos sozinho!
    CAMINHO_SILVER = DIRETORIO_RAIZ / "data" / "silver"
    CAMINHO_GOLD = DIRETORIO_RAIZ / "data" / "silver" 
    
    processar_todos_os_arquivos(str(CAMINHO_SILVER), str(CAMINHO_GOLD))