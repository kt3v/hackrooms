from __future__ import annotations


class DirectorError(Exception):
    def __init__(self, code: str, detail: str, next_action: str = "listen", **extra: object):
        super().__init__(detail)
        self.code = code
        self.detail = detail
        self.next_action = next_action
        self.extra = extra

    def as_card(self) -> dict:
        return {
            "ok": False,
            "error": self.code,
            "detail": self.detail,
            "next_action": self.next_action,
            **self.extra,
        }
