#!/usr/bin/env python3
"""赛马机制（用户2026-12-11定）：
- 只用2026年历史（2026001期起），2025年不参考。
- 不用什么100期窗口，直接全年：2026001到最近一期。
- 34个方案（30种新算法+4种基准）全年反推排名，取前20名参赛；
  每天21:35跑一次：每个方案按截至上一期的数据各推6码，
  全年反推成功率最高的方案（头马）就是下一期的正式预测。
- 排名每天随新开奖滚动更新，头马可能换人。
用法：python3 race.py [--dir ~/workspace/macaujc] [--out ~/workspace/macaujc/赛马榜.md]
输出：打印前20名榜单和头马预测；写赛马榜；写下一期预测文件。
"""
import argparse, importlib.util
from pathlib import Path

def load_backtest():
    spec = importlib.util.spec_from_file_location(
        "be", str(Path(__file__).parent.parent.parent.parent / "macaujc" / "backtest_expand.py"))
    # backtest_expand.py 在 ~/workspace/macaujc/，相对本脚本位置解析
    p = Path(__file__).resolve().parent.parent.parent.parent / "macaujc" / "backtest_expand.py"
    if not p.exists():
        p = Path.home() / "workspace" / "macaujc" / "backtest_expand.py"
    spec = importlib.util.spec_from_file_location("be", str(p))
    be = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(be)
    return be

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default=str(Path.home() / "workspace" / "macaujc"))
    ap.add_argument("--out", default=str(Path.home() / "workspace" / "macaujc" / "赛马榜.md"))
    args = ap.parse_args()
    be = load_backtest()
    data = [d for d in be.data if d[0] >= 2026001]  # 只看2026年
    be.data = data
    n = len(data)
    all_methods = {}
    for name, (desc, fn) in be.METHODS.items():
        all_methods[name] = fn
    for name, fn in be.BASE.items():
        all_methods[name] = fn
    # 全年反推：从第51期起（留50期热身），到最近一期
    rows = []
    for name, fn in all_methods.items():
        s, t = be.run(fn, 50, n)
        rows.append((s / t, s, t, name))
    rows.sort(reverse=True)
    top20 = rows[:20]
    # 头马按截至最近一期的数据预测下一期
    f = be.stats(data)
    leader = top20[0][3]
    leader_pred = sorted(all_methods[leader](f))
    nxt = data[-1][0] + 1
    lines = []
    lines.append(f"# 赛马榜（2026年全年反推，2026001–{data[-1][0]}，共{n}期）")
    lines.append("")
    lines.append(f"反推范围：从第51期起共{top20[0][2]}期；成功 = 预测6码全都不在开出的7码里；随机理论成功率37.5%。")
    lines.append(f"头马：{leader}，全年成功率 {top20[0][0]*100:.1f}%（{top20[0][1]}/{top20[0][2]}）")
    lines.append(f"下一期 {nxt} 正式预测（头马推荐）：{leader_pred}")
    lines.append("")
    lines.append("| 名次 | 方案 | 全年成功率 | 下一期推荐6码 |")
    lines.append("|---|---|---|---|")
    for i, (r, s, t, name) in enumerate(top20, 1):
        pred = sorted(all_methods[name](f))
        lines.append(f"| {i} | {name} | {s}/{t} = {r*100:.1f}% | {pred} |")
    lines.append("")
    lines.append("第21–34名（未参赛）：")
    for r, s, t, name in rows[20:]:
        lines.append(f"- {name}：{s}/{t} = {r*100:.1f}%")
    Path(args.out).write_text("\n".join(lines) + "\n", encoding="utf-8")
    # 写下一期预测文件（头马）
    base = Path(args.dir)
    pred_file = base / f"{nxt}_预测不可能出现6码.txt"
    pred_file.write_text(
        f"下一期：{nxt}（21:35开奖）\n"
        f"预测不可能出现的6个号码（娱乐性，赛马机制头马：{leader}，2026全年反推成功率{top20[0][0]*100:.1f}%）："
        + "、".join(f"{x:02d}" for x in leader_pred) + "\n\n"
        f"依据：赛马机制——34个方案只用2026年历史全年反推排名，前20名参赛，头马 {leader} 全年 {top20[0][1]}/{top20[0][2]} 成功。\n"
        f"前20名各方案的推荐见赛马榜：{args.out}\n\n"
        "概率参考（纯数学，非保证）：\n"
        "单号下一期不出现概率 42/49 ≈ 85.7%\n"
        "这6号同时都不出现概率 ≈ 37.5%\n"
        "开奖是随机的，没有任何号码是真正“不可能出现”的，以上仅供娱乐参考。\n"
        f"待开奖后核对：{nxt}开奖号码 ____\n",
        encoding="utf-8")
    print(f"头马：{leader}（{top20[0][0]*100:.1f}%），下一期{nxt}预测：{leader_pred}")
    print(f"赛马榜已写 {args.out}，预测文件已写 {pred_file}")

if __name__ == "__main__":
    main()
