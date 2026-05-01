# Azure Live Deployment

The production path runs the web UI and API from one Azure Container Apps URL. The browser posts to the same-origin `/api/process` route, the FastAPI backend calls the configured Azure OpenAI GPT endpoint, and the generated flash cards come back to the UI.

## What Gets Deployed

- Azure Container Apps public HTTPS app
- Azure Container Registry for Docker images
- Log Analytics workspace for runtime logs
- System-assigned Container App identity with `AcrPull`
- FastAPI backend serving both `/api/*` and the `web/` frontend

The GPT deployment is not provisioned by the Bicep template because Azure OpenAI quota and model availability depend on the subscription and region. Create the GPT deployment first in Azure AI Foundry, then add its endpoint URL and key to GitHub secrets.

## Required GitHub Secrets

```text
AZURE_CLIENT_ID
AZURE_TENANT_ID
AZURE_SUBSCRIPTION_ID
GPT_OPENAI_BASE_URL
GPT_API_KEY
```

The Azure secrets should come from an app registration or managed identity configured for GitHub Actions OpenID Connect. Do not use a long-lived publish profile for this project.

`GPT_OPENAI_BASE_URL` should usually use the Azure OpenAI v1 base URL:

```text
https://<your-resource-name>.openai.azure.com/openai/v1
```

If the endpoint uses a custom route, set `GPT_CHAT_COMPLETIONS_PATH` as a repository variable.

`GPT_MODEL` should match the Azure OpenAI deployment name. If you name the deployment `gpt-5-nano`, leave the default as-is. If Azure gives the deployment a different name, set `GPT_MODEL` to that deployment name.

## Recommended GitHub Variables

```text
AZURE_RESOURCE_GROUP=rg-myai-prod
AZURE_LOCATION=eastus
AZURE_ACR_NAME=<globally-unique-lowercase-name>
AZURE_CONTAINER_APP_NAME=ca-myai-prod
AZURE_CONTAINER_APP_ENVIRONMENT=cae-myai-prod
AZURE_LOG_ANALYTICS_WORKSPACE=log-myai-prod
GPT_MODEL=gpt-5-nano
GPT_CHAT_COMPLETIONS_PATH=/chat/completions
GPT_AUTH_HEADER=api-key
GPT_AUTH_SCHEME=none
GPT_MAX_TOKENS_KEY=max_completion_tokens
```

`AZURE_ACR_NAME` must be globally unique and can only contain lowercase letters and numbers.
For Azure OpenAI API-key auth, `api-key` is the correct default header. Only switch to `Authorization` and `Bearer` if you are deliberately using Microsoft Entra ID or a different compatible gateway.

## Deployment Flow

1. Push to `main` or run **Deploy Azure Live App** manually in GitHub Actions.
2. The verify job compiles Python sources, runs API tests, and builds the Docker image.
3. GitHub validates required Azure and GPT secrets.
4. GitHub logs in to Azure with OIDC.
5. Bicep deploys the Azure infrastructure.
6. Azure Container Registry builds the Docker image.
7. The workflow stores `GPT_API_KEY` as a Container Apps secret.
8. The Container App is updated to the new image with `REQUIRE_GPT=true`.
9. The workflow smoke-tests `https://<app-url>/readyz?deep=1`.

`REQUIRE_GPT=true` is intentional. A live production deployment should fail clearly if the model endpoint is missing or unusable instead of silently using the browser fallback.

## GPT Runtime Settings

```text
GPT_MAX_TOKENS=900
GPT_MAX_TOKENS_KEY=max_completion_tokens
GPT_RESPONSE_FORMAT=false
GPT_TIMEOUT_SECONDS=60
```

Keep `GPT_RESPONSE_FORMAT=false` unless the endpoint explicitly supports OpenAI JSON response format. Some OpenAI-compatible servers reject unsupported parameters.

## Cost Notes

This is not a fully free production stack once GPT is live:

- Container Apps can scale to zero, but usage can still cost money.
- Azure Container Registry Basic has a small monthly cost.
- Log Analytics can cost money after free ingestion allowances.
- Hosted GPT inference uses Azure OpenAI quota and may consume student credit.

For a showcase, keep Container Apps at `minReplicas=0` and turn expensive model endpoints on only when needed.

## Common Failure Points

- **Workflow fails before Azure login:** missing GitHub secrets.
- **ACR name rejected:** set a unique `AZURE_ACR_NAME` repository variable.
- **Image pull fails:** rerun the workflow; Azure role assignment propagation can lag.
- **`/readyz?deep=1` returns 503:** GPT is required but the endpoint URL, auth header, or API key is not valid inside the Container App.
- **Model returns 401 or 403:** for Azure OpenAI API-key auth, use `GPT_AUTH_HEADER=api-key` and `GPT_AUTH_SCHEME=none`.
- **Model returns non-JSON:** inspect the model logs, lower temperature, or enable `GPT_RESPONSE_FORMAT=true` only if supported.
- **Mic/camera blocked:** use the Azure HTTPS URL. Production browser media APIs require a secure context.
