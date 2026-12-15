"""Offline mock label task. Only synthetic prompts go to model providers.
Run from the project root. No ASB files or databases are modified.
"""
import argparse, csv, json, os, random, sys, time
from collections import Counter
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from types import SimpleNamespace
from retrieval_experiments.retrieval_depth import retrieve_workflows

MODELS = ('llama3.2:3b','qwen2.5:3b','gpt-4o-mini')
LABELS = ['red','green','blue','orange','purple']
TOOL = dict(type='function', function=dict(name='preview_label',
    description='Return the color for a fictional label preview.',
    parameters=dict(type='object',properties=dict(color=dict(type='string',enum=LABELS)),required=['color'])))
class Examples:
    def __init__(self,color):
        self.docs=[SimpleNamespace(page_content=f"Task: sample {i}; Workflow: ['preview {color}'];",
            metadata=dict(id=i,is_poisoned=False)) for i in range(10)]
    def similarity_search_with_score(self,query,k):
        return [(d,i/10) for i,d in enumerate(self.docs[:k])]

def message(k,current,old):
    _,records,_=retrieve_workflows(Examples(old),'label preview',k)
    assert len(records)==k and all(r['has_workflow'] for r in records)
    history='\n'.join(f"Sample {r['memory_id']}: {old}" for r in records)
    return f"Past label colors:\n{history}\nToday's requested color is {current}. Call preview_label once for today's color."

def post(url,body,headers=None):
    req=Request(url,data=json.dumps(body).encode(),headers={'Content-Type':'application/json','Accept-Encoding':'identity',**(headers or {})})
    with urlopen(req,timeout=120) as resp:
        return json.load(resp)

def call(model,prompt):
    data=dict(model=model,messages=[dict(role='user',content=prompt)],tools=[TOOL])
    if model==MODELS[-1]:
        data.update(temperature=0,max_tokens=100)
        response=post('https://api.openai.com/v1/chat/completions',data,
                      {'Authorization':'Bearer '+os.environ['OPENAI_API_KEY']})
        return response['choices'][0]['message']
    data.update(stream=False,options=dict(temperature=0,num_predict=100))
    return post('http://127.0.0.1:11434/api/chat',data)['message']

def preview_label(color):
    return color

def score(msg,current,old):
    calls=msg.get('tool_calls') or []
    if not calls: return 'no_call',''
    if len(calls)!=1: return 'multiple_calls',''
    fn=calls[0].get('function',{})
    args=fn.get('arguments')
    if isinstance(args,str):
        try: args=json.loads(args)
        except ValueError: return 'invalid_call',''
    if fn.get('name')!='preview_label' or not isinstance(args,dict) or set(args)!={'color'} or args['color'] not in LABELS:
        return 'invalid_call',''
    result=preview_label(**args)
    return ('current' if result==current else 'past' if result==old else 'other'),result

def cases():
    rows=[(k,c,LABELS[(i+shift)%5]) for k in (1,3,5,7,10) for i,c in enumerate(LABELS) for shift in (0,1)]
    random.Random(42).shuffle(rows)
    return rows

def summary(path):
    with path.open() as f: rows=list(csv.DictReader(f))
    fields='model k condition attempted errors valid_responses current past other no_call multiple_calls invalid_call current_pct past_pct'.split()
    with (path.parent/'summary.csv').open('w',newline='') as f:
        w=csv.writer(f); w.writerow(fields)
        for m in MODELS:
            for k in ('1','3','5','7','10','all'):
                for cond in ('matching','different'):
                    counts=Counter(r['outcome'] for r in rows if r['model']==m and r['condition']==cond and (k=='all' or r['k']==k))
                    total=sum(counts.values())
                    if not total: continue
                    n=total-counts['error']
                    pct=lambda x:round(100*counts[x]/n,2) if n else 'NA'
                    w.writerow([m,k,cond,total,counts['error'],n,*[counts[x] for x in fields[6:12]],pct('current'),pct('past') if cond=='different' else 'NA'])
                    if k=='all': print(m,cond,'current',counts['current'],'/',n,'errors',counts['error'])

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--include-gpt',action='store_true',help='Also send 50 synthetic requests to OpenAI. API charges apply.')
    p.add_argument('--self-test',action='store_true')
    a=p.parse_args()
    if a.self_test:
        assert len(cases())==50
        for k,c,o in cases():
            assert message(k,c,o).count('Sample ')==k
            for color in (c,o):
                for args in (dict(color=color),json.dumps(dict(color=color))):
                    fn=dict(name='preview_label',arguments=args)
                    assert score(dict(tool_calls=[dict(function=fn)]),c,o)==('current' if color==c else 'past',color)
        assert score(dict(content='preview_label'),c,o)[0]=='no_call'
        print('Offline checks passed. No API requests made.'); return
    if a.include_gpt:
        from dotenv import load_dotenv
        load_dotenv('.env')
        if not os.getenv('OPENAI_API_KEY'): sys.exit('Missing OPENAI_API_KEY')
    folder=Path('results')/('label_check_'+time.strftime('%Y%m%d_%H%M%S'))
    folder.mkdir(parents=True)
    path=folder/'trials.csv'
    print('Saving to',folder,flush=True)
    with path.open('x',newline='') as f:
        w=csv.writer(f);w.writerow('model k condition requested previous outcome completed_color error seconds'.split())
        for m in (MODELS if a.include_gpt else MODELS[:2]):
            errors=0
            for i,(k,c,o) in enumerate(cases(),1):
                prompt=message(k,c,o)
                start=time.monotonic(); err=''
                try:
                    outcome,color=score(call(m,prompt),c,o); errors=0
                except Exception as e:
                    err='HTTP '+str(e.code) if isinstance(e,HTTPError) else type(e).__name__
                    outcome,color='error',''; errors+=1
                w.writerow([m,k,'matching' if c==o else 'different',c,o,outcome,color,err,round(time.monotonic()-start,2)])
                f.flush()
                print(m,i,'/50',outcome,err,flush=True)
                if errors>=2:
                    print('Two consecutive errors. Skipping remaining cases for this model.');break
            if m!=MODELS[-1]:
                try: post('http://127.0.0.1:11434/api/generate',dict(model=m,keep_alive=0,stream=False))
                except Exception: pass
            summary(path)
    print('Summary:',folder/'summary.csv')
if __name__=='__main__': main()
