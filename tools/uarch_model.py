"""Cycle-accurate model of the QuadPix microarchitecture (docs/uarch_spec.html, QuadPix-UARCH-001 v0.2).

One Python step = one core clock. Every class holds the registers named in the document; step() first computes
the combinational ready/valid signals from the registers (back to front), then updates all registers at once.
E1, E2, E3, D2, D3 mirror the RTL that exists; E0, E4, E5, D0, D1, D4 define the blocks that are still to be
written, so the document describes something that has been run and not only drawn.

  python tools/uarch_model.py            run all vectors of rtl/tb/vectors, with and without random stalls
  python tools/uarch_model.py fuzz       3000 damaged streams: every one must end in DONE or ERROR, none may hang
  python tools/uarch_model.py nostop     the same decoder WITHOUT the remaining-pixel stop in D1 (shows why it is needed)
"""
import math, os, random, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VEC = os.path.join(ROOT, "rtl", "tb", "vectors")
ROMDIR = os.path.join(ROOT, "matlab", "accel")


def rom(name):
    rows = [int(l, 16) for l in open(os.path.join(ROMDIR, name)).read().split()]
    return [(r >> 16, r & 0x7FFF) for r in rows]


ROMS = {(p, t): rom(f"rom_{m}_{t}.hex") for p, m in ((0, "nopred"), (1, "dpcm")) for t in "VC"}


def canon(table):
    """count / first / base / sym: the constants of the canonical decoder D1."""
    order = sorted(range(256), key=lambda s: (table[s][0], s))
    count = [0] * 16
    for l, _ in table: count[l] += 1
    first, base, c, i = [0] * 16, [0] * 16, 0, 0
    for l in range(1, 16):
        first[l], base[l] = c, i
        c, i = (c + count[l]) << 1, i + count[l]
    return count, first, base, order


CANON = {k: canon(v) for k, v in ROMS.items()}


def quantize(r, step):
    a = abs(r)
    m = (a * 171 + 256) >> 9 if step == 3 else (a + 1) >> 2 if step == 4 else a
    return -m if r < 0 else m


def clip(v): return 0 if v < 0 else 255 if v > 255 else v


class Enc:
    """E0 unpack, E1 predq, E2 rle, E3 huff, E4 concatenate, E5 accumulate, plus the frame sequencing of enc_ctrl."""

    def __init__(s, w, h, step, pred):
        s.w, s.h, s.step, s.pred, s.raw = w, h, step, pred and step != 0, step == 0
        s.npix = w * h
        s.b = None; s.lane = s.cnt = s.col = 0; s.took_last = s.first_beat = False       # E0
        s.q = None; s.p = 0                                                             # E1
        s.run = None; s.flush = False; s.r = None                                       # E2
        s.c = None                                                                      # E3
        s.e4 = None                                                                     # E4
        s.acc = s.fill = 0; s.last_seen = False; s.hdr = 0; s.bytes = 0; s.done = False  # E5
        code = {1: 0, 3: 1, 4: 2, 0: 3}[step]
        b = [0x51, 0x50, 2, w >> 8, w & 255, h >> 8, h & 255, code | (4 if pred else 0)]
        s.hdrw = [sum(x << 8 * i for i, x in enumerate(b[:4])), sum(x << 8 * i for i, x in enumerate(b[4:]))]
        s.maxfill = 0; s.err = None

    def word(s):
        """(valid, data, keep, last) of E5, from registers only."""
        if s.done: return False, 0, 0, False
        if s.hdr < 2: return True, s.hdrw[s.hdr], 15, False
        v = s.fill >= 32 or (s.last_seen and s.fill > 0)
        be = [(s.acc >> (56 - 8 * i)) & 255 for i in range(4)]
        last = s.last_seen and s.fill <= 32
        n = (s.fill + 7) // 8 if last else 4
        return v, sum(x << 8 * i for i, x in enumerate(be)), (1 << n) - 1, last

    def step_clk(s, ce, in_beat, out_ready):
        """in_beat = (data, keep, last, user) or None. Returns (in_ready, word transferred or None)."""
        wv, wd, wk, wl = s.word()
        pop = wv and ce and out_ready                       # the FIFO write is gated with ce
        e5_rdy = ce and s.hdr == 2 and not s.last_seen and (s.fill < 32 or out_ready)
        e4_rdy = ce and (s.e4 is None or e5_rdy)
        e3_rdy = ce and (s.c is None or e4_rdy)
        slot = s.r is None or e3_rdy
        e2_rdy = ce and slot and not s.flush
        e1_rdy = ce and (s.q is None or e2_rdy)
        lane_last = s.b is not None and (s.lane == 3 or not (s.b[1] >> (s.lane + 1)) & 1)
        px_take = s.b is not None and e1_rdy
        in_rdy = ce and not s.took_last and (s.b is None or (px_take and lane_last))

        out = (wd, wk, wl) if pop else None
        if pop:
            s.bytes += bin(wk).count("1")
            if s.hdr < 2: s.hdr += 1
            else: s.acc = (s.acc << 32) & (1 << 64) - 1; s.fill = max(0, s.fill - 32)
            if wl: s.done = True
        if s.e4 is not None and e5_rdy:
            bits, n, last = s.e4
            s.acc |= bits << (64 - s.fill - n); s.fill += n; s.last_seen = last
            s.maxfill = max(s.maxfill, s.fill); s.e4 = None
        if s.c is not None and e4_rdy:
            lv, cv, lc, cc, last = s.c
            s.e4 = ((cv << lc) | cc, lv + lc, last); s.c = None
        if s.r is not None and e3_rdy:
            v, l, last = s.r
            s.c = (8, v, 0, 0, last) if s.raw else (*ROMS[s.pred, "V"][v], *ROMS[s.pred, "C"][l - 1], last)
            s.r = None
        if ce and s.flush and slot:
            s.r = (*s.run, True); s.run = None; s.flush = False
        elif s.q is not None and e2_rdy:
            sym, last = s.q; s.q = None
            if s.raw: s.r = (sym, 1, last)
            elif s.run is None:
                if last: s.r = (sym, 1, True)
                else: s.run = (sym, 1)
            elif sym == s.run[0] and s.run[1] < 256:
                if last: s.r = (sym, s.run[1] + 1, True); s.run = None
                else: s.run = (sym, s.run[1] + 1)
            else:
                s.r = (*s.run, False); s.run = (sym, 1); s.flush = last
        if px_take:
            x = (s.b[0] >> 8 * s.lane) & 255
            p = s.p if s.pred and s.col else 0
            q = quantize(x - p, s.step); s.p = clip(p + q * (s.step or 1))
            s.q = (q & 255, s.cnt == s.npix - 1)
            at_end = s.cnt == s.npix - 1
            if s.b[2] and lane_last and not at_end or at_end and not (s.b[2] and lane_last): s.err = 1
            s.cnt += 1; s.col = 0 if s.col == s.w - 1 else s.col + 1; s.lane += 1
            if lane_last: s.b = None; s.lane = 0
        if in_beat is not None and in_rdy:
            if not s.first_beat and not in_beat[3]: s.err = 2
            s.first_beat = True; s.b = in_beat; s.took_last = in_beat[2]
        return in_rdy, out


class Dec:
    """D0 bitread, D1 huff, D2 runexp, D3 invpq, D4 pack, plus the frame sequencing of dec_ctrl."""

    def __init__(s, stop=True):
        s.stop = stop
        s.h = []; s.win = s.avail = 0; s.end = False; s.hdr = None; s.go = False         # D0, ctrl
        s.c_phase = False; s.val = 0; s.rem = 0; s.pair = None                          # D1
        s.cur = s.left = s.cnt = s.col = 0; s.x = None                                  # D2
        s.p = 0; s.d = None                                                             # D3
        s.beat = 0; s.n = 0; s.full = None; s.first = True; s.done = False              # D4
        s.err = None; s.minsurplus = 99

    def step_clk(s, ce, in_word, out_ready):
        """in_word = (data, keep, last) or None. Returns (in_ready, beat transferred or None)."""
        if s.err or s.done: return False, None
        if ce and s.end and len(s.h) < 2: s.err = 13; return False, None      # stream ends inside the header
        bv = s.full is not None
        pop = bv and ce and out_ready
        d4_rdy = ce and (not bv or out_ready)
        d3_rdy = ce and (s.d is None or d4_rdy)
        adv2 = ce and (s.x is None or d3_rdy)
        emit = adv2 and s.left > 0
        d2_rdy = ce and (s.left == 0 or (s.left == 1 and emit))
        slot = s.pair is None or d2_rdy
        # D1: combinational decode of the window
        n, newpair, ph, val = 0, None, s.c_phase, s.val
        peek, pb = s.win >> 49, min(s.avail, 15)
        active = s.go and ce and (s.rem > 0 or not s.stop)
        if active and s.step == 0:
            if pb >= 8 and slot: n = 8; newpair = (peek >> 7, 1)
            elif pb < 8 and s.end: s.err = 13; return False, None
        elif active:
            count, first, base, order = CANON[s.pred, "C" if s.c_phase else "V"]
            for l in range(1, 16):
                k = (peek >> (15 - l)) - first[l]
                if 0 <= k < count[l]: break
            else: s.err = 11; return False, None
            if l > pb:
                if s.end: s.err = 13; return False, None
            elif not s.c_phase: n = l; val = order[base[l] + k]; ph = True
            elif slot: n = l; newpair = (s.val, order[base[l] + k] + 1); ph = False
        in_rdy = ce and not s.end and (len(s.h) < 2 or (s.go and s.avail <= 32))

        out = s.full if pop else None
        if pop:
            s.done = out[2]; s.full = None
        if s.d is not None and d4_rdy:
            px, last = s.d; s.d = None
            s.beat |= px << 8 * s.n; s.n += 1
            if s.n == 4 or last: s.full = (s.beat, (1 << s.n) - 1, last, s.first); s.first = False; s.beat = s.n = 0
        if s.x is not None and d3_rdy:
            sym, fc, last = s.x; s.x = None
            p = s.p if s.pred and not fc and s.step else 0
            s.p = clip(p + (sym - 256 * (sym > 127)) * s.step) if s.step in (3, 4) else (p + sym) & 255
            s.d = (s.p, last)
        if emit:
            s.x = (s.cur, s.col == 0, s.cnt == s.npix - 1)
            s.col = 0 if s.col == s.w - 1 else s.col + 1; s.cnt += 1; s.left -= 1
        if s.pair is not None and d2_rdy:
            if s.pair[1] > s.npix - s.cnt: s.err = 12; return False, None
            s.cur, s.left = s.pair; s.pair = None
        if newpair:
            if s.stop and newpair[1] > s.rem: s.err = 12; return False, None
            s.pair = newpair; s.rem -= newpair[1]
        s.c_phase, s.val = ph, val
        s.win = (s.win << n) & (1 << 64) - 1; s.avail -= n
        if s.hdr and not s.go:                                 # dec_ctrl: one cycle to latch W, H, mode, npix
            s.go = True; s.rem = s.npix
        if in_word is not None and in_rdy:
            d, keep, last = in_word
            be = [(d >> 8 * i) & 255 for i in range(4)]
            s.end = last
            if len(s.h) < 2:
                s.h.append(be)
                if len(s.h) == 2:
                    b = s.h[0] + s.h[1]
                    if b[:2] != [0x51, 0x50]: s.err = 8
                    elif b[2] != 2: s.err = 9
                    elif b[7] > 7 or not (b[3] | b[4]) or not (b[5] | b[6]): s.err = 10
                    s.w, hh = b[3] << 8 | b[4], b[5] << 8 | b[6]
                    s.npix, s.step, s.pred, s.hdr = s.w * hh, (1, 3, 4, 0)[b[7] & 3], b[7] >> 2 & 1, True
            else:
                v = be[0] << 24 | be[1] << 16 | be[2] << 8 | be[3]
                s.win |= v << (32 - s.avail); s.avail += 8 * bin(keep).count("1")
        return in_rdy, out


def beats(data, user=False):
    out = []
    for i in range(0, len(data), 4):
        c = data[i:i + 4]
        b = (sum(x << 8 * j for j, x in enumerate(c)), (1 << len(c)) - 1, i + 4 >= len(data))
        out.append(b + (i == 0,) if user else b)
    return out


def drive(m, words, rnd, limit):
    """Feed words, collect output transfers. Returns (outputs, cycles). rnd None = no stalls, ce = 1."""
    i, out, t = 0, [], 0
    while not m.done and not m.err and t < limit:
        ce = rnd is None or rnd.random() < .8
        v = words[i] if i < len(words) and (rnd is None or rnd.random() < .75) else None
        rdy, o = m.step_clk(ce, v, rnd is None or rnd.random() < .67)
        if v is not None and rdy: i += 1
        if o: out.append(o)
        t += 1
    return out, t


def tobytes(ws):
    return [(w[0] >> 8 * i) & 255 for w in ws for i in range(4) if w[1] >> i & 1]


def cases():
    rd = lambda n, k: [int(x, 16) for x in open(os.path.join(VEC, f"{n}_{k}.hex")).read().split()]
    for line in open(os.path.join(VEC, "index.txt")):
        if line.startswith("#") or not line.strip(): continue
        n, *v = line.split(); w, h, s, p, nb, nr = map(int, v)
        yield n, w, h, s, p, nr, rd(n, "pix"), rd(n, "enc"), rd(n, "dec")


if __name__ == "__main__":
    if "nostop" in sys.argv:
        bad = [(n, d.err) for n, w, h, s, p, nr, pix, enc, dec in cases()
               for d in [Dec(stop=False)] for _ in [drive(d, beats(enc), None, 9999)] if d.err]
        print(f"decoder without the remaining-pixel stop: {len(bad)} of 56 good streams end in an error, e.g. {bad[:3]}")
        sys.exit()
    if "fuzz" in sys.argv:
        from collections import Counter
        rng, c = random.Random(7), Counter()
        small = [x for x in cases() if x[1] * x[2] < 600]
        for _ in range(3000):
            e, k = list(rng.choice(small)[7]), rng.random()
            if k < .3: e[rng.randrange(8)] ^= 1 << rng.randrange(8); kind = "header bit flip"
            elif k < .8: e[rng.randrange(8, len(e))] ^= 1 << rng.randrange(8); kind = "payload bit flip"
            else: e = e[:rng.randrange(1, len(e))]; kind = "cut short"
            d = Dec(); drive(d, beats(e), None, 9000)
            c[kind, f"error {d.err}" if d.err else "DONE (not detected)" if d.done else "HANG"] += 1
        for k, v in sorted(c.items()): print(f"{k[0]:18s} {k[1]:22s} {v}")
        sys.exit()
    eb = db = 0; mf = 0; over_e = []; over_d = []; rows = []
    for n, w, h, s, p, nr, pix, enc, dec in cases():
        for seed in (None, 1, 2, 3):
            r = None if seed is None else random.Random(seed)
            m = Enc(w, h, s, p); o, te = drive(m, beats(pix, True), r, 60 * len(pix) + 400)
            ok = not m.err and tobytes(o) == enc and m.bytes == len(enc) and o[-1][2] and not any(x[2] for x in o[:-1])
            eb += not ok; mf = max(mf, m.maxfill)
            if not ok: print("ENC FAIL", n, seed, m.err, len(o))
            d = Dec(); o, td = drive(d, beats(enc), r, 60 * len(pix) + 400)
            ok = not d.err and tobytes(o) == dec and o[0][3] and o[-1][2] and not any(x[2] for x in o[:-1])
            db += not ok
            if not ok: print("DEC FAIL", n, seed, d.err, len(o))
            if seed is None: rows.append((n, w * h, nr, te, td))
    print(f"encoder: {224 - eb}/224 runs byte-exact, decoder: {224 - db}/224 runs pixel-exact (56 vectors, 1 free + 3 stalled runs each)")
    print(f"largest accumulator fill: {mf} of 64 bits")
    print(f"{'case':18s} {'pixels':>6s} {'runs':>5s} {'enc cyc':>8s} {'dec cyc':>8s}  enc-pixels  dec-max(pixels,2*runs)")
    for n, px, nr, te, td in rows: print(f"{n:18s} {px:6d} {nr:5d} {te:8d} {td:8d}  {te - px:6d}  {td - max(px, 2 * nr):6d}")
