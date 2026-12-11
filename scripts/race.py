#!/usr/bin/env python3
"""赛马机制（用户2026-12-11定）：
- 只用2026年历史（2026001期起），2025年不参考。
- 不用什么100期窗口，直接全年：2026001到最近一期。
- 212个方案（scripts/schemes100.py）全年反推排名，取前20名参赛；
  每天21:35跑一次：每个方案按截至上一期的数据各推6码，
  全年反推成功率最高的方案（第一名方案）就是下一期的正式预测。
- 排名每天随新开奖滚动更新，第一名方案可能换；后台自动比拼。
用法：python3 race.py [--dir ~/workspace/macaujc] [--out ~/workspace/macaujc/赛马榜.md]
输出：打印前20名榜单和第一名方案预测；写赛马榜；写下一期预测文件。
"""
import argparse, importlib.util
from pathlib import Path

def load_schemes():
    p = Path(__file__).resolve().parent / "schemes100.py"
    spec = importlib.util.spec_from_file_location("schemes100", str(p))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default=str(Path.home() / "workspace" / "macaujc"))
    ap.add_argument("--out", default=str(Path.home() / "workspace" / "macaujc" / "赛马榜.md"))
    args = ap.parse_args()
    mod = load_schemes()
    be = mod.BE
    data = [d for d in be.data if d[0] >= 2026001]  # 只看2026年
    n = len(data)
    # 特征预热一次，212个方案共用（快）
    feats = [be.stats(data[:idx]) for idx in range(50, n)]
    rows = []
    for name, fn in mod.SCHEMES.items():
        succ = 0
        for j, idx in enumerate(range(50, n)):
            pred = fn(feats[j])
            if all(x not in data[idx][1] for x in pred):
                succ += 1
        rows.append((succ / (n - 50), succ, n - 50, name))
    rows.sort(reverse=True)
    top20 = rows[:20]
    # 第一名方案按截至最近一期的数据预测下一期
    f = be.stats(data)
    leader = top20[0][3]
    leader_pred = sorted(mod.SCHEMES[leader](f))
    nxt = data[-1][0] + 1
    lines = []
    lines.append(f"# 赛马榜（2026年全年反推，2026001–{data[-1][0]}，共{n}期）")
    lines.append("")
    lines.append(f"反推范围：从第51期起共{top20[0][2]}期；212个方案参赛取前20名；成功 = 预测6码全都不在开出的7码里；随机理论成功率37.5%。")
    lines.append(f"第一名方案：{leader}，全年成功率 {top20[0][0]*100:.1f}%（{top20[0][1]}/{top20[0][2]}）")
    lines.append(f"下一期 {nxt} 正式预测（第一名方案推荐）：{leader_pred}")
    lines.append("")
    lines.append("| 名次 | 方案 | 全年成功率 | 下一期推荐6码 |")
    lines.append("|---|---|---|---|")
    for i, (r, s, t, name) in enumerate(top20, 1):
        pred = sorted(mod.SCHEMES[name](f))
        lines.append(f"| {i} | {name} | {s}/{t} = {r*100:.1f}% | {pred} |")
    lines.append("")
    lines.append("第21–100名（未进前20）：")
    for r, s, t, name in rows[20:]:
        lines.append(f"- {name}：{s}/{t} = {r*100:.1f}%")
    Path(args.out).write_text("\n".join(lines) + "\n", encoding="utf-8")
    base = Path(args.dir)
    pred_file = base / f"{nxt}_预测不可能出现6码.txt"
    pred_file.write_text(
        f"下一期：{nxt}（21:35开奖）\n"
        f"预测不可能出现的6个号码（娱乐性，赛马机制第一名方案：{leader}，2026全年反推成功率{top20[0][0]*100:.1f}%）："
        + "、".join(f"{x:02d}" for x in leader_pred) + "\n\n"
        f"依据：赛马机制——212个方案只用2026年历史全年反推排名，前20名参赛，第一名方案 {leader} 全年 {top20[0][1]}/{top20[0][2]} 成功。\n"
        f"前20名各方案的推荐见赛马榜：{args.out}\n\n"
        "概率参考（纯数学，非保证）：\n"
        "单号下一期不出现概率 42/49 ≈ 85.7%\n"
        "这6号同时都不出现概率 ≈ 37.5%\n"
        "开奖是随机的，没有任何号码是真正“不可能出现”的，以上仅供娱乐参考。\n"
        f"待开奖后核对：{nxt}开奖号码 ____\n",
        encoding="utf-8")
    print(f"第一名方案：{leader}（{top20[0][0]*100:.1f}%），下一期{nxt}预测：{leader_pred}")
    print(f"赛马榜已写 {args.out}，预测文件已写 {pred_file}")

if __name__ == "__main__":
    main()
