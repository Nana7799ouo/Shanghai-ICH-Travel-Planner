<script setup>
import {ref,onMounted,onBeforeUnmount,nextTick} from 'vue'
import {heritageCategories,categoryLabel,uniqueCategoryIds} from '../heritageInterests.js'
import {t} from '../i18n.js'
const props=defineProps({modelValue:{type:String,default:''},categories:{type:Array,default:()=>[]},disabled:{type:Boolean,default:false},inputId:{type:String,required:true}})
const emit=defineEmits(['update:modelValue','update:categories'])
const open=ref(false),host=ref(null),options=ref(null)
function add(id){if(props.disabled||props.categories.includes(id))return;emit('update:categories',uniqueCategoryIds([...props.categories,id]))}
function remove(id){emit('update:categories',props.categories.filter(value=>value!==id))}
function outside(event){if(!host.value?.contains(event.target)&&!options.value?.contains(event.target))open.value=false}
async function focusOptions(){open.value=true;await nextTick();options.value?.querySelector('button:not(:disabled)')?.focus()}
onMounted(()=>document.addEventListener('pointerdown',outside))
onBeforeUnmount(()=>document.removeEventListener('pointerdown',outside))
</script>
<template><div ref="host" class="culture-interest-input">
 <el-popover :visible="open&&!disabled" placement="bottom-start" :width="360" :show-arrow="false" popper-class="culture-interest-popper">
  <template #reference><div class="interest-control" :class="{focused:open,disabled}" @click="!disabled&&(open=true)">
   <el-tag v-for="id in uniqueCategoryIds(categories)" :key="id" closable :disable-transitions="true" @close.stop="remove(id)">{{categoryLabel(heritageCategories.find(c=>c.id===id))}}</el-tag>
   <input :id="inputId" :value="modelValue" :disabled="disabled" :placeholder="t('选择非遗类别，或补充具体兴趣')" :aria-label="t('文化兴趣')" role="combobox" :aria-expanded="open&&!disabled" :aria-controls="inputId+'-options'" aria-autocomplete="none" @input="emit('update:modelValue',$event.target.value)" @focus="open=true" @keydown.esc.stop="open=false" @keydown.down.prevent="focusOptions"/>
   <button type="button" class="interest-toggle" :disabled="disabled" :aria-label="t('选择非遗类别')" @click.stop="open=!open">⌄</button>
  </div></template>
  <div :id="inputId+'-options'" ref="options" class="interest-options" role="listbox" aria-multiselectable="true" :aria-label="t('十大非遗类别')" @keydown.esc="open=false">
   <button v-for="category in heritageCategories" :key="category.id" type="button" role="option" :aria-selected="categories.includes(category.id)" :disabled="categories.includes(category.id)" @click="add(category.id)"><span>{{categoryLabel(category)}}</span><span v-if="categories.includes(category.id)" aria-hidden="true">✓</span><span v-else aria-hidden="true">＋</span></button>
  </div>
 </el-popover>
 <small>{{t('类别可多选，每类限选一次；具体兴趣可继续输入。')}}</small>
</div></template>
<style scoped>.culture-interest-input{width:100%;min-width:0}.interest-control{display:flex;align-items:center;flex-wrap:wrap;gap:6px;position:relative;min-height:44px;width:100%;padding:7px 34px 7px 10px;border:1px solid #bdcec4;border-radius:8px;background:white}.interest-control.focused{border-color:#26745f;box-shadow:0 0 0 1px #26745f}.interest-control.disabled{background:#f5f7f4}.interest-control input{flex:1 1 140px;min-width:100px;max-width:100%;border:0;outline:0;background:transparent;font:inherit;font-size:14px;color:#243c36;padding:4px 0}.interest-control input::placeholder{color:#8b9c92}.interest-control .el-tag{max-width:100%;height:auto;min-height:26px;white-space:normal;line-height:1.5;padding:4px 7px}.interest-toggle{position:absolute;right:5px;top:5px;bottom:5px;width:24px;border:0;background:transparent;color:#26745f;cursor:pointer;font-size:20px}.culture-interest-input small{display:block;font-size:11px;line-height:1.7;color:#819087;margin-top:6px}.interest-options{max-height:290px;overflow-y:auto;overscroll-behavior:contain}.interest-options button{display:flex;justify-content:space-between;gap:12px;align-items:center;width:100%;min-height:40px;padding:9px 12px;border:0;background:white;font:inherit;text-align:left;line-height:1.5;color:#36564a;cursor:pointer}.interest-options button:hover,.interest-options button:focus-visible{background:#edf5f1}.interest-options button:disabled{background:#edf5f1;color:#26745f;cursor:default}@media(max-width:900px){.interest-control input{font-size:16px}.interest-options button{min-height:44px}}</style>
<style>.culture-interest-popper.el-popover{max-width:calc(100vw - 32px);padding:6px;border:1px solid #bed6cf;border-radius:10px;box-shadow:0 8px 24px #1f493522}</style>
