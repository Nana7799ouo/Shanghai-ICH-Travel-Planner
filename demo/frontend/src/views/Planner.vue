<script setup>
import {ref,reactive,computed,nextTick,onMounted,onBeforeUnmount,watch} from 'vue'
import {useRoute,useRouter} from 'vue-router'
import {api,tomorrow,nextDay,date} from '../api'
import {beginOperation,elapsed,errorOutcome,operationHeaders,track} from '../analytics.js'
import CultureInterestInput from '../components/CultureInterestInput.vue'
import PlanningConversation from '../components/PlanningConversation.vue'
import {locale,t} from '../i18n'
import {resourceRecordText,useResourceTexts} from '../resourceI18n.js'
import {filterHotelOptions,hotelDistrictOptions,hotelAfterDistrictChange,useResourceOptions} from '../resourceOptions.js'
import {reconcileDays,reconcileOtherActivityDates,changeStayDate,isActivityDateInStay,dayMinutes,dailyRequirements,revisionRequirements,validateDays,restoreDays} from '../dailyPlanning.js'
import {hotelPlanQuery} from '../hotelSearch.js'
import {fitThemeDaysToStay,themePlanSeed,themePlanTemplates} from '../themeExperiences.js'

const initial=()=>({hotel_id:'',check_in:tomorrow(),check_out:nextDay(tomorrow()),adults:2})
const route=useRoute(),router=useRouter()
const requirements=reactive(initial()),days=ref([]),session=ref(null),busy=ref(false),error=ref(''),progress=ref('')
const draftSaving=ref(false),draftError=ref(''),revisionLoading=ref(false)
const themeImported=ref(false)
const revisionId=computed(()=>typeof route.query.revision==='string'?route.query.revision:'')
const importedTripId=computed(()=>typeof route.query.trip==='string'?route.query.trip:'')
const revision=computed(()=>session.value?.revision)
const planningLanguage=computed(()=>revision.value?session.value.language:locale.value)
let active=true,opening=0,draftTimer,formPatch
const activeDate=ref(''),turns=ref([]),conversationPanel=ref(null),hotelInput=ref(null)
const {rows:hotels,busy:hotelsBusy,error:hotelsError}=useResourceOptions('/hotels')
const hotelDistrict=ref(''),hotelQuery=ref('')
const hotelDistricts=computed(()=>hotelDistrictOptions(hotels.value))
const visibleHotels=computed(()=>filterHotelOptions(hotels.value,hotelDistrict.value,hotelQuery.value))
const {pending:hotelResourcePending,failed:hotelResourceFailed}=useResourceTexts(()=>hotels.value.map(hotel=>hotel.name))

function changeHotelDistrict(value){hotelQuery.value='';requirements.hotel_id=hotelAfterDistrictChange(hotels.value,requirements.hotel_id,value)}
watch([hotels,()=>requirements.hotel_id],()=>{const hotel=hotels.value.find(item=>item.id===requirements.hotel_id);if(hotel)hotelDistrict.value=hotel.district||''})
const dateList=computed(()=>days.value.map(day=>day.activity_date))
const hasThemeDay=computed(()=>days.value.some(day=>day.theme_id))
const selectedDates=computed({
 get:()=>days.value.filter(day=>!day.theme_id).map(day=>day.activity_date),
 set:dates=>{days.value=reconcileOtherActivityDates(dates,days.value)},
})
const stayCalendarStart=computed(()=>requirements.check_in?new Date(requirements.check_in+'T12:00:00'):undefined)
watch(dateList,dates=>{if(!dates.includes(activeDate.value))activeDate.value=dates[0]||''})
const activeEntry=computed(()=>session.value?.days?.find(day=>day.activity_date===activeDate.value))
const adjustment=ref(null),adjustmentError=ref('')
watch([activeDate,()=>session.value?.version],()=>{adjustment.value=null;adjustmentError.value=''})
const messages=computed(()=>[...(session.value?.turns||[]),...turns.value].filter(turn=>turn.date===activeDate.value))
const submitted=computed(()=>session.value?.status==='submitted')
const locked=computed(()=>busy.value||submitted.value||revisionLoading.value||!!(revisionId.value&&!revision.value))
const dirty=computed(()=>{
 if(!session.value)return false
 const saved=session.value.requirements
 return session.value.language!==planningLanguage.value||
  JSON.stringify(dailyRequirements(requirements,days.value))!==JSON.stringify(dailyRequirements(
   Object.fromEntries(Object.keys(initial()).map(key=>[key,saved[key]])),restoreDays(saved)))
})
const validation=computed(()=>validateDays(requirements,days.value))
const ready=computed(()=>!!session.value?.days?.length&&!dirty.value&&session.value.days.every(day=>day.review?.ready))
const displayedDocument=computed(()=>session.value?.document_ready||submitted.value ? session.value?.proposal : null)

function disabledOtherActivityDate(value){
 const day=date(value)
 return !selectedDates.value.includes(day)&&(!isActivityDateInStay(day,requirements)||dateList.value.includes(day))
}
function updateStayDate(field,value){
 Object.assign(requirements,changeStayDate(requirements,field,value))
 const updated=fitThemeDaysToStay(requirements,days.value)
 const focused=updated[dateList.value.indexOf(activeDate.value)]
 days.value=updated.sort((first,second)=>first.activity_date.localeCompare(second.activity_date))
 if(focused)activeDate.value=focused.activity_date
}
function editHotel(){document.getElementById('trip-preferences')?.scrollIntoView({block:'start',behavior:'smooth'});hotelInput.value?.focus()}
function editRadius(){document.getElementById('radius-'+activeDate.value)?.scrollIntoView({block:'center',behavior:'smooth'});document.getElementById('radius-'+activeDate.value)?.focus()}
function addTurn(day,role,text){if(text)turns.value.push({date:day,role,text})}
const themeText=value=>value[locale.value==='en'?1:0]
function moveThemeDay(day,value){
 if(!isActivityDateInStay(value,requirements)||dateList.value.includes(value))return
 days.value=days.value.map(item=>item===day?{...item,activity_date:value}:item)
  .sort((first,second)=>first.activity_date.localeCompare(second.activity_date))
 activeDate.value=value
}
function applyTrip(trip){
 if(!active)return
 session.value=trip
 if(!trip.revision)localStorage.setItem('ent205_session',trip.id)
 if(hotelPlanQuery(route.query)||themePlanSeed(route.query.theme,locale.value))void router.replace({path:'/planner'})
}
function applyRequirements(saved){
 Object.assign(requirements,Object.fromEntries(Object.keys(initial()).map(key=>[key,saved[key]??initial()[key]])))
 days.value=restoreDays(saved)
 if(days.value.some(day=>day.theme_id))themeImported.value=true
}
async function restoreSession(explicitId='',sequence=opening,requireRevision=true){
 const id=explicitId||localStorage.getItem('ent205_session')
 if(!id)return
 try{
  const restored=await api('/planner/sessions/'+encodeURIComponent(id))
  if(!active||opening!==sequence||route.path!=='/planner'||session.value)return
  if(explicitId&&requireRevision&&!restored.revision){error.value='修改草稿不存在或无法访问。';return}
  applyRequirements(restored.requirements)
  if(restored.kind==='multi_day'){
   session.value=restored
   if(explicitId&&!requireRevision)localStorage.setItem('ent205_session',restored.id)
  }
  else error.value=t('已恢复旧会话需求，请按每日配置生成新的策划。')
 }catch(e){
  if(!active||opening!==sequence)return
  if(explicitId)error.value=e.status===404?(requireRevision?'修改草稿不存在或无法访问。':'找不到这份行程。'):e.message
  else if(e.status===404&&localStorage.getItem('ent205_session')===id)localStorage.removeItem('ent205_session')
 }
}
async function openPlanner(){
 if(route.path!=='/planner')return
 const sequence=++opening
 if(revisionId.value){
  const id=revisionId.value
  if(session.value?.id===id)return
  clearForm();revisionLoading.value=true
  try{await restoreSession(id,sequence)}
  finally{if(active&&opening===sequence)revisionLoading.value=false}
  return
 }
 if(importedTripId.value){
  const id=importedTripId.value
  if(session.value?.id===id)return
  clearForm();revisionLoading.value=true
  try{await restoreSession(id,sequence,false)}
  finally{if(active&&opening===sequence)revisionLoading.value=false}
  return
 }
 if(revision.value)clearForm()
 revisionLoading.value=false
 const seed=themePlanSeed(route.query.theme,locale.value)
 if(seed){
  clearForm()
  themeImported.value=true
  Object.assign(requirements,seed.requirements)
  days.value=[seed.day]
  return
 }
 const conditions=hotelPlanQuery(route.query)
 if(!conditions){if(!session.value)await restoreSession('',sequence);return}
 clearForm()
 Object.assign(requirements,conditions)
 days.value=reconcileDays([conditions.check_in])
}
onMounted(openPlanner)
watch(()=>route.query,openPlanner)
onBeforeUnmount(()=>{active=false;clearTimeout(draftTimer)})
async function syncForm(){
 clearTimeout(draftTimer)
 if(formPatch)await formPatch
 const config=revision.value
  ? revisionRequirements(requirements,days.value,session.value.requirements)
  : dailyRequirements(requirements,days.value)
 if(!session.value){
  applyTrip(await api('/planner/trips','POST',{language:planningLanguage.value,requirements:config}))
  return
 }
 if(!dirty.value)return
 const {id,version}=session.value
 const pending=api('/planner/trips/'+id,'PATCH',{
  version,language:planningLanguage.value,requirements:config,
 }).then(trip=>{
  if(session.value?.id===id)applyTrip(trip)
 })
 formPatch=pending
 try{await pending}
 finally{if(formPatch===pending)formPatch=undefined}
}

async function saveRevisionForm(){
 if(!active||!revision.value||locked.value||validation.value||!dirty.value||draftSaving.value)return
 draftSaving.value=true;draftError.value=''
 try{
  await syncForm()
  if(active&&dirty.value&&!validation.value&&!locked.value)draftTimer=setTimeout(saveRevisionForm,400)
 }catch(e){
  draftError.value=e.status===409?'草稿已在另一端更新，请重新打开后再修改。':e.message
 }finally{draftSaving.value=false}
}

watch(()=>JSON.stringify(dailyRequirements(requirements,days.value)),()=>{
 clearTimeout(draftTimer)
 if(revision.value&&!locked.value){
  draftError.value=''
  draftTimer=setTimeout(saveRevisionForm,400)
 }
})
async function focusConversation(){
 await nextTick()
 if(window.matchMedia('(max-width:1000px)').matches)conversationPanel.value?.scrollIntoView({behavior:'smooth',block:'start'})
}
async function reviewDay(day,message='',options={}){
 if(locked.value||!day)return
 activeDate.value=day
 const problem=validation.value
 if(problem){error.value=(problem.date?problem.date+' · ':'')+t(problem.code);return}
 if(message&&!revision.value)addTurn(day,'user',message)
 const operation=beginOperation('planner_generate_clicked','planner')
 busy.value=true;error.value=''
 try{
  await syncForm()
  applyTrip(await api(`/planner/trips/${session.value.id}/days/${day}/generate`,'POST',{
   version:session.value.version,language:planningLanguage.value,message,preview_only:true,...options,
  },operationHeaders(operation)))
  applyRequirements(session.value.requirements)
  const state=session.value.days.find(item=>item.activity_date===day)?.state
  if(revision.value){
   draftError.value=''
  }else if(options.followup_venue_id&&state?.proposal&&!state.followup_search){
   addTurn(day,'assistant',state.reply)
  }else if(options.acknowledge_preview&&state?.reply){
   addTurn(day,'assistant',state.reply)
  }else if(state?.proposal&&!state.revision_notice&&!state.followup_search){
   addTurn(day,'assistant',message?state.reply:t('我先把这一天的安排发给你核对。'))
  }
  track('planner_client_result','planner',{outcome:state?.proposal?'ready':'partial',duration_ms:elapsed(operation)},operation)
 }catch(e){
  addTurn(day,'assistant',t(e.message))
  track('planner_client_result','planner',{outcome:errorOutcome(e),duration_ms:elapsed(operation)},operation)
 }finally{busy.value=false;if(active)void focusConversation()}
}
function chooseCategory(id){
 const day=days.value.find(item=>item.activity_date===activeDate.value)
 if(!day)return
 day.interest_category_ids=[id];day.interest=''
 void reviewDay(day.activity_date)
}
async function generateDocument(){
 if(locked.value||!ready.value||validation.value)return
 const operation=beginOperation('planner_confirm_clicked','planner')
 busy.value=true;error.value=''
 try{
  const prepared=session.value.days.filter(day=>day.state?.preview_only)
  const dates=(prepared.length?prepared:session.value.days.slice(0,1)).map(day=>day.activity_date)
  for(const day of dates){
   progress.value=day
   applyTrip(await api(`/planner/trips/${session.value.id}/days/${day}/finalize`,'POST',{
    version:session.value.version,
   },operationHeaders(operation)))
  }
  if(!revision.value)addTurn(activeDate.value,'assistant',t('策划书已生成，你可以查看并保存。'))
  track('planner_draft_shown','planner',{},operation)
 }catch(e){
  addTurn(activeDate.value,'assistant',t(e.message))
  track('planner_confirm_failed','planner',{outcome:errorOutcome(e)},operation)
 }finally{busy.value=false;progress.value='';if(active)void focusConversation()}
}
async function saveDocument(){
 if(locked.value||!displayedDocument.value||dirty.value||(revision.value&&session.value.version===1))return
 const operation=beginOperation('planner_confirm_clicked','planner')
 busy.value=true
 try{
  applyTrip(await api(`/planner/trips/${session.value.id}/confirm`,'POST',{
   version:session.value.version,confirm:true,
  },operationHeaders(operation)))
  if(!active)return
  if(revision.value){
   await router.push('/plans')
  }else addTurn(activeDate.value,'assistant',t('策划书已保存。'))
 }catch(e){addTurn(activeDate.value,'assistant',t(e.message))}
 finally{busy.value=false}
}
function clearForm(){
 clearTimeout(draftTimer)
 draftError.value=''
 session.value=null;days.value=[];hotelDistrict.value='';hotelQuery.value='';turns.value=[];activeDate.value=''
 themeImported.value=false
 Object.assign(requirements,initial());error.value=''
}
function reset(){
 if(busy.value)return
 clearForm()
 localStorage.removeItem('ent205_session')
 if(importedTripId.value||hotelPlanQuery(route.query)||themePlanSeed(route.query.theme,locale.value))void router.replace({path:'/planner'})
}
function clearAdjustment(){adjustment.value=null;adjustmentError.value=''}
async function changeDay(payload,index){
 if(locked.value||dirty.value||!session.value||!activeDate.value)return
 const {id,version}=session.value
 const day=activeDate.value
 const applying=index!==undefined
 const path=`/planner/trips/${encodeURIComponent(id)}/days/${day}/adjustments`
 adjustmentError.value='';busy.value=true
 if(!applying)adjustment.value=null
 try{
  if(applying){
   const trip=await api(path+'/apply','POST',{version,preview_id:adjustment.value.id,index})
   applyTrip(trip)
   if(active)applyRequirements(trip.requirements)
  }
  else adjustment.value=await api(path,'POST',{version,...payload})
 }catch(e){adjustmentError.value=e.message}
 finally{busy.value=false}
}
</script>
<template><div class="toolbar" style="justify-content:space-between"><div><h1>{{t('定制你的文化旅行')}}</h1><p class="intro">{{t('设置旅行条件，在对话中核对行程后生成策划书。')}}</p></div><el-button v-if="revisionId" @click="router.push('/plans')">{{t('返回我的策划书')}}</el-button><el-button v-else @click="reset" :disabled="busy">{{t('新建策划')}}</el-button></div>
<div v-if="revision" class="revision-status">
 <span>{{t('修改第 {number} 版',{number:revision.base_number})}}</span>
 <span v-if="!submitted" class="muted" role="status">{{t(draftSaving?'正在保存修改草稿…':dirty?'修改草稿有待保存的内容':'修改草稿已保存')}}</span>
 <el-button v-if="draftError&&dirty" type="primary" link @click="saveRevisionForm">{{t('重试保存草稿')}}</el-button>
</div>
<el-alert v-if="draftError&&dirty" :title="t(draftError)" type="warning" :closable="false"/>
<el-alert v-if="error" :title="error" type="error" :closable="false"/><p v-if="progress" role="status" aria-live="polite">{{t('正在生成策划书…')}} {{progress}}</p><div class="planner-grid"><section class="panel" id="trip-preferences"><h2>{{t('旅行需求')}}</h2><a class="mobile-only preview-link" href="#trip-preview">{{t('查看行程对话')}} ↓</a><el-form label-position="top" :disabled="locked" @submit.prevent="generateDocument()"><el-form-item :label="t('酒店所在区域（可选）')"><el-select v-model="hotelDistrict" clearable :placeholder="t('全部区域，不限酒店范围')" :aria-label="t('酒店所在区域（可选）')" :disabled="hotelsBusy" @change="changeHotelDistrict"><el-option v-for="district in hotelDistricts" :key="district.id" :label="t(district.id)+' · '+district.count" :value="district.id"/></el-select></el-form-item><el-form-item :label="t('住宿酒店')"><el-select ref="hotelInput" v-model="requirements.hotel_id" filterable clearable :loading="hotelsBusy" :filter-method="value=>hotelQuery=value" :placeholder="t('输入酒店名称或地址搜索')" :aria-label="t('住宿酒店')" :no-match-text="t('没有找到符合条件的酒店')" :no-data-text="t('没有找到符合条件的酒店')" popper-class="hotel-name-options" @visible-change="visible=>{if(!visible)hotelQuery=''}"><el-option v-for="hotel in visibleHotels" :key="hotel.id" :label="resourceRecordText(hotel,'name')" :value="hotel.id"><span class="hotel-option-name">{{resourceRecordText(hotel,'name')}}</span><small>{{t(hotel.district)}}</small></el-option></el-select></el-form-item><el-alert v-if="hotelsError" :title="t(hotelsError)" type="error" :closable="false"/><p v-if="hotelResourcePending">{{t('正在翻译资源名称与地址…')}}</p><p v-if="hotelResourceFailed">{{t('资源翻译暂不可用，已保留原文。')}}</p><div class="field-grid"><el-form-item :label="t('入住日期')"><el-date-picker :model-value="requirements.check_in" value-format="YYYY-MM-DD" @update:model-value="value=>updateStayDate('check_in',value)"/></el-form-item><el-form-item :label="t('退房日期')"><el-date-picker :model-value="requirements.check_out" value-format="YYYY-MM-DD" :default-value="stayCalendarStart" :disabled-date="value=>!!requirements.check_in&&date(value)<=requirements.check_in" @update:model-value="value=>updateStayDate('check_out',value)"/></el-form-item><el-form-item :label="t('成人人数')"><el-input-number v-model="requirements.adults" :min="1" :max="8"/></el-form-item></div><el-form-item :label="hasThemeDay?themeText(['其他活动日期（可多选）','Other activity dates (optional)']):t('活动日期（可多选）')"><el-date-picker v-model="selectedDates" type="dates" value-format="YYYY-MM-DD" :default-value="stayCalendarStart" :disabled-date="disabledOtherActivityDate"/></el-form-item><el-alert v-if="validation&&days.length" :title="(validation.date?validation.date+' · ':'')+t(validation.code)" type="warning" :closable="false"/>
<p v-if="days.length" class="days-heading">{{t('已选活动日期')}} · {{days.length}}</p><details v-for="(day,index) in days" :key="day.activity_date" class="daily-card" :open="index===0"><summary :aria-label="day.activity_date+' · '+t('展开或收起当天设置')"><span><strong>{{day.activity_date}}</strong><small>{{day.start_time||'—'}} – {{day.return_time||'—'}} · {{t('每日行程设置')}}</small></span><span class="daily-chevron" aria-hidden="true">⌄</span></summary><div class="daily-fields"><div class="field-grid"><el-form-item :label="t('出发时刻')"><el-time-picker v-model="day.start_time" value-format="HH:mm" format="HH:mm"/></el-form-item><el-form-item :label="t(day.end_anchor==='last_venue'?'活动结束时刻':'回到酒店时刻')"><el-time-picker v-model="day.return_time" value-format="HH:mm" format="HH:mm"/></el-form-item></div><p>{{t('可用时间')}}: {{dayMinutes(day)==null?t('请检查开始与结束时刻'):dayMinutes(day)/60+' '+t('小时')}}</p><p v-if="day.end_anchor==='last_venue'">{{t('最后一站结束，不含返回酒店交通。')}}</p><div class="field-grid"><el-form-item :label="t('出行方式')"><el-select v-model="day.travel_mode"><el-option v-for="(label,key) in {unknown:'待确认',walk:'步行',public_transit:'公共交通',taxi:'出租车',driving:'自驾'}" :key="key" :label="t(label)" :value="key"/></el-select></el-form-item><el-form-item :label="t('活动终点')"><el-select v-model="day.end_anchor"><el-option :label="t('返回酒店')" value="hotel"/><el-option :label="t('最后一站结束')" value="last_venue"/></el-select></el-form-item><el-form-item :label="t('预算（元，可选）')"><el-input v-model="day.budget_cny" type="number" min="0"/></el-form-item><el-form-item :label="t('酒店周边半径（公里）')"><el-input :id="'radius-'+day.activity_date" v-model.number="day.radius_km" type="number" min="0.1" max="100" step="any"/></el-form-item></div><el-form-item :label="t('文化兴趣')"><CultureInterestInput v-model="day.interest" v-model:categories="day.interest_category_ids" :input-id="'interest-'+day.activity_date" :disabled="locked"/></el-form-item>
<div v-if="themeImported" class="theme-day">
 <el-form-item :label="themeText(['当天主题路线','Theme route for this day'])">
  <el-select v-model="day.theme_id" clearable :placeholder="themeText(['自由规划','Plan without a theme'])">
   <el-option v-for="(template,id) in themePlanTemplates" :key="id" :label="themeText(template.name)" :value="id"/>
  </el-select>
 </el-form-item>
 <template v-if="themePlanTemplates[day.theme_id]">
  <p class="theme-route">{{themeText(themePlanTemplates[day.theme_id].route)}}</p>
  <p v-if="requirements.hotel_id && requirements.hotel_id!==themePlanTemplates[day.theme_id].hotelId">
   {{themeText(['更换酒店后，策划会保留主题场馆。', 'After changing hotels, the planner will keep the theme museum.'])}}
  </p>
  <el-form-item :label="themeText(['调整主题活动日期','Change theme date'])">
   <el-date-picker :model-value="isActivityDateInStay(day.activity_date,requirements)?day.activity_date:''"
    value-format="YYYY-MM-DD" :clearable="false" :default-value="stayCalendarStart"
    :disabled-date="value=>!isActivityDateInStay(date(value),requirements)||(date(value)!==day.activity_date&&dateList.includes(date(value)))"
    @update:model-value="value=>moveThemeDay(day,value)"/>
  </el-form-item>
 </template>
</div>
<el-button native-type="button" @click="reviewDay(day.activity_date)" :disabled="locked">{{t('初步确认信息')}}</el-button></div></details>
<p v-if="days.length&&!ready" class="generation-hint">{{t('请先在对话中核对各天安排。')}}</p>
<el-button type="primary" native-type="submit" :loading="busy&&!!progress" :disabled="locked||!ready||!!displayedDocument">{{t('生成策划书')}}</el-button></el-form></section>
<section ref="conversationPanel" class="panel preview-section" id="trip-preview">
 <a class="mobile-only preview-link" href="#trip-preferences">↑ {{t('返回行程设置')}}</a>
 <PlanningConversation :dates="dateList" :active-date="activeDate" :entry="activeEntry" :messages="messages"
  :busy="busy" :dirty="dirty" :locked="locked" :document="displayedDocument" :submitted="submitted" :plan-id="session?.plan_id"
  :adjustment="adjustment" :adjustment-error="adjustmentError"
  :revision="!!revision" :save-disabled="!!revision&&session.version===1"
  @date="activeDate=$event" @send="text=>reviewDay(activeDate,text)"
  @choose-stop="id=>reviewDay(activeDate,'',{followup_venue_id:id})"
  @keep="reviewDay(activeDate,'',{acknowledge_preview:true})"
  @preview-change="data=>changeDay(data)" @apply-change="index=>changeDay(null,index)" @dismiss-change="clearAdjustment"
  @category="chooseCategory" @edit-hotel="editHotel" @edit-radius="editRadius" @save="saveDocument"/>
</section></div></template>
<style scoped>
.revision-status{display:flex;align-items:center;gap:12px;flex-wrap:wrap;margin:0 0 14px}
.theme-day{margin:0 0 14px;padding:12px;border:1px solid #dfe7dc;border-radius:8px;background:#f6f8f3}
.theme-day>.el-form-item:last-child{margin-bottom:0}
.theme-day p{font-size:13px;line-height:1.55;margin:0 0 12px;color:#52695b}
.theme-day .theme-route{font-weight:600;color:#285441}
@media(min-width:1001px){.preview-section{display:flex;flex-direction:column}}
.planner-grid{display:grid;grid-template-columns:minmax(300px,.9fr) minmax(0,1.2fr);gap:22px}.daily-card{border:1px solid #dfe7dc;border-radius:8px;padding:16px;margin:18px 0}.confirm{margin-top:20px}@media(max-width:1000px){.planner-grid{grid-template-columns:1fr}}.days-heading{margin-top:26px;color:#748477;font-size:12px}.daily-card{padding:0;overflow:hidden}.daily-card summary{display:flex;justify-content:space-between;align-items:center;gap:12px;padding:16px;cursor:pointer;list-style:none;background:#f6f8f3}.daily-card summary::-webkit-details-marker{display:none}.daily-card summary strong{font-weight:600;font-size:15px}.daily-card summary small{display:block;color:#7b8b7e;margin-top:6px;font-size:11px;line-height:1.5}.daily-chevron{transition:transform .2s;font-size:22px}.daily-card[open] .daily-chevron{transform:rotate(180deg)}.daily-fields{padding:20px 16px}.preview-section{min-width:0;scroll-margin-top:90px}.preview-link{font-size:12px;line-height:1.6;padding:10px 0;margin-bottom:15px}.planner-grid>section{min-width:0}.daily-fields>p{font-size:12px;line-height:1.8;color:#728375}@media(max-width:900px){.planner-grid{gap:20px}.daily-fields{padding:18px 14px}.daily-card summary{padding:16px 14px}.daily-fields>.el-button{width:100%}.planner-grid form>.el-button{width:100%}.confirm{padding-top:16px;border-top:1px solid #e5ebe1}.planner-grid>section{padding:18px}.preview-section :deep(.el-result__title p){font-size:20px}} </style>

<style>.hotel-name-options .el-select-dropdown__item{height:auto;min-height:42px;line-height:1.6;padding-top:9px;padding-bottom:9px;white-space:normal}.hotel-name-options .hotel-option-name{display:block;font-size:13px;overflow-wrap:anywhere}.hotel-name-options small{display:block;margin-top:2px;color:#7b8b82;font-size:11px}@media(max-width:900px){.hotel-name-options .el-select-dropdown__item{padding-left:14px;padding-right:14px}}</style>
