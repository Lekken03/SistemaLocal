import os
import sys
import sqlite3
from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash

# Intentar importar psycopg2 para Neon PostgreSQL si está disponible
try:
    import psycopg2
    import psycopg2.extras
    PSYCOPG2_AVAILABLE = True
except ImportError:
    PSYCOPG2_AVAILABLE = False

if getattr(sys, "frozen", False):
    BASE_DIR = os.path.abspath(os.path.dirname(sys.executable))
else:
    BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
DB_PATH = os.path.join(BASE_DIR, 'database.db')

DEFAULT_SETTINGS = {
    'store_name': 'NovaStore Catálogo & POS',
    'store_slogan': 'Catálogo digital y Punto de Venta multimoneda',
    'whatsapp_number': '573001234567',
    'currency_symbol': '$ COP',
    'store_address': 'Av. Principal #10-20 - Envíos a todo el país',
    'admin_pin': '1234',
    'logo_base64': '',
    'favicon_base64': ''
}

DEFAULT_RATES = {
    'usd_rate': 3800.0,
    'ves_rate': 105.55,
    'bcv_rate': 36.50,
    'updated_at': datetime.now().strftime('%Y-%m-%d %H:%M'),
    'updated_by': 'sistema'
}

DEFAULT_CATEGORIES = [
    {'id': 1, 'name': 'Tecnología', 'icon': 'fas fa-mobile-alt'},
    {'id': 2, 'name': 'Moda y Calzado', 'icon': 'fas fa-tshirt'},
    {'id': 3, 'name': 'Hogar y Cocina', 'icon': 'fas fa-home'},
    {'id': 4, 'name': 'Accesorios', 'icon': 'fas fa-gem'},
    {'id': 5, 'name': 'Ofertas Flash', 'icon': 'fas fa-bolt'}
]

def get_database_url():
    """Detecta variables de entorno comunes para Neon / PostgreSQL en Vercel"""
    return (
        os.environ.get('DATABASE_URL') or 
        os.environ.get('POSTGRES_URL') or 
        os.environ.get('POSTGRES_PRISMA_URL') or
        os.environ.get('POSTGRES_URL_NON_POOLING')
    )

def is_postgres():
    return bool(get_database_url()) and PSYCOPG2_AVAILABLE

def get_connection():
    db_url = get_database_url()
    if db_url and PSYCOPG2_AVAILABLE:
        if db_url.startswith('postgres://'):
            db_url = db_url.replace('postgres://', 'postgresql://', 1)
        conn = psycopg2.connect(
            db_url,
            cursor_factory=psycopg2.extras.RealDictCursor
        )
        return conn
    else:
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        return conn

def format_row(row):
    """Convierte filas a dict estándar y tipos JSON serializables (convierte Decimals a float)"""
    if not row:
        return None
    d = dict(row)
    for field in ['price', 'original_price', 'cost_price', 'total_cop', 'total_usd', 'total_ves', 
                  'usd_rate', 'ves_rate', 'bcv_rate', 'tasa_usd', 'tasa_ves', 'price_cop', 'subtotal_cop',
                  'amount_received', 'change_due', 'unit_cost', 'subtotal_cost', 'total_cost',
                  'sum_cop', 'sum_usd', 'sum_ves', 'total_investment']:
        if field in d:
            if d[field] is not None:
                try:
                    d[field] = float(d[field])
                except (ValueError, TypeError):
                    d[field] = 0.0
            else:
                d[field] = 0.0

    if 'tasa_usd' in d or 'usd_rate' in d:
        t_u = d.get('tasa_usd') if (d.get('tasa_usd') and float(d.get('tasa_usd') or 0) > 0) else d.get('usd_rate', 3800.0)
        d['tasa_usd'] = float(t_u or 3800.0)
        d['usd_rate'] = float(t_u or 3800.0)
    if 'tasa_ves' in d or 'ves_rate' in d:
        t_v = d.get('tasa_ves') if (d.get('tasa_ves') and float(d.get('tasa_ves') or 0) > 0) else d.get('ves_rate', 105.55)
        d['tasa_ves'] = float(t_v or 105.55)
        d['ves_rate'] = float(t_v or 105.55)

    for int_field in ['stock', 'total_orders', 'total_supplies', 'items_count']:
        if int_field in d:
            if d[int_field] is not None:
                try:
                    d[int_field] = int(d[int_field])
                except (ValueError, TypeError):
                    d[int_field] = 0
            else:
                d[int_field] = 0

    if 'stock' not in d or d['stock'] is None:
        d['stock'] = 0

    if 'cost_price' not in d or d['cost_price'] is None:
        d['cost_price'] = 0.0

    if 'total_cost' not in d or d['total_cost'] is None:
        d['total_cost'] = 0.0

    if 'codigo_barras' not in d or d['codigo_barras'] is None:
        d['codigo_barras'] = ''
    else:
        d['codigo_barras'] = str(d['codigo_barras'])

    if 'nro_parte' not in d or d['nro_parte'] is None:
        d['nro_parte'] = ''
    else:
        d['nro_parte'] = str(d['nro_parte'])

    if 'badge' not in d or d['badge'] is None:
        d['badge'] = ''

    if 'image_url' not in d or d['image_url'] is None:
        d['image_url'] = ''

    # Sincronización transparente de borrado lógico (activo / is_active)
    if 'activo' in d and d['activo'] is not None:
        d['activo'] = bool(d['activo'])
        d['is_active'] = 1 if d['activo'] else 0
    elif 'is_active' in d and d['is_active'] is not None:
        d['activo'] = bool(d['is_active'])
        d['is_active'] = 1 if d['activo'] else 0
    else:
        d['activo'] = True
        d['is_active'] = 1

    # Estado de archivo contable (cierre de mes)
    if 'archivado' in d and d['archivado'] is not None:
        d['archivado'] = bool(d['archivado'])
    else:
        d['archivado'] = False

    # Conversión estricta y segura de fechas (PostgreSQL datetime.datetime a string)
    for k, v in list(d.items()):
        if hasattr(v, 'strftime'):
            try:
                d[k] = v.strftime('%Y-%m-%d %H:%M')
            except Exception:
                d[k] = str(v)[:16]
        elif ('created_at' in k or 'updated_at' in k) and v is not None:
            d[k] = str(v)[:16]

    # Si la fila tiene campos de producto ('price' o 'name'), asegurar 'multicurrency' a prueba de fallos
    if 'price' in d or 'name' in d:
        if 'multicurrency' not in d or not isinstance(d['multicurrency'], dict):
            price_val = float(d.get('price') or 0.0)
            usd_val = round(price_val / 3800.0, 2)
            ves_val = round(price_val / 105.55, 2)
            cop_fmt = f"{price_val:,.0f}".replace(',', '.') + " COP"
            usd_fmt = f"${usd_val:,.2f}"
            ves_fmt = f"{ves_val:,.0f} VES" if ves_val >= 100 else f"{ves_val:,.2f}".replace('.', ',') + " VES"
            d['multicurrency'] = {
                'cop': price_val,
                'usd': usd_val,
                'ves': ves_val,
                'cop_formatted': cop_fmt,
                'usd_formatted': usd_fmt,
                'ves_formatted': ves_fmt,
                'multi_label': f"{cop_fmt} | {usd_fmt} | {ves_fmt}"
            }
        if 'original_multicurrency' not in d:
            d['original_multicurrency'] = None

    return d

def ensure_provider_tables_exist():
    """Garantiza la creación forzada e independiente de las tablas de proveedores y compras si no existen."""
    try:
        conn = get_connection()
        cursor = conn.cursor()
        use_pg = is_postgres()
        if use_pg:
            provider_queries = [
                '''CREATE TABLE IF NOT EXISTS providers (
                    id SERIAL PRIMARY KEY,
                    name VARCHAR(255) NOT NULL,
                    company VARCHAR(255),
                    contact VARCHAR(255),
                    phone VARCHAR(100),
                    email VARCHAR(100),
                    address TEXT,
                    activo BOOLEAN DEFAULT TRUE,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );''',
                '''CREATE TABLE IF NOT EXISTS supplies (
                    id SERIAL PRIMARY KEY,
                    provider_id INTEGER REFERENCES providers(id) ON DELETE SET NULL,
                    invoice_number VARCHAR(100) NOT NULL,
                    invoice_image TEXT,
                    notes TEXT,
                    total_cost NUMERIC(14, 2) DEFAULT 0.0,
                    archivado BOOLEAN DEFAULT FALSE,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );''',
                '''CREATE TABLE IF NOT EXISTS supply_items (
                    id SERIAL PRIMARY KEY,
                    supply_id INTEGER NOT NULL REFERENCES supplies(id) ON DELETE CASCADE,
                    product_id INTEGER REFERENCES products(id) ON DELETE SET NULL,
                    product_name VARCHAR(255) NOT NULL,
                    quantity INTEGER NOT NULL,
                    unit_cost NUMERIC(14, 2) NOT NULL,
                    subtotal_cost NUMERIC(14, 2) NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );'''
            ]
        else:
            provider_queries = [
                '''CREATE TABLE IF NOT EXISTS providers (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    company TEXT,
                    contact TEXT,
                    phone TEXT,
                    email TEXT,
                    address TEXT,
                    activo INTEGER DEFAULT 1,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );''',
                '''CREATE TABLE IF NOT EXISTS supplies (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    provider_id INTEGER,
                    invoice_number TEXT NOT NULL,
                    invoice_image TEXT,
                    notes TEXT,
                    total_cost REAL DEFAULT 0.0,
                    archivado INTEGER DEFAULT 0,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (provider_id) REFERENCES providers (id) ON DELETE SET NULL
                );''',
                '''CREATE TABLE IF NOT EXISTS supply_items (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    supply_id INTEGER NOT NULL,
                    product_id INTEGER,
                    product_name TEXT NOT NULL,
                    quantity INTEGER NOT NULL,
                    unit_cost REAL NOT NULL,
                    subtotal_cost REAL NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (supply_id) REFERENCES supplies (id) ON DELETE CASCADE
                );'''
            ]

        for q in provider_queries:
            try:
                cursor.execute(q)
                conn.commit()
            except Exception as e_q:
                print(f"[DB Provider Table Warning] {e_q}")
                try:
                    conn.rollback()
                except Exception:
                    pass

        # Migración segura de columnas si las tablas ya existían previamente
        alters = [
            ("ALTER TABLE providers ADD COLUMN activo BOOLEAN DEFAULT TRUE;" if use_pg else "ALTER TABLE providers ADD COLUMN activo INTEGER DEFAULT 1;"),
            ("ALTER TABLE supplies ADD COLUMN archivado BOOLEAN DEFAULT FALSE;" if use_pg else "ALTER TABLE supplies ADD COLUMN archivado INTEGER DEFAULT 0;")
        ]
        for alt_sql in alters:
            try:
                cursor.execute(alt_sql)
                conn.commit()
            except Exception:
                try:
                    conn.rollback()
                except Exception:
                    pass

        conn.close()
    except Exception as e:
        print(f"[DB Warning] Error en ensure_provider_tables_exist: {e}")

def init_db():
    conn = get_connection()
    cursor = conn.cursor()
    use_pg = is_postgres()

    if use_pg:
        tables_pg = [
            ("users", '''
                CREATE TABLE IF NOT EXISTS users (
                    id SERIAL PRIMARY KEY,
                    username VARCHAR(100) UNIQUE NOT NULL,
                    password_hash TEXT NOT NULL,
                    name VARCHAR(255) NOT NULL,
                    role VARCHAR(50) DEFAULT 'worker',
                    is_active INTEGER DEFAULT 1,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            '''),
            ("exchange_rates", '''
                CREATE TABLE IF NOT EXISTS exchange_rates (
                    id SERIAL PRIMARY KEY,
                    usd_rate NUMERIC(14, 4) NOT NULL,
                    ves_rate NUMERIC(14, 4) NOT NULL,
                    bcv_rate NUMERIC(14, 4) DEFAULT 0.0,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_by VARCHAR(100) DEFAULT 'admin'
                );
            '''),
            ("settings", '''
                CREATE TABLE IF NOT EXISTS settings (
                    key VARCHAR(255) PRIMARY KEY,
                    value TEXT
                );
            '''),
            ("categories", '''
                CREATE TABLE IF NOT EXISTS categories (
                    id SERIAL PRIMARY KEY,
                    name VARCHAR(255) UNIQUE NOT NULL,
                    icon VARCHAR(255) DEFAULT 'fas fa-tag'
                );
            '''),
            ("products", '''
                CREATE TABLE IF NOT EXISTS products (
                    id SERIAL PRIMARY KEY,
                    name VARCHAR(255) NOT NULL,
                    category VARCHAR(255) NOT NULL,
                    description TEXT,
                    price NUMERIC(14, 2) NOT NULL,
                    original_price NUMERIC(14, 2),
                    stock INTEGER DEFAULT 0,
                    cost_price NUMERIC(14, 2) DEFAULT 0.0,
                    badge VARCHAR(100) DEFAULT '',
                    image_url TEXT,
                    is_active INTEGER DEFAULT 1,
                    activo BOOLEAN DEFAULT TRUE,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            '''),
            ("sales", '''
                CREATE TABLE IF NOT EXISTS sales (
                    id SERIAL PRIMARY KEY,
                    invoice_number VARCHAR(100) UNIQUE NOT NULL,
                    user_id INTEGER,
                    cashier_name VARCHAR(255) NOT NULL,
                    customer_name VARCHAR(255) DEFAULT 'Cliente General',
                    customer_id_doc VARCHAR(100) DEFAULT 'N/A',
                    payment_reference VARCHAR(255) DEFAULT '',
                    amount_received NUMERIC(14, 2) DEFAULT 0.0,
                    change_due NUMERIC(14, 2) DEFAULT 0.0,
                    total_cop NUMERIC(14, 2) NOT NULL,
                    total_usd NUMERIC(14, 2) NOT NULL,
                    total_ves NUMERIC(14, 2) NOT NULL,
                    usd_rate NUMERIC(14, 4) NOT NULL,
                    ves_rate NUMERIC(14, 4) NOT NULL,
                    tasa_usd NUMERIC(14, 4),
                    tasa_ves NUMERIC(14, 4),
                    bcv_rate NUMERIC(14, 4) DEFAULT 0.0,
                    payment_method VARCHAR(100) NOT NULL,
                    notes TEXT,
                    archivado BOOLEAN DEFAULT FALSE,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            '''),
            ("sale_items", '''
                CREATE TABLE IF NOT EXISTS sale_items (
                    id SERIAL PRIMARY KEY,
                    sale_id INTEGER NOT NULL REFERENCES sales(id) ON DELETE CASCADE,
                    product_id INTEGER,
                    product_name VARCHAR(255) NOT NULL,
                    quantity INTEGER NOT NULL,
                    price_cop NUMERIC(14, 2) NOT NULL,
                    subtotal_cop NUMERIC(14, 2) NOT NULL
                );
            '''),
            ("providers", '''
                CREATE TABLE IF NOT EXISTS providers (
                    id SERIAL PRIMARY KEY,
                    name VARCHAR(255) NOT NULL,
                    company VARCHAR(255),
                    contact VARCHAR(255),
                    phone VARCHAR(100),
                    email VARCHAR(100),
                    address TEXT,
                    activo BOOLEAN DEFAULT TRUE,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            '''),
            ("supplies", '''
                CREATE TABLE IF NOT EXISTS supplies (
                    id SERIAL PRIMARY KEY,
                    provider_id INTEGER REFERENCES providers(id) ON DELETE SET NULL,
                    invoice_number VARCHAR(100) NOT NULL,
                    invoice_image TEXT,
                    notes TEXT,
                    total_cost NUMERIC(14, 2) DEFAULT 0.0,
                    archivado BOOLEAN DEFAULT FALSE,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            '''),
            ("supply_items", '''
                CREATE TABLE IF NOT EXISTS supply_items (
                    id SERIAL PRIMARY KEY,
                    supply_id INTEGER NOT NULL REFERENCES supplies(id) ON DELETE CASCADE,
                    product_id INTEGER REFERENCES products(id) ON DELETE SET NULL,
                    product_name VARCHAR(255) NOT NULL,
                    quantity INTEGER NOT NULL,
                    unit_cost NUMERIC(14, 2) NOT NULL,
                    subtotal_cost NUMERIC(14, 2) NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            ''')
        ]
        for tbl_name, tbl_sql in tables_pg:
            try:
                cursor.execute(tbl_sql)
                conn.commit()
            except Exception as e_tbl:
                print(f"[DB Init PG Table] {tbl_name}: {e_tbl}")
                try:
                    conn.rollback()
                except Exception:
                    pass
    else:
        tables_sqlite = [
            ("users", '''
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT UNIQUE NOT NULL,
                    password_hash TEXT NOT NULL,
                    name TEXT NOT NULL,
                    role TEXT DEFAULT 'worker',
                    is_active INTEGER DEFAULT 1,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            '''),
            ("exchange_rates", '''
                CREATE TABLE IF NOT EXISTS exchange_rates (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    usd_rate REAL NOT NULL,
                    ves_rate REAL NOT NULL,
                    bcv_rate REAL DEFAULT 0.0,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_by TEXT DEFAULT 'admin'
                );
            '''),
            ("settings", '''
                CREATE TABLE IF NOT EXISTS settings (
                    key TEXT PRIMARY KEY,
                    value TEXT
                );
            '''),
            ("categories", '''
                CREATE TABLE IF NOT EXISTS categories (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL UNIQUE,
                    icon TEXT DEFAULT 'fas fa-tag'
                );
            '''),
            ("products", '''
                CREATE TABLE IF NOT EXISTS products (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    category TEXT NOT NULL,
                    description TEXT,
                    price REAL NOT NULL,
                    original_price REAL,
                    stock INTEGER DEFAULT 0,
                    cost_price REAL DEFAULT 0.0,
                    badge TEXT DEFAULT '',
                    image_url TEXT,
                    is_active INTEGER DEFAULT 1,
                    activo INTEGER DEFAULT 1,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            '''),
            ("sales", '''
                CREATE TABLE IF NOT EXISTS sales (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    invoice_number TEXT UNIQUE NOT NULL,
                    user_id INTEGER,
                    cashier_name TEXT NOT NULL,
                    customer_name TEXT DEFAULT 'Cliente General',
                    customer_id_doc TEXT DEFAULT 'N/A',
                    payment_reference TEXT DEFAULT '',
                    amount_received REAL DEFAULT 0.0,
                    change_due REAL DEFAULT 0.0,
                    total_cop REAL NOT NULL,
                    total_usd REAL NOT NULL,
                    total_ves REAL NOT NULL,
                    usd_rate REAL NOT NULL,
                    ves_rate REAL NOT NULL,
                    tasa_usd REAL,
                    tasa_ves REAL,
                    bcv_rate REAL DEFAULT 0.0,
                    payment_method TEXT NOT NULL,
                    notes TEXT,
                    archivado INTEGER DEFAULT 0,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            '''),
            ("sale_items", '''
                CREATE TABLE IF NOT EXISTS sale_items (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    sale_id INTEGER NOT NULL,
                    product_id INTEGER,
                    product_name TEXT NOT NULL,
                    quantity INTEGER NOT NULL,
                    price_cop REAL NOT NULL,
                    subtotal_cop REAL NOT NULL,
                    FOREIGN KEY (sale_id) REFERENCES sales (id) ON DELETE CASCADE
                );
            '''),
            ("providers", '''
                CREATE TABLE IF NOT EXISTS providers (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    company TEXT,
                    contact TEXT,
                    phone TEXT,
                    email TEXT,
                    address TEXT,
                    activo INTEGER DEFAULT 1,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            '''),
            ("supplies", '''
                CREATE TABLE IF NOT EXISTS supplies (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    provider_id INTEGER,
                    invoice_number TEXT NOT NULL,
                    invoice_image TEXT,
                    notes TEXT,
                    total_cost REAL DEFAULT 0.0,
                    archivado INTEGER DEFAULT 0,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (provider_id) REFERENCES providers (id) ON DELETE SET NULL
                );
            '''),
            ("supply_items", '''
                CREATE TABLE IF NOT EXISTS supply_items (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    supply_id INTEGER NOT NULL,
                    product_id INTEGER,
                    product_name TEXT NOT NULL,
                    quantity INTEGER NOT NULL,
                    unit_cost REAL NOT NULL,
                    subtotal_cost REAL NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (supply_id) REFERENCES supplies (id) ON DELETE CASCADE
                );
            ''')
        ]
        for tbl_name, tbl_sql in tables_sqlite:
            try:
                cursor.execute(tbl_sql)
                conn.commit()
            except Exception as e_tbl:
                print(f"[DB Init SQLite Table] {tbl_name}: {e_tbl}")
                try:
                    conn.rollback()
                except Exception:
                    pass

    # -------------------------------------------------------------
    # Migración de compatibilidad: asegurar columnas stock, activo, is_active, cost_price, sales antifraude
    # -------------------------------------------------------------
    if use_pg:
        # PostgreSQL (Neon): Cada ALTER TABLE se ejecuta en su propio bloque try/except aislado con commit/rollback
        pg_alter_columns = [
            ("products", "ALTER TABLE products ADD COLUMN activo BOOLEAN DEFAULT TRUE;"),
            ("products", "ALTER TABLE products ADD COLUMN stock INTEGER DEFAULT 0;"),
            ("products", "ALTER TABLE products ADD COLUMN cost_price NUMERIC(14, 2) DEFAULT 0.0;"),
            ("products", "ALTER TABLE products ADD COLUMN codigo_barras VARCHAR(100) DEFAULT '';"),
            ("products", "ALTER TABLE products ADD COLUMN nro_parte VARCHAR(100) DEFAULT '';"),
            ("products", "ALTER TABLE products ADD COLUMN is_active INTEGER DEFAULT 1;"),
            ("products", "ALTER TABLE products ADD COLUMN badge VARCHAR(100) DEFAULT '';"),
            ("products", "ALTER TABLE products ADD COLUMN image_url TEXT;"),
            ("sales", "ALTER TABLE sales ADD COLUMN customer_name VARCHAR(255) DEFAULT 'Cliente General';"),
            ("sales", "ALTER TABLE sales ADD COLUMN customer_id_doc VARCHAR(100) DEFAULT 'N/A';"),
            ("sales", "ALTER TABLE sales ADD COLUMN payment_reference VARCHAR(255) DEFAULT '';"),
            ("sales", "ALTER TABLE sales ADD COLUMN amount_received NUMERIC(14, 2) DEFAULT 0.0;"),
            ("sales", "ALTER TABLE sales ADD COLUMN change_due NUMERIC(14, 2) DEFAULT 0.0;"),
            ("sales", "ALTER TABLE sales ADD COLUMN bcv_rate NUMERIC(14, 4) DEFAULT 0.0;"),
            ("users", "ALTER TABLE users ADD COLUMN role VARCHAR(50) DEFAULT 'worker';"),
            ("users", "ALTER TABLE users ADD COLUMN is_active INTEGER DEFAULT 1;"),
            ("exchange_rates", "ALTER TABLE exchange_rates ADD COLUMN bcv_rate NUMERIC(14, 4) DEFAULT 0.0;"),
            ("exchange_rates", "ALTER TABLE exchange_rates ADD COLUMN updated_by VARCHAR(100) DEFAULT 'admin';"),
            ("providers", "ALTER TABLE providers ADD COLUMN company VARCHAR(255) DEFAULT 'N/A';"),
            ("providers", "ALTER TABLE providers ADD COLUMN contact VARCHAR(255) DEFAULT 'Contacto Comercial';"),
            ("providers", "ALTER TABLE providers ADD COLUMN phone VARCHAR(100) DEFAULT 'N/A';"),
            ("providers", "ALTER TABLE providers ADD COLUMN email VARCHAR(100) DEFAULT '';"),
            ("providers", "ALTER TABLE providers ADD COLUMN address TEXT DEFAULT 'No especificada';"),
            ("providers", "ALTER TABLE providers ADD COLUMN activo BOOLEAN DEFAULT TRUE;"),
            ("sales", "ALTER TABLE sales ADD COLUMN archivado BOOLEAN DEFAULT FALSE;"),
            ("sales", "ALTER TABLE sales ADD COLUMN tasa_usd NUMERIC(14, 4);"),
            ("sales", "ALTER TABLE sales ADD COLUMN tasa_ves NUMERIC(14, 4);"),
            ("supplies", "ALTER TABLE supplies ADD COLUMN invoice_image TEXT;"),
            ("supplies", "ALTER TABLE supplies ADD COLUMN notes TEXT;"),
            ("supplies", "ALTER TABLE supplies ADD COLUMN total_cost NUMERIC(14, 2) DEFAULT 0.0;"),
            ("supplies", "ALTER TABLE supplies ADD COLUMN archivado BOOLEAN DEFAULT FALSE;")
        ]
        for tbl_name, col_sql in pg_alter_columns:
            try:
                cursor.execute(col_sql)
                conn.commit()
            except Exception:
                try:
                    conn.rollback()  # Ignora si ya existe o hay error, y continúa con la siguiente
                except Exception:
                    pass

        # Asegurar que productos y ventas existentes no queden con NULL en columnas críticas (cada UPDATE aislado)
        pg_updates = [
            "UPDATE products SET activo = TRUE WHERE activo IS NULL;",
            "UPDATE products SET stock = 0 WHERE stock IS NULL;",
            "UPDATE products SET cost_price = 0.0 WHERE cost_price IS NULL;",
            "UPDATE products SET is_active = 1 WHERE is_active IS NULL;",
            "UPDATE products SET codigo_barras = '' WHERE codigo_barras IS NULL;",
            "UPDATE products SET nro_parte = '' WHERE nro_parte IS NULL;",
            "UPDATE sales SET customer_name = 'Cliente General' WHERE customer_name IS NULL;",
            "UPDATE sales SET customer_id_doc = 'N/A' WHERE customer_id_doc IS NULL;",
            "UPDATE sales SET payment_reference = '' WHERE payment_reference IS NULL;",
            "UPDATE sales SET amount_received = 0.0 WHERE amount_received IS NULL;",
            "UPDATE sales SET change_due = 0.0 WHERE change_due IS NULL;",
            "UPDATE sales SET archivado = FALSE WHERE archivado IS NULL;",
            "UPDATE sales SET tasa_usd = usd_rate WHERE tasa_usd IS NULL;",
            "UPDATE sales SET tasa_ves = ves_rate WHERE tasa_ves IS NULL;",
            "UPDATE providers SET activo = TRUE WHERE activo IS NULL;",
            "UPDATE supplies SET archivado = FALSE WHERE archivado IS NULL;",
            "UPDATE users SET role = 'worker' WHERE role IS NULL;",
            "UPDATE users SET is_active = 1 WHERE is_active IS NULL;"
        ]
        for upd_sql in pg_updates:
            try:
                cursor.execute(upd_sql)
                conn.commit()
            except Exception:
                try:
                    conn.rollback()
                except Exception:
                    pass
    else:
        # SQLite local: Cada ALTER TABLE se ejecuta en su propio bloque try/except aislado
        sqlite_alter_columns = [
            ("products", "ALTER TABLE products ADD COLUMN activo INTEGER DEFAULT 1;"),
            ("products", "ALTER TABLE products ADD COLUMN stock INTEGER DEFAULT 0;"),
            ("products", "ALTER TABLE products ADD COLUMN cost_price REAL DEFAULT 0.0;"),
            ("products", "ALTER TABLE products ADD COLUMN codigo_barras TEXT DEFAULT '';"),
            ("products", "ALTER TABLE products ADD COLUMN nro_parte TEXT DEFAULT '';"),
            ("products", "ALTER TABLE products ADD COLUMN is_active INTEGER DEFAULT 1;"),
            ("products", "ALTER TABLE products ADD COLUMN badge TEXT DEFAULT '';"),
            ("products", "ALTER TABLE products ADD COLUMN image_url TEXT;"),
            ("sales", "ALTER TABLE sales ADD COLUMN customer_name TEXT DEFAULT 'Cliente General';"),
            ("sales", "ALTER TABLE sales ADD COLUMN customer_id_doc TEXT DEFAULT 'N/A';"),
            ("sales", "ALTER TABLE sales ADD COLUMN payment_reference TEXT DEFAULT '';"),
            ("sales", "ALTER TABLE sales ADD COLUMN amount_received REAL DEFAULT 0.0;"),
            ("sales", "ALTER TABLE sales ADD COLUMN change_due REAL DEFAULT 0.0;"),
            ("sales", "ALTER TABLE sales ADD COLUMN bcv_rate REAL DEFAULT 0.0;"),
            ("sales", "ALTER TABLE sales ADD COLUMN archivado INTEGER DEFAULT 0;"),
            ("sales", "ALTER TABLE sales ADD COLUMN tasa_usd REAL;"),
            ("sales", "ALTER TABLE sales ADD COLUMN tasa_ves REAL;"),
            ("users", "ALTER TABLE users ADD COLUMN role TEXT DEFAULT 'worker';"),
            ("users", "ALTER TABLE users ADD COLUMN is_active INTEGER DEFAULT 1;"),
            ("exchange_rates", "ALTER TABLE exchange_rates ADD COLUMN bcv_rate REAL DEFAULT 0.0;"),
            ("exchange_rates", "ALTER TABLE exchange_rates ADD COLUMN updated_by TEXT DEFAULT 'admin';"),
            ("providers", "ALTER TABLE providers ADD COLUMN company TEXT DEFAULT 'N/A';"),
            ("providers", "ALTER TABLE providers ADD COLUMN contact TEXT DEFAULT 'Contacto Comercial';"),
            ("providers", "ALTER TABLE providers ADD COLUMN phone TEXT DEFAULT 'N/A';"),
            ("providers", "ALTER TABLE providers ADD COLUMN email TEXT DEFAULT '';"),
            ("providers", "ALTER TABLE providers ADD COLUMN address TEXT DEFAULT 'No especificada';"),
            ("providers", "ALTER TABLE providers ADD COLUMN activo INTEGER DEFAULT 1;"),
            ("sales", "ALTER TABLE sales ADD COLUMN created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP;"),
            ("supplies", "ALTER TABLE supplies ADD COLUMN invoice_image TEXT;"),
            ("supplies", "ALTER TABLE supplies ADD COLUMN notes TEXT;"),
            ("supplies", "ALTER TABLE supplies ADD COLUMN total_cost REAL DEFAULT 0.0;"),
            ("supplies", "ALTER TABLE supplies ADD COLUMN archivado INTEGER DEFAULT 0;"),
            ("supplies", "ALTER TABLE supplies ADD COLUMN created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP;")
        ]
        for tbl_name, col_sql in sqlite_alter_columns:
            try:
                cursor.execute(col_sql)
                conn.commit()
            except Exception:
                try:
                    conn.rollback()
                except Exception:
                    pass

        sqlite_updates = [
            "UPDATE products SET activo = 1 WHERE activo IS NULL;",
            "UPDATE products SET stock = 0 WHERE stock IS NULL;",
            "UPDATE products SET cost_price = 0.0 WHERE cost_price IS NULL;",
            "UPDATE products SET is_active = 1 WHERE is_active IS NULL;",
            "UPDATE products SET codigo_barras = '' WHERE codigo_barras IS NULL;",
            "UPDATE products SET nro_parte = '' WHERE nro_parte IS NULL;",
            "UPDATE sales SET customer_name = 'Cliente General' WHERE customer_name IS NULL;",
            "UPDATE sales SET customer_id_doc = 'N/A' WHERE customer_id_doc IS NULL;",
            "UPDATE sales SET payment_reference = '' WHERE payment_reference IS NULL;",
            "UPDATE sales SET amount_received = 0.0 WHERE amount_received IS NULL;",
            "UPDATE sales SET change_due = 0.0 WHERE change_due IS NULL;",
            "UPDATE sales SET archivado = 0 WHERE archivado IS NULL;",
            "UPDATE sales SET tasa_usd = usd_rate WHERE tasa_usd IS NULL;",
            "UPDATE sales SET tasa_ves = ves_rate WHERE tasa_ves IS NULL;",
            "UPDATE sales SET created_at = datetime('now', 'localtime') WHERE (created_at IS NULL OR TRIM(CAST(created_at AS TEXT)) = '') AND (archivado = 0 OR archivado IS NULL);",
            "UPDATE sales SET created_at = datetime('now', 'localtime', '-1 day') WHERE (created_at IS NULL OR TRIM(CAST(created_at AS TEXT)) = '');",
            "UPDATE providers SET activo = 1 WHERE activo IS NULL;",
            "UPDATE supplies SET archivado = 0 WHERE archivado IS NULL;",
            "UPDATE supplies SET created_at = datetime('now', 'localtime') WHERE (created_at IS NULL OR TRIM(CAST(created_at AS TEXT)) = '') AND (archivado = 0 OR archivado IS NULL);",
            "UPDATE supplies SET created_at = datetime('now', 'localtime', '-1 day') WHERE (created_at IS NULL OR TRIM(CAST(created_at AS TEXT)) = '');",
            "UPDATE users SET role = 'worker' WHERE role IS NULL;",
            "UPDATE users SET is_active = 1 WHERE is_active IS NULL;"
        ]
        for upd_sql in sqlite_updates:
            try:
                cursor.execute(upd_sql)
                conn.commit()
            except Exception:
                try:
                    conn.rollback()
                except Exception:
                    pass

    # -------------------------------------------------------------
    # Usuarios iniciales por defecto (admin y worker)
    # -------------------------------------------------------------
    try:
        cursor.execute('SELECT COUNT(*) as count FROM users')
        row = cursor.fetchone()
        user_count = row['count'] if isinstance(row, dict) or hasattr(row, '__getitem__') else row[0]
        if user_count == 0:
            admin_hash = generate_password_hash('admin123')
            caja_hash = generate_password_hash('caja123')
            if use_pg:
                cursor.execute('''
                    INSERT INTO users (username, password_hash, name, role) 
                    VALUES (%s, %s, %s, %s), (%s, %s, %s, %s)
                ''', (
                    'admin', admin_hash, 'Administrador General', 'admin',
                    'cajero', caja_hash, 'Cajero Principal', 'worker'
                ))
            else:
                cursor.execute('''
                    INSERT INTO users (username, password_hash, name, role) 
                    VALUES (?, ?, ?, ?), (?, ?, ?, ?)
                ''', (
                    'admin', admin_hash, 'Administrador General', 'admin',
                    'cajero', caja_hash, 'Cajero Principal', 'worker'
                ))
            conn.commit()
    except Exception as e_users:
        print(f"[DB Init Warning] Error al verificar/crear usuarios: {e_users}")
        try:
            conn.rollback()
        except Exception:
            pass

    # -------------------------------------------------------------
    # Tasas de cambio iniciales si no existen
    # -------------------------------------------------------------
    try:
        cursor.execute('SELECT COUNT(*) as count FROM exchange_rates')
        row = cursor.fetchone()
        rate_count = row['count'] if isinstance(row, dict) or hasattr(row, '__getitem__') else row[0]
        if rate_count == 0:
            if use_pg:
                cursor.execute('''
                    INSERT INTO exchange_rates (usd_rate, ves_rate, bcv_rate, updated_by)
                    VALUES (%s, %s, %s, %s)
                ''', (3800.0, 105.55, 36.50, 'sistema'))
            else:
                cursor.execute('''
                    INSERT INTO exchange_rates (usd_rate, ves_rate, bcv_rate, updated_by)
                    VALUES (?, ?, ?, ?)
                ''', (3800.0, 105.55, 36.50, 'sistema'))
            conn.commit()
    except Exception as e_rates:
        print(f"[DB Init Warning] Error al verificar/crear tasas: {e_rates}")
        try:
            conn.rollback()
        except Exception:
            pass

    # -------------------------------------------------------------
    # Configuración por defecto del negocio
    # -------------------------------------------------------------
    try:
        for key, val in DEFAULT_SETTINGS.items():
            if use_pg:
                cursor.execute('''
                    INSERT INTO settings (key, value) VALUES (%s, %s)
                    ON CONFLICT (key) DO NOTHING
                ''', (key, val))
            else:
                cursor.execute('INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)', (key, val))
        conn.commit()
    except Exception as e_set:
        print(f"[DB Init Warning] Error al sembrar settings: {e_set}")
        try:
            conn.rollback()
        except Exception:
            pass

    # -------------------------------------------------------------
    # Categorías iniciales
    # -------------------------------------------------------------
    try:
        for cat in DEFAULT_CATEGORIES:
            name_cat, icon_cat = cat['name'], cat['icon']
            if use_pg:
                cursor.execute('''
                    INSERT INTO categories (name, icon) VALUES (%s, %s)
                    ON CONFLICT (name) DO NOTHING
                ''', (name_cat, icon_cat))
            else:
                cursor.execute('INSERT OR IGNORE INTO categories (name, icon) VALUES (?, ?)', (name_cat, icon_cat))
        conn.commit()
    except Exception as e_cat:
        print(f"[DB Init Warning] Error al sembrar categorías: {e_cat}")
        try:
            conn.rollback()
        except Exception:
            pass

    # -------------------------------------------------------------
    # Catálogo Demo con Precios en COP (Moneda Pivote)
    # -------------------------------------------------------------
    try:
        cursor.execute('SELECT COUNT(*) as count FROM products')
        row = cursor.fetchone()
        count = row['count'] if isinstance(row, dict) or hasattr(row, '__getitem__') else row[0]
        
        if count == 0:
            demo_products = [
                (
                    'Auriculares Bluetooth Pro Max',
                    'Tecnología',
                    'Cancelación activa de ruido, hasta 30 horas de batería, sonido envolvente Hi-Fi y estuche con carga inalámbrica.',
                    190000.0,
                    240000.0,
                    15,
                    'Oferta',
                    'https://images.unsplash.com/photo-1505740420928-5e560c06d30e?w=600&auto=format&fit=crop&q=80',
                    1
                ),
                (
                    'Smartwatch Deportivo Fit V2',
                    'Tecnología',
                    'Pantalla AMOLED de 1.4", pulsómetro continuo, SpO2, GPS integrado, resistente al agua 50m y notificaciones.',
                    145000.0,
                    195000.0,
                    10,
                    'Más Vendido',
                    'https://images.unsplash.com/photo-1523275335684-37898b6baf30?w=600&auto=format&fit=crop&q=80',
                    1
                ),
                (
                    'Zapatillas Urban Confort',
                    'Moda y Calzado',
                    'Diseño ergonómico y ultra ligero, suela con amortiguación de impacto, ideales para uso diario y caminatas prolongadas.',
                    245000.0,
                    310000.0,
                    8,
                    'Nuevo',
                    'https://images.unsplash.com/photo-1542291026-7eec264c27ff?w=600&auto=format&fit=crop&q=80',
                    1
                ),
                (
                    'Mochila Antirrobo Waterproof',
                    'Accesorios',
                    'Compartimento acolchado para laptop de 15.6", puerto de carga USB exterior, tela impermeable y candado TSA integrado.',
                    115000.0,
                    155000.0,
                    20,
                    'Destacado',
                    'https://images.unsplash.com/photo-1553062407-98eeb64c6a62?w=600&auto=format&fit=crop&q=80',
                    1
                ),
                (
                    'Cafetera Express Automática',
                    'Hogar y Cocina',
                    'Presión de 19 bares, espumador de leche vaporizador para cappuccino latte, depósito de 1.5L desmontable y calentador de tazas.',
                    450000.0,
                    550000.0,
                    5,
                    'Oferta',
                    'https://images.unsplash.com/photo-1517668808822-9ebb02f2a0e6?w=600&auto=format&fit=crop&q=80',
                    1
                ),
                (
                    'Lentes de Sol Polarizados Clásicos',
                    'Accesorios',
                    'Protección UV400 completa, montura metálica liviana, cristales antirreflejo y estuche rígido de cuero sintético incluido.',
                    95000.0,
                    130000.0,
                    12,
                    '',
                    'https://images.unsplash.com/photo-1572635196237-14b3f281503f?w=600&auto=format&fit=crop&q=80',
                    1
                ),
                (
                    'Camiseta Oversize Premium Cotton',
                    'Moda y Calzado',
                    'Algodón peinado 240g de alta densidad, cuello reforzado, textura ultra suave y corte holgado moderno unisex.',
                    38000.0,
                    55000.0,
                    25,
                    'Top Ventas',
                    'https://images.unsplash.com/photo-1521572267360-ee0c2909d518?w=600&auto=format&fit=crop&q=80',
                    1
                ),
                (
                    'Lámpara LED Nórdica Minimalista',
                    'Hogar y Cocina',
                    'Iluminación cálida y fría regulable mediante panel táctil, cuello flexible y cargador inalámbrico rápido en la base.',
                    105000.0,
                    145000.0,
                    14,
                    'Nuevo',
                    'https://images.unsplash.com/photo-1507473885765-e6ed057f782c?w=600&auto=format&fit=crop&q=80',
                    1
                )
            ]

            insert_sql = '''
                INSERT INTO products (name, category, description, price, original_price, stock, badge, image_url, is_active)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            ''' if use_pg else '''
                INSERT INTO products (name, category, description, price, original_price, stock, badge, image_url, is_active)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            '''

            cursor.executemany(insert_sql, demo_products)
            conn.commit()

        # Normalizar automáticamente registros huérfanos sin fecha
        normalize_orphan_records(conn)
    except Exception as e_demo:
        print(f"[DB Init Warning] Error al sembrar demo products: {e_demo}")
        try:
            conn.rollback()
        except Exception:
            pass
    finally:
        try:
            conn.close()
        except Exception:
            pass

    return {
        'success': True,
        'engine': 'PostgreSQL (Neon)' if use_pg else 'SQLite Local',
        'tables_verified': [t[0] for t in (tables_pg if use_pg else tables_sqlite)],
        'columns_migrated': len(pg_alter_columns if use_pg else sqlite_alter_columns),
        'message': 'Base de datos sincronizada y actualizada correctamente'
    }


def normalize_orphan_records(conn=None):
    """
    Normaliza y repara registros huérfanos sin fecha ('created_at' IS NULL o vacío)
    en las tablas sales y supplies de SQLite / PostgreSQL.
    Garantiza que las operaciones de hoy y del período contable se reflejen
    correctamente en el Dashboard y en los Reportes.
    """
    should_close = False
    if conn is None:
        conn = get_connection()
        should_close = True
    cursor = conn.cursor()
    use_pg = is_postgres()
    now = datetime.now()
    today_str = now.strftime('%Y-%m-%d %H:%M:%S')
    past_date_str = (now.replace(day=max(1, now.day - 1))).strftime('%Y-%m-%d 15:30:00')

    try:
        if use_pg:
            cursor.execute("""
                UPDATE sales 
                SET created_at = %s 
                WHERE (created_at IS NULL OR TRIM(created_at::text) = '') 
                  AND (archivado IS FALSE OR archivado IS NULL);
            """, (today_str,))
            cursor.execute("""
                UPDATE sales 
                SET created_at = %s 
                WHERE (created_at IS NULL OR TRIM(created_at::text) = '');
            """, (past_date_str,))

            cursor.execute("""
                UPDATE supplies 
                SET created_at = %s 
                WHERE (created_at IS NULL OR TRIM(created_at::text) = '') 
                  AND (archivado IS FALSE OR archivado IS NULL);
            """, (today_str,))
            cursor.execute("""
                UPDATE supplies 
                SET created_at = %s 
                WHERE (created_at IS NULL OR TRIM(created_at::text) = '');
            """, (past_date_str,))
        else:
            cursor.execute("""
                UPDATE sales 
                SET created_at = ? 
                WHERE (created_at IS NULL OR TRIM(CAST(created_at AS TEXT)) = '') 
                  AND (archivado = 0 OR archivado IS NULL);
            """, (today_str,))
            cursor.execute("""
                UPDATE sales 
                SET created_at = ? 
                WHERE (created_at IS NULL OR TRIM(CAST(created_at AS TEXT)) = '');
            """, (past_date_str,))

            cursor.execute("""
                UPDATE supplies 
                SET created_at = ? 
                WHERE (created_at IS NULL OR TRIM(CAST(created_at AS TEXT)) = '') 
                  AND (archivado = 0 OR archivado IS NULL);
            """, (today_str,))
            cursor.execute("""
                UPDATE supplies 
                SET created_at = ? 
                WHERE (created_at IS NULL OR TRIM(CAST(created_at AS TEXT)) = '');
            """, (past_date_str,))

        conn.commit()
    except Exception as e:
        print(f"[DB Warning] Error en normalize_orphan_records: {e}")
        try:
            conn.rollback()
        except Exception:
            pass
    finally:
        if should_close:
            try:
                conn.close()
            except Exception:
                pass


def run_forced_migration():
    """Ejecuta forzosamente la inicialización de tablas, migraciones y datos semilla."""
    ensure_provider_tables_exist()
    res = init_db()
    normalize_orphan_records()
    return res

def reset_database():
    """
    Borra de forma segura las tablas operacionales (con CASCADE en PostgreSQL)
    y re-inicializa el esquema y los datos iniciales con init_db().
    No elimina la tabla 'users' para preservar la sesión del administrador.
    """
    conn = get_connection()
    cursor = conn.cursor()
    use_pg = is_postgres()
    tables_to_drop = [
        'sale_items',
        'sales',
        'supply_items',
        'supplies',
        'providers',
        'products'
    ]
    for tbl in tables_to_drop:
        try:
            if use_pg:
                cursor.execute(f"DROP TABLE IF EXISTS {tbl} CASCADE;")
            else:
                cursor.execute(f"DROP TABLE IF EXISTS {tbl};")
            conn.commit()
        except Exception as e:
            try:
                conn.rollback()
            except Exception:
                pass
            print(f"[DB Reset Warning] Drop table {tbl}: {e}")

    try:
        conn.close()
    except Exception:
        pass

    ensure_provider_tables_exist()
    return init_db()

# --- Gestión de Usuarios y Autenticación ---

def get_user_by_username(username):
    conn = get_connection()
    cursor = conn.cursor()
    query = 'SELECT * FROM users WHERE username = %s AND is_active = 1' if is_postgres() else 'SELECT * FROM users WHERE username = ? AND is_active = 1'
    cursor.execute(query, (username.strip(),))
    row = cursor.fetchone()
    conn.close()
    return format_row(row)

def get_user_by_id(user_id):
    conn = get_connection()
    cursor = conn.cursor()
    query = 'SELECT * FROM users WHERE id = %s' if is_postgres() else 'SELECT * FROM users WHERE id = ?'
    cursor.execute(query, (user_id,))
    row = cursor.fetchone()
    conn.close()
    return format_row(row)

def create_user(username, password, name, role='worker'):
    conn = get_connection()
    cursor = conn.cursor()
    pwd_hash = generate_password_hash(password)
    query = '''
        INSERT INTO users (username, password_hash, name, role) 
        VALUES (%s, %s, %s, %s) RETURNING id
    ''' if is_postgres() else '''
        INSERT INTO users (username, password_hash, name, role) 
        VALUES (?, ?, ?, ?)
    '''
    try:
        cursor.execute(query, (username.strip().lower(), pwd_hash, name.strip(), role))
        new_id = cursor.fetchone()['id'] if is_postgres() else cursor.lastrowid
        conn.commit()
    except Exception as e:
        conn.close()
        raise e
    conn.close()
    return new_id

def list_users():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT id, username, name, role, is_active, created_at FROM users ORDER BY id ASC')
    rows = [format_row(r) for r in cursor.fetchall()]
    conn.close()
    return rows

# --- Tasas de Cambio Multimoneda ---

def get_current_rates():
    """Retorna las tasas activas más recientes. Moneda base: Peso Colombiano (COP)."""
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM exchange_rates ORDER BY id DESC LIMIT 1')
        row = cursor.fetchone()
        conn.close()
        if row:
            r = format_row(row)
            if r and r.get('usd_rate') and r.get('ves_rate'):
                if 'bcv_rate' not in r or r['bcv_rate'] is None:
                    r['bcv_rate'] = 0.0
                return r
    except Exception as e:
        print(f"[DB Warning] Error en get_current_rates: {e}")

    # Tasas de respaldo por defecto si falla la DB o la tabla está vacía
    return dict(DEFAULT_RATES)

def set_exchange_rates(usd_rate, ves_rate, bcv_rate=0.0, updated_by='admin'):
    """Registra una nueva tasa del día en la base de datos."""
    conn = get_connection()
    cursor = conn.cursor()
    usd = float(usd_rate) if float(usd_rate) > 0 else 3800.0
    ves = float(ves_rate) if float(ves_rate) > 0 else 105.55
    bcv = float(bcv_rate) if bcv_rate else 0.0

    query = '''
        INSERT INTO exchange_rates (usd_rate, ves_rate, bcv_rate, updated_by)
        VALUES (%s, %s, %s, %s)
    ''' if is_postgres() else '''
        INSERT INTO exchange_rates (usd_rate, ves_rate, bcv_rate, updated_by)
        VALUES (?, ?, ?, ?)
    '''
    try:
        cursor.execute(query, (usd, ves, bcv, updated_by))
        conn.commit()
    except Exception as e:
        try:
            conn.rollback()
        except Exception:
            pass
        raise e
    finally:
        conn.close()

def calculate_currencies(price_cop, rates=None):
    """
    Función global matemática:
    Dado un precio en COP y las tasas actuales, calcula automáticamente el valor en USD y VES.
    - USD = price_cop / usd_rate (Cuántos COP equivale 1 USD)
    - VES = price_cop / ves_rate (Cuántos COP equivale 1 Bolívar)
    """
    if rates is None or not isinstance(rates, dict):
        rates = get_current_rates()

    try:
        price_cop = float(price_cop or 0)
    except (ValueError, TypeError):
        price_cop = 0.0

    try:
        usd_rate = float(rates.get('usd_rate', 3800.0) or 3800.0)
    except (ValueError, TypeError):
        usd_rate = 3800.0

    try:
        ves_rate = float(rates.get('ves_rate', 105.55) or 105.55)
    except (ValueError, TypeError):
        ves_rate = 105.55

    val_usd = (price_cop / usd_rate) if usd_rate > 0 else 0.0
    val_ves = (price_cop / ves_rate) if ves_rate > 0 else 0.0

    # Formatos elegantes estándar
    # COP: 38.000 COP
    cop_fmt = f"{price_cop:,.0f}".replace(',', '.') + " COP"
    # USD: $10.00
    usd_fmt = f"${val_usd:,.2f}"
    # VES: 360 VES
    if val_ves >= 100:
        ves_fmt = f"{val_ves:,.0f}".replace(',', '.') + " VES"
    else:
        ves_fmt = f"{val_ves:,.2f}".replace('.', ',') + " VES"

    # Etiqueta compacta multimoneda: "38.000 COP | $10.00 | 360 VES"
    multi_label = f"{cop_fmt} | {usd_fmt} | {ves_fmt}"

    return {
        'cop': price_cop,
        'usd': round(val_usd, 2),
        'ves': round(val_ves, 2),
        'cop_formatted': cop_fmt,
        'usd_formatted': usd_fmt,
        'ves_formatted': ves_fmt,
        'multi_label': multi_label
    }

# --- Configuración y Categorías ---

def get_settings():
    db_settings = {}
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT key, value FROM settings')
        db_settings = {row['key']: row['value'] for row in cursor.fetchall()}
        conn.close()
    except Exception as e:
        print(f"[DB Warning] Error en get_settings: {e}")

    # Fusionar con valores por defecto para que NUNCA falte una clave
    settings = dict(DEFAULT_SETTINGS)
    settings.update(db_settings)
    return settings

def update_setting(key, value):
    conn = get_connection()
    cursor = conn.cursor()
    try:
        if is_postgres():
            cursor.execute('''
                INSERT INTO settings (key, value) VALUES (%s, %s)
                ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value
            ''', (key, value))
        else:
            cursor.execute('INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)', (key, value))
        conn.commit()
    except Exception as e:
        try:
            conn.rollback()
        except Exception:
            pass
        raise e
    finally:
        conn.close()

def update_settings(settings_dict):
    conn = get_connection()
    cursor = conn.cursor()
    use_pg = is_postgres()
    try:
        for key, val in settings_dict.items():
            if use_pg:
                cursor.execute('''
                    INSERT INTO settings (key, value) VALUES (%s, %s)
                    ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value
                ''', (key, str(val) if val is not None else ''))
            else:
                cursor.execute('INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)', 
                               (key, str(val) if val is not None else ''))
        conn.commit()
    except Exception as e:
        try:
            conn.rollback()
        except Exception:
            pass
        raise e
    finally:
        conn.close()

def get_categories():
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM categories ORDER BY id ASC')
        rows = cursor.fetchall()
        conn.close()
        categories = [format_row(row) for row in rows]
        if categories:
            return categories
    except Exception as e:
        print(f"[DB Warning] Error en get_categories: {e}")

    return list(DEFAULT_CATEGORIES)

def add_category(name, icon='fas fa-tag'):
    conn = get_connection()
    cursor = conn.cursor()
    try:
        if is_postgres():
            cursor.execute('''
                INSERT INTO categories (name, icon) VALUES (%s, %s)
                ON CONFLICT (name) DO NOTHING
            ''', (name.strip(), icon.strip()))
        else:
            cursor.execute('INSERT OR IGNORE INTO categories (name, icon) VALUES (?, ?)', (name.strip(), icon.strip()))
        conn.commit()
    except Exception as e:
        try:
            conn.rollback()
        except Exception:
            pass
        raise e
    finally:
        conn.close()

# --- Productos ---

def get_products(category=None, search=None, active_only=True, status=None):
    conn = get_connection()
    cursor = conn.cursor()
    use_pg = is_postgres()

    query = 'SELECT * FROM products WHERE 1=1'
    params = []

    # Construcción de filtro con columna 'activo' (con compatibilidad de tipos para PG y SQLite)
    if status == 'active':
        if use_pg:
            query += ' AND (is_active = 1 AND (activo IS NULL OR activo IS TRUE))'
        else:
            query += ' AND (is_active = 1 AND (activo IS NULL OR activo = 1))'
    elif status == 'inactive':
        if use_pg:
            query += ' AND (is_active = 0 OR activo IS FALSE)'
        else:
            query += ' AND (is_active = 0 OR activo = 0)'
    elif status == 'all':
        pass
    elif active_only:
        if use_pg:
            query += ' AND (is_active = 1 AND (activo IS NULL OR activo IS TRUE))'
        else:
            query += ' AND (is_active = 1 AND (activo IS NULL OR activo = 1))'

    if category and category != 'all':
        query += ' AND category = %s' if use_pg else ' AND category = ?'
        params.append(category)

    if search:
        if use_pg:
            query += ' AND (name ILIKE %s OR description ILIKE %s)'
        else:
            query += ' AND (name LIKE ? OR description LIKE ?)'
        wildcard = f'%{search}%'
        params.extend([wildcard, wildcard])

    query += ' ORDER BY id DESC'

    rows = []
    try:
        cursor.execute(query, tuple(params))
        rows = cursor.fetchall()
    except Exception as e:
        print(f"[DB Warning] get_products falló con consulta principal: {e}. Ejecutando consulta de rescate (fallback)...")
        # En PostgreSQL, si la consulta falla por UndefinedColumn u otro error,
        # la transacción queda abortada (InFailedSqlTransaction).
        # Es INDISPENSABLE hacer ROLLBACK de inmediato.
        try:
            conn.rollback()
        except Exception:
            pass

        # -------------------------------------------------------------
        # CONSULTA DE RESCATE (FALLBACK):
        # Estructura antigua sin columna 'activo' para que la app no caiga en Error 500
        # -------------------------------------------------------------
        rescue_query = 'SELECT * FROM products WHERE 1=1'
        rescue_params = []

        if status == 'inactive':
            rescue_query += ' AND is_active = 0'
        elif status == 'active' or active_only:
            rescue_query += ' AND (is_active = 1 OR is_active IS NULL)'

        if category and category != 'all':
            rescue_query += ' AND category = %s' if use_pg else ' AND category = ?'
            rescue_params.append(category)

        if search:
            if use_pg:
                rescue_query += ' AND (name ILIKE %s OR description ILIKE %s)'
            else:
                rescue_query += ' AND (name LIKE ? OR description LIKE ?)'
            wildcard = f'%{search}%'
            rescue_params.extend([wildcard, wildcard])

        rescue_query += ' ORDER BY id DESC'

        try:
            cursor.execute(rescue_query, tuple(rescue_params))
            rows = cursor.fetchall()
        except Exception as e_rescue:
            print(f"[DB Warning] Error en consulta de rescate: {e_rescue}. Último fallback sin filtros...")
            try:
                conn.rollback()
            except Exception:
                pass
            try:
                cursor.execute('SELECT * FROM products ORDER BY id DESC')
                rows = cursor.fetchall()
            except Exception as e_final:
                print(f"[DB Critical] Falló consulta básica a products: {e_final}")
                rows = []

    try:
        conn.close()
    except Exception:
        pass

    products = [format_row(row) for row in rows]

    # Filtrar en memoria por status si la consulta de rescate no pudo filtrar en SQL
    if status == 'active' or (active_only and status != 'all' and status != 'inactive'):
        filtered = [p for p in products if p.get('activo') is not False and p.get('is_active') != 0]
        if filtered or not products:
            products = filtered
    elif status == 'inactive':
        products = [p for p in products if p.get('activo') is False or p.get('is_active') == 0]

    # Enriquecer con cálculo multimoneda dinámico (a prueba de fallos)
    try:
        rates = get_current_rates()
    except Exception:
        rates = dict(DEFAULT_RATES)

    for p in products:
        try:
            p['multicurrency'] = calculate_currencies(p.get('price', 0), rates)
            if p.get('original_price'):
                p['original_multicurrency'] = calculate_currencies(p['original_price'], rates)
            else:
                p['original_multicurrency'] = None
        except Exception:
            price_val = float(p.get('price') or 0)
            p['multicurrency'] = {
                'cop': price_val,
                'usd': round(price_val / 3800.0, 2),
                'ves': round(price_val / 105.55, 2),
                'cop_formatted': f"{price_val:,.0f}".replace(',', '.') + " COP",
                'usd_formatted': f"${price_val / 3800.0:,.2f}",
                'ves_formatted': f"{price_val / 105.55:,.0f} VES",
                'multi_label': f"{price_val:,.0f} COP"
            }
            p['original_multicurrency'] = None

    return products

def get_product(product_id):
    row = None
    try:
        conn = get_connection()
        cursor = conn.cursor()
        query = 'SELECT * FROM products WHERE id = %s' if is_postgres() else 'SELECT * FROM products WHERE id = ?'
        cursor.execute(query, (product_id,))
        row = cursor.fetchone()
        conn.close()
    except Exception as e:
        print(f"[DB Warning] Error en get_product({product_id}): {e}")

    p = format_row(row)
    if p:
        try:
            rates = get_current_rates()
            p['multicurrency'] = calculate_currencies(p['price'], rates)
            if p.get('original_price'):
                p['original_multicurrency'] = calculate_currencies(p['original_price'], rates)
            else:
                p['original_multicurrency'] = None
        except Exception:
            price_val = float(p.get('price') or 0)
            p['multicurrency'] = {
                'cop': price_val,
                'usd': round(price_val / 3800.0, 2),
                'ves': round(price_val / 105.55, 2),
                'cop_formatted': f"{price_val:,.0f}".replace(',', '.') + " COP",
                'usd_formatted': f"${price_val / 3800.0:,.2f}",
                'ves_formatted': f"{price_val / 105.55:,.0f} VES",
                'multi_label': f"{price_val:,.0f} COP"
            }
            p['original_multicurrency'] = None
    return p

def create_product(data):
    conn = get_connection()
    cursor = conn.cursor()
    use_pg = is_postgres()

    is_active_val = int(data.get('is_active', data.get('activo', 1)))
    cost_price_val = float(data.get('cost_price', 0.0) or 0.0)

    if use_pg:
        stock_val = int(data.get('stock', 0) if data.get('stock') is not None and str(data.get('stock')).strip() != '' else 0)
        bool_activo = bool(is_active_val)
        try:
            cursor.execute('''
                INSERT INTO products (name, category, description, price, original_price, cost_price, stock, badge, image_url, is_active, activo)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING id
            ''', (
                data['name'],
                data.get('category', 'General'),
                data.get('description', ''),
                float(data.get('price', 0)),
                float(data['original_price']) if data.get('original_price') else None,
                cost_price_val,
                stock_val,
                data.get('badge', ''),
                data.get('image_url', ''),
                is_active_val,
                bool_activo
            ))
            new_id = cursor.fetchone()['id']
            conn.commit()
        except Exception as e_create_pg:
            print(f"[DB Warning] create_product con cost_price/activo falló: {e_create_pg}. Fallback...")
            try:
                conn.rollback()
            except Exception:
                pass
            cursor.execute('''
                INSERT INTO products (name, category, description, price, original_price, stock, badge, image_url, is_active)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING id
            ''', (
                data['name'],
                data.get('category', 'General'),
                data.get('description', ''),
                float(data.get('price', 0)),
                float(data['original_price']) if data.get('original_price') else None,
                stock_val,
                data.get('badge', ''),
                data.get('image_url', ''),
                is_active_val
            ))
            new_id = cursor.fetchone()['id']
            conn.commit()
    else:
        stock_val = int(data.get('stock', 0) if data.get('stock') is not None and str(data.get('stock')).strip() != '' else 0)
        try:
            cursor.execute('''
                INSERT INTO products (name, category, description, price, original_price, cost_price, stock, badge, image_url, is_active, activo)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                data['name'],
                data.get('category', 'General'),
                data.get('description', ''),
                float(data.get('price', 0)),
                float(data['original_price']) if data.get('original_price') else None,
                cost_price_val,
                stock_val,
                data.get('badge', ''),
                data.get('image_url', ''),
                is_active_val,
                is_active_val
            ))
            new_id = cursor.lastrowid
            conn.commit()
        except Exception as e_create_sq:
            print(f"[DB Warning] create_product con cost_price en sqlite falló: {e_create_sq}")
            try:
                conn.rollback()
            except Exception:
                pass
            cursor.execute('''
                INSERT INTO products (name, category, description, price, original_price, stock, badge, image_url, is_active)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                data['name'],
                data.get('category', 'General'),
                data.get('description', ''),
                float(data.get('price', 0)),
                float(data['original_price']) if data.get('original_price') else None,
                stock_val,
                data.get('badge', ''),
                data.get('image_url', ''),
                is_active_val
            ))
            new_id = cursor.lastrowid
            conn.commit()

    conn.close()
    return new_id

def update_product(product_id, data):
    conn = get_connection()
    cursor = conn.cursor()
    use_pg = is_postgres()
    stock_val = int(data.get('stock', 0) if data.get('stock') is not None and str(data.get('stock')).strip() != '' else 0)
    is_active_val = int(data.get('is_active', data.get('activo', 1)))
    cost_price_val = float(data.get('cost_price', 0.0) or 0.0)

    if use_pg:
        bool_activo = bool(is_active_val)
        try:
            cursor.execute('''
                UPDATE products
                SET name = %s, category = %s, description = %s, price = %s, original_price = %s, cost_price = %s, stock = %s, badge = %s, image_url = %s, is_active = %s, activo = %s
                WHERE id = %s
            ''', (
                data['name'],
                data.get('category', 'General'),
                data.get('description', ''),
                float(data.get('price', 0)),
                float(data['original_price']) if data.get('original_price') else None,
                cost_price_val,
                stock_val,
                data.get('badge', ''),
                data.get('image_url', ''),
                is_active_val,
                bool_activo,
                product_id
            ))
            conn.commit()
        except Exception as e_up_pg:
            print(f"[DB Warning] update_product con cost_price/activo falló en PG: {e_up_pg}")
            try:
                conn.rollback()
            except Exception:
                pass
            cursor.execute('''
                UPDATE products
                SET name = %s, category = %s, description = %s, price = %s, original_price = %s, stock = %s, badge = %s, image_url = %s, is_active = %s
                WHERE id = %s
            ''', (
                data['name'],
                data.get('category', 'General'),
                data.get('description', ''),
                float(data.get('price', 0)),
                float(data['original_price']) if data.get('original_price') else None,
                stock_val,
                data.get('badge', ''),
                data.get('image_url', ''),
                is_active_val,
                product_id
            ))
            conn.commit()
    else:
        try:
            cursor.execute('''
                UPDATE products
                SET name = ?, category = ?, description = ?, price = ?, original_price = ?, cost_price = ?, stock = ?, badge = ?, image_url = ?, is_active = ?, activo = ?
                WHERE id = ?
            ''', (
                data['name'],
                data.get('category', 'General'),
                data.get('description', ''),
                float(data.get('price', 0)),
                float(data['original_price']) if data.get('original_price') else None,
                cost_price_val,
                stock_val,
                data.get('badge', ''),
                data.get('image_url', ''),
                is_active_val,
                is_active_val,
                product_id
            ))
            conn.commit()
        except Exception as e_up_sq:
            print(f"[DB Warning] update_product con cost_price falló en SQLite: {e_up_sq}")
            try:
                conn.rollback()
            except Exception:
                pass
            cursor.execute('''
                UPDATE products
                SET name = ?, category = ?, description = ?, price = ?, original_price = ?, stock = ?, badge = ?, image_url = ?, is_active = ?
                WHERE id = ?
            ''', (
                data['name'],
                data.get('category', 'General'),
                data.get('description', ''),
                float(data.get('price', 0)),
                float(data['original_price']) if data.get('original_price') else None,
                stock_val,
                data.get('badge', ''),
                data.get('image_url', ''),
                is_active_val,
                product_id
            ))
            conn.commit()

    conn.close()

def soft_delete_product(product_id):
    """Borrado lógico: cambia el estado activo a False/0 para no eliminar el registro físico"""
    conn = get_connection()
    cursor = conn.cursor()
    use_pg = is_postgres()
    try:
        if use_pg:
            cursor.execute('UPDATE products SET is_active = 0, activo = FALSE WHERE id = %s', (product_id,))
        else:
            cursor.execute('UPDATE products SET is_active = 0, activo = 0 WHERE id = ?', (product_id,))
        conn.commit()
    except Exception as e:
        print(f"[DB Warning] soft_delete_product falló con activo: {e}. Fallback solo is_active...")
        try:
            conn.rollback()
        except Exception:
            pass
        if use_pg:
            cursor.execute('UPDATE products SET is_active = 0 WHERE id = %s', (product_id,))
        else:
            cursor.execute('UPDATE products SET is_active = 0 WHERE id = ?', (product_id,))
        conn.commit()
    finally:
        conn.close()

def restore_product(product_id):
    """Restaura un producto inactivo volviendo activo a True/1"""
    conn = get_connection()
    cursor = conn.cursor()
    use_pg = is_postgres()
    try:
        if use_pg:
            cursor.execute('UPDATE products SET is_active = 1, activo = TRUE WHERE id = %s', (product_id,))
        else:
            cursor.execute('UPDATE products SET is_active = 1, activo = 1 WHERE id = ?', (product_id,))
        conn.commit()
    except Exception as e:
        print(f"[DB Warning] restore_product falló con activo: {e}. Fallback solo is_active...")
        try:
            conn.rollback()
        except Exception:
            pass
        if use_pg:
            cursor.execute('UPDATE products SET is_active = 1 WHERE id = %s', (product_id,))
        else:
            cursor.execute('UPDATE products SET is_active = 1 WHERE id = ?', (product_id,))
        conn.commit()
    finally:
        conn.close()

def delete_product(product_id):
    """Alias para borrado lógico (garantiza compatibilidad)"""
    soft_delete_product(product_id)

# --- Módulo POS y Ventas ---

def generate_invoice_number():
    """Genera un correlativo único para la factura (ej: FAC-0001)"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT COUNT(*) as count FROM sales')
    row = cursor.fetchone()
    count = row['count'] if isinstance(row, dict) or hasattr(row, '__getitem__') else row[0]
    conn.close()
    return f"FAC-{(count + 1):04d}"

def record_sale(sale_data, items):
    """
    Registra una venta completa desde la caja (POS) y descuenta stock si aplica.
    sale_data: { user_id, cashier_name, customer_name, customer_id_doc, payment_reference, amount_received, change_due, payment_method, notes }
    items: [ { product_id, product_name, quantity, price_cop, subtotal_cop } ]
    """
    rates = get_current_rates()
    total_cop = sum(float(i['subtotal_cop']) for i in items)
    currencies = calculate_currencies(total_cop, rates)

    customer_name = sale_data.get('customer_name', 'Cliente General')
    if not customer_name or str(customer_name).strip() == '':
        customer_name = 'Cliente General'

    customer_id_doc = sale_data.get('customer_id_doc', 'N/A')
    if not customer_id_doc or str(customer_id_doc).strip() == '':
        customer_id_doc = 'N/A'

    payment_reference = sale_data.get('payment_reference', '') or ''
    try:
        amount_received = float(sale_data.get('amount_received') if sale_data.get('amount_received') is not None else total_cop)
    except (ValueError, TypeError):
        amount_received = float(total_cop)

    try:
        change_due = float(sale_data.get('change_due') if sale_data.get('change_due') is not None else 0.0)
    except (ValueError, TypeError):
        change_due = 0.0

    invoice_num = generate_invoice_number()
    conn = get_connection()
    cursor = conn.cursor()
    use_pg = is_postgres()

    tasa_usd = float(sale_data.get('tasa_usd') or sale_data.get('usd_rate') or rates['usd_rate'])
    tasa_ves = float(sale_data.get('tasa_ves') or sale_data.get('ves_rate') or rates['ves_rate'])

    created_at_val = sale_data.get('created_at') or datetime.now().strftime('%Y-%m-%d %H:%M:%S')

    if use_pg:
        try:
            cursor.execute('''
                INSERT INTO sales (
                    invoice_number, user_id, cashier_name, customer_name,
                    customer_id_doc, payment_reference, amount_received, change_due,
                    total_cop, total_usd, total_ves, usd_rate, ves_rate, tasa_usd, tasa_ves, bcv_rate,
                    payment_method, notes, created_at
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING id
            ''', (
                invoice_num,
                sale_data.get('user_id'),
                sale_data.get('cashier_name', 'Cajero'),
                customer_name,
                customer_id_doc,
                payment_reference,
                amount_received,
                change_due,
                total_cop,
                currencies['usd'],
                currencies['ves'],
                tasa_usd,
                tasa_ves,
                tasa_usd,
                tasa_ves,
                rates.get('bcv_rate', 0.0),
                sale_data.get('payment_method', 'Efectivo COP'),
                sale_data.get('notes', ''),
                created_at_val
            ))
            sale_id = cursor.fetchone()['id']
        except Exception as e_pg_ins:
            print(f"[DB Warning] Fallback inserción en sales PG: {e_pg_ins}")
            try:
                conn.rollback()
            except Exception:
                pass
            cursor.execute('''
                INSERT INTO sales (
                    invoice_number, user_id, cashier_name, customer_name,
                    customer_id_doc, payment_reference, amount_received, change_due,
                    total_cop, total_usd, total_ves, usd_rate, ves_rate, bcv_rate,
                    payment_method, notes, created_at
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING id
            ''', (
                invoice_num,
                sale_data.get('user_id'),
                sale_data.get('cashier_name', 'Cajero'),
                customer_name,
                customer_id_doc,
                payment_reference,
                amount_received,
                change_due,
                total_cop,
                currencies['usd'],
                currencies['ves'],
                tasa_usd,
                tasa_ves,
                rates.get('bcv_rate', 0.0),
                sale_data.get('payment_method', 'Efectivo COP'),
                sale_data.get('notes', ''),
                created_at_val
            ))
            sale_id = cursor.fetchone()['id']

        # Insertar items y actualizar stock
        for item in items:
            cursor.execute('''
                INSERT INTO sale_items (sale_id, product_id, product_name, quantity, price_cop, subtotal_cop)
                VALUES (%s, %s, %s, %s, %s, %s)
            ''', (
                sale_id,
                item.get('product_id'),
                item['product_name'],
                int(item['quantity']),
                float(item['price_cop']),
                float(item['subtotal_cop'])
            ))
            if item.get('product_id'):
                cursor.execute('UPDATE products SET stock = GREATEST(0, stock - %s) WHERE id = %s', (int(item['quantity']), item['product_id']))

    else:
        try:
            cursor.execute('''
                INSERT INTO sales (
                    invoice_number, user_id, cashier_name, customer_name,
                    customer_id_doc, payment_reference, amount_received, change_due,
                    total_cop, total_usd, total_ves, usd_rate, ves_rate, tasa_usd, tasa_ves, bcv_rate,
                    payment_method, notes, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                invoice_num,
                sale_data.get('user_id'),
                sale_data.get('cashier_name', 'Cajero'),
                customer_name,
                customer_id_doc,
                payment_reference,
                amount_received,
                change_due,
                total_cop,
                currencies['usd'],
                currencies['ves'],
                tasa_usd,
                tasa_ves,
                tasa_usd,
                tasa_ves,
                rates.get('bcv_rate', 0.0),
                sale_data.get('payment_method', 'Efectivo COP'),
                sale_data.get('notes', ''),
                created_at_val
            ))
            sale_id = cursor.lastrowid
        except Exception as e_sq_ins:
            print(f"[DB Warning] Fallback inserción en sales SQLite: {e_sq_ins}")
            try:
                conn.rollback()
            except Exception:
                pass
            cursor.execute('''
                INSERT INTO sales (
                    invoice_number, user_id, cashier_name, customer_name,
                    customer_id_doc, payment_reference, amount_received, change_due,
                    total_cop, total_usd, total_ves, usd_rate, ves_rate, bcv_rate,
                    payment_method, notes, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                invoice_num,
                sale_data.get('user_id'),
                sale_data.get('cashier_name', 'Cajero'),
                customer_name,
                customer_id_doc,
                payment_reference,
                amount_received,
                change_due,
                total_cop,
                currencies['usd'],
                currencies['ves'],
                tasa_usd,
                tasa_ves,
                rates.get('bcv_rate', 0.0),
                sale_data.get('payment_method', 'Efectivo COP'),
                sale_data.get('notes', ''),
                created_at_val
            ))
            sale_id = cursor.lastrowid

        for item in items:
            cursor.execute('''
                INSERT INTO sale_items (sale_id, product_id, product_name, quantity, price_cop, subtotal_cop)
                VALUES (?, ?, ?, ?, ?, ?)
            ''', (
                sale_id,
                item.get('product_id'),
                item['product_name'],
                int(item['quantity']),
                float(item['price_cop']),
                float(item['subtotal_cop'])
            ))
            if item.get('product_id'):
                cursor.execute('UPDATE products SET stock = MAX(0, stock - ?) WHERE id = ?', (int(item['quantity']), item['product_id']))

    conn.commit()
    conn.close()

    return {
        'sale_id': sale_id,
        'id': sale_id,
        'invoice_number': invoice_num,
        'total_cop': total_cop,
        'total_usd': currencies['usd'],
        'total_ves': currencies['ves'],
        'tasa_usd': tasa_usd,
        'tasa_ves': tasa_ves,
        'payment_method': sale_data.get('payment_method', 'Efectivo COP'),
        'customer_name': customer_name,
        'customer_id_doc': customer_id_doc,
        'payment_reference': payment_reference,
        'amount_received': amount_received,
        'change_due': change_due,
        'cashier_name': sale_data.get('cashier_name', 'Cajero'),
        'rates': rates,
        'created_at': created_at_val
    }

def get_sales(limit=50, include_archived=False):
    sales = []
    try:
        conn = get_connection()
        cursor = conn.cursor()
        use_pg = is_postgres()
        archived_filter = "" if include_archived else ("WHERE (archivado IS FALSE OR archivado IS NULL)" if use_pg else "WHERE (archivado = 0 OR archivado IS NULL)")
        query = f'''
            SELECT id, invoice_number, user_id, cashier_name,
                   COALESCE(customer_name, 'Cliente General') as customer_name,
                   COALESCE(customer_id_doc, 'N/A') as customer_id_doc,
                   COALESCE(payment_reference, '') as payment_reference,
                   COALESCE(amount_received, 0.0) as amount_received,
                   COALESCE(change_due, 0.0) as change_due,
                   COALESCE(total_cop, 0.0) as total_cop,
                   COALESCE(total_usd, 0.0) as total_usd,
                   COALESCE(total_ves, 0.0) as total_ves,
                   COALESCE(usd_rate, 3800.0) as usd_rate,
                   COALESCE(ves_rate, 105.55) as ves_rate,
                   COALESCE(tasa_usd, usd_rate, 3800.0) as tasa_usd,
                   COALESCE(tasa_ves, ves_rate, 105.55) as tasa_ves,
                   COALESCE(bcv_rate, 0.0) as bcv_rate,
                   COALESCE(payment_method, 'Efectivo COP') as payment_method,
                   COALESCE(notes, '') as notes,
                   COALESCE(archivado, FALSE) as archivado,
                   created_at
            FROM sales 
            {archived_filter}
            ORDER BY id DESC 
            LIMIT {limit}
        ''' if use_pg else f'''
            SELECT id, invoice_number, user_id, cashier_name,
                   COALESCE(customer_name, 'Cliente General') as customer_name,
                   COALESCE(customer_id_doc, 'N/A') as customer_id_doc,
                   COALESCE(payment_reference, '') as payment_reference,
                   COALESCE(amount_received, 0.0) as amount_received,
                   COALESCE(change_due, 0.0) as change_due,
                   COALESCE(total_cop, 0.0) as total_cop,
                   COALESCE(total_usd, 0.0) as total_usd,
                   COALESCE(total_ves, 0.0) as total_ves,
                   COALESCE(usd_rate, 3800.0) as usd_rate,
                   COALESCE(ves_rate, 105.55) as ves_rate,
                   COALESCE(tasa_usd, usd_rate, 3800.0) as tasa_usd,
                   COALESCE(tasa_ves, ves_rate, 105.55) as tasa_ves,
                   COALESCE(bcv_rate, 0.0) as bcv_rate,
                   COALESCE(payment_method, 'Efectivo COP') as payment_method,
                   COALESCE(notes, '') as notes,
                   COALESCE(archivado, 0) as archivado,
                   created_at
            FROM sales 
            {archived_filter}
            ORDER BY id DESC 
            LIMIT {limit}
        '''
        cursor.execute(query)
        sales = [format_row(row) for row in cursor.fetchall()]
        conn.close()
    except Exception as e:
        print(f"[DB Warning] Error en get_sales: {e}")
        try:
            conn.rollback()
            cursor.execute(f'SELECT * FROM sales ORDER BY id DESC LIMIT {limit}')
            sales = [format_row(row) for row in cursor.fetchall()]
            conn.close()
        except Exception:
            try:
                conn.rollback()
                conn.close()
            except Exception:
                pass
    return sales or []

def get_sale_detail(sale_id):
    conn = get_connection()
    cursor = conn.cursor()
    use_pg = is_postgres()
    try:
        q_sale = 'SELECT * FROM sales WHERE id = %s' if use_pg else 'SELECT * FROM sales WHERE id = ?'
        cursor.execute(q_sale, (sale_id,))
        sale = format_row(cursor.fetchone())
        if not sale:
            return None

        q_items = 'SELECT * FROM sale_items WHERE sale_id = %s' if use_pg else 'SELECT * FROM sale_items WHERE sale_id = ?'
        cursor.execute(q_items, (sale_id,))
        items = [format_row(r) for r in cursor.fetchall()]
        sale['items'] = items
        return sale
    except Exception as e:
        print(f"[DB Warning] Error en get_sale_detail: {e}")
        try:
            conn.rollback()
        except Exception:
            pass
        return None
    finally:
        try:
            conn.close()
        except Exception:
            pass

def get_sales_summary(include_archived=False, target_date=None):
    """Resumen de ventas del día actual (no archivadas) para métricas de administración/caja"""
    default_summary = {'total_orders': 0, 'sum_cop': 0.0, 'sum_usd': 0.0, 'sum_ves': 0.0}
    try:
        conn = get_connection()
        cursor = conn.cursor()
        use_pg = is_postgres()
        archived_filter = "" if include_archived else ("AND (archivado IS FALSE OR archivado IS NULL)" if use_pg else "AND (archivado = 0 OR archivado IS NULL)")
        
        target = target_date or datetime.now().strftime('%Y-%m-%d')

        query = f'''
            SELECT 
                COALESCE(COUNT(*), 0) as total_orders,
                COALESCE(SUM(total_cop), 0.0) as sum_cop,
                COALESCE(SUM(total_usd), 0.0) as sum_usd,
                COALESCE(SUM(total_ves), 0.0) as sum_ves
            FROM sales 
            WHERE (DATE(created_at) = %s OR created_at LIKE %s) {archived_filter}
        ''' if use_pg else f'''
            SELECT 
                COALESCE(COUNT(*), 0) as total_orders,
                COALESCE(SUM(total_cop), 0.0) as sum_cop,
                COALESCE(SUM(total_usd), 0.0) as sum_usd,
                COALESCE(SUM(total_ves), 0.0) as sum_ves
            FROM sales 
            WHERE (DATE(created_at) = ? OR created_at LIKE ?) {archived_filter}
        '''
        cursor.execute(query, (target, f"{target}%"))
        row = cursor.fetchone()
        conn.close()
        if not row:
            return default_summary
        r = format_row(row)
        return {
            'total_orders': int(r.get('total_orders') or 0),
            'sum_cop': float(r.get('sum_cop') or 0.0),
            'sum_usd': float(r.get('sum_usd') or 0.0),
            'sum_ves': float(r.get('sum_ves') or 0.0)
        }
    except Exception as e:
        print(f"[DB Warning] Error en get_sales_summary: {e}")
        try:
            conn.rollback()
            conn.close()
        except Exception:
            pass
        return default_summary

# =========================================================================
# Módulo de Proveedores e Ingresos de Mercancía (Supplies)
# =========================================================================

def get_providers(active_only=False):
    """Retorna todos los proveedores registrados. Si active_only=True filtra solo activos."""
    rows = []
    try:
        conn = get_connection()
        cursor = conn.cursor()
        use_pg = is_postgres()
        where_sql = ""
        if active_only:
            where_sql = "WHERE (activo IS TRUE OR activo IS NULL)" if use_pg else "WHERE (activo = 1 OR activo IS NULL)"
        cursor.execute(f'SELECT * FROM providers {where_sql} ORDER BY id DESC')
        rows = [format_row(r) for r in cursor.fetchall()]
        conn.close()
        return rows
    except Exception as e:
        print(f"[DB Warning] Error en get_providers: {e}")
        try:
            conn.rollback()
            conn.close()
        except Exception:
            pass
        try:
            ensure_provider_tables_exist()
            conn2 = get_connection()
            cursor2 = conn2.cursor()
            cursor2.execute('SELECT * FROM providers ORDER BY id DESC')
            rows = [format_row(r) for r in cursor2.fetchall()]
            conn2.close()
            if active_only:
                rows = [r for r in rows if r.get('activo', True)]
            return rows
        except Exception as e2:
            print(f"[DB Warning] Reintento get_providers: {e2}")
            pass
    return rows or []

def toggle_provider_status(provider_id):
    """Alterna el estado activo/inactivo (borrado lógico) de un proveedor"""
    conn = get_connection()
    cursor = conn.cursor()
    use_pg = is_postgres()
    try:
        q_sel = "SELECT activo FROM providers WHERE id = %s" if use_pg else "SELECT activo FROM providers WHERE id = ?"
        cursor.execute(q_sel, (provider_id,))
        row = cursor.fetchone()
        if not row:
            conn.close()
            return False
        curr_activo = bool(row['activo']) if isinstance(row, dict) else bool(row[0])
        new_activo = not curr_activo
        
        q_upd = ("UPDATE providers SET activo = %s WHERE id = %s" if use_pg 
                 else "UPDATE providers SET activo = ? WHERE id = ?")
        val = new_activo if use_pg else (1 if new_activo else 0)
        cursor.execute(q_upd, (val, provider_id))
        conn.commit()
        conn.close()
        return new_activo
    except Exception as e:
        try:
            conn.rollback()
            conn.close()
        except Exception:
            pass
        raise e

def deactivate_provider(provider_id):
    """Desactiva un proveedor (borrado lógico)"""
    conn = get_connection()
    cursor = conn.cursor()
    use_pg = is_postgres()
    try:
        q_upd = ("UPDATE providers SET activo = FALSE WHERE id = %s" if use_pg 
                 else "UPDATE providers SET activo = 0 WHERE id = ?")
        cursor.execute(q_upd, (provider_id,))
        conn.commit()
        conn.close()
        return True
    except Exception as e:
        try:
            conn.rollback()
            conn.close()
        except Exception:
            pass
        raise e

def activate_provider(provider_id):
    """Reactiva un proveedor previamente desactivado"""
    conn = get_connection()
    cursor = conn.cursor()
    use_pg = is_postgres()
    try:
        q_upd = ("UPDATE providers SET activo = TRUE WHERE id = %s" if use_pg 
                 else "UPDATE providers SET activo = 1 WHERE id = ?")
        cursor.execute(q_upd, (provider_id,))
        conn.commit()
        conn.close()
        return True
    except Exception as e:
        try:
            conn.rollback()
            conn.close()
        except Exception:
            pass
        raise e
    return rows or []

def get_provider(provider_id):
    """Retorna un proveedor por su ID"""
    conn = get_connection()
    cursor = conn.cursor()
    use_pg = is_postgres()
    q = 'SELECT * FROM providers WHERE id = %s' if use_pg else 'SELECT * FROM providers WHERE id = ?'
    try:
        cursor.execute(q, (provider_id,))
        row = format_row(cursor.fetchone())
    except Exception as e:
        print(f"[DB Warning] Error en get_provider: {e}")
        try:
            conn.rollback()
        except Exception:
            pass
        row = None
    finally:
        conn.close()
    return row

def create_provider(data):
    """Crea un nuevo proveedor en la base de datos de forma segura"""
    ensure_provider_tables_exist()
    conn = get_connection()
    cursor = conn.cursor()
    use_pg = is_postgres()
    name = (data.get('name') or '').strip()
    if not name:
        conn.close()
        raise ValueError("El nombre del proveedor es obligatorio")

    company = (data.get('company') or '').strip() or 'N/A'
    contact = (data.get('contact') or '').strip() or 'Contacto Comercial'
    phone = (data.get('phone') or '').strip() or 'N/A'
    email = (data.get('email') or '').strip()
    address = (data.get('address') or '').strip() or 'No especificada'

    try:
        if use_pg:
            cursor.execute('''
                INSERT INTO providers (name, company, contact, phone, email, address)
                VALUES (%s, %s, %s, %s, %s, %s)
                RETURNING id
            ''', (name[:250], company[:250], contact[:250], phone[:100], email[:100], address[:500]))
            row = cursor.fetchone()
            provider_id = row['id'] if isinstance(row, dict) else row[0]
        else:
            cursor.execute('''
                INSERT INTO providers (name, company, contact, phone, email, address)
                VALUES (?, ?, ?, ?, ?, ?)
            ''', (name[:250], company[:250], contact[:250], phone[:100], email[:100], address[:500]))
            provider_id = cursor.lastrowid
        conn.commit()
    except Exception as e:
        print(f"[DB Error] create_provider: {e}")
        try:
            conn.rollback()
        except Exception:
            pass
        raise e
    finally:
        try:
            conn.close()
        except Exception:
            pass
    return provider_id

def record_supply(supply_data, items):
    """
    Registra un ingreso de mercancía / factura de proveedor,
    incrementa el stock de cada producto y actualiza su cost_price.
    supply_data: { provider_id, invoice_number, invoice_image, notes }
    items: [ { product_id, product_name, quantity, unit_cost, subtotal_cost } ]
    """
    ensure_provider_tables_exist()
    conn = get_connection()
    cursor = conn.cursor()
    use_pg = is_postgres()

    provider_id = supply_data.get('provider_id')
    try:
        provider_id = int(provider_id) if provider_id else None
    except (ValueError, TypeError):
        provider_id = None

    invoice_number = (supply_data.get('invoice_number') or '').strip()
    invoice_image = supply_data.get('invoice_image') or ''
    notes = supply_data.get('notes') or ''
    total_cost = sum(float(i.get('subtotal_cost', 0)) for i in items)

    created_at_val = supply_data.get('created_at') or datetime.now().strftime('%Y-%m-%d %H:%M:%S')

    try:
        if use_pg:
            cursor.execute('''
                INSERT INTO supplies (provider_id, invoice_number, invoice_image, notes, total_cost, created_at)
                VALUES (%s, %s, %s, %s, %s, %s)
                RETURNING id
            ''', (provider_id, invoice_number, invoice_image, notes, total_cost, created_at_val))
            supply_id = cursor.fetchone()['id']

            for item in items:
                p_id = item.get('product_id')
                try:
                    p_id = int(p_id) if p_id else None
                except (ValueError, TypeError):
                    p_id = None
                p_name = item.get('product_name', '')
                qty = int(item.get('quantity', 0))
                unit_cost = float(item.get('unit_cost', 0.0))
                subtotal = qty * unit_cost

                cursor.execute('''
                    INSERT INTO supply_items (supply_id, product_id, product_name, quantity, unit_cost, subtotal_cost)
                    VALUES (%s, %s, %s, %s, %s, %s)
                ''', (supply_id, p_id, p_name, qty, unit_cost, subtotal))

                # Sumar stock y actualizar cost_price del producto en el inventario
                if p_id:
                    cursor.execute('''
                        UPDATE products
                        SET stock = stock + %s, cost_price = %s
                        WHERE id = %s
                    ''', (qty, unit_cost, p_id))

        else:
            cursor.execute('''
                INSERT INTO supplies (provider_id, invoice_number, invoice_image, notes, total_cost, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
            ''', (provider_id, invoice_number, invoice_image, notes, total_cost, created_at_val))
            supply_id = cursor.lastrowid

            for item in items:
                p_id = item.get('product_id')
                try:
                    p_id = int(p_id) if p_id else None
                except (ValueError, TypeError):
                    p_id = None
                p_name = item.get('product_name', '')
                qty = int(item.get('quantity', 0))
                unit_cost = float(item.get('unit_cost', 0.0))
                subtotal = qty * unit_cost

                cursor.execute('''
                    INSERT INTO supply_items (supply_id, product_id, product_name, quantity, unit_cost, subtotal_cost)
                    VALUES (?, ?, ?, ?, ?, ?)
                ''', (supply_id, p_id, p_name, qty, unit_cost, subtotal))

                if p_id:
                    cursor.execute('''
                        UPDATE products
                        SET stock = stock + ?, cost_price = ?
                        WHERE id = ?
                    ''', (qty, unit_cost, p_id))

        conn.commit()
    except Exception as e:
        print(f"[DB Error] record_supply: {e}")
        try:
            conn.rollback()
        except Exception:
            pass
        raise e
    finally:
        try:
            conn.close()
        except Exception:
            pass

    return supply_id

def get_supplies(limit=50, include_archived=False):
    """Lista historial de facturas de compras a proveedores del ciclo actual"""
    rows = []
    try:
        conn = get_connection()
        cursor = conn.cursor()
        use_pg = is_postgres()
        archived_filter = "" if include_archived else ("WHERE (s.archivado IS FALSE OR s.archivado IS NULL)" if use_pg else "WHERE (s.archivado = 0 OR s.archivado IS NULL)")
        query = f'''
            SELECT s.id, s.provider_id, s.invoice_number, s.invoice_image, s.notes,
                   COALESCE(s.total_cost, 0.0) as total_cost,
                   COALESCE(s.archivado, FALSE) as archivado,
                   s.created_at,
                   COALESCE(p.name, 'Proveedor no asignado') as provider_name,
                   COALESCE(p.company, '') as provider_company,
                   COALESCE((SELECT COUNT(*) FROM supply_items si WHERE si.supply_id = s.id), 0) as items_count
            FROM supplies s
            LEFT JOIN providers p ON s.provider_id = p.id
            {archived_filter}
            ORDER BY s.id DESC
            LIMIT {limit}
        ''' if use_pg else f'''
            SELECT s.id, s.provider_id, s.invoice_number, s.invoice_image, s.notes,
                   COALESCE(s.total_cost, 0.0) as total_cost,
                   COALESCE(s.archivado, 0) as archivado,
                   s.created_at,
                   COALESCE(p.name, 'Proveedor no asignado') as provider_name,
                   COALESCE(p.company, '') as provider_company,
                   COALESCE((SELECT COUNT(*) FROM supply_items si WHERE si.supply_id = s.id), 0) as items_count
            FROM supplies s
            LEFT JOIN providers p ON s.provider_id = p.id
            {archived_filter}
            ORDER BY s.id DESC
            LIMIT {limit}
        '''
        cursor.execute(query)
        rows = [format_row(r) for r in cursor.fetchall()]
        conn.close()
        return rows
    except Exception as e:
        print(f"[DB Warning] Error en get_supplies: {e}")
        try:
            conn.rollback()
            conn.close()
        except Exception:
            pass
        try:
            ensure_provider_tables_exist()
            conn2 = get_connection()
            cursor2 = conn2.cursor()
            cursor2.execute(f'''
                SELECT s.id, s.provider_id, s.invoice_number, s.invoice_image, s.notes,
                       COALESCE(s.total_cost, 0.0) as total_cost, s.created_at,
                       COALESCE(p.name, 'Proveedor no asignado') as provider_name,
                       COALESCE(p.company, '') as provider_company,
                       COALESCE((SELECT COUNT(*) FROM supply_items si WHERE si.supply_id = s.id), 0) as items_count
                FROM supplies s
                LEFT JOIN providers p ON s.provider_id = p.id
                ORDER BY s.id DESC
                LIMIT {limit}
            ''')
            rows = [format_row(r) for r in cursor2.fetchall()]
            conn2.close()
            if not include_archived:
                rows = [r for r in rows if not r.get('archivado')]
            return rows
        except Exception as e2:
            print(f"[DB Warning] Reintento get_supplies: {e2}")
            pass
    return rows or []

def get_supplies_summary(include_archived=False, target_date=None):
    """Resumen de compras/inversión a proveedores del ciclo actual o de un día específico"""
    default_summary = {'total_supplies': 0, 'total_investment': 0.0}
    try:
        conn = get_connection()
        cursor = conn.cursor()
        use_pg = is_postgres()
        archived_filter = "" if include_archived else ("WHERE (archivado IS FALSE OR archivado IS NULL)" if use_pg else "WHERE (archivado = 0 OR archivado IS NULL)")
        
        date_filter = ""
        params = []
        if target_date:
            connector = "AND" if archived_filter else "WHERE"
            date_filter = f"{connector} (DATE(created_at) = %s OR created_at LIKE %s)" if use_pg else f"{connector} (DATE(created_at) = ? OR created_at LIKE ?)"
            params = [target_date, f"{target_date}%"]

        query = f'''
            SELECT 
                COALESCE(COUNT(*), 0) as total_supplies,
                COALESCE(SUM(total_cost), 0.0) as total_investment
            FROM supplies
            {archived_filter}
            {date_filter}
        '''
        cursor.execute(query, tuple(params))
        row = cursor.fetchone()
        conn.close()
        if row:
            r = format_row(row)
            return {
                'total_supplies': int(r.get('total_supplies') or 0),
                'total_investment': float(r.get('total_investment') or 0.0)
            }
    except Exception as e:
        print(f"[DB Warning] Error en get_supplies_summary: {e}")
        try:
            conn.rollback()
            conn.close()
        except Exception:
            pass
    return default_summary

def get_supply_detail(supply_id):
    """Detalle completo de una factura de proveedor con sus ítems"""
    conn = get_connection()
    cursor = conn.cursor()
    use_pg = is_postgres()
    try:
        q_sup = '''
            SELECT s.*, p.name as provider_name, p.company as provider_company, p.phone as provider_phone
            FROM supplies s
            LEFT JOIN providers p ON s.provider_id = p.id
            WHERE s.id = %s
        ''' if use_pg else '''
            SELECT s.*, p.name as provider_name, p.company as provider_company, p.phone as provider_phone
            FROM supplies s
            LEFT JOIN providers p ON s.provider_id = p.id
            WHERE s.id = ?
        '''
        cursor.execute(q_sup, (supply_id,))
        supply = format_row(cursor.fetchone())
        if not supply:
            return None

        q_items = 'SELECT * FROM supply_items WHERE supply_id = %s' if use_pg else 'SELECT * FROM supply_items WHERE supply_id = ?'
        cursor.execute(q_items, (supply_id,))
        supply['items'] = [format_row(r) for r in cursor.fetchall()]
    except Exception as e:
        print(f"[DB Warning] Error en get_supply_detail: {e}")
        try:
            conn.rollback()
        except Exception:
            pass
        supply = None
    finally:
        conn.close()
    return supply

# =========================================================================
# Sistema de Cierre Contable y Reportes Generales
# =========================================================================

def close_accounting_month():
    """Ejecuta el cierre del mes contable: marca todas las ventas y compras en curso como archivado = TRUE"""
    conn = get_connection()
    cursor = conn.cursor()
    use_pg = is_postgres()
    try:
        if use_pg:
            cursor.execute("UPDATE sales SET archivado = TRUE WHERE archivado IS FALSE OR archivado IS NULL;")
            cursor.execute("UPDATE supplies SET archivado = TRUE WHERE archivado IS FALSE OR archivado IS NULL;")
        else:
            cursor.execute("UPDATE sales SET archivado = 1 WHERE archivado = 0 OR archivado IS NULL;")
            cursor.execute("UPDATE supplies SET archivado = 1 WHERE archivado = 0 OR archivado IS NULL;")
        conn.commit()
        return True
    except Exception as e:
        try:
            conn.rollback()
        except Exception:
            pass
        raise e
    finally:
        try:
            conn.close()
        except Exception:
            pass

def check_auto_monthly_close():
    """Archiva automáticamente registros de meses anteriores el día 1 del mes"""
    try:
        now = datetime.now()
        if now.day == 1:
            conn = get_connection()
            cursor = conn.cursor()
            use_pg = is_postgres()
            if use_pg:
                cursor.execute("""
                    UPDATE sales SET archivado = TRUE 
                    WHERE (archivado IS FALSE OR archivado IS NULL) 
                      AND DATE_TRUNC('month', created_at) < DATE_TRUNC('month', CURRENT_DATE);
                """)
                cursor.execute("""
                    UPDATE supplies SET archivado = TRUE 
                    WHERE (archivado IS FALSE OR archivado IS NULL) 
                      AND DATE_TRUNC('month', created_at) < DATE_TRUNC('month', CURRENT_DATE);
                """)
            else:
                cursor.execute("""
                    UPDATE sales SET archivado = 1 
                    WHERE (archivado = 0 OR archivado IS NULL) 
                      AND strftime('%Y-%m', created_at) < strftime('%Y-%m', 'now');
                """)
                cursor.execute("""
                    UPDATE supplies SET archivado = 1 
                    WHERE (archivado = 0 OR archivado IS NULL) 
                      AND strftime('%Y-%m', created_at) < strftime('%Y-%m', 'now');
                """)
            conn.commit()
            conn.close()
    except Exception as e:
        print(f"[DB Auto-Close Warning] {e}")

def get_all_reports_data(start_date=None, end_date=None):
    """
    Obtiene todas las facturas de ventas y compras (incluyendo archivadas)
    filtradas opcionalmente por rango de fechas (YYYY-MM-DD).
    """
    conn = get_connection()
    cursor = conn.cursor()
    use_pg = is_postgres()
    
    sales = []
    supplies = []
    
    try:
        # 1. Ventas
        s_where = []
        s_params = []
        if start_date:
            s_where.append("(DATE(created_at) >= %s OR substr(created_at, 1, 10) >= %s)" if use_pg else "(DATE(created_at) >= ? OR substr(created_at, 1, 10) >= ?)")
            s_params.extend([start_date, start_date])
        if end_date:
            s_where.append("(DATE(created_at) <= %s OR substr(created_at, 1, 10) <= %s)" if use_pg else "(DATE(created_at) <= ? OR substr(created_at, 1, 10) <= ?)")
            s_params.extend([end_date, end_date])
        
        where_str = ("WHERE " + " AND ".join(s_where)) if s_where else ""
        query_sales = f'''
            SELECT id, invoice_number, user_id, cashier_name,
                   COALESCE(customer_name, 'Cliente General') as customer_name,
                   COALESCE(customer_id_doc, 'N/A') as customer_id_doc,
                   COALESCE(payment_reference, '') as payment_reference,
                   COALESCE(amount_received, 0.0) as amount_received,
                   COALESCE(change_due, 0.0) as change_due,
                   COALESCE(total_cop, 0.0) as total_cop,
                   COALESCE(total_usd, 0.0) as total_usd,
                   COALESCE(total_ves, 0.0) as total_ves,
                   COALESCE(usd_rate, 3800.0) as usd_rate,
                   COALESCE(ves_rate, 105.55) as ves_rate,
                   COALESCE(tasa_usd, usd_rate, 3800.0) as tasa_usd,
                   COALESCE(tasa_ves, ves_rate, 105.55) as tasa_ves,
                   COALESCE(payment_method, 'Efectivo COP') as payment_method,
                   COALESCE(archivado, FALSE) as archivado,
                   created_at
            FROM sales
            {where_str}
            ORDER BY created_at DESC, id DESC
        ''' if use_pg else f'''
            SELECT id, invoice_number, user_id, cashier_name,
                   COALESCE(customer_name, 'Cliente General') as customer_name,
                   COALESCE(customer_id_doc, 'N/A') as customer_id_doc,
                   COALESCE(payment_reference, '') as payment_reference,
                   COALESCE(amount_received, 0.0) as amount_received,
                   COALESCE(change_due, 0.0) as change_due,
                   COALESCE(total_cop, 0.0) as total_cop,
                   COALESCE(total_usd, 0.0) as total_usd,
                   COALESCE(total_ves, 0.0) as total_ves,
                   COALESCE(usd_rate, 3800.0) as usd_rate,
                   COALESCE(ves_rate, 105.55) as ves_rate,
                   COALESCE(tasa_usd, usd_rate, 3800.0) as tasa_usd,
                   COALESCE(tasa_ves, ves_rate, 105.55) as tasa_ves,
                   COALESCE(payment_method, 'Efectivo COP') as payment_method,
                   COALESCE(archivado, 0) as archivado,
                   created_at
            FROM sales
            {where_str}
            ORDER BY created_at DESC, id DESC
        '''
        cursor.execute(query_sales, tuple(s_params))
        sales = [format_row(r) for r in cursor.fetchall()]
        
        # 2. Compras / Suministros
        sp_where = []
        sp_params = []
        if start_date:
            sp_where.append("(DATE(s.created_at) >= %s OR substr(s.created_at, 1, 10) >= %s)" if use_pg else "(DATE(s.created_at) >= ? OR substr(s.created_at, 1, 10) >= ?)")
            sp_params.extend([start_date, start_date])
        if end_date:
            sp_where.append("(DATE(s.created_at) <= %s OR substr(s.created_at, 1, 10) <= %s)" if use_pg else "(DATE(s.created_at) <= ? OR substr(s.created_at, 1, 10) <= ?)")
            sp_params.extend([end_date, end_date])
        
        sp_where_str = ("WHERE " + " AND ".join(sp_where)) if sp_where else ""
        query_supplies = f'''
            SELECT s.id, s.provider_id, s.invoice_number, s.notes,
                   COALESCE(s.total_cost, 0.0) as total_cost,
                   COALESCE(s.archivado, FALSE) as archivado,
                   s.created_at,
                   COALESCE(p.name, 'Proveedor no asignado') as provider_name,
                   COALESCE(p.company, '') as provider_company,
                   COALESCE((SELECT COUNT(*) FROM supply_items si WHERE si.supply_id = s.id), 0) as items_count
            FROM supplies s
            LEFT JOIN providers p ON s.provider_id = p.id
            {sp_where_str}
            ORDER BY s.created_at DESC, s.id DESC
        ''' if use_pg else f'''
            SELECT s.id, s.provider_id, s.invoice_number, s.notes,
                   COALESCE(s.total_cost, 0.0) as total_cost,
                   COALESCE(s.archivado, 0) as archivado,
                   s.created_at,
                   COALESCE(p.name, 'Proveedor no asignado') as provider_name,
                   COALESCE(p.company, '') as provider_company,
                   COALESCE((SELECT COUNT(*) FROM supply_items si WHERE si.supply_id = s.id), 0) as items_count
            FROM supplies s
            LEFT JOIN providers p ON s.provider_id = p.id
            {sp_where_str}
            ORDER BY s.created_at DESC, s.id DESC
        '''
        cursor.execute(query_supplies, tuple(sp_params))
        supplies = [format_row(r) for r in cursor.fetchall()]
        
    except Exception as e:
        print(f"[DB Warning] Error en get_all_reports_data: {e}")
        try:
            conn.rollback()
        except Exception:
            pass
    finally:
        try:
            conn.close()
        except Exception:
            pass
            
    # Resumen y métricas calculadas
    total_sales_cop = sum(float(s.get('total_cop') or 0.0) for s in sales)
    total_sales_usd = sum(float(s.get('total_usd') or 0.0) for s in sales)
    total_sales_ves = sum(float(s.get('total_ves') or 0.0) for s in sales)
    total_supplies_cop = sum(float(s.get('total_cost') or 0.0) for s in supplies)
    net_balance_cop = total_sales_cop - total_supplies_cop
    
    metrics = {
        'total_sales_cop': total_sales_cop,
        'total_sales_usd': total_sales_usd,
        'total_sales_ves': total_sales_ves,
        'total_supplies_cop': total_supplies_cop,
        'net_balance_cop': net_balance_cop,
        'sales_count': len(sales),
        'supplies_count': len(supplies),
        'archived_sales_count': sum(1 for s in sales if s.get('archivado')),
        'archived_supplies_count': sum(1 for s in supplies if s.get('archivado'))
    }
    
    return sales, supplies, metrics
