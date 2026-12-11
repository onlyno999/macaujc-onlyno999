#!/usr/bin/env python3
"""100个赛马方案（用户2026-12-11定：20组不够，上到100组，后台自动比拼）。
只用2026年历史。每个方案是一个函数 f(feat) -> 6个号码。
feat 是 backtest_expand.stats() 的输出：gap 缺期、freq 总频次、ratio 缺期/最大间隔、
maxgap 历史最大间隔、mean_gap 平均间隔、z 缺期z分数、w5/w10/w20/w30/w60/w100 各窗口频次、
tail_gap 尾数缺期、group_freq 区间组频次。
"""
import collections, importlib.util
from pathlib import Path

def _load_be():
    p = Path.home() / "workspace" / "macaujc" / "backtest_expand.py"
    spec = importlib.util.spec_from_file_location("be", str(p))
    be = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(be)
    return be

BE = _load_be()
top6 = BE.top6
vote = BE.vote

SCHEMES = {}
def reg(name, fn):
    assert name not in SCHEMES, name
    SCHEMES[name] = fn

C = list(range(1, 50))

# ---- 1-4 基准 ----
reg("S01_缺期最长", lambda f: top6(C, lambda x: (-f[x]["gap"], f[x]["freq"], f[x]["w20"])))
reg("S02_缺期比率", lambda f: top6(C, lambda x: (-f[x]["ratio"], f[x]["freq"], f[x]["w20"])))
reg("S03_总频次最低", lambda f: top6(C, lambda x: (f[x]["freq"], -f[x]["gap"])))
reg("S04_缺期加频次", lambda f: top6(C, lambda x: (-(f[x]["gap"] + 0.3 * (60 - f[x]["freq"])), f[x]["freq"])))

# ---- 5-10 各窗口频次最低 ----
for i, k in enumerate([5, 10, 20, 30, 60, 100]):
    reg(f"S{5+i:02d}_近{k}期频次最低",
        lambda f, k=k: top6(C, lambda x: (f[x][f"w{k}"] if k != 20 else f[x]["w20"], -f[x]["gap"], f[x]["freq"])))

# ---- 11-16 间隔统计 ----
reg("S11_间隔均值最长", lambda f: top6(C, lambda x: (-f[x]["mean_gap"], f[x]["freq"])))
reg("S12_缺期超均值最多", lambda f: top6(C, lambda x: (-f[x]["gap_minus_mean"], f[x]["freq"])))
reg("S13_缺期除以均值最大", lambda f: top6(C, lambda x: (-f[x]["gap_over_mean"], f[x]["freq"])))
reg("S14_缺期z分数最高", lambda f: top6(C, lambda x: (-f[x]["z"], f[x]["freq"])))
reg("S15_距最大间隔最近", lambda f: top6(C, lambda x: (f[x]["maxgap"] - f[x]["gap"], f[x]["freq"])))
reg("S16_尾数最久未出", lambda f: top6(C, lambda x: (-f[x]["tail_gap"], -f[x]["gap"])))

# ---- 17-20 尾数/区间/奇偶/大小 ----
reg("S17_区间组频次最低", lambda f: top6(C, lambda x: (f[x]["group_freq"], -f[x]["gap"])))
reg("S18_奇偶各半缺期", lambda f: sorted([x for x in C if x % 2 == 1], key=lambda x: -f[x]["gap"])[:3] + sorted([x for x in C if x % 2 == 0], key=lambda x: -f[x]["gap"])[:3])
reg("S19_大小各半频次", lambda f: sorted([x for x in range(1, 25)], key=lambda x: (f[x]["freq"], -f[x]["gap"]))[:3] + sorted([x for x in range(25, 50)], key=lambda x: (f[x]["freq"], -f[x]["gap"]))[:3])
reg("S20_大小各半缺期", lambda f: sorted([x for x in range(1, 25)], key=lambda x: -f[x]["gap"])[:3] + sorted([x for x in range(25, 50)], key=lambda x: -f[x]["gap"])[:3])

# ---- 21-28 缺期阈值（缺k期以上按频次 / 按缺期） ----
for j, k in enumerate([3, 5, 8, 10]):
    reg(f"S{21+j:02d}_缺{k}期以上按频次",
        lambda f, k=k: (sorted([x for x in C if f[x]["gap"] >= k], key=lambda x: (f[x]["freq"], -f[x]["gap"])) + sorted([x for x in C if f[x]["gap"] < k], key=lambda x: f[x]["freq"]))[:6])
    reg(f"S{25+j:02d}_缺{k}期以上按缺期",
        lambda f, k=k: (sorted([x for x in C if f[x]["gap"] >= k], key=lambda x: -f[x]["gap"]) + sorted([x for x in C if f[x]["gap"] < k], key=lambda x: f[x]["freq"]))[:6])

# ---- 29-34 3+3 混合 ----
def _fill(f, picked):
    out = list(picked)
    for x in sorted(C, key=lambda y: (-f[y]["gap"], f[y]["freq"])):
        if len(out) >= 6:
            break
        if x not in out:
            out.append(x)
    return out[:6]

def _mix(f, a_key, b_key, na=3, nb=3):
    a = sorted(C, key=a_key)[:na]
    b = [x for x in sorted(C, key=b_key)[:nb] if x not in a]
    return _fill(f, a + b)

reg("S29_3缺期加3低频", lambda f: _mix(f, lambda x: -f[x]["gap"], lambda x: (f[x]["freq"], -f[x]["gap"])))
reg("S30_3低近20加3长缺期", lambda f: _mix(f, lambda x: (f[x]["w20"], f[x]["freq"]), lambda x: -f[x]["gap"]))
reg("S31_3低频加3缺期", lambda f: _mix(f, lambda x: (f[x]["freq"], -f[x]["gap"]), lambda x: -f[x]["gap"]))
reg("S32_3低近30加3长缺期", lambda f: _mix(f, lambda x: (f[x]["w30"], f[x]["freq"]), lambda x: -f[x]["gap"]))
reg("S33_3长均值加3低频", lambda f: _mix(f, lambda x: -f[x]["mean_gap"], lambda x: (f[x]["freq"], -f[x]["gap"])))
reg("S34_3高比率加3低频", lambda f: _mix(f, lambda x: -f[x]["ratio"], lambda x: (f[x]["freq"], -f[x]["gap"])))

# ---- 35-46 加权评分网格：gap*a - freq*b - w20*c ----
for j, (a, b, c) in enumerate([(1, .5, 1), (2, .3, 0), (1, .5, 0), (1, 0, 1), (2, .5, 1), (1, .2, .5),
                               (1.5, .4, .5), (1, 1, 0), (3, .5, 1), (1, .3, 2), (2, 0, 1), (1, 0, 2)]):
    reg(f"S{35+j:02d}_加权缺{a}频{b}近20_{c}",
        lambda f, a=a, b=b, c=c: top6(C, lambda x: (-(a * f[x]["gap"] - b * f[x]["freq"] - c * f[x]["w20"]), f[x]["freq"])))

# ---- 47-54 加权：gap + (60-freq)*a - w30*b ----
for j, (a, b) in enumerate([(0.5, 0.5), (1, 0.5), (0.3, 0.5), (0.5, 1), (1, 1), (0.2, 0.3), (0.8, 0.2), (0.5, 0)]):
    reg(f"S{47+j:02d}_加权缺加低频{a}近30_{b}",
        lambda f, a=a, b=b: top6(C, lambda x: (-(f[x]["gap"] + a * (60 - f[x]["freq"]) - b * f[x]["w30"]), f[x]["freq"])))

# ---- 55-60 加权：比率/均值 ----
for j, (kind, a, b) in enumerate([("ratio", 10, 1), ("ratio", 5, 0.5), ("ratio", 10, 0.5),
                                  ("mean", 5, 0.5), ("mean", 3, 0.2), ("mean", 5, 1)]):
    if kind == "ratio":
        reg(f"S{55+j:02d}_加权比率{a}减近20_{b}",
            lambda f, a=a, b=b: top6(C, lambda x: (-(a * f[x]["ratio"] - b * f[x]["w20"]), f[x]["freq"])))
    else:
        reg(f"S{55+j:02d}_加权均值比{a}减频次{b}",
            lambda f, a=a, b=b: top6(C, lambda x: (-(a * f[x]["gap_over_mean"] - b * f[x]["freq"] - 0.5 * f[x]["w20"]), f[x]["freq"])))

# ---- 61-66 乘积 / 双冷 ----
reg("S61_缺期乘以低频", lambda f: top6(C, lambda x: (-(f[x]["gap"] * (60 - f[x]["freq"])), f[x]["freq"])))
reg("S62_缺期乘以比率", lambda f: top6(C, lambda x: (-(f[x]["gap"] * f[x]["ratio"]), f[x]["freq"])))
reg("S63_缺8且近20为0按缺期", lambda f: (sorted([x for x in C if f[x]["gap"] >= 8 and f[x]["w20"] == 0], key=lambda x: -f[x]["gap"]) + sorted([x for x in C if not (f[x]["gap"] >= 8 and f[x]["w20"] == 0)], key=lambda x: -f[x]["gap"]))[:6])
reg("S64_缺5且近10为0按频次", lambda f: (sorted([x for x in C if f[x]["gap"] >= 5 and f[x]["w10"] == 0], key=lambda x: (f[x]["freq"], -f[x]["gap"])) + sorted([x for x in C if not (f[x]["gap"] >= 5 and f[x]["w10"] == 0)], key=lambda x: f[x]["freq"]))[:6])
reg("S65_近30加近10双频次", lambda f: top6(C, lambda x: (f[x]["w30"] + f[x]["w10"], -f[x]["gap"])))
reg("S66_近20加近5双频次", lambda f: top6(C, lambda x: (f[x]["w20"] + f[x]["w5"], -f[x]["gap"])))

# ---- 67-76 投票集成（不同基法组合 / 前k票） ----
_vote_sets = [
    (["gap", "freq", "w20"], 10), (["gap", "ratio", "freq", "w20", "w100", "mean"], 10),
    (["gap", "ratio", "freq", "w20", "w100", "mean"], 6), (["gap", "freq"], 10),
    (["gap", "w20", "w100"], 10), (["freq", "w20", "w100"], 10),
    (["gap", "ratio", "mean"], 10), (["ratio", "freq", "mean"], 10),
    (["gap", "freq", "w20", "mean"], 8), (["gap", "freq", "w20"], 6),
]
for j, (bases, k) in enumerate(_vote_sets):
    reg(f"S{67+j:02d}_投票{'_'.join(bases)}前{k}",
        lambda f, bases=bases, k=k: vote(f, bases, topk=k))

# ---- 77-84 尾数/区间组合 ----
reg("S77_尾数加缺期", lambda f: top6(C, lambda x: (-(f[x]["tail_gap"] + f[x]["gap"]), f[x]["freq"])))
reg("S78_区间组内按缺期", lambda f: top6(C, lambda x: (f[x]["group_freq"], -f[x]["gap"], f[x]["freq"])))
reg("S79_区间组内按频次", lambda f: top6(C, lambda x: (f[x]["group_freq"], f[x]["freq"], -f[x]["gap"])))
reg("S80_尾数各半缺期", lambda f: sorted([x for x in C if x % 10 <= 4], key=lambda x: -f[x]["gap"])[:3] + sorted([x for x in C if x % 10 >= 5], key=lambda x: -f[x]["gap"])[:3])
reg("S81_奇数低频加偶数缺期", lambda f: sorted([x for x in C if x % 2 == 1], key=lambda x: (f[x]["freq"], -f[x]["gap"]))[:3] + sorted([x for x in C if x % 2 == 0], key=lambda x: -f[x]["gap"])[:3])
reg("S82_小号缺期加大号低频", lambda f: sorted([x for x in range(1, 25)], key=lambda x: -f[x]["gap"])[:3] + sorted([x for x in range(25, 50)], key=lambda x: (f[x]["freq"], -f[x]["gap"]))[:3])
reg("S83_大号缺期加小号低频", lambda f: sorted([x for x in range(25, 50)], key=lambda x: -f[x]["gap"])[:3] + sorted([x for x in range(1, 25)], key=lambda x: (f[x]["freq"], -f[x]["gap"]))[:3])
reg("S84_三区间各2缺期", lambda f: sorted([x for x in range(1, 17)], key=lambda x: -f[x]["gap"])[:2] + sorted([x for x in range(17, 34)], key=lambda x: -f[x]["gap"])[:2] + sorted([x for x in range(34, 50)], key=lambda x: -f[x]["gap"])[:2])

# ---- 85-92 近窗口加权变体 ----
for j, (wk, a) in enumerate([(5, 1), (10, 1), (20, 1), (30, 1), (60, 1), (100, 1), (20, 2), (30, 2)]):
    reg(f"S{85+j:02d}_缺期减近{wk}期{a}倍",
        lambda f, wk=wk, a=a: top6(C, lambda x: (-(f[x]["gap"] - a * f[x][f"w{wk}"]), f[x]["freq"])))

# ---- 93-100 组合收尾 ----
reg("S93_缺期加z分数", lambda f: top6(C, lambda x: (-(f[x]["gap"] + 2 * f[x]["z"]), f[x]["freq"])))
reg("S94_比率加均值比", lambda f: top6(C, lambda x: (-(f[x]["ratio"] + f[x]["gap_over_mean"]), f[x]["freq"])))
reg("S95_低频加长均值", lambda f: top6(C, lambda x: (f[x]["freq"] - 0.5 * f[x]["mean_gap"], -f[x]["gap"])))
reg("S96_缺期减总频次", lambda f: top6(C, lambda x: (-(f[x]["gap"] - f[x]["freq"]), f[x]["freq"])))
reg("S97_近100频次加缺期", lambda f: top6(C, lambda x: (f[x]["w100"] - f[x]["gap"], f[x]["freq"])))
reg("S98_缺期平方加低频", lambda f: top6(C, lambda x: (-(f[x]["gap"] ** 2 + (60 - f[x]["freq"])), f[x]["freq"])))
reg("S99_最大间隔减缺期再加频次", lambda f: top6(C, lambda x: ((f[x]["maxgap"] - f[x]["gap"]) - 0.3 * (60 - f[x]["freq"]), f[x]["freq"])))
reg("S100_均值减近20", lambda f: top6(C, lambda x: (-(f[x]["mean_gap"] - f[x]["w20"]), f[x]["freq"])))

# ---- 101-106 贝叶斯后验（Beta先验，均值1/7，后验出现概率最低） ----
reg("S101_贝叶斯后验最低弱先验", lambda f: top6(C, lambda x: (f[x]["post_p1"], -f[x]["gap"])))
reg("S102_贝叶斯后验最低强先验", lambda f: top6(C, lambda x: (f[x]["post_p7"], -f[x]["gap"])))
reg("S103_贝叶斯近20期后验最低", lambda f: top6(C, lambda x: (f[x]["post_w20"], -f[x]["gap"])))
reg("S104_贝叶斯近50期后验最低", lambda f: top6(C, lambda x: (f[x]["post_w50"], -f[x]["gap"])))
reg("S105_贝叶斯衰减频次后验最低", lambda f: top6(C, lambda x: (f[x]["post_decay"], -f[x]["gap"])))
reg("S106_贝叶斯后验减缺期", lambda f: top6(C, lambda x: (f[x]["post_p1"] - 0.02 * f[x]["gap"], f[x]["freq"])))

# ---- 107-112 马尔可夫转移概率（下一期出现概率最低） ----
reg("S107_马尔可夫按号转移最低", lambda f: top6(C, lambda x: (f[x]["ptrans_self"], -f[x]["gap"])))
reg("S108_马尔可夫按缺期汇总转移最低", lambda f: top6(C, lambda x: (f[x]["ptrans_pool"], -f[x]["gap"])))
reg("S109_马尔可夫缺期封顶15转移最低", lambda f: top6(C, lambda x: (f[x]["ptrans_pool15"], -f[x]["gap"])))
reg("S110_马尔可夫尾数转移最低", lambda f: top6(C, lambda x: (f[x]["ptrans_tail"], -f[x]["gap"])))
reg("S111_马尔可夫转移乘总频次", lambda f: top6(C, lambda x: (f[x]["ptrans_self"] * (f[x]["freq"] / 50), -f[x]["gap"])))
reg("S112_贝叶斯加马尔可夫综合", lambda f: top6(C, lambda x: (f[x]["post_p1"] + f[x]["ptrans_self"], -f[x]["gap"])))

assert len(SCHEMES) == 112, len(SCHEMES)

if __name__ == "__main__":
    print(f"共 {len(SCHEMES)} 个方案")
