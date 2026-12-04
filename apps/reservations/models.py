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
                and self.resource.status != Resource.StatusChoices.DISPONIVEL
            ):
                raise ValidationError({
                    "resource": "O recurso não está disponível para reserva.",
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
            resource_is_being_changed = (
                original_resource_id != self.resource_id
                and (
                    update_fields is None
                    or "resource" in update_fields
                    or "resource_id" in update_fields
                )
            )

            if resource_is_being_changed:
                resource = Resource.objects.select_for_update().get(
                    pk=self.resource_id,
                )
                if resource.status != Resource.StatusChoices.DISPONIVEL:
                    raise ValidationError({
                        "resource": "O recurso não está disponível para reserva.",
                    })

                result = super().save(*args, **kwargs)
                resource.status = Resource.StatusChoices.INDISPONIVEL
                resource.save(update_fields=["status"])
                return result

            return super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.titulo}"
