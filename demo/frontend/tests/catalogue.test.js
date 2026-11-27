import assert from 'node:assert/strict'
import {JSDOM} from 'jsdom'
const dom=new JSDOM('<div id="app"></div>',{url:'http://127.0.0.1:5174'})
for(const name of ['window','document','Element','SVGElement','HTMLElement','localStorage','location'])globalThis[name]=dom.window[name]
const pending=[]
globalThis.fetch=(url)=>new Promise(resolve=>pending.push({url,resolve}))
const {createApp,h,nextTick}=await import('vue')
const {filterQuery,usePagedResources}=await import('../src/catalogue.js')
assert.deepEqual(filterQuery({keywords:'文化',page:1},'music'),{keywords:'文化',page:1,category:'music'})
assert.deepEqual(filterQuery({keywords:'文化',page:1},''),{keywords:'文化',page:1})
assert.equal(filterQuery({page:1},'dance').category,'dance')
let state
const app=createApp({setup(){state=usePagedResources('/venues');return ()=>h('div')}})
app.mount('#app')
const first=state.load(filterQuery({keywords:'文化',page:1},'music'))
const second=state.load(filterQuery({keywords:'文化',page:1},'dance'))
assert(pending[0].url.includes('category=music'))
assert(pending[1].url.includes('keywords='))
pending[1].resolve({ok:true,json:async()=>({data:{list:[{id:'dance-result'}],total:1}})})
await second
pending[0].resolve({ok:true,json:async()=>({data:{list:[{id:'stale-result'}],total:100}})})
await first
assert.equal(state.rows.value[0].id,'dance-result')
assert.equal(state.total.value,1)
assert.equal(state.busy.value,false)
const hotel=state.load({keywords:'锦江',district:'黄浦区',page:1})
assert.equal(new URL(pending[2].url,location.origin).searchParams.get('district'),'黄浦区')
pending[2].resolve({ok:false,status:503,json:async()=>({message:'分类资料暂不可用'})})
await hotel
assert.equal(state.error.value,'分类资料暂不可用')
assert.deepEqual(state.rows.value,[])
const removed=state.load({page:1})
app.unmount();await nextTick()
pending[3].resolve({ok:true,json:async()=>({data:{list:[{id:'removed'}],total:1}})})
await removed
assert.deepEqual(state.rows.value,[])
console.log('Catalogue checks passed: single category replacement/reset, combined filters, stale response isolation, genuine error and unmount protection.')
