import os

# OpenAI Configuration
OPENAI_API_KEY = os.getenv('OPENAI_API_KEY')

# GitHub Configuration
GITHUB_TOKEN = os.getenv('GITHUB_TOKEN')
GITHUB_USERNAME = os.getenv('GITHUB_USERNAME')
GITHUB_REPO = os.getenv('GITHUB_REPO')

# Config validation
REQUIRED_ENV_VARS = [
    ('OPENAI_API_KEY', OPENAI_API_KEY),
    ('GITHUB_TOKEN', GITHUB_TOKEN),
    ('GITHUB_USERNAME', GITHUB_USERNAME),
    ('GITHUB_REPO', GITHUB_REPO),
]

def validate_config():
    """Check the full env set. Not called at import.

    The daily workflow injects each secret only into the steps that use it,
    so importing this module must succeed when some of these are unset.
    Callers that need a value check it at the point of use.
    """
    missing = [name for name, value in REQUIRED_ENV_VARS if not value]
    if missing:
        raise RuntimeError(f"Missing required environment variables: {', '.join(missing)}")

# Daily "Did You Know?" Fact Sources
DAILY_FACT_SOURCES = {
    "random_facts": "https://uselessfacts.jsph.pl/api/v2/facts/random",
    "joke_facts": "https://v2.jokeapi.dev/joke/Any?safe-mode",
    "quote_facts": "https://api.quotable.io/random",
    "word_facts": "https://api.dictionaryapi.dev/api/v2/entries/en/",
    "weather_facts": "https://api.openweathermap.org/data/2.5/weather",
    "time_facts": "https://worldtimeapi.org/api/timezone/",
    "country_facts": "https://restcountries.com/v3.1/name/",
    "food_facts": "https://www.themealdb.com/api/json/v1/1/random.php",
    "book_facts": "https://openlibrary.org/works/",
    "movie_facts": "http://www.omdbapi.com/"
}

# Trivia Configuration
# Security, Cloud, Programming, Tech History, and General sit alongside the
# older general-knowledge topics. The generator normalizes these to display labels.
TRIVIA_CATEGORIES = [
    "security", "cloud", "programming", "tech_history", "general",
    "science", "history", "geography", "literature", "sports",
    "entertainment", "technology", "nature", "art", "music",
    "space", "animals", "human_body", "oceans", "mountains",
    "inventions", "discoveries", "records", "extremes", "mysteries"
]

# Daily Fact Categories for "Did You Know?"
DAILY_FACT_CATEGORIES = [
    "science", "history", "nature", "technology", "space", "animals", 
    "human_body", "geography", "culture", "food", "language", "art",
    "music", "sports", "inventions", "discoveries", "records", "mysteries",
    "weather", "time", "countries", "books", "movies", "random"
]

# File paths
TRIVIA_FILE = os.path.join(os.path.dirname(__file__), "..", "data", "trivia.json")
LEADERBOARD_FILE = os.path.join(os.path.dirname(__file__), "..", "data", "leaderboard.json")
DAILY_FACTS_FILE = os.path.join(os.path.dirname(__file__), "..", "data", "daily_facts.json")

# Centralized file paths and flag names
DB_DIR = os.path.join(os.path.dirname(__file__), "..", "data")
DB_PATH = os.path.join(DB_DIR, "trivia.db")
DB_COMPRESSED_PATH = os.path.join(DB_DIR, "trivia_database.db.gz")
DB_CHANGED_FLAG = os.path.join(os.path.dirname(__file__), "..", ".db_changed")
README_PATH = os.path.join(os.path.dirname(__file__), "..", "..", "README.md")

# Streak configuration
MIN_STREAK_FOR_LEADERBOARD = 1
MAX_LEADERBOARD_ENTRIES = 10

# API Request Configuration
API_TIMEOUT = 10  # seconds
MAX_RETRIES = 3

# Trivia Generation Settings
MAX_TOKENS = 400
TEMPERATURE = 0.8
# Auto-detect latest model
def get_latest_model():
    """Get the latest available GPT model"""
    api_key = os.getenv('OPENAI_API_KEY')
    if not api_key:
        return "gpt-4o-mini"
    try:
        from openai import OpenAI
        client = OpenAI(api_key=api_key, max_retries=0, timeout=10)
        models = client.models.list()
        
        # Priority order for latest models
        latest_models = [
            "gpt-4o",           # Latest flagship model
            "gpt-4o-mini",      # Latest mini model
            "gpt-4-turbo",      # Previous flagship
            "gpt-3.5-turbo"     # Fallback
        ]
        
        available_models = [model.id for model in models.data]
        
        for model in latest_models:
            if model in available_models:
                return model
        
        return "gpt-4o-mini"  # Default fallback
    except Exception:
        return "gpt-4o-mini"  # Fallback if API call fails

MODEL = get_latest_model()

# GitHub Issue Configuration
ISSUE_LABEL = "trivia"
ISSUE_TEMPLATE = "🎯 Just click 'Submit new issue' to submit your answer! No need to change anything else - your choice is already in the title! 🚀\n\n**Answer:** {answer_text}"

# Display Configuration
EMOJI_MAPPING = {
    "security": "🔐",
    "cloud": "☁️",
    "programming": "💻",
    "tech_history": "📜",
    "general": "💡",
    "science": "🔬",
    "history": "📚",
    "geography": "🌍",
    "literature": "📖",
    "sports": "⚽",
    "entertainment": "🎬",
    "technology": "💻",
    "nature": "🌿",
    "art": "🎨",
    "music": "🎵",
    "space": "🚀",
    "animals": "🐾",
    "human_body": "🧬",
    "oceans": "🌊",
    "mountains": "⛰️",
    "inventions": "💡",
    "discoveries": "🔍",
    "records": "🏆",
    "extremes": "🔥",
    "mysteries": "🔮",
    "culture": "🏛️",
    "food": "🍕",
    "language": "🗣️",
    "weather": "🌤️",
    "time": "⏰",
    "countries": "🏳️",
    "books": "📚",
    "movies": "🎭",
    "random": "🎲"
}

# Response Messages
CORRECT_MESSAGES = [
    "🎉 **WOW! You're absolutely right!**",
    "🌟 **AMAZING! You nailed it!**",
    "🔥 **INCREDIBLE! Perfect answer!**",
    "💫 **FANTASTIC! You're on fire!**",
    "🚀 **OUTSTANDING! You're unstoppable!**"
]

INCORRECT_MESSAGES = [
    "❌ **Oh no! That's not quite right.**",
    "😅 **Not this time, but great try!**",
    "🤔 **Close, but not quite!**",
    "💭 **Interesting guess, but...**",
    "🎯 **Almost there, but not quite!**"
]

# Daily Fact Templates
DAILY_FACT_TEMPLATES = [
    "Did you know? {fact}",
    "Fun fact: {fact}",
    "Here's something interesting: {fact}",
    "Today's discovery: {fact}",
    "Mind-blowing fact: {fact}",
    "Amazing discovery: {fact}",
    "Incredible fact: {fact}",
    "Fascinating tidbit: {fact}",
    "Surprising fact: {fact}",
    "Little known fact: {fact}"
]

# Pinned profile projects. The daily README rewrite always emits this block, so the
# section survives update_readme instead of being dropped when the file is replaced.
FEATURED_PROJECTS_SECTION = """<!-- featured-projects:start -->
## 📌 Featured Projects

### [HAI](https://github.com/NotTo60/HAI)

Python remote connection and tunneling library.

[![Python](https://img.shields.io/badge/Python-3776AB?style=flat-square&logo=python&logoColor=white)](https://github.com/NotTo60/HAI)
[![Stars](https://img.shields.io/github/stars/NotTo60/HAI?style=flat-square)](https://github.com/NotTo60/HAI)

### [Azure-Office-Domain](https://github.com/NotTo60/Azure-Office-Domain)

Azure office Terraform IaC.

[![Terraform](https://img.shields.io/badge/Terraform-7B42BC?style=flat-square&logo=terraform&logoColor=white)](https://github.com/NotTo60/Azure-Office-Domain)
[![Azure](https://img.shields.io/badge/Azure-0078D4?style=flat-square&logo=microsoftazure&logoColor=white)](https://github.com/NotTo60/Azure-Office-Domain)
[![Stars](https://img.shields.io/github/stars/NotTo60/Azure-Office-Domain?style=flat-square)](https://github.com/NotTo60/Azure-Office-Domain)
<!-- featured-projects:end -->
"""

# README Content Templates
README_TEMPLATE = """
# 🧠 Daily trivia. Unknown facts. One leaderboard.

👋 Welcome to my GitHub! Every day, unlock a surprising fact and test your brain with a fresh trivia challenge — beat the streak, top the leaderboard! 🧠🔥

{featured_projects}
---

## 💡 Did You Know? • {today}

{daily_fact}

---

## 🎯 Today's Trivia • {today}

**{emoji} {category_label}** · **{difficulty}** · **Worth:** {question_points}

**{question}**

**Options:**
- **[Answer A]({answer_link_a})** - {option_a}
- **[Answer B]({answer_link_b})** - {option_b}
- **[Answer C]({answer_link_c})** - {option_c}

📝 *Click a button above to submit your answer!*

---

## 🏆 Leaderboard

| Rank | User | Streak | Points | Total Correct | Day Joined |
|------|------|--------|--------|---------------|------------|
{leaderboard_rows}
{no_participants_row}
---

{weekly_and_streaks}{yesterday_stats}{how_to_play}{points_system}
*Questions and facts are automatically generated daily at 12:00 AM UTC!*"""

YESTERDAY_STATS_TEMPLATE = """
### 📊 Yesterday's Results • {yesterday_date}

**Question:** {question}
**Correct Answer:** {correct_letter}) {correct_text} ([Wikipedia]({wiki_link}))
**Explanation:** {explanation}
"""

HOW_TO_PLAY_TEMPLATE = """
## 🎮 How to Play

1. **Read the daily trivia question** above
2. **Click one of the answer options** (A, B, or C)
3. **Submit your answer** via the GitHub issue that opens
4. **Check back tomorrow** to see if you were correct and view the leaderboard!
"""

POINTS_SYSTEM_TEMPLATE = """
## 🔥 Points & Streak System

- **Correct Answer:** Easy 1 point, Medium 2 points, Hard 3 points
- **3-Day Streak:** +1 bonus point (every 3, 6, 9, 12, ... days)
- **6-Day Streak:** +1 bonus point (every 6, 12, 18, ... days)
  - Both streak bonuses stack on the difficulty points. An Easy answer on day 6, 12, 18, ... is worth 3 points.
- **Wrong Answer:** Streak resets to 0
- **Miss a Day:** Streak continues (no penalty)
- **Leaderboard:** Top {max_leaderboard_entries} users with highest total points
- **Weekly Leaderboard:** Points from correct answers since Monday 00:00 UTC
---
"""

# GitHub Actions Schedule
DAILY_CRON = "0 0 * * *"  # Daily at midnight UTC
HOURLY_CRON = "0 * * * *"  # Every hour (for testing)
WEEKLY_CRON = "0 0 * * 1"  # Weekly on Monday

# Timezone and Grace Period Settings
TIMEZONE = "UTC"  # Default timezone for date calculations
GRACE_PERIOD_HOURS = 2  # Grace period for timezone differences

# Date Format Settings
DATE_FORMAT = "%d.%m.%Y"  # DD.MM.YYYY format
DATETIME_FORMAT = "%d.%m.%Y %H:%M:%S"  # DD.MM.YYYY HH:MM:SS format 