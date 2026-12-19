"""从 NCBI 官方接口（E-utilities、ID Converter）拉出题材料，只存文件，不打印内容。每秒不超过 2 次请求。"""
import json, random, re, time, urllib.parse, urllib.request
from pathlib import Path
E='https://eutils.ncbi.nlm.nih.gov/entrez/eutils/'; W=Path(__file__).parent/'raw'; W.mkdir(exist_ok=True); t0=time.time()
def g(u,get=False,**q):
    q=urllib.parse.urlencode(q)
    if get: u,q=u+'?'+q,None
    else: q=q.encode()
    for k in range(2):
        time.sleep(.5)
        try: return urllib.request.urlopen(urllib.request.Request(u,q,headers={'User-Agent':'literature-check'}),timeout=60).read().decode('utf8')
        except Exception as e: err=repr(e)[:80]
    print('失败',err,flush=True); return ''
def ids(term,n):
    r=g(E+'esearch.fcgi',db='pmc',term=term,retmax=n,retmode='json',sort='pub_date'); return json.loads(r)['esearchresult']['idlist'] if r else []
def full(L,k=12):
    for i in range(0,len(L),k):
        for a in re.findall(r'<article\b[^>]*>.*?</article>',g(E+'efetch.fcgi',db='pmc',id=','.join(L[i:i+k])),re.S): yield a
text=lambda x:re.sub(r'\s+',' ',re.sub(r'<[^>]+>',' ',x))
DOI=r'10\.\d{4,9}/[^\s"<>;,)]+[\w]'
own=lambda a:(re.search(r'<article-id pub-id-type="doi">([^<]+)',a) or [0,''])[1]
cand=[]
for y in (2025,2024,2023,2022): cand+=ids(f'("Author Correction"[Title] OR "Correction to"[Title]) AND (participants[Body - All Words] OR patients[Body - All Words]) AND {y}[pdat] AND cc_by_license[filter]',90)
random.Random(1).shuffle(cand); print('候选',len(cand),flush=True)
want={}
for a in full(cand,30):
    b=text(a); d=own(a)
    if not re.search(r'should (?:be|read|have)|now reads?|originally|incorrect|erroneous|error',b,re.I) or len(re.findall(r'\d',b))<40: continue
    o=[x for x in re.findall(DOI,a) if x.lower()!=d.lower()]
    if o: want.setdefault(o[0].lower(),a)
print('能用的更正通知',len(want),flush=True)
ks=list(want)[:110]; m={}
for i in range(0,len(ks),25):
    r=g('https://pmc.ncbi.nlm.nih.gov/tools/idconv/api/v1/articles/',get=True,ids=','.join(ks[i:i+25]),format='json',idtype='doi')
    for x in json.loads(r or '{}').get('records',[]):
        if x.get('pmcid'): m[x['pmcid'][3:]]=x['doi'].lower()
print('找到原论文',len(m),flush=True)
pairs=[]; js=set()
for a in full(list(m)):
    c=want.get(own(a).lower())
    if not c or len(pairs)>=50 or '<body' not in a: continue
    i=len(pairs)+1; j=(re.search(r'<journal-title>([^<]+)',a) or [0,''])[1]; y=(re.search(r'<pub-date.*?<year>(\d+)',a,re.S) or [0,''])[1]
    (W/f'c{i:02d}_correction.xml').write_text(c,'utf8'); (W/f'c{i:02d}_original.xml').write_text(a,'utf8'); pairs.append({'i':i,'doi':own(a),'journal':j,'year':y}); js.add((j,y))
(W/'pairs.json').write_text(json.dumps(pairs,ensure_ascii=False),'utf8'); print('更正论文',len(pairs),'对',flush=True)
js=sorted(js); random.Random(7).shuffle(js); L=[]
for j,y in js[:14]: L+=ids(f'"{j}"[Journal] AND {y}[pdat] AND participants[Abstract] AND cc_by_license[filter]',5)[1:4]
n=0; have={p['doi'].lower() for p in pairs}
for a in full(L):
    if '<body' in a and own(a).lower() not in have and not re.search('correction-forward|corrected-article|article-type="correction"',a): n+=1; (W/f'n{n:02d}.xml').write_text(a,'utf8')
print('正常论文',n,'篇；用时',round(time.time()-t0),'秒')
