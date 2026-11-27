<script setup>
import {computed} from 'vue'
import {t} from '../i18n.js'
import {bookingReviewEntries} from '../bookingReview.js'
import VenueBookingDetails from './VenueBookingDetails.vue'

const props=defineProps({proposal:{type:Object,required:true},review:{type:Object,required:true}})
const entries=computed(()=>bookingReviewEntries(props.proposal,props.review))
const fields=[
 {key:'verified',label:'已核实信息',empty:'暂未取得可核实的信息。'},
 {key:'pending',label:'需联系确认',empty:'请向商家核对到访当日条件。'},
]
</script>

<template>
 <section v-if="entries.length" class="booking-review" :aria-label="t('预约核对')">
  <h3>{{t('预约核对')}}</h3>
  <p class="booking-note">{{t('预约以商家或平台回执为准。')}}</p>
  <article v-for="entry in entries" :key="entry.kind+entry.id" class="booking-entry">
   <h4><span>{{entry.kind}}</span>{{entry.name}}</h4>
   <dl>
    <div v-for="field in fields" :key="field.key">
     <dt>{{t(field.label)}}</dt>
     <dd>
      <ul v-if="entry[field.key].length"><li v-for="fact in entry[field.key]" :key="fact">{{fact}}</li></ul>
      <span v-else>{{t(field.empty)}}</span>
     </dd>
    </div>
    <div>
     <dt>{{t('预约入口')}}</dt>
     <dd v-if="entry.links.length" class="booking-links">
      <a v-for="link in entry.links" :key="link.href" :href="link.href"
       :target="link.href.startsWith('tel:')?undefined:'_blank'" rel="noopener noreferrer">{{link.label}}</a>
     </dd>
     <dd v-else>{{t('暂未收录预约入口。')}}</dd>
    </div>
   </dl>
   <VenueBookingDetails v-if="entry.projects?.length||entry.wechat" :projects="entry.projects" :booking-rules="entry.bookingRules" :wechat="entry.wechat"/>
  </article>
 </section>
</template>

<style scoped>
.booking-review{margin-top:15px;container-type:inline-size}
.booking-review h3{font-size:15px;margin:0 0 4px}
.booking-note{font-size:12px;color:#516c60;margin:0 0 8px}
.booking-entry{background:#fff;border:1px solid #dce7db;border-radius:8px;margin-bottom:8px;padding:9px 10px;font-size:12px;line-height:1.55;overflow-wrap:anywhere}
.booking-entry h4{display:flex;align-items:baseline;flex-wrap:wrap;gap:4px 10px;margin:0 0 6px;font-size:14px}
.booking-entry h4 span{font-size:12px;font-weight:500;color:#516c60}
.booking-entry dl{display:grid;gap:5px;margin:0}
.booking-entry dl>div{display:grid;grid-template-columns:minmax(80px,1fr) minmax(0,4fr);gap:7px}
.booking-entry dt{font-weight:600;color:#426255}
.booking-entry dd{margin:0;min-width:0}
.booking-entry ul{list-style:none;margin:0;padding:0}
.booking-links{display:flex;flex-wrap:wrap;gap:3px 12px}
.booking-links a{text-decoration:underline;text-underline-offset:2px}
@container (max-width:340px){.booking-entry dl>div{grid-template-columns:1fr;gap:1px}}
</style>
