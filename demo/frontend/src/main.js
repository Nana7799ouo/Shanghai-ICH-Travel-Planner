import {createApp} from 'vue'
import './style.css'
import './mobile.css'
import './desktop.css'
import App from './App.vue'
import {router} from './router'
import {pageFor,startAnalytics,track} from './analytics.js'
const app=createApp(App)
router.onError(()=>window.__ent205Loading?.fail())
startAnalytics()
router.afterEach((to,from,failure)=>{
 if(failure||to.path===from.path&&from.matched.length) return
 const page=pageFor(to.path)
 const target=page==='login'&&to.query.redirect ? pageFor(to.query.redirect) : undefined
 track('page_view',page,{target:['planner','guide','hotels','venues','plans','profile'].includes(target)?target:undefined})
})
app.use(router)
// Keep the static screen until the initial route is ready.
router.isReady().then(()=>{
 app.mount('#app')
 window.__ent205Loading?.ready()
}).catch(error=>{
 window.__ent205Loading?.fail()
 console.error('Page startup failed',error)
})
