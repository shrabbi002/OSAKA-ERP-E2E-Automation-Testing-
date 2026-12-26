"""A tiny fake web app that proves the framework works. It is NOT the OSAKA ERP.

Default: every page is healthy. With --broken, three modules fail on purpose so the
report's FAIL output can be checked.
"""
import argparse
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

LOGIN = """<title>Stub</title><main><h1>STUB login</h1><form onsubmit="return go(event)">
<input type="text" placeholder="Enter your email or ID"><input type="password">
<button type="submit">Login</button></form><div role="alert" id="m"></div></main><script>
function go(e){e.preventDefault();const [u,p]=document.querySelectorAll('input');
if(u.value==='stub'&&p.value==='stub')location='/app';else document.getElementById('m').textContent='Invalid username or password';return false}
</script>"""

# Same menu structure as OSAKA: <aside>, a Dashboard link, then div > button + sub-menu links.
APP = """<title>Stub</title><style>body{display:flex;font-family:sans-serif}aside{width:240px}
aside a,aside button{display:block;margin:6px}.sub{display:none}.open>.sub{display:block}</style>
<aside></aside><main></main><script>
const BROKEN=__BROKEN__, main=document.querySelector('main'), menu=document.querySelector('aside');
const show=(n,href)=>{if(BROKEN&&n==='Payroll Period')return;history.pushState({},'',href);
  main.innerHTML='<div class="animate-spin">Loading</div>';
  setTimeout(async()=>{if(BROKEN&&n==='Purchase Requisitions'){main.innerHTML='<h1>500 Internal Server Error</h1>';return}
  if(BROKEN&&n==='Waste Stock')await fetch('/fail');
  main.innerHTML=`<h1>STUB ${n}</h1><p>&lt;b&gt;not OSAKA&lt;/b&gt; {{META}}</p><div role="progressbar">50%</div>`;},200)};
const link=(n,href)=>{const a=document.createElement('a');a.href=href;a.textContent=n;a.onclick=e=>{e.preventDefault();show(n,href)};return a};
const add=(name,sub)=>{const d=document.createElement('div'),s=document.createElement('div');s.className='sub';
  d.innerHTML=`<button type="button"><span>${name}</span></button>`;s.append(link(sub,'/'+sub.replace(/ /g,'-')));d.append(s);
  d.firstChild.onclick=()=>d.classList.toggle('open');menu.append(d)};
menu.append(link('Dashboard','/app'));
add('HR Management','Employee Management');add('Payroll Management','Payroll Period');
add('Procurement Management','Purchase Requisitions');add('Inventory Management','SKD Store');
add('Production Management','Production Requisition');add('Refine Management','Receive and Inspection');
add('Waste Management','Waste Stock');add('System Configuration','Company Setup');show('Dashboard','/app');
</script>"""


class Handler(BaseHTTPRequestHandler):
    broken = False

    def do_GET(self):
        page = {"/": LOGIN, "/app": APP.replace("__BROKEN__", json.dumps(self.broken)), "/favicon.ico": ""}.get(self.path)
        self.send_response(500 if self.path == "/fail" else 404 if page is None else 200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(("<!DOCTYPE html>" + (page or "")).encode())

    def log_message(self, *_):
        pass


def serve(broken=False, port=0):
    handler = type("StubHandler", (Handler,), {"broken": broken})
    server = ThreadingHTTPServer(("127.0.0.1", port), handler)
    server.handle_error = lambda *_: None  # a closing browser resets connections; not interesting
    return server


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--broken", action="store_true")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    print(f"Stub on http://127.0.0.1:{args.port}", flush=True)
    serve(args.broken, args.port).serve_forever()
