import assert from 'node:assert/strict'
import {consumeChatStream,run} from '../../tools/deepseek-stream-bridge.mjs'
const encoder=new TextEncoder();let sawFirst=false
const response=new Response(new ReadableStream({start(c){c.enqueue(encoder.encode('data: {"choices":[{"index":0,"delta":{"content":"中文"},"finish_reason":null}]}\n\n'));setTimeout(()=>{assert(sawFirst,'Must emit before upstream completion');c.enqueue(encoder.encode('data: {"choices":[{"index":0,"delta":{"content":"继续","reasoning_content":"hidden"},"finish_reason":"stop"}]}\n\ndata: [DONE]\n\n'));c.close()},10)}}))
let text='';const result=await consumeChatStream(response,value=>{sawFirst=true;text+=value});assert.equal(text,'中文继续');assert.equal(result.choices[0].finish_reason,'stop')
await assert.rejects(consumeChatStream(new Response('data: {"choices":[{"index":0,"delta":{"content":"partial"},"finish_reason":"length"}]}\n\ndata: [DONE]\n\n'),()=>{}),/completely/)
let body,notifications=[]
await run({id:1,method:'tools/call',params:{name:'deepseek_chat'}},async(r,deps)=>deps.fetcher('https://api.deepseek.com/chat/completions',{body:JSON.stringify({messages:[],stream:false,max_tokens:8192})}),async(url,init)=>{body=JSON.parse(init.body);return new Response('data: {"choices":[{"index":0,"delta":{"content":"fact"},"finish_reason":"stop"}]}\n\ndata: [DONE]\n\n')},e=>notifications.push(e))
assert.equal(body.stream,true);assert.equal(body.thinking.type,'disabled');assert.equal(body.max_tokens,32768);assert.equal(notifications[0].method,'notifications/progress')
console.log('MCP streaming transport: real deltas, clean completion, upstream stream mode and no reasoning display passed.')
