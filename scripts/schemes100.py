#!/usr/bin/env python3
"""100个赛马方案（用户2026-12-11定：20组不够，上到100组，后台自动比拼）。
只用2026年历史。每个方案是一个函数 f(feat) -> 6个号码。
feat 是 backtest_expand.stats() 的输出：gap 缺期、freq 总频次、ratio 缺期/最大间隔、
maxgap 历史最大间隔、mean_gap 平均间隔、z 缺期z分数、w5/w10/w20/w30/w60/w100 各窗口频次、
tail_gap 尾数缺期、group_freq 区间组频次。
"""
import collections, importlib.util, math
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

# ================= S201-S300：用户清单100种模型 =================
# 诚实标注：深度学习类除 BP/MLP 为微型训练网络外，其余为固定权重代理；
# 优化类中 LP/IP/DP 为小规模精确求解；分布类多收敛于频次排序，见报告。
import random as _random

def _mo(f):
    return f.get("__models__", {})

def _v4(f, x):
    return [f[x]["gap"] / 10.0, f[x]["freq"] / 50.0, f[x]["w20"] / 10.0, f[x]["ratio"]]

def _lin_pred(f, x, key):
    mo = _mo(f)
    coef = mo.get(key)
    if not coef:
        return 0.5
    v = _v4(f, x)
    if key == "poly":
        return coef[0] + coef[1] * v[0] + coef[2] * v[0] * v[0] + coef[3] * v[1] + coef[4] * v[2] + coef[5] * v[3]
    if key == "logit":
        z = coef[0] + sum(coef[i + 1] * v[i] for i in range(4))
        z = max(-30, min(30, z))
        return 1.0 / (1.0 + math.exp(-z))
    return coef[0] + sum(coef[i + 1] * v[i] for i in range(4))

def _stump_score(f, x, st):
    if not st:
        return 0.5
    _, fi, th, pl, pr = st
    return pl if _v4(f, x)[fi] <= th else pr

def _boost_score(f, x, key):
    mo = _mo(f)
    base = mo.get("base_rate", 0.14)
    tot = base
    sts = mo.get(key, [])
    if key == "cat":
        v = _v4(f, x) + [mo.get("gmean", {}).get((x - 1) // 7, base)]
        for fi, th, lv, rv in sts:
            tot += 0.3 * (lv if v[fi] <= th else rv)
    else:
        v = _v4(f, x)
        for fi, th, lv, rv in sts:
            tot += 0.3 * (lv if v[fi] <= th else rv)
    return tot

def _cold(f, x):
    return f[x]["gap"] - 0.5 * f[x]["freq"] - f[x]["w20"]

def _wscore(f, x, w):
    v = _v4(f, x)
    return sum(w[i] * v[i] for i in range(4))

def _ga_subset(f):
    rng = _random.Random(20261211)
    cold = {x: _cold(f, x) for x in C}
    def fit(s):
        return sum(cold[x] for x in s)
    pop = [rng.sample(C, 6) for _ in range(20)]
    for _ in range(8):
        pop.sort(key=fit, reverse=True)
        nxt = pop[:4]
        while len(nxt) < 20:
            a, b = rng.sample(pop[:10], 2)
            child = list(dict.fromkeys(list(a[:3]) + list(b[3:])))
            while len(child) < 6:
                c = rng.choice(C)
                if c not in child:
                    child.append(c)
            if rng.random() < 0.3:
                i = rng.randrange(6)
                c = rng.choice(C)
                if c not in child:
                    child[i] = c
            nxt.append(sorted(child))
        pop = nxt
    return sorted(max(pop, key=fit))

def _sa_subset(f):
    rng = _random.Random(20261212)
    cold = {x: _cold(f, x) for x in C}
    cur = rng.sample(C, 6)
    cur_fit = sum(cold[x] for x in cur)
    best, best_fit = list(cur), cur_fit
    for step in range(200):
        temp = 5.0 * (1 - step / 200.0) + 0.1
        cand = list(cur)
        cand[rng.randrange(6)] = rng.choice(C)
        if len(set(cand)) < 6:
            continue
        nf = sum(cold[x] for x in cand)
        if nf > cur_fit or rng.random() < math.exp((nf - cur_fit) / temp):
            cur, cur_fit = cand, nf
            if nf > best_fit:
                best, best_fit = list(cand), nf
    return sorted(best)

def _aco_subset(f):
    rng = _random.Random(20261213)
    cold = {x: _cold(f, x) for x in C}
    pher = {x: 1.0 + max(0.0, cold[x]) for x in C}
    best = rng.sample(C, 6)
    best_fit = sum(cold[x] for x in best)
    for _ in range(5):
        for _ in range(10):
            avail = list(C)
            pick = []
            for _ in range(6):
                tot = sum(pher[x] for x in avail)
                r = rng.random() * tot
                acc = 0.0
                chosen = avail[0]
                for x in avail:
                    acc += pher[x]
                    if acc >= r:
                        chosen = x
                        break
                pick.append(chosen)
                avail.remove(chosen)
            fv = sum(cold[x] for x in pick)
            if fv > best_fit:
                best, best_fit = pick, fv
        for x in best:
            pher[x] *= 1.2
    return sorted(best)

def _dp_pick(f, groups, cap, obj):
    # 精确 DP：groups 为分组列表，cap 为每组上限，obj(x) 为目标分，恰好选 6 个
    NEG = -1e18
    gidx = [[] for _ in groups]
    for x in C:
        for gi, g in enumerate(groups):
            if x in g:
                gidx[gi].append(x)
                break
    best = {}
    def rec(gi, k):
        if (gi, k) in best:
            return best[(gi, k)]
        if gi == len(groups):
            return (0.0, []) if k == 0 else (NEG, [])
        res = (NEG, [])
        mem = gidx[gi]
        import itertools
        for take in range(0, min(cap, len(mem), k) + 1):
            for combo in itertools.combinations(sorted(mem, key=lambda x: -obj(x)), take):
                sub_v, sub_s = rec(gi + 1, k - take)
                if sub_v == NEG:
                    continue
                v = sub_v + sum(obj(x) for x in combo)
                if v > res[0]:
                    res = (v, list(combo) + sub_s)
        best[(gi, k)] = res
        return res
    v, s = rec(0, 6)
    return sorted(s) if len(s) == 6 else sorted(C, key=lambda x: -obj(x))[:6]

# ---- 一、基础概率统计 S201-S210 ----
reg("S201_频率统计", lambda f: top6(C, lambda x: (f[x]["freq"], f[x]["w20"], -f[x]["gap"])))
reg("S202_贝叶斯概率", lambda f: top6(C, lambda x: (f[x]["post_p1"], -f[x]["gap"])))
reg("S203_泊松分布", lambda f: top6(C, lambda x: (-f[x]["pois_p0"], -f[x]["gap"])))
reg("S204_二项分布", lambda f: top6(C, lambda x: (f[x]["binom_p"], -f[x]["gap"])))
reg("S205_多项分布", lambda f: top6(C, lambda x: (f[x]["multinom_p"], -f[x]["gap"])))
reg("S206_超几何分布", lambda f: top6(C, lambda x: (-f[x]["hyper_z"], -f[x]["gap"])))
reg("S207_正态分布", lambda f: top6(C, lambda x: (f[x]["z_norm"], -f[x]["gap"])))
reg("S208_均匀分布", lambda f: top6(C, lambda x: (f[x]["uniform_dev"], -f[x]["gap"])))
reg("S209_指数分布", lambda f: top6(C, lambda x: (-f[x]["exp_surv"], -f[x]["gap"])))
reg("S210_Gamma分布", lambda f: top6(C, lambda x: (-f[x]["gamma_surv"], -f[x]["gap"])))
# ---- 二、历史走势 S211-S220 ----
reg("S211_遗漏值分析", lambda f: top6(C, lambda x: (-f[x]["gap"], f[x]["freq"])))
reg("S212_平均遗漏周期", lambda f: top6(C, lambda x: (-f[x]["mean_gap"], f[x]["freq"])))
reg("S213_最大遗漏分析", lambda f: top6(C, lambda x: (-f[x]["maxgap"], -f[x]["gap"])))
reg("S214_最小遗漏分析", lambda f: top6(C, lambda x: (-f[x]["mingap"], -f[x]["gap"])))
reg("S215_移动平均MA", lambda f: top6(C, lambda x: (f[x]["ma10_fc"], -f[x]["gap"])))
reg("S216_指数加权移动平均EWMA", lambda f: top6(C, lambda x: (f[x]["ewma"], -f[x]["gap"])))
reg("S217_加权频率统计", lambda f: top6(C, lambda x: (f[x]["wlin"], -f[x]["gap"])))
reg("S218_滚动窗口统计", lambda f: top6(C, lambda x: (f[x]["roll_trend"], -f[x]["gap"])))
reg("S219_累积频率分析", lambda f: top6(C, lambda x: (f[x]["freq"], f[x]["w20"], f[x]["ratio"])))
reg("S220_分位数统计", lambda f: top6(C, lambda x: (f[x]["freq"], f[x]["ratio"], -f[x]["gap"])))
# ---- 三、时间序列 S221-S230 ----
reg("S221_AR自回归", lambda f: top6(C, lambda x: (f[x]["ar1_fc"], -f[x]["gap"])))
reg("S222_MA移动平均", lambda f: top6(C, lambda x: (f[x]["ma5_fc"], -f[x]["gap"])))
reg("S223_ARMA", lambda f: top6(C, lambda x: ((f[x]["ar1_fc"] + f[x]["ma5_fc"]) / 2, -f[x]["gap"])))
reg("S224_ARIMA", lambda f: top6(C, lambda x: (f[x]["arima_fc"], -f[x]["gap"])))
reg("S225_SARIMA季节性", lambda f: top6(C, lambda x: (f[x]["sarima_fc"], -f[x]["gap"])))
reg("S226_ARCH", lambda f: top6(C, lambda x: (f[x]["arch_fc"], -f[x]["gap"])))
reg("S227_GARCH", lambda f: top6(C, lambda x: (f[x]["garch_fc"], -f[x]["gap"])))
reg("S228_VAR向量自回归_代理", lambda f: top6(C, lambda x: (f[x]["var_fc"], -f[x]["gap"])))
reg("S229_VECM向量误差修正_代理", lambda f: top6(C, lambda x: (f[x]["vecm_fc"], -f[x]["gap"])))
reg("S230_STL时间序列分解", lambda f: top6(C, lambda x: (f[x]["stl_fc"], -f[x]["gap"])))
# ---- 四、随机过程 S231-S240 ----
reg("S231_马尔可夫链", lambda f: top6(C, lambda x: (f[x]["ptrans_state2"], -f[x]["gap"])))
reg("S232_隐马尔可夫HMM", lambda f: top6(C, lambda x: (f[x]["hmm_hot_prob"], -f[x]["gap"])))
reg("S233_蒙特卡洛模拟", lambda f: top6(C, lambda x: (f[x]["mc_rate"], -f[x]["gap"])))
reg("S234_随机游走", lambda f: top6(C, lambda x: (f[x]["rw_level"], -f[x]["gap"])))
reg("S235_泊松过程", lambda f: top6(C, lambda x: (f[x]["pois_lam"] * (1 + f[x]["gap"] / (f[x]["mean_gap"] or 7.0)), -f[x]["gap"])))
reg("S236_更新过程", lambda f: top6(C, lambda x: (f[x]["hazard"], -f[x]["gap"])))
reg("S237_布朗运动_代理", lambda f: top6(C, lambda x: (f[x]["brown_level"], -f[x]["gap"])))
reg("S238_随机矩阵", lambda f: top6(C, lambda x: (f[x]["eig_cent"], -f[x]["gap"])))
reg("S239_随机场_代理", lambda f: top6(C, lambda x: (f[x]["rf_neighbor"], -f[x]["gap"])))
reg("S240_随机过程转移", lambda f: top6(C, lambda x: (f[x]["ptrans_state2b"], -f[x]["gap"])))
# ---- 五、机器学习 S241-S250 ----
reg("S241_逻辑回归", lambda f: top6(C, lambda x: (_lin_pred(f, x, "logit"), -f[x]["gap"])))
reg("S242_线性回归", lambda f: top6(C, lambda x: (_lin_pred(f, x, "lin"), -f[x]["gap"])))
reg("S243_多项式回归", lambda f: top6(C, lambda x: (_lin_pred(f, x, "poly"), -f[x]["gap"])))
reg("S244_决策树", lambda f: top6(C, lambda x: (_stump_score(f, x, _mo(f).get("stump")), -f[x]["gap"])))
reg("S245_随机森林", lambda f: top6(C, lambda x: (sum(_stump_score(f, x, st) for st in _mo(f).get("rf", [])) / max(1, len(_mo(f).get("rf", []))), -f[x]["gap"])))
reg("S246_XGBoost", lambda f: top6(C, lambda x: (_boost_score(f, x, "xgb"), -f[x]["gap"])))
reg("S247_LightGBM", lambda f: top6(C, lambda x: (_boost_score(f, x, "lgbm"), -f[x]["gap"])))
reg("S248_CatBoost", lambda f: top6(C, lambda x: (_boost_score(f, x, "cat"), -f[x]["gap"])))
reg("S249_支持向量机SVM", lambda f: top6(C, lambda x: (sum(_mo(f).get("svm", ([0, 0, 0, 0], 0))[0][i] * _v4(f, x)[i] for i in range(4)) + _mo(f).get("svm", ([0, 0, 0, 0], 0))[1], -f[x]["gap"])))
def _knn_score(f, x):
    vx = _v4(f, x)
    d = []
    for y in C:
        if y == x:
            continue
        vy = _v4(f, y)
        d.append((sum((a - b) ** 2 for a, b in zip(vx, vy)), y))
    d.sort()
    return sum(f[y]["w20"] for _, y in d[:5]) / 100.0

reg("S250_K近邻KNN", lambda f: top6(C, lambda x: (_knn_score(f, x), -f[x]["gap"])))
# ---- 六、深度学习 S251-S260（BP/MLP 为微型训练网络，其余固定权重代理） ----
reg("S251_BP神经网络", lambda f: top6(C, lambda x: (f[x]["bp_s"], -f[x]["gap"])))
reg("S252_多层感知机MLP", lambda f: top6(C, lambda x: (f[x]["mlp_s"], -f[x]["gap"])))
reg("S253_LSTM_代理", lambda f: top6(C, lambda x: (f[x]["lstm_s"], -f[x]["gap"])))
reg("S254_GRU_代理", lambda f: top6(C, lambda x: (f[x]["gru_s"], -f[x]["gap"])))
reg("S255_RNN_代理", lambda f: top6(C, lambda x: (f[x]["rnn_s"], -f[x]["gap"])))
reg("S256_CNN_代理", lambda f: top6(C, lambda x: (f[x]["cnn_s"], -f[x]["gap"])))
reg("S257_Transformer_代理", lambda f: top6(C, lambda x: (f[x]["trans_s"], -f[x]["gap"])))
reg("S258_EncoderDecoder_代理", lambda f: top6(C, lambda x: (f[x]["encdec_s"], -f[x]["gap"])))
reg("S259_注意力机制", lambda f: top6(C, lambda x: (sum(_mo(f).get("attn", [0.25, 0.25, 0.25, 0.25])[i] * _v4(f, x)[i] for i in range(4)), -f[x]["gap"])))
reg("S260_自编码器_代理", lambda f: top6(C, lambda x: (f[x]["ae_s"], -f[x]["gap"])))
# ---- 七、组合与关联 S261-S270 ----
reg("S261_红球共现矩阵", lambda f: top6(C, lambda x: (f[x]["cooc_recent"], -f[x]["gap"])))
reg("S262_关联规则", lambda f: top6(C, lambda x: (f[x]["assoc_lift"], -f[x]["gap"])))
reg("S263_Apriori", lambda f: top6(C, lambda x: (f[x]["pair_sup_max"], -f[x]["gap"])))
reg("S264_FPGrowth", lambda f: top6(C, lambda x: (f[x]["pair_sup_max"], f[x]["w20"], -f[x]["gap"])))
reg("S265_频繁项集挖掘", lambda f: top6(C, lambda x: (f[x]["cooc_mean"], -f[x]["gap"])))
reg("S266_组合概率", lambda f: top6(C, lambda x: (f[x]["post_decay"], -f[x]["gap"])))
reg("S267_协方差分析", lambda f: top6(C, lambda x: (f[x]["cov_group"], -f[x]["gap"])))
reg("S268_相关系数分析", lambda f: top6(C, lambda x: (f[x]["corr_group"], -f[x]["gap"])))
reg("S269_主成分分析PCA", lambda f: top6(C, lambda x: (f[x]["pca1"], -f[x]["gap"])))
reg("S270_因子分析_代理", lambda f: top6(C, lambda x: (f[x]["fa1"], f[x]["w20"], -f[x]["gap"])))
# ---- 八、数学优化 S271-S280 ----
reg("S271_遗传算法", lambda f: _ga_subset(f))
reg("S272_粒子群PSO", lambda f: top6(C, lambda x: (_wscore(f, x, _mo(f).get("pso_w", [0, 0, 0, 0])), -f[x]["gap"])))
reg("S273_模拟退火", lambda f: _sa_subset(f))
reg("S274_蚁群优化", lambda f: _aco_subset(f))
reg("S275_差分进化", lambda f: top6(C, lambda x: (_wscore(f, x, _mo(f).get("de_w", [0, 0, 0, 0])), -f[x]["gap"])))
reg("S276_贝叶斯优化", lambda f: top6(C, lambda x: (_wscore(f, x, _mo(f).get("bo_w", [0, 0, 0, 0])), -f[x]["gap"])))
reg("S277_线性规划", lambda f: top6(C, lambda x: (-_cold(f, x), -f[x]["gap"])))
reg("S278_整数规划", lambda f: _dp_pick(f, [set(range(1, 8)), set(range(8, 15)), set(range(15, 22)), set(range(22, 29)), set(range(29, 36)), set(range(36, 43)), set(range(43, 50))], 2, lambda x: f[x]["gap"] + 0.3 * (60 - f[x]["freq"])))
reg("S279_动态规划", lambda f: _dp_pick(f, [set([x for x in C if x % 10 == d]) for d in range(10)], 1, lambda x: f[x]["gap"]))
def _pareto6(f):
    front = []
    for x in C:
        dominated = False
        for y in C:
            if y == x:
                continue
            if (f[y]["gap"] >= f[x]["gap"] and f[y]["freq"] <= f[x]["freq"] and f[y]["w20"] <= f[x]["w20"]
                    and (f[y]["gap"] > f[x]["gap"] or f[y]["freq"] < f[x]["freq"] or f[y]["w20"] < f[x]["w20"])):
                dominated = True
                break
        if not dominated:
            front.append(x)
    front.sort(key=lambda x: -f[x]["gap"])
    rest = sorted([x for x in C if x not in front], key=lambda x: -f[x]["gap"])
    return (front + rest)[:6]

reg("S280_多目标优化", lambda f: _pareto6(f))
# ---- 九、统计检验与数据挖掘 S281-S290 ----
reg("S281_卡方检验", lambda f: top6(C, lambda x: ((1 if f[x]["uniform_dev"] >= 0 else -1) * f[x]["chi2"], -f[x]["gap"])))
reg("S282_KS检验", lambda f: top6(C, lambda x: (f[x]["ks"] * (1 if f[x]["uniform_dev"] >= 0 else -1), -f[x]["gap"])))
reg("S283_游程检验", lambda f: top6(C, lambda x: (f[x]["runs_z"], -f[x]["gap"])))
reg("S284_自相关ACF", lambda f: top6(C, lambda x: ((f[x]["freq"] / f["__n__"]) + f[x]["acf2"] * (f[x]["prev2_val"] - f[x]["freq"] / f["__n__"]), -f[x]["gap"])))
reg("S285_偏自相关PACF", lambda f: top6(C, lambda x: (f[x]["ar2_fc"], -f[x]["gap"])))
reg("S286_LjungBox检验", lambda f: top6(C, lambda x: (f[x]["lbq"], -f[x]["gap"])))
reg("S287_Bootstrap自助抽样", lambda f: top6(C, lambda x: (f[x]["boot_p"], -f[x]["gap"])))
reg("S288_交叉验证", lambda f: top6(C, lambda x: (f[x]["cv_rank"], -f[x]["gap"])))
reg("S289_异常值检测", lambda f: top6(C, lambda x: (f[x]["z_norm"], f[x]["ratio"], -f[x]["gap"])))
reg("S290_熵值分析", lambda f: top6(C, lambda x: (f[x]["entropy"], -f[x]["gap"])))
# ---- 十、进阶数学 S291-S300 ----
reg("S291_傅里叶变换", lambda f: top6(C, lambda x: (-f[x]["f_mag1"], -f[x]["gap"])))
reg("S292_小波变换", lambda f: top6(C, lambda x: (f[x]["w_energy1"], -f[x]["gap"])))
reg("S293_谱密度分析", lambda f: top6(C, lambda x: (-f[x]["spec_peak"], -f[x]["gap"])))
reg("S294_希尔伯特黄变换_代理", lambda f: top6(C, lambda x: (f[x]["emd_energy"], -f[x]["gap"])))
reg("S295_分形分析", lambda f: top6(C, lambda x: (-f[x]["hurst"], -f[x]["gap"])))
reg("S296_混沌理论", lambda f: top6(C, lambda x: (-(f[x]["lyap"] + f[x]["hurst"]), -f[x]["gap"])))
reg("S297_Lyapunov指数_代理", lambda f: top6(C, lambda x: (-f[x]["lyap"], -f[x]["gap"])))
reg("S298_Kmeans聚类", lambda f: (sorted([x for x in C if f[x]["kmeans_cold"] == 1], key=lambda x: -f[x]["gap"]) + sorted([x for x in C if f[x]["kmeans_cold"] == 0], key=lambda x: -f[x]["gap"]))[:6])
reg("S299_DBSCAN密度聚类", lambda f: top6(C, lambda x: (-f[x]["dbscan_score"], -f[x]["gap"])))
reg("S300_高斯混合模型GMM", lambda f: top6(C, lambda x: (-f[x]["gmm_cold_post"], -f[x]["gap"])))

assert len(SCHEMES) == 212, len(SCHEMES)

if __name__ == "__main__":
    print(f"共 {len(SCHEMES)} 个方案")
