"""公开自测，全部为自编合成题，不属于盲测。每组前五题应报警，后五题应解释或暂缓。"""
import unittest
from collections import Counter
from check import check, OK, BAD, NA

CASES = []


def add(group, reason, expected, **values):
    number = len(CASES) % 10 + 1
    assert (expected == BAD) == (number <= 5)
    record = dict(kind=group, source=f'公开合成自测 {group}-{number:02}', verified=True)
    if group in ('t', 'F', 'chi2', 'r'):
        record.update(kind='pvalue', test=group)
    record.update(values)
    CASES.append((group, reason, expected, record))


for reason, result, n, exclusions, shown, flags in [
    ('漏减末项',BAD,100,[10,2],90,{}),
    ('重复减一项',BAD,200,[8,2],182,{}),
    ('千位错位',BAD,'12,000',['1,100'],'11,900',{}),
    ('零人剔除仍少一人',BAD,51,[0],50,{}),
    ('接近清空仍多报一人',BAD,999,[998],2,{}),
    ('全角分组',OK,'１２，０００',['２，０００'],'10,000',{}),
    ('两项人群重叠',NA,100,[20,10],75,dict(disjoint=False)),
    ('千位分组含糊',NA,'12,00',[200],1000,{}),
    ('列名尚待复核',NA,100,[25],70,dict(read_flags=['列不明'],verified=False)),
    ('实际无剔除',OK,'1,234',[],'１２３４',{})]:
    add('reconcile',reason,result,total=n,excluded=exclusions,reported=shown,**flags)

for reason, result, part, total, shown in [
    ('误标百分号',BAD,40,100,'0.40%'),
    ('向下截断',BAD,2,3,'66.6%'),
    ('分母错一位',BAD,7,200,'35.0%'),
    ('小数点错位',BAD,1,400,'2.50%'),
    ('越过末位边界',BAD,99,100,'99.1%'),
    ('可能写成小数',NA,40,100,'0.40'),
    ('半偶舍入',NA,1,8,'12%'),
    ('不足半个显示单位',OK,1,3000,'0.0%'),
    ('循环小数',OK,2,3,'66.7％'),
    ('千位与全角混写',OK,'１，２５０','10,000','12．5％')]:
    add('percentage',reason,result,part=part,total=total,reported=shown)

for group, bad_rows, other_rows in [
    ('t',
     [('2.28',30,'p>0.05'),('－2．28',30,'p＞0.05'),('2.280',30,'0.985'),
      ('2.000',10,'p<.02'),('0.000',9,'p<0.05')],
     [('正向单侧',NA,'2.000',10,'.0367'),('负向单侧',NA,'-2.000',10,'.0367'),
      ('精度不足',NA,'2.0',10,'.075'),('单样本量混入自由度',NA,'2.000',11,'.0734'),
      ('双侧原值',OK,'2.28',30,'p＜0.05')]),
    ('F',
     [('3.000',[4,20],'p>.20'),('1.000',[2,2],'p<.30'),('3.000',[2,2],'.350'),
      ('0.000',[2,2],'p<.01'),('9.000',[2,2],'p>.15')],
     [('颠倒自由度',NA,'3.000',[20,4],'.0432'),('报告翻倍',NA,'3.000',[2,2],'.500'),
      ('统计量舍入',NA,'1.0',[2,2],'.495'),('等分自由度',OK,'1.000',[2,2],'.500'),
      ('严格上界',OK,'3.000',[4,20],'p<.044')]),
    ('chi2',
     [('6.000',2,'p>.08'),('6.000',2,'p<.03'),('5.000',3,'.100'),
      ('0.000',2,'p<.01'),('4.000',2,'.315')],
     [('可能重复翻倍',NA,'6.000',2,'.0996'),('可能误减半',NA,'6.000',2,'.0249'),
      ('统计量舍入',NA,'6.0',2,'.0502'),('右尾临界点附近',OK,'6.000',2,'p<0.05'),
      ('科学计数法',OK,'4.000',2,'1.353e-1')]),
    ('r',
     [('.9700',2,'p>.05'),('-.9700',2,'p>.05'),('.9700',2,'.985'),
      ('.5000',2,'p<.10'),('-.8000',2,'.300')],
     [('负向单侧',NA,'-.8000',2,'.100'),('正向单侧',NA,'.8000',2,'.100'),
      ('把 n 写成 df',NA,'.5000',4,'.500'),('相关系数舍入',NA,'.5',2,'.470'),
      ('相关为零',OK,'0.0000',2,'1.000')])]:
    for x,df,shown in bad_rows:
        add(group,'精度与允许的尾型均不符',BAD,stat=x,df=df,reported=shown)
    for reason,result,x,df,shown in other_rows:
        add(group,reason,result,stat=x,df=df,reported=shown)

for reason,result,n,y,extra in [
    ('总和非整数',BAD,3,'1.34',{}),('负均值不可达',BAD,4,'-2.12',{}),
    ('零附近不可达',BAD,5,'.01',{}),('七分之一错位',BAD,7,'.15',{}),
    ('末位差一',BAD,10,'1.01',{}),('三分之一',OK,3,'0.33',{}),
    ('负数半入',OK,8,'－0．13',{}),('取舍边界',NA,8,'0.12',{}),
    ('加权均值',NA,3,'1.34',dict(weighted=True)),
    ('原始量并非整数',NA,3,'1.34',dict(integer_data=False))]:
    add('grim',reason,result,n=n,reported=y,**{'integer_data':True,**extra})

for reason,result,values,shown in [
    ('误将区间全宽当半宽',BAD,[1,2,3],'4.968'),
    ('错用正态近似',BAD,[0,2],'1.960'),
    ('标准误错位',BAD,[1,2,3],'.0577'),
    ('常数列声称有波动',BAD,[5,5,5],'.01'),
    ('样本标准差末位错',BAD,[1,2,3],'1.001'),
    ('独立重复的 t 区间',OK,[0,2],'12.706'),
    ('样本标准差',OK,[1,2,3],'1.000'),
    ('标准误',OK,[1,2,3],'.577'),
    ('平均绝对偏差',OK,[1,2,3],'.667'),
    ('常数列四者相同',NA,[2,2,2],'0.00')]:
    add('errorbar',reason,result,values=values,reported=shown)

reference = dict(metric='male',low_pct='45',high_pct='55',source='模拟表 B',database='模拟库',
                 population='全部合成记录',denominator='所有合成记录',time_window='基线',
                 definition='按登记值',basis='人为设定的测试区间',comparable=True)
for reason,result,part,extra,overrides in [
    ('低一人',BAD,449,{},{}),('高一人',BAD,551,{},{}),
    ('误用百分数作人数',BAD,50,{},{}),('全零',BAD,0,{},{}),('全部入选',BAD,1000,{},{}),
    ('下界闭合',OK,450,{},{}),('时间窗不一致',NA,600,dict(time_window='末次'),{}),
    ('分母不可比',NA,620,dict(denominator='部分记录'),{}),
    ('没有区间依据',NA,300,{},dict(basis='')),('不可比',NA,300,{},dict(comparable=False))]:
    add('profile',reason,result,metric='male',part=part,total=1000,reference={**reference,**overrides},**extra)


class PublicChallenge(unittest.TestCase):
    """One independently labelled assertion per case."""


def make_test(record, expected, reason):
    def test(self):
        result = check(record)
        self.assertEqual(result['结果'],expected,(reason,record,result))
    return test


assert len(CASES)==90 and set(Counter(r[0] for r in CASES).values())=={10}
for idx,(group,reason,expected,record) in enumerate(CASES,1):
    setattr(PublicChallenge, f'test_{idx:02d}_{group}',make_test(record,expected,reason))

if __name__=='__main__':
    unittest.main()

