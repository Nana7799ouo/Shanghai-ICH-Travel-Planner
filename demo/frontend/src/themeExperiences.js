import {nextDay, tomorrow} from './api.js'
import {defaultDay,isActivityDateInStay} from './dailyPlanning.js'
import themeVenueVisits from '../../data/theme_venue_visits.json' with {type:'json'}

const artsVisit = themeVenueVisits['SHV-F7493CCDE0']
const natureVisit = themeVenueVisits['theme-shanghai-natural-history-museum']

export const themePlanTemplates = {
  'jinjiang-table': {
    name: ['新锦江本帮菜', 'Shanghainese cooking at Jin Jiang Tower'],
    route: ['蓝天旋转餐厅 → 上海工艺美术博物馆', 'Blue Heaven → Shanghai Museum of Arts and Crafts'],
    hotelId: 'JJ1089', closedWeekday: (artsVisit.closedWeekday+1)%7, start: '12:00', end: '17:30',
    interest: ['本帮菜与海派工艺', 'Shanghainese food and traditional crafts']
  },
  'park-hotel-family': {
    name: ['国际饭店亲子路线', 'A family afternoon from Park Hotel'],
    route: ['帆声西饼屋 → 上海自然博物馆', 'Park Hotel Bakery → Shanghai Natural History Museum'],
    hotelId: 'JJ1062', closedWeekday: (natureVisit.closedWeekday+1)%7, start: '13:30', end: '17:30',
    interest: ['海派糕点与亲子自然科普', 'Shanghai pastries and family natural history']
  }
}

function isThemeOpenDay(themeId,value){
  return new Date(value+'T12:00:00').getDay()!==themePlanTemplates[themeId]?.closedWeekday
}

export function fitThemeDaysToStay(stay,days){
  if(!isActivityDateInStay(stay.check_in,stay))return days
  const occupied=new Set(days.map(day=>day.activity_date))
  return days.map(day=>{
    if(!day.theme_id||isActivityDateInStay(day.activity_date,stay))return day
    for(let value=stay.check_in;value<=stay.check_out;value=nextDay(value)){
      if(occupied.has(value)||!isThemeOpenDay(day.theme_id,value))continue
      occupied.add(value)
      return {...day,activity_date:value}
    }
    return day
  })
}

export function themePlanSeed(themeId, language, firstDate = tomorrow()) {
  if (typeof themeId !== 'string' || !Object.hasOwn(themePlanTemplates, themeId)) return null
  const theme = themePlanTemplates[themeId]
  const activityDate = isThemeOpenDay(themeId,firstDate) ? firstDate : nextDay(firstDate)
  return {
    requirements: {hotel_id: theme.hotelId, check_in: activityDate, check_out: nextDay(activityDate), adults: 2},
    day: {...defaultDay(activityDate), start_time: theme.start, return_time: theme.end,
      travel_mode: 'walk', theme_id: themeId, interest: theme.interest[language === 'en' ? 1 : 0]}
  }
}

const towerDining = 'https://www.radissonhotels.com/zh-cn/hotels/jin-jiang-tower-shanghai/dining'
const parkHotel = 'https://www.radissonhotels.com/zh-cn/hotels/park-hotel'

export const themeStops = {
  'jinjiang-table': [
    {
      id: 'blue-heaven',
      when: ['午餐', 'Lunch'],
      name: ['蓝天旋转餐厅', 'Blue Heaven Revolving Restaurant'],
      detail: ['从新锦江大酒店大堂上 41 层。想体验本帮菜，订座时先确认想点的菜是否供应。', 'Take the lift from the Jin Jiang Tower lobby to level 41. Ask which Shanghainese dishes are available when you book.'],
      address: ['黄浦区长乐路 161 号 · 新锦江大酒店 41 层', '41/F, Jin Jiang Tower, 161 Changle Road, Huangpu'],
      hours: ['每天 11:00–22:00；公示中餐套餐午市 11:00–14:00、晚市 17:00–21:00', 'Daily 11:00–22:00. Published meal offer: lunch 11:00–14:00, dinner 17:00–21:00.'],
      specialties: ['锦江烤鸭二吃、桂花醋烧肉排、水晶虾仁、上海非遗酥饼', 'Jin Jiang roast duck served two ways, pork ribs with osmanthus vinegar, crystal shrimp, and Shanghai flaky pastries'],
      prices: [
        ['双人精选中餐', 'Set meal for two', '¥528 / 套', '¥528 / set'],
        ['四人豪华中餐', 'Set meal for four', '¥1,188 / 套', '¥1,188 / set']
      ],
      priceNote: ['销售渠道公示价，套餐适用至 2026-12-31，须至少提前 3 天电话预约。当前库存、菜品及价格以确认结果为准。', 'Published seller offer valid through 31 Dec 2026. Call at least three days ahead. Confirm stock, dishes, and price before booking.'],
      phones: [{label: ['酒店总机转餐厅订座', 'Hotel switchboard for reservations'], number: '021-64151188'}],
      links: [
        {label: ['酒店餐饮与订座信息', 'Hotel dining and reservations'], url: towerDining},
        {label: ['套餐菜单与使用条件', 'Set menus and offer terms'], url: 'https://www.sohu.com/a/1080740891_421713'},
        {label: ['本帮招牌菜出处', 'Signature dish feature'], url: 'https://zui.ms/archives/10388'}
      ]
    },
    {
      id: 'arts-crafts',
      venueId: 'SHV-F7493CCDE0',
      ...artsVisit,
      when: ['餐后', 'After lunch'],
      name: ['上海工艺美术博物馆', 'Shanghai Museum of Arts and Crafts'],
      detail: ['留约 60 分钟看玉雕、刺绣和灯彩。下午场建议 13:00 后到馆。', 'Set aside about 60 minutes for jade carving, embroidery, and lantern art. Arrive after 13:00 for the afternoon session.'],
      address: ['徐汇区汾阳路 79 号', '79 Fenyang Road, Xuhui'],
    },
    {
      id: 'tower-return',
      when: ['回程', 'Return'],
      name: ['回到新锦江大酒店', 'Return to Jin Jiang Tower'],
      links: [{label: ['查看酒店与客房', 'Hotel and rooms'], url: 'https://www.radissonhotels.com/zh-cn/hotels/jin-jiang-tower-shanghai'}]
    }
  ],
  'park-hotel-family': [
    {
      id: 'park-bakery',
      when: ['出发前', 'Before leaving'],
      name: ['国际饭店 · 帆声西饼屋', 'Park Hotel Bakery'],
      detail: ['从南京西路的酒店门口绕到黄河路窗口，留出排队时间。国际饭店的蝴蝶酥可作伴手礼。', 'Head around the corner from the Park Hotel entrance to the Huanghe Road shopfront. Allow time to queue for the hotel’s butterfly pastries.'],
      address: ['黄浦区南京西路 170 号国际饭店内 · 零售窗口在黄河路 28 号', 'Park Hotel, 170 West Nanjing Road, Huangpu. Bakery window at 28 Huanghe Road.'],
      hours: ['市政府公开指南列 08:00–22:00', 'City guide lists 08:00–22:00.'],
      specialties: ['蝴蝶酥；店内另有派克路28号咖啡', 'Butterfly pastries and Park Road 28 coffee'],
      prices: [['蝴蝶酥公开参考价', 'Butterfly pastries, guide price', '约 ¥30 / 袋', 'About ¥30 / bag']],
      priceNote: ['2026 年 4 月公开指南价格。规格、现售价格和供应以当天门店为准。', 'Price from the April 2026 visitor guide. Check pack size, shelf price, and stock at the shop.'],
      phones: [{label: ['国际饭店总机', 'Hotel switchboard'], number: '021-63275225'}],
      links: [
        {label: ['导航至饼屋', 'Directions to the bakery'], url: 'https://ditu.amap.com/place/B00153BA1A'},
        {label: ['看价格与营业信息', 'Published price and hours'], url: 'https://english.shanghai.gov.cn/en-GlobalTasteinShanghai2026-LocalFlavors/20260416/b2c7838bef6944fba895deb8a17e4698.html'},
        {label: ['点心与咖啡', 'Pastries and coffee'], url: 'https://www.gzw.sh.gov.cn/shgzw_zxzx_gqdt/20260209/0d2041a6f4494fbf991984d052e11149.html'}
      ]
    },
    {
      id: 'natural-history',
      venueId: 'theme-shanghai-natural-history-museum',
      ...natureVisit,
      when: ['按已购时段', 'Ticketed time'],
      name: ['上海自然博物馆', 'Shanghai Natural History Museum'],
      address: ['静安区北京西路 510 号 · 静安雕塑公园内', '510 West Beijing Road, in Jing’an Sculpture Park'],
    },
    {
      id: 'park-return',
      when: ['回程', 'Return'],
      name: ['回到国际饭店', 'Return to Park Hotel'],
      links: [{label: ['查看酒店与客房', 'Hotel and rooms'], url: parkHotel}]
    }
  ]
}
