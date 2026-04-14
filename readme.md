# Readme - Ônibus 

## Ingestion/Extração — ANTT Monitriip Viagens Regulares

### Descrição

O script `extract_antt.py` realiza o download automatizado dos arquivos CSV de
viagens regulares disponibilizados pela ANTT no portal de dados abertos, cobrindo
o serviço rodoviário interestadual e internacional de passageiros monitorado pelo
sistema **Monitriip**.

Os arquivos são salvos na camada **bronze** do pipeline (`data/bronze/`), sem
qualquer transformação, preservando os dados brutos da fonte.

---

### Fonte dos Dados

| Campo        | Valor                                                                 |
|--------------|-----------------------------------------------------------------------|
| Órgão        | ANTT — Agência Nacional de Transportes Terrestres                    |
| Sistema      | Monitriip (Monitoramento do Transporte Rodoviário Interestadual)     |
| Portal       | https://dados.antt.gov.br/dataset/monitriip-servico-regular-viagens  |
| Formato      | CSV                                                                   |
| Granularidade| Mensal (um arquivo por mês, padrão `viagem_regular_MM_YYYY.csv`)     |
| Cobertura    | A partir de 2024 (configurável via `ANO_MINIMO`)                     |

---

### Como Usar

**Instalação das dependências:**
```bash
pip install requests beautifulsoup4 schedule
```

**Modos de execução:**

```bash
# Baixa todos os arquivos disponíveis a partir de 2024
python extract_antt.py

# Baixa apenas arquivos de um ano específico
python extract_antt.py --ano 2024

# Modo monitor: verifica e baixa novos arquivos periodicamente (a cada 60 min)
python extract_antt.py --monitor
```

---

### Comportamento

- **Incremental**: arquivos já baixados são ignorados com base no registro em `antt_state.json`.
- **Integridade**: após cada download, o hash **SHA-256** do arquivo é calculado e armazenado no estado.
- **Resiliente**: em caso de falha no download, o arquivo incompleto é removido automaticamente.
- **Streaming**: os arquivos são baixados em blocos de 128 KB, evitando alto consumo de memória.

---

### Arquivos Gerados

| Arquivo | Descrição |
|---|---|
| `data/bronze/viagem_regular_MM_YYYY.csv` | Dados brutos de viagens do mês/ano correspondente |
| `antt_state.json` | Registro de controle dos downloads realizados |

---

### Dicionário de Dados

Dados de início e fim de viagem do serviço regular coletados pelo Monitriip.

| Campo | Tipo | Formato | Descrição |
|---|---|---|---|
| `codigo_viagem` | Numérico | — | Código de identificação da viagem |
| `cnpj` | Numérico | `NNNNNNNNNNNNNN` | CNPJ da transportadora |
| `placa` | Alfanumérico | — | Placa do veículo |
| `nu_linha` | Alfanumérico | — | Número da linha |
| `tipo_viagem` | Texto | — | Tipo da viagem (`regular` ou `extra`) |
| `data_viagem_programada` | Data | `DD/MM/AAAA` | Data programada da viagem |
| `hora_viagem_programada` | Hora | `HH:MM:SS` | Hora programada da viagem |
| `data_inicio_viagem` | Data/Hora | `DD/MM/AAAA HH:MM:SS` | Data e hora de início da viagem |
| `data_fim_viagem` | Data/Hora | `DD/MM/AAAA HH:MM:SS` | Data e hora de término da viagem |
| `sentido_linha` | Texto | — | Sentido da viagem: `0` = ida, `1` = volta |
| `latitude` | Latitude | — | Latitude do ponto final |
| `longitude` | Longitude | — | Longitude do ponto final |
| `pdop` | Numérico | — | PDOP (Position Dilution of Precision) |
| `numero_imei` | Numérico | — | IMEI do equipamento de transmissão |
| `in_transbordo` | Numérico | — | Indica transbordo: `1` = sim, `0` = não |
| `codigo_viagem_transbordo` | Numérico | — | Código da viagem de transbordo, quando houver |

---

### Configurações

As principais constantes do script podem ser ajustadas diretamente no arquivo:

| Variável | Padrão | Descrição |
|---|---|---|
| `ANO_MINIMO` | `2024` | Ano mínimo dos arquivos a baixar |
| `DOWNLOAD_DIR` | `data/bronze/` | Diretório de destino dos CSVs |
| `STATE_FILE` | `./antt_state.json` | Arquivo de controle de downloads |
| `CHECK_INTERVAL_MINUTES` | `60` | Intervalo do modo `--monitor` (em minutos) |

## Enriquecimento — Município de Destino

### Descrição

O script `municipios_viagens.py` enriquece os CSVs de viagens da camada **bronze**
com o município de destino de cada viagem, determinado a partir das coordenadas
GPS de fim de viagem (`latitude` / `longitude`).

A resolução do município é feita por **vizinho mais próximo** via KD-Tree, utilizando os centroides de todos os municípios
brasileiros como referência. Os arquivos enriquecidos são salvos na camada
**silver**, sem modificar os dados originais.

---

### Fonte de Referência Geográfica

| Campo    | Valor                                                                                          |
|----------|-----------------------------------------------------------------------------------------------|
| Dataset  | Municípios Brasileiros — kelvins/Municipios-Brasileiros                                       |
| URL      | https://raw.githubusercontent.com/kelvins/Municipios-Brasileiros/main/csv/municipios.csv      |
| Campos usados | `codigo_ibge`, `nome`, `latitude`, `longitude`, `codigo_uf`                            |

---

### Como Usar

**Instalação das dependências:**
```bash
pip install pandas numpy scipy
```

> ⚠️ É necessário ter executado o `extract_antt.py` antes, para que existam
> arquivos na camada bronze.

**Execução:**
```bash
python municipios_viagens.py
```
O script varre automaticamente todos os arquivos `viagem_regular_*.csv`
presentes em `data/bronze/` e gera os correspondentes em `data/silver/`.

---

### Comportamento

- **Incremental**: arquivos já presentes em `data/silver/` são ignorados.
- **Tolerante a erros de GPS**: coordenadas a mais de 150 km de qualquer
  município são tratadas como inválidas e recebem `NaN` nas colunas novas.
- **Tolerante a formatos variados**: detecta automaticamente o separador
  do CSV (`,` ou `;`) e aceita vírgula como separador decimal em lat/long.
- **Paralelismo na KD-Tree**: a busca usa todos os núcleos disponíveis
  (`workers=-1`).

---

### Colunas Adicionadas

| Coluna | Tipo | Descrição |
|---|---|---|
| `municipio_destino` | Texto | Nome do município mais próximo ao ponto de fim da viagem |
| `uf_destino` | Texto | Sigla do estado (ex: `SP`, `RJ`) |
| `dist_municipio_km` | Numérico | Distância em km entre o ponto GPS e o centroide do município |

> Registros sem coordenada válida ou com GPS fora do território nacional
> (distância > 150 km) recebem `NaN` nas três colunas.

---

### Arquivos Gerados

| Arquivo | Descrição |
|---|---|
| `data/silver/viagem_enriquecida_MM_YYYY.csv` | CSV original + 3 colunas de município |

---

### Configurações

| Variável | Padrão | Descrição |
|---|---|---|
| `BRONZE_DIR` | `data/bronze/` | Diretório de entrada (CSVs brutos) |
| `SILVER_DIR` | `data/silver/` | Diretório de saída (CSVs enriquecidos) |
| `DISTANCIA_MAX_KM` | `150.0` | Distância máxima para considerar uma coordenada válida |
| `RAIO_TERRA_KM` | `6371.0` | Raio da Terra usado no cálculo Haversine |
| `URL_GEO` | *(ver acima)* | URL do dataset de municípios brasileiros |