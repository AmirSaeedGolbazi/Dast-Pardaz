from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.shortcuts import render, redirect
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST
from .models import User, ArtisanProfile, OTPCode
from .forms import (
    PhoneSignupForm, OTPVerifyForm,
    PhoneLoginForm, PhoneOTPLoginForm,
    ProfileEditForm,
)
from .sms import send_otp_sms


@never_cache
def signup_view(request):
    if request.user.is_authenticated:
        return redirect('accounts:dashboard')

    if request.method == 'POST':
        form = PhoneSignupForm(request.POST)
        if form.is_valid():
            phone = form.cleaned_data['phone']
            role = form.cleaned_data['role']
            allowed, wait_sec = OTPCode.can_request_new(phone, OTPCode.Purpose.SIGNUP)
            if not allowed:
                messages.warning(request, f'لطفاً {wait_sec} ثانیه دیگر برای دریافت کد مجدد تلاش کنید.')
            else:
                otp = OTPCode.generate(phone, OTPCode.Purpose.SIGNUP)
                send_otp_sms(phone, otp.code, 'signup')
                request.session['signup_phone'] = phone
                request.session['signup_role'] = role
                messages.success(request, f'کد تأیید به شماره {phone} ارسال شد.')
                return redirect('accounts:signup_verify')
    else:
        form = PhoneSignupForm()

    return render(request, 'accounts/signup_phone.html', {'form': form})


@never_cache
def signup_verify_view(request):
    phone = request.session.get('signup_phone')
    role = request.session.get('signup_role', User.Role.BUYER)

    if not phone:
        messages.error(request, 'ابتدا شماره موبایل خود را وارد کنید.')
        return redirect('accounts:signup')

    if request.method == 'POST':
        form = OTPVerifyForm(request.POST)
        if form.is_valid():
            code = form.cleaned_data['code']
            if OTPCode.verify(phone, code, OTPCode.Purpose.SIGNUP):
                with transaction.atomic():
                    user = User.objects.filter(username=phone).first()
                    if not user:
                        user = User.objects.create_user(
                            username=phone,
                            phone=phone,
                            role=role,
                            is_verified=True,
                        )
                        user.set_unusable_password()
                        user.save()
                    if role == User.Role.ARTISAN:
                        ArtisanProfile.objects.get_or_create(user=user)

                login(request, user)
                request.session.pop('signup_phone', None)
                request.session.pop('signup_role', None)
                messages.success(request, 'به دست پرداز خوش آمدید!')
                return redirect('accounts:dashboard')
            form.add_error('code', 'کد اشتباه، منقضی یا بیش از حد مجاز تلاش شده است.')
    else:
        form = OTPVerifyForm()

    return render(request, 'accounts/signup_verify.html', {
        'form': form,
        'phone': phone,
        'role': role,
    })


@never_cache
@require_POST
def resend_otp_view(request):
    purpose = request.POST.get('purpose') or request.GET.get('purpose', OTPCode.Purpose.SIGNUP)
    if purpose not in (OTPCode.Purpose.SIGNUP, OTPCode.Purpose.LOGIN):
        purpose = OTPCode.Purpose.SIGNUP

    phone = request.session.get('signup_phone') if purpose == OTPCode.Purpose.SIGNUP else request.session.get('login_phone')
    if not phone:
        phone = request.session.get('signup_phone') or request.session.get('login_phone')

    if not phone:
        messages.error(request, 'شماره موبایل یافت نشد.')
        return redirect('accounts:signup')

    allowed, wait_sec = OTPCode.can_request_new(phone, purpose)
    if not allowed:
        messages.warning(request, f'لطفاً {wait_sec} ثانیه دیگر دوباره تلاش کنید.')
    else:
        otp = OTPCode.generate(phone, purpose)
        send_otp_sms(phone, otp.code, purpose)
        messages.success(request, 'کد جدید ارسال شد.')

    if purpose == OTPCode.Purpose.SIGNUP:
        return redirect('accounts:signup_verify')
    return redirect('accounts:login_otp_verify')


@never_cache
def login_view(request):
    if request.user.is_authenticated:
        return redirect('accounts:dashboard')

    if request.method == 'POST':
        form = PhoneLoginForm(request.POST)
        if form.is_valid():
            user = form.cleaned_data['user']
            login(request, user)
            messages.success(request, 'خوش آمدید!')
            if not user.profile_is_complete and request.GET.get('skip') != '1':
                messages.info(request, 'لطفاً اطلاعات خود را تکمیل کنید.')
                return redirect('accounts:profile_edit')
            return redirect('accounts:dashboard')
    else:
        form = PhoneLoginForm()

    return render(request, 'accounts/login.html', {'form': form})


@never_cache
def login_otp_view(request):
    if request.user.is_authenticated:
        return redirect('accounts:dashboard')

    if request.method == 'POST':
        form = PhoneOTPLoginForm(request.POST)
        if form.is_valid():
            phone = form.cleaned_data['phone']
            user = User.objects.filter(username=phone).first() or User.objects.filter(phone=phone).first()
            if not user:
                form.add_error('phone', 'کاربری با این شماره یافت نشد. ابتدا ثبت‌نام کنید.')
            else:
                allowed, wait_sec = OTPCode.can_request_new(phone, OTPCode.Purpose.LOGIN)
                if not allowed:
                    messages.warning(request, f'لطفاً {wait_sec} ثانیه دیگر دوباره تلاش کنید.')
                else:
                    otp = OTPCode.generate(phone, OTPCode.Purpose.LOGIN)
                    send_otp_sms(phone, otp.code, 'login')
                    request.session['login_phone'] = phone
                    messages.success(request, 'کد ورود ارسال شد.')
                    return redirect('accounts:login_otp_verify')
    else:
        form = PhoneOTPLoginForm()

    return render(request, 'accounts/login_otp_phone.html', {'form': form})


@never_cache
def login_otp_verify_view(request):
    phone = request.session.get('login_phone')
    if not phone:
        return redirect('accounts:login_otp')

    if request.method == 'POST':
        form = OTPVerifyForm(request.POST)
        if form.is_valid():
            code = form.cleaned_data['code']
            if OTPCode.verify(phone, code, OTPCode.Purpose.LOGIN):
                user = User.objects.filter(username=phone).first() or User.objects.filter(phone=phone).first()
                if not user:
                    messages.error(request, 'حساب کاربری یافت نشد.')
                    return redirect('accounts:login_otp')
                login(request, user)
                request.session.pop('login_phone', None)
                messages.success(request, 'خوش آمدید!')
                if not user.profile_is_complete:
                    messages.info(request, 'لطفاً اطلاعات خود را تکمیل کنید.')
                    return redirect('accounts:profile_edit')
                return redirect('accounts:dashboard')
            form.add_error('code', 'کد اشتباه، منقضی یا بیش از حد مجاز تلاش شده است.')
    else:
        form = OTPVerifyForm()

    return render(request, 'accounts/login_otp_verify.html', {
        'form': form,
        'phone': phone,
    })


@require_POST
def logout_view(request):
    logout(request)
    messages.info(request, 'با موفقیت خارج شدید.')
    return redirect('accounts:login')


@login_required
def profile_edit_view(request):
    if request.method == 'POST':
        form = ProfileEditForm(request.POST, instance=request.user)
        if form.is_valid():
            user = form.save()
            messages.success(request, 'اطلاعات با موفقیت ذخیره شد.')
            if form.cleaned_data.get('new_password'):
                login(request, user)
            return redirect('accounts:dashboard')
    else:
        form = ProfileEditForm(instance=request.user)

    return render(request, 'accounts/profile_edit.html', {
        'form': form,
        'has_password': request.user.has_usable_password(),
        'profile_is_complete': request.user.profile_is_complete,
    })


@login_required
def dashboard(request):
    context = {
        'user': request.user,
        'has_password': request.user.has_usable_password(),
        'profile_is_complete': request.user.profile_is_complete,
        'missing_fields': request.user.missing_profile_fields,
    }
    return render(request, 'accounts/dashboard.html', context)


def home(request):
    from categories.models import CraftCategory
    from orders.models import Order

    context = {
        'categories': CraftCategory.objects.filter(is_active=True)[:8],
        'recent_orders_count': Order.objects.count(),
    }
    return render(request, 'home.html', context)
