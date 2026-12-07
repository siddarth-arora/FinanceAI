"""ChatGroq adapter: request shape, parsing, retries and error mapping, all offline with a fake chat."""

from types import SimpleNamespace

import pytest

from review import llm
from review.llm import ChatGroqJsonModel, ModelError, Usage

SCHEMA = {"type": "object", "additionalProperties": False, "required": ["ok"],
          "properties": {"ok": {"type": "boolean"}}}


class ApiError(Exception):
    def __init__(self, status_code=None, body=None):
        super().__init__("provider message that must never surface")
        self.status_code, self.body = status_code, body


def reply(parsed=None, parsing_error=None, finish="stop", tokens=(10, 5)):
    raw = SimpleNamespace(usage_metadata={"input_tokens": tokens[0], "output_tokens": tokens[1]},
                          response_metadata={"finish_reason": finish})
    return {"raw": raw, "parsed": parsed, "parsing_error": parsing_error}


class FakeChat:
    def __init__(self, outcomes):
        self.outcomes, self.params, self.structured, self.messages = list(outcomes), [], [], []

    def __call__(self, **params):  # make_chat
        self.params.append(params)
        return self

    def with_structured_output(self, schema, **kwargs):
        self.structured.append((schema, kwargs))
        return self

    def invoke(self, messages):
        self.messages.append(messages)
        outcome = self.outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


def run(fake, model="openai/gpt-oss-20b", stage="synthesis"):
    usage = Usage()
    result = ChatGroqJsonModel(fake, model=model).complete(stage, {"q": "x"}, SCHEMA, timeout=30, usage=usage)
    return result, usage


def test_success_sends_strict_schema_at_temperature_zero():
    fake = FakeChat([reply({"ok": True})])
    result, usage = run(fake)
    assert result == {"ok": True}
    params = fake.params[0]
    assert params["model"] == "openai/gpt-oss-20b" and params["temperature"] == 0 and params["max_retries"] == 0
    assert params["max_tokens"] == llm.STAGE_TOKENS["synthesis"] and params["reasoning_effort"] == "medium"
    schema, kwargs = fake.structured[0]
    assert kwargs == {"method": "json_schema", "strict": True, "include_raw": True}
    assert schema["title"] == "synthesis" and schema["properties"] == SCHEMA["properties"]
    system, human = fake.messages[0]
    assert system[0] == "system" and human == ("human", '{"q": "x"}')
    assert (usage.calls, usage.retries, usage.input_tokens, usage.output_tokens) == (1, 0, 10, 5)


def test_reasoning_effort_only_for_gpt_oss():
    fake = FakeChat([reply({"ok": True})])
    run(fake, model="qwen/qwen3.6-27b")
    assert "reasoning_effort" not in fake.params[0]


@pytest.mark.parametrize("first", [reply(None, parsing_error=ValueError("bad json")), reply("not a dict"),
                                   ApiError(400, {"error": {"code": "json_validate_failed"}}),
                                   ApiError(None)])
def test_one_retry_for_malformed_or_transient(first):
    fake = FakeChat([first, reply({"ok": True})])
    result, usage = run(fake)
    assert result == {"ok": True} and usage.calls == 2 and usage.retries == 1


def test_two_malformed_outputs_fail_as_invalid():
    fake = FakeChat([reply(None, ValueError("x")), reply(None, ValueError("x"))])
    with pytest.raises(ModelError, match="invalid_model_output"):
        run(fake)


@pytest.mark.parametrize("status, code", [(400, "request_rejected"), (401, "authentication_failed"),
                                          (403, "access_denied"), (404, "model_unavailable"),
                                          (429, "rate_limited")])
def test_refusals_are_final_and_carry_no_provider_text(status, code):
    fake = FakeChat([ApiError(status, {"error": {"message": "secret detail"}})])
    with pytest.raises(ModelError) as info:
        run(fake)
    assert str(info.value) == code and len(fake.messages) == 1


def test_truncated_output_is_incomplete():
    with pytest.raises(ModelError, match="incomplete_response"):
        run(FakeChat([reply({"ok": True}, finish="length")]))


def test_deadline_stops_before_calling():
    clock = iter([0.0, 100.0])
    model = ChatGroqJsonModel(FakeChat([]), clock=lambda: next(clock))
    with pytest.raises(ModelError, match="deadline_exceeded"):
        model.complete("synthesis", {}, SCHEMA, timeout=30, usage=Usage())


def test_missing_key_is_reported_without_a_request(monkeypatch, tmp_path):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.setattr(llm, "PROJECT_ROOT", tmp_path)
    with pytest.raises(ModelError, match="missing_groq_api_key"):
        ChatGroqJsonModel.from_environment()


def test_from_environment_builds_chatgroq(monkeypatch, tmp_path):
    monkeypatch.setattr(llm, "PROJECT_ROOT", tmp_path)
    monkeypatch.setenv("GROQ_API_KEY", " gsk-test ")
    monkeypatch.setenv("GROQ_MODEL", "qwen/qwen3.6-27b")
    model = ChatGroqJsonModel.from_environment()
    chat = model._make_chat(model=model.model, temperature=0, max_tokens=10, timeout=5, max_retries=0)
    assert model.model == "qwen/qwen3.6-27b" and type(chat).__name__ == "ChatGroq"
    assert chat.groq_api_key.get_secret_value() == "gsk-test" and "gsk-test" not in repr(model.__dict__)
