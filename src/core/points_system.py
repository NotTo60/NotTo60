#!/usr/bin/env python3
"""
Points System Module - Handles streak bonuses, difficulty points, and leaderboard rendering.
"""

from datetime import datetime, timedelta, timezone

# Base points for a correct answer. Streak bonuses stack on top.
# Callers that omit difficulty keep the historical 1-point base.
DIFFICULTY_POINTS = {
    "Easy": 1,
    "Medium": 2,
    "Hard": 3,
}

_DIFFICULTY_ALIASES = {
    "easy": "Easy",
    "e": "Easy",
    "medium": "Medium",
    "med": "Medium",
    "normal": "Medium",
    "hard": "Hard",
    "difficult": "Hard",
    "h": "Hard",
}

# Display labels for generator categories, including the profile trivia set
# (Security, Cloud, Programming, Tech History, General) and the older topics.
_CATEGORY_LABELS = {
    "science": "Science",
    "history": "History",
    "geography": "Geography",
    "literature": "Literature",
    "sports": "Sports",
    "entertainment": "Entertainment",
    "technology": "Technology",
    "nature": "Nature",
    "art": "Art",
    "music": "Music",
    "space": "Space",
    "animals": "Animals",
    "human_body": "Human Body",
    "oceans": "Oceans",
    "mountains": "Mountains",
    "inventions": "Inventions",
    "discoveries": "Discoveries",
    "records": "Records",
    "extremes": "Extremes",
    "mysteries": "Mysteries",
    "general": "General",
    "security": "Security",
    "cloud": "Cloud",
    "programming": "Programming",
    "tech_history": "Tech History",
}

_CATEGORY_ALIASES = {
    "cybersecurity": "Security",
    "cyber security": "Security",
    "infosec": "Security",
    "tech history": "Tech History",
    "technology history": "Tech History",
    "history of technology": "Tech History",
    "general knowledge": "General",
}


def coerce_difficulty(value):
    """Return Easy, Medium, or Hard, or None when the value is missing or unknown."""
    if value is None:
        return None
    key = str(value).strip().lower()
    if not key:
        return None
    return _DIFFICULTY_ALIASES.get(key)


def normalize_difficulty(value, default="Medium"):
    """Parse a difficulty label. Unknown and empty values use default."""
    return coerce_difficulty(value) or default


def normalize_category(value):
    """Parse a trivia category into a display label. Unknown values are General."""
    if value is None:
        return "General"
    key = " ".join(str(value).strip().lower().replace("-", " ").replace("_", " ").split())
    if not key:
        return "General"
    if key in _CATEGORY_ALIASES:
        return _CATEGORY_ALIASES[key]
    underscored = key.replace(" ", "_")
    if underscored in _CATEGORY_LABELS:
        return _CATEGORY_LABELS[underscored]
    if key in _CATEGORY_LABELS:
        return _CATEGORY_LABELS[key]
    for label in _CATEGORY_LABELS.values():
        if key == label.lower():
            return label
    return "General"


def points_for_difficulty(difficulty):
    """Base points for a difficulty label. Unknown labels use Medium."""
    return DIFFICULTY_POINTS[normalize_difficulty(difficulty)]


def apply_trivia_metadata(trivia, fallback_category=None, fallback_difficulty=None):
    """Copy a question and attach a parsed category, difficulty, and base points.

    Model output wins when it parses. Missing or unknown fields use the fallbacks,
    then General / Medium.
    """
    data = dict(trivia or {})
    options = data.get("options")
    if isinstance(options, dict):
        data["options"] = dict(options)
    chosen = coerce_difficulty(data.get("difficulty"))
    if chosen is None:
        chosen = coerce_difficulty(fallback_difficulty) or "Medium"
    raw_category = data.get("category")
    if raw_category is None or str(raw_category).strip() == "":
        raw_category = fallback_category
    data["difficulty"] = chosen
    data["category"] = normalize_category(raw_category)
    data["base_points"] = points_for_difficulty(chosen)
    return data


def calculate_points_for_streak(streak, difficulty=None):
    """
    Calculate points based on streak length with the bonus system:
    - Base points: 1 when difficulty is omitted (historical scoring), otherwise
      Easy 1 / Medium 2 / Hard 3
    - +1 bonus point for every 3-day streak (3, 6, 9, ...)
    - +1 bonus point for every 6-day streak (6, 12, 18, ...)
    - At 6, 12, 18, ... both bonuses apply. An Easy answer is worth 3 there.
    """
    if streak <= 0:
        return 0
    if difficulty is None:
        points = 1
    else:
        points = points_for_difficulty(difficulty)
    if streak % 3 == 0:
        points += 1
    if streak % 6 == 0:
        points += 1
    return points

def get_streak_bonus_info(streak, difficulty=None):
    """
    Get information about current streak and next bonus milestones for 3 and 6 day streaks
    """
    current_points = calculate_points_for_streak(streak, difficulty)
    # Next 3-day bonus
    if streak % 3 == 0:
        next_3_day = 3
    else:
        next_3_day = 3 - (streak % 3)
    # Next 6-day bonus
    if streak % 6 == 0:
        next_6_day = 6
    else:
        next_6_day = 6 - (streak % 6)
    return {
        'current_points': current_points,
        'next_3_day_bonus': next_3_day,
        'next_6_day_bonus': next_6_day,
        'has_3_day_bonus': streak % 3 == 0 and streak > 0,
        'has_6_day_bonus': streak % 6 == 0 and streak > 0
    }

def format_points_display(points):
    """Format points for display in leaderboard"""
    if points == 1:
        return "1 point"
    else:
        return f"{points} points"

def get_streak_emoji(streak):
    """Get appropriate emoji for streak length"""
    if streak == 0:
        return "❄️"
    elif streak < 3:
        return "🔥"
    elif streak < 7:
        return "🔥🔥"
    elif streak < 14:
        return "🔥🔥🔥"
    elif streak < 21:
        return "🔥🔥🔥🔥"
    else:
        return "🔥🔥🔥🔥🔥"


def parse_flexible_date(value):
    """Parse an ISO timestamp or a DD.MM.YYYY / YYYY-MM-DD date as UTC."""
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    parsed = None
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        parsed = None
    if parsed is None:
        for fmt, size in (
            ("%Y-%m-%d", 10),
            ("%d.%m.%Y", 10),
            ("%d.%m.%Y %H:%M:%S", 19),
        ):
            try:
                parsed = datetime.strptime(text[:size], fmt)
                break
            except ValueError:
                continue
    if parsed is None:
        return None
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def iter_date_keys(value):
    """Date strings that should match a stored trivia timestamp."""
    parsed = parse_flexible_date(value)
    if parsed is None:
        if value is not None and str(value).strip():
            return [str(value).strip()]
        return []
    return [parsed.strftime("%Y-%m-%d"), parsed.strftime("%d.%m.%Y")]


def current_week_bounds(now=None):
    """Monday 00:00 UTC inclusive through the next Monday exclusive."""
    if now is None:
        now = datetime.now(timezone.utc)
    elif now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    else:
        now = now.astimezone(timezone.utc)
    start = (now - timedelta(days=now.weekday())).replace(
        hour=0, minute=0, second=0, microsecond=0
    )
    return start, start + timedelta(days=7)


def _as_int(value, default=0):
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _cell(value):
    text = str(value).replace("|", "\\|").replace("\n", " ").strip()
    return text or "player"


def weekly_score(stats, start, end):
    """Points and correct-answer count for one player inside [start, end)."""
    points = 0
    correct = 0
    history = stats.get("answer_history") or []
    if not isinstance(history, list):
        return 0, 0
    for record in history:
        if not isinstance(record, dict) or not record.get("correct"):
            continue
        when = parse_flexible_date(record.get("timestamp") or record.get("date"))
        if when is None or when < start or when >= end:
            continue
        correct += 1
        raw_points = record.get("points")
        if raw_points is None:
            points += 1
        else:
            points += _as_int(raw_points, 1)
    return points, correct


def _ranked_weekly(leaderboard, start, end, limit):
    rows = []
    if not isinstance(leaderboard, dict):
        return rows
    for username, stats in leaderboard.items():
        if not isinstance(stats, dict):
            continue
        points, correct = weekly_score(stats, start, end)
        if points > 0:
            rows.append((str(username), points, correct))
    rows.sort(key=lambda item: (-item[1], -item[2], item[0].lower()))
    return rows[:limit]


def _active_streaks(leaderboard, limit):
    rows = []
    if not isinstance(leaderboard, dict):
        return rows
    for username, stats in leaderboard.items():
        if not isinstance(stats, dict):
            continue
        streak = _as_int(stats.get("current_streak"))
        if streak <= 0:
            continue
        rows.append((str(username), streak, _as_int(stats.get("total_points"))))
    rows.sort(key=lambda item: (-item[1], -item[2], item[0].lower()))
    return rows[:limit]


def render_weekly_and_streaks(leaderboard, now=None, limit=10):
    """Markdown for the weekly leaderboard and the active-streaks table.

    Players with no points in the current UTC week get an empty-state sentence
    instead of a blank table. Streaks are listed separately and stay visible
    when nobody has scored yet this week.
    """
    start, end = current_week_bounds(now)
    sunday = end - timedelta(days=1)
    week_label = (
        f"Week of {start.strftime('%d.%m.%Y')} – {sunday.strftime('%d.%m.%Y')} (UTC)"
    )
    lines = [
        "## 📅 Weekly Leaderboard",
        "",
        week_label,
        "",
    ]
    ranked = _ranked_weekly(leaderboard, start, end, limit)
    if not ranked:
        lines.append(
            "*No players have scored this week yet. "
            "Answer today's trivia to claim the first spot.*"
        )
    else:
        lines.append("| Rank | Player | Weekly Points | Correct |")
        lines.append("|------|--------|---------------|---------|")
        for rank, (username, points, correct) in enumerate(ranked, 1):
            lines.append(
                f"| {rank} | @{_cell(username)} | {format_points_display(points)} | {correct} |"
            )
    lines.extend(["", "## 🔥 Active Streaks", ""])
    streaks = _active_streaks(leaderboard, limit)
    if not streaks:
        lines.append("*No active streaks right now. A correct answer starts one.*")
    else:
        lines.append("| Player | Streak | Total Points |")
        lines.append("|--------|--------|--------------|")
        for username, streak, total_points in streaks:
            emoji = get_streak_emoji(streak)
            lines.append(
                f"| @{_cell(username)} | {emoji} {streak} | {format_points_display(total_points)} |"
            )
    lines.extend(["", "---"])
    return "\n".join(lines) + "\n"
