# 新品前期词库建立

> **作者**：[bailing](https://github.com/Bailing-01) ｜ 公众号「Bailing跨境」
>
> 亚马逊官方讲师 · 第三方卖家 10 年 · 前 10 亿级卖家运营经理 · 美国 PMP 项目认证
>
> 开发过多款亚马逊相关课程，目前致力于用 AI 把亚马逊的所有工作流全部自动化。

## 这个 Skill 做什么

用一组竞品 ASIN（通常 3–4 个）做新品前期词库根表。先取一次多 ASIN 的竞品表现得分，再补各 ASIN 的权重、四维和属性。

这不是单 ASIN 权重对比。多次 `get_keywords_by_asin` 合并起来，不能当成多 ASIN 相关性。

目录名是 `bailing-new-product-keyword-lexicon`。显示名是「新品前期词库建立」。正文规则与已安装的 1.0 一致。

## 放在仓库根目录

根目录是本仓库已发布技能的常用位置，权重技能 `Bailing-h10-cerebro-weight-comparison` 也在根目录。`skills/productivity/` 目前只有四维技能 `bailing-cerebro-keyword-analysis`。品类级 `bailing-cosmo-market-analysis` 不在当前 main 上。统筹技能放在根目录，避免把它写成某一个子技能的实现。

## 怎么用

触发词：新品前期词库、品类关键词基准表、多 ASIN Cerebro / Sabre 相关性，以及没有 Helium 10 时用卖家精灵或西柚复刻四维。完整规则见 `SKILL.md`。

本地说明和根表（不调用 LinkFox）：

```bash
python3 bailing-new-product-keyword-lexicon/scripts/render_lexicon_note.py \
  --input <实跑.json> \
  --out-dir <店铺关键词库目录>
```

```bash
git clone https://github.com/Bailing-01/bailing-amazon-skills.git
# Claude Code；Codex / Hermes 等换成对应的 skills 目录
cp -r bailing-amazon-skills/bailing-new-product-keyword-lexicon ~/.claude/skills/
```

---

## 关于作者

我是 bailing：亚马逊官方讲师，第三方卖家 10 年，前 10 亿级卖家运营经理，美国 PMP 项目认证，开发过多款亚马逊相关课程。目前致力于用 AI 把亚马逊的所有工作流全部自动化。

GitHub 放能直接用的 Skill，更多实战复盘先发公众号「Bailing跨境」；也可以直接加我微信，备注「GitHub」。

<table>
  <tr>
    <td align="center" width="50%">
      <strong>公众号｜Bailing跨境</strong><br><br>
      亚马逊实战复盘、踩坑与 AI 提效<br><br>
      <img src="../assets/oa-qr.jpg" width="200" alt="微信公众号 Bailing跨境 二维码">
    </td>
    <td align="center" width="50%">
      <strong>个人微信｜bailing</strong><br><br>
      同行交流、合作、Skill 共建<br><br>
      <img src="../assets/wechat-qr.jpg" width="200" alt="bailing 个人微信二维码">
    </td>
  </tr>
</table>
