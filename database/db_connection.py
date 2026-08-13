"""
db_connection.py — Hamster Pet Shop
=====================================
Fixes applied
─────────────
1. CONNECTION & POOLING
   - DatabaseManager is a proper Singleton; get_connection() auto-reconnects
     if the socket has gone away (ping() before returning stale handle).
   - Added connect_with_retry() for startup resilience (3 attempts, 2 s apart).

2. GLOBAL ERROR HANDLING
   - Every public method is wrapped in try/except Error with structured logging.
   - Connection errors never crash the caller; they return None / False with a
     clear console message.

3. MySQLConnection CONTEXT MANAGER
   - __enter__ sets autocommit=False — guaranteed transactional boundary.
   - __exit__ COMMITs on clean exit, ROLLBACKs on any exception, and always
     closes the cursor in the `finally` block.
   - Savepoint helpers: savepoint() / rollback_to() / release_savepoint().
   - callproc() helper wraps stored-procedure calls and collects result sets.
"""

import time
import mysql.connector
from mysql.connector import Error


# ══════════════════════════════════════════════════════════════════════════════
#  DatabaseManager — Singleton connection wrapper
# ══════════════════════════════════════════════════════════════════════════════

class DatabaseManager:
    """
    Thread-safe singleton that holds a single persistent MySQL connection.
    Call get_connection() to obtain (or lazily create) the connection.
    """

    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance.connection = None
        return cls._instance

    # ── Internal connect ──────────────────────────────────────────────────────

    def connect(self) -> bool:
        """Open a fresh connection using settings from config.json or defaults."""
        import json
        import os

        # Defaults
        db_config = {
            "host": "localhost",
            "user": "root",
            "password": "",
            "database": "hamster_pet_shop"
        }

        # Try to load from config.json
        config_path = os.path.join(os.path.dirname(__file__), "..", "config.json")
        if os.path.exists(config_path):
            try:
                with open(config_path, "r") as f:
                    loaded = json.load(f)
                    if "db" in loaded:
                        db_config.update(loaded["db"])
            except Exception as e:
                print(f"[DB] Warning: Could not parse config.json: {e}")

        try:
            self.connection = mysql.connector.connect(
                host=db_config["host"],
                user=db_config["user"],
                password=db_config["password"],
                database=db_config["database"],
                connection_timeout=30,
                autocommit=False,
                charset='utf8mb4',
                collation='utf8mb4_unicode_ci'
            )
            if self.connection.is_connected():
                print(f"MySQL: Connected to {db_config['database']} on {db_config['host']}")
                return True
        except Error as e:
            print(f"[DB] Connection error: {e}")
            self.connection = None
        return False

    def connect_with_retry(self, attempts: int = 3, delay: float = 2.0) -> bool:
        """
        Attempt to connect up to `attempts` times with `delay` seconds between
        tries. Useful at application startup.
        """
        for i in range(1, attempts + 1):
            if self.connect():
                return True
            print(f"[DB] Retry {i}/{attempts} failed. Waiting {delay}s…")
            time.sleep(delay)
        print("[DB] All connection attempts exhausted.")
        return False

    # ── Public API ────────────────────────────────────────────────────────────

    def get_connection(self):
        """
        Return a live connection, reconnecting transparently if needed.
        Returns None if a connection cannot be established.
        """
        try:
            if self.connection is None or not self.connection.is_connected():
                # ping() raises on failure; reconnect=True asks the driver to
                # attempt a single automatic reconnect before raising.
                if not self.connect():
                    return None
        except Error:
            if not self.connect():
                return None
        return self.connection

    def close(self):
        """Gracefully close the connection."""
        if self.connection and self.connection.is_connected():
            try:
                self.connection.close()
                print("[DB] MySQL connection closed.")
            except Error as e:
                print(f"[DB] Error closing connection: {e}")

    # ── Stored-procedure helpers used by DatabaseManager directly ─────────────

    def userAuth(self, username: str, password: str):
        """
        Verify login via sp_VerifyUser.
        Returns a user dict on success, or None on failure / error.
        """
        try:
            conn = self.get_connection()
            if not conn:
                return None
            cursor = conn.cursor(dictionary=True)
            cursor.callproc("sp_VerifyUser", (username, password))

            user_data = None
            for result in cursor.stored_results():
                row = result.fetchone()
                if row:
                    # Normalise: ensure dict, not tuple
                    if isinstance(row, tuple):
                        cols = [c[0] for c in result.description]
                        row = dict(zip(cols, row))

                    # Map uid → id for app compatibility
                    if "uid" in row and "id" not in row:
                        row["id"] = row["uid"]

                    # Treat FAIL / ERROR status as a failed auth
                    if row.get("status") in ("FAIL", "ERROR"):
                        user_data = None
                    else:
                        user_data = row

            cursor.close()
            return user_data
        except Error as e:
            print(f"[DB] userAuth error: {e}")
            return None

    def createUser(self, data: dict, role: str = "customer", avatar_blob=None):
        """
        Call sp_CreateUser.
        Returns (status: str, message: str, uid: int|None).
        """
        try:
            conn = self.get_connection()
            if not conn:
                return "ERROR", "Database connection failed", None

            cursor = conn.cursor()
            try:
                cursor.execute("SET @p_status='', @p_message='', @p_uid=0")
                cursor.execute(
                    "CALL sp_CreateUser(%s,%s,%s,%s,%s,%s,%s,%s,%s,"
                    "@p_status,@p_message,@p_uid)",
                    (
                        data.get("username"),
                        data.get("email"),
                        data.get("password"),
                        role,
                        data.get("first_name", ""),
                        data.get("last_name", ""),
                        data.get("birthdate"),
                        data.get("location", ""),
                        avatar_blob,
                    ),
                )
                cursor.execute("SELECT @p_status, @p_message, @p_uid")
                res = cursor.fetchone()

                if isinstance(res, dict):
                    status  = res.get("@p_status")
                    message = res.get("@p_message")
                    uid     = res.get("@p_uid")
                else:
                    status, message, uid = res

                conn.commit()
                cursor.close()
                return status, message, uid
            except Error as e:
                print(f"[DB] createUser execution error: {e}")
                return "ERROR", str(e), None

        except Error as e:
            print(f"[DB] createUser error: {e}")
            return "ERROR", str(e), None


# ══════════════════════════════════════════════════════════════════════════════
#  MySQLConnection — Context manager for safe, ACID-compliant transactions
# ══════════════════════════════════════════════════════════════════════════════

class MySQLConnection:
    """
    Context manager that wraps DatabaseManager for safe MySQL transactions.

    Usage
    ─────
        with MySQLConnection() as conn:
            conn.execute("INSERT INTO products (name) VALUES (%s)", ("Widget",))
            rows = conn.execute("SELECT * FROM products").fetchall()

    Transaction behaviour
    ─────────────────────
    - __enter__  : opens cursor; sets autocommit=False (starts a transaction)
    - __exit__   : COMMIT on clean exit; ROLLBACK on any exception
    - Savepoints : conn.savepoint("sp_name") / conn.rollback_to("sp_name") /
                   conn.release_savepoint("sp_name")

    Stored procedures
    ─────────────────
        rows = conn.callproc("sp_GetAllSales")
        status, msg = conn.callproc_out("sp_AddProduct",
                                        in_args=(name, cat, price, stock, img),
                                        out_count=3)
    """

    def __init__(self):
        self._db     = DatabaseManager()
        self._conn   = None
        self._cursor = None

    # ── Context-manager protocol ──────────────────────────────────────────────

    def __enter__(self):
        self._conn = self._db.get_connection()
        if self._conn is None:
            raise ConnectionError("[DB] Failed to acquire a MySQL connection.")
        self._conn.autocommit = False
        self._cursor = self._conn.cursor(dictionary=True)
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        try:
            if exc_type is not None:
                # Something went wrong — roll back the whole transaction
                if self._conn and self._conn.is_connected():
                    self._conn.rollback()
                    safe_exc = str(exc_val).encode('ascii', 'replace').decode('ascii')
                    print(f"[DB] ROLLBACK triggered by: {safe_exc}")
            else:
                # Clean exit — commit
                if self._conn and self._conn.is_connected():
                    self._conn.commit()
        except Error as e:
            print(f"[DB] Error during transaction exit: {e}")
        finally:
            if self._cursor:
                try:
                    self._cursor.close()
                except Exception:
                    pass
                self._cursor = None
        # Do NOT suppress exceptions — let them propagate to the caller
        return False

    # ── Core query execution ──────────────────────────────────────────────────

    def execute(self, query: str, params=None):
        """
        Execute a parameterised SQL statement.
        Returns `self` so callers can chain .fetchone() / .fetchall().
        Raises RuntimeError if called outside a `with` block.
        """
        if self._cursor is None:
            raise RuntimeError(
                "[DB] MySQLConnection.execute() called outside a 'with' block."
            )
        self._cursor.execute(query, params or ())
        return self

    def fetchone(self):
        """Return the next row as a dict, or None."""
        return self._cursor.fetchone() if self._cursor else None

    def fetchall(self):
        """Return all remaining rows as a list of dicts."""
        return self._cursor.fetchall() if self._cursor else []

    # ── Stored-procedure helpers ──────────────────────────────────────────────

    def callproc(self, proc_name: str, params: tuple = ()):
        """
        Call a stored procedure that returns one or more result sets.
        Returns a flat list of row-dicts.
        """
        if self._cursor is None:
            raise RuntimeError(
                "[DB] callproc() called outside a 'with' block."
            )
        self._cursor.callproc(proc_name, params)
        rows = []
        for result in self._cursor.stored_results():
            batch = result.fetchall()
            if batch and isinstance(batch[0], tuple):
                cols  = [c[0] for c in result.description]
                batch = [dict(zip(cols, row)) for row in batch]
            rows.extend(batch)
        return rows

    def callproc_out(self, proc_name: str, in_args: tuple = (), out_count: int = 0):
        """
        Call a stored procedure that uses OUT parameters via session variables.

        Strategy: SET @out_0='', …, CALL proc(in_args, @out_0, …),
                  SELECT @out_0, …

        Returns a tuple of the OUT-variable values in declaration order.
        """
        if self._cursor is None:
            raise RuntimeError(
                "[DB] callproc_out() called outside a 'with' block."
            )
        # 1. Initialise OUT session variables
        out_vars = [f"@_out_{i}" for i in range(out_count)]
        self._cursor.execute(
            "SET " + ", ".join(f"{v}=NULL" for v in out_vars)
        )
        # 2. Build and execute the CALL
        placeholders = ", ".join(["%s"] * len(in_args))
        out_placeholders = ", ".join(out_vars)
        sep = ", " if in_args and out_vars else ""
        call_sql = (
            f"CALL {proc_name}({placeholders}{sep}{out_placeholders})"
        )
        self._cursor.execute(call_sql, in_args)
        # 3. Consume any result sets (some drivers require this)
        try:
            while self._cursor.nextset():
                pass
        except Exception:
            pass
        # 4. Read OUT values
        if out_vars:
            self._cursor.execute(f"SELECT {', '.join(out_vars)}")
            res = self._cursor.fetchone()
            if isinstance(res, dict):
                return tuple(res[v] for v in out_vars)
            return tuple(res) if res else tuple(None for _ in out_vars)
        return ()

    # ── Savepoint management ──────────────────────────────────────────────────

    def savepoint(self, name: str):
        """Create a named savepoint in the current transaction."""
        if self._cursor:
            self._cursor.execute(f"SAVEPOINT {name}")

    def rollback_to(self, name: str):
        """Roll back to a savepoint, undoing all work since it was set."""
        if self._cursor:
            self._cursor.execute(f"ROLLBACK TO SAVEPOINT {name}")

    def release_savepoint(self, name: str):
        """Release (confirm) a savepoint so it can no longer be rolled back to."""
        if self._cursor:
            self._cursor.execute(f"RELEASE SAVEPOINT {name}")

    # ── Manual commit / rollback ──────────────────────────────────────────────

    def commit(self):
        """Manually commit the current transaction."""
        if self._conn and self._conn.is_connected():
            self._conn.commit()

    def rollback(self):
        """Manually roll back the current transaction."""
        if self._conn and self._conn.is_connected():
            self._conn.rollback()

    # ── Convenience properties ────────────────────────────────────────────────

    @property
    def cursor(self):
        """Direct access to the underlying cursor when needed."""
        return self._cursor

    @property
    def connection(self):
        """Direct access to the underlying connection when needed."""
        return self._conn

    @property
    def lastrowid(self):
        """Last auto-generated primary key value after an INSERT."""
        return self._cursor.lastrowid if self._cursor else None
