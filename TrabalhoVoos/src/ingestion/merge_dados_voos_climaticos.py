import pandas as pd

voos = pd.read_csv("C:/Users/isabe/Documents/projeto_ciencia_dados_4/projetocd4/TrabalhoVoos/data/silver/codigos_coordenadas_aerodromos.csv")
clima = pd.read_csv("C:/Users/isabe/Documents/projeto_ciencia_dados_4/projetocd4/TrabalhoVoos/data/silver/clima_horario_cidades.csv")

# convertendo as datas
clima["date"] = pd.to_datetime(clima["date"])

# Merge entre eles 
base_final = voos.merge(
    clima,
    on=["latitude", "longitude"],
    how="left"
)

base_final.to_csv("base_final_voos_clima.csv", index=False)
print("Merge realizado com sucesso", base_final)
