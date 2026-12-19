"""Regression cases for v0.2. All inputs here are synthetic."""
import unittest
from check import check, t95, OK, BAD, NA
from test_check import BASE, REF, case

pct = dict(kind='percentage',part=40,total=100)
stat = dict(kind='pvalue',test='t',stat='2.28',df=30)
profile = dict(kind='profile',metric='male',part=50,total=100)
tests = [
    (dict(pct,reported='0.40'),NA),
    (dict(pct,reported='0.40%'),BAD),
    (dict(pct,reported='40'),OK),
    (dict(pct,reported='４０．０％'),OK),
    (dict(pct,part='4,000',total='10,000',reported='40%'),OK),
    (dict(pct,part='０，４０',reported='40%'),NA),
    (dict(pct,part='40,00',reported='40%'),NA),
    (dict(pct,reported='40.0.0％'),NA),
    (dict(pct,reported='4 0.0%'),NA),
    (dict(kind='reconcile',total='22,309',excluded=['1,538',909,238],reported='19,624'),OK),
    (dict(kind='reconcile',total='1,002,000',excluded=['2,000'],reported='1,000,000'),OK),
    (dict(stat,reported='p>0.05'),BAD),
    (dict(stat,stat='－２．２８',reported='p＞０．０５'),BAD),
    (dict(stat,reported='p<0.05'),OK),
    (dict(stat,reported='p<0.02'),NA),
    (dict(stat,reported='p = 0.985'),BAD),
    (dict(stat,reported='p = 0.015'),NA),
    (dict(stat,stat='-2.28',reported='p = 0.015'),NA),
    (dict(stat,stat='-2.28',tail='greater',reported='p > 0.95'),OK),
    (dict(stat,reported='p=0.0 3'),NA),
    (dict(stat,test='chi2',df=2,stat='5.9915',reported='p < 0.04'),BAD),
    (dict(stat,test='chi2',df=2,stat='5.9915',reported='p > 0.07'),BAD),
    (dict(stat,test='chi2',df=2,stat='5.9915',reported='p = 0.10'),NA),
    (dict(stat,test='r',df=2,stat='-.9700',reported='p>0.05'),BAD),
    (dict(kind='errorbar',values=[1,2,3],reported='2.484'),OK),
    (dict(kind='errorbar',values=[0,2],reported='12.706'),OK),
    (dict(kind='errorbar',values=[1,2,3,4,5],reported='1.963'),OK),
    (dict(kind='errorbar',values=[1,2,3],reported='2.500'),BAD),
    (dict(kind='errorbar',values=[1,2,3],reported='2.000'),BAD),
    (dict(kind='errorbar',values=[1,2,3],reported='3.000'),BAD),
    (dict(profile,reference=REF),OK),
    (dict(profile,reference=REF,comparable=False),NA),
    (dict(profile,reference={**REF,'comparable':False},comparable=True),NA),
    (dict(profile,reference=REF,database='其他库'),NA),
    (dict(profile,reference={**REF,'basis':' '}),NA),
    (dict(profile,reference=None),NA),
    (dict(profile,reference=REF,part=60),BAD),
]


class Changes(unittest.TestCase):
    def test_profile_display(self):
        for part,total,shown in [(118381,502401,'23.56%'),(32709,502401,'6.51%'),
                                 (1,8,'12.50%'),(1,32,'3.13%'),(0,50,'0.00%')]:
            for ref in (REF,{},dict(REF,comparable=False)):
                c = dict(BASE,kind='profile',metric='male',part=part,total=total,reference=ref)
                self.assertIn(' ≈ '+shown,check(c)['算式'])

    def test_same_display_different_result(self):
        c=dict(BASE,kind='profile',metric='male',total=100000,reference=REF)
        for part,expected in [(44999,BAD),(45000,OK),(55000,OK),(55001,BAD)]:
            result=check(dict(c,part=part))
            self.assertIn('45.00%' if part<50000 else '55.00%',result['算式'])
            self.assertEqual(result['结果'],expected)

    def test_reference_endpoint_precision(self):
        ref = dict(REF, low_pct='4.57', high_pct='5.04', rounded_bounds=True)
        for a,b,expected in [(4566,100000,NA), (50403,1000000,NA), (457,10000,OK),
                             (504,10000,OK), (4564,100000,BAD), (5046,100000,BAD)]:
            with self.subTest(part=a,total=b):
                c = dict(BASE,kind='profile',metric='male',part=a,total=b,reference=ref)
                self.assertEqual(check(c)['结果'],expected)
                if expected==NA:
                    self.assertEqual(check(dict(c, reference=dict(ref,rounded_bounds=False)))['结果'],BAD)
                    self.assertIn('舍入',str(check(c)['可能的正当原因']))

    def test_fraction_reason(self):
        self.assertIn('可能是小数写法',check({**BASE,**tests[0][0]})['可能的正当原因'])

    def test_t_critical(self):
        for df,expected in [(1,12.706204736),(2,4.302652730),(30,2.042272456)]:
            self.assertAlmostEqual(float(t95(df)),expected,places=8)

    def test_interval_label(self):
        self.assertIn('相符项为95% 置信区间半宽',check({**BASE,**tests[24][0]})['算式'])

    def test_missing_fields(self):
        for field in 'database population denominator time_window definition basis'.split():
            with self.subTest(field=field):
                ref = REF.copy()
                del ref[field]
                result = check({**BASE,**profile,'reference':ref})
                self.assertEqual(result['结果'],NA)
                self.assertIn(field,str(result['可能的正当原因']))


for i,(payload,expected) in enumerate(tests):
    setattr(Changes,f"test_{payload['kind']}_{i:02d}",case(payload,expected))

if __name__ == '__main__':
    unittest.main()
