"""短论文里的数都从这里来。数据要自己下载，这里不转存。

数据：NHANES 2011–2014 手环步数整理表 df.rds，来自 github.com/lilykoff/nhanes_steps_mortality
（对应论文 doi:10.1249/MSS.0000000000003616）。原始数据由美国 CDC 公开。
需要：pip install pyreadr pandas numpy
用法：python 重算一万步.py df.rds
"""
import json
import sys
from pathlib import Path

import pyreadr

A = {'ADEPT': 'total_adeptsteps', 'stepcount(SSL)': 'total_scsslsteps', 'Verisense(rev)': 'total_vsrevsteps',
     'Verisense': 'total_vssteps', 'stepcount(RF)': 'total_scrfsteps', 'Oak': 'total_oaksteps', 'ActiLife': 'total_actisteps'}

d = pyreadr.read_r(sys.argv[1])[None]
v = d[d.valid_accel.astype(str).isin(['True', '1', 'TRUE', '1.0']) & (d.age_in_years_at_screening >= 18)]
near = v[v.total_scrfsteps.between(9900, 10100)]
out = {'成年人': len(v), '恰好一万步': len(near), '占比': round(100 * len(near) / len(v), 1),
       '各算法': {k: [round(v[c].astype(float).mean()), round(near[c].astype(float).median())] for k, c in A.items()}}
Path(__file__).with_name('重算结果.json').write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding='utf-8')
print(json.dumps(out, ensure_ascii=False, indent=1))
