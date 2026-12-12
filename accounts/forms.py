from .backends import OWNER_EMAIL
from django import forms
from django.contrib.auth import authenticate, password_validation
from django.contrib.auth.forms import PasswordChangeForm, PasswordResetForm, SetPasswordForm
from django.core.cache import cache
from django.core.files.uploadedfile import UploadedFile

from .models import User

INPUT = 'input'
PHONE_PLACEHOLDER = '89XXXXXXXXX или +79XXXXXXXXX'
AVATAR_MAX_BYTES = 2 * 1024 * 1024  # 2 МБ, как 'max:2048' в Laravel


def _date_input():
    return forms.DateInput(attrs={'class': INPUT, 'type': 'date'}, format='%Y-%m-%d')


class RegisterForm(forms.ModelForm):
    password1 = forms.CharField(
        label='Пароль',
        strip=False,
        widget=forms.PasswordInput(attrs={
            'class': INPUT, 'placeholder': 'Минимум 8 символов', 'autocomplete': 'new-password',
        }),
    )
    password2 = forms.CharField(
        label='Повтор пароля',
        strip=False,
        widget=forms.PasswordInput(attrs={
            'class': INPUT, 'placeholder': 'Повторите пароль', 'autocomplete': 'new-password',
        }),
    )

    class Meta:
        model = User
        fields = ['name', 'last_name', 'email', 'phone', 'birth_date', 'license_class']
        widgets = {
            'name': forms.TextInput(attrs={'class': INPUT, 'placeholder': 'Иван'}),
            'last_name': forms.TextInput(attrs={'class': INPUT, 'placeholder': 'Иванов'}),
            'email': forms.EmailInput(attrs={'class': INPUT, 'placeholder': 'name@example.com'}),
            'phone': forms.TextInput(attrs={
                'class': INPUT, 'type': 'tel', 'placeholder': PHONE_PLACEHOLDER,
                'pattern': r'^(89\d{9}|\+79\d{9})$', 'minlength': 11,
            }),
            'birth_date': _date_input(),
            'license_class': forms.Select(attrs={'class': INPUT}),
        }
        error_messages = {
            'email': {'invalid': 'Введите корректный email.'},
        }

    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()
        if email == OWNER_EMAIL:
            raise forms.ValidationError('Этот адрес зарезервирован.')
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError('Эта почта уже зарегистрирована другим пользователем.')
        return email

    def clean(self):
        cleaned = super().clean()
        p1, p2 = cleaned.get('password1'), cleaned.get('password2')
        if p1 and p2 and p1 != p2:
            self.add_error('password2', 'Пароли не совпадают.')
        return cleaned

    def _post_clean(self):
        super()._post_clean()
        # Проверка сложности пароля после того, как заполнен self.instance
        password = self.cleaned_data.get('password2')
        if password and not self.has_error('password2'):
            try:
                password_validation.validate_password(password, self.instance)
            except forms.ValidationError as error:
                self.add_error('password1', error)

    def save(self, commit=True):
        user = super().save(commit=False)
        user.set_password(self.cleaned_data['password1'])
        if commit:
            user.save()  # внутри save() выдаётся номер лицензии
        return user


class LoginForm(forms.Form):
    """Вход по email + паролю с ограничением числа попыток (как LoginRequest в Laravel)."""

    MAX_ATTEMPTS = 5
    LOCK_SECONDS = 60

    email = forms.EmailField(
        label='Email',
        widget=forms.EmailInput(attrs={
            'class': INPUT, 'placeholder': 'name@example.com', 'autocomplete': 'username', 'autofocus': True,
        }),
    )
    password = forms.CharField(
        label='Пароль',
        strip=False,
        widget=forms.PasswordInput(attrs={
            'class': INPUT, 'placeholder': '••••••••', 'autocomplete': 'current-password',
        }),
    )
    remember = forms.BooleanField(label='Запомнить', required=False)

    def __init__(self, request=None, *args, **kwargs):
        self.request = request
        self.user = None
        super().__init__(*args, **kwargs)

    def _throttle_key(self, email):
        ip = self.request.META.get('REMOTE_ADDR', '') if self.request else ''
        return f'login-attempts:{email}|{ip}'

    def clean(self):
        cleaned = super().clean()
        email = (cleaned.get('email') or '').strip().lower()
        password = cleaned.get('password')
        if not email or not password:
            return cleaned

        key = self._throttle_key(email)
        attempts = cache.get(key, 0)
        if attempts >= self.MAX_ATTEMPTS:
            raise forms.ValidationError('Слишком много попыток входа. Повторите через минуту.')

        self.user = authenticate(self.request, email=email, password=password)
        if self.user is None:
            cache.set(key, attempts + 1, self.LOCK_SECONDS)
            raise forms.ValidationError('Неверный email или пароль.')

        cache.delete(key)
        return cleaned


class ProfileForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ['last_name', 'name', 'birth_date', 'email', 'phone', 'license_class', 'avatar']
        widgets = {
            'last_name': forms.TextInput(attrs={'class': INPUT}),
            'name': forms.TextInput(attrs={'class': INPUT}),
            'birth_date': _date_input(),
            'email': forms.EmailInput(attrs={'class': INPUT}),
            'phone': forms.TextInput(attrs={'class': INPUT, 'placeholder': PHONE_PLACEHOLDER}),
            'license_class': forms.Select(attrs={'class': INPUT}),
            'avatar': forms.FileInput(attrs={'class': 'file-hidden', 'id': 'avatarInput', 'accept': 'image/*'}),
        }
        error_messages = {
            'email': {'invalid': 'Введите корректный email.'},
        }

    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()
        old_email = self.instance.email.lower()
        if email != old_email and OWNER_EMAIL in (email, old_email):
            raise forms.ValidationError('Этот адрес нельзя изменить через личный кабинет.')
        taken = User.objects.filter(email__iexact=email).exclude(pk=self.instance.pk).exists()
        if taken:
            raise forms.ValidationError('Эта почта уже используется другим пользователем.')
        return email

    def clean_avatar(self):
        avatar = self.cleaned_data.get('avatar')
        if isinstance(avatar, UploadedFile) and avatar.size > AVATAR_MAX_BYTES:
            raise forms.ValidationError('Аватар должен быть не больше 2 МБ.')
        return avatar


class StyledPasswordResetForm(PasswordResetForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['email'].widget.attrs.update({'class': INPUT, 'placeholder': 'name@example.com'})


class StyledSetPasswordForm(SetPasswordForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['new_password1'].widget.attrs.update({'class': INPUT, 'placeholder': 'Минимум 8 символов'})
        self.fields['new_password2'].widget.attrs.update({'class': INPUT, 'placeholder': 'Повторите пароль'})


class StyledPasswordChangeForm(PasswordChangeForm):
    """Безопасная смена пароля с проверкой старого пароля средствами Django."""

    def __init__(self, user, *args, **kwargs):
        super().__init__(user, *args, **kwargs)
        widgets = {
            'old_password': 'Введите текущий пароль',
            'new_password1': 'Не менее 8 символов',
            'new_password2': 'Повторите новый пароль',
        }
        for name, placeholder in widgets.items():
            self.fields[name].widget.attrs.update({
                'class': INPUT, 'placeholder': placeholder, 'autocomplete':
                'current-password' if name == 'old_password' else 'new-password',
            })
