# Testing & Quality Assurance Guide — RAVISN Platform

## 1. Automated Test Suites

| Part | Framework | Folder |
| :--- | :--- | :--- |
| Laravel core | Pest | `apps/core/tests/` |
| Agent | Pytest | `apps/agent/tests/` |

Both run on every pull request (`.github/workflows/ci.yml`) with a real PostgreSQL and Redis. The current result is on the pull request, not in this file. No test calls Meta or an AI provider.

---

## 2. Running Laravel Core Tests

```bash
# Execute entire Pest test suite in Docker
docker compose exec core php artisan test

# Execute specific test files
docker compose exec core php artisan test tests/Feature/WhatsAppWebhookTest.php
docker compose exec core php artisan test tests/Feature/InboxSessionAndNotificationTest.php
docker compose exec core php artisan test tests/Feature/RavisnAiAutomationTest.php
```

---

## 3. Running FastAPI Agent Tests

```bash
# Execute Pytest suite in Docker
docker compose exec agent pytest tests/ -v

# Tests about the database are skipped unless you name one (they use a throwaway schema)
docker compose exec -e TEST_DATABASE_URL=postgresql+asyncpg://user:password@postgres:5432/ravisn_db agent pytest tests/ -v
```

---

### AI actions, end to end

`tests/test_actions_e2e.py` runs one whole conversation (booking, order, follow-up, handover) through the real graph, Laravel and database. The model's choices and Meta are scripted. It is skipped unless you point it at a running Laravel and a **disposable** database:

```bash
CORE_E2E=1 CORE_INTERNAL_URL=http://127.0.0.1:8099 INTERNAL_API_TOKEN=<AGENT_INTERNAL_TOKEN> \
DATABASE_ASYNC_URL=postgresql+asyncpg://user:password@127.0.0.1:5432/disposable_db \
pytest tests/test_actions_e2e.py -s
```

---

## 4. AI quality

Tests check that the code does what it should; they say nothing about how good the answers are. That is measured on real, labelled customer messages: see [apps/agent/training/README.md](apps/agent/training/README.md).
