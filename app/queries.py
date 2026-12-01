"""
One parameterized SQLite SELECT for each restaurant lookup.

The form-choice queries at the end run separately at app startup.
"""

# Feature 1 (simple): A customer can see the menu of a restaurant, cheapest first.
RESTAURANT_MENU = """
    SELECT name, price
    FROM menu_items
    WHERE restaurant_id = :restaurant_id
    ORDER BY price
"""

# Feature 2 (advanced: JOIN, LEFT JOIN and GROUP BY with SUM):
# A customer can see the total bill of each of their reservations.
CUSTOMER_BILLS = """
    SELECT r.reservation_id,
           res.name                     AS restaurant,
           r.start_time,
           COALESCE(SUM(o.quantity * m.price), 0.0) AS total_price
    FROM reservations r
    JOIN customers   c   ON c.customer_id     = r.customer_id
    JOIN restaurants res ON res.restaurant_id = r.restaurant_id
    LEFT JOIN orders     o ON o.reservation_id = r.reservation_id
    LEFT JOIN menu_items m ON m.menu_item_id   = o.menu_item_id
    WHERE c.email = :email
    GROUP BY r.reservation_id
    ORDER BY r.start_time
"""

# Feature 3 (advanced: JOIN): Restaurants with a selected dietary tag.

RESTAURANTS_BY_DIETARY_TAG = """
    SELECT r.restaurant_id,
           r.name,
           r.city
    FROM restaurants r
    JOIN restaurant_dietary_tags d
      ON d.restaurant_id = r.restaurant_id
    WHERE LOWER(d.tag) = LOWER(:tag)
    ORDER BY r.name ASC
"""
# Feature 4 (advanced: NOT EXISTS): Menu items without a matching recorded allergen.
MENU_ITEMS_WITHOUT_ALLERGEN = """
    SELECT m.menu_item_id,
           m.name,
           m.price
    FROM menu_items m
    WHERE m.restaurant_id = :restaurant_id
      AND NOT EXISTS (
          SELECT 1
          FROM menu_item_allergens a
          WHERE a.menu_item_id = m.menu_item_id
            AND LOWER(a.allergen) = LOWER(:allergen)
      )
    ORDER BY m.price ASC, m.name ASC
"""

# Feature 5 (simple): View the staff roster for a restaurant.
STAFF_ROSTER_BY_RESTAURANT = """
    SELECT staff_id,
           name,
           role,
           hire_date
    FROM staff
    WHERE restaurant_id = :restaurant_id
    ORDER BY role ASC, hire_date ASC, name ASC
"""

# Feature 6 (simple): Filter a restaurant's menu by an inclusive price range.
RESTAURANT_MENU_BY_PRICE_RANGE = """
    SELECT menu_item_id,
           name,
           price
    FROM menu_items
    WHERE restaurant_id = :restaurant_id
      AND price >= :min_price
      AND price <= :max_price
    ORDER BY price ASC, name ASC
"""

# Feature 7 (advanced: NOT EXISTS and JOIN): Items never ordered in completed reservations.
UNSOLD_MENU_ITEMS_AT_RESTAURANT = """
    SELECT m.menu_item_id,
           m.name,
           m.price
    FROM menu_items m
    WHERE m.restaurant_id = :restaurant_id
      AND NOT EXISTS (
          SELECT 1
          FROM orders o
          JOIN reservations r ON r.reservation_id = o.reservation_id
          WHERE o.menu_item_id = m.menu_item_id
            AND r.status = 'completed'
      )
    ORDER BY m.price ASC, m.name ASC
"""

# Feature 8 (advanced: EXISTS, NOT EXISTS and JOIN): Dishes a customer has yet to order in a completed reservation.
UNTRIED_ITEMS_AT_RESTAURANT = """
    SELECT m.menu_item_id,
           m.name,
           m.price
    FROM menu_items m
    WHERE m.restaurant_id = :restaurant_id
      AND EXISTS (
          SELECT 1
          FROM customers c
          WHERE LOWER(c.email) = LOWER(:email)
      )
      AND NOT EXISTS (
          SELECT 1
          FROM orders o
          JOIN reservations r ON r.reservation_id = o.reservation_id
          JOIN customers c    ON c.customer_id    = r.customer_id
          WHERE o.menu_item_id = m.menu_item_id
            AND r.status = 'completed'
            AND LOWER(c.email) = LOWER(:email)
      )
    ORDER BY m.price ASC, m.name ASC
"""

# Feature 9 (simple): Find tables with enough seats for a party.
SUITABLE_TABLES_FOR_PARTY = """
    SELECT table_label,
           seats,
           zone
    FROM tables
    WHERE restaurant_id = :restaurant_id
      AND seats >= :party_size
    ORDER BY seats ASC, table_label ASC
"""

# Feature 10 (simple): Find dishes with a keyword in their name.
SEARCH_DISHES_BY_KEYWORD = """
    SELECT menu_item_id,
           restaurant_id,
           name,
           price
    FROM menu_items
    WHERE LOWER(name) LIKE LOWER(:keyword_pattern) ESCAPE '\\'
    ORDER BY price ASC, name ASC
"""

# Form choices only. These are loaded once at startup, outside feature requests.
CATALOG_QUERIES = {
    "restaurant_id": """
        SELECT restaurant_id, name || ' · ' || city
        FROM restaurants
        ORDER BY name COLLATE NOCASE, city, restaurant_id
    """,
    "email": """
        SELECT email,
               first_name || ' ' || last_name ||
               CASE
                   WHEN COUNT(*) OVER (
                       PARTITION BY first_name COLLATE NOCASE, last_name COLLATE NOCASE
                   ) > 1 THEN ' · ' || email
                   ELSE ''
               END
        FROM customers
        ORDER BY first_name COLLATE NOCASE, last_name COLLATE NOCASE, email
    """,
    "tag": """
        SELECT DISTINCT LOWER(tag), UPPER(SUBSTR(tag, 1, 1)) || LOWER(SUBSTR(tag, 2))
        FROM restaurant_dietary_tags
        ORDER BY LOWER(tag)
    """,
    "allergen": """
        SELECT DISTINCT LOWER(allergen), UPPER(SUBSTR(allergen, 1, 1)) || LOWER(SUBSTR(allergen, 2))
        FROM menu_item_allergens
        ORDER BY LOWER(allergen)
    """,
}
