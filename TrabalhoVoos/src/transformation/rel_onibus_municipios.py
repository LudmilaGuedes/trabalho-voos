import pandas as pd
from pathlib import Path

def processar_relacao_onibus():
    print("Processando relação ônibus-municípios")

    BASE_DIR = Path(__file__).resolve().parent.parent.parent
    caminho = BASE_DIR / "data" / "bronze" / "bilhetes_passagem" / "venda_passagem_01_2025.csv"
    
    df = pd.read_csv(caminho, sep=";", encoding="utf-8-sig")
    print(f"Arquivo carregado com {len(df)} linhas.")

    return df