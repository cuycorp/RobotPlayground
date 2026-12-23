# Short names for the long Docker commands. Type "make" to list them.
APP := docker compose run --rm app
# The container cannot see which program on the laptop uses a port, so scripts/port_programs.sh looks first.
ARMS = if programs=$$(sh scripts/port_programs.sh); then set -- -e "RP_PORT_PROGRAMS=$$programs"; fi; \
	docker compose run --rm "$$@" app

.DEFAULT_GOAL := help
.PHONY: help setup build prices status balance devices assign doctor calibrate teleop app test

help: ## List these commands
	@awk -F ':.*## ' '/^[a-z]+:.*## / {printf "  make %-16s %s\n", $$1, $$2}' $(MAKEFILE_LIST)

setup: ## First time only: create .env and the folder for the GPU key
	@mkdir -p ~/.nebius
	@test -f .env && echo ".env already exists, kept as it is" || cp .env.example .env

build: ## Build the two boxes (app and gpu), also after a change in frontend/
	docker compose build

prices: ## Read the GPU price and save it
	docker compose run --rm gpu

# rp status reports failure when a line is red; "|| true" stops make adding its own error message.
status: ## Show what is ready, what is missing and the costs
	@$(APP) rp status || true

balance: ## Save your GPU credits: make balance USD=50
	@test -n "$(USD)" || { echo "Add the amount, for example: make balance USD=50"; exit 1; }
	@$(APP) rp balance $(USD)

devices: ## Show the leader and the follower: found or not, and on which port
	@$(APP) rp devices || true

assign: ## Save which arm is plugged in: make assign ROLE=leader (or follower)
	@test -n "$(ROLE)" || { echo "Add the role, for example: make assign ROLE=leader"; exit 1; }
	@$(APP) rp devices --assign $(ROLE)

doctor: ## Find where the connection to an arm breaks: make doctor (or add ARM=follower)
	@$(ARMS) rp doctor $(if $(ARM),--arm $(ARM)) || true

calibrate: ## Record the ruler of one arm: make calibrate ROLE=leader (or follower)
	@test -n "$(ROLE)" || { echo "Add the role, for example: make calibrate ROLE=leader"; exit 1; }
	@$(ARMS) rp calibrate $(ROLE) || true

teleop: ## The follower copies the leader: make teleop SECONDS=10
	@$(ARMS) rp teleop $(if $(SECONDS),--seconds $(SECONDS)) || true

app: ## Open the app in your browser: http://localhost:8000 (stop it with Ctrl-C)
	@echo "In a few seconds, open http://localhost:8000 in your browser. Stop the app with Ctrl-C."
	@sh scripts/watch_ports.sh docker compose up app || true

test: ## Run the automatic tests of the robot code and of the screens
	$(APP) pytest -q tests -p no:cacheprovider
	docker build --quiet --target screens-test .
