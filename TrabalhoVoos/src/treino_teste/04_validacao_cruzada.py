import pandas as pd
import numpy as np
from pathlib import Path
from sklearn.model_selection import StratifiedKFold
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score, precision_score, recall_score, f1_score, roc_auc_score,
    confusion_matrix
)
import matplotlib.pyplot as plt
import seaborn as sns

# ==========================================
# 1. CARREGAMENTO DOS DADOS
# ==========================================
DIRETORIO_ATUAL = Path(__file__).resolve().parent
DIRETORIO_RAIZ = DIRETORIO_ATUAL.parent.parent

CAMINHO_GOLD = DIRETORIO_RAIZ / "data" / "gold" / "dashboard_master_atrasos_2025.csv"

print("=" * 70)
print(" VALIDAÇÃO CRUZADA K-FOLD (5-Folds)")
print("=" * 70)

try:
    df = pd.read_csv(str(CAMINHO_GOLD), sep=';', encoding='utf-8')
    print(f"[✓] Base de dados carregada: {len(df)} voos")
except FileNotFoundError:
    print(f"[✗] Erro: Arquivo não encontrado em {CAMINHO_GOLD}")
    exit(1)

# ==========================================
# 2. PREPARAÇÃO DOS DADOS
# ==========================================
print("\n" + "-" * 70)
print("PREPARAÇÃO DOS DADOS")
print("-" * 70)

# Cria variável alvo
THRESHOLD_ATRASO = 15
df['alvo_atraso'] = (df['Atraso_Saida_Minutos'] >= THRESHOLD_ATRASO).astype(int)

# Seleciona features
df_features = df[[
    'ICAO Empresa Aérea',
    'ICAO Aeródromo Origem',
    'Clima_Temperatura_C',
    'Clima_Precipitacao_mm',
    'Clima_Vento_kmh'
]].copy()

df_features['alvo_atraso'] = df['alvo_atraso']

# Limpeza
df_features = df_features.dropna()

print(f"Amostras totais (após limpeza): {len(df_features)}")
print(f"Proporção de atrasos: {df_features['alvo_atraso'].mean()*100:.1f}%")

# ==========================================
# 3. CONFIGURAÇÃO DO K-FOLD
# ==========================================
print("\n" + "-" * 70)
print("CONFIGURAÇÃO DO K-FOLD")
print("-" * 70)

X = df_features.drop('alvo_atraso', axis=1)
y = df_features['alvo_atraso'].values

# StratifiedKFold para manter proporção de classes
skf = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)

print("Configurado: 5-Fold Stratified Cross-Validation")
print(f"Random state: 42 (reprodutível)")

# ==========================================
# 4. EXECUÇÃO DO K-FOLD
# ==========================================
print("\n" + "-" * 70)
print("EXECUTANDO VALIDAÇÃO CRUZADA")
print("-" * 70)

resultados_folds = []

for fold_num, (train_idx, val_idx) in enumerate(skf.split(X, y), 1):
    print(f"\n✓ Processando Fold {fold_num}/5...")
    
    # Separa treino e validação
    X_train, X_val = X.iloc[train_idx], X.iloc[val_idx]
    y_train, y_val = y[train_idx], y[val_idx]
    
    # Codificação one-hot
    X_train_encoded = pd.get_dummies(
        X_train,
        columns=['ICAO Empresa Aérea', 'ICAO Aeródromo Origem'],
        drop_first=False
    )
    
    X_val_encoded = pd.get_dummies(
        X_val,
        columns=['ICAO Empresa Aérea', 'ICAO Aeródromo Origem'],
        drop_first=False
    )
    
    # Alinha colunas
    X_val_encoded = X_val_encoded.reindex(columns=X_train_encoded.columns, fill_value=0)
    
    # Normaliza features numéricas
    numeric_cols = ['Clima_Temperatura_C', 'Clima_Precipitacao_mm', 'Clima_Vento_kmh']
    for col in numeric_cols:
        media = X_train_encoded[col].mean()
        desvio = X_train_encoded[col].std()
        if desvio > 0:
            X_train_encoded[col] = (X_train_encoded[col] - media) / desvio
            X_val_encoded[col] = (X_val_encoded[col] - media) / desvio
    
    # Treina modelo
    modelo = LogisticRegression(
        max_iter=1000,
        random_state=42,
        class_weight='balanced'
    )
    
    modelo.fit(X_train_encoded, y_train)
    
    # Predições
    y_pred = modelo.predict(X_val_encoded)
    y_pred_proba = modelo.predict_proba(X_val_encoded)[:, 1]
    
    # Cálculo de métricas
    acc = accuracy_score(y_val, y_pred)
    prec = precision_score(y_val, y_pred, zero_division=0)
    rec = recall_score(y_val, y_pred, zero_division=0)
    f1 = f1_score(y_val, y_pred, zero_division=0)
    auc = roc_auc_score(y_val, y_pred_proba)
    
    cm = confusion_matrix(y_val, y_pred)
    tn, fp, fn, tp = cm.ravel()
    
    resultado_fold = {
        'fold': fold_num,
        'n_treino': len(train_idx),
        'n_validacao': len(val_idx),
        'atrasos_treino': y_train.sum(),
        'atrasos_validacao': y_val.sum(),
        'acuracia': acc,
        'precisao': prec,
        'recall': rec,
        'f1_score': f1,
        'roc_auc': auc,
        'tn': tn,
        'fp': fp,
        'fn': fn,
        'tp': tp
    }
    
    resultados_folds.append(resultado_fold)
    
    print(f"  Treino:      {len(train_idx)} amostras ({y_train.sum()} atrasos)")
    print(f"  Validação:   {len(val_idx)} amostras ({y_val.sum()} atrasos)")
    print(f"  Acurácia:    {acc*100:.2f}%")
    print(f"  Precisão:    {prec*100:.2f}%")
    print(f"  Recall:      {rec*100:.2f}%")
    print(f"  F1-Score:    {f1*100:.2f}%")
    print(f"  ROC-AUC:     {auc*100:.2f}%")

# ==========================================
# 5. AGREGAÇÃO DOS RESULTADOS
# ==========================================
print("\n" + "=" * 70)
print(" RESULTADOS AGREGADOS")
print("=" * 70)

df_resultados = pd.DataFrame(resultados_folds)

print(f"\n┌─ ACURÁCIA")
print(f"├─ Média:    {df_resultados['acuracia'].mean()*100:.2f}%")
print(f"├─ Mediana:  {df_resultados['acuracia'].median()*100:.2f}%")
print(f"├─ Desvio:   {df_resultados['acuracia'].std()*100:.2f}%")
print(f"├─ Min:      {df_resultados['acuracia'].min()*100:.2f}%")
print(f"└─ Max:      {df_resultados['acuracia'].max()*100:.2f}%")

print(f"\n┌─ PRECISÃO")
print(f"├─ Média:    {df_resultados['precisao'].mean()*100:.2f}%")
print(f"├─ Mediana:  {df_resultados['precisao'].median()*100:.2f}%")
print(f"└─ Desvio:   {df_resultados['precisao'].std()*100:.2f}%")

print(f"\n┌─ RECALL (Sensibilidade)")
print(f"├─ Média:    {df_resultados['recall'].mean()*100:.2f}%")
print(f"├─ Mediana:  {df_resultados['recall'].median()*100:.2f}%")
print(f"└─ Desvio:   {df_resultados['recall'].std()*100:.2f}%")

print(f"\n┌─ F1-SCORE")
print(f"├─ Média:    {df_resultados['f1_score'].mean()*100:.2f}%")
print(f"├─ Mediana:  {df_resultados['f1_score'].median()*100:.2f}%")
print(f"└─ Desvio:   {df_resultados['f1_score'].std()*100:.2f}%")

print(f"\n┌─ ROC-AUC")
print(f"├─ Média:    {df_resultados['roc_auc'].mean()*100:.2f}%")
print(f"├─ Mediana:  {df_resultados['roc_auc'].median()*100:.2f}%")
print(f"└─ Desvio:   {df_resultados['roc_auc'].std()*100:.2f}%")

# ==========================================
# 6. INTERVALO DE CONFIANÇA
# ==========================================
print("\n" + "-" * 70)
print("INTERVALO DE CONFIANÇA 95%")
print("-" * 70)

from scipy import stats

def intervalo_confianca(dados, confianca=0.95):
    n = len(dados)
    media = dados.mean()
    desvio = dados.std()
    erro_padrao = desvio / np.sqrt(n)
    
    # Usa distribuição t (pois n < 30)
    t_critico = stats.t.ppf((1 + confianca) / 2, df=n-1)
    
    margem = t_critico * erro_padrao
    
    return media, media - margem, media + margem

ac_media, ac_inf, ac_sup = intervalo_confianca(df_resultados['acuracia'])
prec_media, prec_inf, prec_sup = intervalo_confianca(df_resultados['precisao'])
rec_media, rec_inf, rec_sup = intervalo_confianca(df_resultados['recall'])
f1_media, f1_inf, f1_sup = intervalo_confianca(df_resultados['f1_score'])

print(f"\nAcurácia:  {ac_media*100:.2f}% [{ac_inf*100:.2f}%, {ac_sup*100:.2f}%]")
print(f"Precisão:  {prec_media*100:.2f}% [{prec_inf*100:.2f}%, {prec_sup*100:.2f}%]")
print(f"Recall:    {rec_media*100:.2f}% [{rec_inf*100:.2f}%, {rec_sup*100:.2f}%]")
print(f"F1-Score:  {f1_media*100:.2f}% [{f1_inf*100:.2f}%, {f1_sup*100:.2f}%]")

# ==========================================
# 7. MATRIZ DE CONFUSÃO AGREGADA
# ==========================================
print("\n" + "-" * 70)
print("MATRIZ DE CONFUSÃO AGREGADA")
print("-" * 70)

tn_total = df_resultados['tn'].sum()
fp_total = df_resultados['fp'].sum()
fn_total = df_resultados['fn'].sum()
tp_total = df_resultados['tp'].sum()

print(f"\nTN (True Negatives):  {tn_total:>6}")
print(f"FP (False Positives): {fp_total:>6}")
print(f"FN (False Negatives): {fn_total:>6}")
print(f"TP (True Positives):  {tp_total:>6}")

# ==========================================
# 8. SALVAMENTO DOS RESULTADOS
# ==========================================
print("\n" + "-" * 70)
print("SALVAMENTO DOS RESULTADOS")
print("-" * 70)

pasta_resultados = DIRETORIO_RAIZ / "results"
pasta_resultados.mkdir(parents=True, exist_ok=True)

# Salva resultados detalhados
caminho_kfold = pasta_resultados / "kfold_resultados.csv"
df_resultados.to_csv(str(caminho_kfold), sep=';', index=False, encoding='utf-8')
print(f"[✓] Resultados K-Fold salvos em: {caminho_kfold}")

# Salva resumo estatístico
resumo_stats = pd.DataFrame({
    'Métrica': ['Acurácia', 'Precisão', 'Recall', 'F1-Score', 'ROC-AUC'],
    'Média': [
        df_resultados['acuracia'].mean(),
        df_resultados['precisao'].mean(),
        df_resultados['recall'].mean(),
        df_resultados['f1_score'].mean(),
        df_resultados['roc_auc'].mean()
    ],
    'Mediana': [
        df_resultados['acuracia'].median(),
        df_resultados['precisao'].median(),
        df_resultados['recall'].median(),
        df_resultados['f1_score'].median(),
        df_resultados['roc_auc'].median()
    ],
    'Desvio_Padrao': [
        df_resultados['acuracia'].std(),
        df_resultados['precisao'].std(),
        df_resultados['recall'].std(),
        df_resultados['f1_score'].std(),
        df_resultados['roc_auc'].std()
    ],
    'Min': [
        df_resultados['acuracia'].min(),
        df_resultados['precisao'].min(),
        df_resultados['recall'].min(),
        df_resultados['f1_score'].min(),
        df_resultados['roc_auc'].min()
    ],
    'Max': [
        df_resultados['acuracia'].max(),
        df_resultados['precisao'].max(),
        df_resultados['recall'].max(),
        df_resultados['f1_score'].max(),
        df_resultados['roc_auc'].max()
    ]
})

caminho_resumo = pasta_resultados / "kfold_resumo_estatistico.csv"
resumo_stats.to_csv(str(caminho_resumo), sep=';', index=False, encoding='utf-8')
print(f"[✓] Resumo estatístico salvo em: {caminho_resumo}")

# ==========================================
# RESUMO FINAL
# ==========================================
print("\n" + "=" * 70)
print(" RESUMO FINAL - VALIDAÇÃO CRUZADA")
print("=" * 70)

print(f"""
✓ Método: 5-Fold Stratified Cross-Validation
✓ Total de amostras: {len(df_features):,}
✓ Proporção de atrasos: {y.mean()*100:.1f}%

┏━ DESEMPENHO (Média dos 5 Folds)
┃ Acurácia:       {df_resultados['acuracia'].mean()*100:>6.2f}% (±{df_resultados['acuracia'].std()*100:.2f}%)
┃ Precisão:       {df_resultados['precisao'].mean()*100:>6.2f}% (±{df_resultados['precisao'].std()*100:.2f}%)
┃ Recall:         {df_resultados['recall'].mean()*100:>6.2f}% (±{df_resultados['recall'].std()*100:.2f}%)
┃ F1-Score:       {df_resultados['f1_score'].mean()*100:>6.2f}% (±{df_resultados['f1_score'].std()*100:.2f}%)
┃ ROC-AUC:        {df_resultados['roc_auc'].mean()*100:>6.2f}% (±{df_resultados['roc_auc'].std()*100:.2f}%)
┗━

Interpretação:
  ✓ Este é o desempenho ESPERADO em novos dados
  ✓ O desvio padrão mostra consistência do modelo
  ✓ Se desvio baixo (<5%): modelo é estável
  ✓ Se desvio alto: dados ou modelo podem ser instáveis

Próximos passos:
  1. Comparar com desempenho no teste (03_avaliar_acuracia.py)
  2. Ajustar hiperparâmetros se necessário
  3. Investigar folds com baixo desempenho
""")

print("=" * 70)