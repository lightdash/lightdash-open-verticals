.DEFAULT_GOAL := help

# The Lightdash CLI calls a bare `dbt`, which only exists in the uv environment.
export PATH := $(CURDIR)/.venv/bin:$(PATH)

LIGHTDASH_CLI_VERSION ?= 3.240.5
DBT := uv run dbt
DBT_FLAGS := --project-dir dbt --profiles-dir profiles
LD := lightdash
LIGHTDASH_DIR := lightdash
# Always name the project, so a deploy never lands in whichever project the CLI last used.
# `:=` with `or`, so an empty value from the environment (an unset CI secret) still gets the pinned project.
LIGHTDASH_PROJECT := $(or $(LIGHTDASH_PROJECT),8722b7a9-f2e8-4c31-af55-20252da1f5d1)
# The Google Cloud project that holds the BigQuery datasets. Also read by loaders/bq.py, scripts/build_map_meshes.py, profiles/ and _sources.yml.
GCP_PROJECT ?= lightdash-analytics
export GCP_PROJECT
SOURCE ?=
FORCE ?=

.PHONY: help
help: ## Show this help
	@printf "\n\033[1mEsports demo: available commands\033[0m\n\n"
	@grep -E '^[a-zA-Z_-]+:.*##' $(MAKEFILE_LIST) | \
		awk -F ':.*## ' '{printf "  \033[36m%-12s\033[0m %s\n", $$1, $$2}'
	@echo ""

.PHONY: install
install: ## Install Python deps, dbt packages and the Lightdash CLI
	uv sync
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
	uv run python -m loaders.run $(if $(SOURCE),--source $(SOURCE)) $(if $(FORCE),--force)

.PHONY: registry
registry: ## Write the source registry seed from sources.yml
	uv run python -m loaders.registry

.PHONY: build
build: registry ## Seed, run and test all dbt models
	$(DBT) build $(DBT_FLAGS) --no-partial-parse

.PHONY: build-light
build-light: registry ## Build everything except the four models that read the 500M-row states table
	$(DBT) build $(DBT_FLAGS) --no-partial-parse --exclude tag:reads_states

.PHONY: parse
parse: registry ## Parse the dbt project
	$(DBT) parse $(DBT_FLAGS) --no-partial-parse

.PHONY: lint
lint: ## Lint Lightdash charts and dashboards
	@if ls $(LIGHTDASH_DIR)/*/*.yml >/dev/null 2>&1; then $(LD) lint ./$(LIGHTDASH_DIR); else echo "no Lightdash content yet"; fi

.PHONY: deploy
.PHONY: deploy-once
deploy-once: registry
	cd dbt && $(LD) deploy --project $(LIGHTDASH_PROJECT) --profiles-dir ../profiles --select tag:lightdash

# A deploy that cannot read the warehouse column types types every column as text and still succeeds, which
# breaks date and boolean filters. Check the deployed types and deploy once more if they were lost.
deploy: ## Deploy the semantic layer to Lightdash
	@$(MAKE) --no-print-directory -f $(firstword $(MAKEFILE_LIST)) deploy-once
	@$(LD_AUTH) python3 $(LIGHTDASH_DIR)/check_deploy_types.py "$(LIGHTDASH_PROJECT)" || { echo "the deploy lost the warehouse column types; deploying again" >&2; \
	  $(MAKE) --no-print-directory -f $(firstword $(MAKEFILE_LIST)) deploy-once && python3 $(LIGHTDASH_DIR)/check_deploy_types.py "$(LIGHTDASH_PROJECT)"; }

.PHONY: upload
# Dashboards pinned to the project homepage, lead first (lightdash/pin_home.py).
PINNED := how-rounds-are-won economy-and-buys weapons-and-utility

upload: ## Upload charts and dashboards to Lightdash, then pin the lead dashboards
	@if ls $(LIGHTDASH_DIR)/*/*.yml >/dev/null 2>&1; then $(LD) upload --force --skip-homepages --allow-custom-dependencies --project $(LIGHTDASH_PROJECT) -p ./$(LIGHTDASH_DIR) \
	  && LIGHTDASH_PROJECT=$(LIGHTDASH_PROJECT) python3 lightdash/pin_home.py $(PINNED); else echo "no Lightdash content yet"; fi

.PHONY: upload-app
upload-app: ## Upload the round replay app to Lightdash
	$(LD) upload --apps-only --allow-custom-dependencies --app-space esports --project $(LIGHTDASH_PROJECT) -p ./$(LIGHTDASH_DIR)

.PHONY: validate
validate: parse lint ## Parse dbt and lint Lightdash content (same as CI)

.PHONY: full
full: load build deploy upload ## Load, build, deploy and upload
