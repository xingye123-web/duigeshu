"""“别人为什么不一样”：把文献表里各家说的步数摆到一条横轴上。

模型挑哪几篇、读出几步到几步、说一句为什么不一样。
程序核对：这个数真的写在那篇论文的原句里。对不上就不让上图。
"""
import csv
import io
import re
from pathlib import Path

from evidence import invented, numbers, rude

ORIGIN = {'年份': '1965', '名字': '日本山佐时计计器公司推出计步器“万歩メーター”',
          '原句': '「1日1万歩運動」を契機に自社開発製品「万歩メーター」1号機を発売。',
          '说明': '厂家年表说，它是借着当时的“一日一万步”运动推出的。这说明一万步的说法比这些论文早得多，但没说明一万是谁先定的。',
          '链接': 'https://www.yamasa-tokei.co.jp/info/company_history.html'}


def read_table():
    f = Path(__file__).resolve().parent / 'engine' / 'compare.csv'
    return {r['pmid']: r for r in csv.DictReader(io.StringIO(f.read_text(encoding='utf-8-sig')))} if f.is_file() else {}


TABLE = read_table()


def ungroup(quote):
    """论文会写成 10 000 或 17,000，先去掉千位分隔。"""
    return re.sub(r'(?<=\d)[ ,\u2009\u202f\u00a0](?=\d{3}(?!\d))', '', quote)


def in_quote(quote):
    return {n.v for n in numbers(ungroup(quote))}


def menu():
    return {'说明': '下面每篇都有论文原句。挑 5 到 8 篇差别大的，读出各自说的步数，再用 show_others 摆到页面上。'
                  '只挑原句里直接写了“每天多少步”的。low 和 high 必须是原句里的数；只有一个数时两个填一样。'
                  '一篇分两组给出不同范围时，同一个 id 写两行，why 分别写明是哪组人。'
                  '原句里两个数说的是两种结果（例如死亡和心血管病）时，why 要写明各是哪一种。'
                  'why 只说原句和表里写了的，不要把“超过多少步更好”写反，也不要自己加“最优”。',
            '为什么会不一样': '人群年龄、看的结果（死亡、心血管病、糖尿病）、戴在哪里、用什么设备和算法，都会让步数不同。',
            '论文': [{'id': k, '作者年份': f"{r['第一作者']} {r['年份']}", '设备': r['用什么设备计步'], '看什么结果': r['看什么结果'][:40],
                    '原句': r['原文引句']} for k, r in TABLE.items()]}


SEP = r'\s*(?:-|–|—|−|to|and|至|到)\s*'
# 说明里的方向要和原句一致：原句写“超过多少步更好”，就不能写成“低于多少步”。
NEEDS = {'低于|少于|不到|以下': r'fewer|less than|below|under|lower than|younger|up to|until|小于|以下',
         '最优|最佳|最好|最合适': r'optimal|optimum|nadir|maximum|best|最优|最佳'}


def joined(quote, low, high):
    """原句是不是把这两个数写成一段范围，例如 6000-8000、between 6000 and 10 000。不是的话，它们是两个单独的数。"""
    flat = ungroup(quote)
    if low == high or re.search(rf'(?<!\d){low}{SEP}{high}(?!\d)', flat, re.I):
        return True
    if re.search(rf'(?<!\d){low}{SEP}\d+', flat, re.I) and re.search(rf'\d+{SEP}{high}(?!\d)', flat, re.I):
        raise ValueError('这篇分了两组人，请拆成两行，各写一段')
    return False


def arrange(rows):
    if not 2 <= len(rows) <= 10:
        raise ValueError('请写 2 到 10 行')
    out, seen = [], {}
    for x in rows:
        r = TABLE.get(str(x.get('id', '')))
        if not r:
            raise ValueError(f'文献表里没有这个编号：{x.get("id")}')
        have, ends, said = in_quote(r['原文引句']), [], []
        for k in ('low', 'high'):
            v = re.sub(r'[ ,]', '', str(x.get(k, '')))
            if v not in have:
                raise ValueError(f'{r["第一作者"]} {r["年份"]} 的原句里没有 {x.get(k)}。原句：{r["原文引句"]}')
            ends.append(float(v))
            said.append(v)
        why = str(x.get('why', ''))[:60]
        bad = invented(why, have | {r['年份']} | {n.v for n in numbers(r['人数'] + r['年龄'] + r['用什么设备计步'])})
        if bad or rude(why):
            raise ValueError('why 里有不该出现的内容：' + '、'.join(bad or rude(why)))
        for word, needs in NEEDS.items():
            if (m := re.search(word, why)) and not re.search(needs, r['原文引句'], re.I):
                raise ValueError(f'why 里写了“{m.group()}”，原句没有这个意思，请照原句重写。原句：{r["原文引句"]}')
        if ends[0] > ends[1]:
            raise ValueError('low 不能大于 high')
        if not 500 <= ends[0] <= ends[1] <= 20000:
            raise ValueError('这个数不像每天的步数，请重读原句')
        previous = seen.setdefault(r['pmid'], [])
        if ends in previous or len(previous) >= 2:
            raise ValueError('同一篇最多写两行，每行写不同的步数范围')
        previous.append(ends)
        out.append({'谁': f"{r['第一作者']} {r['年份']}", 'low': ends[0], 'high': ends[1], '是一段范围': joined(r['原文引句'], *said), '为什么': why,
                    '题目': r['标题'], '原句': r['原文引句'], '链接': 'https://doi.org/' + r['doi']})
    return sorted(out, key=lambda r: (r['low'] + r['high'], r['谁']))
