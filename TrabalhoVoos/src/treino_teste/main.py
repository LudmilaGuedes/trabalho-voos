#!/usr/bin/env python3
"""
GUIA RÁPIDO: Pipeline Treino/Teste para Modelo de Predição de Atrasos

Este arquivo mostra como usar o pipeline passo a passo.
"""

import subprocess
import sys
from pathlib import Path

# ==========================================
# CONFIGURAÇÃO
# ==========================================

DIRETORIO_ATUAL = Path(__file__).resolve().parent

SCRIPTS = [
    {
        'num': 1,
        'arquivo': '01_preparacao_treino_teste.py',
        'descricao': 'Preparação de Dados (Treino/Teste Split)',
        'tempo': '~30s',
        'saidas': ['dados_treino.csv', 'dados_teste.csv']
    },
    {
        'num': 2,
        'arquivo': '02_treinar_modelo.py',
        'descricao': 'Treinamento do Modelo',
        'tempo': '~1min',
        'saidas': ['modelo_logistic_regression_*.pkl']
    },
    {
        'num': 3,
        'arquivo': '03_avaliar_acuracia.py',
        'descricao': 'Avaliação no Conjunto de Teste (ACURÁCIA REAL)',
        'tempo': '~20s',
        'saidas': ['avaliacao_modelo.csv', 'predicoes_teste.csv']
    },
    {
        'num': 4,
        'arquivo': '04_validacao_cruzada.py',
        'descricao': 'Validação Cruzada K-Fold (Confirmação)',
        'tempo': '~5min',
        'saidas': ['kfold_resultados.csv']
    },
    {
        'num': 5,
        'arquivo': '05_gerar_graficos.py',
        'descricao': 'Geração de Gráficos de Diagnóstico',
        'tempo': '~30s',
        'saidas': ['confusion_matrix.png', 'roc_curve.png', ...]
    }
]


def mostrar_menu():
    """Mostra menu interativo"""
    
    print("\n" + "=" * 70)
    print(" 🎯 PIPELINE DE VALIDAÇÃO DO MODELO PREDITIVO")
    print("=" * 70)
    
    print("\nEscolha uma opção:\n")
    
    print("  [1] Executar TODOS os scripts (completo)")
    print("  [2] Executar script por script (passo a passo)")
    print("  [3] Executar apenas um script específico")
    print("  [4] Ver informações dos scripts")
    print("  [0] Sair\n")
    
    opcao = input("Digite a opção (0-4): ").strip()
    
    return opcao


def mostrar_informacoes():
    """Mostra informações sobre os scripts"""
    
    print("\n" + "-" * 70)
    print(" INFORMAÇÕES DOS SCRIPTS")
    print("-" * 70)
    
    for script in SCRIPTS:
        print(f"\n{script['num']}️⃣  {script['arquivo']}")
        print(f"   {script['descricao']}")
        print(f"   ⏱️  Tempo estimado: {script['tempo']}")
        print(f"   📁 Saídas: {', '.join(script['saidas'][:2])}")
    
    print("\n" + "-" * 70)
    print(" ORDEM RECOMENDADA")
    print("-" * 70)
    
    print("""
1. Comece com: 01_preparacao_treino_teste.py
   ↓
2. Depois: 02_treinar_modelo.py
   ↓
3. Depois: 03_avaliar_acuracia.py (RESULTADO REAL)
   ↓
4. Confirme: 04_validacao_cruzada.py
   ↓
5. Visualize: 05_gerar_graficos.py
    """)


def executar_script(numero_script):
    """Executa um script específico"""
    
    if numero_script < 1 or numero_script > len(SCRIPTS):
        print(f"\n❌ Script inválido! Escolha entre 1 e {len(SCRIPTS)}")
        return False
    
    script = SCRIPTS[numero_script - 1]
    caminho = DIRETORIO_ATUAL / script['arquivo']
    
    if not caminho.exists():
        print(f"\n❌ Erro: Arquivo não encontrado: {caminho}")
        return False
    
    print(f"\n" + "=" * 70)
    print(f" ▶️  EXECUTANDO: {script['descricao']}")
    print("=" * 70)
    
    try:
        resultado = subprocess.run(
            [sys.executable, str(caminho)],
            check=False,
            capture_output=False
        )
        
        if resultado.returncode == 0:
            print(f"\n✅ Script {numero_script} executado com sucesso!")
            return True
        else:
            print(f"\n❌ Script {numero_script} teve erro (código {resultado.returncode})")
            return False
    
    except Exception as e:
        print(f"\n❌ Erro ao executar: {e}")
        return False


def executar_todos():
    """Executa todos os scripts em sequência"""
    
    print("\n" + "=" * 70)
    print(" 🚀 EXECUTANDO PIPELINE COMPLETO")
    print("=" * 70)
    
    resultados = []
    
    for i in range(1, len(SCRIPTS) + 1):
        script = SCRIPTS[i - 1]
        print(f"\n[{i}/{len(SCRIPTS)}] {script['descricao']}...")
        
        sucesso = executar_script(i)
        resultados.append((i, script['descricao'], sucesso))
        
        if not sucesso:
            print(f"\n⚠️  Parando aqui. Corrija o erro e tente novamente.")
            break
        
        if i < len(SCRIPTS):
            input(f"\nPressione ENTER para continuar...")
    
    # Mostra resumo
    print("\n" + "=" * 70)
    print(" 📊 RESUMO DA EXECUÇÃO")
    print("=" * 70)
    
    for num, desc, sucesso in resultados:
        status = "✅" if sucesso else "❌"
        print(f"{status} [{num}] {desc}")
    
    # Verifica se tudo passou
    if all(r[2] for r in resultados):
        print("\n🎉 Pipeline completo com sucesso!")
        print("\n📁 Resultados salvos em:")
        print("   - data/processed/")
        print("   - models/")
        print("   - results/")
        print("   - results/graficos/")
        print("\n📄 Próximos passos:")
        print("   1. Abra 'results/avaliacao_modelo.csv' para ver resumo")
        print("   2. Abra 'results/graficos/' para visualizar gráficos")
        print("   3. Leia 'README_TREINO_TESTE.md' para interpretação")
    else:
        print("\n⚠️  Alguns scripts falharam. Verifique os erros acima.")


def executar_passo_a_passo():
    """Executa scripts interativamente"""
    
    for i in range(1, len(SCRIPTS) + 1):
        script = SCRIPTS[i - 1]
        
        print(f"\n{'='*70}")
        print(f"[{i}/{len(SCRIPTS)}] {script['descricao']}")
        print(f"{'='*70}")
        print(f"Arquivo: {script['arquivo']}")
        print(f"Tempo: {script['tempo']}")
        
        resposta = input(f"\nExecutar este script? (s/n/sair): ").strip().lower()
        
        if resposta == 'sair':
            print("\n👋 Pipeline interrompido pelo usuário")
            break
        elif resposta == 's':
            sucesso = executar_script(i)
            if not sucesso:
                print(f"\n⚠️  Script falhou. Verifique os erros acima.")
                retry = input("Tentar novamente? (s/n): ").strip().lower()
                if retry == 's':
                    i -= 1  # Tenta novamente
                else:
                    print("\n👋 Pipeline interrompido")
                    break
        else:
            print("   ⏭️  Pulando este script")


def main():
    """Função principal"""
    
    while True:
        opcao = mostrar_menu()
        
        if opcao == '0':
            print("\n👋 Até logo!")
            break
        
        elif opcao == '1':
            executar_todos()
            break
        
        elif opcao == '2':
            executar_passo_a_passo()
            break
        
        elif opcao == '3':
            print("\nEscolha qual script executar:")
            for script in SCRIPTS:
                print(f"  [{script['num']}] {script['arquivo']}")
            
            try:
                num = int(input("\nNúmero do script: "))
                executar_script(num)
            except ValueError:
                print("❌ Entrada inválida!")
        
        elif opcao == '4':
            mostrar_informacoes()
        
        else:
            print("❌ Opção inválida!")


# ==========================================
# MODO NÃO-INTERATIVO
# ==========================================
def main_automatico():
    """Executa tudo automaticamente (útil para CI/CD)"""
    
    print("=" * 70)
    print(" MODO AUTOMÁTICO")
    print("=" * 70)
    
    executar_todos()


if __name__ == '__main__':
    # Verifica se tem argumentos de linha de comando
    if len(sys.argv) > 1 and sys.argv[1] == '--auto':
        main_automatico()
    else:
        main()