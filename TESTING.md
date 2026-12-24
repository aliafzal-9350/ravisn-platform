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

Outside Docker, install `ffmpeg` first; the voice note tests need it.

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

### Crashes and load

The normal suite kills workers at random while 100 messages are answered. The full test uses 1,000 messages and takes about 20 seconds. Only the AI and Meta are stand-ins:

```bash
TEST_DATABASE_URL=postgresql+asyncpg://user:password@127.0.0.1:5432/ravisn_db python -m loadtest.crash --messages 1000
```

`loadtest/webhooks.py` sends 200 signed WhatsApp deliveries a second and passes if none is refused and 95% are answered within 150 ms. Its number is only valid on a server like the real one, with cached configuration (DEPLOYMENT.md, step 3). See the top of the file for the command.

---

## 4. AI quality

Tests check that the code does what it should; they say nothing about how good the answers are. That is measured on real, labelled customer messages: see [apps/agent/training/README.md](apps/agent/training/README.md). Our own intent model was measured on public messages: [MODEL_CARD.md](apps/agent/training/MODEL_CARD.md).
