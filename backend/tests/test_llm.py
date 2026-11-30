"""LLM client tests with a fake HTTP client (no network, no real key)."""
import sys
import types
import unittest

try:
    import httpx  # noqa: F401
except ImportError:  # lets these tests run where httpx is not installed
    stub = types.ModuleType("httpx")
    stub.Client, stub.HTTPError = object, Exception
    sys.modules["httpx"] = stub

from app.clients.llm import GeminiClient, LLMError, OpenAIClient

SECRET = "AIza-SECRET-KEY-123"
OUTPUT = '{"summary": "S", "per_flag": [{"index": 0, "explanation": "E"}]}'


class FakeResp:
    def __init__(self, status=200, data=None, text=""):
        self.status_code, self._data, self.text = status, data, text

    def json(self):
        if self._data is None:
            raise ValueError("no json")
        return self._data


class FakeHttp:
    def __init__(self, resp):
        self.resp, self.last = resp, None

    def post(self, url, **kwargs):
        self.last = (url, kwargs)
        return self.resp


def gemini_ok(text):
    return FakeResp(200, {"candidates": [{"content": {"parts": [{"text": text}]}}]})


class GeminiTests(unittest.TestCase):
    def test_success_parses_json_and_key_is_in_header_not_url(self):
        http = FakeHttp(gemini_ok(OUTPUT))
        out = GeminiClient(SECRET, "some-model", http).explain([{"code": "X", "severity": "high", "title": "t", "detail": "d"}], {})
        self.assertEqual(out["summary"], "S")
        url, kwargs = http.last
        self.assertNotIn(SECRET, url)
        self.assertEqual(kwargs["headers"]["x-goog-api-key"], SECRET)
        self.assertNotIn("params", kwargs)

    def test_json_inside_a_code_fence_is_accepted(self):
        out = GeminiClient(SECRET, "m", FakeHttp(gemini_ok("```json\n" + OUTPUT + "\n```"))).explain([], {})
        self.assertEqual(out["summary"], "S")

    def test_http_error_message_names_status_and_model_but_not_key(self):
        http = FakeHttp(FakeResp(404, text='{"error": {"message": "model not found"}}'))
        with self.assertRaises(LLMError) as ctx:
            GeminiClient(SECRET, "bad-model", http).explain([], {})
        msg = str(ctx.exception)
        self.assertIn("404", msg)
        self.assertIn("bad-model", msg)
        self.assertIn("model not found", msg)
        self.assertNotIn(SECRET, msg)

    def test_empty_response_is_a_clear_error(self):
        with self.assertRaises(LLMError):
            GeminiClient(SECRET, "m", FakeHttp(FakeResp(200, {"candidates": []}))).explain([], {})

    def test_non_json_text_is_a_clear_error(self):
        with self.assertRaises(LLMError):
            GeminiClient(SECRET, "m", FakeHttp(gemini_ok("not json at all"))).explain([], {})


class OpenAITests(unittest.TestCase):
    def test_success(self):
        resp = FakeResp(200, {"choices": [{"message": {"content": OUTPUT}}]})
        self.assertEqual(OpenAIClient(SECRET, "m", FakeHttp(resp)).explain([], {})["summary"], "S")

    def test_error_includes_status(self):
        with self.assertRaises(LLMError) as ctx:
            OpenAIClient(SECRET, "m", FakeHttp(FakeResp(401, text="bad key"))).explain([], {})
        self.assertIn("401", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
