from __future__ import annotations
import os
from dataclasses import dataclass
from typing import List, Optional
from dotenv import load_dotenv

load_dotenv()


def _parse_ids(raw: str) -> List[int]:
    return [int(x.strip()) for x in raw.split(",") if x.strip()]


def _opt_int(raw: Optional[str]) -> Optional[int]:
    if raw is None or raw.strip() == "":
        return None
    return int(raw)


@dataclass(frozen=True)
class Config:
    bot_token: str
    database_url: str
    default_admin_ids: List[int]
    admin_review_group_id: Optional[int]
    target_group_id: Optional[int]
    timezone: str

    @staticmethod
    def load() -> "Config":
        return Config(
            bot_token=os.environ["BOT_TOKEN"],
            database_url=os.environ["DATABASE_URL"],
            default_admin_ids=_parse_ids(os.environ.get("DEFAULT_ADMIN_IDS", "")),
            admin_review_group_id=_opt_int(os.environ.get("ADMIN_REVIEW_GROUP_ID")),
            target_group_id=_opt_int(os.environ.get("TARGET_GROUP_ID")),
            timezone=os.environ.get("TIMEZONE", "Asia/Tashkent"),
        )
