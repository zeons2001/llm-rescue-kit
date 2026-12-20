# llm-rescue-kit

[![CI](https://github.com/zeons2001/llm-rescue-kit/actions/workflows/ci.yml/badge.svg)](https://github.com/zeons2001/llm-rescue-kit/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![License](https://img.shields.io/badge/license-MIT-green)

Small Python helpers for the stuff that keeps breaking when you build on top of LLM APIs.

I kept copy-pasting the same fixes between projects (strip the markdown fence off the JSON,
retry on 429, guess the token cost before sending a huge prompt...) so I put them in one place.
No dependencies, works with whatever SDK you use: OpenAI, Anthropic, Gemini, Mistral, local models.

## What's in it

- `parse_llm_json()` - turns "almost JSON" into real JSON. Handles code fences, chatty text
  around the object, trailing commas, single quotes, `True`/`None`, comments, unquoted keys,
  and replies that got cut off by `max_tokens`.
- `@retry_llm` - retries rate limits (429), overloaded servers (503/529) and timeouts with
  backoff + jitter. Reads `Retry-After` if the API sends it. Doesn't retry 400/401/403/404.
- `estimate_tokens()` / `estimate_cost()` / `fits_context()` - rough token count and cost
  before you hit send. Uses tiktoken if installed, otherwise a simple heuristic.
- `scan_prompt_injection()` / `wrap_untrusted()` - flags the obvious "ignore all previous
  instructions" stuff (English and Malay). It's a heuristic, not a security boundary.
- `LLMCache` - cache responses in memory or a JSON file so reruns of the same prompt are free.

Longer notes on each problem (what you see, why it happens, what to do) are in
[docs/common-problems.md](docs/common-problems.md). There's a Malay version too:
[docs/masalah-biasa.md](docs/masalah-biasa.md).

## Install

```bash
pip install git+https://github.com/zeons2001/llm-rescue-kit.git

# optional, for more accurate token counts
pip install tiktoken
```

## Usage

### Broken JSON

````python
from llm_rescue_kit import parse_llm_json

reply = """Sure! Here is the data:
```json
{'name': 'Aisyah', 'skills': ['python', 'ml',], 'active': True,
```"""

data = parse_llm_json(reply, schema={
    "type": "object",
    "required": ["name", "skills"],
    "properties": {"name": {"type": "string"},
                   "skills": {"type": "array", "items": {"type": "string"}}},
})
# {'name': 'Aisyah', 'skills': ['python', 'ml'], 'active': True}
````

`schema` is optional. You can pass a small dict schema like above, a Pydantic model, or any
function that takes the parsed data.

If your provider has a proper JSON / structured output mode, use that first. This is the
safety net for when it isn't available or the model still messes up.

### Rate limits

```python
from llm_rescue_kit import retry_llm

@retry_llm(max_attempts=5, base_delay=1, max_delay=30)
def ask(prompt):
    return client.chat.completions.create(
        model=MODEL,
        messages=[{"role": "user", "content": prompt}],
    )
```

Works on `async def` functions too.

### Cost before sending

```python
from llm_rescue_kit import estimate_cost, fits_context

est = estimate_cost(
    prompt,
    input_price_per_million=3.00,   # get these from your provider's pricing page
    output_price_per_million=15.00,
    expected_output_tokens=800,
)
print(est)  # 12400 input + 800 output tokens = $0.049200

if not fits_context(prompt, context_window=128_000, reserved_output_tokens=4_000):
    ...  # chunk or summarise first
```

There's no built-in price list on purpose. Prices change too often and I don't want
to ship numbers that are wrong next month.

### Prompt injection

```python
from llm_rescue_kit import scan_prompt_injection, wrap_untrusted

result = scan_prompt_injection(user_text)
if result:
    log.warning("possible injection: %s", result.matches)

prompt = f"Summarise this review:\n{wrap_untrusted(user_text)}"
```

Please don't treat this as your only defence. Keep secrets out of prompts, give tools the
minimum permissions they need, and ask a human before anything destructive.
The [docs](docs/common-problems.md#4-prompt-injection) have a longer checklist.

### Caching

```python
from llm_rescue_kit import LLMCache

cache = LLMCache(path=".llm_cache.json", ttl_seconds=24 * 3600)

@cache.cached
def ask(model, prompt):
    return call_llm(model, prompt).text

ask("my-model", "hello")  # calls the API
ask("my-model", "hello")  # comes from the cache
```

Handy for notebooks, tests and eval scripts. Don't forget to gitignore the cache file.

## CLI

```bash
llm-rescue repair reply.txt --pretty
cat reply.txt | llm-rescue repair -
llm-rescue tokens prompt.txt --input-price 3 --output-price 15 --expected-output 500
llm-rescue scan user_input.txt   # exits with code 2 if it looks suspicious
```

## Running the tests

```bash
git clone https://github.com/zeons2001/llm-rescue-kit.git
cd llm-rescue-kit
pip install -e ".[dev]"
pytest
```

## Contributing

If you've hit an LLM problem that isn't covered here, open an issue with the error and
what you tried. PRs welcome, see [CONTRIBUTING.md](CONTRIBUTING.md).

## Bahasa Melayu

Kit kecil untuk masalah biasa bila guna API AI (OpenAI, Claude, Gemini dan lain-lain):
JSON rosak, rate limit, kos token, prompt injection dan cache. Cara pasang sama macam di atas.
Panduan penuh dalam BM ada di [docs/masalah-biasa.md](docs/masalah-biasa.md).

## License

MIT
