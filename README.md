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

## SCRUM-24 i SCRUM-25 — testowanie zmian

### Szybki start lokalny (SQLite, bez Dockera)

Wymagany jest Python 3.13+ i uv. PostgreSQL pozostaje domyślną bazą projektu.
Na potrzeby lokalnych testów można użyć SQLite:

```bash
uv sync
USE_SQLITE=1 uv run python manage.py migrate
USE_SQLITE=1 uv run python manage.py runserver
```

W PowerShell ustaw wcześniej `$env:USE_SQLITE = "1"`, a następnie uruchom
polecenia bez prefiksu `USE_SQLITE=1`. Otwórz http://127.0.0.1:8000/ i utwórz konto.
Przy PostgreSQL skonfiguruj plik .env zgodnie z instrukcją na początku README i
uruchom migracje przed uruchomieniem serwera.

### Scenariusz akceptacyjny

1. Utwórz kategorię **Komputery**.
2. Przejdź do **Modele urządzeń → Dodaj model** i utwórz model **Laptop**.
3. Na ekranie modelu wybierz **Dodaj parametr**, wprowadź nazwę RAM, typ Liczba,
   jednostkę GB, zaznacz obowiązkowość i ustaw wartość domyślną 16. Zapisz.
4. Edytuj parametr: zmień wartość na 32 i odznacz obowiązkowość. Zapisz i
   sprawdź tabelę definicji. Wartość tekstowa dla typu Liczba jest odrzucana.
5. Usuń definicję za pomocą potwierdzenia. Współdzielone definicje i istniejące
   wartości urządzeń są zachowane; definicja jest usuwana z wybranego modelu.
6. W zakładce Urządzenia dodaj urządzenie, wybierając kategorię oraz model Laptop.
   Sprawdź listę, szczegóły, edycję, filtrowanie i usuwanie.

Definicje wykorzystują istniejące relacje `allowed_parameters` i
`mandatory_parameters` modelu DeviceTemplate. Wartość domyślna jest zapisana
w ParameterTemplate. Typy zachowują istniejące wartości `text` i `number`;
jednostka oraz wartość domyślna mogą być puste. Obowiązkowość dotyczy definicji
w konkretnym modelu, a nie automatycznego tworzenia wartości w urządzeniu.
Jeżeli istniejąca definicja jest współdzielona, jej edycja (poza obowiązkowością)
dotyczy wszystkich powiązanych modeli — formularz wyświetla ostrzeżenie.
Usunięcie definicji nie kasuje istniejących danych o wartościach.

W ramach SCRUM-24 usunięto zależności ekranów od nieistniejącej relacji
Category.allowed_sub_components; konfiguracja komponentów jest teraz oparta na
DeviceTemplate. Urządzenia z chronionymi powiązaniami (naprawy, lokalizacje,
przydziały lub wymagane komponenty) nie są usuwane.

### Weryfikacja

```bash
USE_SQLITE=1 uv run python manage.py test
USE_SQLITE=1 uv run python manage.py check
USE_SQLITE=1 uv run python manage.py makemigrations --check --dry-run
uv run ruff check .
```
