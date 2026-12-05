"""14-ЗЖ: жобаның дашборды — екі көрініс: демеушіге және командаға.

Деректер: docs/dashboard/data.json (әр панельде дереккөзі көрсетілген).
Іске қосу: python scripts/dashboard.py → docs/dashboard/demeushi.png, docs/dashboard/komanda.png
"""
import json
from pathlib import Path

import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent.parent
D = json.loads((ROOT / "docs/dashboard/data.json").read_text(encoding="utf-8"))
OUT = ROOT / "docs/dashboard"
COL = {"дайын": "#2e7d4f", "ішінара": "#c88a1e", "кешігуде": "#b3361f",
       "орындалмады": "#b3361f", "басталмады": "#c88a1e"}


def note(ax, text, y=-0.08):
    ax.text(0, y, "Дереккөзі: " + text, transform=ax.transAxes, fontsize=8, color="#666")


def table_panel(ax, title, rows, cols, status_col, src):
    ax.axis("off")
    ax.set_title(title, loc="left", fontweight="bold")
    w = [0.5, 0.2, 0.3] if len(cols) == 3 else [0.36, 0.2, 0.16, 0.28]
    t = ax.table(cellText=rows, colLabels=cols, loc="upper left", cellLoc="left", colLoc="left", colWidths=w)
    t.auto_set_font_size(False)
    t.set_fontsize(9)
    t.scale(1, 1.6)
    for (r, c), cell in t.get_celld().items():
        cell.set_edgecolor("#ddd")
        if r == 0:
            cell.set_facecolor("#eef2f0")
        elif c == status_col:
            cell.get_text().set_color(COL.get(cell.get_text().get_text(), "#222"))
            cell.get_text().set_fontweight("bold")
    note(ax, src)


# ---------- Демеушіге: белестер, ақша, тәуекелдер, тәуелділіктер ----------
fig, ax = plt.subplots(2, 2, figsize=(15, 9))
fig.suptitle(f"«Жазыл» — демеушіге арналған дашборд, {D['kuni']}", fontsize=15, fontweight="bold")
table_panel(ax[0, 0], "1. Белестер",
            [[b["atauy"], b["zhosparlangan"], b["kuii"]] for b in D["belester"]],
            ["Белес", "Жоспар", "Күйі"], 2, "5-ЗЖ релиз жоспары; сайт пен репозиторий")
b = D["budget"]
ax[0, 1].barh(list(b["baptar"]), list(b["baptar"].values()), color="#2c5148")
for i, v in enumerate(b["baptar"].values()):
    ax[0, 1].text(v, i, f" {v:,} ₸".replace(",", " "), va="center")
ax[0, 1].set_title(f"2. Бюджет: семестрде жоспар {b['semestr_zhospar_tg']} ₸ / факт {b['semestr_fakt_tg']} ₸; "
                   f"пайдалану жылына {b['zhyldyq_paidalanu_tg']:,} ₸".replace(",", " "),
                   loc="left", fontweight="bold", fontsize=10)
ax[0, 1].set_xlim(0, max(b["baptar"].values()) * 1.35)
ax[0, 1].spines[["top", "right"]].set_visible(False)
note(ax[0, 1], b["dereki"], -0.14)
r = D["taueketter"]
ax[1, 0].barh([f"{x['id']} {x['atauy']}" for x in r][::-1], [x["emv"] for x in r][::-1], color="#b3361f")
for i, x in enumerate(r[::-1]):
    ax[1, 0].text(x["emv"], i, f" {x['emv']} сағ", va="center")
ax[1, 0].set_title("3. Топ-5 тәуекел (EMV, сағ)", loc="left", fontweight="bold")
ax[1, 0].set_xlim(0, 8)
ax[1, 0].spines[["top", "right"]].set_visible(False)
note(ax[1, 0], D["taueketter_dereki"], -0.14)
table_panel(ax[1, 1], "4. Тәуелділіктер",
            [[t["atauy"], t["kim"], t["merzimi"], t["kuii"]] for t in D["tauelditer"]],
            ["Тәуелділік", "Кімнен", "Мерзімі", "Күйі"], 3, "5-ЗЖ тәуелділіктер картасы; 8-ЗЖ SoW")
plt.tight_layout(rect=(0, 0, 1, 0.95))
plt.savefig(OUT / "demeushi.png", dpi=130)

# ---------- Командаға: ағын, сенімділік, сапа ----------
fig, ax = plt.subplots(1, 3, figsize=(15, 4.8))
fig.suptitle(f"«Жазыл» — командаға арналған дашборд, {D['kuni']}", fontsize=15, fontweight="bold")
a = D["agyn"]
x = range(len(a["sprint"]))
ax[0].bar([i - 0.2 for i in x], a["cycle_time_min"], 0.4, label="орташа cycle time", color="#2c5148")
ax[0].bar([i + 0.2 for i in x], a["p85_min"], 0.4, label="p85 cycle time", color="#b8863b")
ax[0].set_xticks(list(x), [f"{s}\nthroughput {t}" for s, t in zip(a["sprint"], a["throughput"])])
ax[0].set_ylabel("минут")
ax[0].legend(frameon=False)
ax[0].set_title("5. Ағын метрикалары", loc="left", fontweight="bold")
ax[0].spines[["top", "right"]].set_visible(False)
note(ax[0], a["dereki"], -0.22)
dr, s = D["dora"], D["sapa"]
ax[1].axis("off")
ax[1].set_title("6. DORA және сапа", loc="left", fontweight="bold")
lines = [("Орналастыру", str(dr["oralastyru"])), ("Lead time", f"{dr['lead_time_sag']} сағ"),
         ("Сәтсіз өзгерістер", f"{dr['satsiz_ulesi']} %"), ("Қалпына келтіру", dr["qalpyna_keltiru"]),
         ("Тесттер", str(s["testter"])), ("Тестпен қамту", f"{s['qamtu_payyz']} %")]
for i, (k, v) in enumerate(lines):
    ax[1].text(0, 0.88 - i * 0.15, k, fontsize=11, color="#555", transform=ax[1].transAxes)
    ax[1].text(0.55, 0.88 - i * 0.15, v, fontsize=13, fontweight="bold", transform=ax[1].transAxes)
note(ax[1], dr["dereki"] + "; " + s["dereki"])
ax[2].axis("off")
ax[2].set_title("Не көрінеді", loc="left", fontweight="bold")
ax[2].text(0, 0.9, "Тар жер — тексеру кезеңі (9-ЗЖ CFD).\nCI жасыл, main қорғалған.\n"
           "Еске салғыш пен VPS — 3-белестің\nқалған жұмысы.", fontsize=11, va="top", transform=ax[2].transAxes)
plt.tight_layout(rect=(0, 0, 1, 0.9))
plt.savefig(OUT / "komanda.png", dpi=130)
print("Сақталды: docs/dashboard/demeushi.png, docs/dashboard/komanda.png")
