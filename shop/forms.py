import re

from django import forms

from . import captcha
from .models import OrderItem, Review

# Та же регулярка, что и в ReviewController::store — вырезает ссылки из отзыва
LINK_RE = re.compile(
    r'https?://\S+|www\.\S+|\b[\w-]+\.(?:ru|com|net|org|io|me|info|biz|dev)\S*',
    re.IGNORECASE,
)


def strip_links(text):
    return LINK_RE.sub('', text or '').strip()


class ReviewForm(forms.Form):
    topic = forms.ChoiceField(
        label='Тема',
        choices=[(t, t) for t in Review.TOPICS],
        widget=forms.Select(attrs={'class': 'input'}),
    )
    text = forms.CharField(
        label='Отзыв',
        widget=forms.Textarea(attrs={
            'class': 'textarea', 'id': 'rText', 'rows': 4,
            'placeholder': 'Напишите отзыв без ссылок',
        }),
    )
    captcha = forms.CharField(
        label='Код',
        error_messages={'required': 'Введите код с картинки.'},
    )

    def __init__(self, *args, session=None, **kwargs):
        self.session = session if session is not None else {}
        super().__init__(*args, **kwargs)

    def clean_text(self):
        cleaned = strip_links(self.cleaned_data['text'])
        if not cleaned:
            raise forms.ValidationError('Отзыв не может состоять только из ссылок.')
        return cleaned

    def clean_captcha(self):
        value = self.cleaned_data['captcha']
        if not captcha.check(self.session, value):
            raise forms.ValidationError('Неверный код защиты. Попробуйте ещё раз.')
        return value


class ProductOrderForm(forms.ModelForm):
    """ModelForm позиции заказа: поле количества, остальные значения назначает сервер."""

    quantity = forms.IntegerField(
        label='Количество порций', min_value=1, max_value=99, initial=1,
        widget=forms.NumberInput(attrs={'class': 'form-control', 'min': 1, 'max': 99}),
    )

    class Meta:
        model = OrderItem
        fields = ('quantity',)
