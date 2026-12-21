# Kosovo Data Analytics Platform

Platformë analitike që mbledh statistikat zyrtare të Kosovës (popullsia, tregu i punës, ekonomia),
i pastron dhe i kontrollon në SQL Server sipas shtresave **Bronze → Silver → Gold**, dhe i paraqet
në një dashboard **Power BI në gjuhën shqipe**. Gjithçka punon lokalisht, pa kosto cloud.

**Udhëzuesi i detajuar i projektit** (si funksionon, teknologjitë, çdo skedar dhe funksion):
https://erionbajraktarii.github.io/KosovoDataAnalyticsPlatform/

![Python](https://img.shields.io/badge/Python-3.13-blue) ![SQL Server](https://img.shields.io/badge/SQL%20Server-2022-red)
![Power BI](https://img.shields.io/badge/Power%20BI-PBIP-yellow) ![Testet](https://img.shields.io/badge/pytest-30%20teste-green)

## Çfarë tregon dashboard-i

| Faqja | Përmbajtja |
|---|---|
| **Popullsia** | Regjistrimet 2011 dhe 2024, popullsia sipas komunës, piramida e moshës sipas gjinisë |
| **Harta e komunave** | Dy harta të 38 komunave: popullsia 2024 dhe ndryshimi 2011–2024 (rritje / rënie) |
| **Tregu i punës** | Papunësia, punësimi, të rinjtë dhe NEET sipas gjinisë, 2012–2024 (Anketa e Fuqisë Punëtore) |
| **Ekonomia** | BPV për banor dhe rritja e BPV-së (World Bank), inflacioni mujor 2002–2026 (IHÇK, ASK) |
| **Burimet** | Burimet e përdorura me linqe, data e shkarkimit dhe rregullat e leximit të shifrave |

Shifrat kryesore (të kontrolluara kundrejt burimit): popullsia 2024 **1.602.515** (me vlerësimet e ASK
për veriun), popullsia 2011 **1.739.825**, papunësia 2024 **10,8 %**, inflacioni nëntor 2026 **5,9 %**.

Raporti i plotë në PDF: [powerbi/KosovoAnalytics.pdf](powerbi/KosovoAnalytics.pdf).

![Popullsia](powerbi/screenshots/1_popullsia.png)
![Harta e komunave](powerbi/screenshots/2_harta.png)

<details>
<summary>Faqet e tjera: Tregu i punës, Ekonomia, Burimet</summary>

![Tregu i punës](powerbi/screenshots/3_tregu_i_punes.png)
![Ekonomia](powerbi/screenshots/4_ekonomia.png)
![Burimet](powerbi/screenshots/5_burimet.png)

</details>

## Arkitektura

```mermaid
flowchart LR
    A[ASKdata PxWeb API] --> B[(Bronze<br/>JSON i pandryshuar)]
    W[World Bank API] --> B
    B --> S[(Silver<br/>tabela të pastra<br/>Parquet + SQL)]
    S --> G[(Gold<br/>star schema)]
    R[Listat e referencave<br/>config/*.csv] --> G
    G --> V[Pamjet report.*]
    V --> P[Power BI<br/>në shqip]
    B -. çdo ekzekutim .-> AU[(audit.PipelineRun)]
    S -.-> AU
    G -.-> AU
```

- **Bronze** – përgjigjet e API-ve ruhen pa ndryshim, me vulë kohore, pa u mbishkruar kurrë.
- **Silver** – një rresht për çdo vëzhgim, tipe të sakta, mungesat si `NULL` (asnjëherë 0).
- **Gold** – 6 dimensione (komuna, gjinia, grupmosha, periudha, burimi, treguesi) dhe 3 tabela faktesh
  (popullsia, ekonomia, tregu i punës), të ngarkuara me `MERGE` që nuk fshin dhe nuk dyfishon.
- **report** – 9 pamje (views) të holla: kontrata e vetme mes databazës dhe Power BI.

## Teknologjitë

| Teknologjia | Përdorimi |
|---|---|
| Python 3.13, `requests` | Shkarkimi nga API-të (PxWeb i ASK-së, World Bank API v2) |
| `pandas`, `pyarrow` | Transformimi Bronze → Silver, skedarët Parquet |
| SQL Server 2022, `SQLAlchemy`, `pyodbc` | Databaza, transaksionet, `MERGE` set-based |
| `pytest` | 28 teste pa internet dhe pa databazë |
| Pyright | Kontrolli statik i tipeve (`pyrightconfig.json`) |
| Power BI Desktop (PBIP: TMDL + PBIR) | Modeli semantik, masat DAX dhe raporti, si skedarë teksti në Git |

## Burimet e të dhënave

| Kodi | Burimi | Përmbajtja |
|---|---|---|
| POP-01 | ASK – Regjistrimi | Popullsia sipas komunës, gjinisë dhe grupmoshës, 2011 dhe 2024 |
| POP-04 | ASK – Regjistrimi | Popullsia 2024 me vlerësimet për 4 komunat veriore |
| EMP-01 | ASK – Anketa e Fuqisë Punëtore | 9 tregues të tregut të punës (%), 2012–2024 |
| ECO-01 | ASK – Çmimet | IHÇK: indeksi, ndryshimi mujor dhe vjetor, 2002–2026 |
| ECO-08/09/10 | World Bank | BPV, BPV për banor, rritja e BPV-së, 2000–2025 |

Regjistri i plotë i 34 burimeve të hulumtuara: [`docs/regjistri_i_burimeve.csv`](docs/regjistri_i_burimeve.csv).

## Rregullat e të dhënave

- Kodet e ASK-së (pozicione në listë) përkthehen **vetëm** përmes listave të referencave, dhe vetëm nëse
  etiketa e ASK-së është ajo që pritet. Nëse ASK e rendit listën ndryshe, ngarkimi ndalet.
- Totalet e Kosovës vijnë nga rreshti KOSOVA i ASK-së; nuk llogariten duke mbledhur komunat.
- Regjistrimi i numëruar (POP-01) dhe ai me vlerësime (POP-04) nuk mblidhen kurrë bashkë.
- Përqindjet dhe vlerat për banor nuk mblidhen; njësitë (persona, USD, %, indeks) nuk përzihen.
- Numrat e ASK-së nuk "rregullohen": mospërputhjet shënohen si paralajmërim në log.

### Çfarë u zbulua në të dhënat reale

- ASK e emërtoi variablën e komunave në POP-04 `Viti` ("viti") gabimisht; viti merret nga titulli.
- Në EMP-01 kodet e gjinisë janë të ndryshme nga POP-01, dhe "Femra" vjen me hapësirë përpara.
- Indeksi i çmimeve kaloi në bazën **2025=100** nga prilli 2026, por etiketa ende thotë 2015=100.
  Kodi e verifikon thyerjen me ndryshimet mujore të vetë ASK-së dhe i ruan të dy indekset veç e veç.
- Janari 2007 është shkruar `2007M1` (pa zero) – pa normalizim do të renditej pas shtatorit.
- Kontrolli "komunat = totali i Kosovës" gjeti 18 qeliza jo të qëndrueshme në POP-04; ASK i korrigjoi
  pikërisht ato në dhjetor 2026, dhe pipeline-i i mori vetë.

## Si ekzekutohet

**Kërkesat:** Windows, Python 3.13, SQL Server (Windows Authentication), ODBC Driver 18, Power BI Desktop.

```powershell
# 1. Mjedisi
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env        # vendos emrin e serverit SQL

# 2. Databaza (një herë, me radhë)
sqlcmd -S <serveri> -E -C -b -f 65001 -i sql\01_create_database.sql
#   ... njësoj për 02 deri 06

# 3. I gjithë pipeline-i: shkarkimi -> Silver -> Gold
python -m src.pipeline.run_all
python -m src.pipeline.run_all --skip-download   # pa internet, nga skedarët Bronze

# 4. Testet
python -m pytest

# 5. Harta (vetëm kur ndryshojnë kufijtë ose config/municipalities.csv)
python -m src.gold.municipality_map
```

Pastaj hap `powerbi/KosovoAnalytics.pbip` në Power BI Desktop. Nëse serveri SQL ka emër tjetër,
ndrysho parametrin `SqlServer` (Transform data → Manage parameters) dhe bëj Refresh.
Harta përdor vizualin **Shape map** me skedarin TopoJSON që ruhet brenda raportit
(`powerbi/KosovoAnalytics.Report/StaticResources/RegisteredResources/`).

Kontrollet e databazës (vetëm lexim, çdo rresht duhet të thotë `OK`) gjenden në `sql/checks/`.

## Struktura e projektit

```
config/          cilësimet, burimet, listat e referencave (komunat, gjinia, grupmoshat, treguesit)
config/geo/      kufijtë origjinalë të komunave (geoBoundaries, TopoJSON)
docs/            regjistri i burimeve
sql/             skriptet e numëruara 01-06 dhe kontrollet në sql/checks/
src/ingestion/   shkarkimi (World Bank, klienti PxWeb, tabelat e ASK-së)
src/transformation/  Bronze -> Silver
src/validation/  kontrollet e popullsisë
src/gold/        listat e referencave, kalendari dhe harta e komunave (municipality_map)
src/pipeline/    pikat e nisjes: run_all, run_population, run_economy, run_employment, run_gold_*
src/database/    lidhja, auditimi, ngarkimi i Silver
tests/           testet pytest
powerbi/         projekti Power BI (modeli TMDL dhe raporti PBIR), PDF-ja dhe pamjet e ekranit
```

## Kufizimet

- Dataset-et e tjera të regjistrit (p.sh. pagat ECO-06, tregu i punës tremujor EMP-08, BQK) nuk janë ngarkuar ende.
- Shkarkimet bëhen me dorë (`run_all`); planifikimi automatik (Task Scheduler) nuk është konfiguruar.

## Licenca e të dhënave

Të dhënat i takojnë Agjencisë së Statistikave të Kosovës (ASK) dhe Bankës Botërore. Ripërdorimi i të
dhënave të ASK-së lejohet me përmendjen e burimit; të dhënat e Bankës Botërore janë nën CC BY 4.0.

Kufijtë e komunave: [geoBoundaries](https://www.geoboundaries.org/) (ADM2, Kosova) nga të dhënat e
OpenStreetMap – © kontribuuesit e OpenStreetMap, licenca CC BY-SA 2.0. Format-it origjinal i ndryshohen
vetëm vetitë: çdo formë mban kodin tonë të komunës (`kodi`) dhe emrin zyrtar (`komuna`).
