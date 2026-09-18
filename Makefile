.PHONY: up down logs test backend-test

up:
	docker compose up --build

down:
	docker compose down

logs:
	docker compose logs -f

backend-test:
	cd backend && pytest -q

test: backend-test
