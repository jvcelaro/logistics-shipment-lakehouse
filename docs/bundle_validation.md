# Bundle validation in GitHub Actions

`.github/workflows/databricks-bundle-validate.yml` runs only through
`workflow_dispatch`. It authenticates with GitHub Actions OIDC and runs
`databricks bundle validate -t dev`. It does not deploy resources or run the
Lakeflow pipeline.

Before dispatching the workflow, configure a GitHub Actions environment named
`databricks-dev` with these variables:

| Variable | Value |
| --- | --- |
| `DATABRICKS_HOST` | URL of the non-production workspace |
| `DATABRICKS_CLIENT_ID` | Application ID of the service principal used by the workflow |
| `CATALOG` | Existing Unity Catalog catalog for the `dev` target |
| `SCHEMA` | Unity Catalog schema managed by this bundle for `dev` |
| `MONITORING_SCHEMA` | Restricted Unity Catalog schema for pipeline event logs |
| `PIPELINE_RUN_AS_PRINCIPAL` | Application ID of the service principal that runs jobs and pipelines |
| `FAILURE_NOTIFICATION_EMAIL` | Email address that receives job failure notifications |

The workflow maps the five bundle values to `BUNDLE_VAR_catalog`,
`BUNDLE_VAR_schema`, `BUNDLE_VAR_monitoring_schema`,
`BUNDLE_VAR_pipeline_run_as_principal`, and
`BUNDLE_VAR_failure_notification_email`. Databricks documents `BUNDLE_VAR_<variable_name>`
as the environment-variable convention for supplying custom bundle variables;
the CLI also supports `--var="name=value"`, but this workflow uses environment
variables so values stay in the GitHub `databricks-dev` environment configuration.
Keep these names and values configured in that GitHub environment; do not add
workspace-specific values to the repository.

Configure a workload identity federation policy for the service principal that
matches this repository's GitHub Actions environment subject. Grant the
principal only the workspace access needed to authenticate and validate the
bundle. Do not create a client secret for this workflow. The host and client ID
are identifiers; GitHub's OIDC token is exchanged for short-lived Databricks
access. Confirm the federation subject and available permissions in the target
account before enabling the workflow.

Bundle validation is intentionally separate from the pull-request CI workflow:
it needs a real workspace identity. Once a non-production workspace is
configured, a successful validation verifies the bundle's resource schemas and
workspace-dependent configuration. It does not prove that the pipeline can
execute or that Unity Catalog objects and landing files have been provisioned.

The workflow follows Databricks' current GitHub Actions guidance for workload
identity federation and the `databricks/setup-cli` action. See the official
[GitHub Actions guide](https://docs.databricks.com/aws/en/dev-tools/ci-cd/github),
[workload identity federation guide](https://docs.databricks.com/aws/en/dev-tools/auth/oauth-federation-provider),
[bundle variables reference](https://docs.databricks.com/aws/en/dev-tools/bundles/variables),
and [bundle validate command reference](https://docs.databricks.com/aws/en/dev-tools/cli/bundle-commands#databricks-bundle-validate).
