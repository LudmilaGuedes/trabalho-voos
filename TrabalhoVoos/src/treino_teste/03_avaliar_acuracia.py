import pandas as pd
import numpy as np
import pickle
import glob
from pathlib import Path
from sklearn.metrics import (
    accuracy_score, precision_score, recall_score, f1_score, roc_auc_score,
    confusion_matrix, classification_report, roc_curve, auc
)
import matplotlib.pyplot as plt
import seaborn as sns

# ==========================================
# 1. CARREGAMENTO DOS DADOS
# ==========================================
DIRETORIO_ATUAL = Path(__file__).resolve().parent
DIRETORIO_RAIZ = DIRETORIO_ATUAL.parent.parent

CAMINHO_TEST = DIRETORIO_RAIZ / "data" / "processed" / "dados_teste.csv"
PASTA_MODELOS = DIRETORIO_RAIZ / "models"

print("=" * 70)
print(" AVALIAÇÃO DO MODELO NO CONJUNTO DE TESTE")
print("=" * 70)

# Carrega dados de teste
try:
    df_test = pd.read_csv(str(CAMINHO_TEST), sep=';', encoding='utf-8')
    print(f"[✓] Dados de teste carregados: {len(df_test)} voos")
except FileNotFoundError:
    print(f"[✗] Erro: Execute primeiro o script 01_preparacao_treino_teste.py")
    exit(1)

# Busca o modelo mais recente
arquivos_modelo = sorted(glob.glob(str(PASTA_MODELOS / "modelo_logistic_regression_*.pkl")))
if not arquivos_modelo:
    print(f"[✗] Erro: Nenhum modelo encontrado em {PASTA_MODELOS}")
    print("    Execute primeiro o script 02_treinar_modelo.py")
    exit(1)

caminho_modelo = arquivos_modelo[-1]  # Mais recente
print(f"[✓] Modelo carregado: {Path(caminho_modelo).name}")

# Carrega modelo
with open(caminho_modelo, 'rb') as f:
    artifacts = pickle.load(f)
    modelo = artifacts['modelo']
    feature_names = artifacts['feature_names']
    scaler_stats = artifacts['scaler_stats']
    print(f"[✓] Modelo treinado em: {artifacts['training_date']}")
    print(f"    Acurácia no treino: {artifacts['training_accuracy']*100:.2f}%")

# ==========================================
# 2. PREPARAÇÃO DOS DADOS DE TESTE
# ==========================================
print("\n" + "-" * 70)
print("PREPARAÇÃO DOS DADOS DE TESTE")
print("-" * 70)

# Cria cópia
df_modelo = df_test.copy()

# Separa features e alvo
y_test = df_modelo['alvo_atraso'].values
X_test_raw = df_modelo.drop('alvo_atraso', axis=1).copy()

# Codificação one-hot (igual ao treino)
X_test = pd.get_dummies(
    X_test_raw,
    columns=['ICAO Empresa Aérea', 'ICAO Aeródromo Origem'],
    drop_first=False
)

# Alinha com as colunas do modelo treinado
X_test = X_test.reindex(columns=feature_names, fill_value=0)

# Normaliza (usando stats do treino)
numeric_cols = ['Clima_Temperatura_C', 'Clima_Precipitacao_mm', 'Clima_Vento_kmh']
for col in numeric_cols:
    media = scaler_stats[col]['mean']
    desvio = scaler_stats[col]['std']
    if desvio > 0:
        X_test[col] = (X_test_raw[col] - media) / desvio

print(f"Features alinhadas com modelo: {X_test.shape[1]}")
print(f"Amostras de teste: {len(X_test)}")

# ==========================================
# 3. PREDIÇÕES
# ==========================================
print("\n" + "-" * 70)
print("GERANDO PREDIÇÕES")
print("-" * 70)

# Predições de classe
y_pred_test = modelo.predict(X_test)

# Predições de probabilidade
y_pred_proba_test = modelo.predict_proba(X_test)[:, 1]

print(f"[✓] Predições geradas para {len(y_pred_test)} amostras")

# ==========================================
# 4. MÉTRICAS DE AVALIAÇÃO
# ==========================================
print("\n" + "-" * 70)
print("MÉTRICAS DE DESEMPENHO (CONJUNTO DE TESTE)")
print("-" * 70)

acc_test = accuracy_score(y_test, y_pred_test)
prec_test = precision_score(y_test, y_pred_test, zero_division=0)
rec_test = recall_score(y_test, y_pred_test, zero_division=0)
f1_test = f1_score(y_test, y_pred_test, zero_division=0)
auc_test = roc_auc_score(y_test, y_pred_proba_test)

print(f"\n┌─ MÉTRICAS PRINCIPAIS")
print(f"├─ Acurácia:      {acc_test:.4f} ({acc_test*100:.2f}%)")
print(f"├─ Precisão:      {prec_test:.4f} ({prec_test*100:.2f}%)")
print(f"├─ Recall (TPR):  {rec_test:.4f} ({rec_test*100:.2f}%)")
print(f"├─ F1-Score:      {f1_test:.4f}")
print(f"└─ ROC-AUC:       {auc_test:.4f}")

# Matriz de confusão
cm = confusion_matrix(y_test, y_pred_test)
tn, fp, fn, tp = cm.ravel()

print(f"\n┌─ MATRIZ DE CONFUSÃO")
print(f"│  Predito: Negativo  Positivo")
print(f"├─ Real: Negativo   {tn:>6}   {fp:>6}")
print(f"│        Positivo   {fn:>6}   {tp:>6}")
print(f"└─")

# Métricas derivadas
especificidade = tn / (tn + fp) if (tn + fp) > 0 else 0
sensibilidade = tp / (tp + fn) if (tp + fn) > 0 else 0
taxa_falsos_positivos = fp / (fp + tn) if (fp + tn) > 0 else 0
taxa_falsos_negativos = fn / (fn + tp) if (fn + tp) > 0 else 0

print(f"\n┌─ MÉTRICAS DERIVADAS")
print(f"├─ Sensibilidade (TP Rate):   {sensibilidade:.4f} ({sensibilidade*100:.2f}%)")
print(f"├─ Especificidade (TN Rate):  {especificidade:.4f} ({especificidade*100:.2f}%)")
print(f"├─ False Positive Rate (FPR): {taxa_falsos_positivos:.4f} ({taxa_falsos_positivos*100:.2f}%)")
print(f"├─ False Negative Rate (FNR): {taxa_falsos_negativos:.4f} ({taxa_falsos_negativos*100:.2f}%)")
print(f"└─")

# ==========================================
# 5. RELATÓRIO DE CLASSIFICAÇÃO
# ==========================================
print("\n" + "-" * 70)
print("RELATÓRIO DE CLASSIFICAÇÃO")
print("-" * 70)

print("\n" + classification_report(
    y_test, y_pred_test,
    target_names=['No Time (0)', 'Atraso (1)'],
    digits=4
))

# ==========================================
# 6. ANÁLISE POR DISTRIBUIÇÃO DE PROBABILIDADE
# ==========================================
print("\n" + "-" * 70)
print("ANÁLISE DE CONFIANÇA DAS PREDIÇÕES")
print("-" * 70)

print(f"\nDistribuição de probabilidades preditas:")
print(f"  Min: {y_pred_proba_test.min():.4f}")
print(f"  Max: {y_pred_proba_test.max():.4f}")
print(f"  Mean: {y_pred_proba_test.mean():.4f}")
print(f"  Median: {np.median(y_pred_proba_test):.4f}")

# Predições com alta confiança (>80% ou <20%)
alta_confianca = (y_pred_proba_test > 0.8) | (y_pred_proba_test < 0.2)
print(f"\nPredições com alta confiança (prob > 0.8 ou < 0.2): {alta_confianca.sum()} ({alta_confianca.sum()/len(y_pred_proba_test)*100:.1f}%)")

# Predições com baixa confiança (40%-60%)
baixa_confianca = (y_pred_proba_test >= 0.4) & (y_pred_proba_test <= 0.6)
print(f"Predições com baixa confiança (prob 40-60%): {baixa_confianca.sum()} ({baixa_confianca.sum()/len(y_pred_proba_test)*100:.1f}%)")

# ==========================================
# 7. COMPARAÇÃO TREINO vs TESTE
# ==========================================
print("\n" + "-" * 70)
print("COMPARAÇÃO: TREINO vs TESTE")
print("-" * 70)

print(f"\n┌─ ACURÁCIA")
print(f"├─ Treino: {artifacts['training_accuracy']*100:.2f}%")
print(f"├─ Teste:  {acc_test*100:.2f}%")
diferenca_acc = (artifacts['training_accuracy'] - acc_test) * 100
print(f"└─ Diferença: {diferenca_acc:.2f}pp")

if abs(diferenca_acc) > 10:
    print(f"\n⚠️  AVISO: Diferença grande entre treino e teste!")
    print(f"   Possível overfitting ou problemas de distribuição de dados.")

# ==========================================
# 8. SALVAMENTO DE RESULTADOS
# ==========================================
print("\n" + "-" * 70)
print("SALVAMENTO DOS RESULTADOS")
print("-" * 70)

pasta_resultados = DIRETORIO_RAIZ / "results"
pasta_resultados.mkdir(parents=True, exist_ok=True)

# Salva relatório de avaliação
relatorio = {
    'Data_Avaliacao': pd.Timestamp.now().isoformat(),
    'Modelo': Path(caminho_modelo).name,
    'Amostras_Teste': len(y_test),
    'Acuracia_Treino_%': artifacts['training_accuracy'] * 100,
    'Acuracia_Teste_%': acc_test * 100,
    'Precisao_%': prec_test * 100,
    'Recall_%': rec_test * 100,
    'F1_Score_%': f1_test * 100,
    'ROC_AUC_%': auc_test * 100,
    'Sensibilidade_%': sensibilidade * 100,
    'Especificidade_%': especificidade * 100,
    'FPR_%': taxa_falsos_positivos * 100,
    'FNR_%': taxa_falsos_negativos * 100,
    'TrueNegatives': int(tn),
    'FalsePositives': int(fp),
    'FalseNegatives': int(fn),
    'TruePositives': int(tp)
}

df_relatorio = pd.DataFrame([relatorio])
caminho_relatorio = pasta_resultados / "avaliacao_modelo.csv"
df_relatorio.to_csv(str(caminho_relatorio), sep=';', index=False, encoding='utf-8')
print(f"[✓] Relatório salvo em: {caminho_relatorio}")

# Salva predições
df_predicoes = pd.DataFrame({
    'Y_Real': y_test,
    'Y_Predito': y_pred_test,
    'Probabilidade_Atraso': y_pred_proba_test,
    'Confianca_Predicao': np.where(
        y_pred_proba_test > 0.5,
        y_pred_proba_test,
        1 - y_pred_proba_test
    )
})

caminho_predicoes = pasta_resultados / "predicoes_teste.csv"
df_predicoes.to_csv(str(caminho_predicoes), sep=';', index=False, encoding='utf-8')
print(f"[✓] Predições salvas em: {caminho_predicoes}")

# ==========================================
# RESUMO FINAL
# ==========================================
print("\n" + "=" * 70)
print(" RESUMO DA AVALIAÇÃO")
print("=" * 70)

print(f"""
✓ Amostras de teste: {len(y_test):,}
✓ Atrasos no teste: {y_test.sum()} ({y_test.sum()/len(y_test)*100:.1f}%)

┏━ DESEMPENHO DO MODELO
┃ Acurácia:        {acc_test*100:>6.2f}%
┃ Precisão:        {prec_test*100:>6.2f}%
┃ Recall:          {rec_test*100:>6.2f}%
┃ F1-Score:        {f1_test*100:>6.2f}%
┃ ROC-AUC:         {auc_test*100:>6.2f}%
┗━

Interpretação:
  - Acurácia: Percentual total de predições corretas
  - Precisão: De todos que predissemos atraso, quantos realmente tiveram?
  - Recall: De todos os atrasos reais, quantos conseguimos detectar?
  - F1-Score: Média harmônica entre precisão e recall
  - ROC-AUC: Capacidade de discriminação entre classes

Recomendações:
  1. Se Recall baixo: modelo está perdendo atrasos (falso negativo)
  2. Se Precisão baixa: modelo está alertando para não-atrasos (falso positivo)
  3. Verificar confusão_matrix para análise detalhada
""")

print("=" * 70)