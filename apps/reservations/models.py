from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models, transaction
from apps.resources.models import Resource


def _sync_resource_status(resource_id):
    with transaction.atomic():
        resource = Resource.objects.select_for_update().filter(
            pk=resource_id,
        ).first()
        if resource is None:
            return
        if resource.status == Resource.StatusChoices.EM_MANUTENCAO:
            return

        has_reservations = Reservation.objects.filter(
            resource_id=resource_id,
        ).exists()
        status = (
            Resource.StatusChoices.INDISPONIVEL
            if has_reservations
            else Resource.StatusChoices.DISPONIVEL
        )
        if resource.status != status:
            resource.status = status
            resource.save(update_fields=["status"])


class Reservation(models.Model):

    titulo = models.CharField(max_length=50)
    observacoes = models.TextField(max_length=1500, blank=False, null=False)
    inicio = models.DateTimeField()
    fim = models.DateTimeField()
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='reservations'
    )
    resource = models.ForeignKey(
        Resource,
        on_delete=models.CASCADE,
    )

    def clean(self):
        super().clean()
        if self.inicio and self.fim and self.inicio >= self.fim:
            raise ValidationError(
                "A data de término deve ser posterior à data de início."
            )
        if self.resource_id:
            original_resource_id = None
            if self.pk:
                original_resource_id = (
                    type(self).objects.filter(pk=self.pk)
                    .values_list("resource_id", flat=True)
                    .first()
                )
            if (
                original_resource_id != self.resource_id
                and self.resource.status == Resource.StatusChoices.EM_MANUTENCAO
            ):
                raise ValidationError({
                    "resource": "O recurso não está disponível para reserva.",
                })
            if self.inicio and self.fim:
                conflicting_reservations = type(self).objects.filter(
                    resource_id=self.resource_id,
                    inicio__lt=self.fim,
                    fim__gt=self.inicio,
                )
                if self.pk:
                    conflicting_reservations = conflicting_reservations.exclude(
                        pk=self.pk,
                    )
                if conflicting_reservations.exists():
                    raise ValidationError({
                        "resource": "O recurso já está reservado neste período.",
                    })

    def save(self, *args, **kwargs):
        with transaction.atomic():
            original_resource_id = None
            if self.pk:
                original_resource_id = (
                    type(self).objects.filter(pk=self.pk)
                    .values_list("resource_id", flat=True)
                    .first()
                )
            update_fields = kwargs.get("update_fields")
            resource_is_in_update = (
                update_fields is None
                or "resource" in update_fields
                or "resource_id" in update_fields
            )
            resource_id_to_save = (
                self.resource_id
                if resource_is_in_update
                else original_resource_id
            )
            resource = Resource.objects.select_for_update().get(
                pk=resource_id_to_save,
            )
            self.resource = resource
            self.clean()

            result = super().save(*args, **kwargs)
            resource_is_being_changed = (
                original_resource_id != self.resource_id
                and resource_is_in_update
            )
            resource_ids = {self.resource_id}
            if resource_is_being_changed and original_resource_id:
                resource_ids.add(original_resource_id)
            for resource_id in resource_ids:
                _sync_resource_status(resource_id)
            return result

    def __str__(self):
        return f"{self.titulo}"
