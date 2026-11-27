<script setup>
import {computed,ref,watch} from 'vue'
import {api} from '../api.js'
import {t} from '../i18n.js'
import {requestKinds} from '../serviceAssistance.js'
import ServiceChecklist from './ServiceChecklist.vue'

const open=defineModel({type:Boolean,default:false})
const props=defineProps({planId:{type:String,required:true},initialTab:{type:String,default:'request'}})
const emit=defineEmits(['updated'])
const tab=ref('request'),data=ref(null),draft=ref({}),loading=ref(false),submitting=ref(false),error=ref('')
let sequence=0
const endpoint=id=>`/plans/${encodeURIComponent(id)}/assistance`
const requested=computed(()=>new Set((data.value?.requests||[]).map(row=>row.venue_id)))
const available=computed(()=>(data.value?.venues||[]).filter(venue=>!requested.value.has(venue.id)))
const selected=computed(()=>Object.values(draft.value).filter(item=>item.selected))
const ready=computed(()=>selected.value.length>0&&selected.value.every(item=>item.goal.trim()))

function apply(response){
 data.value=response
 const sent=new Set(response.requests.map(row=>row.venue_id))
 draft.value=Object.fromEntries(response.venues.filter(venue=>!sent.has(venue.id)).map(venue=>[
  venue.id,{venue_id:venue.id,selected:false,kind:'information',project:'',goal:''},
 ]))
 emit('updated',{planId:props.planId,requested:response.requests.length,processed:response.requests.filter(row=>row.processed).length})
}

async function load(){
 const current=++sequence
 tab.value=props.initialTab;data.value=null;draft.value={};error.value='';loading.value=true
 try{
  const response=await api(endpoint(props.planId))
  if(current===sequence)apply(response)
 }catch(e){if(current===sequence)error.value=e.message}
 finally{if(current===sequence)loading.value=false}
}

watch([open,()=>props.planId],([visible,id])=>{
 if(visible&&id)void load()
 else{sequence++;loading.value=false;submitting.value=false}
},{immediate:true})
watch(()=>props.initialTab,value=>{tab.value=value})

async function submit(){
 if(!ready.value||submitting.value)return
 const current=sequence
 submitting.value=true;error.value=''
 try{
  const items=selected.value.map(({selected:checked,...item})=>item)
  const response=await api(endpoint(props.planId),'POST',{items})
  if(current===sequence)apply(response)
 }catch(e){if(current===sequence)error.value=e.message}
 finally{if(current===sequence)submitting.value=false}
}
</script>

<template>
 <el-dialog v-model="open" :title="t(tab==='request'?'客服预约需求':'预约清单')" width="min(720px, 94vw)" append-to-body>
  <div class="assistance-tabs">
   <button v-for="item in ['request','checklist']" :key="item" type="button" :aria-pressed="tab===item" @click="tab=item">
    {{t(item==='request'?'客服预约需求':'预约清单')}}
   </button>
  </div>
  <p v-if="error" class="text-error" role="alert">{{t(error)}}</p>
  <p v-if="loading" role="status">{{t('加载中…')}}</p>
  <template v-else-if="data">
   <div v-if="tab==='checklist'" class="assistance-cards">
    <ServiceChecklist v-for="entry in data.requests" :key="entry.id" :entry="entry"/>
    <p v-if="!data.requests.length">{{t('提交客服需求后可在这里查看清单。')}}</p>
   </div>
   <div v-else class="assistance-cards">
    <article v-for="entry in data.requests" :key="entry.id" class="request-venue">
     <div class="request-title">
      <strong>{{entry.venue_name}}</strong>
      <span class="muted">{{t(entry.processed?'已处理':'未处理')}}</span>
     </div>
     <p class="muted">{{t(requestKinds[entry.kind])}}<template v-if="entry.project"> · {{entry.project}}</template></p>
     <p v-if="entry.dates.length||entry.address" class="muted">{{[entry.dates.join(' / '),entry.address].filter(Boolean).join(' · ')}}</p>
     <p class="request-goal">{{entry.goal}}</p>
    </article>
    <form v-if="available.length" class="assistance-cards" @submit.prevent="submit">
     <p class="muted">{{t('选择需要客服协助的场馆，并说明想预约的活动或想查询的信息。')}}</p>
     <article v-for="venue in available" :key="venue.id" class="request-venue">
      <label class="request-title"><input v-model="draft[venue.id].selected" type="checkbox"><strong>{{venue.name}}</strong></label>
      <p class="muted">{{venue.dates.join(' / ')}}<template v-if="venue.address"> · {{venue.address}}</template></p>
      <div v-if="draft[venue.id].selected" class="request-fields">
       <label>{{t('协助类型')}}
        <select v-model="draft[venue.id].kind"><option v-for="(label,key) in requestKinds" :key="key" :value="key">{{t(label)}}</option></select>
       </label>
       <label v-if="venue.projects.length">{{t('相关活动')}}
        <select v-model="draft[venue.id].project">
         <option value="">{{t('普通参观／在需求中说明')}}</option>
         <option v-for="project in venue.projects" :key="project" :value="project">{{project}}</option>
        </select>
       </label>
       <label class="request-full">{{t('具体需求')}}
        <textarea v-model="draft[venue.id].goal" :placeholder="t('例如，请核查化石挖掘当天的场次、预约方式和参加条件。')" maxlength="1200" rows="3"/>
       </label>
       <p v-if="venue.self_only_projects.includes(draft[venue.id].project)" class="muted request-full">{{t('此项目须本人通过馆方渠道预约，客服可协助核查规则。')}}</p>
      </div>
     </article>
     <div><el-button native-type="submit" type="primary" :disabled="!ready" :loading="submitting">{{t('提交客服需求')}}</el-button></div>
    </form>
    <p v-if="!data.venues.length">{{t('这版策划书没有可提交的场馆。')}}</p>
   </div>
  </template>
 </el-dialog>
</template>

<style scoped>
.assistance-tabs{display:flex;gap:6px;margin-bottom:16px;border-bottom:1px solid #e1e9df}
.assistance-tabs button{border:0;border-bottom:2px solid transparent;background:transparent;color:#54675a;padding:8px 12px;font:inherit;cursor:pointer}
.assistance-tabs button[aria-pressed=true]{border-color:#34785a;color:#245d44;font-weight:600}
.assistance-cards{display:grid;gap:10px}.assistance-cards p{margin:4px 0;line-height:1.6}
.request-venue{padding:12px 14px;border:1px solid #dce6db;border-radius:9px;background:#f8faf6}
.request-title{display:flex;align-items:center;gap:8px;font-size:15px}.request-title span{margin-left:auto;font-size:12px}
input[type=checkbox]{width:17px;height:17px;accent-color:#37745b}.request-goal{white-space:pre-wrap;overflow-wrap:anywhere}
.request-fields{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:9px;margin-top:9px}
.request-fields label{display:grid;gap:4px}.request-full{grid-column:1/-1}
select,textarea{width:100%;min-width:0;padding:7px;border:1px solid #cbdacb;border-radius:6px;color:inherit;background:white;font:inherit}
textarea{resize:vertical}.text-error{color:#963c31}
@media(max-width:560px){.request-fields{grid-template-columns:1fr}.request-fields select,.request-fields textarea{font-size:16px}}
</style>
