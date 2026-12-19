"""“换成我的数据呢？”这一问。

模型这一侧只碰假数据；用户这一侧只在本机页面上。两侧只共用一段算法代码。
用户放没放文件、算没算成，都不会出现在给模型的回话里。
"""
import ast
import io
import random
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / 'engine'))
import steps  # noqa: E402
from worker import ALLOWED, FUN  # noqa: E402

WORKER = (HERE / 'engine' / 'worker.py').read_bytes()   # 插件更新会清空旧文件夹，先读进内存
FAKE_DAYS, FAKE_SEED = 1, 42                            # 固定不变，不从用户的表里推
PARAMS = {'min_steps': (0, 200), 'gap': (0, 60)}


def fake_rows():
    return steps.make_decoy(['time', 'steps'], FAKE_DAYS, FAKE_SEED)


def fake_csv():
    return 'time,steps\n' + ''.join(f"{r['time']},{r['steps']}\n" for r in fake_rows())


def demo_csv(days=7, seed=10000):
    """给没有手环的人试用的七天假步数：零碎走动，加上几段连续走路。纯随机生成，不照着任何人。"""
    rng, out, start = random.Random(seed), ['time,steps'], datetime(2025, 3, 3)
    for d in range(days):
        day = [0] * 1440
        for m in range(7 * 60, 23 * 60):
            if rng.random() < .33:
                day[m] = rng.randint(2, 38)
        for _ in range(rng.randint(2, 4)):
            at = rng.randint(7 * 60, 22 * 60)
            for m in range(at, at + rng.randint(8, 24)):
                day[m] = 0 if rng.random() < .12 else rng.randint(68, 118)
        out += [f"{(start + timedelta(days=d, minutes=m)).isoformat(timespec='minutes')},{n}" for m, n in enumerate(day)]
    return '\n'.join(out) + '\n'


RULES = ('写一个函数 def count(rows, params)，返回这张表的有效总步数。rows 是字典列表，每分钟一行，row["time"] 是时间，'
         'row["steps"] 是整数。params["min_steps"] 是一分钟里至少几步才算在走，params["gap"] 是中间最多停几分钟还算同一段。'
         '用户没说别的数法，就照这个写：够 min_steps 的分钟算“在走”；两个“在走”的分钟之间停了不超过 gap 分钟，算同一段；'
         '一段里至少有两个“在走”的分钟才算数；算数的段，只加“在走”那些分钟的步数。'
         '只能用：赋值、算术、比较、and/or/not、if/elif/else、for、单层列表推导、下标，以及 sum、len、min、max、sorted、range。'
         '不能用：import、while、None 和 is、属性和方法（例如 row.get、列表的 append）、切片、print、文档字符串、类型标注、f 字符串。'
         '记状态就用 0 和 1，例如 walking = 0、rest = 0。'
         '表可能有几万行，循环一遍就好，别套两层。')


WORDS = {ast.While: 'while', ast.Import: 'import', ast.ImportFrom: 'import', ast.Slice: '切片', ast.JoinedStr: 'f 字符串',
         ast.Is: 'is', ast.IsNot: 'is not', ast.Dict: '字典', ast.Set: '集合', ast.Tuple: '元组', ast.GeneratorExp: '生成器表达式，改用列表推导',
         ast.DictComp: '字典推导', ast.Lambda: 'lambda', ast.AnnAssign: '类型标注', ast.Try: 'try', ast.With: 'with'}


def why_not(code):
    """只看模型自己写的代码，指出哪一行用了不许用的写法。和用户的数据无关，所以可以说清楚。"""
    try:
        tree = ast.parse(code)
    except SyntaxError as e:
        return f'第 {e.lineno} 行语法不对'
    found = {}
    for n in ast.walk(tree):
        said = ''
        if isinstance(n, ast.Attribute):
            said = '.' + n.attr
        elif isinstance(n, ast.Constant) and n.value is None:
            said = 'None'
        elif isinstance(n, ast.Constant) and isinstance(n.value, str) and n.value not in ('time', 'steps', 'min_steps', 'gap'):
            said = '别的字符串'
        elif isinstance(n, ast.Compare) and (op := next((o for o in n.ops if type(o) in WORDS), None)):
            said = WORDS[type(op)]
        elif isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id not in FUN:
            said = n.func.id + '()'
        elif hasattr(n, 'lineno') and type(n) not in ALLOWED:
            said = WORDS.get(type(n), type(n).__name__)
        if said:
            found.setdefault(f'第 {n.lineno} 行的 {said}', n.lineno)
    return '不能用的写法：' + '，'.join(sorted(found, key=found.get)[:8]) if found else ''


# 自己编的一小串每分钟步数，默认数法该得多少是手算的：停顿、卡线、单独一分钟、走到最后一行都有
SMALL = [20, 0, 20, 0, 0, 0, 30, 30, 5, 30, 0, 0, 9, 10, 11, 0, 0, 0, 50, 0, 0, 25, 25]
SMALL_CSV = 'time,steps\n' + ''.join(f'2025-01-01T08:{i:02d},{n}\n' for i, n in enumerate(SMALL))
HAND = [({'min_steps': 10, 'gap': 1}, 201), ({'min_steps': 10, 'gap': 0}, 131),
        ({'min_steps': 10, 'gap': 2}, 251), ({'min_steps': 25, 'gap': 1}, 140)]


class Lab:
    """只记住一份算法。用户的表和结果一概不留，也不写进磁盘。"""

    def __init__(self):
        self.code, self.about = '', ''
        self.folder = tempfile.TemporaryDirectory(prefix='duigeshu-', ignore_cleanup_errors=True)
        self.worker = Path(self.folder.name) / 'worker.py'      # 这里只放程序，不放数据
        self.worker.write_bytes(WORKER)

    def compute(self, code, text, params):
        return steps.run_local(code, io.StringIO(text.removeprefix('\ufeff'), newline=''), params, worker=self.worker)

    # ---- 模型这一侧：只有假数据 ----
    def sample(self):
        return {'说明': '下面是随机生成的假步数，不是用户的。用户的步数只在本机页面上算，你看不到，也不要去找。', '写法': RULES,
                '假步数的前 30 行': fake_rows()[:30], '下一步': '要求都写在这里了，不用去翻插件的源码。写好直接调用 save_counter，程序会在假步数上替你试跑。光把代码写在回答里不算数，页面上什么也不会有；没收到 save_counter 的回话，就不能说“已提交”“试跑通过”。'}

    def save(self, code, about='', other_rule=False):
        if not isinstance(code, str) or not code.strip():
            raise ValueError('code 是空的')
        tried, whole = [], sum(r['steps'] for r in fake_rows())
        for p in ({'min_steps': 10, 'gap': 1}, {'min_steps': 40, 'gap': 1}, {'min_steps': 40, 'gap': 0}):
            got = self.compute(code, fake_csv(), p)
            if got['to_model'] != steps.OK:
                raise ValueError(f"在假步数上没跑通：{got['to_model']}（冒号后面是行号）。{why_not(code)}。{RULES}")
            tried.append({**p, '假步数算出来的总步数': got['to_page']['圈住的数']})
        totals = [float(t['假步数算出来的总步数']) for t in tried]
        if max(totals) > whole or len(set(totals)) == 1:
            raise ValueError(f'能跑，但结果不像在数步：假步数一共 {whole} 步，三组参数算出 {totals}。改参数时结果应该跟着变，也不会超过总步数。')
        if other_rule is not True:
            for p, right in HAND:
                got = self.compute(code, SMALL_CSV, p)['to_page']['圈住的数']
                if not got or float(got) != right:
                    raise ValueError(f'能跑，但数得不对。每分钟步数是 {SMALL}，min_steps={p["min_steps"]}、gap={p["gap"]} 时应该得 {right}，'
                                     f'你的算法得 {got}。请改好再交；如果是用户自己要求了别的数法，就带 other_rule=true。')
        self.code = code
        self.about = str(about)[:300] + ('（这是你要的另一种数法，程序没有标准答案可以对。）' if other_rule is True else '')
        return {'状态': '算法已经放到页面上', '只在假步数上试过': tried,
                '标准答案': '没有对，用的是另一种数法' if other_rule is True else f'{len(HAND)} 道手算小题全对',
                '下一步': '请用户在页面上自己选步数文件、拖动参数。结果只显示在页面上，不会告诉你，也不要问用户要数字。'}

    # ---- 用户这一侧：结果只回给页面 ----
    def run(self, text, params):
        p = {k: int(params[k]) for k in PARAMS}
        if any(not lo <= p[k] <= hi for k, (lo, hi) in PARAMS.items()):
            raise ValueError('参数超出范围')
        if not self.code:
            return {'error': 'none'}
        got = self.compute(self.code, text, p)
        if got['to_model'] != steps.OK:
            return {'error': 'file' if got['to_model'].startswith('Input') else 'code'}
        return {'params': p, 'total': got['to_page']['圈住的数'], 'daily': got['to_page']['结果'], 'how': got['to_page']['算式']}
