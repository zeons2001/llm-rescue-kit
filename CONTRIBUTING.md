# Contributing to llm-rescue-kit

Thanks for helping other developers survive their AI integrations! 🛟
*Sumbangan dalam Bahasa Melayu juga dialu-alukan.*

## Ways to help

- **Report a problem** you hit with an LLM API that this kit doesn't cover yet (open an issue with: symptom, error message, provider, what you tried).
- **Add a guide** to [`docs/common-problems.md`](docs/common-problems.md) (and the BM version if you can).
- **Improve detection**: new prompt-injection patterns (with test cases for both "should flag" and "should not flag").
- **Add JSON repair cases**: paste a real broken reply into `tests/test_json_repair.py`.
- **Fix bugs / add features.**

## Development setup

```bash
git clone https://github.com/zeons2001/llm-rescue-kit.git
cd llm-rescue-kit
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
pytest
```

## Rules of thumb

1. **No runtime dependencies.** Optional extras are fine (like `tiktoken`).
2. **Every change has a test.** Tests must pass on Python 3.10+.
3. **Provider-neutral.** Don't import `openai`, `anthropic`, etc. in the library; detect behaviour by duck typing.
4. **No hard-coded prices or model lists** — they go stale fast.
5. Keep functions small and documented with a usage example in the docstring.

## Pull request checklist

- [ ] `pytest` passes
- [ ] New behaviour is covered by tests
- [ ] README / docs updated if the public API changed
