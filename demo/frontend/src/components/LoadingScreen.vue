<script setup>
import {computed} from 'vue'
import {locale} from '../i18n'
defineProps({error:Error})
const english=computed(()=>locale.value==='en')
function retry(){window.location.reload()}
</script>
<template>
 <section class="page-loading" role="status" aria-live="polite">
  <p class="page-loading-brand">{{english?'Shanghai Heritage':'沪上非遗'}}</p>
  <h1>{{error?(english?'This page could not be loaded':'页面未能加载'):(english?'Opening your journey…':'正在打开你的旅程…')}}</h1>
  <p>{{error?(english?'Check your connection and retry. Your page may have been updated.':'请检查网络后重试，页面也可能刚刚更新。'):(english?'Please wait while the page loads.':'正在加载页面，请稍候。')}}</p>
  <div v-if="error" class="page-loading-actions"><button type="button" @click="retry">{{english?'Reload page':'重新加载'}}</button><a href="/">{{english?'Back to home':'返回首页'}}</a></div>
 </section>
</template>
<style scoped>
.page-loading{min-height:65vh;display:flex;align-items:center;justify-content:center;flex-direction:column;padding:32px 24px;background:#f7f5ee;color:#204c3e;text-align:center}.page-loading-brand{font-size:13px;letter-spacing:2px}.page-loading h1{font-size:24px;line-height:1.5;margin:12px 0}.page-loading>p:last-of-type{font-size:14px;line-height:1.8;max-width:420px}.page-loading-actions{display:flex;align-items:center;gap:22px;margin-top:16px}.page-loading button{border:0;border-radius:4px;background:#204c3e;color:white;padding:13px 20px;font:inherit;cursor:pointer}.page-loading a{color:inherit;text-decoration:underline}
</style>
