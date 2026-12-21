// ============================================================================
// enc_rle.sv - stage E2: run detector, runs of 1..256 equal symbols
// Spec: arch_spec §5 step 3, §9.2.3; uarch Table 1 (E2)
//                                                       status: DONE, tested (tb_enc_front)
// Runs continue across row ends (raster order); only the prediction restarts
// per row. A pair (val, len) is emitted when the symbol changes, when the run
// reaches 256, or at the last pixel.
// Corner case: the last pixel differs from the current run -> TWO pairs are
// due; the old one goes out now, the new 1-pixel run one cycle later
// (flush_pend), while the input is held off.
// Raw mode: no merging, every symbol is its own pair (len 1); enc_huff then
// sends it as an 8-bit literal.
// ============================================================================
module enc_rle (
  input  logic       clk,
  input  logic       rst_n,
  input  logic       ce,
  input  logic       raw,
  input  logic       in_valid,
  output logic       in_ready,
  input  logic [7:0] in_sym,
  input  logic       in_last,
  output logic       out_valid,
  input  logic       out_ready,
  output logic [7:0] out_val,
  output logic [8:0] out_len,      // 1..256
  output logic       out_last      // pair that ends the frame
);
  logic       have_run, flush_pend;
  logic [7:0] run_val;
  logic [8:0] run_len;

  wire slot_free = !out_valid || out_ready;
  assign in_ready = ce && slot_free && !flush_pend;
  wire take = in_valid && in_ready;

  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin
      have_run <= 1'b0; flush_pend <= 1'b0;
      run_val <= '0; run_len <= '0;
      out_valid <= 1'b0; out_val <= '0; out_len <= '0; out_last <= 1'b0;
    end else if (ce) begin
      if (out_valid && out_ready) out_valid <= 1'b0;          // pair consumed

      if (flush_pend && slot_free) begin                       // second pair of the last pixel
        out_valid <= 1'b1; out_val <= run_val; out_len <= run_len; out_last <= 1'b1;
        flush_pend <= 1'b0; have_run <= 1'b0;
      end else if (take) begin
        if (raw || !have_run) begin
          if (raw || in_last) begin                            // emit at once
            out_valid <= 1'b1; out_val <= in_sym; out_len <= 9'd1; out_last <= in_last;
            have_run <= 1'b0;
          end else begin                                       // start a run
            run_val <= in_sym; run_len <= 9'd1; have_run <= 1'b1;
          end
        end else if (in_sym == run_val && run_len != 9'd256) begin
          if (in_last) begin                                   // extend and close
            out_valid <= 1'b1; out_val <= run_val; out_len <= run_len + 9'd1; out_last <= 1'b1;
            have_run <= 1'b0;
          end else
            run_len <= run_len + 9'd1;
        end else begin                                         // run ends here
          out_valid <= 1'b1; out_val <= run_val; out_len <= run_len; out_last <= 1'b0;
          run_val <= in_sym; run_len <= 9'd1;
          if (in_last) flush_pend <= 1'b1;
        end
      end
    end
endmodule
