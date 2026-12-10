"""Add navigation without replacing the deployed app or other patches."""
from pathlib import Path

def install(path):
    p=Path(path);s=p.read_text()
    if 'from frontend.correlation import render' in s:return False
    old="['country','asset','sector','factor','holdings'] if scope=='Global' else ['asset','sector','factor','holdings','flow','attribution']"
    new="['country','asset','sector','factor','holdings','correlation'] if scope=='Global' else ['asset','sector','factor','holdings','flow','attribution','correlation']"
    marker="    if cat=='attribution':"
    if old not in s or marker not in s:raise RuntimeError('Navigation differs from reviewed source; no changes written')
    s=s.replace(old,new,1).replace("format_func=lambda x:'Leadership & Attribution'", "format_func=lambda x:'Correlation & Relationships' if x=='correlation' else 'Leadership & Attribution'",1).replace(marker,"    if cat=='correlation':\n        from frontend.correlation import render\n        render(r,ref,m,scope);st.stop()\n"+marker,1)
    compile(s,str(p),'exec');p.write_text(s);return True
if __name__=='__main__':print('Navigation installed' if install('frontend/app.py') else 'Already installed')
