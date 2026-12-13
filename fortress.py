"""Defensive synthetic model lifecycle; no broker, external attack or live trading."""
import argparse, hashlib, json, math, os, platform, time
from pathlib import Path
from random import Random
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlsplit
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import average_precision_score, precision_recall_curve, confusion_matrix, brier_score_loss
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from cryptography.exceptions import InvalidSignature
FEATURES=['quantity','cancel_fraction','account_activity','depth_imbalance','spread_ticks','execution_fraction','recent_activity','sequence_gap','mean_quantity','add_fraction']
SCENARIOS=('clean','corruption','regime_shift')
POLICY={'version':1,'minimum_clean_ap':.70,'max_clean_loss':.03,'minimum_stressed_ap':.55}
ROOT=Path(__file__).resolve().parent

def canonical(x): return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def digest(x): return hashlib.sha256(x).hexdigest()
def public(k): return k.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw).hex()
def sign(k,body): return {'body':body,'signature':k.sign(canonical(body)).hex(),'public_key':public(k)}
def verify(envelope,key):
    try:
        if envelope['public_key']!=key: return False
        Ed25519PublicKey.from_public_bytes(bytes.fromhex(key)).verify(bytes.fromhex(envelope['signature']),canonical(envelope['body']))
        return True
    except (ValueError,KeyError,TypeError,InvalidSignature,OverflowError,RecursionError): return False

def dataset(seed,n=1800,scenario='clean'):
    """Independent synthetic feature windows; not order book or confirmed abuse labels."""
    rng=Random(seed); rows=[]; labels=[]
    for i in range(n):
        y=int(rng.random()<.17); qty=rng.randint(1,26)+(rng.randint(8,35) if y else 0)
        count=rng.randint(2,15); cancel=rng.randint(0,count//2); trade=rng.randint(0,count-cancel); add=count-cancel-trade
        if y and rng.random()<.55: cancel=min(count,cancel+count//3); trade=min(trade,count-cancel); add=count-cancel-trade
        mean=(qty+rng.randint(1,25)*(count-1))/count
        imbalance=min(1,abs(rng.gauss(.35+.15*y,.25))); spread=rng.randint(2,16); recent=min(5,count,rng.randint(1,5)); gap=rng.randint(1,31)
        if scenario=='corruption': qty=max(1,qty+rng.randint(-12,12)); mean=(qty+rng.randint(1,25)*(count-1))/count
        elif scenario=='regime_shift': qty+=rng.randint(3,15); mean=(qty+rng.randint(12,35)*(count-1))/count
        rows.append([qty,cancel/count,count,imbalance,spread,trade/count,recent,gap,mean,add/count]); labels.append(y)
    return np.asarray(rows,dtype=float),np.asarray(labels,dtype=int)

def train(x,y):
    scaler=StandardScaler().fit(x); m=LogisticRegression(max_iter=500,random_state=42).fit(scaler.transform(x),y)
    return {'schema':1,'features':FEATURES,'mean':scaler.mean_.tolist(),'scale':scaler.scale_.tolist(),'coef':m.coef_[0].tolist(),'intercept':float(m.intercept_[0])}
def validate_model(m):
    if set(m)!={'schema','features','mean','scale','coef','intercept'} or type(m['schema']) is not int or m['schema']!=1 or m['features']!=FEATURES: raise ValueError('schema')
    for field in ('mean','scale','coef'):
        v=m[field]
        if not isinstance(v,list) or len(v)!=10 or any(type(a) not in (int,float) or not math.isfinite(a) or abs(a)>1e6 for a in v): raise ValueError('parameters')
    if min(m['scale'])<=0 or type(m['intercept']) not in (int,float) or not math.isfinite(m['intercept']): raise ValueError('parameters')
    return m

def predict(m,x):
    validate_model(m); x=np.asarray(x,dtype=float)
    if x.ndim!=2 or x.shape[1]!=10 or not np.isfinite(x).all() or (np.abs(x)>1e6).any(): raise ValueError('input schema')
    if (x[:,[0,2,4,6,7,8]]<0).any() or ((x[:,[1,3,5,9]]<0)|(x[:,[1,3,5,9]]>1)).any(): raise ValueError('input range')
    z=((x-np.asarray(m['mean']))/m['scale'])@m['coef']+m['intercept']
    return 1/(1+np.exp(-np.clip(z,-60,60)))

def metrics(m,x,y):
    p=predict(m,x); tn,fp,fn,tp=confusion_matrix(y,p>=.5,labels=[0,1]).ravel(); precision,recall,thresholds=precision_recall_curve(y,p)
    return {'n':len(y),'ap':float(average_precision_score(y,p)),'precision':float(tp/max(1,tp+fp)),'recall':float(tp/max(1,tp+fn)),'fpr':float(fp/max(1,fp+tn)),'brier':float(brier_score_loss(y,p)),'confusion':[int(tn),int(fp),int(fn),int(tp)],'pr_curve':[[float(r),float(q)] for r,q in zip(recall[::8],precision[::8])]}

def decision(report):
    b=report['baseline']; c=report['candidate']; checks={'clean_quality':c['clean']['ap']>=POLICY['minimum_clean_ap'],'clean_loss':b['clean']['ap']-c['clean']['ap']<=POLICY['max_clean_loss'],'stress_quality':min(c[s]['ap'] for s in SCENARIOS[1:])>=POLICY['minimum_stressed_ap']}
    return checks

def approve(model,report,data_manifest,signer,approver,version):
    checks=decision(report)
    body={'version':version,'model_sha256':digest(canonical(model)),'report_sha256':digest(canonical(report)),'dataset_sha256':digest(canonical(data_manifest)),'policy':POLICY,'checks':checks,'approved':all(checks.values())}
    approval=sign(approver,body)
    return {'model':model,'report':report,'dataset':data_manifest,'approval':approval,'release':sign(signer,{'approval_sha256':digest(canonical(approval)),'model_sha256':body['model_sha256'],'version':version})}

def verify_release(bundle,anchors):
    """Independent pinned keys supplied by operator; no trust in embedded keys."""
    stages={}
    try:
        m=validate_model(bundle['model']); report=bundle['report']; ds=bundle['dataset']; a=bundle['approval']; r=bundle['release']
        stages['approval_signature']=verify(a,anchors['approver']); stages['release_signature']=verify(r,anchors['signer'])
        ab=a['body']; rb=r['body']; checks=decision(report)
        stages['artifact_digest']=ab['model_sha256']==digest(canonical(m))==rb['model_sha256']
        stages['evidence_binding']=ab['report_sha256']==digest(canonical(report)) and ab['dataset_sha256']==digest(canonical(ds)) and rb['approval_sha256']==digest(canonical(a)) and rb['version']==ab['version']
        stages['policy']=ab['policy']==POLICY and ab['checks']==checks and ab['approved'] is True and all(checks.values())
        stages['separation']=anchors['signer']!=anchors['approver']
    except (ValueError,KeyError,TypeError,OverflowError,RecursionError,AttributeError): stages['structure']=False
    return {'checks':stages,'allowed':len(stages)==6 and all(stages.values())}

def build(out):
    out.mkdir(parents=True,exist_ok=True); private=out/'private'; private.mkdir(exist_ok=True)
    # Ephemeral lab identities: never production keys. Pin externally in this local run.
    signer=Ed25519PrivateKey.generate(); approver=Ed25519PrivateKey.generate(); anchors={'signer':public(signer),'approver':public(approver)}
    x,y=dataset(42); a,ay=dataset(314,1800,'corruption'); b,by=dataset(315,1800,'regime_shift')
    baseline=train(x,y); candidate=train(np.vstack([x,a,b]),np.concatenate([y,ay,by]))
    def describe(seed,scenario,x,y): return {'seed':seed,'scenario':scenario,'rows':len(y),'sha256':digest(canonical({'features':x.tolist(),'labels':y.tolist()}))}
    manifest={'schema':1,'features':FEATURES,'train':[describe(42,'clean',x,y),describe(314,'corruption',a,ay),describe(315,'regime_shift',b,by)],'validation':[],'test':[]}
    validation={}; report={}
    for name,m in [('baseline',baseline),('candidate',candidate)]:
        validation[name]={};report[name]={}
        for i,s in enumerate(SCENARIOS):
            vx,vy=dataset(1000+i,1200,s); tx,ty=dataset(2000+i,1800,s)
            if name=='baseline': manifest['validation'].append(describe(1000+i,s,vx,vy));manifest['test'].append(describe(2000+i,s,tx,ty))
            validation[name][s]=metrics(m,vx,vy); report[name][s]=metrics(m,tx,ty)
    # Approval uses validation only, never final held-out test results.
    old_validation={'baseline':validation['baseline'],'candidate':validation['baseline']}
    old=approve(baseline,old_validation,manifest,signer,approver,'1.0'); new=approve(candidate,validation,manifest,signer,approver,'1.1')
    old_check=verify_release(old,anchors); new_check=verify_release(new,anchors)
    if not old_check['allowed'] and not new_check['allowed']: raise RuntimeError('no model meets release policy')
    active=new if new_check['allowed'] else old
    sample,_=dataset(3000,200); t=[]
    for row in sample:
        start=time.perf_counter_ns(); predict(active['model'],row[None,:]); t.append((time.perf_counter_ns()-start)/1e6)
    # Actual independent distribution comparison using fixed baseline bins.
    fresh,_=dataset(4000,1800,'regime_shift'); bins=np.array([-np.inf,10,20,30,40,np.inf]); p=np.histogram(x[:,0],bins)[0]/len(x); q=np.histogram(fresh[:,0],bins)[0]/len(fresh); pp=np.maximum(p,1e-6);qq=np.maximum(q,1e-6)
    drift=float(np.sum((qq-pp)*np.log(qq/pp)))
    summary={'synthetic':True,'policy':POLICY,'validation':validation,'test':report,'manifest':manifest,'releases':{'1.0':old_check,'1.1':new_check},'active':active['release']['body']['version'],'latency_ms':{'p50':float(np.percentile(t,50)),'p99':float(np.percentile(t,99)),'scope':'single-row local verified model computation; excludes HTTP and signature verification'},'drift':{'feature':'quantity','psi':drift,'baseline':p.tolist(),'current':q.tolist(),'bins':['≤10','10–20','20–30','30–40','40+']},'environment':platform.platform()}
    for name,obj in [('baseline.json',old),('candidate.json',new),('report.json',summary)]: (out/name).write_bytes(canonical(obj))
    (private/'anchors.json').write_bytes(canonical(anchors));return summary

def serve(out,port):
    anchors=json.loads((out/'private/anchors.json').read_text()); bundles={v:json.loads((out/p).read_text()) for v,p in [('1.0','baseline.json'),('1.1','candidate.json')]}
    report=json.loads((out/'report.json').read_text()); current=report['active']
    if not verify_release(bundles[current],anchors)['allowed']: raise RuntimeError('active release rejected')
    class Handler(BaseHTTPRequestHandler):
        def valid(self): return self.headers.get('Host') in (f'127.0.0.1:{port}',f'localhost:{port}') and self.headers.get('Origin') in (None,f'http://127.0.0.1:{port}',f'http://localhost:{port}')
        def reply(self,body,status=200,typ='application/json'):
            raw=body if isinstance(body,bytes) else canonical(body); self.send_response(status);self.send_header('Content-Type',typ);self.send_header('Content-Length',str(len(raw)));self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.end_headers();self.wfile.write(raw)
        def do_GET(self):
            if not self.valid(): return self.reply({'error':'host/origin'},403)
            path=urlsplit(self.path).path
            if path=='/': return self.reply((ROOT/'site/index.html').read_bytes(),typ='text/html; charset=utf-8')
            if path=='/report.json': return self.reply(report)
            if path=='/api/status': return self.reply({'active':current})
            return self.reply({'error':'not found'},404)
        def do_POST(self):
            nonlocal current
            if not self.valid(): return self.reply({'error':'host/origin'},403)
            try:
                n=int(self.headers.get('Content-Length','0'))
                if not 1<=n<=2048 or self.headers.get('Content-Type')!='application/json': raise ValueError('body')
                data=json.loads(self.rfile.read(n)); path=urlsplit(self.path).path
                if path=='/api/test':
                    import copy
                    scenario=data['scenario']; candidate=copy.deepcopy(bundles['1.1']); pin=dict(anchors)
                    if scenario=='tamper': candidate['model']['coef'][0]+=.01
                    elif scenario=='wrong_signer': pin['signer']='00'*32
                    elif scenario=='evidence': candidate['report']['candidate']['clean']['ap']=0
                    elif scenario!='approved': raise ValueError('scenario')
                    return self.reply(dict(verify_release(candidate,pin),active=current,simulation=True))
                if path=='/api/rollback':
                    result=verify_release(bundles['1.0'],anchors)
                    if result['allowed']: current='1.0'
                    return self.reply(dict(result,active=current))
                if path=='/api/infer':
                    bundle=bundles[current]
                    if not verify_release(bundle,anchors)['allowed']: return self.reply({'error':'release rejected'},503)
                    row,_=dataset(int(data.get('seed',3000)),1); score=float(predict(bundle['model'],row)[0]);return self.reply({'version':current,'score':score,'features':dict(zip(FEATURES,row[0].tolist()))})
                return self.reply({'error':'not found'},404)
            except (ValueError,TypeError,KeyError,OverflowError,AttributeError): return self.reply({'error':'invalid request'},400)
    HTTPServer(('127.0.0.1',port),Handler).serve_forever()

def main():
    p=argparse.ArgumentParser();p.add_argument('command',choices=['build','serve']);p.add_argument('--out',type=Path,default=ROOT/'build');p.add_argument('--port',type=int,default=8763);a=p.parse_args()
    if a.command=='build': print(json.dumps(build(a.out),indent=2))
    else:
        if not (a.out/'report.json').exists(): build(a.out)
        serve(a.out,a.port)
if __name__=='__main__': main()
