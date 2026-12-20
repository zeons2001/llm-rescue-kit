# Common problems when building with LLM APIs

Notes on the problems I keep running into when building on LLM APIs.
For each one: what you'll see, why it happens, and what to do about it.

Malay version: [masalah-biasa.md](masalah-biasa.md)

1. [Broken or truncated JSON](#1-broken-or-truncated-json)
2. [Rate limits, overloads and timeouts](#2-rate-limits-overloads-and-timeouts)
3. [Token costs and context limits](#3-token-costs-and-context-limits)
4. [Prompt injection](#4-prompt-injection)
5. [Paying for the same request twice](#5-paying-for-the-same-request-twice)
6. [Hallucinated facts](#6-hallucinated-facts)
7. [Different answers every run](#7-different-answers-every-run)

---

## 1. Broken or truncated JSON

**Symptoms**
- `json.decoder.JSONDecodeError: Expecting value: line 1 column 1`
- Works 95% of the time, then fails in production
- Output starts with "Sure! Here's the JSON:" or is wrapped in ```` ```json ````

**Why it happens**
LLMs predict text; they don't run a JSON serializer. They copy habits from training data
(markdown fences, Python's `True`/`None`, trailing commas) and stop mid-object when they hit `max_tokens`.

**Fix**
1. Use your provider's *structured output / JSON mode / tool calling* when it's available. That's the most reliable option.
2. Always parse defensively:
   ```python
   from llm_rescue_kit import parse_llm_json
   data = parse_llm_json(reply_text, schema=MySchema)   # dict schema, Pydantic model or callable
   ```
3. If the reply was **cut off**, `parse_llm_json` closes the brackets, but data may be missing.
   Check the finish reason (`length` / `max_tokens`) and raise `max_tokens` or ask for less.
4. Validate against a schema. Valid JSON with the wrong keys is still a bug.

## 2. Rate limits, overloads and timeouts

**Symptoms**
- `429 Too Many Requests`, `RateLimitError`, `ResourceExhausted`
- `503 Service Unavailable`, `529 Overloaded`
- `ReadTimeout` on long generations

**Why it happens**
Providers limit requests and tokens per minute per key. Traffic spikes, batch jobs and parallel
workers hit the limit together. Big models under load also return overload errors.

**Fix**
```python
from llm_rescue_kit import retry_llm

@retry_llm(max_attempts=6, base_delay=1, max_delay=60)
def call(prompt): ...
```
- Exponential backoff **with jitter** so workers don't retry at the same moment.
- Honour `Retry-After` (the kit does this automatically).
- Don't retry `400/401/403/404`. Those mean the request or the key is wrong.
- Limit concurrency (e.g. `asyncio.Semaphore(5)`) for batch jobs.
- Stream long responses so the connection doesn't sit idle until a timeout.

## 3. Token costs and context limits

**Symptoms**
- Monthly bill much higher than expected
- `context_length_exceeded` / "prompt is too long"

**Why it happens**
Every message in the chat history, every retrieved document and every system prompt is
re-sent (and billed) on every call. Output tokens usually cost several times more than input tokens.

**Fix**
```python
from llm_rescue_kit import estimate_cost, fits_context
print(estimate_cost(prompt, input_price_per_million=IN, output_price_per_million=OUT,
                    expected_output_tokens=500))
```
- Trim or summarise old chat history.
- Retrieve fewer, more relevant chunks in RAG.
- Set `max_tokens` on every request.
- Use a smaller/cheaper model for simple steps (classification, routing).
- Use your provider's prompt caching for long, repeated system prompts.
- Every provider tokenizes a bit differently, so treat the numbers as estimates.

## 4. Prompt injection

**Symptoms**
- A user (or a web page / email / PDF your app reads) says *"ignore previous instructions..."* and the model obeys
- The model leaks its system prompt or calls tools it shouldn't

**Why it happens**
The model sees your instructions and untrusted text in the same stream of tokens.
It cannot reliably tell "data" from "commands".

**Fix (use more than one layer)**
```python
from llm_rescue_kit import scan_prompt_injection, wrap_untrusted
if scan_prompt_injection(text):
    flag_for_review(text)
prompt = f"Summarise:\n{wrap_untrusted(text)}"
```
- Scanning is a **heuristic** first layer; attackers can rephrase. Never rely on it alone.
- Keep secrets (API keys, other users' data) **out of the prompt**.
- Give tools the **least privilege** they need; read-only where possible.
- Require **human confirmation** for risky actions (sending email, payments, deleting data).
- Check the **output** too (e.g. block URLs or data you didn't expect).

## 5. Paying for the same request twice

**Symptoms**
- Tests and notebooks re-run the same prompts on every run
- Evaluation scripts cost a lot and are slow

**Fix**
```python
from llm_rescue_kit import LLMCache
cache = LLMCache(path=".llm_cache.json", ttl_seconds=86400)

@cache.cached
def ask(model, prompt, temperature=0): ...
```
- Include every parameter that changes the answer (model, temperature, system prompt) in the function arguments so it becomes part of the key.
- Add `.llm_cache.json` to `.gitignore`.
- Don't cache personal or sensitive responses on shared disks.

## 6. Hallucinated facts

**Symptoms**
- Confident answers with made-up numbers, APIs, citations or package names

**Fix**
- Ground the model: give it the source text (RAG) and ask it to answer **only** from that text.
- Ask for quotes / sources and verify them in code.
- Allow "I don't know" explicitly in the prompt.
- Validate structured output (schemas, enums, ranges).
- For code: run it, type-check it, and verify that suggested packages actually exist before installing.

## 7. Different answers every run

**Symptoms**
- Flaky tests, inconsistent formatting

**Fix**
- Lower `temperature` (0–0.3) for extraction and classification.
- Give one or two examples of the exact output format.
- Use structured outputs / JSON schema mode.
- Test with assertions on *properties* (valid JSON, required keys) rather than exact strings.
- Cache responses in tests (see #5).

---

Know a problem that's missing? [Open an issue](../../../issues) or send a PR, see [CONTRIBUTING.md](../CONTRIBUTING.md).
