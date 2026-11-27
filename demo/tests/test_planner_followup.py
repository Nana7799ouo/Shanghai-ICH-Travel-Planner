import sys
import unittest
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import MagicMock, patch

from fastapi import HTTPException

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'backend'))

from app.ai import planner_followup as followup


class FollowupTests(unittest.TestCase):
    message = '数刻龟兹沉浸式导览之后可以在周围再找一个别的项目吗，目前项目空窗期太长'

    def setUp(self):
        self.db = MagicMock()
        self.db.get.return_value = NS(id='museum', name='印刷馆', address='', latitude=31.0, longitude=121.0, status=1)
        self.proposal = dict(
            version=1, hotel={'id': 'hotel'}, venues=[{'id': 'museum'}], routing={'status': 'available'},
            requirements=dict(activity_date='2026-11-21', start_time='09:00', radius_km=5),
            sections={'timeline': [
                dict(type='break', to_id='museum', start_offset_minutes=150, duration_minutes=120),
                dict(type='activity', to_id='museum', label='数刻龟兹沉浸式导览',
                     start_offset_minutes=270, duration_minutes=30),
                dict(type='visit', to_id='museum', start_offset_minutes=300, duration_minutes=38),
            ]},
        )
        self.state = dict(status='awaiting_confirmation', proposal=self.proposal,
                          requirements={'interests': ['传统印刷', '石版印刷']})
        self.candidate = dict(venue={'id': 'library', 'name': '阅读空间', 'address': '福贸路260号'},
                              hotel_distance=5.75, previous_distance=3.76, in_range=False)
        self.placement = dict(start=860, end=920)

    def test_natural_append_requests_are_separate_from_interest_edits(self):
        self.assertTrue(followup.wants_followup(self.message))
        self.assertTrue(followup.wants_followup('Can you add another stop nearby?'))
        self.assertTrue(followup.wants_followup('下一站去哪里参观'))
        self.assertFalse(followup.wants_followup('把文化兴趣改成石版印刷'))
        self.assertFalse(followup.wants_followup('取消印刷博物馆，再找一个地方'))

    def test_outside_options_keep_original_and_show_both_distances(self):
        with patch.object(followup, '_catalogue', return_value=[self.candidate]), patch.object(
            followup, '_route_option', return_value=('available', self.placement),
        ) as route:
            result = followup.revise_followup(self.db, self.state, NS(message=self.message), 2, 'zh')
        self.assertEqual(route.call_args.args[-1], 14 * 60)
        self.assertEqual(result['proposal'], self.proposal)
        self.assertEqual(result['requirements'], self.state['requirements'])
        search = result['followup_search']
        self.assertEqual(search['status'], 'no_in_range')
        self.assertEqual(search['anchor_time'], '14:00')
        option, = search['options']
        self.assertFalse(option['within_radius'])
        self.assertEqual((option['hotel_distance_km'], option['previous_distance_km']), (5.75, 3.76))

    def test_in_range_choice_takes_priority(self):
        near = {**self.candidate, 'in_range': True, 'hotel_distance': 4.0}
        with patch.object(followup, '_catalogue', return_value=[near, self.candidate]), patch.object(
            followup, '_route_option', return_value=('available', self.placement),
        ) as route:
            result = followup.revise_followup(self.db, self.state, NS(message=self.message), 2, 'zh')
        self.assertEqual(result['followup_search']['status'], 'found_in_range')
        route.assert_called_once()

    def test_unverified_route_is_not_a_confirmable_choice(self):
        with patch.object(followup, '_catalogue', return_value=[{**self.candidate, 'in_range': True}]), patch.object(
            followup, '_route_option', return_value=('unverified', None),
        ):
            result = followup.revise_followup(self.db, self.state, NS(message=self.message), 2, 'zh')
        self.assertEqual(result['followup_search']['status'], 'in_range_unverified')
        with self.assertRaises(HTTPException):
            followup.revise_followup(self.db, result, NS(message='', followup_venue_id='library'), 3, 'zh')
