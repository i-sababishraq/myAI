# ChoreDeck AI Project Status Report

Last reviewed: May 1, 2026

## Objective

ChoreDeck AI is a multimodal personal chore assistant showcase. The product goal is to let a user type, speak, or attach a photo of household context, send that context through a backend model adapter, and receive reviewable flash cards for chores, reminders, shopping items, email follow-ups, or note reviews. The production objective is to serve the static web app and FastAPI backend from one Azure Container Apps HTTPS origin, with Azure OpenAI providing live GPT card generation and the browser fallback remaining available only for local/static showcase use.

## Current Accuracy Check

The repository is internally consistent after the latest recheck. The web app, FastAPI backend, Dockerfile, Bicep resources, GitHub Actions workflows, and deployment docs now describe the same production path:

- `web/` is the runnable browser showcase.
- `services/api/app.py` is the production FastAPI entrypoint.
- `services/model/gpt_adapter.py` calls an OpenAI-compatible Azure OpenAI v1 chat-completions endpoint when configured.
- `.github/workflows/azure-container-app.yml` verifies the artifact, provisions/updates Azure infrastructure, builds the image in ACR, injects the GPT key as a Container Apps secret reference, updates the app, and runs a deep readiness smoke test.
- `.github/workflows/ci.yml` gives pull requests and manual runs a separate API/container validation path.

The main caveat is that local verification cannot prove the live Azure deployment because this machine does not have Docker or Azure CLI installed, and no Azure credentials or GPT endpoint were exercised locally.

## What Has Been Done

- Added Python package markers so `services.api` and `services.model` import cleanly.
- Removed fragile model import behavior from the FastAPI path and local API server path.
- Corrected Azure OpenAI API-key defaults to `GPT_AUTH_HEADER=api-key` and `GPT_AUTH_SCHEME=none`.
- Kept support for non-Azure or token-based compatible endpoints through `GPT_AUTH_HEADER` and `GPT_AUTH_SCHEME` overrides.
- Added `probe_gpt_connection()` to test the configured GPT endpoint with a small real chat-completions request.
- Extended `/readyz` with `?deep=1`; production now fails readiness when `REQUIRE_GPT=true` and GPT is missing or unreachable.
- Updated the Azure deploy workflow so deployment depends on a `verify` job that compiles Python, runs tests, and builds the Docker image before Azure login.
- Added a standalone CI workflow for PR/manual checks.
- Added API and adapter tests covering readiness behavior, fallback card creation, Azure auth defaults, endpoint construction, and GPT probe validation.
- Updated README and deployment docs to match the actual workflow and runtime behavior.

## Verification Performed

- `python -m py_compile services\api\app.py services\api\server.py services\model\gpt_adapter.py services\model\prompts.py tests\test_api.py tests\test_gpt_adapter.py`
- `python -m pytest -q`
- Result: `11 passed`

Not performed locally:

- Docker image build, because `docker` is not installed in this workspace.
- Azure CLI deployment validation, because `az` is not installed in this workspace.
- Live GPT readiness check, because no Azure OpenAI endpoint/key was provided in this workspace.

## External Documentation Cross-Check

- Azure OpenAI v1 supports the `/openai/v1` base URL and removes the older required `api-version` query parameter for v1 API usage: https://learn.microsoft.com/en-us/azure/ai-foundry/openai/api-version-lifecycle
- Azure OpenAI REST API-key authentication uses the `api-key` header, while token auth uses the `authorization` header: https://learn.microsoft.com/en-us/azure/foundry/openai/latest
- Azure OpenAI v1 chat completions are available at `{endpoint}/openai/v1/chat/completions`: https://learn.microsoft.com/en-us/azure/ai-foundry/openai/latest
- Azure Container Apps supports environment variables from secrets with `secretref:<SECRET_NAME>`: https://learn.microsoft.com/en-us/azure/container-apps/environment-variables
- Azure Container Apps supports app-level secrets and recommends Key Vault references for stronger production secret handling: https://learn.microsoft.com/en-us/azure/container-apps/manage-secrets
- Azure Container Apps ingress requires the target port to match the container listener; this repo updates ingress to port `3100`: https://learn.microsoft.com/en-us/azure/container-apps/ingress-how-to
- Azure Container Apps can pull ACR images with managed identity: https://learn.microsoft.com/en-us/azure/container-apps/managed-identity-image-pull
- GitHub/Azure OIDC avoids long-lived Azure credentials and matches the workflow's `id-token: write` plus `azure/login@v2` pattern: https://docs.github.com/en/actions/security-for-github-actions/security-hardening-your-deployments/configuring-openid-connect-in-azure
- OpenAI recommends the Responses API for new work while Chat Completions remains supported, so migrating the adapter is a modernization task rather than an immediate blocker: https://platform.openai.com/docs/guides/responses-vs-chat-completions

## What Needs To Be Done

1. Configure GitHub repository secrets: `AZURE_CLIENT_ID`, `AZURE_TENANT_ID`, `AZURE_SUBSCRIPTION_ID`, `GPT_OPENAI_BASE_URL`, and `GPT_API_KEY`.
2. Configure repository variables, especially a globally unique `AZURE_ACR_NAME`, the intended `AZURE_LOCATION`, and the exact Azure OpenAI deployment name in `GPT_MODEL`.
3. Create the Azure OpenAI or Foundry model deployment before running the live workflow; the Bicep template does not provision GPT capacity.
4. Run **Deploy Azure Live App** from GitHub Actions and confirm the workflow reaches the deployment summary with an app URL.
5. Open `https://<app-url>/readyz?deep=1` and confirm `gptConfigured`, `gptRequired`, and `gptReachable` are all true.
6. Run a real browser test against the deployed app: submit a typed chore, attach or capture an image, and confirm generated cards arrive from the remote API.
7. Add branch protection so `API CI` and the deploy workflow's `verify` job are required before merging to `main`.
8. For production beyond a showcase, move the GPT key from a direct Container Apps secret value to a Key Vault-backed secret reference.
9. Migrate the model adapter from Chat Completions to the Responses API when the project is ready to adopt the current recommended OpenAI/Azure API surface.
10. Complete the remaining product gaps from the architecture notes: OAuth/context connectors, encrypted token storage, persistent database storage, real long-audio ASR, stronger model/tool safety filters, Android foreground service behavior, and notification scheduling.

## Bottom Line

The pipeline and docs are now accurate for a deployable Azure Container Apps showcase. The repo is not yet a fully production-grade personal assistant because identity, persistence, real external context sync, mobile scheduling, and Key Vault-backed secrets remain unfinished.
