<script setup>
import {computed} from 'vue'
import {t} from '../i18n'
import {diningStops,durationText,timelineLabel,timelineMoment} from '../planAPresentation'
import {legDistance,legDuration,routeLabel,routeNumber,routeName} from '../routingPresentation'
import {weatherLabel,weatherValue} from '../weatherPresentation'
import BookingReview from './BookingReview.vue'
import PlanDiningCard from './PlanDiningCard.vue'
import VenueVisitorInformation from './VenueVisitorInformation.vue'

const props=defineProps({proposal:{type:Object,required:true},review:{type:Object,required:true}})
const rows=computed(()=>props.proposal.sections.timeline||[])
const meals=computed(()=>diningStops(rows.value))
const start=computed(()=>props.proposal.sections.trip_conditions.start_time)
const routing=computed(()=>props.proposal.routing)
const weather=computed(()=>props.proposal.weather)
const legs=computed(()=>routing.value?.legs||[])
const total=computed(()=>{
 if(routing.value?.status!=='available'||legs.value.length<2)return null
 return {
  minutes:legs.value.reduce((sum,leg)=>sum+Math.ceil(leg.duration_seconds/60),0),
  km:legs.value.reduce((sum,leg)=>sum+leg.distance_m,0)/1000,
 }
})
</script>

<template>
 <div class="itinerary-review">
  <h3>{{t('当天行程')}}</h3>
  <div v-if="rows.length" class="review-table">
   <table>
    <thead><tr><th scope="col">{{t('时刻 / 阶段')}}</th><th scope="col">{{t('安排 / 地点')}}</th><th scope="col">{{t('时长')}}</th></tr></thead>
    <tbody>
     <tr v-for="(row,index) in rows" :key="row.step">
      <td>{{timelineMoment(row,index,rows,start)}}</td>
      <td>{{timelineLabel(row,proposal)}}<small v-if="row.booking_note">{{row.booking_note}}</small></td>
      <td>{{durationText(row)}}</td>
     </tr>
    </tbody>
   </table>
  </div>
  <p v-else>{{t('暂无行程安排。')}}</p>
  <section v-if="meals.length" class="review-stops">
   <h3>{{t('餐饮与场馆')}}</h3>
   <PlanDiningCard v-for="stop in meals" :key="stop.id" :stop="stop" :activity-date="proposal.sections.trip_conditions.date||''"/>
   <article v-for="stop in proposal.sections.stop_cards||[]" :key="stop.venue_id" class="review-venue">
    <div>{{t('场馆')}}</div>
    <h4>{{stop.name}}</h4>
    <p>{{stop.address}}</p>
    <p>{{stop.cultural_intro}}</p>
    <VenueVisitorInformation :value="stop.visitor_information"/>
   </article>
  </section>

  <dl class="review-facts">
   <div class="review-transport">
    <dt>{{t('交通概览')}}</dt>
    <dd>
     <template v-if="legs.length">
      <span>{{routeLabel(routing.mode)}}</span>
      <span v-if="total"> · {{t('全程合计')}} {{routeNumber(total.minutes,' '+routeLabel('minute'))}} · {{routeNumber(total.km,' km')}}</span>
      <ul class="review-legs">
       <li v-for="(leg,index) in legs" :key="index" class="review-route-leg">
        <span>{{routeName(leg.from_id,proposal)}} → {{routeName(leg.to_id,proposal)}}</span>
        <small v-if="leg.status==='available'">{{legDistance(leg)}} · {{legDuration(leg)}}</small>
        <small v-else>{{routeLabel(leg.status)}}</small>
       </li>
      </ul>
     </template>
     <span v-else>{{routeLabel(routing?.status||'unavailable')}}</span>
    </dd>
   </div>
   <div>
    <dt>{{t('当日天气')}}</dt>
    <dd v-if="weather?.status==='available'&&weather.daily">
     {{weatherValue(weather.daily.temp_min_c,' °C')}} – {{weatherValue(weather.daily.temp_max_c,' °C')}}
     <small>{{weatherLabel('rain_probability')}} {{weatherValue(weather.daily.precipitation_probability_pct,'%')}}</small>
    </dd>
    <dd v-else>{{weatherLabel(weather?.status||'legacy')}}</dd>
   </div>
  </dl>
  <BookingReview :proposal="proposal" :review="review"/>
 </div>
</template>

<style scoped>
.itinerary-review h3{margin:0 0 10px;font-size:15px}.review-table{overflow-x:auto}
.review-table table{width:100%;border-collapse:collapse;font-size:12px}
.review-table th,.review-table td{padding:8px 6px;text-align:left;vertical-align:top;border-bottom:1px solid #dae6db}
.review-table td:first-child{white-space:nowrap}.review-table th{font-weight:600;color:#426255}
.review-table small,.review-facts small{display:block;color:#516c60;overflow-wrap:anywhere}
.review-facts{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px;margin:14px 0 0}
.review-facts>div{padding:8px 10px;background:#fff;border-radius:8px}
.review-facts .review-transport{grid-column:1/-1}.review-facts dt{font-weight:600;margin-bottom:3px}
.review-facts dd{margin:0;font-size:13px}.review-facts a{margin-left:5px}
.review-legs{margin:6px 0 0;padding:0;list-style:none}
.review-stops{margin-top:14px}
.review-venue{border:1px solid #dce7db;border-radius:10px;padding:14px 16px;margin-bottom:12px;background:#f8faf6;font-size:14px}
.review-venue div:first-child{font-size:13px;color:#52695b}
.review-venue h4{margin:4px 0;font-size:16px}
.review-venue p{margin:6px 0;line-height:1.55}
.review-route-leg{display:flex;align-items:baseline;justify-content:space-between;flex-wrap:wrap;gap:2px 12px;padding:6px 0;border-top:1px solid #e5eee6}
.review-route-leg small{white-space:nowrap}
@media(max-width:480px){.review-facts{grid-template-columns:1fr}.review-table td:first-child{white-space:normal;min-width:54px}}
</style>
