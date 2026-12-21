from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from Products.models import Product
from catalog.models import Category

from .models import Order, OrderItem


class CustomerOrdersTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.user = user_model.objects.create_user(
            username="customer",
            password="test-password",
        )
        self.other_user = user_model.objects.create_user(
            username="another-customer",
            password="test-password",
        )
        category = Category.objects.create(name="Test category", slug="test")
        self.product = Product.objects.create(
            category=category,
            name="Test product",
            slug="test-product",
            price=Decimal("10.00"),
            stock=5,
        )
        self.client.force_login(self.user)

    def create_order(
        self,
        user=None,
        status=Order.Status.PENDING,
        order_number="ES-TEST-1",
    ):
        return Order.objects.create(
            user=user or self.user,
            order_number=order_number,
            full_name="Customer",
            phone="01234567890",
            address="123 Test Street",
            subtotal=Decimal("20.00"),
            delivery_charge=Decimal("60.00"),
            total=Decimal("80.00"),
            status=status,
            payment_method="cod",
        )

    def add_product(self, order, quantity=2):
        return OrderItem.objects.create(
            order=order,
            product=self.product,
            quantity=quantity,
            price=self.product.price,
        )

    def test_my_orders_shows_only_owners_orders_newest_first(self):
        older = self.create_order(order_number="ES-OLDER")
        newer = self.create_order(order_number="ES-NEWER")
        self.create_order(user=self.other_user, order_number="ES-OTHER")

        response = self.client.get(reverse("my_orders"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "ES-NEWER")
        self.assertContains(response, "ES-OLDER")
        self.assertNotContains(response, "ES-OTHER")
        self.assertLess(
            response.content.index(newer.order_number.encode()),
            response.content.index(older.order_number.encode()),
        )

    def test_profile_order_links_open_the_customer_order_pages(self):
        order = self.create_order()

        response = self.client.get(reverse("profile"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            "document.getElementById('orders-tab').click()",
        )
        self.assertContains(response, reverse("my_orders"))
        self.assertContains(
            response,
            reverse("my_order_detail", args=[order.order_number]),
        )

    def test_order_detail_shows_items_address_total_payment_and_timeline(self):
        order = self.create_order()
        self.add_product(order)

        response = self.client.get(
            reverse("my_order_detail", args=[order.order_number])
        )

        self.assertEqual(response.status_code, 200)
        for expected in (
            "Test product × 2",
            "123 Test Street",
            "৳80.00",
            "Payment status:",
            "Pending",
            "Confirmed",
            "Processing",
            "Shipped",
            "Delivered",
        ):
            self.assertContains(response, expected)

    def test_other_users_order_detail_and_cancel_return_404(self):
        order = self.create_order(
            user=self.other_user,
            order_number="ES-PRIVATE",
        )

        detail = self.client.get(
            reverse("my_order_detail", args=[order.order_number])
        )
        cancel = self.client.post(
            reverse("cancel_order", args=[order.order_number])
        )

        self.assertEqual(detail.status_code, 404)
        self.assertEqual(cancel.status_code, 404)

    def test_pending_order_cancel_restores_stock_only_once(self):
        order = self.create_order()
        self.add_product(order, quantity=3)
        self.product.stock = 2
        self.product.save(update_fields=["stock"])
        cancel_url = reverse("cancel_order", args=[order.order_number])

        first_response = self.client.post(cancel_url)
        self.product.refresh_from_db()
        self.assertRedirects(
            first_response,
            reverse("my_order_detail", args=[order.order_number]),
        )
        self.assertEqual(self.product.stock, 5)
        self.assertEqual(
            Order.objects.get(pk=order.pk).status,
            Order.Status.CANCELLED,
        )

        self.client.post(cancel_url)
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 5)

    def test_confirmed_order_can_be_cancelled(self):
        order = self.create_order(status=Order.Status.CONFIRMED)
        self.add_product(order, quantity=2)
        self.product.stock = 3
        self.product.save(update_fields=["stock"])

        self.client.post(reverse("cancel_order", args=[order.order_number]))

        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 5)
        self.assertEqual(
            Order.objects.get(pk=order.pk).status,
            Order.Status.CANCELLED,
        )

    def test_only_pending_or_confirmed_orders_can_be_cancelled_by_post(self):
        order = self.create_order(status=Order.Status.PROCESSING)
        self.add_product(order)
        original_stock = self.product.stock
        cancel_url = reverse("cancel_order", args=[order.order_number])

        self.assertEqual(self.client.get(cancel_url).status_code, 405)
        self.client.post(cancel_url)

        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, original_stock)
        self.assertEqual(
            Order.objects.get(pk=order.pk).status,
            Order.Status.PROCESSING,
        )
