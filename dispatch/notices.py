"""Client notices in plain English and plain Spanish.

Short sentences, no jargon, always: what happened, what happens next, and when.
"""
from . import clock

DAYS_EN = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
DAYS_ES = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
MONTHS_ES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre",
             "octubre", "noviembre", "diciembre"]


def _when(dt, lang):
    if lang == "es":
        return f"el {DAYS_ES[dt.weekday()]} {dt.day} de {MONTHS_ES[dt.month - 1]} a las {clock.hm(dt)}"
    return f"{DAYS_EN[dt.weekday()]}, {dt.strftime('%B')} {dt.day} at {dt.strftime('%-I:%M %p')}"


def _first(name):
    return name.split(",")[0].split()[0]


def received(t, lang):
    if lang == "es":
        return (f"Hola {_first(t['contact'])}, recibimos tu solicitud \"{t['subject']}\" con el número {t['id']}. "
                f"Ya la estamos revisando y te escribimos de nuevo a más tardar {_when(t['respond_by'], 'es')}.")
    return (f"Hi {_first(t['contact'])}, we got your request \"{t['subject']}\". Your ticket number is {t['id']}. "
            f"We are looking at it now and will update you by {_when(t['respond_by'], 'en')}.")


def scheduled(t, lang):
    tech = t["tech_name"].split()[0]
    if lang == "es":
        how = "irá en persona" if t["mode"] == "field" else "se conectará en remoto"
        return (f"Hola {_first(t['contact'])}, {tech} {how} {_when(t['start'], 'es')} para atender {t['id']}. "
                "Si esa hora no te sirve, responde este mensaje y la cambiamos.")
    how = "will be at your office" if t["mode"] == "field" else "will connect remotely"
    return (f"Hi {_first(t['contact'])}, {tech} {how} on {_when(t['start'], 'en')} to work on {t['id']}. "
            "If that time does not work for you, reply here and we will move it.")


def delay(t, lang, call_by):
    if lang == "es":
        return (f"Hola {_first(t['contact'])}, sobre {t['id']}: hoy no tenemos un técnico libre a tiempo y no queremos "
                f"dejarte esperando sin saber. Tu caso ya está con el gerente de servicio, que te llama a más tardar "
                f"{_when(call_by, 'es')} con una hora firme.")
    return (f"Hi {_first(t['contact'])}, about {t['id']}: we do not have a technician free in time today, and we "
            f"don't want you waiting without news. Your ticket is with our service manager, who will call you by "
            f"{_when(call_by, 'en')} with a firm time.")


def resolved(ticket, contact, lang):
    if lang == "es":
        return (f"Hola {_first(contact)}, cerramos {ticket['id']} ({ticket['summary']}). "
                "Si vuelve a pasar, responde este mensaje y lo reabrimos con el mismo número.")
    return (f"Hi {_first(contact)}, we closed {ticket['id']} ({ticket['summary']}). "
            "If it happens again, reply to this message and we will reopen it with the same number.")


def maintenance(m, client, lang):
    start, end = clock.parse(m["start"]), clock.parse(m["end"])
    if lang == "es":
        return (f"Hola equipo de {client['name']}, haremos {m['what_es']} {_when(start, 'es')} hasta las "
                f"{clock.hm(end)}. Qué cambia para ustedes: {m['impact_es']}. No tienen que hacer nada.")
    return (f"Hi {client['name']} team, we will run {m['what_en']} on {_when(start, 'en')} until "
            f"{end.strftime('%-I:%M %p')}. What changes for you: {m['impact_en']}. You don't need to do anything.")

