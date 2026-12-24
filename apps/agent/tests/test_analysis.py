"""Topics, open questions and reply scores: only what the model may claim gets through."""
import json

import pytest
from fastapi.testclient import TestClient

from src.config import settings
from src.main import app
from src.services.llm_factory import LLMFactory


@pytest.fixture
def ask(monkeypatch):
    """Posts to an analysis endpoint while the model gives a scripted answer."""
    monkeypatch.setattr(settings, "INTERNAL_API_TOKEN", "secret")
    asked = []

    def post(path, body, answer, token="secret"):
        async def complete(messages, **_options):
            asked.append(messages)
            return None if answer is None else {"content": answer if isinstance(answer, str) else json.dumps(answer), "model": "test"}
        monkeypatch.setattr(LLMFactory, "complete", complete)
        return TestClient(app).post(f"/api/v1/analysis/{path}", json=body, headers={"X-Internal-Token": token})
    post.asked = asked
    return post


CHATS = {"chats": [{"id": "a", "text": "price?"}, {"id": "b", "text": "parcel kahan hai"}]}


def test_every_chat_is_counted_once_and_unknown_numbers_are_dropped(ask):
    answer = {"topics": [{"name": "Prices", "summary": "s", "chats": [1, 1, 9, "2"]}, {"name": "Delivery", "summary": "s", "chats": [2, 1]}, {"name": "Empty", "chats": []}, "x"]}
    assert [(t["name"], t["ids"]) for t in ask("topics", CHATS, answer).json()["topics"]] == [("Prices", ["a"]), ("Delivery", ["b"])]


def test_an_answer_is_only_drafted_from_what_staff_said(ask):
    body = {"questions": [{"id": "a", "text": "Sunday open?"}, {"id": "b", "text": "COD?", "staff_reply": "Yes, all over Pakistan"}]}
    answer = {"groups": [{"question": "Are you open on Sunday?", "answer": "Yes, 9 to 5", "questions": [1]}, {"question": "Is there COD?", "answer": "Yes", "questions": [2]}]}
    groups = ask("questions", body, answer).json()["groups"]
    assert [g["answer"] for g in groups] == [None, "Yes"]


@pytest.mark.parametrize("change", [{"accuracy": 6}, {"tone": "good"}, {"tone": True}, {"reply": 7}, {"helpfulness": None}])
def test_impossible_scores_are_dropped(ask, change):
    review = {"reply": 1, "accuracy": 5, "helpfulness": 4, "tone": 5, "problem": None}
    body = {"replies": [{"id": "m", "conversation": "hi", "reply": "hello"}]}
    assert ask("quality", body, {"reviews": [review]}).json()["reviews"] == [{"id": "m", "accuracy": 5, "helpfulness": 4, "tone": 5, "problem": None}]
    assert ask("quality", body, {"reviews": [{**review, **change}]}).json()["reviews"] == []


@pytest.mark.parametrize("answer, status", [(None, 503), ("sorry", 502), ("{}", 502), ('{"topics": 3}', 502)])
def test_no_usable_answer_is_an_error(ask, answer, status):
    assert ask("topics", CHATS, answer).status_code == status


def test_only_laravel_may_ask(ask):
    assert ask("topics", CHATS, {"topics": []}, token="wrong").status_code in (401, 403)
    assert ask.asked == []
