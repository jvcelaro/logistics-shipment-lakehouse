# Logistics – Modelos de previsão avaliados para o case

## Objetivo

Este documento resume os principais modelos que podem ser utilizados para prever a volumetria semanal do case Logistics, considerando o nível de granularidade disponível:

```text
Semana × Filial × Tipo de Carga
```

A base possui aproximadamente 38 semanas observadas por série individual. Essa limitação é central para a escolha do modelo: arquiteturas muito complexas podem sofrer overfitting e modelos sazonais anuais não possuem ciclos completos suficientes para estimação confiável.

---

## Principais modelos aplicáveis

| Modelo | Aplicação no case | Pontos fortes | Limitações neste dataset | Recomendação |
|---|---|---|---|---|
| **Naive / Seasonal Naive** | Baseline para comparar qualquer modelo mais sofisticado | Simples, transparente e difícil de “enganar”; mostra se ML realmente agrega valor | Seasonal Naive anual exigiria ~52 semanas ou mais; a base possui apenas ~38 semanas | **Obrigatório como baseline**. Usar Naive Last e, opcionalmente, lag sazonal operacional configurável (ex.: 4 semanas) |
| **Média móvel** | Baseline suavizado das últimas semanas | Muito interpretável; reduz ruído pontual | Reage lentamente a mudanças de tendência e não incorpora calendário/categorias | **Útil como baseline adicional** |
| **Exponential Smoothing** | Séries com nível/tendência relativamente suaves | Simples, rápido e interpretável | Pouca flexibilidade para variáveis externas | **Bom benchmark estatístico** |
| **Holt** | Captura nível + tendência por Filial × Tipo de Carga | Adequado para séries curtas; interpretável; não exige sazonalidade anual | Não incorpora diretamente feriados, categoria ou regras sazonais externas | **Escolhido como benchmark estatístico** |
| **Holt-Winters** | Captura nível + tendência + sazonalidade | Muito bom quando há ciclos sazonais repetidos | Para sazonalidade anual semanal seriam necessários ciclos de ~52 semanas; não existem no histórico | **Não recomendado neste momento** |
| **ARIMA** | Modelagem de autocorrelação temporal | Metodologia clássica; boa explicabilidade estatística | Poucos pontos por série; parametrização por 9 séries; não incorpora naturalmente muitas features externas | **Possível experimento, não modelo principal** |
| **SARIMA / SARIMAX** | ARIMA com sazonalidade e/ou variáveis externas | Poderoso quando há histórico longo e sazonalidade clara | Histórico insuficiente para sazonalidade anual; complexidade desnecessária para o tamanho da base | **Não priorizar** |
| **Prophet** | Tendência, calendário, feriados e sazonalidade | Fácil incorporar feriados; boa comunicação | Pouco histórico para aprender sazonalidades; 9 séries pequenas; pode introduzir complexidade sem ganho | **Opcional, não prioritário** |
| **Regressão Linear / Ridge** | Features de calendário, filial, categoria e lags | Muito interpretável; bom benchmark supervisionado | Relações podem ser não lineares; interações exigem engenharia manual | **Bom baseline de ML opcional** |
| **Random Forest** | Relações não lineares em features tabulares | Robusto e simples | Extrapola tendência mal; pode perder estrutura temporal | **Possível experimento** |
| **XGBoost** | Dataset tabular com lags, médias móveis, filial, tipo, feriados e sazonalidade | Captura não linearidades e interações; funciona bem com dados tabulares; permite importância de features | Precisa de feature engineering temporal correto e validação sem leakage | **Modelo principal escolhido** |
| **LightGBM** | Alternativa ao XGBoost | Rápido e eficiente | Ganho prático pouco relevante em uma base tão pequena | **Alternativa ao XGBoost** |
| **LSTM / GRU** | Sequências temporais longas e complexas | Aprende padrões sequenciais | ~38 observações por série é muito pouco; alto risco de overfitting | **Não recomendado** |
| **Temporal Fusion Transformer / Transformers** | Forecasting multivariado em escala | Muito poderoso em datasets grandes | Totalmente desproporcional ao volume de dados deste case | **Não recomendado** |

---

# Estratégia escolhida

A abordagem definida para o case será:

```text
Naive / Seasonal Baseline
        ↓
Holt
        ↓
XGBoost
        ↓
Time-Series Cross Validation
        ↓
Forecast por Filial × Tipo de Carga
        ↓
Capacity Planning
```

## Por que três níveis de modelo?

### 1. Baseline – Naive

Serve como referência mínima.

Se um modelo sofisticado não conseguir superar uma previsão extremamente simples, sua complexidade não está justificada.

Exemplos:

```text
Naive Last:
Forecast(t+1) = Volume(t)
```

```text
Naive Lag-k:
Forecast(t) = Volume(t-k)
```

O script permite configurar `k`. Como não existe um ano completo de histórico, não utilizaremos lag anual de 52 semanas como padrão.

### 2. Holt

Representa o benchmark estatístico clássico.

O Holt modela:

```text
Nível + Tendência
```

Ele é especialmente apropriado como comparação porque a análise exploratória já identificou crescimento de volume entre janeiro e setembro.

### 3. XGBoost

Será o modelo principal porque permite combinar a informação histórica da série com variáveis de negócio.

Features planejadas:

#### Temporais

- mês;
- trimestre;
- semana do ano;
- semana do mês;
- seno/cosseno da semana do ano;
- indicador de feriado;
- quantidade de feriados na semana.

#### Categóricas

- filial;
- tipo de carga.

#### Histórico da série

- `lag_1`;
- `lag_2`;
- `lag_3`;
- `lag_4`;
- média móvel de 4 semanas;
- média móvel de 8 semanas;
- desvio padrão móvel de 4 semanas.

#### Sazonalidade de negócio

Regras extraídas da aba de sazonalidade, por exemplo:

- Brinquedos: alta em outubro e pico em novembro/dezembro;
- Medicamentos: alta em outubro e novembro/dezembro;
- Automobilístico: pressão negativa em outubro e aumento em dezembro.

---

# Validação

Não será utilizado `train_test_split(shuffle=True)`.

A ordem temporal precisa ser preservada para evitar data leakage.

O script utiliza validação temporal expansiva sobre as últimas semanas disponíveis:

```text
Treino até t-1 → prevê t
Treino até t   → prevê t+1
Treino até t+1 → prevê t+2
...
```

Os mesmos folds são utilizados para comparar:

- Naive;
- Naive lag-k;
- Holt;
- XGBoost.

## Métricas principais

### MAE

Erro absoluto médio em unidades de volume.

```text
MAE = média(|Real - Previsto|)
```

### RMSE

Penaliza erros grandes de maneira mais intensa.

### WAPE

Métrica operacional principal:

```text
WAPE = soma(|Real - Previsto|) / soma(Real)
```

É especialmente útil porque pode ser comunicado como percentual do volume total.

---

# Tratamento de qualidade antes do treinamento

O pipeline também considera dois problemas encontrados na Fase 1.

## Semana ausente – 31/08/2026

A grade semanal completa é reconstruída para cada combinação:

```text
Semana × Filial × Tipo_Carga
```

A semana faltante é marcada e pode ser interpolada para permitir a criação consistente de lags.

## Outlier – 01/06/2026

O script permite dois cenários:

```text
--outlier-mode keep
```

Mantém os valores originais.

```text
--outlier-mode interpolate
```

Substitui os valores da semana anômala por interpolação temporal dentro de cada série.

Isso permite realizar análise de sensibilidade em vez de apagar silenciosamente o dado.

---

# Capacity Planning

Headcount não será utilizado como driver direto da previsão de demanda.

A lógica será separada em dois problemas:

```text
1. Forecast de demanda
2. Dimensionamento de capacidade
```

A produtividade histórica é estimada por filial:

```text
Produtividade = Volume semanal total da filial / Headcount mensal
```

O script utiliza a mediana histórica como referência de produtividade sustentável.

Depois:

```text
HC necessário = ceil(Volume previsto / Produtividade de referência)
```

E:

```text
Déficit de HC = max(HC necessário - HC atual, 0)
```

Isso permite transformar o forecast em uma recomendação operacional concreta.

---

# Escolha final

**Modelo principal:** XGBoost com features temporais, lags, médias móveis, feriados e sazonalidade de negócio.

**Benchmarks:** Naive/lag-k e Holt.

**Validação:** Time-Series Cross Validation expansiva.

**Saída operacional:** previsão semanal por `Filial × Tipo_Carga`, agregação por filial e estimativa de necessidade de headcount.

A escolha equilibra:

- desempenho;
- explicabilidade;
- baixo volume de dados;
- capacidade de incorporar informação operacional;
- ausência de histórico suficiente para modelos sazonais anuais ou deep learning.

---

# Backtest temporal multi-step

Resultados regenerados em uma execução local com `data/sample_data.xlsx`, usando horizonte de 13 semanas, `seasonal_lag=4`, `cv_splits=8` e `outlier_mode=interpolate`. O comando foi `uv run --no-sync logistics-forecast --input data/sample_data.xlsx --output-dir outputs --horizon 13 --seasonal-lag 4 --cv-splits 8 --outlier-mode interpolate`.

O backtest reproduz o horizonte operacional de 13 semanas com dois folds expansivos. O tratamento de lacunas e do outlier é ajustado dentro de cada origem, sem usar o período de teste. A execução encontrou 38 semanas observadas, uma semana totalmente ausente no intervalo esperado de 39 semanas e nove séries observadas. Cada modelo tem 225 previsões avaliáveis (26 semanas × 9 séries − 9 registros da semana sem observações).

Os baselines de média móvel são recursivos: a previsão de cada passo é adicionada ao histórico daquela série e usada no cálculo dos passos seguintes. Os números abaixo vêm do `cv_metrics.csv` gerado pela execução indicada; percentuais estão arredondados para duas casas.

| Modelo | MAE | MAPE | RMSE | WAPE |
|---|---:|---:|---:|---:|
| Moving Average 12 | 1.616,07 | **26,35%** | 2.120,38 | 19,52% |
| Moving Average 8 | **1.605,47** | 26,63% | 2.142,59 | **19,39%** |
| Moving Average 4 | 1.674,73 | 27,91% | 2.293,10 | 20,22% |
| XGBoost | 1.686,02 | 28,41% | 2.241,65 | 20,36% |
| Naive Lag-4 | 1.948,30 | 31,28% | 2.525,93 | 23,53% |
| Holt | 1.973,19 | 32,34% | 3.061,18 | 23,83% |
| Naive Last | 2.228,57 | 34,81% | 2.938,26 | 26,91% |

Nesta execução, Moving Average 12 tem o menor MAPE e Moving Average 8 tem o menor WAPE/MAE. XGBoost permanece configurado como modelo final fixo no script, mas os resultados não o sustentam como vencedor dessas métricas. Reavalie a escolha antes de apresentar XGBoost como champion.
