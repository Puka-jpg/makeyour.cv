import asyncio
import json
import time
from typing import TypeVar

# drop-in client: traces each call to langfuse when LANGFUSE_* env is set
from langfuse.openai import AsyncOpenAI
from openai import APIConnectionError, APIStatusError, RateLimitError
from pydantic import BaseModel, ValidationError

from settings import LLMProvider, settings
from utils.logger import get_logger

logger = get_logger()

T = TypeVar("T", bound=BaseModel)


class LLMError(Exception):
    """The AI provider failed or returned unusable output."""


class _UnavailableError(Exception):
    def __init__(self, seconds: float, reason: str):
        super().__init__(reason)
        self.seconds = seconds


# provider model -> when it may be tried again, after it was limited or down
_resting: dict[str, float] = {}
# when the provider gives no retry-after; a skipped provider costs nothing
_DEFAULT_REST_SECONDS = 60.0


def _providers() -> list[LLMProvider]:
    first = LLMProvider(
        base_url=settings.LLM_BASE_URL,
        api_key=settings.LLM_API_KEY,
        model=settings.LLM_MODEL,
    )
    return [first, *settings.LLM_FALLBACKS]


def _rest_seconds(e: RateLimitError) -> float:
    try:
        return float(e.response.headers.get("retry-after", ""))
    except ValueError:
        return _DEFAULT_REST_SECONDS


async def complete_json(
    name: str,
    system_prompt: str,
    user_content: str,
    schema: type[T],
    reasoning_effort: str | None = None,
) -> T:
    """One JSON completion, from the first provider that is up and not limited."""
    for p in _providers():
        key = f"{p.base_url} {p.model}"
        if _resting.get(key, 0) > time.monotonic():
            continue
        try:
            return await _complete(
                p, name, system_prompt, user_content, schema, reasoning_effort
            )
        except _UnavailableError as e:
            _resting[key] = time.monotonic() + e.seconds
            logger.warning(
                "LLM provider unavailable, trying next",
                extra={
                    "llm_model": p.model,
                    "rest_seconds": e.seconds,
                    "error": str(e),
                },
            )
    raise LLMError("every AI provider is unavailable")


async def _complete(
    p: LLMProvider,
    name: str,
    system_prompt: str,
    user_content: str,
    schema: type[T],
    reasoning_effort: str | None,
) -> T:
    """Two attempts on bad output; a down or limited provider goes to the next one."""
    # two attempts must fit inside the frontend proxy's 90s limit
    client = AsyncOpenAI(
        base_url=p.base_url,
        api_key=p.api_key,
        timeout=settings.LLM_TIMEOUT_SECONDS,
        max_retries=0,
    )
    last_error = ""
    for attempt in range(2):
        try:
            # httpx timeout is per read, keep-alive bytes reset it, so cap the total
            response = await asyncio.wait_for(
                client.chat.completions.create(  # type: ignore[call-overload]
                    model=p.model,
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_content},
                    ],
                    response_format={"type": "json_object"},
                    max_tokens=settings.LLM_MAX_TOKENS,
                    **(
                        {"reasoning_effort": reasoning_effort}
                        if reasoning_effort
                        else {}
                    ),
                    name=name,  # langfuse trace name, not an openai field
                ),
                settings.LLM_TIMEOUT_SECONDS,
            )
            choice = response.choices[0]
            # "length" means the reasoning ate the budget, the json is cut off
            if choice.finish_reason == "length":
                logger.warning("LLM hit max_tokens", extra={"llm_call": name})
            content = choice.message.content or ""
            return schema.model_validate(json.loads(content))
        except RateLimitError as e:
            raise _UnavailableError(_rest_seconds(e), str(e)) from e
        except (APIConnectionError, APIStatusError, TimeoutError) as e:
            # timeouts, 5xx, a model taken down: same call elsewhere may work
            raise _UnavailableError(_DEFAULT_REST_SECONDS, repr(e)) from e
        except (json.JSONDecodeError, ValidationError) as e:
            last_error = f"bad output: {e}"
        except Exception as e:
            last_error = f"provider error: {e}"
        logger.warning(
            "LLM attempt failed", extra={"attempt": attempt + 1, "error": last_error}
        )
    raise LLMError(last_error)
