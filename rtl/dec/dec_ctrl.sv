// ============================================================================
// dec_ctrl.sv - decoder control FSM, header results, errors, cycle counter
// Spec: arch_spec §7.2, §7.7, §9.3.7 (Figure 39); uarch_spec §4.6
//                                                       status: DONE, tested (tb_quadpix_dec)
// States
//   IDLE   : busy = done = err = 0.                     start -> HEADER (frame_start)
//   HEADER : busy = 1; D0 reads 8 bytes.                hdr_valid -> latch W, H, mode, npix -> DECODE
//   DECODE : busy = 1; go = 1 (D1 may decode).          TLAST beat into the output FIFO -> DONE
//   DONE   : done = 1, results held.                    start -> HEADER
//   ERROR  : err = 1, the FIRST error code held.        only the engine reset leaves it (uarch R9)
// Errors   : D0 codes 8-10, 13 (HEADER or DECODE), D1 codes 11-13, D2 overflow (12).
//            If several arrive in one clock, D0 wins over D1 over D2.
// The FSM runs on every clock (not only when ce = 1), so START is never missed.
// cycles counts the enabled clocks (ce = 1) from START to DONE / ERROR.
// Open: draining the rest of the input to TLAST after an error (decision 31).
// ============================================================================
module dec_ctrl
  import quadpix_pkg::*;
(
  input  logic        clk,
  input  logic        rst_n,
  input  logic        ce,
  input  logic        start,
  output logic        frame_start,
  // header from dec_bitread
  input  logic        hdr_valid,
  input  logic [15:0] hdr_width,
  input  logic [15:0] hdr_height,
  input  logic [7:0]  hdr_mode,
  // decoded frame settings to the datapath
  output step_e       step_q,
  output logic        pred_q,
  output logic [15:0] width_q,
  output logic [31:0] npix_q,
  output logic        go,             // DECODE state: dec_huff may run
  // events
  input  logic        err_bitread,  input err_e err_bitread_code,
  input  logic        err_huff,     input err_e err_huff_code,
  input  logic        err_overflow,
  input  logic        last_out,       // output beat with TLAST accepted
  // status / results (core clock; res_* stable while done or err)
  output logic        busy,
  output logic        done,
  output logic        err,
  output err_e        err_code,
  output logic [15:0] res_width,
  output logic [15:0] res_height,
  output logic [7:0]  res_mode,
  output logic [31:0] cycles
);
  typedef enum logic [2:0] {S_IDLE, S_HEADER, S_DECODE, S_DONE, S_ERROR} state_e;
  state_e st;

  assign busy = (st == S_HEADER) || (st == S_DECODE);
  assign done = (st == S_DONE);
  assign err  = (st == S_ERROR);
  assign go   = (st == S_DECODE);
  assign width_q = res_width;

  wire any_err = err_bitread || err_huff || err_overflow;
  wire [3:0] first_code = err_bitread ? 4'(err_bitread_code) : err_huff ? 4'(err_huff_code) : 4'(ERR_DEC_RUN_OVERFLOW);

  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin
      st <= S_IDLE; frame_start <= 1'b0; step_q <= STEP_LOSSLESS; pred_q <= 1'b0; npix_q <= '0;
      err_code <= ERR_NONE; res_width <= '0; res_height <= '0; res_mode <= '0; cycles <= '0;
    end else begin
      frame_start <= 1'b0;
      if (busy && ce) cycles <= cycles + 32'd1;
      unique case (st)
        S_IDLE, S_DONE:
          if (start) begin
            frame_start <= 1'b1; err_code <= ERR_NONE; cycles <= '0; st <= S_HEADER;
          end
        S_HEADER:
          if (any_err) begin err_code <= err_e'(first_code); st <= S_ERROR; end
          else if (hdr_valid && !frame_start) begin  // in the frame_start clock D0 still shows the old header
            res_width <= hdr_width; res_height <= hdr_height; res_mode <= hdr_mode;
            npix_q    <= hdr_width * hdr_height;
            step_q    <= step_e'(hdr_mode[1:0]);
            pred_q    <= hdr_mode[2];
            st <= S_DECODE;
          end
        S_DECODE:
          if (any_err) begin err_code <= err_e'(first_code); st <= S_ERROR; end
          else if (last_out) st <= S_DONE;
        default: ;                                   // S_ERROR: only the reset leaves it
      endcase
    end
endmodule
