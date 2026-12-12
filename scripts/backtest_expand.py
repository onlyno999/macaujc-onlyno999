#!/usr/bin/env python3
"""扩充反推：20+种新算法，严格无前视。
数据 ~/workspace/macaujc/history.txt，366期。
反推从第51期起（索引50），共316期；分窗口近200/100/50、前后半段。
成功 = 预测6码全都不在当期开出的7码里。随机理论 37.5%。
"""
import re, collections, math
from pathlib import Path

rows = re.findall(r"(\d+): \[([0-9, ]+)\]", Path.home().joinpath("workspace/macaujc/history.txt").read_text())
data = sorted([(int(i), [int(x) for x in s.split(",")]) for i, s in rows])
# 历史每天追加一期，期数随天增长，不写死
assert len(data) >= 366, len(data)
N = len(data)

def stats(prior):
    """只用 prior（目标期之前）算全部特征。prior 为 list[(period, nums)]，按期号升序。"""
    n = len(prior)
    last = {}
    freq = collections.Counter()
    intervals = collections.defaultdict(list)  # 每号相邻两次出现的间隔（期数差）
    prev_idx = {}
    tail_last = {}   # 尾数 0-9 上次出现期索引
    group_freq = collections.Counter()  # 区间组 0..6（每7个号一组）
    for idx, (p, nums) in enumerate(prior):
        for x in nums:
            freq[x] += 1
            group_freq[(x - 1) // 7] += 1
            tail_last[x % 10] = idx
            if x in prev_idx:
                intervals[x].append(idx - prev_idx[x])
            prev_idx[x] = idx
            last[x] = idx
    def win(k):
        c = collections.Counter()
        for _, nums in prior[-k:]:
            c.update(nums)
        return c
    w = {k: win(k) for k in (5, 10, 30, 60, 100)}
    feat = {}
    for x in range(1, 50):
        gap = (n - 1 - last[x]) if x in last else n
        iv = intervals.get(x, [])
        mg = max(iv) if iv else gap
        mean_gap = (sum(iv) / len(iv)) if iv else float(gap)
        if len(iv) >= 2:
            m = mean_gap
            var = sum((v - m) ** 2 for v in iv) / len(iv)
            sd = math.sqrt(var)
        else:
            sd = 0.0
        feat[x] = dict(
            gap=gap, freq=freq[x], maxgap=mg, mean_gap=mean_gap, sd_gap=sd,
            ratio=gap / mg if mg else 0.0,
            gap_minus_mean=gap - mean_gap,
            gap_over_mean=gap / mean_gap if mean_gap else 0.0,
            z=(gap - mean_gap) / sd if sd > 0 else 0.0,
            w5=w[5][x], w10=w[10][x], w30=w[30][x], w60=w[60][x], w100=w[100][x],
            w20=collections.Counter(),  # 占位，下面补
            tail_gap=(n - 1 - tail_last[x % 10]) if (x % 10) in tail_last else n,
            group_freq=group_freq[(x - 1) // 7],
            odd=x % 2,
        )
    c20 = win(20)
    for x in range(1, 50):
        feat[x]["w20"] = c20[x]
    return feat

def top6(cands, key):
    return sorted(cands, key=key)[:6]

def base_rankings(f):
    """几个基准方法的 top10（供投票用），返回 dict method->list"""
    c = list(range(1, 50))
    return {
        "gap": sorted(c, key=lambda x: (-f[x]["gap"], f[x]["freq"]))[:10],
        "ratio": sorted(c, key=lambda x: (-f[x]["ratio"], f[x]["freq"]))[:10],
        "freq": sorted(c, key=lambda x: (f[x]["freq"], -f[x]["gap"]))[:10],
        "w20": sorted(c, key=lambda x: (f[x]["w20"], f[x]["freq"]))[:10],
        "w100": sorted(c, key=lambda x: (f[x]["w100"], -f[x]["gap"]))[:10],
        "mean": sorted(c, key=lambda x: (-f[x]["mean_gap"], f[x]["freq"]))[:10],
    }

METHODS = {}
def reg(name, desc, fn):
    METHODS[name] = (desc, fn)

# ---- 不同窗口频次 ----
reg("N01_近5期频次最低", "近5期出现次数最少，次按缺期长", lambda f: top6(range(1, 50), lambda x: (f[x]["w5"], -f[x]["gap"], f[x]["freq"])))
reg("N02_近10期频次最低", "近10期出现次数最少，次按缺期长", lambda f: top6(range(1, 50), lambda x: (f[x]["w10"], -f[x]["gap"], f[x]["freq"])))
reg("N03_近30期频次最低", "近30期出现次数最少，次按缺期长", lambda f: top6(range(1, 50), lambda x: (f[x]["w30"], -f[x]["gap"], f[x]["freq"])))
reg("N04_近60期频次最低", "近60期出现次数最少，次按缺期长", lambda f: top6(range(1, 50), lambda x: (f[x]["w60"], -f[x]["gap"], f[x]["freq"])))
reg("N05_近100期频次最低", "近100期出现次数最少，次按缺期长（与早期的E8同口径，作对照）", lambda f: top6(range(1, 50), lambda x: (f[x]["w100"], -f[x]["gap"], f[x]["freq"])))
# ---- 缺期阈值 / 间隔统计 ----
reg("N06_缺10期以上按缺期", "只从缺期>=10的号里按缺期取，凑不够再按总频次补", lambda f: (lambda c: (sorted([x for x in c if f[x]["gap"] >= 10], key=lambda x: -f[x]["gap"]) + sorted([x for x in c if f[x]["gap"] < 10], key=lambda x: f[x]["freq"]))[:6])(range(1, 50)))
reg("N07_间隔均值最长", "历史相邻两次出现的平均间隔最长", lambda f: top6(range(1, 50), lambda x: (-f[x]["mean_gap"], f[x]["freq"])))
reg("N08_缺期超均值最多", "缺期 - 历史平均间隔，差值最大", lambda f: top6(range(1, 50), lambda x: (-f[x]["gap_minus_mean"], f[x]["freq"])))
reg("N09_缺期除以均值最大", "缺期 / 历史平均间隔，比值最大", lambda f: top6(range(1, 50), lambda x: (-f[x]["gap_over_mean"], f[x]["freq"])))
reg("N10_缺期z分数最高", "缺期相对自身历史波动的z分数最高（缺期-均值）/标准差", lambda f: top6(range(1, 50), lambda x: (-f[x]["z"], f[x]["freq"])))
reg("N11_距历史最大间隔最近", "历史最大间隔 - 当前缺期最小（最接近破纪录），即E2的差值版", lambda f: top6(range(1, 50), lambda x: (f[x]["maxgap"] - f[x]["gap"], f[x]["freq"])))
reg("N12_缺5期以上按频次", "只从缺期>=5的号里按总频次最低取", lambda f: (lambda c: (sorted([x for x in c if f[x]["gap"] >= 5], key=lambda x: (f[x]["freq"], -f[x]["gap"])) + sorted([x for x in c if f[x]["gap"] < 5], key=lambda x: f[x]["freq"]))[:6])(range(1, 50)))
# ---- 尾数 / 区间 / 奇偶 ----
reg("N13_尾数最久未出", "该号尾数（个位数）最久没在开奖里出现，次按缺期", lambda f: top6(range(1, 50), lambda x: (-f[x]["tail_gap"], -f[x]["gap"])))
reg("N14_区间组频次最低", "所在7号区间组总频次最低，组内按缺期取", lambda f: top6(range(1, 50), lambda x: (f[x]["group_freq"], -f[x]["gap"])))
reg("N15_奇偶各半缺期", "奇数里缺期最长3个 + 偶数里缺期最长3个", lambda f: sorted([x for x in range(1, 50) if x % 2 == 1], key=lambda x: -f[x]["gap"])[:3] + sorted([x for x in range(1, 50) if x % 2 == 0], key=lambda x: -f[x]["gap"])[:3])
reg("N16_大小各半频次", "小号1-24里总频次最低3个 + 大号25-49里总频次最低3个", lambda f: sorted([x for x in range(1, 25)], key=lambda x: (f[x]["freq"], -f[x]["gap"]))[:3] + sorted([x for x in range(25, 50)], key=lambda x: (f[x]["freq"], -f[x]["gap"]))[:3])
# ---- 冷热组合 ----
def _fill(f, picked):
    out = list(picked)
    for x in sorted(range(1, 50), key=lambda y: (-f[y]["gap"], f[y]["freq"])):
        if len(out) >= 6:
            break
        if x not in out:
            out.append(x)
    return out[:6]

reg("N17_3缺期加3低频", "缺期最长3个 + 总频次最低3个（去重后按缺期补齐到6个）", lambda f: _fill(f, sorted(range(1, 50), key=lambda x: -f[x]["gap"])[:3] + [x for x in sorted(range(1, 50), key=lambda x: (f[x]["freq"], -f[x]["gap"]))[:3] if x not in sorted(range(1, 50), key=lambda y: -f[y]["gap"])[:3]]))
reg("N18_3低近20加3长缺期", "近20期频次最低3个 + 缺期最长3个（去重后按缺期补齐到6个）", lambda f: _fill(f, sorted(range(1, 50), key=lambda x: (f[x]["w20"], f[x]["freq"]))[:3] + [x for x in sorted(range(1, 50), key=lambda x: -f[x]["gap"])[:3] if x not in sorted(range(1, 50), key=lambda y: (f[y]["w20"], f[y]["freq"]))[:3]]))
reg("N19_缺期加近20双冷", "缺期>=8且近20期0次的号按缺期取，不够按缺期补", lambda f: (lambda c: (sorted([x for x in c if f[x]["gap"] >= 8 and f[x]["w20"] == 0], key=lambda x: -f[x]["gap"]) + sorted([x for x in c if not (f[x]["gap"] >= 8 and f[x]["w20"] == 0)], key=lambda x: -f[x]["gap"]))[:6])(range(1, 50)))
# ---- 加权评分（不同权重组合） ----
reg("N20_加权缺期1减频次0.5减近20", "评分=缺期*1 - 总频次*0.5 - 近20期*1", lambda f: top6(range(1, 50), lambda x: (-(f[x]["gap"] - 0.5 * f[x]["freq"] - 1.0 * f[x]["w20"]), f[x]["freq"])))
reg("N21_加权缺期2减频次0.3", "评分=缺期*2 - 总频次*0.3", lambda f: top6(range(1, 50), lambda x: (-(2 * f[x]["gap"] - 0.3 * f[x]["freq"]), f[x]["freq"])))
reg("N22_加权比率10减近20", "评分=缺期比*10 - 近20期次数", lambda f: top6(range(1, 50), lambda x: (-(10 * f[x]["ratio"] - f[x]["w20"]), f[x]["freq"])))
reg("N23_加权缺期加低频加近30", "评分=缺期*1 + (60-总频次)*0.5 - 近30期*0.5", lambda f: top6(range(1, 50), lambda x: (-(f[x]["gap"] + 0.5 * (60 - f[x]["freq"]) - 0.5 * f[x]["w30"]), f[x]["freq"])))
reg("N24_加权均值比加频次", "评分=缺期/均值*5 - 总频次*0.2 - 近20期*0.5", lambda f: top6(range(1, 50), lambda x: (-(5 * f[x]["gap_over_mean"] - 0.2 * f[x]["freq"] - 0.5 * f[x]["w20"]), f[x]["freq"])))
reg("N25_加权缺期减近60", "评分=缺期*1 - 近60期*1", lambda f: top6(range(1, 50), lambda x: (-(f[x]["gap"] - 1.0 * f[x]["w60"]), f[x]["freq"])))
# ---- 投票集成 ----
def vote(f, bases, topk=10):
    br = base_rankings(f)
    votes = collections.Counter()
    for b in bases:
        for x in br[b][:topk]:
            votes[x] += 1
    return sorted(range(1, 50), key=lambda x: (-votes[x], -f[x]["gap"], f[x]["freq"]))[:6]

reg("N26_投票缺期比率频次", "缺期、比率、总频次、近20期、近100期、均值六法各投前10票，得票最多6个", lambda f: vote(f, ["gap", "ratio", "freq", "w20", "w100", "mean"]))
reg("N27_投票缺期频次近20", "缺期、总频次、近20期三法各投前10票", lambda f: vote(f, ["gap", "freq", "w20"]))
reg("N28_投票六法前6票", "同N26但每法只投前6票", lambda f: vote(f, ["gap", "ratio", "freq", "w20", "w100", "mean"], topk=6))
# ---- 其他 ----
reg("N29_近30加近10双频次", "近30期+近10期频次之和最低", lambda f: top6(range(1, 50), lambda x: (f[x]["w30"] + f[x]["w10"], -f[x]["gap"])))
reg("N30_缺期乘以低频", "评分=缺期 * (60-总频次)，缺得久且历史上少出优先", lambda f: top6(range(1, 50), lambda x: (-(f[x]["gap"] * (60 - f[x]["freq"])), f[x]["freq"])))

# 基准对照（已测过，放在同一张表里便于比较）
def e1(f): return top6(range(1, 50), lambda x: (-f[x]["gap"], f[x]["freq"], f[x]["w20"]))
def e2(f): return top6(range(1, 50), lambda x: (-f[x]["ratio"], f[x]["freq"], f[x]["w20"]))
def e3(f): return top6(range(1, 50), lambda x: (f[x]["freq"], -f[x]["gap"]))
def e13(f): return top6(range(1, 50), lambda x: (-(f[x]["gap"] + 0.3 * (60 - f[x]["freq"])), f[x]["freq"]))
BASE = {"E1_缺期最长": e1, "E2_缺期比率": e2, "E3_总频次最低": e3, "E13_缺期加频次": e13}

WINDOWS = {
    "全316期": (50, 366),
    "近200期": (166, 366),
    "近100期": (266, 366),
    "近50期": (316, 366),
    "前半158期": (50, 208),
    "后半158期": (208, 366),
}

def run(fn, a, b):
    s = 0
    for idx in range(a, b):
        f = stats(data[:idx])
        pred = fn(f)
        assert len(pred) == 6 and len(set(pred)) == 6, (pred, idx)
        if all(x not in data[idx][1] for x in pred):
            s += 1
    return s, b - a

if __name__ == "__main__":
    all_methods = {}
    for name, (desc, fn) in METHODS.items():
        all_methods[name] = fn
    for name, fn in BASE.items():
        all_methods[name] = fn
    results = {}
    for name, fn in all_methods.items():
        row = {}
        for wname, (a, b) in WINDOWS.items():
            s, t = run(fn, a, b)
            row[wname] = (s, t, s / t)
        results[name] = row
        print(f"{name}: " + " | ".join(f"{w} {row[w][0]}/{row[w][1]}={row[w][2]*100:.1f}%" for w in WINDOWS), flush=True)
    # 显著性：全316期，随机 p0=37.5%，二项正态近似
    import json
    p0 = 37.5 / 100
    n = 316
    sd = math.sqrt(n * p0 * (1 - p0))
    print("\n显著性（全316期，H0=37.5%，正态近似，单侧）：")
    for name, row in sorted(results.items(), key=lambda kv: -kv[1]["全316期"][2]):
        s, t, r = row["全316期"]
        z = (s - n * p0) / sd
        # 单侧 p 近似
        pval = 0.5 * (1 - math.erf(z / math.sqrt(2)))
        print(f"{name}: {s}/{n}={r*100:.1f}% z={z:.2f} 单侧p≈{pval:.3f}")
    Path("/tmp/backtest_expand_results.json").write_text(json.dumps(
        {k: {w: [v[0], v[1]] for w, v in row.items()} for k, row in results.items()}, ensure_ascii=False, indent=1))
    print("\n已写 /tmp/backtest_expand_results.json")
