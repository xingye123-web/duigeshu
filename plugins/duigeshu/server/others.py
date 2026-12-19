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


def in_quote(quote):
    """原句里的数。论文会写成 10 000 或 17,000，先去掉千位分隔。"""
    return {n.v for n in numbers(re.sub(r'(?<=\d)[ ,\u2009\u202f\u00a0](?=\d{3}(?!\d))', '', quote))}


def menu():
    return {'说明': '下面每篇都有论文原句。挑 5 到 8 篇差别大的，读出各自说的步数，再用 show_others 摆到页面上。'
                  '只挑原句里直接写了“每天多少步”的。low 和 high 必须是原句里的数；只有一个数时两个填一样。',
            '为什么会不一样': '人群年龄、看的结果（死亡、心血管病、糖尿病）、戴在哪里、用什么设备和算法，都会让步数不同。',
            '论文': [{'id': k, '作者年份': f"{r['第一作者']} {r['年份']}", '设备': r['用什么设备计步'], '看什么结果': r['看什么结果'][:40],
                    '原句': r['原文引句']} for k, r in TABLE.items()]}


def arrange(rows):
    if not 2 <= len(rows) <= 10:
        raise ValueError('请挑 2 到 10 篇')
    out = []
    for x in rows:
        r = TABLE.get(str(x.get('id', '')))
        if not r:
            raise ValueError(f'文献表里没有这个编号：{x.get("id")}')
        have, ends = in_quote(r['原文引句']), []
        for k in ('low', 'high'):
            v = re.sub(r'[ ,]', '', str(x.get(k, '')))
            if v not in have:
                raise ValueError(f'{r["第一作者"]} {r["年份"]} 的原句里没有 {x.get(k)}。原句：{r["原文引句"]}')
            ends.append(float(v))
        why = str(x.get('why', ''))[:60]
        bad = invented(why, have | {r['年份']} | {n.v for n in numbers(r['人数'] + r['年龄'] + r['用什么设备计步'])})
        if bad or rude(why):
            raise ValueError('why 里有不该出现的内容：' + '、'.join(bad or rude(why)))
        if ends[0] > ends[1]:
            raise ValueError('low 不能大于 high')
        if not 500 <= ends[0] <= ends[1] <= 20000:
            raise ValueError('这个数不像每天的步数，请重读原句')
        out.append({'谁': f"{r['第一作者']} {r['年份']}", 'low': ends[0], 'high': ends[1], '为什么': why,
                    '题目': r['标题'], '原句': r['原文引句'], '链接': 'https://doi.org/' + r['doi']})
    return sorted(out, key=lambda r: (r['low'] + r['high'], r['谁']))
