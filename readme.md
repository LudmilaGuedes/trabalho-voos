# Readme
# Arquitetura do modelo: 
![Arquitetura AWS](arquitetura.png)

## Pipeline completo (main.py)
```
extract_antt.py
      ↓
clean_aerodromos.py 
      ↓                                  
clean_voos.py 
      ↓                                  
wether_enrich.py                         
      ↓                                  
classificar_atraso.py 

municipios_viagens.py
      ↓
clima_viagens_onibus.py     ← dados de ônibus
      ↓
analise_viagens_onibus.py

analise_viagens_voos.py     ← depende de classificar_atraso.py
```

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
## Agendamento automático (Cron Job)

O script de extração da ANTT está configurado para rodar automaticamente **uma vez por ano, todo dia 31 de janeiro às 06:00**, via cron job.

```
0 6 31 1 * /home/julia/IBMEC/PROJETOSIV/projetocd4/.venv/bin/python /home/julia/IBMEC/PROJETOSIV/projetocd4/TrabalhoVoos/src/ingestion/extract_antt.py >> /home/julia/IBMEC/PROJETOSIV/projetocd4/logs/antt_cron.log 2>&1
```

### Verificar o cron job

```bash
crontab -l
```

### Consultar logs da última execução

```bash
cat /home/julia/IBMEC/PROJETOSIV/projetocd4/logs/antt_cron.log
```

### Testar manualmente

```bash
/home/julia/IBMEC/PROJETOSIV/projetocd4/.venv/bin/python \
  /home/julia/IBMEC/PROJETOSIV/projetocd4/TrabalhoVoos/src/ingestion/extract_antt.py
```
## TRANSFORMATION: 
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

> É necessário ter executado o `extract_antt.py` antes, para que existam
> arquivos na camada bronze.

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



## Enriquecimento Climático 

Terceira etapa do pipeline. Cruza os dados de viagens da camada **silver** com dados climáticos históricos do dia exato de cada viagem, utilizando as coordenadas do ponto de fim já presentes nos dados da ANTT.

### Fonte de dados

[Open-Meteo Archive API](https://archive-api.open-meteo.com/v1/archive) — gratuita, sem necessidade de chave de API.

### Colunas adicionadas

| Coluna | Descrição |
|---|---|
| `temp_media_c` | Temperatura média do dia (°C) |
| `precipitacao_mm` | Precipitação total do dia (mm) |
| `chuva_mm` | Chuva total do dia (mm) |
| `vento_max_kmh` | Velocidade máxima do vento (km/h) |


### Estratégia de consulta

Em vez de fazer uma chamada à API por viagem, o script agrupa as viagens por **(latitude, longitude, mês)** e busca os dados climáticos do mês inteiro de uma vez. A data exata de cada viagem é então cruzada com o resultado via join, resultando em um único valor climático por viagem com o mínimo de requisições possível.

### Resiliência

- **Cache em disco** (via `requests_cache`): evita reconsultar a API para grupos já processados, com validade de 1 hora.
- **Cache em memória**: elimina duplicatas dentro da mesma execução.
- **Rate limiting**: intervalo mínimo de 2,5s entre chamadas reais à API.
- **Retry com backoff exponencial**: até 6 tentativas em caso de falha ou erro 429.
- **Checkpoints automáticos**: o progresso é salvo em disco a cada 500 grupos processados.
- **Graceful shutdown**: ao interromper a execução (`Ctrl+C`), o estado atual é salvo antes de encerrar.


## Análise de Atrasos (`analise_viagens_onibus.py`)

Quarta e última etapa do pipeline. Lê os arquivos da camada **gold**, calcula atrasos por viagem, classifica o motivo de cada atraso e gera análises estatísticas e visuais.

### Lógica de atraso

Uma viagem é considerada atrasada quando sua data/hora real de início é posterior à data/hora programada:

```
houve_atraso = data_inicio_viagem > data_hora_programada
```

### Classificação do motivo

O motivo não é avaliado individualmente por viagem, mas pelo **contexto do grupo** (dia + período do dia). A premissa é: se a maioria das viagens de um mesmo período atrasou sem clima adverso, o problema é de ordem operacional.

| Condição | Motivo |
|---|---|
| > 65% do grupo atrasou **e** sem clima adverso | `logística` |
| Atrasou, mas não se enquadra acima | `clima` |
| Não atrasou | `None` |

**Thresholds de clima adverso** (ajustáveis nas configurações):

| Variável | Limiar |
|---|---|
| `precipitacao_mm` | > 5,0 mm |
| `chuva_mm` | > 5,0 mm |
| `vento_max_kmh` | > 35,0 km/h |

### Períodos do dia

| Período | Horário |
|---|---|
| Manhã | 05:00 – 11:59 |
| Tarde | 12:00 – 17:59 |
| Noite | 18:00 – 04:59 |

### Entrada e saída

```
data/gold/viagem_clima_*.csv  →  data/gold/analytics/viagens_com_atraso.csv
```

### Como executar

```bash
# Apenas processar e gerar o CSV
pip install pandas numpy
python analise_viagens_onibus.py

# Para gerar os gráficos, instale também
pip install matplotlib seaborn statsmodels
```

### Análises visuais

Execute `analise_visual_onibus()` para gerar os seguintes gráficos:

- **Box plot** das 15 linhas com maior mediana de atraso
- **Barras** de atraso médio por condição climática (chuva, vento forte, nublado, céu limpo)
- **Barras** de atraso médio por período do dia
- **Heatmap** de correlação entre variáveis climáticas e tempo de atraso
- **Regressão linear OLS** com coeficientes de impacto de cada variável climática no atraso em minutos

### Resumo de saída no terminal

Ao final do processamento, o script exibe um resumo consolidado:

```
Total de viagens   : 00.000
Com atraso         : 00.000 (00.0%)
  → Logística      : 00.000
  → Clima          : 00.000
Salvo em           : data/gold/analytics/viagens_com_atraso.csv
```

### Modelos Preditivos de Atraso: 
#### treinar_modelo_onibus: 
Lê data/gold/viagens_com_atraso.csv
Features: nu_linha, tipo_viagem, sentido_linha, uf_destino, dist_municipio_km, periodo_dia + variáveis climáticas
Clima com 70% de nulos → tratado com SimpleImputer(median) no pipeline
Remove outliers acima do percentil 95 (> 212 min)
Treina Random Forest e salva modelo_atrasos_onibus.pkl

#### modelo_preditivo_onibus: 
Carrega o .pkl e faz previsão interativa
Inputs simplificados para o usuário:

Município de origem (nome)
Município de destino (nome)
Data (AAAA-MM-DD)
Hora de saída (HH:MM)
Se a API falhar ou o usuário não querer, usa as médias históricas automaticamente

Campo	Como
uf_destino	Lookup no dataset de municípios (mesmo do municipios_viagens.py)
dist_municipio_km	Haversine entre centroides de origem e destino
periodo_dia	Calculado da hora de saída
Clima	API Open-Meteo usando lat/lon da origem
nu_linha, tipo_viagem, sentido_linha	None → SimpleImputer usa mediana do treino
O modelo usa médias históricas de clima em duas situações:

1. A API falha — quando a requisição à Open-Meteo retorna erro. Isso acontece por:

Data passada (a Open-Meteo é uma API de previsão, não histórico)
Sem conexão com a internet
Timeout ou erro HTTP
2. A API retorna sucesso mas o campo fica None — não acontece nesse código, mas seria tratado da mesma forma.

Como as "médias históricas" funcionam na prática
Não são médias calculadas por você. São as medianas dos dados de treino, calculadas automaticamente pelo SimpleImputer(strategy="median") dentro do pipeline durante o treinamento.

Quando o modelo foi treinado em treinar_modelo_onibus.py, o SimpleImputer memorizou a mediana de cada coluna climática no conjunto de treino. Quando um valor None chega na previsão, ele substitui por essa mediana salva.

Ou seja: o modelo vai prever como se o clima fosse o clima típico médio dos dados históricos da ANTT — não o clima real do dia da viagem.

Impacto prático
Olhando os dados do CSV, 70% das linhas não tinham dados climáticos — então o modelo foi treinado majoritariamente sem clima. Isso significa que as variáveis climáticas têm peso relativamente baixo nas previsões, e usar a mediana ou o valor real não vai mudar muito o resultado final. As features mais importantes para esse modelo são provavelmente nu_linha, dist_municipio_km e periodo_dia.


Como executar:


# 1. Treinar (só precisa rodar uma vez)
python src/transformation/treinar_modelo_onibus.py

# 2. Prever
python src/transformation/modelo_preditivo_onibus.py



