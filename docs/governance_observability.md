# Governança e observabilidade no Databricks

## Escopo

O Bundle cria o schema de dados, o schema restrito de monitoramento e o volume
managed de landing. O job e o Lakeflow Spark Declarative Pipeline executam com
um service principal configurado por target. O pipeline publica seu event log
no schema restrito; o job envia e-mail quando uma execução falha. Nenhuma
identidade, catálogo, e-mail, credencial ou workspace é presumido pelo projeto.

O arquivo `databricks.yml` não contém valores default. Passe os valores de cada
ambiente explicitamente em cada comando. Exemplo PowerShell para `dev`:

```powershell
databricks bundle validate -t dev `
  --var="catalog=main,schema=logistics_forecasting_dev,monitoring_schema=logistics_monitoring_dev,pipeline_run_as_principal=<SERVICE_PRINCIPAL_APPLICATION_ID>,failure_notification_email=<EMAIL>"

databricks bundle deploy -t dev `
  --var="catalog=main,schema=logistics_forecasting_dev,monitoring_schema=logistics_monitoring_dev,pipeline_run_as_principal=<SERVICE_PRINCIPAL_APPLICATION_ID>,failure_notification_email=<EMAIL>"
```

Repita os mesmos valores para o target selecionado em `prod`, usando um schema,
schema de monitoramento, identidade, e-mail e profile de workspace próprios.
`-t prod` seleciona configurações do target; não escolhe nem isola o workspace.
O profile de CLI precisa apontar ao workspace pretendido. Trate o application ID
e o endereço como configuração, não como segredo; autenticação e tokens ficam
fora do repositório. O CLI aceita a forma com `--var` repetido se preferir:
`--var="catalog=main" --var="schema=..."`.

O nome do schema deve ser exclusivo para esse deployment. As definições em
`resources/governance.yml` são recursos gerenciados pelo Bundle. Se os schemas
ou o volume já existem, não faça um deploy cego: alinhe os nomes ou faça a
adoção/importação do recurso pela versão de CLI suportada antes do primeiro
deploy. Os schemas e o volume têm `prevent_destroy: true`, então o Bundle deve
recusar uma operação que os remova. Essa proteção não substitui backup,
retenção nem revisão de mudanças.

## Identidade e privilégios

O valor de `pipeline_run_as_principal` é o application ID do service principal
existente. Ele é aplicado a job e pipeline. O Bundle concede a essa identidade:

| Objeto | Privilégios concedidos | Uso |
| --- | --- | --- |
| Schema de dados do target | `USE_SCHEMA`, `CREATE_TABLE`, `CREATE_MATERIALIZED_VIEW` | Publicar streaming tables/materialized views de Bronze a Gold |
| Volume `landing` | `READ_VOLUME` | Ler arquivos que chegam em `shipment_events` |
| Schema de monitoramento | `USE_SCHEMA`, `CREATE_TABLE` | Gravar event log publicado |

O pipeline não recebe `WRITE_VOLUME`, `MODIFY`, `ALL PRIVILEGES`, acesso de
leitura a todas as tabelas nem permissão de administração do workspace. A
identidade humana ou grupo que carrega os CSVs deve receber `READ VOLUME` e
`WRITE VOLUME` somente no volume `catalog.schema.landing`. Esse grant depende de
um principal de upload que não foi inventado neste repositório e deve ser
aplicado pelo administrador responsável, por exemplo:

```sql
GRANT USE CATALOG ON CATALOG <catalog> TO `<upload-principal>`;
GRANT USE SCHEMA ON SCHEMA <catalog>.<schema> TO `<upload-principal>`;
GRANT READ VOLUME, WRITE VOLUME
  ON VOLUME <catalog>.<schema>.landing TO `<upload-principal>`;
```

O deployer precisa estar autorizado a usar o workspace e a identidade de
execução, e precisa de `USE CATALOG` e `CREATE SCHEMA` no catálogo escolhido.
Como criador, ele passa a ser owner dos schemas; a criação do volume requer
`CREATE VOLUME` no schema. A identidade usada para deploy também precisa poder
configurar o run-as do service principal (incluindo a permissão `CAN_USE` para
esse principal no workspace, conforme a política local). São pré-requisitos de
administração; o Bundle não concede privilégios no catálogo inteiro, não cria
service principals e não configura autenticação.

O próprio service principal de execução também precisa de `USE CATALOG` no
catálogo selecionado. Um administrador do catálogo pode conceder somente esse
privilégio ao application ID:

```sql
GRANT USE CATALOG ON CATALOG <catalog> TO `<service-principal-application-id>`;
```

Os grants de schemas/volume ficam declarados como recursos Bundle. Se a
organização já administra grants desses objetos com Terraform, SQL ou outro
processo, defina uma única fonte de verdade antes de aplicar: o estado declarado
no Bundle pode reconciliar as grants do recurso. Para conceder leitura a um
consumidor Gold, prefira um grupo de leitores aprovado com `USE CATALOG`,
`USE SCHEMA` e `SELECT` apenas na tabela Gold. Não conceda `SELECT` no schema
inteiro por conveniência.

## Event log e sinais de qualidade

`resources/logistics_pipeline.yml` publica o event log como
`<catalog>.<monitoring_schema>.logistics_pipeline_event_log`. O log inclui
eventos de update, métricas das expectations, contagens por flow e informação
de lineage. É separado do schema de dados para manter acesso operacional
restrito. Evite expor a tabela diretamente a analistas; se houver necessidade,
crie uma view governada que projete apenas campos operacionais permitidos.
Databricks informa que a entrega de eventos é best effort, portanto o event log
não deve ser o único mecanismo para auditoria regulatória.

Último status e métricas de linhas do último update:

```sql
WITH latest_update AS (
  SELECT origin.update_id AS update_id
  FROM <catalog>.<monitoring_schema>.logistics_pipeline_event_log
  WHERE event_type = 'create_update'
  ORDER BY timestamp DESC
  LIMIT 1
)
SELECT
  timestamp,
  origin.update_id,
  event_type,
  details:flow_progress.status AS flow_status,
  details:flow_progress.metrics.num_output_rows AS output_rows,
  details:flow_progress.metrics.num_upserted_rows AS upserted_rows,
  details:flow_progress.data_quality.dropped_records AS dropped_records
FROM <catalog>.<monitoring_schema>.logistics_pipeline_event_log
WHERE origin.update_id = (SELECT update_id FROM latest_update)
  AND event_type IN ('flow_progress', 'update_progress')
ORDER BY timestamp DESC;
```

Volume de dados e cobertura comercial da tabela Gold (a semana mais recente é
uma medida de cobertura do dado, não o horário em que o job executou):

```sql
SELECT
  MAX(week_start) AS latest_business_week,
  COUNT(*) AS branch_week_rows,
  COUNT(DISTINCT branch) AS branches,
  SUM(weekly_volume) AS total_volume
FROM <catalog>.<schema>.gold_weekly_branch_volume;
```

O job também envia notificação de falha para `failure_notification_email`.
Consulte Jobs & Pipelines > Runs para histórico de execução, duração, status,
tentativas e logs. Consulte a página de monitoramento do pipeline/event log para
expectations, linhas processadas, fluxos, lineage e detalhes do update. A
system table `system.lakeflow.pipeline_events` é a opção recomendada pela
Databricks para consultar eventos de pipeline em escala regional; use o
identificador do pipeline para filtrar os eventos e valide as colunas
disponíveis no workspace.

O exemplo não define SLA nem um limite de atraso: não há contrato de frescor ou
volume esperado no caso sintético. Para produção, acordar esses limites e
adicionar alertas baseados neles. Um alerta de falha do job não detecta por si
só um pipeline que concluiu com sucesso mas publicou zero linhas ou dados
antigos. A regra de negócio de frescor deve usar uma coluna de evento/ingestão
com semântica definida; `week_start` sozinho não prova o horário da última
chegada.

## O que fica fora do Bundle

- Provisionamento e associação de workspace, catálogo e metastore.
- Criação do service principal, identidade de deploy e grants de uso/autenticação.
- Identidade/grants do usuário ou grupo que envia arquivos ao volume.
- Grants de leitura de tabelas para grupos consumidores; eles dependem do modelo
  de acesso e dos nomes de grupos da organização.
- Políticas de retenção, mascaramento, classificação e revisão de acesso.
- SLAs de frescor/volume e seus thresholds; não existe um valor defensável para
  inferir da pequena amostra.
- Teste de deploy ou execução em workspace. A validação YAML local não atesta
  suporte de runtime, permissões efetivas, configuração do Bundle ou execução
  do pipeline na plataforma.

## Referências oficiais

- [Bundle resource reference: schemas, volumes, grants, lifecycle e pipelines](https://docs.databricks.com/aws/en/dev-tools/bundles/resources)
- [Bundle variables e `--var`](https://docs.databricks.com/aws/en/dev-tools/bundles/variables)
- [Bundle permissions](https://docs.databricks.com/aws/en/dev-tools/bundles/permissions)
- [Bundle run-as identity](https://docs.databricks.com/aws/en/dev-tools/bundles/run-as)
- [Permissões Unity Catalog para Lakeflow pipelines](https://docs.databricks.com/aws/en/ldp/unity-catalog/)
- [Unity Catalog privileges reference](https://docs.databricks.com/aws/en/data-governance/unity-catalog/access-control/privileges-reference)
- [Pipeline event log: consultas, métricas, lineage e limitações](https://docs.databricks.com/aws/en/ldp/monitor-event-logs)
