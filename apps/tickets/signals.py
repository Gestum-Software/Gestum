from django.db.models.signals import post_delete, post_save, pre_save
from django.dispatch import receiver

from apps.resources.models import Resource
from .models import Ticket


def _sync_resource_status(resource_ids):
    for resource_id in set(filter(None, resource_ids)):
        has_open_ticket = Ticket.objects.filter(
            resource_id=resource_id,
            status=Ticket.StatusChoices.ABERTO,
        ).exists()
        status = (
            Resource.StatusChoices.EM_MANUTENCAO
            if has_open_ticket
            else Resource.StatusChoices.DISPONIVEL
        )
        Resource.objects.filter(pk=resource_id).update(status=status)


@receiver(pre_save, sender=Ticket)
def remember_previous_resource(sender, instance, **kwargs):
    instance._previous_resource_id = None
    if instance.pk:
        instance._previous_resource_id = sender.objects.filter(
            pk=instance.pk,
        ).values_list('resource_id', flat=True).first()


@receiver(post_save, sender=Ticket)
def sync_resource_after_save(sender, instance, **kwargs):
    _sync_resource_status(
        (instance.resource_id, instance._previous_resource_id),
    )


@receiver(post_delete, sender=Ticket)
def sync_resource_after_delete(sender, instance, **kwargs):
    _sync_resource_status((instance.resource_id,))