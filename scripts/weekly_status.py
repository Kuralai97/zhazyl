"""13-ЗЖ: апталық статус-есептің жобасы (PM-ассистент).

Принцип: барлық санды скрипт GitHub API-дан есептейді, модель тек сол сандардың
айналасына мәтін жазады. Есептің жобасын адам тексереді.

Іске қосу (Codespaces, Ollama іске қосылған):
    python scripts/weekly_status.py --from 2026-11-02 --to 2026-11-08
    python scripts/weekly_status.py --from 2026-11-02 --to 2026-11-08 --prompt v2
    python scripts/weekly_status.py --aptalar   # қай аптада қанша жұмыс болғанын көрсетеді
Аргументсіз — соңғы 7 күн.
"""
import argparse
import json
import os
import re
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import requests

REPO = os.environ.get("GITHUB_REPOSITORY", "Kuralai97/zhazyl")
API = f"https://api.github.com/repos/{REPO}"
OLLAMA = os.environ.get("OLLAMA", "http://localhost:11434")
MODEL = "qwen2.5:3b"
OPTIONS = {"temperature": 0.2, "seed": 42, "num_predict": 400}
OPTIONS_V = {"v1": OPTIONS, "v2": {**OPTIONS, "num_predict": 500, "repeat_penalty": 1.15}}
TZ = timezone(timedelta(hours=5))  # Астана
ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "reports"
H = {"Accept": "application/vnd.github+json"}
TOKEN = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
if TOKEN:
    H["Authorization"] = f"Bearer {TOKEN}"


def get_all(url, **params):
    items, page = [], 1
    while True:
        r = requests.get(url, headers=H, params={**params, "per_page": 100, "page": page}, timeout=30)
        r.raise_for_status()
        data = r.json()
        data = data.get("workflow_runs", data) if isinstance(data, dict) else data
        items += data
        if len(data) < 100:
            return items
        page += 1


def ts(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(TZ) if s else None


def facts(d_from, d_to):
    start = datetime.combine(d_from, datetime.min.time(), TZ)
    end = datetime.combine(d_to + timedelta(days=1), datetime.min.time(), TZ)

    def inside(t):
        return t is not None and start <= t < end

    issues = [i for i in get_all(f"{API}/issues", state="all") if "pull_request" not in i]
    pulls = get_all(f"{API}/pulls", state="all")
    runs = get_all(f"{API}/actions/runs", branch="main", event="push")
    ci = [r for r in runs if r.get("path", "").endswith("ci.yml") and inside(ts(r["updated_at"]))]

    open_at_end = [i for i in issues if ts(i["created_at"]) < end and (not i["closed_at"] or ts(i["closed_at"]) >= end)]
    oldest = sorted(open_at_end, key=lambda i: i["created_at"])[:3]
    blocked = [i for i in open_at_end if any(lb["name"].lower() in ("blocked", "бөгет") for lb in i["labels"])]
    return {
        "кезең": f"{d_from:%d.%m.%Y}–{d_to:%d.%m.%Y}",
        "жабылған_тапсырмалар": [f"#{i['number']} {i['title']}" for i in issues if inside(ts(i["closed_at"]))],
        "ашылған_тапсырмалар_саны": sum(inside(ts(i["created_at"])) for i in issues),
        "кезең_соңында_ашық_тапсырмалар_саны": len(open_at_end),
        "ең_ескі_ашық_тапсырмалар": [
            f"#{i['number']} {i['title']} ({(end - ts(i['created_at'])).days} күн)" for i in oldest],
        "бөгеттегі_тапсырмалар": [f"#{i['number']} {i['title']}" for i in blocked]
        or "мәлімет жоқ: «blocked» белгісі қолданылмайды",
        "біріктірілген_PR": [f"#{p['number']} {p['title']}" for p in pulls if inside(ts(p["merged_at"]))],
        "main_CI_сәтті": sum(r["conclusion"] == "success" for r in ci),
        "main_CI_сәтсіз": sum(r["conclusion"] == "failure" for r in ci),
    }


RULES_V1 = """Сен — жоба менеджерінің көмекшісісің. «Жазыл» жобасының (барбершопқа онлайн жазылу)
тапсырыс берушісіне — «Ұста» барбершопының иесі Әлібек Сапаровқа — апталық статус-есептің
жобасын қазақ тілінде жаз.

Ережелер:
- Төмендегі ФАКТІЛЕР — жалғыз дереккөз. Онда жоқ сан, күн, адам, себеп жазба.
- Сандарды өзгертпе, дөңгелектеме, қайта есептеме.
- Мерзім бағалама, фактілерде жоқ күнді уәде етпе.
- Бағалау сөздерін қолданба (керемет, жақсы, сәтті, нашар, едәуір).
- Бөлімге факт жоқ болса, «мәлімет жоқ» деп жаз, ойдан қоспа.
- Көлемі 200 сөзден аспасын. Markdown, төрт бөлім, әрқайсысы «## » тақырыбымен:
  ## Жасалды
  ## Жүріп жатыр
  ## Мәселелер
  ## Шешім керек
"""

# v2: v1 тексерісінен кейін. qwen2.5:3b қазақша мағынасыз, қайталанатын мәтін жазды
# (журналды қара), сондықтан v2 орысша жазады, қатаң үлгімен, қайталауға айыппұл қосылды.
RULES_V2 = """Ты помогаешь руководителю учебного ИТ-проекта «Жазыл» (онлайн-запись в барбершоп «Ұста»)
написать черновик недельного статус-отчёта для заказчика — владельца барбершопа Әлібека Сапарова.

Данные ниже (ФАКТЫ) — единственный источник. Ничего не добавляй.
Правила:
- Пиши по-русски, коротко, не более 150 слов.
- Используй только числа из фактов, не округляй и не пересчитывай.
- Названия задач и PR пиши так, как они даны в фактах.
- Не пиши причин, которых нет в фактах. Не обещай дат. Не сравнивай с прошлой неделей.
- Не используй слова «успешно», «отлично», «значительно», «хорошо».
- Не пиши, что заказчик что-то согласовал или ответил.
- Если для раздела нет данных, напиши «нет данных».
- Не повторяй одну и ту же фразу.

Ответ строго в этом формате (четыре раздела, ничего кроме них):
## Сделано
(закрытые задачи; объединённые PR; запуски CI на main: успешных N, неудачных N)
## В работе
(сколько задач открыто на конец периода; самые старые открытые задачи)
## Проблемы
(только то, что видно из фактов: неудачные запуски CI, задачи без движения)
## Нужно решение
(что требуется от заказчика; если из фактов не видно — «нет данных»)
"""

PROMPTS = {
    "v1": RULES_V1 + "\nФАКТІЛЕР (JSON):\n{facts}\n",
    "v2": RULES_V2 + "\nФАКТЫ (JSON):\n{facts}\n",
}

KATE_TURLERI = (
    "Қате түрлері: 1 ойдан шыққан сан · 2 ойдан шыққан себеп · 3 ойдан шыққан күн не уәде · "
    "4 фактінің бір бөлігі жоғалды · 5 деректен асып жалпылау · 6 бағалау сөзі · "
    "7 дұрыс саннан қате қорытынды · 8 тілек факт ретінде · 9 тіл қатесі. "
    "Мағына — 1, 2, 3, 4, 7, 8 (тапсырыс беруші қате түсінеді); стиль — 5, 6, 9."
)


def aptalar():
    """Әр аптада қанша тапсырма жабылды, қанша PR біріктірілді — есепке апта таңдау үшін."""
    issues = [i for i in get_all(f"{API}/issues", state="all") if "pull_request" not in i]
    pulls = get_all(f"{API}/pulls", state="all")
    rows = {}
    for i in issues:
        if i["closed_at"]:
            d = ts(i["closed_at"]).date()
            rows.setdefault(d - timedelta(days=d.weekday()), [0, 0])[0] += 1
    for p in pulls:
        if p["merged_at"]:
            d = ts(p["merged_at"]).date()
            rows.setdefault(d - timedelta(days=d.weekday()), [0, 0])[1] += 1
    print("Апта (дс–жс)             жабылған тапсырма   біріктірілген PR")
    for mon in sorted(rows):
        c, m = rows[mon]
        print(f"--from {mon} --to {mon + timedelta(days=6)}   {c:>5}   {m:>5}")


def ask(prompt, options=OPTIONS):
    t0 = time.time()
    r = requests.post(f"{OLLAMA}/api/generate", timeout=600,
                      json={"model": MODEL, "prompt": prompt, "stream": False, "options": options})
    r.raise_for_status()
    return r.json()["response"].strip(), time.time() - t0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--from", dest="d_from")
    ap.add_argument("--to", dest="d_to")
    ap.add_argument("--prompt", default="v1", choices=sorted(PROMPTS))
    ap.add_argument("--aptalar", action="store_true")
    a = ap.parse_args()
    if a.aptalar:
        aptalar()
        return
    d_to = date.fromisoformat(a.d_to) if a.d_to else datetime.now(TZ).date()
    d_from = date.fromisoformat(a.d_from) if a.d_from else d_to - timedelta(days=6)

    f = facts(d_from, d_to)
    text, sec = ask(PROMPTS[a.prompt].format(facts=json.dumps(f, ensure_ascii=False, indent=1)), OPTIONS_V[a.prompt])
    OUT.mkdir(exist_ok=True)
    name = f"status_{d_from}_{d_to}_{a.prompt}"
    md = [f"# DRAFT — «Жазыл» апталық статус-есебі: {f['кезең']} (промпт {a.prompt})", "",
          "> DRAFT: модель жазған жоба. Әр сөйлемді тексеріп, түзетіп, содан кейін ғана DRAFT сөзін өшір.", "",
          text, "",
          "## Фактілер (скрипт GitHub API-дан есептеді)", "", "```json",
          json.dumps(f, ensure_ascii=False, indent=1), "```", "",
          (f"_Жобаны жергілікті тілдік модель ({MODEL}, Ollama) GitHub деректері бойынша дайындады, "
           f"генерация {sec:.0f} с; сандарды скрипт есептеді. Барлық факт қолмен тексерілді, "
           f"жауапты — Мырзатаева Құралай._"), ""]
    (OUT / f"{name}.md").write_text("\n".join(md), encoding="utf-8")

    parts = [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", text)]
    sentences = [s for s in parts if len(s) > 3 and not s.startswith("#")]
    chk = [f"# Тексеру журналы: {f['кезең']}, промпт {a.prompt}", "",
           "Әр сөйлемді GitHub-пен (Issues, Pull requests, Actions) салыстыр.", "", KATE_TURLERI, "",
           "| № | Модель жазғаны | Дұрыс па (иә / жоқ) | Шындығында | Қате түрі (1–9) |",
           "|---|---|---|---|---|"]
    chk += [f"| {k} | {s.replace('|', '/')} | | | |" for k, s in enumerate(sentences, 1)]
    chk += ["", "Тексеруге кеткен уақыт: ___ мин. Түзетуге кеткен уақыт: ___ мин."]
    (OUT / f"{name}_tekseru.md").write_text("\n".join(chk) + "\n", encoding="utf-8")
    print("\n".join(md))
    print(f"\nСақталды: reports/{name}.md және reports/{name}_tekseru.md ({len(sentences)} сөйлем)")


if __name__ == "__main__":
    main()
