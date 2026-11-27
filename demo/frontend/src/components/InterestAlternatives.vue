<script setup>
import {t,locale} from '../i18n.js'
import {heritageCategories,categoryLabel} from '../heritageInterests.js'
import {resourceRecordText} from '../resourceI18n.js'
defineProps({items:{type:Array,default:()=>[]},disabled:{type:Boolean,default:false}})
defineEmits(['choose','edit-hotel','edit-radius'])
const name=item=>{const category=heritageCategories.find(c=>c.id===item.id);return category?categoryLabel(category):item.name}
</script>
<template><section class="interest-alternatives" aria-live="polite">
 <template v-if="items.length"><h4>{{t('当前范围内还可以考虑')}}</h4><p class="alternatives-note">{{t('以下类别来自附近已收录场馆；开放与预约请联系场馆确认。')}}</p>
 <article v-for="item in items" :key="item.id" class="alternative-category"><div class="alternative-heading"><strong>{{name(item)}}</strong><span>{{item.venue_count}} {{locale==='en'&&item.venue_count===1?'nearby venue':t('个附近场馆')}}</span></div>
  <ul><li v-for="venue in item.venues" :key="venue.id"><span>{{resourceRecordText(venue,'name')}}</span><small>{{t('距酒店约')}} {{Number(venue.distance_km).toFixed(2)}} km · {{t('直线距离')}}</small><small v-if="venue.route_status==='reachable'">{{t(venue.includes_return?'往返交通参考':'前往交通参考')}} {{venue.travel_minutes}} {{t('分钟')}}</small><small v-else>{{t('实际交通时间待核实')}}</small></li></ul>
  <el-button type="primary" plain :disabled="disabled" @click="$emit('choose',item.id)">{{t('改选此类别')}}</el-button>
 </article></template>
 <p v-else>{{t('可以更换酒店位置或调整半径，再查看附近的文化选择。')}}</p>
 <div class="alternative-actions"><el-button :disabled="disabled" @click="$emit('edit-hotel')">{{t('更换酒店位置')}}</el-button><el-button :disabled="disabled" @click="$emit('edit-radius')">{{t('调整搜索范围')}}</el-button></div>
</section></template>
<style scoped>.interest-alternatives{padding:16px;margin:14px 0;border:1px solid #c8ddd0;border-radius:10px;background:#f5f9f4}.interest-alternatives h4{margin:0 0 8px;color:#285e49;font-size:14px}.alternatives-note,.interest-alternatives>p{font-size:12px;line-height:1.7;color:#708579}.alternative-category{padding:14px 0;border-top:1px solid #dce9de}.alternative-heading{display:flex;flex-wrap:wrap;gap:8px;justify-content:space-between;font-size:13px}.alternative-heading>span{font-size:11px;color:#809185}.alternative-category ul{padding-left:18px;font-size:13px}.alternative-category li{margin:10px 0;line-height:1.6}.alternative-category small{display:block;color:#758a7b;font-size:11px}.alternative-actions{display:flex;gap:8px;flex-wrap:wrap;margin-top:12px}.alternative-actions .el-button{margin-left:0}@media(max-width:600px){.alternative-category>.el-button{width:100%}.alternative-actions>.el-button{flex:1;min-width:120px}}</style>
