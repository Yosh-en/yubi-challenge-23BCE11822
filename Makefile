IMAGE := voice-audit

.PHONY: run test demo serve
run:
	docker build -t $(IMAGE) .
	-docker rm -f $(IMAGE)-run >/dev/null 2>&1
	docker run --name $(IMAGE)-run $(IMAGE)
	rm -rf out && docker cp $(IMAGE)-run:/app/out ./out
	docker rm $(IMAGE)-run

test:
	PYTHONPATH=src python3 -m pytest -q

demo:
	PYTHONPATH=src python3 -m auditor.cli demo --calls 100000 --out out

serve:
	PYTHONPATH=src python3 -m uvicorn auditor.api:create_app --factory --env-file .env --host 127.0.0.1 --port 8000
