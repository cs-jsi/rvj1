THIS_MAKEFILE_DIR := $(dir $(abspath $(lastword $(MAKEFILE_LIST))))
include $(THIS_MAKEFILE_DIR)/../common.mk

RISCVDV_TIMEOUT ?= 1200 # seconds

PYGEN_DIR                    := $(abspath $(TEST_RISCVDV_DIR)/pygen)
RISCV_DV_RUN_PY              := $(abspath $(TEST_RISCVDV_DIR)/run.py)
RISCV_DV_SIM_YAML            := $(abspath $(TEST_RISCVDV_CFG_DIR)/simulator_local.yaml)
RISCV_DV_TARGET              := $(abspath $(TEST_RISCVDV_CFG_DIR)/$(CONFIG)/)
RISCV_DV_TESTLIST            := $(abspath $(TEST_RISCVDV_CFG_DIR)/$(CONFIG)/testlist.yaml)
BUILD_TEST_RISCVDV_ASM_DIR   := $(abspath $(BUILD_TEST_RISCVDV_DIR)/asm_test)
ANNOTATE_ELF_PY		         := $(abspath $(SCRIPTS_DIR)/annotate_elf.py)
TEST_RISCVDV_CFG_INCLUDE_DIR := $(TEST_RISCVDV_CFG_DIR)/inc
TEST_RISCVDV_CFG_LINK_SCRIPT := $(TEST_RISCVDV_CFG_DIR)/link.ld

RISCV_GCC_ARGS  := \
	-I $(TEST_RISCVDV_CFG_INCLUDE_DIR) \
	-o0 \
	-march=$(ISA) \
	-mabi=$(MABI) \
	-static \
	-mcmodel=medany \
	-fvisibility=hidden \
	-nostdlib \
	-nostartfiles \
	-T $(TEST_RISCVDV_CFG_LINK_SCRIPT)

# Single instance tests (see yaml)
RISCV_DV_TESTS_1 := \
	riscv_unaligned_load_store_test

# Double instance tests (see yaml)
RISCV_DV_TESTS_2 := \
	riscv_arithmetic_basic_test \
	riscv_rand_instr_test \
	riscv_jump_stress_test \
	riscv_loop_test \
	riscv_rand_jump_test \
	riscv_no_fence_test \
	riscv_illegal_instr_test \
	riscv_ebreak_test \
	riscv_ebreak_debug_mode_test \
	riscv_full_interrupt_test

RISCV_DV_ASM_FILES := $(foreach test,$(RISCV_DV_TESTS_2),$(test)_0.S $(test)_1.S)
RISCV_DV_ASM_FILES += $(foreach test,$(RISCV_DV_TESTS_1),$(test)_0.S)
RISCV_DV_OBJ_FILES := $(foreach test,$(RISCV_DV_ASM_FILES),$(BUILD_TEST_RISCVDV_ASM_DIR)/$(test:.S=.out))
RISCV_DV_ELF_FILES := $(foreach test,$(RISCV_DV_ASM_FILES),$(BUILD_TEST_RISCVDV_ASM_DIR)/$(test:.S=.elf))

RISCV_DV_FLAGS := \
	--simulator_yaml=$(RISCV_DV_SIM_YAML) \
	--custom_target=$(RISCV_DV_TARGET) \
	--target=$(CONFIG) \
	--isa=$(ISA) \
	--mabi=$(MABI) \
	--simulator=verilator \
	--steps=gen \
	--start_seed=$(RAND_SEED) \
	--stop_on_first_error \
	--gen_timeout=$(RISCVDV_TIMEOUT) \
	--output=$(BUILD_TEST_RISCVDV_DIR) \
	--testlist=$(RISCV_DV_TESTLIST)

$(RISCV_DV_TESTS): %:
	PYTHONPATH=$(PYTHONPATH):$(PYGEN_DIR) $(PYTHON) $(RISCV_DV_RUN_PY) $(RISCV_DV_FLAGS) --test "$@" 2>&1 | tee $(BUILD_TEST_RISCVDV_DIR)/$@.log

$(RISCV_DV_OBJ_FILES): $(BUILD_TEST_RISCVDV_ASM_DIR)/%.out: $(BUILD_TEST_RISCVDV_ASM_DIR)/%.S
	$(RISCV_GCC) $(RISCV_GCC_ARGS) -c $< -o $@

$(RISCV_DV_ELF_FILES): $(BUILD_TEST_RISCVDV_ASM_DIR)/%.elf: $(BUILD_TEST_RISCVDV_ASM_DIR)/%.out
	$(PYTHON) $(ANNOTATE_ELF_PY) --testlist $(RISCV_DV_TESTLIST) --input_file $< --output_file $@

.PHONY: tests $(RISCV_DV_TESTS) 
tests: $(RISCV_DV_ELF_FILES)