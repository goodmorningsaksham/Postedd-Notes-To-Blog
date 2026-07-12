# Postedd

Postedd is an AI-powered intelligent document processing pipeline. It transforms raw source content (uploaded files or OneNote pages) into polished, publication-ready documents through a multi-agent pipeline that performs ingestion, concept extraction, gap detection, drafting, dual review (technical + editorial), and final formatting.

---

## Architecture

```
                         +------------------+
                         |   Next.js 15     |
                         |   Frontend       |
                         |   (Port 3000)    |
                         +--------+---------+
                                  |
                            REST / SSE
                                  |
                         +--------+---------+
                         |   FastAPI        |
                         |   Backend        |
                         |   (Port 8000)    |
                         +--------+---------+
                                  |
                 +----------------+----------------+
                 |                |                |
        +--------+-----+  +------+------+  +------+------+
        | PostgreSQL   |  |   Redis     |  | File Storage|
        | (pgvector)   |  |   (Events)  |  | (./storage) |
        | Port 5432    |  |  Port 6379  |  |             |
        +--------------+  +-------------+  +-------------+
                                  |
                         +--------+---------+
                         |  LLM Provider    |
                         |  (Gemini /       |
                         |   Anthropic)     |
                         +------------------+
```

### Pipeline Flow

```
Upload/OneNote --> Context Intake --> Ingestion --> Diagram Reconstruction
       --> Concept Graph --> Gap Detection --> Drafting
       --> Technical Review --> Editorial Review --> Formatting --> Published
                    ^                                    |
                    |         (max 2 retries)            |
                    +------- NEEDS_REVISION -------------+
```

---

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Frontend | Next.js 15 (App Router), React 19, Tailwind CSS, TypeScript |
| Backend | FastAPI (Python 3.11+), SQLAlchemy 2.0 (async), Pydantic v2 |
| Database | PostgreSQL 16 with pgvector extension |
| Cache/Events | Redis 7 (SSE event bus for real-time progress) |
| LLM | Google Gemini 2.5 Flash / Anthropic Claude Sonnet (configurable) |
| Auth | Microsoft OAuth2 (for OneNote integration) |
| File Processing | python-docx, pdf2image, Pillow, BeautifulSoup4 |
| Deployment | Docker, multi-stage Dockerfile |

---

## Getting Started

### Prerequisites

- Docker and Docker Compose
- Python 3.11+ (3.12 recommended)
- Node.js 18+ (20 recommended)
- An LLM API key (Google Gemini or Anthropic Claude)

### 1. Start Infrastructure

```bash
docker-compose up -d
```

This starts PostgreSQL (port 5432) and Redis (port 6379).

### 2. Configure Environment

```bash
cp .env.example .env
# Edit .env and add your API keys
```

### 3. Backend Setup

```bash
cd backend
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt
alembic upgrade head      # Run database migrations
uvicorn app.main:app --reload --port 8000
```

### 4. Frontend Setup

```bash
cd frontend
npm install
npm run dev
```

The frontend will be available at http://localhost:3000 and the backend API at http://localhost:8000/docs (Swagger UI).

---

## Development Workflow

### Running Backend + Frontend Together

**Terminal 1 (Infrastructure):**
```bash
docker-compose up -d
```

**Terminal 2 (Backend):**
```bash
cd backend
source venv/bin/activate
uvicorn app.main:app --reload --port 8000
```

**Terminal 3 (Frontend):**
```bash
cd frontend
npm run dev
```

### Or Use docker-compose.dev.yml

```bash
docker-compose -f docker-compose.dev.yml up
```

This starts all services (postgres, redis, backend, frontend) with hot-reload enabled.

### Running Tests

```bash
cd backend
python -m pytest tests/ -x --tb=short
```

All tests use mocks; no LLM API keys or running services are required.

### Type Checking (Frontend)

```bash
cd frontend
npx tsc --noEmit
```

### Production Build (Frontend)

```bash
cd frontend
npm run build
```

---

## Environment Variables

| Variable | Description | Default | Required |
|----------|-------------|---------|----------|
| `DATABASE_URL` | PostgreSQL async connection string | `sqlite+aiosqlite:///./postedd.db` | Yes (for production) |
| `REDIS_URL` | Redis connection URL | `redis://localhost:6379/0` | Yes |
| `LLM_PROVIDER` | LLM provider (`gemini` or `anthropic`) | `gemini` | Yes |
| `GEMINI_API_KEY` | Google Gemini API key | - | If provider=gemini |
| `GEMINI_MODEL` | Gemini model name | `gemini-2.5-flash` | No |
| `ANTHROPIC_API_KEY` | Anthropic Claude API key | - | If provider=anthropic |
| `ANTHROPIC_MODEL` | Anthropic model name | `claude-sonnet-4-20250514` | No |
| `STORAGE_PATH` | Local file storage directory | `./storage` | Yes |
| `MS_CLIENT_ID` | Microsoft OAuth client ID | - | For OneNote |
| `MS_CLIENT_SECRET` | Microsoft OAuth client secret | - | For OneNote |
| `MS_TENANT_ID` | Microsoft Azure tenant ID | - | For OneNote |
| `MS_REDIRECT_URI` | OAuth redirect URI | `http://localhost:3000/auth/callback` | No |
| `FRONTEND_URL` | Frontend base URL | `http://localhost:3000` | No |

---

## Project Structure

```
distild/
├── backend/
│   ├── app/
│   │   ├── agents/                 # Pipeline agents (one per stage)
│   │   │   ├── base.py             # BaseAgent abstract class
│   │   │   ├── context_intake.py   # Analyzes writing brief + source
│   │   │   ├── ingestion.py        # Parses raw content into blocks
│   │   │   ├── diagram_reconstruction.py  # Reconstructs diagrams
│   │   │   ├── concept_graph.py    # Builds concept relationships
│   │   │   ├── gap_detection.py    # Identifies missing content
│   │   │   ├── drafting.py         # Generates draft document
│   │   │   ├── reviewer_technical.py   # Technical accuracy review
│   │   │   ├── reviewer_editorial.py   # Style/clarity review
│   │   │   └── formatter.py        # Final formatting pass
│   │   ├── api/
│   │   │   ├── health.py           # Health check endpoint
│   │   │   └── v1/
│   │   │       ├── upload.py       # File upload + project creation
│   │   │       ├── pipeline.py     # Pipeline start/status/result
│   │   │       ├── questionnaire.py # Writing brief configuration
│   │   │       ├── events.py       # SSE real-time updates
│   │   │       ├── review.py       # Review, publish, regenerate
│   │   │       ├── auth.py         # Microsoft OAuth2 flow
│   │   │       └── onenote.py      # OneNote browsing + import
│   │   ├── models/
│   │   │   ├── database.py         # SQLAlchemy engine + session
│   │   │   ├── project.py          # Project ORM model
│   │   │   ├── pipeline_run.py     # PipelineRun ORM model
│   │   │   └── user_connection.py  # OAuth tokens ORM model
│   │   ├── pipeline/
│   │   │   ├── orchestrator.py     # Sequential agent execution
│   │   │   ├── state.py            # PipelineState dataclass + stages
│   │   │   └── event_bus.py        # Redis pub/sub for SSE
│   │   ├── schemas/                # Pydantic request/response models
│   │   ├── services/
│   │   │   ├── llm/                # LLM provider abstraction
│   │   │   └── microsoft/          # OAuth + Graph API + OneNote
│   │   ├── storage/
│   │   │   └── local.py            # Local filesystem storage
│   │   ├── utils/
│   │   │   └── file_processing.py  # File type validation
│   │   ├── config.py               # Pydantic settings from .env
│   │   └── main.py                 # FastAPI app entrypoint
│   ├── alembic/                    # Database migrations
│   ├── tests/                      # Pytest test suite (111 tests)
│   ├── Dockerfile                  # Multi-stage production image
│   ├── requirements.txt            # Python dependencies
│   └── pytest.ini                  # Pytest configuration
├── frontend/
│   ├── src/
│   │   ├── app/                    # Next.js App Router pages
│   │   │   ├── page.tsx            # Landing page
│   │   │   ├── upload/             # File upload page
│   │   │   ├── connect/            # OneNote connect + browse
│   │   │   ├── auth/callback/      # OAuth callback handler
│   │   │   └── projects/[id]/
│   │   │       ├── questionnaire/  # Writing brief form
│   │   │       ├── processing/     # Real-time pipeline progress
│   │   │       ├── review/         # Review + edit output
│   │   │       └── published/      # Final published document
│   │   ├── components/
│   │   │   ├── ui/                 # Shared UI components
│   │   │   ├── connect/            # OneNote connection components
│   │   │   └── landing/            # Landing page components
│   │   └── lib/
│   │       ├── api.ts              # Backend API client
│   │       ├── design-tokens.ts    # Design system tokens
│   │       └── toast-context.tsx   # Toast notification context
│   ├── public/                     # Static assets
│   ├── package.json
│   ├── tsconfig.json
│   ├── tailwind.config.ts
│   └── next.config.ts
├── design-reference/               # UI/UX design files
├── scripts/                        # Utility scripts
├── test-data/                      # Sample test files
├── docker-compose.yml              # PostgreSQL + Redis
├── docker-compose.dev.yml          # Full dev environment
├── .env.example                    # Environment template
└── README.md
```

---

## API Endpoints

### Health

| Method | Path | Description |
|--------|------|-------------|
| GET | `/health` | Health check |

### Upload

| Method | Path | Description |
|--------|------|-------------|
| POST | `/api/v1/upload` | Upload file and create project |

### Pipeline

| Method | Path | Description |
|--------|------|-------------|
| POST | `/api/v1/projects/{id}/pipeline/start` | Start processing pipeline (returns 202) |
| GET | `/api/v1/projects/{id}/pipeline/status` | Get pipeline run status |
| GET | `/api/v1/projects/{id}/pipeline/result` | Get completed pipeline output |

### Questionnaire

| Method | Path | Description |
|--------|------|-------------|
| POST | `/api/v1/projects/{id}/questionnaire` | Submit writing brief |
| GET | `/api/v1/projects/{id}/questionnaire` | Get current writing brief |

### Events (SSE)

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/v1/projects/{id}/events` | Subscribe to real-time pipeline events |

### Review

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/v1/projects/{id}/review` | Get review data with flags |
| PUT | `/api/v1/projects/{id}/review/flags/{index}` | Update flag action |
| POST | `/api/v1/projects/{id}/review/publish` | Publish final document |

### Microsoft Auth

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/v1/auth/microsoft/login` | Get OAuth2 authorization URL |
| GET | `/api/v1/auth/microsoft/callback` | Handle OAuth2 callback |
| GET | `/api/v1/auth/microsoft/status` | Check connection status |
| POST | `/api/v1/auth/microsoft/disconnect` | Remove stored connection |

### OneNote

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/v1/onenote/notebooks` | List user's notebooks |
| GET | `/api/v1/onenote/notebooks/{id}/sections` | List sections in a notebook |
| GET | `/api/v1/onenote/sections/{id}/pages` | List pages in a section |
| POST | `/api/v1/onenote/import` | Import a OneNote page as project |

---

## Pipeline Stages

| # | Stage | Agent | Description |
|---|-------|-------|-------------|
| 1 | Intake | ContextIntakeAgent | Analyzes source content against the writing brief to establish processing parameters |
| 2 | Ingestion | IngestionAgent | Parses raw content (text, HTML, JSON) into normalized typed content blocks |
| 3 | Diagram | DiagramReconstructionAgent | Identifies and reconstructs any diagrams, charts, or visual elements |
| 4 | Concept Graph | ConceptGraphAgent | Builds a graph of key concepts and their relationships |
| 5 | Gap Detection | GapDetectionAgent | Identifies missing content, unclear sections, or logical gaps |
| 6 | Drafting | DraftingAgent | Generates a polished draft document using all gathered context |
| 7 | Technical Review | TechnicalReviewerAgent | Reviews for factual accuracy, consistency, and technical correctness |
| 8 | Editorial Review | EditorialReviewerAgent | Reviews for clarity, tone, style, and audience fit |
| 9 | Formatting | FormatterAgent | Applies final formatting, structure, and output polish |

The pipeline includes a review feedback loop: if either reviewer returns `NEEDS_REVISION`, the document returns to the Drafting stage (max 2 retries) before proceeding to formatting.

---

## OneNote Connect Setup

### Azure AD App Registration

1. Go to [Azure Portal > App Registrations](https://portal.azure.com/#view/Microsoft_AAD_RegisteredApps/ApplicationsListBlade) and create a new registration.
2. Set **Redirect URI** (Web): `http://localhost:3000/auth/callback`
3. Under **Certificates & secrets**, create a new client secret and note the value.
4. Under **API permissions**, add the following **Delegated** permissions for Microsoft Graph:
   - `Notes.Read` - Read the user's OneNote notebooks, sections, and pages
   - `User.Read` - Read basic user profile info
   - `offline_access` - Allows obtaining refresh tokens for long-lived sessions
5. Grant admin consent if required by your tenant.

### Environment Variables

Add to your `.env` file:

```env
MS_CLIENT_ID=<your-azure-app-client-id>
MS_CLIENT_SECRET=<your-azure-client-secret>
MS_TENANT_ID=<your-azure-tenant-id>
```

These are optional. The app functions fully without them; OneNote features are simply hidden in the UI.

### How It Works

1. User clicks "Connect Microsoft" in the UI.
2. Backend generates an OAuth2 authorization URL.
3. User authenticates with Microsoft; callback stores tokens.
4. User browses notebooks/sections/pages via the OneNote picker UI.
5. On page selection, backend fetches the page HTML, parses it into typed content blocks, downloads embedded images, and creates a Project with `source_type="onenote"`.
6. The pipeline orchestrator detects the OneNote source type and loads pre-parsed JSON.
7. The ingestion agent short-circuits to normalize the pre-parsed blocks.

---

## Testing

```bash
cd backend
python -m pytest tests/ -x --tb=short     # Run all tests, stop on first failure
python -m pytest tests/ -v                 # Verbose output
python -m pytest tests/test_agents.py      # Run specific test file
python -m pytest tests/ -k "test_onenote"  # Run tests matching pattern
```

All tests use mocks and require no external services or API keys.

**Test coverage:**
- `test_agents.py` - All 9 pipeline agents
- `test_event_bus.py` - Redis event bus (mocked)
- `test_health.py` - Health endpoint
- `test_onenote_parser.py` - OneNote HTML parsing
- `test_orchestrator.py` - Pipeline orchestration logic
- `test_pipeline_state.py` - State machine transitions
- `test_questionnaire.py` - Writing brief validation
- `test_upload.py` - File upload and validation

---

## Deployment

### Docker (Backend Only)

```bash
cd backend
docker build -t postedd-backend .
docker run -p 8000:8000 --env-file .env postedd-backend
```

### Full Stack (docker-compose.dev.yml)

```bash
docker-compose -f docker-compose.dev.yml up --build
```

### Production Considerations

- Use PostgreSQL (not SQLite) with the async connection string: `postgresql+asyncpg://user:pass@host:5432/postedd`
- Run Alembic migrations before starting: `alembic upgrade head`
- Set `STORAGE_PATH` to a persistent volume
- Configure Redis for event bus persistence if needed
- Use a reverse proxy (nginx/Caddy) for TLS termination
- Set `MS_REDIRECT_URI` and `FRONTEND_URL` to production URLs
- Consider rate limiting the LLM calls to stay within provider quotas
- The pipeline has a 15-minute total timeout and 2-minute per-agent timeout

---

## License

Proprietary. Internal use only.
