"""Operating windows and appointment rules backed by reviewed venue records."""
from dataclasses import dataclass
from datetime import date
from functools import lru_cache
import json
import re

from app.database import DEMO_ROOT
from app.venue_operations import record_for, theme_visit_profile


PATH = DEMO_ROOT / 'data/knowledge_processed/venue_schedules.json'
CLOCK = r'(?:[01]?\d|2[0-3]):[0-5]\d'
RANGE = rf'({CLOCK})\s*[–—-]\s*({CLOCK})'
WEEKDAYS = '一二三四五六日'
DAY_RULE = re.compile(
    rf'^(?:每天|每日|(?:每)?周[{WEEKDAYS}](?:至周[{WEEKDAYS}]|(?:、周[{WEEKDAYS}])*)'
    rf'(?:及法定节假日)?)\s*(?={CLOCK})'
)
LAST_ENTRY = re.compile(rf'({CLOCK})\s*(?:后\s*)?停止入[馆场园]')


def clock_minutes(value):
    hours, minutes = map(int, value.split(':'))
    return hours * 60 + minutes


def opening_windows(opening, weekday):
    """None means the published text does not establish the day's hours."""
    if opening.get('status') != 'published':
        return None
    published = []
    has_rule = False
    for clause in opening['summary'].split('；'):
        ranges = re.findall(RANGE, clause)
        if not ranges:
            continue
        rule = DAY_RULE.match(clause.strip())
        if not rule:
            return None
        has_rule = True
        rule_text = rule.group()
        days = [WEEKDAYS.index(day) for day in re.findall(rf'周([{WEEKDAYS}])', rule_text)]
        if '至' in rule_text:
            first, last = days
            days = [(first + delta) % 7 for delta in range((last - first) % 7 + 1)]
        if days and weekday not in days:
            continue
        published.extend((clock_minutes(start), clock_minutes(end)) for start, end in ranges)
    if not has_rule or any(start >= end for start, end in published):
        return None
    merged = []
    for start, end in sorted(published):
        if merged and start <= merged[-1][1]:
            merged[-1] = merged[-1][0], max(merged[-1][1], end)
        else:
            merged.append((start, end))
    return merged


@lru_cache(maxsize=2)
def _read_schedules(path, revision):
    catalog = json.loads(path.read_text(encoding='utf-8'))
    if catalog.get('schema_version') != 1:
        raise ValueError('Invalid venue schedule schema')
    return catalog['venues']


@dataclass(frozen=True)
class VenueSchedule:
    windows: list[tuple[int, int]] | None
    latest_entry: int | None
    activities: list[dict]
    entry_cutoffs: tuple[tuple[int, int, int], ...] = ()

    def can_enter(self, minute):
        if self.entry_cutoffs:
            return any(start <= minute <= cutoff for start, _, cutoff in self.entry_cutoffs)
        return self.latest_entry is None or minute <= self.latest_entry


def venue_schedule(venue_id, activity_date, language):
    day = date.fromisoformat(activity_date)
    profile = theme_visit_profile(venue_id)
    if profile:
        weekday = day.weekday()
        if weekday == profile['closedWeekday']:
            return VenueSchedule([], None, [])
        windows = profile.get('saturdayWindows', profile['visitWindows']) if weekday == 5 else profile['visitWindows']
        entries = tuple((clock_minutes(start), clock_minutes(end), clock_minutes(cutoff))
                        for start, end, cutoff in windows)
        return VenueSchedule([(start, end) for start, end, _ in entries], None, [], entries)
    record = record_for(venue_id)
    if not record:
        return VenueSchedule(None, None, [])
    windows = opening_windows(record['opening'], day.weekday())
    cutoffs = LAST_ENTRY.findall(record['opening']['details']) if windows else []
    latest_entry = clock_minutes(cutoffs[0]) if len(cutoffs) == 1 else None
    activities = []
    if windows and PATH.is_file() and record['activities']['status'] in ('reference', 'limited'):
        catalog = _read_schedules(PATH, PATH.stat().st_mtime_ns)
        for project in catalog.get(venue_id, []):
            if (day < date.fromisoformat(project['effective_from'])
                or (project.get('effective_until') and day > date.fromisoformat(project['effective_until']))
                or day.weekday() not in project.get('weekdays', range(7))):
                continue
            duration = project['duration_minutes']
            lead = project['booking_lead_minutes']
            if type(duration) is not int or duration <= 0 or type(lead) is not int or lead < 0:
                raise ValueError('Invalid activity timing')
            project_windows = [(clock_minutes(start), clock_minutes(end)) for start, end in project['windows']]
            if not all(0 <= start < end <= 1440 for start, end in project_windows):
                raise ValueError('Invalid activity windows')
            activities.append(dict(
                id=f"ACTIVITY-{venue_id}-{project['id']}", experience_type=project.get('experience_type', 'see'),
                name=project[f'name_{language}'], windows=project_windows,
                latest_entry=clock_minutes(project['latest_entry']) if project.get('latest_entry') else None,
                duration_minutes=duration, booking_lead_minutes=lead,
                booking_note=project[f'booking_note_{language}'], source_url=project['source_url'],
            ))
    return VenueSchedule(windows, latest_entry, activities)
