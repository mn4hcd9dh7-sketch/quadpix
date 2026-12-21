// ============================================================================
// enc_huff.sv - stage E3: code look-up for one (value, length) pair
// Spec: arch_spec §8.6, §9.2.4; uarch Table 1 (E3); decision 6 (fixed ROM)
//                                                       status: DONE, tested (tb_enc_front)
// Four synchronous ROMs (V and C, predictor off and on), all read every
// accepted pair; the pred input picks the set. The ROM output register IS the
// pipeline register of this stage, so a stall simply holds it (en = 0).
// Raw mode: V code = the 8-bit symbol itself, no C code (lenC = 0).
// ROM_DIR is relative to the simulator's working directory (rtl/ when run
// from the Makefile).
// ============================================================================
module enc_huff #(
  parameter ROM_DIR = "../matlab/accel/"
) (
  input  logic        clk,
  input  logic        rst_n,
  input  logic        ce,
  input  logic        pred,          // quasi-static: table set
  input  logic        raw,
  input  logic        in_valid,
  output logic        in_ready,
  input  logic [7:0]  in_val,
  input  logic [8:0]  in_len,        // 1..256
  input  logic        in_last,
  output logic        out_valid,
  input  logic        out_ready,
  output logic [3:0]  out_lenV,      // 1..15 (8 in raw mode)
  output logic [14:0] out_codeV,     // right-aligned
  output logic [3:0]  out_lenC,      // 1..15 (0 in raw mode)
  output logic [14:0] out_codeC,
  output logic        out_last
);
  wire advance = ce && (!out_valid || out_ready);
  assign in_ready = advance;
  wire en = advance && in_valid;
  wire [7:0] addrC = 8'(in_len - 9'd1);

  logic [3:0]  lv0, lv1, lc0, lc1;
  logic [14:0] cv0, cv1, cc0, cc1;
  huff_rom #(.ROM_DIR(ROM_DIR), .ROM_NAME("rom_nopred_V.hex")) u_v0 (.clk(clk), .en(en), .addr(in_val), .len(lv0), .code(cv0));
  huff_rom #(.ROM_DIR(ROM_DIR), .ROM_NAME("rom_nopred_C.hex")) u_c0 (.clk(clk), .en(en), .addr(addrC),  .len(lc0), .code(cc0));
  huff_rom #(.ROM_DIR(ROM_DIR), .ROM_NAME("rom_dpcm_V.hex"))   u_v1 (.clk(clk), .en(en), .addr(in_val), .len(lv1), .code(cv1));
  huff_rom #(.ROM_DIR(ROM_DIR), .ROM_NAME("rom_dpcm_C.hex"))   u_c1 (.clk(clk), .en(en), .addr(addrC),  .len(lc1), .code(cc1));

  logic [7:0] val_q;
  logic       raw_q;
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin
      out_valid <= 1'b0; out_last <= 1'b0; val_q <= '0; raw_q <= 1'b0;
    end else if (advance) begin
      out_valid <= in_valid;
      if (in_valid) begin out_last <= in_last; val_q <= in_val; raw_q <= raw; end
    end

  always_comb begin
    if (raw_q) begin
      out_lenV = 4'd8;  out_codeV = {7'd0, val_q};
      out_lenC = 4'd0;  out_codeC = '0;
    end else if (pred) begin
      out_lenV = lv1;   out_codeV = cv1;
      out_lenC = lc1;   out_codeC = cc1;
    end else begin
      out_lenV = lv0;   out_codeV = cv0;
      out_lenC = lc0;   out_codeC = cc0;
    end
  end
endmodule
