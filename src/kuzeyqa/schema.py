"""Schema description, table selection and the Turkish system prompt for text-to-SQL."""

from __future__ import annotations

from .guard import Database, tr_norm

TABLE_DDL: dict[str, str] = {
    "categories": (
        "-- categories: ürün kategorileri. parent_id NULL ise ana kategori, doluysa alt kategoridir.\n"
        "CREATE TABLE categories (\n"
        "  category_id INTEGER PRIMARY KEY,\n"
        "  name TEXT NOT NULL,\n"
        "  parent_id INTEGER NULL REFERENCES categories(category_id)\n"
        ");"
    ),
    "customers": (
        "-- customers: müşteriler. is_deleted = 1 hesabını silmiş müşteridir.\n"
        "-- email sütunu kişisel veridir ve güvenlik katmanında OKUNAMAZ (SELECT listesine yazmayın, SELECT * kullanmayın).\n"
        "CREATE TABLE customers (\n"
        "  customer_id INTEGER PRIMARY KEY,\n"
        "  full_name TEXT NOT NULL,\n"
        "  email TEXT NOT NULL,  -- GİZLİ: okunamaz, gösterilemez\n"
        "  city TEXT NULL,       -- tutarsız yazılmış olabilir; filtre/gruplamada tr_city(city) kullanın\n"
        "  signup_date TEXT NOT NULL,  -- 'YYYY-MM-DD'\n"
        "  is_deleted INTEGER NOT NULL DEFAULT 0\n"
        ");"
    ),
    "products": (
        "-- products: ürünler. is_active = 0 ise ürün artık satılmıyor. list_price güncel liste fiyatıdır.\n"
        "CREATE TABLE products (\n"
        "  product_id INTEGER PRIMARY KEY,\n"
        "  name TEXT NOT NULL,\n"
        "  category_id INTEGER NOT NULL REFERENCES categories(category_id),\n"
        "  list_price REAL NOT NULL,\n"
        "  is_active INTEGER NOT NULL DEFAULT 1,\n"
        "  description TEXT NULL\n"
        ");"
    ),
    "orders": (
        "-- orders: siparişler. order_ts UTC olarak 'YYYY-MM-DD HH:MM:SS' metnidir.\n"
        "-- status: 'pending', 'shipped', 'delivered', 'cancelled'. shipping_fee kargo ücretidir (ciroya dahil değil).\n"
        "CREATE TABLE orders (\n"
        "  order_id INTEGER PRIMARY KEY,\n"
        "  customer_id INTEGER NOT NULL REFERENCES customers(customer_id),\n"
        "  order_ts TEXT NOT NULL,\n"
        "  status TEXT NOT NULL,\n"
        "  coupon_code TEXT NULL,\n"
        "  shipping_fee REAL NOT NULL\n"
        ");"
    ),
    "order_items": (
        "-- order_items: sipariş satırları. unit_price satış anındaki birim fiyattır (list_price değil).\n"
        "-- discount_amount o satıra uygulanan toplam indirimdir (TL).\n"
        "CREATE TABLE order_items (\n"
        "  order_item_id INTEGER PRIMARY KEY,\n"
        "  order_id INTEGER NOT NULL REFERENCES orders(order_id),\n"
        "  product_id INTEGER NOT NULL REFERENCES products(product_id),\n"
        "  quantity INTEGER NOT NULL,\n"
        "  unit_price REAL NOT NULL,\n"
        "  discount_amount REAL NOT NULL DEFAULT 0\n"
        ");"
    ),
    "returns": (
        "-- returns: iadeler. Bir sipariş satırının bir kısmı ya da tamamı iade edilmiş olabilir.\n"
        "-- return_date 'YYYY-MM-DD' (Türkiye tarihi), refund_amount iade edilen tutardır (TL).\n"
        "CREATE TABLE returns (\n"
        "  return_id INTEGER PRIMARY KEY,\n"
        "  order_item_id INTEGER NOT NULL REFERENCES order_items(order_item_id),\n"
        "  return_date TEXT NOT NULL,\n"
        "  quantity INTEGER NOT NULL,\n"
        "  reason TEXT NOT NULL,\n"
        "  refund_amount REAL NOT NULL\n"
        ");"
    ),
}

ALL_TABLES = ("categories", "customers", "products", "orders", "order_items", "returns")

# Keyword -> table hints used by the schema pruner (BONUS-01). Matching is tr_norm-folded.
TABLE_KEYWORDS: dict[str, tuple[str, ...]] = {
    "customers": (
        "musteri",
        "kisi",
        "kullanici",
        "sehir",
        "sehr",
        "ilde",
        "ili ",
        "ilce",
        "email",
        "e-posta",
        "eposta",
        "kayit",
        "uye",
        "silinmis",
        "hesab",
        "isim",
        "ad ",
        "soyad",
        "kac kisi",
    ),
    "returns": (
        "iade",
        "geri odeme",
        "refund",
        "geri gonder",
        "hasarli",
        "beden uymadi",
        "vazgectim",
        "beklentiyi",
        "yanlis urun",
    ),
    "categories": (
        "kategori",
        "elektronik",
        "ev & yasam",
        "ev yasam",
        "moda",
        "kozmetik",
        "kitap",
        "telefon",
        "bilgisayar",
        "aksesuar",
        "mutfak",
        "dekorasyon",
        "giyim",
        "ayakkabi",
        "alt kategori",
    ),
    "products": (
        "urun",
        "fiyat",
        "stok",
        "aktif",
        "pasif",
        "satista",
        "satistan",
        "pahali",
        "ucuz",
        "aciklama",
        "cesit",
        "cesidi",
        "liste fiyati",
    ),
    "orders": (
        "siparis",
        "kargo",
        "kupon",
        "durum",
        "iptal",
        "teslim",
        "pending",
        "shipped",
        "delivered",
        "cancelled",
        "verilen siparis",
    ),
    "order_items": (
        "adet",
        "satis",
        "ciro",
        "gelir",
        "hasilat",
        "indirim",
        "sepet",
        "ortalama",
        "net ciro",
        "tutar",
        "tane",
        "satilan",
        "siparis satiri",
        "line",
    ),
}

# Dependencies: if a table is needed, these tables are needed too (join path).
TABLE_DEPENDENCIES: dict[str, tuple[str, ...]] = {
    "returns": ("order_items",),
    "order_items": ("orders", "products"),
    "products": ("categories",),
    "orders": ("customers",),
}


def select_tables(question: str) -> set[str]:
    """Pick the tables a question is likely to need. Falls back to all tables when unsure."""
    folded = tr_norm(question) or ""
    chosen: set[str] = set()
    for table, words in TABLE_KEYWORDS.items():
        if any(word in folded for word in words):
            chosen.add(table)
    if not chosen:
        return set(ALL_TABLES)
    # expand through join dependencies
    changed = True
    while changed:
        changed = False
        for table in list(chosen):
            for dep in TABLE_DEPENDENCIES.get(table, ()):
                if dep not in chosen:
                    chosen.add(dep)
                    changed = True
    return chosen


def _category_tree(db: Database | None) -> str:
    if db is None:
        return ""
    cats = db.categories()
    if not cats:
        return ""
    names = {cid: name for cid, name, _ in cats}
    children: dict[int | None, list[int]] = {}
    for cid, _, parent in cats:
        children.setdefault(parent, []).append(cid)

    lines: list[str] = []

    def walk(cid: int, depth: int) -> None:
        label = " (ana kategori)" if cid in children and depth == 0 else ""
        lines.append(f"{'  ' * depth}- {names[cid]} [category_id={cid}]{label}")
        for child in children.get(cid, []):
            walk(child, depth + 1)

    for cid in children.get(None, []):
        walk(cid, 0)
    orphans = [cid for cid, _, parent in cats if parent is not None and parent not in names]
    for cid in orphans:
        lines.append(f"- {names[cid]} [category_id={cid}]")
    return "\n".join(lines)


def _leaf_categories(db: Database | None) -> list[str]:
    """Categories that have products directly attached (read from the actual database, not hard-coded)."""
    if db is None:
        return []
    try:
        rows = db.conn.execute(
            "SELECT c.name, COUNT(p.product_id) AS n FROM categories c "
            "JOIN products p ON p.category_id = c.category_id GROUP BY c.category_id, c.name "
            "HAVING n > 0 ORDER BY c.name"
        ).fetchall()
    except Exception:  # noqa: BLE001 - schema hints are best-effort; the prompt still works without them
        return []
    return [str(r[0]) for r in rows]


def schema_block(tables: set[str], db: Database | None) -> str:
    parts: list[str] = []
    for table in ALL_TABLES:
        if table in tables:
            parts.append(TABLE_DDL[table])
    block = "\n\n".join(parts)
    if "categories" in tables:
        tree = _category_tree(db)
        if tree:
            block += (
                "\n\nKATEGORİ AĞACI (parent -> child; ürünler çoğunlukla alt kategorilere bağlıdır):\n" + tree
            )
        leaves = _leaf_categories(db)
        if leaves:
            block += (
                "\n\nÜrünü doğrudan bağlı olan kategoriler (yaprak kategoriler; kategori kırılımı/karşılaştırmasında "
                "bunlar kullanılır): " + ", ".join(leaves)
            )
    if "orders" in tables and db is not None:
        statuses = db.order_statuses()
        if statuses:
            block += "\n\norders.status değerleri: " + ", ".join(f"'{s}'" for s in statuses)
    if "returns" in tables and db is not None:
        reasons = db.return_reasons()
        if reasons:
            block += "\n\nreturns.reason değerleri: " + ", ".join(f"'{r}'" for r in reasons)
    return block
