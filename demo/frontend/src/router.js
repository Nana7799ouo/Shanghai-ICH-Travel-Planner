import {createRouter,createWebHistory} from 'vue-router'
import {auth,api} from './api'
const Login=()=>import('./views/Login.vue')
const Landing=()=>import('./views/Landing.vue')
const Hotels=()=>import('./views/Hotels.vue')
const VenueCatalogue=()=>import('./views/VenueCatalogue.vue')
const Guide=()=>import('./views/Guide.vue')
const Planner=()=>import('./views/Planner.vue')
const QuickTrip=()=>import('./views/QuickTrip.vue')
const Experiences=()=>import('./views/Experiences.vue')
const Profile=()=>import('./views/Profile.vue')
const Plans=()=>import('./views/Plans.vue')
const Admin=()=>import('./views/Admin.vue')
const AdminAssistance=()=>import('./views/AdminAssistance.vue')
export const router=createRouter({history:createWebHistory(),scrollBehavior(to,from,saved){return saved||(to.path==='/hotels'&&to.path===from.path?false:{top:0})},routes:[{path:'/',component:Landing,meta:{public:true}},{path:'/login',component:Login,meta:{public:true}},{path:'/hotels',component:Hotels},{path:'/venues',component:VenueCatalogue},{path:'/guide',component:Guide},{path:'/planner',component:Planner},{path:'/quick-trip',component:QuickTrip,meta:{public:true}},{path:'/experiences',component:Experiences,meta:{public:true}},{path:'/plans',component:Plans},{path:'/profile',component:Profile},{path:'/admin/service-assistance',component:AdminAssistance,meta:{admin:true}},{path:'/admin/:kind(hotels|venues|plans|users)',component:Admin,meta:{admin:true}},{path:'/:pathMatch(.*)*',redirect:'/venues'}]})
router.beforeEach(async to=>{
 if(to.meta.public&&to.path!=='/quick-trip')return true
 if(!auth.token)return to.meta.public||{path:'/login',query:{redirect:to.fullPath}}
 if(!auth.user){
  try{auth.user=await api('/auth/me')}
  catch{return to.meta.public||{path:'/login',query:{redirect:to.fullPath}}}
 }
 if(to.meta.admin&&auth.user.role!=='admin')return '/venues'
 return true
})
window.addEventListener('auth-expired',()=>{if(!router.currentRoute.value.meta.public)router.push({path:'/login',query:{redirect:router.currentRoute.value.fullPath}})})
