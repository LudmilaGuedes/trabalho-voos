import pandas as pd
import glob
import os
from pathlib import Path
import re

# ==========================================
# FUNÇÃO DE CONVERSÃO MATEMÁTICA
# ==========================================
def converter_dms_para_decimal(coordenada_str):
    """
    Converte uma string de coordenada DMS da ANAC para decimal float.
    """
    if pd.isna(coordenada_str) or not isinstance(coordenada_str, str):
        return None
    
    coordenada_limpa = coordenada_str.replace('"', '').strip()
    match = re.search(r"(\d+)°(\d+)'([\d,]+).*?([NSWE])", coordenada_limpa)
    
    if not match:
        return None
        
    graus = float(match.group(1))
    minutos = float(match.group(2))
    segundos = float(match.group(3).replace(',', '.'))
    direcao = match.group(4).upper()
    
    decimal = graus + (minutos / 60) + (segundos / 3600)
    
    if direcao in ['S', 'W']:
        decimal = -decimal
        
    return round(decimal, 6)


def clean_flights_data(input_path_voos: str, input_path_aerodromos: str, output_folder: str):
    """
    Lê arquivos de voos, limpa, calcula atrasos (transformando negativos em 0),
    cruza com aeródromos e salva um dataset separado para cias com mais de 100 voos.
    """
    # ==========================================
    # 1. CARREGAR E CONVERTER AERÓDROMOS (SILVER)
    # ==========================================
    if not os.path.exists(input_path_aerodromos):
        print(f"Erro: Arquivo {input_path_aerodromos} não encontrado.")
        return

    df_aero = pd.read_csv(input_path_aerodromos, sep=';', encoding='utf-8')
    df_aero = df_aero[['Código OACI', 'Latitude', 'Longitude']]

    print("Convertendo coordenadas dos aeródromos...")
    df_aero['Latitude'] = df_aero['Latitude'].apply(converter_dms_para_decimal)
    df_aero['Longitude'] = df_aero['Longitude'].apply(converter_dms_para_decimal)

    aero_origem = df_aero.rename(columns={'Código OACI': 'OACI_Join_Origem', 'Latitude': 'Latitude_Origem', 'Longitude': 'Longitude_Origem'})
    aero_destino = df_aero.rename(columns={'Código OACI': 'OACI_Join_Destino', 'Latitude': 'Latitude_Destino', 'Longitude': 'Longitude_Destino'})

    # ==========================================
    # 2. CARREGAR E LIMPAR DADOS DOS VOOS (BRONZE)
    # ==========================================
    padrao_arquivos = os.path.join(input_path_voos, "Voos_2025_*.csv")
    lista_arquivos = glob.glob(padrao_arquivos)
    
    if not lista_arquivos:
        print(f"Nenhum arquivo encontrado em {input_path_voos}")
        return

    dataframes = []

    for arquivo in lista_arquivos:
        print(f"Lendo e calculando atrasos: {os.path.basename(arquivo)}...")
        try:
            df = pd.read_csv(arquivo, sep=';', skiprows=1, encoding='utf-8')
        except UnicodeDecodeError:
            df = pd.read_csv(arquivo, sep=';', skiprows=1, encoding='latin1')

        if 'Código Autorização (DI)' in df.columns:
            df = df[df['Código Autorização (DI)'].astype(str) == '0']
        if 'Código Tipo Linha' in df.columns:
            df = df[df['Código Tipo Linha'] == 'N']
        if 'Código Justificativa' in df.columns:
            df = df.drop(columns=['Código Justificativa'])

        if 'Partida Prevista' in df.columns and 'Partida Real' in df.columns:
            df['Partida Prevista'] = pd.to_datetime(df['Partida Prevista'], errors='coerce')
            df['Partida Real'] = pd.to_datetime(df['Partida Real'], errors='coerce')

            # Calcula o atraso bruto em minutos
            df['Atraso_Saida_Minutos'] = (df['Partida Real'] - df['Partida Prevista']).dt.total_seconds() / 60
            df['Atraso_Saida_Minutos'] = df['Atraso_Saida_Minutos'].round(2)
            
            # NORMALIZAÇÃO: Se saiu adiantado (negativo), transforma em 0
            df['Atraso_Saida_Minutos'] = df['Atraso_Saida_Minutos'].clip(lower=0)

        dataframes.append(df)

    print("\nConcatenando todos os meses...")
    df_completo = pd.concat(dataframes, ignore_index=True)

    # REMOVIDO: O bloco que filtrava apenas voos com > 60 min de atraso.
    # Agora a variável df_completo carrega 100% dos voos válidos.

    # ==========================================
    # 3. CRUZAMENTO DAS COORDENADAS (MERGE)
    # ==========================================
    print(f"Enriquecendo {len(df_completo)} voos com Latitude e Longitude...")
    df_completo = pd.merge(df_completo, aero_origem, how='left', left_on='ICAO Aeródromo Origem', right_on='OACI_Join_Origem')
    df_completo = df_completo.drop(columns=['OACI_Join_Origem'])

    df_completo = pd.merge(df_completo, aero_destino, how='left', left_on='ICAO Aeródromo Destino', right_on='OACI_Join_Destino')
    df_completo = df_completo.drop(columns=['OACI_Join_Destino'])

    # ==========================================
    # 4. DIVIDIR E SALVAR POR COMPANHIA AÉREA (> 100 VOOS NO TOTAL)
    # ==========================================
    os.makedirs(output_folder, exist_ok=True)
    
    if 'ICAO Empresa Aérea' not in df_completo.columns:
        print("Erro: Coluna 'ICAO Empresa Aérea' não encontrada.")
        return

    grupos_empresas = df_completo.groupby('ICAO Empresa Aérea')
    print(f"\nAnalisando {len(grupos_empresas)} companhias aéreas encontradas...")

    for empresa, df_empresa in grupos_empresas:
        qtd_voos = len(df_empresa)
        
        # Mantivemos a regra de salvar apenas empresas com histórico relevante (> 100 voos totais)
        if qtd_voos < 100:
            print(f" [X] Ignorado: {empresa} (Apenas {qtd_voos} voos no total - Menos que 100)")
            continue 
            
        empresa_limpa = str(empresa).strip().replace("/", "_")
        nome_arquivo = f"voos_atrasados_{empresa_limpa}.csv" # Mantive o nome do arquivo, mas agora tem todos os voos
        caminho_saida = os.path.join(output_folder, nome_arquivo)
        
        df_empresa.to_csv(caminho_saida, index=False, sep=';', encoding='utf-8')
        print(f" [V] Salvo: {nome_arquivo} ({qtd_voos} voos processados)")

    print("\nTodo o processo foi concluído com sucesso!")

if __name__ == "__main__":
    DIRETORIO_ATUAL = Path(__file__).resolve().parent 
    DIRETORIO_RAIZ = DIRETORIO_ATUAL.parent.parent 
    
    CAMINHO_BRONZE_VOOS = DIRETORIO_RAIZ / "data" / "bronze"
    CAMINHO_SILVER_AERODROMOS = DIRETORIO_RAIZ / "data" / "silver" / "aerodromos_publicos.csv"
    CAMINHO_SILVER_VOOS_FOLDER = DIRETORIO_RAIZ / "data" / "silver"
    
    clean_flights_data(str(CAMINHO_BRONZE_VOOS), str(CAMINHO_SILVER_AERODROMOS), str(CAMINHO_SILVER_VOOS_FOLDER))