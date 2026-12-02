# ReCircle — Second-Hand Community Marketplace

ReCircle is a full-stack, database-driven web application built with **HTML, CSS, JavaScript, Python, Django (4.2), and SQLite (`db.sqlite3`)**. It connects local Buyers and Sellers to list, search, wishlist, review, and book second-hand products while demonstrating relational database design (3NF), CRUD operations, role-based access control (RBAC), pagination, sessions/cookies, Fetch API endpoints, and third-party REST API integration.

---

## Project Highlights & Course Coverage

### Unit 1 — Frontend Web Basics
- **Semantic HTML5** forms, tables, lists, and media across all templates (`base.html` inheritance).
- **Responsive CSS** (`djangoapp/static/djangoapp/css/style.css`) demonstrating CSS Box Model, Flexbox, CSS Grid, and Media Queries.
- **Vanilla JavaScript** (`djangoapp/static/djangoapp/js/script.js`) handling DOM manipulation, interactive category preview, FAQ accordion, live 5% service-fee calculator, character counter, courier toggle, and client-side form validation.

### Unit 2 — Django Fundamentals & ORM
- **MVT Architecture** with clean separation of `models.py`, `forms.py`, `views.py`, `urls.py`, and `templates/`.
- **Both Function-Based Views (FBVs) and Class-Based Views (CBVs)** (`HomeView`, `ProductListView`, `ProductDetailView`, `SellerDetailView`, `SupportView`).
- **Full CRUD** through Django ORM + `ModelForm`:
  - **Create:** Signup, Sell Product (`/sell/`), Book Order (`/book/<id>/`), Post Review, Contact Us, Add Wishlist.
  - **Read & Conditional Search:** Paginated catalog (`/products/`) with keyword, category, condition, availability status, max price, and sort filters.
  - **Update:** Edit Product (`/edit/<id>/`), Edit Profile (`/edit-profile/`), Update Review, Mark Order Completed (`/order/<id>/complete/`).
  - **Delete:** Delete Product (`/delete/<id>/`), Cancel Booking (`/order/<id>/cancel/`), Delete Review (`/review/<id>/delete/`), Remove Wishlist item.
- **Customized Django Admin** (`djangoapp/admin.py`) with `list_display`, `list_filter`, `search_fields`, inline `ProductDelivery` management, and `list_editable`.

### Unit 3 — Authentication, Forms & AJAX
- **Authentication & RBAC:** Signup, Login, Logout (`POST`), security-question Password Recovery (`/forgot-password/`), and `@role_required('buyer'|'seller'|'admin')` server-side access enforcement, including a dedicated **Owner Control Panel** (`/owner-dashboard/`) for managing categories, listings, orders, users, reviews, and support inquiries.
- **File Uploads & Validation:** Product images (`JPG/JPEG/PNG` <= 5 MB), PDF spec sheets (`%PDF-` signature & <= 10 MB), and User Profile avatars/images.
- **AJAX / Fetch API:** Asynchronous Wishlist toggle (`POST /wishlist/<id>/`) and live Indian PIN Code Check (`GET /api/pincode/`).

### Unit 4 — Dynamic Web Applications
- **Sessions & Cookies:** Buyer Dashboard tracks per-session `visit_count` via `request.session` and stores `last_visit` timestamp in an HTTP cookie.
- **Pagination:** `ProductListView` paginates listings (`paginate_by = 4`) while preserving active search/filter query parameters.
- **External API Integration:** `djangoapp/services.py` consumes the public **India Post Postal PIN Code API** (`https://api.postalpincode.in/pincode/<pin>`) with caching and graceful offline fallback on the Support & Delivery page (all marketplace pricing is strictly in Indian Rupees `₹`).

---

## Setup & Running Locally

1. **Navigate to the project folder:**
   ```bash
   cd djangosite
   ```
2. **Apply migrations (already applied on included `db.sqlite3`):**
   ```bash
   python manage.py migrate
   ```
3. **Seed synthetic sample data (optional if using included `db.sqlite3`):**
   ```bash
   python manage.py seed_data
   ```
4. **Run the development server:**
   ```bash
   python manage.py runserver
   ```
5. **Open in browser:**
   - Marketplace: `http://127.0.0.1:8000/`
   - Django Admin: `http://127.0.0.1:8000/admin/`

---

## Demo Accounts (Synthetic Data)

| Role | Username | Password | Security Question / Answer |
| :--- | :--- | :--- | :--- |
| **Owner / Admin** | `admin` | `AdminPass123!` | City: `bengaluru` |
| **Seller** | `sri_seller` | `Password123!` | Pet: `bruno` |
| **Seller** | `rahul_seller` | `Password123!` | Pet: `bruno` |
| **Buyer** | `rohit_buyer` | `Password123!` | Pet: `bruno` |
| **Buyer** | `anuja_buyer` | `Password123!` | Pet: `bruno` |

---

## Database & Evaluation Docs
- See [`docs/DBMS_DESIGN.md`](docs/DBMS_DESIGN.md) for the **ER Diagram**, **Relational Schema**, **1NF–3NF Normalization Explanation**, **Constraints**, and **12 Verified SQL Queries** ready to execute in **DB Browser for SQLite** on `db.sqlite3`.
