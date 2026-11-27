import {existsSync,mkdirSync,readdirSync,readFileSync,renameSync,writeFileSync} from 'node:fs'
import path from 'node:path'
import {gzipSync} from 'node:zlib'

function filesIn(directory,prefix=''){
 return readdirSync(directory,{withFileTypes:true}).flatMap(entry=>{
  if(entry.isSymbolicLink())throw new Error('Build output must not contain symbolic links')
  const relative=path.join(prefix,entry.name)
  return entry.isDirectory()?filesIn(path.join(directory,entry.name),relative):[relative]
 })
}
function writeAtomic(destination,bytes){
 mkdirSync(path.dirname(destination),{recursive:true})
 const temp=destination+'.publishing-'+process.pid
 writeFileSync(temp,bytes)
 renameSync(temp,destination)
}
// Add immutable assets first; switch HTML last. Never remove old hashed assets.
export function publishBuild(stage,dist){
 const index=path.join(stage,'index.html')
 if(!existsSync(index))throw new Error('Staged index.html is missing; live release unchanged')
 const html=readFileSync(index,'utf8')
 for(const match of html.matchAll(/(?:src|href)="(\/assets\/[^"?#]+)"/g)){
  const file=path.resolve(stage,'.'+match[1])
  if(!file.startsWith(path.resolve(stage)+path.sep)||!existsSync(file))throw new Error('Staged entry asset is missing: '+match[1])
 }
 const files=filesIn(stage).filter(file=>file!=='index.html'&&file!=='index.html.gz')
 let rawBytes=0,gzipBytes=0
 for(const relative of files){
  const source=path.join(stage,relative),destination=path.join(dist,relative),bytes=readFileSync(source)
  writeAtomic(destination,bytes)
  if(/\.(?:js|css|svg|json)$/.test(relative)&&bytes.length>=1024){
   const compressed=gzipSync(bytes,{level:6})
   writeAtomic(destination+'.gz',compressed)
   rawBytes+=bytes.length;gzipBytes+=compressed.length
  }
 }
 // Existing tabs can still request a previous release: compress those retained chunks too.
 const assets=path.join(dist,'assets')
 if(existsSync(assets))for(const relative of filesIn(assets)){
  const file=path.join(assets,relative)
  if(/\.(?:js|css|svg|json)$/.test(relative)&&!existsSync(file+'.gz')){
   const bytes=readFileSync(file)
   if(bytes.length>=1024)writeAtomic(file+'.gz',gzipSync(bytes,{level:6}))
  }
 }
 // HTML remains small and uncompressed so its single atomic replacement is the commit point.
 writeAtomic(path.join(dist,'index.html'),Buffer.from(html))
 return {files:files.length,compressibleBytes:rawBytes,gzipBytes,retainsPreviousAssets:true}
}
