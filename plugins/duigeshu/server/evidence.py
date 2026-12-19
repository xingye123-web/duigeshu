"""原文证据：程序自己去论文里找引文和数字，不听模型说“我核对过了”。

做三件事：
1. 引文要在论文文字里一字不差地找到（只忽略空白和连字写法）。
2. 输入的每个数都要出现在引文里；丢了负号、丢了指数会单独提示。
3. 模型写的解读里，不许出现论文和算式里都没有的数。
"""
import re
import unicodedata
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import NamedTuple

THIN = '\u2009\u202f\u00a0'
MINUS = '−–‐‑-'
NUM = re.compile(r'(?:\d{1,3}(?:[,%s]\d{3})+(?!\d)|\d+)(?:\.\d+)?|\.\d+' % THIN)
# “×10”后面的指数可能写成上标、^-3，也可能在读 PDF 时掉到别处去。只要看见“×10”就当它有指数。
EXP = re.compile(r'\s*[×x✕*·]\s*10(?!\d|[.,]\d)(?:\s*\^?\s*[({]?\s*[+%s]?\s*\d+)?|[eE][+%s]?\d+' % (MINUS, MINUS))
SUPER = re.compile('[⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻]+')
OPS = {'≤': '<=', '≥': '>=', '<': '<', '>': '>', '＜': '<', '＞': '>'}
# 中文数词不拦：“四个问题”这类说法很常见，只拦阿拉伯数字。
BANNED = ('造假', '学术不端', '打假', '伪造', '抄袭', '欺诈', '作假', '骗', '编造', '捏造', '篡改', '不诚实', '故意',
          '撒谎', '说谎', '谎', '作弊', '诚信')


def join_groups(text):
    """1 200 中间是窄空格时，是一千二百。NFKC 会把窄空格变成普通空格，要赶在它前面换成逗号。"""
    return re.sub(r'(?<=\d)[%s](?=\d{3}(?!\d))' % THIN, ',', text)


def plain(text):
    """全角、连字写法统一；上标前面加 ^，免得 10⁻³ 变成 10-3、脚注 624² 变成 6242。"""
    return unicodedata.normalize('NFKC', SUPER.sub(lambda m: '^' + m.group(), join_groups(text)))


def canon(s):
    """22,309 → 22309；.05 → 0.05。保留末尾的零。"""
    s = re.sub('[,%s]' % THIN, '', str(s).strip())
    s = s.translate({ord(c): '-' for c in '−–'}).removeprefix('+')
    neg = s.startswith('-')
    s = s.lstrip('-')
    if s.startswith('.'):
        s = '0' + s
    return ('-' if neg else '') + s


def squeeze(text):
    """去掉空白并统一写法，同时记住每个字在原文里的位置。"""
    out, where = [], []
    for i, ch in enumerate(text):
        for c in unicodedata.normalize('NFKC', ch):
            if c.isspace() or c == '\u00ad' or ord(c) < 32:
                continue
            out.append('-' if c in MINUS else c)
            where.append(i)
    # 字母之间的连字号不管：原文换行会断词，cali-/bration 和 calibration 要算一样。
    keep = [i for i, c in enumerate(out)
            if not (c == '-' and 0 < i < len(out) - 1 and out[i-1].isalpha() and out[i+1].isalpha())]
    return ''.join(out[i] for i in keep), [where[i] for i in keep]


class Num(NamedTuple):
    v: str          # 规范写法，不带符号
    neg: bool       # 前面有负号
    exp: bool       # 后面跟着“×10 的几次方”或 e-5
    pct: bool       # 后面有百分号
    op: str         # 前面的 < > <= >=


def numbers(text):
    """text 里的每个数，连同它前后的记号。"""
    text, found, skip = plain(text), [], 0
    for m in NUM.finditer(text):
        if m.start() < skip:                      # 指数部分不单独算一个数
            continue
        before = text[:m.start()].rstrip()
        # 前面是字母、数字，横线是连字号或减号；前面是汉字（“变化率为−20%”），横线是负号。
        sign = before[-1:] in tuple('−–-') and not re.search(r'(?:[^\W\u3400-\u9fff]|[%)])\s*$', before[:-1])
        if sign:
            before = before[:-1].rstrip()
        op = OPS.get(before[-1:], '')
        if before[-2:] in ('<=', '>='):
            op = before[-2:]
        e = EXP.match(text, m.end())
        skip = e.end() if e else 0
        found.append(Num(canon(m.group()), sign, bool(e), text[m.end():m.end() + 2].lstrip()[:1] in tuple('%％'), op))
    return found


class Paper:
    def __init__(self, name, sha256, pages, real=None):
        self.name, self.sha256 = name, sha256
        self.real = len(pages) if real is None else real     # 后面几页是用户照着图片打的字
        self.pages = [str(p) for p in pages]
        self._squeezed = [squeeze(p) for p in self.pages]

    def place(self, n):
        return f'{self.name} 第 {n} 页' if n <= self.real else f'{self.name}，用户照图打的字'

    def find(self, quote):
        """返回 (页码, 原文片段)；找不到返回 None。页码从 1 起。"""
        q = squeeze(quote)[0]
        if len(q) < 4:
            return None
        for n, (flat, where) in enumerate(self._squeezed, 1):
            at = flat.find(q)
            if at < 0:
                continue
            a, b = where[at], where[at + len(q) - 1] + 1
            page = self.pages[n - 1]
            # 引文从一个数的中间切开时，把整个数补全，免得 1538 被读成 38。
            while a > 0 and page[a].isdigit() and (page[a-1].isdigit() or page[a-1] in '.,'):
                a -= 1
            while b < len(page) and page[b-1].isdigit() and (page[b].isdigit() or page[b] in '.,' and page[b+1:b+2].isdigit()):
                b += 1
            # 引文正好停在负号后面或指数前面时，也补全。
            if a > 0 and page[a].isdigit() and page[a-1] in MINUS:
                a -= 1
            # 引文从“p<0.001”的 0.001 开始时，把前面的大于、小于号也带上。
            if page[a].isdigit() or page[a] in MINUS + '.':
                k = a
                while k > 0 and page[k-1].isspace():
                    k -= 1
                if k > 0 and page[k-1] in '<>≤≥＜＞=＝':
                    a = k - 1
                    if a > 0 and page[a] in '=＝' and page[a-1] in '<>＜＞':
                        a -= 1
            tail = EXP.match(plain(page[b:b+20]))
            return n, page[a:b] + (tail.group() if tail else '')
        return None

    def around(self, quote, span=500):
        """引文前后的原文，复查时用。"""
        hit = self.find(quote)
        if not hit:
            return ''
        page = self.pages[hit[0] - 1]
        at = page.find(hit[1][:40])
        return page[max(0, at - span):at + len(hit[1]) + span]

    def search(self, words, limit=6, span=220):
        """在全文里找一个词或一个数，给出页码和上下文。"""
        q = squeeze(words)[0].lower()
        hits = []
        if not q:
            return hits
        for n, (flat, where) in enumerate(self._squeezed, 1):
            low, at = flat.lower(), 0
            while len(hits) < limit:
                at = low.find(q, at)
                if at < 0:
                    break
                a, b = where[at], where[min(at + len(q), len(where)) - 1] + 1
                text = self.pages[n - 1]
                hits.append({'页': n if n <= self.real else '用户照图打的字', '原文': ' '.join(text[max(0, a - span):b + span].split())})
                at += max(len(q), 1) + span
        return hits

    def all_numbers(self):
        return {t.v for p in self.pages for t in numbers(p)}


def verify(paper, quotes, values):
    """values 是要查的数（字符串）。返回 (每条引文的位置, 读数提示, 没找到的数)。"""
    places, flags, pool = [], [], []
    for q in quotes:
        hit = paper.find(q) if paper else None
        if not hit:
            flags.append('这句引文在论文里找不到：' + ' '.join(q.split())[:60])
            continue
        places.append(hit)
        pool += numbers(hit[1])
    missing = []
    for raw in values:
        text = unicodedata.normalize('NFKC', join_groups(str(raw))).strip()
        m = re.match(r'^\s*p?\s*(<=|>=|[<>=≤≥])?\s*', text, re.I)
        op = OPS.get(m.group(1) or '', m.group(1) or '').replace('=', '') if m.group(1) in (None, '=') else OPS.get(m.group(1), m.group(1))
        v = canon(text[m.end():].rstrip('% '))
        neg, body = v.startswith('-'), v.lstrip('-')
        same = [t for t in pool if t.v == body]
        if text.endswith('%') and same:
            same = [t for t in same if t.pct]
        if not same:
            missing.append(str(raw))
        elif all(t.exp for t in same):
            flags.append(f'{raw} 后面还有指数，可能丢了“×10 的几次方”')
        elif not neg and all(t.neg for t in same):
            flags.append(f'{raw} 在原文里带负号，可能丢了负号')
        elif neg and not any(t.neg for t in same):
            flags.append(f'{raw} 在原文里没有负号')
        elif not any(t.op == op for t in same):
            flags.append(f'{raw} 的大于、小于号和原文不一样，原文写的是“{same[0].op or "="} {body}”')
    return places, flags, missing


# 组名、题号、表号里的数不是人数：S3、BLIND-07、Table 2、第 4 组。单独的 n39、N=39 还是人数。
LABEL = re.compile(r'(?:[A-Za-z]{2,}|(?<![A-Za-z])[A-MO-Za-mo-z])[%s]?$|(?i:\b(?:tables?|figs?\.?|figures?|case|set|model|stage|grade|phase|type|step|ref\.?|section|chapter|question)\s*)$|[表图第]\s*$' % MINUS)


def other_pair(text, reported, used):
    """报警前先怀疑自己挑错了分子分母：附近原文里有没有别的两个人数，正好得到这个比例。

    返回 (分子, 分母, 像不像挑错)。和这次用的数共用一个分子或分母，才像是挑错；两个都不沾边，多半是碰巧。
    """
    try:
        y = Decimal(canon(str(reported).rstrip('%％ ')))
    except InvalidOperation:
        return None
    text = plain(text)
    text = NUM.sub(lambda m: '#' if LABEL.search(text[:m.start()][-20:]) else m.group(), text)
    if y in (0, 100):
        # 零和满额太容易碰巧，只看原文连在一起写的两个人数。
        text = NUM.sub(lambda m: canon(m.group()), text)
        pairs = []
        for m in re.finditer(r'(?<![\w.−–-])(\d+)(?:\s*/\s*|\s+of\s+)(\d+)(?!\w|\.\d|\s*%)', text, re.I):
            a, b = map(int, m.groups())
            if b and a * 100 == y * b and (a, b) != used and not EXP.match(text, m.end()):
                pairs.append((a, b, a == used[0] or b == used[1]))
    else:
        ints = list(dict.fromkeys(int(t.v) for t in numbers(text) if t.v.isdigit() and not (t.neg or t.exp or t.pct) and int(t.v)))
        pairs = [(a, b, a == used[0] or b == used[1]) for b in ints for a in ints if a < b and (a, b) != used
                 and (Decimal(a) * 100 / b).quantize(Decimal(1).scaleb(y.as_tuple().exponent), ROUND_HALF_UP) == y]
    return next((p for p in pairs if p[2]), pairs[0] if pairs else None)


BASELINE = re.compile(r'\b(?:baseline|at\s+(?:recruitment|enrollment|enrolment))\b', re.I)
INCIDENT = re.compile(r'\b(?:developed|incident|new[-‐‑–\s]+onset|during\s+follow[-‐‑–\s]*up)\b', re.I)
STOP = re.compile(r'(?<!\bFig)\.(?!\d)|[。!?;；]', re.I)


def part_sentences(paper, text, part):
    # 半句只补到句界，免得把邻句里同一个数的时间借过来。
    before, hit, after = paper.around(text, 200).partition(text)
    sentences = STOP.split(text)
    for i, sentence in enumerate(sentences):
        if not any(t.v == part for t in numbers(sentence)):
            continue
        if hit and i == 0:
            sentence = STOP.split(before)[-1] + sentence
        if hit and i == len(sentences) - 1:
            sentence += STOP.split(after)[0]
        yield NUM.sub(lambda m: canon(m.group()), sentence)


def prevalence_issue(paper, texts, part, total):
    if Decimal(total) < 400000:
        return '分母像是一部分人，不是全库'
    if not re.search(r'\b(?:T2DM?|type[\s-]*2\s+diabetes)\b', ' '.join(texts), re.I):
        return '引文里没写明是 2 型糖尿病（T2D）'
    baseline = False
    for text in texts:
        for sentence in part_sentences(paper, text, part):
            # 同一句也可能先说基线人数，再说另一批人的新发病例。
            clauses = re.split(r'\b(?:and|but|while|whereas|of whom)\b|,\s*(?=\d+\s+(?:developed|incident))', sentence, flags=re.I)
            if any(INCIDENT.search(c) and any(t.v == part for t in numbers(c)) for c in clauses):
                return '这群人像是随访中新增的病例，不能和基线患病人数直接比'
            baseline |= bool(BASELINE.search(sentence))
    if not baseline:
        return '分子所在的原句没写明是基线（baseline）或入组时的人数'
    return ''


def group_counts(text, part, total):
    """只认表头和数据行都带组名的表，返回（是否跨组，同组人数提示）。"""
    text = plain(text)
    header = r'\b([A-Za-z]\w*)\s*\(\s*N\s*=\s*(\d+(?:,\d{3})*)\s*\)'
    cell = r'\b([A-Za-z]\w*)\s+(\d+(?:,\d{3})*)\s*\(\s*\d+(?:\.\d+)?\s*%?\s*\)'
    sizes = {}
    for name, size in re.findall(header, text, re.I):
        sizes.setdefault(name, set()).add(canon(size))
    if not sizes:
        return False, ''
    groups, rows = set(), {}
    category = ''
    for m in re.finditer(r'\b(Yes|No)\b(?!\.)|' + cell, text, re.I):
        if m[1]:
            category = m[1].lower()
        elif m[2] in sizes:
            name, count = m[2], canon(m[3])
            if count == part:
                groups.add(name)
            if category:
                rows.setdefault(name, {}).setdefault(category, set()).add(count)
    totals = {name for name, ns in sizes.items() if total in ns}
    if groups and totals and groups.isdisjoint(totals):
        return True, '分子和分母像是两组人的'
    if len(groups & totals) == 1:
        name = next(iter(groups & totals))
        counts = rows.get(name, {})
        if len(sizes[name]) == 1 and all(len(counts.get(k, ())) == 1 for k in ('no', 'yes')):
            a, b = (int(next(iter(counts[k]))) for k in ('no', 'yes'))
            if part in (str(a), str(b)) and a + b > int(total):
                return False, f'{name} 两类人数加起来 {a} + {b} = {a+b}，比表头的 {total} 多，可能是表头、计数或分母有一处写法不同'
    return False, ''


def invented(note, allowed):
    """解读里出现、但论文和算式都没有的数。"""
    note = re.sub(r'[12Ⅰ-Ⅱ]\s*型|(?i:T[12]DM?|type\s*[12])\b', '', note)      # “2 型糖尿病”里的 2 是病名
    return sorted({t.v for t in numbers(note)} - set(allowed))


def rude(note):
    return [w for w in BANNED if w in note]


def fake_quotes(paper, note):
    """解读里用引号引的长句，必须真在论文里。短词加引号是强调，不管。"""
    said = re.findall(r'[“"「]([^”"」]+)[”"」]', note)
    return [q for q in said if len(squeeze(q)[0]) >= 8 and not (paper and paper.find(q.strip(' .,。，…')))]
