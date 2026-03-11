# Dicionário de Dados  
## Internacional – Linhas Acordadas Mercosul

## Descrição do Conjunto de Dados

Este conjunto de dados contém informações sobre as linhas internacionais de transporte rodoviário de passageiros acordadas entre o Brasil e países do Mercosul.

Os registros descrevem as rotas autorizadas, os acordos firmados entre os países e as características operacionais dessas linhas.

### Possíveis usos analíticos

- Análise de conectividade internacional rodoviária  
- Estudo de integração logística entre países do Mercosul  
- Análise de pontos fronteiriços mais utilizados  
- Identificação de frequência de rotas internacionais  
- Análise de distribuição geográfica de linhas internacionais  

---

# Estrutura da Tabela

| Campo | Tipo | Formato | Descrição |
|------|------|------|------|
| Origem_x_Destino | Alfanumérico | Texto | Países de origem e destino da linha internacional. |
| Ligação | Alfanumérico | Texto | País estrangeiro que possui ligação com o Brasil na linha acordada. |
| N° | Numérico | Decimal | Número identificador do acordo ou registro da linha. |
| Linha | Alfanumérico | Texto | Nome da linha internacional contendo cidade e país de origem e destino. |
| Frequências | Alfanumérico | Texto | Descrição da frequência de operação da linha (ex: semanal, diária, etc.). |
| Acordo | Alfanumérico | Texto | Informação sobre a ata ou documento e data em que o acordo foi firmado. |
| Tipo_de_Serviço | Alfanumérico | Texto | Classificação do tipo de serviço prestado na linha internacional. |
| Seções | Alfanumérico | Texto | Descrição dos pontos de seção ou paradas intermediárias ao longo da linha. |
| Ponto_Fronteiriço | Alfanumérico | Texto | Nome da cidade fronteiriça utilizada para travessia entre os países. |
| Observações | Alfanumérico | Texto | Campo livre contendo observações adicionais sobre a linha. |