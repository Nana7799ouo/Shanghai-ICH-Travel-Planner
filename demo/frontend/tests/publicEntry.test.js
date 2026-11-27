import assert from 'node:assert/strict'
import {JSDOM} from 'jsdom'
import {createServer} from 'vite'
const dom=new JSDOM('<div id="app"></div>',{url:'http://localhost/'})
dom.window.scrollTo=()=>{}
for(const name of ['window','document','Element','SVGElement','HTMLElement','localStorage','location','history']) globalThis[name]=dom.window[name]
let calls=0
globalThis.fetch=async()=>{calls++;throw new Error('Public pages must not request authenticated data')}
const server=await createServer({server:{middlewareMode:true},appType:'custom'})
try {
  const {router}=await server.ssrLoadModule('/src/router.js')
  const {auth}=await server.ssrLoadModule('/src/api.js')
  await router.push('/')
  assert.equal(router.currentRoute.value.path,'/')
  await router.push('/login')
  assert.equal(router.currentRoute.value.path,'/login')
  assert.equal(calls,0)
  await router.push('/planner?from=promo')
  assert.equal(router.currentRoute.value.path,'/login')
  assert.equal(router.currentRoute.value.query.redirect,'/planner?from=promo')
  await router.push('/admin/users')
  assert.equal(router.currentRoute.value.path,'/login')
  auth.token='test-only-token';auth.user={role:'user',name:'Test'}
  await router.push('/planner')
  assert.equal(router.currentRoute.value.path,'/planner')
  await router.push('/admin/users')
  assert.equal(router.currentRoute.value.path,'/venues')
  await router.push('/')
  assert.equal(router.currentRoute.value.path,'/')
  auth.token='';auth.user=null
  window.dispatchEvent(new dom.window.Event('auth-expired'))
  await new Promise(resolve=>setTimeout(resolve,0))
  assert.equal(router.currentRoute.value.path,'/')
  router.options.history.destroy()
  console.log('Actual router checks passed: anonymous home/login, preserved destination, protected planner/admin, public home after expiry.')
} finally {await server.close();dom.window.close()}
