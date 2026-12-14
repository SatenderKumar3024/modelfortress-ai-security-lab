"""Independent research experiment; does not change signed release or active deployment."""
import json
import numpy as np
from sklearn.metrics import average_precision_score,confusion_matrix
from fortress import SCENARIOS,dataset,train,predict

def at_threshold(y,p,t):
    tn,fp,fn,tp=map(int,confusion_matrix(y,p>=t,labels=[0,1]).ravel())
    return {"tn":tn,"fp":fp,"fn":fn,"tp":tp,"recall":tp/(tp+fn),"fpr":fp/(fp+tn),"precision":tp/(tp+fp) if tp+fp else None}

def threshold_for_fpr(y,p,budget=.02):
    # Validation only: maximize recall within the fixed benign false-positive budget.
    best=None
    for t in np.r_[np.nextafter(1.,2.),np.unique(p)]:
        m=at_threshold(y,p,t)
        if m["fpr"]<=budget:
            key=(m["recall"],-m["fpr"],float(t))
            if best is None or key>best[0]:best=(key,float(t))
    return best[1]

def experiment():
    # Original models and a predeclared alternative augmentation mix. New disjoint seeds.
    x,y=dataset(42);a,ay=dataset(314,1800,"corruption");b,by=dataset(315,1800,"regime_shift")
    c,cy=dataset(316,1800,"corruption");d,dy=dataset(317,1800,"regime_shift")
    models={"baseline":train(x,y),"candidate":train(np.vstack([x,a,b]),np.concatenate([y,ay,by])),
            "stress_mix":train(np.vstack([x,a,b,c,d]),np.concatenate([y,ay,by,cy,dy]))}
    validation=[dataset(5100+i,1200,s) for i,s in enumerate(SCENARIOS)]
    test=[dataset(6100+i,1800,s) for i,s in enumerate(SCENARIOS)]
    vx=np.vstack([x for x,y in validation]);vy=np.concatenate([y for x,y in validation])
    result={}
    for name,model in models.items():
        threshold=threshold_for_fpr(vy,predict(model,vx))
        row={"threshold":threshold,"validation":at_threshold(vy,predict(model,vx),threshold),"test":{}}
        for s,(tx,ty) in zip(SCENARIOS,test):
            p=predict(model,tx)
            row["test"][s]={"ap":float(average_precision_score(ty,p)),**at_threshold(ty,p,threshold)}
        result[name]=row
    for name,row in result.items():
        row["ap_delta"]={s:row["test"][s]["ap"]-result["baseline"]["test"][s]["ap"] for s in SCENARIOS}
        row["material_target_met"]=row["ap_delta"]["clean"]>=-.03 and all(row["ap_delta"][s]>=.05 for s in SCENARIOS[1:])
    return {"scope":"Research only; no release promotion; common 2% validation FPR budget, held-out FPR may differ","validation_seeds":[5100,5101,5102],"test_seeds":[6100,6101,6102],"models":result}

if __name__=="__main__":print(json.dumps(experiment(),indent=2,allow_nan=False))
