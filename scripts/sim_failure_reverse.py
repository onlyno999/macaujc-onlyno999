#!/usr/bin/env python3
"""模拟「拿失败结果反推一套公式」(2026-12-28用户令, 只模拟不落地)。

基线 = 现行选法: 12神经网络去重/最大连败/失败归零/避开上一期命中号,
滚动走查, 每期综合分与连败只用该期之前数据 (同 sim_avoid_hit.py 口径)。
候选 = 在基线选出的6码之上, 用截至上一期的正式预测失败历史做至多2个替换。
参数在运行前写死, 不看结果回调; 3套候选事后比较有挑选偏差, 见报告。

F1 硬样本计数惩罚: 某号在正式预测失败中累计命中>=2次, 再进6码就换掉(至多2个)。
F2 失败特征惩罚: 只从历史失败集学命中号特征(缺期档/近10期次数档/区间/奇偶/尾数),
   特征风险和>1.10的号换掉(至多2个, 失败样本<3期不启用)。
F3 号码命中率贝叶斯惩罚: 某号被正式预测>=3次且平滑命中率(h+1)/(t+4)>0.30, 换掉(至多2个)。
替换候选统一排序: 当期12方案共识次数高者优先, 候选自身风险低者优先, 号小者优先;
不选上一期命中号(避开规则), 不选本身也触发惩罚条件的号。
防泄漏: 第p期替换只用<p期的失败记录与开奖, 当期开奖只用于核对与更新状态。
"""
import collections, json, re
from pathlib import Path

hist = {}
for line in Path.home().joinpath("workspace/macaujc/history.txt").read_text().splitlines():
    m = re.match(r"(\d+): \[([\d,]+)\]", line)
    if m and int(m.group(1)) >= 2026001:
        hist[int(m.group(1))] = [int(x) for x in m.group(2).split(",")]
periods = sorted(hist)
cache = json.loads(Path.home().joinpath(
    "workspace/custom-skills/local-macaujc-onlyno999/scripts/pred_cache.json").read_text())
slots = sorted(cache["preds"])
pred = {s: {int(p): tuple(sorted(v[1])) for p, v in cache["preds"][s].items()} for s in slots}
draw = {p: set(hist[p]) for p in periods}
win = {s: {p: 1 if not (set(pred[s][p]) & draw[p]) else 0 for p in periods[50:]} for s in slots}
idx_of = {p: i for i, p in enumerate(periods)}

def features(n, p):
    """号码n在第p期开奖前的特征, 只用<p期开奖。"""
    i = idx_of[p]
    prior = periods[:i]
    gap = i  # 从未出现
    for j in range(i - 1, -1, -1):
        if n in draw[periods[j]]:
            gap = i - 1 - j
            break
    gap_band = 0 if gap <= 4 else 1 if gap <= 9 else 2 if gap <= 19 else 3
    r10 = sum(1 for q in prior[-10:] if n in draw[q])
    r10_band = 0 if r10 == 0 else 1 if r10 == 1 else 2
    zone = 0 if n <= 16 else 1 if n <= 32 else 2
    return (("gap", gap_band), ("r10", r10_band), ("zone", zone),
            ("parity", n % 2), ("tail", n % 10))

def simulate(variant):
    zeroed = {}; avoid = set(); results = []; final_sets = []
    prev_pick = None
    # 失败反推状态 (只由已开奖的正式预测更新)
    hit_count = collections.Counter()          # F1/F3: 命中次数
    pred_count = collections.Counter()         # F3: 被正式预测次数
    fail_examples = []                         # F2: (period, [hit...], [nonhit...])
    changed_periods = 0; total_swaps = 0
    for i, p in enumerate(periods[50:], start=50):
        prior = periods[50:i]
        if prev_pick and prior and win[prev_pick][prior[-1]] == 0:
            zeroed[prev_pick] = prior[-1]
        rows = []
        for s in slots:
            ws = [win[s][q] for q in prior]
            total = len(ws)
            full = sum(ws) / total if total else 0
            w70 = sum(ws[-70:]) / min(70, total) if total else 0
            w10 = sum(ws[-10:]) / min(10, total) if total else 0
            comp = .5 * full + .3 * w70 + .2 * w10
            zp = zeroed.get(s, 0); eff = 0
            for q in reversed(prior):
                if q <= zp or win[s][q] == 1:
                    break
                eff += 1
            rows.append(dict(slot=s, comp=comp, full=full, w70=w70, w10=w10,
                             eff=eff, pred=pred[s][p]))
        rows.sort(key=lambda r: (-r["comp"], -r["full"], -r["w70"], -r["w10"],
                                 int(r["slot"][1:])))
        rank = {r["slot"]: k for k, r in enumerate(rows)}
        groups = {}
        for r in rows:
            groups.setdefault(r["pred"], []).append(r)
        reps = [max(g, key=lambda r: (r["eff"], r["comp"])) for g in groups.values()]
        cands = [r for r in reps if not (set(r["pred"]) & avoid)] if avoid else reps
        leader = max(cands or reps, key=lambda r: (r["eff"], -rank[r["slot"]]))
        final = list(leader["pred"])
        consensus = collections.Counter(x for r in rows for x in r["pred"])

        # ---- 失败反推替换 (variant != base) ----
        if variant != "base":
            if variant == "F1":
                risk = {n: float(hit_count[n]) for n in range(1, 50)}
                bad = lambda n: hit_count[n] >= 2
            elif variant == "F3":
                risk = {n: (hit_count[n] + 1) / (pred_count[n] + 4) for n in range(1, 50)}
                bad = lambda n: pred_count[n] >= 3 and risk[n] > 0.30
            elif variant == "F2":
                if len(fail_examples) >= 3:
                    fh = collections.Counter(); ft = collections.Counter()
                    for fp, hits, nonhits in fail_examples:
                        for n in hits:
                            for f in features(n, fp):
                                fh[f] += 1; ft[f] += 1
                        for n in nonhits:
                            for f in features(n, fp):
                                ft[f] += 1
                    risk = {n: sum((fh[f] + 1) / (ft[f] + 5) for f in features(n, p))
                            for n in range(1, 50)}
                    bad = lambda n: risk[n] > 1.10
                else:
                    risk = {n: 0.0 for n in range(1, 50)}
                    bad = lambda n: False
            to_swap = sorted([n for n in final if bad(n)],
                             key=lambda n: (-risk[n], n))[:2]
            swaps = 0
            for old in to_swap:
                pool = [n for n in range(1, 50)
                        if n not in final and n not in avoid and not bad(n)]
                if not pool:
                    break
                new = min(pool, key=lambda n: (-consensus[n], risk[n], n))
                final[final.index(old)] = new
                swaps += 1
            if swaps:
                changed_periods += 1; total_swaps += swaps
                final = sorted(final)

        hits = set(final) & draw[p]
        results.append(0 if hits else 1)
        final_sets.append(tuple(sorted(final)))
        # 更新失败反推状态 (开奖后)
        for n in final:
            pred_count[n] += 1
        if hits:
            for n in hits:
                hit_count[n] += 1
            fail_examples.append((p, sorted(hits),
                                  sorted(set(final) - hits)))
        avoid = hits
        prev_pick = leader["slot"]

    def longest(v):
        best = cur = 0
        for x in results:
            cur = cur + 1 if x == v else 0
            best = max(best, cur)
        return best
    return dict(n=len(results), succ=sum(results), rate=sum(results) / len(results),
                win_streak=longest(1), lose_streak=longest(0),
                distinct=len(set(final_sets)),
                changed=changed_periods, swaps=total_swaps)

if __name__ == "__main__":
    print(f"区间: {periods[50]}..{periods[-1]} 共{len(periods)-50}期 (2026年共{len(periods)}期)")
    for v, label in [("base", "基线(现行)"), ("F1", "F1硬样本计数"),
                     ("F2", "F2失败特征"), ("F3", "F3命中率贝叶斯")]:
        r = simulate(v)
        print(f"{label}: {r['succ']}/{r['n']}={r['rate']*100:.1f}% "
              f"最长连胜{r['win_streak']} 最长连败{r['lose_streak']} "
              f"不同6码组{r['distinct']} 改动期数{r['changed']} 总替换{r['swaps']}")
