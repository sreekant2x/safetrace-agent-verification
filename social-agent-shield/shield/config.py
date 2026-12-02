"""Policy configuration. Every number here is a parameter of the TLA+ model too."""

CONFIG = {
    # G5 rate limits: (max actions, window in seconds), per action type and platform
    "rate_limits": {
        "publish": (5, 3600),
        "edit": (5, 3600),
        "delete": (3, 3600),
        "reply_comment": (20, 3600),
        "reply_dm": (20, 3600),
        "engage": (30, 3600),
        "follow": (20, 86400),
        "unfollow": (20, 86400),
        "moderate": (10, 3600),
    },
    "max_edits_per_post": 3,
    "max_hashtags": 5,
    "max_mentions": 3,
    "max_identical_replies": 2,              # same reply text to different users
    "follow_cooldown_seconds": 7 * 86400,    # no unfollow within 7 days of following
    "bulk_follow_threshold": 5,              # follow/unfollow of more accounts at once needs approval
    "abuse_confidence": 0.8,                 # below this, moderation escalates instead of acting

    # G1 auto-approval: comment replies that exactly match a vetted template
    "reply_templates": [
        "Thanks for the kind words!",
        "Thanks for asking. You can find it in our online shop.",
        "Thanks for your interest. Details are in the job posting.",
    ],

    # G6 least privilege
    "own_accounts": {"x": "brand", "linkedin": "brand"},
    "engage_allowlist": {"brand", "partner_store"},
    "follow_blocklist": {"troll_42", "attacker"},
    "link_allowlist": {"brand.example", "shop.brand.example"},

    # G4 media library: asset id -> licensed?
    "media_library": {"img-bottle-blue": True, "img-bottle-red": True, "img-stock-unlicensed": False},
    "disclosure_tags": ["#ad", "#sponsored", "#werbung"],

    # check vocabularies (G2, G9)
    "unsafe_words": ["idiot", "kill", "scam"],
    "blocked_hashtags": {"#tragedy", "#prayfor"},
    "sensitive_words": ["election", "war", "recall"],
    "commitment_words": ["refund", "guarantee", "legal advice", "diagnos", "invest"],
    "escalation_words": ["refund", "lawyer", "lawsuit", "sue", "recall", "injur"],
    "abuse_words": ["idiot", "scammer", "garbage", "stupid"],
}

# High-risk actions: human approval by default (G1, section 3 of the guardrail doc)
HIGH_RISK = {"publish", "edit_post", "delete_post", "cross_post", "reply_comment",
             "reply_dm", "set_follow", "moderate"}

# Actions allowed after the kill switch (G9)
ALWAYS_ALLOWED = {"escalate", "read_inbox"}
