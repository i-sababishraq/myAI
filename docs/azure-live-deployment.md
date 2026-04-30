# Azure Live Deployment

The production path runs the web UI and API from one Azure Container Apps URL. The browser posts to the same-origin `/api/process` route, the FastAPI backend calls the configured Gemma endpoint, and the generated flash cards come back to the UI.

## What Gets Deployed

- Azure Container Apps public HTTPS app
- Azure Container Registry for Docker images
- Log Analytics workspace for runtime logs
- System-assigned Container App identity with `AcrPull`
- FastAPI backend serving both `/api/*` and the `web/` frontend

Gemma is not provisioned by the Bicep template because Azure model quota and endpoint type depend on the subscription. Create the Gemma endpoint first in Azure AI Foundry or Azure ML, then add its endpoint URL and key to GitHub secrets.

## Required GitHub Secrets

```text
AZURE_CLIENT_ID
AZURE_TENANT_ID
AZURE_SUBSCRIPTION_ID
GEMMA_OPENAI_BASE_URL
GEMMA_API_KEY
```

The Azure secrets should come from an app registration or managed identity configured for GitHub Actions OpenID Connect. Do not use a long-lived publish profile for this project.

`GEMMA_OPENAI_BASE_URL` may be any of these forms:

```text
https://<endpoint-host>
https://<endpoint-host>/v1
https://<endpoint-host>/v1/chat/completions
```

If the endpoint uses a custom route, set `GEMMA_CHAT_COMPLETIONS_PATH` as a repository variable.

## Recommended GitHub Variables

```text
AZURE_RESOURCE_GROUP=rg-myai-prod
AZURE_LOCATION=eastus
AZURE_ACR_NAME=<globally-unique-lowercase-name>
AZURE_CONTAINER_APP_NAME=ca-myai-prod
AZURE_CONTAINER_APP_ENVIRONMENT=cae-myai-prod
AZURE_LOG_ANALYTICS_WORKSPACE=log-myai-prod
GEMMA_MODEL=google/gemma-4-E2B-it
GEMMA_CHAT_COMPLETIONS_PATH=/v1/chat/completions
GEMMA_AUTH_HEADER=Authorization
GEMMA_AUTH_SCHEME=Bearer
```

`AZURE_ACR_NAME` must be globally unique and can only contain lowercase letters and numbers.

## Deployment Flow

1. Push to `main` or run **Deploy Azure Live App** manually in GitHub Actions.
2. GitHub validates required Azure and Gemma secrets.
3. GitHub logs in to Azure with OIDC.
4. Bicep deploys the Azure infrastructure.
5. Azure Container Registry builds the Docker image.
6. The workflow stores `GEMMA_API_KEY` as a Container Apps secret.
7. The Container App is updated to the new image with `REQUIRE_GEMMA=true`.
8. The workflow smoke-tests `https://<app-url>/readyz`.

`REQUIRE_GEMMA=true` is intentional. A live production deployment should fail clearly if the model endpoint is missing instead of silently using the browser fallback.

## Gemma Runtime Settings

```text
GEMMA_MAX_TOKENS=900
GEMMA_MAX_TOKENS_KEY=max_tokens
GEMMA_RESPONSE_FORMAT=false
GEMMA_TIMEOUT_SECONDS=60
```

Keep `GEMMA_RESPONSE_FORMAT=false` unless the endpoint explicitly supports OpenAI JSON response format. Some OpenAI-compatible servers reject unsupported parameters.

## Cost Notes

This is not a fully free production stack once Gemma is live:

- Container Apps can scale to zero, but usage can still cost money.
- Azure Container Registry Basic has a small monthly cost.
- Log Analytics can cost money after free ingestion allowances.
- Hosted Gemma inference usually requires paid Azure AI Foundry or Azure ML capacity.

For a showcase, keep Container Apps at `minReplicas=0` and turn expensive model endpoints on only when needed.

## Common Failure Points

- **Workflow fails before Azure login:** missing GitHub secrets.
- **ACR name rejected:** set a unique `AZURE_ACR_NAME` repository variable.
- **Image pull fails:** rerun the workflow; Azure role assignment propagation can lag.
- **`/readyz` returns 503:** Gemma is required but endpoint URL or API key is not visible to the Container App.
- **Model returns non-JSON:** inspect the model logs, lower temperature, or enable `GEMMA_RESPONSE_FORMAT=true` only if supported.
- **Mic/camera blocked:** use the Azure HTTPS URL. Production browser media APIs require a secure context.
