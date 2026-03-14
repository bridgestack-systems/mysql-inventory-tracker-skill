-- =============================================================
-- Inventory Management System - Sample Data
-- Run AFTER schema.sql
-- =============================================================

USE inventory_system;

-- Disable trigger so initial loads don't create double movements
SET @disable_trigger = 1;

-- -------------------------------------------------------------
-- Categories  (4 total)
-- -------------------------------------------------------------
INSERT INTO categories (name) VALUES
  ('Electronics'),
  ('Office Supplies'),
  ('Tools & Hardware'),
  ('Furniture');

-- -------------------------------------------------------------
-- Products  (18 total across 4 categories)
-- Several are intentionally low-stock to demo alerts
-- -------------------------------------------------------------
INSERT INTO products (name, sku, category_id, price, stock_quantity, min_stock_level) VALUES
-- Electronics (cat 1)
('USB-C Cable 2m',           'ELEC-001', 1,  12.99,  45, 20),
('Wireless Mouse',           'ELEC-002', 1,  29.99,  18, 15),
('HDMI Cable 1.8m',          'ELEC-003', 1,  15.99,   5, 10),  -- LOW
('Bluetooth Keyboard',       'ELEC-004', 1,  79.99,   3, 10),  -- LOW
('USB Hub 4-Port',           'ELEC-005', 1,  24.99,  32, 15),

-- Office Supplies (cat 2)
('A4 Paper Ream (500 sheets)','OFFC-001', 2,   8.99, 120, 30),
('Black Ballpoint Pens 10pk', 'OFFC-002', 2,   4.99,  85, 25),
('Sticky Notes 3×3 12pk',    'OFFC-003', 2,   6.99,   7, 15),  -- LOW
('Stapler',                  'OFFC-004', 2,  14.99,  12, 10),
('A4 Folders 25pk',          'OFFC-005', 2,  11.99,  40, 20),

-- Tools & Hardware (cat 3)
('Screwdriver Set 8pc',      'TOOL-001', 3,  34.99,  22, 10),
('Claw Hammer 500g',         'TOOL-002', 3,  18.99,   8, 10),  -- LOW
('Measuring Tape 5m',        'TOOL-003', 3,  12.99,  15, 10),
('Work Gloves Medium',       'TOOL-004', 3,   9.99,  30, 20),
('Safety Glasses',           'TOOL-005', 3,   7.99,   0, 15),  -- OUT OF STOCK

-- Furniture (cat 4)
('Office Chair Basic',       'FURN-001', 4, 199.99,   4,  5),
('Standing Desk Mat',        'FURN-002', 4,  49.99,  12,  8),
('Monitor Stand Adjustable', 'FURN-003', 4,  39.99,   2,  5);  -- LOW

-- Re-enable trigger
SET @disable_trigger = 0;

-- -------------------------------------------------------------
-- Stock Movements  (realistic history for the past 30 days)
-- We disable the trigger and insert movements + update stock
-- manually so the history is accurate without double-entries.
-- -------------------------------------------------------------
SET @disable_trigger = 1;

-- Electronics
INSERT INTO stock_movements (product_id, movement_type, quantity, reason, created_at) VALUES
(1,  'IN',  50, 'Initial stock',                  NOW() - INTERVAL 30 DAY),
(1,  'OUT',  5, 'Sales order #1001',               NOW() - INTERVAL 25 DAY),
(2,  'IN',  25, 'Initial stock',                  NOW() - INTERVAL 30 DAY),
(2,  'OUT',  7, 'Sales order #1002',               NOW() - INTERVAL 22 DAY),
(3,  'IN',  20, 'Initial stock',                  NOW() - INTERVAL 30 DAY),
(3,  'OUT', 15, 'Bulk sale to Corp client A',     NOW() - INTERVAL 10 DAY),
(4,  'IN',  15, 'Initial stock',                  NOW() - INTERVAL 30 DAY),
(4,  'OUT', 12, 'Sales order #1005',               NOW() - INTERVAL  8 DAY),
(5,  'IN',  40, 'Initial stock',                  NOW() - INTERVAL 30 DAY),
(5,  'OUT',  8, 'Sales order #1003',               NOW() - INTERVAL 18 DAY),

-- Office Supplies
(6,  'IN', 200, 'Quarterly restock',              NOW() - INTERVAL 28 DAY),
(6,  'OUT', 80, 'Monthly office consumption',     NOW() - INTERVAL 14 DAY),
(7,  'IN', 100, 'Initial stock',                  NOW() - INTERVAL 30 DAY),
(7,  'OUT', 15, 'Sales order #1010',               NOW() - INTERVAL 12 DAY),
(8,  'IN',  30, 'Initial stock',                  NOW() - INTERVAL 30 DAY),
(8,  'OUT', 23, 'Sales orders #1011–#1015',        NOW() - INTERVAL  6 DAY),
(9,  'IN',  20, 'Initial stock',                  NOW() - INTERVAL 30 DAY),
(9,  'OUT',  8, 'Sales order #1012',               NOW() - INTERVAL 15 DAY),
(10, 'IN',  60, 'Initial stock',                  NOW() - INTERVAL 30 DAY),
(10, 'OUT', 20, 'Sales order #1013',               NOW() - INTERVAL 20 DAY),

-- Tools & Hardware
(11, 'IN',  30, 'Initial stock',                  NOW() - INTERVAL 30 DAY),
(11, 'OUT',  8, 'Sales order #1020',               NOW() - INTERVAL 16 DAY),
(12, 'IN',  20, 'Initial stock',                  NOW() - INTERVAL 30 DAY),
(12, 'OUT', 12, 'Sales order #1021',               NOW() - INTERVAL  9 DAY),
(13, 'IN',  25, 'Initial stock',                  NOW() - INTERVAL 30 DAY),
(13, 'OUT', 10, 'Sales order #1022',               NOW() - INTERVAL 11 DAY),
(14, 'IN',  50, 'Initial stock',                  NOW() - INTERVAL 30 DAY),
(14, 'OUT', 20, 'Sales order #1023',               NOW() - INTERVAL  7 DAY),
(15, 'IN',  25, 'Initial stock',                  NOW() - INTERVAL 30 DAY),
(15, 'OUT', 25, 'Sales order #1024 (full batch)', NOW() - INTERVAL  3 DAY),

-- Furniture
(16, 'IN',  10, 'Initial stock',                  NOW() - INTERVAL 30 DAY),
(16, 'OUT',  6, 'Sales order #1030',               NOW() - INTERVAL 13 DAY),
(17, 'IN',  15, 'Initial stock',                  NOW() - INTERVAL 30 DAY),
(17, 'OUT',  3, 'Sales order #1031',               NOW() - INTERVAL 10 DAY),
(18, 'IN',   8, 'Initial stock',                  NOW() - INTERVAL 30 DAY),
(18, 'OUT',  6, 'Sales order #1032',               NOW() - INTERVAL  5 DAY),

-- Recent movements (last 3 days)
(1,  'IN',  20, 'Restock from supplier',          NOW() - INTERVAL  2 DAY),
(3,  'IN',  10, 'Emergency restock',              NOW() - INTERVAL  1 DAY),
(6,  'OUT', 15, 'Weekly office usage',            NOW() - INTERVAL  1 DAY),
(11, 'OUT',  2, 'Retail sale',                    NOW() - INTERVAL  0 DAY),
(7,  'IN',  30, 'Bulk purchase',                  NOW() - INTERVAL  0 DAY);

SET @disable_trigger = 0;
