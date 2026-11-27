"""Portable local launcher. Run with the installed virtual environment Python."""
import argparse, json, os, pathlib, shutil, subprocess, sys, time, urllib.request, socket
ROOT=pathlib.Path(__file__).resolve().parent

def load_env():
    path=ROOT/'.env'
    if path.exists():
        for line in path.read_text(encoding='utf-8-sig').splitlines():
            line=line.strip()
            if line and not line.startswith('#'):
                key,value=line.split('=',1);os.environ.setdefault(key.strip(),value.strip().strip('\"').strip("'"))
    os.environ.setdefault('ENT205_OLLAMA_URL','http://127.0.0.1:11434')
    os.environ.setdefault('ENT205_ANALYTICS_ENABLED','0')
    os.environ.setdefault('ENT205_NODE',shutil.which('node') or 'node')

def main():
    load_env()
    parser=argparse.ArgumentParser();parser.add_argument('--prepare-ai',action='store_true');parser.add_argument('--backend-port',type=int,default=18780);parser.add_argument('--frontend-port',type=int,default=5174);args=parser.parse_args()
    if args.prepare_ai:
        subprocess.run([sys.executable,str(ROOT/'demo/scripts/prepare_knowledge.py'),'--index'],cwd=ROOT,check=True);return
    vite=ROOT/'demo/frontend/node_modules/vite/bin/vite.js'
    if not vite.exists():raise SystemExit('Run npm ci in demo/frontend first.')
    for port in (args.backend_port,args.frontend_port):
        with socket.socket() as probe:
            try:probe.bind(('127.0.0.1',port))
            except OSError:raise SystemExit(f'Port {port} is occupied. Stop the existing service or choose --backend-port / --frontend-port.')
    os.environ['ENT205_BACKEND_PORT']=str(args.backend_port)
    children=[]
    try:
        children.append(subprocess.Popen([sys.executable,'-m','uvicorn','app.main:app','--host','127.0.0.1','--port',str(args.backend_port)],cwd=ROOT/'demo/backend'))
        for _ in range(120):
            if children[0].poll() is not None:raise RuntimeError('Backend failed; see output above.')
            try:
                with urllib.request.urlopen(f'http://127.0.0.1:{args.backend_port}/health',timeout=1) as r:
                    if json.load(r).get('data',{}).get('status')=='ok':break
            except OSError:time.sleep(.5)
        else:raise RuntimeError('Backend did not become ready')
        children.append(subprocess.Popen([os.environ['ENT205_NODE'],str(vite),'--host','127.0.0.1','--port',str(args.frontend_port),'--strictPort'],cwd=ROOT/'demo/frontend'))
        print(f'Open http://127.0.0.1:{args.frontend_port} | Ctrl+C to stop',flush=True)
        while all(p.poll() is None for p in children):time.sleep(.5)
    except KeyboardInterrupt:pass
    finally:
        for p in reversed(children):
            if p.poll() is None:p.terminate()
        for p in children:
            try:p.wait(timeout=8)
            except subprocess.TimeoutExpired:p.kill();p.wait()
if __name__=='__main__':main()
