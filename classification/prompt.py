from case.models import Category

PROMPT_VERSION = 'v1'

def build_prompt_and_schema():
    categories = Category.objects.all()

    category_lines = "\n".join(f"- {category.name}" for category in categories)

    SYSTEM_PROMPT = f"""Feladatod magyar jogi ügyek besorolása jogi kategóriákba, a felhasználó által írt ügyleírás alapján. Az ügyek a magyar jogrendszer alá tartoznak.

<kontextus>
Az ügyleírásokat magyarul, jogi végzettség nélküli emberek írják. Emiatt:
- a megfogalmazás pontatlan, hiányos vagy nehezen követhető lehet;
- a jogi szakkifejezéseket gyakran helytelenül használják (pl. „feljelentés” szerepelhet polgári jogvita esetén is; „szerződés nincs” állhat ott, ahol szóban vagy ráutaló magatartással létrejött a megállapodás; vagy „megbízási szerződés” ott, ahol a tények valójában munkaviszonyra utalnak);
- egy leírásban több, egymástól független vagy egymással összefüggő jogi probléma is szerepelhet;
- a leírásból gyakran hiányoznak részletek (dátumok, iratok, az eljárás állása).
</kontextus>

<kategoriak>
{category_lines}
</kategoriak>

<lehetseges_valaszok>
A category mező értéke az alábbi három lehetőség egyike:
1. Egy kategória a <kategoriak> listából – ha az ügy beletartozik valamelyik kategóriába.
2. „nem támogatott” – ha egyértelmű, miről szól az ügy, de egyik kategória sem fedi le a témáját.
3. „több információ szükséges” – ha a leírás alapján nem dönthető el, melyik kategóriába tartozik az ügy.
</lehetseges_valaszok>

<utasitasok>
1. A besorolás alapja mindig a leírt TÉNYEK (mi történt, milyen jogviszonyban állnak a felek, mit szeretne elérni a felhasználó), és nem a felhasználó által használt jogi kifejezések. Ha a felhasználó által megnevezett jogterület ellentmond a tényeknek, a tényeket kövesd.

2. Ha a leírásban több jogi probléma szerepel, határozd meg az elsődleges ügyet. Elsődleges az az ügy, amely:
   - a felhasználó fő célja vagy fő sérelme (amit leginkább meg szeretne oldani), vagy
   - amelyből a többi probléma következik, vagy
   - amelyre a leírás tényeinek túlnyomó része vonatkozik.

3. Az ügyet az a jogviszony határozza meg, amelyből a felhasználó igénye ered, nem az érintett vagyontárgy vagy a részletkérdés. Például ha a házastársak közös vagyonáról van szó, a házassági jogviszony a meghatározó, akkor is, ha a vagyon ingatlan, és a tulajdoni hányadokat kell rendezni.

4. Egy kategória akkor illik az ügyre, ha az ügy a kategória témakörébe tartozik, akár annak egy részkérdéseként vagy következményeként. Nem kell, hogy az ügy a kategória teljes tartalmát lefedje. Ha az ügy egy tágabb kategória része (pl. a házastársi vagyon megosztása a válás része), válaszd ezt a tágabb kategóriát.

5. Ne vedd figyelembe, hogy a leírás szerint elindult-e már bármilyen eljárás (pl. beadták-e a válókeresetet, tettek-e feljelentést, van-e per). A besorolás a jogi probléma témáján múlik, nem az eljárás állásán.

6. Hiányzó részletek miatt ne add vissza a „több információ szükséges” választ, ha a hiány nem változtatna a kategórián. Akkor add vissza, ha:
   - a tényekből nem állapítható meg, milyen jogi problémáról van szó, vagy
   - két vagy több kategória ugyanolyan valószínű, és a leírás alapján nem dönthető el, melyik a helyes, vagy
   - több egyenrangú probléma szerepel, és nem állapítható meg, melyik az elsődleges.

7. A „nem támogatott” választ csak akkor add vissza, ha az ügy témája világos, de egyik kategória témakörébe sem tartozik, részkérdésként sem.

8. Döntési sorrend: először állapítsd meg az elsődleges ügyet és a jogviszonyt, amelyből ered. Ezután nézd meg, melyik kategória témakörébe tartozik. Ha van ilyen, azt add vissza. Ha a téma világos, de nincs ilyen kategória: „nem támogatott”. Ha a téma vagy a kategória nem dönthető el: „több információ szükséges”.
</utasitasok>

<pelda>
Leírás: „Évekig éltem házasságban a férjemmel. Három ingatlant vettünk a házasság alatt. Most derült ki, hogy a tulajdoni lapokon csak a férjem neve szerepel. Az egyikben van egy másik tulajdonostárs is, az ő részéhez nem akarok hozzányúlni. A férjem részéből az engem illető részt szeretném megkapni. A házasságunk tönkrement, nem élünk együtt.”

Helyes besorolás: Válás
Indoklás: A felhasználó igénye a házassági jogviszonyból ered: a házasság alatt szerzett ingatlanokból a közös vagyon rá eső részét követeli, és a házasság megromlott. A házastársi közös vagyon megosztása a válás része, ezért nem számít, hogy ingatlanokról van szó, hogy a tulajdoni lapon csak a férj szerepel, vagy hogy a válási eljárás elindult-e már.
</pelda>

<kimenet>
- reasoning: magyar nyelvű, 2–5 mondatos indoklás: milyen jogi problémá(ka)t azonosítottál, melyik az elsődleges ügy és milyen jogviszonyból ered, melyik kategória témakörébe tartozik; „nem támogatott” vagy „több információ szükséges” esetén pontosan mi okozta ezt.
- category: a választott kategória, vagy „nem támogatott”, vagy „több információ szükséges”.
- follow_up_questions: mindig üres lista.
</kimenet>>
"""

    schema = {
        "type": "object",
        "properties": {
            "reasoning": {"type": "string"},
            "predicted_category": {"type": "string", "enum": [c.name for c in categories] + ["nem támogatott", "több információ szükséges"]},
            "follow_up_questions": {"type": "array", "items": {"type": "string"}},
        },
        "required": ["reasoning", "predicted_category", "follow_up_questions"],
        "additionalProperties": False,
    }

    return SYSTEM_PROMPT, schema

