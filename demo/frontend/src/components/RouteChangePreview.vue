<script setup>
import {t} from '../i18n'
defineProps({comparisons:{type:Array,default:()=>[]},names:{type:Object,default:()=>({})}})
function minutes(leg){
 return leg?.duration_seconds==null?t('待核实'):Math.ceil(leg.duration_seconds/60)+' '+t('分钟')
}
function previousTime(leg){
 if(!leg?.fetched_at)return ''
 return new Intl.DateTimeFormat(undefined,{timeZone:'Asia/Shanghai',month:'numeric',day:'numeric',hour:'2-digit',minute:'2-digit'}).format(new Date(leg.fetched_at))
}
</script>
<template>
 <ul v-if="comparisons.length" class="route-change-list">
  <li v-for="leg in comparisons" :key="leg.index">
   <strong>{{names[leg.from_id]||leg.from_id}} → {{names[leg.to_id]||leg.to_id}}</strong>
   <span v-if="leg.updated">{{minutes(leg.before)}} → {{minutes(leg.after)}}</span>
   <span v-else>{{t('查询未完成，保留原结果')}} · {{minutes(leg.before)}} <small v-if="previousTime(leg.before)">· {{previousTime(leg.before)}}</small></span>
  </li>
 </ul>
</template>
<style scoped>
.route-change-list{padding:0;list-style:none;margin:9px 0}
.route-change-list li{display:flex;justify-content:space-between;flex-wrap:wrap;gap:4px 10px;border-top:1px solid #d9e7dd;padding:7px 0;font-size:13px;line-height:1.5}
.route-change-list strong{font-weight:500}.route-change-list span{color:#527867}.route-change-list small{white-space:nowrap}
</style>
