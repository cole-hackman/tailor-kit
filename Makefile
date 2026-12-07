# Every test in the repo. Nothing here touches a live form, the Desk or the network.
TESTS := $(wildcard scripts/test_*.py) scripts/jobfeed/test_jobfeed.py

.PHONY: check
check:
	@fail=0; for t in $(TESTS); do \
		if python3 $$t >/dev/null 2>&1; then echo "ok   $$t"; \
		else echo "FAIL $$t"; fail=1; fi; \
	done; \
	git diff --quiet resumes/master || { echo "FAIL masters changed"; fail=1; }; \
	exit $$fail

# Run the example candidate through the pipeline end to end: compile the
# example variant, file it in its role folder, build the .txt, then audit.
EXAMPLE_SLUG := swe-example-co-software-engineer-intern
EXAMPLE_DIR := 1 Pending Submission/Example Co/Software Engineer Intern
PREFIX = $(shell python3 -c 'import json; print(json.load(open("config/candidate.json"))["file_prefix"])')

.PHONY: example
example:
	python3 scripts/check-resume.py resumes/tailored/$(EXAMPLE_SLUG).tex
	tectonic -o resumes/tailored resumes/tailored/$(EXAMPLE_SLUG).tex
	mkdir -p "$(EXAMPLE_DIR)"
	cp resumes/tailored/$(EXAMPLE_SLUG).pdf "$(EXAMPLE_DIR)/$(PREFIX)_Resume.pdf"
	cp resumes/tailored/$(EXAMPLE_SLUG).tex "$(EXAMPLE_DIR)/$(PREFIX)_Resume.tex"
	cp jobs/example-co-software-engineer-intern.md "$(EXAMPLE_DIR)/posting.md"
	python3 scripts/tex2txt.py resumes/tailored/$(EXAMPLE_SLUG).tex "$(EXAMPLE_DIR)/$(PREFIX)_Resume.txt" "$(EXAMPLE_DIR)/$(PREFIX)_Resume.pdf"
	python3 scripts/audit.py $(EXAMPLE_SLUG) "$(EXAMPLE_DIR)" "Example Co" "Software Engineer Intern"
