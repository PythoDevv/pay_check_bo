from __future__ import annotations
import os
from dataclasses import dataclass
from typing import List
from dotenv import load_dotenv

load_dotenv()


def _parse_ids(raw: str) -> List[int]:
    return [int(x.strip()) for x in raw.split(",") if x.strip()]


@dataclass(frozen=True)
class Config:
    bot_token: str
    database_url: str
    default_admin_ids: List[int]
    timezone: str

    @staticmethod
    def load() -> "Config":
        return Config(
            bot_token=os.environ["BOT_TOKEN"],
            database_url=os.environ["DATABASE_URL"],
            default_admin_ids=_parse_ids(os.environ.get("DEFAULT_ADMIN_IDS", "")),
            timezone=os.environ.get("TIMEZONE", "Asia/Tashkent"),
        )
