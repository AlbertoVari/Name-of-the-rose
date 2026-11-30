PYTHON ?= python3
SOURCE ?= .upstream
CARDDEMO_SOURCE ?= .carddemo

.PHONY: test validate build check demo carddemo-check carddemo-runtime app app-package app-test
test:
	$(PYTHON) -m unittest discover -s tests -v
	$(PYTHON) -m unittest discover -s orchestration -p 'test_*.py' -v
	$(PYTHON) orchestration/check.py orchestration/run.example.json

validate:
	$(PYTHON) -m rose validate --source $(SOURCE)

build:
	$(PYTHON) -m rose build --source $(SOURCE) --output build

check: test validate
	$(PYTHON) -m rose build --source $(SOURCE) --output build --check

demo:
	$(PYTHON) -m rose query "double-entry"
	$(PYTHON) -m rose query "threshold"
	$(PYTHON) -m rose query "CTRFIL0"

carddemo-check:
	$(PYTHON) -m rose.carddemo_model validate --source $(CARDDEMO_SOURCE)
	$(PYTHON) -m rose.carddemo_model build --source $(CARDDEMO_SOURCE) --output build/carddemo --check

carddemo-runtime:
	$(PYTHON) runtime/carddemo/run.py --source $(CARDDEMO_SOURCE) --work .runtime-carddemo --report .runtime-carddemo/report.json

app:
	$(PYTHON) -m streamlit run app.py --server.address=127.0.0.1

app-package:
	$(PYTHON) scripts/package_app.py

app-test:
	$(PYTHON) -m unittest discover -s app_tests -v
