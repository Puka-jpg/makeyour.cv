import asyncio
import time

import httpx
import pytest
from openai import APIStatusError, RateLimitError
from pydantic import BaseModel

import services.llm as llm
from settings import LLMProvider, settings


class Out(BaseModel):
    ok: bool


def _status(code: int, body: dict | None = None) -> APIStatusError:
    res = httpx.Response(
        code, headers={"retry-after": "30"}, request=httpx.Request("POST", "x")
    )
    cls = RateLimitError if code == 429 else APIStatusError
    return cls("err", response=res, body=body)


class _Fake:
    """AsyncOpenAI stand-in; each base url answers as its plan says, in order."""

    def __init__(self, plans: dict[str, list[str]]):
        self.plans = plans
        self.calls: list[str] = []

    def __call__(self, base_url: str, **_):
        fake = self

        class Client:
            class chat:  # noqa: N801
                class completions:  # noqa: N801
                    @staticmethod
                    async def create(**_):
                        fake.calls.append(base_url)
                        plan = fake.plans.get(base_url, ["ok"])
                        step = plan.pop(0) if len(plan) > 1 else plan[0]
                        return await fake.answer(step)

        return Client()

    async def answer(self, step: str):
        if step == "429":
            raise _status(429)
        if step == "500":
            raise _status(500)
        if step == "400":
            raise _status(400)
        if step == "401":
            raise _status(401)
        if step == "json400":
            raise _status(400, {"code": "json_validate_failed"})
        if step == "slow":
            await asyncio.sleep(5)
        content = "not json" if step == "bad" else '{"ok": true}'
        msg = type("M", (), {"content": content})
        choice = type("C", (), {"message": msg, "finish_reason": "stop"})
        return type("R", (), {"choices": [choice]})


@pytest.fixture
def chain(monkeypatch):
    def use(plans: dict[str, list[str]]) -> _Fake:
        fake = _Fake(plans)
        monkeypatch.setattr(llm, "AsyncOpenAI", fake)
        return fake

    monkeypatch.setattr(settings, "LLM_BASE_URL", "http://a")
    monkeypatch.setattr(
        settings,
        "LLM_FALLBACKS",
        [LLMProvider(base_url=f"http://{x}", api_key="k", model="m") for x in "bc"],
    )
    monkeypatch.setattr(llm, "_resting", {})
    return use


async def _ok() -> bool:
    return (await llm.complete_json("t", "s", "u", Out)).ok


@pytest.mark.anyio
async def test_rate_limited_provider_rests_until_retry_after(chain):
    fake = chain({"http://a": ["429"]})
    assert await _ok()
    assert await _ok()
    # second call never knocks on the limited provider
    assert fake.calls == ["http://a", "http://b", "http://b"]


@pytest.mark.anyio
async def test_down_provider_falls_to_the_next(chain):
    fake = chain({"http://a": ["500"]})
    assert await _ok()
    assert fake.calls == ["http://a", "http://b"]


@pytest.mark.anyio
async def test_bad_request_skips_without_resting_the_provider(chain):
    fake = chain({"http://a": ["400", "ok"]})
    assert await _ok()
    assert await _ok()
    # one odd request must not bench the provider for everyone
    assert fake.calls == ["http://a", "http://b", "http://a"]


@pytest.mark.anyio
async def test_bad_key_rests_the_provider(chain):
    fake = chain({"http://a": ["401", "ok"]})
    assert await _ok()
    assert await _ok()
    assert fake.calls == ["http://a", "http://b", "http://b"]


@pytest.mark.anyio
async def test_bad_output_twice_tries_the_next_provider(chain):
    fake = chain({"http://a": ["bad"]})
    assert await _ok()
    assert fake.calls == ["http://a", "http://a", "http://b"]
    assert "http://a m" not in " ".join(llm._resting)


@pytest.mark.anyio
async def test_groq_json_400_is_bad_output_and_retried(chain):
    fake = chain({"http://a": ["json400", "ok"]})
    assert await _ok()
    assert fake.calls == ["http://a", "http://a"]


@pytest.mark.anyio
async def test_slow_chain_stops_at_the_total_deadline(chain, monkeypatch):
    monkeypatch.setattr(settings, "LLM_TIMEOUT_SECONDS", 0.2)
    monkeypatch.setattr(settings, "LLM_TOTAL_SECONDS", 0.5)
    chain({u: ["slow"] for u in ("http://a", "http://b", "http://c")})
    start = time.monotonic()
    with pytest.raises(llm.LLMError):
        await _ok()
    assert time.monotonic() - start < 0.7
    # c was cut short by the deadline, it did not time out on its own
    assert "http://c m" not in llm._resting


@pytest.mark.anyio
async def test_all_limited_is_an_llm_error(chain):
    chain({u: ["429"] for u in ("http://a", "http://b", "http://c")})
    with pytest.raises(llm.LLMError):
        await _ok()
