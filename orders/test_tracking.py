from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import Order


class PublicOrderTrackingTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="tracking-customer",
            password="test-password",
        )

    def create_order(self, order_number, status=Order.Status.PENDING):
        return Order.objects.create(
            user=self.user,
            order_number=order_number,
            full_name="Private Customer Name",
            phone="0123456789",
            address="Private Shipping Address",
            subtotal="100.00",
            delivery_charge="60.00",
            total="160.00",
            status=status,
            payment_method="cod",
        )

    def test_search_redirects_to_tracking_and_hides_private_order_details(self):
        order = self.create_order("ES-TRACK-1", Order.Status.PROCESSING)
        self.client.logout()

        response = self.client.get(
            reverse("track_order"),
            {"order_number": order.order_number},
        )

        self.assertRedirects(
            response,
            reverse("track_order_detail", args=[order.order_number]),
        )
        response = self.client.get(response.url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, order.order_number)
        self.assertContains(response, "Processing")
        steps = response.context["tracking_steps"]
        self.assertEqual(
            [step["label"] for step in steps if step["is_current"]],
            ["Processing"],
        )
        self.assertEqual(
            [step["label"] for step in steps],
            ["Pending", "Confirmed", "Processing", "Shipped", "Delivered"],
        )
        self.assertNotContains(response, "Private Customer Name")
        self.assertNotContains(response, "Private Shipping Address")
        self.assertNotContains(response, "0123456789")

    def test_numeric_identifier_looks_up_primary_key_before_order_number(self):
        number_owner = self.create_order("temporary-number-owner")
        id_owner = self.create_order("ES-PRIMARY-KEY")
        number_owner.order_number = str(id_owner.pk)
        number_owner.save(update_fields=["order_number"])

        response = self.client.get(
            reverse("track_order_detail", args=[id_owner.pk])
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, id_owner.order_number)
        self.assertNotContains(response, "temporary-number-owner")

    def test_order_number_lookup_and_not_found_state(self):
        order = self.create_order("ES-TRACK-2", Order.Status.SHIPPED)

        found = self.client.get(
            reverse("track_order_detail", args=[order.order_number])
        )
        missing = self.client.get(
            reverse("track_order_detail", args=["ES-MISSING"])
        )
        invalid_numeric = self.client.get(
            reverse("track_order_detail", args=["999999999999999999999"])
        )

        self.assertContains(found, "Shipped")
        self.assertContains(missing, "Order Not Found")
        self.assertContains(invalid_numeric, "Order Not Found")

    def test_cancelled_order_is_shown_separately_from_timeline(self):
        order = self.create_order("ES-TRACK-CANCELLED", Order.Status.CANCELLED)

        response = self.client.get(
            reverse("track_order_detail", args=[order.order_number])
        )

        self.assertContains(response, "This order was cancelled")
        self.assertNotContains(response, "Shipment progress")
