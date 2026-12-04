from django.db.models.signals import post_delete
from django.dispatch import receiver

from .models import Reservation, _sync_resource_status


@receiver(post_delete, sender=Reservation)
def sync_resource_after_reservation_delete(sender, instance, **kwargs):
    _sync_resource_status(instance.resource_id)
