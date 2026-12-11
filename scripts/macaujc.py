#!/usr/bin/env python3
"""澳门JC：拉历史、算冷号、预测6个不可能出现的号码、核对上一期。

用法：
  python3 macaujc.py fetch [--out history.txt]   # 拉取开奖页，打印最新一期
  python3 macaujc.py predict [history.txt]       # 按冷号法输出下一期预测6码
  python3 macaujc.py check <期号> <预测6码逗号分隔> [history.txt]
                                                # 核对某期：预测6码有没有出现在开出的7码里
数据格式：每行 `期号: [n1,n2,...,n7]`，号码1-49，最新一期在最前。
方法 v1 冷号法：主排序=距上次出现间隔（长到短），辅助=总频次（少到多）、近20期频次（少到多）。
"""
import re, sys, urllib.request, collections

URL = "https://macaujc.ddcdn.cloudns.org/"
ROW = re.compile(r"(\d+): \[([0-9, ]+)\]")

def fetch_text(url=URL):
    # 直接 urllib 会被 Cloudflare 403，带浏览器 UA；还不行就回退到 curl
    req = urllib.request.Request(url, headers={
        "User-Agent": "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Mobile Safari/537.36",
        "Accept": "text/plain,*/*",
    })
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.read().decode("utf-8", "replace")
    except Exception:
        import subprocess
        return subprocess.check_output(["curl", "-s", url], timeout=30).decode("utf-8", "replace")

def parse(text):
    # 用户定（2026-12-11）：只看2026年的历史，2025年的不参考
    data = []
    for pid, nums in ROW.findall(text):
        if int(pid) < 2026001:
            continue
        data.append((int(pid), [int(x) for x in nums.split(",")]))
    data.sort(reverse=True)  # 最新在前
    return data

def stats(data):
    """返回每个号码的：间隔期数（0=最新一期出现过）、总频次、近20/50/100期频次。"""
    out = {}
    for n in range(1, 50):
        gap = None
        for idx, (_, nums) in enumerate(data):
            if n in nums:
                gap = idx
                break
        if gap is None:
            gap = len(data)
        out[n] = {
            "gap": gap,
            "total": sum(n in nums for _, nums in data),
            "r20": sum(n in nums for _, nums in data[:20]),
            "r50": sum(n in nums for _, nums in data[:50]),
            "r100": sum(n in nums for _, nums in data[:100]),
            "last_period": data[gap][0] if gap < len(data) else None,
        }
    return out

def predict(data, k=6):
    s = stats(data)
    ranked = sorted(s.items(), key=lambda kv: (-kv[1]["gap"], kv[1]["total"], kv[1]["r20"]))
    return ranked[:k]

def check(data, period, predicted):
    for pid, nums in data:
        if pid == period:
            hit = [n for n in predicted if n in nums]
            return {"period": pid, "drawn": nums, "predicted": predicted,
                    "hit": hit, "success": len(hit) == 0}
    return None

def main(argv):
    cmd = argv[1] if len(argv) > 1 else "predict"
    if cmd == "fetch":
        text = fetch_text()
        data = parse(text)
        print(f"共{len(data)}期，最新 {data[0][0]}: {data[0][1]}，最旧 {data[-1][0]}")
        if len(argv) > 3 and argv[2] == "--out":
            open(argv[3], "w").write(text)
        return 0
    # predict / check 需要历史文件或直接拉取
    if len(argv) > 2 and argv[-1].endswith(".txt"):
        text = open(argv[-1]).read()
    else:
        text = fetch_text()
    data = parse(text)
    if cmd == "predict":
        nxt = data[0][0] + 1
        print(f"最新一期 {data[0][0]}: {data[0][1]}")
        print(f"下一期 {nxt} 预测不可能出现的6码（冷号法）：")
        for n, s in predict(data):
            print(f"  {n:02d}：缺{s['gap']}期，上次{s['last_period']}，{len(data)}期共{s['total']}次，近20期{s['r20']}次")
        return 0
    if cmd == "check":
        period = int(argv[2])
        predicted = [int(x) for x in argv[3].split(",")]
        r = check(data, period, predicted)
        if r is None:
            print(f"期号 {period} 尚未公布")
            return 1
        print(f"{r['period']} 开奖：{r['drawn']}")
        print(f"预测6码：{r['predicted']}")
        print("成功" if r["success"] else f"失败，命中：{r['hit']}")
        return 0
    print(__doc__)
    return 1

if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
