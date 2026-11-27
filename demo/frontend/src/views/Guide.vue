<script setup>
import {toRefs,watch,computed,onBeforeUnmount,nextTick} from 'vue'
import {useRoute} from 'vue-router'
import Citations from '../components/Citations.vue'
import RichText from '../components/RichText.vue'
import {mapGuideCitations,retrievalNotice} from '../guidePresentation'
import {getGuideSession} from '../guideSession.js'
import {beginOperation,elapsed,track} from '../analytics.js'
import {locale,t} from '../i18n'
import {translateGuideText} from '../guideStream.js'
import {resourceText,resourceRecordText,useResourceTexts} from '../resourceI18n.js'
import {matchesResource,useResourceOptions} from '../resourceOptions.js'
const route=useRoute(),session=getGuideSession()
const {name,question,selected,chosenVenue,busy,error,result,phase,translatedAnswer,translationError,translationPending,translationLanguage}=toRefs(session.state)
const {error:venueOptionsError,load:loadVenueOptions}=useResourceOptions('/venues')
const {pending:venueResourcesPending,failed:venueResourcesFailed}=useResourceTexts(()=>result.value?.venues?.flatMap(venue=>[venue.name,venue.address])||[])
const {failed:routeNameFailed}=useResourceTexts(()=>chosenVenue.value?[chosenVenue.value.name]:[])
const displayedVenueName=computed(()=>chosenVenue.value?resourceRecordText(chosenVenue.value,'name'):name.value)
const answer=computed(()=>mapGuideCitations(translationLanguage.value===locale.value&&translatedAnswer.value?translatedAnswer.value:result.value?.answer,result.value?.citations||[]))
const notice=computed(()=>retrievalNotice(result.value))
const progress=computed(()=>t(({retrieving:'正在查阅本地与联网资料…',repairing:'正在核对讲解依据…',generating:'向导正在讲解…'})[phase.value]||'向导正在讲解…'))
let suggestionSequence=0,translationSeq=0
async function suggestVenues(search,callback){const current=++suggestionSequence;if(!search.trim()){callback([]);return}const venues=await loadVenueOptions();if(current===suggestionSequence)callback(venues.filter(venue=>matchesResource(venue,search)).map(venue=>({...venue,value:resourceRecordText(venue,'name')})))}
function chooseVenue(venue){if(!venue.id)return;name.value=venue.name;selected.value=venue.id;chosenVenue.value=venue;session.schedule()}
watch(name,()=>{selected.value='';chosenVenue.value=null;session.invalidate()},{flush:'sync'})
watch(question,()=>session.invalidate(),{flush:'sync'})
watch(()=>route.query.id,(id)=>{if(id&&String(id)!==selected.value)chooseVenue({id:String(id),name:String(route.query.name||'')})},{immediate:true})
if(!route.query.id&&route.query.name&&String(route.query.name)!==name.value)name.value=String(route.query.name)
async function updateAnswerLanguage(){
 const seq=++translationSeq,version=session.version,target=locale.value
 if(busy.value||!result.value?.answer){translationPending.value=false;return}
 if(target===(result.value.language||'zh')){translationPending.value=false;return}
 if(translationLanguage.value===target&&translatedAnswer.value){translationPending.value=false;return}
 if(translationPending.value)return
 translationPending.value=true;translationError.value=false
 try{const text=await translateGuideText(result.value.answer,target);if(seq===translationSeq&&version===session.version){translatedAnswer.value=text;translationLanguage.value=target;translationPending.value=false;session.persist()}}
 catch{if(seq===translationSeq&&version===session.version){translationError.value=true;translationPending.value=false}}
}
watch(()=>[locale.value,result.value?.status,busy.value],updateAnswerLanguage,{immediate:true})
onBeforeUnmount(()=>{suggestionSequence++;session.persist()})
function selectVenue(venue){if(busy.value)return;chooseVenue(venue);ask(venue.id)}
function updateVenueName(value){name.value=value}
async function ask(id){
 if(busy.value)return
 const operation=beginOperation('guide_requested','guide')
 if(!name.value.trim()){
  error.value=t('请填写感兴趣的场馆名称')
  track('guide_result','guide',{outcome:'validation'},operation)
  return
 }
 const pending=session.start({venue_name:name.value.trim(),question:question.value,language:locale.value,...((id||selected.value)?{venue_id:id||selected.value}:{})})
 const version=session.version
 await pending
 await nextTick()
 if(session.version!==version)return
 const status=result.value?.status
 const outcome=status==='insufficient_local_evidence'?'insufficient_evidence':
  ['answered','needs_selection','insufficient_evidence','unavailable'].includes(status)?status:'interrupted'
 track('guide_result','guide',{outcome,duration_ms:elapsed(operation)},operation)
}
</script>
<template><h1>{{t('你的非遗文化向导')}}</h1><p class="intro">{{t('结合场馆本地知识与联网资料，听技艺故事，感受文化魅力。')}}</p><div class="guide-grid"><section class="panel"><span class="muted">{{t('从一个场馆开始')}}</span><el-form label-position="top" @submit.prevent="ask()" style="margin-top:22px"><el-form-item :label="t('感兴趣的场馆名称')" required><el-autocomplete :key="locale" :model-value="displayedVenueName" @update:model-value="updateVenueName" :fetch-suggestions="suggestVenues" :trigger-on-focus="false" :debounce="150" clearable fit-input-width popper-class="venue-name-suggestions" :placeholder="t('输入场馆名称，支持模糊搜索')" :aria-label="t('感兴趣的场馆名称')" @select="chooseVenue" @keydown.enter.prevent><template #default="{item}"><span class="suggestion-name">{{item.value}}</span><span class="suggestion-address">{{t(item.district)}}<template v-if="item.address"> · {{resourceRecordText(item,'address')}}</template></span></template></el-autocomplete></el-form-item><el-form-item :label="t('你想了解什么？')"><el-input v-model="question" type="textarea" :rows="5" :placeholder="t('想知道技艺特别在哪里？有已确认的体验服务吗？')"/></el-form-item><el-button type="primary" native-type="submit" :loading="busy">{{t('请向导介绍')}}</el-button><p class="muted guide-cache-note">{{t('讲解暂存30分钟，切换功能后可继续阅读。')}}</p><a v-if="result||busy" class="mobile-only guide-jump" href="#guide-answer">{{t('查看向导回答')}} ↓</a></el-form><el-alert v-if="venueOptionsError" :title="t('场馆名称建议暂不可用，仍可手动输入')" type="warning" :closable="false" class="error"/><el-alert v-if="error" :title="t(error)" type="error" :closable="false" class="error"/><el-alert v-if="routeNameFailed&&locale==='en'" :title="t('资源翻译暂不可用，已保留原文。')" type="warning" :closable="false" class="error"/></section><section class="panel guide-answer" id="guide-answer" aria-live="polite" :aria-busy="busy"><el-empty v-if="!result&&!busy" :description="t('输入场馆，开启一段文化对话')"/><p v-if="busy" class="muted">{{progress}}</p><template v-if="result"><el-alert v-if="translationError&&locale==='en'" :title="t('英文内容暂时无法翻译，已保留原文。')" type="warning" :closable="false"/><el-alert v-if="!busy&&result.status!=='answered'" :title="t(({needs_selection:'找到多个可能的场馆，请选择',insufficient_evidence:'暂缺可靠资料',unavailable:'文化向导暂时不可用',insufficient_local_evidence:'暂未读取到场馆本地资料',interrupted:'讲解未完成，请重新生成'})[result.status]||result.status)" type="warning" :closable="false"/><p v-if="venueResourcesPending" class="muted">{{t('正在翻译资源名称与地址…')}}</p><el-alert v-if="venueResourcesFailed&&locale==='en'" :title="t('资源翻译暂不可用，已保留原文。')" type="warning" :closable="false"/><div v-if="result.status==='needs_selection'&&!venueResourcesPending" class="choices"><el-button v-for="v in result.venues" :key="v.id" @click="selectVenue(v)">{{resourceText(v.name)}} · {{resourceText(v.address)}}</el-button></div><el-alert v-if="notice" :title="t(notice)" type="info" :closable="false" class="error"/><p v-if="translationPending" class="muted">{{t('正在翻译回答…')}}</p><RichText v-if="!translationPending" :text="answer"/><Citations :items="result.citations||[]" compact/></template></section></div></template>
<style scoped>.guide-grid{display:grid;grid-template-columns:minmax(280px,1fr) minmax(0,1.6fr);gap:22px}.choices{display:flex;flex-direction:column;gap:10px;margin:20px 0}.choices .el-button{height:auto;white-space:normal;margin:0;text-align:left;padding:14px}@media(max-width:900px){.guide-grid{grid-template-columns:1fr}}@media(max-width:900px){.guide-grid{gap:20px}.guide-answer{scroll-margin-top:90px}.guide-grid form>.el-button{width:100%}.guide-jump{font-size:12px;padding:15px 0}.choices .el-button{justify-content:flex-start;line-height:1.8}} </style>

<style>.guide-grid .el-autocomplete{width:100%}.venue-name-suggestions li{height:auto;min-height:48px;padding-top:10px;padding-bottom:10px;line-height:1.6;white-space:normal}.venue-name-suggestions .suggestion-name{display:block;font-size:13px;overflow-wrap:anywhere}.venue-name-suggestions .suggestion-address{display:block;margin-top:3px;font-size:11px;color:#7b8b82;overflow-wrap:anywhere}@media(max-width:900px){.venue-name-suggestions{max-width:calc(100vw - 32px)}.venue-name-suggestions li{padding-left:14px;padding-right:14px}}</style>
