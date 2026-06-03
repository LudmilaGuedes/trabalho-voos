import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
from pathlib import Path
from sklearn.metrics import confusion_matrix, roc_curve, auc
import glob

# ==========================================
# 1. CARREGAMENTO DOS DADOS
# ==========================================
DIRETORIO_ATUAL = Path(__file__).resolve().parent
DIRETORIO_RAIZ = DIRETORIO_ATUAL.parent.parent

CAMINHO_PREDICOES = DIRETORIO_RAIZ / "results" / "predicoes_teste.csv"
CAMINHO_KFOLD = DIRETORIO_RAIZ / "results" / "kfold_resultados.csv"

print("=" * 70)
print(" VISUALIZAÇÃO DE DIAGNÓSTICO DO MODELO")
print("=" * 70)

pasta_graficos = DIRETORIO_RAIZ / "results" / "graficos"
pasta_graficos.mkdir(parents=True, exist_ok=True)

# ==========================================
# 2. CARREGAMENTO E PREPARAÇÃO
# ==========================================
try:
    df_pred = pd.read_csv(str(CAMINHO_PREDICOES), sep=';', encoding='utf-8')
    print(f"[✓] Predições carregadas: {len(df_pred)} amostras")
except FileNotFoundError:
    print(f"[✗] Erro: Execute 03_avaliar_acuracia.py primeiro")
    exit(1)

try:
    df_kfold = pd.read_csv(str(CAMINHO_KFOLD), sep=';', encoding='utf-8')
    print(f"[✓] K-Fold carregado: {len(df_kfold)} folds")
    tem_kfold = True
except FileNotFoundError:
    print(f"[⚠] K-Fold não encontrado")
    tem_kfold = False

# ==========================================
# 3. GRÁFICO 1: CONFUSION MATRIX
# ==========================================
print("\n[1/5] Gerando Confusion Matrix...")

cm = confusion_matrix(df_pred['Y_Real'], df_pred['Y_Predito'])

fig, ax = plt.subplots(figsize=(8, 6))
sns.heatmap(
    cm,
    annot=True,
    fmt='d',
    cmap='Blues',
    cbar=False,
    xticklabels=['No Time', 'Atraso'],
    yticklabels=['No Time', 'Atraso'],
    ax=ax
)

ax.set_xlabel('Predito', fontsize=12, fontweight='bold')
ax.set_ylabel('Real', fontsize=12, fontweight='bold')
ax.set_title('Matriz de Confusão - Conjunto de Teste', fontsize=14, fontweight='bold')

# Adiciona valores calculados
tn, fp, fn, tp = cm.ravel()
acc = (tp + tn) / (tp + tn + fp + fn)
sens = tp / (tp + fn) if (tp + fn) > 0 else 0
spec = tn / (tn + fp) if (tn + fp) > 0 else 0

textstr = f'Acurácia: {acc:.1%}\nSensibilidade: {sens:.1%}\nEspecificidade: {spec:.1%}'
ax.text(1.5, -0.3, textstr, transform=ax.transAxes, fontsize=10,
        verticalalignment='top', bbox=dict(boxstyle='round', facecolor='wheat', alpha=0.5))

plt.tight_layout()
plt.savefig(str(pasta_graficos / '01_confusion_matrix.png'), dpi=300, bbox_inches='tight')
plt.close()

print(f"   ✓ Salvo: 01_confusion_matrix.png")

# ==========================================
# 4. GRÁFICO 2: ROC CURVE
# ==========================================
print("[2/5] Gerando ROC Curve...")

fpr, tpr, thresholds = roc_curve(df_pred['Y_Real'], df_pred['Probabilidade_Atraso'])
roc_auc = auc(fpr, tpr)

fig, ax = plt.subplots(figsize=(8, 6))

ax.plot(fpr, tpr, color='darkorange', lw=2.5,
        label=f'ROC Curve (AUC = {roc_auc:.3f})')
ax.plot([0, 1], [0, 1], color='navy', lw=2, linestyle='--', label='Random Classifier (AUC = 0.5)')

ax.set_xlim([0.0, 1.0])
ax.set_ylim([0.0, 1.05])
ax.set_xlabel('False Positive Rate (Taxa de Falsos Positivos)', fontsize=11, fontweight='bold')
ax.set_ylabel('True Positive Rate (Sensibilidade)', fontsize=11, fontweight='bold')
ax.set_title('ROC Curve - Desempenho do Classificador', fontsize=14, fontweight='bold')
ax.legend(loc="lower right", fontsize=10)
ax.grid(alpha=0.3)

plt.tight_layout()
plt.savefig(str(pasta_graficos / '02_roc_curve.png'), dpi=300, bbox_inches='tight')
plt.close()

print(f"   ✓ Salvo: 02_roc_curve.png")

# ==========================================
# 5. GRÁFICO 3: DISTRIBUIÇÃO DE PROBABILIDADES
# ==========================================
print("[3/5] Gerando Distribuição de Probabilidades...")

fig, axes = plt.subplots(1, 2, figsize=(14, 5))

# Histograma geral
axes[0].hist(df_pred['Probabilidade_Atraso'], bins=50, color='steelblue', edgecolor='black', alpha=0.7)
axes[0].axvline(0.5, color='red', linestyle='--', linewidth=2, label='Limiar de Decisão (0.5)')
axes[0].set_xlabel('Probabilidade Predita', fontsize=11, fontweight='bold')
axes[0].set_ylabel('Frequência', fontsize=11, fontweight='bold')
axes[0].set_title('Distribuição de Probabilidades - Todas as Amostras', fontsize=12, fontweight='bold')
axes[0].legend()
axes[0].grid(alpha=0.3)

# Separado por classe real
prob_negativo = df_pred[df_pred['Y_Real'] == 0]['Probabilidade_Atraso']
prob_positivo = df_pred[df_pred['Y_Real'] == 1]['Probabilidade_Atraso']

axes[1].hist(prob_negativo, bins=40, alpha=0.6, label='Real: No Time', color='green', edgecolor='black')
axes[1].hist(prob_positivo, bins=40, alpha=0.6, label='Real: Atraso', color='red', edgecolor='black')
axes[1].axvline(0.5, color='black', linestyle='--', linewidth=2, label='Limiar (0.5)')
axes[1].set_xlabel('Probabilidade Predita', fontsize=11, fontweight='bold')
axes[1].set_ylabel('Frequência', fontsize=11, fontweight='bold')
axes[1].set_title('Distribuição por Classe Real', fontsize=12, fontweight='bold')
axes[1].legend()
axes[1].grid(alpha=0.3)

plt.tight_layout()
plt.savefig(str(pasta_graficos / '03_distribuicao_probabilidades.png'), dpi=300, bbox_inches='tight')
plt.close()

print(f"   ✓ Salvo: 03_distribuicao_probabilidades.png")

# ==========================================
# 6. GRÁFICO 4: CONFIANÇA DAS PREDIÇÕES
# ==========================================
print("[4/5] Gerando Análise de Confiança...")

# Classifica confiança
df_pred['Confianca_Categoria'] = pd.cut(
    df_pred['Confianca_Predicao'],
    bins=[0, 0.55, 0.65, 0.75, 0.85, 1.0],
    labels=['Muito Baixa\n(<55%)', 'Baixa\n(55-65%)', 'Média\n(65-75%)', 'Alta\n(75-85%)', 'Muito Alta\n(>85%)']
)

fig, axes = plt.subplots(1, 2, figsize=(14, 5))

# Gráfico 1: Distribuição de confiança
confianca_counts = df_pred['Confianca_Categoria'].value_counts().sort_index()
colors = ['#d73027', '#fc8d59', '#fee090', '#91bfdb', '#4575b4']
axes[0].bar(range(len(confianca_counts)), confianca_counts.values, color=colors, edgecolor='black')
axes[0].set_xticks(range(len(confianca_counts)))
axes[0].set_xticklabels(confianca_counts.index, fontsize=10)
axes[0].set_ylabel('Número de Predições', fontsize=11, fontweight='bold')
axes[0].set_title('Distribuição de Confiança das Predições', fontsize=12, fontweight='bold')
axes[0].grid(axis='y', alpha=0.3)

# Gráfico 2: Acurácia por nível de confiança
acuracias = []
for categoria in ['Muito Baixa\n(<55%)', 'Baixa\n(55-65%)', 'Média\n(65-75%)', 'Alta\n(75-85%)', 'Muito Alta\n(>85%)']:
    subset = df_pred[df_pred['Confianca_Categoria'] == categoria]
    if len(subset) > 0:
        acc = (subset['Y_Real'] == subset['Y_Predito']).sum() / len(subset)
        acuracias.append(acc * 100)
    else:
        acuracias.append(0)

axes[1].bar(range(len(acuracias)), acuracias, color=colors, edgecolor='black')
axes[1].set_xticks(range(len(acuracias)))
axes[1].set_xticklabels(['Muito Baixa\n(<55%)', 'Baixa\n(55-65%)', 'Média\n(65-75%)', 'Alta\n(75-85%)', 'Muito Alta\n(>85%)'], fontsize=10)
axes[1].set_ylabel('Acurácia (%)', fontsize=11, fontweight='bold')
axes[1].set_ylim([0, 100])
axes[1].set_title('Acurácia por Nível de Confiança', fontsize=12, fontweight='bold')
axes[1].axhline(80, color='green', linestyle='--', linewidth=2, alpha=0.5, label='Meta: 80%')
axes[1].grid(axis='y', alpha=0.3)
axes[1].legend()

plt.tight_layout()
plt.savefig(str(pasta_graficos / '04_analise_confianca.png'), dpi=300, bbox_inches='tight')
plt.close()

print(f"   ✓ Salvo: 04_analise_confianca.png")

# ==========================================
# 7. GRÁFICO 5: K-FOLD PERFORMANCE (se disponível)
# ==========================================
if tem_kfold:
    print("[5/5] Gerando Comparação K-Fold...")
    
    fig, axes = plt.subplots(2, 2, figsize=(14, 10))
    
    # Acurácia por fold
    axes[0, 0].plot(df_kfold['fold'], df_kfold['acuracia']*100, 'o-', linewidth=2, markersize=8, color='steelblue')
    axes[0, 0].axhline(df_kfold['acuracia'].mean()*100, color='red', linestyle='--', linewidth=2, label='Média')
    axes[0, 0].fill_between(df_kfold['fold'], 
                            (df_kfold['acuracia'].mean() - df_kfold['acuracia'].std())*100,
                            (df_kfold['acuracia'].mean() + df_kfold['acuracia'].std())*100,
                            alpha=0.2, color='red', label='Desvio Padrão')
    axes[0, 0].set_xlabel('Fold', fontsize=11, fontweight='bold')
    axes[0, 0].set_ylabel('Acurácia (%)', fontsize=11, fontweight='bold')
    axes[0, 0].set_title('Acurácia por Fold', fontsize=12, fontweight='bold')
    axes[0, 0].set_xticks(df_kfold['fold'])
    axes[0, 0].grid(alpha=0.3)
    axes[0, 0].legend()
    
    # Precisão por fold
    axes[0, 1].plot(df_kfold['fold'], df_kfold['precisao']*100, 's-', linewidth=2, markersize=8, color='green')
    axes[0, 1].axhline(df_kfold['precisao'].mean()*100, color='red', linestyle='--', linewidth=2, label='Média')
    axes[0, 1].set_xlabel('Fold', fontsize=11, fontweight='bold')
    axes[0, 1].set_ylabel('Precisão (%)', fontsize=11, fontweight='bold')
    axes[0, 1].set_title('Precisão por Fold', fontsize=12, fontweight='bold')
    axes[0, 1].set_xticks(df_kfold['fold'])
    axes[0, 1].grid(alpha=0.3)
    axes[0, 1].legend()
    
    # Recall por fold
    axes[1, 0].plot(df_kfold['fold'], df_kfold['recall']*100, '^-', linewidth=2, markersize=8, color='orange')
    axes[1, 0].axhline(df_kfold['recall'].mean()*100, color='red', linestyle='--', linewidth=2, label='Média')
    axes[1, 0].set_xlabel('Fold', fontsize=11, fontweight='bold')
    axes[1, 0].set_ylabel('Recall (%)', fontsize=11, fontweight='bold')
    axes[1, 0].set_title('Recall por Fold', fontsize=12, fontweight='bold')
    axes[1, 0].set_xticks(df_kfold['fold'])
    axes[1, 0].grid(alpha=0.3)
    axes[1, 0].legend()
    
    # F1-Score por fold
    axes[1, 1].plot(df_kfold['fold'], df_kfold['f1_score']*100, 'd-', linewidth=2, markersize=8, color='purple')
    axes[1, 1].axhline(df_kfold['f1_score'].mean()*100, color='red', linestyle='--', linewidth=2, label='Média')
    axes[1, 1].set_xlabel('Fold', fontsize=11, fontweight='bold')
    axes[1, 1].set_ylabel('F1-Score (%)', fontsize=11, fontweight='bold')
    axes[1, 1].set_title('F1-Score por Fold', fontsize=12, fontweight='bold')
    axes[1, 1].set_xticks(df_kfold['fold'])
    axes[1, 1].grid(alpha=0.3)
    axes[1, 1].legend()
    
    plt.tight_layout()
    plt.savefig(str(pasta_graficos / '05_kfold_performance.png'), dpi=300, bbox_inches='tight')
    plt.close()
    
    print(f"   ✓ Salvo: 05_kfold_performance.png")
else:
    print("[5/5] K-Fold não disponível (pule)")

# ==========================================
# 8. RESUMO
# ==========================================
print("\n" + "=" * 70)
print(" RESUMO DOS GRÁFICOS GERADOS")
print("=" * 70)

print(f"""
✓ Pasta: {pasta_graficos}

Gráficos criados:
  1️⃣  01_confusion_matrix.png
      → Matriz de confusão com métricas
      → Util para entender TP, TN, FP, FN
  
  2️⃣  02_roc_curve.png
      → Curva ROC e AUC
      → Mostra capacidade de discriminação do modelo
  
  3️⃣  03_distribuicao_probabilidades.png
      → Histograma de probabilidades preditas
      → Separado por classe real
  
  4️⃣  04_analise_confianca.png
      → Confiança das predições vs acurácia
      → Ajuda a decidir se usar alertas
  
  5️⃣  05_kfold_performance.png
      → Desempenho em cada fold
      → Mostra estabilidade do modelo

💡 Dica: Abra os gráficos para análise visual detalhada
""")

print("=" * 70)