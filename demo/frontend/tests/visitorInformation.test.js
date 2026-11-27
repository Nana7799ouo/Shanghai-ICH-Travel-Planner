import assert from 'node:assert/strict'
import {createServer} from 'vite'
import {createSSRApp,h} from 'vue'
import {renderToString} from 'vue/server-renderer'
import {mandatoryCosts} from '../src/planAPresentation.js'
import {publicEvidence} from '../src/visitorInformation.js'
import {globalReferences} from '../src/tripDocumentPresentation.js'

const privateSource={id:'OPS',source_type:'local',scope:'venue_operations',url:'local://venue-operations/V',text:'成人98元',provenance:{visibility:'internal'}}
const visibleSource={id:'PUBLIC',url:'https://example.org',source_type:'web',text:'Culture'}
assert.deepEqual(publicEvidence([privateSource,visibleSource]),[visibleSource])
assert.deepEqual(globalReferences(['OPS','PUBLIC'],{evidence:[privateSource,visibleSource]}),[{id:'PUBLIC',index:1}])
const fee={mandatory:true,item_type:'venue',amount:98,currency:'CNY',unit:'person',status:'quoted',evidence_ids:['OPS']}
assert.equal(mandatoryCosts([fee],[privateSource]).length,1)
assert.equal(mandatoryCosts([{...fee,amount:null}],[privateSource]).length,0)
assert.equal(mandatoryCosts([fee],[{...privateSource,provenance:{}}]).length,0)

const server=await createServer({server:{middlewareMode:true},appType:'custom'})
try {
 const {default:Component}=await server.ssrLoadModule('/src/components/VenueVisitorInformation.vue')
 const {setLocale}=await server.ssrLoadModule('/src/i18n.js')
 const value={admission:{summary:'成人参考98元/人',summary_en:'Adult admission reference: CNY 98 per person.'},
   opening:{summary:'需要用户亲自联系场馆核查',summary_en:'You need to contact the venue yourself to verify this.'},
   activities:{summary:'活动待联系',summary_en:'Contact for activities.'}}
 for(const language of ['zh','en']){
  setLocale(language)
  const html=await renderToString(createSSRApp({render:()=>h(Component,{value})}))
  assert.ok(html.includes(language==='zh'?'成人参考98元/人':'CNY 98 per person'))
  assert.ok(html.includes(language==='zh'?'需要用户亲自联系场馆核查':'contact the venue yourself'))
  assert.ok(!html.includes('href='));assert.ok(!html.includes('local://'));assert.ok(!html.includes('.xlsx'))
 }
 console.log('Visitor information: bilingual facts, unknowns, internal-source hiding and grounded mandatory costs passed.')
} finally {await server.close()}
