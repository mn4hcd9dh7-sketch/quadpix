// ============================================================================
// quadpix_top.sv - QuadPix top level: ports, clocks/resets, control, 4 stream
//                  FIFOs, encoder and decoder engines
// Spec: arch_spec §4 (Figure 2, Table 2 ports), §8.7.4; decisions 2026-12-05
//       #1 (three clock domains), #7 (64 x 32 FIFOs), #13 (TKEEP on all ports)
//                                                       status: WIRED
// Clock domains (spec §8.7.4, v0.3.2):
//   pclk - APB, register file, IRQ
//   aclk - the four AXI4-Stream ports (stream side of the FIFOs)
//   cclk - the QuadPix core: CDC to pclk, clock control, both engines,
//          core side of the FIFOs
// ASYNC = 1 (default, ASYNC_AXI): the four stream FIFOs are asynchronous
//   (Gray pointers, 2-FF synchronizers), so aclk and cclk are unrelated.
// ASYNC = 0: synchronous FIFOs; then cclk MUST be the same clock as aclk
//   (tie both pins to one clock net).
// Resets: no new pin; aresetn is synchronized into aclk and into cclk.
// Stream FIFOs: the core side runs on the UNGATED core clock and moves data
// only when the engine's ce = 1 (on/off cannot trap data, uarch R8). The
// engine reset clears BOTH sides of both FIFOs of that engine (uarch R2, R3).
// ============================================================================
module quadpix_top
  import quadpix_pkg::*;
#(
  parameter     ROM_DIR = "../matlab/accel/",
  parameter bit ASYNC   = ASYNC_AXI             // stream FIFOs: 0 sync, 1 async (spec §8.7.4)
) (
  // clocks and resets
  input  logic              pclk,
  input  logic              presetn,
  input  logic              aclk,
  input  logic              aresetn,              // resets the stream side and the core
  input  logic              cclk,                 // core clock (spec §4.1, §8.7.4)
  input  logic              test_en,              // scan: tie to 0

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
  output logic              irq,

  // encoder input: pixels (aclk)
  input  logic [AXIS_W-1:0]   s_enc_axis_tdata,
  input  logic [AXIS_W/8-1:0] s_enc_axis_tkeep,
  input  logic                s_enc_axis_tvalid,
  output logic                s_enc_axis_tready,
  input  logic                s_enc_axis_tlast,
  input  logic                s_enc_axis_tuser,   // start of frame
  // encoder output: compressed bytes (aclk)
  output logic [AXIS_W-1:0]   m_enc_axis_tdata,
  output logic [AXIS_W/8-1:0] m_enc_axis_tkeep,
  output logic                m_enc_axis_tvalid,
  input  logic                m_enc_axis_tready,
  output logic                m_enc_axis_tlast,
  // decoder input: compressed bytes (aclk)
  input  logic [AXIS_W-1:0]   s_dec_axis_tdata,
  input  logic [AXIS_W/8-1:0] s_dec_axis_tkeep,
  input  logic                s_dec_axis_tvalid,
  output logic                s_dec_axis_tready,
  input  logic                s_dec_axis_tlast,
  // decoder output: pixels (aclk)
  output logic [AXIS_W-1:0]   m_dec_axis_tdata,
  output logic [AXIS_W/8-1:0] m_dec_axis_tkeep,
  output logic                m_dec_axis_tvalid,
  input  logic                m_dec_axis_tready,
  output logic                m_dec_axis_tlast,
  output logic                m_dec_axis_tuser    // start of frame
);
  // ------------------------------------------------------------ clocks, resets
  logic prst_n, arst_n, crst_n;
  reset_sync u_rs_p (.clk(pclk), .rst_n_in(presetn), .rst_n_out(prst_n));
  reset_sync u_rs_a (.clk(aclk), .rst_n_in(aresetn), .rst_n_out(arst_n));
  reset_sync u_rs_c (.clk(cclk), .rst_n_in(aresetn), .rst_n_out(crst_n));

  // ------------------------------------------------------------ register file
  step_e       cfg_enc_step;
  logic        cfg_enc_pred;
  logic [15:0] cfg_enc_width, cfg_enc_height;
  logic [3:0]  cfg_clk_div;
  logic        p_enc_en, p_dec_en, p_enc_start, p_dec_start, p_enc_srst, p_dec_srst;
  logic        p_enc_busy, p_enc_done, p_enc_err, p_enc_gated, p_enc_expanded;
  logic        p_dec_busy, p_dec_done, p_dec_err, p_dec_gated;
  logic        ev_enc_done, ev_enc_err, ev_dec_done, ev_dec_err;
  err_e        enc_err_code, dec_err_code;
  logic [31:0] enc_out_bytes, enc_cycles, dec_cycles;
  logic [15:0] dec_width, dec_height;
  logic [7:0]  dec_mode;

  quadpix_apb_regs u_regs (
    .pclk, .presetn(prst_n), .paddr, .psel, .penable, .pwrite, .pwdata, .pstrb, .pprot,
    .prdata, .pready, .pslverr, .irq,
    .cfg_enc_step, .cfg_enc_pred, .cfg_enc_width, .cfg_enc_height, .cfg_clk_div,
    .ctl_enc_en(p_enc_en), .ctl_dec_en(p_dec_en), .ctl_enc_start(p_enc_start),
    .ctl_dec_start(p_dec_start), .ctl_enc_srst(p_enc_srst), .ctl_dec_srst(p_dec_srst),
    .st_enc_busy(p_enc_busy), .st_enc_done(p_enc_done), .st_enc_err(p_enc_err),
    .st_enc_gated(p_enc_gated), .st_enc_expanded(p_enc_expanded),
    .st_dec_busy(p_dec_busy), .st_dec_done(p_dec_done), .st_dec_err(p_dec_err), .st_dec_gated(p_dec_gated),
    .ev_enc_done, .ev_enc_err, .ev_dec_done, .ev_dec_err,
    .res_enc_err_code(enc_err_code), .res_dec_err_code(dec_err_code),
    .res_enc_out_bytes(enc_out_bytes), .res_enc_cycles(enc_cycles), .res_dec_cycles(dec_cycles),
    .res_dec_width(dec_width), .res_dec_height(dec_height), .res_dec_mode(dec_mode));

  // ------------------------------------------------------------ CDC pclk <-> core
  logic c_enc_start, c_dec_start, c_enc_srst, c_dec_srst, c_enc_en, c_dec_en;
  logic c_enc_busy, c_enc_done, c_enc_err, c_enc_gated, c_enc_expanded;
  logic c_dec_busy, c_dec_done, c_dec_err, c_dec_gated;

  quadpix_cdc u_cdc (
    .pclk, .presetn(prst_n), .aclk(cclk), .aresetn(crst_n),
    .p_enc_start, .p_dec_start, .p_enc_srst, .p_dec_srst, .p_enc_en, .p_dec_en,
    .a_enc_start(c_enc_start), .a_dec_start(c_dec_start), .a_enc_srst(c_enc_srst),
    .a_dec_srst(c_dec_srst), .a_enc_en(c_enc_en), .a_dec_en(c_dec_en),
    .a_enc_busy(c_enc_busy), .a_enc_done(c_enc_done), .a_enc_err(c_enc_err),
    .a_enc_gated(c_enc_gated), .a_enc_expanded(c_enc_expanded),
    .a_dec_busy(c_dec_busy), .a_dec_done(c_dec_done), .a_dec_err(c_dec_err), .a_dec_gated(c_dec_gated),
    .p_enc_busy, .p_enc_done, .p_enc_err, .p_enc_gated, .p_enc_expanded,
    .p_dec_busy, .p_dec_done, .p_dec_err, .p_dec_gated,
    .p_enc_done_ev(ev_enc_done), .p_enc_err_ev(ev_enc_err), .p_dec_done_ev(ev_dec_done), .p_dec_err_ev(ev_dec_err));

  // ------------------------------------------------------------ clock control (core)
  logic enc_clk, dec_clk, enc_ce, dec_ce, enc_rst_n, dec_rst_n, enc_start, dec_start;
  quadpix_clk_ctrl u_clk (
    .aclk(cclk), .aresetn(crst_n), .test_en, .enc_en(c_enc_en), .dec_en(c_dec_en),
    .clk_div(cfg_clk_div), .enc_srst(c_enc_srst), .dec_srst(c_dec_srst),
    .enc_start_in(c_enc_start), .dec_start_in(c_dec_start), .enc_start, .dec_start,
    .enc_clk, .dec_clk, .enc_ce, .dec_ce, .enc_rst_n, .dec_rst_n,
    .enc_gated(c_enc_gated), .dec_gated(c_dec_gated));

  // engine resets, seen from the stream (aclk) side of the FIFOs
  logic enc_arst_n, dec_arst_n;
  reset_sync u_rs_ea (.clk(aclk), .rst_n_in(enc_rst_n & arst_n), .rst_n_out(enc_arst_n));
  reset_sync u_rs_da (.clk(aclk), .rst_n_in(dec_rst_n & arst_n), .rst_n_out(dec_arst_n));

  // ------------------------------------------------------------ stream FIFOs (design rule 1)
  // entry = {tuser, tlast, tkeep, tdata}
  // nets (wire, not logic) so a testbench can force them
  wire         ei_valid, ei_ready, ei_last, ei_user; wire [31:0] ei_data; wire [3:0] ei_keep;
  wire         eo_valid, eo_ready, eo_last;          wire [31:0] eo_data; wire [3:0] eo_keep;
  wire         di_valid, di_ready, di_last;          wire [31:0] di_data; wire [3:0] di_keep;
  wire         do_valid, do_ready, do_last, do_user; wire [31:0] do_data; wire [3:0] do_keep;

  stream_fifo #(.WIDTH(38), .DEPTH(FIFO_DEPTH), .ASYNC(ASYNC)) u_fifo_enc_in (
    .wclk(aclk), .wrst_n(enc_arst_n), .wr_valid(s_enc_axis_tvalid), .wr_ready(s_enc_axis_tready),
    .wr_data({s_enc_axis_tuser, s_enc_axis_tlast, s_enc_axis_tkeep, s_enc_axis_tdata}),
    .rclk(cclk), .rrst_n(enc_rst_n), .rd_valid(ei_valid), .rd_ready(ei_ready),
    .rd_data({ei_user, ei_last, ei_keep, ei_data}));

  stream_fifo #(.WIDTH(37), .DEPTH(FIFO_DEPTH), .ASYNC(ASYNC)) u_fifo_enc_out (
    .wclk(cclk), .wrst_n(enc_rst_n), .wr_valid(eo_valid), .wr_ready(eo_ready),
    .wr_data({eo_last, eo_keep, eo_data}),
    .rclk(aclk), .rrst_n(enc_arst_n), .rd_valid(m_enc_axis_tvalid), .rd_ready(m_enc_axis_tready),
    .rd_data({m_enc_axis_tlast, m_enc_axis_tkeep, m_enc_axis_tdata}));

  stream_fifo #(.WIDTH(37), .DEPTH(FIFO_DEPTH), .ASYNC(ASYNC)) u_fifo_dec_in (
    .wclk(aclk), .wrst_n(dec_arst_n), .wr_valid(s_dec_axis_tvalid), .wr_ready(s_dec_axis_tready),
    .wr_data({s_dec_axis_tlast, s_dec_axis_tkeep, s_dec_axis_tdata}),
    .rclk(cclk), .rrst_n(dec_rst_n), .rd_valid(di_valid), .rd_ready(di_ready),
    .rd_data({di_last, di_keep, di_data}));

  stream_fifo #(.WIDTH(38), .DEPTH(FIFO_DEPTH), .ASYNC(ASYNC)) u_fifo_dec_out (
    .wclk(cclk), .wrst_n(dec_rst_n), .wr_valid(do_valid), .wr_ready(do_ready),
    .wr_data({do_user, do_last, do_keep, do_data}),
    .rclk(aclk), .rrst_n(dec_arst_n), .rd_valid(m_dec_axis_tvalid), .rd_ready(m_dec_axis_tready),
    .rd_data({m_dec_axis_tuser, m_dec_axis_tlast, m_dec_axis_tkeep, m_dec_axis_tdata}));
  // A synchronous FIFO (ASYNC = 0) uses only wclk and wrst_n: correct only
  // when cclk = aclk. Its stream-side reset (enc_arst_n) is the engine reset too.
  // Engine reset across the crossing (ASYNC = 1): enc_rst_n (cclk) asserts the
  // stream-side reset asynchronously through u_rs_ea, so both sides of a FIFO
  // enter reset together; each side leaves it on its own clock. The side that
  // leaves first sees the other side's pointer still at 0 (rtl/README.md rule 9).

  // ------------------------------------------------------------ engines
  quadpix_enc #(.ROM_DIR(ROM_DIR)) u_enc (
    .clk(enc_clk), .rst_n(enc_rst_n), .ce(enc_ce), .start(enc_start),
    .cfg_step(cfg_enc_step), .cfg_pred(cfg_enc_pred), .cfg_width(cfg_enc_width), .cfg_height(cfg_enc_height),
    .s_valid(ei_valid), .s_ready(ei_ready), .s_data(ei_data), .s_keep(ei_keep), .s_last(ei_last), .s_user(ei_user),
    .m_valid(eo_valid), .m_ready(eo_ready), .m_data(eo_data), .m_keep(eo_keep), .m_last(eo_last),
    .busy(c_enc_busy), .done(c_enc_done), .err(c_enc_err), .err_code(enc_err_code),
    .expanded(c_enc_expanded), .out_bytes(enc_out_bytes), .cycles(enc_cycles));

  quadpix_dec #(.ROM_DIR(ROM_DIR)) u_dec (
    .clk(dec_clk), .rst_n(dec_rst_n), .ce(dec_ce), .start(dec_start),
    .s_valid(di_valid), .s_ready(di_ready), .s_data(di_data), .s_keep(di_keep), .s_last(di_last),
    .m_valid(do_valid), .m_ready(do_ready), .m_data(do_data), .m_keep(do_keep), .m_last(do_last), .m_user(do_user),
    .busy(c_dec_busy), .done(c_dec_done), .err(c_dec_err), .err_code(dec_err_code),
    .res_width(dec_width), .res_height(dec_height), .res_mode(dec_mode), .cycles(dec_cycles));
endmodule
