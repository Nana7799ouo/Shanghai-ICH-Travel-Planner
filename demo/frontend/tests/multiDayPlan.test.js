import assert from 'node:assert/strict'
import {readFile} from 'node:fs/promises'
import {createServer} from 'vite'
import {createSSRApp,h} from 'vue'
import {renderToString} from 'vue/server-renderer'
import {JSDOM} from 'jsdom'
const server=await createServer({server:{middlewareMode:true},appType:'custom'})
try {
  const {setLocale}=await server.ssrLoadModule('/src/i18n.js')
  const {default:Proposal}=await server.ssrLoadModule('/src/components/Proposal.vue')
  const {default:FollowupVenues}=await server.ssrLoadModule('/src/components/FollowupVenues.vue')
  const {default:PlanningConversation}=await server.ssrLoadModule('/src/components/PlanningConversation.vue')
  const {default:ItineraryReview}=await server.ssrLoadModule('/src/components/ItineraryReview.vue')
  const {default:BookingReview}=await server.ssrLoadModule('/src/components/BookingReview.vue')
  const {planActivityDate}=await server.ssrLoadModule('/src/planAPresentation.js')
  const fixture=JSON.parse(await readFile(new URL('./fixtures/legacy-plan-a.json',import.meta.url),'utf8'))
  setLocale('zh')
  const conversationDay=structuredClone(fixture)
  conversationDay.sections.stop_cards.push(
    {venue_id:'TEST-FIRST',name:'第一站场馆'},
    {venue_id:'TEST-SECOND',name:'第二站场馆'},
  )
  conversationDay.routing={status:'available',mode:'taxi',legs:[
    {from_id:fixture.hotel.id,to_id:'TEST-FIRST',status:'available',duration_seconds:640,distance_m:4800,steps:[{name:'不显示的详细车站'}]},
    {from_id:'TEST-FIRST',to_id:'TEST-SECOND',status:'available',duration_seconds:420,distance_m:1750},
  ]}
  conversationDay.weather={status:'available',daily:{temp_min_c:11,temp_max_c:17,precipitation_probability_pct:25}}
  const chatApp=createSSRApp({render:()=>h(PlanningConversation,{
    dates:['2026-11-21'],activeDate:'2026-11-21',
    entry:{state:{proposal:conversationDay},review:{ready:false,booking:'unknown',issues:['hotel_unknown']}},
    messages:[{role:'user',text:'下午还能加一站吗？'}],
  })})
  chatApp.component('ElButton',{render(){return h('button',{},this.$slots.default?.())}})
  chatApp.component('ElInput',{render(){return h('textarea')}})
  const chat=await renderToString(chatApp)
  for(const value of ['下午还能加一站吗？','当天行程','交通概览','11 °C','25%','酒店房态','预约核对','保留当前行程','发送'])assert.ok(chat.includes(value),value)
  const routeRows=[...chat.matchAll(/<li class="review-route-leg".*?<\/li>/gs)].map(match=>match[0])
  assert.equal(routeRows.length,2)
  assert.match(routeRows[0],/→ 第一站场馆.*4\.8 km · 约11 分钟/)
  assert.match(routeRows[1],/第一站场馆 → 第二站场馆.*1\.75 km · 约7 分钟/)
  assert.ok(!chat.includes('不显示的详细车站'))
  assert.ok(!chat.includes('保存策划书'))
  const diningDay=structuredClone(fixture)
  diningDay.sections.trip_conditions.date='2027-01-02'
  const meal={
    id:'blue-heaven',kind:'restaurant',name:'蓝天旋转餐厅',address:'长乐路161号',
    cuisine:'上海本帮菜',description:'点一道烤鸭和家人分享。',signature_dishes:['锦江烤鸭二吃'],
    prices:[{label:'双人中餐',amount_cny:528,unit:'set',kind:'offer',valid_through:'2026-12-31',source_url:'https://example.org/menu'}],
    booking_note:'提前电话预约。',phone:'021-64151188',source_url:'https://example.org/restaurant',
  }
  diningDay.sections.timeline.unshift({step:0,type:'dining',label:meal.name,dining:meal,from_id:fixture.hotel.id,to_id:fixture.hotel.id,start_offset_minutes:0,duration_minutes:45,basis_ids:[]})
  const mealTrip={schema_version:'trip-v1',sop_id:'A',language:'zh',hotel:fixture.hotel,
    requirements:{hotel_id:fixture.hotel.id,check_in:'2027-01-02',check_out:'2027-01-03',adults:2},
    hotel_price:fixture.hotel_price,days:[{activity_date:'2027-01-02',proposal:diningDay}]}
  for(const [Component,props,venueSelector] of [
    [ItineraryReview,{proposal:diningDay,review:{booking:'unknown'}},'.review-venue'],
    [Proposal,{value:diningDay},'.stop-card'],
    [Proposal,{value:mealTrip},'.stop-card'],
  ]){
    const html=await renderToString(createSSRApp({render:()=>h(Component,props)}))
    const dom=new JSDOM(html)
    const mealCard=dom.window.document.querySelector('.dining-card')
    assert.ok(mealCard)
    assert.ok(dom.window.document.querySelector(venueSelector),'dining and venues are separate cards')
    for(const label of ['上海本帮菜','锦江烤鸭二吃','¥528 / 套','往期渠道价','提前电话预约'])assert.ok(mealCard.textContent.includes(label),label)
    assert.ok(mealCard.querySelector('a[href="https://example.org/menu"]'))
    assert.doesNotMatch(mealCard.textContent,/收获|感悟|场馆活动/)
    dom.window.close()
  }
  const bookingDay=structuredClone(diningDay)
  bookingDay.sections.stop_cards=[{venue_id:'theme-shanghai-natural-history-museum',name:'上海自然博物馆',address:'北京西路510号'}]
  bookingDay.sections.stop_cards[0].visitor_information={
    projects:[{name:['化石挖掘','Fossil dig'],detail:['08:35 或现场预约','08:35 or book on site']}],
  }
  bookingDay.hotel_price={
    sources:[{url:'https://hotel.bestwehotel.com/api/hotel/queryRoomRateList'},{url:'https://hotel.bestwehotel.com/HotelDetail?hotelId=JJ1062'}],
    checked_at:'2026-11-16T10:08:00Z',
  }
  const bookingHtml=await renderToString(createSSRApp({render:()=>h(BookingReview,{proposal:bookingDay,review:{booking:'no_inventory'}})}))
  const bookingDom=new JSDOM(bookingHtml)
  const bookingCards=[...bookingDom.window.document.querySelectorAll('.booking-entry')]
  assert.equal(bookingCards.length,3)
  for(const card of bookingCards)assert.deepEqual([...card.querySelectorAll('dt')].map(node=>node.textContent),['已核实信息','需联系确认','预约入口'])
  assert.match(bookingCards[0].textContent,/往期渠道价.*528.*提前电话预约/)
  assert.ok(bookingCards[0].querySelector('a[href="tel:02164151188"]'))
  assert.match(bookingCards[1].textContent,/30.*实名门票余量/)
  assert.match(bookingCards[1].textContent,/免票人员也要线上领票/)
  assert.match(bookingCards[1].textContent,/化石挖掘.*检票入馆后.*09:15 和 13:00/)
  assert.match(bookingCards[1].textContent,/馆方禁止代约/)
  assert.match(bookingCards[1].textContent,/逃出白垩纪剧场.*每场 10 分钟/)
  assert.match(bookingCards[1].textContent,/2026-11-20 排期快照（仅供参考）.*羽龙传奇/)
  assert.match(bookingCards[1].textContent,/深时·从鱼到人.*¥68–¥118/)
  assert.doesNotMatch(bookingCards[1].textContent,/08:35|剩余 132/)
  assert.match(bookingCards[1].textContent,/主题教育活动.*逃出白垩纪剧场.*四维影院/)
  assert.ok(bookingCards[1].querySelector('a[href="https://www.snhm.org.cn/cgfw/wssp.htm"]'))
  assert.match(bookingCards[2].textContent,/官网未返回可订房型/)
  assert.ok(bookingCards[2].querySelector('a[href="https://hotel.bestwehotel.com/HotelDetail?hotelId=JJ1062"]'))
  assert.ok(!bookingHtml.includes('queryRoomRateList'),'only guest-facing room pages can be booking links')
  bookingDom.window.close()
  const museumCard={...bookingDay.sections.stop_cards[0],visitor_information:null}
  const legacyDocument={
    ...mealTrip,document:{schema_version:'trip-document-v1',stop_cards:[museumCard]},
  }
  const museumHtml=await renderToString(createSSRApp({render:()=>h(Proposal,{value:legacyDocument})}))
  const museumDom=new JSDOM(museumHtml)
  const renderedMuseum=museumDom.window.document.querySelector('.stop-card')
  const activities=[...renderedMuseum.querySelectorAll('.venue-project-tags li')].map(item=>item.textContent)
  assert.deepEqual(activities,['探索中心 · 化石挖掘','宇宙大爆炸剧场','逃出白垩纪剧场','四维影院','深时·从鱼到人（限期特展）'])
  assert.ok(renderedMuseum.querySelector('.venue-booking-details details[open]'))
  assert.match(renderedMuseum.textContent,/09:15 和 13:00.*馆方禁止代约/)
  museumDom.window.close()
  for(const language of ['zh','en']){
    setLocale(language)
    const search={status:'no_in_range',radius_km:5,anchor_name:'Print Museum',anchor_time:'14:00',options:[
      {id:'library',name:'Reading Space',within_radius:false,hotel_distance_km:5.75,previous_distance_km:3.76,route_status:'available',visit_start:'14:12',visit_end:'15:12'}
    ]}
    const optionsApp=createSSRApp({render:()=>h(FollowupVenues,{search})})
    optionsApp.component('ElButton',{render(){return h('button',{},this.$slots.default?.())}})
    const optionsHtml=await renderToString(optionsApp)
    const labels=language==='zh'?['5 公里内','距住宿酒店','距上一处停留地点','仍然加入行程']:
      ['within 5 km','Distance from hotel','Distance from previous stop','Add outside the radius']
    for(const label of [...labels,'5.75 km','3.76 km','14:12–15:12'])assert.ok(optionsHtml.includes(label),label)
    const days=['2026-11-09','2026-11-10'].map((activity_date,index)=>{
      const proposal=structuredClone(fixture);proposal.language=language
      proposal.sections.trip_conditions={...proposal.sections.trip_conditions,date:activity_date,start_time:index?'10:00':'09:00',return_time:index?'18:00':'17:00',end_anchor:'hotel'}
      return {activity_date,proposal}
    })
    const trip={schema_version:'trip-v1',sop_id:'A',language,title:language==='en'?'Two-day cultural trip':'两日非遗之旅',requirements:{hotel_id:fixture.hotel.id,check_in:'2026-11-09',check_out:'2026-11-11',adults:3},hotel:fixture.hotel,hotel_price:fixture.hotel_price,days}
    const html=await renderToString(createSSRApp({render:()=>h(Proposal,{value:trip})}))
    assert.equal((html.match(/data-sop="multi-day-A"/g)||[]).length,1)
    assert.equal((html.match(/data-sop="A"/g)||[]).length,0)
    assert.equal((html.match(/<h1[ >]/g)||[]).length,1)
    assert.equal((html.match(/<h2[ >]/g)||[]).length,7)
    assert.equal((html.match(/data-section="conditions"/g)||[]).length,1)
    for(const text of ['2026-11-09','2026-11-10','17:00','18:00'])assert.ok(html.includes(text),text)
    assert.equal((html.match(new RegExp(language==='en'?'Hotel room quotes':'酒店房型报价','g'))||[]).length,0)
    assert.equal(planActivityDate(trip),'2026-11-09 – 2026-11-10')
  }
  const {translateDisplayData}=await import('../src/translationLayer.js')
  const originalFetch=globalThis.fetch
  try {
    globalThis.fetch=async(_url,options)=>({ok:true,json:async()=>({data:{texts:JSON.parse(options.body).texts.map(text=>'Translated '+text)}})})
    const trip={schema_version:'trip-v1',title:'Trip',hotel:{id:'H',name:'Canonical hotel'},days:[{activity_date:'2026-11-09',proposal:{title:'Day A',sections:{summary:{theme:'Pottery',fit_reason:'Clay interest'}},routing:{mode:'taxi',legs:[{duration_seconds:61,cost:{taxi_fare_cny:18}}]},evidence:[{id:'E1',text:'Canonical evidence'}]}},{activity_date:'2026-11-10',proposal:{title:'Day B',sections:{summary:{theme:'Tea',fit_reason:'Tea interest'}}}}]}
    const translated=await translateDisplayData(trip,{language:'en'})
    assert.equal(translated.days[0].proposal.title,'Translated Day A')
    assert.equal(translated.document.summary.themes[0].theme,'Translated Pottery')
    assert.equal(translated.days[1].proposal.sections.summary.theme,'Translated Tea')
    assert.deepEqual(translated.days[0].proposal.routing,trip.days[0].proposal.routing)
    assert.deepEqual(translated.days[0].proposal.evidence,trip.days[0].proposal.evidence)
    assert.equal(trip.title,'Trip')
  } finally {globalThis.fetch=originalFetch}
  const {buildTripDocument}=await import('../src/tripDocumentPresentation.js')
  const dayPlan=(text)=>({sections:{summary:{theme:'Theme'},trip_conditions:{start_time:'09:00',return_time:'17:00'},timeline:[{type:'visit',basis_ids:['D1']}],stop_cards:[{venue_id:'V',name:'Unique venue',cultural_intro:'One intro',claim_ids:['C1'],activities:[{kind:'planning_suggestion',description:text,evidence_ids:['D1']}]}],departure:{checks:['Same check']}},claims:[{id:'C1',evidence_ids:['D1']}],evidence:[{id:'D1',title:text,text,url:'https://example.org/'+text,source_type:'local'}]})
  const input={schema_version:'trip-v1',language:'en',days:[{activity_date:'2026-11-09',proposal:dayPlan('Alpha source')},{activity_date:'2026-11-10',proposal:dayPlan('Beta source')}],requirements:{adults:2}}
  const snapshot=JSON.stringify(input),doc=buildTripDocument(input)
  assert.equal(doc.stop_cards.length,1)
  assert.equal(doc.stop_cards[0].occurrences.length,2)
  assert.equal(doc.departure.checks.length,1)
  assert.notEqual(doc.source_map['2026-11-09'].D1,doc.source_map['2026-11-10'].D1)
  assert.equal(doc.timeline[0].rows[0].basis_ids[0],doc.source_map['2026-11-09'].D1)
  assert.equal(doc.stop_cards[0].occurrences[1].activities[0].evidence_ids[0],doc.source_map['2026-11-10'].D1)
  assert.equal(JSON.stringify(input),snapshot)
  const shared=structuredClone(input)
  shared.days[1].proposal.evidence=structuredClone(shared.days[0].proposal.evidence)
  shared.days[1].proposal.evidence[0].retrieved_at='2026-11-10T10:00:00Z'
  const merged=buildTripDocument(shared)
  assert.equal(merged.evidence.length,1)
  assert.deepEqual(merged.evidence[0].used_dates,['2026-11-09','2026-11-10'])
  assert.equal(merged.evidence[0].retrievals.length,2)
  assert.equal(merged.source_map['2026-11-09'].D1,merged.source_map['2026-11-10'].D1)
  setLocale('en')
  const html=await renderToString(createSSRApp({render:()=>h(Proposal,{value:{...input,document:{...doc,summary:{...doc.summary,themes:[{activity_date:'2026-11-09',theme:'Backend document used'}]}}}})}))
  assert.equal((html.match(/<h1[ >]/g)||[]).length,1)
  assert.equal((html.match(/<h2[ >]/g)||[]).length,7)
  assert.equal((html.match(/One intro/g)||[]).length,1)
  assert.ok(html.includes('Backend document used'))
  assert.ok(html.includes('href="#trip-source-S001"'))
  assert.ok(html.includes('href="#trip-source-S002"'))
  assert.ok(html.includes('id="trip-source-S001"'))
  assert.ok(html.includes('id="trip-source-S002"'))
  assert.ok(html.includes('Alpha source')&&html.includes('Beta source'))
  const partial=await renderToString(createSSRApp({render:()=>h(Proposal,{value:{...input,partial:true,missing_dates:['2026-11-11']}})}))
  assert.ok(partial.includes('Combined draft for completed dates; still incomplete: '))
  assert.ok(partial.includes('2026-11-11'))
  assert.equal((partial.match(/<h2[ >]/g)||[]).length,7)
  const view=buildTripDocument(input);view.stop_cards[0].occurrences[0].activities[0].description='changed clone';assert.equal(JSON.stringify(input),snapshot)
  console.log('Multi-day actual Proposal SSR, one stay quote, daily windows and safe translation passed.')
} finally {await server.close()}
