import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
import os
import glob
from pathlib import Path

# Configuração de Estilo Visual
sns.set_theme(style="whitegrid")

# ==========================================
# 1. MAPEAMENTO DE PASTAS E CARREGAMENTO
# ==========================================
DIRETORIO_ATUAL = Path(__file__).resolve().parent
DIRETORIO_RAIZ = DIRETORIO_ATUAL.parent.parent 

CAMINHO_GOLD = DIRETORIO_RAIZ / "data" / "gold" / "dashboard_master_atrasos_2025.csv"
CAMINHO_BRONZE = DIRETORIO_RAIZ / "data" / "bronze"

print("1. Carregando base Gold (Voos Atrasados)...")
df_gold = pd.read_csv(str(CAMINHO_GOLD), sep=';', encoding='utf-8')

print("2. Lendo base Bronze (Todos os voos)... Isso pode levar alguns segundos...")
arquivos_bronze = glob.glob(os.path.join(str(CAMINHO_BRONZE), "Voos_2025_*.csv"))

lista_bronze = []
colunas_necessarias = ['ICAO Empresa Aérea', 'ICAO Aeródromo Origem', 'Código Autorização (DI)', 'Código Tipo Linha']

for arquivo in arquivos_bronze:
    try:
        df_b = pd.read_csv(arquivo, sep=';', skiprows=1, encoding='utf-8', usecols=lambda c: c in colunas_necessarias)
    except UnicodeDecodeError:
        df_b = pd.read_csv(arquivo, sep=';', skiprows=1, encoding='latin1', usecols=lambda c: c in colunas_necessarias)
        
    if 'Código Autorização (DI)' in df_b.columns:
        df_b = df_b[df_b['Código Autorização (DI)'].astype(str) == '0']
    if 'Código Tipo Linha' in df_b.columns:
        df_b = df_b[df_b['Código Tipo Linha'] == 'N']
        
    lista_bronze.append(df_b)

df_bronze = pd.concat(lista_bronze, ignore_index=True)

# ==========================================
# 2. TREINAMENTO: CÁLCULO DE PROBABILIDADE
# ==========================================
print("3. Calculando as taxas reais de atraso para TODOS os aeroportos e companhias...")

# --- PROPORÇÃO POR COMPANHIA AÉREA ---
total_cia = df_bronze['ICAO Empresa Aérea'].value_counts().rename('Total_Voos')
atrasos_cia = df_gold['ICAO Empresa Aérea'].value_counts().rename('Atrasos')
df_cia = pd.concat([total_cia, atrasos_cia], axis=1).fillna(0)
# Vamos aceitar todas as empresas que fizeram pelo menos 10 voos no ano
df_cia = df_cia[df_cia['Total_Voos'] >= 10].copy() 
df_cia['Risco_%'] = (df_cia['Atrasos'] / df_cia['Total_Voos']) * 100
df_cia = df_cia.sort_values('Risco_%', ascending=False)

# --- PROPORÇÃO POR AEROPORTO ---
total_aero = df_bronze['ICAO Aeródromo Origem'].value_counts().rename('Total_Voos')
atrasos_aero = df_gold['ICAO Aeródromo Origem'].value_counts().rename('Atrasos')
df_aero = pd.concat([total_aero, atrasos_aero], axis=1).fillna(0)
# Aceitar aeroportos com pelo menos 10 voos
df_aero = df_aero[df_aero['Total_Voos'] >= 10].copy()
df_aero['Risco_%'] = (df_aero['Atrasos'] / df_aero['Total_Voos']) * 100
df_aero = df_aero.sort_values('Risco_%', ascending=False)

# ==========================================
# 3. EXPORTAÇÃO DOS PESOS (O CÉREBRO DO MODELO)
# ==========================================
pasta_pesos = DIRETORIO_RAIZ / "data" / "gold"
df_cia.reset_index().rename(columns={'index':'CIA'}).to_csv(pasta_pesos / 'pesos_companhias.csv', sep=';', index=False)
df_aero.reset_index().rename(columns={'index':'AEROPORTO'}).to_csv(pasta_pesos / 'pesos_aeroportos.csv', sep=';', index=False)

print(f"\n[V] SUCESSO! As probabilidades de TODOS os aeroportos e companhias foram salvas em {pasta_pesos}")