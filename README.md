## Jak uruchomić serwer?

- uzupełnij pola w pliku ```.env-template``` i mznień jego nazwę na ```.env```
- uruchom bazę przez ```docker compose up -d```, jeśli pojawia się błąd ```permission denied while trying to connect to the docker API ``` uruchom jako root
- zainstaluj narzędzie uv albo stwórz środowisko i uruchom wirtualne oraz zainstaluj zależności przez ```pip install .```
- uruchom projekt przez ```uv run manage.py migrate && uv run manage.py runserver``` lub ```python -m manage.py migrate && python -m run manage.py runserver```

## Gdzie jest baza?
- dane Postgresa (wersja 18) leżą w `.data/postgres/` w katalogu projektu, więc nie znikają po usunięciu kontenera ani nawet Dockera
- kopia: `docker compose exec db pg_dump -U <user> <baza> > backup.sql` (user i baza z `.env`)
- przywrócenie kopii: `docker compose exec -T db psql -U <user> -d <baza> < backup.sql`
- reset bazy: `docker compose down` i `sudo rm -rf .data/postgres`
- na Windowsie trzymaj repo w WSL, bo Postgres może nie wystartować

## Jak wejść na stronę administracyjną?
- dodaj superusera przez `uv run manage.py createsuperuser` albo `python manage.py createsuperuser`
- uruchom serwer i wejdź na ``` /admin ```

## Ruff i precommit

Przed commitem Ruff sprawdza pliki Pythona, poprawia automatycznie naprawialne
błędy, sortuje importy i formatuje kod. Jeżeli zmodyfikują pliki, przejrzyj zmiany, dodaj je ponownie przez `git add` i ponów commit.

Instalacja:

```bash
uv sync
uv run pre-commit install
```

Ręczne uruchomienie:

```bash
uv run ruff check .
uv run ruff format --check .
uv run pre-commit run --all-files
```

Automatyczne poprawki: `uv run ruff check --fix .` oraz `uv run ruff format .`.

## Poradniki:
- https://www.youtube.com/playlist?list=PL0Zuz27SZ-6NamGNr7dEqzNFEcZ_FAUVX
- https://docs.djangoproject.com/en/6.1/intro/tutorial01/
### Dynamiczne formularze 
- https://www.youtube.com/watch?v=s3T-w2jhDHE
- https://www.youtube.com/watch?v=KVq_DjIfnBo
