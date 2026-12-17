#!/usr/bin/env python3
"""神经网络算法机制（用户2026-12-16凌晨定：只保留12种真神经网络）：
- 只用2026年历史（2026001期起），2025年不参考。
- 方案池只有12种真神经网络N01-N12（MLP单/双层、LSTM-W7/W14、GRU、1D-CNN、Transformer、Autoencoder、GAN判别式、ELM、RBF、Hopfield）（scripts/new_algos.py），B系列已全部去掉，全年反推（从第51期起），
  综合排名 = 全年胜率×50% + 近70期胜率×30% + 近10期胜率×20%（用于并列裁决与榜单展示）。
- 正式预测方案选法：整组6码一模一样的直接排除重复、只留连败最长代表（并列留综合排名最高的），
  去重后为正式方案池；每期挑连败次数最大的，只跑一期：失败连败归零往最后排
  （归零点存 roster.json 的 zeroed），下一期挑第2个最大连败的；成功了下一期同样重新挑。
  挑选记录存 roster.json 的 last_pick。roster.json 只存状态，不再存方案名单/进化。
- 网页两组推荐（用户2026-12-16晚定、2026-12-17改定两组都参与统计）：第一组=连续失败最大的正式预测；
  第二组=连续成功（连胜）期数最大的方案（整组6码相同先去重只留连胜最长代表，并列挑综合分最高）。
  从2026351期起两组都核对、都计入战绩统计（累计成功率按两组总组数算，此前只有第一组的期照旧计入）。
  两组都写进预测文件与赛马榜，update_page.py 读取展示，网页记录表每期双排。
- schemes100.py、new_algos_old.py、new_algos_nn30.py 保留作历史，不再参与。神经网络每10期滚动重训。
用法：python3 race.py [--dir ~/workspace/macaujc] [--out ~/workspace/macaujc/赛马榜.md]
"""
import argparse, collections, hashlib, importlib.util, json, os
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROSTER_PATH = HERE / "roster.json"
CACHE_PATH = Path(os.environ.get("MACAUJC_PRED_CACHE", HERE / "pred_cache.json"))

def _algo_hash():
    return hashlib.sha256((HERE / "new_algos.py").read_bytes()).hexdigest()[:16]

def load_cache():
    if CACHE_PATH.exists():
        try:
            c = json.loads(CACHE_PATH.read_text(encoding="utf-8"))
            if c.get("algo_hash") == _algo_hash():
                return c
        except Exception:
            pass
    return {"algo_hash": _algo_hash(), "preds": {}}

def save_cache(cache):
    CACHE_PATH.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")

def cached_pred(cache, slot, fn, feat):
    """历史期预测只取决于开奖前数据，数据不变结果不变；缓存命中直接复用，
    每晚只算新增一期。prior 内容哈希对不上（历史数据被改）就重算该期。"""
    period = str(feat["_period"])
    h = hashlib.sha256(repr(feat["_prior"]).encode()).hexdigest()[:16]
    ent = cache["preds"].setdefault(slot, {}).get(period)
    if ent and ent[0] == h:
        return list(ent[1])
    pred = [int(x) for x in fn(feat)]
    cache["preds"][slot][period] = [h, pred]
    return pred
C = list(range(1, 50))

def load_be():
    p = Path.home() / "workspace" / "macaujc" / "backtest_expand.py"
    spec = importlib.util.spec_from_file_location("be", str(p))
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m

def load_new_algos():
    p = HERE / "new_algos.py"
    spec = importlib.util.spec_from_file_location("new_algos", str(p))
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m.NEW_ALGOS

def load_roster():
    if ROSTER_PATH.exists():
        return json.loads(ROSTER_PATH.read_text(encoding="utf-8"))
    return {}

def save_roster(roster):
    ROSTER_PATH.write_text(json.dumps(roster, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

def enrich(feat, prior):
    """给stats特征补新算法需要的键，只用prior历史。"""
    last = prior[-1][1] if prior else []
    feat["_last"] = list(last)
    feat["_prior"] = [nums for _, nums in prior]
    feat["_period"] = (prior[-1][0] + 1) if prior else 0
    cooc = collections.Counter()
    for _, nums in prior:
        s = set(nums)
        for y in last:
            if y in s:
                cooc.update(s)
    feat["_cooc"] = {x: cooc[x] for x in C}
    w3 = collections.Counter()
    for _, nums in prior[-3:]:
        w3.update(nums)
    feat["_w3"] = {x: w3[x] for x in C}
    tf = collections.Counter()
    for _, nums in prior:
        for x in nums:
            tf[x % 10] += 1
    feat["_tail_freq"] = {x: tf[x % 10] for x in C}
    return feat

def backtest(schemes, data, feats, cache):
    n = len(data); total = n - 50; rows = []
    for slot, name, fn in schemes:
        preds_bt = [cached_pred(cache, slot, fn, feats[idx - 50]) for idx in range(50, n)]
        wins = [1 if all(x not in data[idx][1] for x in preds_bt[idx - 50]) else 0
                for idx in range(50, n)]
        # 第二组三中三二中二（用户2026-12-17定）：前6个号里出现2或3个算成功；
        # 特码（第7个）出现在预测6码里优先判失败；0、1、4个以上也失败。
        def win2(pred, drawn):
            if drawn[6] in pred: return 0
            return 1 if len(set(pred) & set(drawn[:6])) in (2, 3) else 0
        wins2 = [win2(preds_bt[idx - 50], data[idx][1]) for idx in range(50, n)]
        full = sum(wins) / total
        w70 = sum(wins[-70:]) / min(70, total)
        w10 = sum(wins[-10:]) / min(10, total)
        comp = 0.5 * full + 0.3 * w70 + 0.2 * w10
        lose_streak = 0
        for w in reversed(wins):
            if w == 0: lose_streak += 1
            else: break
        win_streak = 0
        for w in reversed(wins):
            if w == 1: win_streak += 1
            else: break
        win_streak2 = 0
        for w in reversed(wins2):
            if w == 1: win_streak2 += 1
            else: break
        rows.append({"slot": slot, "name": name, "fn": fn, "comp": comp,
                     "full": full, "full_succ": sum(wins), "total": total,
                     "w70": w70, "w70_succ": sum(wins[-70:]),
                     "w10": w10, "w10_succ": sum(wins[-10:]),
                     "last_win": wins[-1], "lose_streak": lose_streak,
                     "win_streak": win_streak, "wins": wins, "wins2": wins2, "win_streak2": win_streak2})
    rows.sort(key=lambda r: (-r["comp"], -r["full"], -r["w70"], -r["w10"], int(r["slot"][1:])))
    return rows

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default=str(Path.home() / "workspace" / "macaujc"))
    ap.add_argument("--out", default=str(Path.home() / "workspace" / "macaujc" / "赛马榜.md"))
    args = ap.parse_args()
    be = load_be()
    data = [d for d in be.data if d[0] >= 2026001]
    n = len(data); latest = data[-1][0]; nxt = latest + 1
    roster = load_roster()
    feats = [enrich(be.stats(data[:idx]), data[:idx]) for idx in range(50, n)]
    cache = load_cache()
    rows = backtest(load_new_algos(), data, feats, cache)
    top20 = rows[:12]
    f = enrich(be.stats(data), data)
    for r in rows:
        r["next_pred"] = tuple(sorted(cached_pred(cache, r["slot"], r["fn"], f)))
    save_cache(cache)
    # 方案池变更重置状态（老S方案挑选作废）
    if roster.get("pool") != "nn12":
        old = roster.get("last_pick")
        if old:
            print(f"方案池改为只保留12种真神经网络，老挑选 {old['name']}（{old['period']}期）作废，按新池重新挑选（开奖前变更）")
        roster = {"pool": "nn12", "zeroed": {}}
    zeroed = roster.setdefault("zeroed", {})
    by_name = {r["name"]: r for r in rows}
    periods = [d[0] for d in data[50:]]
    last_pick = roster.get("last_pick")
    leader = None; pick_note = ""
    if last_pick and last_pick["period"] > latest and last_pick["name"] in by_name:
        leader = by_name[last_pick["name"]]
        pick_note = f"本期最大连败方案（已连败{leader['lose_streak']}期，只跑一期，失败归零往最后排）"
    else:
        if last_pick and last_pick["period"] == latest and last_pick["name"] in by_name:
            if by_name[last_pick["name"]]["last_win"] == 0:
                zeroed[last_pick["name"]] = latest
                print(f"归零往最后排：{last_pick['name']}（{latest}期被挑中仍失败）")
        def eff_streak(r):
            zp = zeroed.get(r["name"], 0); cnt = 0
            for per, w in zip(reversed(periods), reversed(r["wins"])):
                if per <= zp or w == 1: break
                cnt += 1
            return cnt
        for r in rows:
            r["eff_streak"] = eff_streak(r)
        groups = {}
        for r in rows:
            groups.setdefault(r["next_pred"], []).append(r)
        reps = [max(g, key=lambda r: (r["eff_streak"], r["comp"])) for g in groups.values()]
        leader = max(reps, key=lambda r: (r["eff_streak"], -rows.index(r)))
        roster["last_pick"] = {"slot": leader["slot"], "name": leader["name"], "period": nxt}
        save_roster(roster)
        pick_note = (f"去重后{len(reps)}组正式方案中连败{leader['eff_streak']}期为当前最大，"
                     f"只跑一期，失败归零往最后排")
    leader_rank = rows.index(leader) + 1
    leader_pred = list(leader["next_pred"])
    # 第二组（连续成功最大，2026-12-17起也参与核对统计）：整组6码相同先去重，只留连胜最长代表（并列综合分最高），
    # 再挑连胜期数最大的（并列挑综合分最高/综合排名靠前）
    win_groups = {}
    for r in rows:
        win_groups.setdefault(r["next_pred"], []).append(r)
    win_reps = [max(g, key=lambda r: (r["win_streak2"], r["comp"])) for g in win_groups.values()]
    win_leader = max(win_reps, key=lambda r: (r["win_streak2"], -rows.index(r)))
    win_pred = list(win_leader["next_pred"])
    lines = []
    lines.append(f"# 赛马榜（2026年反推综合排名，2026001–{latest}，共{n}期）")
    lines.append("")
    lines.append(f"反推范围：从第51期起共{leader['total']}期；12种真神经网络全部参赛；成功 = 预测6码全都不在开出的7码里；随机理论成功率37.5%。")
    lines.append("综合排名 = 全年胜率×50% + 近70期胜率×30% + 近10期胜率×20%；"
                 "正式预测方案选法（用户2026-12-15定）：整组6码一模一样的直接排除、只留连败最长的代表，"
                 "去重后为正式方案池，每期挑当前连败期数最多的（并列挑综合排名最高的），只跑一期："
                 "失败连败归零往最后排，下一期挑第2个最大连败的。老100方案、A01-A44与B系列已全部作废，只用12种真神经网络。")
    lines.append(f"正式预测方案：{leader['name']}（{pick_note}；综合排名第{leader_rank}名），综合分 {leader['comp']*100:.1f}%"
                 f"（全年{leader['full_succ']}/{leader['total']}={leader['full']*100:.1f}%，"
                 f"近70期{leader['w70_succ']}/70={leader['w70']*100:.1f}%，近10期{leader['w10_succ']}/10={leader['w10']*100:.0f}%）")
    lines.append(f"下一期 {nxt} 正式预测（第一组·连续失败最大，两组都参与核对统计）：{leader_pred}")
    lines.append(f"第二组（三中三二中二·连续成功最大，也参与核对统计；成功=前6个号出现2或3个且特码不在预测6码里）：{win_leader['name']}（连胜{win_leader['win_streak2']}期为当前最大，"
                 f"综合分 {win_leader['comp']*100:.1f}%，综合排名第{rows.index(win_leader)+1}名），下一期 {nxt} 推荐：{win_pred}")
    lines.append("")
    lines.append("| 名次 | 方案 | 综合分 | 全年 | 近70期 | 近10期 | 上一期 | 当前连败 | 当前连胜（三中三二中二） | 下一期推荐6码 |")
    lines.append("|---|---|---|---|---|---|---|---|---|---|")
    for i, r in enumerate(top20, 1):
        lines.append(f"| {i} | {r['name']} | {r['comp']*100:.1f}% | {r['full_succ']}/{r['total']} = {r['full']*100:.1f}% "
                     f"| {r['w70_succ']}/70 = {r['w70']*100:.1f}% | {r['w10_succ']}/10 = {r['w10']*100:.0f}% "
                     f"| {'成功' if r['last_win'] else '失败'} | {r['lose_streak']}期 | {r['win_streak2']}期 | {list(r['next_pred'])} |")
    Path(args.out).write_text("\n".join(lines) + "\n", encoding="utf-8")
    pred_file = Path(args.dir) / f"{nxt}_预测不可能出现6码.txt"
    pred_file.write_text(
        f"下一期：{nxt}（21:35开奖）\n"
        f"预测不可能出现的6个号码（娱乐性，赛马机制第一名方案：{leader['name']}，综合分{leader['comp']*100:.1f}%）："
        + "、".join(f"{x:02d}" for x in leader_pred) + "\n\n"
        f"依据：赛马机制——12种真神经网络只用2026年历史反推，综合排名=全年胜率×50%+近70期×30%+近10期×20%，"
        f"12种全部参赛；正式预测方案选法：整组6码一模一样的直接排除、只留连败最长的代表，"
        f"去重后为正式方案池，每期挑当前连败期数最多的，只跑一期：失败连败归零往最后排，下一期挑第2个最大连败的，"
        f"本期选出 {leader['name']}（{pick_note}），全年{leader['full_succ']}/{leader['total']}、"
        f"近70期{leader['w70_succ']}/70、近10期{leader['w10_succ']}/10 成功。"
        f"老100方案、A01-A44与B系列已全部作废，只用12种真神经网络。\n"
        f"网页两组推荐（用户2026-12-16晚定、2026-12-17改定两组都参与统计）：\n"
        f"第一组（连续失败最大）：{leader['name']}（连败{leader.get('eff_streak', leader['lose_streak'])}期，综合分{leader['comp']*100:.1f}%）："
        + "、".join(f"{x:02d}" for x in leader_pred) + "（正式预测，两组都核对、都计入战绩）\n"
        f"第二组（连续成功最大）：{win_leader['name']}（连胜{win_leader['win_streak2']}期，综合分{win_leader['comp']*100:.1f}%）："
        + "、".join(f"{x:02d}" for x in win_pred) + "（也核对、也计入战绩）\n"
        f"12种方案的推荐见赛马榜：{args.out}\n\n"
        "概率参考（纯数学，非保证）：\n"
        "单号下一期不出现概率 42/49 ≈ 85.7%\n"
        "这6号同时都不出现概率 ≈ 37.5%\n"
        "开奖是随机的，没有任何号码是真正“不可能出现”的，以上仅供娱乐参考。\n"
        f"待开奖后核对：{nxt}开奖号码 ____\n",
        encoding="utf-8")
    print(f"正式预测方案：{leader['name']}（{pick_note}，综合{leader['comp']*100:.1f}%），下一期{nxt}预测：{leader_pred}")
    print(f"第二组（三中三二中二·连续成功最大，也参与核对统计）：{win_leader['name']}（连胜{win_leader['win_streak2']}期，综合{win_leader['comp']*100:.1f}%），推荐：{win_pred}")
    print(f"赛马榜已写 {args.out}，预测文件已写 {pred_file}")

if __name__ == "__main__":
    main()
