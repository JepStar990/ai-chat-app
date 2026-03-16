# Mnemo AI

A memory-aware AI chat application powered by DeepSeek. Mnemo remembers users across conversations using a semantic vector memory system — building a persistent profile that makes every interaction more personal and useful.

---

## Architecture

```
Streamlit UI → FastAPI backend → Memory layer (ChromaDB + SQLite) → DeepSeek API
```

**Four clean layers, nothing else.**

| Layer | Tech | Purpose |
|-------|------|---------|
| Frontend | Streamlit | Chat UI, login, mode toggle |
| Backend | FastAPI | Auth, chat routing, memory orchestration |
| Memory | ChromaDB + SQLite | Semantic vector search + user profiles |
| AI | DeepSeek API | Chat and reasoning model |

---

## Features

- **Email OTP login** — no passwords, no OAuth complexity
- **Persistent semantic memory** — remembers facts, topics, preferences across sessions
- **Profile extraction** — automatically builds a user profile from conversations
- **Reasoning mode** — toggle between `deepseek-chat` and `deepseek-reasoner`
- **Near-zero cost** — runs on free tiers, ~$2–10/month in API costs

---

## Quick Start (Local)

### 1. Clone and configure

```bash
git clone https://github.com/yourname/mnemo-ai.git
cd mnemo-ai

cp .env.example .env
# Edit .env with your credentials
```

### 2. Run with Docker Compose

```bash
docker compose up --build
```

- Frontend: http://localhost:8501  
- Backend API: http://localhost:8000  
- API docs: http://localhost:8000/docs

### 3. Run without Docker

**Backend:**
```bash
cd ai-chat-app
pip install -r backend/requirements.txt
uvicorn backend.main:app --reload --port 8000
```

**Frontend (separate terminal):**
```bash
pip install -r frontend/requirements.txt
BACKEND_URL=http://localhost:8000 streamlit run frontend/app.py
```

---

## Environment Variables

| Variable | Required | Description |
|----------|----------|-------------|
| `DEEPSEEK_API_KEY` | ✅ | From [platform.deepseek.com](https://platform.deepseek.com) |
| `SECRET_KEY` | ✅ | Random 32+ char string for JWT signing |
| `SMTP_HOST` | ✅ | SMTP server (e.g. `smtp.gmail.com`) |
| `SMTP_PORT` | ✅ | Usually `587` |
| `SMTP_USER` | ✅ | Your email address |
| `SMTP_PASSWORD` | ✅ | App password (not your login password) |
| `FROM_EMAIL` | ✅ | Sender address (can equal `SMTP_USER`) |
| `BACKEND_URL` | ✅ (frontend) | URL of backend API |
| `SQLITE_DB_PATH` | ❌ | Default: `./data/app.db` |
| `CHROMA_DB_PATH` | ❌ | Default: `./data/chroma` |

### Gmail Setup

1. Enable 2FA on your Google account  
2. Go to [myaccount.google.com/apppasswords](https://myaccount.google.com/apppasswords)  
3. Create an App Password for "Mail"  
4. Use that password as `SMTP_PASSWORD`

---

## Deployment

### Backend → Railway

1. Push this repo to GitHub
2. Create new project at [railway.app](https://railway.app)
3. Connect your GitHub repo
4. Railway auto-detects `railway.toml` and builds with `Dockerfile.backend`
5. Add environment variables in Railway dashboard
6. Add a persistent volume mounted at `/app/data`
7. Note your Railway URL: `https://your-app.railway.app`

### Frontend → Streamlit Cloud

1. Go to [share.streamlit.io](https://share.streamlit.io)
2. Connect GitHub repo
3. Set **Main file path**: `frontend/app.py`
4. Add secrets in Streamlit Cloud dashboard:
   ```toml
   BACKEND_URL = "https://your-app.railway.app"
   ```

---

## Memory System

### How memory works

Every conversation turn is processed by a lightweight DeepSeek extraction call that:
1. Identifies stable user facts (profession, preferences, interests)
2. Extracts key topics discussed
3. Stores facts in SQLite profile table
4. Stores topics as vector embeddings in ChromaDB

When a new message arrives:
1. The query is embedded with `all-MiniLM-L6-v2`
2. Top 4 semantically similar memories are retrieved
3. User profile facts are injected into the system prompt
4. DeepSeek generates a personalized response

Every 20 messages, a full conversation summary is generated and stored as a semantic memory chunk.

### Memory types

| Type | Storage | Example |
|------|---------|---------|
| Profile facts | SQLite | `profession: data engineer` |
| Episodic memory | ChromaDB | `Discussed building ML pipelines` |
| Semantic summaries | ChromaDB | `User is building a Streamlit AI app and asked about Azure networking` |

---

## API Reference

Base URL: `http://localhost:8000/api/v1`

Full interactive docs at `/docs`.

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/auth/request-otp` | Send OTP to email |
| `POST` | `/auth/verify-otp` | Verify OTP, get JWT |
| `GET` | `/auth/me` | Get current user |
| `POST` | `/chat/message` | Send a message |
| `GET` | `/chat/history` | Get conversation history |
| `GET` | `/chat/memory` | Get memory snapshot |
| `DELETE` | `/chat/memory` | Clear all memory and history |

---

## Project Structure

```
ai-chat-app/
├── frontend/
│   ├── app.py                    # Streamlit entry point
│   ├── styles.css                # Global dark theme styles
│   ├── requirements.txt
│   └── components/
│       ├── chat_ui.py            # Chat interface + sidebar
│       └── login_ui.py           # Email OTP login flow
│
├── backend/
│   ├── main.py                   # FastAPI app + lifespan
│   ├── config.py                 # Settings from env
│   ├── requirements.txt
│   ├── routes/
│   │   ├── auth.py               # OTP + JWT endpoints
│   │   └── chat.py               # Chat + memory endpoints
│   ├── services/
│   │   ├── auth_service.py       # OTP generation, JWT, SMTP
│   │   ├── deepseek_client.py    # DeepSeek API wrapper
│   │   ├── memory_manager.py     # Profile + vector memory ops
│   │   └── rag_pipeline.py       # Full chat pipeline
│   ├── database/
│   │   ├── sqlite.py             # Connection + schema init
│   │   └── models.py             # Pydantic models
│   └── memory/
│       ├── chroma_store.py       # ChromaDB operations
│       └── embeddings.py         # Sentence-transformer + cache
│
├── .streamlit/
│   └── config.toml               # Streamlit theme config
├── docker-compose.yml
├── Dockerfile.backend
├── railway.toml
├── .env.example
└── .gitignore
```

---

## Security Notes

- JWTs are signed with `SECRET_KEY` — keep it secret, keep it long
- OTPs expire after 10 minutes and are single-use
- OTP tokens are bcrypt-hashed in the database
- All memory queries are filtered by `user_id` — no cross-user data leakage
- Rate limiting is applied at the API layer via `slowapi`
- In production, set `allow_origins` in CORS to your Streamlit URL only

---

## Cost Estimate

| Service | Cost |
|---------|------|
| DeepSeek API | ~$2–10/month (light use) |
| Railway (backend) | Free tier (500hr/month) |
| Streamlit Cloud | Free |
| SQLite + ChromaDB | Free (local/volume) |
| **Total** | **$0–10/month** |

---

## License

MIT
