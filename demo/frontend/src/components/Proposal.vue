<script setup>
import {computed,ref,watch,onBeforeUnmount} from 'vue'
import PlanA from './PlanA.vue'
import MultiDayPlan from './MultiDayPlan.vue'
import {isPlanA} from '../planAPresentation'
import Citations from './Citations.vue'
import {proposalSources} from '../citationPresentation'
import RichText from './RichText.vue'
import PriceTable from './PriceTable.vue'
import {checkedTime,priceSources} from '../pricePresentation'
import {locale,t} from '../i18n'
import {translateDisplayData,translateLegacyText} from '../translationLayer'
import {ensureResourceTexts,resourceText,resourceRecordText} from '../resourceI18n.js'
const props=defineProps({value:{type:[Object,String],required:true},fallbackCitations:{type:Array,default:()=>[]}})
const sources=computed(()=>proposalSources(props.value,props.fallbackCitations))
const displayValue=ref(props.value),translationError=ref(false),resourceTranslationError=ref(false),displayPending=ref(false)
let sequence=0
function proposalResourcePairs(canonical,display){const pairs=[];const add=(source,target)=>{if(!source||!target)return;for(const key of ['name','address'])if(typeof source[key]==='string'&&source[key]&&typeof target[key]==='string')pairs.push({source:source[key],record:source,target,key})};add(canonical?.hotel,display?.hotel);for(const key of ['venues','stop_cards']){const source=canonical?.[key],target=display?.[key];if(Array.isArray(source)&&Array.isArray(target))source.forEach((item,index)=>add(item,target[index]))}for(const key of ['venues','stop_cards']){const source=canonical?.sections?.[key],target=display?.sections?.[key];if(Array.isArray(source)&&Array.isArray(target))source.forEach((item,index)=>add(item,target[index]))}for(let i=0;i<(canonical?.days||[]).length;i++)pairs.push(...proposalResourcePairs(canonical.days[i]?.proposal,display?.days?.[i]?.proposal));if(display?.document){
 const doc=display.document
 add(canonical?.hotel,doc.trip_conditions?.hotel)
 const daySources=canonical?.days||[]
 for(const target of doc.timeline||[]){const original=daySources.find(day=>day.activity_date===target.activity_date)?.proposal;add(original?.hotel,target.hotel);for(const venue of target.venues||[])add(original?.venues?.find(item=>item.id===venue.id),venue)}
 for(const target of doc.stop_cards||[]){const source=daySources.flatMap(day=>day.proposal?.sections?.stop_cards||[]).find(card=>card.venue_id===target.venue_id);add(source,target)}
 }return pairs}
async function translateProposalResources(canonical,display){const pairs=proposalResourcePairs(canonical,display);const result=await ensureResourceTexts(pairs.map(pair=>pair.source));for(const pair of pairs)pair.target[pair.key]=resourceRecordText(pair.record,pair.key);return result.failed.length>0}
async function refreshDisplay(){const current=++sequence;translationError.value=false;resourceTranslationError.value=false;displayValue.value=props.value;displayPending.value=locale.value!==(props.value?.language||'zh')&&!!props.value&&(typeof props.value==='object'||typeof props.value==='string');if(!displayPending.value)return;try{const translated=typeof props.value==='string'?await translateLegacyText(props.value,locale.value):await translateDisplayData(props.value,{language:locale.value});const resourcesFailed=typeof props.value==='object'&&props.value?await translateProposalResources(props.value,translated):false;if(current===sequence){displayValue.value=translated;resourceTranslationError.value=resourcesFailed;displayPending.value=false}}catch{if(current===sequence){displayValue.value=props.value;displayPending.value=false;translationError.value=true}}}
watch(()=>props.value,refreshDisplay,{immediate:true,deep:true})
watch(locale,refreshDisplay)
onBeforeUnmount(()=>{sequence++})
</script>
<template><el-alert v-if="translationError&&locale==='en'" :title="t('英文内容暂时无法翻译，已保留原文。')" type="warning" :closable="false"/><el-alert v-if="resourceTranslationError" :title="t('资源翻译暂不可用，已保留原文。')" type="warning" :closable="false"/><p v-if="displayPending">{{t('正在翻译方案…')}}</p><template v-else><MultiDayPlan v-if="value?.schema_version==='trip-v1'" :value="displayValue"/><PlanA v-else-if="isPlanA(value)" :value="displayValue"/><template v-else-if="typeof value==='string'"><RichText :text="displayValue"/><Citations :items="sources" compact/></template><article v-else class="proposal"><h2>{{displayValue.title||t('文化旅行方案')}}</h2><RichText v-if="displayValue.narrative" :text="displayValue.narrative"/><section v-if="displayValue.hotel"><h3>{{t('住宿起点')}}</h3><strong>{{displayValue.hotel.name}}</strong><p class="muted">{{displayValue.hotel.address}}</p></section><section v-if="displayValue.requirements"><h3>{{t('旅行条件')}}</h3><p>{{displayValue.requirements.check_in}} {{t('至')}} {{displayValue.requirements.check_out}} · {{displayValue.requirements.adults}} {{t('位成人')}}</p><p>{{t('可用时间')}} {{displayValue.requirements.duration_minutes}} {{t('分钟')}} · {{t('周边')}} {{displayValue.requirements.radius_km}} {{t('公里')}}</p><p>{{t('文化兴趣：')}}{{Array.isArray(displayValue.requirements.interests)?displayValue.requirements.interests.join('、'):displayValue.requirements.interests}}</p></section><section v-if="displayValue.venues?.length"><h3>{{t('推荐场馆')}}</h3><div v-for="(venue,index) in displayValue.venues" :key="venue.id" class="stop"><span class="stop-index">{{index+1}}</span><div><strong>{{venue.name}}</strong><p class="muted">{{venue.address}}<span v-if="venue.distance_km!=null"> · {{t('距酒店参考直线距离约')}} {{venue.distance_km}} {{t('公里')}}</span></p><p v-if="venue.reason||venue.description" class="prewrap">{{venue.reason||venue.description}}</p><p v-for="k in venue.knowledge||[]" :key="k.id" class="knowledge">{{k.text}}</p></div></div></section><section v-if="displayValue.itinerary||displayValue.content"><h3>{{t('活动安排')}}</h3><RichText :text="typeof(displayValue.itinerary||displayValue.content)==='string'?(displayValue.itinerary||displayValue.content):''"/></section><section v-if="displayValue.hotel_price"><h3>{{t('酒店价格查询')}}</h3><p class="muted">{{displayValue.hotel_price.message||t('报价以来源页面和入住条件为准')}}<span v-if="displayValue.hotel_price.checked_at"> · {{t('查询于')}} {{checkedTime(displayValue.hotel_price.checked_at)}}</span></p><PriceTable v-if="displayValue.hotel_price.rooms?.length" :rooms="displayValue.hotel_price.rooms"/><Citations :items="priceSources(displayValue.hotel_price)"/></section><section v-if="displayValue.duration_note||displayValue.cost_note"><h3>{{t('出发前需确认')}}</h3><p>{{displayValue.duration_note}}</p><p>{{displayValue.cost_note}}</p></section><Citations :items="sources" compact/></article></template></template>
<style scoped>.proposal{font-size:14px;line-height:1.8}.proposal>h2{font-family:serif;font-size:22px}section{padding:14px 0;border-bottom:1px solid #edf0e9}h3{font-size:13px;color:#758475;letter-spacing:1px;margin:0 0 12px}p{margin:7px 0}.stop{display:flex;gap:12px;padding:14px 0}.stop-index{flex-shrink:0;display:grid;place-items:center;width:26px;height:26px;background:#e9f1e9;border-radius:50%;color:#26745f}.knowledge{font-size:13px;color:#627468;border-left:2px solid #d7e3d3;padding-left:12px;white-space:pre-wrap}</style>





