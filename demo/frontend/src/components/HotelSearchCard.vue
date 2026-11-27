<script setup>
import {computed} from 'vue'
import {t} from '../i18n'
import {resourceRecordText} from '../resourceI18n.js'
import {hotelClass,hotelMapPoint,officialHotelSearch} from '../hotelSearch.js'

const props=defineProps({hotel:{type:Object,required:true},stay:{type:Object,required:true},
  invalid:Boolean,selected:Boolean,showMapAction:Boolean})
const emit=defineEmits(['location','prices'])
const classLabel=computed(()=>hotelClass(props.hotel))
const bookingUrl=computed(()=>props.invalid?'':officialHotelSearch(props.hotel,props.stay))
const planLink=computed(()=>({path:'/quick-trip',query:{hotel_id:props.hotel.id,...(props.invalid?{}:props.stay)}}))
const distance=computed(()=>{
  const {distanceKm,approximate}=props.hotel
  if(distanceKm===undefined)return ''
  if(distanceKm===null)return t('距离暂不可用')
  if(approximate)return distanceKm<1?t('大致直线距离不到 1 公里'):t('大致直线距离约 {km} 公里',{km:Math.round(distanceKm)})
  return t('直线距离约 {km} 公里',{km:Number(distanceKm.toFixed(1))})
})
</script>

<template>
  <article class="hotel-card" :class="{'is-selected':selected}">
    <div class="hotel-meta">
      <el-tag v-if="hotel.district" size="small" effect="plain">{{t(hotel.district)}}</el-tag>
      <el-tag v-if="classLabel" class="hotel-class-tag" size="small" type="info" effect="plain">{{t(classLabel)}}</el-tag>
      <span v-if="distance" class="muted">{{distance}}</span>
      <span v-else-if="hotel.precision==='road_centroid'" class="muted">{{t('道路级位置')}}</span>
    </div>
    <h3>{{resourceRecordText(hotel,'name')}}</h3>
    <p>{{resourceRecordText(hotel,'address')}}</p>
    <div class="hotel-actions">
      <el-button link type="primary" :disabled="invalid" @click="emit('prices')">{{t('查房型与报价')}}</el-button>
      <a v-if="bookingUrl" :href="bookingUrl" target="_blank" rel="noopener noreferrer" class="hotel-link">{{t('去锦江官网预订')}} ↗</a>
      <router-link :to="planLink" class="hotel-link">{{t('以此为起点策划')}} →</router-link>
      <el-button v-if="showMapAction&&hotelMapPoint(hotel)" link type="primary" @click="emit('location')">{{t('在地图上查看')}}</el-button>
    </div>
  </article>
</template>

<style scoped>
.hotel-card{min-width:0;padding:25px 0;border-bottom:1px solid #ecf0e9}
.hotel-card.is-selected{border-color:#aac7ad}
.hotel-card.is-selected h3{color:var(--el-color-primary)}
.hotel-meta{display:flex;align-items:center;flex-wrap:wrap;gap:6px 12px;font-size:12px}
.hotel-card h3{font-size:16px;line-height:1.6;margin:9px 0;overflow-wrap:anywhere}
.hotel-card p{color:#829086;margin:0 0 9px;font-size:12px;line-height:1.8;overflow-wrap:anywhere}
.hotel-actions{display:flex;align-items:center;flex-wrap:wrap;gap:2px 12px}
.hotel-actions .el-button,.hotel-link{margin:0;height:auto;min-height:30px;white-space:normal;text-align:left;line-height:1.7}
.hotel-actions .el-button{font-family:inherit}
.hotel-link{display:inline-flex;align-items:center;color:var(--el-color-primary);font-size:var(--el-font-size-base);font-weight:var(--el-font-weight-primary)}
.hotel-link:hover{color:var(--el-color-primary-light-3)}
@media(max-width:900px){
  .hotel-card{padding:16px 0}
  .hotel-card h3{margin:6px 0 4px;line-height:1.45}
  .hotel-card p{margin-bottom:7px;line-height:1.55}
  .hotel-actions{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:0 12px}
  .hotel-actions .el-button,.hotel-link{min-width:0;min-height:44px;justify-content:flex-start;padding:6px 0;font-size:13px;line-height:1.4}
}
</style>
