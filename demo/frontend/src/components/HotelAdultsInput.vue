<script setup>
import {t} from '../i18n'

const adults=defineModel({type:Number})
</script>

<template>
  <el-input-number v-model="adults" class="hotel-adults" :min="1" :max="8" :step-strictly="true"
    :aria-label="t('同行成人总人数')"/>
</template>

<style scoped>
.hotel-adults{
  --step-size:34px;
  width:100%;
  font-variant-numeric:tabular-nums;
}
.hotel-adults :deep(.el-input__wrapper){padding-inline:calc(var(--step-size) + 2px);border-radius:8px}
.hotel-adults :deep(:is(.el-input-number__decrease,.el-input-number__increase)){
  width:var(--step-size);
  border:0;
  background:#edf4ee;
  color:#26745f;
  font-size:16px;
}
.hotel-adults :deep(.el-input-number__decrease){border-radius:7px 0 0 7px}
.hotel-adults :deep(.el-input-number__increase){border-radius:0 7px 7px 0}
.hotel-adults :deep(:is(.el-input-number__decrease,.el-input-number__increase):not(.is-disabled):hover){background:#e1ede4}
.hotel-adults :deep(:is(.el-input-number__decrease,.el-input-number__increase).is-disabled){color:#a4b1a9;background:#f4f6f3}
@media(max-width:900px){
  .hotel-adults{--step-size:44px;height:46px;line-height:44px}
  .hotel-adults :deep(.el-input__wrapper){min-height:46px}
}
</style>
