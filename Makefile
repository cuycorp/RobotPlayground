# Short names for the long Docker commands. Type "make" to list them.
APP := docker compose run --rm app
# The container cannot see which program on the laptop uses a port, or the phone, so two scripts look first.
ARMS = if programs=$$(sh scripts/port_programs.sh); then set -- -e "RP_PORT_PROGRAMS=$$programs"; fi; \
	if phone=$$(sh scripts/phone_state.sh); then set -- "$$@" -e "RP_PHONE=$$phone"; fi; \
	docker compose run --rm "$$@" app

.DEFAULT_GOAL := help
.PHONY: help setup build prices status balance devices assign doctor specs calibrate teleop record replay camera camera-driver app test

help: ## List these commands
	@awk -F ':.*## ' '/^[a-z-]+:.*## / {printf "  make %-16s %s\n", $$1, $$2}' $(MAKEFILE_LIST)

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

doctor: ## Find where a connection breaks: make doctor (or add ARM=follower, or CAMERA=exterior)
	@$(ARMS) rp doctor $(if $(ARM),--arm $(ARM)) $(if $(CAMERA),--camera $(CAMERA)) || true

specs: ## Show what the arms are made of, and how far each joint can turn
	@$(APP) rp specs || true

calibrate: ## Record the ruler of one arm: make calibrate ROLE=leader (or follower)
	@test -n "$(ROLE)" || { echo "Add the role, for example: make calibrate ROLE=leader"; exit 1; }
	@$(ARMS) rp calibrate $(ROLE) || true

teleop: ## The follower copies the leader: make teleop SECONDS=10
	@$(ARMS) rp teleop $(if $(SECONDS),--seconds $(SECONDS)) || true

record: ## Record demonstrations: make record EPISODES=5 (also SECONDS=30 for one, READY=10 between two)
	@$(ARMS) rp record $(if $(EPISODES),--episodes $(EPISODES)) $(if $(SECONDS),--seconds $(SECONDS)) $(if $(READY),--ready $(READY)) || true

replay: ## The follower repeats a demonstration, alone: make replay EPISODE=1
	@$(ARMS) rp replay $(or $(EPISODE),1) || true

camera: ## Use your phone as the exterior camera: make camera IP=<address in DroidCam> (or IP=usb)
	@sh scripts/phone_camera.sh "$(IP)" || true

camera-driver: ## Once: start the virtual camera at every start of the laptop, so the button in the app is enough
	@sh scripts/camera_driver.sh || true

app: ## Open the app in your browser: http://localhost:8000 (stop it with Ctrl-C)
	@echo "In a few seconds, open http://localhost:8000 in your browser. Stop the app with Ctrl-C."
	@sh scripts/watch_ports.sh docker compose up app || true

test: ## Run the automatic tests of the robot code and of the screens
	$(APP) pytest -q tests -p no:cacheprovider
	docker build --quiet --target screens-test .
