-include env.mk
# Deploy step. Writes catalog/, which web/index.php reads. The corpus is not copied.
# Default corpus is ../ecu-corpus. Set ECU_CORPUS to use another directory.

ROOT := $(abspath $(dir $(lastword $(MAKEFILE_LIST))))
ECU_CORPUS ?= $(abspath $(ROOT)/../ecu-corpus)

.PHONY: all test catalog

all: catalog

test:
	@yq . vehicles.yaml > /dev/null

catalog: test
	@test -f "$(ECU_CORPUS)/corpus.tsv" && test -d "$(ECU_CORPUS)/images" || { echo "$(ECU_CORPUS) needs corpus.tsv and images/" >&2; exit 1; }
	mkdir -p catalog
	python3 -m ecushape.flash "$(ECU_CORPUS)" -o catalog/flash-shape-catalog.tsv
	python3 -m ecushape.kwp "$(ECU_CORPUS)" -o catalog/kwp-shape-catalog.tsv
