<script setup>
import {t} from '../i18n'
import {ref,reactive,watch} from 'vue'
import {api,tomorrow,nextDay} from '../api'
import {errorOutcome,track} from '../analytics.js'
import {resourceText} from '../resourceI18n.js'
import HotelAdultsInput from './HotelAdultsInput.vue'
import HotelPriceOptions from './HotelPriceOptions.vue'
import {hotelStayError} from '../hotelSearch.js'
const props=defineProps({modelValue:Boolean,hotel:Object,stay:Object}),emit=defineEmits(['update:modelValue']),busy=ref(false),error=ref(''),result=ref(null),conditions=reactive({check_in:tomorrow(),check_out:nextDay(tomorrow()),adults:2});let request=0
async function load(){
 const current=++request
 error.value='';result.value=null;busy.value=false
 const problem=hotelStayError(conditions)
 if(problem){
  error.value=t(problem)
  return
 }
 busy.value=true
 try{
  const data=await api(`/hotels/${props.hotel.id}/prices`,'POST',conditions)
  if(current===request){
   result.value=data
   track('hotel_price_result','hotels',{outcome:data.status==='available'?'results':data.status==='error'?'error':'unavailable'})
  }
 }catch(e){
  if(current===request){
   error.value=e.message
   track('hotel_price_result','hotels',{outcome:errorOutcome(e)})
  }
 }finally{if(current===request)busy.value=false}
}
watch([()=>props.modelValue,()=>props.hotel?.id],([opened])=>{
 if(opened&&props.hotel){
  const checkIn=tomorrow()
  Object.assign(conditions,props.stay||{check_in:checkIn,check_out:nextDay(checkIn),adults:2})
  load()
 }else{request++;busy.value=false}
})
</script>
<template>
 <el-dialog :model-value="modelValue" @update:model-value="emit('update:modelValue',$event)"
  :title="`${resourceText(hotel?.name||'')} · ${t('房型与价格')}`" width="820px">
  <p class="muted quote-intro">{{t('每次打开即时查询。价格以来源页面和具体入住条件为准。')}}</p>
  <el-form label-position="top">
   <div class="field-grid quote-fields">
    <el-form-item :label="t('入住日期')">
     <el-date-picker v-model="conditions.check_in" value-format="YYYY-MM-DD" :clearable="false"
      @change="conditions.check_out<=conditions.check_in&&(conditions.check_out=nextDay(conditions.check_in));load()"/>
    </el-form-item>
    <el-form-item :label="t('退房日期')">
     <el-date-picker v-model="conditions.check_out" value-format="YYYY-MM-DD" :clearable="false" @change="load"/>
    </el-form-item>
    <el-form-item :label="t('同行成人总人数')">
     <HotelAdultsInput v-model="conditions.adults" @change="load"/>
    </el-form-item>
   </div>
  </el-form>
  <el-alert v-if="error" :title="t(error)" type="error" :closable="false"/>
  <div v-loading="busy" style="min-height:130px">
   <p v-if="busy" class="muted">{{t('正在查询公开来源，请稍候…')}}</p>
   <HotelPriceOptions v-if="result" :value="result" :adults="conditions.adults" :check-in="conditions.check_in" :check-out="conditions.check_out"/>
  </div>
  <template #footer>
   <el-button @click="emit('update:modelValue',false)">{{t('关闭')}}</el-button>
   <el-button type="primary" @click="load" :loading="busy">{{t('重新查询')}}</el-button>
  </template>
 </el-dialog>
</template>

<style scoped>
@media(max-width:900px){
 .quote-intro{margin:0 0 14px;line-height:1.6}
 .quote-fields{grid-template-columns:repeat(2,minmax(0,1fr));gap:12px;margin-bottom:14px}
 .quote-fields :deep(.el-form-item){min-width:0;margin:0}
 .quote-fields :deep(.el-form-item__label){margin-bottom:6px!important;line-height:1.4!important;color:#445c50}
 .quote-fields :deep(.el-date-editor.el-input){height:46px}
 .quote-fields :deep(.el-date-editor .el-input__wrapper){min-height:46px;padding-inline:8px;border-radius:8px}
 .quote-fields :deep(.el-date-editor .el-input__prefix-inner > :last-child){margin-right:4px}
}
</style>

