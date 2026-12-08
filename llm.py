"""LLM client, using the same legacy OpenAI API style as the course repository (openai==0.28.1)."""
import json
import re
import time

import openai


def extract_json(text):
    """Return the first JSON object in an LLM output, or None if there is none."""
    if not text:
        return None
    text = re.sub(r"```(?:json)?", "", text)
    decoder = json.JSONDecoder()
    for match in re.finditer(r"\{", text):
        try:
            data, _end = decoder.raw_decode(text[match.start():])
        except json.JSONDecodeError:
            continue
        if isinstance(data, dict):
            return data
    return None


class LLMClient:
    def __init__(self, model, trace_file=""):
        self.model = model
        self.trace_file = trace_file
        self.calls = 0
        self.failures = 0

    @staticmethod
    def set_api_key(key):
        openai.api_key = key

    def _trace(self, record):
        if not self.trace_file:
            return
        with open(self.trace_file, "a", encoding="utf8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")

    def chat(self, task, prompt, max_tokens=600, effort="minimal", retries=3):
        """Return the model's text output, or "" if every attempt failed (the caller then uses a fallback)."""
        extra_args = {}
        if self.model.startswith("gpt-5"):
            extra_args["reasoning_effort"] = effort
            if effort != "minimal":
                max_tokens += 5000  # reasoning tokens are counted in the completion budget

        error = ""
        for attempt in range(retries):
            self.calls += 1
            try:
                completion = openai.ChatCompletion.create(
                    model=self.model,
                    n=1,
                    max_completion_tokens=max_tokens,
                    messages=[{"role": "user", "content": prompt}],
                    **extra_args,
                )
                text = (completion.choices[0].message.content or "").strip()
                self._trace({"task": task, "prompt": prompt, "output": text, "attempt": attempt})
                if text:
                    return text
                error = "empty output"
            except openai.error.AuthenticationError as e:
                error = f"AuthenticationError: {e}"
                self._trace({"task": task, "prompt": prompt, "error": error})
                break  # retrying will not help
            except Exception as e:  # network errors, rate limits, server errors ...
                error = f"{type(e).__name__}: {e}"
                self._trace({"task": task, "prompt": prompt, "error": error, "attempt": attempt})
                time.sleep(min(2 ** attempt, 8))
        self.failures += 1
        return ""

    def chat_json(self, task, prompt, validate, max_tokens=600, effort="minimal", tries=2):
        """Ask for JSON; return a validated dict, or None so the caller can fall back."""
        for _ in range(tries):
            data = extract_json(self.chat(task, prompt, max_tokens=max_tokens, effort=effort, retries=2))
            if data is None:
                continue
            try:
                cleaned = validate(data)
            except Exception:
                cleaned = None
            if cleaned is not None:
                return cleaned
        return None
