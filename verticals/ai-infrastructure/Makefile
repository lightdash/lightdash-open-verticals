.DEFAULT_GOAL := help

# Lightdash credentials, loaded only by the recipes that call Lightdash. CI sets LIGHTDASH_URL and LIGHTDASH_API_KEY
# as secrets. Locally the key is this showcase's own service account token (written by showcase.py) and the URL
# comes from the factory's env file, so no recipe holds the factory's personal token.
LIGHTDASH_ENV := $(HOME)/.config/lightdash-showcases/env
LIGHTDASH_TOKEN := $(HOME)/.config/lightdash-demo-ai-infrastructure/lightdash-token
LIGHTDASH_CHART_TYPES_TOKEN := $(HOME)/.config/lightdash-demo-ai-infrastructure/chart-types-token
LD_AUTH = if [ -z "$$LIGHTDASH_API_KEY" ]; then \
	  [ -f $(LIGHTDASH_TOKEN) ] || { echo "no Lightdash token: run showcase.py token ai-infrastructure" >&2; exit 1; }; \
	  LIGHTDASH_API_KEY="$$(cat $(LIGHTDASH_TOKEN))"; export LIGHTDASH_API_KEY; \
	  LIGHTDASH_URL="$${LIGHTDASH_URL:-$$(sed -n 's/^LIGHTDASH_URL=//p' $(LIGHTDASH_ENV) 2>/dev/null)}"; \
	  export LIGHTDASH_URL="$${LIGHTDASH_URL:-https://analytics.lightdash.cloud}"; \
	fi;
LD_AUTH_CHART_TYPES = $(subst $(LIGHTDASH_TOKEN),$(LIGHTDASH_CHART_TYPES_TOKEN),$(subst github ai-infrastructure,token ai-infrastructure --chart-types,$(LD_AUTH)))
# Lightdash CLI uploads need Node 24: use the newest fnm Node 24 if there is one.
NODE24 := $(lastword $(sort $(wildcard $(HOME)/.local/share/fnm/node-versions/v24*/installation/bin)))
# The Lightdash CLI calls a bare `dbt`, which only exists in the uv environment.
export PATH := $(CURDIR)/.venv/bin:$(if $(NODE24),$(NODE24):)$(PATH)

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
	@printf "\n\033[1mAI infrastructure demo: available commands\033[0m\n\n"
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
test: ## Run the loader unit tests
	uv run pytest -q

.PHONY: load
load: ## Load sources into BigQuery (SOURCE=id for one, FORCE=1 to reload unchanged)
	uv run python -m loaders.run $(if $(SOURCE),--source '$(SOURCE)') $(if $(FORCE),--force)

.PHONY: sync-dev-raw
sync-dev-raw: ## Copy every live raw table, _load_log included, into the dev raw dataset
	@tables=$$(bq ls --max_results=1000 --format=json $(GCP_PROJECT):lightdash_demo_ai_infrastructure_raw | jq -r '.[].tableReference.tableId'); \
	test -n "$$tables" || { echo "no raw tables listed"; exit 1; }; \
	for t in $$tables; do \
		echo "copying $$t"; \
		bq cp -f $(GCP_PROJECT):lightdash_demo_ai_infrastructure_raw.$$t $(GCP_PROJECT):lightdash_demo_ai_infrastructure_dev_raw.$$t || exit 1; \
	done

.PHONY: registry
registry: ## Write the source registry seed from sources.yml
	uv run python -m loaders.registry

.PHONY: build
build: registry ## Seed, run and test all dbt models
	$(DBT) build $(DBT_FLAGS) --no-partial-parse

.PHONY: parse
parse: registry ## Parse the dbt project
	$(DBT) parse $(DBT_FLAGS) --no-partial-parse

.PHONY: lint
lint: ## Lint Lightdash charts and dashboards
	@if ls $(LIGHTDASH_DIR)/*/*.yml >/dev/null 2>&1; then $(LD) lint ./$(LIGHTDASH_DIR); else echo "no Lightdash content yet"; fi

.PHONY: require-project
require-project:
	$(if $(LIGHTDASH_PROJECT),,$(error Set LIGHTDASH_PROJECT to the UUID of your Lightdash project (see the README)))

.PHONY: deploy
.PHONY: deploy-once
deploy-once: require-project registry
	@$(LD_AUTH) cd dbt && $(LD) deploy --project $(LIGHTDASH_PROJECT) --profiles-dir ../profiles --select tag:lightdash

# A deploy that cannot read the warehouse column types types every column as text and still succeeds, which
# breaks date and boolean filters. Check the deployed types and deploy once more if they were lost.
deploy: require-project ## Deploy the semantic layer to Lightdash
	@$(MAKE) --no-print-directory -f $(firstword $(MAKEFILE_LIST)) deploy-once
	@$(LD_AUTH) python3 $(LIGHTDASH_DIR)/check_deploy_types.py "$(LIGHTDASH_PROJECT)" || { echo "the deploy lost the warehouse column types; deploying again" >&2; \
	  $(MAKE) --no-print-directory -f $(firstword $(MAKEFILE_LIST)) deploy-once && python3 $(LIGHTDASH_DIR)/check_deploy_types.py "$(LIGHTDASH_PROJECT)"; }

.PHONY: upload
upload: require-project ## Upload charts and dashboards to Lightdash
	@$(LD_AUTH) if ls $(LIGHTDASH_DIR)/*/*.yml >/dev/null 2>&1; then $(LD) upload --force --skip-homepages --allow-custom-dependencies --project $(LIGHTDASH_PROJECT) -p ./$(LIGHTDASH_DIR); else echo "no Lightdash content yet"; fi
	@# Pinning is not part of content as code, so pin the lead dashboard to the home page through the API.
	@$(LD_AUTH) python3 $(LIGHTDASH_DIR)/pin_home.py $(LIGHTDASH_PROJECT)

# Homepages need Admin on the project too, so they use the chart types token (the workflow publishes them on main).
.PHONY: upload-homepages
upload-homepages: require-project ## Upload and publish the homepages in lightdash/homepages (CI does this on main)
	@$(LD_AUTH_CHART_TYPES) if [ -z "$$(python3 $(LIGHTDASH_DIR)/check_chart_types.py --homepage-names)" ]; then \
	  echo "no homepages"; else python3 $(LIGHTDASH_DIR)/check_chart_types.py --homepage-names | tr '\n' '\0' | \
	  xargs -0 sh -c '$(LD) upload --homepages "$$@" --publish --project $(LIGHTDASH_PROJECT) -p ./$(LIGHTDASH_DIR)' _; fi

# Chart type uploads need Admin on the project, so they use the separate chart types token (the chart-types workflow
# does this on every change on main; run it by hand only to try a chart type before merging).
.PHONY: upload-chart-types
upload-chart-types: require-project ## Upload the custom chart types, then wait for each build (CI does this on main)
	@$(LD_AUTH_CHART_TYPES) $(LD) upload --chart-types-only --allow-custom-dependencies --project $(LIGHTDASH_PROJECT) -p ./$(LIGHTDASH_DIR) \
	  && python3 $(LIGHTDASH_DIR)/check_chart_types.py $(LIGHTDASH_PROJECT)

.PHONY: validate
validate: parse lint ## Parse dbt and lint Lightdash content (same as CI)

.PHONY: full
full: load build deploy upload ## Load, build, deploy and upload
