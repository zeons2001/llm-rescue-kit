import asyncio

import pytest

from llm_rescue_kit import get_retry_after, is_retryable, retry_llm


class FakeResponse:
    def __init__(self, status, headers=None):
        self.status_code = status
        self.headers = headers or {}


class APIError(Exception):
    def __init__(self, status, headers=None):
        super().__init__(f"status {status}")
        self.response = FakeResponse(status, headers)


class RateLimitError(Exception):
    pass


def test_is_retryable():
    assert is_retryable(APIError(429))
    assert is_retryable(APIError(503))
    assert not is_retryable(APIError(400))
    assert not is_retryable(APIError(401))
    assert is_retryable(RateLimitError())
    assert is_retryable(TimeoutError())
    assert not is_retryable(ValueError())


def test_retry_after_header():
    assert get_retry_after(APIError(429, {"retry-after": "7"})) == 7.0
    assert get_retry_after(APIError(429)) is None


def test_retries_then_succeeds():
    calls = {"n": 0}
    delays = []

    @retry_llm(max_attempts=4, base_delay=1, jitter=False, sleep=delays.append)
    def flaky():
        calls["n"] += 1
        if calls["n"] < 3:
            raise APIError(429)
        return "ok"

    assert flaky() == "ok"
    assert calls["n"] == 3
    assert delays == [1, 2]


def test_uses_retry_after():
    delays = []
    state = {"n": 0}

    @retry_llm(max_attempts=2, jitter=False, sleep=delays.append)
    def f():
        state["n"] += 1
        if state["n"] == 1:
            raise APIError(429, {"retry-after": "5"})
        return 1

    assert f() == 1
    assert delays == [5.0]


def test_does_not_retry_client_errors():
    calls = {"n": 0}

    @retry_llm(sleep=lambda s: None)
    def bad():
        calls["n"] += 1
        raise APIError(400)

    with pytest.raises(APIError):
        bad()
    assert calls["n"] == 1


def test_gives_up_after_max_attempts():
    calls = {"n": 0}

    @retry_llm(max_attempts=3, sleep=lambda s: None)
    def always_fails():
        calls["n"] += 1
        raise APIError(503)

    with pytest.raises(APIError):
        always_fails()
    assert calls["n"] == 3


def test_bare_decorator_and_async():
    calls = {"n": 0}

    async def no_sleep(_):
        return None

    @retry_llm(sleep=no_sleep)
    async def flaky():
        calls["n"] += 1
        if calls["n"] < 2:
            raise TimeoutError()
        return "done"

    assert asyncio.run(flaky()) == "done"

    @retry_llm
    def plain():
        return 5

    assert plain() == 5
