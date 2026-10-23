from celery import shared_task
from django.conf import settings
from django.core.mail import send_mail

from .models import Activity, Customer


@shared_task(
    bind=True,
    autoretry_for=(OSError,),
    retry_backoff=True,
    retry_kwargs={"max_retries": 3},
)
def send_customer_email(self, customer_id: int, user_id: int | None, subject: str, body: str):
    """Send an email to a customer and log it on their timeline.

    The activity is only logged once the email has been sent. If the customer was
    deleted while the task waited in the queue, there is nothing to send.
    """
    customer = Customer.objects.filter(pk=customer_id).first()
    if customer is None or not customer.email:
        return

    send_mail(subject, body, settings.DEFAULT_FROM_EMAIL, [customer.email])
    Activity.objects.create(
        customer=customer,
        kind=Activity.Kind.EMAIL,
        subject=subject,
        body=body,
        created_by_id=user_id,
        completed=True,
    )
