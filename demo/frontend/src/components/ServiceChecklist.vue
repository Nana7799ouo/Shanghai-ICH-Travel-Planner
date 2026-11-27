<script setup>
import {computed} from 'vue'
import {t} from '../i18n.js'
import {channelLabels,operatorLabels,verificationLabels} from '../serviceAssistance.js'

const props=defineProps({entry:{type:Object,required:true}})
const fields=computed(()=>{
 const result=props.entry.result
 if(!props.entry.processed||!result)return []
 return [
  ['预约由谁办理',operatorLabels[result.booked_by],true],
  ['预约／购票渠道',channelLabels[result.channel],true],
  ['项目／门票价格',result.price],
  ['活动时间',result.activity_time],
  ['入场／退场限制',result.entry_exit],
  ['客服备注',result.notes],
 ]
})
</script>

<template>
 <article class="service-checklist">
  <header>
   <div><h3>{{entry.venue_name}}</h3><p v-if="entry.project">{{entry.project}}</p></div>
   <span class="verification" :data-verified="entry.processed&&entry.result?.verification==='verified'">
    {{t(entry.processed?(verificationLabels[entry.result?.verification]||'未核实'):'待客服核查')}}
   </span>
  </header>
  <dl v-if="fields.length">
   <template v-for="[label,value,translate] in fields" :key="label">
    <div v-if="value||!['入场／退场限制','客服备注'].includes(label)">
     <dt>{{t(label)}}</dt>
     <dd>{{value?(translate?t(value):value):t('待确认')}}</dd>
    </div>
   </template>
  </dl>
  <p v-else>{{t('客服回传后可在这里查看结果。')}}</p>
 </article>
</template>

<style scoped>
.service-checklist{padding:15px 17px;border:1px solid #dce6db;border-radius:10px;background:#fff;overflow-wrap:anywhere}
.service-checklist header{display:flex;justify-content:space-between;align-items:flex-start;gap:12px}
.service-checklist h3{font-size:16px;margin:0}.service-checklist p{margin:4px 0;font-size:13px;color:#5b6c61}
.verification{flex-shrink:0;padding:3px 8px;border-radius:6px;background:#f8f1e5;color:#86531f;font-size:12px}
.verification[data-verified=true]{background:#e9f3e9;color:#286044}
dl{display:grid;gap:6px 18px;grid-template-columns:repeat(2,minmax(0,1fr));margin:12px 0 0}
dl div{min-width:0;border-top:1px solid #edf0e9;padding:6px 0}
dt{font-size:12px;color:#57695d}dd{margin:3px 0 0;white-space:pre-wrap;line-height:1.55}
@media(max-width:560px){dl{grid-template-columns:1fr}}
</style>
