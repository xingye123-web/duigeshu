"""把各模块的程序放进插件里。插件安装时会被复制走，所以必须自带全部文件。
用法：python 打包.py"""
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ENGINE = ROOT / 'plugins' / 'duigeshu' / 'server' / 'engine'
FILES = {'查数/check.py': 'check.py', '查数/distributions.py': 'distributions.py',
         '保密/steps.py': 'steps.py', '保密/worker.py': 'worker.py',
         '文献/references.json': 'references.json', '文献/对比表.csv': 'compare.csv'}

if __name__ == '__main__':
    ENGINE.mkdir(exist_ok=True)
    for src, dst in FILES.items():
        if (ROOT / src).is_file():
            shutil.copyfile(ROOT / src, ENGINE / dst)
            print('放进插件：', src)
        else:
            print('还没有：  ', src)
