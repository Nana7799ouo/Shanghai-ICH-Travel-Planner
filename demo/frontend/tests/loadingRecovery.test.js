import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {JSDOM} from 'jsdom'

const html=readFileSync(new URL('../index.html',import.meta.url),'utf8')
const guard=readFileSync(new URL('../src/loadingGuard.js',import.meta.url),'utf8')
for(const language of ['zh','en']){
 const dom=new JSDOM(html,{url:'https://example.test/planner?from=poster',runScripts:'outside-only'})
 const {window}=dom
 window.localStorage.setItem('ent205_locale',language)
 let slow
 window.setTimeout=callback=>{slow=callback;return 1}
 window.clearTimeout=()=>{}
 window.eval(guard)
 window.dispatchEvent(new window.Event('DOMContentLoaded'))
 const panel=window.document.getElementById('page-load-status')
 assert.equal(panel.hidden,false)
 slow()
 assert.equal(window.document.getElementById('page-load-actions').hidden,false)
 assert.match(window.document.getElementById('page-load-detail').textContent,language==='en'?/longer/:/加载比平时慢/)
 window.__ent205Loading.ready()
 assert.equal(panel.hidden,true)
 // A failed lazy route must expose recovery without silently reloading or erasing the app.
 window.document.getElementById('app').textContent='unsaved form stays mounted'
 const event=new window.Event('vite:preloadError',{cancelable:true})
 window.dispatchEvent(event)
 assert.equal(event.defaultPrevented,true)
 assert.equal(panel.hidden,false)
 assert.equal(window.document.getElementById('app').textContent,'unsaved form stays mounted')
 assert.equal(window.location.href,'https://example.test/planner?from=poster')
 assert.equal(window.document.getElementById('page-load-retry').textContent,language==='en'?'Reload page':'重新加载')
 dom.window.close()
}
const dom=new JSDOM(html,{url:'https://example.test/',runScripts:'outside-only'})
dom.window.eval(guard)
dom.window.__ent205Loading.ready()
const script=dom.window.document.createElement('script')
script.src='/assets/missing-main.js'
dom.window.document.body.append(script)
script.dispatchEvent(new dom.window.Event('error'))
assert.equal(dom.window.document.getElementById('page-load-status').hidden,false)
dom.window.close()
console.log('Loading recovery: slow startup, missing entry, stale route and bilingual manual retry passed.')
