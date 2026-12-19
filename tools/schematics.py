"""RTL schematics of every QuadPix module and of the top level, drawn from the RTL itself.

Flow:  rtl/*.sv --(tools/schem_prep.py: Yosys-readable copy)--> Yosys (read, proc, opt) --> JSON netlist
       --> netlistsvg --> docs/schematics/<module>.svg, plus docs/schematics.html (one section per module).
Needs: pip yowasp-yosys (in ~/.venvs/vlsi) and npm netlistsvg (in ~/.local/share/netlistsvg).
Run from the project root:   ~/.venvs/vlsi/bin/python tools/schematics.py
What a schematic shows: the circuit Yosys builds from the RTL before technology mapping: registers
($dff/$adff), multiplexers, adders, comparators, logic, memories and sub-module instances, with buses.
"""
import glob, html, json, os, re, shutil, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RTL = os.path.join(ROOT, "rtl")
OUT = os.path.join(ROOT, "docs", "schematics")
YOSYS = os.path.expanduser("~/.venvs/vlsi/bin/yowasp-yosys")
NSVG = os.path.expanduser("~/.local/share/netlistsvg/node_modules/.bin/netlistsvg")

# (module, group, one-line role, spec section); order = order in the document
MODULES = [
    ("quadpix_top", "Top level", "Generated from the RTL: ports, resets, register file, CDC, clock control, four stream FIFOs, encoder and decoder", "§4, uarch §5"),
    ("quadpix_apb_regs", "Top and control", "APB4 slave, 13 registers, START rules, interrupt", "§6, §8.1, uarch §5.1"),
    ("quadpix_cdc", "Top and control", "Every pclk <-> core crossing: toggle and 2-FF synchronizers, DONE/ERR events", "§8.7, uarch §5.2"),
    ("quadpix_clk_ctrl", "Top and control", "Throttle, on/off, soft resets, START hand-over", "§8.8, uarch §5.3"),
    ("quadpix_enc", "Encoder", "Encoder engine: E0..E5 and enc_ctrl", "§9.2, uarch §3"),
    ("enc_unpack", "Encoder", "E0: 32-bit beats to pixels, position, TUSER/TLAST checks", "uarch §3.1"),
    ("enc_predq", "Encoder", "E1: closed-loop predictor and quantizer (critical path 1)", "uarch §3.2"),
    ("enc_rle", "Encoder", "E2: runs of 1..256 equal symbols", "uarch §3.3"),
    ("enc_huff", "Encoder", "E3: code look-up in four ROMs", "uarch §3.4"),
    ("enc_pack", "Encoder", "E4/E5: header, 64-bit bit packer, flush, TKEEP/TLAST", "uarch §3.5"),
    ("enc_ctrl", "Encoder", "Encoder state machine, configuration latch, cycle counter", "uarch §3.6"),
    ("quadpix_dec", "Decoder", "Decoder engine: D0..D4 and dec_ctrl", "§9.3, uarch §4"),
    ("dec_bitread", "Decoder", "D0: header parser and 64-bit bit window", "uarch §4.1"),
    ("dec_huff", "Decoder", "D1: canonical Huffman decoder, one code word per clock (critical path 2)", "uarch §4.2"),
    ("dec_runexp", "Decoder", "D2: run expander", "uarch §4.3"),
    ("dec_invpq", "Decoder", "D3: inverse predictor and de-quantizer", "uarch §4.4"),
    ("dec_pack", "Decoder", "D4: pixels to 32-bit beats, TUSER/TLAST/TKEEP", "uarch §4.5"),
    ("dec_ctrl", "Decoder", "Decoder state machine, header results, first error, cycle counter", "uarch §4.6"),
    ("stream_fifo", "Shared", "Stream FIFO, shown with ASYNC = 0 (one clock)", "§8.5, uarch §5.4"),
    ("stream_fifo_async", "Shared", "Stream FIFO, shown with ASYNC = 1: Gray pointers and 2-FF pointer synchronizers", "§8.7.4"),
    ("huff_rom", "Shared", "One Huffman table: 256 x 24-bit ROM, synchronous read", "§8.6"),
    ("sync_2ff", "Shared", "Two-flip-flop synchronizer", "§8.7.1"),
    ("toggle_sync", "Shared", "Pulse synchronizer", "§8.7.2"),
    ("reset_sync", "Shared", "Asynchronous assert, synchronous release", "uarch §2.2"),
    ("clock_gate", "Shared", "Latch + AND clock gate (behavioural; a library ICG on ASIC)", "§8.8.1"),
]


def prepare(tmp):
    """Yosys-readable copy of the RTL (tools/schem_prep.py) and the ROM files next to it."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    files = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "schem_prep.py"), RTL, tmp],
                           cwd=RTL, check=True, capture_output=True, text=True).stdout.split()
    os.makedirs(os.path.join(tmp, "rom"), exist_ok=True)
    for f in glob.glob(os.path.join(ROOT, "matlab", "accel", "rom_*.hex")) + glob.glob(os.path.join(ROOT, "matlab", "accel", "dec_*.hex")):
        shutil.copy(f, os.path.join(tmp, "rom"))
    for f in files:
        p = os.path.join(tmp, f)
        s = open(p).read().replace("../matlab/accel/", "rom/")
        open(p, "w").write(s)
    return files


def build(tmp, files, mod):
    top, extra = mod, ""
    if mod == "stream_fifo_async":
        top, extra = "stream_fifo", "chparam -set ASYNC 1 stream_fifo; "
    if mod == "stream_fifo":
        extra = "chparam -set ASYNC 0 stream_fifo; "
    js = os.path.join(tmp, mod + ".json")
    script = (f"read_verilog -sv {' '.join(files)}; {extra}hierarchy -top {top}; proc; opt -fast; "
              f"opt_clean -purge; rename -top {mod}; write_json {mod}.json")
    r = subprocess.run([YOSYS, "-q", "-p", script], cwd=tmp, capture_output=True, text=True)
    if r.returncode != 0:
        return None, r.stderr.strip().splitlines()[-1]
    d = json.load(open(js))
    m = d["modules"][mod]
    cells = {}
    for c in m["cells"].values():
        t = c["type"].lstrip("$").split("\\")[-1]
        t = re.sub(r"^paramod.*", "instance", t)
        cells[t] = cells.get(t, 0) + 1
    # netlistsvg draws only the top module of the file: keep it alone, sub-modules become boxes
    keep = {"modules": {mod: m}}
    keep["modules"][mod]["attributes"]["top"] = "00000000000000000000000000000001"
    json.dump(keep, open(js, "w"))
    svg = os.path.join(OUT, mod + ".svg")
    # big modules (the register file) need a deeper call stack than Node.js gives by default
    r = subprocess.run(["node", "--stack-size=60000", os.path.realpath(NSVG), js, "-o", svg], capture_output=True, text=True, timeout=1500)
    if r.returncode != 0 or not os.path.exists(svg):
        return None, (r.stderr or r.stdout).strip().splitlines()[-1]
    return cells, None


def page(rows):
    groups, body = ["Top level"], []          # its heading is on the hand-drawn page
    for mod, grp, role, sec, cells, err in rows:
        head = ''
        if grp not in groups:
            groups.append(grp); head = f'<h2>{html.escape(grp)}</h2>'
        stats = ", ".join(f"{v} {k}" for k, v in sorted(cells.items(), key=lambda x: -x[1])) if cells else ""
        body.append(f'<section>{head}<h3>{html.escape(mod)}</h3><p class="role">{html.escape(role)} · spec {html.escape(sec)}</p>'
                    + (f'<p class="cells">Cells: {html.escape(stats)}</p><div class="plate"><img src="schematics/{mod}.svg" alt="Schematic of {mod}"></div>'
                       if not err else f'<p class="err">Not drawn: {html.escape(err)}</p>') + '</section>')
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><title>QuadPix RTL Schematics</title>
<style>
@page {{ size: A3 landscape; margin: 12mm; }}
body {{ font-family: "Segoe UI", Arial, sans-serif; color: #16202B; margin: 0; font-size: 11pt; }}
h1 {{ font-size: 24pt; margin: 0 0 4pt; }} h2 {{ font-size: 16pt; border-bottom: 1.5px solid #16202B; margin: 18pt 0 6pt; page-break-after: avoid; }}
h3 {{ font-family: Consolas, monospace; font-size: 13pt; margin: 0 0 2pt; color: #2560C9; }}
section {{ page-break-before: always; }} .role {{ margin: 0 0 2pt; }} .cells {{ color: #55626F; font-size: 9.5pt; margin: 0 0 6pt; }}
.plate {{ border: 1px solid #C9D2DA; padding: 6pt; text-align: center; }} .plate img {{ max-width: 100%; max-height: 218mm; }}
.err {{ color: #C25A1C; }} .intro {{ max-width: 230mm; }}
</style></head><body>
<p style="font-family:Consolas,monospace;color:#2560C9;font-size:9pt;letter-spacing:.1em">VLSI LAB · PROJECT 11093 · QUADPIX</p>
<h1>QuadPix RTL Schematics</h1>
<p class="intro">Every module of <code>rtl/</code> as the circuit Yosys builds from the RTL before technology mapping: registers
(<code>$dff</code>, <code>$adff</code> with asynchronous reset), multiplexers, adders, comparators, logic, memories and
sub-module instances (boxes). Buses are drawn as single wires with their width. Generated by <code>tools/schematics.py</code>
from the RTL in this commit; skeleton blocks are drawn as they are today (outputs tied off).
How to read them: inputs on the left, outputs on the right; <code>$adff</code> boxes are the registers; every
<code>if/else</code> becomes a chain of multiplexers, so large blocks look dense. For reading, start with the
hand-laid top level below and the block diagrams of the microarchitecture document (docs/uarch_spec.pdf);
use these generated drawings to check what the code really builds.</p>
<section><h2>Top level</h2><h3>quadpix_top (drawn)</h3><p class="role">Top level, laid out by hand for reading; names as in rtl/quadpix_top.sv (tools/schematic_top.py)</p>
<div class="plate"><img src="figs/schem_top.svg" alt="Top-level schematic of quadpix_top"></div></section>
{''.join(body)}</body></html>"""


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    tmp = tempfile.mkdtemp(prefix="qpx_schem_")
    files = prepare(tmp)
    only = sys.argv[1:]
    rows = []
    for mod, grp, role, sec in MODULES:
        if only and mod not in only:
            continue
        cells, err = build(tmp, files, mod)
        print(f"{mod:20s} {'ok' if not err else 'FAILED: ' + err}", flush=True)
        rows.append((mod, grp, role, sec, cells, err))
    if not only:
        open(os.path.join(ROOT, "docs", "schematics.html"), "w", encoding="utf-8").write(page(rows))
        print("wrote docs/schematics.html")
