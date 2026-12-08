"""Reading a streamed model turn."""

from collections.abc import AsyncGenerator
from contextlib import aclosing

from shootout.domain.errors import ModelOutputError
from shootout.domain.messages import ModelResponse, StreamEvent


async def final_response(stream: AsyncGenerator[StreamEvent]) -> ModelResponse:
    """Drain a stream and return the response it ends with."""
    async with aclosing(stream):
        async for event in stream:
            if isinstance(event, ModelResponse):
                return event
    raise ModelOutputError("the model stream ended without a response")
