"""OpenAI quota errors must not fail trivia generation."""

import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

# Drop the API key before importing the app so model discovery does not call OpenAI.
os.environ.pop("OPENAI_API_KEY", None)

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import core.daily_trivia as daily_trivia


def _rate_limit(message="You exceeded your current quota"):
    err = RuntimeError(message)
    err.status_code = 429
    return err


class OpenAIRateLimitFallbackTests(unittest.TestCase):
    def test_detects_status_quota_text_and_retry_wrapper(self):
        self.assertTrue(daily_trivia._is_openai_rate_limit_or_quota(_rate_limit()))
        quota = RuntimeError("Error code: 429 - insufficient_quota")
        self.assertTrue(daily_trivia._is_openai_rate_limit_or_quota(quota))
        wrapped = RuntimeError(
            "RetryError[<Future at 0x1 state=finished raised RateLimitError>]"
        )
        self.assertTrue(daily_trivia._is_openai_rate_limit_or_quota(wrapped))

        class LastAttempt:
            def exception(self):
                return _rate_limit("rate_limit_exceeded")

        class RetryLike(Exception):
            def __init__(self):
                super().__init__("retry exhausted")
                self.last_attempt = LastAttempt()

        self.assertTrue(daily_trivia._is_openai_rate_limit_or_quota(RetryLike()))
        self.assertFalse(daily_trivia._is_openai_rate_limit_or_quota(RuntimeError("server error")))

    def test_rate_limit_is_not_retried(self):
        calls = {"n": 0}

        class Completions:
            def create(self, *args, **kwargs):
                calls["n"] += 1
                raise _rate_limit()

        class Chat:
            completions = Completions()

        class Client:
            chat = Chat()

        with self.assertRaises(RuntimeError):
            daily_trivia.openai_with_retries(Client(), model="gpt-4o-mini", messages=[])
        self.assertEqual(calls["n"], 1)

    def test_generate_falls_back_on_quota_and_still_fails_on_other_errors(self):
        with patch.object(daily_trivia, "setup_openai", return_value=object()), patch.object(
            daily_trivia, "openai_with_retries", side_effect=_rate_limit("insufficient_quota")
        ):
            trivia = daily_trivia.generate_trivia_question()
        self.assertIn("question", trivia)
        self.assertEqual(set(trivia["options"]), {"A", "B", "C"})
        self.assertIn(trivia["correct_answer"], trivia["options"])

        with patch.object(daily_trivia, "setup_openai", return_value=object()), patch.object(
            daily_trivia, "openai_with_retries", side_effect=RuntimeError("connection reset")
        ):
            with self.assertRaises(SystemExit) as raised:
                daily_trivia.generate_trivia_question()
        self.assertEqual(raised.exception.code, 1)


if __name__ == "__main__":
    unittest.main()
