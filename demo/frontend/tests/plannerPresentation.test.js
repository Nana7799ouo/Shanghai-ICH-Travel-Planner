import assert from 'node:assert/strict'
import {plannerPayload,interestText,plannerStatusLabel} from '../src/plannerPresentation.js'
const requirements={adults:2,hotel_id:'h1'}
assert.deepEqual(plannerPayload('message','改成3人',requirements,'剪纸'),{message:'改成3人'})
assert.deepEqual(plannerPayload('form','改成3人',requirements,'剪纸、竹编'),{message:'',requirements:{adults:2,hotel_id:'h1',interests:['剪纸','竹编']}})
assert.equal(interestText('剪纸'),'剪纸')
assert.equal(interestText(['剪纸','竹编']),'剪纸、竹编')
assert.equal(interestText(null),'')
console.log('Planner payload checks passed.')

for(const [code,label] of Object.entries({no_venues_in_radius:'当前范围无场馆',no_interest_match:'无匹配场馆',evidence_not_obtained:'场馆资料不足',retrieval_failed:'检索暂不可用'})){
 assert.equal(plannerStatusLabel({status:'insufficient_evidence',result_code:code}),label)
 assert.equal(plannerStatusLabel({status:'insufficient_evidence',retrieval_diagnostics:{reason:code}}),label)
}
assert.equal(plannerStatusLabel({result_code:'no_interest_match',retrieval_diagnostics:{reason:'retrieval_failed'}}),'无匹配场馆')
assert.equal(plannerStatusLabel({status:'insufficient_evidence'}),'资料不足')
assert.equal(plannerStatusLabel({status:'awaiting_confirmation'}),'等待你确认')
assert.equal(plannerStatusLabel({status:'unknown',result_code:'unknown'}),'处理中')
const {setLocale,t}=await import('../src/i18n.js')
setLocale('en')
assert.equal(t(plannerStatusLabel({result_code:'no_interest_match'})),'No matching venues')
setLocale('zh')
assert.equal(t(plannerStatusLabel({result_code:'no_interest_match'})),'无匹配场馆')

