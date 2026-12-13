"""Lightweight per-user in-memory session store."""

from __future__ import annotations

import time
from collections import OrderedDict
from dataclasses import dataclass, field

from bot.models import PromptResult


@dataclass
class UserSession:
    """Tracks a user's last uploaded image and prompt preferences."""

    user_id: int
    image_bytes: bytes | None = None
    mime_type: str = "image/jpeg"
    detail_level: str = "detailed"  # detailed | concise | ultra
    style_key: str = "original"
    language: str = "en"  # en | th
    custom_instruction: str = ""
    last_result: PromptResult | None = None
    updated_at: float = field(default_factory=time.time)

    @property
    def has_image(self) -> bool:
        return bool(self.image_bytes)


class SessionStore:
    """Bounded LRU in-memory session store to keep RAM safe on Render Free Tier."""

    def __init__(self, max_users: int = 100) -> None:
        self._max_users = max(1, max_users)
        self._sessions: OrderedDict[int, UserSession] = OrderedDict()

    def get(self, user_id: int) -> UserSession:
        session = self._sessions.get(user_id)
        if session is None:
            session = UserSession(user_id=user_id)
            self._sessions[user_id] = session
        else:
            self._sessions.move_to_end(user_id)
        session.updated_at = time.time()
        self._evict_if_needed()
        return session

    def set_image(
        self,
        user_id: int,
        image_bytes: bytes,
        mime_type: str = "image/jpeg",
        custom_instruction: str = "",
    ) -> UserSession:
        session = self.get(user_id)
        session.image_bytes = image_bytes
        session.mime_type = mime_type or "image/jpeg"
        session.custom_instruction = custom_instruction.strip()
        session.updated_at = time.time()
        return session

    def reset(self, user_id: int) -> None:
        self._sessions.pop(user_id, None)

    def _evict_if_needed(self) -> None:
        while len(self._sessions) > self._max_users:
            self._sessions.popitem(last=False)
