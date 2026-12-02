"""Read service requests from the inbox: emails, web forms and notes from phone calls."""
import json
import pathlib
import re

from . import clock

SPANISH_HINTS = {"la", "el", "de", "que", "no", "por", "para", "los", "las", "una", "está", "pueden", "gracias", "cuando"}


def detect_language(text):
    words = re.findall(r"[a-záéíóúñ]+", text.lower())
    hits = sum(1 for w in words if w in SPANISH_HINTS)
    return "es" if words and hits / len(words) > 0.08 else "en"


def _client_from_email(sender, clients):
    m = re.search(r"@([\w.-]+)", sender or "")
    if not m:
        return None
    for c in clients:
        if m.group(1).lower() in c["domains"]:
            return c["id"]
    return None


def parse_text(raw):
    head, _, body = raw.partition("\n\n")
    fields = {}
    for line in head.splitlines():
        key, _, value = line.partition(":")
        fields[key.strip().lower()] = value.strip()
    return fields, body.strip()


def load_request(path, clients):
    path = pathlib.Path(path)
    raw = path.read_text(encoding="utf-8")
    if path.suffix == ".json":
        data = json.loads(raw)
        channel, client = data["channel"], data["client"]
        contact, received = data["contact"], data["received"]
        subject, body = data["subject"], data["message"]
    else:
        fields, body = parse_text(raw)
        channel = fields["channel"]
        contact = fields.get("from") or fields.get("caller", "")
        client = fields.get("client") or _client_from_email(fields.get("from"), clients)
        received, subject = fields["received"], fields.get("subject", "")
    if client is None:
        raise ValueError(f"{path.name}: cannot tell which client sent this")
    contact = re.sub(r"\s*<[^>]+>", "", contact)
    return {
        "source": path.name,
        "channel": channel,
        "client": client,
        "contact": contact,
        "received": clock.parse(received),
        "subject": subject,
        "body": body,
        "language": detect_language(subject + " " + body),
    }


def load_inbox(folder, clients):
    files = sorted(p for p in pathlib.Path(folder).iterdir() if p.suffix in {".txt", ".json"})
    return [load_request(p, clients) for p in files]
