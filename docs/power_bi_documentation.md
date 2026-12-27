# Dashboard Power BI â€” Case Logistics

## 1. Objetivo

Construir um dashboard executivo que conecte quatro perguntas de negÃ³cio:

1. Como a operaÃ§Ã£o evoluiu?
2. Qual Ã© o comportamento histÃ³rico por filial e tipo de carga?
3. QuÃ£o confiÃ¡vel Ã© o forecast?
4. A capacidade atual Ã© suficiente para suportar o volume previsto de Q4?

A estrutura final do dashboard possui **3 pÃ¡ginas**:

1. **Executive Overview**
2. **HistÃ³rico Operacional**
3. **Forecast & Capacity**

A visÃ£o principal deve permanecer executiva. Detalhes de implementaÃ§Ã£o, hiperparÃ¢metros e cÃ³digo ficam na documentaÃ§Ã£o tÃ©cnica.

---

# 2. DireÃ§Ã£o visual

## Estilo recomendado

- fundo branco ou cinza muito claro;
- vermelho Logistics como cor principal de destaque;
- preto e cinza escuro para textos;
- amarelo para atenÃ§Ã£o;
- vermelho escuro para risco;
- poucos visuais por pÃ¡gina;
- tÃ­tulos orientados a negÃ³cio;
- evitar excesso de tabelas, filtros e elementos tÃ©cnicos.

## Filtros visÃ­veis recomendados

- Filial;
- Tipo de Carga;
- PerÃ­odo.

Filtros tÃ©cnicos devem permanecer ocultos ou em painel lateral.

---

# 3. Configuração das fontes

O modelo usa o parâmetro Power Query `pProjectRoot` para localizar os arquivos do repositório. Depois de clonar o projeto, abra o PBIP no Power BI Desktop, vá a **Transformar dados → Gerenciar parâmetros** e defina `pProjectRoot` para o caminho local da raiz do repositório. O valor inicial `C:\PATH_TO_CLONE` é apenas um placeholder.

As consultas leem `data/sample_data.xlsx` e os CSVs produzidos pelo comando de execução do README em `outputs/`. Esses arquivos de saída são locais e ignorados pelo Git.

---

# 4. Modelo de dados final

A modelagem recomendada Ã©:

```text
                         Dim_Calendario
                            [Data]
                              â”‚
             â”Œâ”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”¼â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”
             â”‚                â”‚                â”‚
             â–¼                â–¼                â–¼
Fato_Volume_Historico   Fato_Forecast   Fato_Capacidade
             â–²                â–²                â–²
             â”‚                â”‚                â”‚
             â””â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€ Dim_Filial â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”˜
                           [Filial]
                              â”‚
                              â–¼
                       Fato_Headcount
                              â–²
                              â”‚
                           Dim_Mes


                        Dim_Tipo_Carga
                          [Tipo_Carga]
                              â”‚
                     â”Œâ”€â”€â”€â”€â”€â”€â”€â”€â”´â”€â”€â”€â”€â”€â”€â”€â”€â”
                     â–¼                 â–¼
           Fato_Volume_Historico   Fato_Forecast


Regra_Sazonalidade
(tabela auxiliar / desconectada)
```

---

# 5. Tabelas e fontes

## 4.1. Fato_Volume_Historico

**Fonte:** aba `VOLUMES SEMANA` do workbook original.

Campos:

- `Inicio_Semana`
- `Filial`
- `Tipo_Carga`
- `Volume`

Granularidade:

```text
Semana Ã— Filial Ã— Tipo_Carga
```

---

## 4.2. Fato_Forecast

**Fonte:** `forecast_filial_tipo.csv`

Campos recomendados:

- `Inicio_Semana`
- `Filial`
- `Tipo_Carga`
- `Volume_Previsto`
- demais forecasts de benchmark, caso queira manter para anÃ¡lise tÃ©cnica.

No Power Query, renomear:

```text
Forecast_XGBoost -> Volume_Previsto
```

Se futuramente houver dados reais para as semanas previstas, `Volume_Real` pode ser obtido por merge com `Fato_Volume_Historico` usando:

```text
Inicio_Semana + Filial + Tipo_Carga
```

Granularidade:

```text
Semana Ã— Filial Ã— Tipo_Carga
```

---

## 4.3. Fato_Capacidade

**Fonte:** `capacity_planning.csv` (cenÃ¡rio-base). A sensibilidade estÃ¡ em `capacity_sensitivity.csv` e nÃ£o Ã© carregada no modelo sem configuraÃ§Ã£o adicional.

Campos principais:

- `Inicio_Semana`
- `Filial`
- `Volume_Previsto_Filial`
- `Produtividade_Referencia`
- `Mes_HC_Referencia`
- `HC_Atual_Referencia`
- `HC_Necessario`
- `Gap_HC`
- `Deficit_Pessoas`
- `Capacity_Risk`

Granularidade:

```text
Semana Ã— Filial
```

Importante:

- esta tabela **nÃ£o possui Tipo_Carga**;
- o volume jÃ¡ foi agregado por filial;
- o cÃ³digo atual **nÃ£o projeta HC futuro**;
- utiliza o Ãºltimo HC conhecido como referÃªncia de capacidade disponÃ­vel.

---

## 4.4. Fato_Headcount

**Fonte:** aba `HC_PESSOAS_MENSAL`.

No Power Query, transformar de formato wide para long utilizando:

```text
Selecionar Filial
â†’ Transformar
â†’ Anular dinamizaÃ§Ã£o de outras colunas
```

Resultado final:

- `Mes`
- `Filial`
- `HC_Real`

Granularidade:

```text
MÃªs Ã— Filial
```

---

## 4.5. Fato_Produtividade

**Fonte:** `historical_productivity.csv`

Campos:

- `Inicio_Semana`
- `Filial`
- `Volume_Semanal_Filial`
- `Month`
- `Headcount`
- `Produtividade`

FÃ³rmula utilizada pelo Python:

```text
Produtividade = Volume_Semanal_Filial / Headcount
```

Granularidade:

```text
Semana Ã— Filial
```

Esta tabela Ã© importante principalmente para a pÃ¡gina **HistÃ³rico Operacional**.

---

## 4.6. Fato_Model_Metrics

**Fonte:** `cv_metrics.csv`

Campos tÃ­picos:

- `Model`
- `MAE`
- `RMSE`
- `MAPE`
- `WAPE`
- `N`

Uso:

- KPI de MAPE;
- comparaÃ§Ã£o de modelos;
- tooltip tÃ©cnico.

---

## 4.7. Fato_Backtesting

**Fonte:** `cv_predictions.csv`

Campos:

- `Fold`
- `Inicio_Semana`
- `Filial`
- `Tipo_Carga`
- `Actual`
- `Prediction`
- `Model`

Uso:

- grÃ¡fico Real vs Previsto;
- anÃ¡lise de erro;
- validaÃ§Ã£o do forecast.

---

# 5. DimensÃµes

## 5.1. Dim_Calendario

Campos:

- `Data`
- `Inicio_Semana`
- `Ano`
- `MesNumero`
- `Mes`
- `AnoMes`
- `Semana`
- `Trimestre`
- `Feriado`
- `IsFeriado`

Relacionamentos:

```text
Dim_Calendario[Data] 1:* Fato_Volume_Historico[Inicio_Semana]
Dim_Calendario[Data] 1:* Fato_Forecast[Inicio_Semana]
Dim_Calendario[Data] 1:* Fato_Capacidade[Inicio_Semana]
Dim_Calendario[Data] 1:* Fato_Produtividade[Inicio_Semana]
Dim_Calendario[Data] 1:* Fato_Backtesting[Inicio_Semana]
```

DireÃ§Ã£o de filtro:

```text
DimensÃ£o -> Fato
```

---

## 5.2. Dim_Mes

DimensÃ£o mensal dedicada ao headcount, com um registro por mÃªs.

```text
Dim_Mes[Mes] 1:* Fato_Headcount[Mes]
Dim_Mes[Mes] 1:* Dim_Calendario[AnoMes]
```

Use `Dim_Mes[Mes]` como eixo/slicer mensal para medidas de headcount. Essa relaÃ§Ã£o substitui a hierarquia automÃ¡tica de datas na tabela de fato.

## 5.3. Dim_Filial

Criar a partir de uma lista distinta de filiais.

Campos:

- `Filial`
- `UF`, somente se a informaÃ§Ã£o for fornecida oficialmente.

Relacionamentos:

```text
Dim_Filial[Filial] 1:* Fato_Volume_Historico[Filial]
Dim_Filial[Filial] 1:* Fato_Forecast[Filial]
Dim_Filial[Filial] 1:* Fato_Capacidade[Filial]
Dim_Filial[Filial] 1:* Fato_Headcount[Filial]
Dim_Filial[Filial] 1:* Fato_Produtividade[Filial]
Dim_Filial[Filial] 1:* Fato_Backtesting[Filial]
```

---

## 5.4. Dim_Tipo_Carga

Campos:

- `Tipo_Carga`

Relacionamentos:

```text
Dim_Tipo_Carga[Tipo_Carga] 1:* Fato_Volume_Historico[Tipo_Carga]
Dim_Tipo_Carga[Tipo_Carga] 1:* Fato_Forecast[Tipo_Carga]
Dim_Tipo_Carga[Tipo_Carga] 1:* Fato_Backtesting[Tipo_Carga]
```

NÃ£o relacionar `Dim_Tipo_Carga` com `Fato_Capacidade`, pois o Capacity Planning jÃ¡ estÃ¡ agregado por filial.

---

## 5.5. Dim_Mes - esquema de referência

Criar uma dimensÃ£o mensal para o Headcount.

Campos sugeridos:

- `Mes`
- `Ano`
- `MesNumero`
- `NomeMes`
- `AnoMes`

Exemplo:

| Mes | Ano | MesNumero | NomeMes | AnoMes |
|---|---:|---:|---|---|
| 01/01/2026 | 2026 | 1 | Janeiro | 2026-01 |
| 01/02/2026 | 2026 | 2 | Fevereiro | 2026-02 |

Relacionamento:

```text
Dim_Mes[Mes] 1:* Fato_Headcount[Mes]
```

---

# 6. Regra_Sazonalidade

A tabela deve permanecer como **tabela auxiliar desconectada**, evitando caminhos de filtro ambÃ­guos.

Estrutura:

- `Tipo_Carga`
- `MesNumero`
- `Mes`
- `Evento`
- `Impacto`
- `Impacto_Score`
- `Descricao_Regra`
- `Chave_Tipo_Mes`

Exemplo de chave:

```text
BRINQUEDOS|10
MEDICAMENTO|11
AUTOMOBILÃSTICO|12
```

CodificaÃ§Ã£o:

```text
Impacto negativo / Baixa = -1
Neutro                    =  0
Alta                      =  1
Muito Alta                =  2
```

A tabela pode alimentar uma matriz ou tooltip de sazonalidade, mas nÃ£o precisa participar dos relacionamentos principais do modelo.

---

# 7. ConfiguraÃ§Ã£o dos relacionamentos

Para os relacionamentos principais:

```text
Cardinalidade:
Um para muitos (1:*)

DireÃ§Ã£o do filtro cruzado:
Ãšnica

DireÃ§Ã£o:
DimensÃ£o -> Fato

Ativo:
Sim
```

Evitar:

- muitos-para-muitos;
- filtro bidirecional sem necessidade;
- relacionamento direto entre fatos.

---

# 8. Medidas DAX principais

## Volume HistÃ³rico

```DAX
Volume HistÃ³rico =
SUM(Fato_Volume_Historico[Volume])
```

## Volume MÃ©dio Semanal

```DAX
Volume MÃ©dio Semanal =
AVERAGEX(
    VALUES(Fato_Volume_Historico[Inicio_Semana]),
    CALCULATE([Volume HistÃ³rico])
)
```

## Forecast Total

```DAX
Forecast Total =
SUM(Fato_Forecast[Volume_Previsto])
```

## Volume Previsto Filial

```DAX
Volume Previsto Filial =
SUM(Fato_Capacidade[Volume_Previsto_Filial])
```

## HC Atual

Usar `MAX` porque o mesmo HC de referÃªncia aparece em vÃ¡rias semanas futuras.

```DAX
HC Atual =
MAX(Fato_Capacidade[HC_Atual_Referencia])
```

## HC NecessÃ¡rio

Para uma Ãºnica semana/filial:

```DAX
HC NecessÃ¡rio =
MAX(Fato_Capacidade[HC_Necessario])
```

## DÃ©ficit de Pessoas

```DAX
DÃ©ficit Pessoas =
MAX(Fato_Capacidade[Deficit_Pessoas])
```

## Capacity Gap

```DAX
Capacity Gap =
MAX(Fato_Capacidade[Gap_HC])
```

## Produtividade MÃ©dia

```DAX
Produtividade MÃ©dia =
AVERAGE(Fato_Produtividade[Produtividade])
```

## MAPE do modelo final fixo (XGBoost)

Se `MAPE` estiver armazenado como decimal, por exemplo `0,1648`:

```DAX
MAPE Modelo =
CALCULATE(
    MIN(Fato_Model_Metrics[MAPE]),
    Fato_Model_Metrics[Model] = "XGBoost"
)
```

Formatar como percentual.

## WAPE do modelo final fixo (XGBoost)

```DAX
WAPE Modelo =
CALCULATE(
    MIN(Fato_Model_Metrics[WAPE]),
    Fato_Model_Metrics[Model] = "XGBoost"
)
```

## Erro Absoluto â€” Backtesting

```DAX
Erro Absoluto =
SUMX(
    Fato_Backtesting,
    ABS(Fato_Backtesting[Actual] - Fato_Backtesting[Prediction])
)
```

## Volume Real â€” Backtesting

```DAX
Volume Real Backtest =
SUM(Fato_Backtesting[Actual])
```

## Volume Previsto â€” Backtesting

```DAX
Volume Previsto Backtest =
SUM(Fato_Backtesting[Prediction])
```

---

# 9. PÃ¡gina 1 â€” Executive Overview

## Pergunta da pÃ¡gina

> Qual Ã© o estado geral da operaÃ§Ã£o e onde estÃ¡ o principal risco?

## Layout

```text
â”Œâ”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”
â”‚ Logistics | EXECUTIVE OVERVIEW                              2026        â”‚
â”œâ”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”¤
â”‚ Volume HistÃ³rico â”‚ Crescimento â”‚ MAPE â”‚ Maior DÃ©ficit             â”‚
â”œâ”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”¬â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”¤
â”‚ HistÃ³rico + Forecast               â”‚ Volume por Filial           â”‚
â”‚                                    â”‚                             â”‚
â”‚                                    â”‚                             â”‚
â”œâ”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”¼â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”¤
â”‚ HC Atual vs NecessÃ¡rio             â”‚ Capacity Risk por Filial    â”‚
â””â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”´â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”˜
```

## KPI 1 â€” Volume histÃ³rico

Visual:

```text
CartÃ£o
```

Campo:

```text
[Volume HistÃ³rico]
```

TÃ­tulo:

```text
Volume movimentado YTD
```

Formato:

- unidades em milhÃµes;
- uma casa decimal.

---

## KPI 2 â€” Crescimento da demanda

Pode ser calculado comparando mÃ©dia semanal de janeiro e setembro ou primeiro e Ãºltimo mÃªs disponÃ­vel.

TÃ­tulo:

```text
Crescimento da mÃ©dia semanal
```

Usar o valor validado na anÃ¡lise somente se a medida reproduzir o mesmo cÃ¡lculo.

---

## KPI 3 â€” MAPE

Visual:

```text
CartÃ£o
```

Campo:

```text
[MAPE Modelo]
```

TÃ­tulo:

```text
Erro mÃ©dio do forecast
```

Tooltip:

```text
WAPE = [WAPE Modelo]
```

---

## KPI 4 â€” Maior dÃ©ficit

Visual:

```text
CartÃ£o
```

Pode mostrar:

```text
MAX(Fato_Capacidade[Deficit_Pessoas])
```

TÃ­tulo:

```text
Maior dÃ©ficit semanal
```

Adicionar a filial no subtÃ­tulo ou em um cartÃ£o separado.

---

## Visual 1 â€” HistÃ³rico + Forecast

Tipo:

```text
GrÃ¡fico de linhas
```

Eixo X:

```text
Dim_Calendario[Data]
```

Valores:

```text
[Volume HistÃ³rico]
[Forecast Total]
```

ConfiguraÃ§Ã£o:

- manter histÃ³rico e forecast como sÃ©ries distintas;
- nÃ£o empilhar;
- usar eixo contÃ­nuo;
- ativar marcadores somente se necessÃ¡rio.

Objetivo:

```text
mostrar a transiÃ§Ã£o do histÃ³rico Janâ€“Set para o forecast Q4.
```

---

## Visual 2 â€” Volume histÃ³rico por filial

Tipo:

```text
GrÃ¡fico de barras agrupadas
```

Eixo Y:

```text
Dim_Filial[Filial]
```

Eixo X:

```text
[Volume HistÃ³rico]
```

OrdenaÃ§Ã£o:

```text
Volume HistÃ³rico decrescente
```

Objetivo:

```text
comparar a escala histÃ³rica de Branch A, Branch B e Branch C.
```

---

## Visual 3 â€” HC Atual vs HC NecessÃ¡rio

Tipo:

```text
GrÃ¡fico de colunas agrupadas
```

Eixo X:

```text
Dim_Filial[Filial]
```

Valores:

```text
[HC Atual]
[HC NecessÃ¡rio]
```

Filtro recomendado:

```text
uma Ãºnica Inicio_Semana
```

Pode ser a Ãºltima semana selecionada ou controlada por slicer.

Importante:

nÃ£o somar HC entre semanas.

---

## Visual 4 â€” Capacity Risk

Tipo:

```text
Matriz
```

Linhas:

```text
Dim_Filial[Filial]
```

Colunas:

```text
Fato_Capacidade[Inicio_Semana]
```

Valores:

```text
[DÃ©ficit Pessoas]
```

FormataÃ§Ã£o condicional:

- 0 -> neutro;
- dÃ©ficit pequeno -> amarelo;
- dÃ©ficit maior -> vermelho.

Objetivo:

```text
identificar rapidamente filial e semana de maior risco.
```

---

# 10. PÃ¡gina 2 â€” HistÃ³rico Operacional

## Pergunta da pÃ¡gina

> Como a operaÃ§Ã£o evoluiu e quais fatores explicam o cenÃ¡rio atual?

## KPIs

- Volume MÃ©dio Semanal;
- maior filial por volume;
- maior tipo de carga;
- Produtividade MÃ©dia.

---

## Visual 1 â€” Volume semanal por filial

Tipo:

```text
GrÃ¡fico de linhas
```

Eixo X:

```text
Fato_Volume_Historico[Inicio_Semana]
```

Legenda:

```text
Dim_Filial[Filial]
```

Valores:

```text
[Volume HistÃ³rico]
```

Objetivo:

```text
comparar a tendÃªncia histÃ³rica entre Branch A, Branch B e Branch C.
```

---

## Visual 2 â€” Mix por tipo de carga

Tipo recomendado:

```text
GrÃ¡fico de barras
```

Eixo:

```text
Dim_Tipo_Carga[Tipo_Carga]
```

Valor:

```text
[Volume HistÃ³rico]
```

OrdenaÃ§Ã£o:

```text
decrescente
```

Opcional:

usar um grÃ¡fico 100% empilhado se quiser mostrar participaÃ§Ã£o relativa por filial.

---

## Visual 3 â€” Produtividade por filial

Tipo:

```text
GrÃ¡fico de linhas
```

Eixo X:

```text
Fato_Produtividade[Inicio_Semana]
```

Legenda:

```text
Dim_Filial[Filial]
```

Valor:

```text
AVERAGE(Fato_Produtividade[Produtividade])
```

Objetivo:

```text
mostrar evoluÃ§Ã£o de volume por colaborador e destacar a pressÃ£o observada em Branch C.
```

---

## Visual 4 â€” Headcount histÃ³rico

Tipo:

```text
GrÃ¡fico de linhas
```

Eixo X:

```text
Dim_Mes[Mes]
```

Legenda:

```text
Dim_Filial[Filial]
```

Valor:

```text
SUM(Fato_Headcount[HC_Real])
```

Como existe uma linha por filial/mÃªs, `SUM` funciona no contexto mensal.

Objetivo:

```text
comparar a evoluÃ§Ã£o de recursos com a evoluÃ§Ã£o da demanda.
```

---

## Visual 5 â€” Sazonalidade de negÃ³cio

Tipo:

```text
Matriz
```

Fonte:

```text
Regra_Sazonalidade
```

Linhas:

```text
Tipo_Carga
```

Colunas:

```text
Mes
```

Valores:

```text
Impacto_Score
```

Tooltip:

- `Evento`;
- `Impacto`;
- `Descricao_Regra`.

Aplicar formataÃ§Ã£o condicional ao `Impacto_Score`.

Objetivo:

```text
mostrar o conhecimento operacional fornecido na planilha sem misturÃ¡-lo com a dimensÃ£o calendÃ¡rio.
```

---

# 11. PÃ¡gina 3 â€” Forecast & Capacity

## Pergunta da pÃ¡gina

> A capacidade disponÃ­vel serÃ¡ suficiente para atender o volume previsto de Q4?

Esta Ã© a pÃ¡gina de decisÃ£o operacional.

## Layout

```text
â”Œâ”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”
â”‚ Logistics | FORECAST & CAPACITY                              Q4 2026    â”‚
â”œâ”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”¤
â”‚ MAPE â”‚ Forecast Q4 â”‚ Maior HC NecessÃ¡rio â”‚ Maior DÃ©ficit         â”‚
â”œâ”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”¬â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”¤
â”‚ Forecast semanal por filial        â”‚ Real vs Previsto Backtest   â”‚
â”œâ”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”¼â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”¤
â”‚ HC Atual vs NecessÃ¡rio por semana  â”‚ Capacity Gap Heatmap        â”‚
â””â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”´â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”˜
```

---

## KPI 1 â€” MAPE

Visual:

```text
CartÃ£o
```

Campo:

```text
[MAPE Modelo]
```

NÃ£o usar thresholds arbitrÃ¡rios como â€œbomâ€ ou â€œruimâ€ sem justificativa.

---

## KPI 2 â€” Forecast total Q4

Visual:

```text
CartÃ£o
```

Campo:

```text
[Forecast Total]
```

Filtro da pÃ¡gina:

```text
Outubro a Dezembro de 2026
```

---

## KPI 3 â€” Maior HC necessÃ¡rio

Visual:

```text
CartÃ£o
```

Medida simples:

```DAX
Maior HC NecessÃ¡rio =
MAX(Fato_Capacidade[HC_Necessario])
```

---

## KPI 4 â€” Maior dÃ©ficit

```DAX
Maior DÃ©ficit =
MAX(Fato_Capacidade[Deficit_Pessoas])
```

Visual:

```text
CartÃ£o
```

---

## Visual 1 â€” Forecast semanal por filial

Tipo:

```text
GrÃ¡fico de linhas
```

Eixo X:

```text
Fato_Capacidade[Inicio_Semana]
```

Legenda:

```text
Dim_Filial[Filial]
```

Valor:

```text
[Volume Previsto Filial]
```

Objetivo:

```text
mostrar o comportamento semanal previsto de Branch A, Branch B e Branch C ao longo de Q4.
```

---

## Visual 2 â€” HC Atual vs HC NecessÃ¡rio por semana

Tipo:

```text
GrÃ¡fico de colunas agrupadas
```

Eixo X:

```text
Fato_Capacidade[Inicio_Semana]
```

Valores:

```text
HC Atual
HC NecessÃ¡rio
```

Use `Dim_Filial` como slicer ou small multiples.

Importante:

```text
nÃ£o somar HC entre semanas.
```

---

## Visual 3 â€” Capacity Gap Heatmap

Tipo:

```text
Matriz
```

Linhas:

```text
Dim_Filial[Filial]
```

Colunas:

```text
Fato_Capacidade[Inicio_Semana]
```

Valor:

```text
[Capacity Gap]
```

FormataÃ§Ã£o condicional:

```text
Gap >= 0 -> neutro / capacidade suficiente
Gap < 0  -> vermelho progressivo conforme dÃ©ficit aumenta
```

Objetivo:

```text
permitir identificar em segundos quando e onde a operaÃ§Ã£o entra em risco.
```

---

## Visual 4 â€” Real vs Previsto no backtesting

Tipo:

```text
GrÃ¡fico de linhas
```

Fonte:

```text
Fato_Backtesting
```

Filtro:

```text
Model = XGBoost
```

Eixo X:

```text
Inicio_Semana
```

Valores:

```text
[Volume Real Backtest]
[Volume Previsto Backtest]
```

Opcional:

usar slicers de filial e tipo de carga.

Objetivo:

```text
mostrar visualmente a qualidade do modelo sem expor detalhes tÃ©cnicos do algoritmo.
```

---

## Visual 5 â€” ComparaÃ§Ã£o de modelos

Este visual Ã© opcional e pode ficar menor ou em tooltip.

Tipo:

```text
GrÃ¡fico de barras
```

Eixo:

```text
Fato_Model_Metrics[Model]
```

Valor:

```text
Fato_Model_Metrics[MAPE]
```

OrdenaÃ§Ã£o:

```text
MAPE crescente
```

Objetivo:

```text
mostrar o desempenho fora da amostra do XGBoost, modelo final fixo neste case.
```

---

# 12. InteraÃ§Ãµes entre pÃ¡ginas

## Slicers sincronizados

Sincronizar:

- Filial;
- Tipo de Carga, apenas nas pÃ¡ginas em que a granularidade suporta;
- PerÃ­odo.

NÃ£o aplicar `Tipo_Carga` Ã  `Fato_Capacidade`, pois esta tabela nÃ£o possui essa granularidade.

---

# 13. Tooltips recomendados

## Forecast

Mostrar:

- Filial;
- Tipo de Carga;
- Semana;
- Volume Previsto;
- benchmark Holt, se mantido no modelo.

## Capacity

Mostrar:

- Volume Previsto Filial;
- Produtividade de ReferÃªncia;
- HC Atual;
- HC NecessÃ¡rio;
- Gap;
- DÃ©ficit;
- Capacity Risk.

## HistÃ³rico

Mostrar:

- Volume;
- HC;
- Produtividade;
- feriado da semana, quando aplicÃ¡vel.

---

# 14. Storytelling final

A navegaÃ§Ã£o deve responder:

```text
1. O que estÃ¡ acontecendo?
        â†“
Executive Overview

2. Como chegamos aqui?
        â†“
HistÃ³rico Operacional

3. O que acontecerÃ¡ e teremos capacidade?
        â†“
Forecast & Capacity
```

Mensagem executiva:

> A demanda apresentou crescimento ao longo do perÃ­odo analisado. O forecast permite antecipar a demanda de Q4 e, ao cruzÃ¡-lo com a produtividade histÃ³rica e o Ãºltimo headcount disponÃ­vel, o Capacity Planning identifica semanas e filiais em que a capacidade de referÃªncia pode ser insuficiente. O dashboard transforma essa anÃ¡lise em uma visÃ£o operacional acionÃ¡vel.

---

# 15. O que nÃ£o colocar como foco do dashboard

Evitar como visuais principais:

- parÃ¢metros do XGBoost;
- feature importance detalhada;
- cÃ³digo Python;
- explicaÃ§Ã£o extensa de Time-Series Cross Validation;
- Data Quality detalhado;
- tabela completa de todas as previsÃµes;
- mÃ©tricas MAE, RMSE, MAPE e WAPE simultaneamente no Overview.

Esses itens pertencem Ã  documentaÃ§Ã£o tÃ©cnica.

---

# 16. Checklist de implementaÃ§Ã£o

## Modelo

- [ ] `Dim_Calendario` relacionada Ã s fatos semanais por `Data -> Inicio_Semana`;
- [ ] `Dim_Filial` com uma linha por filial;
- [ ] `Dim_Tipo_Carga` com uma linha por tipo;
- [ ] `Dim_Mes` relacionada Ã  `Fato_Headcount`;
- [ ] `Regra_Sazonalidade` desconectada;
- [ ] relacionamentos 1:*;
- [ ] filtro cruzado em direÃ§Ã£o Ãºnica;
- [ ] nenhum relacionamento direto fato-fato.

## Dados

- [ ] `Fato_Volume_Historico` carregada da aba original;
- [ ] `Fato_Forecast` carregada do `forecast_filial_tipo.csv`;
- [ ] `Fato_Capacidade` carregada do `capacity_planning.csv`;
- [ ] `Fato_Headcount` em formato long;
- [ ] `Fato_Produtividade` carregada;
- [ ] `Fato_Model_Metrics` carregada;
- [ ] `Fato_Backtesting` carregada.

## Visuais

- [ ] Executive Overview;
- [ ] HistÃ³rico Operacional;
- [ ] Forecast & Capacity;
- [ ] slicers sincronizados;
- [ ] tooltips;
- [ ] formataÃ§Ã£o condicional de risco;
- [ ] tÃ­tulos executivos;
- [ ] layout consistente.

---

# 17. Estrutura final recomendada

```text
POWER BI
â”‚
â”œâ”€â”€ Executive Overview
â”‚   â”œâ”€â”€ Volume HistÃ³rico
â”‚   â”œâ”€â”€ Crescimento
â”‚   â”œâ”€â”€ MAPE
â”‚   â”œâ”€â”€ Maior DÃ©ficit
â”‚   â”œâ”€â”€ HistÃ³rico + Forecast
â”‚   â”œâ”€â”€ Volume por Filial
â”‚   â””â”€â”€ Capacity Risk
â”‚
â”œâ”€â”€ HistÃ³rico Operacional
â”‚   â”œâ”€â”€ Volume por Filial
â”‚   â”œâ”€â”€ Mix de Carga
â”‚   â”œâ”€â”€ Produtividade
â”‚   â”œâ”€â”€ Headcount HistÃ³rico
â”‚   â””â”€â”€ Sazonalidade de NegÃ³cio
â”‚
â””â”€â”€ Forecast & Capacity
    â”œâ”€â”€ MAPE
    â”œâ”€â”€ Forecast Q4
    â”œâ”€â”€ HC NecessÃ¡rio
    â”œâ”€â”€ DÃ©ficit
    â”œâ”€â”€ Forecast Semanal
    â”œâ”€â”€ HC Atual vs NecessÃ¡rio
    â”œâ”€â”€ Capacity Gap
    â””â”€â”€ Real vs Previsto
```

Esta estrutura representa o estado final do dashboard e estÃ¡ alinhada ao pipeline atual de forecast e Capacity Planning.
