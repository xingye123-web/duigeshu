"""Check a structured claim. Inputs are data only, no evaluation or network."""
import json
import sys
import re
from functools import lru_cache
from decimal import Decimal as D, InvalidOperation, ROUND_HALF_UP, ROUND_HALF_EVEN, ROUND_CEILING, localcontext
from pathlib import Path
from distributions import probability

OK, BAD, NA = "吻合", "不一致", "无法核验"


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


_PUNCT = str.maketrans('−－＋．，％＜＞＝０１２３４５６７８９', '--+.,%<>=0123456789')


def normalized(raw):
    return str(raw).strip().translate(_PUNCT)


def dec(raw):
    s = normalized(raw)
    if ',' in s:
        require(len(s) <= 64 and re.fullmatch(
            r'[+-]?[1-9][0-9]{0,2}(?:,[0-9]{3})+(?:\.[0-9]+)?(?:[Ee][+-]?[0-9]+)?', s),
            '千分位分组不明确，请核对原文')
        s = s.replace(',', '')
    require(0 < len(s) <= 64 and '_' not in s, '数字长度或格式有误')
    try:
        value = D(s)
    except InvalidOperation:
        raise ValueError('无法解析数字，请核对原文') from None
    require(value.is_finite() and -100 <= value.as_tuple().exponent <= 40 and value.adjusted() <= 40,
            '数字超出支持范围')
    return value


def count(raw, minimum=0):
    v = dec(raw)
    require(v == int(v) and minimum <= v <= 10**15, '请核对人数或样本量')
    return int(v)


def unit(x):
    return D(1).scaleb(x.as_tuple().exponent)


def matches(value, report):
    return value.quantize(unit(report), rounding=ROUND_HALF_UP) == report


def reconcile(c):
    n = count(c['total'])
    require(isinstance(c['excluded'], list), '剔除人数应为列表')
    excluded = [count(x) for x in c['excluded']]
    y = count(c['reported'])
    left = n-sum(excluded)
    require(left >= 0 and c.get('disjoint', True) is True, '请先确认剔除项互斥且无重复计数')
    eq = ' − '.join(map(str, [n]+excluded)) + f' = {left}'
    if left == y:
        return OK, eq, []
    if 'disjoint' not in c and left < y <= n - max(excluded, default=0):
        return BAD, eq, ['如果同一个人占了几条剔除原因，剩下的人会更多；请确认这几项有没有重叠']
    return BAD, eq, []


def ratio(c):
    a, b = count(c['part']), count(c['total'], 1)
    require(a <= b, '分子大于分母，请核对人群或列名')
    return D(a)*100/b, f'{a} ÷ {b} × 100%'


def percentage(c):
    value, eq = ratio(c)
    text = normalized(c['reported'])
    report = dec(text.removesuffix('%'))
    require(0 <= report <= 100, '比例应按百分数输入')
    eq += f' = {value:.12g}%'
    if matches(value, report):
        return OK, eq, []
    if not text.endswith('%') and report <= 1 and matches(value/100, report):
        return NA, eq, ['可能是小数写法']
    if value.quantize(unit(report), rounding=ROUND_HALF_EVEN) == report or (
            not text.endswith('%') and report <= 1 and (value/100).quantize(unit(report), rounding=ROUND_HALF_EVEN) == report):
        return NA, eq, ['取舍边界，半偶舍入可解释']
    return BAD, eq, []


def grim(c):
    n = count(c['n'], 1)
    require(c.get('integer_data') is True and not c.get('weighted'), 'GRIM 只适用于等权整数观测')
    y = dec(c['reported'])
    h = unit(y)/2
    lo, hi = n*(y-h), n*(y+h)
    start = int(lo.to_integral_value(rounding=ROUND_CEILING))
    eq = f'n={n}，整数总和 S 需在 {lo} 至 {hi} 之间，按原精度复核 S/n'
    for s in (start, start+1):
        if matches(D(s)/n, y):
            return OK, eq+f'；可取 S={s}', []
    if any(D(s)/n == y-h or D(s)/n == y+h for s in (start, start+1)):
        return NA, eq, ['取舍边界，需核实舍入规则']
    return BAD, eq, ['复核实际样本量、缺失值和量表是否先求过平均']


@lru_cache(maxsize=256)
def t95(df):
    """Two-sided 95% critical t. For df >= 1, the maximum is below 13."""
    require(isinstance(df, int) and 1 <= df <= 99999, 't 临界值自由度超出范围')
    lo, hi = 0., 13.
    for _ in range(60):
        mid = (lo + hi) / 2
        if probability('t', mid, [df], 'greater') > .025:
            lo = mid
        else:
            hi = mid
    return D(str((lo + hi) / 2))


def errorbar(c):
    vals = c['values']
    require(isinstance(vals, list) and 2 <= len(vals) <= 100000, '需要至少两个原始重复值')
    xs = [dec(v) for v in vals]
    y = dec(c['reported'])
    require(y >= 0, '误差长度应非负')
    n = len(xs)
    mean = sum(xs)/n
    sd = (sum((v-mean)**2 for v in xs)/(n-1)).sqrt()
    se = sd/D(n).sqrt()
    k = t95(n-1)
    choices = {'样本标准差 SD':sd, '标准误 SE':se,
               '95% 置信区间半宽':k*se,
               '平均绝对偏差':sum(abs(v-mean) for v in xs)/n}
    compatible = [k for k,v in choices.items() if matches(v,y)]
    eq = (f'n={n}，均值={mean:.10g}，SD=√(Σ(x−均值)²/(n−1))，SE=SD/√n，95% 半宽=t(0.975,{n-1})×SE={k:.10g}×SE，平均绝对偏差=Σ|x−均值|/n。'
          + '，'.join(f'{k}={v:.10g}' for k,v in choices.items()))
    if len(compatible) > 1:
        return NA, eq, ['分不出来，以下定义均相符：'+'、'.join(compatible)]
    if compatible:
        return OK, eq+'，相符项为'+compatible[0], []
    if any(abs(v-y)==unit(y)/2 for v in choices.values()):
        return NA, eq, ['取舍边界，需核实舍入规则']
    # 原始值带小数，多半也是舍入过的。每个值最多差 h，SD 最多差 h√(n/(n−1))，平均绝对偏差最多差 h。整数可能是计数，不放宽。
    h = max(unit(v) for v in xs)/2 if any(v.as_tuple().exponent < 0 for v in xs) else D(0)
    ds = h*(D(n)/(n-1)).sqrt()
    slack = {'样本标准差 SD':ds, '标准误 SE':ds/D(n).sqrt(), '95% 置信区间半宽':k*ds/D(n).sqrt(), '平均绝对偏差':h}
    near = [name for name, v in choices.items() if h and abs(v-y) <= slack[name]+unit(y)/2]
    if near:
        return NA, eq, ['原始值按末位舍入估计，可以解释：'+'、'.join(near)+'。请用未舍入的数据再算']
    return BAD, eq, ['可能使用其他置信水平、总体标准差或不同重复单位']


def profile(c):
    require(c['metric'] in ('prevalence','male','mortality','subsample'), '未识别人群指标')
    v, eq = ratio(c)
    shown = v.quantize(D('0.01'), rounding=ROUND_HALF_UP)
    eq += f' ≈ {shown:.2f}%'
    ref = c.get('reference', {})
    require(isinstance(ref,dict), 'reference 应为对象')
    fields = ('database','population','denominator','time_window','definition','basis')
    missing = [key for key in (*fields,'source','metric')
               if not isinstance(ref.get(key),str) or not ref[key].strip()]
    missing += [key for key in ('low_pct','high_pct')
                if ref.get(key) is None or not str(ref[key]).strip()]
    if 'comparable' not in ref and 'comparable' not in c:
        missing.append('comparable')
    if missing:
        return NA, eq, ['参照表缺少字段 ' + '、'.join(missing)]
    require(ref['source'].strip()!=c['source'].strip(), '参照与被核验来源相同，请提供独立出处')
    mismatches = [key for key in ('metric', *fields[:-1])
                  if key in c and str(c[key]).strip() != ref[key].strip()]
    if mismatches:
        return NA, eq, ['参照口径不符 ' + '、'.join(mismatches)]
    if not all(obj.get('comparable',True) is True for obj in (c,ref)):
        return NA, eq, ['comparable 未确认为 true，请核对同库、同人群、同分母、同时段和定义']
    low, high = dec(ref['low_pct']), dec(ref['high_pct'])
    require(0 <= low <= high <= 100, '缺少有效的百分比参照范围')
    eq += f'，参照范围 [{low}, {high}]%，依据为 {ref["basis"]}'
    if low <= v <= high:
        return OK, eq, []
    # A published endpoint may be rounded. Only use its displayed precision
    # when the reference explicitly declares this, never for exact cutoffs.
    boundary = low if v < low else high
    if ref.get('rounded_bounds') is True and matches(v, boundary):
        return NA, eq, ['与参照端点的差异可由舍入解释，请查未舍入的分子与分母']
    return BAD, eq, ['超出给定范围仅提示复核，核对筛选条件、随访时间和分母']


def parse_p(raw):
    s = normalized(raw).lower().removeprefix('p').strip().replace('≤','<=').replace('≥','>=')
    op = next((k for k in ('<=','>=','<','>','=') if s.startswith(k)), '=')
    y = dec(s.removeprefix(op))
    require(0 <= y <= 1 and not (op=='<' and y==0 or op=='>' and y==1), '请核对 p 值和不等号')
    def accepts(p):
        p = D(str(p))
        return {'<':p<y,'<=':p<=y,'>':p>y,'>=':p>=y,'=':matches(p,y)}[op]
    return accepts, y, op


def pvalue(c):
    test = c['test']
    raw = dec(c['stat'])
    x = float(raw)
    df = c['df']
    dims = [float(dec(v)) for v in (df if isinstance(df,list) else [df])]
    default = 'two-sided' if test in ('t','r') else 'greater'
    tail = c.get('tail',default)
    accepts, threshold, op = parse_p(c['reported'])
    p = probability(test,x,dims,tail)
    eq = f'{test}={raw}，df={df}，{tail}，按分布重算 p≈{p:.12g}'
    if p == 0 and not (test=='r' and abs(raw)==1):
        return NA, eq, ['尾概率超出浮点精度，需提高计算精度']
    if threshold == 0 and p > 0 and op == '=' and matches(D(str(p)), threshold):
        return NA, eq, ['p 值按所示精度显示为零，请报告上限或更多有效位']
    if accepts(p):
        return OK, eq, []
    reasons = []
    if c.get('stat_rounded',True):
        half = float(unit(raw)/2)
        left, right = x-half, x+half
        if test in ('F','chi2'):
            left = max(0., left)
        if test=='r':
            left, right = max(-1.,left), min(1.,right)
        ps = [probability(test,z,dims,tail) for z in (left,right)]
        if left <= 0 <= right:
            ps.append(probability(test,0,dims,tail))
        if any(accepts(v) for v in ps) or (op == '=' and min(ps) <= float(threshold) <= max(ps)):
            reasons.append('统计量按所示末位舍入可以解释')
    if test in ('t','r'):
        alternatives = ['two-sided']
        if x != 0:
            alternatives.append('greater' if x > 0 else 'less')
        for alt in alternatives:
            if alt!=tail and accepts(probability(test,x,dims,alt)):
                reasons.append(f'替代尾型 {alt} 可解释，请依据原文确认')
    if op == '=' and p*2 <= 1 and accepts(2*p):
        reasons.append('报告值与重算值的两倍相符，请核对是否重复翻倍')
    if op == '=' and accepts(p/2):
        reasons.append('报告值与重算值的一半相符，请核对检验定义')
    if test=='F' and dims[0]!=dims[1] and accepts(probability(test,x,dims[::-1],tail)):
        reasons.append('分子、分母自由度互换可解释')
    if test=='r' and dims[0]>2 and accepts(probability(test,x,[dims[0]-2],tail)):
        reasons.append('所填自由度可能是样本量 n，需核实 df=n−2')
    if test=='t' and dims[0]>1 and accepts(probability(test,x,[dims[0]-1],tail)):
        reasons.append('若填写的是单样本量 n，df=n−1 可解释')
    return (NA if reasons else BAD), eq, reasons

def span(x):
    """Closed bounds include ambiguous half-way cases for conservative decisions."""
    half = unit(x)/2
    return x-half, x+half


def quotient_bounds(nums, dens):
    require(not dens[0] <= 0 <= dens[1], '分母的舍入范围含零')
    values = [x/y for x in nums for y in dens]
    return min(values), max(values)


def overlaps(*intervals):
    return max(lo for lo, hi in intervals) <= min(hi for lo, hi in intervals)


def onesample(c):
    mean, sd, ref = (dec(c[k]) for k in ('mean', 'sd', 'reference'))
    n = count(c['n'], 2)
    require(sd > 0, '样本标准差必须为正')
    t0, d0 = dec(c['reported_t']), dec(c['reported_d'])
    root = D(n).sqrt()
    d = (mean-ref)/sd
    t = d*root
    bounds = quotient_bounds([m-ref for m in span(mean)], span(sd))
    eq = (f'd = ({mean} − ({ref})) ÷ {sd} ≈ {d:.10g}，t = d × √{n} ≈ {t:.10g}，'
          f'df = {n-1}。按均值和 SD 末位估计，d 约在 [{bounds[0]:.10g}, {bounds[1]:.10g}]，'
          f't 约在 [{bounds[0]*root:.10g}, {bounds[1]*root:.10g}]')
    if matches(d, d0) and matches(t, t0):
        return OK, eq, []
    # Both statistics must arise from the same unrounded effect size.
    t_as_d = tuple(x/root for x in span(t0))
    d_span = span(d0)
    if overlaps(bounds, d_span, t_as_d):
        return NA, eq, ['均值、SD 和报告值的末位舍入可以解释，请查未舍入数据']
    if any(overlaps(bounds, a, b)
           for a in (d_span, span(-d0))
           for b in (t_as_d, tuple(-x for x in reversed(t_as_d)))):
        return NA, eq, ['绝对值可相符，请核实减法方向及是否只报大小']
    if ref.as_tuple().exponent < 0:
        wide = quotient_bounds([m-r for m in span(mean) for r in span(ref)], span(sd))
        if overlaps(wide, d_span, t_as_d):
            return NA, eq, ['参照值如果也舍入过，可以解释，请查它的未舍入数据']
    issues = []
    if not overlaps(bounds, t_as_d):
        issues.append('所报 t 超出重算范围')
    if not overlaps(bounds, d_span):
        issues.append('所报 d 超出重算范围')
    if not overlaps(d_span, t_as_d):
        issues.append('所报 t 与 d 无法同时满足 t = d × √n')
    return BAD, eq, issues + ['请核对参照值、人数和效应量定义']


def change(c):
    before, after = dec(c['before']), dec(c['after'])
    require(before != 0, '基期为零，变化率无定义')
    text = normalized(c['reported'])
    percent = text.endswith('%')
    report = dec(text.removesuffix('%'))
    scale = 100 if percent else 1
    value = (after-before)/before
    low, high = quotient_bounds(span(after), span(before))
    bounds = (low-1, high-1)
    eq = (f'({after} − ({before})) ÷ ({before}) ≈ {value:.10g}，即 {value*100:.10g}%，'
          f'按前后值末位估计约在 [{bounds[0]*100:.10g}%, {bounds[1]*100:.10g}%]')
    if matches(value*scale, report):
        return OK, eq, []
    if overlaps(bounds, tuple(x/scale for x in span(report))):
        return NA, eq, ['前后值或报告值的末位舍入可以解释，请查未舍入数据']
    if not percent and overlaps(bounds, tuple(x/100 for x in span(report))):
        return NA, eq, ['可能漏写百分号，请核对单位']
    return BAD, eq, ['请核对基期、前后顺序、单位，以及是否报告了降幅的绝对值']


CHECKS = dict(reconcile=reconcile, percentage=percentage, pvalue=pvalue,
              grim=grim, errorbar=errorbar, profile=profile,
              onesample=onesample, change=change)


def check(c):
    if not isinstance(c,dict):
        c = {}
    source = c.get('source')
    report = c.get('reported','')
    kind = c.get('kind')
    if kind == 'profile':
        report = f"{c.get('part','?')}/{c.get('total','?')}"
    if kind == 'onesample':
        report = f"t={c.get('reported_t','?')}，d={c.get('reported_d','?')}"
    eq = '输入不足，未计算'
    try:
        require(isinstance(source,str) and source.strip(), '缺少原文出处')
        require(isinstance(kind,str) and kind in CHECKS, '未知核验类型')
        if c.get('read_flags'):
            raise ValueError('先核对原文的指数、负号和列名：'+str(c['read_flags']))
        if 'original' in c:
            original = c['original']
            require(isinstance(original,dict) and original, '原文复核字段为空')
            for key, value in original.items():
                require(key in c and normalized(value) == normalized(c[key]),
                        f'字段 {key} 与原文不一致，请复核指数、负号和列名')
        with localcontext() as ctx:
            ctx.prec = 180
            state, eq, why = CHECKS[kind](c)
        if kind == 'profile' and isinstance(c.get('reference',{}).get('source'),str) and c['reference']['source'].strip():
            source += ' | 参照：'+c['reference']['source']
        if state == BAD and c.get('verified') is not True:
            state = NA
            why.insert(0,'先对照原文复核指数、负号和列名，再确认是否不一致')
    except KeyError as err:
        state, why = NA, ['缺少字段 '+str(err)]
    except (ValueError, ArithmeticError, TypeError) as err:
        state, why = NA, [str(err)]
    advice = {OK:'在当前输入和精度下相符，仍需确认来源及方法。',
              BAD:'复核原始数据和方法，差异本身不能说明原因。',
              NA:'补充证据或确认口径后再核验。'}[state]
    return {'圈住的数':str(report),'出处':source if isinstance(source,str) else '',
            '算式':eq,'结果':state,'可能的正当原因':why,'建议':advice}


def main():
    if len(sys.argv)>2:
        raise SystemExit('python check.py [input.json]')
    raw = Path(sys.argv[1]).read_bytes() if len(sys.argv)==2 else sys.stdin.buffer.read()
    data = json.loads(raw.decode('utf-8-sig'),parse_float=str)
    ans = [check(c) for c in data] if isinstance(data,list) else check(data)
    sys.stdout.buffer.write((json.dumps(ans,ensure_ascii=False,indent=2)+'\n').encode('utf8'))


if __name__ == '__main__':
    main()

