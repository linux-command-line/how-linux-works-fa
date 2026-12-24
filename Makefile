PY ?= python3
.PHONY: selftest sample layout check pdf proof cover clean
selftest:   ## run the tool self-tests on the fixtures
	$(PY) tools/validate_unit.py tests/fixtures/sample.en.md tests/fixtures/sample.fa.md
	$(PY) tools/check_typography.py tests/fixtures/sample.fa.md
	$(PY) tools/check_glossary.py tests/fixtures/sample.en.md tests/fixtures/sample.fa.md
sample:     ## build the fixture PDF
	$(PY) tools/build_pdf.py build/sample.pdf tests/fixtures/sample.fa.md
layout:     ## build the fixture that exercises every layout component
	$(PY) tools/build_pdf.py build/layout.pdf tests/fixtures/layout.fa.md
check:      ## integrity and quality checks
	$(PY) tools/book.py verify
	$(PY) tools/check_typography.py
	$(PY) tools/check_ltr.py
	$(PY) tools/check_glossary_evidence.py --strict
	@if [ -d book/src/en ]; then $(MAKE) --no-print-directory check-source; fi
check-source:  ## compare with the English source, where a copy is present
	@for f in $$(cd book/src/fa && find . -name '*.md' ! -path './back/index.md' | sort); do \
	  $(PY) tools/validate_unit.py book/src/en/$$f book/src/fa/$$f >/dev/null || { echo "FAIL $$f"; exit 1; }; \
	  $(PY) tools/check_glossary.py book/src/en/$$f book/src/fa/$$f >/dev/null || { echo "FAIL glossary $$f"; exit 1; }; done; echo "all units valid"
	@if [ -f tools/check_index.py ]; then $(PY) tools/check_index.py; fi

pdf:        ## build the full book
	$(PY) tools/assemble.py build/how-linux-works-fa.pdf
proof:      ## page-by-page layout check of the built book
	$(PY) tools/check_layout.py build/how-linux-works-fa.pdf
	$(PY) tools/finalize_pdf.py build/how-linux-works-fa.pdf --check
cover:      ## redraw the cover from book.yaml
	$(PY) tools/make_cover.py && $(PY) tools/render_cover.py
clean:
	sh tools/clean.sh
