from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models, transaction
from apps.resources.models import Resource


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
            resource = Resource.objects.select_for_update().get(
                pk=self.resource_id,
            )
            self.resource = resource
            self.clean()

            result = super().save(*args, **kwargs)
            update_fields = kwargs.get("update_fields")
            resource_is_being_changed = (
                original_resource_id != self.resource_id
                and (
                    update_fields is None
                    or "resource" in update_fields
                    or "resource_id" in update_fields
                )
            )
            if (
                resource_is_being_changed
                and resource.status == Resource.StatusChoices.DISPONIVEL
            ):
                resource.status = Resource.StatusChoices.INDISPONIVEL
                resource.save(update_fields=["status"])
            return result

    def __str__(self):
        return f"{self.titulo}"
