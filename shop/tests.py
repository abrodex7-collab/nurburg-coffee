"""
Тесты проекта. Запуск: python manage.py test
Проверяют основные сценарии сайта: страницы, регистрацию с лицензией,
вход, JSON-оформление заказа, API карточки товара, отзывы с капчей.
"""
import json
from decimal import Decimal

from django.core.cache import cache
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from accounts.models import User
from shop import captcha
from shop.models import Order, Product, Review


class BaseTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command('seed_products', verbosity=0)
        cls.password = 'Nordschleife-1927'
        cls.user = User.objects.create_user(email='pilot@example.com', password=cls.password, name='Иван')

    def setUp(self):
        cache.clear()  # счётчики попыток входа хранятся в кэше

    def login(self):
        self.client.force_login(self.user)


class SeedAndModelTests(BaseTestCase):
    def test_seed_is_idempotent(self):
        self.assertEqual(Product.objects.count(), 7)
        call_command('seed_products', verbosity=0)
        self.assertEqual(Product.objects.count(), 7)

    def test_product_helpers(self):
        coffee = Product.objects.get(slug='bergwerk')
        dessert = Product.objects.get(slug='tiergarten')
        self.assertEqual(coffee.tag, 'Поворот')
        self.assertEqual(dessert.tag, 'Прямая')
        self.assertEqual(coffee.price, Decimal('450'))
        self.assertTrue(coffee.story_paragraphs)

    def test_user_gets_license_automatically(self):
        self.assertRegex(self.user.license_number, r'^NRB-\d{4}-\d{6}$')
        self.assertIsNotNone(self.user.license_expires_at)
        self.assertEqual(self.user.license_class, 'B')


class PageTests(BaseTestCase):
    def test_public_pages(self):
        for name in ('shop:home', 'shop:menu', 'shop:legend', 'shop:reviews', 'accounts:login_view', 'accounts:register', 'accounts:password_reset'):
            with self.subTest(page=name):
                self.assertEqual(self.client.get(reverse(name)).status_code, 200)

    def test_product_page(self):
        response = self.client.get(reverse('shop:product_detail', kwargs={'slug': 'karussell'}))
        self.assertContains(response, 'Karussell')
        self.assertEqual(self.client.get(reverse('shop:product_detail', kwargs={'slug': 'nope'})).status_code, 404)

    def test_menu_lists_coffee_and_desserts(self):
        response = self.client.get(reverse('shop:menu'))
        self.assertEqual(len(response.context['coffees']), 4)
        self.assertEqual(len(response.context['desserts']), 3)
        self.assertContains(response, 'data-price="450.00"')  # без локализации «450,00»

    def test_profile_requires_login(self):
        response = self.client.get(reverse('accounts:profile'))
        self.assertRedirects(response, f"{reverse('accounts:login_view')}?next={reverse('accounts:profile')}")
        self.login()
        self.assertContains(self.client.get(reverse('accounts:profile')), self.user.license_number)


class ProductApiTests(BaseTestCase):
    def test_api_returns_details(self):
        data = self.client.get(reverse('shop:product_api', kwargs={'slug': 'flugplatz'})).json()
        self.assertTrue(data['ok'])
        self.assertEqual(data['tag'], 'Поворот')
        self.assertIn('молоко', data['allergens'])
        self.assertEqual(data['product_url'], reverse('shop:product_detail', kwargs={'slug': 'flugplatz'}))

    def test_api_unknown_slug(self):
        response = self.client.get(reverse('shop:product_api', kwargs={'slug': 'unknown'}))
        self.assertEqual(response.status_code, 404)
        self.assertFalse(response.json()['ok'])


class AuthTests(BaseTestCase):
    def test_register_logs_in_and_issues_license(self):
        response = self.client.post(reverse('accounts:register'), {
            'name': 'Мария', 'last_name': 'Петрова', 'email': 'Maria@Example.com',
            'phone': '89123456789', 'birth_date': '2003-04-05', 'license_class': 'A',
            'password1': 'Karussell-2026', 'password2': 'Karussell-2026',
        })
        self.assertRedirects(response, reverse('shop:home'))
        user = User.objects.get(email='maria@example.com')
        self.assertEqual(user.license_class, 'A')
        self.assertTrue(user.license_number.startswith('NRB-'))
        self.assertEqual(int(self.client.session['_auth_user_id']), user.pk)

    def test_register_rejects_bad_phone_and_duplicate_email(self):
        response = self.client.post(reverse('accounts:register'), {
            'name': 'Пётр', 'email': 'pilot@example.com', 'phone': '12345',
            'license_class': 'B', 'password1': 'Karussell-2026', 'password2': 'Karussell-2026',
        })
        self.assertEqual(response.status_code, 200)
        form = response.context['form']
        self.assertIn('email', form.errors)
        self.assertIn('phone', form.errors)

    def test_login_and_logout(self):
        response = self.client.post(reverse('accounts:login_view'), {'email': 'PILOT@example.com', 'password': self.password})
        self.assertRedirects(response, reverse('shop:home'))
        response = self.client.post(reverse('accounts:logout_view'))
        self.assertRedirects(response, reverse('shop:home'))
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_login_throttling(self):
        for _ in range(5):
            self.client.post(reverse('accounts:login_view'), {'email': 'pilot@example.com', 'password': 'wrong'})
        response = self.client.post(reverse('accounts:login_view'), {'email': 'pilot@example.com', 'password': self.password})
        self.assertContains(response, 'Слишком много попыток')

    def test_profile_update(self):
        self.login()
        response = self.client.post(reverse('accounts:profile'), {
            'name': 'Иван', 'last_name': 'Иванов', 'email': 'pilot@example.com',
            'phone': '+79123456789', 'birth_date': '2002-01-02', 'license_class': 'S',
        })
        self.assertRedirects(response, reverse('accounts:profile'))
        self.user.refresh_from_db()
        self.assertEqual(self.user.license_class, 'S')
        self.assertEqual(self.user.last_name, 'Иванов')


class OrderTests(BaseTestCase):
    url_name = 'shop:order_place_local'

    def post_json(self, payload):
        return self.client.post(reverse(self.url_name), data=json.dumps(payload), content_type='application/json')

    def test_guest_gets_401(self):
        response = self.post_json({'items': [{'product_id': 1, 'quantity': 1}]})
        self.assertEqual(response.status_code, 401)

    def test_order_uses_prices_from_database(self):
        self.login()
        espresso = Product.objects.get(slug='bergwerk')    # 450
        eclair = Product.objects.get(slug='dottinger')      # 220
        response = self.post_json({'items': [
            {'product_id': espresso.pk, 'quantity': 2, 'price': 1},  # цена клиента игнорируется
            {'product_id': eclair.pk, 'quantity': 1},
        ]})
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data['ok'])
        order = Order.objects.get(pk=data['order_id'])
        self.assertEqual(order.total, Decimal('1120'))
        self.assertEqual(order.items.count(), 2)
        self.assertEqual(order.user, self.user)

    def test_invalid_payloads(self):
        self.login()
        for payload in ({}, {'items': []}, {'items': [{'product_id': 999999, 'quantity': 1}]},
                        {'items': [{'product_id': 1, 'quantity': 0}]}, {'items': ['x']}):
            with self.subTest(payload=payload):
                self.assertEqual(self.post_json(payload).status_code, 422)
        self.assertEqual(Order.objects.count(), 0)

    def test_session_cart_checkout(self):
        self.login()
        product = Product.objects.get(slug='karussell')
        self.client.post(reverse('shop:cart_add'), {'product_id': product.pk})
        self.client.post(reverse('shop:cart_add'), {'product_id': product.pk})
        self.assertContains(self.client.get(reverse('shop:checkout')), '760')
        response = self.client.post(reverse('shop:order_place'))
        self.assertRedirects(response, reverse('accounts:profile'))
        self.assertEqual(Order.objects.get().total, Decimal('760'))


class ReviewTests(BaseTestCase):
    def test_guest_cannot_post(self):
        response = self.client.post(reverse('shop:reviews'), {'topic': 'Кофе', 'text': 'Отлично', 'captcha': 'X'})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(Review.objects.count(), 0)

    def test_wrong_captcha(self):
        self.login()
        self.client.get(reverse('shop:reviews'))
        response = self.client.post(reverse('shop:reviews'), {'topic': 'Кофе', 'text': 'Отлично', 'captcha': 'WRONG1'})
        self.assertContains(response, 'Неверный код защиты')
        self.assertEqual(Review.objects.count(), 0)

    def test_review_with_captcha_and_links_removed(self):
        self.login()
        self.client.get(reverse('shop:reviews'))
        code = self.client.session[captcha.SESSION_KEY]
        response = self.client.post(reverse('shop:reviews'), {
            'topic': 'Сервис', 'text': 'Быстро и вкусно https://spam.example.com', 'captcha': code.lower(),
        })
        self.assertRedirects(response, reverse('shop:reviews'))
        review = Review.objects.get()
        self.assertEqual(review.text, 'Быстро и вкусно')
        self.assertTrue(review.is_approved)

    def test_captcha_endpoint(self):
        data = self.client.get(reverse('shop:reviews_captcha')).json()
        self.assertTrue(data['ok'])
        self.assertTrue(data['svg'].startswith('<svg'))


class Lab3TemplateTests(TestCase):
    """ЛР №3: единый базовый макет, наследование, include и новые страницы."""

    def test_public_pages_inherit_base_and_use_common_parts(self):
        for name in ('shop:home', 'shop:menu', 'shop:about', 'shop:contacts', 'shop:legend'):
            with self.subTest(page=name):
                response = self.client.get(reverse(name))
                self.assertEqual(response.status_code, 200)
                self.assertTemplateUsed(response, 'base.html')
                self.assertTemplateUsed(response, 'layouts/app.html')
                self.assertTemplateUsed(response, 'includes/header.html')
                self.assertTemplateUsed(response, 'includes/footer.html')
                self.assertContains(response, 'NÜRBURG')
                self.assertContains(response, '© NÜRBURG COFFEE 2026', count=1)

    def test_auth_page_uses_the_same_header_footer(self):
        response = self.client.get(reverse('accounts:login_view'))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'base.html')
        self.assertTemplateUsed(response, 'layouts/auth.html')
        self.assertTemplateUsed(response, 'includes/footer.html')

    def test_contacts_page_links_to_reviews(self):
        response = self.client.get(reverse('shop:contacts'))
        self.assertContains(response, '08:00–22:00')
        self.assertContains(response, reverse('shop:reviews'))

class Lab4TemplateTests(BaseTestCase):
    """Проверки ЛР4: контекст, цикл, namespace и локальная статика."""

    def test_menu_keeps_product_tables_without_duplicate_list(self):
        response = self.client.get(reverse('shop:menu'))
        self.assertContains(response, 'Кофе · Повороты')
        self.assertContains(response, 'Karussell')
        self.assertNotContains(response, 'Все позиции нашего меню')

    def test_routes_are_namespaced(self):
        self.assertEqual(reverse('shop:menu'), '/menu/')
        self.assertEqual(reverse('shop:product_detail', kwargs={'slug': 'karussell'}),
                         '/product/karussell/')
        self.assertEqual(reverse('accounts:login_view'), '/login/')
        self.assertEqual(reverse('accounts:register'), '/register/')

    def test_static_assets_and_logo_in_pages(self):
        from django.contrib.staticfiles import finders
        from django.conf import settings
        self.assertTrue((settings.BASE_DIR / 'static_dev').is_dir())
        for path in ('css/bootstrap.min.css', 'css/style.css', 'assets/img/logo.png',
                     'assets/img/favicon-32x32.png', 'assets/img/apple-touch-icon.png'):
            with self.subTest(path=path):
                self.assertIsNotNone(finders.find(path))
        html = self.client.get(reverse('shop:home')).content.decode('utf-8')
        self.assertIn('/static/css/bootstrap.min.css', html)
        self.assertIn('/static/assets/img/favicon-32x32.png', html)
        self.assertIn('height="50" alt=""', html)
