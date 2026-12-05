# BayMax — Implementation Anchor Pack

**Product:** BayMax  
**Project type:** BSCS thesis / programming-languages prototype  
**Primary goal:** Build a personal AI companion with a visual memory system and a permission-controlled digital legacy vault.

## Start here
1. Read `AGENTS.md` before asking any coding agent to modify the repository.
2. Read `docs/01-product-requirements.md` and `docs/02-architecture.md`.
3. Agree on the database and API contracts before parallel implementation.
4. Follow `docs/13-ranked-roadmap.md`; it ranks work by dependencies as well as difficulty.
5. Keep the thesis requirements in `docs/12-programming-paradigms-and-thesis-requirements.md` visible throughout development.

## Product direction
BayMax combines:
- **Companion Mode:** grounded AI conversations, approved personalization, memory recall, voice and approved actions.
- **Neural Canvas:** infinite, color-coded canvas showing approved memories and their relationships.
- **Memory Engine:** diary, knowledge records, source provenance, immutable originals and owner-reviewed AI suggestions.
- **AI Presence:** a cinematic visual interface for text and voice interaction.
- **Archive:** export conversations, memories and authorized archive packages.
- **Legacy Mode:** beneficiary access governed by a custom policy language and SWI-Prolog.

## Suggested stack
React + Vite + TypeScript + Tailwind + React Flow; Firebase Authentication and Cloud Firestore; Python + FastAPI + Firebase Admin + Pydantic for protected AI chat; custom Python lexer/parser/interpreter; SWI-Prolog; configurable local or cloud AI and transcription providers.

## Local chat AI

Chat uses Ollama by default. Install Ollama, then download the configured model:

```powershell
ollama pull llama3.2:3b
```

The backend sends chat requests to `http://localhost:11434` by default. Configure the provider in the project `.env`:

```dotenv
LLM_PROVIDER=ollama
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=llama3.2:3b
OLLAMA_NUM_CTX=8192
```

Start Ollama and restart the backend after changing settings. `OLLAMA_NUM_CTX` controls the model context window; memory excerpts are capped to fit the available context, newest first. The backend gives local generation up to 120 seconds.

## OpenAI-compatible chat providers

The backend can use any provider exposing an OpenAI-compatible `POST /chat/completions` endpoint. Set these values in the project `.env`; keep the API key on the backend and never use a `VITE_` prefix for it:

```dotenv
LLM_PROVIDER=openai_compatible
LLM_BASE_URL=https://api.groq.com/openai/v1
LLM_API_KEY=your-groq-api-key
LLM_MODEL=llama-3.3-70b-versatile
LLM_MEMORY_MAX_CHARACTERS=6000
```

For OpenRouter, use its API base URL and a model available to your account, for example:

```dotenv
LLM_PROVIDER=openai_compatible
LLM_BASE_URL=https://openrouter.ai/api/v1
LLM_API_KEY=your-openrouter-api-key
LLM_MODEL=openai/gpt-4o-mini
LLM_MEMORY_MAX_CHARACTERS=6000
```

Restart the backend after changing settings. The memory character budget applies newest memories first and can be lowered for smaller context windows. The provider request has a 60-second timeout.

To switch back to Gemini, set `LLM_PROVIDER=gemini`, configure `GEMINI_API_KEY` and optionally `GEMINI_CHAT_MODEL`, then restart the backend. Do not put backend provider secrets in frontend variables.

## Scope warning
This is a substantial project. Deliver a secure, integrated thesis MVP before attempting advanced voice, 3D effects, autonomous agents or native mobile apps. The AI model is never the authorization authority.

## Current frontend handoff
The Firebase-backed memories, conversations, and authentication setup is documented in [docs/19-frontend-progress.md](docs/19-frontend-progress.md). The Neural Canvas remains a fictional sample graph; review, action, voice, and legacy interactions are still demo-only. Screenshot QA status and captures are in [docs/design-qa.md](docs/design-qa.md).

## Pack contents
- `AGENTS.md` — rules for coding agents.
- `docs/01`–`docs/18` — requirements, architecture, schema, API, security, UI, personalization, voice, archive, paradigms, policy language, roadmap, testing, team plan, prompts and decisions.

## Source basis
The original student handout supplied for this project defines the required OOP diary model, functional entry processing, polymorphic writing modes, Prolog access rules, custom policy language, grounded AI Q&A, typed exceptions, tests and deliverables. This pack preserves those requirements while incorporating the team's later product decisions. Confirm any course-specific interpretation with the instructor.
