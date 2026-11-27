<script setup>
import {safeUrl} from '../api.js'
import {locale} from '../i18n.js'
import {projectScheduleText} from '../visitorInformation.js'

defineProps({projects:Array,bookingRules:Array,wechat:Object,links:Array,showActivities:Boolean})
const pick=value=>value?.[locale.value==='en'?1:0]
</script>

<template>
 <div class="venue-booking-details">
  <p v-if="wechat">
   {{pick(wechat.label)}} · {{pick(['微信搜索','Search in WeChat for'])}}「<span lang="zh-CN">{{wechat.name}}</span>」
   <a v-if="safeUrl(wechat.source)" :href="safeUrl(wechat.source)" target="_blank" rel="noopener noreferrer">
    {{pick(wechat.sourceLabel||['查看官方购票码','View official ticketing code'])}}
   </a>
  </p>
  <p v-if="links?.length" class="venue-booking-links">
   <template v-for="link in links" :key="link.url">
    <a v-if="safeUrl(link.url)" :href="safeUrl(link.url)" target="_blank" rel="noopener noreferrer">{{pick(link.label)}}</a>
   </template>
  </p>
  <template v-if="showActivities&&projects?.some(project=>project.featured)">
   <p>{{pick(['馆内可选展项','Optional museum activities'])}}</p>
   <ul class="venue-project-tags">
    <li v-for="project in projects.filter(item=>item.featured)" :key="project.name[0]">{{pick(project.name)}}</li>
   </ul>
  </template>
  <details v-if="projects?.length" :open="showActivities">
   <summary>{{pick(['查看馆内活动与预约规则','Activities and booking rules'])}}</summary>
   <p v-for="rule in bookingRules" :key="rule[0]">{{pick(rule)}}</p>
   <ul>
    <li v-for="project in projects" :key="project.name[0]">
     <strong>{{pick(project.name)}}</strong>
     <p>{{pick(project.detail)}}</p>
     <p v-if="project.priceNote">{{pick(project.priceNote)}}</p>
     <p v-if="project.scheduleExample">{{projectScheduleText(project.scheduleExample,locale)}}</p>
     <p v-if="project.links?.length" class="venue-booking-links">
      <template v-for="link in project.links" :key="link.url">
       <a v-if="safeUrl(link.url)" :href="safeUrl(link.url)" target="_blank" rel="noopener noreferrer">{{pick(link.label)}}</a>
      </template>
     </p>
    </li>
   </ul>
  </details>
 </div>
</template>

<style scoped>
.venue-booking-details{margin-top:8px;overflow-wrap:anywhere}
.venue-booking-details p{margin:3px 0}
.venue-booking-details summary{cursor:pointer;color:#26745f;padding:6px 0}
.venue-booking-details ul{padding-left:18px;margin:4px 0}
.venue-booking-details li+li{margin-top:10px}
.venue-booking-details .venue-project-tags{display:flex;flex-wrap:wrap;gap:5px;padding:0;list-style:none}
.venue-booking-details .venue-project-tags li{margin:0;padding:2px 8px;border:1px solid #dce8db;border-radius:12px;background:#f0f6ef;color:#315c48}
.venue-booking-details a{text-decoration:underline;text-underline-offset:2px}
.venue-booking-links{display:flex;flex-wrap:wrap;gap:4px 12px}
</style>
