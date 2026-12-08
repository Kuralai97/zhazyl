import re

from django import forms

from .i18n import tr

PHONE = re.compile(r'^\+7\d{10}$')


class BookingForm(forms.Form):
    start = forms.DateTimeField(widget=forms.HiddenInput, error_messages={'required': 'Уақытты таңдаңыз.'})
    client_name = forms.CharField(label='Атыңыз', max_length=100,
                                  error_messages={'required': 'Атыңызды жазыңыз.'})
    client_phone = forms.CharField(label='Телефон (+7XXXXXXXXXX)', max_length=12,
                                   error_messages={'required': 'Телефон нөміріңізді жазыңыз.'})
    consent = forms.BooleanField(label='Атым мен телефонымның жазылу үшін өңделуіне келісемін',
                                 error_messages={'required': 'Жазылу үшін келісім қажет.'})

    def __init__(self, *args, lang='kk', **kwargs):
        super().__init__(*args, **kwargs)
        self.lang = lang
        for f in self.fields.values():
            f.label = tr(f.label, lang) if f.label else f.label
            f.error_messages = {k: tr(v, lang) for k, v in f.error_messages.items()}

    def clean_client_phone(self):
        phone = self.cleaned_data['client_phone'].replace(' ', '')
        if not PHONE.match(phone):
            raise forms.ValidationError(tr('Телефон +7XXXXXXXXXX түрінде болуы керек, мысалы +77011234567.', self.lang))
        return phone


class MoveForm(forms.Form):
    """Жазылуды басқа уақытқа ауыстыру."""
    start = forms.DateTimeField(error_messages={'required': 'Жаңа уақытты таңдаңыз.',
                                                'invalid': 'Жаңа уақытты таңдаңыз.'})

    def __init__(self, *args, lang='kk', **kwargs):
        super().__init__(*args, **kwargs)
        f = self.fields['start']
        f.error_messages = {k: tr(v, lang) for k, v in f.error_messages.items()}
