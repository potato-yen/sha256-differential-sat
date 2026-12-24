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
.PHONY: all example test test-c $(RUN_C_TESTS) test-hashlib test-cnf test-cnf-kissat test-cnf-cadical test-experiment-analysis test-level0 build-kissat-probe clean help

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

# Read-only level-0 probe build of Kissat 4.0.4 for P3. It is cloned from
# the pinned original tree, which is never modified, and is only for
# mechanism analysis, never for performance timing.
KISSAT_SRC = build/kissat-4.0.4
KISSAT_PROBE_DIR = build/kissat-4.0.4-probe
KISSAT_PROBE = $(KISSAT_PROBE_DIR)/build/kissat
KISSAT_COMMIT = 8af8e56f174b778aef3aa45af9f739b2a5f492c2
KISSAT_PROBE_PATCH = scripts/patches/kissat-4.0.4-level0-probe.patch

build-kissat-probe: $(KISSAT_PROBE_PATCH)
	test "$$(git -C $(KISSAT_SRC) rev-parse HEAD)" = "$(KISSAT_COMMIT)"
	test -z "$$(git -C $(KISSAT_SRC) status --porcelain)"
	rm -rf $(KISSAT_PROBE_DIR)
	git clone -q $(KISSAT_SRC) $(KISSAT_PROBE_DIR)
	git -C $(KISSAT_PROBE_DIR) -c advice.detachedHead=false checkout -q $(KISSAT_COMMIT)
	git -C $(KISSAT_PROBE_DIR) apply $(CURDIR)/$(KISSAT_PROBE_PATCH)
	cd $(KISSAT_PROBE_DIR) && ./configure && $(MAKE)

test-level0: $(CNF_TRACE_DRIVER)
	CNF_TRACE_DRIVER="$(CNF_TRACE_DRIVER)" KISSAT="$(KISSAT_SRC)/build/kissat" KISSAT_PROBE="$(KISSAT_PROBE)" \
		$(PYTHON) -m unittest discover -s tests -p test_level0.py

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
	@echo "  build-kissat-probe  Rebuild the read-only level-0 Kissat probe in $(KISSAT_PROBE_DIR)/"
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
