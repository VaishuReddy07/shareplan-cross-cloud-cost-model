.PHONY: install test build clean

install:
	python -m pip install -e ".[dev]"

test:
	python -m pytest -q

build:
	python -m shareplan.cli --config config/pricing.yaml --data data --out outputs

clean:
	rm -rf .pytest_cache
