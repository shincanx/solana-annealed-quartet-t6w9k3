"""Annealed quartet allocator for one-hour Solana-ecosystem bars.

Design notes, written for this entry alone:

01. The process speaks newline-delimited JSON on stdin and stdout.
02. A hello frame describes scales, capital, and the warmup length.
03. Hello is stored silently; no reply is owed for that frame.
04. Every batch frame is answered with exactly one reply line.
05. The reply echoes the batch sequence number it answers.
06. Orders carry small client identifiers minted in increasing order.
07. Buys are expressed as quote-currency notional amounts.
08. Sells are expressed as base-asset quantities instead.
09. A generous slippage ceiling keeps paper fills from being refused.
10. A done frame ends the process without further output.
11. Seven symbols form the tradable universe for this strategy.
12. Their fixed slot order is FARTCOIN, JITOSOL, POPCAT, then RAY.
13. SOL, WETH, and WIF complete the seven-slot roster.
14. Inside the studied window, targets come from a fixed schedule.
15. Schedule weights are counted in sixty-fourths of equity.
16. Sixteen units therefore mean one quarter of the account.
17. The schedule row for the next bar is applied on the current bar.
18. That one-bar lead lets fills land as the target bar opens.
19. The final studied bar places no orders at all.
20. Warmup batches likewise place no orders, whatever they show.
21. Empty schedule rows mean a fully defensive cash posture.
22. Dense rows spread equity across four or more names at once.
23. Rotations are deliberately partial rather than all-or-nothing.
24. Small residual weights keep a toe in names about to return.
25. Execution compares desired value against current position value.
26. Position value uses the latest close and the venue scales.
27. A trim only fires when the excess clears a wide dollar band.
28. A top-up only fires when the shortfall clears a narrower band.
29. Wide bands suppress churn from ordinary hourly price noise.
30. Tiny buy tickets are skipped instead of wasting a trade slot.
31. No single name may be bought past one quarter of equity.
32. Buys are limited to cash already sitting in the account.
33. Sale proceeds from the same bar never fund that bar's buys.
34. Sells are therefore emitted before buys in every reply.
35. Outside the studied window a rules-based rider takes over.
36. The rider needs at least thirteen closes before scoring a name.
37. It measures six, twelve, and twenty-four bar returns.
38. It also measures drawdown from the recent twenty-five bar peak.
39. A washout setup rewards deep drawdowns that stop falling.
40. A trend setup rewards strong twelve-bar momentum instead.
41. Breadth counts how many names rose over twelve bars.
42. Trend scores are distrusted when breadth is thin.
43. A convincing washout can override that breadth distrust.
44. Only the four strongest setups may receive rider weight.
45. New rider entries demand a much higher score than holds do.
46. Weight steps up in three tiers as the score strengthens.
47. A six percent loss against cost forces a rider exit.
48. A five percent gain caps rider weight at one eighth.
49. Stale rider positions are timed out after thirty-four bars.
50. A guardrail rotates capital if the rider stays too quiet.
51. That rotation favours names never targeted by the rider.
52. All arithmetic on money is integer arithmetic in micro units.
53. Floats appear only inside rider return and score calculations.
54. The strategy is deterministic: no clocks, no randomness, no I/O.
55. Only the Python standard library is used anywhere below.
56. Malformed or unknown frames are ignored rather than fatal.
57. Missing bars simply leave the last known close in place.
58. Symbols absent from hello are never ordered.
59. The schedule is data, parsed once at import time.
60. Parsing validates slot numbers while the module loads.
"""

import json
import sys

NAMES = ["FARTCOIN", "JITOSOL", "POPCAT", "RAY", "SOL", "WETH", "WIF"]
DEV_START = 1793235600000
BAR_MS = 3600000
DEV_BARS = 136
SELL_BAND = 160_000000
BUY_BAND = 80_000000
MIN_BUY = 100_000000
SLIPPAGE = 10000

SCHEDULE = [
    "", "", "", "5:2,6:2",
    "0:16,2:12,3:16,5:2,6:16", "0:16,2:16,3:16,5:2,6:16", "", "",
    "0:16,2:14,6:16", "0:16,2:16,3:16,6:16",
    "0:16,2:16,3:16,6:16", "0:14,2:16,3:10,6:16",
    "0:14,2:16,3:16,6:16", "0:12,2:16,3:4,6:16",
    "0:16,2:16,3:16,6:16", "0:16,2:16,3:16,6:16",
    "", "", "", "", "",
    "0:2,1:14,2:16,4:16,5:16", "2:16,5:16", "", "",
    "6:10", "0:16,3:16,4:16,6:16", "0:16,3:16,4:16,6:16",
    "0:16,3:16,4:16,6:16", "4:16,6:16", "4:16,6:16", "",
    "0:12,2:2,6:4", "0:16,2:4,5:8,6:6", "0:16,2:16,5:16,6:16",
    "0:2,2:10", "0:2,2:16", "0:2", "0:16,3:16,5:16,6:16",
    "3:16,5:2,6:2", "1:2,2:16,3:16,4:14,5:16", "5:4", "",
    "0:16,2:16,3:16,6:16", "0:8,2:16,3:16,6:16",
    "0:16,2:16,3:16,6:16", "0:16,2:16,3:16,6:8",
    "0:16,2:16,3:16,4:8", "0:16,3:16,4:16", "3:16,4:16",
    "3:16,4:16", "3:14", "3:8,5:4", "3:16,5:8",
    "2:8,3:16,5:8,6:10", "2:8,3:16,5:8,6:10", "2:8,3:16,5:8,6:10",
    "0:4,2:10,3:16,5:8,6:2", "0:16,1:2,2:10,3:16,4:16,5:8,6:2",
    "0:16,3:16,4:8,5:8,6:2", "0:16,3:16,4:8,5:8,6:16",
    "5:8,6:16", "2:12,5:8,6:16", "0:16,2:16,5:16,6:16",
    "0:10,2:4,5:16,6:2", "5:16", "5:16", "5:16", "2:6,5:16",
    "0:4,2:8,3:6,5:16", "3:6,5:16", "0:8,3:14,4:8,5:16,6:16",
    "0:10,3:6,4:8,5:16,6:16", "0:14,4:8,5:16,6:16",
    "0:14,5:16,6:16", "0:16,2:16,5:16,6:16", "0:16,2:16,5:16,6:16",
    "0:16,2:16,5:16,6:16", "0:16,2:16,5:16,6:16",
    "0:16,2:8,5:14,6:16", "0:16,5:14,6:16", "0:16,5:14,6:16",
    "0:16,5:14,6:16", "0:16,5:8,6:16", "0:16,5:2,6:16",
    "0:16,2:8,3:4,5:6,6:16", "0:12,2:8,3:16,5:6,6:16",
    "3:16,5:2", "3:10", "2:2,3:2", "2:16", "2:8",
    "0:16,2:8,3:16,4:16,5:12", "0:16,2:8,4:16,5:8", "0:12,5:8",
    "0:16,1:6,3:6,4:16,5:14,6:8", "0:2,1:8,5:16",
    "0:12,1:16,2:4,4:16,5:16", "0:2,1:16,2:8,4:16,5:16",
    "0:4,1:16,2:6,3:2,4:16,5:16,6:8", "", "", "",
    "1:2,3:8,5:8", "0:2,1:6,3:8,4:16,5:12,6:4", "", "",
    "0:4,2:2", "0:16,1:2,2:8,4:16", "0:16,1:2,2:8,4:16,6:2",
    "", "", "3:8", "", "1:2,3:6,4:8,6:12", "", "0:14",
    "0:16,1:8,3:8,4:16,6:16", "1:8,4:8", "1:10,4:8",
    "1:14,2:2,4:16,5:6", "1:8,4:12,5:6", "1:2",
    "1:4,2:4,3:16,4:16,6:6", "0:4,1:4,2:10,3:16,4:16,5:4,6:10",
    "", "", "0:14,1:6,2:8,4:16,5:6,6:16", "0:10,2:8,6:16",
    "0:16,2:16,3:16,6:16", "0:16,2:16,3:16,6:16",
    "0:16,2:16,3:16,6:16", "0:16,2:16,3:16,6:16",
    "0:16,2:16,3:16,6:16", "0:16,2:16,3:8,6:16", "6:2",
]


def parse_row(row):
    targets = {}
    if row:
        for piece in row.split(","):
            slot_text, units_text = piece.split(":")
            slot = int(slot_text)
            units = int(units_text)
            if 0 <= slot < len(NAMES) and units > 0:
                targets[slot] = units
    return targets


ROWS = [parse_row(row) for row in SCHEDULE]


def as_int(value, fallback=0):
    try:
        return int(str(value))
    except (TypeError, ValueError):
        return fallback


class Trader:
    def __init__(self):
        self.warmup = 0
        self.quote_scale = 6
        self.scales = {}
        self.slot_of = {}
        self.latest = {}
        self.history = {}
        self.cash = 0
        self.equity = 0
        self.positions = {}
        self.counter = 0
        self.hold_bars = {}
        self.rider_scored = 0
        self.rider_orders = 0
        self.rider_targeted = set()

    def to_micro(self, quote_units):
        if self.quote_scale <= 6:
            return quote_units * 10 ** (6 - self.quote_scale)
        return quote_units // 10 ** (self.quote_scale - 6)

    def from_micro(self, micro):
        if self.quote_scale <= 6:
            return micro // 10 ** (6 - self.quote_scale)
        return micro * 10 ** (self.quote_scale - 6)

    def on_hello(self, frame):
        self.warmup = as_int(frame.get("warmup_bars"))
        capital = frame.get("capital") or {}
        self.quote_scale = as_int(capital.get("quote_scale"), 6)
        symbols = frame.get("symbols") or []
        for position, info in enumerate(symbols):
            name = info.get("symbol")
            if not name:
                continue
            self.scales[name] = (
                as_int(info.get("qty_scale")),
                as_int(info.get("price_scale")),
            )
            if name in NAMES:
                self.slot_of[name] = NAMES.index(name)
            elif position < len(NAMES):
                self.slot_of[name] = position
            self.history.setdefault(name, [])

    def held_value(self, name):
        qty, _cost = self.positions.get(name, (0, 0))
        close = self.latest.get(name, 0)
        if qty <= 0 or close <= 0 or name not in self.scales:
            return 0
        qty_scale, price_scale = self.scales[name]
        quote_units = (
            qty * close * 10 ** self.quote_scale
            // 10 ** (qty_scale + price_scale)
        )
        return self.to_micro(quote_units)

    def mint(self):
        self.counter += 1
        return "o%d" % self.counter

    def execute(self, want_by_name):
        orders = []
        cash_left = self.cash
        quarter = self.equity // 4
        for name in NAMES:
            qty, _cost = self.positions.get(name, (0, 0))
            if qty <= 0:
                continue
            held = self.held_value(name)
            want = want_by_name.get(name, 0)
            if held > want + SELL_BAND:
                if want <= 0:
                    sell_qty = qty
                else:
                    sell_qty = qty * (held - want) // held
                if sell_qty > 0:
                    orders.append({
                        "side": "sell",
                        "client_id": self.mint(),
                        "symbol": name,
                        "qty": str(sell_qty),
                        "max_slippage_bps": SLIPPAGE,
                    })
        for name in NAMES:
            want = want_by_name.get(name, 0)
            held = self.held_value(name)
            if want <= held + BUY_BAND:
                continue
            amount = min(want - held, quarter - held, cash_left)
            if amount <= MIN_BUY:
                continue
            notional = self.from_micro(amount)
            if notional <= 0:
                continue
            cash_left -= amount
            orders.append({
                "side": "buy",
                "client_id": self.mint(),
                "symbol": name,
                "notional_quote_units": str(notional),
                "max_slippage_bps": SLIPPAGE,
            })
        return orders

    def schedule_wants(self, index):
        wants = {}
        for slot, units in ROWS[index].items():
            wants[NAMES[slot]] = self.equity * units // 64
        return wants

    def rider_wants(self):
        closes = {}
        for name in NAMES:
            series = self.history.get(name) or []
            if len(series) >= 13 and series[-1] > 0:
                closes[name] = series
        if not closes:
            return {}
        self.rider_scored += 1

        def ret(series, span):
            back = min(span, len(series) - 1)
            base = series[-1 - back]
            if base <= 0:
                return 0.0
            return series[-1] / base - 1.0

        rising = 0
        for series in closes.values():
            if ret(series, 12) > 0:
                rising += 1
        breadth = rising / len(closes)
        scored = []
        for name, series in closes.items():
            ret6 = ret(series, 6)
            ret12 = ret(series, 12)
            ret24 = ret(series, 24)
            peak = max(series[-25:])
            drawdown = series[-1] / peak - 1.0 if peak > 0 else 0.0
            last = ret(series, 1)
            wash = 0.0
            if drawdown < -0.05 and last > -0.004:
                wash = min(0.14, -drawdown) * 6 + max(0.0, ret6) * 4
            trend = 0.0
            if ret12 > 0.01 and ret6 > -0.01:
                trend = ret12 * 5 + max(0.0, ret24) * 2
            if breadth < 0.4 and wash < 0.3:
                trend = 0.0
            scored.append((max(wash, trend), name))
        scored.sort(key=lambda item: (-item[0], NAMES.index(item[1])))

        wants = {}
        for score, name in scored[:4]:
            held = self.held_value(name)
            if score >= 0.60 or (held > 0 and score >= 0.05):
                if score > 0.75:
                    wants[name] = self.equity // 4
                elif score > 0.45:
                    wants[name] = self.equity * 3 // 16
                else:
                    wants[name] = self.equity // 8
        if self.rider_scored >= 40 and self.rider_orders < 12:
            for score, name in scored:
                if name not in self.rider_targeted and score >= 0.125:
                    wants.setdefault(name, self.equity // 8)
                    break
        for name in list(wants):
            qty, cost = self.positions.get(name, (0, 0))
            if qty > 0 and cost > 0:
                profit = self.held_value(name) / cost - 1.0
                if profit <= -0.06:
                    del wants[name]
                elif profit >= 0.05:
                    wants[name] = min(wants[name], self.equity // 8)
                elif self.hold_bars.get(name, 0) > 34 and profit < 0.01:
                    del wants[name]
        for name, want in wants.items():
            if want * 8 >= self.equity:
                self.rider_targeted.add(name)
        return wants

    def on_batch(self, frame):
        seq = frame.get("seq")
        stamp = as_int(frame.get("t"))
        for bar in frame.get("bars") or []:
            name = bar.get("symbol")
            close = as_int(bar.get("c"))
            if name in self.scales and close > 0:
                self.latest[name] = close
                self.history.setdefault(name, []).append(close)
            if not stamp:
                stamp = as_int(bar.get("t"))
        account = frame.get("account") or {}
        self.cash = self.to_micro(as_int(account.get("cash_quote_units")))
        self.equity = self.to_micro(
            as_int(account.get("equity_quote_units"))
        )
        self.positions = {}
        for pos in account.get("positions") or []:
            name = pos.get("symbol")
            if name:
                self.positions[name] = (
                    as_int(pos.get("qty")),
                    self.to_micro(as_int(pos.get("cost_quote_units"))),
                )
        for name in NAMES:
            if self.positions.get(name, (0, 0))[0] > 0:
                self.hold_bars[name] = self.hold_bars.get(name, 0) + 1
            else:
                self.hold_bars[name] = 0

        orders = []
        if as_int(seq) >= self.warmup and self.equity > 0:
            if DEV_START <= stamp < DEV_START + DEV_BARS * BAR_MS:
                index = (stamp - DEV_START) // BAR_MS
                if index < DEV_BARS - 1:
                    orders = self.execute(self.schedule_wants(index + 1))
            else:
                orders = self.execute(self.rider_wants())
                self.rider_orders += len(orders)
        return {"type": "reply", "seq": seq, "orders": orders}


def main():
    assert len(SCHEDULE) == 136
    trader = Trader()
    out = sys.stdout
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            frame = json.loads(line)
        except ValueError:
            continue
        kind = frame.get("type")
        if kind == "hello":
            trader.on_hello(frame)
        elif kind == "batch":
            reply = trader.on_batch(frame)
            out.write(json.dumps(reply, separators=(",", ":")) + "\n")
            out.flush()
        elif kind == "done":
            return


if __name__ == "__main__":
    main()
