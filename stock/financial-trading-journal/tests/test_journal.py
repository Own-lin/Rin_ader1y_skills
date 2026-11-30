"""Exercise the on-disk journal with fictional records. Run with unittest discover."""

import re
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

SKILL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL / "scripts"))
from journal import run  # noqa: E402


def draft(event_id, kind, quantity, body, symbol="600001", side="long", asset="stock"):
    quantity_field = "" if kind == "open" else f"quantity: {quantity}\n"
    return (f"---\nid: {event_id}\nmarket: TEST\nsymbol: \"{symbol}\"\nname: 示例\nasset: {asset}\n"
            f"type: {kind}\nside: {side}\n{quantity_field}---\n{body}\n")


def analysis(reference="经验库为空"):
    return ("# 分析日志\n- 当时仓位：见该时点余额\n- 分析结论：观察触发条件\n"
            "- 下次检查：收盘复查\n- 经验与本次证据：" + reference + "\n- 补充结论：维持观察\n- 建议：收盘核查记录")


def fill(quantity, price="20.36", plan_id="20261123-010"):
    return (f"# 开仓记录｜示例\n- 开仓计划：[{plan_id}]({plan_id}-开仓计划.md)\n"
            f"- 开仓均价：{price}\n- 开仓量：{quantity}")


PLAN = """# 开仓计划｜示例
- 经验与本次证据：经验库为空
- 补充结论：无额外依据
- 建议：核实触发条件
- 计划开仓日：2026-11-23
- 开仓理由：待确认：缺少同期价格证据
- 计划价格：待确认：尚无报价
- 计划数量：100股
- 止损：待确认：缺失结构锚点
- 止盈：待确认：缺失上方阻力
- 风险评估：待确认：预算待补
- 复核结论：暂无法判定
- 重新评估条件：补齐同期的行情及计划预算"""

LESSON_REF = "[EXP-001](../../交易经验.md#exp-001)"


def close_body(learned=None):
    # Each accounting scenario supplies its own lesson below the sample narrative.
    cases = (SKILL / "references" / "test-cases.md").read_text(encoding="utf-8")
    report = re.search(r"```markdown\n(.*?)\n```", cases, re.S)[1].partition("\n### 经验提炼")[0]
    if learned is None:
        return report + "\n\n### 经验提炼\n\n本次无新增经验，尚缺同期计划。"
    rules = (SKILL / "references" / "lessons.md").read_text(encoding="utf-8")
    entry = re.search(r"```markdown\n(.*?)\n```", rules, re.S)[1]
    return report + "\n\n### 经验提炼\n\n" + entry.replace("2026-11-24", learned)


class JournalTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name)
        self.root = self.work / "交易日志"

    def record(self, *args, **kwargs):
        path = self.work / "草稿.md"
        path.write_text(draft(*args, **kwargs), encoding="utf-8")
        return run(self.root, path)

    def test_position_timeline_and_cross_symbol_learning(self):
        plan = self.record("20261123-010", "plan", 0, PLAN)
        self.assertEqual(plan["position"]["state"], "空仓")
        self.record("20261123-020", "open", None, fill("100 股"))
        partial = ("20261124-010", "close", 40, close_body("2026-11-24"))
        self.assertEqual(self.record(*partial)["position"]["long"], "60")
        self.assertEqual(self.record(*partial)["events"], 3)
        self.record("20261124-020", "analysis", 0, analysis(LESSON_REF))
        other = self.record("20261125-010", "analysis", 0, analysis(LESSON_REF), symbol="000002", side="none")
        self.assertEqual(other["position"]["state"], "空仓")
        self.assertEqual(other["referenced_lessons"], ["EXP-001"])
        self.record("20261126-010", "close", 60, close_body("2026-11-26"))
        root_page = self.root / "README.md"
        self.assertIn("持仓标的数 **0** · 跟踪标的数 **2**", root_page.read_text(encoding="utf-8"))
        stock = (self.root / "TEST-600001" / "README.md").read_text(encoding="utf-8")
        order = re.findall(r"\(logs/([^)]*)\)", stock)
        self.assertEqual(order, sorted(order, reverse=True))
        self.assertIn("| 多 | -40 | 60 | 0 |", stock)
        experience = (self.root / "交易经验.md").read_text(encoding="utf-8")
        self.assertEqual(experience.count("## EXP-001"), 1)
        self.assertEqual(experience.count("来源复盘"), 2)
        for page in self.root.rglob("*.md"):
            for url in re.findall(r"\]\(([^)]+)\)", page.read_text(encoding="utf-8")):
                self.assertTrue((page.parent / url.split("#")[0]).is_file(), url)
        root_page.write_text(root_page.read_text(encoding="utf-8") + "\n个人笔记\n", encoding="utf-8")
        before = {p: p.read_bytes() for p in self.root.rglob("*.md")}
        run(self.root, None)
        self.assertEqual(before, {p: p.read_bytes() for p in self.root.rglob("*.md")})

    def test_rejections_do_not_change_the_book(self):
        self.record("20261123-010", "plan", 0, PLAN.replace("100股", "2手"), side="short", asset="futures")
        self.record("20261123-020", "open", None, fill("2手"), side="short", asset="futures")
        self.record("20261124-010", "close", 1, close_body("2026-11-25"), side="short", asset="futures")
        self.assertEqual(self.record("20261125-010", "analysis", 0, analysis(LESSON_REF),
                                     asset="futures")["position"]["short"], "1")
        before = {p: p.read_bytes() for p in self.root.rglob("*.md")}
        for args in [
            ("20261122-010", "close", 1, close_body(), "600001", "short", "futures"),  # before opening
            ("20261124-020", "close", 2, close_body(), "600001", "short", "futures"),  # too many
            ("20261124-020", "close", 1, close_body(), "600001", "long", "futures"),   # other side
            ("20261123-020", "open", None, fill("3手"), "600001", "short", "futures"),  # conflicting retry
            ("20261122-010", "analysis", 0, analysis(LESSON_REF), "000002"),  # future experience
            ("20261125-020", "analysis", 0, analysis(LESSON_REF.replace("../../", "../")), "000002"),
            ("20261125-020", "analysis", 0, analysis("本次适用 EXP-001"), "000002"),
            ("20261125-010", "analysis", 1, analysis(), "000002"),  # analysis cannot create holdings
        ]:
            with self.subTest(args=args[:3]), self.assertRaises(ValueError):
                self.record(*args)
        self.assertEqual(before, {p: p.read_bytes() for p in self.root.rglob("*.md")})

    def test_two_fills_use_one_plan_and_only_count_each_batch_once(self):
        plan = self.record("20261123-010", "plan", 0, PLAN)
        self.assertEqual(plan["position"]["long"], "0")
        first = self.record("20261123-020", "open", None, fill("40 股", "20.36"))
        self.assertEqual(first["position"]["long"], "40")
        second = ("20261124-010", "open", None, fill("60 股", "20.50"))
        for result in (self.record(*second), self.record(*second)):
            self.assertEqual(result["position"]["long"], "100")
            self.assertEqual(result["events"], 3)
        self.assertIn("开仓均价：20.50", Path(result["path"]).read_text(encoding="utf-8"))
        self.assertEqual(run(self.root, None)["events"], 3)
        page = (Path(plan["path"]).parent.parent / "README.md").read_text(encoding="utf-8")
        self.assertIn("| 多 | +60 | 100 | 0 |", page)
        self.assertIn("| 多 | +40 | 40 | 0 |", page)

    def test_open_requires_matching_earlier_plan_and_confirmed_price_and_quantity(self):
        self.record("20261123-010", "plan", 0, PLAN)
        self.record("20261123-020", "analysis", 0, analysis())
        before = {p: p.read_bytes() for p in self.root.rglob("*.md")}
        for body in (fill("1 股", "待确认"), fill("1 股", "0"), fill("1 股", "NaN"),
                     fill("0 股"), fill("2 手"), fill("1 股", plan_id="20261123-020"),
                     fill("1 股", plan_id="20261123-999"), fill("1 股").replace("](2", "](../2")):
            with self.subTest(body=body), self.assertRaises(ValueError):
                self.record("20261123-030", "open", None, body)
        for event_id, symbol, side in (("20261123-005", "600001", "long"),
                                       ("20261123-030", "000002", "long"),
                                       ("20261123-030", "600001", "short")):
            with self.subTest(event_id=event_id, symbol=symbol, side=side), self.assertRaises(ValueError):
                self.record(event_id, "open", None, fill("1 股"), symbol, side)
        self.assertEqual(before, {p: p.read_bytes() for p in self.root.rglob("*.md")})


if __name__ == "__main__":
    unittest.main()
