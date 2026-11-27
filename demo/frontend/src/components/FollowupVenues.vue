<script setup>
import {t} from '../i18n'

defineProps({
 search:{type:Object,required:true},
 disabled:Boolean,
})
const emit=defineEmits(['select'])
const headlines={
 found_in_range:'已在酒店半径内找到可加入的场馆。',
 no_in_range:'酒店周围 {radius} 公里内，当前没有可推荐的后续场馆。',
 in_range_unverified:'酒店半径内的候选尚未完成路线核对。',
 catalogue_unavailable:'场馆资料暂时无法读取，无法核对后续场馆。',
 needs_plan:'先生成带明确停留时间和往返路线的当天行程，再查找下一站。',
 stop_limit:'当天行程已达到可安排的场馆数量。',
 selection_unavailable:'所选场馆的路线或参观时间已不符合条件，请重新查找。',
}
</script>

<template>
 <section class="followup" aria-live="polite">
  <p class="followup-summary">{{t(headlines[search.status],{radius:search.radius_km})}}</p>
  <p v-if="search.anchor_name">{{t('从 {venue} 出发 · {time}',{venue:search.anchor_name,time:search.anchor_time})}}</p>
  <p v-if="search.options?.length">{{t('以下是参考直线距离，车程按路线查询。')}}</p>
  <ul v-if="search.options?.length" class="followup-list">
   <li v-for="option in search.options" :key="option.id">
    <strong>{{option.name}}</strong>
    <small v-if="!option.within_radius">{{t('超出酒店搜索半径')}}</small>
    <p v-if="option.address">{{option.address}}</p>
    <dl class="distances">
     <div><dt>{{t('距住宿酒店')}}</dt><dd>{{option.hotel_distance_km}} km</dd></div>
     <div><dt>{{t('距上一处停留地点')}}</dt><dd>{{option.previous_distance_km}} km</dd></div>
    </dl>
    <p v-if="option.visit_start">{{t('建议参观时段')}} {{option.visit_start}}–{{option.visit_end}}</p>
    <p v-else>{{t('路线尚待核实')}}</p>
    <el-button v-if="option.route_status==='available'" size="small" plain
      :disabled="disabled" @click="emit('select',option.id)">
     {{t(option.within_radius?'加入行程':'仍然加入行程')}}
    </el-button>
   </li>
  </ul>
 </section>
</template>

<style scoped>
.followup{margin:12px 0;padding:12px;border:1px solid #dfe7dc;border-radius:8px}
.followup p{margin:4px 0}.followup-summary{font-weight:600}
.followup-list{margin:8px 0 0;padding:0;list-style:none}
.followup-list li{border-top:1px solid #dfe7dc;padding:10px 0}
.followup-list small{display:block;color:#81623e}
.distances{display:flex;flex-wrap:wrap;gap:8px 18px;margin:6px 0}
.distances dd{margin:0;font-weight:600}.distances dt{font-size:12px}
</style>
