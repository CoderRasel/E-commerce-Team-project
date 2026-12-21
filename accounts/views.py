
import secrets
from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import (
    authenticate,
    get_user_model,
    login as auth_login,
    logout as auth_logout,
    update_session_auth_hash,
)
from django.contrib.auth.decorators import login_required
from django.contrib.auth.hashers import check_password, make_password
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.mail import send_mail
from django.db.models import Count, Q, Sum
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme

from cart.models import CartItem
from orders.models import Order

from .models import OTP, Profile


User = get_user_model()


# ====================================
# OTP HELPER FUNCTIONS
# ====================================

def generate_otp():
    return str(secrets.randbelow(900000) + 100000)


def create_and_send_otp(user, purpose):
    otp_code = generate_otp()

    # Invalidate previous OTPs
    OTP.objects.filter(
        user=user,
        purpose=purpose,
        is_used=False,
    ).update(is_used=True)

    # Save hashed OTP
    otp = OTP.objects.create(
        user=user,
        code=make_password(otp_code),
        purpose=purpose,
        expires_at=timezone.now() + timedelta(minutes=5),
    )

    if purpose == "email_verification":
        subject = "GORIBER BAZAR - Email Verification"
        heading = "Verify your email address"
    else:
        subject = "GORIBER BAZAR - Password Reset"
        heading = "Reset your password"

    message = f"""
Hello {user.username},

{heading}

Your OTP is: {otp_code}

This OTP expires in 5 minutes.

Please do not share this code with anyone.

Thank you,
GORIBER BAZAR
"""

    try:
        send_mail(
            subject,
            message,
            settings.DEFAULT_FROM_EMAIL,
            [user.email],
            fail_silently=False,
        )
    except Exception:
        otp.delete()
        raise

    return otp


def verify_otp(user, entered_code, purpose):
    otp = (
        OTP.objects.filter(
            user=user,
            purpose=purpose,
            is_used=False,
        )
        .order_by("-created_at")
        .first()
    )

    if not otp:
        return False, "OTP not found. Please request a new one."

    if otp.is_expired():
        otp.is_used = True
        otp.save(update_fields=["is_used"])
        return False, "OTP expired. Please request a new one."

    if otp.attempts >= 5:
        otp.is_used = True
        otp.save(update_fields=["is_used"])
        return False, "Too many attempts. Please request a new OTP."

    if not check_password(entered_code, otp.code):
        otp.attempts += 1
        otp.save(update_fields=["attempts"])
        return False, "Incorrect OTP. Please try again."

    otp.is_used = True
    otp.save(update_fields=["is_used"])
    return True, "OTP verified successfully."


# ====================================
# LOGIN PAGE
# ====================================
def login(request):
    if request.method == "POST":
        username_or_email = request.POST.get("username", "").strip()
        password = request.POST.get("password", "")

        if not username_or_email or not password:
            messages.error(request, "Please enter your username/email and password.")
            return redirect("login")

        user_by_email = User.objects.filter(email__iexact=username_or_email).first()
        username = user_by_email.username if user_by_email else username_or_email

        existing_user = User.objects.filter(username__iexact=username).first()
        if existing_user and not existing_user.is_active:
            messages.error(
                request,
                "Your account is not activated. Please verify your email.",
            )
            return redirect("login")

        user = authenticate(request, username=username, password=password)
        if user is not None:
            auth_login(request, user)

            if request.POST.get("remember_me"):
                request.session.set_expiry(60 * 60 * 24 * 14)  # 14 days
            else:
                request.session.set_expiry(0)  # Expire on browser close

            messages.success(request, f"Welcome back, {user.username}!")

            next_url = request.POST.get("next") or request.GET.get("next")
            if not user.is_staff and next_url and url_has_allowed_host_and_scheme(
                next_url,
                allowed_hosts={request.get_host()},
                require_https=request.is_secure(),
            ):
                return redirect(next_url)

            return redirect("dashboard:home" if user.is_staff else "profile")

        messages.error(request, "Invalid username/email or password.")

    return render(request, "accounts/login.html")
# ====================================
# SIGNUP / REGISTRATION
# ====================================

def signup(request):
    if request.user.is_authenticated:
        return redirect("home")

    if request.method == "POST":
        first_name = request.POST.get("first_name", "").strip()
        last_name = request.POST.get("last_name", "").strip()
        username = request.POST.get("username", "").strip()
        phone = request.POST.get("phone", "").strip()
        email = request.POST.get("email", "").strip().lower()
        password = request.POST.get("password") or request.POST.get("password1")
        confirm_password = (
            request.POST.get("confirm_password")
            or request.POST.get("password2")
        )

        if not all([first_name, last_name, username, phone, email, password, confirm_password]):
            messages.error(request, "Please fill in all fields.")
            return redirect("register")

        if password != confirm_password:
            messages.error(request, "Passwords do not match.")
            return redirect("register")

        if User.objects.filter(username__iexact=username).exists():
            messages.error(request, "Username already exists.")
            return redirect("register")

        if User.objects.filter(email__iexact=email).exists():
            messages.error(request, "Email already registered.")
            return redirect("register")

        user = User(
            first_name=first_name,
            last_name=last_name,
            username=username,
            email=email,
            is_active=False,
        )

        try:
            validate_password(password, user=user)
        except ValidationError as error:
            for message in error.messages:
                messages.error(request, message)
            return redirect("register")

        user.set_password(password)
        user.save()

        profile, _ = Profile.objects.get_or_create(user=user)
        profile.phone = phone
        profile.save(update_fields=["phone"])

        try:
            create_and_send_otp(user, "email_verification")
        except Exception:
            user.delete()
            messages.error(
                request,
                "Unable to send verification email. Please try again.",
            )
            return redirect("register")

        request.session["pending_email"] = user.email
        messages.success(
            request,
            "Account created! Check your email for the verification OTP.",
        )
        return redirect("verify_email")

    return render(request, "accounts/signup.html")


# ====================================
# EMAIL VERIFICATION
# ====================================

def email_v(request):
    email = request.session.get("pending_email")
    if not email:
        messages.error(request, "Please register first.")
        return redirect("register")

    user = User.objects.filter(email__iexact=email).first()
    if not user:
        request.session.pop("pending_email", None)
        return redirect("register")

    if user.is_active:
        request.session.pop("pending_email", None)
        messages.info(request, "Your email is already verified.")
        return redirect("login")

    if request.method == "POST":
        entered_code = request.POST.get("otp", "").strip()
        if not entered_code:
            messages.error(request, "Please enter your OTP.")
            return redirect("verify_email")

        success, message = verify_otp(user, entered_code, "email_verification")
        if success:
            user.is_active = True
            user.save(update_fields=["is_active"])
            request.session.pop("pending_email", None)
            messages.success(
                request,
                "Email verified successfully! You can now log in.",
            )
            return redirect("login")

        messages.error(request, message)

    return render(request, "accounts/email_otp.html", {"email": email})


# ====================================
# RESEND EMAIL VERIFICATION OTP
# ====================================

def resend_otp(request):
    if request.method != "POST":
        return redirect("verify_email")

    email = request.session.get("pending_email")
    if not email:
        messages.error(request, "Please register first.")
        return redirect("register")

    user = User.objects.filter(email__iexact=email).first()
    if not user or user.is_active:
        messages.error(request, "Account not found or already verified.")
        return redirect("login")

    try:
        create_and_send_otp(user, "email_verification")
        messages.success(request, "A new OTP has been sent to your email.")
    except Exception:
        messages.error(request, "Unable to send OTP. Please try again.")

    return redirect("verify_email")


# ====================================
# LOGOUT
# ====================================

@login_required
def logout(request):
    auth_logout(request)
    messages.success(request, "You have been logged out successfully.")
    return redirect("login")


# ====================================
# USER PROFILE
# ====================================

@login_required
def profile(request):
    profile, _ = Profile.objects.get_or_create(user=request.user)
    security_url = f"{reverse('profile')}?tab=security"

    if request.method == "POST":
        action = request.POST.get("action", "update_profile")

        if action == "change_password":
            old_password = request.POST.get("old_password", "")
            new_password1 = request.POST.get("new_password1", "")
            new_password2 = request.POST.get("new_password2", "")

            if not request.user.check_password(old_password):
                messages.error(request, "Current password is incorrect.")
                return redirect(security_url)

            if new_password1 != new_password2:
                messages.error(request, "New passwords do not match.")
                return redirect(security_url)

            try:
                validate_password(new_password1, user=request.user)
            except ValidationError as error:
                for message in error.messages:
                    messages.error(request, message)
                return redirect(security_url)

            request.user.set_password(new_password1)
            request.user.save()
            update_session_auth_hash(request, request.user)
            messages.success(request, "Password updated successfully!")
            return redirect(security_url)

        # Update profile details
        user = request.user
        email = request.POST.get("email", user.email).strip().lower()
        if email and User.objects.exclude(pk=user.pk).filter(email__iexact=email).exists():
            messages.error(request, "That email is already in use by another account.")
            return redirect("profile")

        user.first_name = request.POST.get("first_name", user.first_name).strip()
        user.last_name = request.POST.get("last_name", user.last_name).strip()
        if email:
            user.email = email
        user.save(update_fields=["first_name", "last_name", "email"])

        profile.phone = request.POST.get("phone", profile.phone)
        profile.address = request.POST.get("address", profile.address)
        profile.city = request.POST.get("city", profile.city)

        uploaded_pic = request.FILES.get("profile_pic") or request.FILES.get("profile_picture")
        if uploaded_pic:
            old_pic = profile.profile_picture
            profile.profile_picture = uploaded_pic
            if old_pic and old_pic.name != uploaded_pic.name:
                old_pic.delete(save=False)

        profile.save()
        messages.success(request, "Profile updated successfully!")
        return redirect("profile")

    user_orders = request.user.orders
    order_stats = user_orders.aggregate(
        orders_count=Count("pk"),
        running_orders=Count(
            "pk",
            filter=Q(
                status__in=(
                    Order.Status.PENDING,
                    Order.Status.CONFIRMED,
                    Order.Status.PROCESSING,
                    Order.Status.SHIPPED,
                )
            ),
        ),
        cancelled_orders=Count(
            "pk",
            filter=Q(status=Order.Status.CANCELLED),
        ),
        paid_amount=Sum(
            "total",
            filter=Q(payment_status=Order.PaymentStatus.PAID),
        ),
    )
    cart_items_count = (
        CartItem.objects.filter(cart__user=request.user).aggregate(
            quantity=Sum("quantity")
        )["quantity"]
        or 0
    )
    orders = user_orders.prefetch_related("items__product").all()

    return render(
        request,
        "accounts/profile.html",
        {
            "profile": profile,
            "orders": orders,
            "total_orders_count": order_stats["orders_count"],
            "running_orders_count": order_stats["running_orders"],
            "cancelled_orders_count": order_stats["cancelled_orders"],
            "cart_items_count": cart_items_count,
            "amount_spent": order_stats["paid_amount"] or Decimal("0.00"),
        },
    )


# ====================================
# FORGOT PASSWORD
# ====================================

def forgot_pass(request):
    if request.user.is_authenticated:
        return redirect("home")

    if request.method == "POST":
        email = request.POST.get("email", "").strip().lower()

        if not email:
            messages.error(request, "Please enter your email.")
            return redirect("forgot_password")

        user = User.objects.filter(email__iexact=email).first()
        if user and user.is_active:
            try:
                create_and_send_otp(user, "password_reset")
                request.session["reset_user_id"] = user.pk
                request.session["reset_otp_verified"] = False
            except Exception:
                messages.error(request, "Unable to send OTP. Please try again.")
                return redirect("forgot_password")

        messages.success(
            request,
            "If an active account exists with that email, "
            "a password reset OTP has been sent.",
        )
        return redirect("verify_reset_otp")

    return render(request, "accounts/forgot_pass.html")


# ====================================
# PASSWORD RESET OTP VERIFICATION
# ====================================

def resetotp(request):
    user_id = request.session.get("reset_user_id")
    if not user_id:
        messages.error(request, "Please request a password reset first.")
        return redirect("forgot_password")

    user = User.objects.filter(pk=user_id).first()
    if not user or not user.is_active:
        request.session.pop("reset_user_id", None)
        return redirect("forgot_password")

    if request.method == "POST":
        entered_code = request.POST.get("otp", "").strip()
        if not entered_code:
            messages.error(request, "Please enter your OTP.")
            return redirect("verify_reset_otp")

        success, message = verify_otp(user, entered_code, "password_reset")
        if success:
            request.session["reset_otp_verified"] = True
            messages.success(request, "OTP verified! You can now reset your password.")
            return redirect("reset_password")

        messages.error(request, message)

    return render(request, "accounts/veriify-reset_otp.html")


# ====================================
# RESEND PASSWORD RESET OTP
# ====================================

def resend_reset_otp(request):
    if request.method != "POST":
        return redirect("verify_reset_otp")

    user_id = request.session.get("reset_user_id")
    user = User.objects.filter(pk=user_id).first() if user_id else None
    if not user or not user.is_active:
        messages.error(request, "Please request a new password reset.")
        return redirect("forgot_password")

    try:
        create_and_send_otp(user, "password_reset")
        request.session["reset_otp_verified"] = False
        messages.success(request, "A new password reset OTP has been sent.")
    except Exception:
        messages.error(request, "Unable to send OTP. Please try again.")

    return render(request, "accounts/veriify-reset_otp.html", {"email": user.email})


# ====================================
# RESET PASSWORD
# ====================================

def resetpass(request):
    user_id = request.session.get("reset_user_id")
    verified = request.session.get("reset_otp_verified")

    if not user_id or not verified:
        messages.error(request, "Please verify your password reset OTP first.")
        return redirect("forgot_password")

    user = User.objects.filter(pk=user_id).first()
    if not user:
        request.session.flush()
        return redirect("forgot_password")

    if request.method == "POST":
        password = (
            request.POST.get("new_password")
            or request.POST.get("password")
            or request.POST.get("password1")
        )
        confirm_password = (
            request.POST.get("confirm_password")
            or request.POST.get("password2")
        )

        if not password or not confirm_password:
            messages.error(request, "Please fill in both password fields.")
            return redirect("reset_password")

        if password != confirm_password:
            messages.error(request, "Passwords do not match.")
            return redirect("reset_password")

        try:
            validate_password(password, user=user)
        except ValidationError as error:
            for message in error.messages:
                messages.error(request, message)
            return redirect("reset_password")

        user.set_password(password)
        user.save()

        OTP.objects.filter(
            user=user,
            purpose="password_reset",
            is_used=False,
        ).update(is_used=True)

        request.session.pop("reset_user_id", None)
        request.session.pop("reset_otp_verified", None)
        messages.success(request, "Password reset successfully! Please log in.")
        return redirect("login")

    return render(request, "accounts/reset_pass.html")

