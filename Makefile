COMPOSE := docker compose -f infra/docker-compose.yml
TOKEN_FILE := infra/.hydradb/auth-token

.PHONY: hydra-up hydra-down hydra-logs graph-extract graph-load graph-recall test lint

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

graph-extract:
	cd bench && uv run python -m bench.graph.extract

graph-load:
	cd bench && uv run python -m bench.graph.load

graph-recall:
	cd bench && uv run python -m bench.graph.recall

test:
	cd bench && uv run pytest -q

lint:
	cd bench && uv run ruff check . && uv run ruff format --check . && uv run pyright
