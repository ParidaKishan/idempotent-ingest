all: data load dbt test

data:
	python scripts/generate_data.py

load:
	python -m ingest.load

dbt:
	dbt build --project-dir warehouse --profiles-dir warehouse

test:
	python -m unittest discover tests

clean:
	rm -f data/*.duckdb data/inbox/*.csv
	rm -rf warehouse/target warehouse/logs
