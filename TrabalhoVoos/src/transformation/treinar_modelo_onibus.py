import pandas as pd
import glob
import os
import joblib
from pathlib import Path
from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestRegressor
from sklearn.preprocessing import OneHotEncoder
from sklearn.impute import SimpleImputer
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.metrics import mean_absolute_error

def treinar_modelo():
    print("=" * 50)
    print(" INICIANDO TREINAMENTO DO MODELO DE ML — ÔNIBUS")
    print("=" * 50)

    DIRETORIO_RAIZ = Path(__file__).resolve().parent.parent.parent
    CAMINHO_CSV    = DIRETORIO_RAIZ / "data" / "gold" / "viagens_com_atraso.csv"
    CAMINHO_MODELO = DIRETORIO_RAIZ / "data" / "gold"

    if not CAMINHO_CSV.exists():
        print(f"Erro: arquivo não encontrado em {CAMINHO_CSV}")
        print("Execute 'python main_antt.py atrasos' primeiro.")
        return

    print(f"Lendo {CAMINHO_CSV.name}...")
    df = pd.read_csv(CAMINHO_CSV, low_memory=False)

    # ── Calcular minutos de atraso ─────────────────────────────────────────────
    df["data_hora_programada"] = pd.to_datetime(df["data_hora_programada"], errors="coerce")
    df["data_inicio_viagem"]   = pd.to_datetime(df["data_inicio_viagem"],   errors="coerce")
    df["minutos_atraso"] = (
        (df["data_inicio_viagem"] - df["data_hora_programada"])
        .dt.total_seconds()
        .div(60)
        .clip(lower=0)
    )
    # Viagens sem atraso ficam com 0
    df.loc[df["houve_atraso"] == False, "minutos_atraso"] = 0

    # ── Features ───────────────────────────────────────────────────────────────
    FEATURES_CAT = ["uf_destino", "periodo_dia"]
    FEATURES_NUM = [
        "nu_linha", "tipo_viagem", "sentido_linha",
        "dist_municipio_km",
        "temp_media_c", "precipitacao_mm", "chuva_mm", "vento_max_kmh",
    ]
    TARGET = "minutos_atraso"

    todas_features = FEATURES_CAT + FEATURES_NUM
    df = df.dropna(subset=["uf_destino", "periodo_dia", "dist_municipio_km", TARGET])

    total_antes = len(df)
    limite_max  = df[TARGET].quantile(0.95)
    df = df[df[TARGET] <= limite_max]
    print(f"Outliers removidos: {total_antes - len(df)} viagens com atraso > {limite_max:.0f} min.")
    print(f"Treinando com {len(df):,} viagens...\n")

    X = df[todas_features]
    y = df[TARGET]

    # ── Pipeline ───────────────────────────────────────────────────────────────
    transformador = ColumnTransformer(transformers=[
        ("cat", OneHotEncoder(handle_unknown="ignore"), FEATURES_CAT),
        ("num", SimpleImputer(strategy="median"),       FEATURES_NUM),
    ])

    modelo_pipeline = Pipeline(steps=[
        ("preprocessor", transformador),
        ("regressor",    RandomForestRegressor(n_estimators=100, random_state=42, n_jobs=-1)),
    ])

    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)

    print("Treinando a Random Forest... (pode levar alguns segundos)")
    modelo_pipeline.fit(X_train, y_train)

    erro = mean_absolute_error(y_test, modelo_pipeline.predict(X_test))
    print("-" * 50)
    print(f"Modelo treinado com sucesso!")
    print(f"Margem de Erro Média: +/- {erro:.2f} minutos.")
    print("-" * 50)

    os.makedirs(CAMINHO_MODELO, exist_ok=True)
    destino = CAMINHO_MODELO / "modelo_atrasos_onibus.pkl"
    joblib.dump(modelo_pipeline, destino)
    print(f"Modelo salvo em: {destino}")

if __name__ == "__main__":
    treinar_modelo()
