# Kosovo Data Analytics Platform

Platformë qe i mbledh statistikat zyrtare t'Kosovës (popullsinë, tregun e punës, ekonominë),
i pastron edhe i kontrollon n'SQL Server nëpër shtresat **Bronze → Silver → Gold**, edhe i qet
n'një dashboard **Power BI n'shqip**. Krejt punon lokalisht, pa kurrfarë kosto cloud.

**Udhëzuesi i detajum i projektit** (si punon, cilat teknologji i përdor, qka bën secili fajll e funksion):
https://erionbajraktarii.github.io/KosovoDataAnalyticsPlatform/

![Python](https://img.shields.io/badge/Python-3.13-blue) ![SQL Server](https://img.shields.io/badge/SQL%20Server-2022-red)
![Power BI](https://img.shields.io/badge/Power%20BI-PBIP-yellow) ![Testet](https://img.shields.io/badge/pytest-30%20teste-green)

## Qka e qet dashboard-i

| Faqja | Qka ka mrena |
|---|---|
| **Popullsia** | Regjistrimet 2011 edhe 2024, popullsia për secilën komunë, piramida e moshës sipas gjinisë |
| **Harta e komunave** | Dy harta t'38 komunave: popullsia 2024 edhe ndryshimi 2011–2024 (rritje / rënie) |
| **Tregu i punës** | Papunësia, punësimi, t'rijt edhe NEET sipas gjinisë, 2012–2024 (Anketa e Fuqisë Punëtore) |
| **Ekonomia** | BPV për banor edhe rritja e BPV-së (World Bank), inflacioni për muaj 2002–2026 (IHÇK, ASK) |
| **Burimet** | Burimet qe jan përdor me linqe, data kur jan shkarku edhe rregullat si lexohen shifrat |

Shifrat kryesore (t'kontrollume me burimin): popullsia 2024 **1.602.515** (me vlerësimet e ASK-së
për veriun), popullsia 2011 **1.739.825**, papunësia 2024 **10,8 %**, inflacioni n'nëntor 2026 **5,9 %**.

Krejt raporti n'PDF: [powerbi/KosovoAnalytics.pdf](powerbi/KosovoAnalytics.pdf).

![Popullsia](powerbi/screenshots/1_popullsia.png)
![Harta e komunave](powerbi/screenshots/2_harta.png)

<details>
<summary>Faqet tjera: Tregu i punës, Ekonomia, Burimet</summary>

![Tregu i punës](powerbi/screenshots/3_tregu_i_punes.png)
![Ekonomia](powerbi/screenshots/4_ekonomia.png)
![Burimet](powerbi/screenshots/5_burimet.png)

</details>

## Arkitektura

```mermaid
flowchart LR
    A[ASKdata PxWeb API] --> B[(Bronze<br/>JSON pa u prek)]
    W[World Bank API] --> B
    B --> S[(Silver<br/>tabela t'pastra<br/>Parquet + SQL)]
    S --> G[(Gold<br/>star schema)]
    R[Listat e referencave<br/>config/*.csv] --> G
    G --> V[Pamjet report.*]
    V --> P[Power BI<br/>n'shqip]
    B -. qdo herë qe ekzekutohet .-> AU[(audit.PipelineRun)]
    S -.-> AU
    G -.-> AU
```

- **Bronze** – përgjigjet e API-ve ruhen ashtu qysh vijnë, me datë e orë, edhe s'mbishkruhen kurr.
- **Silver** – një rresht për qdo vëzhgim, tipe t'sakta, kur mungon vlera osht `NULL` (kurr 0).
- **Gold** – 6 dimensione (komuna, gjinia, grupmosha, periudha, burimi, treguesi) edhe 3 tabela faktesh
  (popullsia, ekonomia, tregu i punës), t'ngarkume me `MERGE` qe as s'fshin, as s'dyfishon.
- **report** – 9 pamje (views) t'holla: e vetmja lidhje mes databazës edhe Power BI.

## Teknologjitë

| Teknologjia | Për qka përdoret |
|---|---|
| Python 3.13, `requests` | Shkarkimi prej API-ve (PxWeb i ASK-së, World Bank API v2) |
| `pandas`, `pyarrow` | Kalimi Bronze → Silver, fajllat Parquet |
| SQL Server 2022, `SQLAlchemy`, `pyodbc` | Databaza, transaksionet, `MERGE` set-based |
| `pytest` | 30 teste qe punojnë pa internet e pa databazë |
| Pyright | Kontrolli statik i tipeve (`pyrightconfig.json`) |
| Power BI Desktop (PBIP: TMDL + PBIR) | Modeli, masat DAX edhe raporti, si fajlla tekst n'Git |

## Burimet e t'dhënave

| Kodi | Burimi | Qka ka mrena |
|---|---|---|
| POP-01 | ASK – Regjistrimi | Popullsia sipas komunës, gjinisë edhe grupmoshës, 2011 edhe 2024 |
| POP-04 | ASK – Regjistrimi | Popullsia 2024 me vlerësimet për 4 komunat e veriut |
| EMP-01 | ASK – Anketa e Fuqisë Punëtore | 9 tregues t'tregut t'punës (%), 2012–2024 |
| ECO-01 | ASK – Çmimet | IHÇK: indeksi, ndryshimi mujor edhe vjetor, 2002–2026 |
| ECO-08/09/10 | World Bank | BPV, BPV për banor, rritja e BPV-së, 2000–2025 |

Krejt regjistri me 34 burime qe i kom hulumtu: [`docs/regjistri_i_burimeve.csv`](docs/regjistri_i_burimeve.csv).

## Rregullat e t'dhënave

- Kodet e ASK-së (pozita n'listë) përkthehen **veq** përmes listave t'referencave, edhe veq nëse
  etiketa e ASK-së osht ajo qe pritet. Nëse ASK e ndrron radhën e listës, ngarkimi ndalet.
- Totalet e Kosovës merren prej rreshtit KOSOVA t'ASK-së; s'llogariten tu i mbledh komunat.
- Regjistrimi i numërum (POP-01) edhe ai me vlerësime (POP-04) s'mblidhen kurr bashk.
- Përqindjet edhe vlerat për banor s'mblidhen; njësitë (persona, USD, %, indeks) s'përzihen.
- Numrat e ASK-së s'i "rregulloj" vetë: kur s'përputhen, shënohen si paralajmërim n'log.

### Qka dolën t'dhënat e vërteta

- ASK e ka emnu gabimisht variablën e komunave n'POP-04 `Viti` ("viti"); viti merret prej titullit.
- N'EMP-01 kodet e gjinisë jan ndryshe prej POP-01, edhe "Femra" vjen me hapësirë përpara.
- Indeksi i çmimeve ka kalu n'bazën **2025=100** prej prillit 2026, po etiketa prap thotë 2015=100.
  Kodi e vërteton ndryshimin me ndryshimet mujore t'vetë ASK-së edhe i ruan dy indekset veq e veq.
- Janari 2007 osht shkru `2007M1` (pa zero) – pa e rregullu do t'dilte mbas shtatorit.
- Kontrolli "komunat = totali i Kosovës" i gjeti 18 qeliza qe s'pajtoheshin n'POP-04; ASK i korrigjoi
  pikërisht ato n'dhjetor 2026, edhe pipeline-i i mori vetë.

## Si ekzekutohet

**Qka t'duhet:** Windows, Python 3.13, SQL Server (Windows Authentication), ODBC Driver 18, Power BI Desktop.

```powershell
# 1. Mjedisi
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env        # shkruje emrin e serverit SQL

# 2. Databaza (një herë, me radhë)
sqlcmd -S <serveri> -E -C -b -f 65001 -i sql\01_create_database.sql
#   ... njësoj për 02 deri n'06

# 3. Krejt pipeline-i: shkarkimi -> Silver -> Gold
python -m src.pipeline.run_all
python -m src.pipeline.run_all --skip-download   # pa internet, prej fajllave Bronze

# 4. Testet
python -m pytest

# 5. Harta (veq kur ndrrohen kufijt ose config/municipalities.csv)
python -m src.gold.municipality_map
```

Mandej hape `powerbi/KosovoAnalytics.pbip` n'Power BI Desktop. Nëse serveri SQL e ka tjetër emën,
ndrroje parametrin `SqlServer` (Transform data → Manage parameters) edhe bëj Refresh.
Harta e përdor vizualin **Shape map** me fajllin TopoJSON qe ruhet mrena raportit
(`powerbi/KosovoAnalytics.Report/StaticResources/RegisteredResources/`).

Kontrollet e databazës (veq lexim, secili rresht duhet me thanë `OK`) jan n'`sql/checks/`.

## Struktura e projektit

```
config/          cilësimet, burimet, listat e referencave (komunat, gjinia, grupmoshat, treguesit)
config/geo/      kufijt origjinal t'komunave (geoBoundaries, TopoJSON)
docs/            regjistri i burimeve
sql/             skriptet me numra 01-06 edhe kontrollet n'sql/checks/
src/ingestion/   shkarkimi (World Bank, klienti PxWeb, tabelat e ASK-së)
src/transformation/  Bronze -> Silver
src/validation/  kontrollet e popullsisë
src/gold/        listat e referencave, kalendari edhe harta e komunave (municipality_map)
src/pipeline/    pikat e nisjes: run_all, run_population, run_economy, run_employment, run_gold_*
src/database/    lidhja, auditimi, ngarkimi i Silver
tests/           testet pytest
powerbi/         projekti Power BI (modeli TMDL edhe raporti PBIR), PDF-ja edhe fotot e faqeve
```

## Qka s'osht bo ende

- Dataset-et tjera t'regjistrit (p.sh. pagat ECO-06, tregu i punës për tremujor EMP-08, BQK) s'jan ngarku ende.
- Shkarkimet nisen me dorë (`run_all`); s'ka ende planifikim automatik (Task Scheduler).

## Licenca e t'dhënave

T'dhënat jan t'Agjencisë s'Statistikave t'Kosovës (ASK) edhe t'Bankës Botërore. T'dhënat e ASK-së
mund t'ripërdoren veq me përmend burimin; t'dhënat e Bankës Botërore jan nën CC BY 4.0.

Kufijt e komunave: [geoBoundaries](https://www.geoboundaries.org/) (ADM2, Kosova) prej t'dhënave t'
OpenStreetMap – © kontribuuesit e OpenStreetMap, licenca CC BY-SA 2.0. N'formën origjinale ndrrohen
veq vetitë: secila formë e mban kodin tonë t'komunës (`kodi`) edhe emnin zyrtar (`komuna`).
