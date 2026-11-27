import assert from 'node:assert/strict'
import {citationSourceLabel,proposalSources} from '../src/citationPresentation.js'
assert.equal(citationSourceLabel({source_type:'local'}),'本地知识库')
assert.equal(citationSourceLabel({source_type:'web'}),'联网资料')
assert.equal(citationSourceLabel({title:'旧来源'}),'')
assert.equal(citationSourceLabel({title:'旧来源'},true),'资料来源')
const sources=[{id:'a',source_type:'web',url:'https://example.com'}]
assert.equal(proposalSources({citations:sources},sources),sources)
assert.equal(proposalSources({title:'旧方案'},sources),sources)
assert.deepEqual(proposalSources({citations:[]},sources),[])
assert.deepEqual(proposalSources('旧方案文本',sources),sources)
assert.deepEqual(proposalSources({title:'无来源方案'}),[])
assert.equal(proposalSources({citations:sources},sources).length,1)
console.log('Citation checks passed: local/web labels, legacy sources, one canonical list and legacy-only fallback.')
