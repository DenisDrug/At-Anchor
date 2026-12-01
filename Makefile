.PHONY: up down logs ps migrate test lint test-client

up:
	docker compose up -d --build

down:
	docker compose down

logs:
	docker compose logs -f api

ps:
	docker compose ps

migrate:
	docker compose exec api alembic upgrade head

test-client:
	python3 -m unittest discover -s tests/client -t . -v

test:
	docker build --target test -t at-anchor-api-test ./backend
	docker run --rm at-anchor-api-test

lint:
	docker build --target test -t at-anchor-api-test ./backend
	docker run --rm at-anchor-api-test ruff check app tests migrations
