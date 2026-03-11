import pandas as pd
import os
from pathlib import Path

def clean_airports_data(input_path: str, output_path: str):
    """
    Lê o arquivo de aeródromos da camada bronze, filtra apenas aeroportos públicos,
    seleciona as colunas essenciais e salva na camada silver.
    """
    if not os.path.exists(input_path):
        print(f"Arquivo não encontrado: {input_path}")
        return

    print(f"Lendo arquivo: {input_path}...")
    
    # 1. Leitura do arquivo (usando on_bad_lines='skip' para evitar erros de linhas mal formatadas)
    try:
        df = pd.read_csv(input_path, sep=',', encoding='utf-8', on_bad_lines='skip')
    except UnicodeDecodeError:
        df = pd.read_csv(input_path, sep=',', encoding='latin1', on_bad_lines='skip')

    print(f"Total de registros originais: {len(df)}")

    # 2. Filtrar apenas aeroportos Públicos
    if 'Tipo de Uso' in df.columns:
        # Usamos str.contains para pegar "Público" independente de como o acento foi lido
        df = df[df['Tipo de Uso'].astype(str).str.contains('Público|Publico|PÃºblico', case=False, na=False)]

    # 3. Remover aeroportos que não possuem Código OACI (pois sem ele não há como cruzar com os voos)
    if 'Código OACI' in df.columns:
        df = df.dropna(subset=['Código OACI'])

    # 4. Selecionar apenas as colunas úteis para nossa análise
    colunas_desejadas = [
        'Código OACI', 'Nome', 'Município', 'UF', 'Latitude', 
        'Longitude', 'Altitude', 'Tipo de Uso'
    ]
    
    # Pega apenas as colunas que realmente existem no DataFrame para evitar erros
    colunas_existentes = [col for col in colunas_desejadas if col in df.columns]
    df = df[colunas_existentes]

    # 5. Salvar na camada Silver como CSV
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    df.to_csv(output_path, index=False, sep=';', encoding='utf-8')
    
    print(f"Limpeza concluída! Total de aeroportos públicos salvos: {len(df)}. Salvo em: {output_path}")

if __name__ == "__main__":
    # Configuração dos caminhos dinâmicos (igual fizemos nos voos)
    DIRETORIO_ATUAL = Path(__file__).resolve().parent 
    DIRETORIO_RAIZ = DIRETORIO_ATUAL.parent.parent 
    
    CAMINHO_BRONZE = DIRETORIO_RAIZ / "data" / "bronze" / "aerodromos.csv"
    CAMINHO_SILVER = DIRETORIO_RAIZ / "data" / "silver" / "aerodromos_publicos.csv"
    
    clean_airports_data(str(CAMINHO_BRONZE), str(CAMINHO_SILVER))