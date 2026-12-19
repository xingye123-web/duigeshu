"""Continuous distribution tails for the reported statistics (stdlib only)."""
from math import exp, lgamma, log, log1p, isfinite

EPS = 3e-14
MAX = 10000


def _clip(p):
    if not isfinite(p) or not -1e-8 <= p <= 1.00000001:
        raise ArithmeticError("计算超出精度范围")
    return min(1., max(0., p))


def _safe(x):
    return x if abs(x) > 1e-280 else 1e-280


def _beta(a, b, x):
    """Regularized incomplete beta via symmetry and a continued fraction."""
    if x <= 0 or x >= 1:
        return _clip(x)
    if x > (a + 1) / (a + b + 2):
        return 1 - _beta_cf(b, a, 1 - x)
    return _beta_cf(a, b, x)


def _beta_cf(a, b, x):
    scale = exp(lgamma(a+b)-lgamma(a)-lgamma(b)+a*log(x)+b*log1p(-x))
    c = 1.
    d = 1 / _safe(1 - (a+b)*x/(a+1))
    v = d
    for i in range(1, MAX+1):
        k = a + 2*i
        for z in (i*(b-i)*x/((k-1)*k), -(a+i)*(a+b+i)*x/(k*(k+1))):
            d = 1 / _safe(1 + z*d)
            c = _safe(1 + z/c)
            delta = c*d
            v *= delta
        if abs(delta-1) < EPS:
            return _clip(scale*v/a)
    raise ArithmeticError("不完全贝塔函数未收敛")


def _gamma_q(a, x):
    if x == 0:
        return 1.
    scale = exp(a*log(x)-x-lgamma(a))
    if x < a+1:
        total = term = 1/a
        for i in range(1, MAX+1):
            term *= x/(a+i)
            total += term
            if abs(term) < EPS*abs(total):
                return _clip(1-scale*total)
    else:
        b, c = x+1-a, 1e280
        v = d = 1/b
        for i in range(1, MAX+1):
            b += 2
            z = i*(a-i)
            d = 1/_safe(b+z*d)
            c = _safe(b+z/c)
            v *= c*d
            if abs(c*d-1) < EPS:
                return _clip(scale*v)
    raise ArithmeticError("不完全伽马函数未收敛")


def probability(test, x, df, tail):
    """df for Pearson r is n-2. F requires [df1, df2]."""
    if test not in ('t', 'r', 'F', 'chi2') or not isfinite(x) or abs(x) > 1e12:
        raise ValueError("统计量或检验类型无效")
    if len(df) != (2 if test == 'F' else 1) or not all(0 < d <= 1e7 for d in df):
        raise ValueError("自由度个数或范围无效")
    a = df[0]
    if test in ('F', 'chi2'):
        if x < 0 or tail != 'greater':
            raise ValueError("F、卡方仅支持非负统计量和右尾")
        if test == 'F':
            b = df[1]
            return _beta(b/2, a/2, b/(b+a*x))
        return _gamma_q(a/2, x/2)
    if test == 'r':
        if abs(x) > 1:
            raise ValueError("相关系数超界")
        two = _beta(a/2, .5, (1-abs(x))*(1+abs(x)))
    else:
        two = _beta(a/2, .5, a/(a+x*x))
    if tail == 'two-sided':
        return two
    if tail not in ('less','greater'):
        raise ValueError("尾型无效")
    return two/2 if (x >= 0) == (tail == 'greater') else 1-two/2
