# Harness entry points. All Python runs inside the uv project in bench/.
UV := cd bench && uv run
RUNS ?= 3
ARMS ?= closed_book bm25 dense hybrid hybrid_rerank oracle hipporag2 hydragraph
# Preregistered ablations of hydragraph; hydragraph_memory runs the same algorithm on an in-memory store.
ABLATIONS ?= hydragraph_traversal_off hydragraph_aggregation_off hydragraph_vector_seed_off hydragraph_abstention_off hydragraph_memory
EVAL_ARMS ?= $(ARMS) $(ABLATIONS)
# Shared laptop: cap CPU threads used by torch and tokenizers.
export OMP_NUM_THREADS ?= 4
export TOKENIZERS_PARALLELISM ?= false

.PHONY: data cache test check check-readme verify audit tune eval report analysis efficiency native-load exploratory $(addprefix run-,$(EVAL_ARMS)) hydra-up hydra-down hydra-logs graph-extract graph-load graph-recall

data:
	scripts/fetch_data.sh

# Published replay cache (LLM responses, reader latencies, embeddings) at a pinned revision, sha256-checked.
cache:
	scripts/fetch_cache.sh

test:
	$(UV) ruff check
	$(UV) ruff format --check
	$(UV) pyright
	$(UV) pytest -q

# Tests plus the check that every number in the README matches results/summary.json and results/analysis.json.
check: test check-readme

check-readme:
	$(UV) python ../scripts/check_readme_numbers.py

# make check, then rebuild summary.json and RESULTS.md from the committed run files into a git-ignored
# scratch copy and require both byte-identical to the committed ones. No LLM cache, no API key; the
# only download is the pinned, checksummed MedEvidence CSV when it is not already present.
VERIFY_DIR := bench/.cache/verify-results
verify:
	@test -f data/raw/medEvidence.csv || $(MAKE) data
	HF_HUB_OFFLINE=1 $(MAKE) check
	@mkdir -p $(VERIFY_DIR) && cp -R results/. $(VERIFY_DIR)/
	@$(UV) python -m bench.report --results-dir ../$(VERIFY_DIR) >/dev/null
	@cmp -s results/summary.json $(VERIFY_DIR)/summary.json && cmp -s results/RESULTS.md $(VERIFY_DIR)/RESULTS.md \
		|| { echo "VERIFY FAIL: summary.json or RESULTS.md does not follow from the committed run files" >&2; exit 1; }
	@$(AUDIT) --results-dir ../$(VERIFY_DIR) >/dev/null || { echo "VERIFY FAIL: the as_of or provenance audit failed" >&2; exit 1; }
	@cmp -s results/audit.json $(VERIFY_DIR)/audit.json && cmp -s results/AUDIT.md $(VERIFY_DIR)/AUDIT.md \
		|| { echo "VERIFY FAIL: audit.json or AUDIT.md does not follow from the committed files" >&2; exit 1; }
	@$(UV) python -m bench.efficiency --results-dir ../$(VERIFY_DIR) --svg ../$(VERIFY_DIR)/efficiency.svg >/dev/null
	@cmp -s results/analysis.json $(VERIFY_DIR)/analysis.json && cmp -s results/ANALYSIS.md $(VERIFY_DIR)/ANALYSIS.md \
		&& cmp -s docs/assets/efficiency.svg $(VERIFY_DIR)/efficiency.svg \
		|| { echo "VERIFY FAIL: the efficiency section or chart does not follow from the result files" >&2; exit 1; }
	@echo "VERIFY PASS"

# Post-hoc audit, descriptive (results/audit.json, results/AUDIT.md): replays the committed hydragraph
# retrievals through the API's as_of path and re-checks every finding's provenance. No key, no LLM call,
# no HydraDB; exits non-zero on any leak or broken provenance.
AUDIT := cd bench && PYTHONPATH=../app/api/src uv run python -m bench.audit
audit:
	$(AUDIT)

# Cross-fit retrieval tuning on study recall; writes results/tuning/*.json.
tune:
	$(UV) python -m bench.tuning

# Live (paid) run of one arm, e.g. `make run-bm25`; cached calls are not paid twice.
run-%:
	$(UV) python -m bench.run --arm $* --runs $(RUNS)

# Offline replay of every arm and ablation from the LLM cache, then the report and analysis. Any cache
# miss fails. Graph arms other than hydragraph_memory read HydraDB (`make hydra-up graph-load`). The
# subshell keeps each iteration's `cd bench` from compounding.
eval:
	@for arm in $(EVAL_ARMS); do ($(UV) python -m bench.run --arm $$arm --runs $(RUNS) --offline) || exit 1; done
	$(MAKE) report analysis

report:
	$(UV) python -m bench.report

# Post-hoc analysis (results/ANALYSIS.md, results/analysis.json); reads the LLM cache, makes no calls.
analysis:
	$(UV) python -m bench.analysis

# Accuracy against retrieval latency and cost (post-hoc): the efficiency key of analysis.json, its
# ANALYSIS.md section and docs/assets/efficiency.svg, from summary.json and analysis.json only.
efficiency:
	$(UV) python -m bench.efficiency

# Graph system: HydraDB in Docker, cached Haiku extraction, SelfGraph bulk load, recall check.
COMPOSE := docker compose -f infra/docker-compose.yml
TOKEN_FILE := infra/.hydradb/auth-token

$(TOKEN_FILE):
	mkdir -p $(dir $(TOKEN_FILE))
	umask 077 && openssl rand -hex 32 > $(TOKEN_FILE)

hydra-up: $(TOKEN_FILE)
	$(COMPOSE) up -d
	@for i in $$(seq 1 60); do curl -fsS http://127.0.0.1:$${HYDRA_ADMIN_PORT:-19090}/readyz >/dev/null 2>&1 && echo "hydradb ready" && exit 0; sleep 1; done; echo "hydradb not ready after 60s" >&2; exit 1

hydra-down:
	$(COMPOSE) stop

hydra-logs:
	$(COMPOSE) logs --tail 100 hydradb

# Paid once (~$1.92 with Haiku), then served from bench/.cache/llm.sqlite.
graph-extract:
	$(UV) python -m bench.graph.extract

graph-load: hydra-up
	$(UV) python -m bench.graph.load

graph-recall:
	$(UV) python -m bench.graph.recall

# Post-hoc, exploratory arm (PREREGISTRATION.md, deviation 7): HydraDB's own retrieval API (SelfGraph search) at
# its defaults. Ingest the shared chunks into HydraDB, run three reader runs, then write
# results/hydradb_native/SUMMARY.md. Kept out of summary.json, RESULTS.md and the analysis.
native-load: hydra-up
	$(UV) python -m bench.graph.native

exploratory:
	$(UV) python -m bench.exploratory
