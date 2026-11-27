<script setup>
import {computed,ref,watch} from 'vue'
import {t} from '../i18n'
import RouteChangePreview from './RouteChangePreview.vue'
const props=defineProps({proposal:{type:Object,required:true},result:Object,busy:Boolean,disabled:Boolean,error:String})
const emit=defineEmits(['preview','apply','dismiss'])
const mode=ref(''),segment=ref(null),venue=ref(''),after=ref('')
const places=computed(()=>[props.proposal.hotel,...props.proposal.venues])
const names=computed(()=>Object.fromEntries(places.value.map(item=>[item.id,item.name])))
const legs=computed(()=>props.proposal.sections.timeline.filter(row=>['travel','return'].includes(row.type)&&row.to_id))
function toggle(key){
 mode.value=mode.value===key?'':key
 emit('dismiss')
}
function preview(){
 const data=mode.value==='replace'?{venue_id:venue.value,depart_after:after.value||null}:{leg:segment.value}
 emit('preview',{action:mode.value,...data})
}
function timelineClock(offset){
 if(offset==null||!props.proposal.requirements.start_time)return '—'
 const [h,m]=props.proposal.requirements.start_time.split(':').map(Number)
 const at=h*60+m+offset
 return Math.floor(at/60).toString().padStart(2,'0')+':'+(at%60).toString().padStart(2,'0')
}
watch(()=>props.proposal.version,()=>{mode.value='';venue.value='';segment.value=null;after.value=''})
</script>
<template>
 <section v-if="proposal.requirements.start_time&&proposal.requirements.activity_date" class="trip-adjustment" :aria-label="t('临时调整')">
  <div class="adjust-actions">
   <button type="button" :disabled="disabled||busy" :aria-expanded="mode==='refresh'" @click="toggle('refresh')">{{t('只刷新交通')}}</button>
   <button type="button" :disabled="disabled||busy" :aria-expanded="mode==='replace'" @click="toggle('replace')">{{t('换掉这一站')}}</button>
  </div>
  <form v-if="mode" class="adjust-form" @submit.prevent="preview">
   <label v-if="mode==='refresh'">{{t('要刷新的路段')}}
    <select v-model="segment" :disabled="busy||disabled">
     <option :value="null">{{t('刷新剩余交通')}}</option>
     <option v-for="(leg,index) in legs" :key="leg.step" :value="index">{{names[leg.from_id]}} → {{names[leg.to_id]}}</option>
    </select>
   </label>
   <template v-else>
    <label>{{t('要替换的站点')}}<select v-model="venue" required :disabled="busy||disabled">
     <option value="" disabled>{{t('请选择场馆')}}</option>
     <option v-for="stop in proposal.venues" :key="stop.id" :value="stop.id">{{stop.name}}</option>
    </select></label>
    <label>{{t('从酒店或上一站实际出发时刻（可选）')}}<input v-model="after" type="time" :disabled="busy||disabled"/></label>
   </template>
   <button type="submit" :disabled="busy||disabled||(mode==='replace'&&!venue)">{{t(busy?'正在核对行程…':'预览调整')}}</button>
  </form>
  <p v-if="error" role="alert">{{t(error)}}</p>
  <div v-if="result" aria-live="polite">
   <RouteChangePreview :comparisons="result.comparisons" :names="names"/>
   <ul v-if="result.issues?.length" class="adjust-warnings"><li v-for="issue in result.issues" :key="issue">{{issue}}</li></ul>
   <details v-if="result.timeline?.length"><summary>{{t('查看预计到达时间')}}</summary><ul class="adjust-timeline">
    <li v-for="row in result.timeline.filter(item=>['visit','activity','return'].includes(item.type))" :key="row.step">{{timelineClock(row.start_offset_minutes)}} · {{row.label}}<span v-if="row.type==='return'&&row.duration_minutes!=null&&row.start_offset_minutes!=null"> → {{timelineClock(row.start_offset_minutes+row.duration_minutes)}}</span></li>
   </ul></details>
   <p v-if="result.options?.length && result.options.every(item=>item.outside)">{{t(result.partial?'范围内部分路线尚未核实。也可以考虑以下范围外场馆。':'酒店规定范围内没有可推荐的备选，以下场馆超出该范围。')}}</p>
   <article v-for="(item,index) in result.options" :key="item.venue.id" class="adjust-option">
    <strong>{{item.venue.name}}</strong><p>{{item.start}}–{{item.end}} · {{item.travel_minutes}} {{t('分钟交通')}}</p>
    <p>{{t('距上一站')}} {{item.previous_km}} km · {{t('距酒店')}} {{item.hotel_km}} km <small>（{{t('直线距离参考')}}）</small></p>
    <p v-if="item.information?.admission">{{item.information.admission.summary}}</p>
    <p v-if="item.activity">{{item.activity}} · {{item.booking_note}}</p>
    <p v-else-if="item.information?.opening">{{item.information.opening.summary}}</p>
    <p v-if="item.old_activity">{{t('原安排含预约项目，请核对退改。')}} {{item.old_activity}}</p>
    <button type="button" :disabled="busy||disabled" @click="emit('apply',index)">{{t('确认采用')}}</button>
   </article>
   <p v-if="mode==='replace'&&!result.options?.length">{{t(result.partial?'部分路线查询未完成，可稍后再试。':'当前剩余时间没有新的可核实方案。')}}</p>
   <div class="adjust-actions">
    <button v-if="mode==='refresh'&&result.id" type="button" :disabled="busy||disabled" @click="emit('apply',0)">{{t('采用新交通时间')}}</button>
    <button type="button" :disabled="busy" @click="emit('dismiss')">{{t('保留当前行程')}}</button>
   </div>
  </div>
 </section>
</template>
<style scoped>
.trip-adjustment{border-top:1px solid #dae7de;margin-top:10px;padding-top:7px;font-size:13px}
.adjust-actions{display:flex;gap:8px 16px;flex-wrap:wrap}
.trip-adjustment button{border:0;background:transparent;padding:6px 0;min-height:35px;text-align:left;color:#22684f;font:inherit;cursor:pointer}
.trip-adjustment button:disabled{opacity:.5;cursor:default}
.adjust-form{display:flex;flex-wrap:wrap;align-items:flex-end;gap:6px 12px}
.adjust-form label{display:grid;gap:4px;min-width:0;max-width:100%;color:#4f6b5a}
.adjust-form select,.adjust-form input{border:1px solid #c6d8c9;background:white;color:#2c4d3b;font:inherit;padding:7px;border-radius:6px;min-height:38px;min-width:0;max-width:100%}
.adjust-form button{padding:6px 10px;background:#e0eee5;border-radius:7px}
.adjust-warnings{color:#82472e}.adjust-timeline{padding-left:19px}.adjust-option{border-top:1px solid #dbe8dd;padding:8px 0}
.adjust-option p{margin:2px 0!important}
@media(max-width:900px){.trip-adjustment button{min-height:44px}.adjust-form select,.adjust-form input{min-height:44px}}
</style>
