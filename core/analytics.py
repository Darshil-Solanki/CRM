from datetime import datetime
from decimal import Decimal

from django.db.models import Count, Sum
from django.db.models.functions import TruncMonth
from django.utils import timezone

from .access import has_full_access, visible_orders
from .models import Order

MONTHS_OF_HISTORY = 12
TOP_CUSTOMERS = 5


def _money(value: Decimal | None) -> str:
    return str(Decimal(value or 0).quantize(Decimal("0.01")))


def first_month_shown(now: datetime) -> datetime:
    """Start of the oldest month in revenue_by_month: this month plus the 11 before it."""
    months_back = now.year * 12 + now.month - 1 - (MONTHS_OF_HISTORY - 1)
    return now.replace(
        year=months_back // 12,
        month=months_back % 12 + 1,
        day=1,
        hour=0,
        minute=0,
        second=0,
        microsecond=0,
    )


def build_analytics(user) -> dict:
    """Sales numbers for the orders this user can see.

    Revenue comes from product prices. "Booked" counts every order; "delivered" only
    counts orders that reached the customer.
    """
    orders = visible_orders(user)
    delivered = orders.filter(status=Order.Status.DELIVERED)

    total_orders = orders.count()
    delivered_count = delivered.count()
    booked = orders.aggregate(total=Sum("product__price"))["total"]
    delivered_revenue = delivered.aggregate(total=Sum("product__price"))["total"]

    since = first_month_shown(timezone.localtime())
    monthly = (
        delivered.filter(date_created__gte=since)
        .annotate(month=TruncMonth("date_created"))
        .values("month")
        .annotate(revenue=Sum("product__price"), orders=Count("id"))
        .order_by("month")
    )

    top_customers = (
        orders.values("customer_id", "customer__name")
        .annotate(revenue=Sum("product__price"), orders=Count("id"))
        .order_by("-revenue", "customer_id")[:TOP_CUSTOMERS]
    )

    result = {
        "scope": "organization" if has_full_access(user) else "own",
        "total_orders": total_orders,
        "delivered_orders": delivered_count,
        "conversion_rate": round(delivered_count / total_orders * 100, 1) if total_orders else 0.0,
        "booked_revenue": _money(booked),
        "delivered_revenue": _money(delivered_revenue),
        "revenue_by_month": [
            {
                "month": row["month"].strftime("%Y-%m"),
                "revenue": _money(row["revenue"]),
                "orders": row["orders"],
            }
            for row in monthly
        ],
        "top_customers": [
            {
                "customer_id": row["customer_id"],
                "name": row["customer__name"],
                "orders": row["orders"],
                "revenue": _money(row["revenue"]),
            }
            for row in top_customers
        ],
    }

    if has_full_access(user):
        leaderboard = (
            delivered.values("customer__owner__username")
            .annotate(revenue=Sum("product__price"), orders=Count("id"))
            .order_by("-revenue")
        )
        result["rep_leaderboard"] = [
            {
                "rep": row["customer__owner__username"] or "Unassigned",
                "delivered_orders": row["orders"],
                "revenue": _money(row["revenue"]),
            }
            for row in leaderboard
        ]
    return result
