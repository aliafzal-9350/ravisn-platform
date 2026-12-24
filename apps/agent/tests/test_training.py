"""The evaluation must not flatter the AI: its scores and its data checks."""
import copy
import math

import pytest

from src.services import intent_prompt
from src.services.intent_classifier import Classification
from training import evaluate_answers, evaluate_intents, evaluate_retrieval
from training.dataset import check
from training.metrics import cohens_kappa, macro_f1, percentile, ranking, recall


def message(number, **changes):
    label = {"intent": "faq_inquiry", "needs_person": False}
    return {"text": f"message {number}", "conversation_id": f"c{number}", "language": "english", "frustration": 0.1,
            **label, "labels": [label, dict(label)], **changes}


def test_macro_f1_counts_every_class_the_same():
    scores = macro_f1(["a", "a", "a", "b"], ["a", "a", "b", "b"], ["a", "b"])

    assert scores["a"] == pytest.approx(0.8)
    assert scores["b"] == pytest.approx(2 / 3)
    assert scores["macro"] == pytest.approx((0.8 + 2 / 3) / 2)


def test_other_scores_match_values_worked_out_by_hand():
    assert recall([True, True, False], [True, False, True]) == 0.5
    assert math.isnan(recall([False], [True]))
    # Agreement 0.7, by chance 0.5.
    first = ["y"] * 25 + ["n"] * 25
    second = ["y"] * 20 + ["n"] * 5 + ["y"] * 10 + ["n"] * 15
    assert cohens_kappa(first, second) == pytest.approx(0.4)
    assert percentile([5, 1, 3], 0.5) == 3

    scores = ranking([False, True, False, True], total_relevant=2)
    assert scores["precision"] == pytest.approx(1 / 3)
    assert scores["recall"] == 0.5
    assert scores["mrr"] == 0.5
    assert scores["ndcg"] == pytest.approx((1 / math.log2(3)) / (1 + 1 / math.log2(3)))


def test_clean_data_is_accepted_and_targets_are_warnings():
    report = check({"train": [message(1)], "validation": [message(2)], "test": [message(3)]})

    assert report["errors"] == []
    assert any("300" in warning for warning in report["warnings"])


@pytest.mark.parametrize("changes, problem", [
    ({"text": "Message  1!"}, "the same message is in test and train"),
    ({"conversation_id": "c1"}, "the same conversation is in test and train"),
    ({"text": "call me on 0300 1234567"}, "phone number"),
    ({"synthetic": True}, "synthetic"),
    ({"labels": []}, "two annotators"),
    ({"intent": "complaint"}, "unknown intent"),
    ({"frustration": 7}, "frustration"),
])
def test_data_that_would_give_a_false_result_is_refused(changes, problem):
    report = check({"train": [message(1)], "validation": [message(2)], "test": [message(3, **changes)]})

    assert any(problem in error for error in report["errors"]), report["errors"]


async def test_a_model_that_does_not_answer_is_counted_as_wrong():
    rows = [message(1, needs_person=True), message(2)]

    async def classifier(text):
        return Classification("faq_inquiry", 0.0, "test") if text == "message 2" else None

    result = await evaluate_intents.measure(classifier, rows)

    assert result["no_answer"] == 1
    assert result["f1"]["faq_inquiry"] == pytest.approx(0.667)
    assert result["escalation_recall"] == 0


async def test_keyword_rules_are_measured_without_calling_a_model(monkeypatch):
    monkeypatch.setattr(evaluate_intents.settings, "GROQ_API_KEY", "key")

    assert (await evaluate_intents._keywords("what is the price")).source == "rules:keywords"


def test_a_passage_is_correct_when_it_holds_a_marked_phrase():
    items = [{"content": "Delivery takes\n3 to 5 days."}, {"content": "Open from 10 AM."}]

    scores = evaluate_retrieval.judge(items, ["takes 3 to 5 DAYS"])

    assert scores["precision"] == pytest.approx(1 / 3)
    assert scores["recall"] == scores["mrr"] == scores["ndcg"] == 1


async def test_answers_keep_each_passage_whole(monkeypatch):
    async def search(state):
        state["rag_context"] = "- First passage\nwith two lines\n- Second"
        state["telemetry"]["crag_quality"] = "HIGH"
        return state

    async def write(state):
        state["final_response"] = "ok"
        return state

    monkeypatch.setattr(evaluate_answers, "rag_retriever_node", search)
    monkeypatch.setattr(evaluate_answers, "response_generator_node", write)

    assert (await evaluate_answers.answer("q", "1"))["contexts"] == ["First passage\nwith two lines", "Second"]


def test_the_model_learns_only_the_answer():
    from training.train_lora import encode

    class Tokenizer:
        eos_token = "$"

        def apply_chat_template(self, messages, tokenize, add_generation_prompt):
            assert messages[0]["content"] == intent_prompt.SYSTEM_PROMPT
            return messages[1]["content"]

        def __call__(self, text, add_special_tokens):
            return {"input_ids": [ord(c) for c in text]}

    row = copy.deepcopy(message(1))
    example = encode(Tokenizer(), row)
    learned = "".join(chr(i) for i in example["labels"] if i != -100)

    assert learned == intent_prompt.answer("faq_inquiry", 0.1) + "$"
    assert len(example["labels"]) == len(example["input_ids"])
    assert encode(Tokenizer(), row, max_length=5) is None
