# 02 — Architecture

## 1. Architecture style
Use a **modular monolith**. One React application uses the Firebase client SDK and calls one FastAPI application. Frontend repositories encapsulate Firestore access; backend services use Firebase Admin for token verification and chat persistence. The policy module invokes SWI-Prolog through a controlled adapter.

## 2. High-level flow
```text
React + Vite + TypeScript
  ├── Companion / Chat
  ├── Neural Canvas
  ├── Diary / Review Queue
  ├── AI Presence / Voice
  ├── Archive / Export
  └── Legacy Beneficiary Portal
       |                 |
Firebase Auth       Cloud Firestore
       |                 |
       +------ REST API -+
                 |
         FastAPI Modular Backend
  ├── Auth & Identity
  ├── Diary & Versioning
  ├── Memory & Graph
  ├── Personalization
  ├── Retrieval & AI
  ├── Voice
  ├── Action Proposals
  ├── Archive
  ├── Policy Parser / Interpreter
  ├── Authorization Adapter
  └── Audit
             |
       SWI-Prolog runtime
```

## 3. Backend module boundaries
- `auth`: Firebase ID token verification and identity claims.
- `repositories`: frontend Firestore repositories and backend Admin SDK data access.
- `diary`: entry types, immutable originals, versions.
- `processing`: pure transformations and hash-chain helpers.
- `memory`: candidates, approvals, entities, relationships, provenance.
- `personalization`: preference candidates and approved profile.
- `retrieval`: permission-filtered record retrieval.
- `ai`: provider adapters, context assembly, answer generation.
- `voice`: audio metadata, transcription, review.
- `actions`: proposal, confirmation, execution, audit.
- `archive`: export jobs and serializers.
- `policy`: grammar, lexer, parser, interpreter.
- `authorization`: Prolog adapter and fail-closed decisions.
- `legacy`: beneficiary workflows and release simulation.
- `audit`: security and integrity events.

## 4. Critical request flow for AI Q&A
1. Verify the Firebase ID token and derive the owner UID from its claims.
2. Resolve the conversation only beneath that UID's Firestore path.
3. Retrieve that owner's newest memories within a strict context-size cap.
4. Assemble context with only that owner's last ten conversation messages.
5. Generate an answer.
6. Validate every returned memory ID against the exact records provided to Gemini.
7. Persist the messages and source metadata beneath the same owner path.
8. Return the answer and citations.

Never retrieve all records and ask the LLM to ignore restricted content.

## 5. Memory flow
Owner input -> source record -> candidate extraction -> pending review -> owner approves/edits/rejects -> confirmed entity/relationship -> canvas projection and retrieval index.

## 6. Action flow
AI proposal -> schema validation -> permission check -> confirmation UI -> explicit approval -> allowlisted executor -> result and audit event.

## 7. Deployment shape
- Frontend: Vercel or another static hosting free tier.
- Backend: Render or another Python host free tier, subject to current limits.
- Data: Cloud Firestore; Firebase Authentication manages accounts. PostgreSQL is optional only as a legacy migration source.
- Prolog: install SWI-Prolog in the backend environment or run locally in development.
- Do not promise 24/7 availability from free-tier services; document sleep/quotas.

## 8. Reliability
- If Prolog is unavailable, deny protected access.
- If policy parsing fails, do not publish the new policy.
- If AI provider fails, show a recoverable error; do not fabricate an answer.
- If export generation fails, do not provide a partial archive as complete.
