import pandas as pd
import numpy as np
from sklearn.model_selection import train_test_split, StratifiedKFold
from pathlib import Path
import os

# ==========================================
# 1. CARREGAMENTO DOS DADOS
# ==========================================
DIRETORIO_ATUAL = Path(__file__).resolve().parent
DIRETORIO_RAIZ = DIRETORIO_ATUAL.parent.parent

# Caminho para o dashboard master
CAMINHO_DASHBOARD = DIRETORIO_RAIZ / "data" / "gold" / "dashboard_master_atrasos_2025.csv"

print("=" * 70)
print(" PREPARAÇÃO DE DADOS: TREINO vs TESTE")
print("=" * 70)

# Tenta carregar o dashboard master
try:
    df = pd.read_csv(str(CAMINHO_DASHBOARD), sep=';', encoding='utf-8')
    print(f"[✓] Dashboard master carregado com sucesso!")
    print(f"    Total de registros: {len(df):,} voos atrasados")
except FileNotFoundError:
    print(f"[✗] Erro: Arquivo não encontrado em {CAMINHO_DASHBOARD}")
    print("    Verifique o caminho e tente novamente.")
    exit(1)

# ==========================================
# 2. ANÁLISE INICIAL DOS DADOS
# ==========================================
print("\n" + "-" * 70)
print("ANÁLISE INICIAL DOS DADOS")
print("-" * 70)

print(f"\nColunas disponíveis:")
print(f"  {list(df.columns)}")

print(f"\nTipos de dados:")
print(df.dtypes)

print(f"\nValores faltantes:")
print(df.isnull().sum())

# ==========================================
# 3. CRIAÇÃO DA VARIÁVEL ALVO
# ==========================================
print("\n" + "-" * 70)
print("CRIAÇÃO DA VARIÁVEL ALVO (PROBABILIDADE DE ATRASO)")
print("-" * 70)

# Procura pela coluna de atraso
coluna_atraso = None
opcoes_atraso = [
    'Atraso_Saida_Minutos', 'atraso_saida_minutos', 
    'Atraso_minutos', 'atraso_minutos', 
    'Atraso_Saida', 'atraso_saida'
]

for col in opcoes_atraso:
    if col in df.columns:
        coluna_atraso = col
        break

if coluna_atraso is None:
    print(f"[⚠] Aviso: Coluna de atraso não encontrada!")
    print(f"    Colunas disponíveis: {list(df.columns)}")
    # Tenta usar a primeira coluna numérica após as categóricas
    for col in df.columns:
        if df[col].dtype in ['int64', 'float64']:
            coluna_atraso = col
            print(f"    Usando coluna: {coluna_atraso}")
            break

print(f"\n[✓] Coluna de atraso detectada: {coluna_atraso}")

print(f"\nEstatísticas de {coluna_atraso}:")
print(f"  Mín:          {df[coluna_atraso].min():.2f} min")
print(f"  Máx:          {df[coluna_atraso].max():.2f} min")
print(f"  Média:        {df[coluna_atraso].mean():.2f} min")
print(f"  Mediana:      {df[coluna_atraso].median():.2f} min")
print(f"  Percentil 25: {df[coluna_atraso].quantile(0.25):.2f} min")
print(f"  Percentil 75: {df[coluna_atraso].quantile(0.75):.2f} min")

# ==========================================
# 4. CRIAÇÃO DE CLASSES DE SEVERIDADE
# ==========================================
print("\n" + "-" * 70)
print("CATEGORIZAÇÃO DE SEVERIDADE DO ATRASO")
print("-" * 70)

# Define severidade do atraso: 0 = leve, 1 = moderado, 2 = severo
# Ou usa apenas 2 classes: 0 = atraso leve/moderado, 1 = atraso severo

# Opção 1: 2 classes (recomendado para classificação binária)
THRESHOLD_SEVERO = df[coluna_atraso].quantile(0.75)  # Top 25% são severos
df['alvo_atraso'] = (df[coluna_atraso] > THRESHOLD_SEVERO).astype(int)

print(f"\nTreshold de atraso severo: {THRESHOLD_SEVERO:.2f} minutos")
print(f"Voos com atraso <= {THRESHOLD_SEVERO:.2f} min serão classe 0 (leve/moderado)")
print(f"Voos com atraso > {THRESHOLD_SEVERO:.2f} min serão classe 1 (severo)")

print(f"\nDistribuição da classe alvo:")
print(df['alvo_atraso'].value_counts().sort_index())

print(f"\nProporção (%):")
prop = df['alvo_atraso'].value_counts(normalize=True).sort_index() * 100
for classe, percentual in prop.items():
    classe_label = "Atraso Leve/Moderado (0)" if classe == 0 else "Atraso Severo (1)"
    print(f"  {classe_label}: {percentual:.1f}%")

# Verifica se tem ambas as classes
if len(df['alvo_atraso'].unique()) != 2:
    print(f"\n[✗] ERRO: Dataset não tem ambas as classes!")
    print(f"    Classes encontradas: {df['alvo_atraso'].unique()}")
    exit(1)

print(f"\n✓ Ambas as classes presentes!")

# ==========================================
# 5. PREPARAÇÃO DE FEATURES
# ==========================================
print("\n" + "-" * 70)
print("PREPARAÇÃO DE FEATURES")
print("-" * 70)

# Define colunas de features esperadas
colunas_esperadas = [
    'ICAO Empresa Aérea',
    'ICAO Aeródromo Origem',
    'Clima_Temperatura_C',
    'Clima_Precipitacao_mm',
    'Clima_Vento_kmh'
]

# Identifica quais existem
colunas_features = [col for col in colunas_esperadas if col in df.columns]

print(f"Features a usar: {colunas_features}")

if not colunas_features:
    print(f"[⚠] Aviso: Nenhuma feature esperada encontrada!")
    print(f"    Usando todas as colunas não-numéricas como features")
    colunas_features = [col for col in df.columns 
                       if col != coluna_atraso and df[col].dtype == 'object']

# Cria dataframe com features
df_features = df[colunas_features].copy()
df_features['alvo_atraso'] = df['alvo_atraso'].values

print(f"\nTamanho antes da limpeza: {len(df_features):,} linhas")

# Remove linhas com valores faltantes
df_features = df_features.dropna()

print(f"Tamanho após limpeza (remoção de NaN): {len(df_features):,} linhas")
print(f"Linhas removidas: {len(df) - len(df_features):,}")

# ==========================================
# 6. SPLIT TREINO / TESTE
# ==========================================
print("\n" + "-" * 70)
print("DIVISÃO TREINO / TESTE (70% / 30%)")
print("-" * 70)

# Separa features e alvo
X = df_features.drop('alvo_atraso', axis=1)
y = df_features['alvo_atraso']

# Split com stratificação
X_train, X_test, y_train, y_test = train_test_split(
    X, y,
    test_size=0.30,
    random_state=42,
    stratify=y
)

print(f"\nTAMANHO DOS CONJUNTOS:")
print(f"  Treino:  {len(X_train):,} amostras ({len(X_train)/len(X)*100:.1f}%)")
print(f"  Teste:   {len(X_test):,} amostras ({len(X_test)/len(X)*100:.1f}%)")

print(f"\nDISTRIBUIÇÃO DA CLASSE (TREINO):")
n0_train = (y_train == 0).sum()
n1_train = (y_train == 1).sum()
print(f"  Atraso Leve/Moderado (0): {n0_train:,} ({n0_train/len(y_train)*100:.1f}%)")
print(f"  Atraso Severo (1):        {n1_train:,} ({n1_train/len(y_train)*100:.1f}%)")

print(f"\nDISTRIBUIÇÃO DA CLASSE (TESTE):")
n0_test = (y_test == 0).sum()
n1_test = (y_test == 1).sum()
print(f"  Atraso Leve/Moderado (0): {n0_test:,} ({n0_test/len(y_test)*100:.1f}%)")
print(f"  Atraso Severo (1):        {n1_test:,} ({n1_test/len(y_test)*100:.1f}%)")

# ==========================================
# 7. ESTATÍSTICAS DAS FEATURES
# ==========================================
print("\n" + "-" * 70)
print("ESTATÍSTICAS DAS FEATURES (TREINO)")
print("-" * 70)

print("\nVariáveis Numéricas:")
print(X_train.describe())

print("\nVariáveis Categóricas:")
for col in X_train.columns:
    if X_train[col].dtype == 'object':
        print(f"  {col}: {X_train[col].nunique()} valores únicos")
        print(f"    {X_train[col].value_counts().to_dict()}")

# ==========================================
# 8. EXPORTAÇÃO DOS CONJUNTOS
# ==========================================
print("\n" + "-" * 70)
print("EXPORTAÇÃO DOS DADOS")
print("-" * 70)

# Cria pasta para dados processados
pasta_processados = DIRETORIO_RAIZ / "data" / "processed"
pasta_processados.mkdir(parents=True, exist_ok=True)

# Salva conjuntos de treino e teste
df_train = pd.concat([X_train, y_train], axis=1)
df_test = pd.concat([X_test, y_test], axis=1)

caminho_train = pasta_processados / "dados_treino.csv"
caminho_test = pasta_processados / "dados_teste.csv"

df_train.to_csv(str(caminho_train), sep=';', index=False, encoding='utf-8')
df_test.to_csv(str(caminho_test), sep=';', index=False, encoding='utf-8')

print(f"[✓] Treino salvo em: {caminho_train}")
print(f"[✓] Teste salvo em: {caminho_test}")

# ==========================================
# 9. VALIDAÇÃO CRUZADA (K-FOLD)
# ==========================================
print("\n" + "-" * 70)
print("PREPARAÇÃO PARA VALIDAÇÃO CRUZADA (5-FOLD)")
print("-" * 70)

skf = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)

fold_info = []
for fold, (train_idx, val_idx) in enumerate(skf.split(X, y), 1):
    n_train = len(train_idx)
    n_val = len(val_idx)
    atrasos_severos_train = y.iloc[train_idx].sum()
    atrasos_severos_val = y.iloc[val_idx].sum()
    
    print(f"\nFold {fold}:")
    print(f"  Treino: {n_train:,} amostras ({atrasos_severos_train:,} severos, {atrasos_severos_train/n_train*100:.1f}%)")
    print(f"  Validação: {n_val:,} amostras ({atrasos_severos_val:,} severos, {atrasos_severos_val/n_val*100:.1f}%)")
    
    fold_info.append({
        'fold': fold,
        'train_size': n_train,
        'val_size': n_val,
        'train_severe_delays': atrasos_severos_train,
        'val_severe_delays': atrasos_severos_val
    })

df_folds = pd.DataFrame(fold_info)
caminho_folds = pasta_processados / "kfold_splits.csv"
df_folds.to_csv(str(caminho_folds), sep=';', index=False, encoding='utf-8')

print(f"\n[✓] Informação dos K-Folds salva em: {caminho_folds}")

# ==========================================
# 10. RESUMO FINAL
# ==========================================
print("\n" + "=" * 70)
print(" RESUMO DA PREPARAÇÃO")
print("=" * 70)

print(f"""
DADOS CARREGADOS:
  ✓ Total de voos atrasados: {len(df):,}
  ✓ Após limpeza (remoção de NaN): {len(df_features):,}
  ✓ Threshold de severidade: {THRESHOLD_SEVERO:.2f} minutos (75º percentil)

DISTRIBUIÇÃO:
  ✓ Atrasos Leve/Moderado (0): {len(df_features) - y.sum():,} ({(1 - y.sum()/len(y))*100:.1f}%)
  ✓ Atrasos Severos (1): {y.sum():,} ({y.sum()/len(y)*100:.1f}%)

DIVISÃO DOS DADOS:
  ✓ Treino (70%): {len(X_train):,} voos
    - Leve/Moderado (0): {n0_train:,} ({n0_train/len(y_train)*100:.1f}%)
    - Severo (1): {n1_train:,} ({n1_train/len(y_train)*100:.1f}%)
  
  ✓ Teste (30%): {len(X_test):,} voos
    - Leve/Moderado (0): {n0_test:,} ({n0_test/len(y_test)*100:.1f}%)
    - Severo (1): {n1_test:,} ({n1_test/len(y_test)*100:.1f}%)

FEATURES:
  ✓ Total: {len(X_train.columns)}
  ✓ Features: {list(X_train.columns)}

K-FOLDS:
  ✓ 5-Fold Stratified preparado

ARQUIVOS GERADOS:
  ✓ {caminho_train}
  ✓ {caminho_test}
  ✓ {caminho_folds}

PRÓXIMOS PASSOS:
  1. Executar: 02_treinamento_modelo.py
  2. Executar: 03_avaliar_acuracia.py
  3. Executar: 04_validacao_cruzada.py
""")

print("=" * 70)