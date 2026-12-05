# Deploy the BayMax backend to Render

The backend targets **Python 3.12**. The `.python-version` files pin Render and Vercel to the 3.12 runtime family.

## Create the web service

1. Push the repository to GitHub and select **New → Web Service** in the Render dashboard.
2. Connect the BayMax repository and select the branch to deploy.
3. Set **Root Directory** to `backend`.
4. Choose **Python** as the runtime.
5. Set **Build Command** to:

   ```sh
   pip install -r requirements.txt
   ```

6. Set **Start Command** to:

   ```sh
   uvicorn app.main:app --host 0.0.0.0 --port $PORT
   ```

   Render provides `PORT`; do not add `--reload`.
7. In **Advanced → Health Check Path**, set `/health`. This public probe returns only `{"status":"ok"}` and does not require Firebase.
8. Add the environment variables below, then create the service. When changing environment variables later, use **Save, rebuild, and deploy** or **Save and deploy** so the running service receives the new values.

## Environment variables

Required:

| Variable | Value |
| --- | --- |
| `APP_ENV` | `production` |
| `FIREBASE_PROJECT_ID` | Your Firebase project ID |
| `BACKEND_CORS_ORIGINS` | Comma-separated frontend origins, e.g. `https://your-frontend.example.com`; no trailing slash |
| `LLM_PROVIDER` | `openai_compatible`, `gemini`, or `ollama` |

Set exactly one Firebase credential source:

- **Recommended — Secret File:** Under **Environment → Secret Files**, upload the Firebase service-account JSON with the filename `firebase-service-account.json`. Set `FIREBASE_SERVICE_ACCOUNT_PATH=/etc/secrets/firebase-service-account.json`.
- **Alternative — JSON environment variable:** Set `FIREBASE_SERVICE_ACCOUNT_JSON` to the complete service-account JSON string. Leave `FIREBASE_SERVICE_ACCOUNT_PATH` unset.

If both are set, the file path takes precedence. Neither value is logged. Never put service-account data in Git, a frontend variable, or `DEPLOY.md`.

Configure the selected LLM provider:

| Provider | Variables |
| --- | --- |
| `openai_compatible` | `LLM_BASE_URL`, `LLM_API_KEY`, and `LLM_MODEL` |
| `gemini` | `GEMINI_API_KEY`; `GEMINI_CHAT_MODEL` is optional |
| `ollama` | `OLLAMA_BASE_URL`, `OLLAMA_MODEL`, and optionally `OLLAMA_NUM_CTX`; the Ollama service must be reachable from Render |

`LLM_MEMORY_MAX_CHARACTERS` is optional and defaults to `6000`. Keep all API keys in the Render environment settings, not in source files. Render supplies `PORT`; do not configure it manually.

## Verify the deployment

1. Wait for the Render deploy to complete and check the service logs for startup errors. Do not print or paste environment values or request contents into logs.
2. Open `https://<your-service>.onrender.com/health`. It should return:

   ```json
   {"status":"ok"}
   ```

3. Set the deployed frontend’s API base URL to `https://<your-service>.onrender.com/api/v1` and add that frontend origin to `BACKEND_CORS_ORIGINS` without a trailing slash.
4. Sign in through the frontend and test a conversation using fictional or non-sensitive data.
5. Keep `/api/v1/health` distinct from `/health`: it remains authenticated and checks Firebase connectivity.

The basic chat rate limit is **10 requests per authenticated user per minute per backend process**. It is process-local, so it resets on restart and is not shared across multiple service instances or workers.

## Deploy as a Vercel project

The backend can also be deployed independently as a Vercel project. Vercel's Python runtime supports Python 3.12 and newer; `backend/.python-version` selects 3.12 for this project.

1. In Vercel, select **Add New → Project** and import the BayMax repository.
2. Set **Root Directory** to `backend`.
3. Use Vercel's FastAPI framework detection. The app is exposed as `app` from the supported `app/main.py` entrypoint, so no `vercel.json` rewrite or `api/` wrapper is needed; the original request path reaches FastAPI unchanged. Runtime dependencies are declared consistently in both `requirements.txt` and `pyproject.toml`.
4. Add the environment variables below in **Project Settings → Environment Variables** for each environment you deploy. Do not put credentials in Git.
5. Deploy and verify:
   - `https://<your-project>.vercel.app/health` returns `{"status":"ok"}` without Firebase credentials.
   - `https://<your-project>.vercel.app/docs` opens the FastAPI docs.
   - `https://<your-project>.vercel.app/__debug` reports only the request path and registered route paths. Remove this temporary diagnostic route after confirming routing.
6. Set the backend's `BACKEND_CORS_ORIGINS` to `https://baymax-licp.vercel.app` (the frontend origin, without a trailing slash). Include other frontend origins as a comma-separated list if needed, then redeploy. Point the frontend API base URL to `https://<your-project>.vercel.app/api/v1`.

### Vercel environment variables

| Variable | Value |
| --- | --- |
| `APP_ENV` | `production` |
| `FIREBASE_PROJECT_ID` | Your Firebase project ID |
| `FIREBASE_SERVICE_ACCOUNT_JSON` | Raw service-account JSON or base64-encoded JSON |
| `BACKEND_CORS_ORIGINS` | Comma-separated frontend origins, without trailing slashes; for the current frontend use `https://baymax-licp.vercel.app` |
| `PYTHONDONTWRITEBYTECODE` | `1`, to prevent Python bytecode writes at runtime |
| `LLM_PROVIDER` | `openai_compatible`, `gemini`, or `ollama` |

Set `FIREBASE_SERVICE_ACCOUNT_PATH` only for local development; it is not needed on Vercel. When both credential settings exist, the path takes precedence. The Firebase private key is normalized in memory; neither credential source is logged.

Configure the selected LLM provider as follows:

| Provider | Variables |
| --- | --- |
| `openai_compatible` | `LLM_BASE_URL`, `LLM_API_KEY`, and `LLM_MODEL` |
| `gemini` | `GEMINI_API_KEY`; `GEMINI_CHAT_MODEL` is optional |
| `ollama` | `OLLAMA_BASE_URL`, `OLLAMA_MODEL`, and optionally `OLLAMA_NUM_CTX` |

`LLM_MEMORY_MAX_CHARACTERS` is optional and defaults to `6000`. Vercel provides its own function runtime; do not configure `PORT` or add `--reload`.
