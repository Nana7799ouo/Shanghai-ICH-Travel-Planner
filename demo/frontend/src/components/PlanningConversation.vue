<script setup>
import {computed, nextTick, ref, watch} from 'vue'
import {t} from '../i18n'
import {plannerResultReply} from '../plannerPresentation'
import ItineraryReview from './ItineraryReview.vue'
import FollowupVenues from './FollowupVenues.vue'
import InterestAlternatives from './InterestAlternatives.vue'
import Proposal from './Proposal.vue'
import TripAdjustment from './TripAdjustment.vue'

const props=defineProps({
 dates:{type:Array,default:()=>[]}, activeDate:String, entry:Object, messages:{type:Array,default:()=>[]},
 busy:Boolean, dirty:Boolean, locked:Boolean, document:Object, submitted:Boolean, planId:String, revision:Boolean, saveDisabled:Boolean,
 adjustment:Object, adjustmentError:String,
})
const emit=defineEmits(['date','send','choose-stop','keep','category','edit-hotel','edit-radius','save','preview-change','apply-change','dismiss-change'])
const input=ref(''), log=ref(null)
const review=computed(()=>props.entry?.review||{issues:[],ready:false,booking:'unknown'})
const state=computed(()=>props.entry?.state)
const questions={
 no_itinerary:'当前时间和开放窗口排不出可用行程。你想延长时间、调整半径，还是换一类场馆？',
 route_pending:'路程还没核实。你想改用其他交通方式，还是先保留这份待核实的安排？',
 hotel_no_inventory:'这组日期暂未查到可订房型。你想调整住宿条件，还是先保留行程并另行确认住宿？',
 hotel_unknown:'房态还没核实。你想调整酒店或日期，还是先保留行程并另行确认住宿？',
 followup_choice:'你想加入哪一站，还是保留当前行程？',
 revision_pending:'这次调整尚未完成。你想试试别的调整，还是保留当前安排？',
}
const pending=computed(()=>review.value.issues.map(issue=>questions[issue]).filter(Boolean))
const canKeep=computed(()=>state.value?.proposal&&!review.value.issues.includes('no_itinerary')&&pending.value.length>0)
function send(){
 const text=input.value.trim()
 if(!text||props.locked||!props.activeDate)return
 emit('send',text);input.value=''
}
watch(()=>[props.activeDate,props.messages.length,props.busy,props.document],async()=>{
 await nextTick()
 if(log.value)log.value.scrollTop=log.value.scrollHeight
})
</script>

<template>
 <div class="conversation">
  <header class="conversation-heading">
   <h2>{{t('行程助手')}}</h2>
   <el-select v-if="dates.length>1" :model-value="activeDate" :aria-label="t('对话对应日期')" size="small"
     :disabled="busy" @change="emit('date',$event)">
    <el-option v-for="day in dates" :key="day" :label="day" :value="day"/>
   </el-select>
   <span v-else-if="activeDate">{{activeDate}}</span>
  </header>
  <div ref="log" class="conversation-log">
   <div v-if="!state&&!messages.length" class="assistant bubble">
    {{t('先填写左侧的旅行条件，然后点「初步确认信息」。我会把行程和需要你决定的事项发到这里。')}}
   </div>
   <div role="log" aria-live="polite">
    <div v-for="(message,index) in messages" :key="index" class="bubble" :class="message.role">
     {{message.text}}
    </div>
   </div>
   <p v-if="busy" role="status" class="conversation-progress">{{t('正在核对行程…')}}</p>
   <div v-if="dirty&&state" class="assistant bubble">{{t('左侧条件已修改，请重新初步确认。')}}</div>
   <template v-else-if="state">
    <article v-if="state.proposal" class="assistant bubble itinerary-message">
     <ItineraryReview :proposal="state.proposal" :review="review"/>
     <TripAdjustment v-if="!submitted" :key="activeDate" :proposal="state.proposal" :result="adjustment"
       :error="adjustmentError" :busy="busy" :disabled="locked"
       @preview="emit('preview-change',$event)" @apply="emit('apply-change',$event)" @dismiss="emit('dismiss-change')"/>
    </article>
    <div v-else class="assistant bubble">{{plannerResultReply(state)||t('请补充旅行条件，再确认当天行程。')}}</div>
    <div v-if="state.revision_notice&&!messages.some(message=>message.role==='assistant'&&message.text===state.revision_notice)" class="assistant bubble">{{state.revision_notice}}</div>
    <article v-if="state.followup_search" class="assistant bubble itinerary-message">
     <FollowupVenues :search="state.followup_search" :disabled="locked" @select="emit('choose-stop',$event)"/>
    </article>
    <div v-if="!state.proposal&&state.interest_alternatives?.length" class="assistant bubble itinerary-message">
     <InterestAlternatives :items="state.interest_alternatives" :disabled="locked" @choose="emit('category',$event)"
       @edit-hotel="emit('edit-hotel')" @edit-radius="emit('edit-radius')"/>
    </div>
    <div v-if="state.proposal&&pending.length&&!document" class="assistant bubble">
     <p v-for="question in pending" :key="question">{{t(question)}}</p>
     <el-button v-if="canKeep" :disabled="locked" size="small" plain @click="emit('keep')">{{t('保留当前行程')}}</el-button>
    </div>
    <div v-else-if="review.ready&&!document&&!submitted" class="assistant bubble">
     {{t('这一天的安排可以用于生成策划书。你也可以继续告诉我哪里要改。')}}
    </div>
   </template>
   <article v-if="document&&!dirty" class="assistant bubble itinerary-message">
    <Proposal :value="document"/>
    <el-button v-if="!submitted" type="primary" :disabled="locked||saveDisabled" @click="emit('save')">{{t(revision?'保存新版':'保存策划书')}}</el-button>
    <template v-else>
     <div class="saved-plan-links">
      <router-link v-if="planId" :to="{path:'/plans',query:{assist:planId}}">{{t('申请预约／查询协助')}} →</router-link>
      <router-link to="/plans">{{t('查看我的策划书 →')}}</router-link>
     </div>
    </template>
   </article>
  </div>
  <form v-if="!submitted" class="composer" @submit.prevent="send">
   <el-input v-model="input" type="textarea" :autosize="{minRows:2,maxRows:5}" maxlength="4000"
     :aria-label="t('回复行程助手')" :placeholder="t('例如：第一个活动结束后，在附近加一站。')"
     :disabled="locked||!activeDate" @keydown.ctrl.enter.prevent="send"/>
   <el-button type="primary" native-type="submit" :disabled="locked||!activeDate||!input.trim()">{{t('发送')}}</el-button>
  </form>
 </div>
</template>

<style scoped>
.saved-plan-links{display:flex;gap:12px 20px;align-items:center;flex-wrap:wrap;margin-top:12px}.saved-plan-links a{color:#27684d;text-decoration:underline;text-underline-offset:3px}
.conversation{display:flex;flex-direction:column;min-width:0}
.conversation-heading{display:flex;justify-content:space-between;align-items:center;gap:10px;border-bottom:1px solid #dfe7dc;padding-bottom:12px}
.conversation-heading h2{font-size:19px;margin:0;color:#285741}
.conversation-heading span{font-size:12px;color:#657466}.conversation-heading .el-select{width:140px}
.conversation-log{min-height:300px;max-height:min(65vh,690px);overflow-y:auto;padding:12px 2px 10px;scrollbar-width:thin}
.bubble{width:fit-content;max-width:94%;margin:10px 0;padding:11px 13px;border-radius:12px;overflow-wrap:anywhere;white-space:pre-wrap;line-height:1.6;font-size:14px}
.bubble p{margin:0 0 8px}.bubble p:last-child{margin-bottom:0}
.assistant{background:#edf4ee;color:#263d30}.user{margin-left:auto;background:#316447;color:white}
.itinerary-message{width:100%;max-width:100%;box-sizing:border-box;white-space:normal}
.conversation-progress{color:#526c5d;font-size:13px;margin:8px 0}
.composer{display:flex;gap:8px;align-items:flex-end;border-top:1px solid #dfe7dc;padding-top:12px}
@media(min-width:1001px){
 .conversation{flex:1;min-height:0}
 .conversation-log{flex:1 1 0;max-height:none;min-height:0;contain:size}
}
@media(max-width:600px){.conversation-log{min-height:240px;max-height:60vh}.bubble{padding:9px 10px}}
</style>
