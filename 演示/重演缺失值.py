"""“没化验的人被当成达标”会差多少：页面上那个开关的数从这里来。数据要自己下载，这里不转存逐人数据。

数据：NHANES 2011–2012，美国 CDC 公开。
  GHB_G.xpt  糖化血红蛋白化验
  df.rds     参加者年龄，来自 github.com/lilykoff/nhanes_steps_mortality
需要：pip install pyreadr pandas
用法：python 重演缺失值.py GHB_G.xpt df.rds
"""
import json
import sys
from pathlib import Path

import pandas as pd
import pyreadr

g, d = pd.read_sas(sys.argv[1]), pyreadr.read_r(sys.argv[2])[None]
a = d[d.data_release_cycle.astype(str).isin(['7', '7.0', 'G']) & (d.age_in_years_at_screening >= 18)]
x = a[['SEQN']].assign(SEQN=a.SEQN.astype(float)).merge(g, on='SEQN', how='left').LBXGH
out = {'line': 6.5, 'missing': int(x.isna().sum()),                 # 只留每个化验值有几个人，不留是谁
       'bins': [[float(v), int(n)] for v, n in x.dropna().round(1).value_counts().sort_index().items()]}
web = Path(__file__).resolve().parent.parent / 'plugins/duigeshu/server/web/hba1c.json'
web.write_text(json.dumps(out, separators=(',', ':')), encoding='utf-8')
have, hit = sum(n for _, n in out['bins']), sum(n for v, n in out['bins'] if v >= out['line'])
every = have + out['missing']
print(f'成年人 {every}，有化验值 {have}，没有 {out["missing"]}')
print(f'照实算：{hit} ÷ {have} = {100 * hit / have:.1f}%')
print(f'没化验的也当成达标：{hit + out["missing"]} ÷ {every} = {100 * (hit + out["missing"]) / every:.1f}%')
