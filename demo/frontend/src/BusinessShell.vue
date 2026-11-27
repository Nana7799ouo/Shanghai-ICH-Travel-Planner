<script setup>
import {computed,ref,watch} from 'vue'
import {useRoute,useRouter} from 'vue-router'
import {auth,logout} from './api'
import {resetAnalyticsVisit} from './analytics.js'
import {locale,t} from './i18n'
import LanguageSwitcher from './components/LanguageSwitcher.vue'
import AppIcon from './components/AppIcon.vue'
import 'element-plus/dist/index.css'
import zhCn from 'element-plus/es/locale/lang/zh-cn'
import en from 'element-plus/es/locale/lang/en'
import dayjs from 'dayjs'
import 'dayjs/locale/zh-cn'
import 'dayjs/locale/en'
const router=useRouter(),route=useRoute(),menuOpen=ref(false),elementLocale=computed(()=>locale.value==='en'?en:zhCn)
const links=[
 {path:'/experiences',label:'上海主题体验',short:'专题',icon:'experiences'},
 {path:'/venues',label:'非遗场馆',short:'场馆',icon:'venues'},
 {path:'/hotels',label:'酒店与地图',short:'酒店',icon:'hotels'},
 {path:'/guide',label:'非遗文化向导',short:'向导',icon:'guide'},
 {path:'/quick-trip',label:'轻量策划助手',short:'轻量',icon:'quick'},
 {path:'/planner',label:'定制旅行方案',short:'策划',icon:'planner'},
 {path:'/plans',label:'我的策划书',short:'策划书',icon:'plans'},
]
const adminLinks=[{path:'/admin/hotels',label:'酒店管理'},{path:'/admin/venues',label:'场馆管理'},{path:'/admin/plans',label:'全部策划书'},{path:'/admin/service-assistance',label:'用户非遗服务协助'},{path:'/admin/users',label:'用户管理'}]
watch(locale,value=>dayjs.locale(value==='en'?'en':'zh-cn'),{immediate:true})
watch(()=>route.fullPath,()=>{menuOpen.value=false})
function exit(){menuOpen.value=false;logout();resetAnalyticsVisit();router.push('/login')}
</script>
<template>
<el-config-provider :locale="elementLocale">
  <div v-if="$route.path==='/login'" class="login-shell"><router-view/><LanguageSwitcher/></div>
  <div v-else class="app-layout">
    <a href="#page-content" class="skip-link">{{t('跳到正文')}}</a>
    <header class="app-header">
      <router-link class="brand" to="/venues"><span class="seal">沪</span><span>{{t('沪上非遗')}}<small>{{t('文化探索与旅行策划')}}</small></span></router-link>
      <div class="account"><LanguageSwitcher/><div v-if="auth.token" class="desktop-account"><el-avatar :size="32">{{auth.user?.name?.slice(0,1)}}</el-avatar><router-link to="/profile">{{auth.user?.name||auth.user?.username}}</router-link><el-button text @click="exit">{{t('退出')}}</el-button></div><router-link v-else :to="{path:'/login',query:{redirect:route.fullPath}}">{{t('登录')}}</router-link><button class="mobile-menu-button" type="button" :aria-label="t('打开个人与管理菜单')" :aria-expanded="menuOpen" @click="menuOpen=true"><AppIcon name="menu"/></button></div>
    </header>
    <div class="shell">
      <aside class="desktop-sidebar"><nav :aria-label="t('主导航')"><p class="nav-label">{{t('探索上海')}}</p><router-link v-for="link in links" :key="link.path" :to="link.path">{{t(link.label)}}</router-link><template v-if="auth.user?.role==='admin'"><p class="nav-label">{{t('管理工作台')}}</p><router-link v-for="link in adminLinks" :key="link.path" :to="link.path">{{t(link.label)}}</router-link></template></nav><p class="aside-note">{{t('从有据可查的文化信息')}}<br>{{t('走向属于你的城市体验')}}</p></aside>
      <main id="page-content" tabindex="-1"><router-view :key="$route.path"/></main>
    </div>
    <nav class="mobile-bottom-nav" :aria-label="t('主导航')"><router-link v-for="link in links" :key="link.path" :to="link.path" :aria-label="t(link.label)"><AppIcon :name="link.icon"/><span>{{t(link.short)}}</span></router-link></nav>
    <el-drawer v-model="menuOpen" :title="t('个人与管理')" size="min(88vw, 360px)" class="mobile-menu" append-to-body>
      <p v-if="auth.user" class="menu-user">{{auth.user.name||auth.user.username}}</p><nav><router-link v-if="auth.token" to="/profile" @click="menuOpen=false">{{t('个人中心')}} <span>↗</span></router-link><router-link v-else :to="{path:'/login',query:{redirect:route.fullPath}}">{{t('登录')}} <span>→</span></router-link><template v-if="auth.user?.role==='admin'"><p class="nav-label">{{t('管理工作台')}}</p><router-link v-for="link in adminLinks" :key="link.path" :to="link.path" @click="menuOpen=false">{{t(link.label)}} <span>→</span></router-link></template></nav><el-button v-if="auth.token" class="sign-out" plain @click="exit">{{t('退出')}}</el-button>
    </el-drawer>
  </div>
</el-config-provider>
</template>
<style scoped>
:global(body:has(.landing)),:global(body:has(.login-shell)){min-width:0}
.login-shell{min-height:100vh;position:relative}.login-shell :deep(.language-switcher){position:absolute;z-index:10;right:22px;top:20px}.desktop-account{display:flex;align-items:center;gap:12px}.mobile-menu-button,.mobile-bottom-nav{display:none}.skip-link{position:fixed;top:-100px;left:12px;background:white;padding:12px;z-index:4000}.skip-link:focus{top:8px}.desktop-sidebar nav>a{display:block;color:#596c63;padding:13px 17px;border-radius:7px;margin-bottom:5px;font-size:14px}.desktop-sidebar nav>a.router-link-active{background:#eaf2ec;color:#21684e;font-weight:600}.menu-user{font:22px Georgia,serif;margin:0 0 25px}.mobile-menu nav>a{display:flex;justify-content:space-between;align-items:center;min-height:50px;padding:12px 0;border-bottom:1px solid #ecf0eb}.mobile-menu .nav-label{display:block;padding:0;margin-top:30px}.sign-out{margin-top:32px;width:100%}
@media(max-width:900px){.app-header{position:sticky;top:0;z-index:100;height:68px;padding:0 18px;background:#fffefbf5;backdrop-filter:blur(12px)}.desktop-sidebar,.desktop-account{display:none}.mobile-menu-button{display:grid;place-items:center;border:1px solid #e3e8e0;background:transparent;color:#36564a;border-radius:50%;width:42px;height:42px;cursor:pointer}.account{gap:8px}.brand{gap:9px;font-size:18px}.brand .seal{width:33px;height:37px}.brand small{font-size:9px;letter-spacing:1px;max-width:175px}.mobile-bottom-nav{display:grid;grid-auto-flow:column;grid-auto-columns:minmax(0,1fr);position:fixed;bottom:0;left:0;right:0;z-index:100;border-top:1px solid #e0e7df;background:#fffefbf5;backdrop-filter:blur(16px);padding:7px 4px calc(7px + env(safe-area-inset-bottom))}.mobile-bottom-nav a{display:flex;align-items:center;justify-content:center;flex-direction:column;gap:5px;min-height:52px;min-width:0;color:#829087;font-size:10px;line-height:1.3;text-align:center;overflow-wrap:anywhere;padding:3px 1px;border-radius:10px}.mobile-bottom-nav .router-link-active{color:#23674f;background:#edf3ed}.login-shell :deep(.language-switcher){right:18px;top:18px}}
@media(max-width:370px){.brand small{display:none}.brand{font-size:16px}.app-header{padding:0 12px}}
@media(max-width:800px){.login-shell :deep(.language-switcher button){color:#d3dfd3}.login-shell :deep(.language-switcher .active){color:#fff}.login-shell :deep(.language-switcher button:focus-visible){outline-color:#fff}}
</style>
