"""把两轮盲测当时 Spark 发出的核对请求原样交给现在的插件，看结论变没变。在作品目录里运行，需要 pypdf。"""
import json,sys,pypdf,re
sys.dont_write_bytecode=True
sys.path.insert(0,'plugins/duigeshu/server'); import mcp_server as m
from evidence import Paper
def run(pdf,trace):
    print('\n'+pdf)
    pages=[p.extract_text() for p in pypdf.PdfReader(pdf).pages]
    d=json.load(open(trace,encoding='utf8'))['步骤']
    ids={}; old={}
    m.DESK.put_doc('题集.pdf',b'x','.pdf'); did=m.DESK.doc_id; m.DESK.paper=Paper('题集.pdf','x',pages)
    last=None
    for i,s in enumerate(d):
        if s['类型']=='工具返回' and 'circle_id' in s['内容'] and '同一行' in s['内容']:
            q=re.search(r'\\?"circle_id\\?": (\d+).*?圈里的字\\?": \\?"(.*?)\\?", \\?"同一行\\?": \\?"(.*?)\\?", \\?"同一列上方\\?": \\?"(.*?)\\?", \\?"前后文\\?": \\?"(.*?)\\?", \\?"来源',s['内容'],re.S)
            c=m.DESK.add_circle(dict(doc=did,page=1,box=[0,0,1,1],path=[[0,0]],inside=q[2],row=q[3],column=q[4],context=q[5])); ids[int(q[1])]=c['id']
        if s['类型']=='调用工具' and 'check_number' in s['工具']:
            a=json.loads(s['参数']); cid=a.get('circle_id'); a['circle_id']=ids.get(cid,cid)
            o=re.search(r'\\?"结果\\?": \\?"(.*?)\\?"',d[i+1]['内容']) if i+1<len(d) else None
            try: r=m.check_number(**a); n=r['结果']+(' 要重读' if r['要求重读'] else '')
            except Exception as e: n='拒绝：'+str(e)[:90]
            print(cid,a['kind'],a.get('reported'),'| 当时',o and o[1],'| 新版',n)
run('盲测/题集.pdf','实据/2026-12-18_盲测/轨迹.json')
for x in 'AB': run(f'盲测二/题集{x}.pdf',f'盲测二/轨迹_题集{x}.json')
