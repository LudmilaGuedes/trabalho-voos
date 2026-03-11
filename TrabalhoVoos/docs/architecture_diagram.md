# PROJECT CANVAS – PARTE I

| Seção                  | Descrição |
|-------------------------|-----------|
| **Problema**            | Compreender de que forma as condições climáticas impactam a malha aérea brasileira, especialmente em relação a atrasos e cancelamentos de voos, e identificar estratégias operacionais para mitigar esses impactos quando o clima não for o principal fator causador. |
| **Proposta de Solução** | Desenvolver um modelo que analise as principais causas de atrasos de voos e determinar se elas são oriundas de problemas internos ou externos (Clima). |
| **KPIs de Sucesso**     | - Como as mudanças climáticas em virtude das estações do ano afetam a logística dos aeroportos.<br>- Correlação entre eventos climáticos e cancelamento/atrasos de voos. |
| **Fontes de Dados**     | - **ANAC (csv):** [Link](https://sistemas.anac.gov.br/dadosabertos/Voos%20e%20opera%C3%A7%C3%B5es%20a%C3%A9reas/Voo%20Regular%20Ativo%20(28VRA%29/2025/) – (150 MB)<br>- **Open-Meteo (json):** [Link](https://open-meteo.com/en/docs) |
| **Estratégia de Ingestão** | - **Mecanismo de Captura:** Script em Python (csv) e Postman (API)<br>- **Ponto de pouso:** EC2<br>- **Armazenamento:** S3 |
| **Estimativa de Custo** | Estimativa de custo mensal: Usar a AWS Pricing Calculator. |