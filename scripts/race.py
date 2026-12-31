#!/usr/bin/env python3
"""神经网络算法机制（用户2026-12-16凌晨定：只保留12种真神经网络）：
- 只用2026年历史（2026001期起），2025年不参考。
- 方案池只有12种真神经网络N01-N12（MLP单/双层、LSTM-W7/W14、GRU、1D-CNN、Transformer、Autoencoder、GAN判别式、ELM、RBF、Hopfield）（scripts/new_algos.py），B系列已全部去掉，全年反推（从第51期起），
  综合排名 = 全年胜率×50% + 近70期胜率×30% + 近10期胜率×20%（用于并列裁决与榜单展示）。
- 正式预测方案选法：整组6码一模一样的直接排除重复、只留连败最长代表（并列留综合排名最高的），
  去重后为正式方案池；每期挑连败次数最大的，只跑一期：失败连败归零往最后排
  （归零点存 roster.json 的 zeroed），下一期挑第2个最大连败的；成功了下一期同样重新挑。
  挑选记录存 roster.json 的 last_pick。roster.json 只存状态，不再存方案名单/进化。
- 避开命中的（用户2026-12-20令）：上一期正式预测失败时命中的号码，下一期选方案时
  整组含该号的方案跳过，在去重池里挑下一个最大连败且不含命中号的；全含则回退原选法。
  303期模拟：基线109/303=36.0%，本规则111/303=36.6%。特码不动（失败时无命中号可避）。
- 只留六不出号码一组（用户2026-12-18令去掉三中三二中二第2组，网页去掉、不再统计）；
  特码推荐12码另见 ~/workspace/macaujc/tema12.py。
- G1失败即修正（用户2026-12-28令转正，2026363期起生效，2026362期已发预测不改）：
  12个公式里连败最大、还没成功的那套必须拿失败记录反推修正后再用（连败4次只是举例、
  不是阈值）。选法不变，在选出的6码之上修正：挑中方案连败eff>=1就修，换号上限
  =min(eff,3)；换出条件同F3——该号在已核对正式预测中被选t>=3次且平滑命中率
  (h+1)/(t+4)>0.30（t/h每晚从预测文件+history.txt已开奖期自动算，含刚核对完的上一期）；
  换入按12方案共识高、风险低、号小排序，不换入上一期命中号、不换入本身触发换出条件的号。
  311期模拟G1 122/311=39.2%对基线115/311=37.0%，差距在±2.7个百分点标准误内、
  且有事后挑选偏差，证据不足已明示，用户仍令转正（如实记录，不虚报）。
- schemes100.py、new_algos_old.py、new_algos_nn30.py 保留作历史，不再参与。神经网络每10期滚动重训。
用法：python3 race.py [--dir ~/workspace/macaujc] [--out ~/workspace/macaujc/赛马榜.md]
"""
import argparse, collections, hashlib, importlib.util, json, os, re
from datetime import date, timedelta
from pathlib import Path

def next_period(p):
    """期号=年份*1000+年内天数，跨年自动进位（2026365→2027001）。"""
    y, doy = divmod(p, 1000)
    nd = date(y, 1, 1) + timedelta(days=doy)
    return nd.year * 1000 + nd.timetuple().tm_yday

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
    feat["_period"] = next_period(prior[-1][0]) if prior else 0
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
        rows.append({"slot": slot, "name": name, "fn": fn, "comp": comp,
                     "full": full, "full_succ": sum(wins), "total": total,
                     "w70": w70, "w70_succ": sum(wins[-70:]),
                     "w10": w10, "w10_succ": sum(wins[-10:]),
                     "last_win": wins[-1], "lose_streak": lose_streak,
                     "win_streak": win_streak, "wins": wins})
    rows.sort(key=lambda r: (-r["comp"], -r["full"], -r["w70"], -r["w10"], int(r["slot"][1:])))
    return rows

def parse_formal_pred(text):
    """从预测文件取正式6码（G1修正后的最终号码）。优先「六不出号码」行，
    旧文件退回标题行第一组6码。"""
    m = re.search(r"六不出号码（连续失败最大）：[^（]+（连败\d+期，综合分[0-9.]+%）："
                  r"([0-9]{1,2}(?:、[0-9]{1,2}){5})", text)
    if not m:
        idx = text.find("预测不可能出现的6个号码")
        if idx < 0:
            return []
        m = re.search(r"([0-9]{1,2}(?:[、，, ]+[0-9]{1,2}){5})", text[idx:])
        if not m:
            return []
        return [int(x) for x in re.split(r"[、，, ]+", m.group(1).strip()) if x.strip().isdigit()]
    return [int(x) for x in m.group(1).split("、")]

def formal_history_counts(pred_dir, data):
    """G1的t/h：每个号在已核对正式预测中被选次数t、命中次数h。
    只算已开奖期（期号在data里）的预测文件，刚核对完的上一期自动计入；
    未开奖的下一期预测文件不算。"""
    drawn = {p: set(nums) for p, nums in data}
    pred_count = collections.Counter(); hit_count = collections.Counter(); used = []
    for f in sorted(Path(pred_dir).glob("*_预测不可能出现6码.txt")):
        m = re.match(r"(\d+)_预测不可能出现6码\.txt$", f.name)
        if not m:
            continue
        period = int(m.group(1))
        if period not in drawn:
            continue
        pred = parse_formal_pred(f.read_text(encoding="utf-8", errors="replace"))
        if len(pred) != 6:
            continue
        used.append(period)
        for x in pred:
            pred_count[x] += 1
        for x in set(pred) & drawn[period]:
            hit_count[x] += 1
    return pred_count, hit_count, used

def g1_correct(raw_pred, eff, pred_count, hit_count, avoid, consensus):
    """G1失败即修正，与sim_losing_streak_fix.py的G1逐项一致：
    eff>=1就修，换号上限=min(eff,3)；换出t>=3且(h+1)/(t+4)>0.30的号
    （风险高者先换）；换入按12方案共识高、风险低、号小，
    不换入avoid（上一期命中号）、不换入本身触发换出条件的号。
    返回(final, swaps, cap)，swaps=[(换出,换入),...]。"""
    final = list(raw_pred)
    if eff < 1:
        return final, [], 0
    cap = min(eff, 3)
    risk = {x: (hit_count[x] + 1) / (pred_count[x] + 4) for x in C}
    bad = lambda x: pred_count[x] >= 3 and risk[x] > 0.30
    to_swap = sorted([x for x in final if bad(x)], key=lambda x: (-risk[x], x))[:cap]
    swaps = []
    for old in to_swap:
        cand = [x for x in C if x not in final and x not in avoid and not bad(x)]
        if not cand:
            break
        new = min(cand, key=lambda x: (-consensus[x], risk[x], x))
        final[final.index(old)] = new
        swaps.append((old, new))
    if swaps:
        final = sorted(final)
    return final, swaps, cap

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default=str(Path.home() / "workspace" / "macaujc"))
    ap.add_argument("--out", default=str(Path.home() / "workspace" / "macaujc" / "赛马榜.md"))
    args = ap.parse_args()
    be = load_be()
    data = [d for d in be.data if d[0] >= 2026001]
    n = len(data); latest = data[-1][0]; nxt = next_period(latest)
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
    # 避开命中的：上一期(latest)正式预测命中的号码。正式预测以该期预测文件为准
    # (同日重跑/规则变更时 roster 的 last_pick 已是下一期，文件仍是上一期正式预测)。
    avoid = set()
    prev_file = Path(args.dir) / f"{latest}_预测不可能出现6码.txt"
    if prev_file.exists():
        m = re.search(r"六不出号码[^：]*：[^：]*：([0-9、]+)", prev_file.read_text(encoding="utf-8"))
        if m:
            avoid = {int(x) for x in m.group(1).split("、")} & set(data[-1][1])
    def eff_streak(r):
        zp = zeroed.get(r["name"], 0); cnt = 0
        for per, w in zip(reversed(periods), reversed(r["wins"])):
            if per <= zp or w == 1: break
            cnt += 1
        return cnt
    leader = None; pick_note = ""
    keep = (last_pick and last_pick["period"] > latest and last_pick["name"] in by_name
            and not (avoid & set(by_name[last_pick["name"]]["next_pred"])))
    if keep:
        leader = by_name[last_pick["name"]]
        for r in rows:
            r["eff_streak"] = eff_streak(r)
        pick_note = f"本期最大连败方案（已连败{leader['eff_streak']}期，只跑一期，失败归零往最后排）"
    else:
        if last_pick and last_pick["period"] == latest and last_pick["name"] in by_name:
            if by_name[last_pick["name"]]["last_win"] == 0:
                zeroed[last_pick["name"]] = latest
                print(f"归零往最后排：{last_pick['name']}（{latest}期被挑中仍失败）")
        for r in rows:
            r["eff_streak"] = eff_streak(r)
        groups = {}
        for r in rows:
            groups.setdefault(r["next_pred"], []).append(r)
        reps = [max(g, key=lambda r: (r["eff_streak"], r["comp"])) for g in groups.values()]
        cands = [r for r in reps if not (avoid & set(r["next_pred"]))] if avoid else reps
        leader = max(cands or reps, key=lambda r: (r["eff_streak"], -rows.index(r)))
        roster["last_pick"] = {"slot": leader["slot"], "name": leader["name"], "period": nxt,
                               "avoid_hit": sorted(avoid)}
        save_roster(roster)
        pick_note = (f"去重后{len(reps)}组正式方案中连败{leader['eff_streak']}期为当前最大，"
                     f"只跑一期，失败归零往最后排")
        if avoid:
            pick_note += (f"；避开上一期命中的{'、'.join(f'{x:02d}' for x in sorted(avoid))}，"
                          f"含该号的方案整组跳过" + ("（无不含该号的方案，回退原选法）" if not cands else ""))
    leader_rank = rows.index(leader) + 1
    raw_pred = list(leader["next_pred"])
    # G1失败即修正（2026363期起）：t/h从已核对正式预测自动算，含刚开奖的latest期
    eff = leader["eff_streak"]
    pred_count, hit_count, formal_used = formal_history_counts(args.dir, data)
    consensus = collections.Counter(x for r in rows for x in r["next_pred"])
    leader_pred, g1_swaps, g1_cap = g1_correct(raw_pred, eff, pred_count, hit_count, avoid, consensus)
    fmt = lambda xs: "、".join(f"{x:02d}" for x in xs)
    if eff < 1:
        g1_note = f"G1失败即修正未触发（eff=0，挑中方案当前无连败），正式6码即原方案6码：{fmt(leader_pred)}"
    elif g1_swaps:
        swap_txt = "；".join(
            f"换出{old:02d}（正式预测被选t={pred_count[old]}次、命中h={hit_count[old]}次、"
            f"平滑命中率{(hit_count[old]+1)/(pred_count[old]+4):.2f}）→换入{new:02d}"
            for old, new in g1_swaps)
        g1_note = (f"G1失败即修正已触发（eff={eff}，换号上限min(eff,3)={g1_cap}，"
                   f"t/h依据已核对正式预测{len(formal_used)}期）：原方案6码：{fmt(raw_pred)}；"
                   f"{swap_txt}；修正后正式6码：{fmt(leader_pred)}")
    else:
        g1_note = (f"G1失败即修正已触发但无可换（eff={eff}，换号上限min(eff,3)={g1_cap}，"
                   f"原方案6码无老翻车号或无合格换入号，t/h依据已核对正式预测{len(formal_used)}期）："
                   f"原方案6码：{fmt(raw_pred)}；修正后正式6码：{fmt(leader_pred)}")
    if not keep:
        roster["last_pick"].update({"eff": eff, "raw_pred": raw_pred,
                                    "final_pred": leader_pred,
                                    "g1_swaps": [list(s) for s in g1_swaps]})
        save_roster(roster)
    lines = []
    lines.append(f"# 赛马榜（2026年反推综合排名，2026001–{latest}，共{n}期）")
    lines.append("")
    lines.append(f"反推范围：从第51期起共{leader['total']}期；12种真神经网络全部参赛；成功 = 预测6码全都不在开出的7码里；随机理论成功率37.5%。")
    lines.append("综合排名 = 全年胜率×50% + 近70期胜率×30% + 近10期胜率×20%；"
                 "正式预测方案选法（用户2026-12-15定）：整组6码一模一样的直接排除、只留连败最长的代表，"
                 "去重后为正式方案池，每期挑当前连败期数最多的（并列挑综合排名最高的），只跑一期："
                 "失败连败归零往最后排，下一期挑第2个最大连败的；上一期命中的号码下一期避开，含该号的方案整组跳过（用户2026-12-20令）；"
                 "G1失败即修正（用户2026-12-28令转正，2026363期起）：挑中方案连败eff>=1就拿失败记录修正再用，换号上限min(eff,3)，"
                 "换出正式预测中t>=3且平滑命中率(h+1)/(t+4)>0.30的老翻车号，换入按12方案共识高、风险低、号小，不换入上一期命中号。"
                 "老100方案、A01-A44与B系列已全部作废，只用12种真神经网络。")
    lines.append(f"正式预测方案：{leader['name']}（{pick_note}；综合排名第{leader_rank}名），综合分 {leader['comp']*100:.1f}%"
                 f"（全年{leader['full_succ']}/{leader['total']}={leader['full']*100:.1f}%，"
                 f"近70期{leader['w70_succ']}/70={leader['w70']*100:.1f}%，近10期{leader['w10_succ']}/10={leader['w10']*100:.0f}%）")
    lines.append(f"下一期 {nxt} 正式预测（六不出号码·连续失败最大·G1修正后）：{leader_pred}")
    lines.append(g1_note)
    lines.append("")
    lines.append("| 名次 | 方案 | 综合分 | 全年 | 近70期 | 近10期 | 上一期 | 当前连败 | 下一期推荐6码 |")
    lines.append("|---|---|---|---|---|---|---|---|---|")
    for i, r in enumerate(top20, 1):
        lines.append(f"| {i} | {r['name']} | {r['comp']*100:.1f}% | {r['full_succ']}/{r['total']} = {r['full']*100:.1f}% "
                     f"| {r['w70_succ']}/70 = {r['w70']*100:.1f}% | {r['w10_succ']}/10 = {r['w10']*100:.0f}% "
                     f"| {'成功' if r['last_win'] else '失败'} | {r['lose_streak']}期 | {list(r['next_pred'])} |")
    Path(args.out).write_text("\n".join(lines) + "\n", encoding="utf-8")
    pred_file = Path(args.dir) / f"{nxt}_预测不可能出现6码.txt"
    pred_file.write_text(
        f"下一期：{nxt}（21:35开奖）\n"
        f"预测不可能出现的6个号码（娱乐性，赛马机制第一名方案：{leader['name']}，综合分{leader['comp']*100:.1f}%）："
        + "、".join(f"{x:02d}" for x in leader_pred) + "\n\n"
        f"依据：赛马机制——12种真神经网络只用2026年历史反推，综合排名=全年胜率×50%+近70期×30%+近10期×20%，"
        f"12种全部参赛；正式预测方案选法：整组6码一模一样的直接排除、只留连败最长的代表，"
        f"去重后为正式方案池，每期挑当前连败期数最多的，只跑一期：失败连败归零往最后排，下一期挑第2个最大连败的，上一期命中的号码下一期避开、含该号的方案整组跳过，"
        f"本期选出 {leader['name']}（{pick_note}），全年{leader['full_succ']}/{leader['total']}、"
        f"近70期{leader['w70_succ']}/70、近10期{leader['w10_succ']}/10 成功。"
        f"G1失败即修正（用户2026-12-28令转正）：失败就修正再用，eff>=1就修、换号上限min(eff,3)、"
        f"换出正式预测中t>=3且(h+1)/(t+4)>0.30的老翻车号；311期模拟122/311=39.2%对基线115/311=37.0%，"
        f"差距在标准误内、证据不足已明示，用户仍令转正。"
        f"老100方案、A01-A44与B系列已全部作废，只用12种真神经网络。\n"
        f"六不出号码（连续失败最大）：{leader['name']}（连败{eff}期，综合分{leader['comp']*100:.1f}%）："
        + "、".join(f"{x:02d}" for x in leader_pred) + "\n"
        + g1_note + "\n"
        f"12种方案的推荐见赛马榜：{args.out}\n\n"
        "概率参考（纯数学，非保证）：\n"
        "单号下一期不出现概率 42/49 ≈ 85.7%\n"
        "这6号同时都不出现概率 ≈ 37.5%\n"
        "开奖是随机的，没有任何号码是真正“不可能出现”的，以上仅供娱乐参考。\n"
        f"待开奖后核对：{nxt}开奖号码 ____\n",
        encoding="utf-8")
    print(f"正式预测方案：{leader['name']}（{pick_note}，综合{leader['comp']*100:.1f}%），下一期{nxt}预测（G1修正后）：{leader_pred}")
    print(g1_note)
    print(f"赛马榜已写 {args.out}，预测文件已写 {pred_file}")

if __name__ == "__main__":
    main()
