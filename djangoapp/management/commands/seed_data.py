from decimal import Decimal
from django.contrib.auth.hashers import make_password
from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from django.db import transaction

from djangoapp.models import (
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


class Command(BaseCommand):
    help = "Populate ReCircle db.sqlite3 with a compact, clean set of synthetic sample records."

    @transaction.atomic
    def handle(self, *args, **options):
        if Product.objects.exists():
            self.stdout.write(self.style.WARNING("Database already contains products. Skipping seed."))
            return

        # 1. Owner / Admin user
        if not User.objects.filter(username='admin').exists():
            admin_user = User.objects.create_superuser(
                username='admin',
                email='admin@recircle.example.com',
                password='AdminPass123!',
                first_name='ReCircle',
                last_name='Admin',
            )
            UserProfile.objects.create(
                user=admin_user,
                role='admin',
                city='Bengaluru',
                phone='9000000001',
                security_question='city',
                security_answer=make_password('bengaluru'),
            )

        # 2. Categories
        categories_data = [
            ('Electronics', 'electronics', 'Laptops, monitors, audio gear, and everyday tech.'),
            ('Furniture', 'furniture', 'Sofas, study desks, chairs, and home storage.'),
            ('Clothing & Accessories', 'clothing', 'Gently worn apparel, watches, and jewelry.'),
            ('Books', 'books', 'Novels, academic textbooks, and reference guides.'),
            ('Sports & Outdoors', 'sports', 'Fitness equipment, bicycles, and indoor games.'),
        ]
        categories = {}
        for name, slug, desc in categories_data:
            cat, _ = Category.objects.get_or_create(
                slug=slug,
                defaults={'name': name, 'description': desc},
            )
            categories[slug] = cat

        # 3. Delivery Options
        delivery_data = [
            ('pickup', 'Local Pickup', 'Collect directly from seller location.'),
            ('courier', 'Courier / Shipping', 'Seller ships via domestic parcel courier.'),
            ('meetup', 'Public Meetup', 'Exchange at a mutually agreed public spot.'),
        ]
        deliveries = {}
        for code, label, desc in delivery_data:
            opt, _ = DeliveryOption.objects.get_or_create(
                code=code,
                defaults={'label': label, 'description': desc},
            )
            deliveries[code] = opt

        # 4. Compact Sample Sellers and Buyers (2 Sellers, 2 Buyers)
        users_spec = [
            ('sri_seller', 'Sri', 'Varshini', 'sri@example.com', 'seller', 'Bengaluru', '9876543210', 'female', 'profile_images/female.jpeg'),
            ('rahul_seller', 'Rahul', 'Menon', 'rahul@example.com', 'seller', 'Kochi', '9876543211', 'male', 'profile_images/male_avatar.jpeg'),
            ('rohit_buyer', 'Rohit', 'Sharma', 'rohit@example.com', 'buyer', 'Bengaluru', '9876543220', 'male', 'profile_images/male_avatar.jpeg'),
            ('anuja_buyer', 'Anuja', 'Kulkarni', 'anuja@example.com', 'buyer', 'Pune', '9876543221', 'female', 'profile_images/female.jpeg'),
        ]
        users = {}
        for uname, fn, ln, email, role, city, phone, avatar, img in users_spec:
            u = User.objects.create_user(
                username=uname,
                email=email,
                password='Password123!',
                first_name=fn,
                last_name=ln,
            )
            UserProfile.objects.create(
                user=u,
                role=role,
                city=city,
                phone=phone,
                avatar_type=avatar,
                profile_image=img or None,
                security_question='pet',
                security_answer=make_password('bruno'),
            )
            users[uname] = u

        # 5. Sample Products (6 items: 3 per seller -> 2 pages at 4/page)
        products_spec = [
            ('sri_seller', 'furniture', 'Three-Seater Fabric Sofa', 'fair', '25000.00', 'Bengaluru',
             'booked', 'Comfortable 3-seater fabric sofa in good structural shape with removable cushions.',
             '', '', ['pickup'], ''),
            ('sri_seller', 'clothing', 'Oxidized Silver Necklace Set', 'new', '850.00', 'Bengaluru',
             'available', 'Handcrafted oxidized silver-tone necklace worn once for a college cultural event.',
             'products/images/oxidized.jpeg', '', ['courier', 'meetup'], 'Indiranagar, Bengaluru'),
            ('sri_seller', 'sports', 'Tournament Carrom Board', 'good', '2200.00', 'Bengaluru',
             'available', 'Full-size wooden carrom board with striker and coin set in carry cover.',
             'products/images/carrom.jpeg', '', ['pickup', 'meetup'], ''),
            ('rahul_seller', 'sports', 'Motorized Home Treadmill', 'good', '35000.00', 'Kochi',
             'booked', 'Foldable home treadmill with digital speed monitor and safety key included.',
             'products/images/tread_mill.jpeg', 'products/documents/treadmill_details.pdf', ['pickup', 'courier'], 'MG Road Pickup Point, Kochi'),
            ('rahul_seller', 'books', 'Life of Pi (Paperback)', 'good', '350.00', 'Kochi',
             'available', 'Clean paperback edition with zero markings or torn pages.',
             'products/images/life_of_pi.jpg', '', ['pickup', 'courier', 'meetup'], 'Kakkanad, Kochi'),
            ('rahul_seller', 'electronics', 'Dell 24-inch IPS Monitor', 'new', '8900.00', 'Kochi',
             'available', 'Full HD IPS display with HDMI cable and zero dead pixels, 1 year old.',
             '', '', ['pickup', 'meetup'], ''),
        ]

        created_products = []
        for seller_u, cat_slug, title, cond, price, loc, status, desc, img, doc, del_codes, courier_addr in products_spec:
            p = Product.objects.create(
                seller=users[seller_u],
                category=categories[cat_slug],
                product_name=title,
                condition=cond,
                price=Decimal(price),
                location=loc,
                status=status,
                description=desc,
                product_image=img or None,
                product_document=doc or None,
                courier_address=courier_addr,
            )
            for code in del_codes:
                ProductDelivery.objects.create(product=p, delivery_option=deliveries[code])
            created_products.append(p)

        # 6. Orders (matching the 2 booked items)
        Order.objects.create(
            product=created_products[0],
            buyer=users['rohit_buyer'],
            delivery_option=deliveries['pickup'],
            buyer_name='Rohit Sharma',
            buyer_phone='9876543220',
            buyer_address='14th Cross, Koramangala, Bengaluru',
            total_amount=created_products[0].price,
            order_status='confirmed',
        )
        Order.objects.create(
            product=created_products[3],
            buyer=users['anuja_buyer'],
            delivery_option=deliveries['courier'],
            buyer_name='Anuja Kulkarni',
            buyer_phone='9876543221',
            buyer_address='Baner Road, Pune',
            total_amount=created_products[3].price,
            order_status='confirmed',
        )

        # 7. Wishlist items
        Wishlist.objects.create(user=users['rohit_buyer'], product=created_products[2])
        Wishlist.objects.create(user=users['rohit_buyer'], product=created_products[5])
        Wishlist.objects.create(user=users['anuja_buyer'], product=created_products[1])

        # 8. Product Reviews
        ProductReview.objects.create(
            user=users['rohit_buyer'],
            product=created_products[2],
            rating=5,
            comment='Carrom board surface is super smooth and striker glides nicely.',
        )
        ProductReview.objects.create(
            user=users['anuja_buyer'],
            product=created_products[4],
            rating=5,
            comment='Book arrived in spotless condition, practically brand new.',
        )
        ProductReview.objects.create(
            user=users['rohit_buyer'],
            product=created_products[1],
            rating=4,
            comment='Nice oxidized finish, exactly as described.',
        )

        # 9. Contact Messages
        ContactMessage.objects.create(
            user=users['rohit_buyer'],
            name='Rohit Sharma',
            email='rohit@example.com',
            subject='Pickup timing coordination',
            message='Could you confirm weekend pickup hours for large furniture listings?',
            status='resolved',
        )
        ContactMessage.objects.create(
            user=users['anuja_buyer'],
            name='Anuja Kulkarni',
            email='anuja@example.com',
            subject='PDF invoice upload question',
            message='Thank you for supporting PDF condition reports on fitness equipment.',
            status='open',
        )

        self.stdout.write(self.style.SUCCESS("Seeded compact ReCircle sample database successfully!"))
