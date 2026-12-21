// ============================================================================
// tb_top_smoke.sv - quadpix_top through its APB port (no image data yet)
// Run: make -C rtl test_smoke
// Checks: ID value, reset values, RW registers with PSTRB, PSLVERR on an
// unmapped / misaligned address and on a write to a RO register, W1C on
// IRQ_STATUS, CTRL EN bits reaching STATUS.GATED through the CDC.
// TODO when the engines exist: START -> BUSY -> DONE -> irq, ENC_OUT_BYTES,
//      CFG_IGNORED on a MODE write while busy (spec §7.3), soft reset.
// ============================================================================
`timescale 1ns/1ps
module tb_top_smoke;
  import quadpix_pkg::*;
  logic pclk = 0, aclk = 0, cclk = 0, presetn = 0, aresetn = 0;
  always #7 pclk = ~pclk;          // ~71 MHz, unrelated to aclk and cclk
  always #3.7 aclk = ~aclk;        // ~135 MHz, AXI-Stream clock
  always #2.5 cclk = ~cclk;        // 200 MHz, core

  logic [11:0] paddr = 0; logic psel = 0, penable = 0, pwrite = 0; logic [31:0] pwdata = 0;
  logic [3:0] pstrb = 0; logic [31:0] prdata; logic pready, pslverr, irq;
  int errors = 0;

  quadpix_top dut (
    .pclk, .presetn, .aclk, .aresetn, .cclk, .test_en(1'b0),
    .paddr, .psel, .penable, .pwrite, .pwdata, .pstrb, .pprot(3'b000), .prdata, .pready, .pslverr, .irq,
    .s_enc_axis_tdata('0), .s_enc_axis_tkeep('0), .s_enc_axis_tvalid(1'b0), .s_enc_axis_tready(),
    .s_enc_axis_tlast(1'b0), .s_enc_axis_tuser(1'b0),
    .m_enc_axis_tdata(), .m_enc_axis_tkeep(), .m_enc_axis_tvalid(), .m_enc_axis_tready(1'b1), .m_enc_axis_tlast(),
    .s_dec_axis_tdata('0), .s_dec_axis_tkeep('0), .s_dec_axis_tvalid(1'b0), .s_dec_axis_tready(), .s_dec_axis_tlast(1'b0),
    .m_dec_axis_tdata(), .m_dec_axis_tkeep(), .m_dec_axis_tvalid(), .m_dec_axis_tready(1'b1),
    .m_dec_axis_tlast(), .m_dec_axis_tuser());

  // one APB transfer: SETUP then ACCESS (zero wait states expected)
  task automatic apb(input bit wr, input logic [11:0] a, input logic [31:0] d, input logic [3:0] s,
                     output logic [31:0] rd, output bit err);
    @(negedge pclk); psel = 1; penable = 0; pwrite = wr; paddr = a; pwdata = d; pstrb = wr ? s : 4'b0;
    @(negedge pclk); penable = 1;
    #1; if (!pready) begin errors++; $display("  FAIL pready low"); end
    rd = prdata; err = pslverr;
    @(negedge pclk); psel = 0; penable = 0;
  endtask

  task automatic expect_rd(input logic [11:0] a, input logic [31:0] exp, input logic [31:0] mask, input string what);
    logic [31:0] d; bit e;
    apb(0, a, 0, 0, d, e);
    if (e || ((d & mask) !== (exp & mask))) begin
      errors++; $display("  FAIL %s: read 0x%08h (err %0d), expected 0x%08h", what, d, e, exp);
    end
  endtask

  task automatic expect_err(input bit wr, input logic [11:0] a, input string what);
    logic [31:0] d; bit e;
    apb(wr, a, 32'hFFFF_FFFF, 4'hF, d, e);
    if (!e) begin errors++; $display("  FAIL %s: PSLVERR expected", what); end
  endtask

  initial begin
    logic [31:0] d; bit e;
    repeat (3) @(negedge pclk); presetn = 1; aresetn = 1; repeat (5) @(negedge pclk);

    expect_rd(REG_ID,       ID_VALUE,      32'hFFFF_FFFF, "ID");
    expect_rd(REG_ENC_MODE, 32'h4,         32'hFFFF_FFFF, "ENC_MODE reset (lossless, pred on)");
    expect_rd(REG_STATUS,   32'h0000_0088, 32'h0000_00FF, "STATUS after reset: both engines gated");

    apb(1, REG_ENC_SIZE, {16'd1080, 16'd1920}, 4'hF, d, e);
    expect_rd(REG_ENC_SIZE, {16'd1080, 16'd1920}, 32'hFFFF_FFFF, "ENC_SIZE write/read");
    apb(1, REG_ENC_SIZE, 32'h0000_00AA, 4'b0001, d, e);          // byte 0 only
    expect_rd(REG_ENC_SIZE, {16'd1080, 16'h07AA}, 32'hFFFF_FFFF, "ENC_SIZE with PSTRB = 0001");
    apb(1, REG_ENC_MODE, 32'hFFFF_FFF9, 4'hF, d, e);             // only [2:0] exist
    expect_rd(REG_ENC_MODE, 32'h1, 32'hFFFF_FFFF, "ENC_MODE keeps only bits [2:0]");

    expect_err(0, 12'h034, "read unmapped 0x034");
    expect_err(0, 12'h005, "misaligned read 0x005");
    expect_err(1, REG_ID,  "write to RO ID");
    expect_err(1, REG_STATUS, "write to RO STATUS");

    apb(1, REG_CTRL, 32'h3, 4'hF, d, e);                          // ENC_EN = DEC_EN = 1
    repeat (10) @(negedge pclk);                                  // through the CDC and back
    expect_rd(REG_STATUS, 32'h0, 32'h0000_0088, "STATUS: GATED cleared after CTRL.EN");
    expect_rd(REG_CTRL,   32'h3, 32'hFFFF_FFFF, "CTRL: START/SRST read as 0");

    apb(1, REG_IRQ_EN, 32'h1F, 4'hF, d, e);
    expect_rd(REG_IRQ_STATUS, 32'h0, 32'hFFFF_FFFF, "IRQ_STATUS empty");
    if (irq !== 1'b0) begin errors++; $display("  FAIL irq high with no event"); end

    if (errors == 0) $display("PASS tb_top_smoke: APB register access through quadpix_top");
    else             $display("FAIL tb_top_smoke: %0d errors", errors);
    $finish;
  end
endmodule
