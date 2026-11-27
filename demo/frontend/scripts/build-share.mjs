import {build} from 'vite'
import {fileURLToPath} from 'node:url'
import {mkdirSync,mkdtempSync,writeFileSync,existsSync,copyFileSync} from 'node:fs'
import path from 'node:path'
import {publishBuild} from './publish-build.mjs'

const root=fileURLToPath(new URL('../',import.meta.url))
const output=path.resolve(root,'../outputs/frontend-builds')
mkdirSync(output,{recursive:true})
// Build in a fresh directory. A failed build never changes the running release.
const stage=mkdtempSync(path.join(output,'release-'))
const dist=path.join(root,'dist')
if(existsSync(path.join(dist,'index.html')))copyFileSync(path.join(dist,'index.html'),path.join(output,path.basename(stage)+'-previous-index.snapshot'))
await build({root,build:{outDir:stage,emptyOutDir:false,manifest:true}})
const report=publishBuild(stage,dist)
writeFileSync(path.join(stage,'publication.json'),JSON.stringify({...report,publishedAt:new Date().toISOString()},null,2))
console.log('Published compiled frontend:',JSON.stringify(report))
