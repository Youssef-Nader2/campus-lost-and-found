"""Read-only reconciliation report between stored photos and report rows.

Photo storage and PostgreSQL cannot share a transaction, so failed or uncertain
commits can leave photos with no report ("orphans"), and a lost object can leave
a report whose photo is missing. The app logs "reconcile storage inventory" in
those cases; this report is that reconciliation. It never deletes anything.

Run it with the app's configuration (DATABASE_URL, STORAGE_MODE, S3_BUCKET...):

    python -m app.maintenance.orphans [--min-age-minutes 15]

In S3 mode it needs s3:ListBucket, which the app itself deliberately does not
use; run it with operator credentials. Exit code 0 = consistent, 2 = findings.
"""

import argparse
import sys
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from app.database import create_database_engine, create_session_factory
from app.models import Report
from app.storage.local import make_storage


@dataclass(frozen=True)
class Reconciliation:
    orphans: list[str]  # stored photos that no report references
    missing: list[str]  # report photo keys with no stored photo
    skipped_recent: int  # unreferenced but young: may be an upload in flight


def reconcile(
    stored: dict[str, datetime],
    referenced: set[str],
    *,
    now: datetime,
    min_age: timedelta,
) -> Reconciliation:
    unreferenced = [key for key in stored if key not in referenced]
    young = {key for key in unreferenced if now - stored[key] < min_age}
    return Reconciliation(
        orphans=sorted(set(unreferenced) - young),
        missing=sorted(referenced - set(stored)),
        skipped_recent=len(young),
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--min-age-minutes",
        type=int,
        default=15,
        help="ignore unreferenced photos younger than this (uploads in flight)",
    )
    args = parser.parse_args(argv)

    storage = make_storage()
    engine = create_database_engine()
    try:
        with create_session_factory(engine)() as session:
            referenced = set(
                session.scalars(
                    select(Report.photo_key).where(Report.photo_key.is_not(None))
                )
            )
    finally:
        engine.dispose()
    stored = dict(storage.list_keys())
    result = reconcile(
        stored,
        referenced,
        now=datetime.now(timezone.utc),
        min_age=timedelta(minutes=args.min_age_minutes),
    )

    print(f"stored photos: {len(stored)}, report photo keys: {len(referenced)}")
    print(f"orphans (photo without report): {len(result.orphans)}")
    for key in result.orphans:
        print(f"  {key}")
    print(f"missing (report without photo): {len(result.missing)}")
    for key in result.missing:
        print(f"  {key}")
    if result.skipped_recent:
        print(f"skipped as possibly in flight: {result.skipped_recent}")
    return 2 if result.orphans or result.missing else 0


if __name__ == "__main__":
    sys.exit(main())
