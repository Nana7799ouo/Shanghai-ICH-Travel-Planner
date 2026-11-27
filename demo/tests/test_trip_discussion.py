import sys
import unittest
from datetime import timedelta
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'backend'))

from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.database import Base
from app.models import Hotel
from app.ai.planner import Plan, shanghai_today
from app.ai.router import Confirmation, MessageInput, TripFinalize, TripGenerate, confirm_trip, create_trip, finalize_trip_day, generate_trip_day
from app.ai.trip_discussion import accepts_review, requested_option
from test_plan_a_contract import fixture
from test_planner_routing import snapshot


class TripDiscussionTests(unittest.TestCase):
    def test_choice_uses_the_available_options_and_respects_rejection(self):
        search={'options':[dict(id='library',name='重固镇图书馆儿童友好阅读新空间',route_status='available')]}
        self.assertEqual(requested_option('我想去重固镇图书馆',search),'library')
        self.assertIsNone(requested_option('不要安排去重固镇图书馆',search))
        self.assertTrue(accepts_review('保留当前行程。'))
        self.assertFalse(accepts_review('确认换成出租车'))

    def test_preview_is_factual_and_final_document_preserves_the_reviewed_day(self):
        engine=create_engine('sqlite://')
        Base.metadata.create_all(engine)
        user=NS(id=1)
        _, hotel, venues, price, citations, copy=fixture()
        day=str(shanghai_today()+timedelta(days=2))
        check_out=str(shanghai_today()+timedelta(days=3))
        config=dict(hotel_id=hotel['id'],check_in=day,check_out=check_out,adults=2,days=[dict(
            activity_date=day,start_time='09:00',return_time='11:00',travel_mode='public_transit',
            end_anchor='last_venue',radius_km=5,interests=['传统技艺'],
        )])
        with Session(engine) as db:
            db.add(Hotel(**hotel,latitude=31.0,longitude=121.0,status=1))
            db.commit()
            created=create_trip(MessageInput(language='zh',requirements=config),db,user)['data']
            sid=created['id']
            with (
                patch('app.ai.planner.get_weather',return_value=None),
                patch('app.prices.query_prices',new=AsyncMock(return_value=dict(status='unavailable',rooms=[]))),
                patch('app.ai.planner.retrieve_planner_venues',return_value=dict(candidates=venues,citations=citations,venue_retrieval=[])),
                patch('app.ai.planner.get_selected_routes',return_value=snapshot()),
                patch('app.ai.planner.generate_plan_guides') as guide,
                patch('app.ai.planner.generate_plan_a_copy') as prose,
            ):
                preview=generate_trip_day(sid,day,TripGenerate(version=created['version'],preview_only=True),db,user,None)['data']
                guide.assert_not_called()
                prose.assert_not_called()
            prepared=preview['days'][0]
            self.assertTrue(prepared['state']['preview_only'])
            self.assertEqual(prepared['review']['issues'],['hotel_unknown'])
            self.assertFalse(preview['document_ready'])
            with self.assertRaises(HTTPException):
                finalize_trip_day(sid,day,TripFinalize(version=preview['version']),db,user)
            with self.assertRaises(HTTPException):
                confirm_trip(sid,Confirmation(version=preview['version'],confirm=True),db,user,None)

            acknowledged=generate_trip_day(sid,day,TripGenerate(version=preview['version'],preview_only=True,message='保留当前行程'),db,user,None)['data']
            self.assertTrue(acknowledged['days'][0]['review']['ready'])
            guide_result={venues[0]['id']:dict(result=dict(status='unavailable',answer='讲解暂不可用。'),evidence=[])}
            with (
                patch('app.ai.planner.generate_plan_guides',return_value=guide_result) as guide,
                patch('app.ai.planner.generate_plan_a_copy',return_value=copy) as prose,
            ):
                final=finalize_trip_day(sid,day,TripFinalize(version=acknowledged['version']),db,user)['data']
                guide.assert_called_once()
                prose.assert_called_once()
            self.assertTrue(final['document_ready'])
            final_day=final['days'][0]['state']['proposal']
            self.assertEqual(final_day['sections']['timeline'],prepared['state']['proposal']['sections']['timeline'])
            self.assertEqual(final_day['routing'],prepared['state']['proposal']['routing'])
            self.assertEqual(final_day['hotel_price'],prepared['state']['proposal']['hotel_price'])
            self.assertEqual(db.query(Plan).count(),0)
            saved=confirm_trip(sid,Confirmation(version=final['version'],confirm=True),db,user,None)['data']
            self.assertEqual(saved['status'],'submitted')
            self.assertEqual(db.query(Plan).count(),1)
        engine.dispose()
