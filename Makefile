PY ?= /workspace/quant-env/bin/python
export PYTHONPATH := $(CURDIR)

.PHONY: asset-presets data data-snapshot test reproduce charts table signals dashboard projections lint all

data:            ## download prices from yfinance into the local cache
	$(PY) scripts/download_data.py

data-snapshot:   ## seed the cache from frozen CSV snapshots: make data-snapshot SNAPSHOT_DIRS="dir1 dir2"
	$(PY) scripts/download_data.py $(foreach d,$(SNAPSHOT_DIRS),--snapshot-dir $(d))

test:
	$(PY) -m pytest -q

reproduce:       ## re-run S4/S8 and compare with Zeus's reported numbers
	$(PY) scripts/reproduce.py --label yfinance

charts:
	$(PY) scripts/make_charts.py --label yfinance

table:
	$(PY) scripts/make_results_table.py --label yfinance

signals:
	$(PY) -m council_quant.signals --offline --out results/signals.json

dashboard:      ## write dashboard series, manifest, failed-strategy JSON and signals
	$(PY) scripts/reproduce_poseidon_hades.py --offline
	$(PY) scripts/make_dashboard.py --offline

projections:    ## hypothetical 2027 projections from out-of-sample results
	$(PY) -m council_quant.projections

asset-presets:  ## historical statistics for earnings calculator presets
	$(PY) scripts/make_asset_presets.py

lint:
	$(PY) -m ruff check .

all: data reproduce charts table dashboard test
