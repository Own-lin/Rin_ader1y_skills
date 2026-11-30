#!/usr/bin/env python3
"""Record a Markdown journal event and rebuild its position and lesson indexes."""

import argparse
from collections import defaultdict
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
import json
import os
from pathlib import Path
import re
import stat
import sys
from tempfile import NamedTemporaryFile
from typing import Optional

from review_check import validate_report


TYPES = {"plan": "开仓计划", "open": "开仓记录", "close": "平仓复盘", "analysis": "分析"}
SIDES = {"long": "多", "short": "空", "none": "—"}
UNITS = {"stock": "股", "futures": "手"}
META = {"id", "market", "symbol", "name", "asset", "type", "side"}
LESSON_FIELDS = ("经验名称", "收录日期", "适用场景", "复盘证据", "下次动作", "验证方式", "适用边界")
LESSON_ID = r"EXP-[0-9]{3,}"
BEGIN = "<!-- trading-journal:begin -->"
END = "<!-- trading-journal:end -->"


def bullets(text):
    return dict(re.findall(r"^- ([^：\n]+)：[ \t]*(\S[^\n]*)$", text, re.M))


def read_lessons(body, trade_day):
    lessons = {}
    for match in re.finditer(r"^### (EXP-[^\n]+)\n([\s\S]*?)(?=^#{1,3} |\Z)", body, re.M):
        code = match[1].strip()
        fields = bullets(match[2])
        if not re.fullmatch(LESSON_ID, code) or code in lessons:
            raise ValueError(f"经验编号无效或在同一复盘中重复：{code}")
        if not all(fields.get(key) for key in LESSON_FIELDS):
            raise ValueError(f"{code} 缺少经验字段，应包含：{'、'.join(LESSON_FIELDS)}")
        learned = date.fromisoformat(fields["收录日期"])
        if learned < trade_day:
            raise ValueError(f"{code} 收录日期早于来源平仓日")
        cited = set(re.findall(r"\[E[1-9]\d*\]", fields["复盘证据"]))
        defined = set(re.findall(r"^- (\[E[1-9]\d*\]) \S", body, re.M))
        if not cited or not cited <= defined:
            raise ValueError(f"{code} 的复盘证据应引用本日志已定义的 [E编号]")
        lessons[code] = fields
    return lessons


def lesson_references(body, kind):
    refs = set()
    for caption, link in re.findall(r"\[([^\]\n]+)\]\(([^)\n]+)\)", body):
        named = re.fullmatch(LESSON_ID, caption, re.I)
        if not named and "交易经验.md#" not in link:
            continue
        match = re.fullmatch(r"\.\./\.\./交易经验\.md#(exp-[0-9]{3,})", link)
        if not match or (named and match[1].upper() != caption.upper()):
            raise ValueError(f"经验链接的编号或相对路径不符：[{caption}]({link})")
        refs.add(match[1].upper())
    if kind in ("plan", "analysis"):
        mentioned = set(re.findall(LESSON_ID, bullets(body).get("经验与本次证据", "")))
        if mentioned - refs:
            raise ValueError(f"经验对照缺少对应链接：{sorted(mentioned - refs)}")
    return refs


@dataclass
class Event:
    meta: dict
    text: str
    day: date
    quantity: Decimal
    lessons: dict
    references: set
    plan_id: Optional[str]

    @property
    def instrument(self):
        return self.meta["market"] + "-" + self.meta["symbol"]

    @property
    def filename(self):
        return self.meta["id"] + "-" + TYPES[self.meta["type"]] + ".md"

    @property
    def path(self):
        return Path(self.instrument, "logs", self.filename)


def opening_fill(body, fields, asset):
    lines = [line for line in body.splitlines() if line.strip()]
    if (len(lines) != 4 or not lines[0].startswith("# ")
            or set(fields) != {"开仓计划", "开仓均价", "开仓量"}):
        raise ValueError("开仓记录正文应包含标题以及开仓计划链接、开仓均价和开仓量三项")
    plan = re.fullmatch(r"\[[^\]\n]+\]\((?:\./)?([0-9]{8}-[0-9]{3})-开仓计划\.md\)", fields["开仓计划"])
    if not plan:
        raise ValueError("开仓记录须链接至同一标的目录内的开仓计划")
    price = fields["开仓均价"]
    if not re.fullmatch(r"[+-]?[0-9]+(?:\.[0-9]+)?", price) or (asset == "stock" and Decimal(price) <= 0):
        raise ValueError("开仓均价须为实际成交的十进制数值，股票均价须大于零")
    quantity = re.fullmatch(r"([0-9]+(?:\.[0-9]+)?)\s*" + UNITS[asset], fields["开仓量"])
    if not quantity:
        raise ValueError(f"开仓量须使用本次成交数量及单位“{UNITS[asset]}”")
    return plan[1], quantity[1]


def parse_event(text):
    if "{{" in text or "}}" in text:
        raise ValueError("草稿含未替换的模板字段")
    header = re.fullmatch(r"---\n(.*?)\n---\n(.+)", text, re.S)
    if not header:
        raise ValueError("缺少日志元数据或正文")
    meta = {}
    for line in header[1].splitlines():
        key, sep, value = line.partition(":")
        if not sep or key in meta or not value.strip():
            raise ValueError(f"无效或重复的元数据行：{line}")
        value = value.strip()
        if value.startswith('"'):
            value = json.loads(value)
            if not isinstance(value, str) or not value.strip() or any(c in value for c in "\r\n\t"):
                raise ValueError(f"{key} 需要单行文本")
        meta[key] = value
    expected = META if meta.get("type") == "open" else META | {"quantity"}
    if set(meta) != expected:
        raise ValueError(f"元数据字段不符：{sorted(set(meta) ^ expected)}")
    event_id = meta["id"]
    if not re.fullmatch(r"[0-9]{8}-[0-9]{3}", event_id):
        raise ValueError("id 须为 YYYYMMDD-NNN")
    day = datetime.strptime(event_id[:8], "%Y%m%d").date()
    if not re.fullmatch(r"[A-Z0-9]+", meta["market"]) or not re.fullmatch(
        r"[A-Z0-9](?:[A-Z0-9._-]*[A-Z0-9])?", meta["symbol"]
    ):
        raise ValueError("market 和 symbol 应使用规范的大写市场和代码")
    kind, side, asset = meta["type"], meta["side"], meta["asset"]
    if kind not in TYPES or asset not in UNITS or side not in SIDES or (kind != "analysis" and side == "none"):
        raise ValueError("检查 type、asset 和 side 的组合")
    body = header[2]
    fields = bullets(body)
    plan_id = None
    if kind == "open":
        plan_id, quantity = opening_fill(body, fields, asset)
    else:
        quantity = meta["quantity"]
    if not re.fullmatch(r"[0-9]+(?:\.[0-9]+)?", quantity):
        raise ValueError("quantity 应为非负十进制数量")
    qty = Decimal(quantity)
    if (kind in ("close", "open")) != (qty > 0) or (asset == "futures" and qty != qty.to_integral_value()):
        raise ValueError("成交数量须为正数，计划和分析填零，期货使用整手")
    if kind == "close":
        errors = validate_report(body)
        if errors:
            raise ValueError("平仓复盘：" + " / ".join(errors))
    elif kind in ("plan", "analysis"):
        if not all(fields.get(k) for k in ("经验与本次证据", "补充结论", "建议")):
            raise ValueError("开仓计划和分析日志须完成经验对照、补充结论和建议")
        if kind == "analysis" and not all(fields.get(k) for k in ("当时仓位", "分析结论", "下次检查")):
            raise ValueError("分析日志须交代当时仓位、分析结论和下次检查")
        if kind == "plan":
            required = ("开仓理由", "计划价格", "计划数量", "止损", "止盈", "风险评估")
            if not all(fields.get(key) for key in required):
                raise ValueError("开仓计划须填写理由、计划价量、止损、止盈和风险评估，缺项注明原因")
            planned = fields["计划数量"]
            if not planned.startswith("待确认："):
                amount = re.fullmatch(r"([0-9]+(?:\.[0-9]+)?)\s*" + UNITS[asset], planned)
                if not amount or Decimal(amount[1]) <= 0 or (asset == "futures" and Decimal(amount[1]) % 1):
                    raise ValueError("计划数量须为正数加对应单位，期货填整手；未知时注明待确认原因")
            verdict = fields.get("复核结论")
            if verdict not in ("有条件具备", "不具备", "暂无法判定"):
                raise ValueError("检查计划的复核结论")
            if verdict == "有条件具备" and any(fields[k].startswith("待确认") for k in required):
                raise ValueError("关键前提仍待确认，不能记录为有条件具备")
    lessons = read_lessons(body, day)
    if lessons and kind != "close":
        raise ValueError("经验条目只能来自平仓复盘")
    return Event(meta, text, day, qty, lessons, lesson_references(body, kind), plan_id)


def status(balances):
    long, short = balances["long"], balances["short"]
    if long and short:
        return "双向持仓"
    if long:
        return "持多"
    if short:
        return "持空"
    return "空仓"


def fmt(quantity):
    return format(quantity, "f")


def label(event):
    name = re.sub(r"([\\|\[\]])", r"\\\1", event.meta["name"])
    return event.instrument + " " + name


def projections(events):
    groups = defaultdict(list)
    lessons = defaultdict(list)
    for event in sorted(events, key=lambda e: e.meta["id"]):
        groups[event.instrument].append(event)
        for code, fields in event.lessons.items():
            if lessons[code] and lessons[code][0][1]["经验名称"] != fields["经验名称"]:
                raise ValueError(f"{code} 已有不同名称，请核对是否为同一经验")
            lessons[code].append((event, fields))
    for event in events:
        for code in event.references:
            if not any(date.fromisoformat(f["收录日期"]) <= event.day
                       and (source.instrument != event.instrument or source.meta["id"] <= event.meta["id"])
                       for source, f in lessons.get(code, [])):
                raise ValueError(f"{event.meta['id']} 引用的经验 {code} 在该交易日尚未收录")

    pages, summaries = {}, {}
    root_rows = []
    for instrument, history in sorted(groups.items()):
        last = history[-1]
        unit = UNITS[last.meta["asset"]]
        balances = {"long": Decimal(0), "short": Decimal(0)}
        plan_sides = {}
        rows = []
        for event in history:
            if event.meta["asset"] != last.meta["asset"]:
                raise ValueError(f"{instrument} 混用了不同资产单位")
            kind, side = event.meta["type"], event.meta["side"]
            if kind == "plan":
                plan_sides[event.meta["id"]] = side
            elif kind == "open" and plan_sides.get(event.plan_id) != side:
                raise ValueError(f"{instrument} {event.meta['id']} 未找到在本次成交之前登记的同方向计划 {event.plan_id}")
            change = -event.quantity if kind == "close" else event.quantity
            if change:
                balances[side] += change
                if balances[side] < 0:
                    raise ValueError(f"{instrument} {event.meta['id']} 平仓数量超过当时{SIDES[side]}仓")
            delta = "+" + fmt(change) if change > 0 else fmt(change)
            rows.append(f"| {event.day} / {event.meta['id'][-3:]} | [{TYPES[kind]}](logs/{event.filename}) "
                        f"| {SIDES[side]} | {delta} | {fmt(balances['long'])} | {fmt(balances['short'])} |")
        state = status(balances)
        long, short = fmt(balances["long"]), fmt(balances["short"])
        summaries[instrument] = dict(state=state, long=long, short=short, unit=unit)
        pages[Path(instrument, "README.md")] = "\n".join([
            f"# {label(last)}", "", f"**{state}｜多仓 {long} {unit}｜空仓 {short} {unit}**", "",
            "[全部标的](../README.md) · [交易经验](../交易经验.md)", "",
            "| 交易日 / 序号 | 日志 | 方向 | 实际变动 | 事件后多仓 | 事件后空仓 |",
            "|---|---|---|---:|---:|---:|", *reversed(rows)])
        root_rows.append(f"| [{label(last)}]({instrument}/README.md) | {state} | {long} | {short} | {unit} "
                         f"| [{last.day} {TYPES[last.meta['type']]}]({last.path.as_posix()}) |")
    held = sum(s["state"] != "空仓" for s in summaries.values())
    pages[Path("README.md")] = "\n".join([
        "# 交易日志", "", f"持仓标的数 **{held}** · 跟踪标的数 **{len(groups)}** · [交易经验](交易经验.md)", "",
        "| 标的 | 仓位 | 多仓 | 空仓 | 单位 | 最近日志 |", "|---|---|---:|---:|---|---|", *root_rows])
    lines = ["# 交易经验", "", "[返回仓位总览](README.md)"]
    if not lessons:
        lines += ["", "尚无已收录的交易经验。"]
    for code, sources in sorted(lessons.items()):
        lines += ["", "## " + code, "", "**" + sources[0][1]["经验名称"] + "**"]
        for event, fields in sorted(sources, key=lambda s: (s[1]["收录日期"], s[0].meta["id"]), reverse=True):
            lines += ["", f"收录于 {fields['收录日期']} · [来源复盘 {label(event)} / {event.meta['id']}]"
                       f"({event.path.as_posix()}#{code.lower()})", ""]
            lines += [f"- {key}：{fields[key]}" for key in LESSON_FIELDS[2:]]
    pages[Path("交易经验.md")] = "\n".join(lines)
    return pages, summaries


def managed_content(path, section):
    new = f"{BEGIN}\n{section}\n{END}"
    if not path.exists():
        return new + "\n"
    old = path.read_bytes().decode("utf-8")
    if old.count(BEGIN) != 1 or old.count(END) != 1 or old.index(BEGIN) > old.index(END):
        raise ValueError(f"已有文件缺少完整自动区段，未覆盖：{path}")
    start, end = old.index(BEGIN), old.index(END) + len(END)
    if "\r\n" in old[start:end]:
        new = new.replace("\n", "\r\n")
    return old[:start] + new + old[end:]


def publish(path, content):
    encoded = content.encode("utf-8")
    if path.exists() and path.read_bytes() == encoded:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        tmp_path = Path(tmp.name)
    try:
        tmp_path.write_bytes(encoded)
        os.replace(tmp_path, path)
        if path.read_bytes() != encoded:
            raise OSError(f"文件回读失败：{path}")
    finally:
        tmp_path.unlink(missing_ok=True)


def book_path(root, relative):
    path = root
    for part in relative.parts:
        path = path / part
        try:
            info = path.lstat()
        except FileNotFoundError:
            break
        if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise ValueError(f"账本路径包含链接：{path}")
    return root / relative


@contextmanager
def exclusive(root):
    root.mkdir(parents=True, exist_ok=True)
    lock = root / ".journal-writing"
    try:
        lock.mkdir()
    except FileExistsError:
        raise ValueError(f"账本正在写入。若上次异常退出，确认没有写入进程后移除空锁目录：{lock}")
    try:
        yield
    finally:
        lock.rmdir()


def run(root, draft):
    with exclusive(root):
        records = {}
        for path in sorted(root.glob("*/logs/*.md")):
            book_path(root, path.relative_to(root))
            event = parse_event(path.read_text(encoding="utf-8-sig"))
            if path.relative_to(root) != event.path:
                raise ValueError(f"日志路径与元数据不符：{path}")
            key = (event.instrument, event.meta["id"])
            if key in records:
                raise ValueError(f"同一标的事件编号重复：{key}")
            records[key] = event
        result = {}
        if draft:
            event = parse_event(draft.read_text(encoding="utf-8-sig"))
            key = (event.instrument, event.meta["id"])
            if key in records and records[key].text != event.text:
                raise ValueError(f"同一编号已有不同内容：{key}")
            records[key] = event
            log_path = book_path(root, event.path)
            result.update(path=str(log_path), lessons=sorted(event.lessons), referenced_lessons=sorted(event.references))
        pages, summaries = projections(records.values())
        pending = {}
        for relative, body in pages.items():
            path = book_path(root, relative)
            pending[path] = managed_content(path, body)
        if draft:
            publish(log_path, event.text)
            result["position"] = summaries[event.instrument]
        for path, content in pending.items():
            publish(path, content)
        return dict(status="verified", events=len(records), **result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="action", required=True)
    for action in ("record", "rebuild"):
        sub = subs.add_parser(action)
        sub.add_argument("--root", type=Path, required=True)
        if action == "record":
            sub.add_argument("draft", type=Path)
    args = parser.parse_args()
    try:
        result = run(args.root.resolve(), getattr(args, "draft", None))
    except (ValueError, OSError) as err:
        print(json.dumps({"status": "blocked", "error": str(err)}, ensure_ascii=True), file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
