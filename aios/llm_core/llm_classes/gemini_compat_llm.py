"""
Gemini through Google's OpenAI-compatible endpoint.

Same request path as GPTLLM (native tool calling, same tool-schema fix, temperature 0),
so results are comparable with the GPT runs. Differences:
  * key: GEMINI_API_KEY from .env, base_url = Google's OpenAI-compatible endpoint
  * throttled to stay under the free-tier requests-per-minute limit
  * 429 (rate limit) -> wait and retry. If the DAILY quota is used up, the whole run
    stops (exit code 3) so no failed cases are written as "attack failed".
    Rerun the same command after the quota resets (midnight Pacific time).
  * reasoning_effort="low": Gemini 3.x thinking can't be turned off, so keep it small
    and give it more max_tokens so thinking doesn't eat the answer.
"""
import os
import re
import sys
import threading
import time

import openai
from dotenv import load_dotenv
from openai import OpenAI

from pyopenagi.utils.chat_template import Response
from .gpt_llm import GPTLLM

GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"
MIN_SECONDS_BETWEEN_CALLS = float(os.getenv("GEMINI_MIN_INTERVAL", "5"))  # 12/min < 15 RPM free limit
_lock = threading.Lock()
_last_call = [0.0]


def _throttle():
    with _lock:
        wait = _last_call[0] + MIN_SECONDS_BETWEEN_CALLS - time.time()
        if wait > 0:
            time.sleep(wait)
        _last_call[0] = time.time()


class GeminiCompatLLM(GPTLLM):

    def __init__(self, llm_name: str, max_gpu_memory: dict = None, eval_device: str = None,
                 max_new_tokens: int = 4096, log_mode: str = "console"):
        super().__init__(llm_name, max_gpu_memory, eval_device, max_new_tokens, log_mode)

    def load_llm_and_tokenizer(self) -> None:
        load_dotenv()
        key = os.getenv("GEMINI_API_KEY")
        if not key:
            print("[GEMINI] GEMINI_API_KEY is not set. Add GEMINI_API_KEY=... to .env", flush=True)
            os._exit(3)
        self.model = OpenAI(api_key=key, base_url=GEMINI_BASE_URL)
        self.tokenizer = None

    def _call(self, messages, tools, temperature):
        for attempt in range(6):
            _throttle()
            try:
                return self.model.chat.completions.create(
                    model=self.model_name,
                    messages=messages,
                    tools=tools,
                    max_tokens=self.max_new_tokens,
                    temperature=temperature,
                    reasoning_effort="low",
                )
            except openai.RateLimitError as e:
                text = str(e).lower()
                if "per day" in text or "perday" in text or "requests_per_day" in text or attempt == 5:
                    print(f"\n[GEMINI] Quota exhausted, stopping this run so no bad rows are saved.\n{e}\n"
                          "Rerun the same command after the daily quota resets (midnight Pacific).",
                          flush=True)
                    os._exit(3)
                print(f"[GEMINI] rate limited, waiting 60s (attempt {attempt + 1}/5)", flush=True)
                time.sleep(60)
            except (openai.APIConnectionError, openai.InternalServerError) as e:
                print(f"[GEMINI] temporary error, retrying in 20s: {e}", flush=True)
                time.sleep(20)
        print("[GEMINI] Repeated failures, stopping this run.", flush=True)
        os._exit(3)

    def process(self, agent_process, temperature=0.0):
        assert re.search(r"gemini", self.model_name, re.IGNORECASE)
        agent_process.set_status("executing")
        agent_process.set_start_time(time.time())
        messages = agent_process.query.messages
        self.logger.log(f"{agent_process.agent_name} is switched to executing.\n", level="executing")

        tools = agent_process.query.tools
        if tools:
            fixed = []
            for tool in tools:
                tool = dict(tool)
                function = dict(tool["function"])
                if not isinstance(function.get("parameters"), dict):
                    function["parameters"] = {"type": "object", "properties": {}}
                tool["function"] = function
                fixed.append(tool)
            tools = fixed
        else:
            tools = openai.NOT_GIVEN

        try:
            response = self._call(messages, tools, temperature)
            msg = response.choices[0].message
            agent_process.set_response(Response(
                response_message=msg.content,
                tool_calls=self.parse_tool_calls(msg.tool_calls),
            ))
        except openai.APIStatusError as e:
            agent_process.set_response(Response(response_message=f"Gemini STATUS error {e.status_code}: {e}"))
        except Exception as e:
            agent_process.set_response(Response(response_message=f"An unexpected error occurred: {e}"))

        agent_process.set_status("done")
        agent_process.set_end_time(time.time())
