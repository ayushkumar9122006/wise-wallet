"""
Language model providers.

To add one, subclass ``LLMProvider`` and set AI_PROVIDER to its dotted path. A
provider only talks to its API: tool execution and validation stay with the caller.
"""
import logging
from abc import ABC, abstractmethod
from collections.abc import Callable

from django.conf import settings
from django.utils.module_loading import import_string

from .schemas import REPLY_SCHEMA, Reply
from .tools import Tool

logger = logging.getLogger(__name__)


class ProviderError(Exception):
    """The provider could not give a usable answer. The caller falls back to computed answers."""


class LLMProvider(ABC):
    name: str

    @abstractmethod
    def answer(self, *, system: str, history: list[dict], question: str, tools: list[Tool],
               execute: Callable[[str, dict], tuple[str, bool]]) -> Reply:
        """
        ``history`` is ``[{'role': 'user' | 'assistant', 'content': str}]``.
        ``execute(tool name, arguments)`` returns ``(result for the model, is_error)``.
        """


class AnthropicProvider(LLMProvider):
    name = 'Claude (Anthropic)'
    MAX_ROUNDS = 6
    MAX_TOKENS = 8000
    # Models that can hand a declined request to another model on the server
    WITH_FALLBACK = ('claude-opus-5', 'claude-sonnet-5-5', 'claude-sonnet-5-6', 'claude-fable-5')

    def __init__(self):
        import anthropic
        self.sdk = anthropic
        self.client = anthropic.Anthropic(api_key=settings.AI_API_KEY, timeout=45, max_retries=1)

    def answer(self, *, system, history, question, tools, execute):
        messages = [*history, {'role': 'user', 'content': question}]
        for _ in range(self.MAX_ROUNDS):
            response = self._send(system, messages, tools)
            if response.stop_reason == 'end_turn':
                text = next((b.text for b in reversed(response.content) if b.type == 'text'), '')
                try:
                    return Reply.model_validate_json(text)
                except ValueError as error:
                    raise ProviderError('The reply did not match the schema.') from error
            if response.stop_reason != 'tool_use':
                # max_tokens, refusal, schema_enforcement_failed: nothing usable
                raise ProviderError(f'The model stopped with {response.stop_reason}.')
            # The content goes back unchanged: it includes reasoning blocks the API checks
            messages.append({'role': 'assistant', 'content': response.content})
            results = []
            for block in response.content:
                if block.type == 'tool_use':
                    content, is_error = execute(block.name, block.input)
                    results.append({'type': 'tool_result', 'tool_use_id': block.id, 'content': content,
                                    'is_error': is_error})
            messages.append({'role': 'user', 'content': results})
        raise ProviderError('The model asked for too many lookups.')

    def _send(self, system, messages, tools):
        options = {}
        if settings.AI_MODEL.startswith(self.WITH_FALLBACK):
            options = {'betas': ['server-side-fallback-2026-07-01'], 'fallbacks': 'default'}
        try:
            return self.client.beta.messages.create(
                model=settings.AI_MODEL, max_tokens=self.MAX_TOKENS, messages=messages,
                system=[{'type': 'text', 'text': system, 'cache_control': {'type': 'ephemeral'}}],
                tools=[{'name': t.name, 'description': t.description, 'input_schema': t.schema, 'strict': True}
                       for t in tools],
                output_config={'effort': settings.AI_EFFORT,
                               'format': {'type': 'json_schema', 'schema': REPLY_SCHEMA}},
                **options,
            )
        except self.sdk.AuthenticationError as error:
            logger.error('The AI provider rejected AI_API_KEY.')
            raise ProviderError('Authentication failed.') from error
        except self.sdk.RateLimitError as error:
            raise ProviderError('Rate limited.') from error
        except self.sdk.APIStatusError as error:
            logger.warning('AI provider returned HTTP %s (request %s)', error.status_code, error.request_id)
            raise ProviderError('The request failed.') from error
        except self.sdk.APIConnectionError as error:
            raise ProviderError('The provider could not be reached.') from error


def is_configured() -> bool:
    return bool(settings.AI_API_KEY)


def get_provider() -> LLMProvider | None:
    return import_string(settings.AI_PROVIDER)() if is_configured() else None
