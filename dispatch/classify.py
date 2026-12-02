"""Category, impact, urgency and priority from the words in the request.

The rules are plain keyword lists on purpose: a dispatcher can read them, argue with them
and change them. Every decision keeps the words that triggered it.
"""
import re

CATEGORIES = [
    ("security", ["phishing", "clicked the link", "typed my password", "suspicious", "virus", "ransomware", "hacked",
                  "correo sospechoso", "hackearon"]),
    ("network", ["internet", "wi-?fi", "network", "firewall", "router", "red", "vpn"]),
    ("printers", ["print\\w*", "scan\\w*", "impresora", "escáner", "imprimir"]),
    ("onboarding", ["new hire", "onboard\\w*", "nuevo empleado", "nueva empleada"]),
    ("licensing", ["licen[sc]e", "licencia"]),
    ("accounts", ["password reset", "shared mailbox", "locked out", "access", "contraseña", "acceso", "bloquead[oa]s?"]),
    ("m365", ["outlook", "teams", "onedrive", "sharepoint", "microsoft 365"]),
    ("hardware", ["no enciende", "won't turn on", "laptop", "workstation", "disk", "computadora", "pc", "monitor"]),
    ("software", ["slow", "freez\\w*", "crash\\w*", "lento", "congela", "pos", "error"]),
]

IMPACT_HIGH = ["whole office", "everyone", "entire office", "all users", "nobody", "toda la oficina", "todos", "nadie"]
IMPACT_MEDIUM = ["front desk", "reception", "several", "warehouse", "(?:two|three|four|\\d+) (?:people|staff|users)",
                 "la caja", "almacén", "varios"]

URGENCY_HIGH = ["down", "patients are waiting", "can't work", "cannot work", "deadline today", "urgent", "asap",
                "typed my password", "no podemos", "no pueden", "urgente", "hoy"]
URGENCY_LOW = ["no rush", "when you can", "whenever", "this week", "next week", "cuando puedan", "esta semana",
               "no es urgente"]

FIELD_HINTS = ["send someone", "on ?site", "in person", "come out", "moved", "plugged in", "set up at the office",
               "no enciende", "won't turn on", "firewall shows", "alguien venga"]

#               urgency:  high  medium low
MATRIX = {"high":   ["P1", "P2", "P3"],
          "medium": ["P2", "P3", "P4"],
          "low":    ["P3", "P4", "P4"]}
URGENCY_INDEX = {"high": 0, "medium": 1, "low": 2}

MINUTES = {  # (category, mode) -> estimated minutes of work
    "security": 90, "network": 60, "printers": 60, "onboarding": 120, "licensing": 30,
    "accounts": 30, "m365": 45, "hardware": 60, "software": 60,
}
FIELD_MINUTES = {"network": 120, "hardware": 90, "onboarding": 120, "printers": 60}


def _find(patterns, text):
    for p in patterns:
        m = re.search(r"(?<!\w)" + p + r"(?!\w)", text)
        if m:
            return m.group(0)
    return None


def classify(request):
    text = (request["subject"] + " " + request["body"]).lower()
    why = []

    category = "software"
    for name, words in CATEGORIES:
        hit = _find(words, text)
        if hit:
            category = name
            why.append(f'category {name} ("{hit}")')
            break

    impact = "low"
    if hit := _find(IMPACT_HIGH, text):
        impact = "high"
    elif hit := _find(IMPACT_MEDIUM, text):
        impact = "medium"
    if hit:
        why.append(f'impact {impact} ("{hit}")')
    if category == "security" and impact == "low":
        impact = "medium"
        why.append("impact raised to medium: one stolen password can reach the whole mailbox and contacts")

    urgency = "medium"
    if hit := _find(URGENCY_HIGH, text):
        urgency = "high"
        why.append(f'urgency high ("{hit}")')
    elif hit := _find(URGENCY_LOW, text):
        urgency = "low"
        why.append(f'urgency low ("{hit}")')

    priority = MATRIX[impact][URGENCY_INDEX[urgency]]
    if category == "security" and priority != "P1":
        priority = f"P{int(priority[1]) - 1}"
        why.append("security incident: one level up")

    mode = "field" if _find(FIELD_HINTS, text) else "remote"
    minutes = FIELD_MINUTES.get(category, MINUTES[category]) if mode == "field" else MINUTES[category]
    return {"category": category, "impact": impact, "urgency": urgency, "priority": priority,
            "mode": mode, "minutes": minutes, "why": why}
