"""Synthetic regression cases for the two checks introduced in 0.2.3."""
import unittest

from check import BAD, NA, OK, check

ONE = dict(source='合成 / 表 A', verified=True, kind='onesample', mean='12.00',
           sd='4.00', n=25, reference=10, reported_t='2.50', reported_d='0.50')
DELTA = dict(source='合成 / 表 B', verified=True, kind='change',
             before='80.0', after='100.0', reported='25%')


class NewChecks(unittest.TestCase):
    def expect(self, claim, state, phrase='', **updates):
        result = check({**claim, **updates})
        self.assertEqual(set(result), set('圈住的数 出处 算式 结果 可能的正当原因 建议'.split()))
        self.assertEqual(result['结果'], state, result)
        self.assertIn(phrase, str(result))
        return result

    def test_all_required(self):
        for claim in (ONE, DELTA):
            for key in claim.keys() - {'verified'}:
                with self.subTest(kind=claim['kind'], key=key):
                    self.expect({k:v for k,v in claim.items() if k != key}, NA)
                    for empty in (None, '', ' ' if key == 'source' else 'NaN', False):
                        self.expect(claim, NA, **{key:empty})

    def test_read_guards(self):
        for row in (ONE, DELTA):
            self.expect(row, NA, original={'source':'别处'})
            self.expect(row, NA, read_flags=['错列'])
        self.expect(ONE, NA, reported_t='12.0', verified=False)
        self.expect(DELTA, NA, reported='40%', verified=False)

    def test_single(self):
        out = self.expect(ONE, OK, 'df = 24')
        self.assertEqual(out['圈住的数'], 't=2.50，d=0.50')
        self.expect(ONE, OK, mean='8.00', reported_t='−２．５０', reported_d='-.50')
        self.expect(ONE, OK, mean='10.00', reported_t='0.0', reported_d='0')
        self.expect(ONE, OK, n=10, reported_t='1.58')

    def test_invalid(self):
        for n in (0, 1, '2.5', -10, '1e18'):
            self.expect(ONE, NA, n=n)
        for sd in ('0','-1','Infinity'):
            self.expect(ONE, NA, sd=sd)

    def test_disagreement(self):
        self.expect(ONE, BAD, '所报 t 超出', reported_t='2.80')
        self.expect(ONE, BAD, '所报 d 超出', reported_d='0.60')
        self.expect(ONE, BAD, reported_t='10.00', reported_d='2.00')

    def test_joint_bounds(self):
        # With M shown as 12, t=2 and d=0.60 are separately possible, never jointly.
        self.expect(ONE, BAD, '无法同时', mean='12', reported_t='2.00', reported_d='0.60')
        self.expect(ONE, NA, '末位舍入', mean='12', reported_t='3.00', reported_d='0.60')
        self.expect(ONE, NA, '末位舍入', mean='8', reported_t='-3.00', reported_d='-0.60')

    def test_direction(self):
        self.expect(ONE, NA, '绝对值', mean='8.00')
        self.expect(ONE, NA, '绝对值', reported_d='-0.50')
        self.expect(ONE, BAD, mean='8.00', reported_d='2.00', reported_t='10.00')

    def test_change_units(self):
        for report in ('25%', '＋２５．００％', '0.25', '.2500'):
            self.expect(DELTA, OK, reported=report)
        self.expect(DELTA, NA, '百分号', reported='25')
        self.expect(DELTA, BAD, reported='0.25%')
        self.expect(DELTA, OK, after=200, reported='150%')
        self.expect(DELTA, OK, after=80, reported='0%')

    def test_change_derivation(self):
        self.expect(DELTA, OK, before='1,000', after='750', reported='−25%')
        self.expect(DELTA, OK, before='-80.0', after='-100.0')
        self.expect(DELTA, OK, after='0', reported='-100%')
        self.expect(DELTA, OK, after='-80.0', reported='-200%')
        self.expect(DELTA, NA, '基期', before='0.00')
        self.expect(DELTA, BAD, reported='20%')

    def test_change_rounding(self):
        self.expect(DELTA, NA, '末位舍入', before='80', after='100', reported='26%')
        self.expect(DELTA, BAD, reported='26%')
        self.expect(DELTA, NA, before='80', after='60', reported='-26%')
        self.expect(DELTA, OK, before='3', after='4', reported='33.33%')
        self.expect(DELTA, NA, before='8.000', after='9.000', reported='12%')
        self.expect(DELTA, OK, before='8.000', after='9.000', reported='13%')


if __name__ == '__main__':
    unittest.main()
