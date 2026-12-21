# QuadPix RTL - build and test with Icarus Verilog (iverilog -g2012)
# Run from rtl/ (paths to tb/vectors and ../matlab/accel ROMs are relative):
#   make            lint + every test
#   make lint       compile the whole design (top level) with warnings
#   make test_fifo  stream_fifo, sync and async, random push/pop
#   make test_front encoder E1-E3 vs golden vectors (pixels, runs, payload bytes)
#   make test_pack  encoder E1-E5 vs golden streams, word by word (TKEEP, TLAST, counts)
#   make test_enc   whole encoder engine: every case, speed, error codes 1-3
#   make test_dec   whole decoder engine: every stream, speed, error codes 8-13
#   make test_back  E1-E2 -> decoder D2-D3 loopback vs golden vectors
#   make test_smoke quadpix_top APB register access
#   make test_top_enc  images through quadpix_top: APB, DMA streams, irq, registers
#                      (aclk ~135 MHz, cclk 200 MHz: three clock domains)
#   make test_top_dec  streams decoded through quadpix_top + encode->decode loopback,
#                      both engines at once - 2 builds: aclk = cclk/4 and aclk > cclk
#   make test_ctrl  control path: START/SRST rules, interrupts, FIFO reset,
#                   throttle, on/off - 3 builds (sync/async FIFO, gated clocks)
#   make clean
# Simulator: picked automatically (Icarus if installed, else Xcelium), or force it:
#   make SIM=xcelium | make SIM=icarus     same targets, same PASS/FAIL lines
# Add a test: write tb/tb_<name>.sv that prints "PASS ..." or "FAIL ...",
# then add a test_<name> target below and list it in TESTS.

# default: Icarus if installed, else Xcelium (override with SIM=icarus|xcelium)
SIM      ?= $(if $(shell command -v iverilog 2>/dev/null),icarus,$(if $(shell command -v xrun 2>/dev/null),xcelium,icarus))
IVERILOG ?= iverilog -g2012
VVP      ?= vvp -n
XRUN     ?= xrun -sv -q -timescale 1ns/1ps -access +r
BUILD    := build
# messages Icarus prints for constructs it accepts but does not optimize
QUIET    := grep -v -e "sorry: Case unique" -e "constant selects" -e "timescale" || true

PKG    := quadpix_pkg.sv
COMMON := common/sync_2ff.sv common/toggle_sync.sv common/reset_sync.sv common/clock_gate.sv common/stream_fifo.sv
MEM    := mem/huff_rom.sv
CTRL   := ctrl/quadpix_apb_regs.sv ctrl/quadpix_cdc.sv ctrl/quadpix_clk_ctrl.sv
ENC    := enc/enc_unpack.sv enc/enc_predq.sv enc/enc_rle.sv enc/enc_huff.sv enc/enc_pack.sv enc/enc_ctrl.sv enc/quadpix_enc.sv
DEC    := dec/dec_bitread.sv dec/dec_huff.sv dec/dec_runexp.sv dec/dec_invpq.sv dec/dec_pack.sv dec/dec_ctrl.sv dec/quadpix_dec.sv
RTL    := $(PKG) $(COMMON) $(MEM) $(CTRL) $(ENC) $(DEC) quadpix_top.sv

TESTS  := test_fifo test_front test_pack test_enc test_back test_dec test_smoke test_ctrl test_top_enc test_top_dec

.PHONY: all lint test $(TESTS) test_arith clean
all: lint test
test: $(TESTS)

$(BUILD):
	@mkdir -p $(BUILD)

ifeq ($(SIM),xcelium)
# $(call param,<module.name=value>) / $(call define,<NAME>)
param  = -defparam $(1)
define = -define $(1)

lint: | $(BUILD)
	@rm -rf $(BUILD)/top.d
	@$(XRUN) -elaborate -top quadpix_top -xmlibdirname $(BUILD)/top.d -l $(BUILD)/lint.log $(RTL) > /dev/null 2>&1; grep -E "\*[EFW]," $(BUILD)/lint.log | head -20
	@! grep -qE "\*[EF]," $(BUILD)/lint.log && echo "PASS lint: quadpix_top compiles and elaborates (Xcelium)" | tee -a $(BUILD)/lint.log

# $(call run,<name>,<files>)
define run
	@rm -rf $(BUILD)/$(1).d
	@$(XRUN) -xmlibdirname $(BUILD)/$(1).d -l $(BUILD)/$(1).log $(2) > /dev/null 2>&1; grep -E "^(PASS|FAIL)|FAIL |\*[EF]," $(BUILD)/$(1).log | head -20
	@grep -q "^PASS" $(BUILD)/$(1).log
endef

else
param  = -P$(1)
define = -D$(1)

lint: | $(BUILD)
	@rm -f $(BUILD)/top.vvp
	@$(IVERILOG) -Wall -s quadpix_top -o $(BUILD)/top.vvp $(RTL) 2>&1 | $(QUIET)
	@test -f $(BUILD)/top.vvp && echo "PASS lint: quadpix_top compiles" | tee $(BUILD)/lint.log

# $(call run,<name>,<files>)
define run
	@rm -f $(BUILD)/$(1).vvp
	@$(IVERILOG) -o $(BUILD)/$(1).vvp $(2) 2>&1 | $(QUIET)
	@$(VVP) $(BUILD)/$(1).vvp > $(BUILD)/$(1).log 2>&1; grep -v "sorry" $(BUILD)/$(1).log | grep -E "^(PASS|FAIL)|FAIL " | head -20
	@grep -q "^PASS" $(BUILD)/$(1).log
endef
endif

test_fifo: | $(BUILD)
	$(call run,tb_stream_fifo,common/sync_2ff.sv common/stream_fifo.sv tb/tb_stream_fifo.sv)

test_front: | $(BUILD)
	$(call run,tb_enc_front,$(PKG) $(MEM) enc/enc_predq.sv enc/enc_rle.sv enc/enc_huff.sv tb/tb_enc_front.sv)

test_pack: | $(BUILD)
	$(call run,tb_enc_pack,$(PKG) $(MEM) enc/enc_predq.sv enc/enc_rle.sv enc/enc_huff.sv enc/enc_pack.sv tb/tb_enc_pack.sv)

test_enc: | $(BUILD)
	$(call run,tb_quadpix_enc,$(PKG) $(MEM) $(ENC) tb/tb_quadpix_enc.sv)

test_back: | $(BUILD)
	$(call run,tb_dec_back,$(PKG) enc/enc_predq.sv enc/enc_rle.sv dec/dec_runexp.sv dec/dec_invpq.sv tb/tb_dec_back.sv)

test_dec: | $(BUILD)
	$(call run,tb_quadpix_dec,$(PKG) $(DEC) tb/tb_quadpix_dec.sv)

test_smoke: | $(BUILD)
	$(call run,tb_top_smoke,$(RTL) tb/tb_top_smoke.sv)

test_ctrl: | $(BUILD)
	$(call run,tb_ctrl_sync,$(call param,tb_ctrl.PHALF=7.0) $(call param,tb_ctrl.ASYNC=0) $(RTL) tb/tb_ctrl.sv)
	$(call run,tb_ctrl_async,$(call param,tb_ctrl.PHALF=50.0) $(call param,tb_ctrl.ASYNC=1) $(call param,tb_ctrl.CHALF=3.1) $(RTL) tb/tb_ctrl.sv)
	$(call run,tb_ctrl_gated,$(call define,QPX_GATE_CLOCKS) $(call param,tb_ctrl.PHALF=3.0) $(call param,tb_ctrl.ASYNC=0) $(RTL) tb/tb_ctrl.sv)

test_top_enc: | $(BUILD)
	$(call run,tb_top_enc,$(RTL) tb/tb_top_enc.sv)

test_top_dec: | $(BUILD)
	$(call run,tb_top_dec_slow_axi,$(call param,tb_top_dec.AHALF=10.0) $(RTL) tb/tb_top_dec.sv)
	$(call run,tb_top_dec_fast_axi,$(call param,tb_top_dec.AHALF=1.9) $(RTL) tb/tb_top_dec.sv)

# quantize()/reconstruct() table, compared with Python earlier (prints all 12,288 cases)
test_arith: | $(BUILD)
ifeq ($(SIM),xcelium)
	@$(XRUN) -xmlibdirname $(BUILD)/arith.d -l $(BUILD)/arith.log $(PKG) tb/tb_pkg_arith.sv > /dev/null 2>&1; echo "wrote $(BUILD)/arith.log"
else
	@$(IVERILOG) -o $(BUILD)/arith.vvp $(PKG) tb/tb_pkg_arith.sv 2>&1 | $(QUIET)
	@$(VVP) $(BUILD)/arith.vvp > $(BUILD)/arith.log 2>&1; echo "wrote $(BUILD)/arith.log"
endif

clean:
	rm -rf $(BUILD)
