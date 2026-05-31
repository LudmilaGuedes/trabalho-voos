"""
Avalia o modelo de previsão de atrasos de ônibus (modelo_atrasos_onibus.pkl).

Métricas calculadas:
  - MAE  : erro médio absoluto em minutos
  - RMSE : raiz do erro quadrático médio
  - R²   : coeficiente de determinação
  - Acurácia de classificação: % de acerto em prever SE houve atraso (sim/não)
  - Precisão por faixa: % de previsões com erro < 5, 10 e 15 minutos

O conjunto de teste é o mesmo 20% reservado durante o treino (random_state=42),
garantindo que o modelo nunca viu esses dados.
"""

import pandas as pd
import joblib
import numpy as np
from pathlib import Path
from sklearn.model_selection import train_test_split
from sklearn.metrics import (
    mean_absolute_error,
    mean_squared_error,
    r2_score,
    accuracy_score,
    classification_report,
)

# ── Caminhos ──────────────────────────────────────────────────────────────────

DIRETORIO_RAIZ = Path(__file__).resolve().parent.parent.parent
CAMINHO_CSV    = DIRETORIO_RAIZ / "data" / "gold" / "viagens_com_atraso.csv"
CAMINHO_MODELO = DIRETORIO_RAIZ / "data" / "gold" / "modelo_atrasos_onibus.pkl"

FEATURES_CAT = ["uf_destino", "periodo_dia"]
FEATURES_NUM = [
    "nu_linha", "tipo_viagem", "sentido_linha",
    "dist_municipio_km",
    "temp_media_c", "precipitacao_mm", "chuva_mm", "vento_max_kmh",
]
TARGET = "minutos_atraso"


# ── Preparação dos dados (idêntica ao treino) ─────────────────────────────────

def preparar_dados() -> tuple[pd.DataFrame, pd.Series]:
    df = pd.read_csv(CAMINHO_CSV, low_memory=False)

    df["data_hora_programada"] = pd.to_datetime(df["data_hora_programada"], errors="coerce")
    df["data_inicio_viagem"]   = pd.to_datetime(df["data_inicio_viagem"],   errors="coerce")
    df[TARGET] = (
        (df["data_inicio_viagem"] - df["data_hora_programada"])
        .dt.total_seconds()
        .div(60)
        .clip(lower=0)
    )
    df.loc[df["houve_atraso"] == False, TARGET] = 0

    df = df.dropna(subset=["uf_destino", "periodo_dia", "dist_municipio_km", TARGET])

    limite_max = df[TARGET].quantile(0.95)
    df = df[df[TARGET] <= limite_max]

    X = df[FEATURES_CAT + FEATURES_NUM]
    y = df[TARGET]
    return X, y


# ── Métricas ──────────────────────────────────────────────────────────────────

def avaliar(modelo, X_test: pd.DataFrame, y_test: pd.Series):
    y_pred = modelo.predict(X_test)
    y_pred = np.maximum(y_pred, 0)

    mae  = mean_absolute_error(y_test, y_pred)
    rmse = np.sqrt(mean_squared_error(y_test, y_pred))
    r2   = r2_score(y_test, y_pred)

    # ── Classificação binária: atrasou ou não ─────────────────────────────────
    y_test_bin = (y_test > 0).astype(int)
    y_pred_bin = (y_pred > 0).astype(int)
    acc_bin    = accuracy_score(y_test_bin, y_pred_bin)

    # ── Precisão por faixa de erro ────────────────────────────────────────────
    erros = np.abs(y_test.values - y_pred)
    dentro_5  = (erros <= 5).mean()  * 100
    dentro_10 = (erros <= 10).mean() * 100
    dentro_15 = (erros <= 15).mean() * 100

    # ── Relatório ─────────────────────────────────────────────────────────────
    sep = "=" * 50
    print(f"\n{sep}")
    print("  AVALIAÇÃO DO MODELO — ÔNIBUS ANTT")
    print(sep)
    print(f"  Amostras de teste : {len(y_test):,}")
    print()

    print("  [Regressão — minutos de atraso]")
    print(f"  MAE              : {mae:.2f} min")
    print(f"  RMSE             : {rmse:.2f} min")
    print(f"  R²               : {r2:.4f}")
    print()

    print("  [Classificação — atrasou sim/não]")
    print(f"  Acurácia         : {acc_bin * 100:.1f}%")
    print()
    print(classification_report(
        y_test_bin, y_pred_bin,
        target_names=["Sem atraso", "Com atraso"],
        digits=3,
    ))

    print("  [Precisão por faixa de erro absoluto]")
    print(f"  Erro ≤  5 min    : {dentro_5:.1f}% das previsões")
    print(f"  Erro ≤ 10 min    : {dentro_10:.1f}% das previsões")
    print(f"  Erro ≤ 15 min    : {dentro_15:.1f}% das previsões")
    print(sep)

    # ── Amostra de previsões vs real ──────────────────────────────────────────
    print("\n  [Amostra: 10 previsões vs real]")
    print(f"  {'Real (min)':>12}  {'Previsto (min)':>16}  {'Erro (min)':>12}")
    print(f"  {'-'*44}")
    for real, prev in zip(y_test.values[:10], y_pred[:10]):
        print(f"  {real:>12.1f}  {prev:>16.1f}  {abs(real - prev):>12.1f}")
    print()


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    if not CAMINHO_CSV.exists():
        print(f"Erro: CSV não encontrado em {CAMINHO_CSV}")
        print("Execute 'python main_antt.py atrasos' primeiro.")
        return

    if not CAMINHO_MODELO.exists():
        print(f"Erro: modelo não encontrado em {CAMINHO_MODELO}")
        print("Execute 'python treinar_modelo_onibus.py' primeiro.")
        return

    print("Carregando dados...")
    X, y = preparar_dados()

    # Mesma divisão usada no treino → test set nunca visto pelo modelo
    _, X_test, _, y_test = train_test_split(X, y, test_size=0.2, random_state=42)

    print(f"Carregando modelo de {CAMINHO_MODELO.name}...")
    modelo = joblib.load(CAMINHO_MODELO)

    avaliar(modelo, X_test, y_test)


if __name__ == "__main__":
    main()
