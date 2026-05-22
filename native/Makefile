# Makefile for Prometheus Native Library
# Builds all C source files into a shared library (.so) for Python ctypes binding.
#
# Targets:
#   make          - Build the shared library (libprometheus.so)
#   make test     - Build and run all standalone test binaries
#   make clean    - Remove all build artifacts
#   make all      - Build both shared library and test binaries
#
# Requirements: gcc (with C11 support), GNU make

CC       = gcc
CFLAGS   = -std=c11 -O3 -fPIC -Wall -Wextra -pedantic
LDFLAGS  = -shared -lm
TESTLIBS = -lm

# Source files
SRCS     = save_parser.c xor_scanner.c entropy.c
HEADERS  = save_parser.h xor_scanner.h entropy.h

# Object files (position-independent code for shared library)
OBJS     = $(SRCS:.c=.o)

# Shared library output
LIBNAME  = libprometheus.so

# Test binaries
TEST_BINS = test_save_parser test_xor_scanner test_entropy

# Default target: build the shared library
.PHONY: all
all: $(LIBNAME)

# Build shared library from all object files
$(LIBNAME): $(OBJS)
	$(CC) $(CFLAGS) $(LDFLAGS) -o $@ $^
	@echo "=== Built $(LIBNAME) successfully ==="

# Compile each .c file to position-independent object code
%.o: %.c $(HEADERS)
	$(CC) $(CFLAGS) -c -o $@ $<

# --- Test targets ---

.PHONY: test
test: $(TEST_BINS)
	@echo "=== Running all tests ==="
	@echo ""
	./test_save_parser
	@echo ""
	./test_xor_scanner
	@echo ""
	./test_entropy
	@echo ""
	@echo "=== All tests completed ==="

# Build save_parser test binary
test_save_parser: save_parser.c save_parser.h
	$(CC) $(CFLAGS) -DTEST -o $@ save_parser.c $(TESTLIBS)

# Build xor_scanner test binary
test_xor_scanner: xor_scanner.c xor_scanner.h
	$(CC) $(CFLAGS) -DTEST -o $@ xor_scanner.c $(TESTLIBS)

# Build entropy test binary
test_entropy: entropy.c entropy.h
	$(CC) $(CFLAGS) -DTEST -o $@ entropy.c $(TESTLIBS)

# --- Individual test targets ---

.PHONY: test-parser test-xor test-entropy
test-parser: test_save_parser
	./test_save_parser

test-xor: test_xor_scanner
	./test_xor_scanner

test-entropy: test_entropy
	./test_entropy

# --- Clean target ---

.PHONY: clean
clean:
	rm -f $(OBJS) $(LIBNAME) $(TEST_BINS)
	@echo "=== Clean complete ==="

# --- Help target ---

.PHONY: help
help:
	@echo "Prometheus Native Library - Build System"
	@echo ""
	@echo "Targets:"
	@echo "  make            Build libprometheus.so (shared library)"
	@echo "  make test       Build and run all test binaries"
	@echo "  make clean      Remove all build artifacts"
	@echo "  make all        Build library and test binaries (does not run tests)"
	@echo "  make test-parser   Run only save_parser tests"
	@echo "  make test-xor      Run only xor_scanner tests"
	@echo "  make test-entropy  Run only entropy tests"
	@echo "  make help       Show this help message"
	@echo ""
	@echo "To use with Python ctypes:"
	@echo "  import ctypes"
	@echo "  lib = ctypes.CDLL('./libprometheus.so')"
