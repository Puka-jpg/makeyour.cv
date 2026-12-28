import httpx
import pytest
from openai import APITimeoutError, RateLimitError
from pydantic import BaseModel

import services.llm as llm
from settings import LLMProvider, settings


class Out(BaseModel):
    ok: bool


class _Fake:
    """AsyncOpenAI stand-in: the base urls in limited answer 429, others answer ok."""

    calls: list[str] = []

    def __init__(self, limited: set[str]):
        self.limited = limited

    def __call__(self, base_url: str, **_):
        self.base_url = base_url
        self.chat = self
        self.completions = self
        return self

    async def create(self, **_):
        _Fake.calls.append(self.base_url)
        if self.base_url in self.limited:
            res = httpx.Response(
                429, headers={"retry-after": "30"}, request=httpx.Request("POST", "x")
            )
            raise RateLimitError("limited", response=res, body=None)
        msg = type("M", (), {"content": '{"ok": true}'})
        return type(
            "R",
            (),
            {"choices": [type("C", (), {"message": msg, "finish_reason": "stop"})]},
        )


@pytest.fixture
def chain(monkeypatch):
    monkeypatch.setattr(settings, "LLM_BASE_URL", "http://first")
    monkeypatch.setattr(
        settings,
        "LLM_FALLBACKS",
        [LLMProvider(base_url="http://second", api_key="k", model="m")],
    )
    monkeypatch.setattr(llm, "_resting", {})
    _Fake.calls = []


@pytest.mark.anyio
async def test_rate_limited_provider_falls_to_the_next(chain, monkeypatch):
    monkeypatch.setattr(llm, "AsyncOpenAI", _Fake({"http://first"}))
    assert (await llm.complete_json("t", "s", "u", Out)).ok
    assert _Fake.calls == ["http://first", "http://second"]


@pytest.mark.anyio
async def test_resting_provider_is_skipped_until_retry_after(chain, monkeypatch):
    monkeypatch.setattr(llm, "AsyncOpenAI", _Fake({"http://first"}))
    await llm.complete_json("t", "s", "u", Out)
    await llm.complete_json("t", "s", "u", Out)
    # second call never knocks on the limited provider
    assert _Fake.calls == ["http://first", "http://second", "http://second"]


@pytest.mark.anyio
async def test_all_limited_is_an_llm_error(chain, monkeypatch):
    monkeypatch.setattr(llm, "AsyncOpenAI", _Fake({"http://first", "http://second"}))
    with pytest.raises(llm.LLMError):
        await llm.complete_json("t", "s", "u", Out)


@pytest.mark.anyio
async def test_timed_out_provider_falls_to_the_next(chain, monkeypatch):
    fake = _Fake(set())

    async def timeout(**_):
        _Fake.calls.append(fake.base_url)
        if fake.base_url == "http://first":
            raise APITimeoutError(request=httpx.Request("POST", "x"))
        return await _Fake.create(fake)

    fake.create = timeout  # type: ignore[method-assign]
    monkeypatch.setattr(llm, "AsyncOpenAI", fake)
    assert (await llm.complete_json("t", "s", "u", Out)).ok
    assert _Fake.calls == ["http://first", "http://second", "http://second"]
