import {locale} from './i18n.js'
export const weatherLabels={
 heading:['天气预报与出行建议','Weather forecast and travel advice'],
 legacy:['本方案未保存天气预报，出发前请查询。','No weather forecast was saved with this plan. Check before departure.'],
 available:['天气预报','Weather forecast'],out_of_range:['活动日期超出天气预报范围，请临近出发时查询。','The activity date is outside the forecast range. Check closer to departure.'],
 unavailable:['天气服务暂不可用，请出发前另行查询。','Weather service is temporarily unavailable. Check before departure.'],
 missing_date:['未提供可用日期，暂无法查询天气。','No usable date was provided for a weather forecast.'],
 invalid_location:['酒店位置无法用于天气查询，请另行确认。','The hotel location cannot be used for a weather lookup.'],
 no_data:['当前日期暂无天气预报数据，请稍后查询。','No forecast data is available for this date. Check later.'],
 date:['预报日期','Forecast date'],activity_date:['按用户指定活动日期查询。','Based on your specified activity date.'],
 check_in:['暂按入住日期参考，不代表已确定活动日期。','Uses check-in as a provisional reference; the activity date is not confirmed.'],
 area:['酒店周边区域参考，不能代表每个场馆的现场天气。','Regional reference near the hotel; conditions at individual venues may differ.'],
 temperature:['最低 / 最高气温','Minimum / maximum temperature'],rain_probability:['最高降雨概率','Maximum precipitation probability'],rain:['降水量','Precipitation'],wind:['最大风速','Maximum wind speed'],
 fetched:['查询时间（北京时间）','Retrieved (Beijing time)'],unknown:['暂无','Not available'],
 snapshot:['这是生成时保存的天气快照，预报会变化，请出发前再次查询。','This is the forecast snapshot saved at generation time. Forecasts change; check again before departure.']}
export function weatherLabel(key){const pair=weatherLabels[key]||weatherLabels.unknown;return pair[locale.value==='en'?1:0]}
export function weatherValue(value,unit=''){return typeof value==='number'&&Number.isFinite(value)?`${value}${unit}`:weatherLabel('unknown')}
const wmo={0:['晴','Clear sky'],1:['大部晴朗','Mainly clear'],2:['局部多云','Partly cloudy'],3:['阴','Overcast'],45:['雾','Fog'],48:['雾凇','Depositing rime fog'],51:['小毛毛雨','Light drizzle'],53:['中等毛毛雨','Moderate drizzle'],55:['强毛毛雨','Dense drizzle'],56:['轻微冻毛毛雨','Light freezing drizzle'],57:['强冻毛毛雨','Dense freezing drizzle'],61:['小雨','Slight rain'],63:['中雨','Moderate rain'],65:['大雨','Heavy rain'],66:['轻微冻雨','Light freezing rain'],67:['强冻雨','Heavy freezing rain'],71:['小雪','Slight snowfall'],73:['中雪','Moderate snowfall'],75:['大雪','Heavy snowfall'],77:['米雪','Snow grains'],80:['小阵雨','Slight rain showers'],81:['中等阵雨','Moderate rain showers'],82:['猛烈阵雨','Violent rain showers'],85:['小阵雪','Slight snow showers'],86:['强阵雪','Heavy snow showers'],95:['雷暴','Thunderstorm'],96:['雷暴伴小冰雹','Thunderstorm with slight hail'],97:['强雷暴','Heavy thunderstorm'],99:['雷暴伴大冰雹','Thunderstorm with heavy hail']}
export function weatherCodeLabel(code){return wmo[code]?.[locale.value==='en'?1:0]||weatherLabel('unknown')}
export function weatherFetchedAt(value){if(!value)return weatherLabel('unknown');const date=new Date(value);return Number.isNaN(date.valueOf())?weatherLabel('unknown'):new Intl.DateTimeFormat(locale.value==='en'?'en-GB':'zh-CN',{timeZone:'Asia/Shanghai',year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',hour12:false}).format(date)}
export const weatherAdvisories={
 rain:['可能降雨，请携带雨具，出发前确认室内备选场馆的开放与预约。','Rain is possible. Bring rain protection and confirm opening hours and reservations for indoor alternatives before departure.'],
 heat:['注意高温补水、防晒，按身体状况调整户外停留。','Prepare water and sun protection in hot weather; adjust outdoor time to your condition.'],
 cold:['注意保暖，按体感调整户外停留。','Dress warmly and adjust outdoor time to conditions.'],
 wind:['留意大风，核实交通和当地通知。','Watch for strong winds; verify transport and local notices.'],
 storm:['强天气可能影响出行，请减少户外停留，并确认交通与室内备选安排。','Severe weather may affect travel. Reduce outdoor time and confirm transport and indoor alternatives.']}
weatherAdvisories.check_before_departure=weatherLabels.snapshot
export function weatherAdvisory(code){return weatherAdvisories[code]?.[locale.value==='en'?1:0]||''}
