"""Bounded interpreter. No execution of submitted Python bytecode."""
import ast
import json
import math
import operator
import sys

OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
       ast.Div: operator.truediv, ast.FloorDiv: operator.floordiv, ast.Mod: operator.mod}
CMP = {ast.Eq: operator.eq, ast.NotEq: operator.ne, ast.Lt: operator.lt,
       ast.LtE: operator.le, ast.Gt: operator.gt, ast.GtE: operator.ge}
FUN = {"sum": sum, "len": len, "min": min, "max": max, "sorted": sorted, "range": range}
ALLOWED = (ast.Module, ast.FunctionDef, ast.arguments, ast.arg, ast.Return, ast.If, ast.For,
           ast.Assign, ast.AugAssign, ast.Load, ast.Store, ast.Name, ast.Constant, ast.Call,
           ast.BinOp, ast.UnaryOp, ast.USub, ast.UAdd, ast.Not, ast.Compare, ast.Subscript,
           ast.ListComp, ast.comprehension, ast.List, ast.BoolOp, ast.And, ast.Or, *OPS, *CMP)


class LimitError(Exception):
    pass


class PolicyError(Exception):
    pass


class Return(Exception):
    pass


class Engine:
    def __init__(self, rows, params):
        self.env = {"rows": rows, "params": params}
        self.line = 0
        self.left = 4000000
        self.items = 300000

    def validate(self, source):
        tree = ast.parse(source)
        if len(tree.body) != 1 or not isinstance(tree.body[0], ast.FunctionDef):
            raise PolicyError
        fn = tree.body[0]
        self.line = fn.lineno
        a = fn.args
        if (fn.name != "count" or [x.arg for x in a.args] != ["rows", "params"] or
                fn.decorator_list or fn.returns or getattr(fn, "type_params", []) or
                a.defaults or a.vararg or a.kwarg or a.kwonlyargs or a.posonlyargs):
            raise PolicyError
        for i, n in enumerate(ast.walk(tree)):
            self.line = getattr(n, "lineno", self.line)
            if i > 512 or type(n) not in ALLOWED:
                raise PolicyError
            if isinstance(n, ast.FunctionDef) and n is not fn:
                raise PolicyError
            if isinstance(n, ast.arg) and n.annotation:
                raise PolicyError
            if isinstance(n, ast.Name) and (n.id.startswith("_") or not n.id.isascii()
                                            or n.id in ("open", "print", "exec", "eval")):
                raise PolicyError
            if isinstance(n, ast.Call) and (not isinstance(n.func, ast.Name) or n.func.id not in FUN or n.keywords):
                raise PolicyError
            if isinstance(n, ast.Constant) and not (type(n.value) in (int, float, bool) or n.value in ("time", "steps", "min_steps", "gap")):
                raise PolicyError
            if isinstance(n, ast.Assign) and (len(n.targets) != 1 or not isinstance(n.targets[0], ast.Name)):
                raise PolicyError
            if isinstance(n, (ast.For, ast.AugAssign, ast.comprehension)) and not isinstance(n.target, ast.Name):
                raise PolicyError
            if isinstance(n, ast.For) and n.orelse:
                raise PolicyError
            if isinstance(n, ast.ListComp) and (len(n.generators) != 1 or n.generators[0].is_async):
                raise PolicyError
        return fn.body

    def tick(self, n):
        self.line = n.lineno
        self.left -= 1
        if self.left < 0:
            raise LimitError

    def reserve(self, size):
        self.items -= size
        if self.items < 0:
            raise LimitError

    def binary(self, op, x, y):
        if type(x) not in (int, float, bool) or type(y) not in (int, float, bool):
            raise PolicyError
        v = OPS[type(op)](x, y)
        if not abs(v) <= 10**15:
            raise LimitError
        return v

    def expr(self, n):
        self.tick(n)
        ev = self.expr
        if isinstance(n, ast.Name):
            return self.env[n.id]
        if isinstance(n, ast.Constant):
            if type(n.value) in (int, float) and not abs(n.value) <= 10**15:
                raise LimitError
            return n.value
        if isinstance(n, ast.Subscript):
            return ev(n.value)[ev(n.slice)]
        if isinstance(n, ast.BinOp):
            return self.binary(n.op, ev(n.left), ev(n.right))
        if isinstance(n, ast.UnaryOp):
            return {ast.Not: operator.not_, ast.USub: operator.neg, ast.UAdd: operator.pos}[type(n.op)](ev(n.operand))
        if isinstance(n, ast.BoolOp):
            for item in n.values:
                val = ev(item)
                if bool(val) == isinstance(n.op, ast.Or):
                    break
            return val
        if isinstance(n, ast.Compare):
            x = ev(n.left)
            for op, node in zip(n.ops, n.comparators):
                y = ev(node)
                if not CMP[type(op)](x, y):
                    return False
                x = y
            return True
        if isinstance(n, ast.List):
            self.reserve(len(n.elts) + 1)
            return [ev(e) for e in n.elts]
        if isinstance(n, ast.ListComp):
            gen, = n.generators
            items = ev(gen.iter)
            self.reserve(len(items) + 1)
            old = self.env
            self.env = old.copy()
            result = []
            for x in items:
                self.tick(n)
                self.env[gen.target.id] = x
                if all(ev(c) for c in gen.ifs):
                    result.append(ev(n.elt))
            self.env = old
            return result
        if isinstance(n, ast.Call):
            name = n.func.id
            args = [ev(x) for x in n.args]
            if name == "range":
                seq = range(*args)
                if len(seq) > 100000:
                    raise LimitError
                return seq
            if name == "sum":
                seq, = args
                total = 0
                for x in seq:
                    total = self.binary(ast.Add(), total, x)
                return total
            if name == "sorted":
                seq, = args
                self.reserve(len(seq) + 1)
            return FUN[name](*args)
        raise PolicyError

    def block(self, body):
        for n in body:
            self.tick(n)
            if isinstance(n, ast.Assign):
                self.env[n.targets[0].id] = self.expr(n.value)
            elif isinstance(n, ast.AugAssign):
                key = n.target.id
                self.env[key] = self.binary(n.op, self.env[key], self.expr(n.value))
            elif isinstance(n, ast.If):
                self.block(n.body if self.expr(n.test) else n.orelse)
            elif isinstance(n, ast.For):
                for x in self.expr(n.iter):
                    self.tick(n)
                    self.env[n.target.id] = x
                    self.block(n.body)
            elif isinstance(n, ast.Return):
                raise Return(self.expr(n.value))
            else:
                raise PolicyError


def cap_memory():
    limit = 192 * 1024 * 1024
    if sys.platform.startswith("linux"):
        import resource
        soft, hard = resource.getrlimit(resource.RLIMIT_AS)
        bound = min(x for x in (limit, soft, hard) if x != resource.RLIM_INFINITY)
        resource.setrlimit(resource.RLIMIT_AS, (bound, bound))
        return
    if sys.platform != "win32":
        raise LimitError
    import ctypes as c
    from ctypes import wintypes as w

    class Basic(c.Structure):
        _fields_ = [("process_time", c.c_int64), ("job_time", c.c_int64),
                    ("flags", w.DWORD), ("min_ws", c.c_size_t), ("max_ws", c.c_size_t),
                    ("active", w.DWORD), ("affinity", c.c_size_t),
                    ("priority", w.DWORD), ("scheduling", w.DWORD)]

    class Extended(c.Structure):
        _fields_ = [("basic", Basic), ("io", c.c_uint64 * 6),
                    ("process_memory", c.c_size_t), ("job_memory", c.c_size_t),
                    ("peak_process", c.c_size_t), ("peak_job", c.c_size_t)]

    kernel = c.WinDLL("kernel32")
    kernel.CreateJobObjectW.restype = w.HANDLE
    kernel.GetCurrentProcess.restype = w.HANDLE
    job = kernel.CreateJobObjectW(None, None)
    if not job:
        raise LimitError
    # Keep this handle until the single-use worker exits.
    config = Extended()
    config.basic.flags = 0x100  # JOB_OBJECT_LIMIT_PROCESS_MEMORY
    config.process_memory = limit
    if not kernel.SetInformationJobObject(w.HANDLE(job), 9, c.byref(config), c.sizeof(config)):
        raise LimitError
    if not kernel.AssignProcessToJobObject(w.HANDLE(job), w.HANDLE(kernel.GetCurrentProcess())):
        raise LimitError
    check = Extended()
    if not kernel.QueryInformationJobObject(w.HANDLE(job), 9, c.byref(check), c.sizeof(check), None):
        raise LimitError
    if not check.basic.flags & 0x100 or check.process_memory != limit:
        raise LimitError


def main():
    cap_memory()
    raw = sys.stdin.buffer.read(8000001)
    if len(raw) > 8000000:
        raise LimitError
    source, rows, params = json.loads(raw)
    del raw
    engine = Engine(rows, params)
    try:
        engine.block(engine.validate(source))
    except Return as done:
        value = done.args[0]
        if type(value) in (int, float) and 0 <= value <= 10**12 and math.isfinite(value):
            return "ok", value
    except SyntaxError as err:
        return "SyntaxError", err.lineno or 0
    except (PolicyError, LimitError) as err:
        return type(err).__name__, engine.line
    except MemoryError:
        return "LimitError", 0
    except Exception:
        pass
    return "RuntimeError", engine.line


if __name__ == "__main__":
    try:
        print(json.dumps(main()))
    except Exception:
        print('["LimitError",0]')
