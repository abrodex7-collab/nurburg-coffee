import json
from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import redirect_to_login
from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_GET, require_POST, require_http_methods

from . import captcha
from .forms import ProductOrderForm, ReviewForm
from feedback.forms import FeedbackForm
from .models import Order, OrderItem, Product, Review

CART_SESSION_KEY = 'cart'
JSON_PARAMS = {'ensure_ascii': False}


def _to_int(value):
    """Строгое приведение к int: принимает только целые числа и строки из цифр."""
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, str) and value.strip().isdigit():
        return int(value.strip())
    return None


def _redirect_back(request, fallback='shop:menu'):
    """Аналог redirect()->back() из Laravel."""
    referer = request.META.get('HTTP_REFERER')
    if referer and url_has_allowed_host_and_scheme(referer, allowed_hosts={request.get_host()}):
        return redirect(referer)
    return redirect(fallback)


# --- Страницы ----------------------------------------------------------------

def home(request):
    featured = Product.objects.filter(is_active=True).order_by('?')[:3]
    return render(request, 'home.html', {'featured': featured})


def menu(request):
    active = Product.objects.filter(is_active=True)
    context = {
        'coffees': active.filter(type=Product.COFFEE),
        'desserts': active.filter(type=Product.DESSERT),
    }
    return render(request, 'menu.html', context)


@require_http_methods(['GET', 'POST'])
def product_detail(request, slug):
    """Страница товара и ModelForm для заказа одной позиции (ЛР5, п. 4.10)."""
    product = get_object_or_404(Product, slug=slug)
    if request.method == 'POST':
        if not product.is_active:
            return render(request, 'product.html', {'product': product, 'order_form': ProductOrderForm()}, status=404)
        if not request.user.is_authenticated:
            return redirect_to_login(request.get_full_path())
        form = ProductOrderForm(request.POST)
        if form.is_valid():
            quantity = form.cleaned_data['quantity']
            # Цена берётся из БД, а не из пользовательской формы.
            with transaction.atomic():
                order = Order.objects.create(
                    user=request.user,
                    total=product.price * quantity,
                    status='new',
                )
                order_item = form.save(commit=False)
                order_item.order = order
                order_item.product = product
                order_item.price = product.price
                order_item.save()
            messages.success(request, f'Заказ №{order.pk} оформлен. Он доступен в личном кабинете.')
            return redirect('accounts:profile')
    else:
        form = ProductOrderForm()
    return render(request, 'product.html', {'product': product, 'order_form': form})


def legend(request):
    return render(request, 'legend.html')


def about(request):
    return render(request, 'about.html')


def contacts(request):
    return render(request, 'contacts.html', {'feedback_form': FeedbackForm()})


# --- JSON API для модального окна товара -------------------------------------

@require_GET
def product_api(request, slug):
    """Подробности о позиции для модалки на главной и в меню (ProductController::showJson)."""
    product = Product.objects.filter(slug=slug, is_active=True).first()
    if product is None:
        return JsonResponse({'ok': False, 'message': 'Позиция не найдена'}, status=404, json_dumps_params=JSON_PARAMS)

    return JsonResponse({
        'ok': True,
        'slug': product.slug,
        'name': product.name,
        'type': product.type,
        'tag': product.tag,
        'price': float(product.price),
        'intensity': product.intensity,
        'description': product.description,
        'image': product.image,
        'ingredients': product.ingredients or [],
        'allergens': product.allergens or [],
        'story_title': product.story_heading,
        'story': product.story or [],
        'pairing': product.pairing,
        'product_url': product.get_absolute_url(),
    }, json_dumps_params=JSON_PARAMS)


# --- Корзина в сессии (CartController: add/update/remove/clear/checkout) -----

@require_POST
def cart_add(request):
    product = get_object_or_404(Product, pk=_to_int(request.POST.get('product_id')), is_active=True)
    cart = request.session.get(CART_SESSION_KEY, {})
    key = str(product.pk)
    if key in cart:
        cart[key]['quantity'] += 1
    else:
        cart[key] = {
            'name': product.name,
            'price': str(product.price),
            'quantity': 1,
            'image': product.image,
        }
    request.session[CART_SESSION_KEY] = cart
    messages.success(request, 'Товар добавлен в корзину')
    return _redirect_back(request)


@require_POST
def cart_update(request):
    key = str(_to_int(request.POST.get('id')))
    quantity = _to_int(request.POST.get('quantity'))
    cart = request.session.get(CART_SESSION_KEY, {})
    if key in cart and quantity and quantity > 0:
        cart[key]['quantity'] = quantity
        request.session[CART_SESSION_KEY] = cart
    return _redirect_back(request)


@require_POST
def cart_remove(request):
    key = str(_to_int(request.POST.get('id')))
    cart = request.session.get(CART_SESSION_KEY, {})
    if cart.pop(key, None) is not None:
        request.session[CART_SESSION_KEY] = cart
    return _redirect_back(request)


@require_POST
def cart_clear(request):
    request.session.pop(CART_SESSION_KEY, None)
    return _redirect_back(request)


def _session_cart_rows(cart):
    rows = []
    for product_id, item in cart.items():
        price = Decimal(item['price'])
        rows.append({
            'product_id': int(product_id),
            'name': item['name'],
            'quantity': item['quantity'],
            'price': price,
            'subtotal': price * item['quantity'],
        })
    return rows


def checkout(request):
    cart = request.session.get(CART_SESSION_KEY)
    if not cart:
        messages.error(request, 'Корзина пуста')
        return redirect('shop:menu')
    rows = _session_cart_rows(cart)
    total = sum((row['subtotal'] for row in rows), Decimal('0'))
    return render(request, 'checkout.html', {'rows': rows, 'total': total})


@login_required
@require_POST
def order_place(request):
    """Оформление заказа из сессионной корзины (форма на странице checkout)."""
    cart = request.session.get(CART_SESSION_KEY)
    if not cart:
        return redirect('shop:menu')

    rows = _session_cart_rows(cart)
    products = Product.objects.in_bulk([row['product_id'] for row in rows])
    rows = [row for row in rows if row['product_id'] in products]
    if not rows:
        messages.error(request, 'Корзина пуста')
        return redirect('shop:menu')

    with transaction.atomic():
        order = Order.objects.create(
            user=request.user,
            total=sum((row['subtotal'] for row in rows), Decimal('0')),
            status='new',
        )
        OrderItem.objects.bulk_create([
            OrderItem(order=order, product=products[row['product_id']],
                      quantity=row['quantity'], price=row['price'])
            for row in rows
        ])

    request.session.pop(CART_SESSION_KEY, None)
    messages.success(request, 'Заказ оформлен')
    return redirect('accounts:profile')


@require_POST
def order_place_local(request):
    """
    Оформление заказа из корзины в localStorage (static/js/cart.js).
    Принимает JSON {"items": [{"product_id": 1, "quantity": 2}, ...]}.
    Цены берутся из БД, а не от клиента.
    """
    if not request.user.is_authenticated:
        return JsonResponse(
            {'ok': False, 'message': 'Чтобы оформить заказ, нужно войти в аккаунт.'},
            status=401, json_dumps_params=JSON_PARAMS,
        )

    def invalid(message='Некорректный заказ'):
        return JsonResponse({'ok': False, 'message': message}, status=422, json_dumps_params=JSON_PARAMS)

    try:
        payload = json.loads(request.body or b'{}')
    except (ValueError, UnicodeDecodeError):
        return invalid('Некорректные данные запроса')

    items = payload.get('items') if isinstance(payload, dict) else None
    if not isinstance(items, list) or not items:
        return invalid('Корзина пуста')

    lines = []
    for item in items:
        if not isinstance(item, dict):
            return invalid()
        product_id = _to_int(item.get('product_id'))
        quantity = _to_int(item.get('quantity'))
        if product_id is None or quantity is None:
            return invalid()
        if not 1 <= quantity <= 99:
            return invalid('Количество одной позиции — от 1 до 99.')
        lines.append((product_id, quantity))

    products = Product.objects.filter(is_active=True).in_bulk([pid for pid, _ in lines])
    if any(pid not in products for pid, _ in lines):
        return invalid('Некоторые позиции больше недоступны. Обновите корзину.')

    total = sum((products[pid].price * qty for pid, qty in lines), Decimal('0'))
    if total <= 0:
        return invalid()

    with transaction.atomic():
        order = Order.objects.create(user=request.user, total=total, status='new')
        OrderItem.objects.bulk_create([
            OrderItem(order=order, product=products[pid], quantity=qty, price=products[pid].price)
            for pid, qty in lines
        ])

    return JsonResponse({
        'ok': True,
        'message': 'Заказ оформлен',
        'redirect': reverse('accounts:profile'),
        'order_id': order.pk,
    }, json_dumps_params=JSON_PARAMS)


# --- Отзывы ------------------------------------------------------------------

def reviews(request):
    """Список отзывов + форма (GET — показать, POST — добавить отзыв)."""
    if request.method == 'POST':
        if not request.user.is_authenticated:
            return redirect_to_login(request.get_full_path())

        form = ReviewForm(request.POST, session=request.session)
        if form.is_valid():
            request.session.pop(captcha.SESSION_KEY, None)  # капча одноразовая
            Review.objects.create(
                user=request.user,
                topic=form.cleaned_data['topic'],
                text=form.cleaned_data['text'],
                is_approved=True,
            )
            messages.success(request, 'Отзыв добавлен')
            return redirect('shop:reviews')
    else:
        form = ReviewForm(session=request.session)

    return render(request, 'reviews.html', {
        'form': form,
        'reviews': Review.objects.filter(is_approved=True).select_related('user'),
        'captcha_svg': captcha.new_captcha(request.session),
    })


@require_GET
def reviews_captcha(request):
    """Новая картинка капчи по кнопке «ОБНОВИТЬ»."""
    return JsonResponse({'ok': True, 'svg': captcha.new_captcha(request.session)})
