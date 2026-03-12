import pandas as pd
import glob
import os
from pathlib import Path
import re  # Biblioteca necessária para usar as expressões regulares (regex)

# ==========================================
# FUNÇÃO DE CONVERSÃO MATEMÁTICA
# ==========================================
def converter_dms_para_decimal(coordenada_str):
    """
    Converte uma string de coordenada DMS da ANAC (ex: "15°52'16,0""S") para decimal float.
    """
    # Se for nulo ou não for texto, ignora
    if pd.isna(coordenada_str) or not isinstance(coordenada_str, str):
        return None
    
    # Limpa aspas duplas extras que vieram sujas no CSV
    coordenada_limpa = coordenada_str.replace('"', '').strip()
    
    # Busca o padrão: Numeros°Numeros'Numeros,NumerosLetra (ex: 15°52'16,0S)
    match = re.search(r"(\d+)°(\d+)'([\d,]+).*?([NSWE])", coordenada_limpa)
    
    if not match:
        return None
        
    # Extrai as partes da coordenada
    graus = float(match.group(1))
    minutos = float(match.group(2))
    segundos = float(match.group(3).replace(',', '.')) # Troca vírgula por ponto para o Python
    direcao = match.group(4).upper()
    
    # Aplica a fórmula matemática
    decimal = graus + (minutos / 60) + (segundos / 3600)
    
    # Deixa negativo se for Sul (S) ou Oeste (W)
    if direcao in ['S', 'W']:
        decimal = -decimal
        
    return round(decimal, 6)


def clean_flights_data(input_path_voos: str, input_path_aerodromos: str, output_path: str):
    """
    Lê arquivos de voos (Bronze), aplica limpeza, cruza com os aeródromos (Silver)
    para buscar Latitude e Longitude, converte as coordenadas para decimal
    e salva o resultado final na Silver.
    """
    # ==========================================
    # 1. CARREGAR E CONVERTER DADOS DOS AERÓDROMOS (SILVER)
    # ==========================================
    if not os.path.exists(input_path_aerodromos):
        print(f"Erro: Arquivo {input_path_aerodromos} não encontrado.")
        print("Você precisa rodar o 'clean_airports.py' primeiro!")
        return

    # Lê o arquivo de aeródromos
    df_aero = pd.read_csv(input_path_aerodromos, sep=';', encoding='utf-8')
    df_aero = df_aero[['Código OACI', 'Latitude', 'Longitude']]

    print("Convertendo coordenadas dos aeródromos para formato Decimal (API)...")
    # Aplica a função de conversão nas colunas de Latitude e Longitude
    df_aero['Latitude'] = df_aero['Latitude'].apply(converter_dms_para_decimal)
    df_aero['Longitude'] = df_aero['Longitude'].apply(converter_dms_para_decimal)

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
        print(f"Limpando arquivo: {arquivo}...")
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

            df['Atraso_Saida_Minutos'] = (df['Partida Real'] - df['Partida Prevista']).dt.total_seconds() / 60
            df['Atraso_Saida_Minutos'] = df['Atraso_Saida_Minutos'].round(2)

        dataframes.append(df)

    print("\nConcatenando meses...")
    df_completo = pd.concat(dataframes, ignore_index=True)

    # ==========================================
    # 3. CRUZAMENTO DOS DADOS (MERGE / JOIN)
    # ==========================================
    print("Enriquecendo dados de voos com as coordenadas limpas...")

    # A) Merge para a ORIGEM
    aero_origem = df_aero.rename(columns={
        'Código OACI': 'OACI_Join_Origem', 
        'Latitude': 'Latitude_Origem', 
        'Longitude': 'Longitude_Origem'
    })
    df_completo = pd.merge(df_completo, aero_origem, how='left', left_on='ICAO Aeródromo Origem', right_on='OACI_Join_Origem')
    df_completo = df_completo.drop(columns=['OACI_Join_Origem'])

    # B) Merge para o DESTINO
    aero_destino = df_aero.rename(columns={
        'Código OACI': 'OACI_Join_Destino', 
        'Latitude': 'Latitude_Destino', 
        'Longitude': 'Longitude_Destino'
    })
    df_completo = pd.merge(df_completo, aero_destino, how='left', left_on='ICAO Aeródromo Destino', right_on='OACI_Join_Destino')
    df_completo = df_completo.drop(columns=['OACI_Join_Destino'])

    # ==========================================
    # 4. SALVAR RESULTADO FINAL
    # ==========================================
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    df_completo.to_csv(output_path, index=False, sep=';', encoding='utf-8')
    
    print(f"\nLimpeza, conversão e enriquecimento concluídos! Total de registros: {len(df_completo)}.")
    print(f"Arquivo salvo com sucesso em: {output_path}")

if __name__ == "__main__":
    DIRETORIO_ATUAL = Path(__file__).resolve().parent 
    DIRETORIO_RAIZ = DIRETORIO_ATUAL.parent.parent 
    
    CAMINHO_BRONZE_VOOS = DIRETORIO_RAIZ / "data" / "bronze"
    CAMINHO_SILVER_AERODROMOS = DIRETORIO_RAIZ / "data" / "silver" / "aerodromos_publicos.csv"
    CAMINHO_SILVER_VOOS = DIRETORIO_RAIZ / "data" / "silver" / "voos_nacionais_2025.csv"
    
    clean_flights_data(str(CAMINHO_BRONZE_VOOS), str(CAMINHO_SILVER_AERODROMOS), str(CAMINHO_SILVER_VOOS))