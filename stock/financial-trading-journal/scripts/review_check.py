#!/usr/bin/env python3
"""Optional standard-library arithmetic and Markdown structure checks; no I/O except stdin/stdout."""
import argparse
import json
import re
import sys
from decimal import Decimal, InvalidOperation, localcontext

HEADINGS = ("结果与主因", "关键原因与证据", "交易事实与损益", "后续改进", "证据与待核实")
LEVELS = ("证据支持", "合理推断", "无法判断")
EVIDENCE = r"\[E[1-9][0-9]*\]"
ROW = re.compile(r"^- ([^｜]+)｜([^｜]+)｜([^｜]+)｜(\S.*)$")


def fields(obj, required, optional=()):
    if not isinstance(obj, dict) or not set(required) <= obj.keys() or not obj.keys() <= (set(required) | set(optional)):
        raise ValueError("Missing or unexpected JSON fields")


def value(x, field):
    if isinstance(x, bool) or not isinstance(x, (str, int, Decimal)):
        raise ValueError(f"{field} must be a decimal string or JSON number")
    d = Decimal(x)
    if not d.is_finite() or len(d.as_tuple().digits) > 24 or abs(d.as_tuple().exponent) > 12:
        raise ValueError(f"{field} is not a supported finite decimal")
    return d


def optional(obj, field):
    x = obj.get(field)
    return None if x is None else value(x, field)


def amount(d):
    return None if d is None else format(d if d else Decimal(0), "f")


def calculate(doc):
    fields(doc, ("asset", "side", "currency", "matched_fills"), ("fees", "other_net_cashflows", "initial_risk"))
    if doc["asset"] not in ("stock", "futures") or doc["side"] not in ("long", "short"):
        raise ValueError("Use stock/futures and long/short; split distinct trades first")
    if not isinstance(doc["currency"], str) or not re.fullmatch(r"[A-Z]{3}", doc["currency"]):
        raise ValueError("Specify a three-letter currency code")
    rows = doc["matched_fills"]
    if not isinstance(rows, list) or not 1 <= len(rows) <= 10000:
        raise ValueError("Provide 1–10000 verified matched fills only")
    gross = Decimal(0)
    expected_multiplier = None
    with localcontext() as ctx:
        ctx.prec = 100
        for row in rows:
            fields(row, ("open", "close", "quantity"), ("multiplier",))
            op, cl, qty = (value(row[k], k) for k in ("open", "close", "quantity"))
            if qty <= 0:
                raise ValueError("Quantity must be positive")
            if doc["asset"] == "stock":
                mult = value(row.get("multiplier", 1), "multiplier")
                if mult != 1 or min(op, cl) <= 0:
                    raise ValueError("Stock requires per-share prices above zero and multiplier 1")
            else:
                mult = value(row.get("multiplier"), "multiplier")
                if qty != qty.to_integral_value() or mult <= 0:
                    raise ValueError("Futures require whole contracts and a confirmed positive multiplier")
            if expected_multiplier is not None and mult != expected_multiplier:
                raise ValueError("Multipliers must match; split different contract specs")
            expected_multiplier = mult
            gross += (cl - op) * qty * mult * (1 if doc["side"] == "long" else -1)
        fees, cash, risk = (optional(doc, k) for k in ("fees", "other_net_cashflows", "initial_risk"))
        if (fees is not None and fees < 0) or (risk is not None and risk <= 0):
            raise ValueError("Fees must be nonnegative; supplied initial risk must be positive")
        net = None if fees is None or cash is None else gross - fees + cash
        r = None if net is None or risk is None else (net / risk).quantize(Decimal("0.0001"))
    return {"currency": doc["currency"], "gross": amount(gross), "net": amount(net), "r_multiple": amount(r)}


def validate_report(text):
    errors = []
    matches = list(re.finditer(r"^## ([^\n]+)$", text, re.M))
    if tuple(m[1].strip() for m in matches) != HEADINGS:
        return ["二级标题和顺序请对照 assets/close.md"]
    if not re.search(r"^# 平仓复盘｜[^\n]+｜(?:正式复盘|初步复盘)\s*$", text, re.M):
        errors.append("Missing report title or review status")
    sections = [text[m.end():matches[i + 1].start() if i + 1 < len(matches) else len(text)].strip()
                for i, m in enumerate(matches)]
    for title, body in zip(HEADINGS, sections):
        if not body:
            errors.append(f"Empty section: {title}")
    definitions = re.findall(r"^- (" + EVIDENCE + r")\s+\S", sections[-1], re.M)
    if len(set(definitions)) != len(definitions):
        errors.append("Duplicate evidence definitions")
    used = set(re.findall(EVIDENCE, "\n".join(sections[:-1])))
    for item in sorted(used - set(definitions)):
        errors.append(f"Undefined evidence: {item}")
    lines = [line for line in sections[1].splitlines() if line.startswith("- ")]
    rows = [ROW.fullmatch(line) for line in lines]
    if not rows or any(m is None for m in rows):
        errors.append("关键原因与证据至少需要一项：因素｜证据等级｜证据引用或无｜影响或尚缺的材料")
    else:
        for row in rows:
            level, refs = row[2].strip(), row[3].strip()
            if level not in LEVELS:
                errors.append(f"Invalid evidence level: {row[1]}")
            elif refs == "无":
                if level in LEVELS[:2]:
                    errors.append(f"Evidence required for supported or inferred claim: {row[1]}")
            elif not re.fullmatch(EVIDENCE + r"(?:、" + EVIDENCE + r")*", refs):
                errors.append(f"Invalid evidence references: {row[1]}")
    if not re.search(r"^- 待核实[：:]\s*\S", sections[-1], re.M):
        errors.append("Missing explicit outstanding-evidence line")
    improvements = re.findall(r"^- \S", sections[3], re.M)
    if not 1 <= len(improvements) <= 3:
        errors.append("Expected 1–3 improvement items")
    return errors


def self_check():
    count = 0

    def expect(condition, label):
        nonlocal count
        if not condition:
            raise ValueError(f"Self-check failed: {label}")
        count += 1

    stock = dict(asset="stock", side="long", currency="CNY", matched_fills=[dict(open="22.00", close="24.00", quantity=100)], fees=5, other_net_cashflows=0, initial_risk=100)
    fut = dict(asset="futures", side="short", currency="CNY", matched_fills=[dict(open=5100, close=5120, quantity=2, multiplier=10)], fees=12, other_net_cashflows=0, initial_risk=300)
    s, f = calculate(stock), calculate(fut)
    expect((Decimal(s["gross"]), Decimal(s["net"]), Decimal(s["r_multiple"])) == (200, 195, Decimal("1.95")), "stock long profit")
    expect((Decimal(f["gross"]), Decimal(f["net"]), Decimal(f["r_multiple"])) == (-400, -412, Decimal("-1.3733")), "futures short loss")
    partial = dict(stock, matched_fills=[dict(open=20, close=24, quantity=200)], fees=None)
    out = calculate(partial)
    expect(Decimal(out["gross"]) == 800 and out["net"] is None and out["r_multiple"] is None, "closed part only, no invented fees")
    multi = dict(stock, matched_fills=[dict(open=20, close=21, quantity=10), dict(open=25, close=24, quantity=10)], fees=0)
    expect(Decimal(calculate(multi)["net"]) == 0, "explicit matched fills and known zero")
    expect(calculate(dict(stock, other_net_cashflows=None))["net"] is None, "unknown cashflows")
    expect(calculate(dict(stock, initial_risk=None))["r_multiple"] is None, "unknown initial risk")
    for bad, label in ((dict(fut, matched_fills=[dict(open=10, close=12, quantity=1)]), "missing multiplier"),
                       (dict(stock, fees="NaN"), "non-finite number"), (dict(stock, initial_risk=0), "invalid risk")):
        try:
            calculate(bad)
        except (InvalidOperation, ValueError):
            expect(True, label)
        else:
            expect(False, label)
    fixture = "# 平仓复盘｜示例｜初步复盘\n" + "\n".join(f"## {k}\n{v}" for k, v in zip(HEADINGS, (
        "用户自报亏损，离场原因未知 [E1]", "- 离场触发条件｜无法判断｜无｜缺少触发记录", "只确认已经离场 [E1]",
        "- 记录触发、报单和成交时间并核查", "- [E1] 用户自述\n- 待核实：原计划")))
    expect(not validate_report(fixture), "valid preliminary report")
    expect(bool(validate_report(fixture.replace("[E1] 用户自述", "[E2] 用户自述"))), "undefined evidence rejected")
    expect(bool(validate_report(fixture.replace("无法判断｜无", "证据支持｜无"))), "unsupported causal claim rejected")
    expect(bool(validate_report(fixture.replace("无法判断｜无", "合理推断｜无"))), "inference still needs a source")
    second_factor = "- 成交费用｜证据支持｜[E1]｜费用减少净收益"
    expect(not validate_report(fixture.replace("## 交易事实与损益", second_factor + "\n\n## 交易事实与损益")), "variable number of relevant factors")
    expect(bool(validate_report(fixture.replace("## 关键原因与证据", "## 其他"))), "incorrect heading rejected")
    print(f"{count} self-checks passed")


def main():
    p = argparse.ArgumentParser(description=__doc__, epilog=(
        'Calc JSON: {"asset":"futures","side":"short","currency":"CNY",'
        '"matched_fills":[{"open":"5100","close":"5120","quantity":2,"multiplier":"10"}],'
        '"fees":"12","other_net_cashflows":"0","initial_risk":"300"}. '
        'Single linear instrument, one direction, one currency. For stocks use actual shares. '
        'Use 0 only for confirmed zero fees/cashflows; omit or use null for unknown. '
        'Initial risk must be ex-ante and apply to the same closed exposure.'))
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true", help="run tests on synthetic data")
    mode.add_argument("--calc", action="store_true", help="read verified matched fills JSON from UTF-8 stdin")
    mode.add_argument("--validate", action="store_true", help="read report Markdown from UTF-8 stdin")
    args = p.parse_args()
    try:
        if args.check:
            self_check()
        else:
            text = sys.stdin.buffer.read(2_000_001).decode("utf-8-sig")
            if len(text.encode("utf-8")) > 2_000_000:
                raise ValueError("Input exceeds 2 MB")
            if args.calc:
                print(json.dumps(calculate(json.loads(text, parse_float=Decimal)), ensure_ascii=True))
            else:
                errors = validate_report(text.replace("\r\n", "\n"))
                print(json.dumps({"valid": not errors, "errors": errors}, ensure_ascii=True))
                return int(bool(errors))
    except (ValueError, InvalidOperation, OverflowError, RecursionError) as exc:
        print(json.dumps({"error": str(exc)}, ensure_ascii=True), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
