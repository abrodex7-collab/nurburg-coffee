from django.urls import path

from . import views

app_name = 'shop'

urlpatterns = [
    path("", views.home, name="home"),
    path("menu/", views.menu, name="menu"),
    path("product/<slug:slug>/", views.product_detail, name="product_detail"),
    path("api/products/<slug:slug>/", views.product_api, name="product_api"),
    path("legend/", views.legend, name="legend"),
    path("about/", views.about, name="about"),
    path("contacts/", views.contacts, name="contacts"),

    # Отзывы
    path("reviews/", views.reviews, name="reviews"),
    path("reviews/captcha/", views.reviews_captcha, name="reviews_captcha"),

    # Корзина (сессия) и заказы
    path("cart/add/", views.cart_add, name="cart_add"),
    path("cart/update/", views.cart_update, name="cart_update"),
    path("cart/remove/", views.cart_remove, name="cart_remove"),
    path("cart/clear/", views.cart_clear, name="cart_clear"),
    path("checkout/", views.checkout, name="checkout"),
    path("order/place/", views.order_place, name="order_place"),
    path("order/place-local/", views.order_place_local, name="order_place_local"),
]
