// Exhaustive check of quadpix_pkg::quantize / reconstruct.
// Prints one line per case: step r p q xhat  (compared against a Python reference).
module tb_pkg_arith;
  import quadpix_pkg::*;
  initial begin
    step_e st;
    logic signed [9:0] r;
    logic signed [8:0] q;
    logic [7:0] xh;
    for (int s = 0; s < 3; s++) begin
      st = step_e'(s);
      for (int p = 0; p < 256; p += 17) begin
        for (int x = 0; x < 256; x++) begin
          r  = 10'(x - p);
          q  = quantize(r, st);
          xh = reconstruct(8'(p), q, st);
          $display("%0d %0d %0d %0d %0d %0d", s, x, p, r, q, xh);
        end
      end
    end
    $finish;
  end
endmodule
