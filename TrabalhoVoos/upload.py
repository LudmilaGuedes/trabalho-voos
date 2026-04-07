import boto3
import os
from botocore.exceptions import ClientError

def upload_folder_to_s3(local_directory, bucket_name, s3_prefix=""):
    """
    Varre uma pasta local e faz o upload de todos os arquivos para um bucket S3.
    """
    # Inicializa o cliente S3
    # Nota: No EC2 com IAM Role, o boto3 busca as credenciais automaticamente
    s3_client = boto3.client('s3')

    print(f"Iniciando upload da pasta '{local_directory}' para o bucket '{bucket_name}'...")

    for root, dirs, files in os.walk(local_directory):
        for filename in files:
            # 1. Caminho completo do arquivo local
            local_path = os.path.join(root, filename)

            # 2. Caminho relativo para manter a estrutura de pastas no S3
            relative_path = os.path.relpath(local_path, local_directory)
            
            # 3. Define a chave (caminho) do objeto no S3
            # Substitui barras invertidas (Windows) por barras normais
            s3_key = os.path.join(relative_path).replace("\\", "/")

            try:
                print(f"Subindo: {relative_path}...")
                s3_client.upload_file(local_path, bucket_name, s3_key)
            except ClientError as e:
                print(f"Erro ao subir {filename}: {e}")
            except Exception as e:
                print(f"Erro inesperado: {e}")

    print("\nProcesso de upload finalizado!")

# --- CONFIGURAÇÃO ---
PASTA_LOCAL = './ TrabalhoVoos/data'  # Altere para o caminho da sua pasta
NOME_BUCKET = 'sematrasovoos'      # Altere para o nome do seu bucket
PREFIXO_S3 = 'dados/'    # Opcional: pasta de destino dentro do bucket

if __name__ == "__main__":
    upload_folder_to_s3(PASTA_LOCAL, NOME_BUCKET, PREFIXO_S3)
