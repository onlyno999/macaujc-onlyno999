#!/usr/bin/env python3
"""赛马机制（用户2026-12-11定，2026-12-12改定综合排名+淘汰进化，2026-12-15改定最大连败选方案）：
- 只用2026年历史（2026001期起），2025年不参考。
- 100个方案（scripts/roster.json 名单，初始为 schemes100.py 的 S01–S100）
  全年反推（从第51期起），综合排名 = 全年胜率×50% + 近70期胜率×30% + 近10期胜率×20%；
  取前20名参赛。正式预测方案的选法（用户2026-12-15定）：推荐同一组号码的方案
  直接排除重复、只留连败最长的一个代表（并列留综合排名最高的）；在去重后的
  方案里挑当前连续失败期数（连败）最多的（并列挑综合排名最高的），只跑一期：
  当期失败就把它的连败归零、往最后排（归零点存 roster.json 的 zeroed），下一期
  挑第2个最大连败的；成功了下一期同样重新挑最大连败的。挑选记录存 last_pick。
- 方案池共126个：原100个S方案 + 26种新算法A01-A26（scripts/new_algos.py，
  用户2026-12-15晚亲令开创不同算法并入）；整组6码一模一样的直接排除不用
  （去重只留连败最长代表）。新算法不参与淘汰进化。
- 每10期一轮淘汰进化（只作用于原100个S槽位）：综合排名末尾10个公式淘汰，换成前10名公式的变体
  （权重/阈值微调），名单和进化记录保存下来（roster.json + references/进化记录.md），
  这是自我净化、自我学习。变体公式同样拿全年历史反推排名。
- 排名每天21:35随新开奖滚动更新，第一名方案可能换；后台自动比拼。
用法：python3 race.py [--dir ~/workspace/macaujc] [--out ~/workspace/macaujc/赛马榜.md]
输出：打印第一名方案预测；写赛马榜；写下一期预测文件；到期时执行淘汰进化。
"""
import argparse, importlib.util, json, random, re
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROSTER_PATH = HERE / "roster.json"
EVO_LOG = HERE.parent / "references" / "进化记录.md"
C = list(range(1, 50))

def load_schemes():
    p = HERE / "schemes100.py"
    spec = importlib.util.spec_from_file_location("schemes100", str(p))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m

# ---------- 名单（roster） ----------
def default_roster(mod, latest_period):
    slots = []
    for name in mod.SCHEMES:
        slots.append({"slot": name.split("_")[0], "name": name, "kind": "base"})
    return {"generation": 0, "last_evolution_period": latest_period, "slots": slots}

def load_roster(mod, latest_period):
    if ROSTER_PATH.exists():
        return json.loads(ROSTER_PATH.read_text(encoding="utf-8"))
    roster = default_roster(mod, latest_period)
    save_roster(roster)
    return roster

def save_roster(roster):
    ROSTER_PATH.write_text(json.dumps(roster, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

# ---------- 变体公式 ----------
def variant_fn(entry, top6):
    p = entry["params"]
    if entry["template"] == "threshold":
        k, m = p["k"], p["m"]
        wk = f"w{m}"
        return lambda f: (sorted([x for x in C if f[x]["gap"] >= k and f[x][wk] == 0],
                                 key=lambda x: (f[x]["freq"], -f[x]["gap"]))
                          + sorted([x for x in C if not (f[x]["gap"] >= k and f[x][wk] == 0)],
                                   key=lambda x: f[x]["freq"]))[:6]
    w = p  # weighted: gap/lowfreq/w30/w10/ratio
    return lambda f: top6(C, lambda x: (-(w["gap"] * f[x]["gap"] + w["lowfreq"] * (60 - f[x]["freq"])
                                           - w["w30"] * f[x]["w30"] - w["w10"] * f[x]["w10"]
                                           + w["ratio"] * f[x]["ratio"]), f[x]["freq"]))

def load_new_algos():
    p = HERE / "new_algos.py"
    spec = importlib.util.spec_from_file_location("new_algos", str(p))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m.NEW_ALGOS

def enrich(feat, prior):
    """给stats特征补新算法需要的键，只用prior历史：上期号/目标期号/共现/近3期/尾数频次。"""
    import collections
    last = prior[-1][1] if prior else []
    feat["_last"] = list(last)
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

def build_schemes(mod, roster):
    """返回 [(slot, name, fn)]，顺序与名单一致。"""
    out = []
    for e in roster["slots"]:
        if e["kind"] == "base":
            out.append((e["slot"], e["name"], mod.SCHEMES[e["name"]]))
        else:
            out.append((e["slot"], e["name"], variant_fn(e, mod.BE.top6)))
    return out

def seed_params(parent_name):
    """按父公式家族给变体种子参数；阈值类父公式生阈值变体，其余生加权变体。"""
    m = re.match(r"S(\d+)_缺(\d+)期以上", parent_name)
    if m:
        return "threshold", {"k": int(m.group(2)), "m": 10}
    m = re.match(r"S(63|64)_缺(\d+)且近(\d+)为0", parent_name)
    if m:
        return "threshold", {"k": int(m.group(2)), "m": int(m.group(3))}
    m = re.search(r"加权缺加低频([0-9.]+)近30_([0-9.]+)", parent_name)
    if m:
        return "weighted", {"gap": 1.0, "lowfreq": float(m.group(1)), "w30": float(m.group(2)), "w10": 0.0, "ratio": 0.0}
    m = re.search(r"加权缺([0-9.]+)频([0-9.]+)近20_([0-9.]+)", parent_name)
    if m:
        return "weighted", {"gap": float(m.group(1)), "lowfreq": float(m.group(2)), "w30": float(m.group(3)), "w10": 0.0, "ratio": 0.0}
    m = re.search(r"缺期减近(\d+)期([0-9.]+)倍", parent_name)
    if m:
        wk, a = int(m.group(1)), float(m.group(2))
        return "weighted", {"gap": 1.0, "lowfreq": 0.3, "w30": a if wk >= 20 else 0.0,
                            "w10": a if wk < 20 else 0.0, "ratio": 0.0}
    return "weighted", {"gap": 1.0, "lowfreq": 0.8, "w30": 0.5, "w10": 0.0, "ratio": 0.0}

def make_variant(slot, parent_name, gen, born_period, existing_keys):
    rng = random.Random(f"{born_period}-{slot}-g{gen}")
    template, seed = seed_params(parent_name)
    for _ in range(50):
        if template == "threshold":
            k = max(2, min(12, seed["k"] + rng.choice([-2, -1, 0, 1, 2, 3])))
            m = rng.choice([5, 10, 10, 20, 30])
            params = {"k": k, "m": m}
            desc = f"缺{k}且近{m}为0按频次"
        else:
            params = {}
            for key, v in seed.items():
                nv = v * rng.uniform(0.6, 1.6) if v else (rng.choice([0.0, 0.0, 0.2, 0.4]) if key in ("w10", "ratio") else 0.0)
                params[key] = round(nv, 2)
            desc = (f"加权缺{params['gap']}低频{params['lowfreq']}近30_{params['w30']}"
                    + (f"近10_{params['w10']}" if params["w10"] else "")
                    + (f"比率{params['ratio']}" if params["ratio"] else ""))
        key = (template, tuple(sorted(params.items())))
        if key not in existing_keys:
            existing_keys.add(key)
            break
    return {"slot": slot, "name": f"{slot}_变体g{gen}_{desc}", "kind": "variant",
            "template": template, "params": params, "parent": parent_name,
            "gen": gen, "born": born_period}

# ---------- 反推排名 ----------
def backtest(schemes, data, feats):
    """每方案逐期胜负；综合分 = 全年50% + 近70期30% + 近10期20%。"""
    n = len(data)
    total = n - 50
    rows = []
    for slot, name, fn in schemes:
        wins = [1 if all(x not in data[idx][1] for x in fn(feats[idx - 50])) else 0
                for idx in range(50, n)]
        full = sum(wins) / total
        w70 = sum(wins[-70:]) / min(70, total)
        w10 = sum(wins[-10:]) / min(10, total)
        comp = 0.5 * full + 0.3 * w70 + 0.2 * w10
        lose_streak = 0
        for w in reversed(wins):
            if w == 0:
                lose_streak += 1
            else:
                break
        rows.append({"slot": slot, "name": name, "fn": fn, "comp": comp,
                     "full": full, "full_succ": sum(wins), "total": total,
                     "w70": w70, "w70_succ": sum(wins[-70:]),
                     "w10": w10, "w10_succ": sum(wins[-10:]),
                     "last_win": wins[-1], "lose_streak": lose_streak, "wins": wins})
    rows.sort(key=lambda r: (-r["comp"], -r["full"], -r["w70"], -r["w10"],
                             int(r["slot"][1:])))
    return rows

def evolve(roster, rows, latest_period):
    """末尾10个淘汰，换成前10名公式的变体；返回进化记录行。"""
    gen = roster["generation"] + 1
    parents = rows[:10]
    losers = rows[-10:][::-1]  # 最差的先配最好的父公式
    existing = {(e["template"], tuple(sorted(e["params"].items())))
                for e in roster["slots"] if e["kind"] == "variant"}
    by_slot = {e["slot"]: e for e in roster["slots"]}
    log = [f"## 第{gen}代进化（{latest_period}期开奖后）", ""]
    for loser, parent in zip(losers, parents):
        var = make_variant(loser["slot"], parent["name"], gen, latest_period + 1, existing)
        by_slot[loser["slot"]] = var
        log.append(f"- 淘汰 {loser['name']}（综合{loser['comp']*100:.1f}%，全年{loser['full_succ']}/{loser['total']}，"
                   f"近70期{loser['w70_succ']}/70，近10期{loser['w10_succ']}/10）"
                   f"→ 新公式 {var['name']}（父公式 {parent['name']}）")
    roster["slots"] = [by_slot[e["slot"]] for e in roster["slots"]]
    roster["generation"] = gen
    roster["last_evolution_period"] = latest_period
    save_roster(roster)
    EVO_LOG.parent.mkdir(parents=True, exist_ok=True)
    if not EVO_LOG.exists():
        EVO_LOG.write_text("# 进化记录\n\n每10期一轮：综合排名末尾10个公式淘汰，换成前10名公式的变体（用户2026-12-12改定）。\n\n",
                           encoding="utf-8")
    with EVO_LOG.open("a", encoding="utf-8") as fh:
        fh.write("\n".join(log) + "\n\n")
    return log

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default=str(Path.home() / "workspace" / "macaujc"))
    ap.add_argument("--out", default=str(Path.home() / "workspace" / "macaujc" / "赛马榜.md"))
    args = ap.parse_args()
    mod = load_schemes()
    be = mod.BE
    data = [d for d in be.data if d[0] >= 2026001]  # 只看2026年
    n = len(data)
    latest = data[-1][0]
    roster = load_roster(mod, latest)
    feats = [enrich(be.stats(data[:idx]), data[:idx]) for idx in range(50, n)]  # 特征预热一次，126个方案共用
    pool = build_schemes(mod, roster) + load_new_algos()  # 100个S方案 + 26种新算法
    rows = backtest(pool, data, feats)
    evo_note = ""
    if latest - roster["last_evolution_period"] >= 10:
        # 淘汰进化只作用于原100个S槽位，新算法A01-A26不参与
        log = evolve(roster, [r for r in rows if r["slot"].startswith("S")], latest)
        evo_note = f"本期执行第{roster['generation']}代淘汰进化（末尾10个公式已换成前10名变体，记录见 references/进化记录.md）。"
        rows = backtest(build_schemes(mod, roster) + load_new_algos(), data, feats)  # 新名单重新排名
        print("\n".join(log))
    top20 = rows[:20]
    f = enrich(be.stats(data), data)
    nxt = latest + 1
    for r in rows:
        r["next_pred"] = tuple(sorted(r["fn"](f)))
    # 正式预测方案（用户2026-12-15定）：每期就挑连败次数最大的，只跑一期；
    # 推荐同一组号码的方案排除重复、只留连败最长的代表（并列留综合排名最高的），
    # 去重后挑连败最多的（并列挑综合排名最高的）。当期失败就把它的连败归零、
    # 往最后排（归零点存 roster.json 的 zeroed），下一期挑第2个最大连败的；
    # 成功了下一期同样重新挑最大连败的。上期挑选记录存 roster.json 的 last_pick。
    zeroed = roster.setdefault("zeroed", {})
    by_name = {r["name"]: r for r in rows}
    periods = [d[0] for d in data[50:]]
    last_pick = roster.get("last_pick")
    if roster.get("pool") != "126":  # 方案池刚变更：本期未开奖，按新池重挑，不归零旧挑选
        if last_pick and last_pick["period"] > latest:
            print(f"方案池变更为126个，{last_pick['period']}期按新池重新挑选（原挑选 {last_pick['name']} 作废，开奖前变更）")
            last_pick = None
        roster["pool"] = "126"
    leader = None
    pick_note = ""
    if last_pick and last_pick["period"] > latest and last_pick["name"] in by_name:
        leader = by_name[last_pick["name"]]  # 本期已挑好（同日重跑不换）
        pick_note = f"本期最大连败方案（已连败{leader['lose_streak']}期，只跑一期，失败归零往最后排）"
    else:
        if last_pick and last_pick["period"] == latest and last_pick["name"] in by_name:
            if by_name[last_pick["name"]]["last_win"] == 0:
                zeroed[last_pick["name"]] = latest  # 挑中失败：连败归零，往最后排
                print(f"归零往最后排：{last_pick['name']}（{latest}期被挑中仍失败）")
        def eff_streak(r):
            zp = zeroed.get(r["name"], 0)
            cnt = 0
            for per, w in zip(reversed(periods), reversed(r["wins"])):
                if per <= zp or w == 1:
                    break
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
        roster.pop("lock", None); roster.pop("excluded", None)
        save_roster(roster)
        pick_note = (f"去重后{len(reps)}组方案中连败{leader['eff_streak']}期为当前最大，"
                     f"只跑一期，失败归零往最后排")
    leader_rank = rows.index(leader) + 1
    leader_pred = list(leader["next_pred"])
    next_evo = roster["last_evolution_period"] + 10
    lines = []
    lines.append(f"# 赛马榜（2026年反推综合排名，2026001–{latest}，共{n}期）")
    lines.append("")
    lines.append(f"反推范围：从第51期起共{leader['total']}期；126个方案（100个S方案+26种新算法）参赛取前20名；成功 = 预测6码全都不在开出的7码里；随机理论成功率37.5%。")
    lines.append(f"综合排名 = 全年胜率×50% + 近70期胜率×30% + 近10期胜率×20%（用户2026-12-12改定）；"
                 f"正式预测方案选法（用户2026-12-15定）：推荐同一组号码的方案排除重复、只留连败最长的代表，"
                 f"每期挑当前连败期数最多的（并列挑综合排名最高的），只跑一期：失败连败归零往最后排，下一期挑第2个最大连败的；"
                 f"每10期淘汰末尾10个公式（只限原100个S槽位，新算法不参与进化）、换成前10名公式的变体，当前第{roster['generation']}代，"
                 f"上次进化在{roster['last_evolution_period']}期开奖后，下次进化在{next_evo}期开奖后。")
    if evo_note:
        lines.append(evo_note)
    lines.append(f"正式预测方案：{leader['name']}（{pick_note}；综合排名第{leader_rank}名），综合分 {leader['comp']*100:.1f}%"
                 f"（全年{leader['full_succ']}/{leader['total']}={leader['full']*100:.1f}%，"
                 f"近70期{leader['w70_succ']}/70={leader['w70']*100:.1f}%，近10期{leader['w10_succ']}/10={leader['w10']*100:.0f}%）")
    lines.append(f"下一期 {nxt} 正式预测（正式预测方案推荐）：{leader_pred}")
    lines.append("")
    lines.append("| 名次 | 方案 | 综合分 | 全年 | 近70期 | 近10期 | 上一期 | 当前连败 | 下一期推荐6码 |")
    lines.append("|---|---|---|---|---|---|---|---|---|")
    for i, r in enumerate(top20, 1):
        pred = list(r["next_pred"])
        lines.append(f"| {i} | {r['name']} | {r['comp']*100:.1f}% | {r['full_succ']}/{r['total']} = {r['full']*100:.1f}% "
                     f"| {r['w70_succ']}/70 = {r['w70']*100:.1f}% | {r['w10_succ']}/10 = {r['w10']*100:.0f}% "
                     f"| {'成功' if r['last_win'] else '失败'} | {r['lose_streak']}期 | {pred} |")
    lines.append("")
    lines.append("第21–126名（未进前20）：")
    for r in rows[20:]:
        lines.append(f"- {r['name']}：综合{r['comp']*100:.1f}%（全年{r['full_succ']}/{r['total']}={r['full']*100:.1f}%，"
                     f"近70期{r['w70_succ']}/70，近10期{r['w10_succ']}/10）")
    Path(args.out).write_text("\n".join(lines) + "\n", encoding="utf-8")
    base = Path(args.dir)
    pred_file = base / f"{nxt}_预测不可能出现6码.txt"
    pred_file.write_text(
        f"下一期：{nxt}（21:35开奖）\n"
        f"预测不可能出现的6个号码（娱乐性，赛马机制第一名方案：{leader['name']}，综合分{leader['comp']*100:.1f}%）："
        + "、".join(f"{x:02d}" for x in leader_pred) + "\n\n"
        f"依据：赛马机制——126个方案（100个S方案+26种新算法）只用2026年历史反推，综合排名=全年胜率×50%+近70期×30%+近10期×20%，"
        f"前20名参赛；正式预测方案选法：推荐同一组号码的方案排除重复、只留连败最长的代表，"
        f"每期挑当前连败期数最多的，只跑一期：失败连败归零往最后排，下一期挑第2个最大连败的，"
        f"本期选出 {leader['name']}（{pick_note}），全年{leader['full_succ']}/{leader['total']}、"
        f"近70期{leader['w70_succ']}/70、近10期{leader['w10_succ']}/10 成功。"
        f"每10期淘汰末尾10个公式（只限原100个S槽位，新算法不参与进化），换成前10名公式的变体（当前第{roster['generation']}代）。\n"
        f"前20名各方案的推荐见赛马榜：{args.out}\n\n"
        "概率参考（纯数学，非保证）：\n"
        "单号下一期不出现概率 42/49 ≈ 85.7%\n"
        "这6号同时都不出现概率 ≈ 37.5%\n"
        "开奖是随机的，没有任何号码是真正“不可能出现”的，以上仅供娱乐参考。\n"
        f"待开奖后核对：{nxt}开奖号码 ____\n",
        encoding="utf-8")
    print(f"正式预测方案：{leader['name']}（{pick_note}，综合{leader['comp']*100:.1f}%），下一期{nxt}预测：{leader_pred}")
    if evo_note:
        print(evo_note)
    print(f"赛马榜已写 {args.out}，预测文件已写 {pred_file}")

if __name__ == "__main__":
    main()
