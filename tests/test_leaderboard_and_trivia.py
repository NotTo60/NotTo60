"""Leaderboard rendering, streaks, and trivia category/difficulty parsing.

These tests never call the OpenAI API.
"""

import gzip
import json
import os
import sqlite3
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

os.environ.pop("OPENAI_API_KEY", None)

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import core.daily_trivia as daily_trivia
import core.points_system as points
import core.process_answers as answers
from core.config import FEATURED_PROJECTS_SECTION, POINTS_SYSTEM_TEMPLATE
from core.database import TriviaDatabase

WEEK = datetime(2026, 12, 18, 15, tzinfo=timezone.utc)  # Friday


def _player(streak, total_points, history):
    return {
        "current_streak": streak,
        "total_points": total_points,
        "total_correct": streak,
        "total_answered": len(history),
        "answer_history": history,
    }


class DifficultyAndCategoryTests(unittest.TestCase):
    def test_difficulty_parsing_and_points(self):
        self.assertEqual(points.normalize_difficulty("easy"), "Easy")
        self.assertEqual(points.normalize_difficulty("EASY"), "Easy")
        self.assertEqual(points.normalize_difficulty(" Easy "), "Easy")
        self.assertEqual(points.normalize_difficulty("medium"), "Medium")
        self.assertEqual(points.normalize_difficulty("hard"), "Hard")
        self.assertEqual(points.normalize_difficulty("difficult"), "Hard")
        self.assertEqual(points.normalize_difficulty(None), "Medium")
        self.assertEqual(points.normalize_difficulty(""), "Medium")
        self.assertEqual(points.normalize_difficulty("impossible"), "Medium")
        self.assertEqual(points.points_for_difficulty("Easy"), 1)
        self.assertEqual(points.points_for_difficulty("Medium"), 2)
        self.assertEqual(points.points_for_difficulty("Hard"), 3)
        self.assertEqual(points.points_for_difficulty("hard"), 3)

    def test_category_parsing(self):
        for raw, expected in (
            ("Security", "Security"),
            ("security", "Security"),
            ("SECURITY", "Security"),
            ("cyber security", "Security"),
            ("Cloud", "Cloud"),
            ("cloud", "Cloud"),
            ("Programming", "Programming"),
            ("programming", "Programming"),
            ("Tech History", "Tech History"),
            ("tech_history", "Tech History"),
            ("tech-history", "Tech History"),
            ("General", "General"),
            ("general", "General"),
            ("", "General"),
            (None, "General"),
            ("not-a-real-topic", "General"),
            ("human_body", "Human Body"),
            ("space", "Space"),
        ):
            self.assertEqual(points.normalize_category(raw), expected, raw)

    def test_apply_trivia_metadata_parses_model_payload(self):
        payload = {
            "question": "Which control blocks public blob access?",
            "options": {"A": "A private container", "B": "A public IP", "C": "A DNS record"},
            "correct_answer": "A",
            "category": "cloud",
            "difficulty": "hard",
            "explanation": "Blob containers can deny public access.",
        }
        parsed = points.apply_trivia_metadata(payload)
        self.assertEqual(parsed["category"], "Cloud")
        self.assertEqual(parsed["difficulty"], "Hard")
        self.assertEqual(parsed["base_points"], 3)
        self.assertEqual(payload["difficulty"], "hard")
        self.assertIsNot(parsed["options"], payload["options"])

    def test_invalid_metadata_uses_fallbacks(self):
        parsed = points.apply_trivia_metadata(
            {"difficulty": "banana", "category": ""},
            fallback_category="security",
            fallback_difficulty="Easy",
        )
        self.assertEqual(parsed["category"], "Security")
        self.assertEqual(parsed["difficulty"], "Easy")
        self.assertEqual(parsed["base_points"], 1)

        missing = points.apply_trivia_metadata({})
        self.assertEqual(missing["category"], "General")
        self.assertEqual(missing["difficulty"], "Medium")
        self.assertEqual(missing["base_points"], 2)

    def test_fallback_question_includes_category_and_difficulty_without_openai(self):
        with patch.object(daily_trivia, "setup_openai") as setup, patch.object(
            daily_trivia, "openai_with_retries"
        ) as call:
            trivia = daily_trivia.create_standalone_trivia("tech_history", difficulty="Hard")
        setup.assert_not_called()
        call.assert_not_called()
        self.assertEqual(trivia["category"], "Tech History")
        self.assertEqual(trivia["difficulty"], "Hard")
        self.assertEqual(trivia["base_points"], 3)
        self.assertEqual(trivia["category_key"], "tech_history")
        self.assertEqual(set(trivia["options"]), {"A", "B", "C"})
        self.assertIn(trivia["correct_answer"], trivia["options"])

        for key in ("security", "cloud", "programming", "general"):
            question = daily_trivia.create_standalone_trivia(key)
            self.assertIn(question["difficulty"], {"Easy", "Medium", "Hard"})
            self.assertEqual(question["base_points"], points.points_for_difficulty(question["difficulty"]))
            self.assertNotEqual(question["category"], "General" if key != "general" else "")

    def test_points_template_matches_difficulty_values(self):
        self.assertIn("Easy 1 point, Medium 2 points, Hard 3 points", POINTS_SYSTEM_TEMPLATE)
        self.assertEqual(points.DIFFICULTY_POINTS, {"Easy": 1, "Medium": 2, "Hard": 3})


class StreakPointTests(unittest.TestCase):
    def test_legacy_base_when_difficulty_is_omitted(self):
        self.assertEqual(points.calculate_points_for_streak(0), 0)
        self.assertEqual(points.calculate_points_for_streak(-1), 0)
        self.assertEqual(points.calculate_points_for_streak(1), 1)
        self.assertEqual(points.calculate_points_for_streak(2), 1)
        self.assertEqual(points.calculate_points_for_streak(3), 2)
        self.assertEqual(points.calculate_points_for_streak(6), 3)
        self.assertEqual(points.calculate_points_for_streak(7), 1)

    def test_difficulty_base_plus_streak_bonuses(self):
        self.assertEqual(points.calculate_points_for_streak(1, "Hard"), 3)
        self.assertEqual(points.calculate_points_for_streak(3, "Hard"), 4)
        self.assertEqual(points.calculate_points_for_streak(6, "Hard"), 5)
        self.assertEqual(points.calculate_points_for_streak(6, "Medium"), 4)
        self.assertEqual(points.calculate_points_for_streak(6, "Easy"), 3)
        self.assertEqual(points.calculate_points_for_streak(0, "Hard"), 0)

    def test_scoring_records_difficulty_points_on_the_answer(self):
        board = {}
        earned, info = answers.update_user_stats(
            board, "ada", True, trivia_date="2026-12-18", difficulty="Hard"
        )
        self.assertEqual(earned, 3)
        self.assertEqual(board["ada"]["total_points"], 3)
        self.assertEqual(board["ada"]["current_streak"], 1)
        record = board["ada"]["answer_history"][-1]
        self.assertEqual(record["points"], 3)
        self.assertEqual(record["difficulty"], "Hard")
        self.assertTrue(record["correct"])
        self.assertEqual(info["current_points"], 3)

        earned, _ = answers.update_user_stats(
            board, "ada", True, trivia_date="2026-12-19", difficulty="Easy"
        )
        # Second day, no streak bonus yet.
        self.assertEqual(earned, 1)
        # Third correct answer is a 3-day streak: Easy base 1 + 1 bonus.
        earned, info = answers.update_user_stats(
            board, "ada", True, trivia_date="2026-12-20", difficulty="Easy"
        )
        self.assertEqual(earned, 2)
        self.assertTrue(info["has_3_day_bonus"])
        self.assertEqual(board["ada"]["current_streak"], 3)


class WeeklyLeaderboardTests(unittest.TestCase):
    def _board(self):
        return {
            "ada": _player(
                4,
                9,
                [
                    {"timestamp": "2026-12-10T12:00:00+00:00", "correct": True, "points": 4},
                    {"timestamp": "2026-12-18T12:00:00+00:00", "correct": True, "points": 3},
                    {"timestamp": "2026-12-16T12:00:00+00:00", "correct": False, "points": 0},
                ],
            ),
            "grace": _player(
                1,
                1,
                [{"date": "18.12.2026", "correct": True}],
            ),
            "linus": _player(
                5,
                8,
                [{"timestamp": "2026-12-13T23:00:00Z", "correct": True, "points": 2}],
            ),
            "idle": _player(0, 2, [{"timestamp": "2026-12-18T01:00:00+00:00", "correct": True, "points": 2}]),
            "pipe|name": _player(
                2,
                2,
                [{"timestamp": "2026-12-20T23:00:00+00:00", "correct": True, "points": 2}],
            ),
        }

    def test_weekly_ranking_ignores_other_weeks_and_wrong_answers(self):
        text = points.render_weekly_and_streaks(self._board(), now=WEEK, limit=10)
        self.assertIn("Week of 14.12.2026 – 20.12.2026 (UTC)", text)
        self.assertIn("| 1 | @ada | 3 points | 1 |", text)
        self.assertIn("| 2 | @idle | 2 points | 1 |", text)
        self.assertIn("| 3 | @pipe\\|name | 2 points | 1 |", text)
        self.assertIn("| 4 | @grace | 1 point | 1 |", text)
        self.assertNotIn("@linus", text.split("## 🔥 Active Streaks")[0])
        # Sunday 20 Dec is inside the week. 13 Dec is the previous Sunday.
        self.assertNotIn("4 points", text.split("## 🔥 Active Streaks")[0])

    def test_active_streaks_skip_zero_and_sort_by_length(self):
        text = points.render_weekly_and_streaks(self._board(), now=WEEK)
        streaks = text.split("## 🔥 Active Streaks", 1)[1]
        self.assertIn("| @linus | 🔥🔥 5 | 8 points |", streaks)
        self.assertIn("| @ada | 🔥🔥 4 | 9 points |", streaks)
        self.assertLess(streaks.index("@linus"), streaks.index("@ada"))
        self.assertNotIn("@idle", streaks)

    def test_empty_week_and_empty_streaks(self):
        text = points.render_weekly_and_streaks({}, now=WEEK)
        self.assertIn("No players have scored this week yet.", text)
        self.assertIn("No active streaks right now.", text)
        self.assertNotIn("| Rank |", text)
        self.assertNotIn("| Player |", text)

    def test_streaks_remain_when_nobody_scored_this_week(self):
        board = {
            "linus": _player(
                5,
                8,
                [{"timestamp": "2026-12-10T12:00:00+00:00", "correct": True, "points": 8}],
            )
        }
        text = points.render_weekly_and_streaks(board, now=WEEK)
        self.assertIn("No players have scored this week yet.", text)
        self.assertIn("| @linus | 🔥🔥 5 | 8 points |", text)
        self.assertNotIn("| Rank |", text)

    def test_weekly_table_is_capped(self):
        board = {
            f"user{i}": _player(1, 1, [{"timestamp": "2026-12-18T00:00:00+00:00", "correct": True, "points": i + 1}])
            for i in range(12)
        }
        text = points.render_weekly_and_streaks(board, now=WEEK, limit=10)
        weekly = text.split("## 🔥 Active Streaks", 1)[0]
        rows = [line for line in weekly.splitlines() if line.startswith("| ") and line[2].isdigit()]
        self.assertEqual(len(rows), 10)


class IssueDateAndEnvTests(unittest.TestCase):
    def test_timestamp_indexes_both_date_formats(self):
        trivia = {
            "current": {
                "timestamp": "2026-12-18T03:00:00",
                "question": "Q",
                "options": {"A": "Yes", "B": "No", "C": "Maybe"},
                "correct_answer": "A",
                "difficulty": "Hard",
            },
            "history": [],
        }
        indexed = answers.index_trivia_by_date(trivia)
        self.assertIs(indexed["2026-12-18"], trivia["current"])
        self.assertIs(indexed["18.12.2026"], trivia["current"])

    def test_issue_env_is_data_not_a_script(self):
        body = "'; rm -rf /; $(reboot)\n**Trivia Date:** 2026-12-18"
        issue = answers.read_issue_from_env(
            {
                "ISSUE_NUMBER": "12",
                "ISSUE_TITLE": "Trivia Answer A",
                "ISSUE_BODY": body,
                "ISSUE_AUTHOR": "Ada-Lovelace",
            }
        )
        self.assertEqual(issue["body"], body)
        self.assertEqual(issue["number"], 12)
        self.assertEqual(answers.parse_answer_from_issue(issue), "A")
        self.assertEqual(answers.parse_trivia_date_from_issue(issue), "2026-12-18")

    def test_issue_env_rejects_bad_author_and_number(self):
        with self.assertRaises(ValueError):
            answers.read_issue_from_env(
                {
                    "ISSUE_NUMBER": "2",
                    "ISSUE_TITLE": "Trivia Answer A",
                    "ISSUE_BODY": "x",
                    "ISSUE_AUTHOR": "bad login",
                }
            )
        with self.assertRaises(ValueError):
            answers.read_issue_from_env(
                {
                    "ISSUE_NUMBER": "0",
                    "ISSUE_TITLE": "Trivia Answer A",
                    "ISSUE_BODY": "x",
                    "ISSUE_AUTHOR": "ada",
                }
            )
        with self.assertRaises(ValueError):
            answers.read_issue_from_env({"ISSUE_TITLE": "Trivia Answer A"})


class ReadmeRenderTests(unittest.TestCase):
    def _trivia(self):
        return {
            "timestamp": "2026-12-18T00:00:00",
            "question": "Which control blocks public blob access?",
            "options": {"A": "A private container", "B": "A public IP", "C": "A DNS record"},
            "correct_answer": "A",
            "explanation": "Because.",
            "category": "cloud",
            "difficulty": "hard",
        }

    def test_render_includes_featured_projects_weekly_table_and_difficulty(self):
        text = daily_trivia.render_readme_document(
            today="18.12.2026",
            daily_fact="A fact.",
            current_trivia=self._trivia(),
            answer_links={"A": "https://example.test/a", "B": "https://example.test/b", "C": "https://example.test/c"},
            leaderboard={},
            yesterday_stats="",
        )
        self.assertIn(FEATURED_PROJECTS_SECTION.strip(), text)
        self.assertEqual(text.count("<!-- featured-projects:start -->"), 1)
        self.assertIn("https://github.com/NotTo60/HAI", text)
        self.assertIn("https://github.com/NotTo60/Azure-Office-Domain", text)
        self.assertIn("img.shields.io", text)
        self.assertIn("Python remote connection and tunneling library.", text)
        self.assertIn("Azure office Terraform IaC.", text)
        self.assertIn("**☁️ Cloud** · **Hard** · **Worth:** 3 points", text)
        self.assertIn("No players have scored this week yet.", text)
        self.assertIn("No active streaks right now.", text)
        self.assertIn("Easy 1 point, Medium 2 points, Hard 3 points", text)

    def test_daily_update_keeps_featured_projects(self):
        trivia_data = {"current": self._trivia(), "history": []}
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "README.md"
            with patch.object(daily_trivia, "get_todays_fact", return_value={"fact": "A fact."}), patch(
                "core.daily_facts.load_daily_facts", return_value={}
            ):
                daily_trivia.update_readme(trivia_data, {}, readme_path=str(path))
                once = path.read_text()
                daily_trivia.update_readme(trivia_data, {}, readme_path=str(path))
                twice = path.read_text()
        self.assertEqual(once, twice)
        self.assertEqual(twice.count("## 📌 Featured Projects"), 1)
        self.assertIn("NotTo60/HAI", twice)
        self.assertIn("NotTo60/Azure-Office-Domain", twice)
        self.assertIn("## 📅 Weekly Leaderboard", twice)
        self.assertIn("## 🔥 Active Streaks", twice)

    def test_committed_readme_keeps_the_profile_sections(self):
        readme = (ROOT / "README.md").read_text()
        self.assertIn(FEATURED_PROJECTS_SECTION.strip(), readme)
        self.assertEqual(readme.count("<!-- featured-projects:start -->"), 1)
        self.assertEqual(readme.count("<!-- featured-projects:end -->"), 1)
        self.assertIn("No players have scored this week yet.", readme)
        self.assertIn("No active streaks right now.", readme)
        self.assertIn("https://img.shields.io/badge/Python-3776AB", readme)


class SchemaTests(unittest.TestCase):
    def test_fresh_database_roundtrips_category_and_difficulty(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = TriviaDatabase(db_path=str(Path(tmp) / "trivia.db"))
            self.assertEqual(db.get_schema_version(), 2)
            stamp = "2026-12-18T00:00:00"
            db.update_trivia_questions(
                {
                    stamp: {
                        "question": "What does CPU stand for?",
                        "options": {"A": "Central Processing Unit", "B": "Nope", "C": "Neither"},
                        "correct_answer": "A",
                        "explanation": "It executes instructions.",
                        "category": "Programming",
                        "difficulty": "Easy",
                        "base_points": 1,
                    }
                }
            )
            loaded = db.get_trivia_questions()[stamp]
        self.assertEqual(loaded["category"], "Programming")
        self.assertEqual(loaded["difficulty"], "Easy")
        self.assertEqual(loaded["base_points"], 1)
        self.assertEqual(loaded["options"]["A"], "Central Processing Unit")

    def test_version_one_database_gains_the_new_columns(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "legacy.db"
            with sqlite3.connect(path) as conn:
                conn.execute(
                    """
                    CREATE TABLE trivia_questions (
                        timestamp TEXT PRIMARY KEY,
                        question TEXT NOT NULL,
                        options TEXT NOT NULL,
                        correct_answer TEXT NOT NULL,
                        explanation TEXT
                    )
                    """
                )
                conn.execute(
                    "CREATE TABLE meta (id INTEGER PRIMARY KEY CHECK (id = 1), schema_version INTEGER NOT NULL)"
                )
                conn.execute("INSERT INTO meta (id, schema_version) VALUES (1, 1)")
                options = gzip.compress(json.dumps({"A": "Yes", "B": "No", "C": "Maybe"}).encode("utf-8"))
                conn.execute(
                    "INSERT INTO trivia_questions VALUES (?, ?, ?, ?, ?)",
                    ("2026-12-01T00:00:00", "Old question?", options, "A", "Because."),
                )
            db = TriviaDatabase(db_path=str(path))
            self.assertEqual(db.get_schema_version(), 2)
            with sqlite3.connect(path) as conn:
                columns = [row[1] for row in conn.execute("PRAGMA table_info(trivia_questions)")]
            self.assertIn("category", columns)
            self.assertIn("difficulty", columns)
            self.assertIn("base_points", columns)
            loaded = db.get_trivia_questions()["2026-12-01T00:00:00"]
            self.assertIsNone(loaded["category"])
            self.assertEqual(loaded["question"], "Old question?")


class WorkflowSafetyTests(unittest.TestCase):
    def test_run_scripts_do_not_interpolate_github_expressions(self):
        workflow_dir = ROOT / ".github" / "workflows"
        files = sorted(workflow_dir.glob("*.yml"))
        self.assertTrue(files)
        for path in files:
            _load_yaml(path.read_text())
            text = path.read_text()
            scripts = list(_iter_run_scripts(text))
            if "run:" in text:
                self.assertTrue(scripts, path.name)
            for script in scripts:
                self.assertNotIn("${{", script, path.name)
                self.assertNotIn("github.event.issue.body", script, path.name)
                self.assertNotIn("github.event.issue.title", script, path.name)

    def test_score_workflow_is_issues_opened_and_passes_issue_text_by_env(self):
        text = (ROOT / ".github" / "workflows" / "score-trivia-answer.yml").read_text()
        self.assertIn("types: [opened]", text)
        self.assertIn("ISSUE_TITLE:", text)
        self.assertIn("ISSUE_BODY:", text)
        self.assertIn("ISSUE_NUMBER:", text)
        self.assertIn("ISSUE_AUTHOR:", text)
        self.assertNotIn("pull_request_target", text)
        self.assertIn("python manage.py score-issue", text)

        yaml = _load_yaml(text)
        trigger = yaml.get("on", yaml.get(True))
        self.assertEqual(trigger["issues"]["types"], ["opened"])
        self.assertEqual(yaml["permissions"], {"contents": "read"})
        job = yaml["jobs"]["score"]
        self.assertEqual(job["permissions"], {"contents": "write", "issues": "write"})
        score_step = next(step for step in job["steps"] if step.get("id") == "score")
        joined = "\n".join(score_step["run"]) if isinstance(score_step["run"], list) else score_step["run"]
        self.assertNotIn("${{", joined)
        self.assertIn("github.event.issue.body", score_step["env"]["ISSUE_BODY"])
        self.assertIn("github.event.issue.title", score_step["env"]["ISSUE_TITLE"])


def _iter_run_scripts(text):
    lines = text.splitlines()
    index = 0
    while index < len(lines):
        line = lines[index]
        stripped = line.lstrip(" ")
        indent = len(line) - len(stripped)
        if stripped.startswith("run:"):
            rest = stripped[4:].strip()
            if rest in {"|", ">", "|-", ">-", "|+", ">+"}:
                block = []
                index += 1
                while index < len(lines):
                    nxt = lines[index]
                    if nxt.strip() == "":
                        block.append("")
                        index += 1
                        continue
                    nxt_indent = len(nxt) - len(nxt.lstrip(" "))
                    if nxt_indent <= indent:
                        break
                    block.append(nxt)
                    index += 1
                yield "\n".join(block)
                continue
            yield rest
        index += 1


def _load_yaml(text):
    import yaml

    class Loader(yaml.SafeLoader):
        pass

    # GitHub Actions uses `on` as a mapping key. PyYAML's YAML 1.1 rules
    # would otherwise turn that key into the boolean true.
    for first in list(Loader.yaml_implicit_resolvers):
        Loader.yaml_implicit_resolvers[first] = [
            (tag, pattern)
            for tag, pattern in Loader.yaml_implicit_resolvers[first]
            if tag != "tag:yaml.org,2002:bool"
        ]
    return yaml.load(text, Loader=Loader)


if __name__ == "__main__":
    unittest.main()
