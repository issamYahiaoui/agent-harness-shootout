"""Names from OpenTelemetry GenAI semantic conventions, pinned to release v0.1.0 of
open-telemetry/semantic-conventions-genai (ADR 0004). Kept in one place so a version bump is
one diff."""

SEMCONV_VERSION = "v0.1.0"

# Spans: `{operation} {name}`.
INVOKE_AGENT = "invoke_agent"
CHAT = "chat"
EXECUTE_TOOL = "execute_tool"

# Attributes.
OPERATION_NAME = "gen_ai.operation.name"
PROVIDER_NAME = "gen_ai.provider.name"
AGENT_NAME = "gen_ai.agent.name"
REQUEST_MODEL = "gen_ai.request.model"
TOOL_NAME = "gen_ai.tool.name"
TOOL_TYPE = "gen_ai.tool.type"
USAGE_INPUT_TOKENS = "gen_ai.usage.input_tokens"
USAGE_OUTPUT_TOKENS = "gen_ai.usage.output_tokens"
USAGE_CACHE_READ_INPUT_TOKENS = "gen_ai.usage.cache_read.input_tokens"
RESPONSE_FINISH_REASONS = "gen_ai.response.finish_reasons"
REQUEST_STREAM = "gen_ai.request.stream"
RESPONSE_TIME_TO_FIRST_CHUNK = "gen_ai.response.time_to_first_chunk"
ERROR_TYPE = "error.type"
EVALUATION_NAME = "gen_ai.evaluation.name"
EVALUATION_SCORE_VALUE = "gen_ai.evaluation.score.value"
EVALUATION_SCORE_LABEL = "gen_ai.evaluation.score.label"
EVALUATION_EXPLANATION = "gen_ai.evaluation.explanation"
VCS_REVISION = "vcs.ref.head.revision"

# Metrics.
INVOKE_AGENT_DURATION = "gen_ai.invoke_agent.duration"
INVOKE_AGENT_TOOL_CALLS = "gen_ai.invoke_agent.tool_calls"
INFERENCE_DURATION = "gen_ai.client.inference.duration"
INFERENCE_TIME_TO_FIRST_CHUNK = "gen_ai.client.inference.time_to_first_chunk"
INFERENCE_INPUT_TOKENS = "gen_ai.client.inference.usage.input_tokens"
INFERENCE_OUTPUT_TOKENS = "gen_ai.client.inference.usage.output_tokens"
INFERENCE_CACHE_READ_TOKENS = "gen_ai.client.inference.usage.cache_read.input_tokens"
EXECUTE_TOOL_DURATION = "gen_ai.execute_tool.duration"

# Events.
EVALUATION_RESULT = "gen_ai.evaluation.result"

# Not covered by the conventions: the shootout's own outcome and cost counters.
RUNS = "shootout.runs"
RUN_COST = "shootout.run.cost_usd"
