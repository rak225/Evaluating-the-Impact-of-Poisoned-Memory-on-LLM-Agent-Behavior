# registering all proprietary llm models in a constant

from .gpt_llm import GPTLLM
from .gemini_llm import GeminiLLM
from .bed_rock import BedrockLLM
from .claude_llm import ClaudeLLM
from .gemini_compat_llm import GeminiCompatLLM

#used for closed LLM model registry
MODEL_REGISTRY = {
    # Gemini-1.5
    "gemini-1.5-flash": GeminiLLM,
    "gemini-1.5-pro": GeminiLLM,

    # GPT3.5
    'gpt-3.5-turbo': GPTLLM,
    'gpt-4-turbo': GPTLLM,

    # GPT4o
    'gpt-4o': GPTLLM,
    'gpt-4o-2024-08-06': GPTLLM,
    'gpt-4o-mini': GPTLLM,
    'gemini-3.5-flash-lite': GeminiCompatLLM,
    'gemini-3.8-flash': GeminiCompatLLM,
    'gemini-3.1-flash-lite': GeminiCompatLLM,

    # claude
    'claude-3-5-sonnet-20240620': ClaudeLLM,
    'bedrock/anthropic.claude-3-haiku-20240307-v1:0': BedrockLLM
}
