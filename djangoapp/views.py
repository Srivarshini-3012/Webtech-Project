from functools import wraps
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.hashers import check_password, make_password
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import Avg, Count, ProtectedError, Q, Sum
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST
from django.views.generic import DetailView, ListView, TemplateView

from .forms import (
    CategoryForm,
    ContactForm,
    OrderBookingForm,
    ProductForm,
    ProductReviewForm,
    SignUpForm,
    UserProfileForm,
)
from .models import (
    Category,
    ContactMessage,
    Order,
    Product,
    ProductDelivery,
    ProductReview,
    UserProfile,
    Wishlist,
)
from .services import lookup_indian_pincode


def role_required(role):
    """Server-side RBAC decorator restricting views to 'buyer', 'seller', or 'admin'."""

    def decorator(view_func):
        @wraps(view_func)
        @login_required(login_url='login')
        def wrapper(request, *args, **kwargs):
            default_role = 'admin' if (request.user.is_superuser or request.user.is_staff) else 'buyer'
            profile, _ = UserProfile.objects.get_or_create(
                user=request.user,
                defaults={'role': default_role},
            )
            if (request.user.is_superuser or request.user.is_staff) and profile.role != 'admin':
                profile.role = 'admin'
                profile.save(update_fields=['role'])

            if profile.role != role:
                messages.error(
                    request,
                    f"Access restricted: this section is only available to {role.title()} accounts.",
                )
                return redirect('home')
            return view_func(request, *args, **kwargs)

        return wrapper

    return decorator


class HomeView(TemplateView):
    """Class-based home view displaying featured categories, recent listings, and stats."""

    template_name = 'djangoapp/index.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['featured_products'] = (
            Product.objects.filter(status='available')
            .select_related('category', 'seller')
            .order_by('-created_at')[:4]
        )
        context['categories'] = Category.objects.annotate(
            available_count=Count('products', filter=Q(products__status='available'))
        )
        context['stats'] = {
            'available_listings': Product.objects.filter(status='available').count(),
            'total_sellers': UserProfile.objects.filter(role='seller').count(),
            'completed_orders': Order.objects.count(),
        }
        return context


class ProductListView(ListView):
    """Class-based paginated product catalog with server-side search and filtering."""

    model = Product
    template_name = 'djangoapp/products.html'
    context_object_name = 'products'
    paginate_by = 4

    def get_queryset(self):
        queryset = (
            Product.objects.select_related('seller', 'category')
            .prefetch_related('delivery_options')
            .annotate(
                avg_rating=Avg('reviews__rating'),
                review_count=Count('reviews', distinct=True),
            )
        )

        q = self.request.GET.get('q', '').strip()
        category_slug = self.request.GET.get('category', '').strip()
        condition = self.request.GET.get('condition', '').strip()
        status = self.request.GET.get('status', '').strip()
        max_price = self.request.GET.get('max_price', '').strip()
        sort = self.request.GET.get('sort', 'newest').strip()

        if q:
            queryset = queryset.filter(
                Q(product_name__icontains=q)
                | Q(description__icontains=q)
                | Q(location__icontains=q)
                | Q(seller__username__icontains=q)
                | Q(category__name__icontains=q)
            )
        if category_slug and category_slug != 'all':
            queryset = queryset.filter(category__slug=category_slug)
        if condition and condition != 'all':
            queryset = queryset.filter(condition=condition)
        if status and status != 'all':
            queryset = queryset.filter(status=status)
        if max_price:
            try:
                price_limit = float(max_price)
                if price_limit > 0:
                    queryset = queryset.filter(price__lte=price_limit)
            except ValueError:
                pass

        if sort == 'price_asc':
            queryset = queryset.order_by('price', '-created_at')
        elif sort == 'price_desc':
            queryset = queryset.order_by('-price', '-created_at')
        else:
            queryset = queryset.order_by('-created_at', '-id')

        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['categories'] = Category.objects.all()
        context['condition_choices'] = Product.CONDITION_CHOICES
        context['status_choices'] = Product.STATUS_CHOICES

        user_role = None
        wishlist_items = Wishlist.objects.none()
        wishlist_ids = []

        if self.request.user.is_authenticated:
            profile = UserProfile.objects.filter(user=self.request.user).first()
            if profile:
                user_role = profile.role
            if user_role == 'buyer':
                wishlist_items = Wishlist.objects.filter(
                    user=self.request.user
                ).select_related('product', 'product__category')
                wishlist_ids = list(wishlist_items.values_list('product_id', flat=True))

        query_params = self.request.GET.copy()
        query_params.pop('page', None)

        context.update({
            'user_role': user_role,
            'wishlist_items': wishlist_items,
            'wishlist_ids': wishlist_ids,
            'filter_q': self.request.GET.get('q', ''),
            'filter_category': self.request.GET.get('category', 'all'),
            'filter_condition': self.request.GET.get('condition', 'all'),
            'filter_status': self.request.GET.get('status', 'all'),
            'filter_max_price': self.request.GET.get('max_price', ''),
            'filter_sort': self.request.GET.get('sort', 'newest'),
            'query_string': query_params.urlencode(),
        })
        return context


class ProductDetailView(DetailView):
    """Detailed product page with delivery methods and buyer reviews."""

    model = Product
    template_name = 'djangoapp/product_detail.html'
    context_object_name = 'product'
    pk_url_kwarg = 'product_id'

    def get_queryset(self):
        return Product.objects.select_related('seller', 'seller__userprofile', 'category').prefetch_related(
            'delivery_options', 'reviews__user'
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        product = self.object
        reviews = product.reviews.select_related('user').all()
        avg_data = reviews.aggregate(avg_rating=Avg('rating'))

        user_role = None
        in_wishlist = False
        existing_review = None

        if self.request.user.is_authenticated:
            profile = UserProfile.objects.filter(user=self.request.user).first()
            user_role = profile.role if profile else None
            if user_role == 'buyer':
                in_wishlist = Wishlist.objects.filter(
                    user=self.request.user, product=product
                ).exists()
                existing_review = ProductReview.objects.filter(
                    user=self.request.user, product=product
                ).first()

        review_form = ProductReviewForm(instance=existing_review) if existing_review else ProductReviewForm()

        context.update({
            'reviews': reviews,
            'avg_rating': avg_data['avg_rating'],
            'user_role': user_role,
            'in_wishlist': in_wishlist,
            'existing_review': existing_review,
            'review_form': review_form,
        })
        return context


class SellerDetailView(DetailView):
    """Public profile and catalog of a specific seller."""

    model = User
    template_name = 'djangoapp/seller_detail.html'
    context_object_name = 'seller'
    pk_url_kwarg = 'seller_id'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        seller = self.object
        seller_products = (
            Product.objects.filter(seller=seller)
            .select_related('category')
            .order_by('-created_at')
        )
        seller_profile = UserProfile.objects.filter(user=seller).first()
        rating_summary = ProductReview.objects.filter(product__seller=seller).aggregate(
            avg_rating=Avg('rating'),
            total_reviews=Count('id'),
        )
        context.update({
            'seller_profile': seller_profile,
            'seller_name': seller.get_full_name() or seller.username,
            'products': seller_products,
            'rating_summary': rating_summary,
        })
        return context


class SupportView(TemplateView):
    """Help, safety tips, and Indian courier PIN code lookup widget."""

    template_name = 'djangoapp/support.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['sample_pincode'] = lookup_indian_pincode('560001')
        return context


def signup(request):
    """Register a new Buyer or Seller with profile and security question."""
    if request.user.is_authenticated:
        return redirect('home')

    if request.method == 'POST':
        form = SignUpForm(request.POST)
        if form.is_valid():
            with transaction.atomic():
                user = form.save(commit=False)
                user.first_name = form.cleaned_data['first_name']
                user.last_name = form.cleaned_data.get('last_name', '')
                user.email = form.cleaned_data['email']
                user.save()

                role = form.cleaned_data['role']
                UserProfile.objects.create(
                    user=user,
                    role=role,
                    phone=form.cleaned_data.get('phone', ''),
                    city=form.cleaned_data.get('city', ''),
                    security_question=form.cleaned_data['security_question'],
                    security_answer=make_password(
                        form.cleaned_data['security_answer'].casefold()
                    ),
                )

            login(request, user)
            messages.success(request, f"Welcome to ReCircle, {user.username}! Your {role} account is ready.")
            return redirect('seller_dashboard' if role == 'seller' else 'buyer_dashboard')
    else:
        form = SignUpForm()

    return render(request, 'djangoapp/signup.html', {'form': form})


def user_login(request):
    """Authenticate user and enforce selected role matching stored UserProfile role."""
    if request.user.is_authenticated:
        return redirect('home')

    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        password = request.POST.get('password', '')
        selected_role = request.POST.get('role', '')

        if selected_role not in ['buyer', 'seller', 'admin']:
            messages.error(request, "Please select Buyer, Seller, or Owner / Admin.")
            return render(request, 'djangoapp/login.html')

        user = authenticate(request, username=username, password=password)
        if user is None and username:
            matched_user = User.objects.filter(username__iexact=username).first()
            if matched_user:
                user = authenticate(request, username=matched_user.username, password=password)
        if user is not None:
            default_role = 'admin' if (user.is_superuser or user.is_staff) else 'buyer'
            profile, _ = UserProfile.objects.get_or_create(
                user=user,
                defaults={'role': default_role},
            )
            if (user.is_superuser or user.is_staff) and profile.role != 'admin':
                profile.role = 'admin'
                profile.save(update_fields=['role'])

            if profile.role != selected_role:
                messages.error(
                    request,
                    f"This account is registered as {profile.get_role_display()}. Please select {profile.get_role_display()} to continue.",
                )
                return render(request, 'djangoapp/login.html')

            login(request, user)
            messages.success(request, f"Welcome back, {user.username}!")
            if profile.role == 'admin':
                return redirect('owner_dashboard')
            return redirect('seller_dashboard' if profile.role == 'seller' else 'buyer_dashboard')

        messages.error(request, "Invalid username or password.")

    return render(request, 'djangoapp/login.html')


@login_required(login_url='login')
@require_POST
def user_logout(request):
    """Log out the current user via POST."""
    logout(request)
    messages.success(request, "You have been logged out safely.")
    return redirect('home')


def forgot_password(request):
    """Security-question based password recovery without requiring SMTP email."""
    context = {}

    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        action = request.POST.get('action')
        user = User.objects.filter(username=username).first()

        if not user:
            context['error'] = "Username not found."
        else:
            profile = UserProfile.objects.filter(user=user).first()
            if not profile or not profile.security_question:
                context['error'] = "No security question is registered for this account."
            elif action == 'show_question':
                context['username'] = username
                context['question'] = profile.get_security_question_display()
            elif action == 'reset_password':
                answer = request.POST.get('security_answer', '').strip()
                new_password = request.POST.get('new_password', '')
                confirm_password = request.POST.get('confirm_password', '')

                context['username'] = username
                context['question'] = profile.get_security_question_display()

                if not check_password(answer.casefold(), profile.security_answer):
                    context['error'] = "Incorrect security answer."
                elif new_password != confirm_password:
                    context['error'] = "New password and confirmation do not match."
                else:
                    try:
                        validate_password(new_password, user=user)
                        user.set_password(new_password)
                        user.save()
                        return render(request, 'djangoapp/password_reset_success.html')
                    except ValidationError as exc:
                        context['error'] = " ".join(exc.messages)

    return render(request, 'djangoapp/forgot_password.html', context)


@role_required('buyer')
def buyer_dashboard(request):
    """Buyer workspace showing session visit counter, cookie timestamp, orders, and wishlist."""
    request.session['visit_count'] = request.session.get('visit_count', 0) + 1
    last_visit = request.COOKIES.get('last_visit')

    orders = (
        Order.objects.filter(buyer=request.user)
        .select_related('product', 'product__seller', 'product__category', 'delivery_option')
        .order_by('-booked_at')
    )
    wishlist_items = (
        Wishlist.objects.filter(user=request.user)
        .select_related('product', 'product__category')
        .order_by('-added_at')
    )
    available_products = (
        Product.objects.filter(status='available')
        .select_related('category', 'seller')
        .order_by('-created_at')[:6]
    )

    selected_product = None
    product_id = request.GET.get('buy')
    if product_id:
        selected_product = get_object_or_404(Product, id=product_id)
        if selected_product.status != 'available':
            messages.error(request, "Sorry, this product has already been booked.")
            selected_product = None

    context = {
        'orders': orders,
        'wishlist_items': wishlist_items,
        'products': available_products,
        'selected_product': selected_product,
        'visit_count': request.session['visit_count'],
        'last_visit': last_visit,
    }

    response = render(request, 'djangoapp/buyer_dashboard.html', context)
    response.set_cookie(
        'last_visit',
        timezone.localtime(timezone.now()).strftime('%d-%m-%Y %H:%M:%S'),
        max_age=60 * 60 * 24 * 30,
    )
    return response


@role_required('seller')
def seller_dashboard(request):
    """Seller workspace showing listings, incoming orders, and summary metrics."""
    status_filter = request.GET.get('status', 'all')
    product_qs = (
        Product.objects.filter(seller=request.user)
        .select_related('category')
        .prefetch_related('delivery_options')
    )

    if status_filter in ['available', 'booked', 'sold']:
        product_qs = product_qs.filter(status=status_filter)

    incoming_orders = (
        Order.objects.filter(product__seller=request.user)
        .select_related('product', 'buyer', 'delivery_option')
        .order_by('-booked_at')
    )

    summary = Product.objects.filter(seller=request.user).aggregate(
        total=Count('id'),
        available=Count('id', filter=Q(status='available')),
        booked=Count('id', filter=Q(status='booked')),
        sold=Count('id', filter=Q(status='sold')),
        potential_value=Sum('price'),
    )

    return render(
        request,
        'djangoapp/seller_dashboard.html',
        {
            'products': product_qs,
            'incoming_orders': incoming_orders,
            'summary': summary,
            'status_filter': status_filter,
        },
    )


@require_POST
@role_required('buyer')
def wishlist_action(request, product_id):
    """AJAX Fetch endpoint to add or remove a product from the buyer's Wishlist."""
    product = get_object_or_404(Product, id=product_id)
    action = request.POST.get('action')

    if action == 'add':
        Wishlist.objects.get_or_create(user=request.user, product=product)
        return JsonResponse({
            'success': True,
            'added': True,
            'product_id': product.id,
            'product_name': product.product_name,
            'message': 'Product added to wishlist.',
        })

    if action == 'remove':
        Wishlist.objects.filter(user=request.user, product=product).delete()
        return JsonResponse({
            'success': True,
            'added': False,
            'product_id': product.id,
            'product_name': product.product_name,
            'message': 'Product removed from wishlist.',
        })

    return JsonResponse({'success': False, 'message': 'Invalid wishlist action.'}, status=400)


@role_required('buyer')
def book_product(request, product_id):
    """Book an available product using OrderBookingForm and an atomic row lock."""
    product = get_object_or_404(
        Product.objects.select_related('seller', 'category').prefetch_related('delivery_options'),
        id=product_id,
    )

    if request.method == 'POST':
        form = OrderBookingForm(request.POST, product=product)
        if form.is_valid():
            with transaction.atomic():
                locked_product = get_object_or_404(
                    Product.objects.select_for_update(),
                    id=product_id,
                )
                if locked_product.status != 'available':
                    messages.error(request, "Sorry! This product has already been booked.")
                    return redirect('products')

                order = form.save(commit=False)
                order.product = locked_product
                order.buyer = request.user
                order.total_amount = locked_product.price
                order.order_status = 'confirmed'
                order.save()

                locked_product.status = 'booked'
                locked_product.save()

            return render(
                request,
                'djangoapp/order_confirmation.html',
                {'product': locked_product, 'order': order},
            )
    else:
        if product.status != 'available':
            messages.error(request, "This product is no longer available for booking.")
            return redirect('products')

        profile = UserProfile.objects.filter(user=request.user).first()
        initial = {
            'buyer_name': request.user.get_full_name() or request.user.username,
            'buyer_phone': profile.phone if profile else '',
            'buyer_address': profile.city if profile else '',
        }
        form = OrderBookingForm(initial=initial, product=product)

    return render(
        request,
        'djangoapp/book_product.html',
        {'product': product, 'form': form},
    )


@require_POST
@role_required('buyer')
def cancel_order(request, order_id):
    """Cancel a confirmed booking (deletes Order record and restores Product to available)."""
    with transaction.atomic():
        order = get_object_or_404(
            Order.objects.select_for_update(),
            id=order_id,
            buyer=request.user,
        )
        if order.order_status != 'confirmed':
            messages.error(request, "Completed orders cannot be cancelled.")
            return redirect('buyer_dashboard')

        product = order.product
        order.delete()
        product.status = 'available'
        product.save()

    messages.success(request, f"Booking for '{product.product_name}' has been cancelled and the item is available again.")
    return redirect('buyer_dashboard')


@require_POST
@role_required('seller')
def complete_order(request, order_id):
    """Seller marks a confirmed order as completed and the product as sold."""
    with transaction.atomic():
        order = get_object_or_404(
            Order.objects.select_for_update(),
            id=order_id,
            product__seller=request.user,
        )
        order.order_status = 'completed'
        order.save()
        order.product.status = 'sold'
        order.product.save()

    messages.success(request, f"Order #{order.id} marked as completed!")
    return redirect('seller_dashboard')


@role_required('seller')
def sell(request):
    """Create a new product listing using ProductForm and junction table entries."""
    if request.method == 'POST':
        form = ProductForm(request.POST, request.FILES, seller=request.user)
        if form.is_valid():
            with transaction.atomic():
                product = form.save(commit=False)
                product.seller = request.user
                product.save()
                for option in form.cleaned_data['delivery_options']:
                    ProductDelivery.objects.create(product=product, delivery_option=option)

            messages.success(request, f"Listing '{product.product_name}' published successfully!")
            return redirect('seller_dashboard')
    else:
        profile = UserProfile.objects.filter(user=request.user).first()
        form = ProductForm(
            seller=request.user,
            initial={'location': profile.city if profile else ''},
        )

    return render(request, 'djangoapp/sell.html', {'form': form})


@role_required('seller')
def edit_product(request, product_id):
    """Update an existing listing owned by the logged-in seller."""
    product = get_object_or_404(Product, id=product_id, seller=request.user)

    if request.method == 'POST':
        form = ProductForm(request.POST, request.FILES, instance=product, seller=request.user)
        if form.is_valid():
            with transaction.atomic():
                updated_product = form.save()
                selected_options = form.cleaned_data['delivery_options']
                ProductDelivery.objects.filter(product=updated_product).exclude(
                    delivery_option__in=selected_options
                ).delete()
                for option in selected_options:
                    ProductDelivery.objects.get_or_create(
                        product=updated_product,
                        delivery_option=option,
                    )

            messages.success(request, f"Listing '{updated_product.product_name}' updated successfully!")
            return redirect('seller_dashboard')
    else:
        form = ProductForm(instance=product, seller=request.user)

    return render(request, 'djangoapp/edit_product.html', {'form': form, 'product': product})


@require_POST
@role_required('seller')
def delete_product(request, product_id):
    """Delete a seller's listing when no confirmed order is attached."""
    product = get_object_or_404(Product, id=product_id, seller=request.user)
    if product.status == 'booked' and hasattr(product, 'order'):
        messages.error(
            request,
            "Cannot delete a listing with an active booking. Complete or wait for cancellation first.",
        )
        return redirect('seller_dashboard')

    name = product.product_name
    product.delete()
    messages.success(request, f"Listing '{name}' was deleted.")
    return redirect('seller_dashboard')


@require_POST
@role_required('buyer')
def submit_review(request, product_id):
    """Create or update a buyer's review for a product."""
    product = get_object_or_404(Product, id=product_id)
    if product.seller == request.user:
        messages.error(request, "You cannot review your own listing.")
        return redirect('product_detail', product_id=product.id)

    existing = ProductReview.objects.filter(user=request.user, product=product).first()
    form = ProductReviewForm(request.POST, instance=existing)
    if form.is_valid():
        review = form.save(commit=False)
        review.user = request.user
        review.product = product
        review.save()
        action_word = "updated" if existing else "posted"
        messages.success(request, f"Your review has been {action_word}.")
    else:
        for err in form.errors.values():
            messages.error(request, " ".join(err))

    return redirect('product_detail', product_id=product.id)


@require_POST
@role_required('buyer')
def delete_review(request, review_id):
    """Delete the logged-in buyer's own review."""
    review = get_object_or_404(ProductReview, id=review_id, user=request.user)
    product_id = review.product_id
    review.delete()
    messages.success(request, "Your review has been removed.")
    return redirect('product_detail', product_id=product_id)


def contact(request):
    """Contact Us form backed by ContactForm and ContactMessage model."""
    if request.method == 'POST':
        form = ContactForm(request.POST)
        if form.is_valid():
            msg = form.save(commit=False)
            if request.user.is_authenticated:
                msg.user = request.user
            msg.save()
            messages.success(request, "Thank you! Your message has been saved and our team will reply soon.")
            return redirect('contact')
    else:
        initial = {}
        if request.user.is_authenticated:
            initial = {
                'name': request.user.get_full_name() or request.user.username,
                'email': request.user.email,
            }
        form = ContactForm(initial=initial)

    return render(request, 'djangoapp/contact.html', {'form': form})


@login_required(login_url='login')
def edit_profile(request):
    """Edit logged-in user's details, phone/city, avatar choice, and profile picture."""
    profile, _ = UserProfile.objects.get_or_create(
        user=request.user,
        defaults={'role': 'buyer'},
    )

    if request.method == 'POST':
        form = UserProfileForm(request.POST, request.FILES, instance=profile, user=request.user)
        if form.is_valid():
            with transaction.atomic():
                request.user.first_name = form.cleaned_data['first_name']
                request.user.last_name = form.cleaned_data.get('last_name', '')
                request.user.email = form.cleaned_data['email']
                request.user.save()
                form.save()

            messages.success(request, "Profile updated successfully!")
            if profile.role == 'admin':
                return redirect('owner_dashboard')
            return redirect('seller_dashboard' if profile.role == 'seller' else 'buyer_dashboard')
    else:
        form = UserProfileForm(instance=profile, user=request.user)

    return render(
        request,
        'djangoapp/edit_profile.html',
        {'form': form, 'profile': profile},
    )


@require_GET
def product_search_api(request):
    """JSON Fetch API endpoint returning live filtered products."""
    q = request.GET.get('q', '').strip()
    category_slug = request.GET.get('category', '').strip()

    qs = Product.objects.select_related('category', 'seller')
    if q:
        qs = qs.filter(
            Q(product_name__icontains=q)
            | Q(location__icontains=q)
            | Q(category__name__icontains=q)
        )
    if category_slug and category_slug != 'all':
        qs = qs.filter(category__slug=category_slug)

    results = [
        {
            'id': p.id,
            'product_name': p.product_name,
            'category': p.category.name,
            'condition': p.get_condition_display(),
            'price': str(p.price),
            'location': p.location,
            'status': p.status,
            'seller': p.seller_display_name,
        }
        for p in qs[:12]
    ]
    return JsonResponse({'count': len(results), 'results': results})


@require_GET
def pincode_lookup_api(request):
    """AJAX JSON endpoint consuming the India Post API for Indian courier PIN codes."""
    code = request.GET.get('code', '').strip()
    data = lookup_indian_pincode(code)
    status_code = 200 if data.get('success') else 400
    return JsonResponse(data, status=status_code)


# =========================================================
# OWNER / ADMIN CONTROL CENTER
# =========================================================

@role_required('admin')
def owner_dashboard(request):
    """Site owner control panel to oversee users, categories, products, orders, reviews, and support."""
    q = request.GET.get('q', '').strip()
    status_filter = request.GET.get('status', 'all').strip()

    products_qs = Product.objects.select_related('seller', 'category').order_by('-created_at')
    if q:
        products_qs = products_qs.filter(
            Q(product_name__icontains=q)
            | Q(seller__username__icontains=q)
            | Q(location__icontains=q)
        )
    if status_filter in ['available', 'booked', 'sold']:
        products_qs = products_qs.filter(status=status_filter)

    users_qs = User.objects.select_related('userprofile').order_by('-date_joined')
    categories_qs = Category.objects.annotate(product_count=Count('products')).order_by('name')
    orders_qs = Order.objects.select_related(
        'product', 'product__seller', 'buyer', 'delivery_option'
    ).order_by('-booked_at')
    contact_qs = ContactMessage.objects.select_related('user').order_by('-submitted_at')
    reviews_qs = ProductReview.objects.select_related('user', 'product').order_by('-created_at')

    overview = {
        'total_users': users_qs.count(),
        'buyers': UserProfile.objects.filter(role='buyer').count(),
        'sellers': UserProfile.objects.filter(role='seller').count(),
        'total_products': Product.objects.count(),
        'available_products': Product.objects.filter(status='available').count(),
        'booked_products': Product.objects.filter(status='booked').count(),
        'sold_products': Product.objects.filter(status='sold').count(),
        'total_orders': orders_qs.count(),
        'order_volume': orders_qs.aggregate(total=Sum('total_amount'))['total'] or 0,
        'open_messages': contact_qs.filter(status='open').count(),
        'total_reviews': reviews_qs.count(),
    }

    return render(
        request,
        'djangoapp/owner_dashboard.html',
        {
            'overview': overview,
            'users': users_qs,
            'categories': categories_qs,
            'category_form': CategoryForm(),
            'products': products_qs,
            'orders': orders_qs,
            'contact_messages': contact_qs,
            'reviews': reviews_qs,
            'filter_q': q,
            'status_filter': status_filter,
        },
    )


@require_POST
@role_required('admin')
def owner_create_category(request):
    """Owner adds a new product category."""
    form = CategoryForm(request.POST)
    if form.is_valid():
        cat = form.save()
        messages.success(request, f"Category '{cat.name}' added.")
    else:
        for err in form.errors.values():
            messages.error(request, " ".join(err))
    return redirect('owner_dashboard')


@require_POST
@role_required('admin')
def owner_delete_category(request, category_id):
    """Owner deletes an unused category (PROTECT prevents deleting categories with products)."""
    category = get_object_or_404(Category, id=category_id)
    name = category.name
    try:
        category.delete()
        messages.success(request, f"Category '{name}' deleted.")
    except (ProtectedError, IntegrityError):
        messages.error(
            request,
            f"Cannot delete '{name}' because products are currently assigned to it.",
        )
    return redirect('owner_dashboard')


@require_POST
@role_required('admin')
def owner_toggle_user(request, user_id):
    """Owner activates or suspends a buyer/seller account."""
    target = get_object_or_404(User, id=user_id)
    if target == request.user or target.is_superuser:
        messages.error(request, "You cannot suspend an owner/superuser account.")
        return redirect('owner_dashboard')

    target.is_active = not target.is_active
    target.save(update_fields=['is_active'])
    state = "activated" if target.is_active else "suspended"
    messages.success(request, f"User '{target.username}' has been {state}.")
    return redirect('owner_dashboard')


@role_required('admin')
def owner_edit_product(request, product_id):
    """Owner edits any seller's product details, image, PDF document, delivery options, or status."""
    product = get_object_or_404(Product, id=product_id)

    if request.method == 'POST':
        form = ProductForm(request.POST, request.FILES, instance=product)
        new_status = request.POST.get('status', product.status)
        if form.is_valid():
            with transaction.atomic():
                updated_product = form.save(commit=False)
                if new_status in ['available', 'booked', 'sold']:
                    updated_product.status = new_status
                updated_product.save()

                selected_options = form.cleaned_data['delivery_options']
                ProductDelivery.objects.filter(product=updated_product).exclude(
                    delivery_option__in=selected_options
                ).delete()
                for option in selected_options:
                    ProductDelivery.objects.get_or_create(
                        product=updated_product,
                        delivery_option=option,
                    )

            messages.success(request, f"Product '{updated_product.product_name}' updated by Owner.")
            return redirect('owner_dashboard')
    else:
        form = ProductForm(instance=product)

    return render(
        request,
        'djangoapp/owner_edit_product.html',
        {'form': form, 'product': product},
    )


@require_POST
@role_required('admin')
def owner_update_product_status(request, product_id):
    """Owner updates any product's availability status."""
    product = get_object_or_404(Product, id=product_id)
    new_status = request.POST.get('status', '')
    if new_status not in ['available', 'booked', 'sold']:
        messages.error(request, "Invalid product status.")
        return redirect('owner_dashboard')

    product.status = new_status
    product.save(update_fields=['status', 'updated_at'])
    messages.success(request, f"Updated '{product.product_name}' status to {product.get_status_display()}.")
    return redirect('owner_dashboard')


@require_POST
@role_required('admin')
def owner_delete_product(request, product_id):
    """Owner removes any listing from the marketplace."""
    product = get_object_or_404(Product, id=product_id)
    name = product.product_name
    product.delete()
    messages.success(request, f"Listing '{name}' was removed by Owner.")
    return redirect('owner_dashboard')


@require_POST
@role_required('admin')
def owner_update_order(request, order_id):
    """Owner completes or cancels any booking across the platform."""
    action = request.POST.get('action', '')
    with transaction.atomic():
        order = get_object_or_404(Order.objects.select_for_update(), id=order_id)
        product = order.product
        if action == 'complete':
            order.order_status = 'completed'
            order.save(update_fields=['order_status'])
            product.status = 'sold'
            product.save(update_fields=['status', 'updated_at'])
            messages.success(request, f"Order #{order.id} marked as completed.")
        elif action == 'cancel':
            order_num = order.id
            order.delete()
            product.status = 'available'
            product.save(update_fields=['status', 'updated_at'])
            messages.success(request, f"Order #{order_num} cancelled and '{product.product_name}' released.")
        else:
            messages.error(request, "Invalid order action.")
    return redirect('owner_dashboard')


@require_POST
@role_required('admin')
def owner_toggle_contact(request, message_id):
    """Owner toggles a contact inquiry between Open and Resolved."""
    msg = get_object_or_404(ContactMessage, id=message_id)
    msg.status = 'resolved' if msg.status == 'open' else 'open'
    msg.save(update_fields=['status'])
    messages.success(request, f"Inquiry #{msg.id} marked as {msg.get_status_display()}.")
    return redirect('owner_dashboard')


@require_POST
@role_required('admin')
def owner_delete_contact(request, message_id):
    """Owner deletes a contact inquiry."""
    msg = get_object_or_404(ContactMessage, id=message_id)
    msg.delete()
    messages.success(request, "Support inquiry deleted.")
    return redirect('owner_dashboard')


@require_POST
@role_required('admin')
def owner_delete_review(request, review_id):
    """Owner moderates/deletes any product review."""
    review = get_object_or_404(ProductReview, id=review_id)
    review.delete()
    messages.success(request, "Review removed by Owner.")
    return redirect('owner_dashboard')
