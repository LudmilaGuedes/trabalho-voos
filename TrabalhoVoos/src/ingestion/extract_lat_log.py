import pandas as pd
from pathlib import Path
import re

# Lendo o arquivo 
arquivo = r"C:\Users\isabe\Documents\projeto_ciencia_dados_4\projetocd4\TrabalhoVoos\data\silver\aerodromos_publicos.csv"

df = pd.read_csv(arquivo, sep=";", encoding="utf-8")
df_localizacao = df[["Código OACI", "Latitude", "Longitude"]].copy()
df_localizacao.columns = ["codigo", "latitude", "longitude"]

print(df_localizacao.head())

# Convertendo as coordenadas 
def converter_coord(coord):
    graus, minutos, segundos, direcao = re.findall(r'(\d+)', coord)[:3] + [coord[-1]]
    
    decimal = int(graus) + int(minutos)/60 + float(segundos.replace(",", "."))/3600
    
    if direcao in ["S", "W"]:
        decimal *= -1
        
    return decimal

df_localizacao["latitude"] = df_localizacao["latitude"].apply(converter_coord)
df_localizacao["longitude"] = df_localizacao["longitude"].apply(converter_coord)

print(df_localizacao.head())
df_localizacao.to_csv("\data\silver\codigos_coordenadas_aerodromos.csv", index=False, encoding="utf-8")
 
df_coord = df_localizacao[["latitude", "longitude"]].copy()
df_coord.to_csv("\data\silver\coordenadas_aerodromos.csv", index=False, encoding="utf-8")

