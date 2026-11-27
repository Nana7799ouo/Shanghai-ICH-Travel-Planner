<script setup>
import {ref,onMounted,watch} from 'vue'
import {useRoute,useRouter} from 'vue-router'
import {api,query} from '../api'
import {track} from '../analytics.js'
import {t} from '../i18n'
import {resourceText} from '../resourceI18n.js'
import {planActivityDate} from '../planAPresentation'
import {planCreatedTime} from '../adminFilters'
import Proposal from '../components/Proposal.vue'
import PlanAssistanceDialog from '../components/PlanAssistanceDialog.vue'

const router=useRouter(),route=useRoute()
const rows=ref([]),total=ref(0),page=ref(1),busy=ref(false),error=ref('')
const detail=ref(null),open=ref(false),versions=ref([]),detailBusy=ref(false),detailError=ref('')
const revising=ref('')
const assistanceOpen=ref(false),assistancePlanId=ref(''),assistanceTab=ref('request')
const versionLabel=row=>t('第 {number} 版',{number:row.revision_number||1})
const requestLabel=row=>row.assistance?.requested?t('{count} 项需求',{count:row.assistance.requested}):t('提交需求')
const checklistLabel=row=>row.assistance?.processed?t('{count} 项已回传',{count:row.assistance.processed}):t(row.assistance?.requested?'待回传':'暂无清单')

function showAssistance(id,tab){
 assistancePlanId.value=id;assistanceTab.value=tab;assistanceOpen.value=true
}

function assistanceUpdated({planId,requested,processed}){
 const row=rows.value.find(item=>item.id===planId)
 if(row)row.assistance={requested,processed}
}

watch(()=>route.query.assist,id=>{
 if(typeof id==='string'&&id.length<=40&&id)showAssistance(id,'request')
},{immediate:true})
watch(assistanceOpen,open=>{
 if(!open&&route.query.assist===assistancePlanId.value){
  const {assist,...remaining}=route.query
  void router.replace({query:remaining})
 }
})

async function load(){
 busy.value=true;error.value=''
 try{
  const data=await api('/plans'+query({page:page.value,page_size:12}))
  rows.value=data.list;total.value=data.total
 }catch(e){error.value=e.message}
 finally{busy.value=false}
}

async function view(row){
 if(detailBusy.value)return
 detailBusy.value=true;detailError.value=''
 try{
  const [content,history]=await Promise.all([api('/plans/'+row.id),api('/plans/'+row.id+'/versions')])
  detail.value=content;versions.value=history;open.value=true
  track('plan_detail_opened','plans')
 }catch(e){
  if(open.value)detailError.value=e.message
  else error.value=e.message
 }finally{detailBusy.value=false}
}

async function revise(row){
 if(revising.value)return
 revising.value=row.id;error.value='';detailError.value=''
 try{
  const draft=await api('/plans/'+row.id+'/revision','POST')
  await router.push({path:'/planner',query:{revision:draft.id}})
 }catch(e){
  if(e.status===409)await load()
  if(open.value)detailError.value=e.message
  else error.value=e.message
 }finally{revising.value=''}
}

onMounted(load)
</script>

<template>
 <h1>{{t('我的策划书')}}</h1>
 <p class="intro">{{t('保存你已确认的旅行方案，随时回来查阅。')}}</p>
 <section class="panel">
  <el-alert v-if="error" :title="t(error)" type="error" :closable="false"/>
  <div class="plans-mobile mobile-only" v-loading="busy">
   <article v-for="row in rows" :key="row.id" class="saved-plan-card">
    <span class="plan-date">{{planActivityDate(row)}}</span>
    <h2>{{resourceText(row.title||t('非遗文化旅行策划书'))}}</h2>
    <p class="muted">{{versionLabel(row)}}<template v-if="row.created_at"> · {{planCreatedTime(row.created_at)}}</template></p>
    <div class="plan-actions">
     <el-button type="primary" plain @click="view(row)">{{t('查看详情')}}</el-button>
     <el-button type="primary" :loading="revising===row.id" @click="revise(row)">{{t(row.revision_draft_id?'继续修改':'修改策划书')}}</el-button>
    </div>
    <dl class="mobile-assistance">
     <div><dt>{{t('客服预约需求')}}</dt><dd><el-button link type="primary" @click="showAssistance(row.id,'request')">{{requestLabel(row)}}</el-button></dd></div>
     <div><dt>{{t('预约清单')}}</dt><dd><el-button link type="primary" @click="showAssistance(row.id,'checklist')">{{checklistLabel(row)}}</el-button></dd></div>
    </dl>
   </article>
  </div>
  <el-table class="desktop-only" :data="rows" v-loading="busy">
   <el-table-column :label="t('策划书')">
    <template #default="{row}">{{resourceText(row.title||t('非遗文化旅行策划书'))}}</template>
   </el-table-column>
   <el-table-column :label="t('旅行日期')" min-width="170"><template #default="{row}">{{planActivityDate(row)}}</template></el-table-column>
   <el-table-column :label="t('版本')" min-width="80"><template #default="{row}">{{versionLabel(row)}}</template></el-table-column>
   <el-table-column :label="t('客服预约需求')" min-width="125">
    <template #default="{row}"><el-button link type="primary" @click="showAssistance(row.id,'request')">{{requestLabel(row)}}</el-button></template>
   </el-table-column>
   <el-table-column :label="t('预约清单')" min-width="105">
    <template #default="{row}"><el-button link type="primary" @click="showAssistance(row.id,'checklist')">{{checklistLabel(row)}}</el-button></template>
   </el-table-column>
   <el-table-column :label="t('操作')" min-width="210">
    <template #default="{row}">
     <div class="plan-actions">
      <el-button link type="primary" @click="view(row)">{{t('查看详情')}}</el-button>
      <el-button link type="primary" :loading="revising===row.id" @click="revise(row)">{{t(row.revision_draft_id?'继续修改':'修改策划书')}}</el-button>
     </div>
    </template>
   </el-table-column>
  </el-table>
  <el-empty v-if="!busy&&!rows.length&&!error" :description="t('还没有已提交的策划书')"/>
  <el-pagination v-model:current-page="page" :page-size="12" :total="total" layout="total, prev, pager, next" :pager-count="5" @current-change="load"/>
 </section>
 <el-dialog v-model="open" :title="t('策划书详情')" width="800px">
  <template v-if="detail">
   <el-alert v-if="detailError" :title="t(detailError)" type="error" :closable="false"/>
   <div class="version-actions">
    <label v-if="versions.length>1">
     {{t('历史版本')}}
     <select :value="detail.id" :disabled="detailBusy" @change="view({id:$event.target.value})">
      <option v-for="version in versions" :key="version.id" :value="version.id">
       {{versionLabel(version)}}{{version.is_latest?' · '+t('最新版'):''}}
      </option>
     </select>
    </label>
    <span v-else>{{versionLabel(detail)}}</span>
    <el-button v-if="detail.is_latest" type="primary" plain :loading="revising===detail.id" @click="revise(detail)">
     {{t(detail.revision_draft_id?'继续修改':'修改策划书')}}
    </el-button>
   </div>
   <div class="detail-assistance">
    <el-button link type="primary" @click="showAssistance(detail.id,'request')">{{t('客服预约需求')}}</el-button>
    <el-button link type="primary" @click="showAssistance(detail.id,'checklist')">{{t('预约清单')}}</el-button>
   </div>
   <Proposal :value="detail.proposal||detail.content||detail" :fallback-citations="detail.citations||[]"/>
  </template>
 </el-dialog>
 <PlanAssistanceDialog v-if="assistancePlanId" v-model="assistanceOpen" :plan-id="assistancePlanId" :initial-tab="assistanceTab" @updated="assistanceUpdated"/>
</template>

<style scoped>
.saved-plan-card{padding:22px 0;border-bottom:1px solid #e7ece3}
.saved-plan-card:first-child{padding-top:0}.saved-plan-card:last-child{border-bottom:0}
.saved-plan-card h2{font-size:17px;line-height:1.6;overflow-wrap:anywhere;margin:12px 0}
.saved-plan-card .plan-date{display:inline-block;background:#edf3e9;color:#47705b;border-radius:6px;padding:6px 10px;font-size:11px}
.saved-plan-card .muted{font-size:11px;line-height:1.7}.plans-mobile{min-height:120px}
.plan-actions,.version-actions{display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.plan-actions :deep(.el-button+.el-button){margin-left:0}
.version-actions{justify-content:space-between;margin-bottom:16px;color:#456557}
.version-actions select{margin-left:6px;min-height:32px;border:1px solid #cad9ce;border-radius:5px;background:#fff;color:inherit;font:inherit}
.mobile-assistance{display:grid;gap:4px;margin:12px 0 0;border-top:1px solid #e7ece3;padding-top:7px}
.mobile-assistance div{display:flex;align-items:center;justify-content:space-between;gap:8px}.mobile-assistance dt{font-size:13px;color:#52675a}.mobile-assistance dd{margin:0}
.detail-assistance{display:flex;gap:10px;flex-wrap:wrap;padding:6px 0;border-top:1px solid #e7ece3}
.detail-assistance :deep(.el-button+.el-button){margin-left:0}
</style>
