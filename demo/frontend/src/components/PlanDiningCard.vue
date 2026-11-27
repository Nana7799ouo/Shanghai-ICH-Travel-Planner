<script setup>
import {safeUrl} from '../api.js'
import {t} from '../i18n.js'
import {diningPriceStatus,diningPriceText} from '../planAPresentation.js'

defineProps({
  stop:{type:Object,required:true},
  activityDate:{type:String,default:''},
  showDate:{type:Boolean,default:false},
})

</script>

<template>
 <article class="dining-card" :aria-label="stop.name">
  <div class="dining-meta">
   <span>{{t(stop.kind==='bakery'?'糕点门店':'餐厅')}}</span>
   <span v-if="showDate&&activityDate">{{activityDate}}</span>
  </div>
  <h4>{{stop.name}}</h4>
  <p class="dining-cuisine">{{stop.cuisine}}</p>
  <p>{{stop.description}}</p>
  <dl>
   <div><dt>{{t('地址')}}</dt><dd>{{stop.address}}</dd></div>
   <div v-if="stop.signature_dishes?.length">
    <dt>{{t('招牌菜与点心')}}</dt>
    <dd>{{stop.signature_dishes.join(' · ')}} <a v-if="safeUrl(stop.signature_source_url)&&stop.signature_source_url!==stop.source_url"
     :href="safeUrl(stop.signature_source_url)" target="_blank" rel="noopener noreferrer">{{t('菜品来源')}}</a></dd>
   </div>
  </dl>
  <dl v-if="stop.prices?.length" class="dining-prices">
   <div v-for="price in stop.prices" :key="price.label">
    <dt>{{price.label}}</dt>
    <dd>
     <strong>{{diningPriceText(price)}}</strong>
     <a v-if="safeUrl(price.source_url)" :href="safeUrl(price.source_url)" target="_blank" rel="noopener noreferrer">{{diningPriceStatus(price,activityDate)}}</a>
     <small v-if="price.valid_through">{{t('使用截止')}} {{price.valid_through}}</small>
    </dd>
   </div>
  </dl>
  <p v-if="stop.booking_note" class="dining-note">{{stop.booking_note}}</p>
  <div class="dining-links">
   <a v-if="stop.phone" :href="'tel:'+stop.phone">{{t('咨询电话')}} {{stop.phone}}</a>
   <a v-if="safeUrl(stop.source_url)" :href="safeUrl(stop.source_url)" target="_blank" rel="noopener noreferrer">{{t('查看餐饮信息')}}</a>
  </div>
 </article>
</template>

<style scoped>
.dining-card{border:1px solid #dce7db;border-radius:10px;padding:14px 16px;margin:0 0 12px;background:#f8faf6;min-width:0;overflow-wrap:anywhere;font-size:14px}
.dining-card h4{margin:4px 0;font-size:16px}
.dining-meta,.dining-links{display:flex;align-items:baseline;flex-wrap:wrap;gap:5px 16px;font-size:13px}
.dining-meta,.dining-note{color:#52695b}
.dining-card p{margin:6px 0;line-height:1.55}
.dining-cuisine{font-weight:600;color:#2e5545}
.dining-card dl{display:grid;gap:6px;margin:10px 0}
.dining-card dl>div{display:grid;grid-template-columns:minmax(70px,1fr) minmax(0,3fr);gap:8px}
.dining-card dt{color:#52695b}
.dining-card dd{margin:0}
.dining-prices dd{display:flex;align-items:baseline;flex-wrap:wrap;gap:4px 10px}
.dining-card small,.dining-card a{font-size:13px}
.dining-links{margin-top:8px}
@media(max-width:425px){.dining-card{padding:12px}.dining-links{gap:7px 14px}}
</style>
