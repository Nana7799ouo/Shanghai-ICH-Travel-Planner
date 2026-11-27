"""Check quick visits and versioned itinerary adjustments with an isolated database."""
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch
import sys

from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'backend'))
from app.ai import quick_trips as quick, trip_adjustments as changes
from app.ai.planner import PlanningSession
from app.ai.router import apply_day_change, preview_day_change
from app.ai.venue_scheduling import VenueSchedule
from app.database import Base
from app.models import Hotel, Venue


def routed(points, mode, *, fresh=False):
    rows = []
    for origin, dest in zip(points, points[1:]):
        leg = changes.empty_leg(origin['id'], dest['id'])
        rows.append(dict(leg, status='available', error_code=None, distance_m=800.0,
                         duration_seconds=600.0 if fresh else 300.0,
                         fetched_at=datetime.now(timezone.utc).isoformat()))
    return changes.route_snapshot(mode, rows)


def knowledge(venue, documents=None):
    return [dict(id='culture-'+venue['id'], venue_id=venue['id'], title='Cultural source',
                 url='https://example.org/culture', text='Historic exhibits and local crafts.',
                 source_type='local', scope='venue_direct')]


class QuickTripTests(TestCase):
    def setUp(self):
        self.engine = create_engine('sqlite://')
        self.addCleanup(self.engine.dispose)
        Base.metadata.create_all(self.engine)
        self.owner = SimpleNamespace(id=1)
        self.other = SimpleNamespace(id=2)
        self.schedule = VenueSchedule([(540, 1020)], 960, [])
        self.date = (datetime.now(quick.BEIJING).date()+timedelta(days=1)).isoformat()
        with Session(self.engine) as db:
            db.add(Hotel(id='H',name='Hotel',address='H',longitude=121.48,latitude=31.23,status=1))
            db.add_all(Venue(id=f'V{i}',name=f'Venue {i}',address=f'V{i}',longitude=121.48+i*.001,latitude=31.23,status=1) for i in range(1,5))
            db.commit()

    def test_quick_save_handoff_and_adjustments_keep_original_until_apply(self):
        req = quick.QuickInput(hotel_id='H',activity_date=self.date,start_time='13:00',return_time='17:00',adults=2)
        mocks = (patch.object(quick, 'cultural_sources', side_effect=knowledge),
                 patch.object(changes, 'cultural_sources', side_effect=knowledge),
                 patch.object(quick, 'venue_schedule', return_value=self.schedule),
                 patch.object(changes, 'venue_schedule', return_value=self.schedule),
                 patch.object(quick, 'query_points', side_effect=routed),
                 patch.object(changes, 'query_points', side_effect=routed),
                 patch.object(quick, 'lookup_stay', return_value={'status':'error','rooms':[]}),
                 patch.object(quick, 'lookup_weather', return_value=None))
        for mock in mocks:
            mock.start()
            self.addCleanup(mock.stop)
        with Session(self.engine) as db:
            run = quick.generate(req, db)['data']
            self.assertEqual(len(run['cards']), 3)
            chosen = run['cards'][0]
            key = quick.save(run['id'], 0, db, self.owner)['data']['id']
            self.assertEqual(quick.save(run['id'], 0, db, self.owner)['data']['id'], key)
            self.assertEqual(len(quick.saved(db,self.owner)['data']), 1)
            self.assertFalse(quick.saved(db,self.other)['data'])

            preview = quick.adjust(run['id'], 0, quick.QuickAdjust(action='refresh',leg=1), db)['data']
            self.assertEqual(preview['comparisons'][0]['index'], 1)
            self.assertEqual(quick.get_run(run['id'],db)['data']['cards'][0], chosen)
            self.assertEqual(preview['cards'][0]['visit_start'],chosen['visit_start'])
            sid = quick.to_planner(run['id'],0,'zh',db,self.owner)['data']['id']
            row = db.get(PlanningSession, sid)
            draft = row.state['days'][0]['state']['proposal']
            self.assertEqual(draft['venues'][0]['id'],chosen['venue']['id'])

            query = changes.DayChangeRequest(version=row.version, action='refresh', leg=1)
            updated = preview_day_change(sid,self.date,query,db,self.owner)['data']
            self.assertTrue(updated['id'])
            self.assertEqual(row.state['days'][0]['state']['proposal'],draft)
            with self.assertRaises(HTTPException):
                apply_day_change(sid,self.date,changes.DayChangeConfirm(version=row.version, preview_id=updated['id']),db,self.other)
            output = apply_day_change(sid,self.date,changes.DayChangeConfirm(version=row.version, preview_id=updated['id']),db,self.owner)['data']
            self.assertEqual(output['days'][0]['state']['proposal']['routing']['legs'][1]['duration_seconds'],600.0)
            self.assertEqual(output['days'][0]['state']['proposal']['routing']['legs'][0]['duration_seconds'],300.0)
            with self.assertRaises(HTTPException):
                apply_day_change(sid,self.date,changes.DayChangeConfirm(version=row.version, preview_id=updated['id']),db,self.owner)

            preview = preview_day_change(sid,self.date,changes.DayChangeRequest(version=row.version,action='replace',venue_id=chosen['venue']['id']),db,self.owner)['data']
            self.assertTrue(preview['options'])
            picked = preview['options'][0]['venue']['id']
            output = apply_day_change(sid,self.date,changes.DayChangeConfirm(version=row.version, preview_id=preview['id']),db,self.owner)['data']
            self.assertEqual(output['days'][0]['state']['proposal']['venues'][0]['id'],picked)
            self.assertEqual(quick.saved(db,self.owner)['data'][0]['card'],chosen)

    def test_refresh_retains_failed_leg(self):
        path = [{'id':'H'},{'id':'V'},{'id':'H'}]
        original = routed(path,'walk')
        with patch.object(changes,'query_points',return_value=changes.failed_snapshot('walk','rate_limited')):
            result, comparisons = changes.refresh_legs(path,'walk',original,1)
        self.assertEqual(result,original)
        self.assertFalse(comparisons[0]['updated'])
        self.assertEqual(comparisons[0]['error_code'],'rate_limited')
