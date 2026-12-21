// ============================================================================
// stream_fifo.sv - FIFO with valid/ready on both sides, one per stream port
// Spec: arch_spec §8.5 (P5), §8.7.4 + decisions 2026-12-05 #1/#7 (ASYNC_AXI),
//       design rules 1-2 (rtl/README.md)                         status: DONE
//
// ASYNC = 0 : one clock (wclk must equal rclk). Count-based full/empty.
// ASYNC = 1 : wclk and rclk unrelated. Gray-coded pointers crossed with 2-FF
//             synchronizers (Cummings, SNUG 2002). Flags are pessimistic:
//             'full' and 'empty' can stay set ~3 cycles too long, never too short.
// Both: first-word fall-through (rd_data valid whenever rd_valid = 1).
// Both: wr_ready = 0 while the write side is in reset and until its first
// clock after reset, so a beat offered during a (soft) reset is never taken
// and then lost. Reset BOTH sides together (rtl/README.md rule 9).
// DEPTH must be a power of 2, >= 4 (>= 8 recommended for ASYNC = 1, so the
// pointer round trip does not cause bubbles).
//
// One entry carries the whole AXI-Stream beat: {tuser, tlast, tkeep, tdata}.
//
// Verification: rtl/tb/tb_stream_fifo.sv (random push/pop, both modes,
// several clock ratios).
// ============================================================================
module stream_fifo #(
  parameter int WIDTH = 38,
  parameter int DEPTH = 64,
  parameter bit ASYNC = 1'b0
) (
  // write side
  input  logic             wclk,
  input  logic             wrst_n,
  input  logic             wr_valid,
  output logic             wr_ready,
  input  logic [WIDTH-1:0] wr_data,
  // read side
  input  logic             rclk,
  input  logic             rrst_n,
  output logic             rd_valid,
  input  logic             rd_ready,
  output logic [WIDTH-1:0] rd_data
);
  localparam int AW = $clog2(DEPTH);
  initial if (DEPTH != (1 << AW) || DEPTH < 4) $fatal(1, "stream_fifo: DEPTH must be a power of 2 >= 4");

  logic [WIDTH-1:0] mem [DEPTH];
  logic             push, pop;
  assign push = wr_valid & wr_ready;
  assign pop  = rd_valid & rd_ready;

  generate
  if (!ASYNC) begin : g_sync
    // ---------------------------------------------------------- one clock
    logic [AW-1:0] wa, ra;
    logic [AW:0]   count;
    logic          live;                           // 0 in reset: refuse writes
    assign wr_ready = live && (count != DEPTH);
    assign rd_valid = (count != 0);
    assign rd_data  = mem[ra];

    always_ff @(posedge wclk) if (push) mem[wa] <= wr_data;

    always_ff @(posedge wclk or negedge wrst_n)
      if (!wrst_n) begin
        wa <= '0; ra <= '0; count <= '0; live <= 1'b0;
      end else begin
        live <= 1'b1;
        if (push) wa <= wa + 1'b1;
        if (pop)  ra <= ra + 1'b1;
        count <= count + (push ? 1'b1 : 1'b0) - (pop ? 1'b1 : 1'b0);
      end
    // rclk / rrst_n are unused in this mode (tie them to wclk / wrst_n).

  end else begin : g_async
    // ---------------------------------------------------------- two clocks
    logic [AW:0] wbin, wgray, rbin, rgray;          // one extra bit: wrap count
    logic [AW:0] wq_rgray, rq_wgray;                // other side's pointer, synchronized
    logic [AW:0] wbin_n, wgray_n, rbin_n, rgray_n;
    logic        full_r, empty_r;

    function automatic logic [AW:0] bin2gray(input logic [AW:0] b);
      bin2gray = b ^ (b >> 1);
    endfunction

    // write domain
    assign wbin_n  = wbin + (push ? 1'b1 : 1'b0);
    assign wgray_n = bin2gray(wbin_n);
    assign wr_ready = ~full_r;
    always_ff @(posedge wclk) if (push) mem[wbin[AW-1:0]] <= wr_data;
    always_ff @(posedge wclk or negedge wrst_n)
      if (!wrst_n) begin
        wbin <= '0; wgray <= '0; full_r <= 1'b1;     // 'full' in reset: refuse writes
      end else begin
        wbin  <= wbin_n;
        wgray <= wgray_n;
        // full: next write pointer = read pointer with the two MSBs inverted
        full_r <= (wgray_n == {~wq_rgray[AW:AW-1], wq_rgray[AW-2:0]});
      end

    // read domain
    assign rbin_n  = rbin + (pop ? 1'b1 : 1'b0);
    assign rgray_n = bin2gray(rbin_n);
    assign rd_valid = ~empty_r;
    assign rd_data  = mem[rbin[AW-1:0]];
    always_ff @(posedge rclk or negedge rrst_n)
      if (!rrst_n) begin
        rbin <= '0; rgray <= '0; empty_r <= 1'b1;
      end else begin
        rbin    <= rbin_n;
        rgray   <= rgray_n;
        empty_r <= (rgray_n == rq_wgray);
      end

    // pointer crossings: Gray code changes one bit per step, so a 2-FF
    // synchronizer per bit is safe
    for (genvar i = 0; i <= AW; i++) begin : g_ptr_sync
      sync_2ff u_r2w (.clk(wclk), .rst_n(wrst_n), .d(rgray[i]), .q(wq_rgray[i]));
      sync_2ff u_w2r (.clk(rclk), .rst_n(rrst_n), .d(wgray[i]), .q(rq_wgray[i]));
    end
  end
  endgenerate
endmodule
