// ============================================================================
// quadpix_apb_regs.sv - APB4 slave, register file and interrupt  (pclk domain)
// Spec: arch_spec §6 (Table 7 register map), §7.3-7.4, §8.1, §8.3, §9.1.2
//                                                       status: WRITTEN, untested
// Behaviour
//  - Zero wait states (PREADY = 1). The write happens in the ACCESS cycle.
//  - PSLVERR = 1 for: unmapped offset, PADDR[1:0] != 0, write to a RO register.
//  - PSTRB is honoured on every writable register.
//  - CTRL[5:2] (ENC/DEC START, ENC/DEC SRST) are write-1 pulses, read as 0.
//  - ENC_MODE, ENC_SIZE (encoder) and CLK_DIV (both engines) are RW*: a write
//    while the engine is busy - or while a START is still crossing to aclk -
//    is ignored and sets STATUS.CFG_IGNORED and IRQ_STATUS.CFG_IGNORED.
//  - IRQ_STATUS bits are set by rising edges of DONE / ERR (already
//    synchronized to pclk by quadpix_cdc) and cleared by writing 1 (W1C).
//  - irq = |(IRQ_STATUS & IRQ_EN), registered.
//
// Inputs named res_* come from aclk WITHOUT synchronizers: they are only
// stable (and only read by software) while DONE or ERR is set (spec §8.7.3).
//
// TODO (open points, see rtl/README.md "Decisions to confirm"):
//  - reset value of ENC_EN / DEC_EN (0 here: engines off until enabled)
//  - CFG_IGNORED cleared by the next ENC_START (chosen here) or only by W1C?
//  - START while EN = 0: today the pulse is lost; flag it as CFG_IGNORED?
// Verification to write: tb_apb_regs.sv - every register read/write, PSTRB,
// PSLVERR cases, write-while-busy, W1C, irq; plus APB protocol assertions.
// ============================================================================
module quadpix_apb_regs
  import quadpix_pkg::*;
(
  input  logic        pclk,
  input  logic        presetn,
  // APB4 slave
  input  logic [11:0] paddr,
  input  logic        psel,
  input  logic        penable,
  input  logic        pwrite,
  input  logic [31:0] pwdata,
  input  logic [3:0]  pstrb,
  input  logic [2:0]  pprot,          // ignored
  output logic [31:0] prdata,
  output logic        pready,
  output logic        pslverr,
  output logic        irq,
  // configuration -> engines (quasi-static, sampled in aclk at START)
  output step_e       cfg_enc_step,
  output logic        cfg_enc_pred,
  output logic [15:0] cfg_enc_width,
  output logic [15:0] cfg_enc_height,
  output logic [3:0]  cfg_clk_div,
  // control -> quadpix_cdc
  output logic        ctl_enc_en,      // level
  output logic        ctl_dec_en,      // level
  output logic        ctl_enc_start,   // 1-cycle pulses
  output logic        ctl_dec_start,
  output logic        ctl_enc_srst,
  output logic        ctl_dec_srst,
  // status <- quadpix_cdc (synchronized to pclk)
  input  logic        st_enc_busy, st_enc_done, st_enc_err, st_enc_gated, st_enc_expanded,
  input  logic        st_dec_busy, st_dec_done, st_dec_err, st_dec_gated,
  // results <- engines (aclk, quasi-static: valid while DONE / ERR)
  input  err_e        res_enc_err_code,
  input  err_e        res_dec_err_code,
  input  logic [31:0] res_enc_out_bytes,
  input  logic [31:0] res_enc_cycles,
  input  logic [31:0] res_dec_cycles,
  input  logic [15:0] res_dec_width,
  input  logic [15:0] res_dec_height,
  input  logic [7:0]  res_dec_mode
);
  // ---------------------------------------------------------------- decode
  wire setup_ph  = psel & ~penable;
  wire access_ph = psel &  penable;
  wire wr = access_ph &  pwrite;
  wire rd = access_ph & ~pwrite;

  logic mapped, writable;
  always_comb begin
    mapped = (paddr[1:0] == 2'b00);
    unique case (paddr)
      REG_ID, REG_STATUS, REG_ENC_OUT_BYTES, REG_DEC_SIZE, REG_DEC_MODE,
      REG_ENC_CYCLES, REG_DEC_CYCLES:                       writable = 1'b0;
      REG_CTRL, REG_ENC_MODE, REG_ENC_SIZE, REG_CLK_DIV,
      REG_IRQ_EN, REG_IRQ_STATUS:                           writable = 1'b1;
      default: begin mapped = 1'b0;                         writable = 1'b0; end
    endcase
  end

  assign pready  = 1'b1;
  assign pslverr = access_ph & (~mapped | (pwrite & ~writable));
  wire   wr_ok   = wr & mapped & writable;

  function automatic logic [31:0] strb(input logic [31:0] old, input logic [31:0] nw, input logic [3:0] s);
    for (int b = 0; b < 4; b++) strb[8*b +: 8] = s[b] ? nw[8*b +: 8] : old[8*b +: 8];
  endfunction

  // ---------------------------------------------------------- start pending
  // START takes ~3 pclk to show up as BUSY; block config writes meanwhile.
  logic enc_start_pend, dec_start_pend;
  logic enc_done_q, enc_err_q, dec_done_q, dec_err_q;     // for edge detection
  wire  enc_done_rise = st_enc_done & ~enc_done_q;
  wire  enc_err_rise  = st_enc_err  & ~enc_err_q;
  wire  dec_done_rise = st_dec_done & ~dec_done_q;
  wire  dec_err_rise  = st_dec_err  & ~dec_err_q;
  wire  enc_lock = st_enc_busy | enc_start_pend;
  wire  any_lock = enc_lock | st_dec_busy | dec_start_pend;

  // ---------------------------------------------------------- registers
  logic [31:0] ctrl_q, mode_q, size_q, clkdiv_q, irq_en_q, irq_st_q;
  logic        cfg_ignored;

  wire w_ctrl   = wr_ok & (paddr == REG_CTRL);
  wire w_mode   = wr_ok & (paddr == REG_ENC_MODE);
  wire w_size   = wr_ok & (paddr == REG_ENC_SIZE);
  wire w_clkdiv = wr_ok & (paddr == REG_CLK_DIV);
  wire w_irq_en = wr_ok & (paddr == REG_IRQ_EN);
  wire w_irq_st = wr_ok & (paddr == REG_IRQ_STATUS);

  wire [31:0] ctrl_w = strb(32'h0, pwdata, pstrb);
  wire ignore_cfg = ((w_mode | w_size) & enc_lock) | (w_clkdiv & any_lock);

  always_ff @(posedge pclk or negedge presetn)
    if (!presetn) begin
      ctrl_q   <= '0;                                       // TODO: reset value of EN bits
      mode_q   <= 32'h0000_0004;                            // STEP = lossless, PRED_EN = 1
      size_q   <= '0;
      clkdiv_q <= '0;
      irq_en_q <= '0;
      irq_st_q <= '0;
      cfg_ignored <= 1'b0;
      {ctl_enc_start, ctl_dec_start, ctl_enc_srst, ctl_dec_srst} <= '0;
      {enc_start_pend, dec_start_pend} <= '0;
      {enc_done_q, enc_err_q, dec_done_q, dec_err_q} <= '0;
    end else begin
      // pulses last one pclk cycle
      {ctl_enc_start, ctl_dec_start, ctl_enc_srst, ctl_dec_srst} <= '0;
      {enc_done_q, enc_err_q, dec_done_q, dec_err_q} <= {st_enc_done, st_enc_err, st_dec_done, st_dec_err};

      if (w_ctrl) begin
        if (pstrb[0]) ctrl_q[1:0] <= pwdata[1:0];
        ctl_enc_start <= ctrl_w[CTRL_ENC_START];
        ctl_dec_start <= ctrl_w[CTRL_DEC_START];
        ctl_enc_srst  <= ctrl_w[CTRL_ENC_SRST];
        ctl_dec_srst  <= ctrl_w[CTRL_DEC_SRST];
        if (ctrl_w[CTRL_ENC_START]) begin enc_start_pend <= 1'b1; cfg_ignored <= 1'b0; end
        if (ctrl_w[CTRL_DEC_START]) dec_start_pend <= 1'b1;
      end
      // a START is no longer pending once the engine shows BUSY, DONE or ERR
      if (st_enc_busy | enc_done_rise | enc_err_rise) enc_start_pend <= 1'b0;
      if (st_dec_busy | dec_done_rise | dec_err_rise) dec_start_pend <= 1'b0;

      if (ignore_cfg) cfg_ignored <= 1'b1;
      else begin
        if (w_mode)   mode_q   <= strb(mode_q,   pwdata, pstrb) & 32'h0000_0007;
        if (w_size)   size_q   <= strb(size_q,   pwdata, pstrb);
        if (w_clkdiv) clkdiv_q <= strb(clkdiv_q, pwdata, pstrb) & 32'h0000_000F;
      end
      if (w_irq_en) irq_en_q <= strb(irq_en_q, pwdata, pstrb) & 32'h0000_001F;

      // IRQ_STATUS: events set, W1C clears (a set in the same cycle wins)
      if (w_irq_st) irq_st_q <= irq_st_q & ~(strb(32'h0, pwdata, pstrb) & 32'h0000_001F);
      if (enc_done_rise) irq_st_q[IRQ_ENC_DONE]    <= 1'b1;
      if (enc_err_rise)  irq_st_q[IRQ_ENC_ERR]     <= 1'b1;
      if (dec_done_rise) irq_st_q[IRQ_DEC_DONE]    <= 1'b1;
      if (dec_err_rise)  irq_st_q[IRQ_DEC_ERR]     <= 1'b1;
      if (ignore_cfg)    irq_st_q[IRQ_CFG_IGNORED] <= 1'b1;
    end

  always_ff @(posedge pclk or negedge presetn)
    if (!presetn) irq <= 1'b0;
    else          irq <= |(irq_st_q & irq_en_q);

  // ---------------------------------------------------------- outputs
  assign ctl_enc_en     = ctrl_q[CTRL_ENC_EN];
  assign ctl_dec_en     = ctrl_q[CTRL_DEC_EN];
  assign cfg_enc_step   = step_e'(mode_q[1:0]);
  assign cfg_enc_pred   = mode_q[2];
  assign cfg_enc_width  = size_q[15:0];
  assign cfg_enc_height = size_q[31:16];
  assign cfg_clk_div    = clkdiv_q[3:0];

  // ---------------------------------------------------------- read mux
  logic [31:0] status;
  always_comb begin
    status = '0;
    status[ST_ENC_BUSY]     = st_enc_busy;
    status[ST_ENC_DONE]     = st_enc_done;
    status[ST_ENC_ERR]      = st_enc_err;
    status[ST_ENC_GATED]    = st_enc_gated;
    status[ST_DEC_BUSY]     = st_dec_busy;
    status[ST_DEC_DONE]     = st_dec_done;
    status[ST_DEC_ERR]      = st_dec_err;
    status[ST_DEC_GATED]    = st_dec_gated;
    status[ST_ENC_EXPANDED] = st_enc_expanded;
    status[ST_CFG_IGNORED]  = cfg_ignored;
    status[19:16]           = st_enc_err ? res_enc_err_code : 4'd0;
    status[23:20]           = st_dec_err ? res_dec_err_code : 4'd0;
  end

  always_comb begin
    prdata = '0;
    if (rd & mapped)
      unique case (paddr)
        REG_ID:            prdata = ID_VALUE;
        REG_CTRL:          prdata = {30'd0, ctrl_q[1:0]};
        REG_ENC_MODE:      prdata = mode_q;
        REG_ENC_SIZE:      prdata = size_q;
        REG_CLK_DIV:       prdata = clkdiv_q;
        REG_STATUS:        prdata = status;
        REG_ENC_OUT_BYTES: prdata = res_enc_out_bytes;
        REG_DEC_SIZE:      prdata = {res_dec_height, res_dec_width};
        REG_DEC_MODE:      prdata = {24'd0, res_dec_mode};
        REG_IRQ_EN:        prdata = irq_en_q;
        REG_IRQ_STATUS:    prdata = irq_st_q;
        REG_ENC_CYCLES:    prdata = res_enc_cycles;
        REG_DEC_CYCLES:    prdata = res_dec_cycles;
        default:           prdata = '0;
      endcase
  end

  // setup_ph is unused on purpose (zero-wait slave); kept for the assertions:
  // TODO assertions: psel & penable must follow a cycle of psel & ~penable;
  //                  paddr/pwrite/pwdata stable from SETUP to the end of ACCESS.
  wire unused_ok = &{1'b0, setup_ph, pprot};
endmodule
