from django.urls import path

from . import views


urlpatterns = [
    path("my-orders/", views.my_orders, name="my_orders"),
    path(
        "my-orders/<str:order_number>/",
        views.my_orders,
        name="my_order_detail",
    ),
    path(
        "my-orders/<str:order_number>/cancel/",
        views.cancel_order,
        name="cancel_order",
    ),
    path("checkout/", views.checkout, name="checkout"),
    path("buy-now/<int:product_id>/", views.buy_now, name="buy_now"),
    path(
        "order/success/<str:order_number>/",
        views.order_success,
        name="order_success",
    ),
    path(
        "payment/start/<str:order_number>/",
        views.payment_start,
        name="payment_start",
    ),
    path("track-order/", views.track_order, name="track_order"),
    path(
        "track-order/<str:identifier>/",
        views.track_order_detail,
        name="track_order_detail",
    ),
]
