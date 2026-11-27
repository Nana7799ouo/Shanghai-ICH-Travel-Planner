import sys
import unittest
from copy import deepcopy
from datetime import timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

sys.path.insert(0, str(Path(__file__).parents[1] / 'backend'))
from app.database import Base
from app.models import Hotel, User, Venue
from app.ai import multi_day, planner
from app.ai.router import (
    Confirmation, MessageInput, TripFinalize, TripGenerate, create_trip,
    confirm_trip, finalize_trip_day, generate_trip_day,
)
from app.ai.theme_routes import ARTS, NATURE, THEMES
from app.ai.venue_scheduling import venue_schedule


def route_fixture(points, requirements):
    legs = [
        dict(from_id=origin['id'], to_id=target['id'], status='available', distance_m=1000.0,
             duration_seconds=900.0, transit_lines=[], error_code=None,
             cost=dict(transit_fare_cny=None, taxi_fare_cny=None, tolls_cny=None))
        for origin, target in zip(points, points[1:])
    ]
    return dict(status='available', source_name='AMap',
                source_url='https://lbs.amap.com/api/webservice/guide/api/newroute',
                fetched_at='2026-11-16T12:00:00Z', mode=requirements['travel_mode'],
                coordinate_system='GCJ02', legs=legs, error_code=None)


class ThemeRouteTests(unittest.TestCase):
    def setUp(self):
        engine = create_engine('sqlite://')
        Base.metadata.create_all(engine)
        self.addCleanup(engine.dispose)
        self.db = Session(engine)
        self.addCleanup(self.db.close)
        self.user = SimpleNamespace(id=1)
        self.db.add_all([
            User(id=1, username='theme-test', password='', name='Theme Test', phone='1', status=1),
            Hotel(id='JJ1089', name='新锦江大酒店', address='长乐路161号',
                  latitude=31.219, longitude=121.457, status=1),
            Hotel(id='JJ1062', name='国际饭店', address='南京西路170号',
                  latitude=31.236, longitude=121.467, status=1),
            Venue(id=ARTS, name='工艺美术研究所', address='汾阳路79号',
                  latitude=31.212213, longitude=121.4498928, status=1),
        ])
        self.db.commit()

    def generate(self, theme, hotel, start, weekday, locale):
        day = planner.shanghai_today() + timedelta(days=1)
        day += timedelta(days=(weekday - day.weekday()) % 7)
        day_text = day.isoformat()
        requirements = dict(
            hotel_id=hotel, check_in=day_text, check_out=(day + timedelta(days=1)).isoformat(), adults=3,
            days=[dict(activity_date=day_text, start_time=start, return_time='17:30',
                       travel_mode='walk', end_anchor='hotel', radius_km=5,
                       interests=['Local experience'], theme_id=theme)],
        )
        trip = create_trip(MessageInput(language=locale, requirements=requirements), self.db, self.user)['data']
        with (patch.object(planner, 'lookup_stay', return_value={'status':'error','rooms':[]}),
              patch.object(planner, 'lookup_weather', return_value=None),
              patch('app.amap_routes.get_routes', side_effect=route_fixture)):
            preview = generate_trip_day(
                trip['id'], day_text, TripGenerate(version=trip['version'], preview_only=True), self.db, self.user,
            )['data']
        return day_text, preview

    def test_both_routes_keep_on_site_stop_and_museum_through_save(self):
        examples = [
            ('jinjiang-table', 'JJ1089', '12:00', 'zh', '蓝天旋转餐厅', ARTS, [528, 1188]),
            ('park-hotel-family', 'JJ1062', '13:30', 'en', 'Park Hotel Bakery', NATURE, [30]),
        ]
        for theme, hotel, start, language, label, museum, prices in examples:
            with self.subTest(theme=theme):
                day, trip = self.generate(theme, hotel, start, 2, language)
                entry = trip['days'][0]
                proposal = entry['state']['proposal']
                self.assertIsNotNone(proposal, entry['state'])
                self.assertEqual(proposal['venues'][0]['id'], museum)
                self.assertEqual(proposal['requirements']['adults'], 3)
                self.assertEqual(proposal['routing']['legs'][0]['to_id'], museum)
                meal = proposal['sections']['timeline'][0]
                self.assertEqual((meal['type'], meal['label']), ('dining', label))
                self.assertTrue(meal['dining']['signature_dishes'])
                self.assertEqual([price['amount_cny'] for price in meal['dining']['prices']], prices)
                self.assertNotIn('learning_takeaway', meal['dining'])
                self.assertEqual(trip['requirements']['days'][0]['theme_id'], theme)
                info = proposal['sections']['stop_cards'][0]['visitor_information']
                self.assertTrue(info['projects'])
                if museum == NATURE:
                    self.assertIn('09:15 and 13:00', info['activities']['summary'])
                    self.assertIn('third-party proxy bookings are prohibited', info['booking_rules'][1][1])
                    cinema = next(project for project in info['projects'] if project['name'][1] == '4D cinema')
                    self.assertEqual(cinema['scheduleExample']['date'], '2026-11-20')
                self.assertEqual(info['wechat']['name'], proposal['venues'][0]['name'] if language == 'zh' else '上海自然博物馆')
                ticket = next(item for item in proposal['sections']['costs']['items'] if item['item_type'] == 'venue')
                self.assertEqual(ticket['amount'], 8 if museum == ARTS else 30)
                self.assertEqual(ticket['evidence_ids'], [f'VISIT-{museum}'])
                self.assertFalse(any(row['type'] == 'activity' for row in proposal['sections']['timeline']))

                trip = generate_trip_day(
                    trip['id'], day, TripGenerate(version=trip['version'], preview_only=True, acknowledge_preview=True),
                    self.db, self.user,
                )['data']
                trip = finalize_trip_day(
                    trip['id'], day, TripFinalize(version=trip['version']), self.db, self.user,
                )['data']
                saved = confirm_trip(trip['id'], Confirmation(version=trip['version'], confirm=True),
                                     self.db, self.user)['data']
                content = self.db.get(planner.Plan, saved['plan_id']).content
                final = content['days'][0]['proposal']
                self.assertEqual(final['venues'][0]['id'], museum)
                self.assertEqual(final['sections']['timeline'][0]['dining'], meal['dining'])
                self.assertEqual(content['document']['timeline'][0]['rows'][0]['dining'], meal['dining'])
                self.assertEqual(content['document']['stop_cards'][0]['venue_id'], museum)
                self.assertEqual(content['document']['stop_cards'][0]['visitor_information'], info)
                self.assertEqual(content['document']['costs']['daily'][0]['mandatory_items'][0]['amount'], ticket['amount'])

    def test_published_last_entries_apply_separately_to_each_admission_window(self):
        crafts = venue_schedule(ARTS, '2026-11-19', 'zh')
        for hour in (11, 16):
            self.assertTrue(crafts.can_enter(hour * 60))
            self.assertFalse(crafts.can_enter(hour * 60 + 1))
        nature = venue_schedule(NATURE, '2026-11-21', 'zh')
        self.assertTrue(nature.can_enter(19 * 60))
        self.assertFalse(nature.can_enter(19 * 60 + 1))

    def test_natural_history_closure_cannot_be_confirmed(self):
        _, trip = self.generate('park-hotel-family', 'JJ1062', '13:30', 1, 'zh')
        self.assertIn('no_itinerary', trip['days'][0]['review']['issues'])

    def test_regenerate_finalized_legacy_day_refreshes_venue_details(self):
        day, trip = self.generate('park-hotel-family', 'JJ1062', '13:30', 2, 'zh')
        trip = generate_trip_day(
            trip['id'], day, TripGenerate(version=trip['version'], preview_only=True, acknowledge_preview=True),
            self.db, self.user,
        )['data']
        trip = finalize_trip_day(trip['id'], day, TripFinalize(version=trip['version']), self.db, self.user)['data']
        row = self.db.get(planner.PlanningSession, trip['id'])
        old_state = deepcopy(row.state)
        old_day = old_state['days'][0]['state']
        old_day['proposal']['sections']['stop_cards'][0]['visitor_information'] = None
        timeline = old_day['proposal']['sections']['timeline']
        row.state = old_state
        self.db.commit()

        updated = finalize_trip_day(trip['id'], day, TripFinalize(version=trip['version']), self.db, self.user)['data']
        new_day = updated['days'][0]['state']['proposal']['sections']
        self.assertEqual(new_day['timeline'], timeline)
        info = new_day['stop_cards'][0]['visitor_information']
        self.assertIn('09:15 和 13:00', info['activities']['summary'])
        self.assertTrue(info['booking_rules'])
        self.assertEqual(updated['proposal']['document']['stop_cards'][0]['visitor_information'], info)

    def test_rechecking_older_draft_adds_dining_without_changing_the_schedule(self):
        theme = 'jinjiang-table'
        day, trip = self.generate(theme, 'JJ1089', '12:00', 2, 'zh')
        original = trip['days'][0]['state']['proposal']['sections']['timeline']
        row = self.db.get(planner.PlanningSession, trip['id'])
        old_state = deepcopy(row.state)
        legacy = old_state['days'][0]['state']['proposal']['sections']['timeline'][0]
        legacy.pop('dining')
        legacy.update(type='break', label=THEMES[theme]['at_hotel'][0])
        row.state = old_state
        self.db.commit()
        with (patch.object(multi_day, 'lookup_stay', return_value={'status':'error','rooms':[]}),
              patch.object(multi_day, 'lookup_weather', return_value=None)):
            updated = generate_trip_day(
                trip['id'], day, TripGenerate(version=trip['version'], preview_only=True), self.db, self.user,
            )['data']
        self.assertEqual(updated['days'][0]['state']['proposal']['sections']['timeline'], original)


if __name__ == '__main__':
    unittest.main()
