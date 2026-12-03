# Clima das Cidades Brasileiras (INMET)

Site com back em Python (Flask + Pandas + NumPy + Matplotlib/Seaborn) com 3 telas:
**Rankings** (filtro por estado, capital/nao capital, populacao), **Comparar duas cidades** e **Evolucao por ano**.

## Como rodar
1. `pip install -r requirements.txt`
2. Baixe os ZIPs anuais em https://portal.inmet.gov.br/dadoshistoricos e extraia cada um na pasta do seu ano:
   `data/raw/2015/`, `data/raw/2016/`, ... (os CSVs `INMET_<REG>_<UF>_<COD>_<ESTACAO>_<ini>_A_<fim>.CSV` ficam direto dentro).
   Se o ZIP extrair uma subpasta extra, tudo bem: o codigo varre recursivamente e le o ano pelo nome do arquivo.
3. `python -m src.gerar_municipios`  (so uma vez: baixa populacao do Censo 2022 e capitais; precisa de internet)
4. `python -m src.pipeline --de 2015 --ate 2024`  (le, limpa, agrega e salva em `data/processed/`)
5. `python app.py` e abra http://localhost:5000

## Pipeline (src/)
- `limpeza.py`: `carregar_dados` (loop + Regex + metadados), `limpar_dados` (-9999 -> NaN, valores impossiveis, UTC -> Brasilia), `agregar_diario` (horario -> diario; precipitacao SOMA), `associar_cidades` (cidade e UF vem do NOME do arquivo; populacao/capital vem do IBGE por UF + nome).
- `analise.py`: media/mediana/desvio/max/min, precipitacao acumulada, dias de chuva (>= 1 mm) e chuva forte (>= 30 mm), mes mais quente/chuvoso, correlacao temp x chuva, ranking, comparacao, evolucao (tendencia com `np.polyfit`).
- `graficos.py`: linha, barras, boxplot, dispersao e heatmap.
- `pipeline.py` orquestra; `app.py` expoe a API e as paginas.

## Regras de limpeza (citar nas limitacoes)
- Dia com menos de 18 leituras horarias validas vira NaN; cidade/ano com menos de 300 dias validos e descartado.
- Cidade = UF + nome da estacao antes do ' - ' (ex.: `SAO PAULO - MIRANTE` -> Sao Paulo/SP). Uma estacao por cidade (a com mais dias validos).
- Estacao que nao casa com municipio do IBGE (ex.: `ABROLHOS`) aparece sem populacao/capital e some dos rankings filtrados por populacao.
- Estacoes automaticas tem lacunas (falhas de sensor); medias anuais podem ser enviesadas em anos incompletos.
