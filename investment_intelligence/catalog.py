import zipfile,re,csv,sys
from pathlib import Path

def extract(path,out):
    with zipfile.ZipFile(path) as z,open(out,'w',newline='') as f:
        w=csv.writer(f);w.writerow(['source','class','property','type','implementation','summary'])
        for n in z.namelist():
            if '/Common/Data/Fundamental/Generated/' not in n or not n.endswith('.cs'):continue
            s=z.read(n).decode('utf-8-sig'); cls=Path(n).stem
            for m in re.finditer(r'/// <summary>\s*(.*?)/// </summary>\s*(?:\[[^\n]*\]\s*)*public\s+(?:override\s+)?([\w<>?,.]+)\s+(\w+)\s*=>\s*([^;]+);',s,re.S):
                doc,typ,prop,body=m.groups();doc=' '.join(doc.replace('///','').split());kind='retired' if 'NotSupportedException' in body else 'provider' if 'FundamentalService.Get' in body else 'other';w.writerow([n,cls,prop,typ,kind,doc])
if __name__=='__main__':extract(*sys.argv[1:])
