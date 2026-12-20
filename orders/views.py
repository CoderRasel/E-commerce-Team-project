#mahfuz khub valo chele
from decimal import Decimal
from uuid import uuid4

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_http_methods, require_POST

from Products.models import Product
from accounts.models import Profile
from cart.models import Cart, CartItem

from .models import Order, OrderItem, Payment


DELIVERY_CHARGE_DHAKA = Decimal("60.00")
DELIVERY_CHARGE_OUTSIDE_DHAKA = Decimal("120.00")
PAYMENT_METHODS = {"cod", "online"}
BUY_NOW_SESSION_KEY = "buy_now_checkout"


def _delivery_charge(city):
    if city.strip().casefold() == "dhaka":
        return DELIVERY_CHARGE_DHAKA
    return DELIVERY_CHARGE_OUTSIDE_DHAKA


def _checkout_context(
    request,
    cart_items,
    form_data=None,
    quick_product=None,
    quick_quantity=None,
    **extra,
):
    form_data = form_data or {}
    profile = Profile.objects.filter(user=request.user).first()
    full_name = request.user.get_full_name().strip() or request.user.get_username()
    city = profile.city if profile else ""
    initial_data = {
        "full_name": "",
        "phone": profile.phone if profile else "",
        "address": profile.address if profile else "",
        "city": city,
    }
    initial_data.update(form_data)

    items = []
    subtotal = Decimal("0.00")
    if quick_product is not None:
        line_total = quick_product.price * quick_quantity
        subtotal = line_total
        items.append(
            {
                "product": quick_product,
                "quantity": quick_quantity,
                "line_total": line_total,
                "quick_checkout": True,
                "stock": quick_product.stock,
                "stock_error": (
                    f"Only {quick_product.stock} item(s) are currently available."
                    if quick_quantity > quick_product.stock
                    else ""
                ),
                "update_url": reverse("checkout"),
                "remove_url": reverse("checkout"),
            }
        )
    else:
        for cart_item in cart_items:
            line_total = cart_item.product.price * cart_item.quantity
            subtotal += line_total
            items.append(
                {
                    "cart_item_id": cart_item.pk,
                    "product": cart_item.product,
                    "quantity": cart_item.quantity,
                    "line_total": line_total,
                    "quick_checkout": False,
                    "stock": cart_item.product.stock,
                    "stock_error": (
                        f"Only {cart_item.product.stock} item(s) are currently available."
                        if cart_item.quantity > cart_item.product.stock
                        else ""
                    ),
                    "update_url": reverse(
                        "cart:update_cart",
                        args=[cart_item.pk],
                    ),
                    "remove_url": reverse(
                        "cart:remove_cart_item",
                        args=[cart_item.pk],
                    ),
                }
            )

    delivery_charge = _delivery_charge(initial_data["city"])
    context = {
        "items": items,
        "subtotal": subtotal,
        "delivery_charge": delivery_charge,
        "delivery_charge_dhaka": DELIVERY_CHARGE_DHAKA,
        "delivery_charge_outside_dhaka": DELIVERY_CHARGE_OUTSIDE_DHAKA,
        "total": subtotal + delivery_charge,
        "form_data": initial_data,
        "payment_methods": (
            ("cod", "Cash on Delivery"),
            ("online", "Online Payment"),
        ),
    }
    context.update(extra)
    return context


def _render_checkout(request, cart_items, form_data=None, **extra):
    return render(
        request,
        "orders/checkout.html",
        _checkout_context(request, cart_items, form_data, **extra),
    )


@login_required
@require_POST
def buy_now(request, product_id):
    try:
        quantity = int(request.POST.get("quantity", 1))
    except (TypeError, ValueError):
        messages.error(request, "Enter a valid quantity.")
        return redirect("home")

    with transaction.atomic():
        product = Product.objects.select_for_update().filter(
            pk=product_id,
            is_active=True,
        ).first()
        if product is None or quantity < 1 or quantity > product.stock:
            messages.error(request, "This product or quantity is not available.")
            return redirect("home")

        cart, _ = Cart.objects.select_for_update().get_or_create(
            user=request.user
        )
        cart_item = (
            CartItem.objects.select_for_update()
            .filter(cart=cart, product=product)
            .first()
        )
        current_quantity = cart_item.quantity if cart_item else 0
        if current_quantity + quantity > product.stock:
            messages.error(
                request,
                f"Only {product.stock - current_quantity} more item(s) are available.",
            )
            return redirect("home")

        if cart_item:
            cart_item.quantity += quantity
            cart_item.save(update_fields=["quantity"])
        else:
            CartItem.objects.create(
                cart=cart,
                product=product,
                quantity=quantity,
            )

    request.session.pop(BUY_NOW_SESSION_KEY, None)
    return redirect("checkout")


@login_required
@require_http_methods(["GET", "POST"])
def checkout(request):
    quick_data = request.session.get(BUY_NOW_SESSION_KEY)
    quick_product = None
    quick_quantity = None
    if quick_data is not None:
        try:
            quick_product_id = int(quick_data["product_id"])
            quick_quantity = int(quick_data["quantity"])
        except (KeyError, TypeError, ValueError):
            quick_product_id = 0
            quick_quantity = 0
        quick_product = Product.objects.filter(
            pk=quick_product_id,
            is_active=True,
        ).first()
        if quick_product is None or quick_quantity < 1:
            request.session.pop(BUY_NOW_SESSION_KEY, None)
            messages.error(request, "The selected product is no longer available.")
            return redirect("home")

    cart_items = []
    if quick_product is None:
        cart_items = list(
            CartItem.objects.filter(cart__user=request.user)
            .select_related("product")
            .order_by("pk")
        )
    if quick_product is None and not cart_items:
        messages.error(request, "Your cart is empty.")
        return redirect("cart:cart_detail")

    if request.method == "POST" and request.POST.get("quick_checkout_action"):
        action = request.POST["quick_checkout_action"]
        if action == "remove":
            request.session.pop(BUY_NOW_SESSION_KEY, None)
            return JsonResponse({"success": True})
        if action == "update":
            try:
                updated_quantity = int(request.POST.get("quantity", 0))
            except (TypeError, ValueError):
                updated_quantity = 0
            if updated_quantity < 1 or updated_quantity > quick_product.stock:
                return JsonResponse(
                    {"success": False, "message": "Selected quantity is not available."},
                    status=400,
                )
            request.session[BUY_NOW_SESSION_KEY] = {
                "product_id": quick_product.pk,
                "quantity": updated_quantity,
            }
            return JsonResponse({"success": True})
        return JsonResponse(
            {"success": False, "message": "Invalid checkout action."},
            status=400,
        )

    if request.method == "GET":
        return _render_checkout(
            request,
            cart_items,
            quick_product=quick_product,
            quick_quantity=quick_quantity,
        )

    form_data = {
        "full_name": request.POST.get("full_name", "").strip(),
        "phone": request.POST.get("phone", "").strip(),
        "address": request.POST.get("address", "").strip(),
        "city": request.POST.get("city", "").strip(),
        "post_code": request.POST.get("post_code", "").strip(),
        "payment_method": request.POST.get("payment_method", "").strip().lower(),
    }
    if not all(
        form_data[field] for field in ("full_name", "phone", "address", "city","post_code")
    ):
        messages.error(request, "Please complete all shipping details.")
        return _render_checkout(
            request,
            cart_items,
            form_data,
            quick_product=quick_product,
            quick_quantity=quick_quantity,
        )
    if len(form_data["full_name"]) > 200 or len(form_data["phone"]) > 20:
        messages.error(
            request,
            "Please check the length of your name and phone number.",
        )
        return _render_checkout(
            request,
            cart_items,
            form_data,
            quick_product=quick_product,
            quick_quantity=quick_quantity,
        )
    
    phone = form_data["phone"]

    if not phone.isascii() or not phone.isdigit() or len(phone) not in [10, 11]:

        messages.error(request, "Enter a valid 10 or 11 digit phone number.")

        return _render_checkout(
            request,
            cart_items,
            form_data,
            quick_product=quick_product,
            quick_quantity=quick_quantity
        )

    post_code = form_data["post_code"]

    if not post_code.isascii() or not post_code.isdigit() or len(post_code) != 4:

        messages.error(request, "Enter a valid 4 digit postcode.")

        return _render_checkout(
            request,
            cart_items,
            form_data,
            quick_product=quick_product,
            quick_quantity=quick_quantity
        )

    
    if form_data["payment_method"] not in PAYMENT_METHODS:
        messages.error(request, "Choose a valid payment method.")
        return _render_checkout(
            request,
            cart_items,
            form_data,
            quick_product=quick_product,
            quick_quantity=quick_quantity,
        )

    with transaction.atomic():
        order_lines = []
        subtotal = Decimal("0.00")

        if quick_product is not None:
            product = (
                Product.objects.select_for_update()
                .filter(pk=quick_product.pk, is_active=True)
                .first()
            )
            if product is None or quick_quantity > product.stock:
                messages.error(
                    request,
                    "The selected product or quantity is no longer available.",
                )
                return _render_checkout(
                    request,
                    cart_items,
                    form_data,
                    quick_product=quick_product,
                    quick_quantity=quick_quantity,
                )
            subtotal = product.price * quick_quantity
            order_lines.append((product, quick_quantity, product.price))
        else:
            locked_cart_items = list(
                CartItem.objects.select_for_update()
                .filter(cart__user=request.user)
                .select_related("product")
                .order_by("pk")
            )
            if not locked_cart_items:
                messages.error(
                    request,
                    "Your cart is empty.",
                )
                return redirect("cart:cart_detail")

            product_ids = {item.product_id for item in locked_cart_items}
            products = Product.objects.select_for_update().in_bulk(product_ids)
            for cart_item in locked_cart_items:
                product = products.get(cart_item.product_id)
                if product is None or not product.is_active:
                    messages.error(
                        request,
                        "A product in your cart is no longer available. Please review your cart.",
                    )
                    return _render_checkout(request, locked_cart_items, form_data)
                if cart_item.quantity > product.stock:
                    cart_item.product.stock = product.stock
                    return _render_checkout(request, locked_cart_items, form_data)

                subtotal += product.price * cart_item.quantity
                order_lines.append((product, cart_item.quantity, product.price))

        delivery_charge = _delivery_charge(form_data["city"])
        total = subtotal + delivery_charge
        today = timezone.localdate().strftime("%Y%m%d")
        temporary_number = f"ES-{today}-{uuid4().hex[:12].upper()}"
        order = Order.objects.create(
            user=request.user,
            order_number=temporary_number,
            full_name=form_data["full_name"],
            phone=form_data["phone"],
            address=form_data["address"],
            subtotal=subtotal,
            delivery_charge=delivery_charge,
            total=total,
            payment_method=form_data["payment_method"],
        )
        order.order_number = f"ES-{today}-{order.pk:04d}"
        order.save(update_fields=["order_number"])

        for product, quantity, price in order_lines:
            OrderItem.objects.create(
                order=order,
                product=product,
                quantity=quantity,
                price=price,
            )
            product.stock -= quantity
            product.save(update_fields=["stock"])

        Payment.objects.create(
            order=order,
            method=order.payment_method,
            amount=order.total,
            status=Order.PaymentStatus.UNPAID,
        )
        if quick_product is not None:
            request.session.pop(BUY_NOW_SESSION_KEY, None)
        else:
            CartItem.objects.filter(cart__user=request.user).delete()
            request.session.pop("shopping_cart", None)

        if order.payment_method == "cod":
            return redirect("order_success", order_number=order.order_number)

        request.session[f"payment_address_{order.id}"] = {
            "city": form_data["city"],
            "post_code": form_data["post_code"]
        }

        return redirect("payment_start", order_number=order.order_number)


@login_required
def order_success(request, order_number):
    order = get_object_or_404(
        Order.objects.prefetch_related("items__product"),
        order_number=order_number,
        user=request.user,
    )
    return render(
        request,
        "orders/order_success.html",
        {"order": order},
    )


@login_required
def payment_start(request, order_number):
    order = get_object_or_404(
        Order.objects.prefetch_related("items__product"),
        order_number=order_number,
        user=request.user,
        payment_method="online",
    )
    return render(
        request,
        "orders/order_success.html",
        {"order": order, "payment_pending": True},
    )
