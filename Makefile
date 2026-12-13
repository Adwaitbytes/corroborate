# Harness entry points. All Python runs inside the uv project in bench/.
UV := cd bench && uv run
RUNS ?= 3
ARMS ?= closed_book bm25 dense hybrid hybrid_rerank oracle hipporag2 hydragraph
# Shared laptop: cap CPU threads used by torch and tokenizers.
export OMP_NUM_THREADS ?= 4
export TOKENIZERS_PARALLELISM ?= false

.PHONY: data test tune eval report $(addprefix run-,$(ARMS)) hydra-up hydra-down hydra-logs graph-extract graph-load graph-recall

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
