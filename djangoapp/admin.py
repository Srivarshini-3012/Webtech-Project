from django.contrib import admin
from .models import (
    Category,
    ContactMessage,
    DeliveryOption,
    Order,
    Product,
    ProductDelivery,
    ProductReview,
    UserProfile,
    Wishlist,
)


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('id', 'name', 'slug', 'created_at')
    search_fields = ('name', 'description')
    prepopulated_fields = {'slug': ('name',)}
    ordering = ('name',)


@admin.register(DeliveryOption)
class DeliveryOptionAdmin(admin.ModelAdmin):
    list_display = ('id', 'code', 'label', 'description')
    search_fields = ('code', 'label')


@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ('id', 'user', 'role', 'city', 'phone', 'avatar_type', 'created_at')
    list_filter = ('role', 'avatar_type', 'city')
    search_fields = ('user__username', 'user__email', 'city', 'phone')
    readonly_fields = ('created_at',)


class ProductDeliveryInline(admin.TabularInline):
    model = ProductDelivery
    extra = 1


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'product_name',
        'category',
        'seller',
        'condition',
        'price',
        'location',
        'status',
        'created_at',
    )
    list_filter = ('status', 'condition', 'category', 'location')
    search_fields = ('product_name', 'description', 'location', 'seller__username')
    readonly_fields = ('created_at', 'updated_at')
    list_editable = ('status',)
    inlines = [ProductDeliveryInline]
    ordering = ('-created_at',)


@admin.register(ProductDelivery)
class ProductDeliveryAdmin(admin.ModelAdmin):
    list_display = ('id', 'product', 'delivery_option', 'notes')
    list_filter = ('delivery_option',)
    search_fields = ('product__product_name',)


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'product',
        'buyer',
        'buyer_name',
        'delivery_option',
        'total_amount',
        'order_status',
        'booked_at',
    )
    list_filter = ('order_status', 'delivery_option', 'booked_at')
    search_fields = ('product__product_name', 'buyer__username', 'buyer_name', 'buyer_phone')
    readonly_fields = ('booked_at',)


@admin.register(Wishlist)
class WishlistAdmin(admin.ModelAdmin):
    list_display = ('id', 'user', 'product', 'added_at')
    list_filter = ('added_at',)
    search_fields = ('user__username', 'product__product_name')
    readonly_fields = ('added_at',)


@admin.register(ProductReview)
class ProductReviewAdmin(admin.ModelAdmin):
    list_display = ('id', 'product', 'user', 'rating', 'created_at')
    list_filter = ('rating', 'created_at')
    search_fields = ('product__product_name', 'user__username', 'comment')
    readonly_fields = ('created_at', 'updated_at')


@admin.register(ContactMessage)
class ContactMessageAdmin(admin.ModelAdmin):
    list_display = ('id', 'name', 'email', 'subject', 'status', 'submitted_at')
    list_filter = ('status', 'submitted_at')
    search_fields = ('name', 'email', 'subject', 'message')
    list_editable = ('status',)
    readonly_fields = ('submitted_at',)
