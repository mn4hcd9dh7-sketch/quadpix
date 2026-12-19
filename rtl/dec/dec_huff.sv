// ============================================================================
// dec_huff.sv - stage D1: canonical Huffman decoder, one code word per cycle
// Spec: arch_spec §9.3.3 (Figure 38); errors §7.7 codes 11-13; uarch_spec §4.2
//                                                       status: DONE, tested (tb_quadpix_dec)
// Tables    : per (predictor off/on) x (V value, C length): count[l], first[l], base[l]
//             for l = 1..15 and the 256 symbols sorted by (length, value). Exported from
//             the encoder ROMs by tools/export_dec_tables.py (dec_<mode>_<T>_{lim,sym}.hex).
// Decode    : for every l: k_l = peek[14 -: l] - first[l]; match_l = 0 <= k_l < count[l];
//             l = shortest match; symbol = sym[base[l] + k_l]. No match -> code 11.
//             Combinational from the window to 'consume': critical path 2.
// Registers : phase (V or C next), val (value already decoded), rem (pixels not yet
//             covered by a decoded run), loaded, pair register (out_*), stop.
// Rules     : decode only while go && rem != 0: the zero padding at the end of the
//             stream also looks like code words (uarch R5).
//             V : take l bits, val <= symbol, phase <= C
//             C : when the pair register is free: len = symbol + 1; len > rem -> code 12;
//                 else pair (val, len), rem -= len, phase <= V
//             raw: 8 bits = one pixel, len 1
//             more bits needed but stream_end -> code 13 (Huffman and raw)
// Errors are 1-clock pulses; D1 then stops. 'start' is taken on any clock.
// ============================================================================
module dec_huff
  import quadpix_pkg::*;
#(
  parameter ROM_DIR = "../matlab/accel/"
) (
  input  logic        clk,
  input  logic        rst_n,
  input  logic        ce,
  input  logic        start,
  input  logic        go,             // from dec_ctrl: header parsed, settings latched
  input  logic [31:0] npix,           // width * height: decoding stops when it is covered
  input  logic        pred,           // table set (from the header)
  input  logic        raw,
  // bit window from dec_bitread
  input  logic [14:0] peek,
  input  logic [4:0]  peek_bits,
  input  logic        stream_end,
  output logic        consume,
  output logic [3:0]  consume_n,
  // pairs to dec_runexp
  output logic        out_valid,
  input  logic        out_ready,
  output logic [7:0]  out_val,
  output logic [8:0]  out_len,        // 1..256
  // errors (1-cycle pulses)
  output logic        err_valid,
  output err_e        err_code
);
  // ------------------------------------------------------------ tables (4 sets)
  logic [39:0] lim [4][16];           // {count[11:0], first[15:0], base[11:0]}
  logic [7:0]  sym [4][256];
  // set index = {pred, phase}: 0 nopred V, 1 nopred C, 2 dpcm V, 3 dpcm C
`ifdef YOSYS
  initial begin
    $readmemh({ROM_DIR, "dec_nopred_V_lim.hex"}, lim[0]); $readmemh({ROM_DIR, "dec_nopred_V_sym.hex"}, sym[0]);
    $readmemh({ROM_DIR, "dec_nopred_C_lim.hex"}, lim[1]); $readmemh({ROM_DIR, "dec_nopred_C_sym.hex"}, sym[1]);
    $readmemh({ROM_DIR, "dec_dpcm_V_lim.hex"},   lim[2]); $readmemh({ROM_DIR, "dec_dpcm_V_sym.hex"},   sym[2]);
    $readmemh({ROM_DIR, "dec_dpcm_C_lim.hex"},   lim[3]); $readmemh({ROM_DIR, "dec_dpcm_C_sym.hex"},   sym[3]);
  end
`else
  logic [39:0] lim_t [16];
  logic [7:0]  sym_t [256];
  initial begin
    string names [4];
    names[0] = "dec_nopred_V"; names[1] = "dec_nopred_C"; names[2] = "dec_dpcm_V"; names[3] = "dec_dpcm_C";
    for (int t = 0; t < 4; t++) begin
      string f;
      f = {ROM_DIR, names[t], "_lim.hex"}; $readmemh(f, lim_t);
      if (lim_t[0] === 40'bx) $fatal(1, "dec_huff: could not read %s (run tools/export_dec_tables.py)", f);
      f = {ROM_DIR, names[t], "_sym.hex"}; $readmemh(f, sym_t);
      for (int i = 0; i < 16; i++)  lim[t][i] = lim_t[i];
      for (int i = 0; i < 256; i++) sym[t][i] = sym_t[i];
    end
  end
`endif

  // ------------------------------------------------------------ state
  logic       phase, loaded, stop;    // phase: 0 = V word next, 1 = C word next
  logic [7:0] val;
  logic [31:0] rem;
  wire  [1:0] set = {pred, phase};

  // ------------------------------------------------------------ canonical decode (combinational)
  logic        found;
  logic [3:0]  len;
  logic [7:0]  symbol;
  always_comb begin
    logic [15:0] code, first, k;
    logic [11:0] count, base;
    found = 1'b0; len = 4'd0; symbol = 8'd0;
    for (int l = 15; l >= 1; l--) begin           // descending, so the shortest match wins
      code  = {1'b0, peek} >> (15 - l);
      {count, first, base} = lim[set][l];
      k     = code - first;
      if (code >= first && k < {4'd0, count}) begin
        found = 1'b1; len = 4'(l); symbol = sym[set][8'(base + k[11:0])];
      end
    end
  end

  // ------------------------------------------------------------ control
  wire slot    = !out_valid || out_ready;          // out_ready (D2 in_ready) contains ce
  wire run     = go && loaded && ce && !stop && (rem != 32'd0);
  wire [8:0] clen = {1'b0, symbol} + 9'd1;
  // what happens this clock
  wire raw_go   = run && raw && (peek_bits >= 5'd8) && slot;
  wire raw_end  = run && raw && (peek_bits < 5'd8) && stream_end;
  wire h_nomatch= run && !raw && !found;
  wire h_short  = run && !raw && found && ({1'b0, len} > peek_bits);
  wire h_end    = h_short && stream_end;
  wire h_ok     = run && !raw && found && !h_short;
  wire v_go     = h_ok && !phase;
  wire c_go     = h_ok && phase && slot;
  wire c_over   = c_go && ({23'd0, clen} > rem);

  assign consume   = raw_go || v_go || (c_go && !c_over);
  assign consume_n = raw_go ? 4'd8 : len;

  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin
      phase <= 1'b0; loaded <= 1'b0; stop <= 1'b0; val <= '0; rem <= '0;
      out_valid <= 1'b0; out_val <= '0; out_len <= '0; err_valid <= 1'b0; err_code <= ERR_NONE;
    end else if (start) begin
      phase <= 1'b0; loaded <= 1'b0; stop <= 1'b0; rem <= '0;
      out_valid <= 1'b0; err_valid <= 1'b0; err_code <= ERR_NONE;
    end else begin
      err_valid <= 1'b0;
      if (go && !loaded) begin rem <= npix; loaded <= 1'b1; end
      if (out_valid && out_ready) out_valid <= 1'b0;
      if (raw_go) begin
        out_valid <= 1'b1; out_val <= peek[14:7]; out_len <= 9'd1; rem <= rem - 32'd1;
      end
      if (v_go) begin val <= symbol; phase <= 1'b1; end
      if (c_go && !c_over) begin
        out_valid <= 1'b1; out_val <= val; out_len <= clen; rem <= rem - {23'd0, clen}; phase <= 1'b0;
      end
      if (raw_end || h_end) begin err_valid <= 1'b1; err_code <= ERR_DEC_TRUNCATED;    stop <= 1'b1; end
      if (h_nomatch)        begin err_valid <= 1'b1; err_code <= ERR_DEC_BAD_CODE;     stop <= 1'b1; end
      if (c_over)           begin err_valid <= 1'b1; err_code <= ERR_DEC_RUN_OVERFLOW; stop <= 1'b1; end
    end
endmodule
