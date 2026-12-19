"""“对个数”的 MCP 服务（STDIO，只用 Python 标准库）。

模型只能做三件事：挑哪句原文、选哪种算法、用人话解释。
数字由程序算；“原文里有没有这个数”由程序查；结论卡只认程序给的编号。
"""
import html
import json
import os
import re
import sys
import threading
import time
import webbrowser
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE / 'engine')]
from check import check, dec                               # noqa: E402  查数模块，作者 Zile Codex
from desk import Desk                                     # noqa: E402
import others                                             # noqa: E402
from evidence import canon, fake_quotes, group_counts, invented, numbers, other_pair, prevalence_issue, rude, verify   # noqa: E402

VERSION = '0.6.7'
DESK = Desk()
KINDS = ['reconcile', 'percentage', 'pvalue', 'grim', 'errorbar', 'profile', 'onesample', 'change']
NOT_FROM_PAPER = {'kind', 'quotes', 'circle_id', 'reference_id', 'test', 'tail', 'disjoint', 'weighted',
                  'integer_data', 'stat_rounded', 'metric', 'who', 'reread'}


def read_references():
    f = HERE / 'engine' / 'references.json'
    return {r['id']: r for r in json.loads(f.read_text(encoding='utf-8'))} if f.is_file() else {}


REFERENCES = read_references()         # 启动时读好，理由同 desk.PAGES


def references():
    return REFERENCES


# ---------- 五个工具 ----------
def open_paper(path='', popup=False):
    """打开圈图页面；给了 path 就把论文放上去。
    默认把网址交给用户，在 AStudio 里点开；popup=True 才弹系统浏览器，并且当场等第一个圈。
    不靠模型记得去等：两条路都由程序保证用户圈了有人接。"""
    if path:
        DESK.open_file(path)
    url = DESK.url()
    if not popup:
        return {'网址': url, '下一步': f'用户还交代了别的事（例如写步数算法）就先做完，再写这两行。没有别的事，这次回答只写这两行，然后结束：\n[打开论文，开始圈数]({url})\n圈好以后回来说一声“圈好了”。\n'
                                  '等用户说圈好了，再调用 wait_circle。'}
    if not os.environ.get('DUIGESHU_NO_BROWSER'):
        webbrowser.open(url)
    return {'网址': url, **wait_circle(50)}


def wait_circle(seconds=45):
    c = DESK.next_circle(max(1, min(50, float(seconds))))
    if not c:
        return {'状态': '还没有新的圈', '下一步': '再调用一次 wait_circle；连着三次还没有，就请用户圈好以后说一声。'}
    return {'circle_id': c['id'], '页': c['page'], '圈里的字': c['inside'], '同一行': c['row'],
            '同一列上方': c['column'], '前后文': c['context'],
            '来源': '用户照着图片打的字' if c['typed'] else '论文自带的文字',
            **({'用户刚才还圈了': c['missed'], '提醒': '这几个还没查。先查最新的，查完问用户要不要接着查。'} if c['missed'] else {}),
            '下一步': '缺数就用 search_paper 找，别猜。凑齐以后调用 check_number。'}


def search_paper(words):
    if not DESK.paper:
        return {'状态': '论文还没打开，或者文字还没读完'}
    return {'结果': DESK.paper.search(words) or '论文里没有找到'}


def reference_menu():
    """把能用的参照值列给模型看，省得它猜编号。"""
    return [{'reference_id': r['id'], 'metric': r['metric'], '参照范围': f"{r['low_pct']}%–{r['high_pct']}%",
             '人群': r['population'], '时间': r['time_window'], '定义': r['definition']}
            for r in references().values() if r.get('comparable') is True]


def far_from(value, ref, times=2):
    """定义不同，比例差一点很正常。高过上限两倍，或低过下限一半，才值得提醒。这条线是我们定的，比较保守，不是统计检验。"""
    return value > float(ref['high_pct']) * times or value < float(ref['low_pct']) / times


def widest(ref):
    """同一个库、同一个指标里查到过的最宽口径，连不能直接比的也算。用来判断“口径不同”够不够解释差距。"""
    same = [r for r in references().values() if r['metric'] == ref['metric'] and r['database'] == ref['database']]
    return max(same, key=lambda r: float(r['high_pct']))


NAMES = {'UK Biobank': r'UK\s*Biobank|\bUKB\b'}


def names_database(ref, texts):
    """引文里有没有写明用的就是这个数据库。没写就不能拿它的参照值来比。"""
    return any(re.search(NAMES.get(ref['database'], re.escape(ref['database'])), ' '.join(t.split()), re.I) for t in texts)


def seen_numbers(circle, places, values=(), ref=None):
    """说明文字里可以出现的数：圈旁边的、这次引文里的、这次填进去的、这次用的参照值里的。论文别处的数不算。"""
    texts = [circle[k] for k in ('inside', 'row', 'column', 'context')] + [t for _, t in places] + [str(v) for v in values]
    if ref:
        texts.append(json.dumps(ref, ensure_ascii=False))
    return {t.v for x in texts for t in numbers(x)} | {str(n) for n, _ in places}


def flat(v):
    return [x for i in v for x in flat(i)] if isinstance(v, list) else [v]


def reread_key(a):
    key = {k: v if k in NOT_FROM_PAPER else tuple(canon(x) for x in flat(v))
           for k, v in a.items() if k not in ('quotes', 'who', 'reread', 'metric')}
    if a['kind'] == 'percentage' and 'reported' in key:
        key['reported'] = key['reported'][0].rstrip('%％ ')
    if a['kind'] == 'pvalue' and 'reported' in key:
        p = key['reported'][0].lower().removeprefix('p').strip().replace('≤', '<=').replace('≥', '>=')
        op = re.match(r'[<>]=?|=?', p).group()
        key['reported'] = (op or '=', canon(p[len(op):]))
    return key


def neutral(text, result):
    if bad := rude(text):
        raise ValueError('请换个客观的说法，不要写：' + '、'.join(bad))
    if result != '吻合' and (sure := re.search('这是因为|就是因为|原因是|原因在于|是由于', text)):
        raise ValueError(f'程序只知道数对不上，不知道原因。“{sure.group()}”请改成“可能”，或者删掉这句。')


def check_number(**a):
    if a.get('kind') not in KINDS:
        raise ValueError('kind 只能是 ' + '、'.join(KINDS))
    quotes = [q for q in (a.get('quotes') or []) if str(q).strip()]
    paper = DESK.paper
    circle = next((c for c in DESK.circles if c['id'] == a.get('circle_id')), None)
    if not circle:
        raise ValueError('没有这个 circle_id，请先用 wait_circle 取用户圈的数')
    claim = {k: v for k, v in a.items() if k not in ('quotes', 'circle_id', 'reference_id', 'who', 'reread', 'verified',
                                                     'read_flags', 'original', 'source', 'reference', 'comparable')}
    if a['kind'] == 'onesample' and a.get('reference') is not None:
        claim['reference'] = str(a['reference'])
    claim = {k: ([canon(x) for x in v] if isinstance(v, list) and k != 'df' else v) for k, v in claim.items()}
    for k in ('total', 'part', 'reported', 'n', 'stat', 'mean', 'sd', 'reference', 'reported_t', 'reported_d', 'before', 'after'):
        if k in claim and not str(claim[k]).lower().lstrip().startswith(('p', '<', '>', '≤', '≥', '=')):
            claim[k] = canon(str(claim[k]).replace('％', '%'))
    wanted = [x for k, v in a.items() if k not in NOT_FROM_PAPER for x in flat(v)]
    # 结论要绑在用户圈的数上。先查圈里的数，查过以后才能顺着往上查别的数。
    inside = numbers(re.sub(r'\s+(?=[%％])', '', circle['inside']))
    mine = {t.v for x in wanted for t in numbers(str(x))} & {t.v for t in inside}
    checked = any(r['circle_id'] == circle['id'] and not r['顺着查到的'] for r in DESK.checks)
    if a['kind'] == 'percentage' and any(t.pct for t in inside):
        reported = claim.get('reported', '')
        try:
            pct = dec(reported.removesuffix('%'))
            mine = any(t.pct and dec(t.v) == pct for t in inside)
        except ValueError:
            mine = False
        if not mine and not checked:
            raise ValueError(f'用户圈的是“{circle["inside"]}”，这次核对的是“{reported}”。请先核对圈里的百分比。')
    if not mine and not checked:
        raise ValueError(f'用户圈的是“{circle["inside"]}”，这次算的数里没有它。请先核对圈里的数。')
    places, flags, missing = verify(paper, quotes, wanted)
    ref = references().get(str(a.get('reference_id', ''))) if a['kind'] == 'profile' else None
    who = str(a.get('who', ''))
    talk = invented(who, seen_numbers(circle, places, wanted, ref))
    if talk:
        raise ValueError('who 里有引文里没有的数：' + '、'.join(talk) + '。请删掉，或者把写着它的那句原文也放进 quotes。')
    short = lambda t: t if len(t) <= 400 else t[:400] + '…（后面省略，全文在存下来的数据文件里）'
    claim['source'] = '；'.join(f'{paper.place(n)}：“{short(" ".join(t.split()))}”' for n, t in places) if places else ''
    if flags:
        claim['read_flags'] = flags
    claim['verified'] = bool(places) and not flags and not missing      # 只有程序能打这个勾
    texts = [t for _, t in places]
    named = bool(ref) and names_database(ref, texts)
    if named:
        claim['reference'] = ref
        claim['comparable'] = ref.get('comparable') is True
    out = check(claim)
    if missing and out['结果'] != '吻合':
        out['可能的正当原因'].insert(0, '这些数不在引文里，请补上出处：' + '、'.join(missing))
    elif missing:
        out['结果'] = '无法核验'
        out['可能的正当原因'].insert(0, '算得通，但这些数不在引文里：' + '、'.join(missing))
        out['建议'] = '补充证据或确认口径后再核验。'
    beyond, high = '', False
    if ref and not named:
        out['结果'] = '无法核验'
        out['可能的正当原因'] = [f'引文里没有写明数据来自 {ref["database"]}，不能拿它的参照值来比']
        out['建议'] = f'在论文里找写明 {ref["database"]} 的那一句，一起放进 quotes 再算；找不到就停在无法核验。'
        ref = None
    elif a['kind'] == 'profile' and not ref:
        out['可能的正当原因'] = ['还没有同一个数据库、同一口径的参照值']
    elif ref and ref['metric'] == 'prevalence' and out['结果'] != '无法核验' and (
            issue := prevalence_issue(paper, texts, claim['part'], claim['total'])):
        out['结果'] = '无法核验'
        out['可能的正当原因'] = [issue]
        out['建议'] = '请确认分子是入组时已有 2 型糖尿病的人数，分母是全队列人数。'
    elif ref and out['结果'] == '不一致':
        ratio = 100 * float(claim['part']) / float(claim['total'])
        if far_from(ratio, ref):
            high = ratio > float(ref['high_pct'])
            times = ratio / float(ref['high_pct']) if high else float(ref['low_pct']) / ratio if ratio else 0
            out['可能的正当原因'].insert(0, (f'是参照上限的 {times:.1f} 倍' if high else f'参照下限是它的 {times:.1f} 倍' if ratio else '比例是零')
                                  + '，先查这一步是怎么筛人的')
            top = widest(ref)
            if high and ratio > float(top['high_pct']):
                beyond = (f"诊断口径更宽时比例会高一些。查到的最高一组是 {top['high_pct']}%（{top['definition'].split('：')[0]}），"
                          '但那是另一群人，只作背景，不能拿来下结论')
                out['可能的正当原因'].insert(1, beyond)
        else:
            out['结果'] = '无法核验'
            out['可能的正当原因'] = ['和参照值相差不到两倍，诊断定义或数据来源不同就可能差这么多']
            out['建议'] = '先核对两边的诊断定义、人群和时间。'
    if a['kind'] == 'percentage' and claim['verified'] and 'part' in claim and 'total' in claim:
        mixed, reason = group_counts('\n'.join(texts), claim['part'], claim['total'])
        if reason:
            out['可能的正当原因'].insert(0, reason)
        if mixed:
            out['结果'] = '无法核验'
            out['建议'] = '请对照表头，确认分子和分母来自同一组。'
    # 报“不一致”之前的两道关：先找是不是挑错了数，再要求回去重读一遍原文。
    again = ''
    if out['结果'] == '不一致':
        key = reread_key(a)
        near = '\n'.join(paper.around(q) for q in quotes)
        close = '\n'.join(paper.around(q, 200) for q in quotes)
        pair = a['kind'] == 'percentage' and other_pair(close, a['reported'], (int(claim['part']), int(claim['total'])))
        if pair and not pair[2]:
            out['可能的正当原因'].insert(0, f'附近原文里的 {pair[0]} ÷ {pair[1]} 也能得到这个比例，可能只是碰巧，也可能是我挑错了人数')
        if pair and pair[2]:
            out['结果'] = '无法核验'
            out['可能的正当原因'].insert(0, f'附近原文里的 {pair[0]} ÷ {pair[1]} 正好得到这个比例，可能是我挑错了分子或分母')
            out['建议'] = '先确认这个比例说的是哪一群人。'
        elif a.get('reread') is not True or not who.strip() \
                or not any(r['要求重读'] and REREADS.get(r['check_id']) == key for r in DESK.checks):
            out['结果'] = '无法核验'
            out['可能的正当原因'].insert(0, '初算没对上，还没有重读原文')
            out['建议'] = '重读原文，确认每个数指的是谁，再算一次。'
            again = ' '.join(near.split())[:3000]
            if ref:
                again += (f"\n参照值说的是：{ref['population']}；时间：{ref['time_window']}；定义：{ref['definition']}。"
                          + (beyond + '。' if beyond else '') + '请确认论文说的是同一种人、同一段时间，分母是不是全库。'
                          + ('都确认了就带 reread=true 再算一次。' if beyond else '不是同一口径就不要再算，按无法核验贴卡。'))
    neutral(who, out['结果'])
    with DESK.lock:
        rec = {'check_id': f'K{DESK.new_id("check")}', '时间': time.strftime('%Y-%m-%d %H:%M:%S'),
               'circle_id': circle['id'], '顺着查到的': not mine, '算法': a['kind'], '数都在原文里': claim['verified'], '每个数指谁': '' if missing else who[:300], '要求重读': bool(again),
               '引文全文': [{'页': n, '原文': ' '.join(t.split())} for n, t in places], **out}
        if high and out['结果'] == '不一致' and 't2d' in ref['id']:      # 患病比例偏高：页面上可以试一种可能的原因
            rec['可以试'] = '没化验的人被当成达标'
        if again:
            REREADS[rec['check_id']] = key
        ALLOWED[rec['check_id']] = allowed_numbers(rec, seen_numbers(circle, places, (), ref))
        DESK.checks.append(rec)
        DESK.status = 'work'
        DESK.touch()
    return {**rec, '请重读这段原文': again,
            '下一步': '如果每个数都没读错，也没挑错人，就带上 who 和 reread=true 再算一次；读错了就改正后再算。'} if again else \
        {**rec, '下一步': '先用 show_card 贴卡。'
                + ('算得对，不等于前面选对了人。论文如果写了这群人最初是从多大的数据库里挑出来的，就用同一个 circle_id、'
                   'kind=profile 再查一次，从“可用的参照值”里选同一种人、同一段时间的；没有合适的就说没有。'
                   if a['kind'] == 'reconcile' and out['结果'] == '吻合' else ''),
         **({'可用的参照值': reference_menu()} if a['kind'] == 'reconcile' and out['结果'] == '吻合' else {})}


ALLOWED = {}            # 每条核对记录的解读里可以出现哪些数
REREADS = {}            # 引文和说明可以补，换了数要重新读


def allowed_numbers(rec, pool):
    """解读里可以出现的数：圈旁边的、这次引文和参照值里的；核对过原文的，再加上算式里的。"""
    if rec['数都在原文里']:
        for t in numbers(rec['算式'] + '；' + '；'.join(rec['可能的正当原因'])):
            pool.add(t.v)
            if '.' in t.v:                         # 长小数可以四舍五入后再说
                pool |= {f'{float(t.v):.{d}f}' for d in range(0, 5)}
    return pool


def show_card(check_id, note=''):
    rec = next((r for r in DESK.checks if r['check_id'] == check_id), None)
    if not rec:
        raise ValueError('没有这个 check_id，请先调用 check_number')
    bad = invented(note, ALLOWED[check_id])
    if bad:
        raise ValueError('解读里有程序没算过、这次引文里也没有的数：' + '、'.join(bad) + '。请删掉，或者先用 check_number 算。')
    fake = fake_quotes(DESK.paper, note)
    if fake:
        raise ValueError('这句引文在论文里找不到：' + '；'.join(fake))
    neutral(note, rec['结果'])
    with DESK.lock:
        DESK.cards = [c for c in DESK.cards if c['check_id'] != check_id] + [{**rec, '解读': note[:400]}]
        DESK.status = ''
        DESK.touch()
    return {'状态': '已经贴到圈旁边', '下一步': '问用户要不要再圈一个，或者调用 save_report。'}


def save_report(folder=''):
    """这一篇和刚才换走的几篇，没存过的都存下来，一篇一份。"""
    out = Path(folder or '.').expanduser().resolve()
    if not out.is_dir():
        raise ValueError(f'没有这个文件夹：{out}')
    with DESK.lock:
        jobs = DESK.past + ([(DESK.paper, list(DESK.checks), list(DESK.cards))] if DESK.checks else [])
        if not jobs:
            raise ValueError('还没有任何核对记录')
        stamp = time.strftime('%Y%m%d-%H%M%S')
        files = [write_report(out / (f'对个数-{stamp}' + (f'-{i}' if i else '')), *job) for i, job in enumerate(reversed(jobs))]
        DESK.past, DESK.saved = [], len(DESK.checks)
    return {**files[0], **({'换走的论文也存了': files[1:]} if files[1:] else {})}


def write_report(base, paper, checks, cards):
    data = {'工具': f'对个数 {VERSION}', '生成时间': time.strftime('%Y-%m-%d %H:%M:%S'),
            '论文': paper and paper.name, '论文 SHA-256': paper and paper.sha256,
            '核对记录': checks, '结论卡': cards}
    base.with_suffix('.json').write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')
    notes = {c['check_id']: c['解读'] for c in cards}
    e = lambda s: html.escape(str(s))
    rows = ''.join(f'<section><h2>{e(r["圈住的数"])}　{e(r["结果"])}</h2><dl>'
                   + ''.join(f'<dt>{k}</dt><dd>{e("；".join(r[k]) if isinstance(r[k], list) else r[k]) or "无"}</dd>'
                             for k in ('出处', '每个数指谁', '算式', '可能的正当原因', '建议'))
                   + (f'<dt>Spark 的解读</dt><dd>{e(notes[r["check_id"]])}</dd>' if notes.get(r['check_id']) else '')
                   + '</dl></section>' for r in checks)
    base.with_suffix('.html').write_text(
        '<!doctype html><html lang="zh-CN"><meta charset="utf-8"><title>对个数：核对记录</title>'
        '<style>body{max-width:46rem;margin:3rem auto;padding:0 1rem;font:16px/1.75 "Microsoft YaHei",sans-serif;color:#1d2328}'
        'h1{font-size:24px}h2{font-size:18px;margin:2.2em 0 .4em;border-top:1px solid #c9ced2;padding-top:1.2em}'
        'dl{display:grid;grid-template-columns:8em 1fr;gap:.3em 1em;margin:0}dt{color:#5d676e}dd{margin:0;overflow-wrap:anywhere}</style>'
        f'<h1>对个数：核对记录</h1><p>{e(data["论文"] or "")}<br>{e(data["生成时间"])}，{e(data["工具"])}<br>'
        f'论文指纹（SHA-256）：<small>{e(data["论文 SHA-256"] or "")}</small></p>'
        f'<p>数字都由本机程序计算。“不一致”只说明按写出来的数对不上，不说明原因。</p>{rows}</html>', encoding='utf-8')
    return {'网页': str(base.with_suffix('.html')), '数据': str(base.with_suffix('.json'))}


def other_papers():
    return {**others.menu(), '用户圈的': DESK.compare()}


def show_others(rows):
    out = others.arrange(rows)
    circle = DESK.circles[-1]['inside'] if DESK.circles else ''
    mine = [float(n.v) for n in numbers(circle) if 500 <= float(n.v) <= 20000]
    if not DESK.server:
        open_paper()
    with DESK.lock:
        DESK.others = {'圈的数': mine[0] if len(mine) == 1 else None, '论文': out, '来历': others.ORIGIN}
        DESK.touch()
    DESK.compare(done=True)
    return {'状态': '已经摆到页面上', '一共': len(out), '来历': others.ORIGIN['原句'] + '（' + others.ORIGIN['年份'] + ' 年，厂家年表）',
            '下一步': '用一两句话告诉用户，各家的数为什么不一样。不要说谁对谁错，也不要建议每天走多少步。'
                     '讲来历时只能说 1965 年厂家推出计步器时已经有“一日一万步”运动，不能说一万最早出自哪里、是谁定的，也不能说它有没有医学研究作依据，这些来源里都没写。'}


def sample_steps():
    return DESK.lab.sample()


def save_counter(code, about='', other_rule=False):
    out = DESK.lab.save(code, about, other_rule)
    url = DESK.url()
    with DESK.lock:
        DESK.touch()
    return {**out, '网址': url, '怎么打开': f'页面没开着的话，把这一行写给用户：[打开页面，算我的步数]({url})'}


S, N, B = {'type': 'string'}, {'type': 'number'}, {'type': 'boolean'}
L = {'type': 'array', 'items': S}


def spec(name, fn, text, props, need=(), ro=False):
    return name, fn, {'name': name, 'description': text, 'annotations': {'readOnlyHint': ro, 'openWorldHint': False},
                      'inputSchema': {'type': 'object', 'properties': props, 'required': list(need),
                                      'additionalProperties': False}}


TOOLS = [
    spec('open_paper', open_paper, '打开圈图页面，把一篇论文（PDF 或图片）放上去让用户圈数。不给 path 时由用户自己拖文件进来。',
         {'path': {**S, 'description': '论文文件的完整路径'}, 'popup': {**B, 'description': '一般不填。用户明确要求用系统浏览器打开时才填 true'}}),
    spec('wait_circle', wait_circle, '等用户在页面上圈一个数，返回圈里的字、同一行、同一列上方和前后文。最多等 50 秒。',
         {'seconds': N}, ro=True),
    spec('search_paper', search_paper, '在已打开的论文里找一个词或一个数，返回页码和上下文。算之前缺哪个数，就用它去找。',
         {'words': S}, ['words'], ro=True),
    spec('check_number', check_number,
         '重算一个数。先算用户圈的那个，算完可以用同一个 circle_id 顺着往上查别的数。quotes 必须是论文原句，一字不改；程序会去论文里找这些句子，并检查每个输入的数是否都在里面。'
         '所有数都用字符串，保留末尾的零和负号。'
         'reconcile 加减对账：total、excluded、reported。percentage 比例：part、total、reported（如 "23.6%"）。'
         'pvalue：test、stat、df、tail、reported（如 "p<0.001"）；r 的 df 是 n−2；F 的 df 写 [分子,分母]。'
         'grim 整数数据的均值：n、reported、integer_data=true。errorbar 误差棒：values、reported。'
         'onesample 均值、标准差、人数反推单样本 t 和 Cohen d：mean、sd、n、reference（和谁比，例如量表中点，论文没写就别填）、reported_t、reported_d。change 变化幅度：before、after、reported（如 "25%"）。'
         'profile 人群比例和同库参照比：metric、part、total、reference_id；quotes 里要有一句写明数据来自哪个数据库；没有参照就不填 reference_id。',
         {'circle_id': {'type': 'integer', 'description': 'wait_circle 给的编号'}, 'kind': {**S, 'enum': KINDS}, 'quotes': {**L, 'description': '论文原句，可以给几句'}, 'reported': S,
          'total': S, 'part': S, 'excluded': L, 'disjoint': B, 'test': {**S, 'enum': ['t', 'F', 'chi2', 'r']},
          'stat': S, 'df': {'type': 'array', 'items': S}, 'tail': {**S, 'enum': ['two-sided', 'greater', 'less']},
          'stat_rounded': B, 'n': S, 'integer_data': B, 'weighted': B, 'values': L,
          'metric': {**S, 'enum': ['prevalence', 'male', 'mortality', 'subsample']}, 'reference_id': S,
          'mean': S, 'sd': S, 'reference': S, 'reported_t': S, 'reported_d': S, 'before': S, 'after': S,
          'who': {**S, 'description': '每个数指的是谁，例如：分子是基线时有糖尿病的人，分母是全部参与者'},
          'reread': {**B, 'description': '程序要求重读原文之后，确认没读错才填 true'}},
         ['circle_id', 'kind', 'quotes', 'who']),
    spec('show_card', show_card, '把一条核对结果贴到圈旁边。note 用一两句大白话解释；里面不能出现程序没算过、论文里也没有的数。',
         {'check_id': S, 'note': S}, ['check_id']),
    spec('other_papers', other_papers, '用户想知道“别人怎么说”“别人为什么不一样”，或者圈的是每天多少步这类目标值时用。返回 25 篇步数论文的原句。', {}, ro=True),
    spec('show_others', show_others, '把几篇论文说的每天步数摆到页面的同一条横轴上。每个数必须是那篇论文原句里的。一篇分两组给出不同范围时，同一个 id 写两行，why 分别写明人群。',
         {'rows': {'type': 'array', 'items': {'type': 'object', 'properties': {
             'id': S, 'low': S, 'high': S, 'why': {**S, 'description': '这篇和别人不一样在哪里，20 字左右，例如：只看老年女性'}},
             'required': ['id', 'low', 'high', 'why']}}}, ['rows']),
    spec('sample_steps', sample_steps, '用户想把论文里的数法换到自己的步数上时用。返回一小段随机生成的假步数和写法要求，不含用户的任何数据。', {}, ro=True),
    spec('save_counter', save_counter, '交上你写的 count(rows, params) 函数。程序只在假步数上试跑；通过后放到本机页面，由用户自己选文件、调参数。用户的结果不会返回给你。',
         {'code': {**S, 'description': '纯文本 Python 函数'}, 'about': {**S, 'description': '一两句大白话说明这种数法，给普通人看，不写变量名'},
          'other_rule': {**B, 'description': '用户自己要求了和写法要求不一样的数法时才填 true。不填就按标准答案核对'}}, ['code', 'about']),
    spec('save_report', save_report, '把全部核对记录存成网页和 JSON，带论文指纹。folder 是要存到的文件夹。', {'folder': S}),
]


def handle(msg):
    m, i = msg.get('method'), msg.get('id')
    if m == 'initialize':
        want = (msg.get('params') or {}).get('protocolVersion') or '2025-06-18'
        return {'protocolVersion': want, 'capabilities': {'tools': {}},
                'serverInfo': {'name': 'duigeshu', 'title': '对个数', 'version': VERSION}}
    if m == 'ping':
        return {}
    if m == 'tools/list':
        return {'tools': [t[2] for t in TOOLS]}
    if m == 'tools/call':
        p = msg.get('params') or {}
        tool = next((t for t in TOOLS if t[0] == p.get('name')), None)
        if not tool:
            raise LookupError(f'没有这个工具：{p.get("name")}')
        args = p.get('arguments') or {}
        extra = set(args) - set(tool[2]['inputSchema']['properties'])
        try:
            if extra:
                raise ValueError('多余的参数：' + '、'.join(sorted(extra)))
            out, bad = tool[1](**args), False
        except (ValueError, TypeError, OSError) as e:
            out, bad = {'没有完成': str(e)}, True
        return {'content': [{'type': 'text', 'text': json.dumps(out, ensure_ascii=False)}], 'isError': bad}
    raise LookupError(f'不支持 {m}')


def main():
    guard, out = threading.Lock(), sys.stdout.buffer

    def run(msg):
        ans = {'jsonrpc': '2.0', 'id': msg.get('id')}
        try:
            ans['result'] = handle(msg)
        except LookupError as e:
            ans['error'] = {'code': -32601, 'message': str(e)}
        except Exception as e:                                    # 出意外也要回话，不能让模型干等
            ans['error'] = {'code': -32603, 'message': f'{type(e).__name__}: {e}'}
        with guard:
            out.write(json.dumps(ans, ensure_ascii=False).encode('utf-8') + b'\n')
            out.flush()

    for line in sys.stdin.buffer:
        try:
            msg = json.loads(line.decode('utf-8-sig'))
        except ValueError:
            continue
        if isinstance(msg, dict) and 'id' in msg and 'method' in msg:
            threading.Thread(target=run, args=(msg,), daemon=True).start()


if __name__ == '__main__':
    main()
