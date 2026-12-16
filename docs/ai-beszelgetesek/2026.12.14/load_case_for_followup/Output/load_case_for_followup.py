"""
Jogi ügyleírások (.txt) betöltése CaseForFollowUp objektumokként.

Használat:
    python manage.py load_case_for_followup <mappanev> "<kategoria_nev>"

Példa:
    python manage.py load_case_for_followup munkajog "Munkajog"
"""

from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from case.models import Category
from classification.models import CaseForFollowUp


class Command(BaseCommand):
    help = (
        "Beolvassa a classification/data/txt/<mappanev> mappa összes .txt fájlját, "
        "és mindegyiket külön CaseForFollowUp objektumként menti a megadott kategóriával. "
        "A kategóriához korábban betöltött CaseForFollowUp objektumokat előtte törli."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "folder_name",
            type=str,
            help="A classification/data/txt/ alatti mappa neve (pl. munkajog).",
        )
        parser.add_argument(
            "category_name",
            type=str,
            help="A Category objektum name mezőjének értéke (pl. \"Munkajog\").",
        )

    # ------------------------------------------------------------------ #
    # Segédfüggvények
    # ------------------------------------------------------------------ #
    def _get_txt_root(self) -> Path:
        return Path(settings.DATA_DIR) / "txt"

    def _available_folders(self, txt_root: Path) -> list[str]:
        if not txt_root.is_dir():
            return []
        return sorted(p.name for p in txt_root.iterdir() if p.is_dir())

    def _available_categories(self) -> list[str]:
        return list(Category.objects.order_by("name").values_list("name", flat=True))

    def _print_options(self, folders: list[str], categories: list[str]) -> None:
        self.stdout.write("")
        self.stdout.write(self.style.MIGRATE_HEADING("Elérhető mappák:"))
        if folders:
            for name in folders:
                self.stdout.write(f"  - {name}")
        else:
            self.stdout.write("  (nincs elérhető mappa)")

        self.stdout.write("")
        self.stdout.write(self.style.MIGRATE_HEADING("Elérhető kategóriák:"))
        if categories:
            for name in categories:
                self.stdout.write(f"  - {name}")
        else:
            self.stdout.write("  (nincs kategória az adatbázisban)")
        self.stdout.write("")

    def _ask_confirmation(self, category_name: str, existing_count: int) -> bool:
        self.stdout.write(
            self.style.WARNING(
                "\nFIGYELEM: az adatbázisból törlésre kerül az összes korábban betöltött "
                f"CaseForFollowUp objektum, amely a(z) \"{category_name}\" kategóriához tartozik "
                f"(jelenleg {existing_count} db)."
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

    # ------------------------------------------------------------------ #
    # Fő logika
    # ------------------------------------------------------------------ #
    def handle(self, *args, **options):
        folder_name: str = options["folder_name"].strip()
        category_name: str = options["category_name"].strip()

        txt_root = self._get_txt_root()
        if not txt_root.is_dir():
            raise CommandError(f"A txt könyvtár nem található: {txt_root}")

        # 1. Mappa és kategória ellenőrzése
        available_folders = self._available_folders(txt_root)
        folder_ok = folder_name in available_folders  # csak közvetlen almappa fogadható el
        categories_qs = Category.objects.filter(name=category_name)
        category_count = categories_qs.count()
        category_ok = category_count == 1

        if not folder_ok or not category_ok:
            if not folder_ok:
                self.stderr.write(
                    self.style.ERROR(f"A(z) \"{folder_name}\" mappa nem létezik itt: {txt_root}")
                )
            if category_count == 0:
                self.stderr.write(
                    self.style.ERROR(f"A(z) \"{category_name}\" kategória nem létezik az adatbázisban.")
                )
            elif category_count > 1:
                self.stderr.write(
                    self.style.ERROR(
                        f"A(z) \"{category_name}\" névvel {category_count} kategória is létezik, "
                        "nem egyértelmű, melyikhez kell menteni."
                    )
                )
            self._print_options(available_folders, self._available_categories())
            raise CommandError("Érvénytelen mappanév és/vagy kategórianév.")

        category = categories_qs.get()
        folder_path = txt_root / folder_name

        # 2. Fájlok beolvasása (még a törlés előtt, hogy hiba esetén ne vesszen el adat)
        txt_files = sorted(
            p for p in folder_path.iterdir() if p.is_file() and p.suffix.lower() == ".txt"
        )
        if not txt_files:
            raise CommandError(f"A(z) \"{folder_name}\" mappában nincs .txt fájl, nincs mit betölteni.")

        cases: list[CaseForFollowUp] = []
        for path in txt_files:
            try:
                content = path.read_text(encoding="utf-8-sig")
            except UnicodeDecodeError as exc:
                raise CommandError(
                    f"A(z) {path.name} fájl nem olvasható UTF-8 kódolással: {exc}"
                ) from exc

            if not content.strip():
                self.stdout.write(self.style.WARNING(f"Üres fájl kihagyva: {path.name}"))
                continue

            cases.append(CaseForFollowUp(description=content, category=category))

        if not cases:
            raise CommandError("Az összes .txt fájl üres, nincs mit betölteni.")

        # 3. Megerősítés kérése
        existing_qs = CaseForFollowUp.objects.filter(category__name=category_name)
        if not self._ask_confirmation(category_name, existing_qs.count()):
            self.stdout.write(self.style.NOTICE("Művelet megszakítva, az adatbázis nem változott."))
            return

        # 4. Törlés + mentés egy tranzakcióban
        with transaction.atomic():
            deleted_count, _ = existing_qs.delete()
            created = CaseForFollowUp.objects.bulk_create(cases)

        self.stdout.write(f"Törölt korábbi objektumok: {deleted_count} db")
        self.stdout.write(
            self.style.SUCCESS(
                f"Sikeres betöltés: {len(created)} db CaseForFollowUp objektum mentve "
                f"a(z) \"{category_name}\" kategóriához."
            )
        )
