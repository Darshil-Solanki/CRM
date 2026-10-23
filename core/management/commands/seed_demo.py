import random
from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone
from faker import Faker

from core.access import MANAGER_GROUP, SALES_GROUP
from core.models import Activity, Customer, EmailTemplate, Membership, Order, Organization, Product

DEMO_SLUG = "demo"
# Public demo credential. Only used in debug mode; outside it --password is required.
DEFAULT_PASSWORD = "demo-pass-123"  # nosec B105

PRODUCTS = [
    ("Monitor 27in", "199.99", "Indoor", "Full HD IPS panel with adjustable stand."),
    ("Optical Mouse", "19.50", "Indoor", "Wired, silent clicks, ergonomic grip."),
    ("Mechanical Keyboard", "89.00", "Indoor", "Hot-swappable switches, USB-C."),
    ("Webcam HD", "59.99", "Indoor", "1080p with noise-reducing microphone."),
    ("Patio Chair", "129.00", "Outdoor", "Weather-resistant teak frame."),
    ("Garden Lantern", "34.75", "Outdoor", "Solar powered, warm white LED."),
    ("Picnic Table", "249.00", "Outdoor", "Foldable hardwood table for four."),
    ("Outdoor Heater", "179.50", "Outdoor", "Propane, 3 heat settings, tip-over switch."),
]

STATUSES = ["Pending", "Out for delivery", "Delivered"]


class Command(BaseCommand):
    help = "Create a demo organization with users, customers, products, orders and activity."

    def add_arguments(self, parser):
        parser.add_argument(
            "--password",
            help=f"Password for the demo accounts. Required outside debug mode; "
            f"defaults to {DEFAULT_PASSWORD!r} in debug mode.",
        )
        parser.add_argument("--customers", type=int, default=15)
        parser.add_argument("--orders", type=int, default=40)
        parser.add_argument(
            "--seed", type=int, default=42, help="Random seed, for repeatable data."
        )

    def handle(self, *args, **options):
        password = options["password"]
        if not password:
            if not settings.DEBUG:
                raise CommandError("Pass --password; the default is only for local development.")
            password = DEFAULT_PASSWORD

        # Demo data only, so a predictable generator is fine here.
        random.seed(options["seed"])  # nosec B311
        fake = Faker()
        Faker.seed(options["seed"])

        organization, _ = Organization.objects.get_or_create(
            slug=DEMO_SLUG, defaults={"name": "Demo Outfitters"}
        )
        users = self._users(organization, password)
        products = self._products(organization)
        customers = self._customers(organization, users, options["customers"], fake)
        self._orders(customers, products, options["orders"])
        self._activities(customers, users)
        self._template(organization)

        self.stdout.write(
            self.style.SUCCESS(
                f"Demo ready in '{organization.name}': "
                f"{Customer.objects.filter(organization=organization).count()} customers, "
                f"{Order.objects.filter(organization=organization).count()} orders. "
                f"Sign in as demo_manager, demo_sales_1, demo_sales_2 or demo_admin."
            )
        )

    def _users(self, organization, password):
        """Create the demo accounts. Accounts that already exist are never modified,
        so running this against a real database cannot change someone's password,
        role or organization."""
        User = get_user_model()
        specs = [
            ("demo_admin", None, True),
            ("demo_manager", MANAGER_GROUP, False),
            ("demo_sales_1", SALES_GROUP, False),
            ("demo_sales_2", SALES_GROUP, False),
        ]
        users = {}
        for username, group, superuser in specs:
            user = User.objects.filter(username=username).first()
            if user is None:
                user = User(username=username, is_superuser=superuser, is_staff=superuser)
                user.set_password(password)
                user.save()
                if group:
                    user.groups.add(Group.objects.get_or_create(name=group)[0])
                Membership.objects.create(user=user, organization=organization)
            elif not Membership.objects.filter(user=user, organization=organization).exists():
                raise CommandError(
                    f"A user named {username!r} already exists outside the demo organization. "
                    "Rename or remove it, then run this command again."
                )
            users[username.removeprefix("demo_")] = user
        return users

    def _products(self, organization):
        products = []
        for name, price, category, description in PRODUCTS:
            product, _ = Product.objects.get_or_create(
                organization=organization,
                name=name,
                defaults={
                    "price": Decimal(price),
                    "category": category,
                    "description": description,
                },
            )
            products.append(product)
        return products

    def _customers(self, organization, users, count, fake):
        owners = [users["sales_1"], users["sales_2"], users["manager"]]
        customers = list(Customer.objects.filter(organization=organization).order_by("pk"))
        while len(customers) < count:
            customer = Customer.objects.create(
                organization=organization,
                name=fake.company(),
                phone=fake.numerify("###-###-####"),
                email=fake.unique.company_email(),
                owner=owners[len(customers) % len(owners)],
            )
            customers.append(customer)
        return customers

    def _orders(self, customers, products, count):
        # Only seed orders once, so re-running the command does not pile up duplicates.
        if Order.objects.filter(customer__in=customers).exists():
            return
        now = timezone.now()
        for _ in range(count):
            order = Order.objects.create(
                customer=random.choice(customers),  # nosec B311
                product=random.choice(products),  # nosec B311
                status=random.choice(STATUSES),  # nosec B311
            )
            # date_created is auto_now_add, which ignores a value passed to create(),
            # so spread the orders over the past year with update().
            Order.objects.filter(pk=order.pk).update(
                date_created=now - timedelta(days=random.randint(0, 365))  # nosec B311
            )

    def _activities(self, customers, users):
        if Activity.objects.filter(customer__in=customers).exists():
            return
        now = timezone.now()
        samples = [
            ("note", "Prefers email over phone", ""),
            ("call", "Quarterly check-in", "Discussed renewal and new models."),
            ("meeting", "On-site demo", "Walked through the outdoor range."),
        ]
        for customer in customers[: len(customers) // 2]:
            kind, subject, body = random.choice(samples)  # nosec B311
            Activity.objects.create(
                customer=customer,
                kind=kind,
                subject=subject,
                body=body,
                created_by=customer.owner or users["manager"],
            )
            Activity.objects.create(
                customer=customer,
                kind="task",
                subject=f"Follow up with {customer.name}",
                due_at=now + timedelta(days=random.randint(-5, 10)),  # nosec B311
                created_by=customer.owner or users["manager"],
            )

    def _template(self, organization):
        EmailTemplate.objects.get_or_create(
            organization=organization,
            name="Welcome",
            defaults={
                "subject": "Welcome, {{ customer.name }}",
                "body": (
                    "Hi {{ customer.name }},\n\nThanks for choosing us. We'll be in touch soon."
                ),
            },
        )
