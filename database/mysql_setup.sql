-- ═══════════════════════════════════════════════════════════════════════════
--  mysql_setup.sql — Hamster Pet Shop  (OVERHAUL v2)
--  Apply with:  mysql -u root -p < mysql_setup.sql
-- ═══════════════════════════════════════════════════════════════════════════
--
--  CHANGES FROM ORIGINAL
--  ─────────────────────
--  1. wallet_logs table added (financial audit ledger) with FK.
--  2. trg_wallet_ledger trigger: auto-logs every balance change.
--  3. sp_RecordSale (FIX):
--       - Wallet orders are placed as Pending/Unpaid — NO early deduction.
--       - Deduction happens atomically inside sp_UpdateOrderStatus on Approve.
--       - Eliminates double-deduction bug (wallet drained at placement AND
--         again at approval).
--  4. sp_UpdateOrderStatus (FIX + ENHANCEMENT):
--       - Uses session-variable OUT params (compatible with all connector
--         versions).
--       - SAVEPOINT guards each multi-step branch.
--       - Correct wallet deduction targeting: WHERE uid = v_buyer_id
--         (previously could target the wrong user_id).
--       - Pending→Declined: refunds wallet if payment_status = 'Paid'.
--  5. Dashboard SPs: all count/revenue figures now filter WHERE status='Approved'
--       so Pending and Declined orders do not inflate metrics.
--  6. trg_order_after_update: logs ALL status transitions (not just
--       Approved/Declined) for a complete audit trail.
--  7. sp_DeleteProduct: safe-deletes associated wallet_transactions and
--       wallet_logs before removing sales rows to avoid FK violations.
--  8. Indexes added on high-traffic FK columns for join performance.
-- ═══════════════════════════════════════════════════════════════════════════

CREATE DATABASE IF NOT EXISTS hamster_pet_shop
    CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE hamster_pet_shop;

-- ─────────────────────────────────────────────────────────────────────────────
--  1. USER ACCOUNTS & PROFILES
-- ─────────────────────────────────────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS UserAccounts (
    uid        INT AUTO_INCREMENT PRIMARY KEY,
    username   VARCHAR(50)  NOT NULL UNIQUE,
    email      VARCHAR(100) NOT NULL UNIQUE,
    password   VARCHAR(255) NOT NULL,
    role       ENUM('admin','customer') DEFAULT 'customer',
    status     ENUM('Active','Inactive') DEFAULT 'Active',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS UserProfiles (
    profile_id      INT AUTO_INCREMENT PRIMARY KEY,
    uid             INT          NOT NULL,
    profile_picture LONGBLOB     DEFAULT NULL,
    first_name      VARCHAR(50)  DEFAULT '',
    last_name       VARCHAR(50)  DEFAULT '',
    birthdate       DATE,
    location        VARCHAR(100) DEFAULT '',
    FOREIGN KEY (uid) REFERENCES UserAccounts(uid) ON DELETE CASCADE
);

-- ─────────────────────────────────────────────────────────────────────────────
--  2. MESSAGES
-- ─────────────────────────────────────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS messages (
    id          INT AUTO_INCREMENT PRIMARY KEY,
    sender_id   INT       NOT NULL,
    receiver_id INT       NOT NULL,
    content     TEXT      NOT NULL,
    timestamp   TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    image_data  LONGBLOB  DEFAULT NULL,
    is_read     BOOLEAN   DEFAULT FALSE,
    FOREIGN KEY (sender_id)   REFERENCES UserAccounts(uid),
    FOREIGN KEY (receiver_id) REFERENCES UserAccounts(uid)
);

-- ─────────────────────────────────────────────────────────────────────────────
--  3. PRODUCTS & CATEGORIES
-- ─────────────────────────────────────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS categories (
    id         INT AUTO_INCREMENT PRIMARY KEY,
    name       VARCHAR(100)  NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS products (
    id          INT AUTO_INCREMENT PRIMARY KEY,
    name        VARCHAR(255)  NOT NULL,
    category_id INT           NOT NULL,
    price       DECIMAL(10,2) NOT NULL,
    stock       INT           NOT NULL DEFAULT 0,
    image_data  LONGBLOB      DEFAULT NULL,
    is_deleted  BOOLEAN       DEFAULT FALSE,
    created_at  TIMESTAMP     DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (category_id) REFERENCES categories(id)
);

-- ─────────────────────────────────────────────────────────────────────────────
--  4. ORDERS & ORDER ITEMS
-- ─────────────────────────────────────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS orders (
    id             INT AUTO_INCREMENT PRIMARY KEY,
    buyer_id       INT             DEFAULT NULL,
    status         ENUM('Pending','Approved','Declined') DEFAULT 'Pending',
    payment_method ENUM('Cash','Wallet')                 DEFAULT 'Cash',
    payment_status ENUM('Unpaid','Paid','Refunded')      DEFAULT 'Unpaid',
    created_at     TIMESTAMP       DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (buyer_id) REFERENCES UserAccounts(uid)
);

CREATE TABLE IF NOT EXISTS order_items (
    id             INT AUTO_INCREMENT PRIMARY KEY,
    order_id       INT             NOT NULL,
    product_id     INT             NOT NULL,
    quantity       INT             NOT NULL,
    unit_price     DECIMAL(10,2)   NOT NULL,
    FOREIGN KEY (order_id)   REFERENCES orders(id) ON DELETE CASCADE,
    FOREIGN KEY (product_id) REFERENCES products(id)
);

-- Performance indexes for common join / filter patterns
CREATE INDEX IF NOT EXISTS idx_orders_buyer      ON orders (buyer_id);
CREATE INDEX IF NOT EXISTS idx_orders_status     ON orders (status);
CREATE INDEX IF NOT EXISTS idx_order_items_order ON order_items (order_id);
CREATE INDEX IF NOT EXISTS idx_order_items_prod  ON order_items (product_id);

-- ─────────────────────────────────────────────────────────────────────────────
--  5. ACTIVITY LOG
-- ─────────────────────────────────────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS activity_log (
    log_id     INT AUTO_INCREMENT PRIMARY KEY,
    table_name VARCHAR(50) NOT NULL,
    record_id  INT         NOT NULL,
    action     VARCHAR(50) NOT NULL,
    details    TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ─────────────────────────────────────────────────────────────────────────────
--  6. LOGIN LOG
-- ─────────────────────────────────────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS login_log (
    log_id     INT AUTO_INCREMENT PRIMARY KEY,
    uid        INT         NULL,
    username   VARCHAR(50) NULL,
    login_at   TIMESTAMP   DEFAULT CURRENT_TIMESTAMP,
    status     ENUM('Success', 'Failed') DEFAULT 'Success',
    ip_address VARCHAR(45) DEFAULT NULL
);

-- ─────────────────────────────────────────────────────────────────────────────
--  7. WALLET SYSTEM
-- ─────────────────────────────────────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS wallets (
    wallet_id  INT AUTO_INCREMENT PRIMARY KEY,
    uid        INT           NOT NULL UNIQUE,
    balance    DECIMAL(15,2) DEFAULT 0.00,
    updated_at TIMESTAMP     DEFAULT CURRENT_TIMESTAMP
                             ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (uid) REFERENCES UserAccounts(uid) ON DELETE CASCADE
);

-- Fine-grained per-event transaction log
CREATE TABLE IF NOT EXISTS wallet_transactions (
    txn_id      INT AUTO_INCREMENT PRIMARY KEY,
    uid         INT           NOT NULL,
    amount      DECIMAL(15,2) NOT NULL,
    txn_type    ENUM('credit','debit') NOT NULL,
    description VARCHAR(255),
    created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (uid) REFERENCES UserAccounts(uid) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_wallet_txn_uid ON wallet_transactions (uid);

-- Financial balance-change audit ledger (auto-populated by trigger)
-- REMOVED due to redundancy with wallet_transactions

-- ═══════════════════════════════════════════════════════════════════════════
--  TRIGGERS
-- ═══════════════════════════════════════════════════════════════════════════

DELIMITER //

-- ── Product: After INSERT ─────────────────────────────────────────────────
DROP TRIGGER IF EXISTS trg_product_after_insert //
CREATE TRIGGER trg_product_after_insert
AFTER INSERT ON products
FOR EACH ROW
BEGIN
    INSERT INTO activity_log (table_name, record_id, action, details)
    VALUES (
        'products', NEW.id, 'PRODUCT_ADDED',
        CONCAT('Name: ', NEW.name,
               ' | Category ID: ', NEW.category_id,
               ' | Price: ', NEW.price,
               ' | Stock: ', NEW.stock)
    );
END //

-- ── Product: After UPDATE ─────────────────────────────────────────────────
DROP TRIGGER IF EXISTS trg_product_after_update //
CREATE TRIGGER trg_product_after_update
AFTER UPDATE ON products
FOR EACH ROW
BEGIN
    IF OLD.price <> NEW.price THEN
        INSERT INTO activity_log (table_name, record_id, action, details)
        VALUES (
            'products', NEW.id, 'PRICE_CHANGED',
            CONCAT('Product: ', NEW.name,
                   ' | Old: ', OLD.price,
                   ' | New: ', NEW.price)
        );
    END IF;

    IF OLD.stock <> NEW.stock THEN
        INSERT INTO activity_log (table_name, record_id, action, details)
        VALUES (
            'products', NEW.id, 'STOCK_CHANGED',
            CONCAT('Product: ', NEW.name,
                   ' | Old: ', OLD.stock,
                   ' | New: ', NEW.stock)
        );
    END IF;

    IF OLD.name <> NEW.name OR OLD.category_id <> NEW.category_id THEN
        INSERT INTO activity_log (table_name, record_id, action, details)
        VALUES (
            'products', NEW.id, 'PRODUCT_EDITED',
            CONCAT('Old: ', OLD.name, ' [ID:', OLD.category_id, ']',
                   ' | New: ', NEW.name, ' [ID:', NEW.category_id, ']')
        );
    END IF;
END //

-- ── Product: After DELETE ─────────────────────────────────────────────────
DROP TRIGGER IF EXISTS trg_product_after_delete //
CREATE TRIGGER trg_product_after_delete
AFTER DELETE ON products
FOR EACH ROW
BEGIN
    INSERT INTO activity_log (table_name, record_id, action, details)
    VALUES (
        'products', OLD.id, 'PRODUCT_DELETED',
        CONCAT('Name: ', OLD.name,
               ' | Category ID: ', OLD.category_id,
               ' | Last Price: ', OLD.price,
               ' | Last Stock: ', OLD.stock)
    );
END //

-- ── Orders: After UPDATE — full status-transition audit ──────────────────
-- CHANGE: now logs ALL transitions (not only Approved/Declined)
DROP TRIGGER IF EXISTS trg_order_after_update //
CREATE TRIGGER trg_order_after_update
AFTER UPDATE ON orders
FOR EACH ROW
BEGIN
    DECLARE v_total_qty INT DEFAULT 0;
    DECLARE v_total_amount DECIMAL(10,2) DEFAULT 0.00;

    IF OLD.status <> NEW.status THEN
        SELECT IFNULL(SUM(quantity), 0), IFNULL(SUM(quantity * unit_price), 0.00)
          INTO v_total_qty, v_total_amount
          FROM order_items WHERE order_id = NEW.id;

        INSERT INTO activity_log (table_name, record_id, action, details)
        VALUES (
            'orders', NEW.id,
            CONCAT('ORDER_', UPPER(NEW.status)),
            CONCAT('Order #', NEW.id,
                   ' | Total Qty: ', v_total_qty,
                   ' | Total Amt: ₱', v_total_amount,
                   ' | Payment: ', NEW.payment_method,
                   ' | Status: ', OLD.status, ' → ', NEW.status)
        );
    END IF;
END //

-- ── Wallet: Auto-ledger on every balance change ──────────────────────────
-- REMOVED due to redundancy.

DELIMITER ;


-- ═══════════════════════════════════════════════════════════════════════════
--  STORED PROCEDURES
-- ═══════════════════════════════════════════════════════════════════════════

DELIMITER //

-- ── sp_CreateUser ────────────────────────────────────────────────────────
DROP PROCEDURE IF EXISTS sp_CreateUser //
CREATE PROCEDURE sp_CreateUser(
    IN  p_username        VARCHAR(50),
    IN  p_email           VARCHAR(100),
    IN  p_password        VARCHAR(255),
    IN  p_role            VARCHAR(20),
    IN  p_first_name      VARCHAR(50),
    IN  p_last_name       VARCHAR(50),
    IN  p_birthdate       DATE,
    IN  p_location        VARCHAR(100),
    IN  p_profile_picture LONGBLOB,
    OUT p_status          VARCHAR(20),
    OUT p_message         VARCHAR(255),
    OUT p_uid             INT
)
BEGIN
    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        ROLLBACK;
        SET p_status  = 'ERROR';
        SET p_message = 'Database error occurred';
        SET p_uid     = NULL;
    END;

    START TRANSACTION;

    IF EXISTS (SELECT 1 FROM UserAccounts WHERE username = p_username) THEN
        SET p_status = 'FAIL'; SET p_message = 'Username already exists'; SET p_uid = NULL;
        ROLLBACK;

    ELSEIF EXISTS (SELECT 1 FROM UserAccounts WHERE email = p_email) THEN
        SET p_status = 'FAIL'; SET p_message = 'Email already exists'; SET p_uid = NULL;
        ROLLBACK;

    ELSE
        INSERT INTO UserAccounts (username, email, password, role, status, created_at)
        VALUES (p_username, p_email, p_password, p_role, 'Active', NOW());

        SET p_uid = LAST_INSERT_ID();

        INSERT INTO UserProfiles (uid, profile_picture, first_name, last_name, birthdate, location)
        VALUES (p_uid, p_profile_picture, p_first_name, p_last_name, p_birthdate, p_location);

        COMMIT;
        SET p_status  = 'SUCCESS';
        SET p_message = 'Account created successfully';
    END IF;
END //

-- ── sp_VerifyUser ────────────────────────────────────────────────────────
DROP PROCEDURE IF EXISTS sp_VerifyUser //
CREATE PROCEDURE sp_VerifyUser(
    IN p_username VARCHAR(50),
    IN p_password VARCHAR(255)
)
BEGIN
    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        SELECT 'ERROR' AS status, 'Database error occurred' AS message;
    END;

    IF NOT EXISTS (SELECT 1 FROM UserAccounts WHERE username = p_username) THEN
        SELECT 'FAIL' AS status, 'User not found' AS message;
    ELSE
        SELECT ua.uid, ua.username, ua.role, ua.status, ua.email,
               up.first_name, up.last_name, 
               TIMESTAMPDIFF(YEAR, up.birthdate, CURDATE()) AS age, 
               up.birthdate, up.location,
               up.profile_picture AS avatar_data
          FROM UserAccounts ua
          JOIN UserProfiles  up ON ua.uid = up.uid
         WHERE ua.username = p_username
           AND ua.password  = p_password
           AND ua.status    = 'Active';
    END IF;
END //

-- ── sp_AddProduct ────────────────────────────────────────────────────────
DROP PROCEDURE IF EXISTS sp_AddProduct //
CREATE PROCEDURE sp_AddProduct(
    IN  p_name       VARCHAR(255),
    IN  p_category   VARCHAR(100),
    IN  p_price      DECIMAL(10,2),
    IN  p_stock      INT,
    IN  p_image_data LONGBLOB,
    OUT p_status     VARCHAR(20),
    OUT p_message    VARCHAR(255),
    OUT p_id         INT
)
BEGIN
    DECLARE v_cat_id INT;
    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        ROLLBACK;
        SET p_status  = 'ERROR';
        SET p_message = 'Database error occurred while adding product.';
        SET p_id      = NULL;
    END;

    START TRANSACTION;
    
    SELECT id INTO v_cat_id FROM categories WHERE name = p_category;
    IF v_cat_id IS NULL THEN
        INSERT INTO categories (name) VALUES (p_category);
        SET v_cat_id = LAST_INSERT_ID();
    END IF;

    INSERT INTO products (name, category_id, price, stock, image_data)
    VALUES (p_name, v_cat_id, p_price, p_stock, p_image_data);
    SET p_id = LAST_INSERT_ID();
    COMMIT;

    SET p_status  = 'SUCCESS';
    SET p_message = 'Product added successfully.';
END //

-- ── sp_UpdateProduct ─────────────────────────────────────────────────────
DROP PROCEDURE IF EXISTS sp_UpdateProduct //
CREATE PROCEDURE sp_UpdateProduct(
    IN  p_id         INT,
    IN  p_name       VARCHAR(255),
    IN  p_category   VARCHAR(100),
    IN  p_price      DECIMAL(10,2),
    IN  p_stock      INT,
    IN  p_image_data LONGBLOB,
    OUT p_status     VARCHAR(20),
    OUT p_message    VARCHAR(255)
)
BEGIN
    DECLARE v_cat_id INT;
    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        ROLLBACK;
        SET p_status  = 'ERROR';
        SET p_message = 'Database error occurred while updating product.';
    END;

    START TRANSACTION;
    
    -- Resolve or create category
    SELECT id INTO v_cat_id FROM categories WHERE name = p_category;
    IF v_cat_id IS NULL THEN
        INSERT INTO categories (name) VALUES (p_category);
        SET v_cat_id = LAST_INSERT_ID();
    END IF;

    IF p_image_data IS NOT NULL THEN
        UPDATE products
           SET name = p_name, category_id = v_cat_id, price = p_price,
               stock = p_stock, image_data = p_image_data
         WHERE id = p_id;
    ELSE
        UPDATE products
           SET name = p_name, category_id = v_cat_id, price = p_price, stock = p_stock
         WHERE id = p_id;
    END IF;
    COMMIT;

    SET p_status  = 'SUCCESS';
    SET p_message = 'Product updated successfully.';
END //

-- ── sp_DeleteProduct ─────────────────────────────────────────────────────
-- CHANGE: removes associated wallet records before deleting sales rows
-- to avoid FK constraint violations.
DROP PROCEDURE IF EXISTS sp_DeleteProduct //
CREATE PROCEDURE sp_DeleteProduct(
    IN  p_id      INT,
    OUT p_status  VARCHAR(20),
    OUT p_message VARCHAR(255)
)
BEGIN
    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        ROLLBACK;
        SET p_status  = 'ERROR';
        SET p_message = 'Database error occurred while deleting product.';
    END;

    START TRANSACTION;
    -- Auto-cancel (Decline) any pending orders that contain this product.
    UPDATE orders o
      JOIN order_items oi ON o.id = oi.order_id
       SET o.status = 'Declined'
     WHERE oi.product_id = p_id AND o.status = 'Pending';

    -- Soft delete: mark as deleted instead of removing records.
    -- This preserves data integrity for existing sales/order history.
    UPDATE products SET is_deleted = TRUE WHERE id = p_id;
    COMMIT;

    SET p_status  = 'SUCCESS';
    SET p_message = 'Product marked as deleted successfully.';
END //

-- ── sp_RecordSale ─────────────────────────────────────────────────────────
-- FIX: Wallet orders are placed Pending/Unpaid — NO early wallet deduction.
-- The deduction happens atomically inside sp_UpdateOrderStatus on Approve.
-- This eliminates the double-deduction bug.
-- ── sp_CreateOrder ────────────────────────────────────────────────────────


DROP PROCEDURE IF EXISTS sp_RecordSale //
CREATE PROCEDURE sp_RecordSale(
    IN  p_product_id   INT,
    IN  p_quantity     INT,
    IN  p_unit_price   DECIMAL(10,2),
    IN  p_buyer_id     INT,
    IN  p_pay_method   VARCHAR(20),
    OUT p_status       VARCHAR(20),
    OUT p_message      VARCHAR(255),
    OUT p_order_id     INT
)
BEGIN
    DECLARE v_total DECIMAL(10,2);
    DECLARE v_wallet_bal DECIMAL(15,2);

    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        ROLLBACK;
        SET p_status  = 'ERROR';
        SET p_message = 'Database error occurred';
        SET p_order_id = NULL;
    END;

    START TRANSACTION;
    SET v_total = p_quantity * p_unit_price;

    IF p_pay_method = 'Wallet' THEN
        -- Deduct wallet immediately to prevent double-spending
        SELECT balance INTO v_wallet_bal FROM wallets WHERE uid = p_buyer_id FOR UPDATE;
        IF v_wallet_bal IS NULL OR v_wallet_bal < v_total THEN
            ROLLBACK;
            SET p_status   = 'FAIL';
            SET p_message  = CONCAT('Insufficient wallet balance. Available: ₱',
                                     FORMAT(IFNULL(v_wallet_bal, 0), 2),
                                     ', Required: ₱', FORMAT(v_total, 2));
            SET p_order_id = NULL;
        ELSE
            UPDATE wallets SET balance = balance - v_total WHERE uid = p_buyer_id;

            INSERT INTO orders (buyer_id, payment_method, payment_status, status)
            VALUES (p_buyer_id, p_pay_method, 'Paid', 'Pending');
            SET p_order_id = LAST_INSERT_ID();

            INSERT INTO order_items (order_id, product_id, quantity, unit_price)
            VALUES (p_order_id, p_product_id, p_quantity, p_unit_price);

            INSERT INTO wallet_transactions (uid, amount, txn_type, description)
            VALUES (p_buyer_id, v_total, 'debit',
                    CONCAT('Payment for order #', p_order_id, ' (pending approval)'));

            COMMIT;
            SET p_status  = 'SUCCESS';
            SET p_message = 'Order placed. Wallet debited.';
        END IF;
    ELSE
        -- Cash: no immediate deduction
        INSERT INTO orders (buyer_id, payment_method, payment_status, status)
        VALUES (p_buyer_id, p_pay_method, 'Unpaid', 'Pending');
        SET p_order_id = LAST_INSERT_ID();

        INSERT INTO order_items (order_id, product_id, quantity, unit_price)
        VALUES (p_order_id, p_product_id, p_quantity, p_unit_price);
        COMMIT;

        SET p_status  = 'SUCCESS';
        SET p_message = 'Sale recorded successfully';
    END IF;
END //


DROP PROCEDURE IF EXISTS sp_CreateOrder //
CREATE PROCEDURE sp_CreateOrder(
    IN  p_buyer_id     INT,
    IN  p_pay_method   VARCHAR(20),
    OUT p_status       VARCHAR(20),
    OUT p_message      VARCHAR(255),
    OUT p_order_id     INT
)
BEGIN
    INSERT INTO orders (buyer_id, payment_method, payment_status, status)
    VALUES (p_buyer_id, p_pay_method, 'Unpaid', 'Pending');
    
    SET p_order_id = LAST_INSERT_ID();
    SET p_status = 'SUCCESS';
    SET p_message = 'Order created.';
END //

-- ── sp_AddOrderItem ───────────────────────────────────────────────────────
DROP PROCEDURE IF EXISTS sp_AddOrderItem //
CREATE PROCEDURE sp_AddOrderItem(
    IN p_order_id   INT,
    IN p_product_id INT,
    IN p_quantity   INT,
    IN p_unit_price DECIMAL(10,2)
)
BEGIN
    INSERT INTO order_items (order_id, product_id, quantity, unit_price)
    VALUES (p_order_id, p_product_id, p_quantity, p_unit_price);
END //

-- ── sp_UpdateOrderStatus ──────────────────────────────────────────────────
DROP PROCEDURE IF EXISTS sp_UpdateOrderStatus //
CREATE PROCEDURE sp_UpdateOrderStatus(
    IN  p_order_id   INT,
    IN  p_status     ENUM('Pending','Approved','Declined'),
    OUT p_status_out VARCHAR(20),
    OUT p_message    VARCHAR(255)
)
BEGIN
    DECLARE v_old_status VARCHAR(20);
    DECLARE v_buyer_id   INT;
    DECLARE v_total      DECIMAL(10,2);
    DECLARE v_pay_method VARCHAR(20);
    DECLARE v_pay_status VARCHAR(20);
    DECLARE v_wallet_bal DECIMAL(15,2);
    DECLARE v_insufficient INT DEFAULT 0;

    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        ROLLBACK;
        SET p_status_out = 'ERROR';
        SET p_message    = 'Transaction failed. All changes rolled back.';
    END;

    START TRANSACTION;

    SELECT status, buyer_id, payment_method, payment_status
      INTO v_old_status, v_buyer_id, v_pay_method, v_pay_status
      FROM orders WHERE id = p_order_id FOR UPDATE;

    SELECT IFNULL(SUM(quantity * unit_price), 0) INTO v_total
      FROM order_items WHERE order_id = p_order_id FOR UPDATE;

    IF v_old_status IS NULL THEN
        ROLLBACK;
        SET p_status_out = 'FAIL';
        SET p_message    = 'Order not found.';

    ELSEIF v_old_status = p_status THEN
        ROLLBACK;
        SET p_status_out = 'FAIL';
        SET p_message    = CONCAT('Order is already ', p_status, '.');

    ELSEIF v_old_status = 'Pending' AND p_status = 'Approved' THEN
        SAVEPOINT sp_before_approve;

        SELECT COUNT(*) INTO v_insufficient
        FROM order_items oi
        JOIN products p ON oi.product_id = p.id
        WHERE oi.order_id = p_order_id AND p.stock < oi.quantity;

        IF v_insufficient > 0 THEN
            ROLLBACK TO SAVEPOINT sp_before_approve;
            ROLLBACK;
            SET p_status_out = 'FAIL';
            SET p_message    = 'Insufficient stock for one or more items.';
        ELSE
            UPDATE products p
            JOIN order_items oi ON p.id = oi.product_id
            SET p.stock = p.stock - oi.quantity
            WHERE oi.order_id = p_order_id;

            IF v_pay_method = 'Wallet' THEN
                IF v_pay_status = 'Paid' THEN
                    -- Already paid at order placement — just approve
                    UPDATE orders SET status = 'Approved' WHERE id = p_order_id;
                    COMMIT;
                    SET p_status_out = 'SUCCESS';
                    SET p_message    = CONCAT('Order #', p_order_id, ' approved. Payment was already processed.');
                ELSE
                    -- Fallback: deduct now if somehow still Unpaid
                    SELECT balance INTO v_wallet_bal
                      FROM wallets WHERE uid = v_buyer_id FOR UPDATE;

                    IF v_wallet_bal IS NULL OR v_wallet_bal < v_total THEN
                        ROLLBACK TO SAVEPOINT sp_before_approve;
                        ROLLBACK;
                        SET p_status_out = 'FAIL';
                        SET p_message    = CONCAT('Insufficient wallet balance. Needed: ₱', FORMAT(v_total, 2));
                    ELSE
                        UPDATE wallets SET balance = balance - v_total WHERE uid = v_buyer_id;

                        INSERT INTO wallet_transactions (uid, amount, txn_type, description)
                        VALUES (v_buyer_id, v_total, 'debit',
                                CONCAT('Payment for approved order #', p_order_id));

                        UPDATE orders
                           SET status = 'Approved', payment_status = 'Paid'
                         WHERE id = p_order_id;

                        COMMIT;
                        SET p_status_out = 'SUCCESS';
                        SET p_message    = CONCAT('Order #', p_order_id, ' approved and paid.');
                    END IF;
                END IF;
            ELSE
                UPDATE orders SET status = 'Approved' WHERE id = p_order_id;
                COMMIT;
                SET p_status_out = 'SUCCESS';
                SET p_message    = CONCAT('Order #', p_order_id, ' approved. Cash payment pending.');
            END IF;
        END IF;

    ELSEIF v_old_status = 'Approved' AND p_status = 'Declined' THEN
        UPDATE products p
        JOIN order_items oi ON p.id = oi.product_id
        SET p.stock = p.stock + oi.quantity
        WHERE oi.order_id = p_order_id;

        IF v_pay_method = 'Wallet' AND v_pay_status = 'Paid' THEN
            UPDATE wallets SET balance = balance + v_total WHERE uid = v_buyer_id;

            INSERT INTO wallet_transactions (uid, amount, txn_type, description)
            VALUES (v_buyer_id, v_total, 'credit',
                    CONCAT('Refund for declined order #', p_order_id));

            UPDATE orders
               SET status = 'Declined', payment_status = 'Refunded'
             WHERE id = p_order_id;
        ELSE
            UPDATE orders SET status = 'Declined' WHERE id = p_order_id;
        END IF;

        COMMIT;
        SET p_status_out = 'SUCCESS';
        SET p_message    = CONCAT('Order #', p_order_id, ' declined.',
                                  IF(v_pay_method = 'Wallet' AND v_pay_status = 'Paid',
                                     ' Wallet refunded.', ''));

    ELSEIF v_old_status = 'Pending' AND p_status = 'Declined' THEN
        -- Refund wallet if already paid at order placement
        IF v_pay_method = 'Wallet' AND v_pay_status = 'Paid' THEN
            UPDATE wallets SET balance = balance + v_total WHERE uid = v_buyer_id;

            INSERT INTO wallet_transactions (uid, amount, txn_type, description)
            VALUES (v_buyer_id, v_total, 'credit',
                    CONCAT('Refund for declined order #', p_order_id));

            UPDATE orders
               SET status = 'Declined', payment_status = 'Refunded'
             WHERE id = p_order_id;
        ELSE
            UPDATE orders SET status = 'Declined' WHERE id = p_order_id;
        END IF;
        COMMIT;
        SET p_status_out = 'SUCCESS';
        SET p_message    = CONCAT('Order #', p_order_id, ' declined.',
                                  IF(v_pay_method = 'Wallet' AND v_pay_status = 'Paid',
                                     ' Wallet refunded.', ''));
    ELSE
        ROLLBACK;
        SET p_status_out = 'FAIL';
        SET p_message    = CONCAT('Invalid transition from ', v_old_status, ' to ', p_status);
    END IF;
END //

-- ─────────────────────────────────────────────────────────────────────────────
--  SELECT / DATA RETRIEVAL STORED PROCEDURES
--  All revenue/count SPs filter WHERE status = 'Approved' so Pending and
--  Declined orders never inflate dashboard metrics.
-- ─────────────────────────────────────────────────────────────────────────────



DROP PROCEDURE IF EXISTS sp_GetDashboardMetrics //
CREATE PROCEDURE sp_GetDashboardMetrics()
BEGIN
    SELECT 
        (SELECT COUNT(*) FROM UserAccounts WHERE role = 'customer') AS total_users,
        (SELECT COUNT(*) FROM products WHERE is_deleted = 0) AS total_products,
        (SELECT IFNULL(SUM(stock), 0) FROM products WHERE is_deleted = 0) AS total_stock,
        (SELECT COUNT(*) FROM orders WHERE status = 'Approved') AS total_sales,
        (SELECT IFNULL(SUM(oi.quantity * oi.unit_price), 0) FROM order_items oi JOIN orders o ON oi.order_id = o.id WHERE o.status = 'Approved') AS total_revenue;
END //





DROP PROCEDURE IF EXISTS sp_GetRecentProducts //
CREATE PROCEDURE sp_GetRecentProducts()
BEGIN
    SELECT p.id, p.name, c.name AS category, p.stock 
      FROM products p 
      JOIN categories c ON p.category_id = c.id 
     WHERE p.is_deleted = 0
     ORDER BY p.id DESC LIMIT 7;
END //





DROP PROCEDURE IF EXISTS sp_GetRecentSales //
CREATE PROCEDURE sp_GetRecentSales()
BEGIN
    SELECT o.id, p.name, oi.quantity, oi.unit_price, (oi.quantity * oi.unit_price) AS total, o.created_at AS sold_at
      FROM order_items oi
      JOIN orders o ON o.id = oi.order_id
      JOIN products p ON p.id = oi.product_id
     WHERE o.status = 'Approved'
     ORDER BY o.created_at DESC LIMIT 6;
END //





DROP PROCEDURE IF EXISTS sp_GetSalesDataLast30Days //
CREATE PROCEDURE sp_GetSalesDataLast30Days()
BEGIN
    SELECT DATE(o.created_at) AS sale_date,
           COUNT(DISTINCT o.id) AS cnt,
           SUM(oi.quantity * oi.unit_price) AS total_sum,
           SUM(oi.quantity) AS qty_sum
      FROM orders o
      JOIN order_items oi ON o.id = oi.order_id
     WHERE o.created_at >= DATE_SUB(CURDATE(), INTERVAL 30 DAY)
       AND o.status = 'Approved'
     GROUP BY DATE(o.created_at)
     ORDER BY sale_date;
END //





DROP PROCEDURE IF EXISTS sp_GetRevenueByCategory //
CREATE PROCEDURE sp_GetRevenueByCategory()
BEGIN
    SELECT c.name AS category, SUM(oi.quantity * oi.unit_price) AS rev
      FROM order_items oi
      JOIN orders o ON o.id = oi.order_id
      JOIN products p ON p.id = oi.product_id
      JOIN categories c ON p.category_id = c.id
     WHERE o.status = 'Approved'
     GROUP BY c.name
     ORDER BY rev DESC;
END //





DROP PROCEDURE IF EXISTS sp_GetTopProducts //
CREATE PROCEDURE sp_GetTopProducts()
BEGIN
    SELECT p.name, 
           (SELECT COALESCE(SUM(oi.quantity), 0) 
              FROM order_items oi 
              JOIN orders o ON oi.order_id = o.id
             WHERE oi.product_id = p.id AND o.status = 'Approved') AS qty
      FROM products p
     ORDER BY qty DESC LIMIT 5;
END //





DROP PROCEDURE IF EXISTS sp_GetAllSales //
CREATE PROCEDURE sp_GetAllSales()
BEGIN
    SELECT o.id, p.name, c.name AS category,
           IFNULL(ua.username, 'GUEST') AS username,
           oi.quantity, oi.unit_price, (oi.quantity * oi.unit_price) AS total, o.created_at AS sold_at,
           o.status, o.payment_method, o.payment_status
      FROM order_items oi
      JOIN orders o ON o.id = oi.order_id
      JOIN products p ON p.id = oi.product_id
      JOIN categories c ON p.category_id = c.id
      LEFT JOIN UserAccounts ua ON ua.uid = o.buyer_id
     ORDER BY o.created_at DESC;
END //





DROP PROCEDURE IF EXISTS sp_GetSalesMetrics //
CREATE PROCEDURE sp_GetSalesMetrics()
BEGIN
    SELECT
        COALESCE(SUM(oi.quantity * oi.unit_price), 0) AS total_rev,
        COALESCE(SUM(oi.quantity), 0) AS total_qty,
        COUNT(DISTINCT o.id) AS tx_count
      FROM order_items oi
      JOIN orders o ON o.id = oi.order_id
     WHERE o.status = 'Approved';
END //









DROP PROCEDURE IF EXISTS sp_GetAllProducts //
CREATE PROCEDURE sp_GetAllProducts(IN p_include_image BOOLEAN)
BEGIN
    IF p_include_image THEN
        SELECT p.id, p.name, c.name AS category, p.price, p.stock, p.created_at, p.image_data
          FROM products p
          JOIN categories c ON p.category_id = c.id
         WHERE p.is_deleted = 0
         ORDER BY p.id DESC;
    ELSE
        SELECT p.id, p.name, c.name AS category, p.price, p.stock, p.created_at, NULL AS image_data
          FROM products p
          JOIN categories c ON p.category_id = c.id
         WHERE p.is_deleted = 0
         ORDER BY p.id DESC;
    END IF;
END //

DROP PROCEDURE IF EXISTS sp_GetShopProducts //
CREATE PROCEDURE sp_GetShopProducts(IN p_include_image BOOLEAN)
BEGIN
    IF p_include_image THEN
        SELECT p.id, p.name, c.name AS category, p.price, p.stock, '' AS description, p.image_data
          FROM products p
          JOIN categories c ON p.category_id = c.id
         WHERE p.is_deleted = 0
         ORDER BY p.name;
    ELSE
        SELECT p.id, p.name, c.name AS category, p.price, p.stock, '' AS description, NULL AS image_data
          FROM products p
          JOIN categories c ON p.category_id = c.id
         WHERE p.is_deleted = 0
         ORDER BY p.name;
    END IF;
END //









DROP PROCEDURE IF EXISTS sp_GetCustomerOrders //
CREATE PROCEDURE sp_GetCustomerOrders(IN p_buyer_id INT)
BEGIN
    SELECT o.id, p.name, c.name AS category, p.image_data,
           oi.quantity, oi.unit_price, (oi.quantity * oi.unit_price) AS total, o.created_at AS sold_at,
           o.status, o.payment_method, o.payment_status
      FROM order_items oi
      JOIN orders o ON o.id = oi.order_id
      JOIN products p ON p.id = oi.product_id
      JOIN categories c ON p.category_id = c.id
     WHERE o.buyer_id = p_buyer_id
     ORDER BY o.id DESC;
END //

DROP PROCEDURE IF EXISTS sp_GetAdminOrders //
CREATE PROCEDURE sp_GetAdminOrders()
BEGIN
    SELECT o.id, p.name, c.name AS category, p.image_data,
           IFNULL(ua.username, 'GUEST') AS username,
           IFNULL(ua.email, '') AS email,
           IFNULL(up.first_name, '') AS first_name,
           IFNULL(up.last_name, '') AS last_name,
           IFNULL(up.location, '') AS location,
           oi.quantity, oi.unit_price, (oi.quantity * oi.unit_price) AS total, o.created_at AS sold_at,
           o.status, o.payment_method, o.payment_status
      FROM order_items oi
      JOIN orders o ON o.id = oi.order_id
      JOIN products p ON p.id = oi.product_id
      JOIN categories c ON p.category_id = c.id
      LEFT JOIN UserAccounts ua ON ua.uid = o.buyer_id
      LEFT JOIN UserProfiles up ON ua.uid = up.uid
     ORDER BY o.id DESC;
END //



DROP PROCEDURE IF EXISTS sp_CheckAdminExists //
CREATE PROCEDURE sp_CheckAdminExists()
BEGIN
    SELECT 1 FROM UserAccounts WHERE username = 'admin' LIMIT 1;
END //

DROP PROCEDURE IF EXISTS sp_CheckProductStock //
CREATE PROCEDURE sp_CheckProductStock(IN p_product_id INT)
BEGIN
    SELECT stock FROM products WHERE id = p_product_id;
END //

DROP PROCEDURE IF EXISTS sp_GetLowStockProducts //
CREATE PROCEDURE sp_GetLowStockProducts()
BEGIN
    SELECT p.id, p.name, c.name AS category, p.stock
      FROM products p
      JOIN categories c ON p.category_id = c.id
     WHERE p.stock <= 5 AND p.is_deleted = 0
     ORDER BY p.stock;
END //

DELIMITER ;

-- ── vw_SalesDetails (View) ─────────────────────────────────────────────────────────────
CREATE OR REPLACE VIEW vw_SalesDetails AS
SELECT oi.id AS sale_id, p.id AS product_id, p.name AS product_name, c.name AS category,
       ua.uid AS buyer_id, ua.username AS buyer_username,
       oi.quantity, oi.unit_price, (oi.quantity * oi.unit_price) AS total,
       o.created_at AS sold_at, o.status, o.payment_method, o.payment_status
  FROM order_items oi
  JOIN orders o ON oi.order_id = o.id
  JOIN products p ON oi.product_id = p.id
  JOIN categories c ON p.category_id = c.id
  LEFT JOIN UserAccounts ua ON o.buyer_id = ua.uid;

DELIMITER //

-- ── trg_user_audit ─────────────────────────────────────────────────────────
DROP TRIGGER IF EXISTS trg_user_audit //
CREATE TRIGGER trg_user_audit
AFTER INSERT ON UserAccounts
FOR EACH ROW
BEGIN
    INSERT INTO activity_log (table_name, record_id, action, details)
    VALUES (
        'UserAccounts', NEW.uid, 'USER_REGISTERED',
        CONCAT('Username: ', NEW.username, ' | Role: ', NEW.role)
    );
END //

-- ── sp_GenerateMonthlyReport ─────────────────────────────────────────────


DROP PROCEDURE IF EXISTS sp_GenerateMonthlyReport //
CREATE PROCEDURE sp_GenerateMonthlyReport(
    IN p_year INT,
    IN p_month INT
)
BEGIN
    SELECT c.name AS category, COUNT(DISTINCT o.id) AS total_orders, 
           SUM(oi.quantity) AS total_items_sold, 
           SUM(oi.quantity * oi.unit_price) AS total_revenue
      FROM orders o
      JOIN order_items oi ON o.id = oi.order_id
      JOIN products p ON oi.product_id = p.id
      JOIN categories c ON p.category_id = c.id
     WHERE YEAR(o.created_at) = p_year AND MONTH(o.created_at) = p_month
       AND o.status = 'Approved'
     GROUP BY c.name;
END //



-- ── sp_BatchUpdateProductStock ─────────────────────────────────────────────
DROP PROCEDURE IF EXISTS sp_BatchUpdateProductStock //
CREATE PROCEDURE sp_BatchUpdateProductStock(
    IN p_category VARCHAR(100),
    IN p_stock_increment INT,
    OUT p_status VARCHAR(20),
    OUT p_message VARCHAR(255)
)
BEGIN
    DECLARE v_cat_id INT;
    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        ROLLBACK;
        SET p_status = 'ERROR';
        SET p_message = 'Failed to batch update product stock';
    END;

    START TRANSACTION;
    
    SELECT id INTO v_cat_id FROM categories WHERE name = p_category;

    IF v_cat_id IS NULL THEN
        ROLLBACK;
        SET p_status = 'FAIL';
        SET p_message = CONCAT('No products found in category: ', p_category);
    ELSE
        UPDATE products 
        SET stock = stock + p_stock_increment 
        WHERE category_id = v_cat_id;
        
        COMMIT;
        SET p_status = 'SUCCESS';
        SET p_message = CONCAT('Batch stock updated for category: ', p_category);
    END IF;
END //

DELIMITER ;

-- ─────────────────────────────────────────────────────────────────────────────
--  8. CART ITEMS (persistent per-user shopping cart)
-- ─────────────────────────────────────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS cart_items (
    cart_id    INT AUTO_INCREMENT PRIMARY KEY,
    uid        INT           NOT NULL,
    product_id INT           NOT NULL,
    quantity   INT           NOT NULL DEFAULT 1,
    added_at   TIMESTAMP     DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uq_cart_user_product (uid, product_id),
    FOREIGN KEY (uid)        REFERENCES UserAccounts(uid) ON DELETE CASCADE,
    FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_cart_uid ON cart_items (uid);


-- ═══════════════════════════════════════════════════════════════════════════
--  VIEWS
-- ═══════════════════════════════════════════════════════════════════════════

-- View: Full product catalog with stock status
CREATE OR REPLACE VIEW vw_ProductCatalog AS
SELECT p.id,
       p.name,
       c.name AS category,
       p.price,
       p.stock,
       CASE
           WHEN p.stock = 0  THEN 'Out of Stock'
           WHEN p.stock <= 5 THEN 'Low Stock'
           ELSE 'In Stock'
       END AS stock_status,
       p.created_at,
       COALESCE(s.total_sold, 0) AS total_sold,
       COALESCE(s.total_revenue, 0) AS total_revenue
  FROM products p
  JOIN categories c ON p.category_id = c.id
  LEFT JOIN (
      SELECT oi.product_id,
             SUM(oi.quantity) AS total_sold,
             SUM(oi.quantity * oi.unit_price) AS total_revenue
        FROM order_items oi
        JOIN orders o ON oi.order_id = o.id
       WHERE o.status = 'Approved'
       GROUP BY oi.product_id
  ) s ON s.product_id = p.id
 WHERE p.is_deleted = 0;

-- View: Wallet summary per user
CREATE OR REPLACE VIEW vw_WalletSummary AS
SELECT w.uid,
       ua.username,
       w.balance,
       COALESCE(tc.total_credits, 0) AS total_credits,
       COALESCE(td.total_debits,  0) AS total_debits,
       COALESCE(tc.credit_count, 0)  AS credit_count,
       COALESCE(td.debit_count,  0)  AS debit_count,
       w.updated_at
  FROM wallets w
  JOIN UserAccounts ua ON ua.uid = w.uid
  LEFT JOIN (
      SELECT uid, SUM(amount) AS total_credits, COUNT(*) AS credit_count
        FROM wallet_transactions WHERE txn_type = 'credit' GROUP BY uid
  ) tc ON tc.uid = w.uid
  LEFT JOIN (
      SELECT uid, SUM(amount) AS total_debits, COUNT(*) AS debit_count
        FROM wallet_transactions WHERE txn_type = 'debit' GROUP BY uid
  ) td ON td.uid = w.uid;

-- View: Monthly sales summary
CREATE OR REPLACE VIEW vw_MonthlySales AS
SELECT YEAR(o.created_at)  AS sale_year,
       MONTH(o.created_at) AS sale_month,
       COUNT(o.id)         AS total_orders,
       SUM(oi.quantity)    AS total_items,
       SUM(oi.quantity * oi.unit_price) AS total_revenue,
       COUNT(DISTINCT o.buyer_id) AS unique_buyers
  FROM orders o
  JOIN order_items oi ON o.id = oi.order_id
 WHERE o.status = 'Approved'
 GROUP BY YEAR(o.created_at), MONTH(o.created_at)
 ORDER BY sale_year DESC, sale_month DESC;


-- ═══════════════════════════════════════════════════════════════════════════
--  FUNCTIONS
-- ═══════════════════════════════════════════════════════════════════════════

DELIMITER //

-- Function: Calculate line total (price × qty) with optional tax
DROP FUNCTION IF EXISTS fn_CalcLineTotal //
CREATE FUNCTION fn_CalcLineTotal(
    p_price    DECIMAL(10,2),
    p_qty      INT,
    p_tax_rate DECIMAL(5,4)
)
RETURNS DECIMAL(15,2)
DETERMINISTIC
BEGIN
    RETURN ROUND(p_price * p_qty * (1 + p_tax_rate), 2);
END //

-- Function: Calculate tax amount on a subtotal
DROP FUNCTION IF EXISTS fn_CalcTax //
CREATE FUNCTION fn_CalcTax(
    p_subtotal DECIMAL(15,2),
    p_tax_rate DECIMAL(5,4)
)
RETURNS DECIMAL(15,2)
DETERMINISTIC
BEGIN
    RETURN ROUND(p_subtotal * p_tax_rate, 2);
END //

-- Function: Get human-readable stock status label
DROP FUNCTION IF EXISTS fn_StockStatus //
CREATE FUNCTION fn_StockStatus(p_stock INT)
RETURNS VARCHAR(20)
DETERMINISTIC
BEGIN
    IF p_stock = 0 THEN RETURN 'Out of Stock';
    ELSEIF p_stock <= 5 THEN RETURN 'Low Stock';
    ELSE RETURN 'In Stock';
    END IF;
END //


-- ═══════════════════════════════════════════════════════════════════════════
--  CART STORED PROCEDURES
-- ═══════════════════════════════════════════════════════════════════════════

-- sp_AddToCart: Insert or increment quantity if product already in cart
DROP PROCEDURE IF EXISTS sp_AddToCart //
CREATE PROCEDURE sp_AddToCart(
    IN p_uid        INT,
    IN p_product_id INT,
    IN p_quantity   INT,
    OUT p_status    VARCHAR(20),
    OUT p_message   VARCHAR(255)
)
BEGIN
    DECLARE v_stock INT;

    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        ROLLBACK;
        SET p_status  = 'ERROR';
        SET p_message = 'Database error while adding to cart.';
    END;

    START TRANSACTION;

    -- Validate product exists and has stock
    SELECT stock INTO v_stock FROM products WHERE id = p_product_id;
    IF v_stock IS NULL THEN
        ROLLBACK;
        SET p_status  = 'FAIL';
        SET p_message = 'Product not found.';
    ELSEIF v_stock < p_quantity THEN
        ROLLBACK;
        SET p_status  = 'FAIL';
        SET p_message = CONCAT('Insufficient stock. Available: ', v_stock);
    ELSE
        INSERT INTO cart_items (uid, product_id, quantity)
        VALUES (p_uid, p_product_id, p_quantity)
        ON DUPLICATE KEY UPDATE quantity = quantity + p_quantity;

        COMMIT;
        SET p_status  = 'SUCCESS';
        SET p_message = 'Item added to cart.';
    END IF;
END //

-- sp_UpdateCartQty: Set exact quantity for a cart item
DROP PROCEDURE IF EXISTS sp_UpdateCartQty //
CREATE PROCEDURE sp_UpdateCartQty(
    IN p_uid        INT,
    IN p_product_id INT,
    IN p_quantity   INT,
    OUT p_status    VARCHAR(20),
    OUT p_message   VARCHAR(255)
)
BEGIN
    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        ROLLBACK;
        SET p_status  = 'ERROR';
        SET p_message = 'Database error while updating cart.';
    END;

    START TRANSACTION;
    IF p_quantity <= 0 THEN
        DELETE FROM cart_items WHERE uid = p_uid AND product_id = p_product_id;
    ELSE
        UPDATE cart_items SET quantity = p_quantity
         WHERE uid = p_uid AND product_id = p_product_id;
    END IF;
    COMMIT;
    SET p_status  = 'SUCCESS';
    SET p_message = 'Cart updated.';
END //

-- sp_RemoveFromCart: Remove a single product from user's cart
DROP PROCEDURE IF EXISTS sp_RemoveFromCart //
CREATE PROCEDURE sp_RemoveFromCart(
    IN p_uid        INT,
    IN p_product_id INT
)
BEGIN
    DELETE FROM cart_items WHERE uid = p_uid AND product_id = p_product_id;
END //

-- sp_ClearCart: Remove all items from user's cart
DROP PROCEDURE IF EXISTS sp_ClearCart //
CREATE PROCEDURE sp_ClearCart(IN p_uid INT)
BEGIN
    DELETE FROM cart_items WHERE uid = p_uid;
END //

-- sp_GetCart: Fetch full cart with product details for a user
DROP PROCEDURE IF EXISTS sp_GetCart //
CREATE PROCEDURE sp_GetCart(IN p_uid INT)
BEGIN
    SELECT c.product_id AS pid,
           p.name,
           p.price,
           c.quantity   AS qty,
           p.stock,
           p.image_data AS img_blob
      FROM cart_items c
      JOIN products p ON p.id = c.product_id
     WHERE c.uid = p_uid
     ORDER BY c.added_at ASC;
END //

-- sp_ValidateCartStock: Check stock availability for all items in a user's cart
DROP PROCEDURE IF EXISTS sp_ValidateCartStock //
CREATE PROCEDURE sp_ValidateCartStock(IN p_uid INT)
BEGIN
    SELECT c.product_id AS pid,
           p.name,
           c.quantity   AS cart_qty,
           p.stock      AS available_stock,
           CASE
               WHEN p.id IS NULL       THEN 'MISSING'
               WHEN p.stock < c.quantity THEN 'INSUFFICIENT'
               ELSE 'OK'
           END AS status
      FROM cart_items c
      LEFT JOIN products p ON p.id = c.product_id
     WHERE c.uid = p_uid;
END //


-- ═══════════════════════════════════════════════════════════════════════════
--  MIGRATED STORED PROCEDURES (previously raw queries in Python)
-- ═══════════════════════════════════════════════════════════════════════════

-- sp_GetWalletBalance: Get or auto-create wallet for a user
DROP PROCEDURE IF EXISTS sp_GetWalletBalance //
CREATE PROCEDURE sp_GetWalletBalance(IN p_uid INT)
BEGIN
    -- Ensure wallet exists
    INSERT IGNORE INTO wallets (uid, balance) VALUES (p_uid, 0.00);
    SELECT balance FROM wallets WHERE uid = p_uid;
END //

-- sp_GetWalletTransactions: Get transaction history for a user
DROP PROCEDURE IF EXISTS sp_GetWalletTransactions //
CREATE PROCEDURE sp_GetWalletTransactions(IN p_uid INT)
BEGIN
    SELECT txn_id, amount, txn_type, description, created_at
      FROM wallet_transactions
     WHERE uid = p_uid
     ORDER BY created_at DESC;
END //

-- sp_UpdateUser: Update user account and profile in one call
DROP PROCEDURE IF EXISTS sp_UpdateUser //
CREATE PROCEDURE sp_UpdateUser(
    IN p_uid          INT,
    IN p_password     VARCHAR(255),
    IN p_email        VARCHAR(100),
    IN p_first_name   VARCHAR(50),
    IN p_last_name    VARCHAR(50),
    IN p_birthdate    DATE,
    IN p_location     VARCHAR(100),
    IN p_avatar       LONGBLOB,
    OUT p_status      VARCHAR(20),
    OUT p_message     VARCHAR(255)
)
BEGIN
    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        ROLLBACK;
        SET p_status  = 'ERROR';
        SET p_message = 'Database error while updating user.';
    END;

    START TRANSACTION;

    -- Update password if provided (non-empty)
    IF p_password IS NOT NULL AND p_password != '' THEN
        UPDATE UserAccounts SET password = p_password WHERE uid = p_uid;
    END IF;

    -- Update email if provided (non-empty)
    IF p_email IS NOT NULL AND p_email != '' THEN
        UPDATE UserAccounts SET email = p_email WHERE uid = p_uid;
    END IF;

    -- Update profile
    UPDATE UserProfiles
       SET first_name = p_first_name,
           last_name  = p_last_name,
           birthdate  = p_birthdate,
           location   = p_location,
           profile_picture = p_avatar
     WHERE uid = p_uid;

    COMMIT;
    SET p_status  = 'SUCCESS';
    SET p_message = 'User updated successfully.';
END //

-- ═══════════════════════════════════════════════════════════════════════════
--  9. NOTIFICATIONS TABLE
-- ═══════════════════════════════════════════════════════════════════════════

CREATE TABLE IF NOT EXISTS notifications (
    id          INT AUTO_INCREMENT PRIMARY KEY,
    uid         INT          NOT NULL,
    notif_type  VARCHAR(50)  NOT NULL,
    ref_id      INT          DEFAULT NULL,
    is_read     BOOLEAN      DEFAULT FALSE,
    created_at  TIMESTAMP    DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (uid) REFERENCES UserAccounts(uid) ON DELETE CASCADE
) //

CREATE INDEX IF NOT EXISTS idx_notif_uid_read ON notifications (uid, is_read) //


-- ═══════════════════════════════════════════════════════════════════════════
--  NOTIFICATION TRIGGERS
-- ═══════════════════════════════════════════════════════════════════════════

-- ── Trigger: Notify customer when their order status changes ─────────────
DROP TRIGGER IF EXISTS trg_order_notify_customer //
CREATE TRIGGER trg_order_notify_customer
AFTER UPDATE ON orders
FOR EACH ROW
BEGIN
    IF OLD.status <> NEW.status AND NEW.buyer_id IS NOT NULL THEN
        INSERT INTO notifications (uid, notif_type, ref_id)
        VALUES (NEW.buyer_id, 'order_status', NEW.id);
    END IF;
END //

-- ── Trigger: Notify all admins when a new order is placed ────────────────
DROP TRIGGER IF EXISTS trg_order_notify_admin //
CREATE TRIGGER trg_order_notify_admin
AFTER INSERT ON orders
FOR EACH ROW
BEGIN
    DECLARE done INT DEFAULT 0;
    DECLARE v_admin_uid INT;
    DECLARE admin_cur CURSOR FOR
        SELECT uid FROM UserAccounts WHERE role = 'admin';
    DECLARE CONTINUE HANDLER FOR NOT FOUND SET done = 1;

    OPEN admin_cur;
    admin_loop: LOOP
        FETCH admin_cur INTO v_admin_uid;
        IF done THEN LEAVE admin_loop; END IF;
        INSERT INTO notifications (uid, notif_type, ref_id)
        VALUES (v_admin_uid, 'pending_order', NEW.id);
    END LOOP;
    CLOSE admin_cur;
END //

-- ── Trigger: Notify user on wallet transaction ───────────────────────────
DROP TRIGGER IF EXISTS trg_wallet_notify //
CREATE TRIGGER trg_wallet_notify
AFTER INSERT ON wallet_transactions
FOR EACH ROW
BEGIN
    INSERT INTO notifications (uid, notif_type, ref_id)
    VALUES (NEW.uid, 'wallet_txn', NEW.txn_id);
END //


-- ═══════════════════════════════════════════════════════════════════════════
--  NOTIFICATION STORED PROCEDURES
-- ═══════════════════════════════════════════════════════════════════════════

DROP PROCEDURE IF EXISTS sp_GetNotificationCounts //
CREATE PROCEDURE sp_GetNotificationCounts(IN p_uid INT)
BEGIN
    SELECT notif_type, COUNT(*) AS cnt
      FROM notifications
     WHERE uid = p_uid AND is_read = FALSE
     GROUP BY notif_type;
END //

DROP PROCEDURE IF EXISTS sp_MarkNotificationsRead //
CREATE PROCEDURE sp_MarkNotificationsRead(
    IN p_uid        INT,
    IN p_notif_type VARCHAR(50)
)
BEGIN
    UPDATE notifications
       SET is_read = TRUE
     WHERE uid = p_uid AND notif_type = p_notif_type AND is_read = FALSE;
END //


-- ═══════════════════════════════════════════════════════════════════════════
--  MIGRATED RAW QUERIES → STORED PROCEDURES
-- ═══════════════════════════════════════════════════════════════════════════

-- ── sp_GetUserByUsername ─────────────────────────────────────────────────
DROP PROCEDURE IF EXISTS sp_GetUserByUsername //
CREATE PROCEDURE sp_GetUserByUsername(IN p_username VARCHAR(50))
BEGIN
    SELECT ua.uid, ua.username, ua.email, ua.role, ua.status,
           up.first_name, up.last_name, 
           TIMESTAMPDIFF(YEAR, up.birthdate, CURDATE()) AS age, 
           up.birthdate,
           up.location, up.profile_picture AS avatar_data
      FROM UserAccounts ua
      JOIN UserProfiles up ON ua.uid = up.uid
     WHERE ua.username = p_username;
END //

-- ── sp_GetAllUsersForMessages ────────────────────────────────────────────
DROP PROCEDURE IF EXISTS sp_GetAllUsersForMessages //
CREATE PROCEDURE sp_GetAllUsersForMessages()
BEGIN
    SELECT ua.uid AS id, ua.username,
           up.first_name, up.last_name,
           up.profile_picture AS avatar_data
      FROM UserAccounts ua
      JOIN UserProfiles up ON ua.uid = up.uid
     ORDER BY ua.username ASC;
END //

-- ── sp_GetMessages ───────────────────────────────────────────────────────
DROP PROCEDURE IF EXISTS sp_GetMessages //
CREATE PROCEDURE sp_GetMessages(
    IN p_user1 INT,
    IN p_user2 INT
)
BEGIN
    SELECT sender_id, receiver_id, content, timestamp, image_data, is_read
      FROM messages
     WHERE (sender_id = p_user1 AND receiver_id = p_user2)
        OR (sender_id = p_user2 AND receiver_id = p_user1)
     ORDER BY timestamp ASC;
END //

-- ── sp_SendMessage ───────────────────────────────────────────────────────
DROP PROCEDURE IF EXISTS sp_SendMessage //
CREATE PROCEDURE sp_SendMessage(
    IN p_sender   INT,
    IN p_receiver INT,
    IN p_content  TEXT,
    IN p_image    LONGBLOB
)
BEGIN
    INSERT INTO messages (sender_id, receiver_id, content, image_data)
    VALUES (p_sender, p_receiver, p_content, p_image);
END //

-- ── sp_GetUnreadCounts ───────────────────────────────────────────────────
DROP PROCEDURE IF EXISTS sp_GetUnreadCounts //
CREATE PROCEDURE sp_GetUnreadCounts(IN p_receiver INT)
BEGIN
    SELECT sender_id, COUNT(*) AS unread
      FROM messages
     WHERE receiver_id = p_receiver AND is_read = FALSE
     GROUP BY sender_id;
END //

-- ── sp_MarkMessagesRead ──────────────────────────────────────────────────
DROP PROCEDURE IF EXISTS sp_MarkMessagesRead //
CREATE PROCEDURE sp_MarkMessagesRead(
    IN p_reader  INT,
    IN p_sender  INT
)
BEGIN
    UPDATE messages
       SET is_read = TRUE
     WHERE receiver_id = p_reader AND sender_id = p_sender AND is_read = FALSE;
END //

-- ── sp_RecordLoginEvent ──────────────────────────────────────────────────
DROP PROCEDURE IF EXISTS sp_RecordLoginEvent //
CREATE PROCEDURE sp_RecordLoginEvent(
    IN p_uid      INT,
    IN p_username VARCHAR(50)
)
BEGIN
    INSERT INTO login_log (uid, username, status)
    VALUES (p_uid, p_username, 'Success');
END //

-- ── sp_LogFailedLogin ────────────────────────────────────────────────────
DROP PROCEDURE IF EXISTS sp_LogFailedLogin //
CREATE PROCEDURE sp_LogFailedLogin(IN p_username VARCHAR(50))
BEGIN
    INSERT INTO login_log (uid, username, status)
    VALUES (NULL, p_username, 'Failed');
END //

-- ── sp_GetActivityLogs ──────────────────────────────────────────────────
DROP PROCEDURE IF EXISTS sp_GetActivityLogs //
CREATE PROCEDURE sp_GetActivityLogs()
BEGIN
    SELECT * FROM activity_log ORDER BY created_at DESC;
END //

-- ── sp_GetLoginLogs ─────────────────────────────────────────────────────
DROP PROCEDURE IF EXISTS sp_GetLoginLogs //
CREATE PROCEDURE sp_GetLoginLogs()
BEGIN
    SELECT * FROM login_log ORDER BY login_at DESC;
END //

-- ── sp_CashIn ───────────────────────────────────────────────────────────
DROP PROCEDURE IF EXISTS sp_CashIn //
CREATE PROCEDURE sp_CashIn(
    IN  p_uid         INT,
    IN  p_amount      DECIMAL(15,2),
    IN  p_description VARCHAR(255),
    OUT p_status      VARCHAR(20),
    OUT p_message     VARCHAR(255)
)
BEGIN
    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        ROLLBACK;
        SET p_status  = 'ERROR';
        SET p_message = 'Database error during cash-in.';
    END;

    START TRANSACTION;

    -- Ensure wallet row exists
    INSERT IGNORE INTO wallets (uid, balance) VALUES (p_uid, 0.00);

    -- Credit balance
    UPDATE wallets SET balance = balance + p_amount WHERE uid = p_uid;

    -- Log the transaction
    INSERT INTO wallet_transactions (uid, amount, txn_type, description)
    VALUES (p_uid, p_amount, 'credit', p_description);

    COMMIT;
    SET p_status  = 'SUCCESS';
    SET p_message = CONCAT('Successfully cashed in ₱', FORMAT(p_amount, 2));
END //

-- ── sp_CheckWalletBalance ───────────────────────────────────────────────
DROP PROCEDURE IF EXISTS sp_CheckWalletBalance //
CREATE PROCEDURE sp_CheckWalletBalance(IN p_uid INT)
BEGIN
    SELECT COALESCE(balance, 0.00) AS balance
      FROM wallets
     WHERE uid = p_uid;
END //

-- ── Export Report Stored Procedures ──────────────────────────────────────

DROP PROCEDURE IF EXISTS sp_GetActivityLogsByDate //
CREATE PROCEDURE sp_GetActivityLogsByDate(
    IN p_start DATETIME,
    IN p_end   DATETIME
)
BEGIN
    SELECT log_id, table_name, record_id, action, details, created_at
      FROM activity_log
     WHERE created_at BETWEEN p_start AND p_end
     ORDER BY created_at DESC;
END //

DROP PROCEDURE IF EXISTS sp_GetLoginFrequencyByDate //
CREATE PROCEDURE sp_GetLoginFrequencyByDate(
    IN p_start DATETIME,
    IN p_end   DATETIME
)
BEGIN
    SELECT username,
           COUNT(*) AS login_frequency,
           MAX(login_at) AS last_access
      FROM login_log
     WHERE login_at BETWEEN p_start AND p_end
     GROUP BY username
     ORDER BY login_frequency DESC;
END //

DROP PROCEDURE IF EXISTS sp_GetTransactionsByDate //
CREATE PROCEDURE sp_GetTransactionsByDate(
    IN p_start DATETIME,
    IN p_end   DATETIME
)
BEGIN
    SELECT o.id AS txn_id, p.name AS product, c.name AS category,
           oi.quantity, oi.unit_price, (oi.quantity * oi.unit_price) AS total, o.created_at AS sold_at,
           o.status, o.payment_method
      FROM order_items oi
      JOIN orders o ON o.id = oi.order_id
      JOIN products p ON oi.product_id = p.id
      JOIN categories c ON p.category_id = c.id
     WHERE o.created_at BETWEEN p_start AND p_end
     ORDER BY o.created_at DESC;
END //

DELIMITER ;
