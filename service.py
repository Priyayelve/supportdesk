"""Ticket triage and continuous-clock service targets."""

import json
import re
from datetime import timedelta
from urllib import request
from urllib.parse import urlsplit

DEFAULTS = {
    "Critical": [15, 240],
    "High": [60, 480],
    "Medium": [240, 1440],
    "Low": [480, 4320],
}
SIGNALS = {
    "VPN": ("vpn", "tunnel", "remote desktop", "gateway"),
    "Account Access": (
        "password",
        "login",
        "account",
        "sign in",
        "mfa",
        "locked",
        "access denied",
        "permissions",
        "reset",
    ),
    "Hardware": (
        "printer",
        "monitor",
        "keyboard",
        "screen",
        "dock",
        "laptop",
        "display",
        "mouse",
        "battery",
    ),
    "Networking": (
        "network",
        "wifi",
        "wi fi",
        "ethernet",
        "dns",
        "internet",
        "router",
        "wireless",
    ),
    "Software": (
        "application",
        "outlook",
        "app",
        "install",
        "crash",
        "excel",
        "browser",
        "software",
        "update",
    ),
}
IMPACTS = {
    "Critical": (
        "company wide",
        "all users",
        "everyone",
        "entire office",
        "major outage",
        "data loss",
        "ransomware",
    ),
    "High": (
        "urgent",
        "blocked",
        "cannot work",
        "unable to work",
        "outage",
        "locked out",
        "down",
        "blocking",
    ),
    "Low": (
        "how to",
        "how do i",
        "cosmetic",
        "no rush",
        "when convenient",
        "request for",
    ),
}


def targets(raw):
    try:
        values = json.loads(raw)
        if not isinstance(values, dict) or set(values) - set(DEFAULTS):
            raise ValueError
        for pair in values.values():
            if (
                not isinstance(pair, list)
                or len(pair) != 2
                or not all(type(v) == int for v in pair)
                or not 0 < pair[0] <= pair[1] <= 525600
            ):
                raise ValueError
        return {**DEFAULTS, **values}
    except (ValueError, TypeError) as exc:
        raise RuntimeError("Invalid SLA_MINUTES configuration") from exc


def deadlines(ticket, policy, clock):
    result = {}
    for key, minutes in zip(("response", "resolution"), policy[ticket.priority]):
        due = ticket.created + timedelta(minutes=minutes)
        actual = ticket.responded if key == "response" else ticket.resolved
        if actual:
            status = "Met" if actual <= due else "Missed"
        elif ticket.resolved:
            status = "Missed"
        elif clock > due:
            status = "Overdue"
        elif due - clock <= timedelta(minutes=minutes * 0.2):
            status = "Due soon"
        else:
            status = "On track"
        result[key] = {"due": due.isoformat() + "Z", "status": status}
    return result


def normalize(text):
    return re.sub("[^a-z0-9]+", " ", text.lower()).strip()


def classify(text):
    phrase = " " + normalize(text) + " "

    def matches(words):
        return sum(" " + word + " " in phrase for word in words)

    scores = {key: matches(words) for key, words in SIGNALS.items()}
    ranked = sorted((k for k in scores if scores[k]), key=scores.get, reverse=True)
    impact = next((k for k, v in IMPACTS.items() if matches(v)), "Medium")
    return ranked, impact


def duplicates(title, description, rows, exclude):
    def words(value):
        return set(normalize(value).split()) - {
            "a",
            "an",
            "and",
            "i",
            "the",
            "is",
            "to",
            "my",
            "for",
            "on",
            "in",
            "at",
            "not",
        }

    def similarity(a, b):
        return len(a & b) / max(len(a | b), 1)

    subject, body = words(title), words(description)
    candidates = []
    for row in rows:
        if row.id == exclude or row.resolved:
            continue
        score = max(
            similarity(subject, words(row.title)) if len(subject) >= 2 else 0,
            similarity(body, words(row.description)) if len(body) >= 5 else 0,
        )
        if score >= 0.65:
            candidates.append((score, row.id, row.title))
    return [
        {"id": uid, "title": label}
        for _, uid, label in sorted(candidates, reverse=True)[:3]
    ]


class NoRedirect(request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def refine(config, ranked, impact):
    """Only closed-vocabulary signals cross the provider boundary."""
    url = config["LLM_URL"]
    if urlsplit(url).scheme != "https" or not urlsplit(url).hostname:
        raise ValueError
    signals = {
        "topics": [k for k in SIGNALS if k in ranked],
        "impact": impact if impact in DEFAULTS else "Medium",
    }
    payload = {
        "model": config["LLM_MODEL"],
        "messages": [
            {
                "role": "system",
                "content": f"Select an IT category from {list(SIGNALS)} and priority from {list(DEFAULTS)}. Return only JSON with category and priority.",
            },
            {"role": "user", "content": json.dumps(signals)},
        ],
        "max_tokens": 80,
    }
    req = request.Request(
        url,
        json.dumps(payload).encode(),
        headers={
            "Content-Type": "application/json",
            "Authorization": "Bearer " + config["LLM_KEY"],
        },
    )
    with request.build_opener(NoRedirect()).open(req, timeout=4) as stream:
        text = json.loads(stream.read(16384))["choices"][0]["message"]["content"]
    answer = json.loads(text)
    if answer["category"] not in SIGNALS or answer["priority"] not in DEFAULTS:
        raise ValueError
    return answer["category"], answer["priority"]
