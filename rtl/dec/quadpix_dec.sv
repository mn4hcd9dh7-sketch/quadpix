// ============================================================================
// quadpix_dec.sv - decoder engine: D0 bitread -> D1 huff -> D2 runexp ->
//                  D3 invpq -> D4 pack, plus dec_ctrl
// Spec: arch_spec §9.3; uarch_spec §4                   status: complete decoder, tested (tb_quadpix_dec)
// The stream FIFOs are in quadpix_top (design rule 1). Size and mode come from
// the stream header, so software sets nothing but START.
// ============================================================================
module quadpix_dec
  import quadpix_pkg::*;
#(
  parameter ROM_DIR = "../matlab/accel/"
) (
  input  logic        clk,
  input  logic        rst_n,
  input  logic        ce,
  input  logic        start,
  // compressed stream in (from the input stream FIFO)
  input  logic        s_valid,
  output logic        s_ready,
  input  logic [31:0] s_data,
  input  logic [3:0]  s_keep,
  input  logic        s_last,
  // pixels out (to the output stream FIFO)
  output logic        m_valid,
  input  logic        m_ready,
  output logic [31:0] m_data,
  output logic [3:0]  m_keep,
  output logic        m_last,
  output logic        m_user,
  // status / results
  output logic        busy,
  output logic        done,
  output logic        err,
  output err_e        err_code,
  output logic [15:0] res_width,
  output logic [15:0] res_height,
  output logic [7:0]  res_mode,
  output logic [31:0] cycles
);
  logic        frame_start, hdr_valid, pred_q, go;
  logic [15:0] hdr_width, hdr_height, width_q;
  logic [7:0]  hdr_mode;
  logic [31:0] npix_q;
  step_e       step_q;
  wire         raw = (step_q == STEP_RAW);

  // D0
  logic [14:0] peek; logic [4:0] peek_bits; logic consume, stream_end; logic [3:0] consume_n;
  logic        err_br; err_e err_br_code;
  dec_bitread u_bitread (
    .clk, .rst_n, .ce, .start(frame_start),
    .in_valid(s_valid), .in_ready(s_ready), .in_data(s_data), .in_keep(s_keep), .in_last(s_last),
    .hdr_valid, .hdr_width, .hdr_height, .hdr_mode,
    .peek, .peek_bits, .consume, .consume_n, .stream_end,
    .err_valid(err_br), .err_code(err_br_code));

  // D1
  logic        p_valid, p_ready; logic [7:0] p_val; logic [8:0] p_len;
  logic        err_hf; err_e err_hf_code;
  dec_huff #(.ROM_DIR(ROM_DIR)) u_huff (
    .clk, .rst_n, .ce, .start(frame_start), .go, .npix(npix_q), .pred(pred_q), .raw,
    .peek, .peek_bits, .stream_end, .consume, .consume_n,
    .out_valid(p_valid), .out_ready(p_ready), .out_val(p_val), .out_len(p_len),
    .err_valid(err_hf), .err_code(err_hf_code));

  // D2
  logic        x_valid, x_ready, x_first, x_first_col, x_last, err_ovf; logic [7:0] x_sym;
  dec_runexp u_runexp (
    .clk, .rst_n, .ce, .start(frame_start), .width(width_q), .npix(npix_q),
    .in_valid(p_valid), .in_ready(p_ready), .in_val(p_val), .in_len(p_len),
    .out_valid(x_valid), .out_ready(x_ready), .out_sym(x_sym), .out_first(x_first),
    .out_first_col(x_first_col), .out_last(x_last), .err_overflow(err_ovf));

  // D3
  logic        d_valid, d_ready, d_first, d_last; logic [7:0] d_px;
  dec_invpq u_invpq (
    .clk, .rst_n, .ce, .step(step_q), .pred(pred_q),
    .in_valid(x_valid), .in_ready(x_ready), .in_sym(x_sym), .in_first(x_first),
    .in_first_col(x_first_col), .in_last(x_last),
    .out_valid(d_valid), .out_ready(d_ready), .out_px(d_px), .out_first(d_first), .out_last(d_last));

  // D4. The FIFO write is gated with ce (uarch R1), as in quadpix_enc.
  wire pk_valid;
  assign m_valid = pk_valid & ce;
  dec_pack u_pack (
    .clk, .rst_n, .ce,
    .in_valid(d_valid), .in_ready(d_ready), .in_px(d_px), .in_first(d_first), .in_last(d_last),
    .out_valid(pk_valid), .out_ready(m_ready), .out_data(m_data), .out_keep(m_keep),
    .out_last(m_last), .out_user(m_user));

  dec_ctrl u_ctrl (
    .clk, .rst_n, .ce, .start, .frame_start,
    .hdr_valid, .hdr_width, .hdr_height, .hdr_mode,
    .step_q, .pred_q, .width_q, .npix_q, .go,
    .err_bitread(err_br), .err_bitread_code(err_br_code),
    .err_huff(err_hf), .err_huff_code(err_hf_code), .err_overflow(err_ovf),
    .last_out(m_valid & m_ready & m_last),
    .busy, .done, .err, .err_code, .res_width, .res_height, .res_mode, .cycles);
endmodule
