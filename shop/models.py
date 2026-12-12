from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.urls import reverse

DEFAULT_IMAGE = 'espresso.jpg'
DEFAULT_PAIRING = 'Спросите рекомендацию у бариста — подберём траекторию вкуса под ваш темп.'
DEFAULT_STORY = [
    'Эта позиция — часть фирменной карты вкусов Nürburg Coffee. Мы связываем напитки и десерты '
    'с характером Nordschleife: ровным темпом, точной линией и хорошим финалом.',
    'Если хотите больше деталей — уточните у бариста: мы расскажем легенду, подберём подачу '
    'и посоветуем пару из меню.',
]


class Product(models.Model):
    """Позиция меню: кофе = «поворот» Nordschleife, десерт = «прямая»."""

    COFFEE = 'coffee'
    DESSERT = 'dessert'
    TYPE_CHOICES = [(COFFEE, 'Кофе'), (DESSERT, 'Десерт')]

    name = models.CharField('название', max_length=255)
    slug = models.SlugField('slug (адрес страницы)', max_length=255, unique=True)
    description = models.TextField('описание')
    price = models.DecimalField('цена, ₽', max_digits=8, decimal_places=2)
    type = models.CharField('тип', max_length=10, choices=TYPE_CHOICES)
    intensity = models.PositiveSmallIntegerField(
        'интенсивность (1–10)', null=True, blank=True,
        validators=[MinValueValidator(1), MaxValueValidator(10)],
    )
    image = models.CharField(
        'картинка', max_length=255, blank=True,
        help_text='Имя файла из static_dev/assets/img, например espresso.jpg',
    )
    is_active = models.BooleanField('в продаже', default=True)
    ingredients = models.JSONField('ингредиенты', default=list, blank=True)
    allergens = models.JSONField('аллергены', default=list, blank=True)
    story_title = models.CharField('заголовок легенды', max_length=255, blank=True)
    story = models.JSONField('легенда (список абзацев)', default=list, blank=True)
    pairing = models.TextField('совет PIT STOP', blank=True)
    created_at = models.DateTimeField('создано', auto_now_add=True)
    updated_at = models.DateTimeField('изменено', auto_now=True)

    class Meta:
        ordering = ['id']
        verbose_name = 'позиция меню'
        verbose_name_plural = 'меню'

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse('shop:product_detail', kwargs={'slug': self.slug})

    # --- значения для шаблонов (фолбеки из product.blade.php) ---------------

    @property
    def is_coffee(self):
        return self.type == self.COFFEE

    @property
    def tag(self):
        return 'Поворот' if self.is_coffee else 'Прямая'

    @property
    def story_heading(self):
        return self.story_title or ('Легенда сектора' if self.is_coffee else 'Легенда участка')

    @property
    def image_file(self):
        return self.image or DEFAULT_IMAGE

    @property
    def ingredients_list(self):
        if isinstance(self.ingredients, list) and self.ingredients:
            return self.ingredients
        return ['Кофейные зёрна', 'Вода'] if self.is_coffee else ['Состав уточняется на месте']

    @property
    def allergens_list(self):
        return self.allergens if isinstance(self.allergens, list) else []

    @property
    def story_paragraphs(self):
        if isinstance(self.story, list) and self.story:
            return self.story
        return DEFAULT_STORY

    @property
    def pairing_text(self):
        return self.pairing or DEFAULT_PAIRING


class Order(models.Model):
    STATUS_CHOICES = [
        ('new', 'Новый'),
        ('paid', 'Оплачен'),
        ('completed', 'Выполнен'),
        ('cancelled', 'Отменён'),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name='orders', verbose_name='пользователь',
    )
    total = models.DecimalField('сумма, ₽', max_digits=8, decimal_places=2)
    status = models.CharField('статус', max_length=20, choices=STATUS_CHOICES, default='new')
    created_at = models.DateTimeField('создан', auto_now_add=True)
    updated_at = models.DateTimeField('изменён', auto_now=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'заказ'
        verbose_name_plural = 'заказы'

    def __str__(self):
        return f'Заказ №{self.pk}'


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='items', verbose_name='заказ')
    product = models.ForeignKey(
        Product, on_delete=models.PROTECT, related_name='order_items', verbose_name='позиция',
    )
    quantity = models.PositiveIntegerField('количество')
    price = models.DecimalField('цена за шт., ₽', max_digits=8, decimal_places=2)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'позиция заказа'
        verbose_name_plural = 'позиции заказа'

    def __str__(self):
        return f'{self.product} ×{self.quantity}'

    @property
    def subtotal(self):
        return self.price * self.quantity


class Review(models.Model):
    TOPICS = ['Кофе', 'Десерты', 'Сервис', 'Атмосфера']

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name='reviews', verbose_name='автор',
    )
    topic = models.CharField('тема', max_length=255)
    text = models.TextField('текст')
    rating = models.PositiveSmallIntegerField('оценка', null=True, blank=True)
    is_approved = models.BooleanField('опубликован', default=False)
    created_at = models.DateTimeField('создан', auto_now_add=True)
    updated_at = models.DateTimeField('изменён', auto_now=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'отзыв'
        verbose_name_plural = 'отзывы'

    def __str__(self):
        return f'{self.topic}: {self.text[:40]}'
