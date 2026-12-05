VASM ?= vasmm68k_mot

qlbits_rext: qlbits_rext_asm
	$(VASM) -m68000 -Fbin -o $@ $<

qlbits_rext_asm: src/entry_asm src/cat_asm src/ls_asm src/cp_asm src/file_asm src/history_asm
	cat $^ > $@
	printf '\n        end\n' >> $@

PYTHON ?= python3

.PHONY: test test-cp
test: qlbits_rext
	$(PYTHON) tests/smoke.py

test-cp: qlbits_rext
	$(PYTHON) tests/cp_matrix.py
