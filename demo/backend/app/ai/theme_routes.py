"""Curated itinerary anchors from the Shanghai experience pages."""
from types import SimpleNamespace

from app.models import Venue
from app.retirement import retired_ids


ARTS = 'SHV-F7493CCDE0'
NATURE = 'theme-shanghai-natural-history-museum'
NATURE_URL = 'https://www.snhm.org.cn/cgfw/cgzx.htm'
BLUE_HEAVEN_MENU = 'https://www.sohu.com/a/1080740891_421713'
BAKERY_GUIDE = 'https://english.shanghai.gov.cn/en-GlobalTasteinShanghai2026-LocalFlavors/20260416/b2c7838bef6944fba895deb8a17e4698.html'
THEMES = {
    'jinjiang-table': {
        'hotel_id': 'JJ1089', 'venue_id': ARTS,
        'title': ('新锦江本帮菜', 'Shanghainese cooking at Jin Jiang Tower'),
        'venue_name': ('上海工艺美术博物馆', 'Shanghai Museum of Arts and Crafts'),
        'address': ('徐汇区汾阳路79号', '79 Fenyang Road, Xuhui'),
        'district': '徐汇区',
        'source': 'https://whlyj.sh.gov.cn/wbzx/20240423/dae4a800256a410bbe7e6c19bdf32f15.html',
        'intro': (
            '汾阳路历史建筑内的工艺美术博物馆陈列玉雕、刺绣、灯彩等上海传统手工艺。',
            'The museum in a historic Fenyang Road building displays traditional crafts such as jade carving, embroidery and lantern art.',
        ),
        'at_hotel': ('蓝天旋转餐厅 · 本帮午餐和休整', 'Blue Heaven · Shanghainese lunch and rest'),
        'window': (11 * 60 + 30, 14 * 60), 'duration': 120, 'minimum': 45,
        'dining': {
            'id': 'tower-blue-heaven', 'kind': 'restaurant',
            'name': ('蓝天旋转餐厅', 'Blue Heaven Revolving Restaurant'),
            'address': ('黄浦区长乐路161号，新锦江大酒店41层', '41/F, Jin Jiang Tower, 161 Changle Road, Huangpu'),
            'cuisine': ('上海本帮菜 · 景观午餐', 'Shanghainese cuisine · lunch with a view'),
            'description': ('在41层坐下来吃一顿本帮午餐，点几道招牌一起分享，也可以边吃边看窗外的上海街景。',
                            'Sit down for a Shanghainese lunch on the 41st floor. Share a few signature dishes and enjoy the city view.'),
            'dishes': (
                ('锦江烤鸭二吃', 'Jin Jiang roast duck served two ways'),
                ('桂花醋烧肉排', 'Pork ribs with osmanthus vinegar'),
                ('水晶虾仁', 'Crystal shrimp'),
                ('上海非遗酥饼', 'Shanghai flaky pastries'),
            ),
            'prices': [
                (('双人精选中餐', 'Set meal for two'), 528, 'set', 'offer', '2026-12-31', BLUE_HEAVEN_MENU),
                (('四人豪华中餐', 'Set meal for four'), 1188, 'set', 'offer', '2026-12-31', BLUE_HEAVEN_MENU),
            ],
            'booking_note': ('套餐渠道要求至少提前3天电话预约；以餐厅确认的餐位、菜单和价格为准。',
                             'The seller requires a call at least three days ahead. Confirm the table, menu and price with the restaurant.'),
            'phone': '021-64151188',
            'source_url': 'https://www.radissonhotels.com/zh-cn/hotels/jin-jiang-tower-shanghai/dining',
            'signature_source_url': 'https://zui.ms/archives/10388',
        },
        'booking_note': (
            '先向酒店总机 021-64151188 确认餐位、菜单及当期价格。',
            'Confirm a table, menu and pricing with the hotel at 021-64151188.',
        ),
    },
    'park-hotel-family': {
        'hotel_id': 'JJ1062', 'venue_id': NATURE,
        'title': ('国际饭店亲子路线', 'A family outing from Park Hotel'),
        'venue_name': ('上海自然博物馆', 'Shanghai Natural History Museum'),
        'address': ('静安区北京西路510号，静安雕塑公园内', '510 West Beijing Road, Jing’an Sculpture Park'),
        'district': '静安区',
        'source': NATURE_URL,
        'intro': (
            '上海自然博物馆在静安雕塑公园内，可参观自然史常设展，馆内另有探索中心和四维影院。',
            'The museum in Jing’an Sculpture Park has natural history galleries, an Exploration Center and a 4D cinema.',
        ),
        'at_hotel': ('帆声西饼屋 · 蝴蝶酥伴手礼', 'Park Hotel Bakery · butterfly pastries'),
        'window': (8 * 60, 22 * 60), 'duration': 20, 'minimum': 15,
        'dining': {
            'id': 'park-bakery', 'kind': 'bakery',
            'name': ('帆声西饼屋', 'Park Hotel Bakery'),
            'address': ('黄浦区黄河路28号零售窗口，国际饭店侧面', 'Bakery window at 28 Huanghe Road, beside Park Hotel, Huangpu'),
            'cuisine': ('海派西点 · 伴手礼', 'Shanghai-style pastries · takeaway'),
            'description': ('到黄河路窗口买一袋蝴蝶酥，尝尝黄油香和酥脆层次，也适合带一袋给家人。',
                            'Pick up a bag of buttery, flaky butterfly pastries at the Huanghe Road window, to share or take home.'),
            'dishes': (('蝴蝶酥', 'Butterfly pastries'),),
            'prices': [(('蝴蝶酥', 'Butterfly pastries'), 30, 'bag', 'estimate', None, BAKERY_GUIDE)],
            'booking_note': ('参考价来自2026年4月指南；当天价格、规格和供应以门店为准。',
                             'The April 2026 guide lists an approximate price. Check pack size, shelf price and stock at the shop.'),
            'phone': '021-63275225',
            'source_url': BAKERY_GUIDE,
            'signature_source_url': BAKERY_GUIDE,
        },
        'booking_note': (
            '饼屋在黄河路28号窗口，价格和库存以门店为准。',
            'Find the bakery at 28 Huanghe Road. Check stock and price at the shop.',
        ),
    },
}


def route_venue(db, venue_id):
    """Resolve the museum that appears only in the curated route."""
    row = db.get(Venue, venue_id)
    if row is not None or venue_id != NATURE:
        return row
    theme = THEMES['park-hotel-family']
    # WGS84 building centroid, OpenStreetMap way/425762388, not an entrance.
    return SimpleNamespace(
        id=NATURE, status=1, name=theme['venue_name'][0], address=theme['address'][0],
        district=theme['district'], longitude=121.45801, latitude=31.23688,
    )


def theme_candidate(db, requirements, language):
    theme = THEMES[requirements['theme_id']]
    venue = route_venue(db, theme['venue_id'])
    if not venue or venue.status != 1 or venue.id in retired_ids():
        return None
    lang = int(language == 'en')
    name = theme['venue_name'][lang]
    evidence = dict(
        id='THEME-' + venue.id, venue_id=venue.id, title=name, url=theme['source'],
        text=theme['intro'][lang], scope='venue_culture', source_type='web',
    )
    return dict(id=venue.id, name=name, address=theme['address'][lang], district=theme['district'],
                status=1, knowledge=[evidence])


def initial_stop(requirements, language, start, end):
    """Return a suggested on-site stop and its departure note, for the original hotel."""
    theme = THEMES.get(requirements.get('theme_id'))
    if not theme:
        return None, None
    lang = int(language == 'en')
    if requirements['hotel_id'] != theme['hotel_id']:
        note = ('已更换出发酒店，本次仅保留主题场馆。', 'The starting hotel changed. The theme museum is kept.')
        return None, note[lang]
    earliest, latest = theme['window']
    arrival = max(start, earliest)
    duration = min(theme['duration'], min(end, latest) - arrival)
    if duration < theme['minimum']:
        note = ('酒店内的主题停留与当前时间不匹配，请调整出发时间或向酒店另约。',
                'The hotel stop does not fit the current hours. Change the start time or arrange it separately.')
        return None, note[lang] + ' ' + theme['booking_note'][lang]
    return (arrival, duration, theme['at_hotel'][lang]), theme['booking_note'][lang]


def with_theme_dining(rows, requirements, language):
    """Present a scheduled hotel meal as dining, including older draft rows."""
    theme = THEMES.get(requirements.get('theme_id'))
    if not theme or requirements['hotel_id'] != theme['hotel_id']:
        return rows
    food = theme['dining']
    lang = int(language == 'en')
    details = {
        **{key: food[key] for key in ('id', 'kind', 'phone', 'source_url', 'signature_source_url')},
        **{key: food[key][lang] for key in ('name', 'address', 'cuisine', 'description', 'booking_note')},
        'signature_dishes': [dish[lang] for dish in food['dishes']],
        'prices': [
            dict(label=label[lang], amount_cny=amount, unit=unit, kind=kind, valid_through=valid, source_url=url)
            for label, amount, unit, kind, valid, url in food['prices']
        ],
    }
    return [
        {**row, 'type': 'dining', 'label': details['name'], 'dining': details}
        if row['type'] == 'break' and row['from_id'] == row['to_id'] == theme['hotel_id'] and row['label'] in theme['at_hotel']
        else row
        for row in rows
    ]
