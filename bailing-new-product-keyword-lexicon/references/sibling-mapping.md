# 根表怎么喂给现有技能

本文件只说明当前 main 上两个脚本的真实列号。不要改它们的公式，也不要把多次 `get_keywords_by_asin` 合并后的表叫作多 ASIN 相关性。

两套脚本的列号不是同一张表。根表 xlsx 不能直接当其中任何一个的输入。

## 权重：`Bailing-h10-cerebro-weight-comparison`

路径：仓库根目录 `Bailing-h10-cerebro-weight-comparison/scripts/run_pipeline.py`。

每个 ASIN 一份原始 Cerebro 导出。工作表名必须是 `Table`。下标从 0 开始：

| 下标 | 字段 |
|------|------|
| 0 | 关键词 |
| 1 | 搜索量 |
| 20 | 广告排名 |
| 21 | 自然排名 |

调用参数保持技能默认，并写进说明：`formula=exponential`，`alpha=0.15`，`rank_cutoff=40`。非美国站没有单独截断口径时仍传 40，说明里写「临时套用」。

这个脚本不算竞品表现得分。不要把根表的 CPS 列塞进它。

空白排名在脚本里会变成内部哨兵再算成权重 0。那是「无排名」，不是测得的第 999 名。源数据没有排名时，说明里对应该 ASIN 写「无数据」，不要另造名次再导出一份假 Cerebro 表。

卖家精灵或其他自然排名源如果不是这张 `Table`，权重技能读不了。能复刻的自然/广告排名留在根表；权重结果写「无数据」，直到有一份符合列号的导出。不要改权重公式。

## 四维：`skills/productivity/bailing-cerebro-keyword-analysis`

路径：`skills/productivity/bailing-cerebro-keyword-analysis/scripts/run_full_analysis.py`。

它读活动工作表，不认表头文字。下标从 0 开始：

| 下标 | 脚本用途 |
|------|----------|
| 0 | 关键词 |
| 2 | ABA 转化份额 |
| 3 和 5 | 搜索量（先取 5，没有再取 3） |
| 4 | IQ |
| 10 | 广告 ASIN 数 |
| 11 | 竞品数 |
| 12 | CPR |
| 14 和 27 | 自然排名 |
| 15 | 广告排名 |
| 31 | 竞品表现得分 |

相关性阈值与统筹技能一致：≥8 高、≥6 中、≥4 弱、<4 不相关，空值为「无数据」。流量等级 S≥50,000 / A≥10,000 / B≥5,000 / C≥1,000 / 其余 D。蓝海度：≥10,000 极激烈、≥5,000 激烈、≥1,000 一般、≥500 温和、<500 蓝海。ABA 准入：空或 0 为「无数据」，>70 极激烈、>50 很高、>30 高、>15 一般，其余「友好」。

空单元格进数值列时，`safe_int` 会变成 0。竞品数 0 会被打成「蓝海」，搜索量 0 会被打成流量 D。这不是「无数据」。所以：

- 搜索量或竞品数缺失的行不要放进这个脚本，留在根表写「无数据」。
- 竞品表现得分缺失时，下标 31 留空（脚本会标「无数据」）。不要填 0，也不要用单 ASIN 导出里碰巧落在这一列的其他字段。
- 单 ASIN Cerebro 导出的下标 31 不是多 ASIN 官方 `cps`。四维的相关性列只能来自一次 `compare_asin_keywords` / `helium10__compare_asin_keywords`，或按统筹技能标明的推导分。

属性打标是该脚本里的 11 维 Cosmo 树，不是单独的 COSMO-15 模块。输出 CSV 名是 `keyword-cosmo-attribute-{ASIN}-v41.csv`。

## 品类级 COSMO：`bailing-cosmo-market-analysis`

当前 main 没有这个目录。计划路径是 `skills/productivity/bailing-cosmo-market-analysis`，它消费上一节的 `keyword-cosmo-attribute-*-v41.csv`，不负责反查，也不负责算 CPS。

目录存在就在合并词表上调用。目录不存在：说明写「品类级 COSMO 未跑」，四维 CSV 里的属性列仍然保留作参考。不要新造技能，不要把缺这个目录写成整次词库失败。
