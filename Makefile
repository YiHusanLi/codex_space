.PHONY: test check

test:
	python -m unittest discover -s tests -v

check:
	python -m compileall -q taifex_predictor tests
	python -m unittest discover -s tests -v
