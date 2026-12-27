# Logistics – Operations Systems Case Study

## 0. Visão geral

Este documento consolida o estado final da solução desenvolvida para o case de **Analista de Sistemas Operacionais PL**.

O objetivo é transformar três fontes operacionais — volumetria, recursos e calendário/sazonalidade — em um pipeline capaz de:

1. avaliar a qualidade dos dados;
2. identificar tendências e riscos operacionais;
3. comparar diferentes abordagens de forecasting;
4. selecionar um modelo de demanda com base em validação temporal;
5. projetar volume semanal por `Filial × Tipo_Carga`;
6. converter o forecast em uma estimativa de necessidade de pessoas por filial;
7. disponibilizar saídas estruturadas para análise e Power BI.

A arquitetura final pode ser resumida como:

```text
XLSX
  ↓
Data Quality
  ↓
Tratamento / Feature Engineering
  ↓
Modelos candidatos
Naive / Moving Average / Holt / XGBoost
  ↓
Time-Series Cross Validation
  ↓
Comparação MAE / RMSE / MAPE / WAPE
  ↓
Modelo Champion
  ↓
Forecast Semana × Filial × Tipo_Carga
  ↓
Agregação por filial
  ↓
Produtividade histórica + HC atual
  ↓
Capacity Planning
  ↓
Risco operacional
```

> Neste case, XGBoost permanece como modelo final fixo. O backtest multi-step mais recente, porém, aponta menor MAPE para Moving Average 12 e menor WAPE para Moving Average 8; portanto, a evidência atual não sustenta XGBoost como vencedor dessas métricas. A troca automática do champion não está implementada.

---

# 1. Fontes de dados e objetivo analítico

O workbook analisado contém três fontes principais:

| Fonte | Conteúdo | Uso na solução |
|---|---|---|
| `VOLUMES SEMANA` | Volume por semana, filial e tipo de carga | Histórico de demanda e target do forecasting |
| `HC_PESSOAS_MENSAL` | Headcount mensal por filial | Produtividade e Capacity Planning |
| `Feriados_Sazonalidade` | Feriados e informações sazonais | Features de calendário e regras de negócio |

A análise procura responder duas perguntas principais:

> **Quanto volume devemos esperar nas próximas semanas?**

> **A capacidade atual das filiais parece suficiente para processar esse volume?**

É importante separar esses problemas:

```text
Demanda ≠ Capacidade
```

O headcount não é utilizado como feature direta do forecast de demanda. Ele entra somente depois da previsão, na etapa de Capacity Planning.

---

# 2. Data Quality

## 2.1. Volumetria semanal

Foram encontrados:

- 342 registros;
- ausência de valores nulos;
- ausência de duplicidades;
- ausência de volumes negativos;
- ausência de volumes iguais a zero;
- três filiais;
- três tipos de carga;
- nove combinações esperadas por semana.

A granularidade é:

```text
Inicio_Semana × Filial × Tipo_Carga
```

## 2.2. Semana ausente – 31/08/2026

O histórico vai de **05/01/2026 a 28/09/2026**.

Nesse intervalo deveriam existir 39 semanas, mas apenas 38 estão presentes. A semana inteira de **31/08/2026** está ausente.

Esse é um problema importante porque não é detectado simplesmente procurando `NULL`: os nove registros esperados da semana não existem.

No pipeline, a grade temporal é reconstruída e a ausência é marcada explicitamente. Para manter lags e rolling features consistentes, a semana pode ser interpolada dentro de cada série.

> A imputação serve para continuidade analítica e não deve apagar o fato de que o dado original estava ausente.

## 2.3. Outlier – 01/06/2026

A semana de **01/06/2026** apresenta aproximadamente **25.397 unidades**, muito abaixo das semanas vizinhas:

| Semana | Volume total |
|---|---:|
| 25/05/2026 | 72.959 |
| **01/06/2026** | **25.397** |
| 08/06/2026 | 80.578 |
| 15/06/2026 | 73.112 |
| 22/06/2026 | 86.713 |

A queda aparece simultaneamente em praticamente todas as filiais e categorias, sugerindo um possível evento sistêmico, como:

- semana parcial;
- indisponibilidade operacional;
- paralisação;
- mudança de sistema;
- problema de integração/coleta;
- erro de carregamento.

O pipeline suporta dois tratamentos:

```text
--outlier-mode keep
```

Mantém o valor original.

```text
--outlier-mode interpolate
```

Substitui temporariamente a observação por interpolação dentro de cada série.

A decisão é tratada como análise de sensibilidade, e não como remoção silenciosa do dado.

## 2.4. Ausência de UF

A descrição do case menciona análise por UF, porém a volumetria possui apenas:

- `Inicio_Semana`;
- `Filial`;
- `Tipo_Carga`;
- `Volume`.

Caso uma análise estadual fosse obrigatória, seria necessária uma dimensão adicional:

```text
Filial → UF
```

## 2.5. Estrutura da tabela de Headcount

A base de HC está originalmente em formato wide, por exemplo:

```text
Pessoas_Janeiro_2026
Pessoas_Fevereiro_2026
Pessoas_Marco_2026
...
```

Para análise, o pipeline converte a estrutura para formato longo:

| Filial | Month | Headcount |
|---|---|---:|
| Branch C | 2026-01 | 28 |
| Branch C | 2026-02 | 27 |
| Branch C | 2026-03 | 29 |

Isso simplifica joins, cálculos de produtividade e integração com BI.

---

# 3. Principais insights históricos

## 3.1. Volume total

O período analisado contém aproximadamente:

**2,71 milhões de unidades**

### Distribuição por filial

| Filial | Volume acumulado | Participação |
|---|---:|---:|
| Branch B | 954.908 | 35,2% |
| Branch C | 902.097 | 33,2% |
| Branch A | 856.313 | 31,6% |

A distribuição é relativamente equilibrada entre as três unidades.

## 3.2. Distribuição por tipo de carga

| Tipo de carga | Volume acumulado | Participação |
|---|---:|---:|
| Medicamento | 1.003.668 | 37,0% |
| Brinquedos | 893.473 | 32,9% |
| Automobilístico | 816.177 | 30,1% |

Medicamentos representam a maior categoria em volume total.

## 3.3. Crescimento da demanda

Como meses possuem números diferentes de semanas, a comparação utiliza **volume médio semanal por mês**.

| Mês | Volume médio semanal |
|---|---:|
| Jan | 64.224 |
| Fev | 63.089 |
| Mar | 68.174 |
| Abr | 70.770 |
| Mai | 73.238 |
| Jun | 68.639 |
| Jul | 75.954 |
| Ago | 75.846 |
| Set | 84.193 |

O volume médio semanal passou aproximadamente de:

```text
64,2 mil → 84,2 mil
```

entre janeiro e setembro, crescimento aproximado de **31%**.

Isso é uma evidência importante para utilizar modelos capazes de representar tendência.

## 3.4. Evolução por categoria

Médias semanais aproximadas:

| Tipo | Janeiro | Setembro |
|---|---:|---:|
| Automobilístico | 18,4 mil | 23,5 mil |
| Brinquedos | 20,4 mil | 28,9 mil |
| Medicamentos | 25,4 mil | 31,8 mil |

Brinquedos e medicamentos são os principais vetores de crescimento recente.

---

# 4. Recursos, produtividade e risco operacional

## 4.1. Evolução de Branch C

Headcount mensal observado:

| Mês | Pessoas |
|---|---:|
| Jan | 28 |
| Fev | 27 |
| Mar | 29 |
| Abr | 30 |
| Mai | 30 |
| Jun | 31 |
| Jul | 27 |
| Ago | 22 |
| Set | 25 |

Entre junho e agosto, Branch C caiu de **31 para 22 pessoas**, redução próxima de 29%.

## 4.2. Produtividade histórica

A produtividade utilizada no pipeline é:

```text
Produtividade semanal = Volume semanal da filial / Headcount do mês
```

Para Branch C, o indicador passou aproximadamente de:

```text
752 → 1.102 volumes/pessoa/semana
```

entre janeiro e setembro, aumento próximo de **47%**.

Isso não deve ser interpretado automaticamente como ganho de eficiência. Também pode indicar:

- sobrecarga;
- aumento de horas extras;
- redução de ociosidade;
- automação;
- deterioração de SLA;
- backlog;
- mudança operacional.

A conclusão adequada é:

> Branch C apresenta forte aumento de volume por colaborador e merece investigação operacional adicional.

---

# 5. Calendário e sazonalidade de negócio

A aba `Feriados_Sazonalidade` mistura duas entidades:

1. calendário de feriados;
2. regras qualitativas de sazonalidade por tipo de carga.

Uma estrutura ideal seria:

### Calendário

| Data | Evento |
|---|---|
| 03/04/2026 | Paixão de Cristo |
| 21/04/2026 | Tiradentes |

### Sazonalidade

| Tipo_Carga | Período | Evento | Impacto |
|---|---|---|---|
| Brinquedos | Outubro | Dia das Crianças | Alta |
| Brinquedos | Dezembro | Natal | Muito Alta |
| Automobilístico | Outubro | Virada ano-modelo | Baixa |
| Medicamentos | Outubro | Clima seco/pólen | Alta |

## 5.1. Como essa informação entra no modelo

O XGBoost recebe features como:

```text
is_holiday_week
holiday_count
business_seasonality_score
```

O `business_seasonality_score` transforma as descrições qualitativas fornecidas pelo negócio em um sinal estruturado por `Tipo_Carga × Mês`.

Exemplo conceitual:

```text
Impacto negativo → -1
Neutro           →  0
Alta             → +1
Muito alta       → +2
```

Essa feature não significa que `+2 = +20%` de volume. Ela funciona como um sinal de negócio que o XGBoost pode relacionar aos demais atributos.

Se futuramente o negócio disponibilizar impactos quantitativos confiáveis, por exemplo `+15%` ou `-10%`, o pipeline poderia utilizar uma feature numérica de impacto ou uma camada explícita de business adjustment.

## 5.2. Limitação de causalidade

Há poucos meses de histórico e poucas ocorrências de cada feriado. Portanto, não é correto afirmar que determinado feriado **causou** uma variação observada.

A interpretação correta é tratar essas relações como hipóteses operacionais ou sinais fornecidos pelo negócio.

---

# 6. Feature Engineering

O problema é estruturado como regressão supervisionada:

```text
Volume(t) = f(features conhecidas até t)
```

## 6.1. Features categóricas

```text
Filial
Tipo_Carga
```

Elas são transformadas com `OneHotEncoder` dentro de um `ColumnTransformer`.

## 6.2. Features temporais

```text
month
quarter
week_of_year
week_of_month
week_sin
week_cos
```

Seno e cosseno ajudam a representar a natureza cíclica do calendário anual.

## 6.3. Features de calendário e negócio

```text
is_holiday_week
holiday_count
business_seasonality_score
```

## 6.4. Histórico recente da própria série

```text
lag_1
lag_2
lag_3
lag_4
rolling_mean_4
rolling_mean_8
rolling_std_4
```

Na versão local mais recente do estudo, Moving Averages de 4, 8 e 12 semanas também são avaliadas como benchmarks.

Todos os lags e rolling features devem utilizar apenas observações anteriores à data prevista.

Isso evita **data leakage**.

---

# 7. Preprocessing e Pipeline do XGBoost

As features são preparadas por um `ColumnTransformer`:

```python
preprocessor = ColumnTransformer(
    transformers=[
        (
            "cat",
            OneHotEncoder(handle_unknown="ignore", sparse_output=False),
            CATEGORICAL_FEATURES,
        ),
        ("num", "passthrough", NUMERIC_FEATURES),
    ],
    remainder="drop",
)
```

A lógica é:

```text
Categóricas → One-Hot Encoding
Numéricas   → passthrough
Outras      → descartadas
```

O preprocessing e o modelo são encapsulados em um único objeto:

```python
Pipeline(
    [
        ("preprocess", preprocessor),
        ("model", model),
    ]
)
```

Com isso, treino e inferência utilizam exatamente a mesma transformação:

```text
DataFrame
   ↓
Preprocessing
   ↓
XGBoost
   ↓
Prediction
```

---

# 8. Modelos candidatos

A estratégia segue uma **Model Complexity Ladder**: adicionar complexidade apenas quando existe evidência de ganho.

## 8.1. Naive Last

```text
Forecast(t+1) = Volume(t)
```

Papel: baseline mínimo.

Pergunta que responde:

> Repetir a última observação já seria suficiente?

## 8.2. Naive Lag-k

Com `seasonal_lag = 4`:

```text
Forecast(t) = Volume(t-4)
```

O lag de quatro semanas é um benchmark operacional configurável. Não representa uma sazonalidade estatística de quatro semanas comprovada.

## 8.3. Moving Average

Benchmarks de suavização podem utilizar janelas como:

```text
MA4
MA8
MA12
```

Exemplo:

```text
MA4(t+1) = média das quatro últimas observações
```

Esses modelos reduzem ruído, mas não representam explicitamente tendência, calendário ou relações multivariadas.

## 8.4. Holt com tendência amortecida

Holt representa:

```text
Nível + Tendência
```

É treinado separadamente para cada combinação:

```text
Filial × Tipo_Carga
```

Foi escolhido como benchmark estatístico porque a análise histórica mostra crescimento de demanda.

O uso de `damped_trend=True` reduz o risco de extrapolar indefinidamente uma tendência crescente.

## 8.5. XGBoost

O XGBoost é o candidato multivariado do pipeline.

Ele consegue combinar:

- filial;
- tipo de carga;
- calendário;
- feriados;
- sazonalidade de negócio;
- lags;
- médias móveis;
- tendência implícita nos dados.

Diferentemente do Holt, o XGBoost é treinado como um **modelo global**, utilizando registros de todas as combinações de filial e tipo de carga.

### Hiperparâmetros utilizados

```python
XGBRegressor(
    n_estimators=350,
    max_depth=3,
    learning_rate=0.035,
    subsample=0.9,
    colsample_bytree=0.9,
    reg_alpha=0.05,
    reg_lambda=1.0,
    objective="reg:squarederror",
    random_state=42,
    n_jobs=4,
)
```

A configuração combina:

- muitas árvores pequenas;
- learning rate baixo;
- amostragem parcial de linhas e features;
- regularização L1 e L2.

A intenção é controlar overfitting em uma base relativamente curta.

---

# 9. Time-Series Cross Validation

Não é utilizado split aleatório.

Em séries temporais, embaralhar observações poderia fazer o modelo aprender com informações futuras.

O pipeline utiliza validação temporal expansiva com janelas de teste do mesmo tamanho do forecast operacional:

```text
Treino até a origem 1 → previsão recursiva das 13 semanas seguintes
Treino até a origem 2 → previsão recursiva das 13 semanas seguintes
```

A imputação da grade semanal e o tratamento de outliers são refeitos dentro de cada fold, usando apenas o histórico anterior à origem. Os valores do período de teste só são consultados depois das previsões, para pontuação. Na execução local registrada neste documento, foram encontradas 38 semanas observadas em um intervalo esperado de 39, horizonte de 13 semanas e histórico mínimo de 12 semanas; cabem dois folds e o fold count é limitado automaticamente pelo tamanho disponível.

Como há nove séries observadas (pares filial × tipo de carga) e uma semana sem observações no período avaliado, são geradas 225 previsões pontuáveis por modelo (26 semanas × 9 séries − 9 ausentes). Os baselines de média móvel são recursivos: cada previsão é adicionada ao histórico e pode influenciar os passos posteriores.

Os resultados foram regenerados localmente com `data/sample_data.xlsx` e as opções padrão documentadas: horizonte de 13 semanas, lag sazonal 4, oito folds solicitados e tratamento `interpolate`. A amostra foi usada apenas como arquivo local de entrada nesta execução.

O backtest responde:

> Com o histórico disponível na origem, quão bem cada modelo prevê recursivamente o horizonte operacional de 13 semanas?

### Evolução recomendada

Em produção, uma alternativa mais robusta seria definir uma janela mínima de treinamento e avaliar todas as semanas seguintes com expanding walk-forward, aumentando o número de observações fora da amostra.

Também é recomendável excluir do conjunto de avaliação semanas cujo target tenha sido imputado ou substituído por tratamento de outlier, evitando avaliar o modelo contra um valor sintético.

---

# 10. Métricas de avaliação

## 10.1. MAE

```text
MAE = média(|Real - Previsto|)
```

Unidade: **volume**.

Interpretação:

> Quantas unidades o modelo erra, em média, por previsão?

## 10.2. RMSE

```text
RMSE = sqrt(média((Real - Previsto)²))
```

Unidade: **volume**.

Penaliza erros grandes de forma mais intensa que o MAE.

## 10.3. MAPE

```text
MAPE = média(|Real - Previsto| / |Real|)
```

É o KPI percentual principal do case.

O cálculo deve ser realizado observação a observação e, depois, agregado pela média.

Valores reais iguais a zero devem ser tratados separadamente para evitar divisão por zero.

## 10.4. WAPE

```text
WAPE = soma(|Real - Previsto|) / soma(|Real|)
```

É utilizado como métrica complementar, especialmente útil para avaliar o erro ponderado pelo volume movimentado.

### Regra de leitura

| Métrica | Unidade | Papel |
|---|---|---|
| MAPE | % | KPI principal de acurácia |
| WAPE | % | Erro percentual agregado |
| MAE | unidades de volume | Erro absoluto médio |
| RMSE | unidades de volume | Penalização de erros grandes |

Internamente, MAPE/WAPE podem ser armazenados como proporção (`0,1688`) ou percentual (`16,88`). O importante é manter um padrão consistente entre Python, CSV e Power BI.

---

# 11. Modelo final do case

O modelo final está definido de forma fixa como **XGBoost**. O backtest calcula MAPE, WAPE, MAE e RMSE para todos os candidatos, mas não troca automaticamente o modelo usado na previsão futura.

A justificativa do case usa o **MAPE como métrica primária**. Na execução multi-step regenerada com os parâmetros e a entrada local descritos na seção 9, o MAPE do XGBoost foi 28,41%; Moving Average 12 obteve o menor MAPE (26,35%) e Moving Average 8 o menor WAPE (19,39%). O script imprime o resultado do XGBoost e o menor MAPE do benchmark a cada execução. Isso deixa explícito que a justificativa atual não confirma XGBoost como líder por MAPE.

Se outro candidato tiver MAPE menor em uma nova execução, o script ainda usará XGBoost; nesse caso, a escolha fixa deve ser revisitada antes de apresentar o resultado. A seleção automatizada de Champion é uma evolução futura, descrita a seguir, e não o comportamento implementado neste case.

> XGBoost permanece fixo por decisão do case, mas o backtest multi-step atual não o classifica em primeiro lugar por MAPE ou WAPE. Moving Average 12 lidera por MAPE; Moving Average 8 lidera por WAPE. A escolha fixa deve ser revista antes de tratar XGBoost como champion.

---

# 12. Arquitetura recomendada para produção

A arquitetura abaixo é uma proposta futura. Ela não está implementada no pipeline atual, que mantém XGBoost como modelo final fixo.

## 12.1. Champion / Challenger

A arquitetura recomendada é:

```text
Naive
Moving Average
Holt
XGBoost
LightGBM
CatBoost
novos modelos
      ↓
Backtesting padronizado
      ↓
Business Rule
      ↓
Champion Selection
      ↓
Forecast final
```

A regra de seleção pode considerar:

1. MAPE como métrica principal;
2. WAPE como critério complementar;
3. estabilidade entre folds;
4. diferença mínima necessária para justificar maior complexidade;
5. disponibilidade das features;
6. interpretabilidade;
7. custo de manutenção.

## 12.2. Adapter / Strategy

Cada modelo deveria expor uma interface comum, por exemplo:

```python
class ForecastModel:
    def fit(self, data): ...

    def predict(self, horizon): ...
```

Implementações:

```text
ForecastModel
├── NaiveAdapter
├── MovingAverageAdapter
├── HoltAdapter
├── XGBoostAdapter
├── LightGBMAdapter
└── NovoModeloAdapter
```

Dessa forma, adicionar um novo algoritmo não exige alterar o pipeline inteiro.

O Capacity Planning passa a consumir algo genérico:

```python
final_forecast
```

em vez de depender diretamente de:

```python
xgb_future
```

Essa separação reduz acoplamento entre:

```text
Como prever?
      ↓
Qual modelo venceu?
      ↓
Como o forecast é usado operacionalmente?
```

---

# 13. Forecast futuro

O horizonte padrão é:

```python
horizon = 13
```

ou seja, 13 semanas futuras, cobrindo aproximadamente Q4/2026 a partir do final do histórico.

## 13.1. XGBoost recursivo

O XGBoost realiza previsão multi-step recursiva:

```text
Histórico real
   ↓
prevê t+1
   ↓
t+1 entra no histórico de trabalho
   ↓
recalcula lags para t+2
   ↓
prevê t+2
   ↓
...
```

Isso é necessário porque, a partir da segunda semana futura, `lag_1`, rolling averages e outras features passam a depender de previsões anteriores.

## 13.2. Benchmarks futuros

Os benchmarks também podem gerar forecasts futuros para comparação.

- Naive Last e Lag-k utilizam regras recursivas;
- Moving Averages utilizam o histórico recente correspondente;
- Holt utiliza seu forecast multi-step nativo.

O arquivo `Forecast_Detail` permite comparar o modelo principal com esses benchmarks.

---

# 14. Capacity Planning

Depois do forecast, a pergunta muda de:

> Quanto volume teremos?

para:

> Quantas pessoas seriam necessárias para processar esse volume considerando a produtividade historicamente observada?

## 14.1. Produtividade semanal

Primeiro, o histórico é agregado por:

```text
Inicio_Semana × Filial
```

Os três tipos de carga são somados porque o headcount é informado no nível da filial.

Depois:

```text
Produtividade = Volume_Semanal_Filial / Headcount
```

Exemplo:

```text
Volume semanal Branch C = 27.500
HC = 25

Produtividade = 27.500 / 25
              = 1.100 volumes/pessoa/semana
```

## 14.2. Produtividade de referência

Para cada filial é utilizada a **mediana histórica** da produtividade semanal:

```text
Produtividade_Referencia = mediana(Produtividade semanal)
```

A mediana reduz a influência de semanas extremas e representa melhor uma semana típica do histórico.

## 14.3. Headcount disponível de referência

O pipeline utiliza o **último HC mensal conhecido** de cada filial como referência de capacidade disponível.

Isso significa que o modelo não está prevendo o headcount futuro.

A pergunta é:

> Se a equipe permanecer no último nível observado, ela suportaria a demanda prevista?

## 14.4. Volume previsto por filial

O forecast originalmente está no nível:

```text
Semana × Filial × Tipo_Carga
```

Para Capacity Planning, os tipos de carga são somados:

```text
Volume_Previsto_Filial = soma dos forecasts dos tipos de carga
```

## 14.5. HC necessário

```text
HC_Necessario = ceil(
    Volume_Previsto_Filial
    / Produtividade_Referencia
)
```

O `ceil()` arredonda para cima porque não existe fração de pessoa para dimensionamento operacional.

## 14.6. Gap e risco

```text
Gap_HC = HC_Atual_Referencia - HC_Necessario
```

Se o resultado for negativo, existe déficit.

```text
Deficit_Pessoas = max(HC_Necessario - HC_Atual_Referencia, 0)
```

Classificação atual:

```text
Deficit_Pessoas > 0 → RISK
Deficit_Pessoas = 0 → OK
```

### Exemplo

```text
Volume previsto = 29.100
Produtividade de referência = 852,62
HC atual = 25

HC necessário = ceil(29.100 / 852,62)
              = 35

Gap = 25 - 35
    = -10

Déficit = 10
Risco = RISK
```

## 14.7. Sensibilidade das premissas

O cenário-base aplica a mediana histórica da produtividade e o último HC mensal observado a todas as semanas do horizonte. O HC futuro não é previsto; o cenário responde ao que aconteceria se a equipe permanecesse no último nível conhecido.

Além do cenário-base, o pipeline gera uma grade 3×3 combinando produtividade e HC disponível em -10%, base e +10%. A redução de HC é arredondada para baixo e o aumento para cima; o HC necessário é sempre arredondado para cima. A grade permite separar o efeito de cada premissa e observar o efeito combinado.

As saídas são `capacity_sensitivity.csv` e a aba `Capacity_Sensitivity` do Excel. `capacity_assumptions.json` registra as premissas e regras de arredondamento. O CSV existente `capacity_planning.csv` permanece como cenário-base para compatibilidade com o modelo Power BI.

## 14.8. Interpretação correta

O resultado é um **indicador de risco de capacidade**, e não uma recomendação automática de contratação.

Para uma decisão real, seria desejável incorporar:

- horas produtivas por pessoa;
- turnos;
- absenteísmo;
- horas extras;
- produtividade por tipo de carga;
- SLA;
- temporários;
- capacidade física;
- automação;
- possibilidade de remanejamento entre filiais.

---

# 15. Parâmetros principais do pipeline

```python
horizon: int = 13
seasonal_lag: int = 4
cv_splits: int = 8
outlier_mode: str = "interpolate"
random_state: int = 42
```

| Parâmetro | Significado |
|---|---|
| `horizon` | Quantas semanas futuras serão previstas |
| `seasonal_lag` | Quantas semanas o Naive Lag-k volta no histórico |
| `cv_splits` | Quantos folds temporais finais são usados no backtesting |
| `outlier_mode` | Como tratar a semana anômala de 01/06 |
| `random_state` | Reprodutibilidade do treinamento do XGBoost |

---

# 16. Saídas do pipeline

A implementação final gera os seguintes arquivos:

```text
data_quality_report.json
cv_predictions.csv
cv_metrics.csv
forecast_filial_tipo.csv
capacity_planning.csv
historical_productivity.csv
Forecast_Results.xlsx
```

## 16.1. `data_quality_report.json`

Resumo dos controles de qualidade:

- registros;
- nulos;
- duplicidades;
- valores não positivos;
- intervalo temporal;
- semana ausente;
- integridade da grade;
- informação sobre outlier.

## 16.2. `cv_predictions.csv`

Contém as previsões realizadas durante o backtesting:

```text
Fold
Inicio_Semana
Filial
Tipo_Carga
Actual
Prediction
Model
```

É a base utilizada para calcular as métricas.

## 16.3. `cv_metrics.csv`

Resume o desempenho de cada modelo:

```text
Model
MAE
RMSE
MAPE
WAPE
N
```

## 16.4. `forecast_filial_tipo.csv`

Forecast futuro no nível:

```text
Semana × Filial × Tipo_Carga
```

Inclui o forecast do modelo principal e benchmarks disponíveis.

## 16.5. `historical_productivity.csv`

Contém:

```text
Semana
Filial
Volume semanal
Headcount
Produtividade
```

## 16.6. `capacity_planning.csv`

Contém a visão semanal de capacidade por filial, incluindo:

```text
Volume_Previsto_Filial
Produtividade_Referencia
HC_Atual_Referencia
HC_Necessario
Gap_HC
Deficit_Pessoas
Capacity_Risk
```

## 16.7. `capacity_sensitivity.csv` e `capacity_assumptions.json`

A tabela de sensibilidade contém as combinações de variação de produtividade e HC por filial e semana. O JSON declara que a referência de produtividade é a mediana histórica, que o último HC observado é mantido constante no horizonte e que os cenários variam cada premissa em ±10%.

## 16.8. `Forecast_Results.xlsx`

Consolida as principais saídas em abas:

1. `Model_Metrics`;
2. `CV_Predictions`;
3. `Forecast_Detail`;
4. `Capacity_Planning`;
5. `Historical_Productivity`;
6. `Capacity_Sensitivity`.

---

# 17. Limitações e evoluções recomendadas

A solução é adequada para um case analítico, mas existem limitações que devem ser explicitadas.

## 17.1. Histórico curto

Há aproximadamente 38 semanas por série.

Isso limita:

- identificação de sazonalidade anual;
- uso de Seasonal Naive de 52 semanas;
- Holt-Winters anual robusto;
- modelos de Deep Learning;
- inferência confiável de efeitos de feriados recorrentes.

## 17.2. Forecast recursivo

Erros das primeiras semanas futuras podem se propagar para os lags das semanas seguintes.

## 17.3. Sazonalidade de negócio qualitativa

O score deriva de regras fornecidas pela planilha e não representa necessariamente um impacto percentual real.

Em produção, essas regras deveriam ficar em uma tabela configurável, e não hardcoded no código.

## 17.4. Capacity Planning simplificado

A produtividade histórica por pessoa é utilizada como proxy de capacidade, mas não incorpora jornada, SLA, absenteísmo ou complexidade operacional.

## 17.5. Model Selection

O case mantém XGBoost como escolha fixa, embora o backtest multi-step atual favoreça Moving Average 12 por MAPE e Moving Average 8 por WAPE. Em produção, a escolha deveria ser reavaliada periodicamente com o critério e horizonte operacional definidos.

---

# 18. Principais conclusões do case

## 18.1. Qualidade

A base possui boa integridade estrutural, porém há dois problemas relevantes:

- ausência completa da semana de 31/08;
- anomalia severa em 01/06.

## 18.2. Demanda

O volume médio semanal cresceu aproximadamente **31%** entre janeiro e setembro.

## 18.3. Mix operacional

Branch B possui a maior participação de volume, enquanto Medicamentos representam a maior categoria.

## 18.4. Branch C

Branch C apresenta o maior ponto de atenção operacional: redução de HC acompanhada de forte aumento de volume por colaborador.

## 18.5. Forecast

XGBoost é o modelo final fixo deste case e incorpora features de calendário e histórico. O backtest multi-step atual não o coloca em primeiro lugar por MAPE ou WAPE, e o código não troca o modelo automaticamente.

## 18.6. Capacity Planning

O forecast é convertido em HC necessário usando produtividade histórica de referência, permitindo identificar semanas e filiais com potencial déficit operacional.

---

# 19. Storytelling recomendado para a apresentação

Uma narrativa simples e coerente para a entrevista é:

### 1. Comecei pela qualidade dos dados

> Antes de modelar, validei completude, duplicidades, valores inválidos e continuidade temporal. Identifiquei uma semana completamente ausente e uma anomalia sistêmica em junho.

### 2. Entendi o comportamento da operação

> A demanda média semanal cresceu cerca de 31% entre janeiro e setembro, com destaque para medicamentos e brinquedos.

### 3. Cruzei demanda e recursos

> Branch C apresentou redução de headcount simultaneamente a um forte aumento de volume por colaborador, o que pode indicar eficiência, mas também possível sobrecarga.

### 4. Comparei modelos de complexidade crescente

> Usei baselines simples, um benchmark estatístico de tendência e XGBoost. Todos foram avaliados com validação temporal, sem embaralhar o histórico.

### 5. Escolhi o modelo com base em evidência

> XGBoost foi mantido como escolha fixa, embora Moving Average 12 tenha o menor MAPE e Moving Average 8 o menor WAPE no backtest multi-step atual. O código exibe o ranking, mas não troca o modelo automaticamente.

### 6. Transformei previsão em decisão operacional

> A previsão foi agregada por filial e combinada com produtividade histórica e HC atual para estimar necessidade de pessoas e risco de capacidade.

### Fechamento

> A principal contribuição da solução é transformar dados históricos em um processo de planejamento: identificar problemas de qualidade, antecipar demanda e sinalizar onde a capacidade operacional pode não acompanhar o crescimento esperado.

---

# 20. Princípios de engenharia adotados

O projeto segue alguns princípios importantes:

```text
Data Quality antes de modelagem
```

```text
Tempo não deve ser embaralhado em validação
```

```text
Complexidade só é adicionada quando existe ganho
```

```text
Demanda e capacidade são problemas diferentes
```

```text
Modelo final deve ser escolhido por evidência fora da amostra
```

```text
Regras de negócio devem ser configuráveis
```

```text
Model Selection deve ser desacoplado do algoritmo
```

```text
Forecast só gera valor quando conectado à decisão operacional
```

---

# 21. Resumo técnico final

A implementação Python está organizada em camadas sob `src/logistics_forecasting/`; `application/pipeline.py` coordena o caso de uso e `forecast_capacity.py` permanece como entrypoint compatível. O mapa e as fronteiras entre módulos estão em [`docs/architecture.md`](architecture.md).

```text
Input
├── Volume semanal
├── Headcount mensal
└── Calendário / sazonalidade

Data Quality
├── semana ausente
├── outlier
└── integridade estrutural

Feature Engineering
├── categóricas
├── calendário
├── feriados
├── sazonalidade de negócio
├── lags
└── rolling features

Modelos
├── Naive Last
├── Naive Lag-k
├── Moving Averages
├── Holt
└── XGBoost

Validação
└── Time-Series Cross Validation

Métricas
├── MAPE
├── WAPE
├── MAE
└── RMSE

Seleção
└── XGBoost = modelo final fixo do case

Forecast
└── Semana × Filial × Tipo_Carga

Capacity Planning
├── produtividade histórica
├── último HC conhecido
├── HC necessário
├── gap
└── risco

Produção recomendada
├── Champion / Challenger
├── Business Rule
├── Adapter / Strategy
└── monitoramento contínuo
```

