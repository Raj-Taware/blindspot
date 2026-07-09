import os
from dotenv import load_dotenv

load_dotenv()

SLACK_BOT_TOKEN: str = os.environ.get("SLACK_BOT_TOKEN", "")
SLACK_APP_TOKEN: str = os.environ.get("SLACK_APP_TOKEN", "")
ANTHROPIC_API_KEY: str = os.environ.get("ANTHROPIC_API_KEY", "")
JUDGE_MODEL: str = os.getenv("JUDGE_MODEL", "claude-sonnet-4-6")
FAST_MODEL: str = os.getenv("FAST_MODEL", "claude-haiku-4-5-20251001")
K_PARAPHRASES: int = int(os.getenv("K_PARAPHRASES", "4"))
