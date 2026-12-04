.DEFAULT_GOAL := help

# Lightdash credentials, checked only by the recipes that call Lightdash. The weekly refresh sets LIGHTDASH_URL and
# LIGHTDASH_API_KEY from the environment's secrets; locally, export them yourself (see the README).
LD_AUTH = $(if $(LIGHTDASH_URL),,$(error Set LIGHTDASH_URL to the address of your Lightdash instance (see the README)))$(if $(LIGHTDASH_API_KEY),,$(error Set LIGHTDASH_API_KEY to a Lightdash personal access token (see the README)))

# The Lightdash CLI calls a bare `dbt`, which only exists in the uv environment.
export PATH := $(CURDIR)/.venv/bin:$(PATH)

LIGHTDASH_CLI_VERSION ?= 3.240.5
DBT := uv run dbt
DBT_FLAGS := --project-dir dbt --profiles-dir profiles
LD := lightdash
LIGHTDASH_DIR := lightdash
# Always name the project, so a deploy never lands in whichever project the CLI last used.
# Set it to your project UUID: export LIGHTDASH_PROJECT=... (the weekly refresh sets it from the environment's secret).
LIGHTDASH_PROJECT ?=
# The Google Cloud project that holds the BigQuery datasets. Also read by loaders/bq.py, profiles/ and _sources.yml.
GCP_PROJECT ?= lightdash-analytics
export GCP_PROJECT
SOURCE ?=
FORCE ?=

.PHONY: help
help: ## Show this help
	@printf "\n\033[1mUK housing demo: available commands\033[0m\n\n"
	@grep -E '^[a-zA-Z_-]+:.*##' $(MAKEFILE_LIST) | \
		awk -F ':.*## ' '{printf "  \033[36m%-12s\033[0m %s\n", $$1, $$2}'
	@echo ""

.PHONY: install
install: ## Install Python deps, dbt packages and the Lightdash CLI
	uv sync --locked
	$(DBT) deps $(DBT_FLAGS)
	npm install -g @lightdash/cli@$(LIGHTDASH_CLI_VERSION)

.PHONY: auth
auth: ## Sign in to Google Cloud (opens a browser)
	gcloud auth application-default login

.PHONY: test
test: ## Run the loader unit tests, then the data apps' own tests
	uv run pytest -q
	node --test lightdash/apps/*/tests/*.test.mjs

.PHONY: load
load: ## Load sources into BigQuery (SOURCE=id for one, FORCE=1 to reload unchanged)
	uv run python -m loaders.run $(if $(SOURCE),--source '$(SOURCE)') $(if $(FORCE),--force)

.PHONY: sync-dev-raw
sync-dev-raw: ## Copy every live raw table, _load_log included, into the dev raw dataset
	@for t in $$(bq ls --max_results=1000 --format=json $(GCP_PROJECT):lightdash_demo_housing_raw | python3 -c "import json,sys; print(' '.join(t['tableReference']['tableId'] for t in json.load(sys.stdin) if t['type'] == 'TABLE'))"); do \
		echo "copying $$t"; \
		bq cp -f $(GCP_PROJECT):lightdash_demo_housing_raw.$$t $(GCP_PROJECT):lightdash_demo_housing_dev_raw.$$t || exit 1; \
	done

.PHONY: registry
registry: ## Write the source registry seed from sources.yml
	uv run python -m loaders.registry

.PHONY: build
build: registry ## Seed, run and test all dbt models
	$(DBT) build $(DBT_FLAGS) --no-partial-parse --exclude tag:freshness

.PHONY: freshness
freshness: ## Fail if any source's newest data is older than expected
	$(DBT) test $(DBT_FLAGS) --no-partial-parse --select tag:freshness

.PHONY: parse
parse: registry ## Parse the dbt project
	$(DBT) parse $(DBT_FLAGS) --no-partial-parse

.PHONY: catalog
catalog: registry ## Rewrite tests/fixtures/warehouse_columns.json from the warehouse (commit it)
	$(DBT) docs generate $(DBT_FLAGS) --no-partial-parse --select tag:lightdash
	uv run python -m loaders.warehouse_columns

.PHONY: lint
lint: ## Lint Lightdash charts and dashboards
	@if ls $(LIGHTDASH_DIR)/*/*.yml >/dev/null 2>&1; then $(LD) lint ./$(LIGHTDASH_DIR); else echo "no Lightdash content yet"; fi

.PHONY: require-project
require-project:
	$(if $(LIGHTDASH_PROJECT),,$(error Set LIGHTDASH_PROJECT to the UUID of your Lightdash project (see the README)))

.PHONY: deploy
.PHONY: deploy-once
deploy-once: require-project registry
	$(LD_AUTH)cd dbt && $(LD) deploy --project $(LIGHTDASH_PROJECT) --profiles-dir ../profiles --select tag:lightdash

# A deploy that cannot read the warehouse column types types every column as text and still succeeds, which
# breaks date and boolean filters. Check the deployed types and deploy once more if they were lost.
deploy: require-project ## Deploy the semantic layer to Lightdash
	@$(MAKE) --no-print-directory -f $(firstword $(MAKEFILE_LIST)) deploy-once
	@$(LD_AUTH) python3 $(LIGHTDASH_DIR)/check_deploy_types.py "$(LIGHTDASH_PROJECT)" || { echo "the deploy lost the warehouse column types; deploying again" >&2; \
	  $(MAKE) --no-print-directory -f $(firstword $(MAKEFILE_LIST)) deploy-once && python3 $(LIGHTDASH_DIR)/check_deploy_types.py "$(LIGHTDASH_PROJECT)"; }

.PHONY: upload
# Dashboards pinned to the project homepage, lead first (lightdash/pin_home.py).
PINNED := prices-and-sales market-health across-the-uk

upload: require-project ## Upload charts, dashboards and data apps to Lightdash, then pin the lead dashboards
	$(LD_AUTH)$(LD) upload --force --skip-homepages --allow-custom-dependencies --include-apps --project $(LIGHTDASH_PROJECT) -p ./$(LIGHTDASH_DIR)
	$(LD_AUTH)python3 lightdash/pin_home.py $(PINNED)

.PHONY: validate
validate: parse lint ## Parse dbt and lint Lightdash content (same as CI)

.PHONY: full
full: load build deploy upload freshness ## Load, build, deploy, upload and check freshness
