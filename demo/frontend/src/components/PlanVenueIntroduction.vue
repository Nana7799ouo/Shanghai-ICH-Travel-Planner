<script setup>
import {computed} from 'vue'
import {t} from '../i18n.js'
import {planGuideText} from '../planGuideIntroduction.js'
import RichText from './RichText.vue'
const props=defineProps({stop:{type:Object,required:true},evidence:{type:Array,default:()=>[]}})
const answer=computed(()=>planGuideText(props.stop,props.evidence))
</script>
<template>
 <section v-if="stop.guide_introduction" class="plan-venue-introduction" :data-guide-status="stop.guide_introduction.status">
  <h4>{{t('场馆讲解')}}</h4>
  <p v-if="stop.guide_introduction.status!=='answered'" role="status">{{answer}}</p>
  <RichText v-else :text="answer"/>
 </section>
 <template v-else><h4>{{t('文化背景')}}</h4><p class="cultural-copy">{{stop.cultural_intro||t('文化资料待补充')}}</p></template>
</template>
<style scoped>.plan-venue-introduction{margin:14px 0 20px}.plan-venue-introduction h4{font-size:14px;color:#748371}.cultural-copy{white-space:pre-line}</style>
