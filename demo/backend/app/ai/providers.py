import json
import os
import subprocess
import urllib.request
import re
import threading,time
from pathlib import Path
from langchain_core.embeddings import Embeddings
from langchain_core.runnables import RunnableLambda

DEMO = Path(__file__).resolve().parents[3]

class OllamaEmbeddings(Embeddings):
    """Real local Qwen vectors; failures propagate and never become fake vectors."""
    def __init__(self):
        self.url = os.getenv('ENT205_OLLAMA_URL', 'http://127.0.0.1:11435')
        self.model = 'qwen3-embedding:4b'

    def embed_documents(self, texts):
        request = urllib.request.Request(self.url + '/api/embed', data=json.dumps({'model': self.model, 'input': texts, 'truncate': False}).encode(), headers={'Content-Type': 'application/json'})
        with urllib.request.urlopen(request, timeout=180) as response:
            vectors = json.load(response)['embeddings']
        if len(vectors) != len(texts) or any(not v for v in vectors):
            raise RuntimeError('Embedding response is incomplete')
        return vectors

    def embed_query(self, text):
        return self.embed_documents(['Instruct: Retrieve cultural heritage information relevant to the question.\nQuery: ' + text])[0]

def mcp_chat(messages,*,timeout=200,max_tokens=8192):
    """MCP server owns key decryption. No credentials enter the application."""
    system = '\n'.join(m.content for m in messages.to_messages() if m.type == 'system')
    prompt = '\n'.join(m.content for m in messages.to_messages() if m.type != 'system')
    prompt = re.sub(r'(?<!\d)(?:\+?86[- ]?)?1[3-9]\d{9}(?!\d)', '[手机号已移除]', prompt)
    prompt = re.sub(r'[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}', '[邮箱已移除]', prompt)
    prompt = re.sub(r'(?i)(?:password|密码|token|authorization)\s*[:：=]\s*[^\s,，。]+', '[凭据已移除]', prompt)
    request = {'jsonrpc': '2.0', 'id': 1, 'method': 'tools/call', 'params': {'name': 'deepseek_chat', 'arguments': {'system': system, 'prompt': prompt, 'model': 'deepseek-flash', 'max_tokens': max_tokens}}}
    result = subprocess.run([os.getenv('ENT205_NODE', 'node'), os.getenv('ENT205_MCP_SERVER', str(DEMO/'tools/deepseek-public.mjs'))], input=json.dumps(request) + '\n', capture_output=True, text=True, encoding='utf-8', timeout=timeout, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    for line in result.stdout.splitlines():
        try:
            rpc = json.loads(line)
        except ValueError:
            continue
        if rpc.get('id') != 1:
            continue
        payload = rpc.get('result', {})
        if payload.get('isError') or 'error' in rpc:
            raise RuntimeError('DeepSeek MCP request failed')
        data = json.loads(payload['content'][0]['text'])
        answer = data.get('message', {}).get('content', '')
        if not answer:
            raise RuntimeError('DeepSeek returned no answer; finish_reason=' + str(data.get('finish_reason')))
        if data.get('finish_reason')=='length':raise RuntimeError('DeepSeek output was truncated')
        return answer
    raise RuntimeError('DeepSeek MCP did not return a valid response')

model = RunnableLambda(mcp_chat)

def mcp_stream(messages,*,timeout=210,cancel_event=None):
    """Real provider deltas through the existing MCP's opaque key management."""
    system='\n'.join(m.content for m in messages.to_messages() if m.type=='system')
    prompt='\n'.join(m.content for m in messages.to_messages() if m.type!='system')
    prompt=re.sub(r'(?<!\d)(?:\+?86[- ]?)?1[3-9]\d{9}(?!\d)','[手机号已移除]',prompt)
    prompt=re.sub(r'[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}','[邮箱已移除]',prompt)
    prompt=re.sub(r'(?i)(?:password|密码|token|authorization)\s*[:：=]\s*[^\s,，。]+','[凭据已移除]',prompt)
    request={'jsonrpc':'2.0','id':1,'method':'tools/call','params':{'name':'deepseek_chat','arguments':{'system':system,'prompt':prompt,'model':'deepseek-flash','max_tokens':8192}}}
    process=subprocess.Popen([os.getenv('ENT205_NODE','node'),str(DEMO/'tools/deepseek-stream-bridge.mjs')],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,encoding='utf-8',creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    finished=threading.Event();completed=False
    def watchdog():
        deadline=time.monotonic()+timeout
        while not finished.wait(.2):
            if time.monotonic()>=deadline or cancel_event is not None and cancel_event.is_set():
                if process.poll() is None:process.kill()
                return
    threading.Thread(target=watchdog,daemon=True).start()
    try:
        process.stdin.write(json.dumps(request)+'\n');process.stdin.close()
        for line in process.stdout:
            rpc=json.loads(line)
            if rpc.get('method')=='notifications/progress':
                message=json.loads(rpc['params']['message'])
                if message.get('type')=='delta' and message.get('text'):yield message['text']
            elif rpc.get('id')==1:
                payload=rpc.get('result',{})
                if payload.get('isError') or rpc.get('error'):raise RuntimeError('DeepSeek streaming request failed')
                data=json.loads(payload['content'][0]['text'])
                if data.get('finish_reason')!='stop':raise RuntimeError('DeepSeek stream was incomplete')
                completed=True;break
        if not completed:raise RuntimeError('DeepSeek stream was interrupted')
    finally:
        finished.set()
        if process.poll() is None:process.kill()
        process.wait(timeout=5);process.stdout.close()
