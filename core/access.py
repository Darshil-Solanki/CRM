"""Access rules shared by the API, the websocket feed and the caches.

Two layers apply to every query:

1. Tenancy: users only see records in their own organization.
2. Roles inside the organization:
   - Superusers and members of the "Manager" group see every customer and order
     in the organization and can manage products.
   - Members of the "Sales" group see only the customers they own and the orders
     placed by those customers. They can read products but not change them.
"""

from django.contrib.auth.models import AbstractBaseUser, AnonymousUser
from django.core.exceptions import PermissionDenied

from .models import Activity, Attachment, Customer, Membership, Order, Organization, Product

MANAGER_GROUP = "Manager"
SALES_GROUP = "Sales"

User = AbstractBaseUser | AnonymousUser


def user_organization(user: User) -> Organization | None:
    if not user.is_authenticated:
        return None
    try:
        return user.membership.organization
    except Membership.DoesNotExist:
        return None


def require_organization(user: User) -> Organization:
    """For writes: a user with no organization cannot create anything."""
    organization = user_organization(user)
    if organization is None:
        raise PermissionDenied("You are not a member of an organization.")
    return organization


def has_full_access(user: User) -> bool:
    if not user.is_authenticated:
        return False
    return user.is_superuser or user.groups.filter(name=MANAGER_GROUP).exists()


def can_manage_products(user: User) -> bool:
    return has_full_access(user)


def visible_customers(user: User):
    organization = user_organization(user)
    if organization is None:
        return Customer.objects.none()
    customers = Customer.objects.filter(organization=organization)
    if has_full_access(user):
        return customers
    return customers.filter(owner=user)


def visible_products(user: User):
    organization = user_organization(user)
    if organization is None:
        return Product.objects.none()
    return Product.objects.filter(organization=organization)


def visible_orders(user: User):
    organization = user_organization(user)
    if organization is None:
        return Order.objects.none()
    orders = Order.objects.filter(organization=organization)
    if has_full_access(user):
        return orders
    return orders.filter(customer__owner=user)


def visible_activities(user: User):
    organization = user_organization(user)
    if organization is None:
        return Activity.objects.none()
    return Activity.objects.filter(organization=organization, customer__in=visible_customers(user))


def visible_attachments(user: User):
    organization = user_organization(user)
    if organization is None:
        return Attachment.objects.none()
    return Attachment.objects.filter(
        organization=organization, customer__in=visible_customers(user)
    )
