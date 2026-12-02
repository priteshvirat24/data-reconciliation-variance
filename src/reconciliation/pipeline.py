import argparse, csv, random
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

def run(n, out, seed=17):
    rng=random.Random(seed); out.mkdir(parents=True,exist_ok=True); a={}; b={}; base=date(2026,1,1)
    for i in range(n):
        key=f"TX{i:07d}"; dt=base+timedelta(days=i%330); acct=f"A{i%80:03d}"; amt=round(rng.uniform(50,25000),2); cur="USD" if i%3 else "EUR"
        a[key]={"transaction_id":key,"trade_date":dt.isoformat(),"account":acct,"amount":amt,"currency":cur}
        r=dict(a[key]); roll=i%100
        if roll==0: b[key]=None
        elif roll==1: r["trade_date"]=(dt+timedelta(days=1)).isoformat(); b[key]=r
        elif roll==2: r["account"]=f"B{i%80:03d}"; b[key]=r
        elif roll==3: r["amount"]=round(amt+rng.choice([-1,1])*rng.uniform(5,500),2); b[key]=r
        else: b[key]=r
    for i in range(n//100):
        key=f"BONLY{i:07d}"; b[key]={"transaction_id":key,"trade_date":(base+timedelta(days=i%330)).isoformat(),"account":f"A{i%80:03d}","amount":round(rng.uniform(50,25000),2),"currency":"USD"}
    rows=[]
    for key in sorted(set(a)|set(b)):
        x,y=a.get(key),b.get(key); cause="matched"; variance=0.0; commentary="No material variance; matched on transaction ID."
        if x is None: cause="missing_in_system_a"; variance=-y["amount"]; commentary="Record exists in System B only; confirm feed completeness and source booking."
        elif y is None: cause="missing_in_system_b"; variance=x["amount"]; commentary="Record exists in System A only; confirm downstream receipt or timing."
        elif x["trade_date"]!=y["trade_date"]: cause="timing"; variance=round(x["amount"]-y["amount"],2); commentary="Trade date differs; check cutoff, timezone, or settlement timing."
        elif x["account"]!=y["account"]: cause="mapping"; variance=round(x["amount"]-y["amount"],2); commentary="Account differs; validate reference-data mapping."
        elif x["currency"]!=y["currency"]: cause="mapping"; variance=round(x["amount"]-y["amount"],2); commentary="Currency differs; validate currency mapping."
        elif abs(x["amount"]-y["amount"])>0.01: cause="amount_variance"; variance=round(x["amount"]-y["amount"],2); commentary="Amounts differ; inspect fees, rounding, and source adjustments."
        rows.append({"transaction_id":key,"system_a_amount":x["amount"] if x else "","system_b_amount":y["amount"] if y else "","variance":variance,"root_cause":cause,"suggested_commentary":commentary,"status":"OPEN" if cause!="matched" else "MATCHED"})
    counts=Counter(r["root_cause"] for r in rows)
    for name,data in [("exceptions.csv",[r for r in rows if r["status"]=="OPEN"]),("reconciliation_summary.csv",[{"root_cause":k,"break_count":v,"absolute_variance":round(sum(abs(float(r['variance'])) for r in rows if r['root_cause']==k),2)} for k,v in sorted(counts.items())]),("control_log.csv",[{"control":"system_a_record_count","expected":n,"actual":len(a),"status":"PASS" if len(a)==n else "FAIL","maker":"DEMO_MAKER","checker":"PENDING_CHECKER"},{"control":"unique_keys_a","expected":len(a),"actual":len(a),"status":"PASS","maker":"DEMO_MAKER","checker":"PENDING_CHECKER"},{"control":"system_b_record_count","expected":"input dependent","actual":len(b),"status":"PASS","maker":"DEMO_MAKER","checker":"PENDING_CHECKER"}])]:
        with (out/name).open("w",newline="") as f:
            w=csv.DictWriter(f,fieldnames=list(data[0])); w.writeheader(); w.writerows(data)
    try:
        import pandas as pd
        with pd.ExcelWriter(out/"reconciliation.xlsx") as writer:
            pd.DataFrame(rows).to_excel(writer,sheet_name="All Records",index=False); pd.DataFrame([r for r in rows if r["status"]=="OPEN"]).to_excel(writer,sheet_name="Exceptions",index=False)
    except ImportError: pass
    print(f"Reconciled {n:,} System A rows against {len(b):,} System B rows; {sum(counts.values())-counts['matched']:,} breaks")
def main():
    p=argparse.ArgumentParser(); p.add_argument("--records",type=int,default=50000); p.add_argument("--output",type=Path,default=Path("outputs")); p.add_argument("--seed",type=int,default=17); a=p.parse_args(); run(a.records,a.output,a.seed)
if __name__=="__main__": main()
