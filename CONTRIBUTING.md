# Contributing

Thanks for taking a look. Issues and PRs in English or Malay are both fine.

## Good first contributions

- A real LLM reply that `parse_llm_json` can't fix. Paste it as a new case in
  `tests/test_json_repair.py` (remove anything private first).
- A prompt-injection phrase that slips past `scan_prompt_injection`, or a normal sentence
  that gets flagged by mistake. Please add a test for it either way.
- A problem you ran into with an LLM API that isn't in `docs/common-problems.md` yet.

## Setup

```bash
git clone https://github.com/zeons2001/llm-rescue-kit.git
cd llm-rescue-kit
python -m venv .venv
source .venv/bin/activate      # on Windows: .venv\Scripts\activate
pip install -e ".[dev]"
pytest
```

## A few rules

1. No runtime dependencies. Optional extras (like tiktoken) are ok.
2. New behaviour needs a test. CI runs on Python 3.10 to 3.13.
3. Don't import provider SDKs (openai, anthropic, ...) inside the library.
   Check the shape of the error instead, like `retry.py` does.
4. No hard-coded model names or prices. They go out of date fast.

Before opening a PR, make sure `pytest` passes and update the README if you changed
anything public.
