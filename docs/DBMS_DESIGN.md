# ReCircle — DBMS Design, Normalization & SQL Reference

This document aligns directly with the Django models in `djangoapp/models.py` and the SQLite schema in `db.sqlite3`.

---

## 1. Entity-Relationship (ER) Overview

The application uses **9 application tables** (excluding Django system tables `auth_user`, `django_session`, `django_admin_log`, `django_content_type`, etc.):

1. `djangoapp_userprofile` — 1:1 extension of `auth_user` storing `role`, `phone`, `city`, `avatar_type`, `profile_image`, and password-recovery security fields.
2. `djangoapp_category` — Normalized product category lookup table (`name`, `slug`, `description`).
3. `djangoapp_deliveryoption` — Lookup table of supported handover options (`pickup`, `courier`, `meetup`).
4. `djangoapp_product` — Marketplace listings (`seller_id` FK -> `auth_user`, `category_id` FK -> `djangoapp_category`).
5. `djangoapp_productdelivery` — **Junction table** resolving the Many-to-Many relationship between `djangoapp_product` and `djangoapp_deliveryoption`.
6. `djangoapp_order` — Buyer bookings (`product_id` UNIQUE FK -> `djangoapp_product` [1:1], `buyer_id` FK -> `auth_user` [1:N], `delivery_option_id` FK -> `djangoapp_deliveryoption`).
7. `djangoapp_wishlist` — **Junction table** resolving Many-to-Many saved items between `auth_user` and `djangoapp_product`.
8. `djangoapp_productreview` — Buyer ratings (`1..5`) and comments per `(user_id, product_id)`.
9. `djangoapp_contactmessage` — Customer inquiries (`user_id` nullable FK -> `auth_user`).

```mermaid
erDiagram
    AUTH_USER ||--|| DJANGOAPP_USERPROFILE : has
    AUTH_USER ||--o{ DJANGOAPP_PRODUCT : lists
    AUTH_USER ||--o{ DJANGOAPP_ORDER : places
    AUTH_USER ||--o{ DJANGOAPP_WISHLIST : saves
    AUTH_USER ||--o{ DJANGOAPP_PRODUCTREVIEW : writes
    AUTH_USER ||--o{ DJANGOAPP_CONTACTMESSAGE : submits

    DJANGOAPP_CATEGORY ||--o{ DJANGOAPP_PRODUCT : categorizes
    DJANGOAPP_PRODUCT ||--o| DJANGOAPP_ORDER : booked_as
    DJANGOAPP_PRODUCT ||--o{ DJANGOAPP_PRODUCTDELIVERY : supports
    DJANGOAPP_DELIVERYOPTION ||--o{ DJANGOAPP_PRODUCTDELIVERY : offered_for
    DJANGOAPP_DELIVERYOPTION ||--o{ DJANGOAPP_ORDER : selected_in
    DJANGOAPP_PRODUCT ||--o{ DJANGOAPP_WISHLIST : wishlisted_in
    DJANGOAPP_PRODUCT ||--o{ DJANGOAPP_PRODUCTREVIEW : receives
```

---

## 2. Relational Schema & Constraints

- **`djangoapp_category`** (`id` PK, `name` UNIQUE NOT NULL, `slug` UNIQUE NOT NULL, `description` NOT NULL DEFAULT `''`, `created_at` NOT NULL)
- **`djangoapp_deliveryoption`** (`id` PK, `code` UNIQUE NOT NULL, `label` UNIQUE NOT NULL, `description` NOT NULL DEFAULT `''`)
- **`djangoapp_userprofile`** (`id` PK, `user_id` UNIQUE FK -> `auth_user.id` ON DELETE CASCADE, `role` NOT NULL DEFAULT `'buyer'` CHECK `role IN ('buyer','seller','admin')`, `phone`, `city`, `avatar_type` DEFAULT `'neutral'` CHECK `avatar_type IN ('male','female','neutral')`, `profile_image`, `security_question`, `security_answer`, `created_at`)
- **`djangoapp_product`** (`id` PK, `seller_id` FK -> `auth_user.id` ON DELETE CASCADE, `category_id` FK -> `djangoapp_category.id` ON DELETE PROTECT, `product_name` NOT NULL, `condition` NOT NULL DEFAULT `'good'` CHECK `condition IN ('new','good','fair','worn')`, `price` DECIMAL(10,2) NOT NULL CHECK `price > 0`, `description` NOT NULL, `location` NOT NULL, `status` NOT NULL DEFAULT `'available'` CHECK `status IN ('available','booked','sold')`, `product_image`, `product_document`, `courier_address`, `created_at`, `updated_at`)
- **`djangoapp_productdelivery`** (`id` PK, `product_id` FK -> `djangoapp_product.id`, `delivery_option_id` FK -> `djangoapp_deliveryoption.id`, `notes`, UNIQUE(`product_id`, `delivery_option_id`))
- **`djangoapp_order`** (`id` PK, `product_id` UNIQUE FK -> `djangoapp_product.id`, `buyer_id` FK -> `auth_user.id`, `delivery_option_id` FK -> `djangoapp_deliveryoption.id`, `buyer_name` NOT NULL, `buyer_phone` NOT NULL, `buyer_address` NOT NULL, `total_amount` DECIMAL(10,2) NOT NULL CHECK `total_amount > 0`, `order_status` NOT NULL DEFAULT `'confirmed'` CHECK `order_status IN ('confirmed','completed')`, `booked_at`)
- **`djangoapp_wishlist`** (`id` PK, `user_id` FK -> `auth_user.id`, `product_id` FK -> `djangoapp_product.id`, `added_at`, UNIQUE(`user_id`, `product_id`))
- **`djangoapp_productreview`** (`id` PK, `user_id` FK -> `auth_user.id`, `product_id` FK -> `djangoapp_product.id`, `rating` SMALLINT NOT NULL CHECK `rating >= 1 AND rating <= 5`, `comment` NOT NULL, `created_at`, `updated_at`, UNIQUE(`user_id`, `product_id`))
- **`djangoapp_contactmessage`** (`id` PK, `user_id` FK NULL -> `auth_user.id`, `name` NOT NULL, `email` NOT NULL, `subject` NOT NULL, `message` NOT NULL, `status` NOT NULL DEFAULT `'open'` CHECK `status IN ('open','resolved')`, `submitted_at`)

---

## 3. Normalization (1NF, 2NF, 3NF)

1. **First Normal Form (1NF):**
   - Every column holds atomic values and every table has a primary key (`id`).
   - Originally, delivery methods were stored as a comma-separated string (`"pickup, courier"`) inside `Product`. Separating `DeliveryOption` and the junction table `ProductDelivery` eliminates multi-valued attributes and repeating groups.
2. **Second Normal Form (2NF):**
   - Every table is in 1NF and has no partial dependencies on a composite key.
   - In junction tables (`ProductDelivery`, `Wishlist`, `ProductReview`), non-key attributes (`notes`, `added_at`, `rating`, `comment`) depend on the full `(user_id, product_id)` or `(product_id, delivery_option_id)` relationship, while product details (`product_name`, `price`) stay solely in `djangoapp_product`.
3. **Third Normal Form (3NF):**
   - Every non-key attribute depends *only* on the primary key (no transitive dependencies).
   - Seller contact information (`first_name`, `email`, `phone`, `city`) is stored in `auth_user` and `djangoapp_userprofile` rather than duplicated on every `djangoapp_product` row. Updating a seller's email or phone updates one row instead of causing update anomalies.
   - Category metadata (`name`, `slug`, `description`) lives in `djangoapp_category`, referenced by `category_id` FK in `djangoapp_product`.

---

## 4. Twelve SQL Queries for DB Browser for SQLite

Open `db.sqlite3` in **DB Browser for SQLite** and run these in the **Execute SQL** tab (back up `db.sqlite3` before testing Query 11 & 12):

### Query 1 — SELECT (Retrieve all records from a table)
```sql
SELECT id, product_name, condition, price, location, status
FROM djangoapp_product;
```

### Query 2 — WHERE (Filter records using a condition)
```sql
SELECT id, product_name, price, location
FROM djangoapp_product
WHERE status = 'available' AND price <= 5000;
```

### Query 3 — ORDER BY / DISTINCT (Sort records and retrieve unique values)
```sql
SELECT DISTINCT location
FROM djangoapp_product
ORDER BY location ASC;
```

### Query 4 — Aggregate Functions (`COUNT`, `SUM`, `AVG`, `MIN`, `MAX`)
```sql
SELECT
    COUNT(*) AS total_products,
    SUM(price) AS total_catalog_value,
    ROUND(AVG(price), 2) AS average_price,
    MIN(price) AS lowest_price,
    MAX(price) AS highest_price
FROM djangoapp_product;
```

### Query 5 — GROUP BY (Summarize records by category)
```sql
SELECT
    c.name AS category_name,
    COUNT(p.id) AS listing_count,
    ROUND(AVG(p.price), 2) AS avg_category_price
FROM djangoapp_category c
LEFT JOIN djangoapp_product p ON p.category_id = c.id
GROUP BY c.id, c.name
ORDER BY listing_count DESC;
```

### Query 6 — HAVING (Filter grouped results)
```sql
SELECT
    c.name AS category_name,
    COUNT(p.id) AS listing_count,
    ROUND(AVG(p.price), 2) AS avg_price
FROM djangoapp_category c
INNER JOIN djangoapp_product p ON p.category_id = c.id
GROUP BY c.id, c.name
HAVING COUNT(p.id) >= 2;
```

### Query 7 — INNER JOIN (Retrieve related records from two tables)
```sql
SELECT
    p.id,
    p.product_name,
    p.price,
    c.name AS category_name
FROM djangoapp_product p
INNER JOIN djangoapp_category c ON p.category_id = c.id
ORDER BY p.price DESC;
```

### Query 8 — JOIN 3 Tables (Combine data across three related tables)
```sql
SELECT
    o.id AS order_id,
    p.product_name,
    u.username AS buyer_username,
    d.label AS delivery_method,
    o.total_amount,
    o.order_status
FROM djangoapp_order o
INNER JOIN djangoapp_product p ON o.product_id = p.id
INNER JOIN auth_user u ON o.buyer_id = u.id
LEFT JOIN djangoapp_deliveryoption d ON o.delivery_option_id = d.id;
```

### Query 9 — LEFT JOIN (Identify unmatched records — products with no bookings)
```sql
SELECT
    p.id,
    p.product_name,
    p.price,
    p.status
FROM djangoapp_product p
LEFT JOIN djangoapp_order o ON p.id = o.product_id
WHERE o.id IS NULL;
```

### Query 10 — Subquery (Nested SELECT — products priced above average)
```sql
SELECT id, product_name, price, location
FROM djangoapp_product
WHERE price > (
    SELECT AVG(price) FROM djangoapp_product
)
ORDER BY price DESC;
```

### Query 11 — INSERT (Insert a test record and verify)
```sql
INSERT INTO djangoapp_contactmessage (user_id, name, email, subject, message, status, submitted_at)
VALUES (NULL, 'SQL Verification User', 'verify@example.com', 'DBMS Evaluation Check', 'Verifying INSERT constraint and retrieval.', 'open', CURRENT_TIMESTAMP);

SELECT id, name, subject, status, submitted_at
FROM djangoapp_contactmessage
WHERE email = 'verify@example.com';
```

### Query 12 — UPDATE / DELETE (Modify and delete test data, then verify)
```sql
UPDATE djangoapp_contactmessage
SET status = 'resolved'
WHERE email = 'verify@example.com';

SELECT id, name, status
FROM djangoapp_contactmessage
WHERE email = 'verify@example.com';

DELETE FROM djangoapp_contactmessage
WHERE email = 'verify@example.com';

SELECT COUNT(*) AS remaining_test_rows
FROM djangoapp_contactmessage
WHERE email = 'verify@example.com';
```
