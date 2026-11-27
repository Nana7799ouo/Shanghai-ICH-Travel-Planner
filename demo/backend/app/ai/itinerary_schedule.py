"""Build a timed itinerary from routing and published operating hours."""
from datetime import date
from math import ceil

from app.plan_time import BEIJING
from .venue_scheduling import clock_minutes, venue_schedule
from .theme_routes import NATURE, initial_stop


LUNCH_START = 12 * 60
LUNCH_LENGTH = 120
LUNCH_SHIFT = 30
MIN_VISIT = 15


def _subtract(windows, blocked):
    if not blocked:
        return windows
    start, end = blocked
    return [
        (lo, hi)
        for left, right in windows
        for lo, hi in ((left, min(right, start)), (max(left, end), right))
        if lo < hi
    ]


def _intersection(first, second):
    return [(max(first[0], second[0]), min(first[1], second[1]))] if (
        max(first[0], second[0]) < min(first[1], second[1])
    ) else []


def _lunch(start, end, schedules, earliest_booking):
    candidates = [
        (slot, slot + LUNCH_LENGTH)
        for slot in (LUNCH_START, LUNCH_START - LUNCH_SHIFT, LUNCH_START + LUNCH_SHIFT)
        if start <= slot and slot + LUNCH_LENGTH <= end
    ]
    if candidates:
        def score(slot):
            missed = 0
            overlap = 0
            for schedule in schedules:
                windows = schedule.windows or []
                spans = [span for window in windows for span in _intersection(window, (start, end))]
                options, _, _ = _activity_slots(schedule, _subtract(spans, slot), end - start, earliest_booking)
                missed += len(schedule.activities) - len(options)
                overlap += sum(hi - lo for window in spans for lo, hi in _intersection(slot, window))
            return missed, overlap
        return min(candidates, key=score)
    overlap = _intersection((start, end), (LUNCH_START, LUNCH_START + LUNCH_LENGTH))
    if end - start >= 180 and overlap and overlap[0][1] - overlap[0][0] >= 60:
        return overlap[0]
    return None


def _activity_slots(schedule, spans, visit_budget, earliest_booking):
    slots = []
    for project in schedule.activities:
        duration = project['duration_minutes']
        if duration > visit_budget:
            continue
        last_start = project['latest_entry'] if project['latest_entry'] is not None else 1440
        first_start = earliest_booking + project['booking_lead_minutes']
        possible = []
        for span in spans:
            for window in project['windows']:
                for left, right in _intersection(span, window):
                    start = max(left, first_start)
                    if start <= last_start and start + duration <= right and schedule.can_enter(start):
                        possible.append(start)
        if not possible:
            continue
        # Put bookable experiences after lunch when there is an afternoon slot.
        start = min(possible, key=lambda minute: (minute < LUNCH_START, minute))
        end = start + duration
        slots.append((start, end, 'activity', project))
        spans = _subtract(spans, (start, end))
        visit_budget -= duration
    return slots, spans, visit_budget


def build_timed_itinerary(requirements, hotel, venues, cards, route_minutes, generated_at, language):
    """Return None when clock times cannot be calculated from the available route."""
    activity_date = requirements.get('activity_date')
    start_time = requirements.get('start_time')
    if not activity_date or not start_time:
        return None
    start = clock_minutes(start_time)
    end = min(start + requirements['duration_minutes'], 1440)
    schedules = [venue_schedule(venue['id'], activity_date, language) for venue in venues]
    english = language == 'en'
    theme_stop, theme_note = initial_stop(requirements, language, start, end)
    checks = [theme_note] if theme_note else []
    for venue, schedule in zip(venues, schedules):
        if schedule.windows is None:
            checks.append(
                f"{venue['name']}: confirm the opening hours for this date."
                if english else f"{venue['name']}：当天开放时段待核实。"
            )
        elif not any(_intersection((start, end), window) for window in schedule.windows):
            checks.append(
                f"{venue['name']}: no published opening window fits this date and time. Change the date or venue."
                if english else f"{venue['name']}：所选日期或时间内没有已公布的开放时段，请改期或更换场馆。"
            )
            return [], [], checks

    locations = [hotel['id'], *[venue['id'] for venue in venues]]
    returning = requirements.get('end_anchor') == 'hotel'
    if returning:
        locations.append(hotel['id'])
    legs = list(zip(locations, locations[1:]))
    if not all(pair in route_minutes for pair in legs) or requirements.get('end_anchor') == 'user_specified':
        return None
    total_travel = sum(route_minutes[pair][0] for pair in legs)
    if total_travel > end - start:
        # The legacy timeline shows the actual over-budget travel and its duration.
        return None

    now = generated_at.astimezone(BEIJING)
    booking_clock = ceil((now.date() - date.fromisoformat(activity_date)).days * 1440
                         + now.hour * 60 + now.minute + now.second / 60)
    lunch = _lunch(start, end, schedules, booking_clock)
    if theme_stop and lunch and theme_stop[0] < lunch[1]:
        if requirements.get('theme_id') == 'jinjiang-table':
            lunch = None  # The initial restaurant stop already covers lunch and rest.
        elif theme_stop[0] + theme_stop[1] > lunch[0]:
            lunch = _intersection((theme_stop[0] + theme_stop[1], end), lunch)
            lunch = lunch[0] if lunch else None
    lunch_minutes = lunch[1] - lunch[0] if lunch else 0
    remaining_travel = total_travel
    cursor = start
    rows = []
    activity_sources = []

    def add(kind, label, origin, target, duration, basis, status='suggested', **details):
        nonlocal cursor
        rows.append(dict(
            step=len(rows) + 1, type=kind, label=label, from_id=origin, to_id=target,
            start_offset_minutes=cursor - start, duration_minutes=duration,
            duration_status=status, duration_range_minutes=None, basis_ids=basis, **details,
        ))
        cursor += duration

    def advance(target, location):
        if lunch and cursor <= lunch[0] and lunch[1] <= target:
            if cursor < lunch[0]:
                add('buffer', 'Flexible buffer' if english else '可调整缓冲',
                    location, location, lunch[0] - cursor, [])
            add('break', 'Lunch and rest' if english else '午餐与休整', location, location, lunch_minutes, [])
        if cursor < target:
            add('buffer', 'Flexible buffer' if english else '可调整缓冲', location, location, target - cursor, [])

    previous = hotel['id']
    if theme_stop:
        arrival, duration, label = theme_stop
        advance(arrival, previous)
        add('break', label, previous, previous, duration, [])
    stop_budget = (end - cursor - total_travel - lunch_minutes) // len(venues)
    for index, (venue, card, schedule) in enumerate(zip(venues, cards, schedules)):
        venue_id = venue['id']
        travel, route_id = route_minutes[(previous, venue_id)]
        if lunch and cursor < lunch[1] and (cursor >= lunch[0] or cursor + travel > lunch[0]):
            advance(lunch[1], previous)
        add('travel', 'Route reference at query time' if english else '查询时刻路线参考',
            previous, venue_id, travel, [route_id], 'route_queried')
        remaining_travel -= travel
        cutoff = end - remaining_travel - MIN_VISIT * (len(venues) - index - 1)
        windows = schedule.windows if schedule.windows is not None else [(start, end)]
        spans = _subtract([span for window in windows for span in _intersection((cursor, cutoff), window)], lunch)
        slots, spans, available = _activity_slots(schedule, spans, stop_budget, booking_clock)
        available = min(available, 180 - sum(hi - lo for lo, hi, _, _ in slots))
        if schedule.activities and not slots:
            checks.append(
                f"{venue['name']}: no activity slot fits the published hours and advance booking rules."
                if english else f"{venue['name']}：当前行程没有同时满足项目开放时段和提前预约要求的时段。"
            )
        for lo, hi in spans:
            if not schedule.can_enter(lo):
                continue
            duration = min(available, hi - lo, 120)
            if duration >= MIN_VISIT:
                slots.append((lo, lo + duration, 'visit', None))
                available -= duration
        if not slots:
            checks.append(
                f"{venue['name']}: the available route and opening windows leave no usable visit time. Adjust the itinerary."
                if english else f"{venue['name']}：扣除交通和午休后没有可用的开放参观时段，请调整出发时间、行程或场馆。"
            )
            return [], [], checks
        for lo, hi, kind, project in sorted(slots, key=lambda slot: slot[0]):
            advance(lo, venue_id)
            if kind == 'activity':
                note = project['booking_note']
                activity_sources.append(dict(
                    id=project['id'], venue_id=venue_id, source_type='web', scope='current_service',
                    title=project['name'], url=project['source_url'], text=note,
                    provenance={key: project[key] for key in ('windows', 'latest_entry', 'duration_minutes')},
                ))
                add(kind, project['name'], venue_id, venue_id, hi - lo, [project['id']], booking_note=note)
            else:
                label = ('Explore the venue and its heritage (suggested)' if english else '参观展馆，品味非遗文化（建议）')
                if venue_id == NATURE:
                    label = 'Visit the permanent natural history galleries' if english else '参观自然史常设展'
                add(kind, venue['name'] + ' · ' + label, venue_id, venue_id, hi - lo, card['activities'][0]['evidence_ids'])
        previous = venue_id

    travel, route_id = route_minutes[(previous, hotel['id'])] if returning else (0, None)
    if lunch and cursor <= lunch[0] and lunch[1] + travel <= end:
        advance(lunch[1], previous)
    elif lunch and cursor <= lunch[0] and cursor + travel > lunch[0]:
        checks.append('The return journey conflicts with the lunch break. Adjust the schedule.'
                      if english else '返程与午休时间冲突，请调整行程时段。')
        return [], [], checks
    if returning:
        add('return', 'Return to hotel' if english else '返回酒店', previous, hotel['id'], travel, [route_id], 'route_queried')
        if lunch and cursor <= lunch[0]:
            advance(lunch[1], hotel['id'])
    return rows, activity_sources, checks
