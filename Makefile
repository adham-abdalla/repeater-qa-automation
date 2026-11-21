# Builds the repeater library for the Python tests and runs the C unit tests.
CC      ?= gcc
CFLAGS  ?= -std=c11 -O2 -Wall -Wextra -Werror -pedantic
BUILD   := build

ifeq ($(OS),Windows_NT)
  LIB := $(BUILD)/repeater.dll
  EXE := .exe
else
  LIB := $(BUILD)/librepeater.so
  EXE :=
endif

.PHONY: all lib test test-c test-py report clean

all: lib

$(BUILD):
	mkdir -p $(BUILD)

lib: | $(BUILD)
	$(CC) $(CFLAGS) -shared -fPIC -o $(LIB) src/repeater.c

# C unit tests (on Linux also with AddressSanitizer + UndefinedBehaviorSanitizer)
test-c: | $(BUILD)
	$(CC) $(CFLAGS) $(SANITIZE) -Isrc -o $(BUILD)/test_repeater$(EXE) tests/test_repeater.c src/repeater.c
	./$(BUILD)/test_repeater$(EXE)

test-py: lib
	python -m pytest -q

report: lib
	python -m pytest -q --junitxml=$(BUILD)/results.xml
	python tools/traceability.py $(BUILD)/results.xml docs/TRACEABILITY.md

test: test-c test-py

clean:
	rm -rf $(BUILD)
