<script setup>
import {computed,onBeforeUnmount,onMounted,ref,toRefs,watch} from 'vue'
import {useRoute,useRouter} from 'vue-router'
import {api,auth,nextDay} from '../api'
import {locale,t} from '../i18n'
import HotelAdultsInput from '../components/HotelAdultsInput.vue'
import RouteChangePreview from '../components/RouteChangePreview.vue'
import {getQuickTripSession} from '../quickTripSession.js'

const router=useRouter(),route=useRoute()
const localKey='ent205_quick_cards'
const field=value=>typeof value==='string'?value:''
const requested={hotelId:field(route.query.hotel_id),venueId:field(route.query.venue_id),
 checkIn:field(route.query.check_in),checkOut:field(route.query.check_out)}
const quickSession=getQuickTripSession(requested)
const cached=quickSession.state
const {hotel,run,choice,busy,error,screen}=toRefs(cached)
const form=cached.form
if(!cached.hotelId)Object.assign(cached,requested)
if(route.query.tab==='saved')screen.value='saved'
const change=ref(null),changeAction=ref('')
const refreshOpen=ref(false),refreshLeg=ref(null)
const notice=ref(''),savedCards=ref([]),localCards=ref([])
const interests=[{id:'see',label:'看展或演出'},{id:'make',label:'做手作'},{id:'either',label:'都可以'}]
const active=computed(()=>run.value?.cards?.[choice.value])
const hotelId=computed(()=>cached.hotelId)
const themeVenue=computed(()=>cached.venueId)
const approximate=computed(()=>[hotel.value,active.value?.venue].some(item=>item?.precision==='road_centroid'))
const savedCurrent=computed(()=>active.value&&(run.value.saved_id||[...savedCards.value,...localCards.value].some(item=>item.id===run.value.id+'-'+choice.value)))
const beforePlan=computed(()=>({path:'/planner',query:hotelId.value&&cached.checkIn&&cached.checkOut
 ? {hotel_id:hotelId.value,check_in:cached.checkIn,check_out:cached.checkOut,adults:String(form.adults)}:{}}))

function clockToday(){
 const bits=new Intl.DateTimeFormat('en-CA',{timeZone:'Asia/Shanghai',year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',hourCycle:'h23'}).formatToParts(new Date())
 const fields=Object.fromEntries(bits.map(({type,value})=>[type,value]))
 return {today:[fields.year,fields.month,fields.day].join('-'),minute:Number(fields.hour)*60+Number(fields.minute)}
}
function preset(key){
 const {today,minute}=clockToday()
 if(key==='today'&&minute<17*60-30){
  const start=Math.max(13*60,Math.ceil(minute/15)*15)
  Object.assign(form,{activity_date:today,start_time:[Math.floor(start/60),start%60].map(n=>String(n).padStart(2,'0')).join(':'),return_time:'17:00'})
 }else{
  Object.assign(form,{activity_date:nextDay(today),start_time:'09:00',return_time:'12:00'})
 }
}
const showToday=computed(()=>clockToday().minute<16*60+30)
function readLocal(){
 try{const data=JSON.parse(localStorage.getItem(localKey)||'[]');localCards.value=Array.isArray(data)?data:[]}
 catch{localCards.value=[]}
}
function writeLocal(records){
 localStorage.setItem(localKey,JSON.stringify(records.slice(0,30)))
 localCards.value=records.slice(0,30)
}
function useResult(value,index=null){
 run.value=value;choice.value=index
 hotel.value=value.hotel
 const {activity_date,start_time,return_time,adults,interest,preferred_venue_id,check_in,check_out}=value.request
 Object.assign(form,{activity_date,start_time,return_time,adults,interest})
 Object.assign(cached,{hotelId:value.hotel.id,venueId:preferred_venue_id||'',checkIn:check_in||'',checkOut:check_out||''})
 quickSession.persist()
}
async function loadSaved(){
 if(auth.token)savedCards.value=await api('/quick-trips/saved')
}
async function loadHotel(){
 if(!hotelId.value)return
 hotel.value=await api('/quick-trips/hotel/'+encodeURIComponent(hotelId.value)+'?language='+locale.value)
}
function loginFor(task){
 const target=router.resolve({path:'/quick-trip',query:{hotel_id:hotelId.value||hotel.value.id,resume:run.value.id,choice:String(choice.value),task}}).fullPath
 return router.push({path:'/login',query:{redirect:target}})
}
function currentHotelQuery(){
 return {hotel_id:cached.hotelId,...(cached.venueId?{venue_id:cached.venueId}:{})}
}
async function start(){
 const first=!form.activity_date
 if(first)preset('today')
 readLocal()
 try{
  const resume=route.query.resume
  if(typeof resume==='string'){
   const value=await api('/quick-trips/runs/'+encodeURIComponent(resume))
   const index=Number(route.query.choice)
   useResult(value,value.cards[index]?index:null)
   await router.replace({path:'/quick-trip',query:currentHotelQuery()})
   if(auth.token&&active.value&&routeTask==='details')await openPlanner()
   if(auth.token&&active.value&&routeTask==='sync')await saveCard()
  }else if(!hotel.value){
   await loadHotel()
   if(first){
    const adults=Number(route.query.adults)
    if(Number.isInteger(adults)&&adults>=1&&adults<=8)form.adults=adults
    if(cached.checkIn>clockToday().today&&/^\d{4}-\d{2}-\d{2}$/.test(cached.checkIn))form.activity_date=cached.checkIn
   }
  }
  if(screen.value==='saved')await loadSaved()
 }catch(e){error.value=e.message;if(!hotel.value)try{await loadHotel()}catch{/* keep the original error */}}
}
let routeTask
onMounted(()=>{routeTask=route.query.task;void start()})
watch([form,hotel,choice,screen],quickSession.persist,{deep:true})
onBeforeUnmount(quickSession.persist)
watch(locale,async()=>{if(hotelId.value&&!run.value)try{await loadHotel()}catch(e){error.value=e.message}})
watch(screen,async value=>{if(value==='saved')try{await loadSaved()}catch(e){error.value=e.message}})
async function generate(){
 if(busy.value||!hotel.value)return
 busy.value=true;notice.value='';error.value='';change.value=null
 try{
  useResult(await api('/quick-trips','POST',{...form,hotel_id:hotel.value.id,language:locale.value,preferred_venue_id:themeVenue.value||null,
    check_in:cached.checkIn||null,check_out:cached.checkOut||null}))
 }catch(e){error.value=e.message}
 finally{busy.value=false;quickSession.persist()}
}
async function saveCard(){
 if(busy.value||!active.value)return
 busy.value=true;error.value=''
 const id=run.value.id+'-'+choice.value
 try{
  if(auth.token){
   await api('/quick-trips/saved/'+run.value.id+'/'+choice.value,'PUT')
   writeLocal(localCards.value.filter(item=>item.id!==id))
   await loadSaved()
   notice.value='活动卡已保存到账号。'
  }else{
   writeLocal([{id,run_id:run.value.id,index:choice.value,hotel:run.value.hotel,request:run.value.request,card:active.value},
    ...localCards.value.filter(item=>item.id!==id)])
   notice.value='活动卡已保存在本机。'
  }
 }catch(e){error.value=e.message}
 finally{busy.value=false}
}
async function openPlanner(){
 if(!active.value||busy.value)return
 if(!auth.token){await loginFor('details');return}
 busy.value=true;error.value=''
 try{
  const trip=await api('/quick-trips/runs/'+run.value.id+'/'+choice.value+'/planner?language='+encodeURIComponent(run.value.request.language),'POST')
  await router.push({path:'/planner',query:{trip:trip.id}})
 }catch(e){error.value=e.message}
 finally{busy.value=false}
}
async function openSaved(entry){
 if(busy.value)return
 busy.value=true;error.value=''
 try{
  if(entry.run_id){
   try{useResult(await api('/quick-trips/runs/'+encodeURIComponent(entry.run_id)),entry.index)}
   catch(e){
    if(e.status!==404)throw e
    useResult({id:null,hotel:entry.hotel,request:entry.request,cards:[entry.card]},0)
    notice.value='活动卡已保留。出发前请重新查找以核实当前安排。'
   }
  }else useResult(await api('/quick-trips/saved/'+encodeURIComponent(entry.id)+'/open','POST'),0)
  screen.value='form'
  await router.replace({path:'/quick-trip',query:currentHotelQuery()})
 }catch(e){error.value=e.message}
 finally{busy.value=false}
}
async function removeSaved(entry){
 if(busy.value)return
 busy.value=true;error.value=''
 try{
  if(entry.run_id)writeLocal(localCards.value.filter(item=>item.id!==entry.id))
  else{await api('/quick-trips/saved/'+encodeURIComponent(entry.id),'DELETE');await loadSaved()}
 }catch(e){error.value=e.message}
 finally{busy.value=false}
}
async function checkChange(action,leg=null){
 if(busy.value||!active.value)return
 busy.value=true;change.value=null;error.value='';changeAction.value=action
 try{change.value=await api('/quick-trips/runs/'+run.value.id+'/'+choice.value+'/adjust','POST',{action,leg})}
 catch(e){error.value=e.message}
 finally{busy.value=false}
}
function applyChange(index){
 if(!change.value?.cards[index])return
 if(changeAction.value==='replace'&&route.query.venue_id){
  const query={...route.query};delete query.venue_id
  void router.replace({path:'/quick-trip',query})
 }
 useResult(change.value,index);change.value=null;refreshOpen.value=false
 notice.value='已应用调整。'
}
function clearTheme(){
 const query={...route.query};delete query.venue_id
 cached.venueId=''
 run.value=null;choice.value=null;change.value=null
 void router.replace({path:'/quick-trip',query})
}
function minutes(leg){return leg?.duration_seconds==null?'—':Math.ceil(leg.duration_seconds/60)+' '+t('分钟')}
</script>

<template>
 <section class="quick-trip">
  <h1>{{t('轻量策划助手')}}</h1>
  <p class="intro">{{t('留出一段时间，从酒店出发去体验上海。')}}</p>

  <nav class="quick-nav" :aria-label="t('活动卡')">
   <el-button text :type="screen==='form'?'primary':'default'" :aria-pressed="screen==='form'" @click="screen='form'">{{t('找活动')}}</el-button>
   <el-button text :type="screen==='saved'?'primary':'default'" :aria-pressed="screen==='saved'" @click="screen='saved'">{{t('已保存活动')}}</el-button>
  </nav>
  <el-alert v-if="error" class="quick-feedback" :title="t(error)" type="error" :closable="false"/>
  <el-alert v-if="notice" class="quick-feedback quick-notice" :title="t(notice)" type="success" :closable="false"/>

  <section v-if="screen==='saved'" class="panel">
   <el-empty v-if="!savedCards.length&&!localCards.length" :description="t('你还没有保存活动卡。')"/>
   <article v-for="entry in [...savedCards,...localCards]" :key="entry.id" class="saved-card">
    <div>
     <h3>{{entry.card.hands_on||entry.card.activity?.name||entry.card.venue.name}}</h3>
     <p class="muted">{{entry.hotel.name}} · {{entry.request.activity_date}} · {{entry.card.visit_start}}</p>
    </div>
    <div class="quick-links">
     <el-button link type="primary" :disabled="busy" @click="openSaved(entry)">{{t('打开活动卡')}}</el-button>
     <el-button link :disabled="busy" @click="removeSaved(entry)">{{t('移除')}}</el-button>
    </div>
   </article>
  </section>

  <section v-else-if="!hotel" class="panel">
   <p class="muted missing-hotel">{{t('先选择从哪家酒店出发。')}}</p>
   <el-button tag="router-link" type="primary" to="/hotels">{{t('选择出发酒店')}}</el-button>
  </section>

  <div v-else class="quick-workspace">
   <section class="panel quick-panel">
    <div class="quick-hotel">
     <div>
      <h2>{{hotel.name}}</h2>
      <p class="muted">{{hotel.address}}</p>
     </div>
     <router-link to="/hotels">{{t('换一家酒店')}}</router-link>
    </div>
    <div v-if="themeVenue" class="quick-theme muted">
     <span>{{t('正在按主题场馆查找时段。')}}</span>
     <el-button link type="primary" class="clear-theme" :disabled="busy" @click="clearTheme">{{t('改为查找酒店周边')}}</el-button>
    </div>

    <form class="quick-form" @submit.prevent="generate">
     <fieldset :disabled="busy">
      <legend>{{t('什么时候有空？')}}</legend>
      <div class="quick-presets">
       <el-button v-if="showToday" plain @click="preset('today')">{{t('今天下午')}}</el-button>
       <el-button plain @click="preset('tomorrow')">{{t('明天上午')}}</el-button>
      </div>
      <div class="quick-time">
       <label>{{t('出游日期')}}<input v-model="form.activity_date" type="date" :min="clockToday().today" required></label>
       <label>{{t('出发时刻')}}<input v-model="form.start_time" type="time" required></label>
       <label>{{t('回到酒店时刻')}}<input v-model="form.return_time" type="time" required></label>
      </div>
     </fieldset>
     <fieldset :disabled="busy">
      <legend>{{t('想看还是想动手？')}}</legend>
      <el-radio-group v-model="form.interest" :aria-label="t('想看还是想动手？')" :disabled="busy">
       <el-radio v-for="item in interests" :key="item.id" :value="item.id">{{t(item.label)}}</el-radio>
      </el-radio-group>
     </fieldset>
     <fieldset :disabled="busy">
      <legend>{{t('有几个人？')}}</legend>
      <div class="guest-field"><HotelAdultsInput v-model="form.adults" :disabled="busy"/></div>
     </fieldset>
     <div class="quick-submit">
      <el-button type="primary" native-type="submit" :disabled="busy" :loading="busy">{{t(busy?'正在核对活动和交通…':'查找活动')}}</el-button>
      <p class="muted">{{t('单日往返 · 按公共交通估算')}}</p>
     </div>
    </form>
    <div class="quick-footer">
     <p class="muted">{{t('条件和活动结果暂存30分钟，切换功能后可继续查看。')}}</p>
     <router-link class="planner-direct" :to="beforePlan">{{t('直接进入完整策划')}} →</router-link>
    </div>
   </section>

   <section class="panel quick-results" aria-live="polite" :aria-busy="busy">
    <h2>{{t('可选活动')}}</h2>
    <p v-if="!run&&busy" class="muted empty-results">{{t('正在核对活动和交通…')}}</p>
    <el-empty v-else-if="!run" :description="t('查找后会显示可选活动。')"/>
    <template v-else>
     <el-alert v-if="run.partial" class="quick-feedback" :title="t('部分场馆的路线暂未核实。')" type="warning" :closable="false"/>
     <p v-if="!run.cards.length" class="muted empty-results">{{t('当前时段没有可核实的活动。可以延长时间，或将偏好改为「都可以」。')}}</p>
     <article v-for="(card,i) in run.cards" :key="card.venue.id" class="quick-card" :class="{chosen:choice===i}">
      <div class="card-heading">
       <h3>{{card.hands_on||card.activity?.name||card.venue.name}}</h3>
       <el-tag size="small" effect="plain" :type="card.hands_on?'warning':'success'">{{t(card.hands_on?'手作时段待确认':card.activity?'场馆项目':'场馆参观')}}</el-tag>
      </div>
      <p class="muted">{{card.venue.address}}</p>
      <dl class="card-facts">
       <div><dt>{{t('活动时段')}}</dt><dd>{{card.visit_start}}–{{card.visit_end}}</dd></div>
       <div v-if="card.depart_at"><dt>{{t('预计从酒店出发')}}</dt><dd>{{card.depart_at}}</dd></div>
       <div><dt>{{t('往返交通')}}</dt><dd>{{minutes(card.routing.legs[0])}} + {{minutes(card.routing.legs[1])}}</dd></div>
       <div><dt>{{t('预计到酒店')}}</dt><dd>{{card.return_at}}</dd></div>
       <div><dt>{{t('费用')}}</dt><dd>{{card.visit_cost==null?t('费用待核实'):t('参观参考 {amount} 元/人',{amount:card.visit_cost})}}</dd></div>
      </dl>
      <p class="muted card-note">{{card.hands_on?t('此时间为预留，手作场次、时长和费用请向场馆确认。'):card.activity?.booking_note||card.information?.opening?.summary||t('出发前向场馆核对。')}}</p>
      <div class="quick-links card-actions">
       <el-button class="quick-choice" link type="primary" :aria-pressed="choice===i" :disabled="busy" @click="choice=i;change=null;refreshOpen=false">{{t(choice===i?'已选活动':'选这个活动')}}</el-button>
       <a v-if="card.activity?.source_url" :href="card.activity.source_url" target="_blank" rel="noopener noreferrer">{{t('查看项目来源')}} ↗</a>
      </div>

      <section v-if="choice===i" class="quick-selected">
       <h3 class="selected-title">{{t('已选活动')}} · {{active.hands_on||active.activity?.name||active.venue.name}}</h3>
       <p v-if="approximate" class="muted">{{t('部分点位按道路位置估算，出发前请核对入口。')}}</p>
       <template v-if="run.id">
        <div class="quick-links selected-primary">
         <el-button type="primary" :disabled="busy||savedCurrent" @click="saveCard">{{t(savedCurrent?'已保存':'保存活动')}}</el-button>
         <el-button plain :disabled="busy" @click="openPlanner">{{t('继续做详细策划')}}</el-button>
         <el-button v-if="!auth.token&&savedCurrent" link type="primary" :disabled="busy" @click="loginFor('sync')">{{t('登录并同步')}}</el-button>
        </div>
        <div class="quick-links">
         <el-button link type="primary" :disabled="busy" :aria-expanded="refreshOpen" @click="refreshOpen=!refreshOpen;change=null">{{t('只刷新交通')}}</el-button>
         <el-button link type="primary" :disabled="busy" @click="refreshOpen=false;checkChange('replace')">{{t('换掉这一站')}}</el-button>
        </div>
       </template>
       <form v-if="refreshOpen" class="refresh-form" @submit.prevent="checkChange('refresh',refreshLeg)">
        <label>{{t('要刷新的路段')}}
         <select v-model="refreshLeg" :disabled="busy">
          <option :value="null">{{t('刷新剩余交通')}}</option>
          <option :value="0">{{t('从酒店到场馆')}}</option>
          <option :value="1">{{t('从场馆回酒店')}}</option>
         </select>
        </label>
        <el-button plain native-type="submit" :disabled="busy">{{t('预览调整')}}</el-button>
       </form>
       <template v-if="change">
        <RouteChangePreview v-if="changeAction==='refresh'" :comparisons="change.comparisons"
          :names="{[hotel.id]:hotel.name,[active.venue.id]:active.venue.name}"/>
        <p v-if="change.conflict" role="status">{{t('新交通时间与原活动时段冲突。可以换站或保留当前安排。')}}</p>
        <p v-if="!change.cards.length&&!change.conflict">{{t(change.partial?'部分路线查询未完成，可稍后再试。':'当前剩余时间没有新的可核实方案。')}}</p>
        <div v-for="(candidate,j) in change.cards" :key="candidate.venue.id" class="quick-option">
         <div>
          <strong>{{candidate.hands_on||candidate.activity?.name||candidate.venue.name}}</strong>
          <p class="muted">{{candidate.visit_start}}–{{candidate.visit_end}} · {{t('预计到酒店')}} {{candidate.return_at}}</p>
          <p v-if="candidate.activity||candidate.hands_on" class="muted">{{candidate.activity?.booking_note||t('手作时段待确认')}}</p>
         </div>
         <el-button link type="primary" :disabled="busy" @click="applyChange(j)">{{t('确认采用')}}</el-button>
        </div>
        <el-button link :disabled="busy" @click="change=null">{{t('保留当前行程')}}</el-button>
       </template>
      </section>
     </article>
    </template>
   </section>
  </div>
 </section>
</template>

<style scoped>
.quick-trip {
 font-size:var(--el-font-size-base);
 line-height:1.6;
}
.quick-trip :deep(.el-button) {
 font-family:inherit;
 margin-left:0;
}
.quick-nav,
.quick-links,
.quick-presets,
.quick-theme {
 display:flex;
 flex-wrap:wrap;
 align-items:center;
 gap:8px 12px;
}
.quick-nav {
 gap:0 16px;
 border-bottom:1px solid #e2e9e3;
 margin-bottom:20px;
}
.quick-nav .el-button {
 border-radius:0;
 border-bottom:2px solid transparent;
 padding-inline:4px;
}
.quick-nav .el-button[aria-pressed=true] {
 border-bottom-color:var(--el-color-primary);
 font-weight:600;
}
.quick-workspace {
 display:grid;
 grid-template-columns:minmax(300px,.9fr) minmax(0,1.2fr);
 gap:22px;
 align-items:start;
}
.quick-hotel,
.card-heading,
.saved-card,
.quick-option {
 display:flex;
 justify-content:space-between;
 align-items:center;
 flex-wrap:wrap;
 gap:6px 12px;
}
.quick-hotel h2,
.quick-results h2 {
 font-size:18px;
 line-height:1.5;
 margin:0;
}
.quick-results {
 align-self:stretch;
}
.quick-hotel h2,
.card-heading h3 {
 overflow-wrap:anywhere;
}
.quick-hotel p,
.saved-card p,
.quick-option p,
.quick-card > p,
.quick-selected > p {
 margin:4px 0 0;
}
.quick-hotel a,
.planner-direct {
 font-size:var(--el-font-size-base);
}
.quick-theme {
 margin:12px 0 0;
}
.quick-form fieldset {
 min-width:0;
 border:0;
 border-top:1px solid #e5ebe4;
 padding:12px 0 0;
 margin:18px 0 0;
}
.quick-form legend {
 font-size:var(--el-font-size-base);
 font-weight:600;
 padding:0 8px 0 0;
}
.quick-time {
 display:grid;
 grid-template-columns:repeat(2,minmax(0,1fr));
 gap:12px;
 margin-top:12px;
}
.quick-time label:first-child {
 grid-column:1/-1;
}
.quick-time label,
.refresh-form label {
 display:grid;
 gap:6px;
 min-width:0;
 color:var(--el-text-color-regular);
}
.quick-time input,
.refresh-form select {
 width:100%;
 min-width:0;
 min-height:var(--el-component-size,32px);
 padding:4px 10px;
 border:1px solid var(--el-border-color);
 border-radius:var(--el-border-radius-base);
 background:var(--el-fill-color-blank);
 color:var(--el-text-color-regular);
 font:inherit;
}
.quick-time input:focus-visible,
.refresh-form select:focus-visible {
 outline:1px solid var(--el-color-primary);
 outline-offset:1px;
}
.quick-form :deep(.el-radio-group) {
 gap:4px 14px;
}
.quick-form :deep(.el-radio) {
 margin-right:0;
}
.guest-field {
 max-width:180px;
}
.quick-submit {
 margin-top:20px;
}
.quick-submit p,
.quick-footer p {
 margin:8px 0 0;
}
.quick-footer {
 margin-top:16px;
 padding-top:12px;
 border-top:1px solid #e5ebe4;
}
.planner-direct {
 display:inline-block;
 margin-top:8px;
}
.quick-feedback {
 margin-bottom:14px;
}
.quick-card,
.saved-card {
 margin-top:14px;
 padding:16px 0 0;
 border-top:1px solid #e5ebe4;
}
.saved-card:first-of-type {
 margin:0;
 padding:0;
 border:0;
}
.quick-card h3,
.saved-card h3 {
 font-size:16px;
 line-height:1.5;
 font-weight:600;
 margin:0;
}
.quick-card.chosen {
 border-top-color:var(--el-color-primary-light-5);
}
.card-facts {
 display:grid;
 grid-template-columns:repeat(2,minmax(0,1fr));
 gap:8px 18px;
 margin:12px 0;
}
.card-facts dt {
 color:#617568;
 font-size:var(--el-font-size-small);
}
.card-facts dd {
 margin:1px 0 0;
 font-variant-numeric:tabular-nums;
}
.card-actions {
 margin-top:5px;
}
.quick-choice[aria-pressed=true] {
 font-weight:600;
}
.quick-selected {
 margin-top:8px;
 padding:12px 14px;
 background:#edf4ee;
 border-radius:8px;
}
.quick-selected .selected-title {
 font-size:var(--el-font-size-base);
}
.selected-primary,
.refresh-form {
 margin-top:10px;
}
.refresh-form {
 display:flex;
 gap:8px 12px;
 flex-wrap:wrap;
 align-items:end;
}
.quick-option {
 border-top:1px solid #dae6dd;
 padding:8px 0;
 margin-top:8px;
}
.empty-results,
.missing-hotel {
 margin:8px 0;
}
@media(max-width:1000px) {
 .quick-workspace {
  grid-template-columns:minmax(0,1fr);
  gap:20px;
 }
}
@media(max-width:900px) {
 .quick-time input,
 .refresh-form select {
  min-height:44px;
  font-size:16px;
 }
 .quick-form :deep(.el-radio) {
  min-height:44px;
 }
 .quick-submit > .el-button {
  width:100%;
 }
}
@media(max-width:460px) {
 .card-facts {
  column-gap:10px;
 }
}
</style>
