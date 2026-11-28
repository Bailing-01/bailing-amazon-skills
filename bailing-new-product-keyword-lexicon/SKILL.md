---
name: 新品前期词库建立
description: >-
  当用户要建立新品前期词库、做品类关键词基准表，或提到用多 ASIN Cerebro/Sabre 抓相关性、再做权重对比、四维分析和 COSMO
  拆解时使用。没有 Helium 10 时，也用于指导用卖家精灵或西柚等工具按各 ASIN 自然排名复刻四维。不用于只做单 ASIN 权重对比、改广告或直接改
  Listing。
---
# 新品前期词库建立 1.0

把一组竞品 ASIN（通常 3–4 个）做成新品前期词库根表：先拿多 ASIN 相关性，再补单 ASIN 权重、四维和 COSMO。这是统筹技能，不要把单 ASIN 反查合并当成多 ASIN 相关性。

公开目录名是 `bailing-new-product-keyword-lexicon`。显示名仍是「新品前期词库建立」。

## 硬约束

- 缺数据标「无数据」，禁止编造 ASIN、排名、得分或公式。
- 不登录 Seller Central，不写领星，不改广告，不直接改 Listing。
- 不要依赖 `linkfox-report-generator` / `inject_report.py`。HTML/说明用实跑 JSON 或 CSV 本地生成。
- 合规敏感词（如生发、regrowth、anti-hair loss、抗脱、脱发、minoxidil、finasteride、DHT 药物向，以及对应语言变体）只作市场词保留，不直接写进本品标题和五点；广告拓词须先过合规审核。
- H10 建议出价若字段名是美元口径，保留原字段名，不要擅自换算成当地货币。
- 根表可继续往下登记，不是可直接粘进 Listing 或广告的终稿。

## 两种 Cerebro 输入，必须分开

1. **单 ASIN 输入/输出**：`get_keywords_by_asin`（一次只能一个 ASIN）。用途：广告权重 vs 自然权重对比（一表一 ASIN），并补各 ASIN 的自然/广告排名、IQ、CPR、ABA、建议出价、竞品数。**没有**竞品表现得分。禁止把多次单抓合并后当成多 ASIN 相关性。
2. **多 ASIN 同时输入**：`compare_asin_keywords`（Helium 10 Official）或 MyLevis 的 `helium10__compare_asin_keywords`。入参：`main_asin` + `competitor_asins`（1–10）+ `marketplace`。用途：官方 `cps`（竞品表现得分，0–10）和竞品平均自然排名。这是根表相关性列的唯一官方来源。

接口必须指定一个主/种子 ASIN，其余才是竞品，和网页 Cerebro 一致，不是组内 ASIN 均等。官方 CPS 只打竞品组的分，不包括主 ASIN；换种子，同一词的 CPS 可能变。根表必须记录站点、`main_asin`、竞品列表、抓取时间。品类研究建议选词数最多或最能代表品类的竞品作种子，并在说明里写清；不要声称这是全组均等相关分。

本品默认不进反查列，除非用户明确要求把本品当种子。MyLevis 与官方 MCP 若返回同一套字段，能通就走用户指定的通道；不要为同一查询重复扣费。

## 流水线

1. **确认站点、本品、竞品 ASIN。** 竞品通常 3–4 个。产出放到用户指定的店铺词库目录；没指定时放到对应店铺的「关键词库」下，不要放进 Downloads，不要混入 ABA情绪价值选品 目录。
2. **多 ASIN compare（根表相关性）。** 一次请求全量，注意 `limit` / `has_more` / `truncated`。保存原始 JSON。把 `cps` 映射为「竞品表现得分」，再按 `bailing-cerebro-keyword-analysis` 现成阈值分级：≥8 高、≥6 中、≥4 弱、<4 不相关。`cps` 缺失则整列「无数据」，不要估。compare 返回的是各 ASIN **自然词并集**；只有广告、没有自然排名的词不会进这张并集，可以留在单表/补表里。
3. **单 ASIN 反查（每竞品一份）。** 补各 ASIN 自然排名、广告排名、IQ、CPR、ABA、建议出价、竞品数。与 compare 按关键词小写左连。搜索量冲突时取最大值并记录。
4. **权重对比。** 调用 `bailing-h10-cerebro-weight-comparison`，默认 exponential，α=0.15，`rank_cutoff=40`（美国站口径）。非美国站若没有单独截断口径，临时套用 40，必须在产出里写明「临时套用」。
5. **四维分析。** 调用 `bailing-cerebro-keyword-analysis`。四维是：相关性等级、流量等级 S–D（S≥50,000 / A≥10,000 / B≥5,000 / C≥1,000 / 更低 D）、ABA 准入/垄断度、竞品蓝海度（竞品数：<500 蓝海；500–999 温和；1,000–4,999 一般；5,000–9,999 激烈；≥10,000 极激烈，以该技能脚本为准）。相关性必须来自多 ASIN 的竞品表现得分；缺则整列「无数据」，不要输出已验证的「主推/测试」清单，行动以观察、待确认为主。
6. **COSMO 属性拆解。** 调用 `bailing-cosmo-market-analysis` 做品类级报告；Cerebro 技能内部也会做 COSMO-15 打标，两者都保留。属性列只作参考，填充率低或明显误标签时要在说明里写明，不能直接当主战场文案。
7. **合规与人工剔词。** 标出合规敏感、竞品品牌、他牌品牌、类目泛词、周边品溢出。根表可保留作市场观察，默认建议用途不得写进标题/五点。
8. **交付。** 根表 xlsx（含登记状态列）+ 说明 md + 多 ASIN 原始数据 + 单 ASIN 原始数据 + 权重表 + 四维/COSMO 报告。说明里写数据时点、种子 ASIN、截断情况、缺字段。

## 官方 CPS 的实证推导规则（不是公布公式）

Helium 10 没有公布公式。下面规则已在多份实跑导出上 100% 复现官方 `cps`（竞品数=2 和 3），必须标为「推导规则」，不要写成「H10 官方公式」。

只用 `competitive_avg`、`ranking_competitors`、`total_competitors`：

```
S(avg) =
    10  if avg ≤ 16
     8  if avg ≤ 32
     6  if avg ≤ 64
     4  if avg ≤ 96
     2  if avg ≤ 192
     0  if avg ≥ 193 或为空

覆盖系数 = min(1.0, 1.2 × ranking_competitors / total_competitors)

CPS = S(competitive_avg) × 覆盖系数
```

`competitive_avg` 只平均**已经排上名的竞品**自然排名：不包括主/种子 ASIN，也不把没排上的填进平均值。没排上只降低覆盖系数。搜索量、IQ、广告排名、主 ASIN 自己的自然排名都不进入 CPS。

`1.2` 系数只在竞品数=2 和 3 时验证过；组大小为 4 或更大时要写「系数未验证」，不得称作官方分数。

方向上：核心是各 ASIN 在同一词下的自然排名，大家都靠前则高相关，越往后越低。不要用这些简化口径替代官方分档：最高档是竞品平均 ≤16（不是「都在前 10」）；分档按 16/32/64/96/192 切，与「第 1 页约 40 位」不对齐；「第 2/3 页大约 6 分」只在全部排上且平均 33–64 时成立。

## 无 H10 分支

- 先查卖家精灵。`keyword_asin_list` 一次可传多个 ASIN（均等，不强制主 ASIN）；`matchedAsins[].rank` / `adRank` 可复刻自然/广告排名；`searchVolume`、`products`、部分垄断指标可近似流量、蓝海、垄断。没有 H10 官方 cps、IQ、CPR 原值。
- 先做小探针看配额。若 `NO_REMAINING_QUOTA` 或剩余 0：标「无数据」，改记字段能力，不要死折，不要编排名。
- 西柚：若当前环境没有连接器，标「无连接」，不要浏览器登录硬闯。有连接后再按实际 schema 登记字段；能出各 ASIN 自然排名即可套推导规则。
- 推导相关性：用上节规则。必须标明「推导分，不是 H10 官方 CPS」。组内是否排除种子、种子是谁，必须写在表头。IQ、CPR、H10 建议出价若源没有，标「无数据」，不要用其他口径冒充。四维里能复刻的做，不能复刻的保持「无数据」。

## 与现有技能的关系

- `bailing-h10-cerebro-weight-comparison`：单 ASIN 权重，直接调用，不改公式，只补站点口径声明。仓库路径是根目录 `Bailing-h10-cerebro-weight-comparison`（目录名大小写以此为准）。
- `bailing-cerebro-keyword-analysis`：四维 + 属性打标。仓库路径是 `skills/productivity/bailing-cerebro-keyword-analysis`。输入表必须已有多 ASIN 的竞品表现得分列，或先做列映射。列号见 `references/sibling-mapping.md`。
- `bailing-cosmo-market-analysis`：品类级 COSMO 市场报告，在合并词表上调用。当前 main **没有**这个目录，也没有别的同名技能。未合并改动里的计划路径是 `skills/productivity/bailing-cosmo-market-analysis`，输入是四维技能产出的 `keyword-cosmo-attribute-*-v41.csv`。目录已经存在就调用；不存在就在说明里写「品类级 COSMO 未跑」，保留四维技能已经打上的属性列。不要新造同名技能，也不要把整次词库运行写成失败。

本仓库的四维技能实际打的是 11 维 Cosmo 属性（成分家族、痛点细分、产品形态、使用部位、目标人群、修饰/价值主张、功效、购买场景、季节事件、产地文化、通用异常），见该技能 `scripts/run_full_analysis.py`。这里没有另一套名为 COSMO-15 的模块。调用时用这 11 列，不要为了凑满 15 维去编标签。属性列仍只作参考。

## 本仓库里的本地说明

根表 xlsx、说明 Markdown 和 HTML 用本目录脚本从实跑 JSON 生成，不读取、不调用 `linkfox-report-generator` 或 `inject_report.py`：

```bash
python3 scripts/render_lexicon_note.py --input <实跑.json> --out-dir <店铺关键词库目录>
```

JSON 字段见 `references/root-json.md`。官方 `cps` 缺失时脚本不会用推导分去填官方列。推导分只在 `cps_source` 为 `derived` 且给出了 `competitive_avg`、`ranking_competitors`、`total_competitors` 时按上一节规则计算；组大小 ≥4 时标注「系数未验证」。缺了组件就写「无数据」。

权重或四维技能若还要外部报告脚本，跳过那一步，留下已经算出的 Excel、CSV、JSON。说明里只写实际生成的文件。不要因为找不到 LinkFox 而中断，也不要在交付说明里写失败或「未找到」。

## 验收

- 能指出本次是一次多 ASIN 请求，而不是多次单抓合并。
- 根表同时有官方 CPS（或明确的推导分）和各 ASIN 自然/广告排名，并记录种子 ASIN。
- 说明里写清：换种子会导致官方 CPS 变化。
- 无 H10 或配额为 0 时，不出现编造的分数。
- 合规敏感词不会被自动建议写进标题/五点。
- 不因 linkfox 脚本缺失而中断；报告仍能生成。
