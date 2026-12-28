#!/usr/bin/env python3
"""模拟「连败最大的公式必须拿失败记录反推修正」(2026-12-28用户令, 只模拟不落地)。

用户原意(已纠正): 连败4次只是举例, 不是阈值。12套公式里连败最多、
还没成功的那套就是问题所在, 必须拿它的失败记录反推修正后再用,
连败越长修正越重。目标是从12套里把真不出的那组挑出来。

基线 = 现行选法: 12神经网络去重/最大连败/失败归零/避开上一期命中号,
311期(2026051-2026361)滚动走查, 同 sim_failure_reverse.py 口径。
缓存只有每套逐期6码, 没有概率, 故「修正公式本身」用该套自身历史
预测的命中记录做惩罚, 不重训。

核心候选(参数运行前写死):
G1 失败即修正·正式历史: 挑中公式连败eff>=1就修正, 换号上限=min(eff,3)
   (连败1换至多1个、2换至多2个、>=3换至多3个); 换出条件同F3:
   正式预测中该号t>=3且平滑命中率(h+1)/(t+4)>0.30。
G2 最大连败先修正·公式自身失败记录: 同样上限=min(eff,3), 但换出看挑中
   公式自己过去的6码: 某号在它自己的预测里累计命中>=2次就换掉。
G3 两路合并: G1或G2任一触发即换, 上限=min(eff,3), 风险高者先换。
对照(4是举例, 非用户阈值):
S3/S4/S5 阈值跳过: 最大连败>=T不用它, 挑下一个最大连败且<T的, 全>=T回退。
X4 阈值修正: eff>=4才按F3换至多2个。
换入统一: 12方案共识高、风险低、号小; 不换入上一期命中号/触发惩罚号。
防泄漏: 第p期只用<p期记录; 当期开奖只核对与更新状态。

另统计: (1) 按公式原始连败分档0/1/2/3/4/5+看下一期成功率(全部方案-期
观测, 同期12套相关、非独立证据); (2) 每期12套去重后几套真成功、
全军覆没期数、平均成功套数、分布, 及基线挑中率vs事后最优。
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
walk = periods[50:]
win = {s: {p: 1 if not (set(pred[s][p]) & draw[p]) else 0 for p in walk} for s in slots}

def simulate(variant):
    zeroed = {}; avoid = set(); results = []; final_sets = []
    prev_pick = None
    hit_count = collections.Counter(); pred_count = collections.Counter()
    # 每套公式自身历史: own_t[slot][n], own_h[slot][n] (只用已走查期)
    own_t = {s: collections.Counter() for s in slots}
    own_h = {s: collections.Counter() for s in slots}
    triggered = 0; changed = 0; swaps_total = 0; fallback = 0
    for i, p in enumerate(walk):
        prior = walk[:i]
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
        pool = cands or reps
        leader = max(pool, key=lambda r: (r["eff"], -rank[r["slot"]]))
        consensus = collections.Counter(x for r in rows for x in r["pred"])

        # ---- 对照: 阈值跳过 ----
        if variant in ("S3", "S4", "S5"):
            T = int(variant[1])
            if leader["eff"] >= T:
                triggered += 1
                elig = [r for r in pool if r["eff"] < T]
                if elig:
                    leader = max(elig, key=lambda r: (r["eff"], -rank[r["slot"]]))
                    changed += 1
                else:
                    fallback += 1
        final = list(leader["pred"])
        eff = leader["eff"]; slot = leader["slot"]

        # ---- 修正换号 ----
        cap = 0; bad = None; risk = None
        f3risk = {n: (hit_count[n] + 1) / (pred_count[n] + 4) for n in range(1, 50)}
        f3bad = lambda n: pred_count[n] >= 3 and f3risk[n] > 0.30
        ownrisk = {n: float(own_h[slot][n]) for n in range(1, 50)}
        ownbad = lambda n: own_h[slot][n] >= 2
        if variant == "G1" and eff >= 1:
            cap = min(eff, 3); bad = f3bad; risk = f3risk
        elif variant == "G2" and eff >= 1:
            cap = min(eff, 3); bad = ownbad; risk = ownrisk
        elif variant == "G3" and eff >= 1:
            cap = min(eff, 3)
            bad = lambda n: f3bad(n) or ownbad(n)
            risk = {n: f3risk[n] + 0.1 * own_h[slot][n] for n in range(1, 50)}
        elif variant == "X4" and eff >= 4:
            cap = 2; bad = f3bad; risk = f3risk
        if cap:
            triggered += 1
            to_swap = sorted([n for n in final if bad(n)],
                             key=lambda n: (-risk[n], n))[:cap]
            swaps = 0
            for old in to_swap:
                cand = [n for n in range(1, 50)
                        if n not in final and n not in avoid and not bad(n)]
                if not cand:
                    break
                new = min(cand, key=lambda n: (-consensus[n], risk[n], n))
                final[final.index(old)] = new
                swaps += 1
            if swaps:
                changed += 1; swaps_total += swaps
                final = sorted(final)

        hits = set(final) & draw[p]
        results.append(0 if hits else 1)
        final_sets.append(tuple(sorted(final)))
        for n in final:
            pred_count[n] += 1
        for n in hits:
            hit_count[n] += 1
        # 更新每套自身历史(开奖后, 用各套当期原6码)
        for s in slots:
            hs = set(pred[s][p]) & draw[p]
            for n in pred[s][p]:
                own_t[s][n] += 1
            for n in hs:
                own_h[s][n] += 1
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
                distinct=len(set(final_sets)), triggered=triggered,
                changed=changed, swaps=swaps_total, fallback=fallback)

def streak_stats():
    """全部方案-期: 原始连败(紧邻前几期连续失败, 走查内)分档 -> 当期成功率。"""
    buckets = collections.defaultdict(lambda: [0, 0])
    for s in slots:
        streak = 0
        for p in walk:
            b = min(streak, 5)
            buckets[b][1] += 1
            buckets[b][0] += win[s][p]
            streak = 0 if win[s][p] else streak + 1
    return buckets

def oracle_stats():
    """每期12套(去重)真成功几套; 基线挑中与否在 simulate 外另算见报告脚本输出。"""
    dist = collections.Counter(); dist_raw = collections.Counter()
    zero = 0; total_succ_sets = 0; total_sets = 0
    for p in walk:
        sets = {pred[s][p] for s in slots}
        succ = sum(1 for st in sets if not (set(st) & draw[p]))
        succ_raw = sum(win[s][p] for s in slots)
        dist[succ] += 1; dist_raw[succ_raw] += 1
        total_succ_sets += succ; total_sets += len(sets)
        if succ == 0:
            zero += 1
    return dist, dist_raw, zero, total_succ_sets, total_sets

if __name__ == "__main__":
    print(f"区间: {walk[0]}..{walk[-1]} 共{len(walk)}期 (2026年共{len(periods)}期)")
    labels = [("base", "基线(现行)"), ("G1", "G1失败即修正·正式历史"),
              ("G2", "G2先修正·公式自身记录"), ("G3", "G3两路合并"),
              ("S3", "S3阈值跳过(对照)"), ("S4", "S4阈值跳过(对照)"),
              ("S5", "S5阈值跳过(对照)"), ("X4", "X4阈值修正(对照)")]
    for v, label in labels:
        r = simulate(v)
        print(f"{label}: {r['succ']}/{r['n']}={r['rate']*100:.1f}% "
              f"最长连胜{r['win_streak']} 最长连败{r['lose_streak']} "
              f"不同6码组{r['distinct']} 触发{r['triggered']}期 "
              f"实际改动{r['changed']}期 总替换{r['swaps']} 回退{r['fallback']}")
    print("\n连败分档 -> 下一期成功率 (全部方案-期观测, 同期相关非独立):")
    for b in range(6):
        succ, tot = streak_stats()[b]
        name = "5+" if b == 5 else str(b)
        print(f"连败{name}期: {succ}/{tot}={succ/tot*100:.1f}%")
    dist, dist_raw, zero, tss, ts = oracle_stats()
    print(f"\n每期12套去重后真成功套数分布: {dict(sorted(dist.items()))}")
    print(f"每期12套(未去重)真成功套数分布: {dict(sorted(dist_raw.items()))}")
    print(f"12套全军覆没(去重后0套成功): {zero}/{len(walk)}期")
    print(f"平均每期成功套数(去重): {tss/len(walk):.2f}, 平均去重组数: {ts/len(walk):.2f}, "
          f"任一套平均成功率: {tss/ts*100:.1f}%")
    print(f"至少一套成功期数: {len(walk)-zero}/{len(walk)}={(len(walk)-zero)/len(walk)*100:.1f}%")
