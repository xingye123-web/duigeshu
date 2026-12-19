"""把作品整理成可以公开的文件夹：只收清单里的东西，并检查有没有个人信息。用法：python 打公开包.py <输出文件夹> [换名.json]"""
import json
import re
import shutil
import sys
from pathlib import Path

H = Path(__file__).resolve().parent
KEEP = ['README.md', 'CLAUDE.md', '打包.py', '打公开包.py', '测试插件.py', '.agents', 'plugins', '查数', '保密', '文献', '测试集', '盲测', '演示', '实据', '案例卡', '录屏']
TEXT = {'.md', '.py', '.json', '.js', '.css', '.html', '.csv', '.txt', '.srt', '.mjs', '.svg'}
BAD = {'邮箱': r'[\w.+-]+@(?:gmail|qq|163|outlook|hotmail|stu|icloud)[\w.-]*', '本机用户名': r'(?i)ssch[e]ner|LAPTOP-\w+',
       '密钥': r'\bsk-[\w-]{16,}|ghp_\w{20,}|(?i:bearer)\s+[\w.-]{20,}', '账号名': r'用户\d{4}\b', '手机号': r'(?<!\d)1[3-9]\d{9}(?!\d)'}


def main(out, names=None):
    names = json.loads(Path(names).read_text('utf-8')) if names else {}
    out = Path(out).resolve()
    if out.is_relative_to(H) or (out.exists() and any(p.name != '.git' for p in out.iterdir())):
        sys.exit('输出文件夹要在作品外面，而且是空的')
    for k in KEEP:
        src = H / k
        if not src.exists():
            print('没有', k)
        elif src.is_dir():
            shutil.copytree(src, out / k, ignore=shutil.ignore_patterns('__pycache__', '*.pyc', '*.zip', 'raw', 'work', '.git'))
        else:
            out.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, out / k)
    found, n, size = [], 0, 0
    for p in out.rglob('*'):
        if p.is_file() and '.git' not in p.parts:
            n, size = n + 1, size + p.stat().st_size
            if p.suffix.lower() in TEXT:
                t = p.read_bytes().decode('utf-8', errors='replace')
                new = t
                for a, b in names.items():
                    new = new.replace(a, b)
                if new != t:
                    p.write_bytes(new.encode('utf-8'))
                    t = new
                found += [f'{p.relative_to(out)}：{k} {m.group()[:40]}' for k, r in BAD.items() for m in re.finditer(r, t)]
    print(n, '个文件', round(size / 1e6, 1), 'MB')
    print('\n'.join(found[:40]) or '没查到个人信息')


if __name__ == '__main__':
    main(*sys.argv[1:3])
