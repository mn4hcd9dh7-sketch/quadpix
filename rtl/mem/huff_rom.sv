// ============================================================================
// huff_rom.sv - one Huffman code table, synchronous read (1-cycle latency)
// Spec: arch_spec §8.6 (P6), §9.4.2; uarch decision 1 (synchronous ROM)
//                                                                status: DONE
// Contents: matlab/accel/rom_<nopred|dpcm>_<V|C>.hex, 256 lines, one per
// symbol (V: run value 0..255, C: run length - 1), each line = 2 hex digits
// code length (1..15) + 4 hex digits code (right-aligned).
//
// en = 1 loads a new address (the pipeline stage advances); en = 0 holds the
// output, which is what a stalled valid/ready stage needs.
// Target: FPGA block RAM / ASIC compiled ROM. For an ASIC ROM macro, replace
// the array below with the macro instance and keep the ports.
// ============================================================================
module huff_rom #(
  parameter ROM_DIR  = "../matlab/accel/",   // folder, relative to the simulator working directory
  parameter ROM_NAME = "rom_dpcm_V.hex"
) (
  input  logic        clk,
  input  logic        en,
  input  logic [7:0]  addr,
  output logic [3:0]  len,     // code length in bits (1..15)
  output logic [14:0] code     // right-aligned code word
);
  logic [23:0] rom [256];
`ifdef YOSYS
  initial $readmemh({ROM_DIR, ROM_NAME}, rom);  // synthesis: Yosys joins the parameters itself
`else
  initial begin
    string f;
    f = {ROM_DIR, ROM_NAME};                   // joined at run time (Icarus cannot join string parameters)
    $readmemh(f, rom);
    if (rom[0] === 24'bx) $fatal(1, "huff_rom: could not read %s", f);
  end
`endif

  logic [23:0] q;
  always_ff @(posedge clk) if (en) q <= rom[addr];

  assign len  = q[19:16];
  assign code = q[14:0];
endmodule
