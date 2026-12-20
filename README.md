# 🛟 llm-rescue-kit

[![CI](https://github.com/zeons2001/llm-rescue-kit/actions/workflows/ci.yml/badge.svg)](https://github.com/zeons2001/llm-rescue-kit/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![Dependencies](https://img.shields.io/badge/dependencies-0-brightgreen)
![License](https://img.shields.io/badge/license-MIT-green)

**Fixes for the everyday problems developers hit when building with AI / LLM APIs.**
Works with OpenAI, Anthropic Claude, Google Gemini, Mistral, local models — anything.
Zero dependencies. One `pip install`.

> 🇲🇾 **Bahasa Melayu:** lihat [bahagian BM di bawah](#-bahasa-melayu) dan [panduan masalah biasa](docs/masalah-biasa.md).

---

## The problems this solves

| Problem | What happens | Fix in this kit |
|---|---|---|
| 🧩 **Broken JSON** | Model wraps JSON in ```` ``` ````, adds "Sure! Here's…", trailing commas, single quotes, or gets cut off by `max_tokens` → `json.loads` crashes | `parse_llm_json()` |
| ⏳ **Rate limits & timeouts** | `429 Too Many Requests`, `503 Overloaded`, random timeouts in production | `@retry_llm` |
| 💸 **Surprise bills** | No idea how many tokens a prompt uses until the invoice arrives | `estimate_tokens()`, `estimate_cost()` |
| 🕵️ **Prompt injection** | Users type "ignore all previous instructions…" | `scan_prompt_injection()`, `wrap_untrusted()` |
| 🔁 **Paying twice** | Same prompt sent again during dev, tests, notebooks | `LLMCache` |

Every problem has a full write-up (symptoms → cause → fix) in **[docs/common-problems.md](docs/common-problems.md)**.

## Install

```bash
pip install git+https://github.com/zeons2001/llm-rescue-kit.git
# optional: accurate token counts for OpenAI-style tokenizers
pip install "llm-rescue-kit[tiktoken] @ git+https://github.com/zeons2001/llm-rescue-kit.git"
```

## Quick start

### 1. Parse JSON the model *almost* got right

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

`schema` can also be a **Pydantic model** or any callable.

### 2. Survive rate limits

```python
from llm_rescue_kit import retry_llm

@retry_llm(max_attempts=5, base_delay=1, max_delay=30)
def ask(prompt):
    return client.chat.completions.create(model=MODEL, messages=[{"role": "user", "content": prompt}])
```

* Retries `408, 409, 425, 429, 500, 502, 503, 504, 529`, timeouts and connection errors
* Respects the server's `Retry-After` header
* Exponential backoff with jitter, works on `async def` too
* Never retries `400 / 401 / 403 / 404` (those are bugs, not bad luck)

### 3. Know the cost before you send

```python
from llm_rescue_kit import estimate_cost, fits_context

est = estimate_cost(prompt,
                    input_price_per_million=3.00,    # take these from your
                    output_price_per_million=15.00,  # provider's pricing page
                    expected_output_tokens=800)
print(est)  # 12400 input + 800 output tokens = $0.049200

if not fits_context(prompt, context_window=128_000, reserved_output_tokens=4_000):
    ...  # chunk or summarise first
```

> Prices change often, so the kit ships **no hard-coded price list** — you always pass current prices.

### 4. Flag prompt injection

```python
from llm_rescue_kit import scan_prompt_injection, wrap_untrusted

result = scan_prompt_injection(user_text)
if result:                       # result.score, result.matches
    log.warning("possible injection: %s", result.matches)

prompt = f"Summarise this review:\n{wrap_untrusted(user_text)}"
```

Detects English **and Bahasa Melayu** patterns, fake role tags, hidden zero-width characters and encoded blobs.
⚠️ It's a heuristic first line of defence — see [the guide](docs/common-problems.md#4-prompt-injection) for the full checklist.

### 5. Stop paying twice

```python
from llm_rescue_kit import LLMCache

cache = LLMCache(path=".llm_cache.json", ttl_seconds=24 * 3600)

@cache.cached
def ask(model, prompt):
    return call_llm(model, prompt).text

ask("my-model", "hello")   # calls the API
ask("my-model", "hello")   # instant, free
print(cache.hits, cache.misses)
```

## Command line

```bash
llm-rescue repair reply.txt --pretty           # fix broken JSON
cat reply.txt | llm-rescue repair -            # from stdin
llm-rescue tokens prompt.txt --input-price 3 --output-price 15 --expected-output 500
llm-rescue scan user_input.txt                 # exit code 2 if suspicious
```

## Project layout

```
src/llm_rescue_kit/
  json_repair.py   # broken JSON → valid JSON (+ schema check)
  retry.py         # @retry_llm with backoff and Retry-After
  tokens.py        # token + cost estimates, context check
  guard.py         # prompt-injection scanner
  cache.py         # response cache (memory or JSON file)
  cli.py           # llm-rescue command
docs/              # problem guides (EN + BM)
examples/          # runnable examples
tests/             # pytest suite
```

## Contributing

Hit an AI problem that isn't covered? Open an issue or PR — see [CONTRIBUTING.md](CONTRIBUTING.md).
New problem guides are just as welcome as code.

---

## 🇲🇾 Bahasa Melayu

**llm-rescue-kit** ialah kit Python untuk menyelesaikan masalah harian developer yang membina aplikasi dengan API AI (OpenAI, Claude, Gemini dan lain-lain).

| Masalah | Penyelesaian |
|---|---|
| JSON daripada AI rosak / terpotong | `parse_llm_json()` |
| Rate limit (429), server sibuk (503), timeout | `@retry_llm` |
| Tak tahu kos token sebelum hantar | `estimate_cost()` |
| Pengguna cuba "abaikan semua arahan" (prompt injection) | `scan_prompt_injection()` |
| Bayar dua kali untuk prompt yang sama | `LLMCache` |

Pasang: `pip install git+https://github.com/zeons2001/llm-rescue-kit.git`

Panduan penuh dalam BM: **[docs/masalah-biasa.md](docs/masalah-biasa.md)**.
Sumbangan dialu-alukan, termasuk dalam Bahasa Melayu!

## License

[MIT](LICENSE)
