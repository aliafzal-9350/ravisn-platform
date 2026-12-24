# RAVISN Omnichannel Autonomous AI & Outreach Platform

![RAVISN Banner](https://img.shields.io/badge/RAVISN-Omnichannel%20Platform-0066FF?style=for-the-badge)
[![CI Status](https://github.com/aliafzal-9350/ravisn-platform/actions/workflows/ci.yml/badge.svg)](https://github.com/aliafzal-9350/ravisn-platform/actions/workflows/ci.yml)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16%20%2B%20pgvector-336791?style=flat-square&logo=postgresql)](docker-compose.yml)
[![Laravel](https://img.shields.io/badge/Laravel-11%20%28PHP%208.3%29-FF2D20?style=flat-square&logo=laravel)](apps/core)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.111%20%28Python%203.11%29-009688?style=flat-square&logo=fastapi)](apps/agent)
[![LangGraph](https://img.shields.io/badge/LangGraph-Multi--Agent-FF6F00?style=flat-square)](apps/agent/src/graph/graph.py)

---

## 🌟 Executive Overview

**RAVISN** is an enterprise-grade omnichannel autonomous AI agent and outreach CRM platform. Built with official Meta APIs, high-throughput outbound workers, LangGraph multi-agent cognitive architecture, hybrid pgvector RAG, Whisper voice note processing, and real-time human agent takeover.

---

## 🏗️ System Architecture

```text
                                 [ Meta Graph API v25.0 ]
                                             │
                   ┌─────────────────────────┴────────────────────────┐
                   │ (WhatsApp / Messenger / Instagram Webhooks)      │
                   ▼                                                  ▼
      ┌─────────────────────────┐                        ┌─────────────────────────┐
      │  apps/core (Laravel 11) │                        │ apps/core Outbound Hub  │
      │  - Fast ACK (<150ms)    │                        │ - 4 Parallel Workers    │
      │  - HMAC SHA-256 Auth    │                        │ - Up to 80 msg/s limit  │
      │  - Redis Stream Push    │                        │ - Rate-limit management │
      └────────────┬────────────┘                        └────────────▲────────────┘
                   │                                                  │
                   │ [Stream: inbound_ai_jobs]                        │ [Outbound API]
                   ▼                                                  │
      ┌───────────────────────────────────────────────────────────────┴────────────┐
      │ apps/agent (FastAPI + LangGraph)                                           │
      │                                                                            │
      │  [ Audio Ingestion ] ──▶ [ Intent Router ] ──▶ [ Human Takeover Filter ]   │
      │                                                         │                  │
      │  ┌──────────────────────────────────────────────────────┘                  │
      │  ▼                                                                         │
      │  [ Hybrid RAG (pgvector + FTS) ] ──▶ [ CRAG Quality Grading ]              │
      │                                               │                            │
      │  ┌────────────────────────────────────────────┘                            │
      │  ▼                                                                         │
      │  [ Guardrails Validator ] ──▶ [ Multi-AI Provider Cascade ]                │
      │                               (Groq -> Gemini -> xAI -> OpenAI)            │
      │                                               │                            │
      │  ┌────────────────────────────────────────────┘                            │
      │  ▼                                                                         │
      │  [ Lead Scoring Engine ] ──▶ [ Pub/Sub: crm_channel_updates ]              │
      └────────────────────────────────────────────────────────────────────────────┘
                                   │
                   ┌───────────────┴───────────────┐
                   ▼                               ▼
      ┌─────────────────────────┐     ┌─────────────────────────┐
      │ Laravel Reverb          │     │ PostgreSQL 16 + pgvector│
      │ - Real-time WebSocket   │     │ - 1536-dim HNSW Cosine  │
      │ - Inertia React UI CRM  │     │ - Unified Contacts/Logs │
      └─────────────────────────┘     └─────────────────────────┘
```

---

## 📏 Measured Results

No performance or AI-quality figure is published yet. Figures shown here earlier came from a script that only waited (no message was sent) and from three hand-written examples, so they were removed.

- What is checked automatically: [TESTING.md](TESTING.md)
- How AI quality is measured, and with which targets: [apps/agent/training/README.md](apps/agent/training/README.md)
- What is finished and what is open: [PROJECT_STATUS.md](PROJECT_STATUS.md)

---

## 🚀 Quick Start Guide

### 1. Prerequisites
- Docker & Docker Compose v2+
- Python 3.11+ / PHP 8.3 / Node.js 20+

### 2. Environment Setup
```bash
# Clone the repository
git clone https://github.com/your-org/ravisn-platform.git
cd ravisn-platform

# Docker Compose reads this one file
cp .env.example .env
```

Fill in `.env`: the database, `APP_KEY`, the three generated secrets, and one AI key. A free Gemini key from [Google AI Studio](https://aistudio.google.com/apikey) in `GEMINI_API_KEY` is enough for testing: it writes the answers, transcribes voice notes and indexes documents. Google may use content sent on the free plan, so use a paid key for real customers. The free plan is also small and often overloaded: see [AI_ARCHITECTURE.md](AI_ARCHITECTURE.md).

### 3. Launch Docker Topology
```bash
docker compose up -d --build
```

### 4. Run Migrations & Seed Data
```bash
docker compose exec core php artisan migrate --seed
```

### 5. Access the Platform
- **CRM Web UI:** [http://localhost:8000](http://localhost:8000)
- **FastAPI Documentation:** [http://localhost:8001/docs](http://localhost:8001/docs)
- **Meta Webhook URL:** `http://localhost:8000/webhooks/meta`

---

## 📚 Technical Documentation Index

- 📘 [**Architecture Deep Dive**](ARCHITECTURE.md): Complete component and data flow diagrams.
- 🔌 [**API Reference**](API.md): REST, Webhook, and WebSocket endpoints.
- 🗄️ [**Database & pgvector**](DATABASE.md): Schema models, migrations, and HNSW vector indexing.
- 🤖 [**AI & LangGraph Architecture**](AI_ARCHITECTURE.md): Cognitive graph nodes, cascade fallback, and scoring.
- 🧠 [**Hybrid RAG & Evaluation**](RAG.md): pgvector cosine distance, BM25, rank fusion, re-ranking and when the AI says it does not know.
- 📲 [**Meta Platform Integration**](META_INTEGRATION.md): WhatsApp, Messenger, and Instagram setups.
- 🔒 [**Security & Guardrails**](SECURITY.md): HMAC verification, token encryption, and safety guardrails.
- 🧪 [**Testing**](TESTING.md): Pest PHP, Pytest and the end-to-end test.
- 🚢 [**Deployment & Operations**](DEPLOYMENT.md): Production topology, Nginx, backups, and scaling.
- 🛠️ [**Troubleshooting**](TROUBLESHOOTING.md): Common error recovery and diagnostics.
- 📄 [**Licence**](LICENSE): RAVISN is open source under the MIT Licence.
- ⚖️ [**Third-party Licences**](THIRD_PARTY_LICENSES.md): Models and libraries used, with their licences.
- 📋 [**Project Status**](PROJECT_STATUS.md): What is built, tested and still open.
