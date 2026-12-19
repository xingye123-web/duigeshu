"""把《他们走了一万步，算法说只有两千一》排成一页 PDF。数字取自 重算结果.json。需要 pymupdf，插件本身不用。"""
import json
from pathlib import Path

import pymupdf

H = Path(__file__).resolve().parent
r = json.loads((H / '重算结果.json').read_text(encoding='utf-8'))
n, m, pct, A = r['成年人'], r['恰好一万步'], r['占比'], r['各算法']
rows = ''.join(f'<tr><td>{k}</td><td>{a:,}</td><td>{b:,}</td></tr>' for k, (a, b) in sorted(A.items(), key=lambda x: x[1]))
body = f'''
<p class="n">对个数团队的演示短论文，2026 年 12 月，CC BY 4.0。初稿由 Gemini 写，Claude 核对事实后改过。</p>
<h1>他们走了一万步，算法说只有两千一</h1>
<h2>一万从哪来</h2>
<p>很多人把每天 10,000 步当成医学标准。日本山佐时计计器公司的年表写着，1965 年，公司借着当时的“一日一万步”运动推出了计步器“万歩メーター”。这比下面这些论文早了五十多年。我们翻了 25 篇论文，各家说的步数也不一样：Lee 2019 看老年女性，约 7,500 步后曲线变平；Paluch 2022 汇总 15 个队列，60 岁以上是 6,000–8,000 步，60 岁以下是 8,000–10,000 步；Ding 2025 是 5,000–7,000 步。</p>
<h2>怎么算的</h2>
<p>我们用美国 NHANES 2011–2014 的手环步数整理表，取有至少 3 天有效数据的 {n:,} 名成年人。同一份手环数据，表里有七种算法各自数出的步数。</p>
<h2>结果</h2>
<p>按 stepcount(RF) 算，恰好走 9,900 到 10,100 步的有 {m} 人，占 {n:,} 人的 {pct}%。步子没变，算法换成 ADEPT，这 {m} 人的中位数掉到 {A['ADEPT'][1]:,} 步；换成 ActiLife，又变成 {A['ActiLife'][1]:,} 步。</p>
<table><tr><th>算法</th><th>全体平均步数</th><th>那 {m} 人的中位数</th></tr>{rows}</table>
<h2>说明</h2>
<p>计算没有加权，不代表全国。本文不给走路建议，只想提醒一句：下次再听人说“日行一万步”，不妨问问是按哪个算法算的一万。</p>
<p class="n">数据：github.com/lilykoff/nhanes_steps_mortality，对应论文 doi:10.1249/MSS.0000000000003616。文献：doi:10.1001/jamainternmed.2019.0899；doi:10.1016/S2468-2667(21)00302-9；doi:10.1016/S2468-2667(25)00164-1。厂家年表：yamasa-tokei.co.jp/info/company_history.html</p>'''
css = ('*{font-family:sans-serif}h1{font-size:20px;line-height:1.35;margin:4px 0 8px}h2{font-size:13.5px;margin:10px 0 2px}'
       'p{font-size:12.5px;line-height:1.7;margin:0 0 4px}.n{font-size:8.5px;color:#666;line-height:1.5}'
       'table{font-size:11.5px;width:100%;border-collapse:collapse;margin:4px 0}td,th{border-bottom:0.6px solid #999;padding:2.5px 6px;text-align:left}')
doc = pymupdf.open()
left, scale = doc.new_page(width=595, height=720).insert_htmlbox(pymupdf.Rect(56, 34, 539, 700), body, css=css)
doc.subset_fonts()
doc.save(H / '一万步短论文.pdf', garbage=4, deflate=True)
print('剩余高度', left, '缩放', scale)
