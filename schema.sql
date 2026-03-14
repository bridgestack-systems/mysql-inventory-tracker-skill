-- =============================================================
-- Inventory Management System - Database Schema
-- MySQL 5.7+ / MariaDB 10.3+
-- =============================================================

CREATE DATABASE IF NOT EXISTS inventory_system
  CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

USE inventory_system;

-- -------------------------------------------------------------
-- Table: categories
-- -------------------------------------------------------------
CREATE TABLE IF NOT EXISTS categories (
    id   INT          AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL UNIQUE
) ENGINE=InnoDB;

-- -------------------------------------------------------------
-- Table: products
-- -------------------------------------------------------------
CREATE TABLE IF NOT EXISTS products (
    id               INT            AUTO_INCREMENT PRIMARY KEY,
    name             VARCHAR(200)   NOT NULL,
    sku              VARCHAR(100)   NOT NULL UNIQUE,
    category_id      INT            DEFAULT NULL,
    price            DECIMAL(10,2)  NOT NULL DEFAULT 0.00,
    stock_quantity   INT            NOT NULL DEFAULT 0,
    min_stock_level  INT            NOT NULL DEFAULT 10,
    created_at       TIMESTAMP      NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at       TIMESTAMP      NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_products_category
        FOREIGN KEY (category_id) REFERENCES categories(id)
        ON DELETE SET NULL ON UPDATE CASCADE,
    CONSTRAINT chk_price            CHECK (price >= 0),
    CONSTRAINT chk_stock            CHECK (stock_quantity >= 0),
    CONSTRAINT chk_min_stock        CHECK (min_stock_level >= 0)
) ENGINE=InnoDB;

-- -------------------------------------------------------------
-- Table: stock_movements
-- -------------------------------------------------------------
CREATE TABLE IF NOT EXISTS stock_movements (
    id            INT            AUTO_INCREMENT PRIMARY KEY,
    product_id    INT            NOT NULL,
    movement_type ENUM('IN','OUT') NOT NULL,
    quantity      INT            NOT NULL,
    reason        VARCHAR(255)   DEFAULT NULL,
    created_at    TIMESTAMP      NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_movements_product
        FOREIGN KEY (product_id) REFERENCES products(id)
        ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT chk_quantity CHECK (quantity > 0)
) ENGINE=InnoDB;

-- -------------------------------------------------------------
-- View: low_stock_products
-- Products at or below their minimum stock level
-- -------------------------------------------------------------
CREATE OR REPLACE VIEW low_stock_products AS
SELECT
    p.id,
    p.name,
    p.sku,
    c.name               AS category,
    p.price,
    p.stock_quantity,
    p.min_stock_level,
    (p.min_stock_level - p.stock_quantity) AS shortage
FROM products p
LEFT JOIN categories c ON p.category_id = c.id
WHERE p.stock_quantity <= p.min_stock_level;

-- -------------------------------------------------------------
-- Trigger: after_product_stock_update
-- Automatically logs a stock movement when stock_quantity is
-- changed directly on the products table.
-- Use  SET @disable_trigger = 1  before the UPDATE (and reset
-- to 0 after) to suppress logging from application code that
-- manages movements itself.
-- -------------------------------------------------------------
DROP TRIGGER IF EXISTS after_product_stock_update;

DELIMITER $$

CREATE TRIGGER after_product_stock_update
AFTER UPDATE ON products
FOR EACH ROW
BEGIN
    IF (OLD.stock_quantity <> NEW.stock_quantity)
       AND (@disable_trigger IS NULL OR @disable_trigger = 0)
    THEN
        IF NEW.stock_quantity > OLD.stock_quantity THEN
            INSERT INTO stock_movements (product_id, movement_type, quantity, reason)
            VALUES (NEW.id, 'IN',
                    NEW.stock_quantity - OLD.stock_quantity,
                    'Automatic stock adjustment (trigger)');
        ELSE
            INSERT INTO stock_movements (product_id, movement_type, quantity, reason)
            VALUES (NEW.id, 'OUT',
                    OLD.stock_quantity - NEW.stock_quantity,
                    'Automatic stock adjustment (trigger)');
        END IF;
    END IF;
END$$

DELIMITER ;

-- -------------------------------------------------------------
-- Stored Procedure: get_stock_report
-- Returns stock summary grouped by category including totals,
-- inventory value, average price, and low-stock count.
-- -------------------------------------------------------------
DROP PROCEDURE IF EXISTS get_stock_report;

DELIMITER $$

CREATE PROCEDURE get_stock_report()
BEGIN
    SELECT
        c.name                                                           AS category,
        COUNT(p.id)                                                      AS total_products,
        COALESCE(SUM(p.stock_quantity), 0)                               AS total_stock,
        COALESCE(SUM(p.price * p.stock_quantity), 0)                     AS total_value,
        COALESCE(AVG(p.price), 0)                                        AS avg_price,
        SUM(CASE WHEN p.stock_quantity = 0                      THEN 1 ELSE 0 END) AS out_of_stock,
        SUM(CASE WHEN p.stock_quantity <= p.min_stock_level
                  AND p.stock_quantity > 0                       THEN 1 ELSE 0 END) AS low_stock_count
    FROM categories c
    LEFT JOIN products p ON p.category_id = c.id
    GROUP BY c.id, c.name
    ORDER BY c.name;
END$$

DELIMITER ;
