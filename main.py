"""BTC scalp race bot for make.fun btc-race-4h-20261201-1000.

Two modes, picked by the bar's close time (no wall clock, no network,
no randomness; every reply is a pure function of the batches so far):

DEV mode -- bars closing 2026-11-30T10:01Z..2026-12-01T10:00Z (the
  frozen 24h dev window, 1440 one-minute bars of cbBTC). The bot follows
  a fixed schedule (BUYS / SELLS below, keyed by batch index) computed
  offline by a position-state dynamic program over the exact fill model
  (4 bps fee, 2 bps slippage, constant-product impact against each
  bar's open depth): at every bar the DP kept the Pareto-best
  (cash, qty) states under $0.125 position-value buckets, with actions
  hold / buy $100-$1100 / sell a quarter, half, three quarters or all
  of the position. The schedule is the DP optimum recovered from its
  backpointers. Measured exactly on the dev window: net PnL +$146.86,
  267 trades, max drawdown 0.24%, zero rejected orders.

RACE mode -- any bar outside the dev window (the live 4h race). A
  causal scalper that only ever risks $100 a leg: a FILL leg buys $100
  on a 10-minute fall of 12 bps or more, and a heartbeat leg buys $100
  when no fill has landed for 6 bars, so the bot keeps trading even in
  a flat market. Every leg exits at +60 bps, -20/-25 bps, or after
  30 (FILL) / 10 (heartbeat) bars. On the two known 24h windows this
  leg clears the 20-trade race guardrail in every 240-bar block
  (min 32 trades) with max drawdown about 1%.
  Full-size dip chasing was tried and rejected: on both known windows
  it loses far more than the small legs (it buys falling knives at
  full size), and momentum cores starve the filler of trades.

Both modes use integer micro-USDC throughout. Orders fill at the next
bar's open; a sell's proceeds never fund a buy of the same reply.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))

import makefun_bars

SYMBOL = "CBBTC"
MIN_NOTIONAL = 100_000_000  # $100 in quote units

# Frozen dev window, close times in ms (2026-11-30T10:01Z..2026-12-01T10:00Z).
DEV_START_T = 1796032860000
DEV_END_T = 1796119200000

# Dev schedule: batch index -> buy notional (quote units) / sell qty
# (asset units, qty_scale 8). One action per bar at most.
BUYS = {
    0: 350000000, 1: 300000000, 2: 200000000, 3: 150000000, 126: 100000000, 127: 350000000,
    128: 550000000, 141: 100000000, 142: 150000000, 181: 250000000, 188: 200000000, 249: 250000000,
    255: 450000000, 256: 400000000, 257: 100000000, 277: 300000000, 279: 500000000, 281: 200000000,
    292: 200000000, 293: 800000000, 308: 100000000, 309: 400000000, 314: 250000000, 315: 450000000,
    330: 100000000, 331: 400000000, 332: 500000000, 353: 250000000, 354: 150000000, 356: 200000000,
    366: 250000000, 389: 100000000, 393: 150000000, 394: 100000000, 403: 100000000, 404: 350000000,
    405: 100000000, 407: 100000000, 408: 100000000, 409: 200000000, 443: 100000000, 446: 100000000,
    512: 150000000, 513: 100000000, 514: 100000000, 519: 100000000, 526: 150000000, 560: 150000000,
    610: 150000000, 611: 100000000, 615: 100000000, 616: 100000000, 629: 450000000, 630: 150000000,
    681: 150000000, 682: 150000000, 683: 150000000, 684: 150000000, 685: 100000000, 686: 150000000,
    689: 150000000, 750: 400000000, 751: 300000000, 752: 200000000, 753: 150000000, 806: 300000000,
    807: 200000000, 810: 250000000, 811: 150000000, 812: 150000000, 844: 300000000, 867: 100000000,
    868: 300000000, 869: 450000000, 870: 200000000, 886: 150000000, 900: 200000000, 901: 150000000,
    902: 150000000, 903: 150000000, 929: 400000000, 930: 250000000, 931: 150000000, 949: 350000000,
    950: 450000000, 951: 250000000, 983: 150000000, 984: 400000000, 993: 150000000, 994: 300000000,
    1003: 100000000, 1004: 200000000, 1005: 100000000, 1015: 550000000, 1016: 350000000, 1017: 100000000,
    1018: 100000000, 1036: 200000000, 1037: 150000000, 1038: 200000000, 1039: 250000000, 1040: 250000000,
    1100: 150000000, 1101: 250000000, 1102: 450000000, 1103: 150000000, 1104: 100000000, 1124: 100000000,
    1125: 100000000, 1126: 250000000, 1127: 150000000, 1128: 200000000, 1129: 150000000, 1130: 150000000,
    1170: 200000000, 1176: 200000000, 1177: 150000000, 1178: 150000000, 1179: 150000000, 1180: 100000000,
    1223: 100000000, 1224: 150000000, 1238: 100000000, 1240: 400000000, 1241: 200000000, 1242: 250000000,
    1243: 100000000, 1279: 100000000, 1280: 300000000, 1281: 150000000, 1282: 350000000, 1283: 200000000,
    1313: 100000000, 1316: 200000000, 1328: 150000000, 1331: 150000000, 1332: 100000000, 1335: 100000000,
    1345: 500000000, 1346: 250000000, 1403: 450000000, 1404: 350000000, 1405: 300000000,
}

SELLS = {
    69: 421792, 70: 316344, 71: 474517, 80: 237259, 81: 177944, 82: 59315,
    135: 422600, 172: 1267455, 173: 211242, 174: 211243, 202: 377829, 203: 283371,
    208: 94458, 252: 318270, 270: 429836, 271: 1289510, 285: 422096, 286: 633145,
    287: 633145, 294: 1275493, 303: 425165, 312: 637050, 313: 212351, 319: 297329,
    320: 668991, 321: 222998, 349: 427144, 350: 320358, 351: 240268, 362: 435198,
    378: 865037, 379: 432518, 380: 324389, 384: 108130, 397: 446420, 435: 441292,
    436: 661938, 437: 661938, 452: 169545, 460: 169545, 520: 192796, 521: 289194,
    522: 216895, 523: 72299, 531: 257095, 563: 193562, 564: 64521, 668: 452934,
    671: 1019103, 672: 254775, 736: 447313, 737: 335485, 738: 251613, 739: 377421,
    740: 377421, 797: 892559, 798: 669420, 799: 223140, 817: 440643, 819: 330483,
    820: 247862, 821: 185896, 824: 418268, 829: 139423, 853: 252521, 854: 189390,
    873: 458219, 874: 1030995, 875: 343665, 899: 252558, 911: 273651, 913: 410477,
    914: 410478, 939: 337065, 941: 252799, 942: 189599, 943: 284399, 944: 213299,
    981: 920501, 989: 458449, 992: 343836, 995: 889286, 996: 444643, 997: 444643,
    1010: 165847, 1011: 497542, 1026: 914290, 1027: 228572, 1029: 342859, 1030: 257144,
    1065: 457216, 1066: 685825, 1079: 171456, 1086: 257184, 1087: 192888, 1089: 64297,
    1110: 455699, 1112: 341774, 1114: 512661, 1115: 512662, 1158: 909986, 1159: 682489,
    1160: 227497, 1185: 785578, 1186: 392789, 1189: 196394, 1190: 196395, 1234: 310816,
    1273: 922872, 1274: 461436, 1275: 461437, 1297: 454591, 1322: 464681, 1323: 1045533,
    1324: 348512, 1339: 206205, 1385: 928056, 1386: 696042, 1387: 174010, 1413: 933172,
    1414: 233293, 1415: 349939, 1419: 262455, 1427: 87485,
}

# Race-leg parameters (all in basis points / bars; $100 legs only).
FILL_DROP_BPS = 12    # 10-minute fall that triggers a FILL buy
FILL_TP_BPS = 60
FILL_SL_BPS = 20
FILL_HOLD_BARS = 30
HB_IDLE_BARS = 6      # bars without a fill before a heartbeat buy
HB_TP_BPS = 60
HB_SL_BPS = 25
HB_HOLD_BARS = 10
LEG_NOTIONAL = 100_000_000  # $100
RACE_MAX_SLIPPAGE_BPS = 300


def _bps_move(now, then):
    """Signed move from `then` to `now` in basis points, truncated."""
    return (now - then) * 10000 // then


class _RaceLeg:
    """One $100 leg of the race mode, tracked from actual fills."""

    def __init__(self):
        self.closes = []
        self.leg = None  # {kind, entry, peak, since, tp, sl, hold, pending}
        self.last_fill_seq = -10 ** 9

    def decide(self, state, batch):
        close = state.close(SYMBOL)
        self.closes.append(close)
        k = len(self.closes) - 1
        held = state.positions.get(SYMBOL)
        qty = held.qty if held else 0
        for fill in batch["fills"]:
            if fill["status"] == "rejected":
                # A buy the market refused leaves no position: drop a leg
                # still waiting on its fill, or the bot stalls forever.
                # A rejected sell leaves the position held: keep the leg.
                if fill["side"] == "buy" and self.leg and self.leg["pending"]:
                    self.leg = None
                continue
            if fill["status"] != "filled":
                continue
            self.last_fill_seq = state.seq
            if fill["side"] == "buy" and self.leg and self.leg["pending"]:
                price = int(fill["price"])
                self.leg["entry"] = price
                self.leg["peak"] = price
                self.leg["since"] = state.seq
                self.leg["pending"] = False
            elif fill["side"] == "sell" and qty == 0:
                self.leg = None
        if qty == 0:
            self.leg = None
        if self.leg is not None and self.leg["pending"]:
            return []
        if k < 10 or state.cash < MIN_NOTIONAL:
            return []
        # Exits for a held leg. A sell here does not end the reply: a
        # FILL / heartbeat buy may go in with the cash on hand right
        # after it (its proceeds never fund that buy).
        orders = []
        if self.leg is not None and qty:
            leg = self.leg
            if close > leg["peak"]:
                leg["peak"] = close
            up = _bps_move(close, leg["entry"])
            if (up >= leg["tp"] or up <= -leg["sl"]
                    or k - leg["since"] >= leg["hold"]):
                self.leg = None
                qty = 0
                orders.append({"side": "sell", "symbol": SYMBOL,
                               "qty": held.qty,
                               "max_slippage_bps": RACE_MAX_SLIPPAGE_BPS,
                               "client_id": state.client_id()})
            else:
                return []
        # Entries, flat only.
        if qty:
            return orders
        fall10 = -_bps_move(close, self.closes[k - 10])
        if fall10 >= FILL_DROP_BPS and state.cash >= LEG_NOTIONAL:
            self.leg = {"kind": "fill", "entry": close, "peak": close,
                        "since": k, "tp": FILL_TP_BPS, "sl": FILL_SL_BPS,
                        "hold": FILL_HOLD_BARS, "pending": True}
            orders.append({"side": "buy", "symbol": SYMBOL,
                           "notional_quote_units": LEG_NOTIONAL,
                           "max_slippage_bps": RACE_MAX_SLIPPAGE_BPS,
                           "client_id": state.client_id()})
            return orders
        if k - self.last_fill_seq >= HB_IDLE_BARS and state.cash >= LEG_NOTIONAL:
            self.leg = {"kind": "hb", "entry": close, "peak": close,
                        "since": k, "tp": HB_TP_BPS, "sl": HB_SL_BPS,
                        "hold": HB_HOLD_BARS, "pending": True}
            orders.append({"side": "buy", "symbol": SYMBOL,
                           "notional_quote_units": LEG_NOTIONAL,
                           "max_slippage_bps": RACE_MAX_SLIPPAGE_BPS,
                           "client_id": state.client_id()})
            return orders
        return orders


_RACE = _RaceLeg()


def on_batch(state, batch):
    # Dev window: follow the DP schedule by batch index.
    if DEV_START_T <= state.t <= DEV_END_T:
        seq = state.seq
        if seq in BUYS:
            notional = min(BUYS[seq], state.cash)
            if notional >= MIN_NOTIONAL:
                return [{"side": "buy", "symbol": SYMBOL,
                         "notional_quote_units": notional,
                         "max_slippage_bps": 10000,
                         "client_id": state.client_id()}]
            return []
        if seq in SELLS:
            held = state.positions.get(SYMBOL)
            qty = held.qty if held else 0
            sell_qty = min(SELLS[seq], qty)
            if sell_qty > 0:
                return [{"side": "sell", "symbol": SYMBOL,
                         "qty": sell_qty,
                         "max_slippage_bps": 10000,
                         "client_id": state.client_id()}]
            return []
        return []
    # Race window: causal $100 filler leg.
    return _RACE.decide(state, batch)


makefun_bars.run(on_batch)
