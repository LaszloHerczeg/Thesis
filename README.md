> 🇭🇺 **A magyar verzió alul található.** → [Ugrás a magyar verzióhoz](#magyar-verzió)

---

# Design, Implementation and Evaluation of an AI-Assisted Legal Client Pre-Screening and Lawyer Recommendation Web Application

## Description

### Problem
For a person without legal knowledge, finding the right lawyer can be difficult.
Today almost any service can be found quickly and conveniently online, while lawyers still mostly find new clients through referrals.

### Goal
To create a service that helps clients find the lawyer best suited to their needs,
and supports lawyers in expanding their client base — in the form of an AI-assisted, easy-to-use service.

### Target audience
- Lawyers who are looking for new clients and are open to doing so online.
- Clients who need legal help and want to find the most suitable legal professional.

### Product scope
- Records the user's problem in a structured way
- Suggests a preliminary case type based on a limited taxonomy
- Recommends three suitable lawyer profiles in an explainable way
- When confidence is low, asks follow-up questions or states that it cannot responsibly classify the case

## Getting started (demo)

The demo video was recorded with the version on the `demo-v2` tag. The same behaviour can be reproduced with the steps below.

### 1. Clone the repository and check out the demo version
```bash
git clone <REPO_URL>
cd <PROJECT_FOLDER>
git checkout demo-v2
```

### 2. Virtual environment and dependencies
```bash
python -m venv venv
```

Activation:
- Windows: `venv\Scripts\activate`
- macOS/Linux: `source venv/bin/activate`

```bash
pip install -r requirements.txt
```

### 3. Environment variables (.env)
Copy the example file as `.env`:
- Windows: `copy .env.example .env`
- macOS/Linux: `cp .env.example .env`

Generate a new secret key:
```bash
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

Paste the printed value into the `.env` file:
```
SECRET_KEY=<generated_key>
DEBUG=True
ANTHROPIC_API_KEY=<ANTHROPIC_API_KEY>
```

### 4. Database and test data
```bash
python manage.py migrate
python manage.py loaddata fixtures/demo_data2.json
```

The database to be loaded already contains the classification rules.

Regenerating/updating the classification rules:
```bash
python manage.py extract_pdf_text <folder_name>
```
`<folder_name>` is a folder inside `classification/data/pdf`, e.g. `hazassag`

```bash
python manage.py extract_keywords <target_folder> <reference_folder>
```
Both are folders inside `classification/txt`. `target`: the folder for which you want to generate classification rules; `reference`: the folder you want to compare it against (this will be reworked in the next iteration).

```bash
python manage.py filter_keywords <folder_name>
```
`<folder_name>` is a folder inside `classification/data/full csv`, e.g. `hazassag`

Test users:

| Username | Password | Role |
|---|---|---|
| teszt_admin | Demo2026Admin! | admin |

You can also create your own admin user:
```bash
python manage.py createsuperuser
```

### 5. Running the app
```bash
python manage.py runserver
```

The application is available at: http://127.0.0.1:8000/
Admin interface: http://127.0.0.1:8000/admin/

### 6. Test cases shown in the video (`docs/tesztesetek`)
- `házasság felbontása/7.txt` (dissolution of marriage)
- `Lakásbérleti szerződés/1.txt` (residential lease agreement)
- `munkaviszony megszüntetése/3.txt` (termination of employment)
- `munkaviszony megszüntetése/3.txt` (termination of employment)

---
---

# Magyar verzió

# MI-támogatott jogi ügyfél-előszűrő és ügyvéd-ajánló webalkalmazás tervezése, megvalósítása és értékelése

## Leírás

### Probléma
Egy jogban nem jártas személy számára problémát okozhat a megfelelő ügyvéd megtalálása.
Manapság szinte bármilyen szolgáltatást kényelmesen gyorsan meg lehet találni az interneten, amíg ügyvédek leginkább ajánlások útján találnak új ügyfeleket.

### Cél
Egy olyan szolgáltatás létrehozása, amely segít az ügyfeleknek megtalálni a számukra leginkább megfelelő ügyvédet.
Az ügyvédek támogatása az ügyfélkörük bővítésében. MI-támogatott, könnyen kezelhető szolgáltatás formájában.

### Célcsoport
- Ügyvédek, akik új ügyfeleket keresnek és nyitottak ezt online formában tenni.
- Ügyfelek, akiknek jogi segítségre van szüksége és szeretnék megtalálni a legmegfelelőbb jogi szakembert.

### Termékhatár
- Strukturáltan felveszi a felhasználó problémáját
- Egy korlátozott taxonómia szerint előzetes ügytípust javasol
- Magyarázható módon három megfelelő ügyvédprofilt ajánl
- Alacsony bizonyosságnál kérdezzen vissza vagy mondja ki, hogy nem tud felelősen besorolást adni

## Indítás (demó)

A demó videó a `demo-v2` tag-en lévő verzióval készült. Az alábbi lépésekkel ugyanaz a működés reprodukálható.

### 1. Klónozás és a demó verzió
```bash
git clone <REPO_URL>
cd <PROJEKT_MAPPA>
git checkout demo-v2
```

### 2. Virtuális környezet és függőségek
```bash
python -m venv venv
```

Aktiválás:
- Windows: `venv\Scripts\activate`
- macOS/Linux: `source venv/bin/activate`

```bash
pip install -r requirements.txt
```

### 3. Környezeti változók (.env)
Másolja le a mintafájlt `.env` néven:
- Windows: `copy .env.example .env`
- macOS/Linux: `cp .env.example .env`

Új secret key generálása:
```bash
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

A kiírt értéket másolja be a `.env` fájlba:
```
SECRET_KEY=<a_generált_kulcs>
DEBUG=True
ANTHROPIC_API_KEY=<ANTHROPIC_API_KEY>
```

### 4. Adatbázis és tesztadatok
```bash
python manage.py migrate
python manage.py loaddata fixtures/demo_data2.json
```

A betöltendő adatbázisban a besorolási szabályok is benne vannak.

A besorolási szabályok újragenerálása/frissítése:
```bash
python manage.py extract_pdf_text <mappanév>
```
A mappanév a `classification/data/pdf` mappán belül, pl: `hazassag`

```bash
python manage.py extract_keywords <target mappanév> <reference mappanév>
```
A mappanevek a `classification/txt` mappán belül. `target`: a mappa, amire a besorolási szabályokat szeretnénk generálni; `reference`: a mappa, amivel össze akarjuk hasonlítani (következő iterációban át lesz dolgozva).

```bash
python manage.py filter_keywords <mappanév>
```
A mappanév a `classification/data/full csv` mappán belül, pl: `hazassag`

Tesztfelhasználók:

| Felhasználónév | Jelszó | Szerep |
|---|---|---|
| teszt_admin | Demo2026Admin! | admin |

Saját admin felhasználó is létrehozható:
```bash
python manage.py createsuperuser
```

### 5. Indítás
```bash
python manage.py runserver
```

Az alkalmazás elérhető: http://127.0.0.1:8000/
Admin felület: http://127.0.0.1:8000/admin/

### 6. Videóban bemutatott tesztesetek (`docs/tesztesetek`)
- `házasság felbontása/7.txt`
- `Lakásbérleti szerződés/1.txt`
- `munkaviszony megszüntetése/3.txt`
- `munkaviszony megszüntetése/3.txt`
