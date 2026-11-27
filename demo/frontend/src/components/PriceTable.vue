<script setup>
import {priceConditions,priceScope} from '../pricePresentation'
import {t} from '../i18n'
defineProps({rooms:{type:Array,default:()=>[]}})
</script>
<template><el-table :data="rooms"><el-table-column prop="name"  :label="t('房型')" min-width="160"/><el-table-column  :label="t('价格')" min-width="170"><template #default="{row}"><strong>{{row.price}} {{row.currency}}</strong><p class="muted">{{priceScope(row.conditions)}}</p></template></el-table-column><el-table-column  :label="t('适用条件')" min-width="230"><template #default="{row}"><div class="prewrap">{{priceConditions(row.conditions)}}</div></template></el-table-column></el-table></template>
