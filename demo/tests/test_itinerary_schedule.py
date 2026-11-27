import sys
import unittest
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'backend'))

from app.ai.itinerary_schedule import build_timed_itinerary
from app.ai.venue_scheduling import opening_windows
from app.plan_time import BEIJING


class ItineraryScheduleTests(unittest.TestCase):
    hotel = {'id': 'hotel'}
    venue = {'id': 'SHV-994330BB76', 'name': '上海中华印刷博物馆'}
    card = {'activities': [{'evidence_ids': ['VISIT-SOURCE']}]}
    routes = {('hotel', venue['id']): (8, 'ROUTE-1'), (venue['id'], 'hotel'): (10, 'ROUTE-2')}
    generated_at = datetime(2026, 11, 15, 13, tzinfo=BEIJING)

    def build(self, activity_date='2026-11-21', start='09:00', duration=480, generated_at=None):
        return build_timed_itinerary(
            dict(activity_date=activity_date, start_time=start, duration_minutes=duration, end_anchor='hotel'),
            self.hotel, [self.venue], [self.card], self.routes, generated_at or self.generated_at, 'zh',
        )

    def test_printing_museum_has_two_visits_and_optional_afternoon_activity(self):
        rows, sources, checks = self.build()
        self.assertFalse(checks)
        self.assertEqual([r['type'] for r in rows], ['travel', 'visit', 'buffer', 'break', 'activity', 'visit', 'return'])
        self.assertEqual(rows[1]['start_offset_minutes'] + rows[1]['duration_minutes'], 120)  # 11:00 closure
        self.assertEqual((rows[3]['start_offset_minutes'], rows[3]['duration_minutes']), (150, 120))
        self.assertEqual((rows[4]['start_offset_minutes'], rows[4]['duration_minutes']), (270, 30))
        self.assertIn('数刻龟兹', rows[4]['label'])
        self.assertIn('1小时', rows[4]['booking_note'])
        self.assertEqual(rows[4]['basis_ids'], [sources[0]['id']])
        self.assertEqual(rows[1]['to_id'], rows[5]['to_id'])
        self.assertLessEqual(sum(row['duration_minutes'] for row in rows), 480)

    def test_closed_monday_proposes_no_timed_visit(self):
        rows, sources, checks = self.build(activity_date='2026-11-23')
        self.assertEqual(rows, [])
        self.assertEqual(sources, [])
        self.assertIn('没有已公布的开放时段', checks[0])

    def test_advance_booking_rule_excludes_an_impossible_activity(self):
        rows, sources, checks = self.build(
            start='15:00', duration=90, generated_at=datetime(2026, 11, 21, 15, tzinfo=BEIJING),
        )
        self.assertTrue(any(row['type'] == 'visit' for row in rows))
        self.assertFalse(any(row['type'] == 'activity' for row in rows))
        self.assertFalse(sources)
        self.assertIn('提前预约要求', checks[0])

    def test_published_windows_keep_weekday_groups_and_ignore_parent_hours(self):
        opening = dict(status='published', summary='周二至周五09:00–11:00、13:00–16:00；周一、周六13:30–16:30')
        self.assertEqual(opening_windows(opening, 1), [(540, 660), (780, 960)])
        self.assertEqual(opening_windows(opening, 5), [(810, 990)])
        self.assertEqual(opening_windows(opening, 6), [])
        self.assertIsNone(opening_windows(dict(opening, status='parent_only'), 1))
