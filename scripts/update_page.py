#!/usr/bin/env python3
"""生成澳门JC预测网页 index.html（GitHub Pages 用）。

数据源（本机）：
  ~/workspace/macaujc/history.txt                         每期开奖，`期号: [7个号]`
  ~/workspace/macaujc/<期号>_预测不可能出现6码.txt        每期预测6码
输出：index.html（默认写到仓库根目录）
每天21:35定时任务跑完核对+预测后，跑一次本脚本再 git push，网页即自动更新。
用法：python3 update_page.py [--dir ~/workspace/macaujc] [--out index.html]
"""
import argparse, re, html
from datetime import datetime, timezone, timedelta
from pathlib import Path

ROW = re.compile(r"(\d+): \[([0-9, ]+)\]")
PRED_FILE = re.compile(r"(\d+)_预测不可能出现6码\.txt$")

def parse_history(text):
    d = {}
    for pid, nums in ROW.findall(text):
        d[int(pid)] = [int(x) for x in nums.split(",")]
    return d

def parse_leader(path):
    """从预测文件里取赛马第一名方案名，如“赛马机制第一名方案：N12_缺5期以上按频次”。"""
    text = path.read_text(encoding="utf-8", errors="replace")
    m = re.search(r"赛马机制第一名方案：([^，,]+)", text)
    return m.group(1).strip() if m else ""

def parse_groups(path):
    """从预测文件取网页两组推荐：第一组（连续失败最大）与第二组（连续成功最大）。
    返回 (first, second)，每组 dict(name, streak, pred) 或 None。"""
    text = path.read_text(encoding="utf-8", errors="replace")
    out = []
    for label, kind in (("第一组（连续失败最大）", "连败"), ("第二组（连续成功最大）", "连胜")):
        m = re.search(re.escape(label) + r"：([^（]+)（" + kind + r"(\d+)期，综合分[0-9.]+%）："
                      r"([0-9]{1,2}(?:、[0-9]{1,2}){5})", text)
        if m:
            out.append({"name": m.group(1).strip(), "streak": int(m.group(2)),
                        "pred": [int(x) for x in m.group(3).split("、")]})
        else:
            out.append(None)
    return out[0], out[1]

def parse_tema(base, period):
    """读特码推荐文件（用户2026-12-17定）：~/workspace/macaujc/tema12_推荐.txt，
    格式：特码推荐（<期号>期）：<方案名>（连败N期，综合分X%）：12个号、分隔。
    期号对不上返回 None。"""
    p = base / "tema12_推荐.txt"
    if not p.exists():
        return None
    text = p.read_text(encoding="utf-8", errors="replace")
    m = re.search(r"特码推荐（(\d+)期）：([^（]+)（连败(\d+)期，综合分[0-9.]+%）："
                  r"([0-9]{1,2}(?:、[0-9]{1,2}){11})", text)
    if not m or int(m.group(1)) != period:
        return None
    return {"name": m.group(2).strip(), "streak": int(m.group(3)),
            "pred": [int(x) for x in m.group(4).split("、")]}

def parse_tema_records(base, drawn):
    """读特码记录文件（用户2026-12-17定）：~/workspace/macaujc/tema12_记录.txt，
    每行：<期号> <方案名> 连败N期 <12个号、分隔>。特码=开奖7码第7个，
    在12码里=成功，没出现=失败，未开奖=待开奖。返回最近10期（新到旧）。"""
    p = base / "tema12_记录.txt"
    if not p.exists():
        return []
    out = []
    for ln in p.read_text(encoding="utf-8", errors="replace").splitlines():
        m = re.match(r"(\d+) (\S+) 连败(\d+)期 ([0-9]{1,2}(?:、[0-9]{1,2}){11})", ln.strip())
        if not m:
            continue
        period = int(m.group(1))
        pred = [int(x) for x in m.group(4).split("、")]
        d = drawn.get(period)
        tema = d[6] if d and len(d) >= 7 else None
        result = "待开奖" if tema is None else ("成功" if tema in pred else "失败")
        out.append({"period": period, "name": m.group(2), "streak": int(m.group(3)),
                    "pred": pred, "tema": tema, "result": result})
    out.sort(key=lambda r: -r["period"])
    return out[:10]

def parse_prediction(path):
    text = path.read_text(encoding="utf-8", errors="replace")
    idx = text.find("预测不可能出现的6个号码")
    if idx < 0:
        return []
    # 标题行里可能含“经验2：”这类冒号，直接取标题后第一组“6个号、分隔”的数字串
    m = re.search(r"([0-9]{1,2}(?:[、，, ]+[0-9]{1,2}){5})", text[idx:])
    if not m:
        return []
    return [int(x) for x in re.split(r"[、，, ]+", m.group(1).strip()) if x.strip().isdigit()]

def parse_race(base):
    """读赛马榜前20名，供网页展示；第一名方案换时这里会变。"""
    p = base / "赛马榜.md"
    if not p.exists():
        return [], ""
    lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
    top = []
    leader_line = ""
    for ln in lines:
        if ln.startswith("第一名方案："):
            leader_line = ln.strip()
        m = re.match(r"\| (\d+) \| ([^|]+) \| (\d+/\d+ = [0-9.]+%) \| \[([0-9, ]+)\] \|", ln)
        if m:
            top.append((int(m.group(1)), m.group(2).strip(), m.group(3), [int(x) for x in m.group(4).split(",")]))
    return top, leader_line

def ball(n, cls=""):
    return f'<span class="ball {cls}">{n:02d}</span>'

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default=str(Path.home() / "workspace/macaujc"))
    ap.add_argument("--out", default="index.html")
    args = ap.parse_args()
    base = Path(args.dir)
    drawn = parse_history((base / "history.txt").read_text(encoding="utf-8", errors="replace")) if (base / "history.txt").exists() else {}

    # 用户定：历史记录最多保存10期（网页和战绩表只显示最近10期，滚动）
    # 用户2026-12-17定：两组都参与统计——从2026351期起每期两组（连续失败最大+连续成功最大）
    # 都核对、都计入累计成功率（按总组数算）；此前只有第一组数据的期单行、照旧计入。
    MAX_RECORDS = 10
    rows = []       # 每期一条，含 groups 列表（1组或2组）
    all_groups = [] # 全部期全部组，用于累计统计
    for p in sorted(base.glob("*_预测不可能出现6码.txt")):
        m = PRED_FILE.search(p.name)
        if not m:
            continue
        period = int(m.group(1))
        pred = parse_prediction(p)
        if len(pred) != 6:
            continue
        d = drawn.get(period)
        first, second = parse_groups(p)
        if first and second:
            entries = [("连续失败最大", first), ("连续成功最大", second)]
        else:
            entries = [("", {"name": "", "streak": 0, "pred": pred})]
        groups = []
        for label, g in entries:
            if d is None:
                result, hit = "待开奖", []
            elif label == "连续成功最大":
                # 三中三二中二（用户2026-12-17定）：前6个号出现2或3个成功；特码在预测6码里优先失败
                hit = [n for n in g["pred"] if n in d[:6]]
                result = "成功" if (d[6] not in g["pred"] and len(hit) in (2, 3)) else "失败"
            else:
                hit = [n for n in g["pred"] if n in d]
                result = "成功" if not hit else "失败"
            grp = {"label": label, "name": g["name"], "pred": g["pred"],
                   "hit": hit, "result": result}
            groups.append(grp)
            all_groups.append(grp)
        rows.append({"period": period, "pred": pred, "drawn": d,
                     "hit": groups[0]["hit"], "result": groups[0]["result"],
                     "groups": groups})
    rows.sort(key=lambda r: -r["period"])
    total_groups = len(all_groups)
    total_periods = len(rows)
    rows = rows[:MAX_RECORDS]  # 表格只保留最近10期

    checked = [g for g in all_groups if g["result"] in ("成功", "失败")]
    success = [g for g in checked if g["result"] == "成功"]
    rate = f"{len(success)/len(checked)*100:.1f}%" if checked else "—"
    # 用户2026-12-17定：顶部恢复原四卡（第一组口径），后面只多加第二组成功期数与成功率。
    # 旧期只有第一组数据（label为空）归第一组。
    def group_stat(label):
        gs = [g for g in checked if (g["label"] or "连续失败最大") == label]
        ok = [g for g in gs if g["result"] == "成功"]
        r = f"{len(ok)/len(gs)*100:.1f}%" if gs else "待开奖"
        return len(ok), len(gs), r
    g1_ok, g1_n, g1_rate = group_stat("连续失败最大")
    g2_ok, g2_n, g2_rate = group_stat("连续成功最大")
    pending = [r for r in rows if r["result"] == "待开奖"]
    latest = pending[0] if pending else (rows[0] if rows else None)
    # 赛马第一名方案：取下一期预测文件里的第一名方案名
    leader = ""
    group_first = group_second = None
    if pending:
        p = base / f"{pending[0]['period']}_预测不可能出现6码.txt"
        if p.exists():
            leader = parse_leader(p)
            group_first, group_second = parse_groups(p)
    # 赛马榜前20名：第一名方案换时这里会变
    race_top, race_leader_line = parse_race(base)
    now = (datetime.now(timezone.utc) + timedelta(hours=8)).strftime("%Y-%m-%d %H:%M")

    def row_html(r):
        # 双排（用户2026-12-17定）：每期两行，第一行连续失败最大组、第二行连续成功最大组；
        # 只有第一组数据的旧期单行。期号与开奖7码跨两行合并。
        if r["drawn"]:
            drawn_html = "<div class='balls-row'>" + " ".join(ball(n) for n in r["drawn"]) + "</div><div class='drawn-note'>已开奖</div>"
        else:
            drawn_html = "—"
        span = len(r["groups"])
        out = []
        for i, g in enumerate(r["groups"]):
            pred = " ".join(ball(n, "hit" if n in g["hit"] else "") for n in g["pred"])
            hit_html = " ".join(ball(n, "hit") for n in g["hit"]) if g["hit"] else "无"
            res_cls = "ok" if g["result"] == "成功" else ("bad" if g["result"] == "失败" else "wait")
            label = "—"  # 用户2026-12-17定：组别列只写—
            cells = ""
            if i == 0:
                cells += f"<td rowspan='{span}'>{r['period']}</td>"
            cells += f"<td>{label}</td><td><div class='balls-row'>{pred}</div></td>"
            if i == 0:
                cells += f"<td rowspan='{span}'>{drawn_html}</td>"
            cells += (f"<td class='hit-cell'><div class='balls-row'>{hit_html}</div></td>"
                      f"<td><span class='tag {res_cls}'>{g['result']}</span></td>")
            out.append(f"<tr>{cells}</tr>")
        return "\n".join(out)

    table = "\n".join(row_html(r) for r in rows) or "<tr><td colspan='6'>暂无预测记录</td></tr>"
    race_rows = ""
    for rank, name, rate_str, pred in race_top:
        race_rows += (f"<tr><td>{rank}</td><td class='scheme'>{html.escape(name)}</td>"
                      f"<td>{rate_str}</td><td><div class='balls-row'>{' '.join(ball(n) for n in pred)}</div></td></tr>")
    race_table = (f"<div class='table-wrap'><table class='race'><tr><th>名次</th><th>方案</th><th>全年成功率</th><th>下一期推荐6码</th></tr>"
                  f"{race_rows or '<tr><td colspan=4>暂无赛马榜</td></tr>'}</table></div>"
                  f"<div class='note' style='margin-top:8px'>每开出一期，12种真神经网络全部重新反推排名，正式预测方案换时这张榜会变。</div>") if race_top else ""
    next_html = ""
    if latest and latest["result"] == "待开奖":
        # 两组推荐（用户2026-12-16晚定、2026-12-17改定两组都参与统计）：第一组连续失败最大（正式预测），
        # 第二组连续成功最大，两组都核对都计战绩；旧预测文件无两组信息时退回单组显示
        if group_first and group_second:
            def group_html(title, g, kind):
                return (f"<div class='group'><div class='group-label'>{title}</div>"
                        f"<div class='group-scheme'>{html.escape(g['name'])} · {kind}{g['streak']}期</div>"
                        f"<div class='balls big'>{' '.join(ball(n) for n in g['pred'])}</div></div>")
            # 特码推荐（用户2026-12-17定）：连续成功最大6码底下再加一排，12个号两行每行6个
            tema = parse_tema(base, latest["period"])
            tema_html = ""
            if tema:
                row1 = " ".join(ball(n) for n in tema["pred"][:6])
                row2 = " ".join(ball(n) for n in tema["pred"][6:])
                tema_html = (f"<div class='group' style='margin-top:16px'><div class='group-label'>特码推荐</div>"
                             f"<div class='group-scheme'>{html.escape(tema['name'])} · 连败{tema['streak']}期</div>"
                             f"<div class='balls big'>{row1}</div>"
                             f"<div class='balls big' style='margin-top:6px'>{row2}</div></div>")
            next_html = (f"<div class='next'><div class='next-label'>下一期 · {latest['period']}期（21:35开奖）</div>"
                         f"<div class='groups'>"
                         + group_html("六不出号码", group_first, "连败")
                         + group_html("三中三二中二", group_second, "连胜")
                         + "</div>"
                         + tema_html
                         + f"<div class='next-note'>预测不可能出现的6个号码 · 第1组是六不出，第2组是三中三二中二，两组都核对、都计入战绩 · 待开奖核对</div></div>")
        else:
            next_html = (f"<div class='next'><div class='next-label'>下一期 · {latest['period']}期（21:35开奖）</div>"
                         f"<div class='balls big'>{' '.join(ball(n) for n in latest['pred'])}</div>"
                         f"<div class='next-note'>预测不可能出现的6个号码 · 待开奖核对</div></div>")
    elif latest:
        next_html = (f"<div class='next'><div class='next-label'>最新已核对 · {latest['period']}期</div>"
                     f"<div class='balls big'>{' '.join(ball(n) for n in latest['pred'])}</div></div>")

    # 特码记录框（用户2026-12-17定）：现有记录框下面单独一框，最近10期
    tema_rows = ""
    for r in parse_tema_records(base, drawn):
        pred_html = " ".join(ball(n, "hit" if r["tema"] == n else "") for n in r["pred"])
        tema_html = ball(r["tema"], "hit" if r["result"] == "成功" else "") if r["tema"] is not None else "—"
        res_cls = "ok" if r["result"] == "成功" else ("bad" if r["result"] == "失败" else "wait")
        tema_rows += (f"<tr><td>{r['period']}</td><td><div class='balls-row'>{pred_html}</div></td>"
                      f"<td>{tema_html}</td><td><span class='tag {res_cls}'>{r['result']}</span></td></tr>")
    tema_card = (f"<div class='card'><h2 style='font-size:17px;margin:0 0 12px'>预测与核对记录特码（最近10期）</h2>"
                 f"<div class='table-wrap'><table><tr><th>期号</th><th>推荐12码</th><th>开出特码</th><th>结果</th></tr>"
                 f"{tema_rows or '<tr><td colspan=4>暂无特码记录</td></tr>'}</table></div></div>")

    page = f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Muse Ai澳门 · 每日《六不开玩法》</title>
<style>
body{{font-family:-apple-system,"PingFang SC","Microsoft YaHei",sans-serif;max-width:900px;margin:0 auto;padding:24px 16px;color:#222;background:#f7f7f5}}
@media(min-width:1100px){{body{{max-width:min(1400px,96vw);padding:24px 2vw}}}}
h1{{font-size:24px;margin:0 0 4px}} .sub{{color:#666;margin-bottom:20px}}
.card{{background:#fff;border:1px solid #e5e5e5;border-radius:12px;padding:16px;margin-bottom:16px}}
.stats{{display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-bottom:8px}} .stat{{min-width:0;background:#fff;border:1px solid #e5e5e5;border-radius:12px;padding:14px 12px;text-align:center}}
.stat .stat-title{{font-size:15px;font-weight:700;margin-bottom:6px}} .stat b{{display:block;font-size:26px}} .stat span{{color:#666;font-size:13px}}
.stats-total{{color:#666;font-size:13px;text-align:center;margin-bottom:16px}}
.next{{text-align:center;padding:8px 0}} .next-label{{font-size:15px;font-weight:700;margin-bottom:10px}}
.groups{{display:flex;gap:16px;flex-wrap:wrap;justify-content:center}} .group{{flex:1;min-width:260px}}
.group-label{{font-size:15px;font-weight:700;margin-bottom:4px}} .group-scheme{{color:#666;font-size:13px;margin-bottom:8px}}
.next-note{{color:#666;font-size:13px;margin-top:10px}}
.balls{{display:flex;gap:6px;flex-wrap:wrap;justify-content:center}}
.ball{{display:inline-flex;width:36px;height:36px;border-radius:50%;background:#1a73e8;color:#fff;align-items:center;justify-content:center;font-weight:700;font-size:15px}}
.ball.hit{{background:#d93025}} .big .ball{{width:48px;height:48px;font-size:19px}}
.table-wrap{{overflow-x:auto}} table{{width:100%;min-width:720px;border-collapse:collapse;background:#fff}} th,td{{border-bottom:1px solid #eee;padding:10px 8px;text-align:center;font-size:14px;white-space:nowrap;vertical-align:middle}}
th{{background:#fafafa}} .balls-row{{display:flex;flex-wrap:nowrap;justify-content:center;align-items:center;gap:4px}} td .ball{{width:26px;height:26px;font-size:12px;flex:0 0 auto}} td.hit-cell .ball{{width:30px;height:30px;font-size:13px}}
table.race{{min-width:0}} table.race th,table.race td{{white-space:normal;font-size:13px;padding:8px 6px;vertical-align:middle}} table.race td.scheme{{text-align:left;word-break:break-all}} table.race .balls-row{{flex-wrap:wrap}} table.race td .ball{{width:24px;height:24px;font-size:11px}}
.drawn-note{{text-align:center;color:#174ea6;font-size:12px;margin-top:4px}}
.tag{{padding:3px 10px;border-radius:999px;font-size:13px}} .tag.ok{{background:#e6f4ea;color:#137333}} .tag.bad{{background:#fce8e6;color:#a50e0e}} .tag.wait{{background:#fef7e0;color:#7a5a00}}
.note{{color:#666;font-size:13px;line-height:1.7}} .foot{{color:#999;font-size:12px;margin-top:16px;text-align:center}}
</style></head><body>
<h1>Muse Ai澳门 · 每日《六不开玩法》</h1>
<div class="sub">每天21:35出结果 5分钟左右刷新下一期 · 每期7个号（1–49）· 六不开的号码。</div>
<div class="stats">
<div class="stat"><b>{g1_n}</b><span>已核对期数</span></div>
<div class="stat"><b>{g1_ok}</b><span>成功期数</span></div>
<div class="stat"><b>{g1_rate}</b><span>成功率</span></div>
<div class="stat"><b>{total_periods}</b><span>预测总期数</span></div>
<div class="stat"><b>{g2_ok}/{g2_n}</b><span>第二组成功期数</span></div>
<div class="stat"><b>{g2_rate}</b><span>第二组成功率</span></div>
</div>
<div class="card">{next_html}</div>
<div class="card"><h2 style="font-size:17px;margin:0 0 12px">预测与核对记录（最近10期）</h2>
<div class="table-wrap"><table><tr><th>期号</th><th>组别</th><th>预测6码</th><th>开奖7码</th><th>命中号</th><th>结果</th></tr>
{table}</table></div></div>
{tema_card}
<div class="card"><h2 style="font-size:17px;margin:0 0 8px">神经网络算法，自我学习，自我进化，无需人工干预。</h2>
<div class="note">12种真神经网络（MLP单/双层、LSTM双版本、GRU、1D-CNN、Transformer、Autoencoder、GAN判别式、ELM、RBF、Hopfield），只用2026年历史（2026001期起）全年反推排名；整组6码一模一样的直接排除去重，每期挑连败次数最大的方案出预测，只跑一期，失败连败归零往最后排，下一期挑第2个最大连败的。网页推荐写两组：一组连续失败最大（正式预测），一组连续成功最大（三中三二中二：前6个号出现2或3个算成功，特码出现在这6个号里算失败）；从2026351期起两组都核对、都计入战绩统计，成功率分两组统计（各组成功数/已核对数），记录表每期双排。神经网络每10期滚动重训、只用开奖前数据，自我学习、自我进化。每天21:35自动核对上一期、反推排名、预测下一期并更新本页，无需人工干预。开奖是随机的，没有真正不可能的号，仅供娱乐参考，不涉及投注建议。</div></div>
<div class="foot">最后更新：{now}（北京时间）· Agent：onlyno999/macaujc-onlyno999</div>
</body></html>
"""
    Path(args.out).write_text(page, encoding="utf-8")
    print(f"写出 {args.out}：{len(rows)}期预测（共{total_groups}组），{len(checked)}组已核对，成功{len(success)}组，成功率{rate}")

if __name__ == "__main__":
    main()
