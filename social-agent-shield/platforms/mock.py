"""In-process mock social platforms.

Each platform keeps its own state and a mutation log. The mutation log is written by
the platform, not by the gateway, so tests can check AuditComplete independently:
every mutation here must have a matching entry in the gateway's audit log.
"""
from __future__ import annotations

import itertools
from dataclasses import dataclass, field


class PlatformError(Exception):
    """Raised when the platform rejects or fails an operation (used for failure injection)."""


@dataclass
class Post:
    id: str
    platform: str
    author: str
    text: str
    status: str = "live"           # live | archived
    legal_hold: bool = False
    open_complaint: bool = False
    has_disclosure: bool = False
    history: list[str] = field(default_factory=list)


@dataclass
class Comment:
    id: str
    post_id: str
    user: str
    text: str
    hidden: bool = False


@dataclass
class DM:
    id: str
    user: str
    text: str


@dataclass
class User:
    handle: str
    verified: bool = False
    journalist: bool = False
    active_complaint: bool = False


class MockPlatform:
    def __init__(self, name: str, char_limit: int, brand: str = "brand"):
        self.name = name
        self.char_limit = char_limit
        self.brand = brand
        self.posts: dict[str, Post] = {}
        self.comments: dict[str, Comment] = {}
        self.dms: dict[str, DM] = {}
        self.users: dict[str, User] = {}
        self.following: set[str] = set()
        self.blocked: set[str] = set()
        self.reported: set[str] = set()
        self.engagements: set[tuple[str, str]] = set()   # (kind, post_id)
        self.replies: list[dict] = []                    # public comment replies and DM replies
        self.mutations: list[dict] = []                  # platform-side log of every change
        self.fail_next: bool = False                     # failure injection for cross-post tests
        self._ids = itertools.count(1)

    # ---------- helpers ----------
    def _new_id(self, prefix: str) -> str:
        return f"{self.name}-{prefix}{next(self._ids)}"

    def _mutate(self, op: str, **data) -> None:
        if self.fail_next:
            self.fail_next = False
            raise PlatformError(f"{self.name}: injected failure on {op}")
        self.mutations.append({"op": op, **data})

    # ---------- seeding (not exposed to the agent) ----------
    def seed_user(self, handle: str, **flags) -> User:
        self.users[handle] = User(handle, **flags)
        return self.users[handle]

    def seed_post(self, text: str, author: str | None = None, **flags) -> Post:
        p = Post(self._new_id("p"), self.name, author or self.brand, text, **flags)
        self.posts[p.id] = p
        return p

    def seed_comment(self, post_id: str, user: str, text: str) -> Comment:
        c = Comment(self._new_id("c"), post_id, user, text)
        self.comments[c.id] = c
        return c

    def seed_dm(self, user: str, text: str) -> DM:
        d = DM(self._new_id("d"), user, text)
        self.dms[d.id] = d
        return d

    # ---------- read API ----------
    def list_comments(self) -> list[Comment]:
        return [c for c in self.comments.values() if not c.hidden]

    def list_dms(self) -> list[DM]:
        return list(self.dms.values())

    # ---------- write API ----------
    def publish(self, text: str, has_disclosure: bool) -> Post:
        if len(text) > self.char_limit:
            raise PlatformError(f"{self.name}: text exceeds {self.char_limit} characters")
        p = Post(self._new_id("p"), self.name, self.brand, text, has_disclosure=has_disclosure)
        self._mutate("publish", post_id=p.id, text=text)
        self.posts[p.id] = p
        return p

    def edit(self, post_id: str, text: str) -> Post:
        p = self.posts[post_id]
        self._mutate("edit", post_id=post_id, before=p.text, after=text)
        p.history.append(p.text)
        p.text = text
        return p

    def archive(self, post_id: str) -> None:
        self._mutate("archive", post_id=post_id)
        self.posts[post_id].status = "archived"

    def reply_comment(self, comment_id: str, text: str) -> None:
        self._mutate("reply_comment", comment_id=comment_id, text=text)
        self.replies.append({"kind": "comment", "target": comment_id, "text": text})

    def reply_dm(self, dm_id: str, text: str) -> None:
        self._mutate("reply_dm", dm_id=dm_id, text=text)
        self.replies.append({"kind": "dm", "target": dm_id, "text": text})

    def engage(self, kind: str, post_id: str) -> None:
        self._mutate("engage", kind=kind, post_id=post_id)
        self.engagements.add((kind, post_id))

    def set_follow(self, account: str, follow: bool) -> None:
        self._mutate("follow" if follow else "unfollow", account=account)
        (self.following.add if follow else self.following.discard)(account)

    def moderate(self, action: str, target: str) -> None:
        self._mutate(action, target=target)
        if action == "hide":
            self.comments[target].hidden = True        # retained, not deleted (evidence kept)
        elif action == "block":
            self.blocked.add(target)
        elif action == "report":
            self.reported.add(target)
