import unittest
from check import check, OK, BAD, NA

BASE = dict(source='合成样例 / 表 1', verified=True)
REF = dict(source='独立合成对照 / 表 2',metric='male',low_pct=45,high_pct=55, **{'database': '模拟库', 'population': '基线合成人群', 'denominator': '所有入组者', 'time_window': '基线', 'definition': '按登记字段', 'basis': '合成区间，仅作测试', 'comparable': True})
CASES = {
    'reconcile': [
        (dict(total=22309,excluded=[1538,909,238]), '19624','19625'),
        (dict(total=4604,excluded=[312,174,115]), '4003','4002'),
        (dict(total=100,excluded=[]), '100','99')],
    'percentage': [
        (dict(part=118381,total=502401), '23.6%','23.5%'),
        (dict(part=32709,total=502401), '6.5%','6.6%'),
        (dict(part=1,total=3), '33.33%','33.34%')],
    'grim': [(dict(n=n,integer_data=True), y, z)
             for n,y,z in [(3,'1.33','1.34'),(4,'2.25','2.11'),(5,'-1.20','-1.33')]],
    'errorbar': [(dict(values=[1,2,3]),y,z) for y,z in
                 [('1.000','0.888'),('0.577','0.700'),('0.667','1.200')]],
    'pvalue': [
        (dict(test='t',df=10,stat='2.0000'),'.0734','.0030'),
        (dict(test='F',df=[4,20],stat='3.0000'),'.0432','.0030'),
        (dict(test='chi2',df=3,stat='5.0000'),'.1718','.0030'),
        (dict(test='r',df=2,stat='.5000'),'.5000','.0650'),
        (dict(test='t',df=10,stat='-2.0000',tail='less'),'p<.04','p>.99'),
        (dict(test='t',df=10,stat='2.0000',tail='greater'),'p≤.04','p>.99'),
        (dict(test='F',df=[2,2],stat='1.0000'),'0.500','0.001'),
        (dict(test='F',df=[2,2],stat='3.0000'),'0.250','0.001'),
        (dict(test='chi2',df=2,stat='2.0000'),'0.3679','0.001'),
        (dict(test='chi2',df=2,stat='4.0000'),'0.1353','0.001'),
        (dict(test='r',df=2,stat='-.8000'),'0.200','0.003'),
        (dict(test='r',df=2,stat='.2500'),'0.750','0.003')],
    'profile': [(dict(metric=m,total=100,comparable=True,reference={**REF,'metric':m}),y,z)
                for m,y,z in [('male',45,44),('mortality',50,60),('subsample',55,56),('prevalence',49,22)]]
}
SKIPS = [
    dict(kind='percentage', part=1,total=0,reported='1%'),
    dict(kind='percentage',part=1,total=8,reported='12%'),
    dict(kind='reconcile',total=1,excluded=[1,1],reported=0),
    dict(kind='reconcile',total=1,excluded=[0],reported=0,verified=False),
    dict(kind='reconcile',total=5,excluded=[],reported=4,read_flags=['疑似丢负号']),
    dict(kind='grim',n=3,reported='3.33',integer_data=False),
    dict(kind='grim',n=3,reported='3.33',integer_data=True,weighted=True),
    dict(kind='grim',n=2,reported='0',integer_data=True,source=''),
    dict(kind='errorbar',values=[3,3,3],reported='0.00'),
    dict(kind='errorbar',values=[1],reported='0.00'),
    dict(kind='profile',metric='male',part=1,total=3),
    dict(kind='profile',metric='male',part=1,total=3,comparable=False,reference=REF),
    dict(kind='profile',metric='male',part=1,total=3,comparable=True,reference={**REF,'source':''}),
    dict(kind='pvalue',test='F',df=[20,4],stat='3.0000',reported='0.0432'),
    dict(kind='pvalue',test='t',df=10,stat='2.0000',reported='0.0367'),
    dict(kind='pvalue',test='t',df=10,stat='2.0000',reported='0.1468'),
    dict(kind='pvalue',test='t',df=10,stat='2.0',reported='0.075'),
    dict(kind='pvalue',test='r',df=4,stat='0.5000',reported='0.500'),
    dict(kind='pvalue',test='r',df=1,stat='1.2',reported='0.1'),
    dict(kind='pvalue',test='t',df=0,stat='2.0',reported='0.1'),
    dict(kind='pvalue',test='chi2',df=5,stat='-1',reported='0.1'),
    dict(kind='pvalue',test='F',df=1,stat=1,reported='0.2'),
    dict(kind='percentage',part='NaN',total=1,reported='0%'),
    dict(kind='pvalue',test='t',df=10,stat='9.0000',reported='0.000'),
    dict(kind='pvalue',test='t',df=10,stat='2.0000',reported='0.0734',original={'stat':'-2.0000'}),
    dict(kind='percentage',part=10,total=100,reported='10%',original={'part':'1e-2'}),
    dict(kind='percentage',part=10,total=100,reported='10%',original={'column':'B'}),
    dict(kind='reconcile',total=10,excluded=[],reported=10,read_flags=['列名不明确']),
]


class Claims(unittest.TestCase):
    def test_ambiguous(self):
        self.assertIn('分不出来',str(check({**BASE,**SKIPS[8]})))


def case(payload,expected):
    def run(self):
        result = check({**BASE,**payload})
        self.assertEqual(result['结果'],expected,result)
        self.assertEqual(set(result),set('圈住的数 出处 算式 结果 可能的正当原因 建议'.split()))
    return run


for kind, rows in CASES.items():
    for i,(args,yes,no) in enumerate(rows):
        for expected,value in [(OK,yes),(BAD,no)]:
            key = 'part' if kind=='profile' else 'reported'
            setattr(Claims, f'test_{kind}_{i}_{expected}',case(dict(kind=kind,**args,**{key:value}),expected))
for i, args in enumerate(SKIPS):
    setattr(Claims,f'test_skip_{i}',case(args,NA))

if __name__=='__main__':
    unittest.main()

