import test from 'node:test'
import assert from 'node:assert/strict'
import {dispatch} from '../demo/tools/deepseek-public.mjs'
import {run} from '../demo/tools/deepseek-stream-bridge.mjs'
const request={jsonrpc:'2.0',id:1,method:'tools/call',params:{name:'deepseek_chat',arguments:{system:'Use evidence',prompt:'Question',max_tokens:20}}}
test('missing credentials fail explicitly',async()=>{const saved=process.env.DEEPSEEK_API_KEY;delete process.env.DEEPSEEK_API_KEY;try{await assert.rejects(dispatch(request),/Configure/)}finally{if(saved!==undefined)process.env.DEEPSEEK_API_KEY=saved}})
test('synchronous adapter preserves provider answer and completion',async()=>{
 process.env.DEEPSEEK_API_KEY='local-test-placeholder'
 const result=await dispatch(request,{fetcher:async(url,init)=>{
  assert.equal(url,'https://api.deepseek.com/chat/completions');assert.equal(JSON.parse(init.body).messages[1].content,'Question')
  return new Response(JSON.stringify({choices:[{message:{content:'Evidence answer'},finish_reason:'stop'}]}))
 }})
 assert.equal(JSON.parse(result.content[0].text).message.content,'Evidence answer')
})
test('stream adapter delivers deltas and rejects unfinished replies',async()=>{
 const sent=[];let streamed=false
 const upstream=async(url,init)=>{streamed=JSON.parse(init.body).stream;return new Response('data: {"choices":[{"index":0,"delta":{"content":"Answer"},"finish_reason":null}]}\n\ndata: {"choices":[{"index":0,"delta":{},"finish_reason":"stop"}]}\n\ndata: [DONE]\n\n')}
 const result=await run(request,dispatch,upstream,value=>sent.push(value))
 assert.equal(streamed,true);assert.equal(JSON.parse(sent[0].params.message).text,'Answer');assert.equal(JSON.parse(result.content[0].text).finish_reason,'stop')
 await assert.rejects(run(request,dispatch,async()=>new Response('data: {"choices":[{"index":0,"delta":{"content":"Partial"}}]}\n\n')),/finish completely/)
})
