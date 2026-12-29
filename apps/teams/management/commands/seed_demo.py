from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction

from apps.examples.models import Supplier
from apps.teams.models import Membership, Team
from apps.teams.roles import Role

PASSWORD = "trial-pass-123"

TEAMS = [("Demo Co", "demo-co"), ("Other Co", "other-co")]

USERS = [
    ("admin@demo.test", "demo-co", Role.ADMIN),
    ("member@demo.test", "demo-co", Role.MEMBER),
    ("viewer@demo.test", "demo-co", Role.VIEWER),
    ("other@demo.test", "other-co", Role.ADMIN),
]


DEMO_SUPPLIERS = [
    "Harbour Office Supplies",
    "Red Gum Tools",
    "Wattle Electrical Wholesale",
    "Southern Cross Packaging",
    "Bluebush Cleaning Co",
    "Kookaburra Print and Copy",
    "Ironbark Hardware",
    "Coastal Stationers",
    "Boomerang Safety Gear",
    "Banksia Catering Supplies",
    "Outback Freight Services",
    "Sandstone Building Supplies",
    "Eucalypt Paper Merchants",
    "Billabong Water Systems",
    "Tasman Computer Parts",
    "Jarrah Furniture Works",
    "Mulga Mobile Accessories",
    "Pelican Packaging",
    "Saltbush Lighting",
    "Gumtree Garden Supplies",
    "Dingo Auto Parts",
    "Wombat Wholesale Foods",
    "Brolga Medical Supplies",
    "Quokka Cable and Wire",
    "Karri Timber Traders",
    "Spinifex Signage",
    "Lorikeet Uniforms",
    "Cobber Plumbing Supplies",
    "Galah IT Hire",
    "Mallee Tool Hire",
]
OTHER_SUPPLIERS = ["Paperbark Stationery", "Ridgeline Safety", "Bayside Couriers"]
TERMS = [7, 14, 30, 60]


class Command(BaseCommand):
    help = "Create (or refresh) the demo teams and users. Safe to run more than once."

    @transaction.atomic
    def handle(self, *args, **options):
        teams = self.seed_teams()
        self.seed_users(teams)
        self.seed_suppliers(teams)
        self.print_summary()

    def seed_teams(self):
        return {
            slug: Team.objects.update_or_create(slug=slug, defaults={"name": name})[0]
            for name, slug in TEAMS
        }

    def seed_users(self, teams):
        User = get_user_model()
        for email, slug, role in USERS:
            user, _ = User.objects.update_or_create(username=email, defaults={"email": email})
            user.set_password(PASSWORD)
            user.save()
            Membership.objects.update_or_create(
                user=user, defaults={"team": teams[slug], "role": role}
            )

    def seed_suppliers(self, teams):
        for slug, names in (("demo-co", DEMO_SUPPLIERS), ("other-co", OTHER_SUPPLIERS)):
            for i, name in enumerate(names):
                slug_name = name.lower().replace(" ", "")
                Supplier.objects.get_or_create(
                    team=teams[slug],
                    name=name,
                    defaults={
                        "contact_email": f"orders@{slug_name}.example.com",
                        "phone": f"02 5550 {1000 + i:04d}",
                        "payment_terms_days": TERMS[i % len(TERMS)],
                        "active": i % 5 != 4,  # every fifth supplier is inactive
                    },
                )

    def print_summary(self):
        self.stdout.write(self.style.SUCCESS("Demo data ready. Sign in with:"))
        for email, slug, role in USERS:
            self.stdout.write(f"  {email}  ({Role(role).label}, {slug})")
        self.stdout.write(f"Password for all: {PASSWORD}")
