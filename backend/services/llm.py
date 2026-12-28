import json
from typing import TypeVar

# drop-in client: traces each call to langfuse when LANGFUSE_* env is set
from langfuse.openai import AsyncOpenAI
from pydantic import BaseModel, ValidationError

from settings import settings
from utils.logger import get_logger

logger = get_logger()

T = TypeVar("T", bound=BaseModel)


class LLMError(Exception):
    """The AI provider failed or returned unusable output."""


async def complete_json(
    name: str,
    system_prompt: str,
    user_content: str,
    schema: type[T],
    reasoning_effort: str | None = None,
) -> T:
    """One JSON completion validated against schema, retried once on bad output."""
    # two attempts must fit inside the frontend proxy's 90s limit
    client = AsyncOpenAI(
        base_url=settings.LLM_BASE_URL,
        api_key=settings.LLM_API_KEY,
        timeout=settings.LLM_TIMEOUT_SECONDS,
        max_retries=0,
    )
    last_error = ""
    for attempt in range(2):
        try:
            response = await client.chat.completions.create(  # type: ignore[call-overload]
                model=settings.LLM_MODEL,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_content},
                ],
                response_format={"type": "json_object"},
                max_tokens=settings.LLM_MAX_TOKENS,
                **({"reasoning_effort": reasoning_effort} if reasoning_effort else {}),
                name=name,  # langfuse trace name, not an openai field
            )
            choice = response.choices[0]
            # "length" means the reasoning ate the budget, the json is cut off
            if choice.finish_reason == "length":
                logger.warning("LLM hit max_tokens", extra={"llm_call": name})
            content = choice.message.content or ""
            return schema.model_validate(json.loads(content))
        except (json.JSONDecodeError, ValidationError) as e:
            last_error = f"bad output: {e}"
        except Exception as e:
            last_error = f"provider error: {e}"
        logger.warning(
            "LLM attempt failed", extra={"attempt": attempt + 1, "error": last_error}
        )
    raise LLMError(last_error)
