#!/usr/bin/env python3
"""30种新算法正式方案池（用户2026-12-15晚定：老100个S方案全部去掉，至少30种全新算法）。

开创44种（A01-A44）全年299期模拟，按综合分（全年50%+近70期30%+近10期20%）
保留最精华30种入选正式方案池，淘汰14种。
入选30种：A44_双侧邻号都冷, A10_全偶数冷号, A06_间隔未到期, A28_平均间隔最长, A05_间隔正到期, A25_近3期连出号, A32_最热区间组冷号, A42_间隔波动最大, A12_全大号冷号, A23_刚休息号, A37_和值极大, A07_尾数轮换, A36_和值极小, A16_合数冷号, A39_缺期质数冷号, A26_跨度极小簇, A43_高比率短缺期, A38_上期镜像号, A33_奇偶各3冷号, A18_固定组合轮换, A30_长线最热反选, A31_尾数缺期最长, A34_大小各3冷号, A08_区间轮换, A17_生日号规避, A04_上期邻号减一, A03_上期邻号, A15_质数冷号, A20_共现最低, A02_上期开奖号复用
淘汰14种：A11_全小号冷号, A21_蒙特卡洛最低频, A40_频次中位, A27_缺期中段低频, A01_热号反选, A35_三区各2冷号, A13_和值中段过滤, A19_贝叶斯后验最低, A14_连号规避, A41_近60期频次最低, A09_全奇数冷号, A29_z分数最低, A24_尾数最热反选, A22_遗漏回补曲线
函数只吃 stats() 特征 dict（race.py 补充 _last/_period/_cooc/_w3/_tail_freq），
严格无未来函数，返回6个号码。整组6码一模一样的按去重规则排除不用。
"""
import itertools, random

C = list(range(1, 50))
PRIMES = [x for x in C if all(x % d for d in range(2, int(x ** 0.5) + 1))]
COMPOSITES = [x for x in C if x not in PRIMES and x > 1]
FIXED = [  # A18 预设10组，与历史无关
    [3, 11, 19, 27, 35, 44], [5, 13, 21, 29, 37, 46], [2, 10, 18, 26, 34, 42],
    [7, 15, 23, 31, 39, 47], [4, 12, 20, 28, 36, 45], [6, 14, 22, 30, 38, 48],
    [8, 16, 24, 32, 40, 49], [9, 17, 25, 33, 41, 43], [1, 11, 22, 33, 44, 49],
    [10, 20, 30, 40, 45, 48],
]

def _last(f):
    """上一期开奖号：stats 里 gap==0 即上一期出现过。"""
    return f.get("_last") or [x for x in C if f[x]["gap"] == 0]

def _cold(f, cands, n=6):
    return sorted(cands, key=lambda x: (-f[x]["gap"], f[x]["freq"], x))[:n]

def a01(f):  # 热号反选：近10期最热6个
    return sorted(C, key=lambda x: (-f[x]["w10"], -f[x]["freq"], x))[:6]

def a02(f):  # 上期开奖号复用：去掉最大号
    last = sorted(_last(f))
    return last[:6] if len(last) >= 6 else (last + _cold(f, [x for x in C if x not in last]))[:6]

def a03(f):  # 上期邻号+1
    nb = sorted({x % 49 + 1 for x in _last(f)})
    return (nb + _cold(f, [x for x in C if x not in nb]))[:6]

def a04(f):  # 上期邻号-1
    nb = sorted({(x - 2) % 49 + 1 for x in _last(f)})
    return (nb + _cold(f, [x for x in C if x not in nb]))[:6]

def a05(f):  # 间隔正到期：|gap-mean|最小
    return sorted(C, key=lambda x: (abs(f[x]["gap_minus_mean"]), x))[:6]

def a06(f):  # 间隔未到期：gap/mean≈0.5
    return sorted(C, key=lambda x: (abs(f[x]["gap_over_mean"] - 0.5), x))[:6]

def a07(f):  # 尾数轮换：尾数最久未出的6个尾数，各取该尾数缺期最长号
    tails = sorted(range(10), key=lambda t: (-max(f[x]["tail_gap"] for x in C if x % 10 == t), t))[:6]
    return [_cold(f, [x for x in C if x % 10 == t])[0] for t in tails]

def a08(f):  # 区间轮换：6区每区缺期最长1个
    zones = [range(1, 9), range(9, 17), range(17, 25), range(25, 33), range(33, 41), range(41, 50)]
    return [_cold(f, list(z))[0] for z in zones]

def a09(f): return _cold(f, [x for x in C if x % 2 == 1])          # 全奇数冷号
def a10(f): return _cold(f, [x for x in C if x % 2 == 0])          # 全偶数冷号
def a11(f): return _cold(f, list(range(1, 25)))                    # 全小号冷号
def a12(f): return _cold(f, list(range(25, 50)))                   # 全大号冷号

def a13(f):  # 和值中段过滤：冷候选18个里凑和≈155
    cand = _cold(f, C) + [x for x in sorted(C, key=lambda x: -f[x]["gap"]) if x not in _cold(f, C)][:12]
    best = min(itertools.combinations(sorted(set(cand))[:18], 6),
               key=lambda c: (abs(sum(c) - 155), -sum(f[x]["gap"] for x in c)))
    return list(best)

def a14(f):  # 连号规避：按缺期贪心且互不相邻
    out = []
    for x in sorted(C, key=lambda x: (-f[x]["gap"], x)):
        if all(abs(x - y) > 1 for y in out):
            out.append(x)
        if len(out) == 6:
            break
    return out

def a15(f): return _cold(f, PRIMES)                                # 质数冷号
def a16(f): return _cold(f, COMPOSITES)                            # 合数冷号
def a17(f): return _cold(f, list(range(32, 50)))                   # 生日号规避

def a18(f):  # 固定组合轮换：按期号轮换
    return list(FIXED[f.get("_period", 0) % len(FIXED)])

def a19(f):  # 贝叶斯后验最低（衰减频次，半衰期30期）
    return sorted(C, key=lambda x: (f[x]["post_decay"], x))[:6]

def a20(f):  # 共现最低：与上期开奖号历史同现次数最少
    cooc = f.get("_cooc") or {}
    return sorted(C, key=lambda x: (cooc.get(x, 0), x))[:6]

def a21(f):  # 蒙特卡洛最低频：按后验模拟2000期，固定种子可复现
    rng = random.Random(42)
    weights = [f[x]["post_decay"] for x in C]
    cnt = {x: 0 for x in C}
    for _ in range(2000):
        for x in set(rng.choices(C, weights=weights, k=7)):
            cnt[x] += 1
    return sorted(C, key=lambda x: (cnt[x], x))[:6]

def a22(f):  # 遗漏回补曲线：经验hazard最低（ptrans_pool）
    return sorted(C, key=lambda x: (f[x]["ptrans_pool"], x))[:6]

def a23(f):  # 刚休息号：缺期2-4期里总频次最低
    cand = [x for x in C if 2 <= f[x]["gap"] <= 4]
    out = sorted(cand, key=lambda x: (f[x]["freq"], x))[:6]
    if len(out) < 6:
        out += [x for x in sorted(C, key=lambda x: (f[x]["freq"], x)) if x not in out][:6 - len(out)]
    return out

def a24(f):  # 尾数最热反选：尾数总频次最高的号里取6个
    tf = f.get("_tail_freq") or {}
    return sorted(C, key=lambda x: (-tf.get(x, 0), -f[x]["freq"], x))[:6]

def a25(f):  # 近3期连出号：出现次数最多6个
    w3 = f.get("_w3") or {}
    return sorted(C, key=lambda x: (-w3.get(x, 0), -f[x]["w5"], x))[:6]

def a26(f):  # 跨度极小簇：缺期总和最大的连续8号窗口取缺期最长6个
    best = max(range(1, 43), key=lambda s: sum(f[x]["gap"] for x in range(s, s + 8)))
    return _cold(f, list(range(best, best + 8)))

def a27(f): # 缺期中段5-9期频次最低
    cand=[x for x in C if 5<=f[x]["gap"]<=9]
    out=sorted(cand,key=lambda x:(f[x]["freq"],x))[:6]
    return out if len(out)==6 else (out+_cold(f,[x for x in C if x not in out]))[:6]
def a28(f): return sorted(C,key=lambda x:(-f[x]["mean_gap"],x))[:6]  # 平均间隔最长
def a29(f): return sorted(C,key=lambda x:(f[x]["z"],x))[:6]  # z分数最低
def a30(f): return sorted(C,key=lambda x:(-f[x]["w100"],-f[x]["freq"],x))[:6]  # 长线最热反选
def a31(f): return sorted(C,key=lambda x:(-f[x]["tail_gap"],-f[x]["gap"],x))[:6]  # 尾数缺期最长
def a32(f): return sorted(C,key=lambda x:(-f[x]["group_freq"],-f[x]["gap"],x))[:6]  # 最热区间组冷号
def a33(f): return _cold(f,[x for x in C if x%2==1],3)+_cold(f,[x for x in C if x%2==0],3)  # 奇偶各3
def a34(f): return _cold(f,list(range(1,25)),3)+_cold(f,list(range(25,50)),3)  # 大小各3
def a35(f): return _cold(f,list(range(1,17)),2)+_cold(f,list(range(17,34)),2)+_cold(f,list(range(34,50)),2)  # 三区各2
def a36(f): # 和值极小:冷候选凑最小和
    cand=sorted(set(_cold(f,C)+sorted(C,key=lambda x:-f[x]["gap"])[:12]))[:18]
    return list(min(itertools.combinations(cand,6),key=lambda c:(sum(c),-sum(f[x]["gap"] for x in c))))
def a37(f): # 和值极大
    cand=sorted(set(_cold(f,C)+sorted(C,key=lambda x:-f[x]["gap"])[:12]))[:18]
    return list(max(itertools.combinations(cand,6),key=lambda c:(sum(c),sum(f[x]["gap"] for x in c))))
def a38(f): # 镜像号:上期号50-x
    mir=sorted({50-x for x in _last(f)})
    return (mir+_cold(f,[x for x in C if x not in mir]))[:6]
def a39(f): # 缺期为质数里缺期最长
    pr={2,3,5,7,11,13,17,19,23,29,31,37,41,43,47}
    cand=[x for x in C if f[x]["gap"] in pr]
    out=_cold(f,cand)
    return out if len(out)==6 else (out+_cold(f,[x for x in C if x not in out]))[:6]
def a40(f): # 频次中位附近
    fs=sorted(f[x]["freq"] for x in C); med=fs[24]
    return sorted(C,key=lambda x:(abs(f[x]["freq"]-med),-f[x]["gap"],x))[:6]
def a41(f): return sorted(C,key=lambda x:(f[x]["w60"],f[x]["w10"],x))[:6]  # 近60最低
def a42(f): return sorted(C,key=lambda x:(-f[x]["sd_gap"],x))[:6]  # 间隔波动最大
def a43(f): # ratio最高但gap<20
    cand=[x for x in C if f[x]["gap"]<20]
    return sorted(cand,key=lambda x:(-f[x]["ratio"],x))[:6]
def a44(f): # 双侧邻号都冷:邻居缺期和最大
    def nb(x): return f[x-1]["gap"] if x>1 else 0
    def na(x): return f[x+1]["gap"] if x<49 else 0
    return sorted(C,key=lambda x:(-(nb(x)+na(x)),x))[:6]

NEW_ALGOS = [
    ("A44", "A44_双侧邻号都冷", a44),
    ("A10", "A10_全偶数冷号", a10),
    ("A06", "A06_间隔未到期", a06),
    ("A28", "A28_平均间隔最长", a28),
    ("A05", "A05_间隔正到期", a05),
    ("A25", "A25_近3期连出号", a25),
    ("A32", "A32_最热区间组冷号", a32),
    ("A42", "A42_间隔波动最大", a42),
    ("A12", "A12_全大号冷号", a12),
    ("A23", "A23_刚休息号", a23),
    ("A37", "A37_和值极大", a37),
    ("A07", "A07_尾数轮换", a07),
    ("A36", "A36_和值极小", a36),
    ("A16", "A16_合数冷号", a16),
    ("A39", "A39_缺期质数冷号", a39),
    ("A26", "A26_跨度极小簇", a26),
    ("A43", "A43_高比率短缺期", a43),
    ("A38", "A38_上期镜像号", a38),
    ("A33", "A33_奇偶各3冷号", a33),
    ("A18", "A18_固定组合轮换", a18),
    ("A30", "A30_长线最热反选", a30),
    ("A31", "A31_尾数缺期最长", a31),
    ("A34", "A34_大小各3冷号", a34),
    ("A08", "A08_区间轮换", a08),
    ("A17", "A17_生日号规避", a17),
    ("A04", "A04_上期邻号减一", a04),
    ("A03", "A03_上期邻号", a03),
    ("A15", "A15_质数冷号", a15),
    ("A20", "A20_共现最低", a20),
    ("A02", "A02_上期开奖号复用", a02),
]
assert len(NEW_ALGOS) == 30
