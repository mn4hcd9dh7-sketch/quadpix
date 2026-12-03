// ============================================================================
// quadpix_top.sv - top-level port skeleton (no logic yet)
// Ports follow docs/arch_spec.html, Table 2. Sub-blocks are listed as TODOs in
// the order of docs/uarch_plan.html, Listing 1.
// ============================================================================
module quadpix_top
  import quadpix_pkg::*;
(
  // clocks and resets
  input  logic              pclk,
  input  logic              presetn,
  input  logic              aclk,
  input  logic              aresetn,

  // APB4 slave (pclk)
  input  logic [11:0]       paddr,
  input  logic              psel,
  input  logic              penable,
  input  logic              pwrite,
  input  logic [31:0]       pwdata,
  input  logic [3:0]        pstrb,
  input  logic [2:0]        pprot,
  output logic [31:0]       prdata,
  output logic              pready,
  output logic              pslverr,

  // interrupt (pclk)
  output logic              irq,

  // encoder input: pixels (aclk)
  input  logic [AXIS_W-1:0] s_enc_axis_tdata,
  input  logic              s_enc_axis_tvalid,
  output logic              s_enc_axis_tready,
  input  logic              s_enc_axis_tlast,
  input  logic              s_enc_axis_tuser,     // start of frame

  // encoder output: compressed bytes (aclk)
  output logic [AXIS_W-1:0] m_enc_axis_tdata,
  output logic [AXIS_W/8-1:0] m_enc_axis_tkeep,
  output logic              m_enc_axis_tvalid,
  input  logic              m_enc_axis_tready,
  output logic              m_enc_axis_tlast,

  // decoder input: compressed bytes (aclk)
  input  logic [AXIS_W-1:0] s_dec_axis_tdata,
  input  logic [AXIS_W/8-1:0] s_dec_axis_tkeep,
  input  logic              s_dec_axis_tvalid,
  output logic              s_dec_axis_tready,
  input  logic              s_dec_axis_tlast,

  // decoder output: pixels (aclk)
  output logic [AXIS_W-1:0] m_dec_axis_tdata,
  output logic              m_dec_axis_tvalid,
  input  logic              m_dec_axis_tready,
  output logic              m_dec_axis_tlast,
  output logic              m_dec_axis_tuser      // start of frame
);

  // TODO quadpix_apb_regs  : APB4 slave, register file, IRQ        (pclk)
  // TODO quadpix_cdc       : toggle sync START/SRST, 2-FF status    (pclk <-> aclk)
  // TODO quadpix_clk_ctrl  : clock gates, throttle ce, soft resets (aclk)
  // TODO quadpix_enc       : unpack, predq, rle, huff, pack, fifo, ctrl
  // TODO quadpix_dec       : fifo, bitread, huff, runexp, invpq, pack, ctrl

  // Safe idle values until the sub-blocks exist.
  assign prdata            = '0;
  assign pready            = 1'b1;
  assign pslverr           = 1'b0;
  assign irq               = 1'b0;
  assign s_enc_axis_tready = 1'b0;
  assign m_enc_axis_tdata  = '0;
  assign m_enc_axis_tkeep  = '0;
  assign m_enc_axis_tvalid = 1'b0;
  assign m_enc_axis_tlast  = 1'b0;
  assign s_dec_axis_tready = 1'b0;
  assign m_dec_axis_tdata  = '0;
  assign m_dec_axis_tvalid = 1'b0;
  assign m_dec_axis_tlast  = 1'b0;
  assign m_dec_axis_tuser  = 1'b0;

endmodule
