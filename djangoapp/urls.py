from django.urls import path
from . import views

urlpatterns = [
    # Home & Info
    path('', views.HomeView.as_view(), name='home'),
    path('contact/', views.contact, name='contact'),
    path('support/', views.SupportView.as_view(), name='support'),

    # Authentication & Profile
    path('signup/', views.signup, name='signup'),
    path('login/', views.user_login, name='login'),
    path('logout/', views.user_logout, name='logout'),
    path('forgot-password/', views.forgot_password, name='forgot_password'),
    path('edit-profile/', views.edit_profile, name='edit_profile'),

    # Role-based Dashboards & Public Seller Profile
    path('buyer-dashboard/', views.buyer_dashboard, name='buyer_dashboard'),
    path('seller-dashboard/', views.seller_dashboard, name='seller_dashboard'),
    path('owner-dashboard/', views.owner_dashboard, name='owner_dashboard'),
    path('seller/<int:seller_id>/', views.SellerDetailView.as_view(), name='seller_detail'),

    # Owner / Admin Management Actions
    path('owner/category/create/', views.owner_create_category, name='owner_create_category'),
    path('owner/category/<int:category_id>/delete/', views.owner_delete_category, name='owner_delete_category'),
    path('owner/user/<int:user_id>/toggle/', views.owner_toggle_user, name='owner_toggle_user'),
    path('owner/product/<int:product_id>/edit/', views.owner_edit_product, name='owner_edit_product'),
    path('owner/product/<int:product_id>/status/', views.owner_update_product_status, name='owner_update_product_status'),
    path('owner/product/<int:product_id>/delete/', views.owner_delete_product, name='owner_delete_product'),
    path('owner/order/<int:order_id>/update/', views.owner_update_order, name='owner_update_order'),
    path('owner/contact/<int:message_id>/toggle/', views.owner_toggle_contact, name='owner_toggle_contact'),
    path('owner/contact/<int:message_id>/delete/', views.owner_delete_contact, name='owner_delete_contact'),
    path('owner/review/<int:review_id>/delete/', views.owner_delete_review, name='owner_delete_review'),

    # Products (Browse, Detail, CRUD)
    path('products/', views.ProductListView.as_view(), name='products'),
    path('products/<int:product_id>/', views.ProductDetailView.as_view(), name='product_detail'),
    path('sell/', views.sell, name='sell'),
    path('edit/<int:product_id>/', views.edit_product, name='edit_product'),
    path('delete/<int:product_id>/', views.delete_product, name='delete_product'),

    # Orders & Reviews
    path('book/<int:product_id>/', views.book_product, name='book_product'),
    path('order/<int:order_id>/cancel/', views.cancel_order, name='cancel_order'),
    path('order/<int:order_id>/complete/', views.complete_order, name='complete_order'),
    path('products/<int:product_id>/review/', views.submit_review, name='submit_review'),
    path('review/<int:review_id>/delete/', views.delete_review, name='delete_review'),

    # Fetch API / JSON Endpoints
    path('wishlist/<int:product_id>/', views.wishlist_action, name='wishlist_action'),
    path('api/products/search/', views.product_search_api, name='product_search_api'),
    path('api/pincode/', views.pincode_lookup_api, name='pincode_lookup_api'),
]
