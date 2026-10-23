from django.db import transaction
from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver

from .cache import bump_version
from .models import Activity, Attachment, Customer, Order, Product
from .realtime import publish_order_change


@receiver([post_save, post_delete], sender=Customer)
@receiver([post_save, post_delete], sender=Product)
@receiver([post_save, post_delete], sender=Order)
@receiver([post_save, post_delete], sender=Activity)
@receiver([post_save, post_delete], sender=Attachment)
def invalidate_summary_cache(sender, instance, **kwargs):
    bump_version(instance.organization_id)


@receiver(post_delete, sender=Attachment)
def delete_attachment_file(sender, instance, **kwargs):
    # Also runs when a customer's deletion cascades to its attachments. Wait for the
    # commit so a rolled-back delete never loses the file.
    file = instance.file
    transaction.on_commit(lambda: file.delete(save=False))


@receiver(post_save, sender=Order)
def broadcast_order_saved(sender, instance, **kwargs):
    # Wait for the transaction to commit so nobody hears about a rolled-back change.
    transaction.on_commit(lambda: publish_order_change(instance))


@receiver(post_delete, sender=Order)
def broadcast_order_deleted(sender, instance, **kwargs):
    transaction.on_commit(lambda: publish_order_change(instance, deleted=True))
