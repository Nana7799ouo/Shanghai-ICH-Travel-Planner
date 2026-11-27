"""Preview and apply scoped itinerary changes using verified route and venue data."""
from copy import deepcopy
from datetime import date, datetime, timezone
from math import ceil
from typing import Literal
from uuid import uuid4

from fastapi import HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import ForeignKey, JSON, delete, select
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base
from app.models import Hotel, Venue
from app.retirement import retired_ids
from app.venue_operations import public_information
from .itinerary_schedule import build_timed_itinerary, MIN_VISIT
from .plan_a import build_plan_a
from .planner import distance
from .planner_routing import failed_snapshot, query_points, RoutingSnapshot
from .quick_trips import BEIJING, appointment_evidence, clock, cultural_sources, placement, point, record
from .venue_scheduling import clock_minutes, venue_schedule


class PendingDayChange(Base):
    __tablename__ = 'pending_day_changes'
    id: Mapped[str] = mapped_column(primary_key=True)
    session_id: Mapped[str] = mapped_column(ForeignKey('planning_sessions.id'), index=True)
    activity_date: Mapped[str] = mapped_column()
    version: Mapped[int] = mapped_column()
    expires: Mapped[float] = mapped_column(index=True)
    proposals: Mapped[list] = mapped_column(JSON)


class DayChangeRequest(BaseModel):
    version: int
    action: Literal['refresh', 'replace']
    leg: int | None = Field(default=None, ge=0, le=3)
    venue_id: str | None = Field(default=None, max_length=80)
    depart_after: str | None = Field(default=None, pattern=r'^(?:[01]\d|2[0-3]):[0-5]\d$')


class DayChangeConfirm(BaseModel):
    version: int
    preview_id: str = Field(min_length=1, max_length=60)
    index: int = Field(default=0, ge=0, le=2)


def timed_row(kind, label, origin, target, minutes, evidence=None, status='suggested', **other):
    return dict(type=kind, label=label, from_id=origin, to_id=target,
                duration_minutes=minutes, duration_status=status, duration_range_minutes=None,
                basis_ids=evidence or [], **other)


def number_rows(rows):
    offset = 0
    result = []
    for index, row in enumerate(rows, 1):
        result.append({**row, 'step': index, 'start_offset_minutes': offset})
        duration = row['duration_minutes']
        if row['duration_status'] == 'estimated':
            duration = row['duration_range_minutes']['max']
        offset = offset + duration if offset is not None and duration is not None else None
    return result


def assemble(facts, *, snapshot, prior=None):
    venues = facts['candidates']
    language = facts['language']
    en = language == 'en'
    text = 'Check the venue hours and travel conditions.' if en else '请核对场馆时段与交通条件。'
    previous_summary = prior['sections']['summary'] if prior else {}
    retained = {card['venue_id'] for card in prior['sections']['stop_cards']} if prior else set()
    copy = dict(theme=previous_summary.get('theme') or ('Heritage itinerary' if en else '非遗行程预览'),
                fit_reason=previous_summary.get('fit_reason') or text, stop_cards=[
        dict(venue_id=venue['id'], cultural_intro=text, recommendation_reason=text, learning_takeaway=text,
             source_ids=[doc['id'] for doc in venue['knowledge']]
             ) for venue in venues if venue['id'] not in retained
    ])
    return build_plan_a(facts['requirements'], facts['hotel'], venues, facts['price'], facts['citations'],
                        copy, [], datetime.now(timezone.utc), version=facts['proposal_version'],
                        language=language, weather=facts.get('weather'), routing=snapshot['routing'],
                        schedule_snapshot=snapshot, preserved_plan=prior)


def empty_leg(origin, target, status='unavailable'):
    return dict(from_id=origin, to_id=target, status=status, distance_m=None, duration_seconds=None,
                transit_lines=[], cost=dict(transit_fare_cny=None, taxi_fare_cny=None, tolls_cny=None),
                error_code=status)


def route_snapshot(mode, legs):
    available = [item for item in legs if item['status'] == 'available']
    status = 'available' if len(available) == len(legs) else 'partial' if available else 'unavailable'
    dates = [item.get('fetched_at') for item in available if item.get('fetched_at')]
    return RoutingSnapshot.model_validate({**failed_snapshot(mode),
        'status': status, 'legs': legs, 'error_code': None if available else legs[0]['error_code'],
        'fetched_at': max(dates, default=None)}).model_dump()


def leg_chain(chain, previous):
    old = {(leg['from_id'], leg['to_id']): leg for leg in (previous or {}).get('legs', [])}
    result = []
    for origin, destination in zip(chain, chain[1:]):
        pair = origin['id'], destination['id']
        leg = deepcopy(old.get(pair) or empty_leg(*pair))
        if leg['status'] == 'available':
            leg['fetched_at'] = leg.get('fetched_at') or previous.get('fetched_at')
        result.append(leg)
    return result


def refresh_legs(chain, mode, previous, index=None, *, first=0):
    legs = leg_chain(chain, previous)
    if index is not None and not first <= index < len(legs):
        raise HTTPException(422, '请选择尚未出发的路段。')
    indices = [index] if index is not None else range(first, len(legs))
    comparisons = []
    for i in indices:
        old = legs[i]
        try:
            result = query_points(chain[i:i+2], mode, fresh=True)
            new = result['legs'][0] if result['status'] == 'available' else None
            reason = result.get('error_code')
        except Exception:
            new, reason = None, 'unavailable'
        if new:
            legs[i] = new
        comparisons.append(dict(index=i, from_id=old['from_id'], to_id=old['to_id'],
                                before=old, after=legs[i], updated=new is not None, error_code=reason))
    return route_snapshot(mode, legs), comparisons


def route_rows(routing):
    return {(leg['from_id'], leg['to_id']): (index, leg)
            for index, leg in enumerate(routing['legs'], 1)}


def journey_row(kind, old, leg, index, language):
    if leg['status'] != 'available':
        return timed_row(kind, 'Route requires verification' if language == 'en' else '交通待核实',
                         leg['from_id'], leg['to_id'], None, status='unknown')
    text = ('返回酒店' if kind == 'return' else '查询时刻路线参考') if language == 'zh' else (
           'Return to hotel' if kind == 'return' else 'Route reference')
    return timed_row(kind, old.get('label') if old and old['duration_status'] == 'route_queried' else text,
                     leg['from_id'], leg['to_id'], ceil(leg['duration_seconds'] / 60),
                     [f'ROUTE-{index}'], 'route_queried')


def snapshot(routing, rows, evidence, checks=None):
    return {'routing': routing, 'evidence': evidence,
            'sections': {'timeline': number_rows(rows), 'departure': {'checks': checks or []}}}


def facts_for(proposal, state, version, venues):
    return dict(requirements=proposal['requirements'], hotel=proposal['hotel'], candidates=venues,
                citations=[citation for venue in venues for citation in venue.get('knowledge', [])],
                price=proposal['hotel_price'], weather=proposal.get('weather'), language=proposal['language'],
                proposal_version=version)


def route_chain(db, proposal, venues):
    stored = proposal['hotel']
    hotel = db.get(Hotel, stored['id'])
    if not hotel or hotel.status != 1:
        raise HTTPException(409, '原酒店已停用，请更换出发酒店。')
    from .theme_routes import route_venue
    current = [route_venue(db, venue['id']) for venue in venues]
    if any(venue is None or venue.status != 1 or venue.id in retired_ids() for venue in current):
        raise HTTPException(409, '原行程有场馆已停用。')
    chain = [point(hotel), *map(point, current)]
    if proposal['requirements'].get('end_anchor') == 'hotel':
        chain.append(point(hotel))
    return chain


def availability(rows, proposal):
    en = proposal['language'] == 'en'
    config = proposal['requirements']
    issues = []
    origin = clock_minutes(config['start_time'])
    deadline = origin + config['duration_minutes']
    if not rows:
        return ['No visit fits the new travel times.' if en else '新交通时间无法排出可行的参观行程。']
    checked = number_rows(rows)
    for row in checked:
        offset, duration = row['start_offset_minutes'], row['duration_minutes']
        if offset is None or duration is None:
            continue
        start, end = origin + offset, origin + offset + duration
        if end <= time_now(config):
            continue
        if end > deadline:
            issues.append('The itinerary exceeds the agreed end time.' if en else '新行程已超过原定结束时间。')
        if row['type'] not in ('visit', 'activity'):
            continue
        schedule = venue_schedule(row['to_id'], config['activity_date'], proposal['language'])
        if schedule.windows is not None and (not any(lo <= start and end <= hi for lo, hi in schedule.windows)
                or not schedule.can_enter(start)):
            issues.append((f"{row['label']} falls outside the visit window." if en else f"{row['label']} 超出公布的到访时段。"))
    return list(dict.fromkeys(issues))


def reschedule_refresh(proposal, routing):
    old = proposal['sections']['timeline']
    mapping = route_rows(routing)
    requirements = proposal['requirements']
    if any(row['duration_minutes'] is None for row in old) and routing['status'] == 'available':
        minutes = {pair: (ceil(leg['duration_seconds'] / 60), f'ROUTE-{index}')
                   for pair, (index, leg) in mapping.items()}
        timed = build_timed_itinerary(requirements, proposal['hotel'], proposal['venues'],
                    proposal['sections']['stop_cards'], minutes, datetime.now(timezone.utc), proposal['language'])
        if timed:
            rows, sources, checks = timed
            return snapshot(routing, rows, sources, checks), availability(rows, proposal)
    result = []
    delta = 0
    issues = []
    for row in old:
        updated = row
        pair = row['from_id'], row['to_id']
        if row['type'] in ('travel', 'return') and pair in mapping:
            index, leg = mapping[pair]
            updated = journey_row(row['type'], row, leg, index, proposal['language'])
        if updated['type'] == 'buffer' and delta > 0:
            updated = {**updated, 'duration_minutes': max(0, updated['duration_minutes'] - delta)}
        minutes = row['duration_minutes']
        changed = updated['duration_minutes']
        if minutes is not None and changed is not None:
            delta += changed - minutes
        if row['type'] in ('activity', 'visit') and delta < 0:
            result.append(timed_row('buffer', 'Buffer' if proposal['language'] == 'en' else '预留时间',
                                    row['from_id'], row['from_id'], -delta))
            delta = 0
        if row['type'] == 'activity' and delta > 0:
            en = proposal['language'] == 'en'
            issues.append(f"{row['label']} would miss the original activity time." if en else
                          f"{row['label']} 将错过原来的活动时段。")
        if row['type'] in ('break', 'dining') and delta:
            en = proposal['language'] == 'en'
            if delta < 0:
                result.append(timed_row('buffer', 'Buffer' if en else '预留时间',
                              row['from_id'], row['from_id'], -delta))
                delta = 0
            else:
                issues.append('New travel times conflict with a planned meal or break.' if en else '新交通时间和已安排的用餐或休整冲突。')
        if updated['type'] != 'buffer' or updated['duration_minutes'] != 0:
            result.append(updated)
    sources = [item for item in proposal['evidence'] if item['scope'] == 'current_service']
    issues.extend(availability(result, proposal))
    return snapshot(routing, result, sources), list(dict.fromkeys(issues))


def time_now(config):
    now = datetime.now(BEIJING)
    delta = (now.date() - date.fromisoformat(config['activity_date'])).days
    return 1440 if delta > 0 else delta * 1440 + now.hour * 60 + now.minute


def timed_stop(proposal, target, depart_after):
    config = proposal['requirements']
    day_start = clock_minutes(config['start_time'])
    rows = proposal['sections']['timeline']
    try:
        incoming = next(i for i, row in enumerate(rows) if row['type'] == 'travel' and row['to_id'] == target)
    except StopIteration:
        raise HTTPException(422, '找不到该站的进站路线。') from None
    outgoing = next((i for i in range(incoming + 1, len(rows))
                     if rows[i]['type'] in ('travel', 'return') and rows[i]['from_id'] == target), None)
    old_depart = rows[incoming]['start_offset_minutes']
    if old_depart is None or (outgoing is not None and rows[outgoing]['duration_minutes'] is None and outgoing < len(rows)-1):
        raise HTTPException(409, '请先补齐前后交通时间，再换这一站。')
    if time_now(config) > day_start + old_depart and depart_after is None:
        raise HTTPException(422, '请填写从上一站或酒店实际出发的时间。')
    start = max(day_start + old_depart, clock_minutes(depart_after) if depart_after else 0, time_now(config))
    suffix = rows[outgoing+1:] if outgoing is not None else []
    end = day_start + suffix[0]['start_offset_minutes'] if suffix and suffix[0]['start_offset_minutes'] is not None else day_start + config['duration_minutes']
    return rows[:incoming], rows[incoming:outgoing+1 if outgoing is not None else len(rows)], suffix, start, end


def replacement_rows(proposal, span, venue, schedule, routing, position):
    prefix, original, suffix, start, end = span
    config = proposal['requirements']
    old_start = clock_minutes(config['start_time'])
    english = proposal['language'] == 'en'
    legs = routing['legs']
    incoming = legs[position]
    outbound = legs[position+1] if position+1 < len(legs) else None
    go = ceil(incoming['duration_seconds'] / 60)
    back = ceil(outbound['duration_seconds'] / 60) if outbound else 0
    breaks = [(old_start + row['start_offset_minutes'],
               old_start + row['start_offset_minutes'] + row['duration_minutes'], row)
              for row in original if row['type'] in ('break', 'dining') and row['start_offset_minutes'] is not None]
    windows = []
    cursor = start
    for low, high, row in breaks:
        windows.append((cursor, min(low, end)))
        cursor = max(cursor, high)
    windows.append((cursor, end))
    booking_clock = time_now(config)
    feasible = next(((low, high, slot) for low, high in windows
                     if (slot := placement(schedule, low + go, high - back, 'either', booking_clock))), None)
    if not feasible:
        return None
    depart, _, (visit_start, visit_end, activity) = feasible
    new_id = venue['id']
    origin = incoming['from_id']
    target = outbound['to_id'] if outbound else new_id
    rows = list(prefix)
    cursor = old_start + sum(item['duration_minutes'] for item in prefix)

    def wait(until, location):
        nonlocal cursor
        if until > cursor:
            rows.append(timed_row('buffer', 'Buffer' if english else '预留时间', location, location, until - cursor))
            cursor = until

    for low, high, row in breaks:
        if high <= depart:
            wait(low, origin)
            rows.append({**row, 'from_id': origin, 'to_id': origin})
            cursor = high
    wait(depart, origin)
    rows.append(journey_row('travel', None, incoming, position+1, proposal['language']))
    cursor += go
    wait(visit_start, new_id)
    source = appointment_evidence(new_id, activity) if activity else None
    if source:
        rows.append(timed_row('activity', source['title'], new_id, new_id, visit_end - visit_start,
                              [source['id']], booking_note=source['text']))
    else:
        rows.append(timed_row('visit', venue['name'], new_id, new_id, visit_end - visit_start,
                              [doc['id'] for doc in venue['knowledge']]))
    cursor = visit_end
    if outbound:
        kind = 'return' if target == proposal['hotel']['id'] else 'travel'
        rows.append(journey_row(kind, None, outbound, position+2, proposal['language']))
        cursor += back
    for low, high, row in breaks:
        if low >= cursor:
            wait(low, target)
            rows.append({**row, 'from_id': target, 'to_id': target})
            cursor = high
    if suffix:
        wait(end, target)
    rows.extend(suffix)
    return rows, visit_start, visit_end, source


def replacement_options(db, proposal, venue_id, depart_after, version):
    config = proposal['requirements']
    venues = proposal['venues']
    index = next((i for i,item in enumerate(venues) if item['id'] == venue_id), None)
    if index is None:
        raise HTTPException(422, '请选择需要替换的场馆。')
    span = timed_stop(proposal, venue_id, depart_after)
    chain = route_chain(db, proposal, venues)
    origin = db.get(Hotel if index == 0 else Venue, chain[index]['id'])
    hotel = db.get(Hotel, chain[0]['id'])
    exclude = {item['id'] for item in venues} | retired_ids()
    pool = []
    for candidate in db.scalars(select(Venue).where(Venue.status == 1)):
        if candidate.id in exclude:
            continue
        schedule = venue_schedule(candidate.id, config['activity_date'], proposal['language'])
        if placement(schedule, span[3], span[4], 'either', time_now(config)):
            hotel_km, previous_km = distance(hotel, candidate), distance(origin, candidate)
            pool.append((hotel_km > config['radius_km'], previous_km, hotel_km, candidate.id, candidate, schedule))
    options, proposals, partial = [], [], False
    for outside in (False, True):
        group = sorted(item for item in pool if item[0] == outside)
        for _, previous_km, hotel_km, _, candidate, schedule in group[:6]:
            venue = record(candidate, 'venue', proposal['language'])
            venue['knowledge'] = cultural_sources(venue)
            if not venue['knowledge']:
                continue
            updated_chain = [*chain]
            updated_chain[index+1] = point(candidate)
            nearby = updated_chain[index:index+3]
            mode = config.get('travel_mode') or 'unknown'
            try:
                routed = query_points(nearby, mode)
            except (ValueError, OSError):
                partial = True
                continue
            if routed['status'] != 'available':
                partial = True
                continue
            legs = leg_chain(updated_chain, proposal.get('routing'))
            legs[index:index+len(routed['legs'])] = routed['legs']
            routing = route_snapshot(mode, legs)
            placement_result = replacement_rows(proposal, span, venue, schedule, routing, index)
            if not placement_result:
                continue
            rows, start_at, end_at, source = placement_result
            updated_venues = [*venues]
            updated_venues[index] = venue
            evidence = [item for item in proposal['evidence'] if item['scope'] == 'current_service' and item['venue_id'] != venue_id]
            if source:
                evidence.append(source)
            try:
                updated = assemble(facts_for(proposal, None, version, updated_venues),
                                   snapshot=snapshot(routing, rows, evidence), prior=proposal)
            except ValueError:
                partial = True
                continue
            old_service = next((row for row in span[1] if row['type'] == 'activity'), None)
            options.append(dict(venue=venue, outside=outside, previous_km=round(previous_km,1), hotel_km=round(hotel_km,1),
                                travel_minutes=ceil(routed['legs'][0]['duration_seconds']/60), start=clock(start_at),
                                end=clock(end_at), old_activity=old_service['label'] if old_service else None,
                                activity=source['title'] if source else None, booking_note=source['text'] if source else None,
                                information=public_information(venue['id'], proposal['language'], config['activity_date'])))
            proposals.append(updated)
            if len(options) == 3:
                break
        partial |= len(group) > 6 and len(options) < 3
        if options:
            break
    return dict(options=options, partial=partial), proposals


def day_for(row, activity_date, version):
    if row.state.get('status') == 'submitted' or version != row.version:
        raise HTTPException(409, '行程已有更新，请重新打开当前草稿。')
    day = next((item for item in row.state['days'] if item['activity_date'] == activity_date), None)
    if not day or not (day.get('state') or {}).get('proposal'):
        raise HTTPException(404, '请先生成当天行程。')
    return day


def preview(db, row, activity_date, body):
    day = day_for(row, activity_date, body.version)
    proposal = day['state']['proposal']
    config = proposal['requirements']
    if not config.get('start_time') or not config.get('activity_date'):
        raise HTTPException(422, '请先为当天设置出发时刻。')
    if time_now(config) == 1440:
        raise HTTPException(409, '这一天已经结束。')
    next_version = day['version'] + 1
    if body.action == 'replace':
        response, proposals = replacement_options(db, proposal, body.venue_id, body.depart_after, next_version)
    else:
        chain = route_chain(db, proposal, proposal['venues'])
        mode = config.get('travel_mode') or 'unknown'
        travel = [item for item in proposal['sections']['timeline'] if item['type'] in ('travel','return')]
        current = time_now(config) - clock_minutes(config['start_time'])
        elapsed = sum(item['start_offset_minutes'] is not None and item['duration_minutes'] is not None
                      and item['start_offset_minutes'] + item['duration_minutes'] <= current for item in travel)
        routing, comparisons = refresh_legs(chain, mode, proposal.get('routing'), body.leg, first=elapsed)
        planned, issues = reschedule_refresh(proposal, routing)
        proposals = []
        if not issues and any(item['updated'] for item in comparisons):
            try:
                updated = assemble(facts_for(proposal, day['state'], next_version, proposal['venues']),
                                   snapshot=planned, prior=proposal)
                proposals.append(updated)
            except ValueError:
                issues.append('交通已查询，但目前无法按原活动时间应用。' if proposal['language']=='zh' else
                              'The new travel times cannot preserve the existing activities.')
        response = dict(comparisons=comparisons, issues=issues, timeline=planned['sections']['timeline'])
    preview_id = None
    if proposals:
        now = datetime.now(timezone.utc).timestamp()
        db.execute(delete(PendingDayChange).where(PendingDayChange.expires < now))
        item = PendingDayChange(id=str(uuid4()), session_id=row.id, activity_date=activity_date,
                                version=row.version, expires=now+1200, proposals=proposals)
        db.add(item)
        preview_id = item.id
    return {**response, 'id': preview_id}


def apply(db, row, activity_date, body):
    from .multi_day import refresh
    from .theme_routes import THEMES
    day_for(row, activity_date, body.version)
    pending = db.get(PendingDayChange, body.preview_id)
    if (not pending or pending.session_id != row.id or pending.activity_date != activity_date
            or pending.version != row.version or pending.expires < datetime.now(timezone.utc).timestamp()
            or not 0 <= body.index < len(pending.proposals)):
        raise HTTPException(409, '调整预览已过期，请重新查询。')
    proposal = pending.proposals[body.index]
    route_chain(db, proposal, proposal['venues'])
    new_state = deepcopy(row.state)
    child = next(day for day in new_state['days'] if day['activity_date'] == activity_date)
    state = child['state']
    venues = {venue['id'] for venue in proposal['venues']}
    config = next(day for day in new_state['requirements']['days'] if day['activity_date'] == activity_date)
    theme = THEMES.get(config.get('theme_id'))
    if theme and theme['venue_id'] not in venues:
        config.pop('theme_id')
        proposal = deepcopy(proposal)
        proposal['requirements'].pop('theme_id', None)
    for key in ('followup_search', 'revision_notice'):
        state.pop(key, None)
    state.update(proposal=proposal, requirements=proposal['requirements'], candidates=proposal['venues'], routing=proposal['routing'],
                 citations=proposal['citations'], preview_only=True, preview_acknowledged=False,
                 reply='Itinerary updated.' if proposal['language']=='en' else '已应用选中的调整，请核对当天行程。')
    child['version'] = proposal['version']
    anchor = new_state.get('quick_anchor')
    if anchor and anchor['activity_date'] == activity_date and anchor['venue_id'] not in venues:
        new_state.pop('quick_anchor')
    new_state['document_ready'] = False
    row.state = new_state
    row.version += 1
    db.delete(pending)
    refresh(row)
