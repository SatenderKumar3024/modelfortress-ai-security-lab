"""Exercise local HTTP verification and rollback with real release artifacts."""
import json, subprocess, sys, tempfile, time, socket
from pathlib import Path
from urllib.request import Request,urlopen
from urllib.error import HTTPError
from fortress import build
with tempfile.TemporaryDirectory() as tmp:
    out=Path(tmp);build(out)
    with socket.socket() as sock:sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
    base=f'http://127.0.0.1:{port}'
    p=subprocess.Popen([sys.executable,'fortress.py','serve','--out',tmp,'--port',str(port)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    def call(path,data=None,headers=None):
        h=headers or {}; h=dict(h)
        if data is not None:h['Content-Type']='application/json'
        req=Request(base+path,headers=h,data=json.dumps(data).encode() if data is not None else None)
        try:
            with urlopen(req,timeout=3) as res:return res.status,res.read()
        except HTTPError as e:return e.code,e.read()
    try:
        for _ in range(80):
            try:
                if call('/api/status')[0]==200:break
            except OSError:time.sleep(.1)
        else:raise RuntimeError('server did not start')
        assert call('/')[0]==200
        assert call('/report.json')[0]==200
        assert call('/private/anchors.json')[0]==404
        assert call('/api/status',headers={'Host':'untrusted.invalid'})[0]==403
        assert call('/api/status',headers={'Origin':'https://untrusted.invalid'})[0]==403
        for s in ('approved','tamper','wrong_signer','evidence'):
            status,b=call('/api/test',{'scenario':s});assert status==200;assert json.loads(b)['allowed']==(s=='approved')
        assert json.loads(call('/api/infer',{'seed':3000})[1])['version']=='1.1'
        assert json.loads(call('/api/rollback',{})[1])['active']=='1.0'
        assert json.loads(call('/api/infer',{'seed':3000})[1])['version']=='1.0'
        print('HTTP smoke: report, verification, tamper, host/origin, inference, rollback passed')
    finally:p.terminate();p.wait(timeout=5)
