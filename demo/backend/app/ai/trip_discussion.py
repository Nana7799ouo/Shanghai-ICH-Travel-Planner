"""Review decisions for the planning conversation and document handoff."""
import re


def hotel_booking(price):
    if price.get('reason_code') == 'no_bookable_rates':
        return 'no_inventory'
    if price.get('status') == 'available' and (price.get('rooms') or price.get('room_options')):
        return 'rates_found'
    return 'unknown'


def discussion_status(state):
    state = state or {}
    plan = state.get('proposal')
    if not plan:
        return dict(ready=False, issues=['needs_preview'], booking='unknown')
    timeline = plan['sections']['timeline']
    booking = hotel_booking(plan.get('hotel_price') or {})
    issues = []
    if not any(row['type'] in ('visit', 'activity') for row in timeline) or plan['sections']['time_check']['fits_time_budget'] is False:
        issues.append('no_itinerary')
    if (plan.get('routing') or {}).get('status') != 'available':
        issues.append('route_pending')
    if booking != 'rates_found':
        issues.append('hotel_' + booking)
    if state.get('followup_search', {}).get('options'):
        issues.append('followup_choice')
    if state.get('revision_notice'):
        issues.append('revision_pending')
    return dict(ready=not issues, issues=issues, booking=booking)


def accepts_review(message):
    return bool(re.fullmatch(
        r'\s*(?:好(?:的)?|可以|确认(?:行程|信息)?|就这样|按这个来|先按这个走|'
        r'保留(?:当前|原)(?:方案|行程)|接受待核实(?:的安排)?|'
        r'ok(?:ay)?|yes|looks good|keep (?:this|the current) (?:plan|itinerary)|accept(?: as is)?)\s*[。！.!]*\s*',
        message, re.I,
    ))


def requested_option(message, search):
    text = message.strip().casefold().rstrip('。.!！')
    if not text or re.search(r'不要|不去|不想|别加|取消|\b(?:not|don.t|skip|remove)\b', text):
        return None
    instruction = re.search(r'(?:选择|就选|选|就去|加上|安排去|想去|\bchoose\b|\badd\b|\bgo to\b)\s*(.+)', text)
    query = instruction.group(1).strip(' 「」“”"') if instruction else text
    matches = []
    for option in (search or {}).get('options', []):
        if option.get('route_status') != 'available':
            continue
        name = option['name'].casefold()
        short = re.split(r'（|\(', name)[0]
        if query in (name, short) or (instruction and len(query) >= 4 and (query in short or short in query)):
            matches.append(option['id'])
    return matches[0] if len(matches) == 1 else None


def review_plan(state):
    review = discussion_status(state)
    issues = review['issues']
    if state and state.get('preview_acknowledged'):
        issues = [issue for issue in issues if issue in ('needs_preview', 'no_itinerary', 'followup_choice', 'revision_pending')]
    return {**review, 'issues': issues, 'ready': not issues}
