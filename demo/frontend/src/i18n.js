import { ref } from 'vue'
import uiEnglish from './uiEnglish.json' with { type: 'json' }
import {promoEnglish} from './promoCopy.js'

const coreEnglish = {
'适用说明':'Conditions',
'参观收费':'Admission','开放情况':'Opening hours','活动与费用':'Activities & fees','收费与开放':'Admission & opening','活动及到访说明':'Activities and visit details','需要用户亲自联系场馆核查':'You need to contact the venue yourself to verify this.',
'输入场馆名称，支持模糊搜索':'Type part of a venue name',
'场馆名称建议暂不可用，仍可手动输入':'Venue suggestions are unavailable. You can still enter a name manually.',
'酒店所在区域（可选）':'Hotel district (optional)',
'全部区域，不限酒店范围':'All districts',
'输入酒店名称或地址搜索':'Search hotel name or address',

'正在查阅本地与联网资料…':'Consulting local knowledge and web sources…',
'正在核对讲解依据…':'Checking the guide’s sources…',
'向导正在讲解…':'Your guide is speaking…',
'讲解暂存30分钟，切换功能后可继续阅读。':'Your guide is kept for 30 minutes. Switch features and return to keep reading.',
'讲解未完成，请重新生成':'This response is unfinished. Please regenerate it.',
'上次讲解未完成，请重新生成':'The previous response was interrupted. Please regenerate it.',
'暂未读取到场馆本地资料':'Local venue knowledge could not be read',
'讲解连接超时，已接收的内容尚未完成，请重新生成':'The connection timed out. The text received is unfinished; please regenerate.',
'查看向导回答':'View guide response',
'场馆':'Venues','酒店':'Hotels','向导':'Guide','策划':'Plan a trip','策划书':'My plans',
'主导航':'Main navigation','跳到正文':'Skip to content','打开个人与管理菜单':'Open account and admin menu','个人与管理':'Account and admin',
'列表视图':'List view','地图视图':'Map view','切换酒店视图':'Hotel view','左右滑动选择区域':'Swipe to choose a district',
'每日行程设置':'Daily preferences','查看方案预览':'View plan preview','返回行程设置':'Back to preferences','已选活动日期':'Selected activity dates',
'展开或收起当天设置':'Expand or collapse daily preferences',

'已知可计算必付项目小计':'Subtotal of known calculable mandatory costs',
'以下为已完成日期的合并草案；尚未完成：':'Combined draft for completed dates; still incomplete: ',
"一、全程摘要":"1. Whole-trip summary","活动天数":"Activity days","场馆数":"Venues","开始与结束时刻":"Start and end times","预算与半径":"Budget and radius","三、每日行程":"3. Daily itinerary","四、场馆与活动":"4. Venues and activities","五、统一费用":"5. Combined costs","七、统一来源":"7. Unified sources","已知行程用时":"Known itinerary time","仍有交通时间未知，完整用时待核实。":"Some travel times remain unknown; verify the complete duration.","全包总额尚不确定，未知费用不按零计算。":"The all-inclusive total remains unknown; missing costs are not treated as zero.",
  '所选日期官网房型均标记为不可预订，暂无可预订报价；不是接口故障，请调整日期或打开官网核实。': 'The official site marks the returned room types as unavailable for booking on these dates. No bookable quote is available. Try other dates or check with the hotel.',
  '打开酒店官网核对日期与房态 ↗': 'Check dates and room availability on the hotel website ↗',
  '出发时刻': 'Departure time',
"多日非遗旅行策划书":"Multi-day heritage trip plan","全程住宿与酒店费用":"Accommodation and hotel costs for the whole stay","住宿报价覆盖整个入住区间，仅展示一次；每日预算与交通费用按各天分别核对。":"Accommodation prices cover the full stay and appear once; review each day\u2019s budget and transport costs separately.","酒店费用见全程住宿，不按活动天数重复计算。":"See accommodation costs for the whole stay; hotel costs are not repeated per activity day.","第 {number} 天":"Day {number}","当天方案尚未生成。":"This day\u2019s plan has not been generated.","计划回到酒店时刻":"Planned return to hotel by",
"每天至少安排30分钟，结束时刻须晚于开始时刻，不支持跨午夜":"Allow at least 30 minutes each day; end time must follow start time, without crossing midnight","活动半径须为0.1至100公里":"Radius must be between 0.1 and 100 km","成人人数须为1至8人":"Adults must be between 1 and 8","住宿不能超过30晚":"Stay must not exceed 30 nights","活动日期不能超过31天":"Select at most 31 activity days","文字修改当天需求":"Modify this day with text","仅修改当天时间、交通、预算与兴趣；酒店及日期请用表单":"Change only this day\u2019s times, transport, budget and interests; use the form for hotel and dates",
"按活动日期分别配置并生成每日行程，核对后统一提交。":"Configure and generate each activity day, then review and submit together.","活动日期（可多选）":"Activity dates (select multiple)","开始时刻":"Start time","回到酒店时刻":"Return to hotel by","活动结束时刻":"Activity end time","小时":"hours","请检查开始与结束时刻":"Check start and end times","最后一站结束，不含返回酒店交通。":"Ends at the last venue; return travel to the hotel is excluded.","给当天助手的补充":"Additional instructions for this day","仅补充当天需求，不修改酒店、住宿日期或活动日期":"Only supplement this day; hotel, stay dates and activity date stay fixed","当天生成失败":"Daily generation failed","重新生成当天":"Regenerate this day","全部生成 / 更新":"Generate / update all days","正在生成每日方案":"Generating daily plans","尚未生成":"Not generated","选择活动日期，分别配置每日行程":"Select activity dates and configure each day","已恢复旧会话需求，请按每日配置生成新的策划。":"Previous session requirements restored. Generate a new trip using the daily configuration.","请填写酒店及有效入住离店日期":"Choose a hotel and valid check-in and check-out dates","请选择至少一个活动日期":"Select at least one activity date","活动日期须在入住与离店日期之间":"Activity dates must fall between check-in and check-out","结束时刻须晚于开始时刻，不支持跨午夜":"End time must be later than start time; overnight periods are not supported","活动半径须大于0且不超过100公里":"Radius must be greater than 0 and at most 100 km","预算须为非负数":"Budget must be non-negative","每日配置待生成":"Daily configuration ready to generate","部分日期需要重试":"Some days need retry",
  '退出': 'Sign out', '探索上海': 'Explore Shanghai', '管理工作台': 'Admin',
  '非遗场馆': 'Heritage venues', '酒店与地图': 'Hotels & map', '非遗文化向导': 'Heritage guide',
  '定制旅行方案': 'Plan a trip', '我的策划书': 'My plans', '酒店管理': 'Hotels',
  '场馆管理': 'Venues', '全部策划书': 'All plans', '用户管理': 'Users',
  '从有据可查的文化信息': 'From documented cultural knowledge', '走向属于你的城市体验': 'to a city experience of your own',
  '请填写所有必填信息': 'Please complete all required fields', '服务响应超时，请稍后重试': 'The service timed out. Please try again.',
  '无法连接服务，请检查后端是否已启动': 'Could not connect to the service. Check that the backend is running.',
  '翻译服务暂不可用，请稍后重试。': 'Translation is temporarily unavailable. Please try again.',
  '英文内容暂时无法翻译，已保留原文。': 'This content could not be translated. The original text is shown.',
  '正在翻译方案…': 'Translating plan…',
  '正在翻译回答…': 'Translating answer…',
  '正在翻译资源名称与地址…': 'Translating resource names and addresses…',
  '资源翻译暂不可用，已保留原文。': 'Resource translation is unavailable. The original text is shown.',
  '沪上非遗': 'Shanghai Heritage', '文化探索与旅行策划': 'Cultural discovery and trip planning',
  '文化旅行方案': 'Cultural trip plan', '住宿起点': 'Accommodation base', '旅行条件': 'Trip details',
  '至': 'to', '位成人': 'adults', '可用时间': 'Available time', '分钟': 'minutes', '周边': 'nearby', '公里': 'km',
  '文化兴趣：': 'Cultural interests: ', '推荐场馆': 'Recommended venues', '距酒店参考直线距离约': 'Approx. straight-line distance from hotel:',
  '活动安排': 'Activities', '酒店价格查询': 'Hotel price lookup', '报价以来源页面和入住条件为准': 'Prices depend on the source page and stay conditions',
  '查询于': 'Checked', '出发前需确认': 'To confirm before departure',
  '你的非遗文化向导': 'Your heritage guide', '结合场馆本地知识与联网资料，听技艺故事，感受文化魅力。': 'Explore the venue’s craft stories and cultural heritage through local knowledge and web sources.',
  '从一个场馆开始': 'Start with a venue', '感兴趣的场馆名称': 'Venue name', '输入场馆名称': 'Enter a venue name',
  '你想了解什么？': 'What would you like to know?', '想知道技艺特别在哪里？有已确认的体验服务吗？': 'What makes the craft distinctive? Are any visitor experiences confirmed?',
  '请向导介绍': 'Ask the guide', '输入场馆，开启一段文化对话': 'Enter a venue to begin a cultural conversation',
  '正在查阅本地与联网资料并组织介绍…': 'Checking local and web sources and preparing an introduction…',
  '联网资料暂未取得，本次依据本地资料。': 'Web sources were unavailable. This answer uses local sources.',
  '本地资料暂未取得，本次依据联网资料。': 'Local sources were unavailable. This answer uses web sources.',
  '找到多个可能的场馆，请选择': 'Several venues may match. Choose one.', '暂缺可靠资料': 'Reliable information is currently unavailable',
  '文化向导暂时不可用': 'The heritage guide is temporarily unavailable', '请填写感兴趣的场馆名称': 'Enter the name of a venue you are interested in',
  '定制你的文化旅行': 'Plan your cultural trip', '告诉我们偏好，核实方案后由你明确确认提交。': 'Share your preferences, review the plan, and confirm before submitting.',
  '新建策划': 'Start a new plan', '旅行需求': 'Trip preferences', '住宿酒店': 'Hotel', '选择酒店': 'Choose a hotel',
  '入住日期': 'Check-in', '退房日期': 'Check-out', '成人人数': 'Adults', '活动时长（分钟）': 'Activity duration (minutes)',
  '活动日期（可选）': 'Activity date (optional)', '出发时刻（可选）': 'Start time (optional)', '使用相对时间': 'Use a relative time',
  '出行方式': 'Travel mode', '待确认': 'To be confirmed', '步行': 'Walking', '公共交通': 'Public transit', '出租车': 'Taxi', '自驾': 'Driving',
  '活动终点': 'Trip endpoint', '返回酒店': 'Return to hotel', '最后一站结束': 'End at the last stop', '预算（元，可选）': 'Budget (CNY, optional)',
  '未指定': 'Not specified', '文化兴趣': 'Cultural interests', '输入感兴趣的文化或技艺，用顿号分隔': 'Enter cultural interests or crafts, separated by commas',
  '酒店周边半径（公里）': 'Radius around hotel (km)', '文字需求 / 回复助手': 'Message the assistant', '用自然语言描述或修改需求': 'Describe or update your preferences',
  '表单按钮使用上方字段；文字按钮只发送你的描述，已填写的表单不会覆盖文字修改。': 'The form button uses the fields above. The message button sends only your text and does not replace form values.',
  '按表单生成 / 更新': 'Create / update from form', '发送文字需求': 'Send message', '请先填写文字需求': 'Enter your request first',
  '等待补充需求': 'More information needed', '等待你确认': 'Awaiting your confirmation', '已提交': 'Submitted', '资料不足': 'Insufficient information',
  '当前范围无场馆':'No venues nearby', '无匹配场馆':'No matching venues', '场馆资料不足':'Insufficient venue information', '检索暂不可用':'Search temporarily unavailable',
  '服务暂不可用': 'Service unavailable', '处理中': 'Processing', '请补充：': 'Please provide: ', '方案草案': 'Draft plan',
  '请先核对行程、来源与待确认事项。点击下方按钮后保存策划书。': 'Review the itinerary, sources, and open questions. Confirm below to save the plan.',
  '我已核对，确认提交策划书': 'I have reviewed this plan. Submit it', '策划书已提交': 'Plan submitted', '查看我的策划书 →': 'View my plans →',
  '填写需求，与助手一起完善行程': 'Enter your preferences to plan your trip with the assistant', '按当前表单生成 / 更新方案': 'Create / update the plan from the current form',
  '你': 'You', '策划助手': 'Planning assistant', '已更新需求': 'Preferences updated',
}

Object.assign(uiEnglish,{'场馆讲解':'Venue guide','查看来源与详细摘录':'View sources and full excerpts','参观活动为行程建议；课程、示范与演出以场馆确认为准。':'Visit activities are suggestions; confirm any classes, demonstrations or performances before booking.'})
Object.assign(uiEnglish,{"选择非遗类别，或补充具体兴趣": "Choose categories or add specific interests", "选择非遗类别": "Choose heritage categories", "类别可多选，每类限选一次；具体兴趣可继续输入。": "Select multiple categories once each, then add specific interests.", "当前范围内还可以考虑": "Other options in your current area", "以下类别来自附近已收录场馆；开放与预约请联系场馆确认。": "These categories are based on nearby catalogued venues. Contact each venue to confirm opening and reservations.", "个附近场馆": "nearby venues", "距酒店约": "About", "直线距离": "straight-line distance", "往返交通参考": "Return travel estimate:", "前往交通参考": "Outbound travel estimate:", "实际交通时间待核实": "Travel time needs verification", "改选此类别": "Switch to this category", "更换酒店位置": "Choose another hotel", "调整搜索范围": "Adjust search radius", "可以更换酒店位置或调整半径，再查看附近的文化选择。": "Choose another hotel or adjust the radius to explore more cultural options."})
Object.assign(uiEnglish,{'兴趣或范围已修改，请重新生成当天方案。':'Your preferences have changed. Regenerate this day to update the results.'})
Object.assign(uiEnglish,{'等待重新生成':'Ready to regenerate'})
Object.assign(uiEnglish,{"根据当前已收录资料，{radius}公里范围内没有符合您文化兴趣的场馆。可改选下方类别，或更换酒店、调整范围。": "Based on the current catalogue, no venues matching your cultural interests were found within {radius} km. Choose another category below, another hotel, or a different radius.", "当前{radius}公里范围内没有已收录的非遗场馆。请更换酒店或调整范围。": "No catalogued heritage venues were found within {radius} km. Choose another hotel or adjust the radius.", "范围内有场馆，但目前没有取得与您的兴趣相符的充分介绍资料。可以尝试其他类别，或调整酒店与范围。": "Venues exist in this area, but sufficient information matching your interests was not obtained. Try other categories, another hotel, or a different radius."})
Object.assign(uiEnglish,{'场馆资料校验未通过':'Venue source validation failed','策划内容校验未通过':'Plan validation failed','策划模型暂不可用':'Planning model unavailable'})
const savedLocale = () => {
  try { return typeof localStorage === 'undefined' ? 'zh' : (localStorage.getItem('ent205_locale') === 'en' ? 'en' : 'zh') }
  catch { return 'zh' }
}
export const locale = ref(savedLocale())
export function setLocale(value) {
  locale.value = value === 'en' ? 'en' : 'zh'
  try { if (typeof localStorage !== 'undefined') localStorage.setItem('ent205_locale', locale.value) } catch { /* storage may be unavailable */ }
  if (typeof document !== 'undefined') document.documentElement.lang = locale.value === 'en' ? 'en' : 'zh-CN'
}
export function t(chineseLiteral, params) {
  if (locale.value !== 'en') return interpolate(chineseLiteral, params)
  const key = String(chineseLiteral)
  return interpolate(promoEnglish[key] || uiEnglish[key] || coreEnglish[key] || key, params)
}
function interpolate(value, params) {
  if (!params) return value
  return String(value).replace(/\{(\w+)\}/g, (all, name) => params[name] == null ? all : String(params[name]))
}
