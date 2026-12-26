from pydantic import BaseModel, ConfigDict, Field


class Reply(BaseModel):
    """What a model must return. Anything else is rejected."""
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)

    answer: str = Field(min_length=1, max_length=3000)
    suggestions: list[str] = Field(max_length=5)
    follow_ups: list[str] = Field(max_length=4)


# Written out because providers accept only a subset of JSON Schema (no length limits)
REPLY_SCHEMA = {
    'type': 'object',
    'properties': {
        'answer': {'type': 'string', 'description': 'The answer in plain text, one to four sentences'},
        'suggestions': {'type': 'array', 'items': {'type': 'string'},
                        'description': 'Zero to three practical ideas, only when useful'},
        'follow_ups': {'type': 'array', 'items': {'type': 'string'},
                       'description': 'Two short questions the user might ask next'},
    },
    'required': ['answer', 'suggestions', 'follow_ups'],
    'additionalProperties': False,
}
