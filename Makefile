PYTHON := $(shell command -v python3 2>/dev/null || echo python)
IMAGE_NAME ?= voice-agent-safety-auditor:1.0.0
OUTPUT_DIR ?= output
NUM_CALLS ?= 100000

.PHONY: build run test clean

build:
	@if command -v docker >/dev/null 2>&1 && docker info >/dev/null 2>&1; then \
		docker build -t $(IMAGE_NAME) .; \
	else \
		$(PYTHON) -m compileall -q src tests; \
	fi

run: build
	@mkdir -p $(OUTPUT_DIR)
	@if command -v docker >/dev/null 2>&1 && docker info >/dev/null 2>&1; then \
		docker run --rm -v "$(CURDIR)/$(OUTPUT_DIR):/app/output" $(IMAGE_NAME) \
			python -m src.cli --num-calls $(NUM_CALLS) --output-dir /app/output; \
	else \
		$(PYTHON) -m src.cli --num-calls $(NUM_CALLS) --output-dir $(OUTPUT_DIR); \
	fi

test:
	$(PYTHON) -m pytest -v

clean:
	rm -rf $(OUTPUT_DIR) .pytest_cache .hypothesis
	find src tests -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
