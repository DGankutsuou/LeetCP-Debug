# leetCP Debug — Docker & Local Development Lifecycle Makefile
# Override variables on the command line, e.g.: make up PORT=8080 BIND=0.0.0.0

IMAGE     ?= leetcp-debug
CONTAINER ?= leetcp-debug
PORT      ?= 8000
BIND      ?= 127.0.0.1
PYTHON    ?= .venv/bin/python
VENV      ?= .venv

.DEFAULT_GOAL := help

.PHONY: help all build up start stop restart status logs shell verify dev-setup dev clean fclean re guide

help: ## Show this table of targets and descriptions
	@printf "\n\033[1mleetCP Debug — Available Make Targets\033[0m\n\n"
	@printf "  \033[33m%-12s\033[0m %s\n" "TARGET" "DESCRIPTION"
	@printf "  %-12s %s\n" "------------" "------------------------------------------------------------"
	@awk 'BEGIN {FS = ":.*## "} /^[a-zA-Z0-9_-]+:.*## / {printf "  \033[33m%-12s\033[0m %s\n", $$1, $$2}' $(MAKEFILE_LIST)
	@printf "\nConfigurable variables: IMAGE=%s CONTAINER=%s BIND=%s PORT=%s\n\n" "$(IMAGE)" "$(CONTAINER)" "$(BIND)" "$(PORT)"

all: build up ## Build Docker image and start the container

build: ## Build the multi-arch Docker image
	docker build -t $(IMAGE) .

up: ## Replace and start container on BIND:PORT
	@docker rm -f $(CONTAINER) 2>/dev/null || true
	docker run -d \
		--name $(CONTAINER) \
		-p $(BIND):$(PORT):8000 \
		--restart unless-stopped \
		--memory=2g \
		--cpus=2 \
		--pids-limit=256 \
		$(IMAGE)
	@printf "leetCP Debug is running at http://%s:%s\n" "$(BIND)" "$(PORT)"

start: ## Start an existing stopped container
	docker start $(CONTAINER)

stop: ## Stop the running container
	docker stop $(CONTAINER)

restart: ## Restart the container
	docker restart $(CONTAINER)

status: ## Show status of the container
	docker ps -a --filter name=^/$(CONTAINER)$$

logs: ## Follow container logs (Ctrl+C to detach)
	docker logs -f $(CONTAINER)

shell: ## Open an interactive bash shell inside the container
	docker exec -it $(CONTAINER) /bin/bash

verify: ## Run verify_challenges.py across all 27 challenges (container or local .venv)
	@if docker ps --filter name=^/$(CONTAINER)$$ --filter status=running -q 2>/dev/null | grep -q .; then \
		docker cp verify_challenges.py $(CONTAINER):/app/verify_challenges.py >/dev/null 2>&1 || true; \
		docker exec $(CONTAINER) /app/.venv/bin/python verify_challenges.py; \
	else \
		$(PYTHON) verify_challenges.py; \
	fi

dev-setup: ## Create local Python virtual environment and install dependencies
	@if [ ! -d "$(VENV)" ]; then \
		python3 -m venv $(VENV); \
	fi
	$(VENV)/bin/pip install -r requirements.txt

dev: ## Start local Uvicorn dev server with --reload on BIND:PORT
	$(VENV)/bin/uvicorn main:app --host $(BIND) --port $(PORT) --reload

clean: ## Remove container and local Python/object clutter (keeps Docker image & .venv)
	@docker rm -f $(CONTAINER) 2>/dev/null || true
	find . -path "./$(VENV)" -prune -o -type d \( -name "__pycache__" -o -name ".pytest_cache" \) -exec rm -rf {} +
	find . -path "./$(VENV)" -prune -o -type f \( -name "*.pyc" -o -name "*.o" \) -delete

fclean: clean ## Full clean: also remove Docker image and local .venv
	@docker rmi -f $(IMAGE) 2>/dev/null || true
	rm -rf $(VENV)

re: fclean all ## Full rebuild from scratch (fclean + build + up)

guide: ## Print path to the offline public architecture deep-dive HTML guide
	@printf "Public Offline Study Guide: %s/docs/project-deep-dive.html\n" "$(CURDIR)"
	@printf "Open in browser:\n"
	@printf "  Linux : xdg-open %s/docs/project-deep-dive.html\n" "$(CURDIR)"
	@printf "  macOS : open %s/docs/project-deep-dive.html\n" "$(CURDIR)"
	@printf "  WSL2  : explorer.exe docs\\\\project-deep-dive.html\n"
