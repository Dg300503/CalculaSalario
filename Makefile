.PHONY: setup up down destroy restart logs ps test migrations health backup

setup:
	python scripts/prepare_env.py

up:
	docker compose up -d --build

down:
	docker compose down

destroy:
	docker compose down -v

restart:
	docker compose restart app

logs:
	docker compose logs -f app db

ps:
	docker compose ps

test:
	python -m pytest -q

migrations:
	alembic upgrade head

health:
	python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/api/health').read().decode())"

backup:
	python scripts/docker_db.py backup
