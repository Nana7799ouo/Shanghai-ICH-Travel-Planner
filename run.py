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
    parser=argparse.ArgumentParser(description='Run the local assessment app or its compiled sharing gateway.')
    actions=parser.add_mutually_exclusive_group()
    actions.add_argument('--prepare-ai',action='store_true',help='Build the bundled knowledge index with local Ollama.')
    actions.add_argument('--setup-assessment',action='store_true',help='Create the guest/admin accounts documented in README.md.')
    actions.add_argument('--share',action='store_true',help='Serve the compiled app and API on one local port for optional ngrok sharing.')
    parser.add_argument('--reset-assessment-passwords',action='store_true',help='Explicitly reset only the two assessment account passwords during setup.')
    parser.add_argument('--backend-port',type=int,default=18780)
    parser.add_argument('--frontend-port',type=int,default=5174)
    parser.add_argument('--share-port',type=int,default=18781)
    args=parser.parse_args()
    if args.reset_assessment_passwords and not args.setup_assessment:
        parser.error('--reset-assessment-passwords requires --setup-assessment')
    for port in (args.backend_port,args.frontend_port,args.share_port):
        if not 1 <= port <= 65535:parser.error('Ports must be between 1 and 65535.')
    if args.setup_assessment:
        command=[sys.executable,str(ROOT/'demo/backend/assessment_accounts.py')]
        if args.reset_assessment_passwords:command.append('--reset-passwords')
        subprocess.run(command,cwd=ROOT,check=True);return
    if args.prepare_ai:
        subprocess.run([sys.executable,str(ROOT/'demo/scripts/prepare_knowledge.py'),'--index'],cwd=ROOT,check=True);return
    vite=ROOT/'demo/frontend/node_modules/vite/bin/vite.js'
    if args.share:
        if not (ROOT/'demo/frontend/dist/index.html').is_file():
            raise SystemExit('Compiled frontend missing. Run npm run build in demo/frontend first.')
    elif not vite.exists():raise SystemExit('Run npm ci in demo/frontend first.')
    if not args.share and args.backend_port==args.frontend_port:
        parser.error('--backend-port and --frontend-port must differ')
    for port in ((args.share_port,) if args.share else (args.backend_port,args.frontend_port)):
        with socket.socket() as probe:
            try:probe.bind(('127.0.0.1',port))
            except OSError:raise SystemExit(f'Port {port} is occupied. Choose a different --share-port, or --backend-port / --frontend-port.')
    os.environ['ENT205_BACKEND_PORT']=str(args.backend_port)
    children=[]
    try:
        service='app.share:app' if args.share else 'app.main:app'
        port=args.share_port if args.share else args.backend_port
        health_path='/share/health' if args.share else '/health'
        children.append(subprocess.Popen([sys.executable,'-m','uvicorn',service,'--host','127.0.0.1','--port',str(port)],cwd=ROOT/'demo/backend'))
        for _ in range(120):
            if children[0].poll() is not None:raise RuntimeError('Backend failed; see output above.')
            try:
                with urllib.request.urlopen(f'http://127.0.0.1:{port}{health_path}',timeout=1) as r:
                    if json.load(r).get('data',{}).get('status')=='ok':break
            except OSError:time.sleep(.5)
        else:raise RuntimeError('Backend did not become ready')
        if not args.share:
            children.append(subprocess.Popen([os.environ['ENT205_NODE'],str(vite),'--host','127.0.0.1','--port',str(args.frontend_port),'--strictPort'],cwd=ROOT/'demo/frontend'))
        public_port=args.share_port if args.share else args.frontend_port
        print(f'Open http://127.0.0.1:{public_port} | Ctrl+C to stop',flush=True)
        while all(p.poll() is None for p in children):time.sleep(.5)
    except KeyboardInterrupt:pass
    finally:
        for p in reversed(children):
            if p.poll() is None:p.terminate()
        for p in children:
            try:p.wait(timeout=8)
            except subprocess.TimeoutExpired:p.kill();p.wait()
if __name__=='__main__':main()
