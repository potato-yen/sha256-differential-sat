CC = cc
AR = ar
CPPFLAGS = -Iinclude
CFLAGS = -std=c11 -O0 -g -Wall -Wextra -Wpedantic -Wconversion -Wshadow -Werror
PYTHON = python3

.PHONY: all example test test-c test-hashlib

all: build/libsha256.a

build:
	mkdir -p build

build/sha256.o: src/sha256.c include/sha256.h | build
	$(CC) $(CPPFLAGS) $(CFLAGS) -c src/sha256.c -o $@

build/libsha256.a: build/sha256.o
	$(AR) rcs $@ $<

build/sha256-example: sha256-example.c build/libsha256.a include/sha256.h | build
	$(CC) $(CPPFLAGS) $(CFLAGS) sha256-example.c build/libsha256.a $(LDFLAGS) -o $@

example: build/sha256-example
	./build/sha256-example

build/test_sha256: tests/test_sha256.c build/libsha256.a include/sha256.h | build
	$(CC) $(CPPFLAGS) $(CFLAGS) tests/test_sha256.c build/libsha256.a $(LDFLAGS) -o $@

build/test_literature_collisions: tests/test_literature_collisions.c build/libsha256.a include/sha256.h | build
	$(CC) $(CPPFLAGS) $(CFLAGS) tests/test_literature_collisions.c build/libsha256.a $(LDFLAGS) -o $@

build/hash_driver: tests/hash_driver.c build/libsha256.a include/sha256.h | build
	$(CC) $(CPPFLAGS) $(CFLAGS) tests/hash_driver.c build/libsha256.a $(LDFLAGS) -o $@

test-c: build/test_sha256 build/test_literature_collisions
	./build/test_sha256
	./build/test_literature_collisions

test-hashlib: build/hash_driver
	$(PYTHON) tests/test_hashlib.py ./build/hash_driver

test: test-c test-hashlib
