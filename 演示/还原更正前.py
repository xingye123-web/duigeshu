"""按作者更正通知，把论文里改过的句子还原成更正前、更正后两页 PDF，给演示用。
更正通知：https://doi.org/10.1038/s41467-024-54119-y （CC BY 4.0）
用法：python 还原更正前.py 更正通知.pdf      需要 pymupdf，只有做样稿时用，插件本身不用。"""
import html
import re
import sys
from pathlib import Path

import pymupdf

HERE = Path(__file__).resolve().parent
text = '\n'.join(p.get_text() for p in pymupdf.open(sys.argv[1]))
text = text.replace('\ufb01', 'fi').replace('\ufb02', 'fl')
text = re.sub(r'-\n(?=[a-z])', '', text)
text = ' '.join(text.split())
pairs = re.findall(r'The sentence that read “(.+?)”, now reads “(.+?)”', text)
KEY = ('Here, we perform', '502,401 UK', 'insufficient wear time', '810 death cases', '441 cancer deaths', 'participants with T2D at baseline were identified')
pick = [next(p for p in pairs if k in p[0]) for k in KEY]
for n, name in enumerate(('更正前', '更正后')):
    body = ''.join(f'<p>{html.escape(p[n])}</p>' for p in pick)
    page = (f'<p class="n">演示样稿（{name}）。按作者更正通知里引用的原句还原，只收了 {len(pick)} 句，不是论文原版。'
            '原论文 doi:10.1038/s41467-024-49542-0，更正通知 doi:10.1038/s41467-024-54119-y，CC BY 4.0，作者 Cao 等。</p>'
            '<h1>Accelerometer-derived physical activity and mortality in individuals with type 2 diabetes</h1>' + body)
    css = ('*{font-family:serif}h1{font-size:19px;line-height:1.3}p{font-size:13.5px;line-height:1.65}'
           '.n{font-family:sans-serif;font-size:9.5px;color:#666}')
    doc = pymupdf.open()
    doc.new_page(width=595, height=640).insert_htmlbox(pymupdf.Rect(56, 40, 539, 615), page, css=css)
    doc.subset_fonts()
    doc.save(HERE / f'糖尿病步数论文_{name}.pdf', garbage=4, deflate=True)
    print(name, *[p[n] for p in pick], sep='\n  ')
