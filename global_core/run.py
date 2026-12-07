import argparse, json, os, sqlite3, subprocess, sys, tempfile
from pathlib import Path
from .india_store import Warehouse, export_remote

ROOT=Path(__file__).resolve().parents[1]

def run(mode):
    warehouse=Warehouse(); previous=warehouse.manifest()
    evidence=ROOT/'global-evidence'; evidence.mkdir(exist_ok=True)
    if mode=='migrate' and previous: raise RuntimeError('Already migrated; refusing overwrite')
    if mode!='migrate' and not previous: raise RuntimeError('Migration required first')
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)/'india.sqlite'; db=sqlite3.connect(path)
        if mode=='migrate':
            if not os.getenv('TURSO_DATABASE_URL') or not os.getenv('TURSO_AUTH_TOKEN'): raise RuntimeError('Turso export credentials required')
            if os.getenv('INDIA_WORKSPACE'): raise RuntimeError('Unexpected workspace override')
            sys.path.insert(0,str(ROOT/'india'))
            from database import DB
            export_remote(DB(),db)
        else:
            warehouse.restore(db,previous)
        if mode=='verify':
            state=previous
        elif mode=='migrate':
            state=warehouse.publish(db)
        else:
            db.close()
            env=dict(os.environ,INDIA_WORKSPACE=str(path)); env.pop('TURSO_DATABASE_URL',None); env.pop('TURSO_AUTH_TOKEN',None)
            # Commit each successful phase so a later failure does not discard earlier progress.
            state=previous
            phases=['CORE','EXTENDED','MEMBERSHIP','MARKET','ASSETS','INTELLIGENCE']
            start=state.get('next_phase',0)
            for index in (list(dict.fromkeys([4,start])) if mode=='global' and os.getenv('ASSET_FULL_BACKFILL') else [start] if mode=='global' else [2,3,4] if mode=='market' else range(len(phases))):
                phase=phases[index]
                subprocess.run([sys.executable,'run_all.py','--group',phase],cwd=ROOT/'india',env=env,check=True,timeout=6500)
                with sqlite3.connect(path) as local: state=warehouse.publish(local,state,next_phase=start if mode=='market' or (mode=='global' and index!=start) else (index+1)%len(phases))
                (evidence/'india_manifest.json').write_text(json.dumps(state,indent=2))
            if mode=='market':
                warehouse.guard()
                from bigquery_pilot.full_sweep import run as sweep
                sweep(prices_only=True)
            if mode=='global':
                warehouse.guard()
                subprocess.run([sys.executable,'-m','bigquery_pilot.full_sweep'],cwd=ROOT,check=True,timeout=10800)
        (evidence/'india_manifest.json').write_text(json.dumps(state,indent=2))
        db.close()

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('mode',choices=['migrate','verify','india','global','market']); run(p.parse_args().mode)
