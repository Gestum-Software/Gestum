from django import forms
from .models import Ticket


class TicketForm(forms.ModelForm):

    class Meta:
        model = Ticket
        fields = ['titulo', 'descricao', 'resource', 'status']
        widgets = {
            'titulo': forms.TextInput(attrs={
                'class': 'campo-titulo',
                'placeholder': 'Titulo do chamado',
            }),

            'descricao': forms.Textarea(attrs={
                'class': 'campo-descricao',
                'placeholder': 'Descrição do chamado',
                'maxlength': '1500'}),
            'resource': forms.Select(attrs={
                'class': 'campo-recursos',
            }),
            'status': forms.Select(attrs={
                'class': 'campo-status',
            }),
        }

    def __init__(self, *args, can_change_status=False, **kwargs):
        super().__init__(*args, **kwargs)
        if not can_change_status:
            self.fields.pop('status')
