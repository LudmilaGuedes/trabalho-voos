import os
import boto3
from pathlib import Path
from dotenv import load_dotenv

# ==========================================
# 1. CARREGAR CREDENCIAIS DO .ENV
# ==========================================
load_dotenv()

AWS_ACCESS_KEY = os.getenv("AWS_ACCESS_KEY_ID")
AWS_SECRET_KEY = os.getenv("AWS_SECRET_ACCESS_KEY")
AWS_REGION = os.getenv("AWS_DEFAULT_REGION", "us-east-2") 
NOME_DO_BUCKET = "sematraso" 

# ==========================================
# 2. CONFIGURAR CAMINHOS
# ==========================================
BASE_DIR = Path(__file__).resolve().parent
CAMINHO_DATA = BASE_DIR / "data"

# Lista das camadas que queremos fazer o backup
PASTAS_PARA_UPLOAD = ["bronze", "silver", "gold"]

def fazer_upload_completo():
    print("="*60)
    print(f" INICIANDO BACKUP COMPLETO PARA S3: {NOME_DO_BUCKET}")
    print("="*60)
    
    # Conecta na AWS
    try:
        s3_client = boto3.client(
            's3',
            aws_access_key_id=AWS_ACCESS_KEY,
            aws_secret_access_key=AWS_SECRET_KEY,
            region_name=AWS_REGION
        )
    except Exception as e:
        print(f" Erro ao conectar na AWS. Verifique seu arquivo .env: {e}")
        return

    arquivos_enviados = 0

    # Vai rodar 3 vezes: uma para cada camada de dados
    for nome_pasta in PASTAS_PARA_UPLOAD:
        caminho_pasta = CAMINHO_DATA / nome_pasta
        
        if not caminho_pasta.exists():
            print(f"\n A camada '{nome_pasta}' não foi encontrada. Pulando...")
            continue
            
        print(f"\n Acessando a camada: {nome_pasta.upper()}...")
        
        # Lê todos os arquivos dentro da camada atual
        for root, dirs, files in os.walk(caminho_pasta):
            for file in files:
                # Ignora arquivos de cache escondidos do sistema (que começam com ponto)
                if file.startswith('.'):
                    continue
                    
                caminho_local = os.path.join(root, file)
                
                # Monta a estrutura de pastas na nuvem (ex: data/bronze/aerodromos.csv)
                caminho_s3 = os.path.relpath(caminho_local, BASE_DIR)
                caminho_s3 = caminho_s3.replace("\\", "/") 
                
                try:
                    print(f"  -> Enviando {file} ...", end=" ", flush=True)
                    s3_client.upload_file(caminho_local, NOME_DO_BUCKET, caminho_s3)
                    print(" OK")
                    arquivos_enviados += 1
                except Exception as e:
                    print(f" Erro: {e}")

    print("\n" + "="*60)
    if arquivos_enviados > 0:
        print(f"  SUCESSO ABSOLUTO! {arquivos_enviados} arquivos enviados com segurança.")
    else:
        print(" Nenhum arquivo foi enviado.")
    print("="*60)

if __name__ == "__main__":
    fazer_upload_completo()
