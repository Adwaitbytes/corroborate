# Harness entry points. All Python runs inside the uv project in bench/.
UV := cd bench && uv run
RUNS ?= 3
ARMS ?= closed_book bm25 dense hybrid hybrid_rerank oracle
# Shared laptop: cap CPU threads used by torch and tokenizers.
export OMP_NUM_THREADS ?= 4
export TOKENIZERS_PARALLELISM ?= false

.PHONY: data test tune eval report $(addprefix run-,$(ARMS))

data:
	scripts/fetch_data.sh

test:
	$(UV) ruff check
	$(UV) ruff format --check
	$(UV) pyright
	$(UV) pytest -q

# Cross-fit retrieval tuning on study recall; writes results/tuning/*.json.
tune:
	$(UV) python -m bench.tuning

# Live (paid) run of one arm, e.g. `make run-bm25`; cached calls are not paid twice.
run-%:
	$(UV) python -m bench.run --arm $* --runs $(RUNS)

# Offline replay of every arm from the LLM cache, then the report. Any cache miss fails.
eval:
	@for arm in $(ARMS); do $(UV) python -m bench.run --arm $$arm --runs $(RUNS) --offline || exit 1; done
	$(MAKE) report

report:
	$(UV) python -m bench.report
