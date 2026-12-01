# -*- coding: utf-8 -*-
"""
fetch_month_spread.py
拉取 LC(碳酸锂)/LI(氢氧化锂) 所有合约月份的日结算价历史（新浪财经 getDailyKLine，字段 s=结算价），
写入 data/month_spread.json，供前端「月差/期限结构曲线」使用。

用法：python fetch_month_spread.py
输出：data/month_spread.json
  结构：
  {
    "meta": {"generated":"...", "products":["LC","LI"], "note":"s=结算价(元/吨), o/h/l/c/v/p 为开高低收/量/仓"},
    "contracts": {
       "LC2705": [{"d":"2026-05-20","s":182520.0}, ...],
       ...
    }
  }
"""
import requests, json, re, datetime, os, sys, time

H = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)',
     'Referer': 'https://finance.sina.com.cn/',
     'Accept': '*/*'}
RE = re.compile(r'=\s*\((\[.*\])\)', re.S)

def fetch(sym):
    url = ('https://stock2.finance.sina.com.cn/futures/api/jsonp.php/var%20_=/'
           'InnerFuturesNewService.getDailyKLine?symbol=' + sym)
    for attempt in range(2):
        try:
            r = requests.get(url, headers=H, timeout=20)
            m = RE.search(r.text)
            if m:
                arr = json.loads(m.group(1))
                if isinstance(arr, list) and arr:
                    return arr
        except Exception:
            pass
        time.sleep(0.3)
    return []

def month_strs(start_y, start_m, end_y, end_m):
    out = []
    y, m = start_y, start_m
    while (y, m) <= (end_y, end_m):
        out.append('%02d%02d' % (y % 100, m))
        m += 1
        if m > 12:
            m = 1; y += 1
    return out

def main():
    # LC 上市 2023-07-21；LI(氢氧化锂) 上市 2026-11-26。当前约 2026-12。
    # 枚举从上市次月至当前+11个月（覆盖 12 个挂牌月：近月..次11月），过期合约返回空则跳过。
    today = datetime.date.today()
    ey, em = today.year, today.month + 11                        # 当前+11月（挂牌窗口上限）
    while em > 12:
        em -= 12; ey += 1
    lc_m = month_strs(2023, 8, ey, em)                          # LC2308..当前+11月
    li_m = month_strs(2026, 11, ey, em)                         # LI2611..当前+11月
    contracts = {}
    total = 0
    for prod, months in (('LC', lc_m), ('LI', li_m)):
        for mm in months:
            sym = prod + mm
            arr = fetch(sym)
            total += len(arr)
            if arr:
                # 只留结算价字段（月差/期限结构仅需 日期+结算价），数值化
                contracts[sym] = [{'d': x['d'], 's': float(x['s'])} for x in arr]
            print(sym, 'n=%d' % len(arr), flush=True)
    data = {
        'meta': {
            'generated': today.strftime('%Y-%m-%d %H:%M:%S'),
            'products': ['LC', 'LI'],
            'note': 's=结算价(元/吨)；LC(碳酸锂)上市2023-07-21；LI(氢氧化锂)上市2026-11-26；数据源新浪财经getDailyKLine'
        },
        'contracts': contracts
    }
    here = os.path.dirname(os.path.abspath(__file__))
    out = os.path.join(here, 'data', 'month_spread.json')
    with open(out, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False)
    print('WROTE %s  contracts=%d rows=%d' % (out, len(contracts), total))

import time
if __name__ == '__main__':
    main()
