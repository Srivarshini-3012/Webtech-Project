from decimal import Decimal
from django.contrib.auth.models import User
from django.db import IntegrityError
from django.test import TestCase
from django.urls import reverse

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


class DatabaseConstraintTests(TestCase):
    """Verify relational schema, unique constraints, and SQL CHECK constraints."""

    def setUp(self):
        self.seller = User.objects.create_user(username='seller1', password='Password123!')
        self.buyer = User.objects.create_user(username='buyer1', password='Password123!')
        self.category = Category.objects.create(name='Electronics', slug='electronics')
        self.product = Product.objects.create(
            seller=self.seller,
            category=self.category,
            product_name='Monitor',
            condition='good',
            price=Decimal('5000.00'),
            description='24 inch IPS monitor in clean working condition.',
            location='Bengaluru',
        )

    def test_price_check_constraint_rejects_zero_or_negative(self):
        with self.assertRaises(IntegrityError):
            Product.objects.create(
                seller=self.seller,
                category=self.category,
                product_name='Invalid Item',
                condition='good',
                price=Decimal('0.00'),
                description='Should violate price > 0 check constraint.',
                location='Bengaluru',
            )

    def test_review_rating_check_constraint_enforced(self):
        with self.assertRaises(IntegrityError):
            ProductReview.objects.create(
                user=self.buyer,
                product=self.product,
                rating=6,
                comment='Invalid rating above 5.',
            )

    def test_unique_wishlist_constraint_enforced(self):
        Wishlist.objects.create(user=self.buyer, product=self.product)
        with self.assertRaises(IntegrityError):
            Wishlist.objects.create(user=self.buyer, product=self.product)


class MarketplaceFlowTests(TestCase):
    """Verify auth, RBAC, CRUD, search, pagination, AJAX, sessions/cookies, and external API."""

    def setUp(self):
        self.cat_elec = Category.objects.create(name='Electronics', slug='electronics')
        self.cat_books = Category.objects.create(name='Books', slug='books')
        self.opt_pickup = DeliveryOption.objects.create(code='pickup', label='Local Pickup')
        self.opt_courier = DeliveryOption.objects.create(code='courier', label='Courier / Shipping')

        self.seller = User.objects.create_user(
            username='sri', email='sri@example.com', password='Password123!', first_name='Sri'
        )
        UserProfile.objects.create(user=self.seller, role='seller', city='Bengaluru')

        self.buyer = User.objects.create_user(
            username='rohit', email='rohit@example.com', password='Password123!', first_name='Rohit'
        )
        UserProfile.objects.create(user=self.buyer, role='buyer', city='Bengaluru', phone='9876543210')

        self.products = []
        for idx in range(8):
            p = Product.objects.create(
                seller=self.seller,
                category=self.cat_elec if idx % 2 == 0 else self.cat_books,
                product_name=f'Sample Item {idx + 1}',
                condition='good',
                price=Decimal(1000 + idx * 500),
                description='Well-maintained sample product for marketplace testing.',
                location='Bengaluru' if idx < 4 else 'Chennai',
            )
            ProductDelivery.objects.create(product=p, delivery_option=self.opt_pickup)
            self.products.append(p)

    def test_rbac_blocks_buyer_from_sell_page(self):
        self.client.login(username='rohit', password='Password123!')
        resp = self.client.get(reverse('sell'))
        self.assertRedirects(resp, reverse('home'))

    def test_pagination_and_conditional_search(self):
        resp_page1 = self.client.get(reverse('products'))
        self.assertEqual(resp_page1.status_code, 200)
        self.assertTrue(resp_page1.context['is_paginated'])
        self.assertEqual(len(resp_page1.context['products']), 4)

        resp_page2 = self.client.get(reverse('products'), {'page': 2})
        self.assertEqual(len(resp_page2.context['products']), 4)

        resp_filtered = self.client.get(reverse('products'), {'q': 'Chennai', 'category': 'books'})
        self.assertEqual(resp_filtered.status_code, 200)
        self.assertEqual(resp_filtered.context['page_obj'].paginator.count, 2)

    def test_seller_create_update_delete_and_duplicate_validation(self):
        self.client.login(username='sri', password='Password123!')

        # Create
        create_resp = self.client.post(reverse('sell'), {
            'product_name': 'Desk Lamp',
            'category': self.cat_elec.id,
            'condition': 'new',
            'price': '1250.00',
            'location': 'Bengaluru',
            'description': 'Adjustable LED desk lamp in mint condition.',
            'delivery_options': [self.opt_pickup.id],
        })
        self.assertRedirects(create_resp, reverse('seller_dashboard'))
        lamp = Product.objects.get(product_name='Desk Lamp')

        # Duplicate available title rejected
        dup_resp = self.client.post(reverse('sell'), {
            'product_name': 'Desk Lamp',
            'category': self.cat_elec.id,
            'condition': 'good',
            'price': '1100.00',
            'location': 'Bengaluru',
            'description': 'Duplicate title test description.',
            'delivery_options': [self.opt_pickup.id],
        })
        self.assertEqual(dup_resp.status_code, 200)
        self.assertFormError(dup_resp, 'form', 'product_name',
                             'You already have an active listing with this product name.')

        # Update
        edit_resp = self.client.post(reverse('edit_product', args=[lamp.id]), {
            'product_name': 'Desk Lamp Updated',
            'category': self.cat_elec.id,
            'condition': 'good',
            'price': '1150.00',
            'location': 'Bengaluru',
            'description': 'Updated description for LED desk lamp.',
            'delivery_options': [self.opt_pickup.id, self.opt_courier.id],
            'courier_address': 'Indiranagar, Bengaluru',
        })
        self.assertRedirects(edit_resp, reverse('seller_dashboard'))
        lamp.refresh_from_db()
        self.assertEqual(lamp.product_name, 'Desk Lamp Updated')
        self.assertEqual(lamp.delivery_options.count(), 2)

        # Delete
        del_resp = self.client.post(reverse('delete_product', args=[lamp.id]))
        self.assertRedirects(del_resp, reverse('seller_dashboard'))
        self.assertFalse(Product.objects.filter(id=lamp.id).exists())

    def test_buyer_book_cancel_wishlist_and_review_flows(self):
        self.client.login(username='rohit', password='Password123!')
        target = self.products[0]

        # Session + Cookie check on Buyer Dashboard
        dash_resp = self.client.get(reverse('buyer_dashboard'))
        self.assertEqual(dash_resp.status_code, 200)
        self.assertEqual(self.client.session['visit_count'], 1)
        self.assertIn('last_visit', dash_resp.cookies)

        # Fetch API Wishlist toggle
        wish_add = self.client.post(reverse('wishlist_action', args=[target.id]), {'action': 'add'})
        self.assertEqual(wish_add.json()['added'], True)
        self.assertTrue(Wishlist.objects.filter(user=self.buyer, product=target).exists())

        wish_rem = self.client.post(reverse('wishlist_action', args=[target.id]), {'action': 'remove'})
        self.assertEqual(wish_rem.json()['added'], False)
        self.assertFalse(Wishlist.objects.filter(user=self.buyer, product=target).exists())

        # Book Product
        book_resp = self.client.post(reverse('book_product', args=[target.id]), {
            'buyer_name': 'Rohit Sharma',
            'buyer_phone': '9876543210',
            'delivery_option': self.opt_pickup.id,
            'buyer_address': 'Koramangala 4th Block, Bengaluru',
        })
        self.assertEqual(book_resp.status_code, 200)
        target.refresh_from_db()
        self.assertEqual(target.status, 'booked')
        order = Order.objects.get(product=target)

        # Cancel Booking (DELETE order & restore available)
        cancel_resp = self.client.post(reverse('cancel_order', args=[order.id]))
        self.assertRedirects(cancel_resp, reverse('buyer_dashboard'))
        target.refresh_from_db()
        self.assertEqual(target.status, 'available')
        self.assertFalse(Order.objects.filter(id=order.id).exists())

        # Submit and delete review
        rev_resp = self.client.post(reverse('submit_review', args=[target.id]), {
            'rating': 5,
            'comment': 'Great quality item and punctual seller.',
        })
        self.assertRedirects(rev_resp, reverse('product_detail', args=[target.id]))
        review = ProductReview.objects.get(user=self.buyer, product=target)
        self.assertEqual(review.rating, 5)

        del_rev = self.client.post(reverse('delete_review', args=[review.id]))
        self.assertRedirects(del_rev, reverse('product_detail', args=[target.id]))
        self.assertFalse(ProductReview.objects.filter(id=review.id).exists())

    def test_contact_support_and_pincode_api(self):
        contact_resp = self.client.post(reverse('contact'), {
            'name': 'Test Visitor',
            'email': 'visitor@example.com',
            'subject': 'General Inquiry',
            'message': 'Checking whether contact messages persist in SQLite.',
        })
        self.assertRedirects(contact_resp, reverse('contact'))
        self.assertTrue(ContactMessage.objects.filter(email='visitor@example.com').exists())

        support_resp = self.client.get(reverse('support'))
        self.assertEqual(support_resp.status_code, 200)

        api_resp = self.client.get(reverse('pincode_lookup_api'), {'code': '560001'})
        self.assertEqual(api_resp.status_code, 200)
        payload = api_resp.json()
        self.assertTrue(payload['success'])
        self.assertEqual(payload['pincode'], '560001')

    def test_owner_admin_rbac_and_control_panel_actions(self):
        # Buyer cannot access Owner Control Panel
        self.client.login(username='rohit', password='Password123!')
        denied = self.client.get(reverse('owner_dashboard'))
        self.assertRedirects(denied, reverse('home'))
        self.client.logout()

        # Owner / Admin user can log in as admin and manage everything
        owner = User.objects.create_superuser(
            username='owner_admin', email='owner@example.com', password='OwnerPass123!'
        )
        UserProfile.objects.create(user=owner, role='admin', city='Bengaluru')

        login_resp = self.client.post(reverse('login'), {
            'username': 'owner_admin',
            'password': 'OwnerPass123!',
            'role': 'admin',
        })
        self.assertRedirects(login_resp, reverse('owner_dashboard'))

        dash_resp = self.client.get(reverse('owner_dashboard'))
        self.assertEqual(dash_resp.status_code, 200)

        # Create category and delete empty category
        self.client.post(reverse('owner_create_category'), {
            'name': 'Musical Instruments',
            'description': 'Guitars, keyboards, and accessories.',
        })
        new_cat = Category.objects.get(slug='musical-instruments')
        self.client.post(reverse('owner_delete_category', args=[new_cat.id]))
        self.assertFalse(Category.objects.filter(id=new_cat.id).exists())

        # Toggle buyer active status
        self.client.post(reverse('owner_toggle_user', args=[self.buyer.id]))
        self.buyer.refresh_from_db()
        self.assertFalse(self.buyer.is_active)

        # Update product status, edit product as Owner, and delete listing
        target = self.products[0]
        self.client.post(reverse('owner_update_product_status', args=[target.id]), {'status': 'sold'})
        target.refresh_from_db()
        self.assertEqual(target.status, 'sold')

        edit_get = self.client.get(reverse('owner_edit_product', args=[target.id]))
        self.assertEqual(edit_get.status_code, 200)

        edit_post = self.client.post(reverse('owner_edit_product', args=[target.id]), {
            'product_name': 'Owner Edited Item',
            'category': self.cat_elec.id,
            'condition': 'new',
            'price': '2500.00',
            'location': 'Bengaluru',
            'status': 'available',
            'description': 'Updated directly by the site owner via admin dashboard.',
            'delivery_options': [self.opt_pickup.id],
        })
        self.assertRedirects(edit_post, reverse('owner_dashboard'))
        target.refresh_from_db()
        self.assertEqual(target.product_name, 'Owner Edited Item')
        self.assertEqual(target.status, 'available')

        self.client.post(reverse('owner_delete_product', args=[target.id]))
        self.assertFalse(Product.objects.filter(id=target.id).exists())
