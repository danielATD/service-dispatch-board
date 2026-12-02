"""Business-hours arithmetic. Every time is US Eastern, kept naive to stay simple."""
from datetime import date, datetime, time, timedelta

DAY_START = time(8, 30)
DAY_END = time(17, 30)
FMT = "%Y-%m-%d %H:%M"


def parse(text):
    return datetime.strptime(text.strip(), FMT)


def at(day, hhmm):
    h, m = hhmm.split(":")
    return datetime.combine(day, time(int(h), int(m)))


def is_business_day(d: date) -> bool:
    return d.weekday() < 5


def next_open(dt: datetime) -> datetime:
    """The first business minute at or after dt."""
    while True:
        if not is_business_day(dt.date()) or dt.time() >= DAY_END:
            dt = datetime.combine(dt.date() + timedelta(days=1), DAY_START)
            continue
        if dt.time() < DAY_START:
            return datetime.combine(dt.date(), DAY_START)
        return dt


def add_business_minutes(dt: datetime, minutes: int) -> datetime:
    dt = next_open(dt)
    while True:
        end = datetime.combine(dt.date(), DAY_END)
        left = int((end - dt).total_seconds() // 60)
        if minutes <= left:
            return dt + timedelta(minutes=minutes)
        minutes -= left
        dt = next_open(end)


def next_business_day(d: date) -> date:
    d += timedelta(days=1)
    while not is_business_day(d):
        d += timedelta(days=1)
    return d


def hm(dt: datetime) -> str:
    return dt.strftime("%H:%M")
