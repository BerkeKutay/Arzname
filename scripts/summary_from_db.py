"""Build the Markdown summary of an IPO from the database. No LLM calls, no network.

Usage: uv run python scripts/summary_from_db.py ISVEA [OUT.md]
(default output: data/summaries/<ticker>.md)
"""

import argparse
import json
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from arzname.analysis.summary import IpoData, build_summary
from arzname.status import Durum
from arzname.store.db import make_engine
from arzname.store.models import Document, Ipo
from arzname.store.repo import load_ftr, load_fund, load_izahname, load_realization
from arzname.validate.checks import Problem
from arzname.validate.cross_checks import ftr_vs_realization

NAMES = {
    "izahname": "İzahname",
    "ftr": "FTR",
    "realization": "Gerçekleşme raporu",
    "fund": "Fon kullanım raporu",
}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ticker")
    parser.add_argument("out", type=Path, nargs="?")
    args = parser.parse_args()
    out = args.out or Path("data/summaries") / f"{args.ticker.lower()}.md"

    with Session(make_engine()) as session:
        ipo = session.scalars(select(Ipo).where(Ipo.ticker == args.ticker)).one()
        docs = {
            d.kind: d for d in session.scalars(select(Document).where(Document.ipo_id == ipo.id))
        }
        ftr = load_ftr(session, docs["ftr"].id)
        realization = load_realization(session, docs["realization"].id)
        fund = load_fund(session, docs["fund"].id)
        izahname = load_izahname(session, docs["izahname"].id) if "izahname" in docs else None
        stored = [
            Problem(p["code"], p["message"]) for d in docs.values() for p in json.loads(d.problems)
        ]
        cross = ftr_vs_realization(ftr, realization)
        data = IpoData(
            sirket=ipo.company,
            belge_adlari={d.id: NAMES[k] for k, d in docs.items()},
            ftr=ftr,
            gerceklesme=realization,
            planlar=fund.plans,
            kullanim=fund.usage,
            gelir=fund.income,
            izahname=izahname,
            izahname_kontrolden_gecti=(
                "izahname" not in docs or docs["izahname"].status == Durum.DOGRULANDI.value
            ),
            belgeler_arasi_eslesen=cross.matched,
            notlar=[*stored, *cross.problems],
        )
    text = build_summary(data)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8")
    print(f"Written {out}: {len(text)} characters, {len(data.notlar)} notes")


if __name__ == "__main__":
    main()
