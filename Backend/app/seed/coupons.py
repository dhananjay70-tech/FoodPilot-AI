"""Configure real offers. Nothing is seeded: the app shows none until you add one.

    python -m app.seed.coupons list
    python -m app.seed.coupons add CODE --percent 10 --max 100 --min 300 \
        --expires 2027-03-31 --description "10% off orders over ₹300"
    python -m app.seed.coupons add CODE --flat 50 --min 250 --description "₹50 off"
    python -m app.seed.coupons disable CODE
"""

import argparse
from datetime import datetime, time, timezone
from decimal import Decimal

from sqlalchemy import select

from app.core.database import SessionLocal
from app.models.offer import Coupon
from app.services import coupon_service


def _end_of_day(value: str) -> datetime:
    return datetime.combine(datetime.strptime(value, "%Y-%m-%d"), time(23, 59, 59), timezone.utc)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("list")
    commands.add_parser("disable").add_argument("code")
    add = commands.add_parser("add")
    add.add_argument("code")
    kind = add.add_mutually_exclusive_group(required=True)
    kind.add_argument("--percent", type=Decimal)
    kind.add_argument("--flat", type=Decimal)
    add.add_argument("--description", required=True)
    add.add_argument("--max", type=Decimal, dest="max_discount")
    add.add_argument("--min", type=Decimal, default=Decimal("0"), dest="min_order_amount")
    add.add_argument("--expires", type=_end_of_day, help="YYYY-MM-DD, inclusive (UTC)")
    add.add_argument("--per-user", type=int, default=1)
    add.add_argument("--total", type=int)
    args = parser.parse_args(argv)

    with SessionLocal() as session:
        if args.command == "list":
            for c in session.scalars(select(Coupon).order_by(Coupon.code)):
                amount = f"{c.value}%" if c.discount_type == "percent" else f"₹{c.value}"
                state = "active" if c.is_active else "disabled"
                print(f"{c.code}  {amount}  min ₹{c.min_order_amount}  "
                      f"expires {c.expires_at or 'never'}  {state}")
            return
        coupon = coupon_service.find(session, args.code)
        if args.command == "disable":
            if coupon is None:
                parser.error("no such coupon")
            coupon.is_active = False
        else:
            value = args.percent if args.percent is not None else args.flat
            if coupon is not None:
                parser.error("that code already exists")
            if value <= 0 or (args.percent is not None and value > 100):
                parser.error("the discount must be above 0 (and at most 100 percent)")
            session.add(Coupon(
                code=coupon_service.normalize(args.code), description=args.description,
                discount_type="percent" if args.percent is not None else "flat", value=value,
                max_discount=args.max_discount, min_order_amount=args.min_order_amount,
                expires_at=args.expires, per_user_limit=args.per_user, total_limit=args.total,
            ))
        session.commit()
        print("done")


if __name__ == "__main__":
    main()
