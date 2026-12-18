"""Run with Python 3.10+ in extracted evidence/ or pass the full local ZIP as an argument."""
from collections import Counter, defaultdict
import io,csv,json,zipfile,sys,hashlib
from pathlib import Path
if not __debug__:raise RuntimeError('Run without -O')
if len(sys.argv)>1:
    z=zipfile.ZipFile(sys.argv[1])
    read=z.read
else:
    read=lambda p:(Path(__file__).resolve().parents[1]/p).read_bytes()
def rows(name):
    return list(csv.DictReader(io.StringIO(read(name+'.csv').decode('utf-8-sig'))))
def check(x,y):assert x==y,(x,y)
for p,v in json.loads(read('publication-manifest.json'))['files'].items():
    b=read(p)
    check([len(b),hashlib.sha256(b).hexdigest()],[v['bytes'],v['sha256']])
pairs=rows('judge/pairs')
individual='individual-explanation'
bills={r['changeId']:r['billId'] for r in rows('readable-changes')}
items={(r['speechID'],r['changeId']):(r['recordScope'],r['sourceAssessment']) for r in pairs}
check(len(items),167)
def counts(d):
    groups=defaultdict(list)
    for (s,c),(v,w) in d.items():groups[s].append(w)
    many=[x for x in groups.values() if len(x)>1]
    return [len(d),len(groups),len(many),sum(len(set(x))>1 for x in many),
        sum(individual in x and len(set(x))>1 for x in many),
        sum(v=='individual' and w!=individual for v,w in d.values()),
        sum(v!='individual' and w==individual for v,w in d.values())]
for row in rows('evidence/omit'):
    check(counts({k:v for k,v in items.items() if bills[k[1]]!=row['excludedBill']}),list(map(int,list(row.values())[1:])))
rev=rows('evidence/reverse')
check({r['changeId'] for r in rev},set(bills))
for r in rev:
    w=Counter(t for (s,c),(_,t) in items.items() if c==r['changeId'])
    check([sum(w.values()),len(w),int(individual in w and len(w)>1),w[individual],w['package-explanation'],w['context-only'],w['description-only']],list(map(int,list(r.values())[2:])))
summary=json.loads(read('evidence/study.json'))
links=rows('evidence/links')
check(Counter(r['status'] for r in links),summary['reconciliation'])
for scenario,expected in summary['sensitivity'].items():
    data=items.copy()
    if scenario in ('alternate','both'):
        k=('121704601X00620250304_006','217-kaku-3-repayment-period')
        data[k]=data[k][0],'package-explanation'
    if scenario in ('medical','both'):
        k=('121904260X00520251126_315','217-kaku-21-advice')
        data[k]=data[k][0],individual
    if scenario=='extended':
        for r in links:
            if r['status']=='additional':data[r['speechIDs'],r['changeId']]=r['recordScope'],r['sourceAssessment']
    check(counts(data),expected)
    print(scenario,counts(data))
print('PASS: byte checks, 28 omissions, 95 changes, 213 links, 5 scenarios')
