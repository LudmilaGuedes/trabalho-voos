# PROJECT CANVAS – PARTE I
| Seção                  | Descrição |
|-------------------------|-----------|
| **Problema**            | Compreender de que forma as condições climáticas impactam tanto a malha aérea brasileira quanto o transporte rodoviário de passageiros, especialmente em relação a atrasos, e identificar estratégias operacionais para mitigar esses impactos quando o clima não for o principal fator causador. |
| **Proposta de Solução** | Desenvolver um modelo que analise as principais causas de atrasos de voos e viagens de ônibus e determine se elas são oriundas de problemas internos (logística) ou externos (clima). |
| **KPIs de Sucesso**     | - Como as mudanças climáticas em virtude das estações do ano afetam a logística dos aeroportos e das rotas rodoviárias.<br>- Correlação entre eventos climáticos e atrasos de voos e ônibus.<br>- Proporção de atrasos classificados como logística vs. clima por modal. |
| **Fontes de Dados**     | - **ANAC (csv):** [Link](https://sistemas.anac.gov.br/dadosabertos/Voos%20e%20opera%C3%A7%C3%B5es%20a%C3%A9reas/Voo%20Regular%20Ativo%20(28VRA%29/2025/) – (150 MB)<br>- **ANTT (csv):** [Link](https://dados.antt.gov.br/dataset/monitriip-servico-regular-viagens) – viagens de ônibus interestaduais<br>- **Open-Meteo (json):** [Link](https://open-meteo.com/en/docs) – clima histórico para ônibus<br>
| **Estratégia de Ingestão** | - **Mecanismo de Captura:** Scripts em Python (csv + APIs REST)<br>- **Ponto de pouso:** EC2<br>- **Armazenamento:** S3 |
| **Estimativa de Custo** | Estimativa de custo mensal:  |