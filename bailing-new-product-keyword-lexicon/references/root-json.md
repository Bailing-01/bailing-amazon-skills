# 根表 JSON

`scripts/render_lexicon_note.py` 只读这份本地 JSON，不访问网络，不调用 LinkFox。数字必须来自实跑结果。脚本不会补造排名或得分。

```json
{
  "marketplace": "CA",
  "main_asin": "B0SEED0001",
  "competitor_asins": ["B0COMP0002", "B0COMP0003"],
  "own_asin": "",
  "include_own_asin": false,
  "fetched_at": "2026-11-29T00:00:00Z",
  "request_kind": "compare_asin_keywords",
  "cps_source": "official",
  "truncated": false,
  "truncation_note": "",
  "rank_cutoff_note": "美国站 rank_cutoff=40",
  "channel": "Helium 10 Official",
  "rows": [
    {
      "keyword": "example keyword",
      "cps": 8.4,
      "competitive_avg": null,
      "ranking_competitors": null,
      "total_competitors": null,
      "search_volume": 12000,
      "competitor_count": 800,
      "aba": null,
      "iq": null,
      "cpr": null,
      "suggested_bid": null,
      "suggested_bid_field": "Suggested Bid",
      "ranks": {
        "B0SEED0001": {"organic": 12, "sponsored": null}
      },
      "flags": [],
      "registration_status": "已登记",
      "note": ""
    }
  ]
}
```

`competitor_asins` 不要再写入 `main_asin`。种子单独记在 `main_asin`。排名列会带上种子和竞品；本品 `own_asin` 默认不进排名列。

`request_kind` 只用这两种表示「一次多 ASIN 请求」：`compare_asin_keywords`、`helium10__compare_asin_keywords`。写成 `get_keywords_by_asin` 或留空时，说明会标明这不是多 ASIN 相关性。

`cps_source`：

- `official`：只用各行的 `cps`。缺失则该行「无数据」，即使同行带了 `competitive_avg` 也不推导。
- `derived`：只用 `competitive_avg`、`ranking_competitors`、`total_competitors` 按技能正文的推导规则计算，并标明「推导分，不是 H10 官方 CPS」。`total_competitors` ≥ 4 时加「系数未验证」。三个组件不全则「无数据」，忽略行内自带的 `cps`，避免把未复核的数字当成推导结果。
- `missing`：整列「无数据」。

`competitive_avg` 在推导时允许 JSON `null`，按规则当作空平均，S=0。键缺失、或排上个数 / 组大小缺失，则整行推导分「无数据」。平均落在 192 与 193 之间时规则没有档，脚本写「无数据」，不另设一档。

排名只收正整数。0、空、负数都写成「无数据」。本品 ASIN 默认不进排名列；只有 `include_own_asin` 为 true 才加入 `own_asin`。

`flags` 可标：合规敏感、竞品品牌、他牌品牌、类目泛词、周边品溢出。这些行的建议用途固定为市场观察，不写入标题/五点。关键词里出现正文列出的合规敏感词时，脚本会自己加上「合规敏感」，不需要事先标。
