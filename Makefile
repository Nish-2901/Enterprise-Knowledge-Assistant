.PHONY: install ingest run test samples evaluate docs clean docker-up docker-down

install:        ## Install dependencies
	pip install -r requirements.txt

docs:           ## Regenerate the sample company documents
	python scripts/generate_sample_docs.py

ingest:         ## Build the vector + keyword index
	python ingest.py

run:            ## Start the Streamlit app
	streamlit run app.py

test:           ## Run unit tests
	pytest -q

evaluate:       ## Compare retrieval strategies
	python scripts/evaluate_retrieval.py

samples:        ## Regenerate everything in sample_outputs/
	python scripts/generate_sample_outputs.py

clean:          ## Remove the index and logs
	rm -rf storage/faiss_index storage/chunks.jsonl storage/manifest.json logs

docker-up:      ## Build and start the app in Docker (http://localhost:8501)
	docker compose up --build -d

docker-down:    ## Stop the Docker container (keeps chats and index)
	docker compose down
