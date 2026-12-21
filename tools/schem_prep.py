import re, os, sys, glob
src, dst = sys.argv[1], sys.argv[2]
files = ['quadpix_pkg.sv'] + sorted(glob.glob('common/*.sv')) + ['mem/huff_rom.sv'] + sorted(glob.glob('ctrl/*.sv')) + sorted(glob.glob('enc/*.sv')) + sorted(glob.glob('dec/*.sv')) + ['quadpix_top.sv']
for f in files:
    s = open(os.path.join(src, f)).read()
    s = re.sub(r'(module\s+\w+)\s*\n\s*import\s+quadpix_pkg::\*;\s*\n', r'import quadpix_pkg::*;\n\1\n', s)
    s = re.sub(r"\b(step_e|err_e|state_e)'\(", '(', s)
    s = re.sub(r'(?<!\} )\bstep_e\b(?!;)', 'logic [1:0]', s)
    s = re.sub(r'(?<!\} )\berr_e\b(?!;)', 'logic [3:0]', s)
    # enum constants -> numbers (Yosys cannot resolve them inside package functions)
    vals = {'STEP_LOSSLESS': "2'd0", 'STEP_3': "2'd1", 'STEP_4': "2'd2", 'STEP_RAW': "2'd3"}
    for k, v in vals.items():
        s = re.sub(r'\b' + k + r'\b(?!\s*=)', v, s)
    if f == 'enc/enc_predq.sv':      # Yosys: call package functions through local wrappers
        s = s.replace('  wire [7:0]        p  =', '''  function automatic logic signed [8:0] q_w(input logic signed [9:0] rr, input logic [1:0] ss); q_w = quantize(rr, ss); endfunction
  function automatic logic [7:0] r_w(input logic [7:0] pp, input logic signed [8:0] qq, input logic [1:0] ss); r_w = reconstruct(pp, qq, ss); endfunction
  wire [7:0]        p  =''')
        s = s.replace('quantize(r, step)', 'q_w(r, step)').replace('reconstruct(p, q, step)', 'r_w(p, q, step)')
    os.makedirs(os.path.dirname(os.path.join(dst, f)) or dst, exist_ok=True)
    open(os.path.join(dst, f), 'w').write(s)
print(' '.join(files))
