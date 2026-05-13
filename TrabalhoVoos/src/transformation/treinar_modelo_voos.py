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
    print("="*50)
    print(" INICIANDO TREINAMENTO DO MODELO DE ML")
    print("="*50)

    # 1. AJUSTE DE CAMINHOS (Corrigido para a sua estrutura do VS Code)
    DIRETORIO_ATUAL = Path(__file__).resolve()
    DIRETORIO_RAIZ = DIRETORIO_ATUAL.parent.parent.parent
    
    CAMINHO_SILVER = DIRETORIO_RAIZ / "data" / "silver"
    CAMINHO_MODELO = DIRETORIO_RAIZ / "data" / "gold"
    

    # 2. CARREGAR DADOS (Filtrado apenas para ACN)
    padrao = os.path.join(str(CAMINHO_SILVER), "voos_atrasados_final_ACN.csv")
    arquivos = glob.glob(padrao)
    
    if not arquivos:
        print(f"Erro: Nenhum arquivo final com clima encontrado em {CAMINHO_SILVER}.")
        return

    print(f"Lendo {len(arquivos)} arquivo(s) para treinamento...")
    df = pd.concat([pd.read_csv(f, sep=';', encoding='utf-8') for f in arquivos], ignore_index=True)

    # 3. SELECIONAR FEATURES (As colunas exatas)
    features = [
        'ICAO Empresa Aérea', 
        'ICAO Aeródromo Origem', 
        'Clima_Precipitacao_mm', 
        'Clima_Vento_kmh', 
        'Clima_Temperatura_C'  # 'C' maiúsculo corrigido!
    ]
    
    # 4. LIMPEZA DE DADOS PARCIAIS
    total_antes = len(df)
    df = df.dropna(subset=features)
    total_depois = len(df)
    print(f"Dados limpos: {total_antes - total_depois} voos sem clima foram ignorados.")

    # ====================================================
    # 4.5 TRATAMENTO DE OUTLIERS (O Segredo da Precisão)
    # ====================================================
    total_antes_outliers = len(df)
    
    # Calcula o limite de 95% (ignora os 5% de atrasos mais absurdos)
    limite_maximo = df['Atraso_Saida_Minutos'].quantile(0.95)
    
    # Filtra o dataframe para manter apenas voos abaixo desse limite
    df = df[df['Atraso_Saida_Minutos'] <= limite_maximo]
    
    total_depois_outliers = len(df)
    print(f"Outliers removidos: {total_antes_outliers - total_depois_outliers} voos com atrasos extremos (> {limite_maximo:.0f} minutos).")
    print(f"Treinando com {total_depois_outliers} voos perfeitamente válidos...\n")
    # ====================================================

    X = df[features]
    y = df['Atraso_Saida_Minutos']

    # 5. CRIAR O PIPELINE DE PROCESSAMENTO E MODELO
    transformador = ColumnTransformer(transformers=[
        ('cat', OneHotEncoder(handle_unknown='ignore'), ['ICAO Empresa Aérea', 'ICAO Aeródromo Origem'])
    ], remainder='passthrough')

    modelo_pipeline = Pipeline(steps=[
        ('preprocessor', transformador),
        ('regressor', RandomForestRegressor(n_estimators=100, random_state=42, n_jobs=-1)) # n_jobs=-1 usa todo o PC
    ])

    # 6. TREINAR E AVALIAR
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)
    
    print("Treinando a Random Forest... (Isso pode levar alguns segundos)")
    modelo_pipeline.fit(X_train, y_train)

    previsoes = modelo_pipeline.predict(X_test)
    erro = mean_absolute_error(y_test, previsoes)
    
    print("-" * 50)
    print(f"Modelo treinado com sucesso!")
    print(f"Margem de Erro Média: +/- {erro:.2f} minutos.")
    print("-" * 50)

    # 7. SALVAR O "CÉREBRO" NA PASTA GOLD
    os.makedirs(CAMINHO_MODELO, exist_ok=True)
    caminho_salvar = CAMINHO_MODELO / "modelo_atrasos.pkl"
    joblib.dump(modelo_pipeline, caminho_salvar)
    print(f" Arquivo 'modelo_atrasos.pkl' salvo na pasta Gold!")

if __name__ == "__main__":
    treinar_modelo()