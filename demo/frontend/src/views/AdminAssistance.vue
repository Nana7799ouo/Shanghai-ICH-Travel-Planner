<script setup>
import {onMounted,onBeforeUnmount,ref} from 'vue'
import {api,query,safeUrl} from '../api.js'
import {planCreatedTime} from '../adminFilters.js'
import {t} from '../i18n.js'
import {channelLabels,newStaffResult,operatorLabels,requestKinds,verificationLabels} from '../serviceAssistance.js'
import ServiceChecklist from '../components/ServiceChecklist.vue'

const rows=ref([]),total=ref(0),page=ref(1),status=ref('all'),loading=ref(false),error=ref('')
const editing=ref(''),drafts=ref({}),saving=ref(''),rowError=ref('')
const statuses={all:'全部需求',pending:'未处理',processed:'已处理'}
const selectors=[
 ['verification','客服核查结果',verificationLabels],
 ['booked_by','预约由谁办理',operatorLabels],
 ['channel','预约／购票渠道',channelLabels],
]
const textFields=[
 ['price','项目／门票价格'],
 ['activity_time','活动时间'],
 ['entry_exit','入场／退场限制'],
 ['notes','客服备注'],
]
let sequence=0

async function load(){
 const current=++sequence
 loading.value=true;error.value=''
 try{
  const response=await api('/admin/service-assistance'+query({status:status.value,page:page.value,page_size:12}))
  if(current!==sequence)return
  rows.value=response.list;total.value=response.total
  drafts.value=Object.fromEntries(response.list.map(row=>[row.id,
   row.result?{...row.result}:{...newStaffResult(),...(row.self_only?{booked_by:'self'}:{})},
  ]))
 }catch(e){if(current===sequence)error.value=e.message}
 finally{if(current===sequence)loading.value=false}
}

function filter(value){
 if(value===status.value)return
 status.value=value;page.value=1;editing.value='';rowError.value=''
 void load()
}

function begin(row){
 editing.value=row.id;rowError.value=''
}

async function toggle(row){
 if(saving.value)return
 const processed=!row.processed
 const result=drafts.value[row.id]
 if(processed&&!row.result&&editing.value!==row.id){begin(row);return}
 if(processed&&result.verification==='unverified'&&!result.notes.trim()){
  begin(row);rowError.value='请备注未核实的原因。';return
 }
 saving.value=row.id;rowError.value=''
 try{
  const updated=await api(`/admin/service-assistance/${encodeURIComponent(row.id)}`,'PATCH',{
   version:row.version,processed,...(processed?{result}:{}),
  })
  if(status.value!=='all'){
   if(rows.value.length===1&&page.value>1)page.value--
   editing.value=''
   await load()
  }else{
   rows.value=rows.value.map(item=>item.id===row.id?{...item,...updated}:item)
   editing.value=processed?'':row.id
  }
 }catch(e){
  if(e.status===409)await load()
  begin(row);rowError.value=e.message
 }finally{saving.value=''}
}

const dial=number=>/^[+\d][\d -]{6,19}$/.test(number)?'tel:'+number.replace(/[ -]/g,''):''
onMounted(load)
onBeforeUnmount(()=>{sequence++})
</script>

<template>
 <h1>{{t('用户非遗服务协助')}}</h1>
 <div class="queue-toolbar">
  <div class="queue-filters" :aria-label="t('按处理状态筛选')">
   <button v-for="(label,value) in statuses" :key="value" type="button" :disabled="!!saving"
    :aria-pressed="status===value" @click="filter(value)">{{t(label)}}</button>
  </div>
  <el-button text :loading="loading" :disabled="!!saving" @click="load">{{t('刷新')}}</el-button>
 </div>
 <p v-if="error" class="queue-error" role="alert">{{t(error)}}</p>
 <section class="case-list" v-loading="loading">
  <article v-for="row in rows" :key="row.id" class="service-case" :data-processed="row.processed">
   <header class="case-header">
    <div>
     <p class="case-meta">{{t(requestKinds[row.kind])}} · {{row.guest_name}}</p>
     <h2>{{row.venue_name}}</h2>
     <p v-if="row.project">{{row.project}}</p>
    </div>
    <div class="case-state">
     <button type="button" class="state-circle" :aria-pressed="row.processed"
      :aria-label="t(row.processed?'重新标为未处理':'处理并回传清单')" :title="t(row.processed?'重新标为未处理':'处理并回传清单')"
      :disabled="!!saving" @click="toggle(row)"><span aria-hidden="true">{{row.processed?'✓':''}}</span></button>
     <strong>{{t(row.processed?'已处理':'未处理')}}</strong>
    </div>
   </header>
   <dl class="case-facts">
    <div v-if="row.plan_title"><dt>{{t('策划书')}}</dt><dd>{{row.plan_title}}</dd></div>
    <div v-if="row.dates.length"><dt>{{t('计划到访')}}</dt><dd>{{row.dates.join(' / ')}}</dd></div>
    <div v-if="row.address"><dt>{{t('地址')}}</dt><dd>{{row.address}}</dd></div>
    <div><dt>{{t('具体需求')}}</dt><dd class="goal">{{row.goal}}</dd></div>
    <div>
     <dt>{{t('场馆／活动方联系')}}</dt>
     <dd class="contacts">
      <template v-for="phone in row.phones" :key="phone.number">
       <a v-if="dial(phone.number)" :href="dial(phone.number)">{{phone.label}} {{phone.number}}</a>
      </template>
      <template v-for="link in row.links" :key="link.url">
       <a v-if="safeUrl(link.url)" :href="safeUrl(link.url)" target="_blank" rel="noopener noreferrer">{{link.label}}</a>
      </template>
      <span v-if="row.wechat">{{t('微信搜索')}}「{{row.wechat}}」</span>
      <span v-if="!row.phones.length&&!row.links.length&&!row.wechat">{{t('暂无公开联系方式')}}</span>
     </dd>
    </div>
   </dl>
   <p v-if="row.reference" class="case-reference">{{t('场馆公开资料')}} · {{row.reference}}</p>
   <p v-if="row.self_only" class="case-rule">{{t('此项目须本人通过馆方渠道预约，客服可协助核查规则。')}}</p>
   <template v-if="row.processed">
    <ServiceChecklist :entry="row"/>
    <p class="case-meta" v-if="row.checked_at">{{t('回传时间')}} · {{planCreatedTime(row.checked_at)}}</p>
   </template>
   <template v-else>
    <button v-if="editing!==row.id" class="edit-checklist" type="button" :disabled="!!saving" @click="begin(row)">{{t('填写核查结果')}}</button>
    <form v-else class="staff-fields" @submit.prevent="toggle(row)">
     <label v-for="[key,label,options] in selectors" :key="key">{{t(label)}}
      <select v-model="drafts[row.id][key]" :disabled="!!saving">
       <option v-for="(text,value) in options" :key="value" :value="value"
        :disabled="row.self_only&&key==='booked_by'&&value==='hotel'">{{t(text)}}</option>
      </select>
     </label>
     <label v-for="[key,label] in textFields" :key="key" :class="key==='notes'?'field-wide':''">{{t(label)}}
      <textarea v-model.trim="drafts[row.id][key]" maxlength="600" rows="2" :disabled="!!saving"/>
     </label>
     <p v-if="rowError" class="queue-error field-wide" role="alert">{{t(rowError)}}</p>
     <p class="case-meta field-wide">{{t('填写后点击右上角圆圈回传给用户。')}}</p>
    </form>
   </template>
  </article>
  <el-empty v-if="!loading&&!rows.length" :description="t('暂无客服需求')"/>
 </section>
 <el-pagination v-if="total>12" v-model:current-page="page" :page-size="12" :total="total" layout="prev, pager, next" @current-change="load"/>
</template>

<style scoped>
.queue-toolbar{display:flex;align-items:center;justify-content:space-between;gap:8px;margin:0 0 14px}
.queue-filters{display:flex;flex-wrap:wrap;gap:6px}.queue-filters button{padding:6px 11px;border:1px solid #d9e4d8;background:#fff;color:#53675b;border-radius:7px;font:inherit;font-size:13px;cursor:pointer}
.queue-filters button[aria-pressed=true]{background:#eaf3e9;border-color:#9bb9a4;color:#255e43;font-weight:600}
.case-list{display:grid;gap:14px;min-height:100px}.service-case{padding:18px 20px;border:1px solid #e3e9e0;border-left:3px solid #cda97c;border-radius:10px;background:#fff;line-height:1.6;overflow-wrap:anywhere}
.service-case[data-processed=true]{border-left-color:#83ab8b}.case-header{display:flex;align-items:flex-start;justify-content:space-between;gap:12px}
.case-header h2{font-size:18px;margin:2px 0}.case-header p{margin:2px 0}.case-meta,.case-reference{color:#54695b;font-size:12px}
.case-state{display:grid;justify-items:center;gap:3px;flex-shrink:0;font-size:12px;color:#67543d}.state-circle{width:36px;height:36px;border:0;background:transparent;cursor:pointer;display:grid;place-items:center}
.state-circle span{display:grid;place-items:center;width:23px;height:23px;border:2px solid #aa875a;border-radius:50%;background:#fff;color:#fff;font-size:16px;font-weight:700;line-height:1}
.state-circle[aria-pressed=true] span{border-color:#367657;background:#367657}
.state-circle:focus-visible,.queue-filters button:focus-visible,.edit-checklist:focus-visible{outline:2px solid #367657;outline-offset:2px}
.case-facts{display:grid;gap:6px;margin:13px 0}.case-facts>div{display:grid;grid-template-columns:minmax(85px,130px) minmax(0,1fr);gap:8px}
dt{font-size:12px;color:#53675b}dd{margin:0;font-size:14px}.goal{white-space:pre-wrap}.contacts{display:flex;flex-wrap:wrap;gap:5px 14px}.contacts a,.edit-checklist{color:#26654b;text-decoration:underline;text-underline-offset:3px}
.case-reference,.case-rule{margin:8px 0;padding:7px 9px;border-radius:6px;background:#f3f7f1}.case-rule{background:#faf2e7;color:#815424;font-size:13px}
.edit-checklist{border:0;padding:5px 0;background:transparent;cursor:pointer;font:inherit;font-size:13px}
.staff-fields{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px;margin-top:12px;padding-top:13px;border-top:1px solid #e9eee7}
.staff-fields label{display:grid;gap:4px;font-size:13px}.staff-fields select,.staff-fields textarea{width:100%;min-width:0;border:1px solid #ccd9ce;border-radius:6px;padding:7px;background:#fff;color:inherit;font:inherit}
.staff-fields textarea{resize:vertical}.field-wide{grid-column:1/-1}.queue-error{color:#983e30;margin:8px 0}
@media(max-width:680px){.service-case{padding:12px}.staff-fields{grid-template-columns:1fr}.case-facts>div{grid-template-columns:86px minmax(0,1fr)}.state-circle{width:44px;height:44px}.staff-fields select,.staff-fields textarea{font-size:16px}}
</style>
