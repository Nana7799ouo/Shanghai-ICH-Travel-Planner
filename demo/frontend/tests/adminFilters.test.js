import assert from 'node:assert/strict'
import {adminQuery,resetAdminFilters,planCreatedTime} from '../src/adminFilters.js'
const params={page:3,page_size:12,keywords:'文化',district:'黄浦区',category:'music',date_range:['2026-10-25','2026-10-25']}
assert.deepEqual(adminQuery('hotels',params),{page:3,page_size:12,keywords:'文化',district:'黄浦区'})
assert.deepEqual(adminQuery('venues',params),{page:3,page_size:12,keywords:'文化',district:'黄浦区',category:'music'})
assert.deepEqual(adminQuery('plans',params),{page:3,page_size:12,start_date:'2026-10-25',end_date:'2026-10-25'})
resetAdminFilters(params)
assert.deepEqual(params,{page:1,page_size:12,keywords:'',district:'',category:'',date_range:[]})
assert.deepEqual(adminQuery('plans',params),{page:1,page_size:12})
assert.deepEqual(adminQuery('users',params),{page:1,page_size:12,keywords:''})
assert.equal(planCreatedTime('2026-10-24T18:23:45Z'),'2026-10-25 02:23:45')
assert.equal(planCreatedTime('2026-10-25T02:23:45+08:00'),'2026-10-25 02:23:45')
assert.equal(planCreatedTime(null),'历史记录未记录')
assert.equal(planCreatedTime(''),'历史记录未记录')
assert.equal(planCreatedTime('2026-10-25T02:23:45'),'时间格式不可用')
console.log('Admin filter checks passed: combined filters, route reset, date range clear/single day, Beijing time and legacy NULL.')
