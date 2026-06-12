-- =========================================================
-- SHOPLOCAL COMPLETE DATABASE (FINAL FIXED VERSION)
-- =========================================================

DROP DATABASE IF EXISTS shoplocal;
CREATE DATABASE shoplocal;
USE shoplocal;

-- =========================================================
-- PRODUCTS
-- =========================================================

CREATE TABLE products (
id INT AUTO_INCREMENT PRIMARY KEY,
name VARCHAR(200) NOT NULL,
description TEXT,
price DECIMAL(10,2) NOT NULL,
image_url VARCHAR(500),
stock INT DEFAULT 0,
category VARCHAR(100),
low_stock_threshold INT DEFAULT 10,
status ENUM('active','inactive','out_of_stock') DEFAULT 'active',
views INT DEFAULT 0,
purchases INT DEFAULT 0,
created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
);

-- =========================================================
-- ADMIN USERS
-- =========================================================

CREATE TABLE admin_users (
id INT AUTO_INCREMENT PRIMARY KEY,
username VARCHAR(100) UNIQUE,
password_hash VARCHAR(255),
email VARCHAR(200),
full_name VARCHAR(200),
role ENUM('admin','manager','staff') DEFAULT 'admin',
is_active BOOLEAN DEFAULT TRUE,
last_login TIMESTAMP NULL,
created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

INSERT INTO admin_users
(username,password_hash,email,full_name)
VALUES
(
'admin',
'scrypt:32768:8:1$6zyN69XgB4vc0DMl$fb3bbb4c564e18b4e770f6dea568689cfaa28285a7e2f5a80fb9936c47e34a73e438b211364e6fa19964952a12fd4ce9020093c4c68b883faafde1f99fd88bd4',
'admin@shoplocal.com',
'System Administrator'
);

-- =========================================================
-- ORDERS
-- =========================================================

CREATE TABLE orders (
id INT AUTO_INCREMENT PRIMARY KEY,
order_number VARCHAR(50) UNIQUE,
customer_name VARCHAR(200),
customer_email VARCHAR(200),
customer_phone VARCHAR(20),
total_amount DECIMAL(10,2),
status ENUM('pending','confirmed','processing','shipped','delivered','cancelled') DEFAULT 'pending',
payment_status ENUM('pending','paid','failed','refunded') DEFAULT 'pending',
shipping_address TEXT,
notes TEXT,
created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
);

-- =========================================================
-- ORDER ITEMS
-- =========================================================

CREATE TABLE order_items (
id INT AUTO_INCREMENT PRIMARY KEY,
order_id INT,
product_id INT,
product_name VARCHAR(200),
quantity INT,
price DECIMAL(10,2),
subtotal DECIMAL(10,2),
created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

FOREIGN KEY (order_id) REFERENCES orders(id) ON DELETE CASCADE,
FOREIGN KEY (product_id) REFERENCES products(id)
);

-- =========================================================
-- INVENTORY LOG
-- =========================================================

CREATE TABLE inventory_log (
id INT AUTO_INCREMENT PRIMARY KEY,
product_id INT,
change_type ENUM('stock_in','stock_out','adjustment','sale'),
quantity_change INT,
previous_stock INT,
new_stock INT,
reference_type VARCHAR(50),
reference_id INT,
notes TEXT,
created_by INT,
created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

FOREIGN KEY (product_id) REFERENCES products(id)
);

-- =========================================================
-- INVENTORY ALERTS
-- =========================================================

CREATE TABLE inventory_alerts (
id INT AUTO_INCREMENT PRIMARY KEY,
product_id INT,
alert_type ENUM('low_stock','out_of_stock','overstock'),
message VARCHAR(255),
is_resolved BOOLEAN DEFAULT FALSE,
created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

FOREIGN KEY (product_id) REFERENCES products(id)
);

-- =========================================================
-- PRODUCT VIEWS
-- =========================================================

CREATE TABLE product_views (
id INT AUTO_INCREMENT PRIMARY KEY,
product_id INT,
session_id VARCHAR(100),
ip_address VARCHAR(50),
created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

FOREIGN KEY (product_id) REFERENCES products(id)
);

-- =========================================================
-- PRODUCT RECOMMENDATIONS
-- =========================================================

CREATE TABLE product_recommendations (
id INT AUTO_INCREMENT PRIMARY KEY,
product_id INT,
recommended_product_id INT,
score DECIMAL(5,2),
recommendation_type ENUM('also_bought','similar','category','trending'),
updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,

FOREIGN KEY (product_id) REFERENCES products(id),
FOREIGN KEY (recommended_product_id) REFERENCES products(id)
);

-- =========================================================
-- SAMPLE PRODUCTS
-- =========================================================

INSERT INTO products (name,description,price,image_url,stock,category) VALUES
('Handwoven Cotton Saree','Beautiful handloom saree',2499,'https://images.unsplash.com/photo-1610030469983-98e550d6193c',15,'Clothing'),
('Terracotta Pottery Set','Traditional clay pottery set',899,'https://images.unsplash.com/photo-1578749556568-bc2c40e68b61',25,'Home Decor'),
('Wooden Carved Elephant','Handcrafted wooden elephant',1299,'https://images.unsplash.com/photo-1557180295-76eee20ae8aa',20,'Handicrafts'),
('Brass Oil Lamp','Traditional brass diya',399,'https://images.unsplash.com/photo-1603893187849-d8e50a5e5b2e',50,'Pooja Items'),
('Madhubani Painting','Original Madhubani art',3499,'https://images.unsplash.com/photo-1547826039-bfc35e0f1ea8',8,'Art'),
('Jute Shopping Bag','Eco friendly bag',299,'https://images.unsplash.com/photo-1590874103328-eac38a683ce7',100,'Accessories'),
('Copper Water Bottle','Pure copper bottle',799,'https://images.unsplash.com/photo-1602143407151-7111542de6e8',40,'Kitchen'),
('Block Print Bedsheet','Hand block printed bedsheet',1899,'https://images.unsplash.com/photo-1615800001234-9f3a67d2c4fd',30,'Home Textile'),
('Silver Anklet','Traditional anklet',1599,'https://images.unsplash.com/photo-1611591437281-460bfbe1220a',12,'Jewelry'),
('Clay Tea Cups','Clay tea cup set',499,'https://images.unsplash.com/photo-1556881286-fc6915169721',35,'Kitchen');

-- =========================================================
-- INVENTORY HEALTH VIEW
-- =========================================================

CREATE OR REPLACE VIEW v_inventory_health AS
SELECT
p.id,
p.name,
p.stock,
p.low_stock_threshold,
p.category,
p.status
FROM products p;

-- Category recommendations
INSERT INTO product_recommendations
(product_id,recommended_product_id,score,recommendation_type)

SELECT 
p1.id,
p2.id,
80,
'category'

FROM products p1
JOIN products p2
ON p1.category = p2.category
AND p1.id != p2.id;

-- Random/trending recommendations
INSERT INTO product_recommendations
(product_id,recommended_product_id,score,recommendation_type)

SELECT 
p1.id,
p2.id,
50,
'trending'

FROM products p1
JOIN products p2
ON p1.id != p2.id
LIMIT 200;
