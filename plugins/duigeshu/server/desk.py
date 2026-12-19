"""圈图页面的本机服务。只听 127.0.0.1，网址里带一次性口令，别的网页连不上。"""
import base64
import hashlib
import json
import secrets
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from evidence import Paper
from mysteps import Lab, demo_csv

WEB = Path(__file__).resolve().parent / 'web'
TYPES = {'.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8',
         '.mjs': 'text/javascript; charset=utf-8', '.css': 'text/css; charset=utf-8',
         '.pdf': 'application/pdf', '.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg',
         '.webp': 'image/webp', '.woff2': 'font/woff2', '.svg': 'image/svg+xml', '.txt': 'text/plain; charset=utf-8', '.json': 'application/json; charset=utf-8'}
DOCS = {'.pdf', '.png', '.jpg', '.jpeg', '.webp'}
LIMIT = 60_000_000
STEPS_LIMIT = 8_000_000
COUNTING = threading.BoundedSemaphore(2)
# 启动时全部读进内存：插件更新会清空旧版本的文件夹，已经打开的页面不能跟着坏掉
PAGES = {f.relative_to(WEB).as_posix(): (f.read_bytes(), TYPES[f.suffix])
         for f in WEB.rglob('*') if f.is_file() and f.suffix in TYPES}


class Desk:
    """一张桌子：一篇论文、若干个圈、若干张结论卡。"""

    def __init__(self):
        self.lock = threading.Condition()
        self.token = secrets.token_urlsafe(18)
        self.version = 0
        self.doc = None          # (文件名, 字节, 后缀)
        self.doc_id = 0
        self.paper = None        # 读出文字以后才有
        self.circles, self.cards, self.checks = [], [], []
        self.past = []           # 换走的论文里还没存的记录
        self.saved = 0           # 这一篇已经存过几条
        self.ids = {'circle': 0, 'check': 0}    # 编号一直往下数，换论文也不重来，旧编号就贴不到新论文上
        self.status = ''
        self.seen = 0            # 已经交给模型的圈
        self.drawn = 0           # 最近一次圈数的时刻
        self.lab = Lab()
        self.others = None       # 别人怎么说
        self.server = None

    # ---- 状态 ----
    def touch(self):
        self.version += 1
        self.lock.notify_all()

    def open_file(self, path):
        path = Path(path).expanduser()
        if path.suffix.lower() not in DOCS:
            raise ValueError('只能打开 PDF、PNG、JPG、WebP')
        if not path.is_file():
            raise ValueError(f'找不到文件：{path}')
        if path.stat().st_size > LIMIT:
            raise ValueError('文件超过 60 MB')
        self.put_doc(path.name, path.read_bytes(), path.suffix.lower())

    def put_doc(self, name, data, suffix):
        with self.lock:
            if len(self.checks) > self.saved:
                self.past.append((self.paper, self.checks, self.cards))
            self.saved = 0
            self.doc, self.doc_id = (name, data, suffix), self.doc_id + 1
            self.paper = None
            self.circles, self.cards, self.checks, self.seen, self.status = [], [], [], 0, ''
            self.others = None
            self.touch()

    def new_id(self, kind):
        self.ids[kind] += 1
        return self.ids[kind]

    def same_doc(self, doc_id):
        if not self.doc or doc_id != self.doc_id:
            raise ValueError('这一页已经换成别的论文了')

    def set_text(self, doc_id, pages):
        with self.lock:
            self.same_doc(doc_id)          # 上一篇读得慢，不能把文字塞给下一篇
            if self.paper:           # 页面只是刷新了一下
                return
            self.paper = Paper(self.doc[0], hashlib.sha256(self.doc[1]).hexdigest(), pages)
            self.touch()

    def add_circle(self, c):
        keep = {k: str(c.get(k, ''))[:2000] for k in ('inside', 'row', 'column', 'context')}
        box = [round(float(v), 4) for v in c.get('box', [])][:4]
        path = [[round(float(x), 4), round(float(y), 4)] for x, y in c.get('path', [])][:400]
        with self.lock:
            self.same_doc(c.get('doc'))
            if not self.paper:
                raise ValueError('论文文字还没读完')
            if c.get('typed'):       # 图片没有文字层：人打进来的字，单独记成一页
                self.paper = Paper(self.paper.name, self.paper.sha256,
                                   self.paper.pages + [str(c['typed'])[:2000]], self.paper.real)
                keep['context'] = str(c['typed'])[:2000]
            circle = {'id': self.new_id('circle'), 'page': int(c.get('page', 1)), 'box': box, 'path': path,
                      'typed': bool(c.get('typed')), **keep}
            self.circles.append(circle)
            self.status, self.drawn = 'wait', time.monotonic()
            self.touch()
            return circle

    def next_circle(self, seconds):
        end = time.monotonic() + seconds
        with self.lock:
            while self.seen >= len(self.circles):
                left = end - time.monotonic()
                if left <= 0:
                    return None
                self.lock.wait(left)
            missed, self.seen = self.circles[self.seen:-1], len(self.circles)   # 一口气圈了几个时，先给最新的那个，别的也报上名字
            return {**self.circles[-1], 'missed': [{'circle_id': c['id'], '圈里的字': c['inside']} for c in missed]}

    def compare(self, done=False):
        """用户直接问“别人怎么说”，没走 wait_circle：也算把圈取走了。"""
        with self.lock:
            if not self.circles:
                return None
            self.seen, c = len(self.circles), self.circles[-1]
            if done:
                c['compared'], self.status = True, ''
            self.touch()
            return {'circle_id': c['id'], '圈里的字': c['inside']}

    def state(self):
        with self.lock:
            # 圈了十秒还没人来取，多半是 Spark 已经说完话停下了
            alone = self.seen < len(self.circles) and time.monotonic() - self.drawn > 10
            return {'version': self.version, 'doc': self.doc and {'id': self.doc_id, 'name': self.doc[0], 'type': self.doc[2]},
                    'ready': bool(self.paper), 'status': 'alone' if alone else self.status,
                    'circles': self.circles, 'cards': self.cards,
                    'others': self.others,
                    'lab': {'code': self.lab.code, 'about': self.lab.about}}

    # ---- 网页服务 ----
    def url(self):
        if not self.server:
            desk = self

            class H(Handler):
                pass
            H.desk = desk
            self.server = ThreadingHTTPServer(('127.0.0.1', 0), H)
            self.server.daemon_threads = True
            threading.Thread(target=self.server.serve_forever, daemon=True).start()
        return f'http://127.0.0.1:{self.server.server_port}/{self.token}/'


class Handler(BaseHTTPRequestHandler):
    desk = None
    protocol_version = 'HTTP/1.1'

    def log_message(self, *a):      # 标准输出留给 MCP
        pass

    def reply(self, code, body, kind='application/json; charset=utf-8'):
        if not isinstance(body, bytes):
            body = json.dumps(body, ensure_ascii=False).encode('utf-8')
        self.send_response(code)
        self.send_header('Content-Type', kind)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Referrer-Policy', 'no-referrer')
        self.send_header('Content-Security-Policy',
                         "default-src 'self'; img-src 'self' blob: data:; style-src 'self' 'unsafe-inline'; "
                         "font-src 'self' data:; worker-src 'self' blob:; frame-ancestors 'self'")
        self.end_headers()
        self.wfile.write(body)

    def route(self):
        """口令和来访地址都对，才返回口令后面的路径。"""
        host = (self.headers.get('Host') or '').rsplit(':', 1)[0]
        parts = self.path.split('?', 1)[0].split('/', 2)
        if host not in ('127.0.0.1', 'localhost') or len(parts) < 3 \
                or not secrets.compare_digest(parts[1].encode(), self.desk.token.encode()):
            self.reply(404, {'error': '没有这个页面'})
            return None
        return parts[2]

    def do_GET(self):
        path = self.route()
        if path is None:
            return
        if path == 'api/state':
            return self.reply(200, self.desk.state())
        if path == 'api/fake':
            return self.reply(200, {'csv': demo_csv()})
        if path == 'api/doc':
            doc = self.desk.doc
            return self.reply(200, doc[1], TYPES[doc[2]]) if doc else self.reply(404, {'error': '还没有打开论文'})
        f = PAGES.get(path or 'index.html')
        if f is None:
            return self.reply(404, {'error': '没有这个文件'})
        self.reply(200, *f)

    def do_POST(self):
        path = self.route()
        if path is None:
            self.close_connection = True
            return
        size = int(self.headers.get('Content-Length') or 0)
        kind = (self.headers.get('Content-Type') or '').split(';')[0].strip().lower()
        origin = self.headers.get('Origin')
        if size > (STEPS_LIMIT if path == 'api/steps' else LIMIT * 1.4) or kind != 'application/json' \
                or origin not in (None, 'http://' + (self.headers.get('Host') or '')):
            self.close_connection = True
            if 0 < size <= 4096:              # 不先读完就断开，Windows 上对方会收不到这条回话（Zile 异机测出来的）
                self.connection.settimeout(0.5)
                try:
                    self.rfile.read(size)
                except OSError:
                    pass
            return self.reply(400, {'error': '请求太大或格式不对'})
        if path != 'api/steps':
            return self.handle_post(path, size)
        if not COUNTING.acquire(timeout=10):            # 没轮到就先不收数据，免得内存里堆很多份
            self.close_connection = True
            return self.reply(429, {'error': '还在算上一次，稍等一下再试'})
        try:
            self.handle_post(path, size)
        finally:
            COUNTING.release()

    def handle_post(self, path, size):
        try:
            body = json.loads(self.rfile.read(size).decode('utf-8'))
            if path == 'api/doc':
                suffix = Path(str(body['name'])).suffix.lower()
                if suffix not in DOCS:
                    raise ValueError('只能打开 PDF、PNG、JPG、WebP')
                self.desk.put_doc(Path(str(body['name'])).name, base64.b64decode(body['data']), suffix)
                return self.reply(200, {'ok': True})
            if path == 'api/text':
                self.desk.set_text(body.get('doc'), body['pages'])
                return self.reply(200, {'ok': True})
            if path == 'api/steps':          # 用户的步数：算完直接回给页面，这里不留
                return self.reply(200, self.desk.lab.run(str(body['csv']), body['params']))
            if path == 'api/circle':
                return self.reply(200, self.desk.add_circle(body))
            self.reply(404, {'error': '没有这个接口'})
        except (ValueError, KeyError, TypeError) as e:
            self.reply(400, {'error': str(e)})
