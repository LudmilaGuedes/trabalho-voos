import pandas as pd
import glob
import os
import joblib
from pathlib import Path
from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestRegressor
from sklearn.preprocessing import OneHotEncoder
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.metrics import mean_absolute_error

def treinar_modelo():
    DIRETORIO_RAIZ = Path(__file__).resolve().parent.parent.parent
    CAMINHO_SILVER = DIRETORIO_RAIZ / "data" / "silver"
    CAMINHO_MODELO = DIRETORIO_RAIZ / "data" / "gold"
    
    # 1. CARREGAR DADOS
    arquivos = glob.glob(os.path.join(str(CAMINHO_SILVER), "voos_atrasados_*.csv"))
    if not arquivos:
        print("Erro: Nenhum arquivo encontrado na pasta Silver.")
        return

    print(f"Lendo {len(arquivos)} arquivos para treinamento...")
    df = pd.concat([pd.read_csv(f, sep=';') for f in arquivos], ignore_index=True)

    # 2. SELECIONAR FEATURES (O que a máquina vai olhar)
    # Vamos usar colunas que existem no seu CSV limpo
    features = ['ICAO Empresa Aérea', 'ICAO Aeródromo Origem', 
                'Clima_Precipitacao_mm', 'Clima_Vento_kmh', 'Clima_Temperatura_c']
    
    # Se você ainda não tem as colunas de clima na Silver, garanta que o 
    # seu script de enriquecimento rodou antes!
    X = df[features]
    y = df['Atraso_Saida_Minutos']

    # 3. CRIAR O PIPELINE DE PROCESSAMENTO
    # O OneHotEncoder transforma nomes (AZU, SBGL) em números para o modelo
    transformador = ColumnTransformer(transformers=[
        ('cat', OneHotEncoder(handle_unknown='ignore'), ['ICAO Empresa Aérea', 'ICAO Aeródromo Origem'])
    ], remainder='passthrough')

    # Criamos o modelo (Random Forest é ótimo para esse tipo de dado)
    modelo_pipeline = Pipeline(steps=[
        ('preprocessor', transformador),
        ('regressor', RandomForestRegressor(n_estimators=100, random_state=42))
    ])

    # 4. TREINAR
    print("Iniciando treinamento do modelo (isso pode demorar)...")
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)
    modelo_pipeline.fit(X_train, y_train)

    # 5. AVALIAR
    previsoes = modelo_pipeline.predict(X_test)
    erro = mean_absolute_error(y_test, previsoes)
    print(f"Modelo treinado! Erro médio: {erro:.2f} minutos.")

    # 6. SALVAR O CÉREBRO
    os.makedirs(CAMINHO_MODELO, exist_ok=True)
    joblib.dump(modelo_pipeline, CAMINHO_MODELO / "modelo_atrasos.pkl")
    print(f"Sucesso! 'modelo_atrasos.pkl' salvo em Gold.")

if __name__ == "__main__":
    treinar_modelo()