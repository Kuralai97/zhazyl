# «Жазыл» — жоба портфолиосы

Мырзатаева Құралай, АЖ45 · «IT-жобаларды басқару», 2026 күз. Тапсырыс беруші: Әлібек Сапаров, «Ұста» барбершопы (Астана).

## 5 минутта не қарау керек

1. [docs/lessons-learned.md](docs/lessons-learned.md) — жоспар мен факт, сабақтар.
2. [docs/biznes-keis.md](docs/biznes-keis.md) — мәселе, нұсқалар, ақша, жарғы.
3. [docs/plan/status-esep.md](docs/plan/status-esep.md) — соңғы статус-есеп: күйі, нұсқалар, шешім.
4. [docs/dashboard/demeushi.png](docs/dashboard/demeushi.png) — демеушіге арналған дашборд.
5. [evals/results.md](evals/results.md) — ЖИ функциясын неге енгізбегеніміз, сандармен.

## Курс талап ететін 15 артефакт

| № | Артефакт | Қайда | Не дәлелдейді |
|---|---|---|---|
| 1 | Жоба жарғысы, бизнес-кейс, TCO/ROI | [docs/biznes-keis.md](docs/biznes-keis.md), [docs/finmodel.ods](docs/finmodel.ods) | TCO 3 жылға 507,9 мың ₸, ROI ≈ 562 %, NPV 2 410,5 мың ₸; формулалар файлда |
| 2 | ADR-журнал | [docs/adr/](docs/adr/) | 4 шешім: модель, стек, ЖИ, ақылы бастамалар; бас тартылған нұсқалар бар |
| 3 | Мүдделі тараптар, коммуникация | [stakeholders.md](docs/requirements/stakeholders.md), [interviews.md](docs/requirements/interviews.md) | 3 жасырын мүдделі тарап табылды |
| 4 | Story map, бэклог, ФЕТ | [story-map.png](docs/requirements/story-map.png), [backlog-mvp.md](docs/requirements/backlog-mvp.md), [nfr.md](docs/requirements/nfr.md) | 20 тарихша, 15 ФЕТ |
| 5 | WBS, релиздер, тәуелділіктер, RACI | [docs/plan/plan.md](docs/plan/plan.md), [dependencies.md](docs/plan/dependencies.md) | 78 сағ жоспар 51 сағ capacity-ге сыймады → скоуп 60 = 60 сағатқа қысқарды |
| 6 | Мерзімнің ықтималдық бағасы | [docs/notebooks/monte_carlo.ipynb](docs/notebooks/monte_carlo.ipynb) | Медиана 22.11, P85 13.12; болжам мен фактінің айырмасы lessons-learned-те |
| 7 | RAID, қауіп моделі, сәйкестік | [docs/security/](docs/security/) | 20 тәуекел, EMV 32,9 сағ; STRIDE; R1 іске асты |
| 8 | SoW, SLO, бюджет, юнит-экономика | [sow.md](docs/contract/sow.md), [slo.md](docs/ops/slo.md), [budget.ods](docs/plan/budget.ods) | Жылына 141 580 ₸; бір жазылу 72 ₸ (қолмен 125 ₸) |
| 9 | 2 спринттің ағын метрикалары, ретро | [docs/sprints/](docs/sprints/), [metrikalar/](metrikalar/) | Cycle time 5,2 → 3,0 мин, p85 7,6 → 3,7 |
| 10 | CI/CD және DORA | [.github/workflows/](.github/workflows/), [dora-anyqtamalar.md](docs/ops/dora-anyqtamalar.md) | 69 тест әр PR-да (қамту 97 %), main қорғалған, сәтсіз өзгерістер 0 % |
| 11 | Тест жоспары, UAT, postmortem, runbook | [docs/qa/](docs/qa/), [runbook-stand.md](docs/ops/runbook-stand.md), [backup.md](docs/ops/backup.md) | Postmortem шын оқиға бойынша; жүктемелік сынақ өткізілді ([load-test.md](docs/qa/load-test.md)); UAT мен runbook-ты бөгде адам әлі тексермеді |
| 12 | ЖИ карточкасы, eval, инференс құны | [evals/](evals/), [docs/ai/](docs/ai/) | 36 мысал, екі адам белгіледі (каппа 0,93); ереже 0,811 > модель 0,267 |
| 13 | PM-процесті автоматтандыру, тексеру журналы | [scripts/weekly_status.py](scripts/weekly_status.py), [reports/](reports/) | 21 тұжырымның 17 қатесі журналда ашық жазылған |
| 14 | WSJF, басшы дашборды, статус-есеп | [docs/plan/](docs/plan/), [docs/dashboard/](docs/dashboard/) | 3 нұсқа сандармен; демеуші Б-ны таңдады |
| 15 | Сабақтар, қорғау презентациясы | [lessons-learned.md](docs/lessons-learned.md), [Zhazyl_qorgau.pptx](docs/qorgau/Zhazyl_qorgau.pptx) | Сабақтар мінез-құлықтың өзгерісі ретінде жазылған |

## Қосымша

| Не | Қайда |
|---|---|
| Сайттың коды мен тесттері | [src/booking/](src/booking/), [tests/](tests/) |
| Иесіне арналған нұсқаулық | [docs/iesi-nusqauly.md](docs/iesi-nusqauly.md) |
| Өзгерістерді басқару жоспары | [docs/plan/ozgeristerdi-basqaru.md](docs/plan/ozgeristerdi-basqaru.md) |
| Тапсыру журналы, вики | [docs/wiki/](docs/wiki/) |

Сайтта бар: қызмет не шаш үлгісі арқылы жазылу, бос уақыт, жеке сілтеме арқылы ауыстыру не бас тарту, бір нөмірге күніне 2 жазылу шегі, қазақ/орыс тілі, иесінің кестесі, WhatsApp арқылы еске салу, статистика, әрекеттер журналы, резервтік көшірме, иесіне Telegram хабарламасы. Онлайн төлем жоқ: төлем шаштаразда (ADR-004).

## Сайтты іске қосу

Codespaces-те: `bash scripts/stand.sh setup` (бір рет), содан кейін `bash scripts/stand.sh start` → Ports қойындысындағы 8000 порты.
