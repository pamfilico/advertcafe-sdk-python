.PHONY: install test scan

## install   editable install with the test dependencies, in .venv
install:
	python3 -m venv .venv && .venv/bin/pip install -q -e ".[dev]"

## test      the whole suite; no network, no account
test: install
	.venv/bin/pytest -q

## scan      what GitHub would get from HEAD: secrets, internal names, public IPs (pushes nothing)
scan:
	scripts/publish-github.sh --scan
