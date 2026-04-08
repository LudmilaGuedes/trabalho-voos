import requests
import pandas as pd 
#Requisição API:
url = "https://servicodados.ibge.gov.br/api/v1/localidades/aglomeracoes-urbanas"
response = requests.get(url)
#ver se conseguiu requisitar 
print(response.status_code)  # status HTTP
#resposta em df
data = response.json()
df = pd.json_normalize(data)
print(df)
