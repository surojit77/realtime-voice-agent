.PHONY: setup run run-mock check test bench bench-pipeline bench-vision bench-llm bench-turn vad-eval docker

setup:
	pip install -r requirements.txt
	python scripts/fetch_vad_model.py

run:
	python -m uvicorn app.main:app --host 0.0.0.0 --port 8000

run-mock:
	ASR_PROVIDER=mock LLM_PROVIDER=mock TTS_PROVIDER=mock python -m uvicorn app.main:app --port 8000

check:            ## verify each API key and service
	python scripts/check_providers.py

test:
	python -m pytest -q

bench:            ## server must be running; --gap 20 keeps Groq's free tier happy
	python -m bench.run_benchmark --runs 3 --gap 20

bench-pipeline:
	python -m bench.run_benchmark --runs 2 --gap 20 --compare-pipeline stream,sequential

bench-vision:
	python -m bench.run_benchmark --runs 2 --gap 20 --compare-vision adaptive,latest,uniform

bench-llm:        ## needs GROQ_API_KEY and GEMINI_API_KEY
	python -m bench.run_benchmark --runs 2 --gap 20 --compare-llm groq,gemini,race

bench-turn:
	python -m bench.run_benchmark --runs 2 --gap 20 --compare-turn vad,flux

vad-eval:         ## no server needed
	python -m bench.vad_eval

docker:
	docker compose up --build
