import os, json, sqlite3, secrets, hashlib, hmac, html, datetime
import re as _re
from pathlib import Path
from contextlib import contextmanager
from urllib.parse import urlencode
from fastapi import FastAPI, Request, Form, UploadFile, File, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse, FileResponse
from starlette.middleware.sessions import SessionMiddleware
from starlette.responses import Response as _Response

# INVENTORY CONTROL v1.0.0  (aplikasi mandiri, terpisah dari ZLINK / HA-Inventory)
# Peran   : admin (owner), tim (tim internal), borrower (warga)
# Barang  : dua inventory (nama bisa diganti), dengan jumlah (qty)
# Kode    : otomatis  <KODE-INVENTORY>-<KATEGORI>-<URUT>, contoh ZL-MSN-001
# Tampilan: layar penuh, otomatis menyesuaikan HP, 3 mode (Besar / Kecil / Daftar),
#           header + toolbar tetap di atas saat scroll

DATA = Path(os.getenv('DATA_DIR', '/data'))
DATA.mkdir(parents=True, exist_ok=True)
(DATA / 'photos').mkdir(exist_ok=True)
KEY = DATA / 'session.key'
if not KEY.exists():
    KEY.write_text(secrets.token_hex(32))
    KEY.chmod(0o600)


def _setting(key, default):
    """Nilai pengaturan: variabel lingkungan > /data/options.json (Home Assistant) > bawaan."""
    v = os.getenv(key.upper())
    if v is None:
        try:
            v = json.loads((DATA / 'options.json').read_text(encoding='utf-8')).get(key)
        except (OSError, ValueError, AttributeError):
            v = None
    v = str(v).strip() if v is not None else ''
    return v or default


def _code(v, default):
    c = _re.sub(r'[^A-Z0-9]', '', v.upper())[:4]
    return c or default


GROUP_A_NAME = _setting('group_a_name', 'ZLINK')[:30]
GROUP_B_NAME = _setting('group_b_name', 'Gang')[:30]
CODE_A = _code(_setting('group_a_code', 'ZL'), 'ZL')
CODE_B = _code(_setting('group_b_code', 'GG'), 'GG')
if CODE_B == CODE_A:
    CODE_B = CODE_B[:3] + '2'

ROLES = {'admin': 'Admin', 'tim': 'Tim Internal', 'borrower': 'Warga'}
OWNERS = {'pribadi': 'Inventory ' + GROUP_A_NAME, 'gang': 'Inventory ' + GROUP_B_NAME}
CODE_PREFIX = {'pribadi': CODE_A, 'gang': CODE_B}
VIEWS = {'besar': 'Besar', 'kecil': 'Kecil', 'daftar': 'Daftar'}
STATUS = {
    'pending': 'Menunggu persetujuan',
    'approved': 'Dipinjam',
    'return_requested': 'Menunggu konfirmasi kembali',
    'returned': 'Sudah kembali',
    'rejected': 'Ditolak',
    'cancelled': 'Dibatalkan',
}
ACTIVE = ('pending', 'approved', 'return_requested')
ACTIVE_SQL = "('pending','approved','return_requested')"

# Urutan = prioritas. Yang lebih spesifik harus di atas
# (misalnya "mata bor" harus dibaca sebelum "bor").
CATEGORIES = [
    ('PNY', 'Toolbox & Penyimpanan', ['toolbox', 'tool box', 'kotak perkakas', 'kotak alat']),
    ('MTB', 'Mata Bor & Aksesori Mesin', ['mata', 'bit', 'chuck', 'kepala bor']),
    ('TGA', 'Tangga & Akses Ketinggian', ['tangga', 'scaffolding', 'scaffold', 'steger', 'perancah']),
    ('UKR', 'Alat Ukur & Uji', ['tespen', 'tes pen', 'test pen', 'testpen', 'multimeter', 'avometer', 'meteran',
                                'waterpass', 'penggaris', 'jangka sorong', 'clamp meter', 'megger', 'termometer',
                                'thermometer', 'laser distance', 'tang ampere', 'tang amper', 'alat ukur']),
    ('MSN', 'Mesin & Alat Listrik', ['hammer drill', 'drill', 'bor', 'gerinda', 'grinder', 'jigsaw', 'circular saw',
                                     'mesin', 'impact', 'cordless', 'heat gun', 'solder', 'kompresor', 'genset',
                                     'router', 'planer', 'obeng listrik', 'obeng elektrik', 'obeng baterai']),
    ('APD', 'Perlengkapan Keselamatan', ['helm', 'sarung tangan', 'kacamata', 'masker', 'safety', 'apd', 'harness',
                                         'rompi', 'sepatu']),
    ('KBL', 'Kabel & Perlengkapan Listrik', ['kabel', 'roll', 'stop kontak', 'terminal', 'colokan', 'lampu', 'senter',
                                             'headlamp', 'baterai', 'charger', 'extension']),
    ('TGN', 'Peralatan Tangan', ['obeng', 'tang', 'kunci', 'palu', 'martil', 'gergaji', 'cutter', 'kikir', 'pahat',
                                 'tatah', 'ragum', 'linggis', 'catut', 'sekop', 'cangkul', 'gunting', 'kapak',
                                 'parang', 'golok']),
    ('TKR', 'Tikar, Karpet & Alas', ['tikar', 'karpet', 'terpal', 'alas', 'sajadah', 'lesehan', 'kasur', 'matras']),
    ('MKN', 'Piring, Gelas & Peralatan Makan', ['piring', 'gelas', 'sendok', 'garpu', 'mangkok', 'cangkir', 'nampan',
                                                'baki', 'toples', 'sloki', 'cawan', 'mug']),
    ('DPR', 'Dapur & Memasak', ['panci', 'wajan', 'kompor', 'dandang', 'centong', 'spatula', 'pisau', 'talenan',
                                'rice cooker', 'magic com', 'termos', 'baskom', 'ketel', 'teko', 'serok', 'saringan',
                                'parutan', 'dispenser', 'galon', 'tabung gas', 'regulator', 'blender', 'oven',
                                'kukusan', 'langseng']),
    ('ACR', 'Perlengkapan Acara', ['tenda', 'terop', 'kursi', 'meja', 'speaker', 'pengeras suara', 'toa', 'mic',
                                   'mikrofon', 'sound system', 'amplifier', 'proyektor']),
]
FALLBACK_CAT = 'LNN'
CAT_LABELS = {k: v for k, v, _ in CATEGORIES}
CAT_LABELS[FALLBACK_CAT] = 'Lainnya'
_CAT_RULES = [(k, _re.compile(r'(?<![a-z0-9])(?:' + '|'.join(_re.escape(w) for w in words) + r')(?![a-z0-9])'))
              for k, _, words in CATEGORIES]


def _norm(text):
    return ' '.join(_re.sub(r'[^a-z0-9]+', ' ', (text or '').lower()).split())


def detect_category(name, spec=''):
    """Tebak kategori dari nama. Jika nama tidak cocok, coba spesifikasi. Jika tetap tidak, 'LNN'."""
    for text in (_norm(name), _norm(spec)):
        if not text:
            continue
        for key, rx in _CAT_RULES:
            if rx.search(text):
                return key
    return FALLBACK_CAT


app = FastAPI(title='Inventory Control', docs_url=None, redoc_url=None)
# Nama cookie khusus supaya tidak bentrok dengan aplikasi lain (misalnya ZLINK Inventory)
# yang berjalan di alamat/domain yang sama.
app.add_middleware(SessionMiddleware, secret_key=KEY.read_text().strip(), session_cookie='invctl_session',
                   same_site='lax', https_only=os.getenv('COOKIE_SECURE', 'false').lower() == 'true')


@contextmanager
def db():
    conn = sqlite3.connect(DATA / 'inventory.db', timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute('PRAGMA foreign_keys=ON')
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


with db() as c:
    c.executescript('''
    CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, username TEXT UNIQUE NOT NULL, password TEXT NOT NULL, role TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS items(id INTEGER PRIMARY KEY, code TEXT UNIQUE NOT NULL, name TEXT NOT NULL, brand TEXT, spec TEXT, location TEXT, photo TEXT, owner_type TEXT NOT NULL DEFAULT 'pribadi', qty INTEGER NOT NULL DEFAULT 1, category TEXT, buy_date TEXT, price INTEGER);
    CREATE TABLE IF NOT EXISTS loans(id INTEGER PRIMARY KEY, item_id INTEGER NOT NULL REFERENCES items(id), user_id INTEGER NOT NULL REFERENCES users(id), start TEXT, due TEXT, location TEXT, status TEXT, returned TEXT, borrower TEXT, qty INTEGER NOT NULL DEFAULT 1, note TEXT, lost INTEGER NOT NULL DEFAULT 0);
    DROP INDEX IF EXISTS active_loan;
    ''')
    # migrasi aman untuk database versi lama (hanya menambah kolom, tidak menghapus data)
    have = {row[1] for row in c.execute('PRAGMA table_info(items)')}
    for col, ddl in (('owner_type', "TEXT NOT NULL DEFAULT 'pribadi'"), ('qty', 'INTEGER NOT NULL DEFAULT 1'),
                     ('category', 'TEXT'), ('buy_date', 'TEXT'), ('price', 'INTEGER')):
        if col not in have:
            c.execute('ALTER TABLE items ADD COLUMN ' + col + ' ' + ddl)
    have = {row[1] for row in c.execute('PRAGMA table_info(loans)')}
    for col, ddl in (('borrower', 'TEXT'), ('qty', 'INTEGER NOT NULL DEFAULT 1'), ('note', 'TEXT'), ('lost', 'INTEGER NOT NULL DEFAULT 0')):
        if col not in have:
            c.execute('ALTER TABLE loans ADD COLUMN ' + col + ' ' + ddl)
    # barang lama: isi kategori otomatis. Kode lama TIDAK diubah.
    for row in c.execute("SELECT id,name,spec FROM items WHERE category IS NULL OR category=''").fetchall():
        c.execute('UPDATE items SET category=? WHERE id=?', (detect_category(row['name'], row['spec']), row['id']))


# ---------------------------------------------------------------- util
def esc(v):
    return html.escape(str(v if v is not None else ''), quote=True)


def go(url='/'):
    return RedirectResponse(url, status_code=303)


def hash_password(p):
    salt = secrets.token_bytes(16)
    return salt.hex() + ':' + hashlib.pbkdf2_hmac('sha256', p.encode(), salt, 300000).hex()


def verify_password(p, saved):
    try:
        salt, digest = saved.split(':')
        test = hashlib.pbkdf2_hmac('sha256', p.encode(), bytes.fromhex(salt), 300000)
        return hmac.compare_digest(test.hex(), digest)
    except (ValueError, TypeError):
        return False


def current_user(r):
    uid = r.session.get('uid')
    if not uid:
        return None
    with db() as c:
        return c.execute('SELECT * FROM users WHERE id=?', (uid,)).fetchone()


def is_staff(u):
    return bool(u) and u['role'] in ('admin', 'tim')


def require(r, admin=False, staff=False):
    u = current_user(r)
    if not u:
        raise HTTPException(401, 'Login diperlukan')
    if admin and u['role'] != 'admin':
        raise HTTPException(403, 'Khusus admin')
    if staff and not is_staff(u):
        raise HTTPException(403, 'Khusus admin atau tim internal')
    return u


def csrf(r):
    return r.session.setdefault('csrf', secrets.token_urlsafe(24))


def check_csrf(r, value):
    if not value or not hmac.compare_digest(str(value), str(r.session.get('csrf', ''))):
        raise HTTPException(403, 'Token formulir tidak valid')


def parse_int(v, lo, hi, label):
    try:
        n = int(str(v).strip())
    except ValueError:
        raise HTTPException(400, label + ' tidak valid')
    if n < lo or n > hi:
        raise HTTPException(400, label + ' harus antara ' + str(lo) + ' dan ' + str(hi))
    return n


def parse_dates(start, due):
    try:
        a = datetime.date.fromisoformat(start)
        b = datetime.date.fromisoformat(due)
    except ValueError:
        raise HTTPException(400, 'Tanggal tidak valid')
    if b < a:
        raise HTTPException(400, 'Target kembali tidak boleh sebelum tanggal pinjam')
    return a.isoformat(), b.isoformat()


def parse_buy_date(v):
    """Tanggal beli: opsional. Kosong = tidak diketahui."""
    v = (v or '').strip()
    if not v:
        return None
    try:
        d = datetime.date.fromisoformat(v)
    except ValueError:
        raise HTTPException(400, 'Tanggal pembelian tidak valid')
    if d > datetime.date.today():
        raise HTTPException(400, 'Tanggal pembelian tidak boleh di masa depan')
    if d.year < 1950:
        raise HTTPException(400, 'Tanggal pembelian tidak valid')
    return d.isoformat()


def parse_price(v):
    """Harga: opsional. Menerima 1500000, 1.500.000, Rp 1.500.000, 1.500.000,00."""
    s = (v or '').strip()
    if not s:
        return None
    s = _re.sub(r'^[Rr][Pp]\.?\s*', '', s)
    s = _re.sub(r'[,.]\d{1,2}$', '', s)
    s = _re.sub(r'[\s.,]', '', s)
    if not s.isdigit():
        raise HTTPException(400, 'Harga hanya boleh berisi angka')
    n = int(s)
    if n > 10000000000:
        raise HTTPException(400, 'Harga terlalu besar')
    return n


def rupiah(n):
    return 'Rp ' + format(int(n), ',').replace(',', '.')


def clean(v, limit=120):
    return (v or '').strip()[:limit]


def next_code(c, owner_type, cat):
    """Kode berikutnya: ZL-MSN-001. Dipanggil di dalam transaksi BEGIN IMMEDIATE."""
    prefix = CODE_PREFIX[owner_type] + '-' + cat + '-'
    rx = _re.compile(_re.escape(prefix) + r'(\d+)')
    top = 0
    for row in c.execute('SELECT code FROM items WHERE code LIKE ?', (prefix + '%',)):
        m = rx.fullmatch(row['code'])
        if m:
            top = max(top, int(m.group(1)))
    return prefix + '%03d' % (top + 1)


def insert_item(c, name, brand, location, spec, owner_type, qty, cat, buy_date, price):
    c.execute('BEGIN IMMEDIATE')
    code = next_code(c, owner_type, cat)
    iid = c.execute('INSERT INTO items(code,name,brand,location,spec,owner_type,qty,category,buy_date,price) '
                    'VALUES(?,?,?,?,?,?,?,?,?,?)',
                    (code, name, brand, location, spec, owner_type, qty, cat, buy_date, price)).lastrowid
    return iid, code


# ---------------------------------------------------------------- html
def field(name, label, value='', kind='text', required=True):
    req = ' required' if required else ''
    return ('<label>' + esc(label) + '<input name="' + esc(name) + '" type="' + esc(kind)
            + '" value="' + esc(value) + '"' + req + '></label>')


def num_field(name, label, value, lo, hi):
    return ('<label>' + esc(label) + '<input name="' + esc(name) + '" type="number" min="' + str(lo)
            + '" max="' + str(hi) + '" value="' + esc(value) + '" required></label>')


def select_field(name, label, options, selected):
    opts = ''
    for k, v in options.items():
        sel = ' selected' if k == selected else ''
        opts += '<option value="' + esc(k) + '"' + sel + '>' + esc(v) + '</option>'
    return '<label>' + esc(label) + '<select name="' + esc(name) + '">' + opts + '</select></label>'


def form(r, path, fields, button='Simpan', upload=False):
    enctype = ' enctype="multipart/form-data"' if upload else ''
    return ('<form method="post" action="' + esc(path) + '"' + enctype + '>'
            '<input type="hidden" name="csrf" value="' + esc(csrf(r)) + '">'
            + fields + '<button type="submit">' + esc(button) + '</button></form>')


CSS = '''
*{box-sizing:border-box}
html{-webkit-text-size-adjust:100%}
body{font:15px/1.45 system-ui,-apple-system,"Segoe UI",Roboto,Arial,sans-serif;background:#f1f5f9;color:#17304c;margin:0}
a{color:#17659d}
img{max-width:100%}
h1{font-size:22px;margin:4px 0 14px}
h2{margin:0 0 8px}
h3{margin:16px 0 8px}

.stick{position:sticky;top:0;z-index:50;box-shadow:0 2px 8px #0003}
header{background:#153e69;color:#fff;padding:8px 16px;display:flex;flex-wrap:wrap;align-items:center;gap:4px 14px}
header .brand{margin:0;font-size:18px;letter-spacing:.5px;white-space:nowrap}
header nav{display:flex;align-items:center;gap:2px}
header nav a{color:#fff;text-decoration:none;font-weight:600;padding:7px 11px;border-radius:8px}
header nav a:hover{background:#ffffff26}
header nav a.on{background:#ffffff38}
header .right{margin-left:auto;display:flex;align-items:center;gap:8px}
header .right form{margin:0}
header .right button{margin:0;padding:7px 12px;background:#456b8e}
.who{display:flex;align-items:center;gap:6px;font-weight:600}
.who .tag{background:#dbe8f5;color:#153e69}

.toolbar{background:#e8eff6;border-bottom:1px solid #cfdae6;padding:8px 16px;display:flex;flex-wrap:wrap;align-items:center;gap:8px 12px}
.toolbar h1{font-size:18px;margin:0 6px 0 0}
.toolbar form.search{display:flex;gap:6px;flex:1 1 220px;max-width:480px;margin:0}
.toolbar form.search input{margin:0;padding:8px 10px}
.toolbar .btn,.toolbar button{margin:0;padding:8px 12px}
.seg{display:inline-flex;border:1px solid #9fb3c8;border-radius:8px;overflow:hidden;background:#fff}
.seg a{padding:7px 12px;color:#17304c;text-decoration:none;font-weight:600;font-size:14px;border-right:1px solid #cfdae6;white-space:nowrap}
.seg a:last-child{border-right:0}
.seg a.on{background:#17659d;color:#fff}
.toolbar .views{margin-left:auto}
.short{display:none}

main{padding:14px 16px 40px;margin:0 auto}
main.wide{max-width:none}
main.mid{max-width:1100px}
main.narrow{max-width:760px}

.card{background:#fff;border-radius:12px;padding:16px 18px;margin:12px 0;box-shadow:0 1px 6px #0001}
input,textarea,select{display:block;width:100%;padding:10px;margin:6px 0 14px;border:1px solid #c3d0de;border-radius:7px;font:inherit;font-size:16px;background:#fff;color:inherit}
textarea{min-height:80px}
label{display:block;font-weight:600}
button,.btn{background:#17659d;color:#fff;border:0;padding:10px 14px;border-radius:8px;cursor:pointer;display:inline-block;text-decoration:none;margin:4px 0;font:inherit;font-weight:600;font-size:14px}
.btn.alt{background:#6b8097}
.tag{display:inline-block;background:#e3edf7;color:#17304c;border-radius:20px;padding:2px 10px;font-size:12px;font-weight:600}
.late{display:inline-block;background:#fde2e2;color:#a11;border-radius:20px;padding:2px 10px;font-size:12px;font-weight:700}
.muted{color:#566b82;margin:3px 0;font-size:13px}
.code{font-family:ui-monospace,Consolas,monospace;background:#eef3f8;border-radius:6px;padding:1px 7px;font-size:12px}
details{margin-top:12px}
summary{cursor:pointer;font-weight:600}

/* ---- daftar barang: 3 mode tampilan ---- */
.items{display:grid;gap:12px}
.items.besar{grid-template-columns:repeat(auto-fill,minmax(240px,1fr))}
.items.kecil{grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:10px}
.items.daftar{grid-template-columns:1fr;gap:6px}
.it{background:#fff;border-radius:12px;box-shadow:0 1px 6px #0001;overflow:hidden;display:flex;flex-direction:column;min-width:0}
.ph{display:flex;align-items:center;justify-content:center;aspect-ratio:4/3;background:#eaf0f6;font-size:64px;text-decoration:none;overflow:hidden}
.ph img{width:100%;height:100%;object-fit:contain;max-width:none}
.ic{font-weight:800;color:#8fa8c2;line-height:1}
.bd{padding:10px 12px 12px;min-width:0}
.nm{display:block;font-weight:700;color:#17304c;text-decoration:none;font-size:15px;overflow-wrap:anywhere}
.nm:hover{text-decoration:underline}
.meta{margin:4px 0}
.c2{margin:6px 0}
.c3{margin:6px 0 2px}
.stock{font-size:14px}
.stock.zero{color:#a11}
.c4 .btn{margin:6px 0 0}
.items.kecil .opt{display:none}
.items.kecil .ph{font-size:40px}
.items.kecil .bd{padding:8px 10px 10px}
.items.kecil .nm{font-size:13px;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.items.kecil .c3{margin:4px 0 0}
.items.kecil .stock{font-size:12px}
.items.daftar .it{flex-direction:row;align-items:center;border-radius:10px}
.items.daftar .ph{width:64px;min-width:64px;aspect-ratio:1/1;font-size:30px;margin:6px 0 6px 8px;border-radius:8px}
.items.daftar .bd{flex:1;display:grid;grid-template-columns:minmax(0,2fr) minmax(0,3fr) minmax(0,1.2fr) auto;gap:4px 16px;align-items:center;padding:6px 12px}
.items.daftar .c2,.items.daftar .c3{margin:0}
.items.daftar .c4 .btn{margin:0}

/* ---- halaman detail ---- */
.detail{display:grid;grid-template-columns:minmax(0,340px) minmax(0,1fr);gap:20px;align-items:start}
.dph{background:#eaf0f6;border-radius:10px;aspect-ratio:4/3;display:flex;align-items:center;justify-content:center;overflow:hidden;font-size:96px}
.dph img{width:100%;height:100%;object-fit:contain;max-width:none}

/* ---- tabel peminjaman ---- */
table{width:100%;border-collapse:collapse;background:#fff;border-radius:12px;overflow:hidden}
td,th{padding:10px;border-bottom:1px solid #e1e8ef;text-align:left;vertical-align:top}
th{background:#eaf0f6;font-size:13px;color:#445a72}
.scroll{overflow-x:auto}
td.act form{display:inline-block;margin:2px 6px 2px 0}
td.act label{font-size:13px}
td.act input{max-width:240px;padding:6px 8px;margin:3px 0 6px}

/* ---- HP / layar sempit ---- */
@media(max-width:760px){
 header{padding:6px 10px;gap:4px 8px}
 header .brand{font-size:16px}
 header.hasnav .brand{display:none}
 header nav a{padding:7px 9px;font-size:14px}
 header .right button{padding:7px 10px;font-size:13px}
 .long,.who{display:none}
 .short{display:inline}
 .toolbar{padding:6px 10px;gap:6px}
 .toolbar h1{display:none}
 .toolbar form.search{order:1;flex:1 1 100%;max-width:none}
 .toolbar .add{order:2}
 .toolbar .tabs{order:3;flex:1}
 .toolbar .views{order:4;margin-left:0;width:100%}
 .seg{display:flex}
 .seg a{flex:1;text-align:center;padding:7px 6px;font-size:13px}
 main{padding:10px 10px 40px}
 .detail{grid-template-columns:1fr}
 .items.daftar .bd{grid-template-columns:minmax(0,1fr);gap:2px;padding:6px 10px}
 .items.daftar .c2{order:3}
 .items.daftar .tags{display:none}
 .items.daftar .c4{display:none}
 table.stack thead{display:none}
 table.stack,table.stack tbody,table.stack tr,table.stack td{display:block;width:100%}
 table.stack{background:none;border-radius:0}
 table.stack tr{background:#fff;border-radius:12px;box-shadow:0 1px 6px #0001;margin:10px 0;padding:6px 0}
 table.stack td{border:0;padding:5px 14px;display:flex;gap:10px;justify-content:space-between;text-align:right}
 table.stack td::before{content:attr(data-l);font-weight:600;color:#566b82;text-align:left;flex:none}
 table.stack td.act{display:block;text-align:left}
 table.stack td.act::before{content:none}
 table.stack td.act:empty{display:none}
}
'''


def page(r, title, content, toolbar='', width='narrow'):
    u = current_user(r)
    path = r.url.path

    def link(href, label, short, on):
        return ('<a href="' + href + '"' + (' class="on"' if on else '') + '><span class="long">' + label
                + '</span><span class="short">' + short + '</span></a>')
    nav, right = '', ''
    if u:
        nav = (link('/', 'Inventaris', 'Barang', path == '/' or path.startswith('/item'))
               + link('/loans', 'Peminjaman', 'Pinjaman', path.startswith('/loans')))
        if u['role'] == 'admin':
            nav += link('/users', 'Pengguna', 'Pengguna', path.startswith('/users'))
        right = ('<span class="who"><span class="nm-user">' + esc(u['username']) + '</span><span class="tag">'
                 + esc(ROLES.get(u['role'], u['role'])) + '</span></span>' + form(r, '/logout', '', 'Keluar'))
    head = ('<header' + (' class="hasnav"' if u else '') + '><h2 class="brand">INVENTORY<span class="long"> CONTROL</span></h2><nav>' + nav
            + '</nav><div class="right">' + right + '</div></header>')
    title_html = '' if toolbar else '<h1>' + esc(title) + '</h1>'
    return HTMLResponse('<!doctype html><html lang="id"><head><meta charset="utf-8">'
                        '<meta name="viewport" content="width=device-width,initial-scale=1">'
                        '<title>' + esc(title) + ' - Inventory Control</title><style>' + CSS + '</style></head><body>'
                        '<div class="stick">' + head + toolbar + '</div>'
                        '<main class="' + width + '">' + title_html + content + '</main></body></html>')


# ---------------------------------------------------------------- login
@app.get('/setup')
def setup(r: Request):
    with db() as c:
        count = c.execute('SELECT COUNT(*) FROM users').fetchone()[0]
    if count:
        return go('/login')
    fields = field('username', 'Username admin', 'admin') + field('password', 'Password minimal 8 karakter', kind='password')
    return page(r, 'Buat Admin Pertama', '<div class="card">' + form(r, '/setup', fields, 'Buat Admin') + '</div>')


@app.post('/setup')
def setup_post(r: Request, username: str = Form(...), password: str = Form(...), csrf_value: str = Form(..., alias='csrf')):
    check_csrf(r, csrf_value)
    if len(username.strip()) < 3 or len(password) < 8:
        raise HTTPException(400, 'Username minimal 3 dan password minimal 8 karakter')
    with db() as c:
        if c.execute('SELECT COUNT(*) FROM users').fetchone()[0] != 0:
            raise HTTPException(403, 'Admin sudah dibuat')
        c.execute('INSERT INTO users(username,password,role) VALUES(?,?,?)', (username.strip(), hash_password(password), 'admin'))
    return go('/login')


@app.get('/login')
def login(r: Request):
    fields = field('username', 'Username') + field('password', 'Password', kind='password')
    return page(r, 'Login', '<div class="card">' + form(r, '/login', fields, 'Masuk') + '</div>')


@app.post('/login')
def login_post(r: Request, username: str = Form(...), password: str = Form(...), csrf_value: str = Form(..., alias='csrf')):
    check_csrf(r, csrf_value)
    with db() as c:
        u = c.execute('SELECT * FROM users WHERE username=?', (username,)).fetchone()
    if not u or not verify_password(password, u['password']):
        raise HTTPException(401, 'Username atau password salah')
    r.session.clear()
    r.session['uid'] = u['id']
    csrf(r)
    return go('/')


@app.post('/logout')
def logout(r: Request, csrf_value: str = Form(..., alias='csrf')):
    check_csrf(r, csrf_value)
    r.session.clear()
    return go('/login')


# ---------------------------------------------------------------- daftar barang
def is_late(status, due, today):
    return status in ('approved', 'return_requested') and bool(due) and due < today


def initial(name):
    """Huruf pertama nama barang, dipakai sebagai gambar pengganti jika belum ada foto (tanpa bergantung font emoji)."""
    name = (name or '').strip()
    return esc(name[0].upper() if name else '?')


def cat_tag(key):
    return '<span class="tag">' + esc(CAT_LABELS.get(key, CAT_LABELS[FALLBACK_CAT])) + '</span>'


def home_url(**kw):
    kw = dict((k, val) for k, val in kw.items() if val)
    return '/' + ('?' + urlencode(kw) if kw else '')


def item_card(i, hs, today):
    iid = str(i['id'])
    avail = i['qty'] - i['held']
    late = any(is_late(h['status'], h['due'], today) for h in hs)
    if i['photo']:
        ph = '<img loading="lazy" alt="" src="/photo/' + iid + '">'
    else:
        ph = '<span class="ic">' + initial(i['name']) + '</span>'
    hold_html = ''
    for h in hs:
        line = (esc(h['who']) + ' - ' + esc(h['location']) + ' x' + str(h['qty'])
                + ' (' + esc(STATUS.get(h['status'], h['status'])) + ', batas ' + esc(h['due']) + ')')
        if is_late(h['status'], h['due'], today):
            line += ' <span class="late">TERLAMBAT</span>'
        hold_html += '<div class="muted">&#8627; ' + line + '</div>'
    brand = '<div class="muted">Merek: ' + esc(i['brand']) + '</div>' if i['brand'] else ''
    stock = ('<b class="stock' + (' zero' if avail <= 0 else '') + '">Tersedia: ' + str(avail)
             + ' dari ' + str(i['qty']) + '</b>' + (' <span class="late">TERLAMBAT</span>' if late else ''))
    return ('<div class="it"><a class="ph" href="/item/' + iid + '" aria-label="' + esc(i['name']) + '">' + ph + '</a>'
            + '<div class="bd">'
            + '<div class="c1"><a class="nm" href="/item/' + iid + '">' + esc(i['name']) + '</a>'
            + '<div class="meta"><span class="code">' + esc(i['code']) + '</span></div></div>'
            + '<div class="c2 opt"><div class="tags"><span class="tag">' + esc(OWNERS.get(i['owner_type'], i['owner_type'])) + '</span> '
            + cat_tag(i['category']) + '</div>' + brand
            + '<div class="muted">Disimpan di: ' + esc(i['location']) + '</div>' + hold_html + '</div>'
            + '<div class="c3">' + stock + '</div>'
            + '<div class="c4 opt"><a class="btn" href="/item/' + iid + '">Detail</a></div>'
            + '</div></div>')


@app.get('/')
def home(r: Request, jenis: str = '', q: str = '', v: str = ''):
    with db() as c:
        count = c.execute('SELECT COUNT(*) FROM users').fetchone()[0]
    if not count:
        return go('/setup')
    u = current_user(r)
    if not u:
        return go('/login')
    today = datetime.date.today().isoformat()
    jenis = jenis if jenis in OWNERS else ''
    if v in VIEWS:
        r.session['v'] = v
    view = r.session.get('v', 'besar')
    if view not in VIEWS:
        view = 'besar'
    q = clean(q, 80)
    hits = [k for k, label in CAT_LABELS.items() if q.lower() in label.lower() or q.lower() == k.lower()] if q else []

    def fetch(c, with_cat):
        sql = ('SELECT i.*, COALESCE((SELECT SUM(l.qty) FROM loans l WHERE l.item_id=i.id AND l.status IN '
               + ACTIVE_SQL + '),0) AS held FROM items i WHERE 1=1')
        params = []
        if jenis:
            sql += ' AND i.owner_type=?'
            params.append(jenis)
        if q:
            cond = 'i.name LIKE ? OR i.code LIKE ? OR i.location LIKE ? OR i.brand LIKE ?'
            params += ['%' + q + '%'] * 4
            if with_cat:
                cond += ' OR i.category IN (' + ','.join('?' * len(hits)) + ')'
                params += hits
            sql += ' AND (' + cond + ')'
        return c.execute(sql + ' ORDER BY i.id DESC', params).fetchall()
    holders = {}
    with db() as c:
        rows = fetch(c, False)
        if not rows and hits:          # kategori hanya cadangan: "piring" cukup mencari nama, "dapur" mencari kategori
            rows = fetch(c, True)
        if is_staff(u):
            for h in c.execute('SELECT l.item_id,l.qty,l.status,l.due,l.location,COALESCE(l.borrower,u.username) AS who '
                               'FROM loans l JOIN users u ON u.id=l.user_id WHERE l.status IN ' + ACTIVE_SQL + ' ORDER BY l.id'):
                holders.setdefault(h['item_id'], []).append(h)

    def tab(label, key):
        on = ' class="on"' if key == jenis else ''
        return '<a href="' + esc(home_url(jenis=key, q=q)) + '"' + on + '>' + label + '</a>'

    def vtab(key):
        on = ' class="on"' if key == view else ''
        return '<a href="' + esc(home_url(v=key, jenis=jenis, q=q)) + '"' + on + '>' + esc(VIEWS[key]) + '</a>'
    toolbar = ('<div class="toolbar"><h1>Daftar Inventaris</h1>'
               + ('<a class="btn add" href="/item/new">+ Tambah<span class="long"> Barang</span></a>' if is_staff(u) else '')
               + '<div class="seg tabs">' + tab('Semua', '')
               + tab('<span class="long">Inventory </span>' + esc(GROUP_A_NAME), 'pribadi')
               + tab('<span class="long">Inventory </span>' + esc(GROUP_B_NAME), 'gang') + '</div>'
               + '<form class="search" method="get" action="/"><input type="search" name="q" placeholder="Cari nama, kode, kategori, lokasi" value="' + esc(q) + '">'
               + ('<input type="hidden" name="jenis" value="' + esc(jenis) + '">' if jenis else '')
               + '<button type="submit">Cari</button></form>'
               + '<div class="seg views">' + ''.join(vtab(k) for k in VIEWS) + '</div></div>')
    content = '<p class="muted">' + str(len(rows)) + ' barang' + (' - hasil pencarian "' + esc(q) + '"' if q else '') + '</p>'
    if rows:
        content += '<div class="items ' + view + '">' + ''.join(item_card(i, holders.get(i['id'], []), today) for i in rows) + '</div>'
    else:
        content += '<div class="card">Belum ada barang yang cocok.</div>'
    return page(r, 'Daftar Inventaris', content, toolbar=toolbar, width='wide')


def editor(r, i=None):
    u = current_user(r)
    admin = bool(u) and u['role'] == 'admin'

    def val(k, default=''):
        return i[k] if i and i[k] is not None else default
    cat_options = dict([('', 'Otomatis (disarankan)')] + list(CAT_LABELS.items()))
    note = ('<p class="muted">Kode barang: <span class="code">' + esc(i['code']) + '</span> (dibuat otomatis, tidak berubah)</p>'
            if i else '<p class="muted">Kode barang dibuat otomatis setelah disimpan.</p>')
    fields = (note + field('name', 'Nama barang', val('name'))
              + '<label>Spesifikasi / deskripsi (boleh kosong)<textarea name="spec">' + esc(val('spec')) + '</textarea></label>'
              + field('brand', 'Merek/model (boleh kosong)', val('brand'), required=False)
              + select_field('owner_type', 'Masuk ke inventory', OWNERS, val('owner_type', 'pribadi'))
              + select_field('category', 'Kategori', cat_options, val('category', ''))
              + num_field('qty', 'Jumlah', val('qty', 1), 1, 100000)
              + field('location', 'Lokasi simpan (boleh kosong)', '' if val('location') == 'Belum diisi' else val('location'), required=False))
    if admin:
        price_val = rupiah(i['price'])[3:] if i and i['price'] is not None else ''
        fields += (field('buy_date', 'Tanggal pembelian (boleh kosong)', val('buy_date'), 'date', required=False)
                   + '<label>Harga beli, Rupiah (boleh kosong)<input name="price" type="text" inputmode="numeric" '
                     'placeholder="contoh: 1.500.000" value="' + esc(price_val) + '"></label>')
    fields += '<label>Foto (maks 2 MB)<input type="file" name="photo" accept="image/jpeg,image/png,image/webp"></label>'
    action = '/item/' + str(i['id']) + '/save' if i else '/item/save'
    return page(r, 'Form Barang', '<div class="card">' + form(r, action, fields, 'Simpan', True) + '</div>')


@app.get('/item/new')
def new_item(r: Request):
    require(r, staff=True)
    return editor(r)


@app.get('/item/{item_id}/edit')
def edit_item(r: Request, item_id: int):
    require(r, staff=True)
    with db() as c:
        i = c.execute('SELECT * FROM items WHERE id=?', (item_id,)).fetchone()
    if not i:
        raise HTTPException(404)
    return editor(r, i)


async def save_item(r, csrf_value, name, brand, location, spec, photo, owner_type, qty, category, buy_date, price, iid=None):
    u = require(r, staff=True)
    check_csrf(r, csrf_value)
    is_admin = u['role'] == 'admin'
    name, brand = clean(name), clean(brand)
    location = clean(location) or 'Belum diisi'
    spec = (spec or '').strip()[:1000]
    if not name:
        raise HTTPException(400, 'Nama barang wajib diisi')
    if owner_type not in OWNERS:
        raise HTTPException(400, 'Pilihan inventory tidak valid')
    category = (category or '').strip()
    if category and category not in CAT_LABELS:
        raise HTTPException(400, 'Kategori tidak valid')
    cat = category or detect_category(name, spec)
    qty = parse_int(qty, 1, 100000, 'Jumlah')
    # tanggal & harga hanya diproses untuk admin; tim tidak bisa mengisi atau mengubahnya
    bd = parse_buy_date(buy_date) if is_admin else None
    pr = parse_price(price) if is_admin else None
    filename = None
    if photo and photo.filename:
        raw = await photo.read(2097153)
        if len(raw) > 2097152:
            raise HTTPException(413, 'Foto maksimal 2 MB')
        if raw.startswith(b'\xff\xd8\xff'):
            ext = '.jpg'
        elif raw.startswith(b'\x89PNG\r\n\x1a\n'):
            ext = '.png'
        elif raw.startswith(b'RIFF') and raw[8:12] == b'WEBP':
            ext = '.webp'
        else:
            raise HTTPException(400, 'Format foto tidak didukung')
        filename = secrets.token_hex(16) + ext
        (DATA / 'photos' / filename).write_bytes(raw)
    with db() as c:
        if iid is not None:
            if not c.execute('SELECT id FROM items WHERE id=?', (iid,)).fetchone():
                raise HTTPException(404)
            held = c.execute('SELECT COALESCE(SUM(qty),0) FROM loans WHERE item_id=? AND status IN ' + ACTIVE_SQL, (iid,)).fetchone()[0]
            if qty < held:
                raise HTTPException(409, 'Jumlah total tidak boleh di bawah jumlah yang sedang dipinjam (' + str(held) + ')')
            c.execute('UPDATE items SET name=?,brand=?,location=?,spec=?,owner_type=?,qty=?,category=? WHERE id=?',
                      (name, brand, location, spec, owner_type, qty, cat, iid))
            if is_admin:
                c.execute('UPDATE items SET buy_date=?,price=? WHERE id=?', (bd, pr, iid))
        else:
            try:
                iid, _code = insert_item(c, name, brand, location, spec, owner_type, qty, cat, bd, pr)
            except sqlite3.IntegrityError:
                raise HTTPException(409, 'Kode barang bentrok, coba simpan ulang')
        if filename:
            c.execute('UPDATE items SET photo=? WHERE id=?', (filename, iid))
    return go('/item/' + str(iid))


@app.post('/item/save')
async def create_item(r: Request, csrf_value: str = Form(..., alias='csrf'), name: str = Form(...),
                      brand: str = Form(''), location: str = Form(''), spec: str = Form(''),
                      owner_type: str = Form('pribadi'), qty: str = Form('1'), category: str = Form(''),
                      buy_date: str = Form(''), price: str = Form(''), photo: UploadFile = File(None)):
    return await save_item(r, csrf_value, name, brand, location, spec, photo, owner_type, qty, category, buy_date, price)


@app.post('/item/{item_id}/save')
async def update_item(r: Request, item_id: int, csrf_value: str = Form(..., alias='csrf'), name: str = Form(...),
                      brand: str = Form(''), location: str = Form(''), spec: str = Form(''),
                      owner_type: str = Form('pribadi'), qty: str = Form('1'), category: str = Form(''),
                      buy_date: str = Form(''), price: str = Form(''), photo: UploadFile = File(None)):
    return await save_item(r, csrf_value, name, brand, location, spec, photo, owner_type, qty, category, buy_date, price, item_id)


@app.get('/photo/{item_id}')
def photo(r: Request, item_id: int):
    require(r)
    with db() as c:
        i = c.execute('SELECT photo FROM items WHERE id=?', (item_id,)).fetchone()
    if not i or not i['photo']:
        raise HTTPException(404)
    path = DATA / 'photos' / Path(i['photo']).name
    if not path.exists():
        raise HTTPException(404)
    return FileResponse(path)


# ---------------------------------------------------------------- pinjaman
def confirm_form(r, l, label):
    fields = (num_field('lost', 'Jumlah hilang/rusak (0 jika utuh)', 0, 0, l['qty'])
              + field('note', 'Catatan kondisi (boleh kosong)', '', required=False))
    return form(r, '/loan/' + str(l['id']) + '/confirm', fields, label)


def loan_actions(r, u, l):
    own = l['user_id'] == u['id']
    can_process = is_staff(u) and (u['role'] == 'admin' or not own)
    st = l['status']
    lid = str(l['id'])
    out = ''
    if st == 'pending':
        if can_process:
            out += form(r, '/loan/' + lid + '/approve', '', 'Setujui') + form(r, '/loan/' + lid + '/reject', '', 'Tolak')
        if own:
            out += form(r, '/loan/' + lid + '/cancel', '', 'Batalkan')
    elif st == 'approved':
        if can_process:
            out += confirm_form(r, l, 'Catat kembali')
        elif own:
            out += form(r, '/loan/' + lid + '/return-request', '', 'Ajukan pengembalian')
    elif st == 'return_requested':
        if can_process:
            out += confirm_form(r, l, 'Konfirmasi kembali')
    return out


def create_loan(c, item_id, user_id, borrower, location, qty, start, due, note, status):
    c.execute('BEGIN IMMEDIATE')
    item = c.execute('SELECT * FROM items WHERE id=?', (item_id,)).fetchone()
    if not item:
        raise HTTPException(404)
    held = c.execute('SELECT COALESCE(SUM(qty),0) FROM loans WHERE item_id=? AND status IN ' + ACTIVE_SQL, (item_id,)).fetchone()[0]
    avail = item['qty'] - held
    if qty > avail:
        raise HTTPException(409, 'Stok tersedia hanya ' + str(avail))
    c.execute('INSERT INTO loans(item_id,user_id,borrower,location,qty,start,due,note,status,returned,lost) VALUES(?,?,?,?,?,?,?,?,?,?,0)',
              (item_id, user_id, borrower, location, qty, start, due, note, status, ''))


@app.get('/item/{item_id}')
def detail(r: Request, item_id: int):
    u = require(r)
    today = datetime.date.today().isoformat()
    with db() as c:
        i = c.execute('SELECT * FROM items WHERE id=?', (item_id,)).fetchone()
        rows = c.execute('SELECT l.*,COALESCE(l.borrower,u.username) AS who FROM loans l JOIN users u ON u.id=l.user_id '
                         'WHERE l.item_id=? ORDER BY l.id DESC', (item_id,)).fetchall()
    if not i:
        raise HTTPException(404)
    held = sum(l['qty'] for l in rows if l['status'] in ACTIVE)
    avail = i['qty'] - held
    if i['photo']:
        dph = '<img alt="' + esc(i['name']) + '" src="/photo/' + str(item_id) + '">'
    else:
        dph = '<span class="ic">' + initial(i['name']) + '</span>'
    info = ('<h2>' + esc(i['name']) + '</h2>'
            + '<p><span class="code">' + esc(i['code']) + '</span> <span class="tag">'
            + esc(OWNERS.get(i['owner_type'], i['owner_type'])) + '</span> ' + cat_tag(i['category']) + '</p>'
            + ('<p>Merek: ' + esc(i['brand']) + '</p>' if i['brand'] else '')
            + ('<p>Spesifikasi: ' + esc(i['spec']) + '</p>' if i['spec'] else '')
            + '<p>Disimpan di: ' + esc(i['location']) + '</p>'
            + '<p><b>Tersedia: ' + str(avail) + ' dari ' + str(i['qty']) + '</b></p>')
    if u['role'] == 'admin':
        info += ('<p class="muted">Tanggal beli: ' + (esc(i['buy_date']) if i['buy_date'] else 'belum diisi')
                 + ' | Harga beli: ' + (rupiah(i['price']) if i['price'] is not None else 'belum diisi') + '</p>')
    if is_staff(u):
        info += '<a class="btn" href="/item/' + str(item_id) + '/edit">Edit barang</a> '
    info += '<a class="btn alt" href="/">Kembali ke daftar</a>'
    if avail > 0:
        td = datetime.date.today().isoformat()
        req_fields = (num_field('qty', 'Jumlah dipinjam', 1, 1, avail)
                      + field('location', 'Rumah / lokasi penggunaan (contoh: A12)')
                      + field('start', 'Tanggal pinjam', td, 'date') + field('due', 'Target kembali', td, 'date')
                      + field('note', 'Keperluan (boleh kosong)', '', required=False))
        info += '<details open><summary>Ajukan peminjaman</summary>' + form(r, '/item/' + str(item_id) + '/request', req_fields, 'Ajukan pinjam') + '</details>'
        if u['role'] == 'admin':
            rec_fields = (field('borrower', 'Nama peminjam') + num_field('qty', 'Jumlah dipinjam', 1, 1, avail)
                          + field('location', 'Rumah / lokasi barang saat ini')
                          + field('start', 'Tanggal pinjam', td, 'date') + field('due', 'Target kembali', td, 'date')
                          + field('note', 'Catatan (boleh kosong)', '', required=False))
            info += ('<details><summary>Catat pinjaman langsung (admin)</summary>'
                     + form(r, '/item/' + str(item_id) + '/record', rec_fields, 'Catat sebagai sedang dipinjam') + '</details>')
    else:
        info += '<p class="muted">Semua stok sedang dipinjam.</p>'
    content = '<div class="card"><div class="detail"><div class="dph">' + dph + '</div><div class="info">' + info + '</div></div></div>'
    visible = rows if is_staff(u) else [l for l in rows if l['user_id'] == u['id']]
    content += '<h3>' + ('Riwayat dan posisi barang' if is_staff(u) else 'Pinjaman Anda untuk barang ini') + '</h3>'
    if not visible:
        content += '<div class="card muted">Belum ada riwayat.</div>'
    for l in visible:
        line = (esc(l['who']) + ' - ' + esc(l['location']) + ' x' + str(l['qty']) + ' | ' + esc(l['start']) + ' &rarr; ' + esc(l['due'])
                + ' | ' + esc(STATUS.get(l['status'], l['status'])))
        if is_late(l['status'], l['due'], today):
            line += ' <span class="late">TERLAMBAT</span>'
        if l['returned']:
            line += ' | kembali ' + esc(l['returned'])
        if l['lost']:
            line += ' | hilang/rusak ' + str(l['lost'])
        if l['note']:
            line += '<br><span class="muted">' + esc(l['note']) + '</span>'
        content += '<div class="card">' + line + loan_actions(r, u, l) + '</div>'
    return page(r, 'Detail Barang', content, width='mid')


@app.post('/item/{item_id}/request')
def request_loan(r: Request, item_id: int, start: str = Form(...), due: str = Form(...), location: str = Form(...),
                 qty: str = Form('1'), note: str = Form(''), csrf_value: str = Form(..., alias='csrf')):
    u = require(r)
    check_csrf(r, csrf_value)
    start, due = parse_dates(start, due)
    qty = parse_int(qty, 1, 100000, 'Jumlah')
    location = clean(location)
    if not location:
        raise HTTPException(400, 'Rumah / lokasi wajib diisi')
    with db() as c:
        create_loan(c, item_id, u['id'], u['username'], location, qty, start, due, clean(note, 300), 'pending')
    return go('/item/' + str(item_id))


@app.post('/item/{item_id}/record')
def record_loan(r: Request, item_id: int, borrower: str = Form(...), start: str = Form(...), due: str = Form(...),
                location: str = Form(...), qty: str = Form('1'), note: str = Form(''), csrf_value: str = Form(..., alias='csrf')):
    u = require(r, admin=True)
    check_csrf(r, csrf_value)
    start, due = parse_dates(start, due)
    qty = parse_int(qty, 1, 100000, 'Jumlah')
    borrower, location = clean(borrower), clean(location)
    if not borrower or not location:
        raise HTTPException(400, 'Nama peminjam dan lokasi wajib diisi')
    with db() as c:
        create_loan(c, item_id, u['id'], borrower, location, qty, start, due, clean(note, 300), 'approved')
    return go('/item/' + str(item_id))


@app.get('/loans')
def loans(r: Request):
    u = require(r)
    today = datetime.date.today().isoformat()
    sql = ('SELECT l.*,i.name,i.code,COALESCE(l.borrower,u.username) AS who FROM loans l '
           'JOIN items i ON i.id=l.item_id JOIN users u ON u.id=l.user_id ')
    params = ()
    if not is_staff(u):
        sql += 'WHERE l.user_id=? '
        params = (u['id'],)
    sql += 'ORDER BY l.id DESC'
    with db() as c:
        rows = c.execute(sql, params).fetchall()
    active = [l for l in rows if l['status'] in ACTIVE]
    active.sort(key=lambda l: (not is_late(l['status'], l['due'], today), l['due'] or ''))
    history = [l for l in rows if l['status'] not in ACTIVE]

    def table(items):
        out = ('<div class="scroll"><table class="stack"><thead><tr><th>Barang</th><th>Peminjam</th><th>Lokasi</th><th>Jml</th>'
               '<th>Mulai</th><th>Target</th><th>Status</th><th>Aksi</th></tr></thead><tbody>')
        for l in items:
            st = esc(STATUS.get(l['status'], l['status']))
            if is_late(l['status'], l['due'], today):
                st += ' <span class="late">TERLAMBAT</span>'
            if l['lost']:
                st += ' (hilang/rusak ' + str(l['lost']) + ')'
            out += ('<tr><td data-l="Barang"><span><a href="/item/' + str(l['item_id']) + '">' + esc(l['name']) + '</a><br><span class="muted">'
                    + esc(l['code']) + '</span></span></td>'
                    + '<td data-l="Peminjam">' + esc(l['who']) + '</td>'
                    + '<td data-l="Lokasi">' + esc(l['location']) + '</td>'
                    + '<td data-l="Jumlah">' + str(l['qty']) + '</td>'
                    + '<td data-l="Mulai">' + esc(l['start']) + '</td>'
                    + '<td data-l="Target">' + esc(l['due']) + '</td>'
                    + '<td data-l="Status"><span>' + st + '</span></td>'
                    + '<td class="act">' + loan_actions(r, u, l) + '</td></tr>')
        return out + '</tbody></table></div>'
    content = '<h3>Sedang dipinjam / menunggu</h3>' + (table(active) if active else '<div class="card muted">Tidak ada.</div>')
    content += '<h3>Riwayat selesai</h3>' + (table(history) if history else '<div class="card muted">Belum ada.</div>')
    return page(r, 'Peminjaman', content, width='wide')


@app.post('/loan/{loan_id}/{action}')
def loan_action(r: Request, loan_id: int, action: str, csrf_value: str = Form(..., alias='csrf'),
                lost: str = Form('0'), note: str = Form('')):
    u = require(r)
    check_csrf(r, csrf_value)
    with db() as c:
        c.execute('BEGIN IMMEDIATE')
        l = c.execute('SELECT * FROM loans WHERE id=?', (loan_id,)).fetchone()
        if not l:
            raise HTTPException(404)
        own = l['user_id'] == u['id']
        can_process = is_staff(u) and (u['role'] == 'admin' or not own)
        st = l['status']
        n_lost = 0
        if action == 'cancel' and st == 'pending' and own:
            new = 'cancelled'
        elif action == 'return-request' and st == 'approved' and (own or is_staff(u)):
            new = 'return_requested'
        elif can_process and action in ('approve', 'reject') and st == 'pending':
            new = 'approved' if action == 'approve' else 'rejected'
        elif can_process and action == 'confirm' and st in ('approved', 'return_requested'):
            n_lost = parse_int(lost, 0, l['qty'], 'Jumlah hilang/rusak')
            new = 'returned'
        else:
            raise HTTPException(403, 'Aksi tidak diizinkan')
        if new == 'returned':
            extra = clean(note, 200)
            merged = (l['note'] + ' | ' if l['note'] else '') + 'Kembali: ' + extra if extra else l['note']
            c.execute('UPDATE loans SET status=?,returned=?,lost=?,note=? WHERE id=?',
                      (new, datetime.date.today().isoformat(), n_lost, merged, loan_id))
            if n_lost:
                c.execute('UPDATE items SET qty=qty-? WHERE id=?', (n_lost, l['item_id']))
        else:
            c.execute('UPDATE loans SET status=? WHERE id=?', (new, loan_id))
    return go('/loans')


# ---------------------------------------------------------------- pengguna
@app.get('/users')
def users(r: Request):
    me = require(r, admin=True)
    with db() as c:
        rows = c.execute('SELECT id,username,role FROM users ORDER BY id').fetchall()
    fields = (field('username', 'Username baru') + field('password', 'Password minimal 8 karakter', kind='password')
              + select_field('role', 'Hak akses', ROLES, 'borrower'))
    content = '<div class="card"><h3>Tambah pengguna</h3>' + form(r, '/users', fields, 'Tambah pengguna') + '</div><h3>Daftar pengguna</h3>'
    for x in rows:
        tag = '<span class="tag">' + esc(ROLES.get(x['role'], x['role'])) + '</span>'
        if x['id'] == me['id']:
            content += '<div class="card">' + esc(x['username']) + ' ' + tag + ' (akun Anda)</div>'
        else:
            content += ('<div class="card">' + esc(x['username']) + ' ' + tag
                        + form(r, '/users/' + str(x['id']) + '/role', select_field('role', 'Hak akses', ROLES, x['role']), 'Ubah hak akses') + '</div>')
    return page(r, 'Pengguna', content)


@app.post('/users')
def add_user(r: Request, username: str = Form(...), password: str = Form(...), role: str = Form(...), csrf_value: str = Form(..., alias='csrf')):
    require(r, admin=True)
    check_csrf(r, csrf_value)
    if len(username.strip()) < 3 or len(password) < 8 or role not in ROLES:
        raise HTTPException(400, 'Data pengguna tidak valid')
    with db() as c:
        try:
            c.execute('INSERT INTO users(username,password,role) VALUES(?,?,?)', (username.strip(), hash_password(password), role))
        except sqlite3.IntegrityError:
            raise HTTPException(409, 'Username sudah digunakan')
    return go('/users')


@app.post('/users/{user_id}/role')
def change_role(r: Request, user_id: int, role: str = Form(...), csrf_value: str = Form(..., alias='csrf')):
    me = require(r, admin=True)
    check_csrf(r, csrf_value)
    if role not in ROLES:
        raise HTTPException(400, 'Hak akses tidak valid')
    if user_id == me['id']:
        raise HTTPException(400, 'Hak akses akun sendiri tidak bisa diubah')
    with db() as c:
        if not c.execute('SELECT id FROM users WHERE id=?', (user_id,)).fetchone():
            raise HTTPException(404)
        c.execute('UPDATE users SET role=? WHERE id=?', (role, user_id))
    return go('/users')


# ===== Home Assistant Ingress compatibility (dipakai hanya jika dijalankan sebagai add-on HA) =====
_INGRESS_RE = _re.compile(r"/api/hassio_ingress/[A-Za-z0-9_-]+")
_ATTR_RE = _re.compile(r'(href|src|action)="/(?!/)')


@app.middleware("http")
async def ingress_path_fix(request, call_next):
    response = await call_next(request)

    # HA 2026.12+ mengirim X-Forwarded-Prefix; X-Ingress-Path (lama) cukup sebagai cadangan.
    prefix = (request.headers.get("x-forwarded-prefix") or request.headers.get("x-ingress-path") or "").rstrip("/")
    if not _INGRESS_RE.fullmatch(prefix):
        return response

    headers = dict(response.headers)
    raw_cookies = response.headers.getlist("set-cookie")

    loc = headers.get("location", "")
    if loc.startswith("/") and not loc.startswith("//"):
        headers["location"] = prefix + loc

    if "text/html" in headers.get("content-type", ""):
        body = b""
        async for chunk in response.body_iterator:
            body += chunk
        text = body.decode("utf-8")
        text = _ATTR_RE.sub(lambda m: m.group(1) + '="' + prefix + '/', text)
        body = text.encode("utf-8")
        for k in ("content-length", "set-cookie"):
            headers.pop(k, None)
        new = _Response(content=body, status_code=response.status_code,
                        headers=headers, media_type=None)
        for ck in raw_cookies:
            new.headers.append("set-cookie", ck)
        return new

    if "location" in headers:
        response.headers["location"] = headers["location"]
    return response
# ===== END INGRESS =====
