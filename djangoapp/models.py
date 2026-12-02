from decimal import Decimal
from django.conf import settings
from django.core.validators import FileExtensionValidator, MaxValueValidator, MinValueValidator
from django.db import models


class Category(models.Model):
    """Normalized product category table (prevents update/insertion anomalies)."""

    name = models.CharField(max_length=80, unique=True)
    slug = models.SlugField(max_length=80, unique=True)
    description = models.TextField(blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name_plural = 'Categories'
        ordering = ['name']

    def __str__(self):
        return self.name


class DeliveryOption(models.Model):
    """Lookup table of supported handover / delivery methods (1NF compliance)."""

    code = models.CharField(max_length=30, unique=True)
    label = models.CharField(max_length=80, unique=True)
    description = models.CharField(max_length=200, blank=True, default='')

    class Meta:
        ordering = ['label']

    def __str__(self):
        return self.label


class UserProfile(models.Model):
    """Extended profile linked 1-to-1 with Django's built-in User."""

    ROLE_CHOICES = [
        ('buyer', 'Buyer'),
        ('seller', 'Seller'),
        ('admin', 'Owner / Admin'),
    ]

    AVATAR_CHOICES = [
        ('male', 'Male Avatar'),
        ('female', 'Female Avatar'),
        ('neutral', 'Neutral Avatar'),
    ]

    SECURITY_QUESTION_CHOICES = [
        ('pet', 'What was the name of your first pet?'),
        ('school', 'What was the name of your first school?'),
        ('city', 'In which city were you born?'),
        ('friend', 'What is the name of your childhood best friend?'),
    ]

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='userprofile',
    )
    role = models.CharField(max_length=10, choices=ROLE_CHOICES, default='buyer')
    phone = models.CharField(max_length=15, blank=True, default='')
    city = models.CharField(max_length=100, blank=True, default='')
    avatar_type = models.CharField(max_length=10, choices=AVATAR_CHOICES, default='neutral')
    profile_image = models.ImageField(
        upload_to='profile_images/',
        validators=[FileExtensionValidator(allowed_extensions=['jpg', 'jpeg', 'png'])],
        blank=True,
        null=True,
    )
    security_question = models.CharField(
        max_length=20,
        choices=SECURITY_QUESTION_CHOICES,
        blank=True,
        default='',
    )
    security_answer = models.CharField(max_length=128, blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                check=models.Q(role__in=['buyer', 'seller', 'admin']),
                name='userprofile_valid_role',
            ),
            models.CheckConstraint(
                check=models.Q(avatar_type__in=['male', 'female', 'neutral']),
                name='userprofile_valid_avatar_type',
            ),
        ]

    def __str__(self):
        return f"{self.user.username} ({self.get_role_display()})"


class Product(models.Model):
    """Marketplace listing owned by a seller and belonging to a category."""

    STATUS_CHOICES = [
        ('available', 'Available'),
        ('booked', 'Booked'),
        ('sold', 'Sold'),
    ]

    CONDITION_CHOICES = [
        ('new', 'Like New'),
        ('good', 'Good'),
        ('fair', 'Fair'),
        ('worn', 'Well Worn'),
    ]

    seller = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='products',
    )
    category = models.ForeignKey(
        Category,
        on_delete=models.PROTECT,
        related_name='products',
    )
    product_name = models.CharField(max_length=150)
    condition = models.CharField(max_length=20, choices=CONDITION_CHOICES, default='good')
    price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('1.00'))],
    )
    description = models.TextField()
    location = models.CharField(max_length=100)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='available')
    product_image = models.ImageField(
        upload_to='products/images/',
        validators=[FileExtensionValidator(allowed_extensions=['jpg', 'jpeg', 'png'])],
        blank=True,
        null=True,
    )
    product_document = models.FileField(
        upload_to='products/documents/',
        validators=[FileExtensionValidator(allowed_extensions=['pdf'])],
        blank=True,
        null=True,
    )
    courier_address = models.CharField(max_length=250, blank=True, default='')
    delivery_options = models.ManyToManyField(
        DeliveryOption,
        through='ProductDelivery',
        related_name='products',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at', '-id']
        constraints = [
            models.CheckConstraint(
                check=models.Q(price__gt=0),
                name='product_price_positive',
            ),
            models.CheckConstraint(
                check=models.Q(status__in=['available', 'booked', 'sold']),
                name='product_valid_status',
            ),
            models.CheckConstraint(
                check=models.Q(condition__in=['new', 'good', 'fair', 'worn']),
                name='product_valid_condition',
            ),
        ]

    @property
    def seller_display_name(self):
        return self.seller.get_full_name() or self.seller.username

    def __str__(self):
        return f"{self.product_name} (₹{self.price})"


class ProductDelivery(models.Model):
    """Junction table resolving Many-to-Many between Product and DeliveryOption."""

    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name='product_deliveries',
    )
    delivery_option = models.ForeignKey(
        DeliveryOption,
        on_delete=models.CASCADE,
        related_name='product_deliveries',
    )
    notes = models.CharField(max_length=200, blank=True, default='')

    class Meta:
        verbose_name_plural = 'Product deliveries'
        constraints = [
            models.UniqueConstraint(
                fields=['product', 'delivery_option'],
                name='unique_product_delivery_option',
            )
        ]

    def __str__(self):
        return f"{self.product.product_name} - {self.delivery_option.label}"


class Order(models.Model):
    """Buyer booking for a product (1-to-1 with Product, 1-to-Many with Buyer)."""

    ORDER_STATUS_CHOICES = [
        ('confirmed', 'Confirmed'),
        ('completed', 'Completed'),
    ]

    product = models.OneToOneField(
        Product,
        on_delete=models.CASCADE,
        related_name='order',
    )
    buyer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='orders',
    )
    delivery_option = models.ForeignKey(
        DeliveryOption,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='orders',
    )
    buyer_name = models.CharField(max_length=100)
    buyer_phone = models.CharField(max_length=15)
    buyer_address = models.TextField()
    total_amount = models.DecimalField(max_digits=10, decimal_places=2)
    order_status = models.CharField(
        max_length=20,
        choices=ORDER_STATUS_CHOICES,
        default='confirmed',
    )
    booked_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-booked_at']
        constraints = [
            models.CheckConstraint(
                check=models.Q(total_amount__gt=0),
                name='order_total_amount_positive',
            ),
            models.CheckConstraint(
                check=models.Q(order_status__in=['confirmed', 'completed']),
                name='order_valid_status',
            ),
        ]

    def __str__(self):
        return f"Order #{self.id}: {self.product.product_name} by {self.buyer.username}"


class Wishlist(models.Model):
    """Saved items junction table linking Buyers and Products."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='wishlist_items',
    )
    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name='wishlisted_by',
    )
    added_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-added_at']
        constraints = [
            models.UniqueConstraint(
                fields=['user', 'product'],
                name='unique_user_product_wishlist',
            )
        ]

    def __str__(self):
        return f"{self.user.username} saved {self.product.product_name}"


class ProductReview(models.Model):
    """Buyer ratings and feedback for marketplace listings."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='product_reviews',
    )
    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name='reviews',
    )
    rating = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)]
    )
    comment = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        constraints = [
            models.UniqueConstraint(
                fields=['user', 'product'],
                name='unique_user_product_review',
            ),
            models.CheckConstraint(
                check=models.Q(rating__gte=1) & models.Q(rating__lte=5),
                name='review_rating_between_1_and_5',
            ),
        ]

    def __str__(self):
        return f"{self.user.username} -> {self.product.product_name} ({self.rating}/5)"


class ContactMessage(models.Model):
    """Support & contact inquiries submitted through the contact page."""

    STATUS_CHOICES = [
        ('open', 'Open'),
        ('resolved', 'Resolved'),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='contact_messages',
    )
    name = models.CharField(max_length=100)
    email = models.EmailField()
    subject = models.CharField(max_length=150)
    message = models.TextField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='open')
    submitted_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-submitted_at']
        constraints = [
            models.CheckConstraint(
                check=models.Q(status__in=['open', 'resolved']),
                name='contact_valid_status',
            ),
        ]

    def __str__(self):
        return f"{self.name}: {self.subject} [{self.status}]"
