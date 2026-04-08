import pandas as pd
import os
import time
from pathlib import Path

# ==========================================
# 1. CARREGAMENTO DAS TABELAS DE PESOS
# ==========================================
DIRETORIO_ATUAL = Path(__file__).resolve().parent
DIRETORIO_RAIZ = DIRETORIO_ATUAL.parent.parent 
CAMINHO_PESOS_CIA = DIRETORIO_RAIZ / "data" / "gold" / "pesos_companhias.csv"
CAMINHO_PESOS_AERO = DIRETORIO_RAIZ / "data" / "gold" / "pesos_aeroportos.csv"

# Carrega os dados para a memória (Agora com os nomes exatos das colunas do CSV!)
df_cia = pd.read_csv(CAMINHO_PESOS_CIA, sep=';', index_col='ICAO Empresa Aérea')
df_aero = pd.read_csv(CAMINHO_PESOS_AERO, sep=';', index_col='ICAO Aeródromo Origem')

# Risco médio do Brasil (usado caso o utilizador digite um aeroporto que não existe na base)
RISCO_MEDIO_AERO = df_aero['Risco_%'].mean()
RISCO_MEDIO_CIA = df_cia['Risco_%'].mean()

# ==========================================
# 2. MOTOR DO MODELO PREDITIVO
# ==========================================
def calcular_probabilidade_atraso(cia, aero, temp, chuva, vento):
    # 1. Taxa Base do voo perfeito
    probabilidade = 2.0 
    
    # 2. Vai buscar o Risco Real da Companhia Aérea na nossa base de dados!
    if cia in df_cia.index:
        probabilidade += df_cia.loc[cia, 'Risco_%']
    else:
        probabilidade += RISCO_MEDIO_CIA # Se não achar, usa a média do país
        
    # 3. Vai buscar o Risco Real do Aeroporto de Origem
    if aero in df_aero.index:
        probabilidade += df_aero.loc[aero, 'Risco_%']
    else:
        probabilidade += RISCO_MEDIO_AERO
        
    # 4. Variáveis Climáticas (Mantém as regras heurísticas baseadas em Física/Meteorologia)
    if chuva > 0 and chuva < 5:
        probabilidade += 10.0 
    elif chuva >= 5:
        probabilidade += 45.0 
        
    if vento > 20 and vento < 35:
        probabilidade += 15.0
    elif vento >= 35:
        probabilidade += 50.0 
        
    if temp < 5:
        probabilidade += 5.0 
    
    # Limita a probabilidade máxima a 99% (nada é 100% certo)
    if probabilidade > 99.0:
        probabilidade = 99.0
        
    return probabilidade

# ==========================================
# 3. INTERFACE INTERATIVA NO TERMINAL
# ==========================================
def assistente_interativo():
    print("="*60)
    print(" MODELO PREDITIVO DE ATRASOS")
    print("="*60)
    
    cia = input("1. Qual a Companhia Aérea (ex: AZU, GLO, TAM)? ").strip().upper()
    aero = input(" 2. Qual o Aeroporto de Origem (ex: SBRJ, SBGL, SBGR)? ").strip().upper()
    
    try:
        temp = float(input("  3. Previsão de Temperatura em °C: ").strip())
        chuva = float(input("  4. Previsão de Chuva em mm (ex: 0): ").strip())
        vento = float(input(" 5. Previsão de Vento em km/h: ").strip())
    except ValueError:
        print("\n[ERRO] Digite apenas números para o clima!")
        return

    print("\n A consultar a base de conhecimento (Tabelas de Pesos)...")
    time.sleep(1)
    
    # Chama a função que faz o cálculo
    risco = calcular_probabilidade_atraso(cia, aero, temp, chuva, vento)
    
    # Define a cor/gravidade do alerta
    if risco < 15:
        nivel_risco = "🟢 BAIXO"
    elif risco < 50:
        nivel_risco = "🟡 MODERADO"
    else:
        nivel_risco = "🔴 ALTO / SEVERO"

    # Imprime o resultado final
    print("\n" + "="*60)
    print(" RESULTADO DA PREDIÇÃO")
    print("="*60)
    print(f"Companhia: {cia} | Origem: {aero}")
    print(f"NÍVEL DE RISCO: {nivel_risco}")
    print(f"PROBABILIDADE DE ATRASO: {risco:.1f}%")
    print("="*60)

if __name__ == "__main__":
    assistente_interativo()