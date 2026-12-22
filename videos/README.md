# QuadPix explainer videos

Narrated, animated walkthroughs of the QuadPix RTL (English narration, subtitles in the `.srt` next to
each video and embedded as a soft track). Each per-file video covers the interface, the schematic,
the micro-architecture, the real code, and a worked example clocked through the logic. Numbers on
screen come from the RTL, the spec, the golden model or Icarus runs of the real RTL.

| Video | Subject | Length | Chapters |
|---|---|---|---|
| [v00_big_picture](v00_big_picture.mp4) | `(overview)` | 6:47 | 0:00 Hook · 0:22 Predict · 1:05 RunsHuffman · 2:19 Lossy · 3:28 Architecture · 4:23 Microarch · 5:36 Clocks · 6:23 Recap |
| [v01_quadpix_pkg](v01_quadpix_pkg.mp4) | `rtl/quadpix_pkg.sv` | 7:44 | 0:00 Hook · 0:30 Datapath · 1:40 Header · 2:37 RegMap · 3:10 BitFields · 4:01 Errors · 4:49 Quantize · 6:01 Reconstruct · 7:19 Recap |
| [v02_quadpix_top](v02_quadpix_top.mp4) | `rtl/quadpix_top.sv` | 5:15 | 0:00 Hook · 0:24 Ports · 0:53 Schematic · 1:32 Resets · 2:08 StartPath · 2:50 Fifos · 3:26 SoftReset · 4:05 EnginesTests · 4:46 Recap |
| [v10_apb](v10_apb.mp4) | `(APB protocol)` | 4:33 | 0:00 Hook · 0:33 Signals · 1:06 Write · 1:43 Read · 2:00 Code · 2:43 RegMap · 3:27 Driver · 4:06 Recap |
| [v11_axis](v11_axis.mp4) | `(AXI4-Stream protocol)` | 3:34 | 0:00 Hook · 0:18 Handshake · 0:51 Rules · 1:16 Sideband · 1:40 Ports · 2:04 Example · 2:32 Backpressure · 3:08 Recap |
| [v12_cdc](v12_cdc.mp4) | `(clock-domain crossing)` | 5:37 | 0:00 Hook · 0:20 Meta · 0:46 TwoFF · 1:22 Pulses · 2:06 Gray · 2:35 AsyncFifo · 3:12 Resets · 3:39 QuadPixMap · 4:40 Tests · 5:09 Recap |
| [v13_fpga_asic](v13_fpga_asic.mp4) | `(FPGA vs ASIC)` | 5:02 | 0:00 Hook · 0:24 Fpga · 0:59 Asic · 1:21 Tradeoffs · 1:45 Cost · 2:12 ClockGate · 3:17 Memories · 4:01 Details · 4:35 Recap |
| [v20_sync_2ff](v20_sync_2ff.mp4) | `rtl/common/sync_2ff.sv` | 4:04 | 0:00 Hook · 0:25 Code · 1:03 Schematic · 1:42 Timing · 2:37 Rules · 3:18 Uses · 3:50 Recap |
| [v21_toggle_sync](v21_toggle_sync.mp4) | `rtl/common/toggle_sync.sv` | 4:32 | 0:00 Hook · 0:26 Code · 0:59 Schematic · 1:42 StartTiming · 2:28 EventTiming · 3:08 Rules · 3:36 Resets · 4:09 Recap |
| [v22_reset_sync](v22_reset_sync.mp4) | `rtl/common/reset_sync.sv` | 3:50 | 0:00 Hook · 0:26 Code · 1:02 Schematic · 1:29 Timing · 2:10 Tree · 2:50 SoftReset · 3:31 Recap |
| [v23_clock_gate](v23_clock_gate.mp4) | `rtl/common/clock_gate.sv` | 6:37 | 0:00 Hook · 0:31 Ports · 0:58 NaiveAnd · 1:33 Latch · 2:21 Timing · 3:10 WhyLatch · 3:40 Branches · 4:40 TestEn · 5:12 InQuadPix · 6:08 Recap |
| [v24_stream_fifo](v24_stream_fifo.mp4) | `rtl/common/stream_fifo.sv` | 7:21 | 0:00 Hook · 0:27 Interface · 1:18 SyncArch · 2:12 SyncExample · 3:30 WhyAsync · 4:14 Gray · 5:09 AsyncTiming · 6:07 EdgeCases · 6:58 Recap |
| [v25_huff_rom](v25_huff_rom.mp4) | `rtl/mem/huff_rom.sv` | 6:16 | 0:00 Hook · 0:37 Interface · 1:03 Contents · 1:48 FourTables · 2:38 EncHuff · 3:09 CodeWalk · 3:54 Timing · 5:05 WhySync · 5:50 Recap |
| [v30_apb_regs](v30_apb_regs.mp4) | `rtl/ctrl/quadpix_apb_regs.sv` | 8:39 | 0:00 Hook · 0:28 Ports · 1:21 Schematic · 2:03 Decode · 3:01 Strobes · 3:55 Start · 4:57 Lock · 6:17 W1C · 7:06 ReadMux · 7:53 Recap |
| [v31_quadpix_cdc](v31_quadpix_cdc.mp4) | `rtl/ctrl/quadpix_cdc.sv` | 5:54 | 0:00 Hook · 0:31 Inventory · 1:17 Down · 2:03 StartTrace · 2:41 Up · 3:03 TinyFrame · 3:35 Events · 4:27 Rules · 5:23 Recap |
| [v32_clk_ctrl](v32_clk_ctrl.mp4) | `rtl/ctrl/quadpix_clk_ctrl.sv` | 5:38 | 0:00 Hook · 0:21 Ports · 0:45 Throttle · 1:29 WhyCe · 2:23 OnOff · 3:05 SoftReset · 3:56 StartHold · 4:55 Tests · 5:19 Recap |
| [v40_quadpix_enc](v40_quadpix_enc.mp4) | `rtl/enc/quadpix_enc.sv` | 7:23 | 0:00 Hook · 0:33 Ports · 1:19 Diagram · 2:12 Wiring · 3:09 Handshake · 3:58 Example · 5:43 Stalls · 6:47 Recap |
| [v41_enc_ctrl](v41_enc_ctrl.mp4) | `rtl/enc/enc_ctrl.sv` | 6:56 | 0:00 Hook · 0:24 Ports · 1:05 Machine · 1:56 CodeWalk · 3:20 Header · 3:59 Timing · 4:41 Errors · 5:49 Irq · 6:31 Recap |
| [v42_enc_unpack](v42_enc_unpack.mp4) | `rtl/enc/enc_unpack.sv` | 6:22 | 0:00 Hook · 0:34 Ports · 0:57 Architecture · 1:40 Ready · 2:30 Timing · 3:19 CodeWalk · 4:06 Keep · 4:53 Checks · 5:54 Recap |
| [v43_enc_predq](v43_enc_predq.mp4) | `rtl/enc/enc_predq.sv` | 6:46 | 0:00 Hook · 0:32 Interface · 1:13 Schematic · 2:02 CodeComb · 3:09 CodeFF · 4:07 ClosedLoop · 5:31 CriticalPath · 6:19 Recap |
| [v44_enc_rle](v44_enc_rle.mp4) | `rtl/enc/enc_rle.sv` | 5:11 | 0:00 Hook · 0:29 Interface · 0:56 State · 1:39 Rules · 2:18 Example · 3:15 LastPixel · 4:04 Limits · 4:40 Recap |
| [v45_enc_huff](v45_enc_huff.mp4) | `rtl/enc/enc_huff.sv` | 5:07 | 0:00 Hook · 0:31 Interface · 1:09 Schematic · 1:57 CodeWalk · 2:32 CodeWalk2 · 3:18 Example · 3:55 Modes · 4:41 Recap |
| [v46_enc_pack](v46_enc_pack.mp4) | `rtl/enc/enc_pack.sv` | 6:23 | 0:00 Hook · 0:31 Interface · 1:12 Concat · 1:44 Accumulate · 2:26 PopAdd · 3:11 WordOut · 3:40 Header · 4:16 LastWord · 5:06 Safety · 5:54 Recap |
| [v50_quadpix_dec](v50_quadpix_dec.mp4) | `rtl/dec/quadpix_dec.sv` | 6:15 | 0:00 Hook · 0:26 Ports · 0:58 Figure · 1:52 Wiring · 2:38 Handshake · 3:29 Trace · 4:56 Backpressure · 5:37 Recap |
| [v51_dec_ctrl](v51_dec_ctrl.mp4) | `rtl/dec/dec_ctrl.sv` | 5:42 | 0:00 Hook · 0:32 Ports · 1:10 FSM · 1:56 Code · 2:45 Latch · 3:24 Timing · 4:00 Guard · 4:39 Errors · 5:18 Recap |
| [v52_dec_bitread](v52_dec_bitread.mp4) | `rtl/dec/dec_bitread.sv` | 6:17 | 0:00 Hook · 0:37 Ports · 1:12 ByteOrder · 1:53 Header · 2:39 Equations · 3:14 Window · 4:19 SameClock · 5:06 Stalls · 5:48 Recap |
| [v53_dec_huff](v53_dec_huff.mp4) | `rtl/dec/dec_huff.sv` | 7:30 | 0:00 Hook · 0:34 Ports · 1:13 Tables · 2:00 DecodeCode · 2:41 Compare · 3:27 Control · 4:28 Trace · 5:27 CriticalPath · 6:21 Errors · 6:56 Recap |
| [v54_dec_runexp](v54_dec_runexp.mp4) | `rtl/dec/dec_runexp.sv` | 5:57 | 0:00 Hook · 0:32 Ports · 1:04 Registers · 1:39 Code · 2:20 Trace · 3:12 NoGap · 3:57 Stalls · 4:48 Checks · 5:26 Recap |
| [v55_dec_invpq](v55_dec_invpq.mp4) | `rtl/dec/dec_invpq.sv` | 5:15 | 0:00 Hook · 0:29 Ports · 0:53 Schematic · 1:37 Code · 2:17 ExampleA · 2:37 ExampleB · 3:20 Clip · 3:55 Wrap · 4:42 Recap |
| [v56_dec_pack](v56_dec_pack.mp4) | `rtl/dec/dec_pack.sv` | 4:42 | 0:00 Hook · 0:35 Ports · 0:55 Lanes · 1:49 Code · 2:28 Trace · 2:58 Partial · 3:37 Backpressure · 4:14 Recap |
