"""ЛР №5, п. 4.10: заказ товара на его странице через ModelForm."""
from decimal import Decimal

from django.test import Client, TestCase
from django.urls import reverse

from accounts.models import User
from shop.models import Order, OrderItem, Product


class ProductOrderFormTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(email='order5@example.com', password='Strong-Test-2026', name='Пилот')
        cls.product = Product.objects.create(
            name='Karussell', slug='karussell-lab5', description='Капучино',
            price=Decimal('380.00'), type=Product.COFFEE, is_active=True,
        )

    def url(self):
        return reverse('shop:product_detail', kwargs={'slug': self.product.slug})

    def test_page_contains_csrf_and_order_form(self):
        response = self.client.get(self.url())
        self.assertContains(response, 'Быстрый заказ позиции')
        self.assertContains(response, 'csrfmiddlewaretoken')
        self.assertContains(response, 'name="quantity"')

    def test_valid_post_creates_order_and_item(self):
        self.client.force_login(self.user)
        response = self.client.post(self.url(), {'quantity': 3, 'price': '1'})
        self.assertRedirects(response, reverse('accounts:profile'))
        order = Order.objects.get()
        item = OrderItem.objects.get()
        self.assertEqual(order.user, self.user)
        self.assertEqual(order.total, Decimal('1140.00'))
        self.assertEqual(item.quantity, 3)
        self.assertEqual(item.product, self.product)
        self.assertEqual(item.price, Decimal('380.00'))  # Цена только из БД.

    def test_bad_quantity_does_not_write_db(self):
        self.client.force_login(self.user)
        for quantity in ('0', '100', 'abc'):
            with self.subTest(quantity=quantity):
                response = self.client.post(self.url(), {'quantity': quantity})
                self.assertEqual(response.status_code, 200)
                self.assertIn('quantity', response.context['order_form'].errors)
        self.assertFalse(Order.objects.exists())
        self.assertFalse(OrderItem.objects.exists())

    def test_anonymous_user_redirected_to_login(self):
        response = self.client.post(self.url(), {'quantity': 1})
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.url.startswith(reverse('accounts:login_view')))
        self.assertFalse(Order.objects.exists())

    def test_post_without_csrf_is_rejected(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.user)
        self.assertEqual(client.post(self.url(), {'quantity': 1}).status_code, 403)
        self.assertFalse(Order.objects.exists())

    def test_inactive_product_cannot_be_ordered(self):
        self.client.force_login(self.user)
        self.product.is_active = False
        self.product.save(update_fields=['is_active'])
        response = self.client.post(self.url(), {'quantity': 1})
        self.assertEqual(response.status_code, 404)
        self.assertFalse(Order.objects.exists())
