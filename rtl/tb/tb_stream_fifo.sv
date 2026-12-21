// ============================================================================
// tb_stream_fifo.sv - random push/pop test of stream_fifo, sync and async
// Run: make -C rtl test_fifo
// Checks: every word comes out once, in order; no write while full / read
// while empty is accepted; async mode at several unrelated clock ratios.
// ============================================================================
`timescale 1ns/1ps
module tb_stream_fifo;
  localparam int W = 38, N = 4000;

  int errors = 0;

  // ---------------- one generic harness, instantiated 4 times ----------------
  initial begin
    fork
      h0.run(0, 5.0, 5.0, 1);
      h1.run(1, 5.0, 3.5, 2);
      h2.run(1, 3.0, 11.0, 3);
      h3.run(1, 7.3, 7.1, 4);
    join
    errors = h0.errors + h1.errors + h2.errors + h3.errors;
    if (errors == 0) $display("PASS tb_stream_fifo: 4 cases x %0d words, 0 errors", N);
    else             $display("FAIL tb_stream_fifo: %0d errors", errors);
    $finish;
  end

  fifo_harness #(.ASYNC(0), .W(W), .N(N)) h0();
  fifo_harness #(.ASYNC(1), .W(W), .N(N)) h1();
  fifo_harness #(.ASYNC(1), .W(W), .N(N)) h2();
  fifo_harness #(.ASYNC(1), .W(W), .N(N)) h3();
endmodule

module fifo_harness #(parameter bit ASYNC = 0, parameter int W = 38, parameter int N = 4000);
  logic wclk = 0, rclk = 0, wrst_n = 0, rrst_n = 0;
  logic wr_valid = 0, wr_ready, rd_valid, rd_ready = 0;
  logic [W-1:0] wr_data = '0, rd_data;
  int errors = 0;
  real tw = 5.0, tr = 5.0;
  bit  running = 0;
  wire rck = ASYNC ? rclk : wclk;

  stream_fifo #(.WIDTH(W), .DEPTH(16), .ASYNC(ASYNC)) dut (
    .wclk(wclk), .wrst_n(wrst_n), .wr_valid(wr_valid), .wr_ready(wr_ready), .wr_data(wr_data),
    .rclk(rck), .rrst_n(ASYNC ? rrst_n : wrst_n),
    .rd_valid(rd_valid), .rd_ready(rd_ready), .rd_data(rd_data));

  always #(tw) if (running) wclk = ~wclk;
  always #(tr) if (running && ASYNC) rclk = ~rclk;

  task automatic run(input bit async_unused, input real t_w, input real t_r, input int seed);
    int sent = 0, got = 0, s = seed;
    tw = t_w; tr = t_r; running = 1;
    #(4 * (tw + tr)); wrst_n = 1; rrst_n = 1;
    // Drive and check on the FALLING edge: the FIFO only changes on rising
    // edges, so everything seen here is stable until the next rising edge,
    // where the transfer (valid & ready) really happens.
    fork
      // writer: random valid, data = number of the word; held until accepted
      begin
        bit pushing = 0;
        while (sent < N) begin
          @(negedge wclk);
          if (pushing) sent++;                       // accepted at the last rising edge
          wr_data  = W'(sent);
          wr_valid = (sent < N) && ($urandom % 4 != 0);
          pushing  = wr_valid && wr_ready;
        end
        wr_valid = 0;
      end
      // reader: random ready, every word must come out once and in order
      begin
        while (got < N) begin
          @(negedge rck);
          rd_ready = ($urandom % 3 != 0);
          if (rd_valid && rd_ready) begin                // popped at the next rising edge
            if (rd_data !== W'(got)) begin
              if (errors < 5) $display("  ASYNC=%0d: word %0d read as %0d", ASYNC, got, rd_data);
              errors++;
            end
            got++;
          end
        end
      end
    join
    running = 0;
  endtask
endmodule
