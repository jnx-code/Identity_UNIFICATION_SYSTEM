# AI User Identity Unification System

Production-ready backend for resolving whether user identities from **Email**, **WhatsApp**, **Dashboard**, and **Instagram** belong to the same person and mapping them to a unified **Author Profile**.

---

## Project Overview

Users interact with the platform through multiple channels with different identifiers:

| Channel   | Example Identifier        |
|-----------|---------------------------|
| Email     | sara.johnson@gmail.com    |
| WhatsApp  | +91 9876543210            |
| Dashboard | Sara J.                   |
| Instagram | @sarapoetry23             |

This system:

1. Receives identity signals from any channel
2. Scores matches against existing Author profiles using weighted confidence
3. Auto-links high-confidence matches (>85%)
4. Queues ambiguous matches (60–85%) for manual review
5. Creates new Author profiles for low-confidence identities (<60%)

---

## Architecture Diagram

```mermaid
flowchart TB
    subgraph Channels
        E[Email]
        W[WhatsApp]
        D[Dashboard]
        I[Instagram]
    end

    subgraph Automation
        N8N[n8n Workflow]
    end

    subgraph Backend
        API[FastAPI API]
        ME[Matching Engine]
        RF[RapidFuzz]
        OAI[Google Gemini]
    end

    subgraph Storage
        AT[(Airtable)]
        MR[(Manual Review)]
    end

    E & W & D & I --> N8N
    N8N -->|Webhook| N8N
    N8N -->|Search| AT
    N8N -->|POST /api/identify| API
    API --> ME
    ME --> RF
    ME --> OAI
    API --> AT
    N8N -->|confidence > 85| AT
    N8N -->|confidence ≤ 85| MR
```

---

## Folder Structure

```
IDENTITY_UNIFICATION_SYSTEM/
├── app/
│   ├── __init__.py
│   ├── main.py                    # FastAPI application entry point
│   ├── config.py                  # Environment-based settings
│   ├── api/
│   │   └── routes/
│   │       ├── identify.py        # POST /api/identify
│   │       └── authors.py         # Author CRUD endpoints
│   ├── core/
│   │   ├── exceptions.py          # Custom exception hierarchy
│   │   └── logging_config.py      # Structured logging setup
│   ├── models/
│   │   ├── author.py              # Author Pydantic models
│   │   └── identify.py            # Identify request/response models
│   └── services/
│       ├── airtable_client.py     # Airtable REST integration
│       ├── gemini_client.py       # Gemini with retry & timeout
│       ├── matching_engine.py     # RapidFuzz + weighted scoring
│       └── author_service.py      # Business logic orchestration
├── tests/
│   ├── test_matching_engine.py    # Unit tests for matching logic
│   └── test_api.py                # API integration tests
├── n8n/
│   └── identity_unification_workflow.json
├── docs/
│   └── airtable_schema.json       # Airtable table schema reference
├── .env.example
├── .gitignore
├── .dockerignore
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
└── README.md
```

---

## Installation

### Prerequisites

- Python 3.12+
- Docker & Docker Compose (optional)
- Airtable account with Personal Access Token
- Google Gemini API key
- n8n instance (optional, for workflow automation)

### Local Development

```bash
# Clone and enter project directory
cd IDENTITY_UNIFICATION_SYSTEM

# Create virtual environment
python -m venv venv
source venv/bin/activate        # Linux/macOS
# or: venv\Scripts\activate     # Windows

# Install dependencies
pip install -r requirements.txt

# Configure environment
cp .env.example .env
# Edit .env with your API keys

# Run the server
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### Docker Deployment

```bash
cp .env.example .env
# Edit .env with production credentials

docker compose up -d --build

# With n8n (optional profile)
docker compose --profile with-n8n up -d --build
```

API available at: `http://localhost:8000`  
Swagger docs: `http://localhost:8000/docs`  
n8n (if enabled): `http://localhost:5678`

---

## Environment Variables

| Variable                      | Description                          | Default          |
|-------------------------------|--------------------------------------|------------------|
| `AIRTABLE_API_KEY`            | Airtable Personal Access Token       | —                |
| `AIRTABLE_BASE_ID`            | Airtable Base ID                     | —                |
| `AIRTABLE_AUTHORS_TABLE`      | Authors table name                   | `Authors`        |
| `AIRTABLE_MANUAL_REVIEW_TABLE`| Manual review queue table            | `Manual Review`  |
| `GEMINI_API_KEY`              | Google Gemini API key                | —                |
| `GEMINI_MODEL`                | Model name                           | `gemini-2.0-flash` |
| `GEMINI_TIMEOUT`              | Request timeout (seconds)            | `30`             |
| `GEMINI_MAX_RETRIES`          | Retry attempts                       | `3`              |
| `AUTO_LINK_THRESHOLD`         | Auto-link confidence threshold       | `85`             |
| `MANUAL_REVIEW_THRESHOLD`     | Manual review lower bound            | `60`             |
| `WEIGHT_EMAIL`                | Email match weight                   | `0.4`            |
| `WEIGHT_PHONE`                | Phone match weight                   | `0.3`            |
| `WEIGHT_NAME`                 | Name similarity weight               | `0.2`            |
| `WEIGHT_INSTAGRAM`            | Instagram similarity weight          | `0.1`            |

---

## Airtable Setup

1. Create a new Airtable Base named **Identity Unification**
2. Create the **Authors** table with these fields:

| Field            | Type          |
|------------------|---------------|
| author_id        | Single line text |
| full_name        | Single line text |
| email            | Email         |
| phone            | Phone number  |
| instagram        | Single line text |
| source           | Single select (email, whatsapp, dashboard, instagram) |
| confidence_score | Number        |
| verified         | Checkbox      |
| created_at       | Date (with time) |
| updated_at       | Date (with time) |

3. Create the **Manual Review** table (see `docs/airtable_schema.json`)
4. Generate a [Personal Access Token](https://airtable.com/create/tokens) with `data.records:read` and `data.records:write` scopes
5. Copy your Base ID from the Airtable URL: `https://airtable.com/appXXXXXXXXXXXXXX/...`

---

## Gemini Setup

1. Create an API key at [Google AI Studio](https://aistudio.google.com/apikey)
2. Set `GEMINI_API_KEY` in your `.env` file
3. The system uses **gemini-2.0-flash** for Instagram username-to-name matching with strict JSON output

---

## n8n Setup

1. Import `n8n/identity_unification_workflow.json` into your n8n instance
2. Configure credentials:
   - **Airtable Personal Access Token**
   - **Google Gemini API** (for n8n summary node, optional)
3. Set environment variables in n8n:
   - `AIRTABLE_BASE_ID`
   - `FASTAPI_URL` (e.g., `http://api:8000` in Docker, `http://localhost:8000` locally)
4. Activate the workflow
5. Send POST requests to the webhook URL:

```bash
curl -X POST https://your-n8n-instance/webhook/identity-unification \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Sara J",
    "email": "",
    "phone": "+919876543210",
    "instagram": "@sarapoetry23",
    "source": "instagram"
  }'
```

### Workflow Flow

```
Webhook → Set Fields → Airtable Search → FastAPI /api/identify → AI Summary
                                                                              ↓
                                                              IF confidence > 85?
                                                            ↙ YES              ↘ NO
                                              Update Airtable Author    Insert Manual Review
                                                            ↘                    ↙
                                                          Respond to Webhook
```

---

## API Examples

### Health Check

```bash
curl http://localhost:8000/health
```

### Identify User

```bash
curl -X POST http://localhost:8000/api/identify \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Sara J",
    "email": "",
    "phone": "+919876543210",
    "instagram": "@sarapoetry23",
    "source": "instagram"
  }'
```

**Response:**

```json
{
  "matched": true,
  "author_id": "A001",
  "confidence": 92.0,
  "decision": "auto_link",
  "method": {
    "email_match": false,
    "phone_match": true,
    "name_similarity": 82.0,
    "instagram_similarity": 78.0
  },
  "message": "Auto-linked to author A001 with 92.0% confidence"
}
```

### Create Author

```bash
curl -X POST http://localhost:8000/api/create-author \
  -H "Content-Type: application/json" \
  -d '{
    "full_name": "Sara Johnson",
    "email": "sara.johnson@gmail.com",
    "phone": "+919876543210",
    "instagram": "sarapoetry23",
    "source": "email"
  }'
```

### List Authors

```bash
curl http://localhost:8000/api/authors
```

### Get Author by ID

```bash
curl http://localhost:8000/api/author/A001
```

---

## Matching Logic

### Confidence Formula

```
final_confidence = (email_score × 0.4)
                 + (phone_score  × 0.3)
                 + (name_score   × 0.2)
                 + (instagram_score × 0.1)
```

| Signal    | Method                          | Match Score | Weight |
|-----------|---------------------------------|-------------|--------|
| Email     | Exact match (case-insensitive)  | 100 or 0    | 40%    |
| Phone     | Normalized digit comparison     | 100 or 0    | 30%    |
| Name      | RapidFuzz `token_sort_ratio`    | 0–100       | 20%    |
| Instagram | Google Gemini + fuzzy           | 0–100       | 10%    |

### Decision Rules

| Confidence | Action         |
|------------|----------------|
| > 85%      | Auto Link      |
| 60–85%     | Manual Review  |
| < 60%      | Create New     |

---

## Sample Test Cases

Run the test suite:

```bash
pytest tests/ -v
```

| Test Case | Input | Expected |
|-----------|-------|----------|
| Exact email match | email=`sara.johnson@gmail.com` | email_match=true, confidence≥40 |
| Phone match | phone=`+91 9876543210` vs `+919876543210` | phone_match=true |
| Name fuzzy | name=`Sara J` vs `Sara Johnson` | name_similarity≥70 |
| Auto link | phone+name+instagram match | decision=`auto_link`, confidence>85 |
| Manual review | partial signals | decision=`manual_review` |
| Create new | no matching signals | decision=`create_new`, new author_id |

---

## Screenshots Placeholder

> Add screenshots of the following to `docs/screenshots/`:
>
> - Swagger UI at `/docs`
> - Airtable Authors table with sample data
> - n8n workflow canvas
> - Manual Review queue
> - Example API response in Postman/Insomnia

---

## Production Best Practices

### Security
- Store API keys in environment variables, never in code
- Use Airtable Personal Access Tokens with minimal required scopes
- Run containers as non-root user (configured in Dockerfile)
- Restrict CORS origins in production (`app/main.py`)

### Reliability
- Gemini client includes exponential backoff retry (3 attempts)
- Configurable timeouts prevent hung requests
- Health check endpoint for load balancer probes
- Structured logging for observability

### Scalability
- Stateless API design — scale horizontally with multiple uvicorn workers
- Airtable pagination handled for large author lists
- Docker Compose with health checks for orchestration

### Monitoring
- Log all identify requests with source channel and confidence
- Track manual review queue size in Airtable
- Monitor Gemini API latency and error rates

---

## Future Improvements

- [ ] Add Redis caching for frequently matched authors
- [ ] Implement webhook callbacks for async identity resolution
- [ ] Add Facebook/Twitter/LinkedIn channel support
- [ ] Build admin dashboard for manual review workflow
- [ ] Add rate limiting and API key authentication
- [ ] Implement audit log table for all identity link decisions
- [ ] Add batch identify endpoint for bulk imports
- [ ] ML-based name embedding model as Gemini fallback
- [ ] Prometheus metrics endpoint
- [ ] CI/CD pipeline with GitHub Actions

---

## License

MIT License — free to use and modify for your organization.
