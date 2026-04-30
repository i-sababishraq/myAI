# ChoreDeck AI

A multimodal personal chore assistant showcase for web, Android, and Wear OS.

The implemented showcase creates personalized flash cards from:

- typed chore requests
- microphone sessions
- phone/web camera captures
- optional context sources such as email, notes, reminders, and shopping

The web app can still run as a standalone showcase, but the production path is Azure Container Apps plus a configured `google/gemma-4-E2B-it` OpenAI-compatible endpoint.

## Run The Web Showcase

```bash
cd web
python3 -m http.server 4173
```

Open:

```text
http://localhost:4173
```

Use `localhost` rather than opening the file directly so browser microphone and camera APIs can request permissions.

## Deploy The Live Azure App

This repository includes `.github/workflows/azure-container-app.yml`, which deploys the complete live app on every relevant push to `main`:

- FastAPI backend
- static web frontend
- Azure Container Apps HTTPS ingress
- Azure Container Registry image build
- Gemma runtime configuration through Container Apps secrets

Before running it, create the required GitHub secrets:

```text
AZURE_CLIENT_ID
AZURE_TENANT_ID
AZURE_SUBSCRIPTION_ID
GEMMA_OPENAI_BASE_URL
GEMMA_API_KEY
```

Recommended repository variables:

```text
AZURE_ACR_NAME=<globally-unique-lowercase-name>
AZURE_LOCATION=eastus
GEMMA_MODEL=google/gemma-4-E2B-it
```

Full setup details are in [docs/azure-live-deployment.md](docs/azure-live-deployment.md).

## Optional GitHub Pages Showcase

`.github/workflows/pages.yml` is manual-only now. GitHub Pages is useful for a static UI preview, but it cannot run the FastAPI backend or Gemma service.

## Optional Local API

The static web app works on its own with a deterministic demo agent. To test the API contract:

```bash
python3 services/api/server.py
```

Then set the browser console value:

```js
localStorage.setItem("assistantApiBase", "http://localhost:8080")
```

Reload the web app. The API will use a configured Gemma endpoint when available, otherwise it returns the same deterministic fallback shape.

## Gemma Runtime Configuration

The model adapter expects an OpenAI-compatible chat-completions endpoint:

```bash
export GEMMA_OPENAI_BASE_URL="http://localhost:8000/v1"
export GEMMA_MODEL="google/gemma-4-E2B-it"
export GEMMA_API_KEY="<endpoint-key>"
python3 services/api/server.py
```

For Azure production, the GitHub workflow sets `REQUIRE_GEMMA=true`, so a missing or broken model endpoint fails the deployment health check.

## Project Structure

```text
web/                 Runnable browser showcase
services/api/        Standard-library API server and contracts
services/model/      Gemma adapter, fallback generator, prompts
android/app/         Android phone Compose scaffold
android/wear/        Wear OS Compose scaffold
docs/                Architecture notes
```

## Showcase Script

1. Start the web app.
2. Type: `clean the kitchen before guests arrive and buy detergent`.
3. Approve the generated cleaning and shopping cards.
4. Start Chore Mode with the mic button and say a quick task.
5. Use the camera button to capture or upload a chore photo.
6. Show the card source chips, confidence, reminder timeline, shopping list, session history, and privacy controls.
