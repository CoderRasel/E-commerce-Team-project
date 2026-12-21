from decimal import Decimal, InvalidOperation

from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth import get_user_model
from django.db import IntegrityError
from django.db.models import Count, ProtectedError, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.text import slugify

from catalog.models import Category
from home.models import HeroBanner
from orders.models import Order
from Products.models import Product, ProductImage


User = get_user_model()
LOGIN_URL = "/django-admin/login/"


def render_admin(request, template_name, context=None):
    data = {
        "nav_categories": Category.objects.all().order_by("name"),
        "pending_orders_count": Order.objects.filter(status=Order.Status.PENDING).count(),
    }
    if context:
        data.update(context)
    return render(request, template_name, data)


@staff_member_required(login_url=LOGIN_URL)
def dashboard_home(request):
    total_products = Product.objects.count()
    total_orders = Order.objects.count()
    pending_orders = Order.objects.filter(status=Order.Status.PENDING).count()
    low_stock_products = Product.objects.filter(stock__lte=5).count()
    total_customers = User.objects.filter(is_staff=False).count()
    total_sales = (
        Order.objects.exclude(status=Order.Status.CANCELLED)
        .aggregate(amount=Sum("total"))["amount"]
        or 0
    )
    recent_orders = Order.objects.select_related("user").order_by("-id")[:8]

    context = {
        "total_products": total_products,
        "total_orders": total_orders,
        "pending_orders": pending_orders,
        "low_stock_products": low_stock_products,
        "total_customers": total_customers,
        "total_sales": total_sales,
        "recent_orders": recent_orders,
    }
    return render_admin(request, "dashboard/index.html", context)


# ---------- Hero Banners ----------

@staff_member_required(login_url=LOGIN_URL)
def banner_list(request):
    banners = HeroBanner.objects.all()
    return render_admin(request, "dashboard/banners.html", {"banners": banners})


@staff_member_required(login_url=LOGIN_URL)
def banner_add(request):
    if request.method == "POST":
        title = request.POST.get("title", "").strip()
        subtitle = request.POST.get("subtitle", "").strip()
        placement = request.POST.get("placement", HeroBanner.Placement.SLIDER)
        link = request.POST.get("link", "").strip()
        order_raw = request.POST.get("order", "0").strip()
        is_active = request.POST.get("is_active") == "on"
        image = request.FILES.get("image")

        if not image:
            messages.error(request, "Please upload a banner image.")
            return render_admin(request, "dashboard/banner_form.html", {
                "title": "Add Banner",
                "placement_choices": HeroBanner.Placement.choices,
            })

        try:
            order = int(order_raw) if order_raw else 0
        except ValueError:
            order = 0

        try:
            HeroBanner.objects.create(
                title=title,
                subtitle=subtitle,
                placement=placement,
                link=link,
                order=order,
                image=image,
                is_active=is_active,
            )
            messages.success(request, "Banner added.")
            return redirect("dashboard:banner_list")
        except IntegrityError:
            messages.error(request, "Only one Side banner is allowed. Edit or delete the existing one first.")

    return render_admin(request, "dashboard/banner_form.html", {
        "title": "Add Banner",
        "placement_choices": HeroBanner.Placement.choices,
    })


@staff_member_required(login_url=LOGIN_URL)
def banner_edit(request, pk):
    banner = get_object_or_404(HeroBanner, pk=pk)

    if request.method == "POST":
        banner.title = request.POST.get("title", "").strip()
        banner.subtitle = request.POST.get("subtitle", "").strip()
        banner.placement = request.POST.get("placement", banner.placement)
        banner.link = request.POST.get("link", "").strip()
        order_raw = request.POST.get("order", "0").strip()
        try:
            banner.order = int(order_raw) if order_raw else 0
        except ValueError:
            banner.order = 0
        banner.is_active = request.POST.get("is_active") == "on"

        if request.FILES.get("image"):
            banner.image = request.FILES["image"]

        try:
            banner.save()
            messages.success(request, "Banner updated.")
            return redirect("dashboard:banner_list")
        except IntegrityError:
            messages.error(request, "Only one Side banner is allowed. Edit or delete the existing one first.")

    return render_admin(request, "dashboard/banner_form.html", {
        "banner": banner,
        "title": "Edit Banner",
        "placement_choices": HeroBanner.Placement.choices,
    })


@staff_member_required(login_url=LOGIN_URL)
def banner_delete(request, pk):
    banner = get_object_or_404(HeroBanner, pk=pk)
    if request.method == "POST":
        banner.delete()
        messages.success(request, "Banner deleted.")
    return redirect("dashboard:banner_list")


# ---------- Categories ----------

@staff_member_required(login_url=LOGIN_URL)
def category_list(request):
    categories = Category.objects.annotate(product_count=Count("products")).order_by("name")
    return render_admin(request, "dashboard/categories.html", {"categories": categories})


@staff_member_required(login_url=LOGIN_URL)
def category_add(request):
    if request.method == "POST":
        name = request.POST.get("name", "").strip()
        slug = request.POST.get("slug", "").strip() or slugify(name)
        image = request.FILES.get("image")

        if not name:
            messages.error(request, "Category name is required.")
            return render_admin(request, "dashboard/category_form.html", {"title": "Add Category"})

        if Category.objects.filter(slug=slug).exists():
            messages.error(request, "A category with this slug already exists.")
            return render_admin(request, "dashboard/category_form.html", {"title": "Add Category"})

        Category.objects.create(name=name, slug=slug, image=image or "")
        messages.success(request, "Category created.")
        return redirect("dashboard:category_list")

    return render_admin(request, "dashboard/category_form.html", {"title": "Add Category"})


@staff_member_required(login_url=LOGIN_URL)
def category_edit(request, pk):
    category = get_object_or_404(Category, pk=pk)

    if request.method == "POST":
        name = request.POST.get("name", "").strip()
        slug = request.POST.get("slug", "").strip() or slugify(name)

        if not name:
            messages.error(request, "Category name is required.")
            return render_admin(request, "dashboard/category_form.html", {"category": category, "title": "Edit Category"})

        if Category.objects.filter(slug=slug).exclude(pk=category.pk).exists():
            messages.error(request, "Another category already uses this slug.")
            return render_admin(request, "dashboard/category_form.html", {"category": category, "title": "Edit Category"})

        category.name = name
        category.slug = slug
        if request.FILES.get("image"):
            category.image = request.FILES["image"]
        category.save()

        messages.success(request, "Category updated.")
        return redirect("dashboard:category_list")

    return render_admin(request, "dashboard/category_form.html", {"category": category, "title": "Edit Category"})


@staff_member_required(login_url=LOGIN_URL)
def category_delete(request, pk):
    category = get_object_or_404(Category, pk=pk)
    if request.method == "POST":
        try:
            category.delete()
            messages.success(request, "Category deleted.")
        except ProtectedError:
            messages.error(request, "Cannot delete this category because products are assigned to it.")
    return redirect("dashboard:category_list")


# ---------- Products ----------

@staff_member_required(login_url=LOGIN_URL)
def product_list(request):
    products = Product.objects.select_related("category").all()
    return render_admin(request, "dashboard/products.html", {"products": products})


@staff_member_required(login_url=LOGIN_URL)
def product_add(request):
    categories = Category.objects.all()

    if request.method == "POST":
        name = request.POST.get("name", "").strip()
        slug = request.POST.get("slug", "").strip() or slugify(name)
        category_id = request.POST.get("category")
        description = request.POST.get("description", "").strip()
        price_raw = request.POST.get("price", "0").strip()
        stock_raw = request.POST.get("stock", "0").strip()
        is_active = request.POST.get("is_active") == "on"
        image = request.FILES.get("image")

        if not name or not category_id:
            messages.error(request, "Product name and category are required.")
            return render_admin(request, "dashboard/product_form.html", {"categories": categories, "title": "Add Product"})

        if Product.objects.filter(slug=slug).exists():
            messages.error(request, "A product with this slug already exists.")
            return render_admin(request, "dashboard/product_form.html", {"categories": categories, "title": "Add Product"})

        try:
            price = Decimal(price_raw)
            stock = int(stock_raw)
        except (InvalidOperation, ValueError):
            messages.error(request, "Price and stock must be valid numbers.")
            return render_admin(request, "dashboard/product_form.html", {"categories": categories, "title": "Add Product"})

        product = Product.objects.create(
            category_id=category_id,
            name=name,
            slug=slug,
            description=description,
            price=price,
            stock=stock,
            image=image or "",
            is_active=is_active,
        )

        for img in request.FILES.getlist("gallery_images"):
            ProductImage.objects.create(product=product, image=img)

        messages.success(request, "Product added.")
        return redirect("dashboard:product_list")

    return render_admin(request, "dashboard/product_form.html", {"categories": categories, "title": "Add Product"})


@staff_member_required(login_url=LOGIN_URL)
def product_edit(request, pk):
    product = get_object_or_404(Product, pk=pk)
    categories = Category.objects.all()

    if request.method == "POST":
        name = request.POST.get("name", "").strip()
        slug = request.POST.get("slug", "").strip() or slugify(name)
        category_id = request.POST.get("category")
        description = request.POST.get("description", "").strip()
        price_raw = request.POST.get("price", "0").strip()
        stock_raw = request.POST.get("stock", "0").strip()
        is_active = request.POST.get("is_active") == "on"

        if not name or not category_id:
            messages.error(request, "Product name and category are required.")
            return render_admin(request, "dashboard/product_form.html", {
                "product": product,
                "categories": categories,
                "title": "Edit Product",
            })

        if Product.objects.filter(slug=slug).exclude(pk=product.pk).exists():
            messages.error(request, "Another product already uses this slug.")
            return render_admin(request, "dashboard/product_form.html", {
                "product": product,
                "categories": categories,
                "title": "Edit Product",
            })

        try:
            price = Decimal(price_raw)
            stock = int(stock_raw)
        except (InvalidOperation, ValueError):
            messages.error(request, "Price and stock must be valid numbers.")
            return render_admin(request, "dashboard/product_form.html", {
                "product": product,
                "categories": categories,
                "title": "Edit Product",
            })

        product.category_id = category_id
        product.name = name
        product.slug = slug
        product.description = description
        product.price = price
        product.stock = stock
        product.is_active = is_active
        if request.FILES.get("image"):
            product.image = request.FILES["image"]
        product.save()

        for img in request.FILES.getlist("gallery_images"):
            ProductImage.objects.create(product=product, image=img)

        messages.success(request, "Product updated.")
        return redirect("dashboard:product_list")

    return render_admin(request, "dashboard/product_form.html", {
        "product": product,
        "categories": categories,
        "title": "Edit Product",
    })


@staff_member_required(login_url=LOGIN_URL)
def product_delete(request, pk):
    product = get_object_or_404(Product, pk=pk)
    if request.method == "POST":
        try:
            product.delete()
            messages.success(request, "Product deleted.")
        except ProtectedError:
            messages.error(request, "Cannot delete this product because it is part of an existing order.")
    return redirect("dashboard:product_list")


@staff_member_required(login_url=LOGIN_URL)
def product_image_delete(request, pk):
    image = get_object_or_404(ProductImage, pk=pk)
    product_id = image.product_id
    if request.method == "POST":
        image.delete()
        messages.success(request, "Gallery image deleted.")
    return redirect("dashboard:product_edit", pk=product_id)


# ---------- Orders ----------

@staff_member_required(login_url=LOGIN_URL)
def order_list(request):
    status_filter = request.GET.get("status", "").strip()
    orders = Order.objects.select_related("user").all()
    if status_filter in dict(Order.Status.choices):
        orders = orders.filter(status=status_filter)

    return render_admin(request, "dashboard/orders.html", {
        "orders": orders,
        "status_filter": status_filter,
        "status_choices": Order.Status.choices,
    })


@staff_member_required(login_url=LOGIN_URL)
def order_detail(request, pk):
    order = get_object_or_404(
        Order.objects.select_related("user").prefetch_related("items__product", "payments"),
        pk=pk,
    )

    if request.method == "POST":
        status = request.POST.get("status", order.status)
        payment_status = request.POST.get("payment_status", order.payment_status)
        full_name = request.POST.get("full_name", "").strip()
        phone = request.POST.get("phone", "").strip()
        address = request.POST.get("address", "").strip()

        if status in dict(Order.Status.choices):
            order.status = status
        if payment_status in dict(Order.PaymentStatus.choices):
            order.payment_status = payment_status
        if full_name:
            order.full_name = full_name
        if phone:
            order.phone = phone
        if address:
            order.address = address

        order.save()
        messages.success(request, f"Order {order.order_number} updated.")
        return redirect("dashboard:order_detail", pk=order.pk)

    return render_admin(request, "dashboard/order_detail.html", {
        "order": order,
        "items": order.items.all(),
        "payments": order.payments.all(),
        "status_choices": Order.Status.choices,
        "payment_status_choices": Order.PaymentStatus.choices,
    })