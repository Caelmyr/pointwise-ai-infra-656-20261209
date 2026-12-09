PYTHON ?= python3
CC ?= cc
CFLAGS ?= -O3 -std=c11 -Wall -Wextra -Werror
SCAN = couponbench/distance/scan

.PHONY: all test clean
all: $(SCAN).so

$(SCAN).so: $(SCAN).c
	$(CC) $(CPPFLAGS) $(CFLAGS) -fPIC -shared $(LDFLAGS) $< -o $@

test: all
	$(PYTHON) -B -m unittest discover -s tests -v

clean:
	$(RM) $(SCAN).so
