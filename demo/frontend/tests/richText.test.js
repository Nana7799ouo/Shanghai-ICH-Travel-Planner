import assert from 'node:assert/strict'
import {JSDOM} from 'jsdom'
import {createRichTextRenderer} from '../src/richText.js'
const window=new JSDOM('').window
const render=createRichTextRenderer(window)
const output=render('## 标题\n\n**文化技艺**\n\n|场馆|安排|\n|---|---|\n|一|二|\n\n[可信来源](https://example.com/source)\n\n[攻击](javascript:alert%281%29)\n\n[数据](data:text/html,evil)\n\n<script>alert(1)</script><img src=x onerror=alert(1)><iframe src="https://evil.test"></iframe>\n\n![图](https://evil.test/tracker.png)')
const doc=new JSDOM(output).window.document
assert.equal(doc.querySelector('h2').textContent,'标题')
assert.equal(doc.querySelector('strong').textContent,'文化技艺')
assert.equal(doc.querySelectorAll('table tbody tr').length,1)
assert.equal(doc.querySelectorAll('script,img,iframe,svg,style').length,0)
const link=doc.querySelector('a[href]')
assert.equal(link.href,'https://example.com/source')
assert.equal(link.target,'_blank')
assert.equal(link.rel,'noopener noreferrer')
assert.equal(doc.querySelectorAll('a[href]').length,1)
for(const element of doc.querySelectorAll('*'))for(const attribute of element.attributes)assert(!attribute.name.startsWith('on'))
console.log('Rich text checks passed: Markdown headings/table, disabled raw HTML/images, blocked unsafe links, safe external links.')
