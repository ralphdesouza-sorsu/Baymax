# 04 — API Contract (Initial)

Use `/api/v1`. All request/response models must be defined in Pydantic and mirrored in frontend TypeScript. These routes are an initial contract; finalize exact payloads during implementation before parallel work.

## Auth
- Firebase Authentication in the frontend handles email/password and Google sign-in.
- Protected FastAPI routes require `Authorization: Bearer <Firebase ID token>`. Firebase Admin verifies the token; the backend derives the owner UID from its claims and never accepts a client-supplied UID.
- `GET /health` is a public liveness endpoint that returns only `{"status":"ok"}` and does not contact Firebase.
- `/api/v1/health`, memory mutations, and chat endpoints require a valid Firebase ID token.

## Diary
- `GET /entries`
- `POST /entries`
- `GET /entries/{entry_id}`
- `PATCH /entries/{entry_id}` — creates a version; never destroys original.
- `GET /entries/{entry_id}/versions`

## Memory
- `memoriesRepo.list()` reads the authenticated user's Firestore memory subcollection, newest first.
- `POST /memories` — save `{title, text, category, event_date}` under the verified UID and append version 1.
- `PATCH /memories/{id}` — append a new immutable version and update the current memory in a Firestore transaction.
- `DELETE /memories/{id}` — delete the owner's memory and version documents; invalidate the prompt cache.
- `GET /memory/candidates?status=pending`
- `POST /memory/candidates/{id}/review` — approve/edit/reject.
- `GET /memory/entities`
- `GET /memory/entities/{id}`
- `GET /memory/relationships`
- `GET /memory/canvas` — authorized graph projection.

## Personalization
- `GET /personalization/profile`
- `GET /personalization/candidates`
- `POST /personalization/candidates/{id}/review`
- `PATCH /personalization/preferences/{id}`
- `DELETE /personalization/preferences/{id}`

## AI
- `conversationsRepo.create/list/get()` creates and reads the signed-in user's Firestore conversations and messages.
- `POST /conversations/{id}/messages` — verify the token, resolve the conversation only beneath that UID, load the last ten prior messages and newest-first owner memories within a size cap, persist the user and configured-provider reply, and return validated memory sources. The request has no owner ID.
- `POST /conversations/{id}/feedback`

## Voice
- `POST /voice/records` — create upload/record metadata.
- `POST /voice/records/{id}/transcribe`
- `GET /voice/records/{id}`
- `POST /voice/records/{id}/approve-entry`

## Actions
- `POST /actions/proposals`
- `GET /actions/proposals`
- `POST /actions/proposals/{id}/confirm`
- `POST /actions/proposals/{id}/reject`
- `GET /actions/executions/{id}`

## Archive
- `POST /exports/conversations/{id}`
- `POST /exports/memories/{id}`
- `POST /exports/archive`
- `GET /exports/{job_id}`

## Legacy
- `GET /legacy/beneficiaries`
- `POST /legacy/beneficiaries`
- `POST /legacy/policies/validate`
- `POST /legacy/policies`
- `POST /legacy/release-simulations`
- `GET /legacy/accessible-memories`
- `POST /legacy/conversations/{id}/messages`

## Contract rules
- Return consistent error envelopes with machine-readable codes.
- Validate ownership and authorization on every resource endpoint.
- Do not trust frontend role flags.
- Exports and old conversations must re-check current access.
- Do not expose internal storage keys or secrets.
- Paginate list endpoints.

## Firestore ownership boundary
- Client repositories read only `users/{request.auth.uid}/...`; Firestore rules deny all unlisted paths and validate writable conversation/message shapes.
- Memory mutations and chat message writes use Firebase Admin in FastAPI. Admin bypasses Firestore rules, so backend routes must verify the Firebase ID token and build every document path from the verified UID.
- Memory writes append immutable version snapshots and invalidate that UID's short-lived in-process prompt cache.

## AI provider and privacy boundary
- Chat defaults to local Ollama through its native `/api/chat` endpoint at `OLLAMA_BASE_URL` (default `http://localhost:11434`), using `OLLAMA_MODEL` and `OLLAMA_NUM_CTX`. Ollama requests are non-streaming and have a 120-second timeout. Set `LLM_PROVIDER=gemini` to use the retained Gemini integration with `GEMINI_CHAT_MODEL`.
- Only the verified owner's memories and recent messages are assembled into context and sent from the backend to the configured provider. With the default local Ollama setup, prompt data is sent to the configured local server; with Gemini, it is sent to Google.
- The memory prompt cache is backend-local with a 30-second TTL and is invalidated on app memory create/update/delete requests.
- The configured provider returns a structured reply and candidate memory IDs. The backend filters those IDs against the exact records it provided before returning and persisting citation snapshots.
- Google's Gemini API terms differ by service tier. Google states free-tier API content may be used to improve its products. Review the current [Gemini API pricing and data terms](https://ai.google.dev/gemini-api/docs/pricing) before enabling Gemini for sensitive information.
- Keep `GEMINI_API_KEY`, `FIREBASE_PROJECT_ID`, and `FIREBASE_SERVICE_ACCOUNT_PATH` in backend/server environment variables. Never expose the service account key in a `VITE_` variable or commit it.
- The one-time PostgreSQL importer is dry-run by default: `python -m app.scripts.migrate_postgres_to_firestore`. Use `--apply` only after reviewing counts. It maps PostgreSQL owner emails to existing Firebase Auth accounts and reuses stable document IDs.
