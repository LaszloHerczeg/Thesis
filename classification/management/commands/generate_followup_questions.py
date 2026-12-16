"""
Pontosító kérdések generálása egy kategóriához az Anthropic API segítségével.

Használat:
    python manage.py generate_followup_questions "<kategoria_nev>"
    python manage.py generate_followup_questions "<kategoria_nev>" --delete-existing

Az API kulcsot a settings.ANTHROPIC_API_KEY-ből, ennek hiányában az
ANTHROPIC_API_KEY környezeti változóból veszi.
"""

import json
import os

import anthropic
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from case.models import Category
from classification.models import CaseForFollowUp, FollowUp
from classification.prompt import build_prompt_and_schema_followup

MODEL = "claude-haiku-5-5"
# Az API-ban a max_tokens kötelező, ezért a modell által engedett
# legnagyobb kimeneti értéket (128K) adjuk meg, így gyakorlatilag nincs korlát.
MAX_OUTPUT_TOKENS = 128_000


class Command(BaseCommand):
    help = (
        "A megadott kategória CaseForFollowUp ügyleírásai alapján az Anthropic API-val "
        "pontosító kérdéseket generál, és FollowUp objektumokként menti őket."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "category_name",
            type=str,
            help="A Category objektum name mezőjének értéke (pl. \"Munkajog\").",
        )
        parser.add_argument(
            "--delete-existing",
            action="store_true",
            help=(
                "Sikeres API hívás és érvényes válasz esetén törli a kategóriához "
                "tartozó összes korábbi FollowUp objektumot az új kérdések mentése előtt."
            ),
        )

    # ------------------------------------------------------------------ #
    # Segédfüggvények
    # ------------------------------------------------------------------ #
    def _print_available_categories(self) -> None:
        names = list(Category.objects.order_by("name").values_list("name", flat=True))
        self.stdout.write("")
        self.stdout.write(self.style.MIGRATE_HEADING("Elérhető kategóriák:"))
        if names:
            for name in names:
                self.stdout.write(f"  - {name}")
        else:
            self.stdout.write("  (nincs kategória az adatbázisban)")
        self.stdout.write("")

    def _get_category(self, category_name: str) -> Category:
        qs = Category.objects.filter(name=category_name)
        count = qs.count()
        if count == 1:
            return qs.get()

        if count == 0:
            self.stderr.write(
                self.style.ERROR(f"A(z) \"{category_name}\" kategória nem létezik az adatbázisban.")
            )
        else:
            self.stderr.write(
                self.style.ERROR(
                    f"A(z) \"{category_name}\" névvel {count} kategória is létezik, "
                    "nem egyértelmű, melyiket kell használni."
                )
            )
        self._print_available_categories()
        raise CommandError("Érvénytelen kategórianév.")

    def _ask_confirmation(self, category_name: str, existing_count: int) -> bool:
        self.stdout.write(
            self.style.WARNING(
                f"\nFIGYELEM: sikeres API hívás esetén {existing_count} db FollowUp objektum "
                f"törlésre kerül, amely a(z) \"{category_name}\" kategóriához tartozik."
            )
        )
        while True:
            try:
                answer = input("Folytatja? [y/n]: ").strip().lower()
            except (EOFError, KeyboardInterrupt):
                self.stdout.write("")
                return False
            if answer == "y":
                return True
            if answer == "n":
                return False
            self.stdout.write("Kérem, \"y\" vagy \"n\" választ adjon meg.")

    def _get_client(self) -> anthropic.Anthropic:
        api_key = getattr(settings, "ANTHROPIC_API_KEY", None) or os.environ.get("ANTHROPIC_API_KEY")
        if not api_key:
            raise CommandError(
                "Nincs beállítva Anthropic API kulcs (settings.ANTHROPIC_API_KEY "
                "vagy ANTHROPIC_API_KEY környezeti változó)."
            )
        return anthropic.Anthropic(api_key=api_key)

    def _call_api(self, system_prompt: str, schema: dict, case_lines: str) -> dict:
        client = self._get_client()
        try:
            # Nagy max_tokens mellett az SDK nem engedi a nem-streamelt hívást
            # (időtúllépés veszélye miatt), ezért streamelve kérjük le a választ.
            with client.messages.stream(
                model=MODEL,
                max_tokens=MAX_OUTPUT_TOKENS,
                system=system_prompt,
                messages=[
                    {
                        "role": "user",
                        "content": f"{case_lines}\nKészítsd el ehhez az ügytípushoz a pontosító kérdéseket.",
                    },
                ],
                output_config={
                    "format": {
                        "type": "json_schema",
                        "schema": schema,
                    }
                },
            ) as stream:
                response = stream.get_final_message()
        except anthropic.APIError as exc:
            raise CommandError(f"Hiba az Anthropic API hívás során: {exc}") from exc

        if response.stop_reason == "refusal":
            raise CommandError("A modell megtagadta a választ, nem került mentésre semmi.")
        if response.stop_reason == "max_tokens":
            raise CommandError("A válasz elérte a maximális tokenszámot, valószínűleg hiányos.")

        text = next((block.text for block in response.content if block.type == "text"), None)
        if not text:
            raise CommandError("Az API válasza nem tartalmazott szöveges tartalmat.")

        try:
            return json.loads(text)
        except json.JSONDecodeError as exc:
            raise CommandError(f"Az API válasza nem érvényes JSON: {exc}") from exc

    def _build_followups(self, data: dict, category: Category) -> list[FollowUp]:
        questions = data.get("questions_list")
        if not isinstance(questions, list):
            raise CommandError("A válaszból hiányzik a questions_list lista.")

        followups: list[FollowUp] = []
        for index, item in enumerate(questions, start=1):
            question = item.get("question") if isinstance(item, dict) else None
            options = item.get("options") if isinstance(item, dict) else None

            if not isinstance(question, str) or not question.strip():
                self.stdout.write(self.style.WARNING(f"{index}. elem kihagyva: hiányzó vagy üres kérdés."))
                continue
            if not isinstance(options, list):
                self.stdout.write(self.style.WARNING(f"{index}. elem kihagyva: az options nem lista."))
                continue

            useful_when = item.get("useful_when")
            useful_when = useful_when.strip() if isinstance(useful_when, str) and useful_when.strip() else None

            followups.append(
                FollowUp(
                    question=question.strip(),
                    options=[str(option) for option in options],
                    useful_when=useful_when,
                    category=category,
                )
            )
        return followups

    # ------------------------------------------------------------------ #
    # Fő logika
    # ------------------------------------------------------------------ #
    def handle(self, *args, **options):
        category_name: str = options["category_name"].strip()
        delete_existing: bool = options["delete_existing"]

        # 1. Kategória ellenőrzése
        category = self._get_category(category_name)

        # 2. Ügyleírások összegyűjtése
        cases = CaseForFollowUp.objects.filter(category=category)
        if not cases.exists():
            raise CommandError(
                f"A(z) \"{category.name}\" kategóriához nincs betöltött CaseForFollowUp ügyleírás, "
                "nincs miből kérdéseket generálni."
            )
        case_lines = "\n".join(f"<ugyleiras>\n{case.description}\n</ugyleiras>\n" for case in cases)

        # 3. Törlés megerősítése még az API hívás előtt
        if delete_existing:
            existing_count = FollowUp.objects.filter(category=category).count()
            if existing_count == 0:
                self.stdout.write("A kategóriához nincs korábbi FollowUp objektum, nincs mit törölni.")
            elif not self._ask_confirmation(category.name, existing_count):
                self.stdout.write(self.style.NOTICE("Művelet megszakítva, az adatbázis nem változott."))
                return

        # 4. API hívás
        system_prompt, schema = build_prompt_and_schema_followup(category)
        self.stdout.write(f"API hívás folyamatban ({MODEL}, {cases.count()} ügyleírás)...")
        data = self._call_api(system_prompt, schema, case_lines)

        followups = self._build_followups(data, category)
        if not followups:
            raise CommandError("Az API nem adott vissza menthető kérdést, az adatbázis nem változott.")

        # 5. Törlés (ha kérték) és mentés egy tranzakcióban
        with transaction.atomic():
            if delete_existing:
                deleted_count, _ = FollowUp.objects.filter(category=category).delete()
                self.stdout.write(f"Törölt korábbi FollowUp objektumok: {deleted_count} db")
            created = FollowUp.objects.bulk_create(followups)

        self.stdout.write(
            self.style.SUCCESS(
                f"Sikeres futtatás: {len(created)} db pontosító kérdés mentve "
                f"a(z) \"{category.name}\" kategóriához."
            )
        )
