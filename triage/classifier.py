"""Keyword-based ticket classification and priority scoring.

The rules are intentionally transparent: every decision can be explained by
the keywords that matched, which is how a human triage analyst would justify
routing a ticket. No machine learning, no external dependencies.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

CATEGORY_KEYWORDS: dict[str, tuple[str, ...]] = {
    "authentication": ("password", "login", "log in", "sign in", "mfa", "2fa",
                       "locked out", "sso", "access denied", "permission"),
    "network": ("vpn", "wifi", "wi-fi", "internet", "network", "dns",
                "connection drops", "slow connection", "ethernet"),
    "hardware": ("laptop", "monitor", "keyboard", "mouse", "printer",
                 "battery", "screen", "dock", "headset", "won't turn on"),
    "software": ("crash", "error", "bug", "freeze", "not responding",
                 "update failed", "install", "application", "app closes"),
    "email": ("outlook", "email", "mailbox", "spam", "calendar invite",
              "shared mailbox"),
    "account": ("new hire", "onboarding", "offboarding", "account setup",
                "deactivate", "license", "licence"),
}

URGENCY_KEYWORDS: dict[str, int] = {
    "outage": 40, "down for everyone": 40, "cannot work": 30,
    "can't work": 30, "urgent": 25, "asap": 20, "deadline today": 25,
    "customer facing": 15, "executive": 15, "entire team": 25,
    "whole department": 25, "security": 20, "data loss": 35,
    "locked out": 20, "swelling": 25, "safety": 25, "bounces": 5,
    "new hire": 10, "crash": 10, "drops": 10,
}

IMPACT_KEYWORDS: dict[str, int] = {
    "everyone": 30, "entire team": 25, "whole department": 25,
    "multiple users": 20, "several people": 15, "my team": 15,
    "just me": 0, "only me": 0,
}

# SLA target in hours by priority, a common help-desk convention.
SLA_HOURS = {"P1": 4, "P2": 8, "P3": 24, "P4": 72}

# Routing rules: which team owns each category. General tickets stay
# with the service desk until a human reclassifies them.
TEAM_ROUTING = {
    "authentication": "Identity and Access",
    "network": "Network Operations",
    "hardware": "Desktop Support",
    "software": "Application Support",
    "email": "Messaging Support",
    "account": "Identity and Access",
    "general": "Service Desk",
}


def route_for(category: str) -> str:
    """Return the team that owns a category, Service Desk if unknown."""
    return TEAM_ROUTING.get(category, "Service Desk")


@dataclass
class Classification:
    category: str
    priority: str
    score: int
    matched: list[str] = field(default_factory=list)
    team: str = "Service Desk"


def _contains(text: str, phrase: str) -> bool:
    return re.search(r"\b" + re.escape(phrase) + r"\b", text) is not None


def classify(subject: str, body: str = "") -> Classification:
    """Return category, priority (P1-P4), score, and matched keywords."""
    text = f"{subject} {body}".lower()

    best_category, best_hits = "general", []
    for category, keywords in CATEGORY_KEYWORDS.items():
        hits = [kw for kw in keywords if _contains(text, kw)]
        if len(hits) > len(best_hits):
            best_category, best_hits = category, hits

    score = 10  # every ticket starts with a baseline
    matched = list(best_hits)
    for phrase, points in {**URGENCY_KEYWORDS, **IMPACT_KEYWORDS}.items():
        if _contains(text, phrase):
            score += points
            matched.append(phrase)
    score = min(score, 100)

    if score >= 70:
        priority = "P1"
    elif score >= 45:
        priority = "P2"
    elif score >= 25:
        priority = "P3"
    else:
        priority = "P4"

    return Classification(best_category, priority, score, matched,
                          route_for(best_category))
