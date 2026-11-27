import assert from 'node:assert/strict'
import {mkdtempSync,mkdirSync,readFileSync,writeFileSync,existsSync} from 'node:fs'
import path from 'node:path'
import {gunzipSync} from 'node:zlib'
import {fileURLToPath} from 'node:url'
import {publishBuild} from '../scripts/publish-build.mjs'

// Keep fixtures under the app's ignored outputs; no recursive deletion is needed.
const base=fileURLToPath(new URL('../../outputs/publish-build-tests/',import.meta.url))
mkdirSync(base,{recursive:true})
const root=mkdtempSync(path.join(base,'run-')),stage=path.join(root,'stage'),dist=path.join(root,'dist')
mkdirSync(path.join(stage,'assets'),{recursive:true})
mkdirSync(path.join(dist,'assets'),{recursive:true})
writeFileSync(path.join(dist,'index.html'),'old release')
writeFileSync(path.join(dist,'assets/old-12345678.js'),'old chunk')
const oldLarge='export const previous=true;\n'.repeat(100)
writeFileSync(path.join(dist,'assets/retained-12345678.js'),oldLarge)
writeFileSync(path.join(stage,'index.html'),'<script src="/assets/new-12345678.js"></script>')
assert.throws(()=>publishBuild(stage,dist),/missing/)
assert.equal(readFileSync(path.join(dist,'index.html'),'utf8'),'old release')
const content='export const message="heritage";\n'.repeat(100)
writeFileSync(path.join(stage,'assets/new-12345678.js'),content)
publishBuild(stage,dist)
assert.equal(readFileSync(path.join(dist,'assets/old-12345678.js'),'utf8'),'old chunk')
assert.equal(readFileSync(path.join(dist,'assets/new-12345678.js'),'utf8'),content)
assert.equal(gunzipSync(readFileSync(path.join(dist,'assets/new-12345678.js.gz'))).toString(),content)
assert.equal(gunzipSync(readFileSync(path.join(dist,'assets/retained-12345678.js.gz'))).toString(),oldLarge)
assert.match(readFileSync(path.join(dist,'index.html'),'utf8'),/new-12345678/)
assert.equal(existsSync(path.join(dist,'index.html.gz')),false)
console.log('Publication: failed staging leaves live release intact, old chunks retained, new chunks gzip correctly.')
