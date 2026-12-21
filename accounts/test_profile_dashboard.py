from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from Products.models import Product
from cart.models import Cart, CartItem
from catalog.models import Category
from orders.models import Order


class ProfileDashboardStatsTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="dashboard-customer",
            password="test-password",
        )
        self.client.force_login(self.user)
        category = Category.objects.create(
            name="Dashboard category",
            slug="dashboard-category",
        )
        product = Product.objects.create(
            name="Dashboard product",
            category=category,
            slug="dashboard-product",
            price=Decimal("10.00"),
            stock=20,
        )
        cart = Cart.objects.create(user=self.user)
        CartItem.objects.create(cart=cart, product=product, quantity=3)

    def create_order(self, number, status, payment_status, amount):
        return Order.objects.create(
            user=self.user,
            order_number=number,
            full_name="Dashboard Customer",
            phone="0123456789",
            address="Customer address",
            subtotal=amount,
            delivery_charge=Decimal("0.00"),
            total=amount,
            status=status,
            payment_method="cash",
            payment_status=payment_status,
        )

    def test_dashboard_cards_use_current_users_database_totals(self):
        self.create_order(
            "DASH-PENDING",
            Order.Status.PENDING,
            Order.PaymentStatus.PAID,
            Decimal("100.00"),
        )
        self.create_order(
            "DASH-SHIPPED",
            Order.Status.SHIPPED,
            Order.PaymentStatus.PAID,
            Decimal("50.00"),
        )
        self.create_order(
            "DASH-CANCELLED",
            Order.Status.CANCELLED,
            Order.PaymentStatus.UNPAID,
            Decimal("25.00"),
        )
        self.create_order(
            "DASH-DELIVERED",
            Order.Status.DELIVERED,
            Order.PaymentStatus.UNPAID,
            Decimal("75.00"),
        )

        response = self.client.get(reverse("profile"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["total_orders_count"], 4)
        self.assertEqual(response.context["running_orders_count"], 2)
        self.assertEqual(response.context["cart_items_count"], 3)
        self.assertEqual(response.context["amount_spent"], Decimal("150.00"))
        self.assertEqual(response.context["cancelled_orders_count"], 1)
        self.assertContains(response, "Cancelled orders")
        self.assertNotContains(response, "Opened Tickets")
