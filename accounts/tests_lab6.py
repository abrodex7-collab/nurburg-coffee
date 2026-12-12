"""Проверки ЛР №6. Запуск: python manage.py test accounts.tests_lab6"""
import re
from pathlib import Path
from tempfile import TemporaryDirectory

from django.contrib.admin.sites import site
from django.core.cache import cache
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from .forms import StyledPasswordChangeForm
from .models import User


class UserAccountsLab6Tests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.email = 'driver6@example.com'
        cls.password = 'Nordschleife-2026!'
        cls.user = User.objects.create_user(
            email=cls.email, password=cls.password, name='Алексей',
        )

    def setUp(self):
        cache.clear()

    def test_authorization_pages_use_custom_auth_layout(self):
        for name in ('accounts:login_view', 'accounts:register', 'accounts:password_reset'):
            with self.subTest(page=name):
                response = self.client.get(reverse(name))
                self.assertEqual(response.status_code, 200)
                self.assertContains(response, 'auth6-shell')
                self.assertContains(response, 'csrfmiddlewaretoken')

    def test_email_login_and_logout_by_post(self):
        response = self.client.post(reverse('accounts:login_view'), {
            'email': self.email.upper(), 'password': self.password,
        })
        self.assertRedirects(response, reverse('shop:home'))
        self.assertEqual(int(self.client.session['_auth_user_id']), self.user.pk)
        self.assertEqual(self.client.get(reverse('accounts:logout_view')).status_code, 405)
        self.assertRedirects(self.client.post(reverse('accounts:logout_view')), reverse('shop:home'))
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_bad_login_exposes_validation_error(self):
        response = self.client.post(reverse('accounts:login_view'), {
            'email': self.email, 'password': 'incorrect',
        })
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Неверный email или пароль')
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_register_password_mismatch_highlights_field(self):
        response = self.client.post(reverse('accounts:register'), {
            'name': 'Тест', 'email': 'new6@example.com', 'license_class': 'B',
            'password1': 'Secure-Password6', 'password2': 'Different-Password6',
        })
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Пароли не совпадают')
        self.assertContains(response, 'is-invalid')
        self.assertFalse(User.objects.filter(email='new6@example.com').exists())

    def test_profile_and_change_password_require_login(self):
        for name in ('accounts:profile', 'accounts:password_change'):
            with self.subTest(page=name):
                response = self.client.get(reverse(name))
                self.assertEqual(response.status_code, 302)
                self.assertTrue(response.url.startswith(reverse('accounts:login_view')))

    def test_change_password_rejects_wrong_old_password(self):
        self.client.force_login(self.user)
        response = self.client.post(reverse('accounts:password_change'), {
            'old_password': 'Wrong-Password1!',
            'new_password1': 'Updated-Password7!',
            'new_password2': 'Updated-Password7!',
        })
        self.assertEqual(response.status_code, 200)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(self.password))

    def test_change_password_keeps_current_session_valid(self):
        self.client.force_login(self.user)
        response = self.client.post(reverse('accounts:password_change'), {
            'old_password': self.password,
            'new_password1': 'Updated-Password7!',
            'new_password2': 'Updated-Password7!',
        })
        self.assertRedirects(response, reverse('accounts:password_change_done'))
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password('Updated-Password7!'))
        self.assertFalse(self.user.check_password(self.password))
        # Встроенная PasswordChangeView вызывает update_session_auth_hash.
        self.assertEqual(self.client.get(reverse('accounts:profile')).status_code, 200)
        self.assertEqual(int(self.client.session['_auth_user_id']), self.user.pk)

    def test_change_password_csrf_is_required(self):
        protected = Client(enforce_csrf_checks=True)
        protected.force_login(self.user)
        response = protected.post(reverse('accounts:password_change'), {
            'old_password': self.password,
            'new_password1': 'Updated-Password7!',
            'new_password2': 'Updated-Password7!',
        })
        self.assertEqual(response.status_code, 403)

    def test_custom_user_is_in_django_admin(self):
        self.assertIn(User, site._registry)
        self.assertEqual(User.USERNAME_FIELD, 'email')
        self.assertIsNotNone(StyledPasswordChangeForm)

    def test_recovery_link_is_written_to_file_and_changes_password(self):
        with TemporaryDirectory() as out_dir, override_settings(EMAIL_FILE_PATH=out_dir):
            response = self.client.post(reverse('accounts:password_reset'), {
                'email': self.email,
            })
            self.assertRedirects(response, reverse('accounts:password_reset_done'))
            files = [f for f in Path(out_dir).iterdir() if f.is_file()]
            self.assertEqual(len(files), 1)
            message = files[0].read_text(encoding='utf-8')
            found = re.search(r'/reset-password/([^/]+)/([^/\s]+)/', message)
            self.assertIsNotNone(found, 'Письмо должно содержать ссылку с uidb64 и token')
            uidb64, token = found.groups()
            url = reverse('accounts:password_reset_confirm', args=[uidb64, token])
            # Django прячет настоящий токен при показе формы; происходит redirect.
            view = self.client.get(url, follow=True)
            self.assertEqual(view.status_code, 200)
            self.assertContains(view, 'НОВЫЙ ПАРОЛЬ')
            confirm_path = view.request['PATH_INFO']
            result = self.client.post(confirm_path, {
                'new_password1': 'Recovered-Password7!',
                'new_password2': 'Recovered-Password7!',
            })
            self.assertRedirects(result, reverse('accounts:password_reset_complete'))
            self.user.refresh_from_db()
            self.assertTrue(self.user.check_password('Recovered-Password7!'))
            # Повторное использование исходной ссылки не даёт изменить пароль снова.
            repeated = self.client.get(url, follow=True)
            self.assertContains(repeated, 'недействительна')

    def test_nonexistent_email_shows_same_confirmation_but_sends_no_email(self):
        with TemporaryDirectory() as out_dir, override_settings(EMAIL_FILE_PATH=out_dir):
            response = self.client.post(reverse('accounts:password_reset'), {
                'email': 'absent6@example.com',
            })
            self.assertRedirects(response, reverse('accounts:password_reset_done'))
            self.assertFalse(list(Path(out_dir).iterdir()))
