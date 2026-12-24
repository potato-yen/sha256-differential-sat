# Build and test rules for the SHA-256 reference implementation.
# Compatible with GNU Make 3.81 (the version shipped with macOS).

# ---------------------------------------------------------------------------
# Toolchain and flags (override on the command line, e.g. `make CC=gcc`)
# ---------------------------------------------------------------------------
CC     = cc
AR     = ar
PYTHON = python3
KISSAT = kissat

WARN_CFLAGS ?= -Wall -Wextra -Wpedantic -Wconversion -Wshadow
WERROR      ?= -Werror
CFLAGS      ?= -O0 -g
CPPFLAGS    ?=
LDFLAGS     ?=
LDLIBS      ?=

ALL_CPPFLAGS = -Iinclude $(CPPFLAGS)
ALL_CFLAGS   = -std=c11 $(WARN_CFLAGS) $(WERROR) $(CFLAGS)
DEPFLAGS     = -MMD -MP

# ---------------------------------------------------------------------------
# Build artifacts
# ---------------------------------------------------------------------------
BUILD_DIR    = build

LIB          = $(BUILD_DIR)/libsha256.a
LIB_OBJS     = $(BUILD_DIR)/sha256.o

EXAMPLE      = $(BUILD_DIR)/sha256-example
C_TEST_NAMES = test_sha256 test_literature_collisions test_auxiliary_conditions \
               test_alamgir2024
C_TESTS      = $(addprefix $(BUILD_DIR)/,$(C_TEST_NAMES))
RUN_C_TESTS  = $(addprefix run-,$(C_TEST_NAMES))
HASH_DRIVER  = $(BUILD_DIR)/hash_driver
CNF_TRACE_DRIVER = $(BUILD_DIR)/cnf_trace_driver

# Every executable is built from a single object file of the same name,
# linked against the reference library.
PROGRAMS     = $(EXAMPLE) $(C_TESTS) $(HASH_DRIVER) $(CNF_TRACE_DRIVER)
OBJS         = $(LIB_OBJS) $(PROGRAMS:=.o)

# Locate .c sources across src/, tests/, and examples/ (basenames must be unique).
vpath %.c src tests examples

.DELETE_ON_ERROR:
.PHONY: all example test test-c $(RUN_C_TESTS) test-hashlib test-cnf test-cnf-kissat test-cnf-cadical test-experiment-analysis test-level0 clean help

# ---------------------------------------------------------------------------
# User-facing targets
# ---------------------------------------------------------------------------
all: $(LIB) $(PROGRAMS)

example: $(EXAMPLE)
	$(EXAMPLE)

test: test-c test-hashlib test-cnf test-experiment-analysis

test-c: $(RUN_C_TESTS)

$(RUN_C_TESTS): run-%: $(BUILD_DIR)/%
	$<

test-hashlib: $(HASH_DRIVER)
	$(PYTHON) tests/test_hashlib.py $(HASH_DRIVER)

test-cnf: $(CNF_TRACE_DRIVER)
	CNF_TRACE_DRIVER="$(CNF_TRACE_DRIVER)" $(PYTHON) -m unittest discover -s tests -p test_cnf.py
	$(PYTHON) -m unittest discover -s tests -p test_formal_cnf_integrity.py

test-cnf-kissat: $(CNF_TRACE_DRIVER)
	CNF_TRACE_DRIVER="$(CNF_TRACE_DRIVER)" CNF_TEST_KISSAT="$(KISSAT)" $(PYTHON) -m unittest discover -s tests -p test_cnf.py
	CNF_TRACE_DRIVER="$(CNF_TRACE_DRIVER)" CNF_TEST_KISSAT="$(KISSAT)" $(PYTHON) -m unittest discover -s tests -p test_run_experiment.py

CADICAL = build/cadical-2.2.1/build/cadical

test-cnf-cadical: $(CNF_TRACE_DRIVER)
	CNF_TRACE_DRIVER="$(CNF_TRACE_DRIVER)" CNF_TEST_CADICAL="$(CADICAL)" $(PYTHON) -m unittest discover -s tests -p test_cnf_cadical.py

test-experiment-analysis: $(CNF_TRACE_DRIVER)
	$(PYTHON) -m unittest discover -s tests -p test_dashboard_data.py
	$(PYTHON) -m unittest discover -s tests -p test_experiment_analysis.py
	$(PYTHON) -m unittest discover -s tests -p test_fixed_input_checks.py
	CNF_TRACE_DRIVER="$(CNF_TRACE_DRIVER)" $(PYTHON) -m unittest discover -s tests -p test_run_experiment.py
	CNF_TRACE_DRIVER="$(CNF_TRACE_DRIVER)" $(PYTHON) -m unittest discover -s tests -p test_followup.py
	$(PYTHON) -m unittest discover -s tests -p test_stats_v2.py
	CNF_TRACE_DRIVER="$(CNF_TRACE_DRIVER)" $(PYTHON) -m unittest discover -s tests -p test_cadical_experiment.py

test-level0: $(CNF_TRACE_DRIVER)
	CNF_TRACE_DRIVER="$(CNF_TRACE_DRIVER)" $(PYTHON) -m unittest discover -s tests -p test_level0.py

clean:
	rm -rf $(BUILD_DIR)

help:
	@echo "Targets:"
	@echo "  all           Build library, example, and test binaries (default)"
	@echo "  example       Build and run sha256-example"
	@echo "  test          Run C, hashlib, CNF, and experiment analysis tests"
	@echo "  test-c        Run C unit, literature-collision, and auxiliary diagnostics"
	@echo "  test-hashlib  Cross-check against Python hashlib"
	@echo "  test-cnf      Verify CNF generation, published CNF hashes and known witnesses without a solver"
	@echo "  test-cnf-kissat  Verify fixed-input CNFs with Kissat (set KISSAT as needed)"
	@echo "  test-cnf-cadical  Verify fixed-input CNFs of the P1 variants with CaDiCaL (set CADICAL as needed)"
	@echo "  test-experiment-analysis  Verify fixed-input checks and experiment summaries"
	@echo "  test-level0   Check the P3 level-0 propagation tool on synthetic CNFs"
	@echo "  clean         Remove $(BUILD_DIR)/"

# ---------------------------------------------------------------------------
# Compilation rules
# ---------------------------------------------------------------------------
$(BUILD_DIR):
	mkdir -p $@

$(BUILD_DIR)/%.o: %.c | $(BUILD_DIR)
	$(CC) $(ALL_CPPFLAGS) $(ALL_CFLAGS) $(DEPFLAGS) -c $< -o $@

$(LIB): $(LIB_OBJS)
	rm -f $@
	$(AR) rcs $@ $^

$(PROGRAMS): $(BUILD_DIR)/%: $(BUILD_DIR)/%.o $(LIB)
	$(CC) $(ALL_CFLAGS) $(LDFLAGS) $^ $(LDLIBS) -o $@

# Header dependencies generated by -MMD -MP.
-include $(OBJS:.o=.d)
