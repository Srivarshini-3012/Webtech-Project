import re
from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User
from django.utils.text import slugify

from .models import (
    Category,
    ContactMessage,
    DeliveryOption,
    Order,
    Product,
    ProductReview,
    UserProfile,
)


def validate_clean_phone(phone):
    """Ensure a phone number contains 10 to 13 digits when provided."""
    digits = re.sub(r'\D', '', phone or '')
    if len(digits) < 10 or len(digits) > 13:
        raise forms.ValidationError("Enter a valid phone number with 10 to 13 digits.")
    return phone.strip()


class SignUpForm(UserCreationForm):
    """Registration form capturing Django User fields plus UserProfile role & recovery info."""

    first_name = forms.CharField(max_length=80, required=True, label="First Name")
    last_name = forms.CharField(max_length=80, required=False, label="Last Name")
    email = forms.EmailField(required=True, label="Email Address")
    role = forms.ChoiceField(choices=UserProfile.ROLE_CHOICES, required=True, label="Account Type")
    phone = forms.CharField(max_length=15, required=False, label="Phone Number")
    city = forms.CharField(max_length=100, required=True, label="City / Location")
    security_question = forms.ChoiceField(
        choices=[('', '-- Select a security question --')] + UserProfile.SECURITY_QUESTION_CHOICES,
        required=True,
        label="Security Question",
    )
    security_answer = forms.CharField(max_length=128, required=True, label="Security Answer")

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ('username', 'first_name', 'last_name', 'email', 'password1', 'password2')

    def clean_email(self):
        email = self.cleaned_data.get('email', '').strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("This email address is already registered.")
        return email

    def clean_phone(self):
        phone = self.cleaned_data.get('phone', '').strip()
        if phone:
            return validate_clean_phone(phone)
        return ''

    def clean_security_answer(self):
        answer = self.cleaned_data.get('security_answer', '').strip()
        if len(answer) < 2:
            raise forms.ValidationError("Security answer must be at least 2 characters.")
        return answer


class UserProfileForm(forms.ModelForm):
    """Profile editor updating both User contact fields and UserProfile media/avatar."""

    first_name = forms.CharField(max_length=80, required=True, label="Full / First Name")
    last_name = forms.CharField(max_length=80, required=False, label="Last Name")
    email = forms.EmailField(required=True, label="Email Address")

    class Meta:
        model = UserProfile
        fields = ['phone', 'city', 'avatar_type', 'profile_image']
        widgets = {
            'avatar_type': forms.RadioSelect(),
        }

    def __init__(self, *args, **kwargs):
        self.user = kwargs.pop('user', None)
        super().__init__(*args, **kwargs)
        if self.user:
            self.fields['first_name'].initial = self.user.first_name
            self.fields['last_name'].initial = self.user.last_name
            self.fields['email'].initial = self.user.email

    def clean_email(self):
        email = self.cleaned_data.get('email', '').strip().lower()
        qs = User.objects.filter(email__iexact=email)
        if self.user:
            qs = qs.exclude(pk=self.user.pk)
        if qs.exists():
            raise forms.ValidationError("Another account already uses this email address.")
        return email

    def clean_phone(self):
        phone = self.cleaned_data.get('phone', '').strip()
        if phone:
            return validate_clean_phone(phone)
        return ''

    def clean_profile_image(self):
        image = self.cleaned_data.get('profile_image')
        if image and hasattr(image, 'name'):
            ext = image.name.rsplit('.', 1)[-1].lower()
            if ext not in ['jpg', 'jpeg', 'png']:
                raise forms.ValidationError("Only JPG, JPEG and PNG images are allowed.")
            if image.size > 5 * 1024 * 1024:
                raise forms.ValidationError("Image size must not exceed 5 MB.")
        return image


class ProductForm(forms.ModelForm):
    """ModelForm for creating and updating marketplace listings with file & duplicate checks."""

    delivery_options = forms.ModelMultipleChoiceField(
        queryset=DeliveryOption.objects.all(),
        widget=forms.CheckboxSelectMultiple(),
        required=True,
        label="Delivery Options",
    )

    class Meta:
        model = Product
        fields = [
            'product_name',
            'category',
            'condition',
            'price',
            'location',
            'description',
            'product_image',
            'product_document',
            'courier_address',
        ]
        widgets = {
            'condition': forms.RadioSelect(),
            'description': forms.Textarea(attrs={'rows': 4, 'maxlength': 500}),
        }

    def __init__(self, *args, **kwargs):
        self.seller = kwargs.pop('seller', None)
        super().__init__(*args, **kwargs)
        self.fields['category'].queryset = Category.objects.all()
        self.fields['category'].empty_label = '-- Select a category --'
        if self.instance and self.instance.pk:
            self.fields['delivery_options'].initial = self.instance.delivery_options.all()

    def clean_product_name(self):
        name = self.cleaned_data.get('product_name', '').strip()
        if len(name) < 3:
            raise forms.ValidationError("Product name must be at least 3 characters long.")
        if self.seller and not self.instance.pk:
            duplicate = Product.objects.filter(
                seller=self.seller,
                product_name__iexact=name,
                status='available',
            ).exists()
            if duplicate:
                raise forms.ValidationError(
                    "You already have an active listing with this product name."
                )
        return name

    def clean_price(self):
        price = self.cleaned_data.get('price')
        if price is None or price <= 0:
            raise forms.ValidationError("Asking price must be greater than ₹0.")
        return price

    def clean_description(self):
        desc = self.cleaned_data.get('description', '').strip()
        if len(desc) < 10:
            raise forms.ValidationError("Description should be at least 10 characters long.")
        return desc

    def clean_product_image(self):
        image = self.cleaned_data.get('product_image')
        if image and hasattr(image, 'size'):
            ext = image.name.rsplit('.', 1)[-1].lower()
            if ext not in ['jpg', 'jpeg', 'png']:
                raise forms.ValidationError("Only JPG, JPEG and PNG images are allowed.")
            if image.size > 5 * 1024 * 1024:
                raise forms.ValidationError("Image size must not exceed 5 MB.")
        return image

    def clean_product_document(self):
        doc = self.cleaned_data.get('product_document')
        if doc and hasattr(doc, 'size'):
            ext = doc.name.rsplit('.', 1)[-1].lower()
            if ext != 'pdf':
                raise forms.ValidationError("Only PDF documents are allowed.")
            if doc.size > 10 * 1024 * 1024:
                raise forms.ValidationError("PDF size must not exceed 10 MB.")
            pos = doc.tell() if hasattr(doc, 'tell') else 0
            header = doc.read(5)
            doc.seek(pos)
            if not header.startswith(b'%PDF-'):
                raise forms.ValidationError("Please upload a valid PDF document.")
        return doc

    def clean(self):
        cleaned = super().clean()
        options = cleaned.get('delivery_options')
        courier_address = (cleaned.get('courier_address') or '').strip()
        if options and options.filter(code='courier').exists() and not courier_address:
            self.add_error(
                'courier_address',
                "Please enter a pickup address when Courier / Shipping is enabled.",
            )
        return cleaned


class OrderBookingForm(forms.ModelForm):
    """ModelForm for booking an available product."""

    class Meta:
        model = Order
        fields = ['buyer_name', 'buyer_phone', 'delivery_option', 'buyer_address']
        widgets = {
            'buyer_address': forms.Textarea(attrs={'rows': 3}),
        }

    def __init__(self, *args, **kwargs):
        product = kwargs.pop('product', None)
        super().__init__(*args, **kwargs)
        if product is not None:
            product_options = product.delivery_options.all()
            if product_options.exists():
                self.fields['delivery_option'].queryset = product_options
            else:
                self.fields['delivery_option'].queryset = DeliveryOption.objects.all()
        self.fields['delivery_option'].empty_label = '-- Choose handover / delivery method --'
        self.fields['delivery_option'].required = True

    def clean_buyer_phone(self):
        return validate_clean_phone(self.cleaned_data.get('buyer_phone', ''))

    def clean_buyer_address(self):
        addr = self.cleaned_data.get('buyer_address', '').strip()
        if len(addr) < 8:
            raise forms.ValidationError("Please enter a complete delivery or meetup address.")
        return addr


class ProductReviewForm(forms.ModelForm):
    """ModelForm for buyer product reviews (1 to 5 rating)."""

    RATING_CHOICES = [
        (5, '5 - Excellent'),
        (4, '4 - Good'),
        (3, '3 - Fair'),
        (2, '2 - Below Average'),
        (1, '1 - Poor'),
    ]

    rating = forms.TypedChoiceField(
        choices=RATING_CHOICES,
        coerce=int,
        widget=forms.Select(),
    )

    class Meta:
        model = ProductReview
        fields = ['rating', 'comment']
        widgets = {
            'comment': forms.Textarea(attrs={'rows': 3, 'placeholder': 'Share your feedback about this listing or seller...'}),
        }

    def clean_comment(self):
        comment = self.cleaned_data.get('comment', '').strip()
        if len(comment) < 5:
            raise forms.ValidationError("Review comment must be at least 5 characters.")
        return comment


class ContactForm(forms.ModelForm):
    """ModelForm for Contact Us inquiries."""

    class Meta:
        model = ContactMessage
        fields = ['name', 'email', 'subject', 'message']
        widgets = {
            'message': forms.Textarea(attrs={'rows': 5}),
        }

    def clean_message(self):
        msg = self.cleaned_data.get('message', '').strip()
        if len(msg) < 10:
            raise forms.ValidationError("Message must be at least 10 characters long.")
        return msg


class CategoryForm(forms.ModelForm):
    """Owner/Admin form to create new product categories."""

    class Meta:
        model = Category
        fields = ['name', 'description']
        widgets = {
            'description': forms.Textarea(attrs={'rows': 2, 'placeholder': 'Short category description...'}),
        }

    def clean_name(self):
        name = self.cleaned_data.get('name', '').strip()
        if len(name) < 2:
            raise forms.ValidationError("Category name must be at least 2 characters.")
        if Category.objects.filter(name__iexact=name).exists():
            raise forms.ValidationError("A category with this name already exists.")
        slug = slugify(name)
        if not slug or Category.objects.filter(slug=slug).exists():
            raise forms.ValidationError("A category with this URL slug already exists.")
        return name

    def save(self, commit=True):
        category = super().save(commit=False)
        category.slug = slugify(category.name)
        if commit:
            category.save()
        return category
