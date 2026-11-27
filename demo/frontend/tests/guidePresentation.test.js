import assert from 'node:assert/strict'
import {sourceLabel,sourceExcerpt,retrievalNotice,mapGuideCitations,createGuideRequestGate} from '../src/guidePresentation.js'
assert.equal(sourceLabel('local'),'本地知识库')
assert.equal(sourceLabel('web'),'联网资料')
assert.equal(sourceLabel(undefined),'资料来源')
assert.equal(retrievalNotice({status:'answered',retrieval:{local:'ok',web:'unavailable',searched:false}}),'联网资料暂未取得，本次依据本地资料。')
assert.equal(retrievalNotice({status:'answered',retrieval:{local:'unavailable',web:'ok',searched:true}}),'本地资料暂未取得，本次依据联网资料。')
assert.equal(retrievalNotice({status:'unavailable',retrieval:{local:'ok',web:'empty'}}),'')
assert.equal(retrievalNotice({status:'answered',retrieval:{local:'ok',web:'ok',searched:false}}),'')
assert.equal(mapGuideCitations('事实[web-9]，背景[local-A]，未知[x]。',[{id:'local-A'},{id:'web-9'}]),'事实[2]，背景[1]，未知[x]。')
assert.equal(mapGuideCitations('[web-9](https://example.com)',[{id:'web-9'}]),'[web-9](https://example.com)')
assert.equal(sourceExcerpt('简短资料'),'简短资料')
assert.equal(Array.from(sourceExcerpt('文'.repeat(10000))).length,151)
assert.equal(sourceExcerpt('😀'.repeat(151)),'😀'.repeat(150)+'…')
const gate=createGuideRequestGate();let visible=null
const old=gate.begin()
let finishOld
const response=new Promise(resolve=>finishOld=resolve).then(answer=>{if(gate.current(old))visible=answer})
gate.invalidate()
const current=gate.begin();assert(!gate.current(old));assert(gate.current(current))
visible='新馆回答';finishOld('旧馆回答');await response
assert.equal(visible,'新馆回答')
gate.dispose();assert(!gate.current(current));assert(!gate.current(gate.begin()))
console.log('Guide checks passed: source labels, honest downgrade, citation mapping, compact Unicode excerpt, stale response and unmount protection.')
