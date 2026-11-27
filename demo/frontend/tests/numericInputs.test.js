import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {parse} from '@vue/compiler-sfc'
import {JSDOM} from 'jsdom'
const source=readFileSync(new URL('../src/views/Planner.vue',import.meta.url),'utf8')
const {descriptor}=parse(source)
const document=new JSDOM(descriptor.template.content).window.document
const radius=document.querySelector('[v-model\\.number="day.radius_km"]')
assert(radius,'Radius uses a numeric model')
const input=document.createElement('input')
for(const attr of ['type','min','max','step'])input.setAttribute(attr,radius.getAttribute(attr))
for(const value of ['0.1','5','30','5.25','100']){input.value=value;assert(input.checkValidity(),`${value} must be accepted`)}
for(const value of ['0','100.1']){input.value=value;assert(!input.checkValidity(),`${value} must be outside the range`)}
assert.equal(document.querySelector('[v-model="requirements.duration_minutes"]'),null,'Duration input is replaced by daily start and return times')
assert.ok(document.querySelector('[v-model="day.start_time"]'))
assert.ok(document.querySelector('[v-model="day.return_time"]'))
console.log('Numeric validity checks passed: daily radius decimal bounds and start/return inputs.')
