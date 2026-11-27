<script setup>
import {reactive,ref} from 'vue'
import {useRoute,useRouter} from 'vue-router'
import {api,auth} from '../api'
import {t} from '../i18n'
import {validateAuthForm,loginDestination,authErrorKey} from '../authEntry'
import {beginOperation,errorOutcome,operationHeaders,track} from '../analytics.js'
const router=useRouter(),route=useRoute(),register=ref(false),busy=ref(false),error=ref(''),form=reactive({username:'',password:'',name:'',phone:'',email:''})
function toggleMode(){
 register.value=!register.value
 error.value=''
 track('auth_mode_changed','login',{outcome:register.value?'register':'login'})
}
async function submit(){
 if(busy.value)return
 const operation=beginOperation('auth_submitted','login',{outcome:register.value?'register':'login'})
 error.value=validateAuthForm(form,register.value)
 if(error.value){
  track('auth_client_result','login',{outcome:'validation'},operation)
  return
 }
 busy.value=true
 try{
  if(register.value)await api('/auth/register','POST',form,operationHeaders(operation))
  const data=await api('/auth/login','POST',{username:form.username,password:form.password},operationHeaders(operation))
  auth.token=data.token
  auth.user=data.user
  localStorage.setItem('ent205_token',data.token)
  await router.replace(loginDestination(route.query.redirect))
 }catch(e){
  error.value=authErrorKey(e.message)
  track('auth_client_result','login',{outcome:errorOutcome(e)},operation)
 }finally{busy.value=false}
}
</script>
<template><div class="login"><section class="story"><router-link class="back-home" to="/">← {{t('返回产品首页')}}</router-link><div class="eyebrow">SHANGHAI · LIVING HERITAGE</div><h1>{{t('走近一门技艺，')}}<br>{{t('读懂一座城市。')}}</h1><p>{{t('以非遗场馆为起点，连接文化、住宿与旅行灵感。')}}</p><div class="rings">沪<span>{{t('非遗文化 · 城市漫游')}}</span></div><small>{{t('开放地点信息 · 有来源的文化知识 · 可调整的旅行方案')}}</small></section><section class="login-form"><div><span class="muted">{{t('沪上非遗 / 旅行策划')}}</span><h2>{{register?t('创建你的账号'):t('欢迎回来')}}</h2><p class="intro">{{register?t('注册后即可探索场馆并保存旅行策划。'):t('登录，开始你的文化探索。')}}</p><el-form label-position="top" novalidate :disabled="busy" @submit.prevent="submit"><el-form-item :label="t('账号')" required><el-input v-model="form.username" :aria-label="t('账号')" autocomplete="username" :maxlength="50"/></el-form-item><el-form-item :label="register?t('密码（至少 8 位）'):t('密码')" required><el-input v-model="form.password" :aria-label="t('密码')" :maxlength="128" type="password" show-password :autocomplete="register?'new-password':'current-password'"/></el-form-item><template v-if="register"><el-form-item :label="t('名称')" required><el-input v-model="form.name" :aria-label="t('名称')" autocomplete="name" :maxlength="100"/></el-form-item><el-form-item :label="t('手机号')" required><el-input v-model="form.phone" :aria-label="t('手机号')" autocomplete="tel" :maxlength="24" type="tel"/></el-form-item><el-form-item :label="t('邮箱')"><el-input v-model="form.email" :aria-label="t('邮箱')" autocomplete="email" :maxlength="254" type="email"/></el-form-item></template><el-alert v-if="error" :title="t(error)" type="error" :closable="false" class="error"/><el-button type="primary" size="large" native-type="submit" :loading="busy" style="width:100%">{{register?t('注册并登录'):t('登录')}}</el-button><el-button link :disabled="busy" @click="toggleMode" style="margin-top:20px">{{register?t('已有账号？去登录'):t('还没有账号？创建账号')}}</el-button></el-form></div></section></div></template>
<style scoped>.back-home{position:absolute;top:28px;left:5.3%;font-size:12px;line-height:1.5;color:#e3ebdb;padding:6px 0}.back-home:focus-visible{outline:2px solid #fff;outline-offset:5px}.story{position:relative}.story .eyebrow{margin-top:20px}.login-form>div{max-width:100%}.login-form .intro{line-height:1.8}@media(max-width:800px){.back-home{top:24px;left:24px;font-size:11px}.story .eyebrow{margin-top:0}.story h1{overflow-wrap:anywhere}.rings span{letter-spacing:1px}}.login{min-height:var(--app-viewport-height, 100vh);display:grid;grid-template-columns:53% 47%;background:white}.story{background:#244a3d;color:#f5f2e6;padding:65px 10%;display:flex;flex-direction:column;justify-content:center;overflow:hidden}.eyebrow{font-size:11px;letter-spacing:3px;color:#c0cead}.story h1{font-family:serif;font-size:44px;line-height:1.6;margin-top:35px}.story p{font-size:14px;color:#becdc2;line-height:1.9}.rings{width:250px;height:250px;border:1px solid #839977;border-radius:50%;display:flex;align-items:center;justify-content:center;flex-direction:column;font-family:serif;font-size:90px;margin:40px 0}.rings span{font-size:12px;letter-spacing:4px;margin-top:12px}.story small{font-size:10px;color:#a8bbac}.login-form{display:flex;align-items:center;justify-content:center;padding:40px}.login-form>div{width:350px}.login-form h2{font-size:27px;margin-top:25px}@media(max-width:800px){.login{grid-template-columns:1fr}.story{padding:35px}.story h1{font-size:28px}.rings,.story small{display:none}.login-form{padding:35px 25px}}
@media(max-width:800px){.login{display:block;min-height:100dvh;background:#fffefb}.story{padding:72px 24px 28px;background:#244a3d}.eyebrow{font-size:9px;letter-spacing:2px}.story h1{font-size:30px;line-height:1.5;margin:20px 0 12px}.story p{font-size:12px;max-width:360px;margin-bottom:0}.login-form{padding:24px 24px calc(36px + env(safe-area-inset-bottom))}.login-form>div{width:100%;max-width:440px}.login-form h2{font-size:25px;margin:14px 0 8px}.login-form .muted{display:none}} </style>
