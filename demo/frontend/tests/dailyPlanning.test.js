import assert from 'node:assert/strict'
import {computed,reactive,ref} from 'vue'
import {date} from '../src/api.js'
import {fitThemeDaysToStay,themePlanSeed} from '../src/themeExperiences.js'
import {changeStayDate,defaultDay,isActivityDateInStay,reconcileDays,reconcileOtherActivityDates,dayMinutes,dailyRequirements,revisionRequirements,validateDays,restoreDays,pendingDates} from '../src/dailyPlanning.js'
const shared={hotel_id:'H',check_in:'2026-11-07',check_out:'2026-11-10',adults:2}
const first=defaultDay('2026-11-08');first.interest='Tea、Music';first.radius_km=7
const days=reconcileDays(['2026-11-09','2026-11-08','2026-11-08'],[first])
assert.equal(days.length,2);assert.equal(days[0],first)
assert.equal(reconcileDays(['2026-11-09'],days).length,1)
assert.equal(dayMinutes(first),480)
for(const times of [{start_time:'17:00',return_time:'09:00'},{start_time:'09:00',return_time:'09:00'},{start_time:null,return_time:'17:00'},{start_time:'25:00',return_time:'17:00'}])assert.equal(dayMinutes({...first,...times}),null)
assert.equal(validateDays(shared,days),null)
assert.equal(validateDays({...shared,check_out:'2026-11-07'},days).code,'请填写酒店及有效入住离店日期')
assert.equal(validateDays({...shared,check_out:'2026-11-08'},days).date,'2026-11-09')
assert.equal(days.length,2,'invalid stay change does not remove day cards')
assert.deepEqual(dailyRequirements(shared,days).days[0].interests,['Tea','Music'])
assert.equal(dailyRequirements(shared,days).days[0].budget_cny,null)
assert.equal(dailyRequirements(shared,[{...first,budget_cny:0}]).days[0].budget_cny,0)
assert.equal(Object.hasOwn(dailyRequirements(shared,days).days[0],'duration_minutes'),false)
const trip={days:[{activity_date:first.activity_date,state:{status:'awaiting_confirmation',proposal:{title:'ok'}}}]}
assert.deepEqual(pendingDates(trip,days),['2026-11-09'])
assert.deepEqual(pendingDates(trip,days,first.activity_date),[first.activity_date])
assert.deepEqual(pendingDates(trip,[{...first,message:'More tea'}]),[first.activity_date])
assert.equal(restoreDays({...shared,activity_date:'2026-11-08',duration_minutes:120,start_time:'10:00',interests:['Tea']})[0].return_time,'12:00')
assert.equal(restoreDays({days:[{...first,interests:['Tea']} ]})[0].interest,'Tea')
const archived=dailyRequirements(shared,days)
archived.days[1].interests=['传统技艺']
archived.days[1].interest_category_ids=[]
const restoredForm=restoreDays(archived)
restoredForm[0].budget_cny=321
const revised=revisionRequirements(shared,restoredForm,archived)
assert.equal(revised.days[0].budget_cny,321)
assert.deepEqual(revised.days[1],archived.days[1],'display normalization must not invalidate an unedited archived day')
console.log('Daily planning configuration, preservation, validation and retry checks passed.')
// Execute the real SFC orchestration with stubbed API responses.
const {readFile}=await import('node:fs/promises')
const source=await readFile(new URL('../src/views/Planner.vue',import.meta.url),'utf8')
const slice=(from,to)=>source.slice(source.indexOf(from),source.indexOf(to))

const seed=themePlanSeed('park-hotel-family','zh','2026-11-18')
const themedStay=reactive(seed.requirements)
const originalTheme={...seed.day,budget_cny:420,travel_mode:'public_transit',interest:'亲子科普和蝴蝶酥'}
const themedCards=ref([originalTheme])
const focusedDate=ref(seed.day.activity_date)
const dateControls=new Function(
 'computed','requirements','days','activeDate','date','isActivityDateInStay','changeStayDate','fitThemeDaysToStay','reconcileOtherActivityDates',
 [slice('const dateList=', 'watch(dateList,'),
  slice('function disabledOtherActivityDate(', 'function editHotel('),
  slice('function moveThemeDay(', 'function applyTrip('),
  'return {selectedDates,updateStayDate,moveThemeDay,disabledOtherActivityDate}'].join('\n'),
)(computed,themedStay,themedCards,focusedDate,date,isActivityDateInStay,changeStayDate,fitThemeDaysToStay,reconcileOtherActivityDates)

dateControls.updateStayDate('check_in','2026-12-01')
assert.equal(themedStay.check_out,'2026-12-02','moving arrival past checkout keeps the original stay length')
assert.deepEqual(themedCards.value,[{...originalTheme,activity_date:'2026-12-02'}],'move the imported day past the museum’s Tuesday closure with all settings')
assert.equal(focusedDate.value,'2026-12-02')
assert.equal(validateDays(themedStay,themedCards.value),null)
assert.deepEqual(dateControls.selectedDates.value,[],'theme date belongs to the theme card')
dateControls.updateStayDate('check_out','2026-12-04')
dateControls.selectedDates.value=['2026-12-04']
assert.equal(themedCards.value.length,2)
assert.ok(dateControls.disabledOtherActivityDate(new Date(2026,11,2)),'a theme date cannot be picked twice')
dateControls.moveThemeDay(themedCards.value[0],'2026-12-03')
assert.equal(focusedDate.value,'2026-12-03')
assert.equal(themedCards.value[1].activity_date,'2026-12-04','moving the theme day preserves other activity dates')
dateControls.updateStayDate('check_out','2026-12-03')
assert.equal(dateControls.disabledOtherActivityDate(new Date(2026,11,4)),false,'an old selected date remains removable outside the stay')
dateControls.selectedDates.value=null
assert.deepEqual(themedCards.value,[{...originalTheme,activity_date:'2026-12-03'}],'clearing other dates keeps the imported theme')
const themedRequest=dailyRequirements(themedStay,themedCards.value)
assert.equal(themedRequest.days[0].activity_date,'2026-12-03')
assert.equal(themedRequest.days[0].theme_id,'park-hotel-family')
assert.equal(themedRequest.days[0].budget_cny,420)
assert.equal(changeStayDate(shared,'check_in','2026-12-01').check_out,'2026-12-04','a multi-night stay keeps its duration')
console.log('Theme import reschedules across stay changes, respects regular closures, and survives clearing other dates.')

const orchestration=[
 slice('async function syncForm(', 'async function saveRevisionForm('),
 slice('async function reviewDay(', 'function chooseCategory('),
 slice('async function generateDocument(', 'async function saveDocument('),
].join('\n')
const session={value:null},cards={value:reconcileDays(['2026-11-08','2026-11-09'])},busy={value:false},calls=[],turns=[]
const locale={value:'zh'},activeDate={value:''}
const ready={get value(){return !!session.value?.days.every(day=>day.review?.ready)}}
const api=async(path,method,body)=>{
 calls.push({path,method,body})
 if(path==='/planner/trips')return {id:'T',version:1,language:body.language,requirements:body.requirements,days:body.requirements.days.map(d=>({activity_date:d.activity_date,state:null}))}
 const copy=structuredClone(session.value)
 copy.version++
 if(method==='PATCH')return {...copy,language:body.language,requirements:body.requirements}
 const day=copy.days.find(item=>path.includes(item.activity_date))
 if(path.endsWith('/finalize')){
  day.state.preview_only=false
  copy.document_ready=copy.days.every(item=>!item.state?.preview_only)
 }else{
  day.state={status:'awaiting_confirmation',proposal:{title:'ok'},preview_only:true}
  day.review={ready:true}
 }
 return copy
}
const exercise=new Function('locked','validation','busy','error','requirements','days','dailyRequirements','session','applyTrip','api','planningLanguage','dirty','activeDate','ready','progress',
 'beginOperation','track','elapsed','operationHeaders','applyRequirements','addTurn','focusConversation','errorOutcome','active','t',
 `let draftTimer,formPatch;const revision={value:null};${orchestration};return {reviewDay,generateDocument}`)
const {reviewDay,generateDocument}=exercise({value:false},{value:null},busy,{value:''},shared,cards,dailyRequirements,session,x=>session.value=x,api,locale,
 {get value(){return !!session.value&&session.value.language!==locale.value}},activeDate,ready,{value:''},
 ()=>({id:'review-test'}),()=>{},()=>2,()=>undefined,()=>{},(...args)=>turns.push(args),()=>{},()=>'',true,text=>text)
await reviewDay('2026-11-08')
assert.equal(calls.length,2)
assert.equal(calls[1].body.preview_only,true)
assert.equal(calls[1].body.version,1)
await generateDocument()
assert.equal(calls.length,2,'unreviewed day blocks finalization')
await reviewDay('2026-11-09','保留当前行程')
assert.equal(calls[2].body.message,'保留当前行程')
assert.equal(calls[2].body.version,2)
assert.equal(turns.filter(turn=>turn[1]==='user').length,1)
await generateDocument()
assert.equal(calls.length,5)
assert.equal(calls[3].body.version,3)
assert.equal(calls[4].body.version,4)
assert.ok(calls.slice(3).every(call=>call.path.endsWith('/finalize')))
assert.equal(session.value.document_ready,true)
assert.equal(busy.value,false)
locale.value='en'
await reviewDay('2026-11-08')
assert.equal(calls.at(-2).method,'PATCH','locale changes save trip language before reviewing')
assert.match(source,/:disabled="locked"/)
assert.match(source,/type="dates"/)
assert.ok(!source.includes('文字修改当天需求'))
assert.ok(!source.includes("'/planner/sessions','POST'"),'legacy sessions never mutate through old endpoints')
console.log('Review and document actions use the current day and latest trip version.')

assert.equal(restoreDays({...shared,activity_date:'2026-11-08',start_time:null})[0].start_time,'09:00')
assert.ok(validateDays(shared,[{...first,return_time:'09:15'}]))
assert.ok(validateDays(shared,[{...first,radius_km:0.01}]))
assert.ok(validateDays({...shared,adults:9},days))
assert.ok(validateDays({...shared,check_out:'2027-01-01'},days))
