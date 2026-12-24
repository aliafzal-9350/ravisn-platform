"""Intent, frustration, privacy and the last check on a reply."""
import json

import pytest

from src.config import settings
from src.graph.nodes.response_generator_node import finish_reply, response_generator_node
from src.graph.nodes.router_node import router_node
from src.services import intent_classifier, intent_model, language
from src.services.intent_classifier import classify
from src.services.intent_model import Prediction
from src.services.llm_factory import LLMFactory
from src.services.pii import Redactor


@pytest.fixture
def models(monkeypatch):
    """Scripted local and hosted models."""
    answers = {"local": None, "own": None, "hosted": None}

    def answering(name):
        async def model(_text):
            return answers[name] and intent_classifier.Classification(*answers[name], source=name)
        return model

    monkeypatch.setattr(intent_classifier, "_local", answering("local"))
    monkeypatch.setattr(intent_classifier.intent_model, "predict", lambda _text: answers["own"])
    monkeypatch.setattr(intent_classifier, "_hosted", answering("hosted"))
    return answers


@pytest.mark.parametrize("text", [
    "mujhe agent se baat karni hai", "manager se baat karwao", "kisi insaan se baat karwa dein", "I want to talk to a human",
])
async def test_asking_for_a_person_needs_no_model(models, text):
    models["local"] = ("faq_inquiry", 0.0)
    assert (await classify(text)).intent == "human_escalation"


async def test_the_teams_model_is_asked_before_a_hosted_one(models):
    models.update(local=("order_support", 0.4), hosted=("product_sales", 0.1))
    result = await classify("parcel?")
    assert (result.intent, result.source) == ("order_support", "local")
    models["local"] = None
    assert (await classify("parcel?")).source == "hosted"


async def test_our_own_model_decides_only_when_it_is_sure(models):
    models.update(own=Prediction("order_support", 0.9, 0.4), hosted=("product_sales", 0.1))
    result = await classify("parcel?")
    assert (result.intent, result.frustration, result.source) == ("order_support", 0.4, "own:intent-model")
    models["own"] = Prediction("order_support", 0.4, 0.4)
    assert (await classify("parcel?")).source == "hosted"
    models["hosted"] = None
    assert (await classify("parcel?")).source == "rules:keywords"


async def test_our_own_model_can_be_switched_off(models, monkeypatch):
    monkeypatch.setattr(settings, "INTENT_OWN_MODEL", False)
    models.update(own=Prediction("order_support", 0.9, 0.4), hosted=("product_sales", 0.1))
    assert (await classify("parcel?")).source == "hosted"


@pytest.mark.parametrize("text, understood", [("parcel kahan hai?", True), ("Où est mon colis ?", True), ("میرا آرڈر کہاں ہے", False), ("mera آرڈر کہاں ہے", False), ("??", False), ("👍", False)])
def test_our_own_model_only_reads_latin_letters(text, understood):
    assert intent_model.understands(text) is understood


@pytest.mark.parametrize("text, intent", [
    ("mera parcel abhi tak nahi aaya, order kab milega?", "order_support"), ("where is my refund", "order_support"),
    ("kal ka appointment book karna hai", "appointment_booking"), ("what payment methods do you accept?", "faq_inquiry"),
])
def test_the_shipped_model_file_works(text, intent):
    prediction = intent_model.predict(text)
    assert prediction.intent == intent and 0 <= prediction.frustration < settings.FRUSTRATION_THRESHOLD


def test_a_missing_model_file_is_no_error(monkeypatch, tmp_path):
    monkeypatch.setattr(intent_model, "MODEL_FOLDER", tmp_path)
    monkeypatch.setattr(intent_model, "_model", None)
    monkeypatch.setattr(intent_model, "_failed", False)
    assert intent_model.predict("parcel kahan hai?") is None


@pytest.mark.parametrize("text, intent", [
    ("kurta ki price kya hai", "product_sales"), ("mera order kahan hai", "order_support"),
    ("kal ka appointment chahiye", "appointment_booking"), ("salam", "faq_inquiry"),
])
async def test_without_any_model_keywords_decide(models, text, intent):
    result = await classify(text)
    assert (result.intent, result.source) == (intent, "rules:keywords")


@pytest.mark.parametrize("raw, parsed", [
    ('{"intent": "product_sales", "frustration": 0.2}', ("product_sales", 0.2)),
    ('Sure: {"intent": "order_support", "frustration": 1}', ("order_support", 1.0)),
    ('{"intent": "weather", "frustration": 0.2}', None), ('{"intent": "product_sales", "frustration": 7}', None),
    ("product_sales", None), ("", None), ('{"intent": ["x"], "frustration": 0}', None),
])
def test_only_a_usable_model_answer_counts(raw, parsed):
    assert intent_classifier.intent_prompt.parse(raw) == parsed


@pytest.mark.parametrize("frustration, setting, escalated", [(0.8, None, False), (0.9, None, True), (0.8, 0.75, True), (0.5, 0.1, False)])
async def test_a_customer_above_the_threshold_gets_a_person(models, frustration, setting, escalated):
    models["local"] = ("order_support", frustration)
    state = await router_node({"raw_content": "teesri dafa likh raha hoon", "telemetry": {}, "ai_config": {"frustration_threshold": setting} if setting else {}})
    assert (state["intent"] == "human_escalation") is escalated
    if escalated:
        assert state["telemetry"]["intent_before_escalation"] == "order_support"


@pytest.mark.parametrize("private", ["0300-1234567", "+92 300 1234567", "923001234567", "sana.k@example.com", "61101-1234567-1", "+44 20 7946 0958"])
def test_contact_details_are_masked_and_restored(private):
    redactor = Redactor()
    masked = redactor.mask([{"role": "user", "content": f"Mera number {private} hai, 2 kurta Rs 5000"}])
    assert private not in json.dumps(masked) and "Rs 5000" in masked[0]["content"]
    assert redactor.unmask(masked[0]["content"]) == f"Mera number {private} hai, 2 kurta Rs 5000"


@pytest.mark.parametrize("text, expected", [
    ("Do you deliver on Sunday?", "english"), ("aap ki delivery kab hoti hai?", "roman_urdu"), ("آپ کب کھلتے ہیں؟", "urdu"), ("ok", "english"),
    ("aur agar size chota nikla to wapis ho jayega?", "roman_urdu"), ("2 blue kurta chahiye please", "roman_urdu"), ("I want to order", "english"),
])
def test_the_customers_language_is_recognised(text, expected):
    assert language.detect(text) == expected


async def generate(text, monkeypatch, config=None, **telemetry):
    async def model(**kwargs):
        generate.prompt = kwargs["system_prompt"]
        return {"content": "From the model", "model": "m", "prompt_tokens": 1, "completion_tokens": 1, "latency_ms": 1}

    monkeypatch.setattr(LLMFactory, "generate_response", model)
    return await response_generator_node({"raw_content": text, "telemetry": telemetry, "ai_config": config or {}, "final_response": "", "rag_context": ""})


async def test_a_question_without_evidence_is_not_guessed_at(monkeypatch):
    state = await generate("Do you ship to Canada?", monkeypatch, crag_quality="LOW")
    assert "don't have verified information" in state["final_response"] and state["telemetry"]["abstained"]


@pytest.mark.parametrize("text, config", [("Hello", {}), ("Do you ship to Canada?", {"system_prompt": "We ship to Canada."})])
async def test_greetings_and_the_clients_own_instructions_still_reach_the_model(monkeypatch, text, config):
    state = await generate(text, monkeypatch, config, crag_quality="LOW")
    assert state["final_response"] == "From the model"
    assert "Never guess" in generate.prompt


def test_a_reply_about_a_prohibited_topic_is_not_sent():
    state = finish_reply({"raw_content": "who should I vote for", "telemetry": {}, "ai_config": {"prohibited_topics": "Politics, religion"}}, "In politics I prefer")
    assert "prefer" not in state["final_response"] and state["telemetry"]["prohibited_topic"] == "Politics"


async def test_the_local_model_is_off_until_its_address_is_set(monkeypatch):
    monkeypatch.setattr(settings, "INTENT_MODEL_URL", "")
    assert await intent_classifier._local("hi") is None
