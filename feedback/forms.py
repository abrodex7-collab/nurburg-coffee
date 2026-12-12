"""Формы ЛР №5: обычный Form и проверка введённых данных."""
from django import forms


class FeedbackForm(forms.Form):
    """Задание 4.9: пользователь, email и сообщение."""

    name = forms.CharField(label='Ваше имя', max_length=100, strip=True,
                           widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Ваше имя'}))
    email = forms.EmailField(label='Email', max_length=254,
                             widget=forms.EmailInput(attrs={'class': 'form-control', 'placeholder': 'name@example.com'}))
    message = forms.CharField(label='Сообщение', min_length=10, max_length=2000, strip=True,
                              widget=forms.Textarea(attrs={'class': 'form-control', 'rows': 5, 'placeholder': 'Расскажите о своём визите'}))

    def clean_message(self):
        value = self.cleaned_data['message'].strip()
        if not value:
            raise forms.ValidationError('Сообщение не может состоять из пробелов.')
        return value
