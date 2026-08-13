"""
database.py — Hamster Pet Shop
=================================
Fixes applied
─────────────
1. add_product_db / update_product_db
   - BUG FIX: `cursor` was used before being created (NameError crash).
     Now opens the cursor immediately after getting the connection.

2. record_sale_db
   - Switched from bare callproc to session-variable pattern so OUT params
     are reliably retrieved regardless of mysql-connector version.
   - Removed double-deduction: wallet is NOT debited at order placement;
     deduction happens inside sp_RecordSale on the DB side.

3. update_order_status_db
   - Same session-variable pattern for OUT params.

4. get_wallet_balance_db / cash_in_db
   - Wrapped in a MySQLConnection context manager so every write is
     transactional and rolls back on failure.

5. update_user
   - Added a try/except; raw direct mutations committed properly.

6. _fetch_all / _fetch_one
   - Added explicit cursor close in finally block to prevent leaked cursors.

7. init_db
   - Uses MySQLConnection so the CREATE TABLE block is atomic.

General
-------
- All functions that write data use MySQLConnection (auto-commit / rollback).
- Read-only helpers (get_*) use a plain cursor for performance.
- Consistent column mapping uid→id applied wherever data crosses the app layer.
"""

import hashlib
import os
import datetime

from PyQt5.QtGui  import QPixmap
from PyQt5.QtCore import QByteArray, QBuffer, QIODevice, Qt

from database.db_connection import DatabaseManager, MySQLConnection
from mysql.connector import Error


# ── Convenience alias ─────────────────────────────────────────────────────────

def get_connection() -> MySQLConnection:
    """
    Return a MySQLConnection context manager for transactional use:

        with get_connection() as conn:
            conn.execute("SELECT * FROM products")
            rows = conn.fetchall()

    Auto-COMMITs on success, auto-ROLLBACKs on any exception.
    Savepoints: conn.savepoint() / conn.rollback_to() / conn.release_savepoint()
    """
    return MySQLConnection()


def _hash(pw: str) -> str:
    return hashlib.sha256(pw.encode()).hexdigest()


# ── Image helpers ─────────────────────────────────────────────────────────────

def image_path_to_blob(path: str):
    """Read an image file → PNG bytes for LONGBLOB storage. None if unavailable."""
    if not path or not os.path.exists(path):
        return None
    px = QPixmap(path)
    if px.isNull():
        return None
    return image_pixmap_to_blob(px)


def image_pixmap_to_blob(px: QPixmap):
    """Convert QPixmap → PNG bytes, auto-downscaling to ≤800 px on each side."""
    if not px or px.isNull():
        return None
    max_dim = 800
    if px.width() > max_dim or px.height() > max_dim:
        px = px.scaled(max_dim, max_dim, Qt.KeepAspectRatio, Qt.SmoothTransformation)
    buf = QBuffer()
    buf.open(QIODevice.WriteOnly)
    px.save(buf, "PNG")
    return bytes(buf.data())


def blob_to_pixmap(blob):
    """Convert raw PNG bytes from the DB back to a QPixmap. None if invalid."""
    if not blob:
        return None
    px = QPixmap()
    px.loadFromData(blob, "PNG")
    return px if not px.isNull() else None


# ── Schema / init ─────────────────────────────────────────────────────────────

def _run_sql_script(script_path: str):
    """
    Parse and execute a SQL script file, respecting DELIMITER changes.
    """
    if not os.path.exists(script_path):
        print(f"[DB] Error: SQL script not found: {script_path}")
        return False

    try:
        with open(script_path, "r", encoding="utf-8") as f:
            sql_content = f.read()

        statements = []
        current_stmt = []
        delimiter = ';'
        
        for line in sql_content.splitlines():
            line_stripped = line.strip()
            if line_stripped.startswith('DELIMITER'):
                parts = line_stripped.split()
                if len(parts) > 1:
                    delimiter = parts[1]
                continue
                
            current_stmt.append(line)
            if line_stripped.endswith(delimiter):
                stmt = '\n'.join(current_stmt).strip()
                if stmt.endswith(delimiter):
                    stmt = stmt[:-len(delimiter)]
                if stmt.strip():
                    statements.append(stmt)
                current_stmt = []
        
        if current_stmt:
            stmt = '\n'.join(current_stmt).strip()
            if stmt:
                statements.append(stmt)

        with get_connection() as conn:
            for stmt in statements:
                try:
                    conn.execute(stmt)
                except Error as ex:
                    # Log snippet of failed query safely for Windows console
                    snippet = stmt[:100].replace('\n', ' ')
                    safe_snippet = snippet.encode('ascii', 'replace').decode('ascii')
                    print(f"[DB] Execution failed for: {safe_snippet}...\nError: {ex}")
                    raise
        return True
    except Exception as e:
        print(f"[DB] _run_sql_script error: {e}")
        return False


def init_db():
    """
    Synchronize the database schema with database/mysql_setup.sql.
    """
    print("[DB] init_db: Synchronizing schema...")
    script_path = os.path.join(os.path.dirname(__file__), "mysql_setup.sql")
    
    if _run_sql_script(script_path):
        _seed_admin()
        print("[DB] init_db: Schema synchronized successfully.")
    else:
        print("[DB] init_db: Schema synchronization failed.")


def _seed_admin():
    """Ensure the default admin account exists."""
    try:
        if not check_admin_exists_db():
            create_user(
                {
                    "username":  "admin",
                    "password":  "admin123",
                    "email":     "admin@example.com",
                    "birthday":  "01/01/2000",
                },
                role="admin",
            )
    except Exception as e:
        print(f"[DB] Admin seed error: {e}")


# ── User management ───────────────────────────────────────────────────────────

def create_user(data: dict, role: str = "customer"):
    """Create a new user via sp_CreateUser. Returns uid on success."""
    # Convert MM/DD/YYYY → YYYY-MM-DD
    raw_date = data.get("birthday", "")
    try:
        dt = datetime.datetime.strptime(raw_date, "%m/%d/%Y")
        data["birthdate"] = dt.strftime("%Y-%m-%d")
    except Exception:
        data["birthdate"] = None

    if "password" in data:
        data["password"] = _hash(data["password"])

    avatar_blob = image_pixmap_to_blob(data.get("avatar"))
    status, msg, uid = DatabaseManager().createUser(data, role, avatar_blob)
    if status != "SUCCESS":
        raise Exception(msg)
    return uid


def update_user(uid: int, data: dict) -> None:
    """Update user account and profile via sp_UpdateUser stored procedure."""
    try:
        avatar_blob = image_pixmap_to_blob(data.get("avatar"))

        # Convert MM/DD/YYYY → YYYY-MM-DD
        raw_date  = data.get("birthday", "")
        birthdate = None
        try:
            dt        = datetime.datetime.strptime(raw_date, "%m/%d/%Y")
            birthdate = dt.strftime("%Y-%m-%d")
        except Exception:
            pass

        hashed_pw = _hash(data["password"]) if data.get("password") else ""

        with get_connection() as conn:
            result = conn.callproc_out(
                "sp_UpdateUser",
                (
                    uid,
                    hashed_pw,
                    data.get("email", ""),
                    data.get("first_name", ""),
                    data.get("last_name", ""),
                    birthdate,
                    data.get("location", ""),
                    avatar_blob,
                ),
                2,  # OUT: p_status, p_message
            )
            status, message = result
            if status != "SUCCESS":
                print(f"[DB] update_user SP returned: {status} — {message}")
    except Error as e:
        print(f"[DB] update_user error: {e}")


def get_user_by_username(username: str) -> dict | None:
    """Return the user dict for a given username, or None.
    Uses sp_GetUserByUsername stored procedure."""
    try:
        user = _fetch_one("sp_GetUserByUsername", [username])
        if user:
            if "uid" in user and "id" not in user:
                user["id"] = user["uid"]
            if user.get("birthdate"):
                if isinstance(user["birthdate"], datetime.date):
                    user["birthday"] = user["birthdate"].strftime("%m/%d/%Y")
                else:
                    user["birthday"] = user["birthdate"]
        return user
    except Error as e:
        print(f"[DB] get_user_by_username error: {e}")
        return None


def verify_login(username: str, password: str):
    """Verify login via sp_VerifyUser and return the user dict (or None)."""
    hashed_pw = _hash(password)
    user      = DatabaseManager().userAuth(username, hashed_pw)

    if user and user.get("birthdate"):
        if isinstance(user["birthdate"], datetime.date):
            user["birthday"] = user["birthdate"].strftime("%m/%d/%Y")
        else:
            user["birthday"] = user["birthdate"]
    return user


def get_all_users() -> list:
    """Fetch all users for the messaging contacts list.
    Uses sp_GetAllUsersForMessages stored procedure."""
    return _fetch_all("sp_GetAllUsersForMessages")


def get_messages(user1_id: int, user2_id: int) -> list:
    """Retrieve all messages between two users, ordered by timestamp.
    Uses sp_GetMessages stored procedure."""
    try:
        msgs = _fetch_all("sp_GetMessages", [user1_id, user2_id])
        for m in msgs:
            if isinstance(m.get("timestamp"), datetime.datetime):
                m["timestamp"] = m["timestamp"].strftime("%Y-%m-%d %H:%M:%S")
        return msgs
    except Error as e:
        print(f"[DB] get_messages error: {e}")
        return []


def send_message(sender_id: int, receiver_id: int, content: str, image_blob=None):
    """Insert a new message into the database.
    Uses sp_SendMessage stored procedure."""
    try:
        with get_connection() as conn:
            conn.callproc("sp_SendMessage", (sender_id, receiver_id, content, image_blob))
    except Error as e:
        print(f"[DB] send_message error: {e}")


def get_unread_counts_db(receiver_id: int) -> dict:
    """Return dictionary of sender_id -> unread count for a given receiver.
    Uses sp_GetUnreadCounts stored procedure."""
    try:
        rows = _fetch_all("sp_GetUnreadCounts", [receiver_id])
        return {r["sender_id"]: r["unread"] for r in rows}
    except Error as e:
        print(f"[DB] get_unread_counts_db error: {e}")
        return {}


def mark_messages_as_read_db(user1_id: int, user2_id: int):
    """Mark all messages from user2_id to user1_id (the logged in user) as read.
    Uses sp_MarkMessagesRead stored procedure."""
    try:
        with get_connection() as conn:
            conn.callproc("sp_MarkMessagesRead", (user1_id, user2_id))
    except Error as e:
        print(f"[DB] mark_messages_as_read_db error: {e}")


# ── Login logging ─────────────────────────────────────────────────────────────

def record_login_event(user: dict):
    """Record a successful login in the login_log table.
    Uses sp_RecordLoginEvent stored procedure."""
    try:
        uid = user.get("id") or user.get("uid")
        with get_connection() as conn:
            conn.callproc("sp_RecordLoginEvent", (uid, user.get("username", "")))
    except Error as e:
        print(f"[DB] record_login_event error: {e}")

def log_failed_login_db(username: str):
    """Record a failed login in the login_log table.
    Uses sp_LogFailedLogin stored procedure."""
    try:
        with get_connection() as conn:
            conn.callproc("sp_LogFailedLogin", (username,))
    except Error as e:
        print(f"[DB] log_failed_login_db error: {e}")


# ── Stored Procedure Write Wrappers ───────────────────────────────────────────

def add_product_db(name, category, price, stock, image_data=None):
    """
    Call sp_AddProduct.
    Returns (status: str, message: str, inserted_id: int|None).
    """
    try:
        with get_connection() as conn:
            return conn.callproc_out("sp_AddProduct", (name, category, price, stock, image_data), 3)
    except Error as e:
        print(f"[DB] add_product_db error: {e}")
        return "ERROR", str(e), None


def update_product_db(product_id, name, category, price, stock, image_data=None):
    """
    Call sp_UpdateProduct.
    Returns (status: str, message: str).
    """
    try:
        with get_connection() as conn:
            return conn.callproc_out("sp_UpdateProduct", (product_id, name, category, price, stock, image_data), 2)
    except Error as e:
        print(f"[DB] update_product_db error: {e}")
        return "ERROR", str(e)


def delete_product_db(product_id):
    """
    Call sp_DeleteProduct.
    Returns (status: str, message: str).
    """
    try:
        with get_connection() as conn:
            return conn.callproc_out("sp_DeleteProduct", (product_id,), 2)
    except Error as e:
        print(f"[DB] delete_product_db error: {e}")
        return "ERROR", str(e)


def record_sale_db(product_id, quantity, unit_price, buyer_id, payment_method="Cash"):
    """
    Call sp_RecordSale.
    Returns (status: str, message: str, order_id: int|None).
    """
    try:
        with get_connection() as conn:
            return conn.callproc_out("sp_RecordSale", (product_id, quantity, unit_price, buyer_id, payment_method), 3)
    except Error as e:
        print(f"[DB] record_sale_db error: {e}")
        return "ERROR", str(e), None


def update_order_status_db(order_id, new_status):
    """
    Call sp_UpdateOrderStatus.
    Returns (status: str, message: str).
    """
    try:
        with get_connection() as conn:
            return conn.callproc_out("sp_UpdateOrderStatus", (order_id, new_status), 2)
    except Error as e:
        print(f"[DB] update_order_status_db error: {e}")
        return "ERROR", str(e)


def checkout_cart_db(buyer_id: int, cart: list, pay_method: str = "Wallet"):
    """
    Atomically processes an entire cart.
    Returns (status, message).
    Uses sp_CheckWalletBalance for validation, then sp_CreateOrder and sp_AddOrderItem.
    """
    try:
        with get_connection() as conn:
            # Validate wallet balance before placing the order
            if pay_method == "Wallet":
                grand_total = sum(item["price"] * item["qty"] for item in cart)
                bal_rows = conn.callproc("sp_CheckWalletBalance", (buyer_id,))
                balance = float(bal_rows[0]["balance"]) if bal_rows else 0.0
                if balance < grand_total:
                    return "FAIL", (
                        f"Insufficient wallet balance.\n\n"
                        f"Available : ₱{balance:,.2f}\n"
                        f"Required  : ₱{grand_total:,.2f}\n\n"
                        f"Please cash-in ₱{grand_total - balance:,.2f} or more before checking out."
                    )

            # Create Order
            result = conn.callproc_out("sp_CreateOrder", (buyer_id, pay_method), 3)
            status, msg, order_id = result
            if status != "SUCCESS":
                return status, msg

            # Process each item
            for item in cart:
                conn.callproc("sp_AddOrderItem", (order_id, item["pid"], item["qty"], item["price"]))

            # Deduct wallet immediately to prevent double-spending
            if pay_method == "Wallet":
                conn.execute(
                    "UPDATE wallets SET balance = balance - %s WHERE uid = %s",
                    (grand_total, buyer_id))
                conn.execute(
                    "INSERT INTO wallet_transactions (uid, amount, txn_type, description) "
                    "VALUES (%s, %s, 'debit', %s)",
                    (buyer_id, grand_total,
                     f"Payment for order #{order_id} (pending approval)"))
                conn.execute(
                    "UPDATE orders SET payment_status = 'Paid' WHERE id = %s",
                    (order_id,))

            # If we get here, everything succeeded. The context manager will COMMIT.
            return "SUCCESS", "Checkout complete"
    except Exception as e:
        print(f"[DB] checkout_cart_db error: {e}")
        return "ERROR", str(e)



# ── Data Retrieval Wrappers ───────────────────────────────────────────────────

def _fetch_all(proc_name: str, params=None) -> list:
    """Call a SELECT stored procedure and return a list of row-dicts."""
    try:
        with get_connection() as conn:
            return conn.callproc(proc_name, params or ())
    except Error as e:
        print(f"[DB] _fetch_all({proc_name}) error: {e}")
        return []


def _fetch_one(proc_name: str, params=None):
    rows = _fetch_all(proc_name, params)
    return rows[0] if rows else None


def get_dashboard_metrics_db():
    return _fetch_one("sp_GetDashboardMetrics")

def get_recent_products_db():
    return _fetch_all("sp_GetRecentProducts")

def get_recent_sales_db():
    return _fetch_all("sp_GetRecentSales")

def get_sales_data_last_30_days_db():
    return _fetch_all("sp_GetSalesDataLast30Days")

def get_revenue_by_category_db():
    return _fetch_all("sp_GetRevenueByCategory")

def get_top_products_db():
    return _fetch_all("sp_GetTopProducts")

def get_all_sales_db():
    return _fetch_all("sp_GetAllSales")

def get_sales_metrics_db():
    return _fetch_one("sp_GetSalesMetrics")

def get_all_products_db(include_image: bool = True):
    return _fetch_all("sp_GetAllProducts", [include_image])

def get_shop_products_db(include_image: bool = True):
    return _fetch_all("sp_GetShopProducts", [include_image])

def get_customer_orders_db(buyer_id: int):
    return _fetch_all("sp_GetCustomerOrders", [buyer_id])

def get_admin_orders_db():
    return _fetch_all("sp_GetAdminOrders")

def check_admin_exists_db() -> bool:
    row = _fetch_one("sp_CheckAdminExists")
    return row is not None

def check_product_stock_db(product_id: int) -> int:
    row = _fetch_one("sp_CheckProductStock", [product_id])
    return row["stock"] if row else 0

def get_low_stock_products_db():
    return _fetch_all("sp_GetLowStockProducts")

def get_activity_logs_db():
    """Retrieve all activity logs.
    Uses sp_GetActivityLogs stored procedure."""
    return _fetch_all("sp_GetActivityLogs")

def get_login_logs_db():
    """Retrieve all login logs.
    Uses sp_GetLoginLogs stored procedure."""
    return _fetch_all("sp_GetLoginLogs")


# ── Wallet Wrappers ───────────────────────────────────────────────────────────

def get_wallet_balance_db(uid: int) -> float:
    """
    Return the current wallet balance for a user.
    Auto-creates a wallet row if none exists yet.
    Uses sp_GetWalletBalance stored procedure.
    """
    try:
        row = _fetch_one("sp_GetWalletBalance", [uid])
        return float(row["balance"]) if row else 0.0
    except Error as e:
        print(f"[DB] get_wallet_balance_db error: {e}")
        return 0.0


def cash_in_db(uid: int, amount: float, description: str = "Cash-in"):
    """
    Credit a user's wallet and record the transaction.
    Uses sp_CashIn stored procedure for atomic execution.
    """
    try:
        with get_connection() as conn:
            result = conn.callproc_out("sp_CashIn", (uid, amount, description), 2)
            return result[0], result[1]
    except Error as e:
        print(f"[DB] cash_in_db error: {e}")
        return "ERROR", str(e)




def get_wallet_transactions_db(uid: int):
    """Return all wallet transaction history for a user, newest first.
    Uses sp_GetWalletTransactions stored procedure."""
    try:
        rows = _fetch_all("sp_GetWalletTransactions", [uid])
        for r in rows:
            if isinstance(r.get("created_at"), datetime.datetime):
                r["created_at"] = r["created_at"].strftime("%Y-%m-%d %H:%M:%S")
        return rows
    except Error as e:
        print(f"[DB] get_wallet_transactions_db error: {e}")
        return []


# ── Cart Wrappers ─────────────────────────────────────────────────────────────

def add_to_cart_db(uid: int, product_id: int, qty: int):
    """Add an item to the user's persistent cart via sp_AddToCart."""
    try:
        with get_connection() as conn:
            return conn.callproc_out("sp_AddToCart", (uid, product_id, qty), 2)
    except Error as e:
        print(f"[DB] add_to_cart_db error: {e}")
        return "ERROR", str(e)


def update_cart_qty_db(uid: int, product_id: int, qty: int):
    """Set exact quantity for a cart item via sp_UpdateCartQty."""
    try:
        with get_connection() as conn:
            return conn.callproc_out("sp_UpdateCartQty", (uid, product_id, qty), 2)
    except Error as e:
        print(f"[DB] update_cart_qty_db error: {e}")
        return "ERROR", str(e)


def remove_from_cart_db(uid: int, product_id: int):
    """Remove a single item from the user's cart."""
    try:
        with get_connection() as conn:
            conn.callproc("sp_RemoveFromCart", (uid, product_id))
    except Error as e:
        print(f"[DB] remove_from_cart_db error: {e}")


def clear_cart_db(uid: int):
    """Remove all items from the user's cart."""
    try:
        with get_connection() as conn:
            conn.callproc("sp_ClearCart", (uid,))
    except Error as e:
        print(f"[DB] clear_cart_db error: {e}")


def get_cart_db(uid: int) -> list:
    """Fetch the user's persistent cart with full product details."""
    return _fetch_all("sp_GetCart", [uid])


def validate_cart_stock_db(uid: int) -> list:
    """Validate stock availability for all items in the user's cart."""
    return _fetch_all("sp_ValidateCartStock", [uid])


# ── Notification Wrappers ─────────────────────────────────────────────────────

def get_notification_counts_db(uid: int) -> dict:
    """Return unread notification counts grouped by type.
    Uses sp_GetNotificationCounts stored procedure.
    Returns dict like {'pending_order': 3, 'order_status': 1, 'wallet_txn': 2}
    """
    try:
        rows = _fetch_all("sp_GetNotificationCounts", [uid])
        return {r["notif_type"]: int(r["cnt"]) for r in rows}
    except Error as e:
        print(f"[DB] get_notification_counts_db error: {e}")
        return {}


def mark_notifications_read_db(uid: int, notif_type: str):
    """Mark all notifications of a given type as read for a user.
    Uses sp_MarkNotificationsRead stored procedure."""
    try:
        with get_connection() as conn:
            conn.callproc("sp_MarkNotificationsRead", (uid, notif_type))
    except Error as e:
        print(f"[DB] mark_notifications_read_db error: {e}")


# ── Export Report Wrappers ────────────────────────────────────────────────────

def get_activity_logs_by_date_db(start: str, end: str) -> list:
    """Get activity logs within a date range.
    Uses sp_GetActivityLogsByDate stored procedure."""
    return _fetch_all("sp_GetActivityLogsByDate", [start, end])


def get_login_frequency_by_date_db(start: str, end: str) -> list:
    """Get login frequency summary within a date range.
    Uses sp_GetLoginFrequencyByDate stored procedure."""
    return _fetch_all("sp_GetLoginFrequencyByDate", [start, end])


def get_transactions_by_date_db(start: str, end: str) -> list:
    """Get transaction details within a date range.
    Uses sp_GetTransactionsByDate stored procedure."""
    return _fetch_all("sp_GetTransactionsByDate", [start, end])
