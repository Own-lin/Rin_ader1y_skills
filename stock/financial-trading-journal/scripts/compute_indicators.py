#!/usr/bin/env python3
"""Validate normalized OHLCV and calculate evidence for pretrade entry review."""

import argparse
import json
import math
import statistics
import sys
from datetime import datetime
from pathlib import Path

PERIODS = ("60m", "120m", "4h", "1d")
PRICE_FIELDS = ("open", "high", "low", "close")
MIN_BARS = 23
WARMUP_BARS = 60
EPS = 1e-12


def text(value):
    return isinstance(value, str) and bool(value.strip())


def timestamp(value):
    if not text(value):
        raise ValueError("expected an ISO 8601 timestamp with offset")
    value = value[:-1] + "+00:00" if value.endswith("Z") else value
    result = datetime.fromisoformat(value)
    if result.utcoffset() is None:
        raise ValueError("timestamp lacks UTC offset")
    return result


def number(value):
    # Reject booleans, numeric strings and non-finite values at the input boundary.
    if type(value) not in (int, float):
        return False
    try:
        return math.isfinite(value)
    except OverflowError:
        return False


def issue(field, code, detail, severity="error"):
    return dict(field=field, code=code, detail=detail, severity=severity)


def boll_window(closes):
    mid = statistics.fmean(closes)
    spread = 2 * statistics.pstdev(closes)
    return dict(upper=mid + spread, mid=mid, lower=mid - spread,
                bandwidth=None if abs(mid) <= EPS else 2 * spread / abs(mid))


def comp(a, b):
    if math.isclose(a, b, rel_tol=EPS, abs_tol=EPS):
        return 0
    return 1 if a > b else -1


def bollinger(bars):
    closes = [bar["close"] for bar in bars[-23:]]
    windows = [boll_window(closes[i:i + 20]) for i in range(4)]
    previous, latest = windows[-2:]
    close = closes[-1]
    upper, mid, lower = (latest[key] for key in ("upper", "mid", "lower"))
    if comp(upper, lower) == 0:
        position = "coincident_bands"
    else:
        to_upper, to_mid, to_lower = (comp(close, level) for level in (upper, mid, lower))
        position = ("above_upper" if to_upper > 0 else "at_upper" if to_upper == 0 else
                    "mid_to_upper" if to_mid > 0 else "at_mid" if to_mid == 0 else
                    "lower_to_mid" if to_lower > 0 else "at_lower" if to_lower == 0 else
                    "below_lower")
    direction = comp(mid, previous["mid"])
    history = [window["bandwidth"] for window in windows[:-1]]
    baseline = None if None in history else statistics.fmean(history)
    change = None if (baseline is None or baseline <= EPS or latest["bandwidth"] is None) else latest["bandwidth"] / baseline - 1
    channel = ("unavailable" if change is None else "expanding" if comp(change, 0.05) >= 0 else
               "contracting" if comp(change, -0.05) <= 0 else "stable")
    return dict(**latest, close=close, price_position=position, prior_mid=previous["mid"],
                mid_direction={-1: "down", 0: "flat", 1: "up"}[direction],
                reference_bandwidth=baseline, bandwidth_change=change, channel=channel)


def kdj(bars):
    k = d = 50.0
    recent_cross = None
    for end in range(8, len(bars)):
        previous_k, previous_d = k, d
        window = bars[end - 8:end + 1]
        high = max(bar["high"] for bar in window)
        low = min(bar["low"] for bar in window)
        flat = high == low
        if not flat:
            rsv = 100 * ((window[-1]["close"] - low) / (high - low))
            k = (2 * k + rsv) / 3
            d = (2 * d + k) / 3
        prev_side, side = comp(previous_k, previous_d), comp(k, d)
        cross = ("none" if flat else "golden" if prev_side <= 0 and side > 0 else
                 "death" if prev_side >= 0 and side < 0 else "none")
        bars_ago = len(bars) - end - 1
        if bars_ago < 5 and cross != "none":
            recent_cross = dict(type=cross, bar_close=bars[end]["end"], bars_ago=bars_ago)
    extreme = ("overbought" if k >= 80 and d >= 80 else "oversold" if k <= 20 and d <= 20 else
               "one_line_extreme" if max(k, d) >= 80 or min(k, d) <= 20 else "neutral")
    return dict(k=k, d=d, j=3 * k - 2 * d, prior_k=previous_k, prior_d=previous_d,
                cross=cross, relation={-1: "k_below_d", 0: "equal", 1: "k_above_d"}[side],
                extreme=extreme, flat_range=flat, recent_cross=recent_cross)


def volume_price(bars, block):
    last = bars[-1]
    bucket = last.get("volume_bucket")
    if text(bucket):
        comparable = [bar for bar in bars[:-1] if bar.get("volume_bucket") == bucket]
        comparison = "same_bucket"
    elif block.get("volume_comparable") is True:
        comparable = bars[:-1]
        comparison = "verified_all_bars"
    else:
        comparable = []
        comparison = "unverified"
    reference = comparable[-20:]
    base = statistics.fmean(bar["volume"] for bar in reference) if len(reference) == 20 else None
    zero_in_reference = any(bar["volume"] == 0 for bar in reference)
    ratio = (last["volume"] / base if base is not None and base > 0 else None)
    flag = ("unavailable" if ratio is None or last["volume"] == 0 or zero_in_reference else
            "high" if comp(ratio, 1.5) >= 0 else "low" if comp(ratio, 0.7) <= 0 else "normal")
    return dict(latest_volume=last["volume"], comparison=comparison, bucket=bucket if text(bucket) else None,
                reference_count=len(reference), reference_mean=base, zero_in_reference=zero_in_reference,
                volume_ratio=ratio, volume_state=flag, last_close_change=last["close"] - bars[-2]["close"],
                five_bar_close_change=last["close"] - bars[-6]["close"])


def evaluate_period(block, market, cutoff):
    result = dict(status="unavailable", source=None, latest_bar_close=None, price_basis=None,
                  session_rule=None, volume_unit=None, eligible_bars=0, excluded_bars=0,
                  bollinger=None, kdj=None, volume_price=None, price_structure=None, issues=[])
    issues = result["issues"]
    if not isinstance(block, dict):
        issues.append(issue("period", "missing", "Supply a distinct period block; do not substitute another timeframe."))
        return result
    for field in ("source", "price_basis", "session_rule", "volume_unit"):
        if text(block.get(field)):
            result[field] = block[field]
        else:
            issues.append(issue(field, "missing", "Supply and verify the data definition."))
    if block.get("coverage_verified") is not True:
        issues.append(issue("coverage_verified", "unverified", "Verify the calendar, session segmentation and coverage."))
    try:
        expected = timestamp(block.get("expected_latest_close"))
        if expected > cutoff:
            issues.append(issue("expected_latest_close", "after_as_of", "Verify the latest expected close at the assessment time."))
    except (TypeError, ValueError, OverflowError):
        expected = None
        issues.append(issue("expected_latest_close", "missing_or_invalid", "Supply the latest expected close with UTC offset."))
    raw = block.get("bars")
    if not isinstance(raw, list):
        issues.append(issue("bars", "missing_or_invalid", "Supply an array of closed OHLCV bars or use the snapshot workflow."))
        return result
    bars = []
    previous = latest = None
    invalid_bar = False
    nonpositive = False
    for i, bar in enumerate(raw):
        field = f"bars[{i}]"
        try:
            end = timestamp(bar.get("end") if isinstance(bar, dict) else None)
        except (TypeError, ValueError, OverflowError):
            issues.append(issue(field + ".end", "invalid_time", "Provide a parseable close timestamp with explicit UTC offset."))
            invalid_bar = True
            continue
        if end > cutoff or bar.get("closed") is False:
            result["excluded_bars"] += 1
            continue
        if bar.get("closed") is not True:
            issues.append(issue(field + ".closed", "unverified_close", "Confirm that this bar is closed."))
            invalid_bar = True
            continue
        if previous is not None and end <= previous:
            issues.append(issue(field + ".end", "duplicate_or_unsorted", "Resolve duplicates or chronology without silently dropping rows."))
            invalid_bar = True
        previous = end
        o, h, l, c, v = (bar.get(key) for key in (*PRICE_FIELDS, "volume"))
        if not all(number(x) for x in (o, h, l, c, v)):
            issues.append(issue(field, "invalid_numeric", "Use finite numeric OHLCV fields; do not impute missing values."))
            invalid_bar = True
            continue
        if not l <= min(o, c) <= max(o, c) <= h or v < 0 or (market == "stock" and l <= 0):
            issues.append(issue(field, "invalid_ohlcv", "Check OHLC ordering, nonnegative volume and positive stock prices."))
            invalid_bar = True
            continue
        if market == "futures" and l <= 0:
            nonpositive = True
        if latest is None or end > latest:
            latest = end
            result["latest_bar_close"] = bar["end"]
        bars.append(bar)
    result["eligible_bars"] = len(bars)
    if result["excluded_bars"]:
        issues.append(issue("bars", "excluded_incomplete_or_future", "Unclosed or post-assessment bars were not used.", "info"))
    if latest is not None and expected is not None and latest != expected:
        issues.append(issue("latest_bar_close", "expected_close_mismatch", "Check timeliness, trading calendar and bar segmentation."))
    if nonpositive:
        issues.append(issue("bars", "nonpositive_futures_price", "Verify the contract and data source before relying on nonpositive prices.", "warning"))
    if len(bars) < MIN_BARS:
        issues.append(issue("bars", "insufficient_history", f"Supply at least {MIN_BARS} eligible bars for the default calculations."))
    if len(bars) < MIN_BARS or invalid_bar:
        return result
    try:
        result["bollinger"] = bollinger(bars)
        result["kdj"] = kdj(bars)
        result["volume_price"] = volume_price(bars, block)
        prior = bars[-21:-1]
        high = max(prior, key=lambda bar: bar["high"])
        low = min(prior, key=lambda bar: bar["low"])
        result["price_structure"] = dict(previous_20_high=high["high"], previous_20_high_close=high["end"],
                                         previous_20_low=low["low"], previous_20_low_close=low["end"])
        for section in ("bollinger", "kdj", "volume_price", "price_structure"):
            if any(isinstance(value, float) and not math.isfinite(value) for value in result[section].values()):
                raise ArithmeticError("non-finite result")
    except (ArithmeticError, ValueError):
        for section in ("bollinger", "kdj", "volume_price", "price_structure"):
            result[section] = None
        issues.append(issue("bars", "calculation_overflow", "Check numeric scale and price units before recalculating."))
        return result
    if len(bars) < WARMUP_BARS:
        issues.append(issue("kdj", "short_warmup", "Compare seeds or extend to at least 60 eligible bars before relying on KDJ.", "warning"))
    if result["kdj"]["flat_range"]:
        issues.append(issue("kdj", "flat_range", "Retained prior K/D; current cross is not an active signal.", "warning"))
    if result["bollinger"]["channel"] == "unavailable":
        issues.append(issue("bollinger.bandwidth", "invalid_bandwidth_base", "Missing or zero denominator/reference; no channel-change inference."))
    vol = result["volume_price"]
    if vol["latest_volume"] == 0 or vol["zero_in_reference"]:
        issues.append(issue("volume", "zero_volume_sample", "Verify halt, inactivity or missing volume; do not classify as ordinary shrinkage."))
    if vol["volume_state"] == "unavailable":
        issues.append(issue("volume", "unusable_baseline", "Require 20 eligible comparable prior bars and a usable volume baseline."))
    result["status"] = "partial" if any(item["severity"] == "error" for item in issues) else "calculated"
    return result


def analyze(data):
    if not isinstance(data, dict):
        data = {}
    summary = dict(status="unavailable", symbol=data.get("symbol"), market_type=data.get("market_type"),
                   venue=data.get("venue"), direction=data.get("direction"), as_of=data.get("as_of"), issues=[], periods={})
    issues = summary["issues"]
    for key in ("symbol", "venue"):
        if not text(data.get(key)):
            issues.append(issue(key, "missing_or_invalid", "Identify the exact instrument and market."))
    if data.get("market_type") not in ("stock", "futures"):
        issues.append(issue("market_type", "missing_or_invalid", "Use stock or futures."))
    if data.get("direction") not in ("long", "short"):
        issues.append(issue("direction", "missing_or_invalid", "Use long or short."))
    try:
        cutoff = timestamp(data.get("as_of"))
    except (TypeError, ValueError, OverflowError):
        cutoff = None
        issues.append(issue("as_of", "missing_or_invalid", "Provide the assessment time with UTC offset."))
    blocks = data.get("periods")
    if not isinstance(blocks, dict):
        blocks = {}
        issues.append(issue("periods", "missing_or_invalid", "Use distinct blocks for 60m, 120m, 4h and 1d."))
    for key in PERIODS:
        if cutoff is None:
            missing = evaluate_period(None, data.get("market_type"), cutoff)
            missing["issues"] = [issue("as_of", "unverified_cutoff", "Cannot establish eligible closed bars without an assessment time.")]
            summary["periods"][key] = missing
        else:
            summary["periods"][key] = evaluate_period(blocks.get(key), data.get("market_type"), cutoff)
    statuses = [block["status"] for block in summary["periods"].values()]
    if not issues and all(status == "calculated" for status in statuses):
        summary["status"] = "calculated"
    elif any(status != "unavailable" for status in statuses):
        summary["status"] = "partial"
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", help="UTF-8 normalized JSON file, or - to read from stdin")
    args = parser.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    try:
        if args.input == "-":
            data = json.loads(sys.stdin.buffer.read().decode("utf-8-sig"))
        else:
            data = json.loads(Path(args.input).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as exc:
        print(json.dumps({"status": "unavailable", "issues": [issue("input", "invalid_input", str(exc))]}, ensure_ascii=False))
        return 2
    print(json.dumps(analyze(data), ensure_ascii=False, allow_nan=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
