# BayMax frontend progress and handoff

Updated: 2026-12-03

## Current state

The responsive React/Vite/TypeScript UI keeps the existing BayMax design and routes. Firebase Authentication now owns sign-in, and frontend repositories encapsulate Firestore reads and conversation creation. Memory writes and Gemini chat go through FastAPI so the backend can verify the Firebase ID token, enforce owner scoping, preserve memory versions, and invalidate its memory prompt cache.

The active Firestore document paths are:

- `users/{uid}/memories/{memoryId}` — current memory fields, timestamps, and version number.
- `users/{uid}/memories/{memoryId}/versions/{versionId}` — immutable memory snapshots.
- `users/{uid}/conversations/{conversationId}` — conversation title and timestamps.
- `users/{uid}/conversations/{conversationId}/messages/{messageId}` — role, text, timestamp, memory IDs used, and citation snapshots.

Conversation context uses the newest owner memories (maximum 30 documents and 12,000 prompt characters) plus the ten most recent messages. It uses no embeddings or vector database. Gemini calls remain backend-only. Firebase Admin and Firestore Security Rules are separate security boundaries: Admin operations bypass rules, so every backend route still verifies the ID token and derives its UID from verified claims.

Older browser-only memories remain opt-in imports from My memories. Local theme and companion-style preferences remain local. The Neural Canvas still shows fictional sample data; Review, Actions, and Legacy remain demo-only.

## Manual Firebase console setup

1. Create a Firebase project at [Firebase Console](https://console.firebase.google.com/).
2. Register a **Web app** in Project settings. Copy its API key, Auth domain, Project ID, and App ID into the `VITE_FIREBASE_*` variables in the root `.env`.
3. Create a **Cloud Firestore** database in production mode. Choose the region carefully; it cannot be changed later.
4. In **Authentication → Sign-in method**, enable **Email/Password**. Enable **Google** if Google sign-in will be used, configure its support email, and add your local/production domains to authorized domains.
5. In **Project settings → Service accounts**, generate a private key. Save it as `backend/firebase-service-account.json`. The repository ignores this path; never commit or expose the file. Set `FIREBASE_PROJECT_ID` and `FIREBASE_SERVICE_ACCOUNT_PATH` in `.env`.
6. Publish the repository's `firestore.rules` in **Firestore → Rules**. Review the rules before publishing. The frontend client cannot write memory versions or chat messages directly; those writes go through the authenticated backend.
7. Obtain a Gemini key from [Google AI Studio](https://aistudio.google.com/) and set backend-only `GEMINI_API_KEY`. Review Google's Gemini data terms before sending sensitive memories.

## Run locally

From the repository root in PowerShell:

```powershell
Copy-Item .env.example .env
# Fill the Firebase web app values, FIREBASE_PROJECT_ID, service account path, and GEMINI_API_KEY.

Set-Location backend
python -m pip install -r requirements.txt -r requirements-dev.txt
uvicorn app.main:app --reload

# In a second terminal:
Set-Location frontend
npm ci
npm run dev
```

Vite reads the root `.env` via `envDir`. Open the URL printed by Vite (normally `http://localhost:5173`). Create an account with email/password or Google. All memory and conversation data is scoped to the signed-in Firebase UID.

## Optional one-time PostgreSQL import

The live PostgreSQL database was not available during this migration, so whether it contains records must be checked by the owner. For an existing source database, create Firebase Auth accounts first with the same normalized email addresses; old Argon2 password hashes are not imported, so users must choose/reset their Firebase passwords.

Set `LEGACY_DATABASE_URL` in the root `.env`, ensure the Firebase Admin service account can access Firestore and Firebase Authentication, then run from `backend`:

```powershell
python -m app.scripts.migrate_postgres_to_firestore
```

This is a dry run and prints counts only (never memory contents or emails). If the counts are correct, run:

```powershell
python -m app.scripts.migrate_postgres_to_firestore --apply
```

Stable Firestore document IDs make repeated applies idempotent. Owners without an existing Firebase Auth account matching their PostgreSQL email are skipped and counted. PostgreSQL and Docker are not required for normal Firebase app operation.

## Gemini memory smoke test

1. In My memories, save a memory titled **A Sunday by the sea** with text **walked with Mum after lunch, the light was golden**, category **People & relationships**, and the matching date.
2. In Conversations, ask **What did I do with Mum on Sunday?**
3. Confirm BayMax answers from the saved memory and renders its **From your memories** link.
4. Ask an unrelated question such as **What is adobo?** and confirm the answer identifies general knowledge when no saved memory was used.

Backend tests and frontend checks should be run after configuring Firebase credentials and the Gemini key. No live Firebase/Gemini integration test is possible without project credentials.
