# 澳门JC每日预测6码

澳门JC每日预测 Agent：每期从历史开奖记录挑出最不可能出现的6个号码，每天21:35开奖后核对上一期并自动预测下一期，命中/失败经验写回Agent自我进化，全程自动并同步GitHub。

- 数据源：https://macaujc.ddcdn.cloudns.org/ ，每天21:35开奖，每期7个号，1–49
- 方法 v1：冷号法——距上次出现间隔最长的前6名，辅以总频次、近20/50/100期频次
- 成功标准：预测的6个号一个都没出现在开出的7个号里
- 完整规则见 [SKILL.md](SKILL.md)，战绩见 [references/战绩.md](references/战绩.md)，经验见 [references/经验.md](references/经验.md)
