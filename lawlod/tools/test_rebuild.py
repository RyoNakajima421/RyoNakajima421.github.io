#!/usr/bin/env python3
"""Public-data historical holdout, graph equivalence and fail-closed tests."""
import argparse,copy,json,tempfile
from pathlib import Path
from rdflib import Graph
import rebuild_public as r

def run(base,receipt):
    source_sha=r.verify_manifest(base);d=r.load(base);g,m=r.graphs(d)
    assert set(g)==set(Graph().parse(base/'core.nt',format='nt'))
    assert set(m)==set(Graph().parse(base/'law-amendment-linked.ttl',format='turtle'))==set(Graph().parse(base/'law-amendment-linked.jsonld',format='json-ld'))
    bs={x['billId'] for x in d['bills.csv'] if x['enactedSession']=='221'}
    cs={x['changeId'] for x in d['changes.csv'] if x['billId'] in bs}
    delta={n:[] for n in r.FIELDS};prior={n:[] for n in r.FIELDS}
    prior_src={x['sourceId'] for x in d['links.csv'] if x['changeId'] not in cs};prior_reasons={x['sourceId'] for x in d['links.csv'] if x['changeId'] not in cs and x['role']=='reason'}
    withheld_src={x['sourceId'] for x in d['links.csv'] if x['changeId'] in cs};withheld_reasons={x['sourceId'] for x in d['links.csv'] if x['changeId'] in cs and x['role']=='reason'}
    # Shared sources may occur in both; merge must preserve byte-equivalent rows.
    for n,rows in d.items():
        for x in rows:
            if n in ('sources.csv','reason-sources.csv'):
                keep=x['sourceId'] in (prior_src if n=='sources.csv' else prior_reasons) or x['sourceId'] not in (withheld_src if n=='sources.csv' else withheld_reasons)
                take=x['sourceId'] in (withheld_src if n=='sources.csv' else withheld_reasons)
                if keep:prior[n].append(x)
                if take:delta[n].append(x)
            else:
                take=x['changeId'] in cs if 'changeId' in x else x['billId'] in bs
                (delta if take else prior)[n].append(x)
    review=dict(schemaVersion=1,mode='historical-replay',publicationAuthorized=False,sourceIdentityReviewed=True,reasonScopeReviewed=True,privacyAndRightsScreened=True,noRawQuotationFields=True,scopeNote='Previously distributed, reviewed public rows from the held-out 221st Diet; no new legal or rights certification.')
    restored=r.append(prior,delta,review);assert all(r.idx(restored,n)==r.idx(d,n) for n in r.FIELDS)
    gg,mm=r.graphs(restored);assert set(g)==set(gg) and set(m)==set(mm)
    tests=[]
    def rejected(name,mod):
        x=copy.deepcopy(delta);v=copy.deepcopy(review);mod(x,v)
        try:r.append(prior,x,v)
        except ValueError:tests.append(name);return
        raise AssertionError('invalid input accepted '+name)
    rejected('no review',lambda x,v:v.update(reasonScopeReviewed=False))
    rejected('duplicate row',lambda x,v:x['changes.csv'].append(dict(x['changes.csv'][0])))
    rejected('conflicting existing bill',lambda x,v:x['bills.csv'].append({**prior['bills.csv'][0],'amendment':'yes' if prior['bills.csv'][0]['amendment']=='no' else 'no'}))
    rejected('unknown source',lambda x,v:x['links.csv'][0].update(sourceId='MISSING'))
    rejected('missing primary evidence',lambda x,v:x['links.csv'].remove(next(z for z in x['links.csv'] if z['role']=='reviewOriginal')))
    rejected('credential URL',lambda x,v:x['sources.csv'][0].update(sourceURL='https://www.shugiin.go.jp/?token=SECRET'))
    rejected('CSV formula',lambda x,v:x['readable-changes.csv'][0].update(title='=1+1'))
    rejected('false causal certification',lambda x,v:x['reason-sources.csv'][0].update(causalCertification='certified'))
    rejected('wrong reason scope',lambda x,v:x['readable-changes.csv'][0].update(scope='not-a-scope'))
    rejected('component missing',lambda x,v:x['component-review.csv'].remove(next(z for z in x['component-review.csv'] if z['component']=='1')))
    # Exercise the complete output writer and verify every generated file and exact graphs.
    with tempfile.TemporaryDirectory() as t:
        root=Path(t);old=root/'prior';r.build(prior,old,{'mode':'historical-holdout'});base_sha=r.verify_manifest(old)
        nd=root/'delta';nd.mkdir()
        for n,rows in delta.items():r.write(nd/n,rows,r.FIELDS[n])
        review.update(baseManifestSha256=base_sha,deltaSha256={n:r.sha(nd/n) for n in r.FIELDS});r.dump(nd/'review.json',review)
        import subprocess,sys
        out=root/'restored';subprocess.run([sys.executable,str(Path(r.__file__).resolve()),str(old),str(out),'--append',str(nd),'--review',str(nd/'review.json')],check=True)
        r.verify_manifest(out);assert set(Graph().parse(out/'core.nt',format='nt'))==set(g);assert set(Graph().parse(out/'law-amendment-linked.ttl',format='turtle'))==set(m);assert set(Graph().parse(out/'law-amendment-linked.jsonld',format='json-ld'))==set(m)
        for n in r.FIELDS:assert r.idx(r.load(out),n)==r.idx(d,n)
        original=(nd/'review.json').read_text();v=json.loads(original);v['baseManifestSha256']='0'*64;r.dump(nd/'review.json',v)
        bad=subprocess.run([sys.executable,str(Path(r.__file__).resolve()),str(old),str(root/'bad'),'--append',str(nd),'--review',str(nd/'review.json')],capture_output=True);assert bad.returncode!=0 and not (root/'bad').exists();tests.append('review hash binding')
    receipt.parent.mkdir(parents=True,exist_ok=True);r.dump(receipt,{'scope':'Public tables only; historical holdout/replay of real records, not collection of a new session or independent rights approval','sourceManifestSha256':source_sha,'baselineCounts':{'coreTriples':len(g),'mainTriples':len(m)},'withheld':{n:len(v) for n,v in delta.items()},'priorBills':len(prior['bills.csv']),'priorChanges':len(prior['changes.csv']),'restoredBills':len(d['bills.csv']),'restoredChanges':len(d['changes.csv']),'restoredMainGraphDifferences':0,'restoredCoreGraphDifferences':0,'allEightTableKeyedRowsEqual':True,'generatedManifestVerified':True,'negativeTestsPassed':tests,'publicationAuthorized':False})
    print(receipt.read_text())
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('base',type=Path);a.add_argument('receipt',type=Path);x=a.parse_args();run(x.base,x.receipt)
