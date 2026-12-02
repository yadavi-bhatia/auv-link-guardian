PY := .venv/bin/python
WOA := https://www.ncei.noaa.gov/data/oceans/woa/WOA23/DATA

setup:            ## venv + libraries (needs: brew install openjdk@17)
	python3.12 -m venv .venv && .venv/bin/pip install -r requirements.txt && .venv/bin/pip install -e .

ocean:            ## download NOAA World Ocean Atlas 2023 (1 deg, annual) and extract profiles
	mkdir -p data/ocean
	curl -fL -o data/ocean/woa23_decav_t00_01.nc $(WOA)/temperature/netcdf/decav/1.00/woa23_decav_t00_01.nc
	curl -fL -o data/ocean/woa23_decav_s00_01.nc $(WOA)/salinity/netcdf/decav/1.00/woa23_decav_s00_01.nc
	$(PY) scripts/s01_ocean_profiles.py

data:             ## Spark: simulate missions, then features + labels
	$(PY) scripts/s02_generate_spark.py
	$(PY) scripts/s03_features_spark.py

train:            ## Spark MLlib full-data baseline, then all models + evaluation
	$(PY) scripts/s04_spark_lr.py
	$(PY) scripts/s05_train_evaluate.py
	$(PY) scripts/s06_analysis.py

web:              ## main demo: http://localhost:8000
	.venv/bin/uvicorn app.server:app --port 8000

test:
	.venv/bin/pytest -q

budget:
	$(PY) -c "from auvcomms import budget, config; budget.check(config.load(), 0, 'now')"

all: ocean data train
