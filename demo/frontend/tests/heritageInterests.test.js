import assert from 'node:assert/strict'
import {heritageCategories,combinedInterests,restoreInterests,uniqueCategoryIds} from '../src/heritageInterests.js'
import {dailyRequirements,restoreDays} from '../src/dailyPlanning.js'
import {setLocale} from '../src/i18n.js'
assert.equal(heritageCategories.length,10)
assert.deepEqual(uniqueCategoryIds(['crafts','music','crafts','bad']),['crafts','music'])
setLocale('zh')
const day={activity_date:'2026-11-11',interest_category_ids:['crafts','music','crafts'],interest:'茶艺、陶瓷'}
assert.deepEqual(combinedInterests(day),['传统技艺','传统音乐','茶艺','陶瓷'])
const payload=dailyRequirements({},[day]).days[0]
assert.deepEqual(payload.interest_category_ids,['crafts','music'])
assert.deepEqual(restoreInterests(payload),{interest_category_ids:['crafts','music'],interest:'茶艺、陶瓷'})
assert.deepEqual(restoreInterests({interests:['传统体育、游艺与杂技','茶艺']}),{interest_category_ids:['sports'],interest:'茶艺'})
assert.deepEqual(restoreDays({days:[payload]})[0].interest_category_ids,['crafts','music'])
setLocale('en')
assert.deepEqual(combinedInterests(day),['Traditional craftsmanship','Traditional music','茶艺','陶瓷'])
const sport={interest_category_ids:['sports'],interest:'Tea'}
assert.equal(combinedInterests(sport).length,2,'sports category punctuation must not split the selected category')
assert.equal(restoreInterests({interest_category_ids:['sports'],interests:combinedInterests(sport)}).interest,'Tea')
console.log('Heritage interests: ten unique bilingual categories, leading tags, custom text and multi-day restoration passed.')

const {plannerResultReply}=await import('../src/plannerPresentation.js')
const failed={result_code:'no_interest_match',requirements:{radius_km:5},reply:'中文旧提示'}
setLocale('en');assert.ok(plannerResultReply(failed).includes('within 5 km'));assert.ok(!/[\u4e00-\u9fff]/.test(plannerResultReply(failed)))
setLocale('zh');assert.ok(plannerResultReply(failed).includes('没有符合您文化兴趣的场馆'))

const {plannerStatusLabel}=await import('../src/plannerPresentation.js')
assert.equal(plannerStatusLabel({status:'unavailable',result_code:'guide_source_validation_failed'}),'场馆资料校验未通过')
assert.equal(plannerStatusLabel({status:'unavailable',result_code:'plan_validation_failed'}),'策划内容校验未通过')
assert.equal(plannerStatusLabel({status:'unavailable',result_code:'model_unavailable'}),'策划模型暂不可用')
