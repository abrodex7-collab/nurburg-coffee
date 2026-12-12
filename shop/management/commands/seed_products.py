import json
from decimal import Decimal
from pathlib import Path

from django.core.management.base import BaseCommand
from django.db import transaction

from shop.models import Product

DATA_FILE = Path(__file__).resolve().parents[2] / 'data' / 'products.json'


class Command(BaseCommand):
    """Аналог `php artisan db:seed` (ProductSeeder): заполняет меню Nürburg Coffee."""

    help = 'Заполняет таблицу меню позициями из shop/data/products.json (повторный запуск обновляет их).'

    @transaction.atomic
    def handle(self, *args, **options):
        items = json.loads(DATA_FILE.read_text(encoding='utf-8'))
        created_count = 0

        for item in items:
            data = dict(item)
            slug = data.pop('slug')
            data['price'] = Decimal(str(data['price']))
            _, created = Product.objects.update_or_create(slug=slug, defaults=data)
            created_count += int(created)

        if options['verbosity']:
            self.stdout.write(self.style.SUCCESS(
                f'Меню заполнено: {len(items)} позиций (новых: {created_count}, обновлено: {len(items) - created_count}).'
            ))
