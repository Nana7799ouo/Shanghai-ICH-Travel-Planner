<script setup>
import {defineAsyncComponent,getCurrentInstance,watch} from 'vue'
import {locale} from './i18n'
import LoadingScreen from './components/LoadingScreen.vue'
const app=getCurrentInstance().appContext.app
const BusinessShell=defineAsyncComponent({
 loader:async()=>{
  const [{default:ElementPlus},{default:Shell}]=await Promise.all([
   import('element-plus'),import('./BusinessShell.vue'),
  ])
  app.use(ElementPlus)
  return Shell
 },
 loadingComponent:LoadingScreen,errorComponent:LoadingScreen,delay:150,timeout:45000,
})
watch(locale,value=>{
 document.documentElement.lang=value==='en'?'en':'zh-CN'
 document.title=value==='en'?'Shanghai Heritage · Cultural journeys':'沪上非遗 · 文化探索与旅行策划'
 document.querySelector('meta[name="description"]')?.setAttribute('content',value==='en'?'Discover Shanghai heritage venues, explore cultural stories, and plan a trip around your stay.':'发现上海非遗场馆，读懂文化故事，围绕住宿位置与个人兴趣规划旅程。')
},{immediate:true})
</script>
<template>
 <router-view v-if="$route.path==='/'"/>
 <BusinessShell v-else/>
</template>
<style>
body:has(.landing),body:has(.login-shell){min-width:0}
</style>
