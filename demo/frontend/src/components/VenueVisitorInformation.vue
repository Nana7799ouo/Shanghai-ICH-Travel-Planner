<script setup>
import {computed} from 'vue'
import {locale,t} from '../i18n.js'
import VenueBookingDetails from './VenueBookingDetails.vue'
import {stopVisitorInformation} from '../visitorInformation.js'
const props=defineProps({value:Object,venueId:String,compact:Boolean,showActivities:Boolean})
const information=computed(()=>stopVisitorInformation(props.venueId,props.value))
const labels={admission:'参观收费',opening:'开放情况',activities:'活动与费用'}
const text=(field,key)=>field?.[key+'_'+locale.value]||field?.[key]||t('需要用户亲自联系场馆核查')
const pendingEnglish=computed(()=>locale.value==='en'&&information.value&&['admission','opening','activities'].some(key=>information.value[key]?.english_details_complete===false))
const rows=computed(()=>information.value?['admission','opening',...(props.compact?[]:['activities'])].map(key=>({key,label:labels[key],summary:text(information.value[key],'summary')})):[])
const details=computed(()=>information.value?['admission','activities','opening'].map(key=>({key,label:labels[key],text:text(information.value[key],'details')})).filter(item=>item.text&&item.text!==text(information.value[item.key],'summary')):[])
</script>
<template><div v-if="information" class="visitor-information"><div v-for="row in rows" :key="row.key" class="visitor-info-row"><span class="visitor-label">{{t(row.label)}}</span><span>{{row.summary}}</span></div><p v-if="information['schedule_note_'+locale]||information.schedule_note" class="schedule-note">{{information['schedule_note_'+locale]||information.schedule_note}}</p><p v-if="pendingEnglish" class="schedule-note">Some visit details are not fully translated. Switch to Chinese for the complete wording.</p><details v-if="details.length" class="visitor-details"><summary>{{t('活动及到访说明')}}</summary><p v-for="item in details" :key="item.key"><strong>{{t(item.label)}}：</strong>{{item.text}}</p></details>
 <VenueBookingDetails v-if="!compact&&(information.projects?.length||information.wechat)" :projects="information.projects" :booking-rules="information.booking_rules" :wechat="information.wechat" :links="information.booking_links" :show-activities="showActivities"/>
</div></template>
<style scoped>.visitor-information{border-top:1px solid #e3e9df;margin:14px 0;padding:12px 0;font-size:12px;line-height:1.8;color:#52695c;overflow-wrap:anywhere;min-width:0}.visitor-info-row{display:grid;grid-template-columns:68px minmax(0,1fr);gap:8px;margin:6px 0}.visitor-label{color:#819083}.schedule-note{color:#9a632e;background:#fbf5e9;padding:8px;border-radius:6px;font-size:12px;line-height:1.8}.visitor-details{margin:8px 0 0}.visitor-details summary{cursor:pointer;color:#26745f;line-height:1.7;padding:6px 0}.visitor-details p{font-size:12px;line-height:1.8;margin:10px 0;color:#667b6b}.visitor-details strong{font-weight:500}@media(max-width:900px){.visitor-information{font-size:12px}.visitor-details summary{min-height:40px;display:flex;align-items:center}}</style>
