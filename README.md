# ChoreDeck AI

A multimodal personal chore assistant showcase for web, Android, and Wear OS.

The implemented showcase creates personalized flash cards from:

- typed chore requests
- microphone sessions
- phone/web camera captures
- optional context sources such as email, notes, reminders, and shopping

The web app is self-contained and runs without installing packages. The backend and mobile folders provide implementation-ready scaffolding for wiring the same contracts to `google/gemma-4-E2B-it` through a vLLM/OpenAI-compatible model server.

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

## Deploy The Web Showcase On GitHub Pages

This repository includes `.github/workflows/pages.yml`, which deploys the `web/` directory to GitHub Pages on every push to `main`.

For a brand-new repository, enable Pages once:

```text
GitHub repository -> Settings -> Pages -> Build and deployment -> Source -> GitHub Actions
```

If the first deployment fails with `Get Pages site failed`, the Pages site has not been enabled yet. After changing the setting above, rerun the failed workflow.

The workflow also sets `enablement: true`. Fully automatic enablement requires a repository secret named `PAGES_ENABLEMENT_TOKEN` with permission to administer Pages; without that secret, the manual setting above is the normal GitHub Free path.

GitHub Pages is enough for the static showcase:

- dashboard UI
- typed chore cards
- browser microphone/camera permission flow
- photo preview/upload fallback
- deterministic local card generator

GitHub Pages is not enough for the production backend:

- it cannot run the Python API server
- it cannot host a GPU-backed Gemma 4 E2B-it model service
- it cannot run OAuth token sync jobs or persistent databases

For the full product, keep GitHub Pages for the marketing/showcase frontend and deploy the API/model stack separately on a backend platform with GPU support.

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

The model adapter expects a vLLM/OpenAI-compatible endpoint:

```bash
export GEMMA_OPENAI_BASE_URL="http://localhost:8000/v1"
export GEMMA_MODEL="google/gemma-4-E2B-it"
export GEMMA_API_KEY="local-dev"
python3 services/api/server.py
```

The API contract is intentionally narrow: it sends normalized text, transcript, and image metadata to the model service and expects structured `FlashCard` proposals back.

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
