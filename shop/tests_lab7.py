"""Интеграционные проверки ЛР7 (запуск после установки Django и миграций)."""
from django.test import TestCase, override_settings
from django.urls import reverse


@override_settings(ALLOWED_HOSTS=['testserver', '127.0.0.1', '192.168.1.106'])
class LanAndResponsivePagesTests(TestCase):
    def test_home_accessible_with_lan_host(self):
        response = self.client.get(reverse('shop:home'), HTTP_HOST='192.168.1.106')
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'width=device-width')
        self.assertContains(response, 'Nürburg Coffee')

    def test_menu_has_responsive_table_wrappers(self):
        response = self.client.get(reverse('shop:menu'), HTTP_HOST='192.168.1.106')
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'menu-table-scroll', count=2)

    def test_an_unlisted_host_is_rejected(self):
        response = self.client.get(reverse('shop:home'), HTTP_HOST='unknown.example')
        self.assertEqual(response.status_code, 400)
