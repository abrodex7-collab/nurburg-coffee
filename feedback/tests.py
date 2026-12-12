"""Проверки задач 4.7–4.9: Form, POST, CSRF, валидация и redirect."""
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from unittest.mock import patch


class FeedbackTests(TestCase):
    def test_visitor_form_is_retired(self):
        self.assertEqual(self.client.get('/feedback/visitor/').status_code, 404)

    @override_settings(DEBUG=True)
    def test_feedback_page_and_submission(self):
        self.assertContains(self.client.get(reverse('shop:contacts')), 'Ваше имя')
        data = {'name': 'Мария', 'email': 'maria@example.com', 'message': 'Очень вкусный кофе!'}
        with patch('builtins.print') as printer:
            response = self.client.post(reverse('feedback:send_feedback'), data)
        self.assertRedirects(response, reverse('shop:home'))
        # При DEBUG=True вывод в консоль подтверждает выполнение пункта 4.9.
        self.assertTrue(printer.called)

    def test_feedback_invalid_email_or_message(self):
        response = self.client.post(reverse('feedback:send_feedback'), {
            'name': 'Мария', 'email': 'не-email', 'message': 'мало',
        })
        self.assertEqual(response.status_code, 400)
        self.assertIn('email', response.context['feedback_form'].errors)
        self.assertIn('message', response.context['feedback_form'].errors)

    def test_feedback_get_does_not_submit(self):
        self.assertEqual(self.client.get(reverse('feedback:send_feedback')).status_code, 405)

    def test_feedback_requires_csrf_token(self):
        client = Client(enforce_csrf_checks=True)
        response = client.post(reverse('feedback:send_feedback'), {
            'name': 'Мария', 'email': 'maria@example.com', 'message': 'Очень вкусный кофе!',
        })
        self.assertEqual(response.status_code, 403)
