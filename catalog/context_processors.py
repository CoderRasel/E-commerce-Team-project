from decimal import Decimal

from django.db.models import DecimalField, ExpressionWrapper, F, Sum


def site_settings(request):
    from catalog.models import Category

    site = {
        "name": "GORIBER BAZAR",
        "tagline_short": "Safe & Reliable Food",
        "tagline": "GORIBER BAZAR is an e-commerce platform dedicated to providing safe and reliable food to every home.",
        "meta_description": "Pure honey, organic spices, cold-pressed oil, ghee, dates, and healthy foods delivered across Bangladesh.",
        "currency": "৳",
        "primary_color": "#F58220",
        "primary_hover_color": "#E07010",
        "phone": "+8809642922922",
        "whatsapp": "https://wa.me/8809642922922",
        "email": "contact@goriberbazar.com",
        "address": "Rampura, Dhaka, Bangladesh",
        "facebook": "https://facebook.com",
        "twitter": "https://twitter.com",
        "instagram": "https://instagram.com",
        "playstore_url": "#",
        "appstore_url": "#",
        "search_placeholder": "Search in...",
        "payment_verifier": "SSLCOMMERZ",
    }

    # Fetch all categories from the database
    all_db_categories = list(Category.objects.all().order_by("id"))
    all_categories = [
        {
            "name": cat.name,
            "slug": cat.slug,
            "url": f"/category/{cat.slug}/",
        }
        for cat in all_db_categories
    ]

    # First 14 show in navbar (plus "All Products" = 15 items total)
    nav_categories = all_categories[:14]
    # Only the remaining categories go into "View All Categories"
    more_categories = all_categories[14:]
    has_more_categories = len(more_categories) > 0

    cart_count = 0
    cart_total = Decimal("0.00")
    if request.user.is_authenticated:
        from cart.models import CartItem

        totals = CartItem.objects.filter(cart__user=request.user).aggregate(
            item_count=Sum("quantity"),
            total=Sum(
                ExpressionWrapper(
                    F("quantity") * F("product__price"),
                    output_field=DecimalField(max_digits=12, decimal_places=2),
                )
            ),
        )
        cart_count = totals["item_count"] or 0
        cart_total = totals["total"] or Decimal("0.00")
    else:
        from Products.models import Product

        stored_items = request.session.get("shopping_cart", {})
        if isinstance(stored_items, dict):
            quantities = {}
            for product_id, quantity in stored_items.items():
                try:
                    product_id = int(product_id)
                    quantity = int(quantity)
                except (TypeError, ValueError):
                    continue
                if product_id > 0 and quantity > 0:
                    quantities[product_id] = quantity

            products = Product.objects.filter(pk__in=quantities)
            for product in products:
                quantity = quantities[product.pk]
                cart_count += quantity
                cart_total += product.price * quantity

    return {
        "site": site,
        "nav_categories": nav_categories,
        "more_categories": more_categories,
        "all_categories": all_categories,
        "has_more_categories": has_more_categories,
        "cart_count": cart_count,
        "cart_total": cart_total,
    }