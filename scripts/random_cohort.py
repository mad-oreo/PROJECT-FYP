"""Run from project root with python scripts/random_cohort.py [seed]."""
import os,sys,random,secrets
from datetime import date,timedelta
from pathlib import Path
os.environ.setdefault("OMP_NUM_THREADS","2")
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
import pandas as pd
from pacu.handoff import RunnerProfile,validate_profile,out_of_range,load_model,predicted_times_s,build_plan_inputs
from components.component2 import generate_plan
from components.component3.simulation import simulate,metrics

seed=int(sys.argv[1]) if len(sys.argv)>1 else secrets.randbits(32)
print("Seed",seed,flush=True)
rng=random.Random(seed)
targets=list(("5K","10K","HM","M"))*75
rng.shuffle(targets)
# Keep relationships in the synthetic data, perturb continuous inputs, discard impossible histories.
pool=pd.read_csv(root/"dataset/clean_test.csv").sample(frac=1,random_state=seed)
profiles=[]
def jitter(x,d):
    return round(x+rng.uniform(-d,d),1)
for x in pool.itertuples():
    pb=None if pd.isna(x.personal_best_minutes) else jitter(x.personal_best_minutes,4)
    p=RunnerProfile(x.age+rng.randint(-2,2),jitter(x.bmi,.5),x.gender,jitter(x.weekly_km,2),
        x.runs_per_week,jitter(x.long_run_distance_km,1),x.resting_heart_rate_bpm+rng.randint(-2,2),
        x.running_experience_months+rng.randint(-3,3),x.course_difficulty,x.injury_severity,pb)
    validate_profile(p)
    if out_of_range(p) or p.experience_months>(p.age-12)*12: continue
    if pb and (p.experience_months<12 or p.age<19): continue
    if not (p.weekly_km/p.runs_per_week < p.long_run_km <= .55*p.weekly_km): continue
    if (p.weekly_km-p.long_run_km)/(p.runs_per_week-1)<3: continue
    if p.weekly_km>60 and p.experience_months<18: continue
    profiles.append(p)
    if len(profiles)==300: break
features=pd.DataFrame([p.features() for p in profiles])
assert len(features.drop_duplicates())==300
pred=load_model(root/"models/model.joblib").predict(features)
rows=[]
runs=[]
weeks=[]
start=date(2027,1,4)
for i,(p,m,d) in enumerate(zip(profiles,pred,targets),1):
    rid=f"SIM{i:03}"
    times=predicted_times_s(float(m))
    n=rng.randint(*{"5K":(8,12),"10K":(10,14),"HM":(12,18),"M":(18,22)}[d])
    race=start+timedelta(days=7*n-1)
    recovery=tuple(rng.choice([2,3,3,4,4,4,5]) for _ in range(3))
    easy=round(times["M"]/42.195)+rng.randint(40,85)
    s=seed+i
    inputs=build_plan_inputs(has_pb=p.marathon_finisher,times_s=times,target_distance=d,
        easy_pace_s_per_km=easy,current_weekly_km=p.weekly_km,recovery_answers=recovery,
        injury_flag=False,race_date=race,start_date=start)
    plan=generate_plan(inputs)
    row=dict(runner=rid,target=d,**p.features(),start=start,race=race,easy_sec_km=easy,
        recovery_1=recovery[0],recovery_2=recovery[1],recovery_3=recovery[2],injury_flag=False,
        sc8_seed=s,**{k+"_sec":round(v) for k,v in times.items()},status=plan.status,
        warnings="|".join(sorted(set(w.code for w in plan.warnings+plan.suggestions))))
    rows.append(row)
    if plan.status!="OK": continue
    row.update(capacity=plan.capacity,plan_weeks=plan.N,peak_km=plan.summary["peak_km_reached"])
    for mode in ("open_loop","adaptive"):
        run=simulate(rid,inputs,"SC8",mode,s,original=plan)
        mt=metrics(run)
        runs.append(dict(runner=rid,target=d,mode=mode,final_status=run.state.status,**mt))
        if mode=="adaptive":
            row.update(mt)
            for j,r in enumerate(run.records,1):
                weeks.append(dict(runner=rid,update=j,planned_load=r.planned_load,actual_load=r.actual_load,
                                  rules="|".join(r.rules_fired)))
    if i%50==0: print(i,flush=True)
out=root/"reports"/f"random_300_{seed}"
out.mkdir()
for name,data in [("runners",rows),("comparisons",runs),("weekly",weeks)]:
    pd.DataFrame(data).to_csv(out/(name+".csv"),index=False,float_format="%.6f")
print(out,pd.DataFrame(rows).status.value_counts(),pd.DataFrame(runs).groupby(["mode","final_status"]).size())

