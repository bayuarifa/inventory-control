import os, sys, time, sqlite3, secrets, hashlib, hmac, html, datetime
import re as _re
from pathlib import Path
from contextlib import contextmanager
from typing import List
from urllib.parse import urlencode, urlsplit
from fastapi import FastAPI, Request, Form, UploadFile, File, HTTPException
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException
from fastapi.responses import HTMLResponse, RedirectResponse, FileResponse
from starlette.middleware.sessions import SessionMiddleware
from starlette.responses import Response as _Response
# INVENTORY CONTROL v1.5.0  (aplikasi inventaris dan peminjaman barang)
# v1.5.0   : login/daftar otomatis lewat akun Home Assistant (ingress), tombol mata untuk melihat password,
#            dan syarat password yang tampil langsung di bawah kolom.
# Peran    : admin (owner), tim (tim internal), borrower (warga)
# Inventory: jumlahnya bebas, diatur di menu Pengaturan (nama + kode), tidak perlu restart
# Kategori : bawaan + kategori sendiri (ketik langsung di form barang atau atur di Pengaturan)
# Varian   : satu barang bisa punya banyak varian. Satu baris: foto, nama, jumlah, harga beli per unit, tanggal beli.
#            Masing-masing punya stok sendiri. Foto barang + foto varian tampil sebagai galeri geser di halaman detail.
# Kode     : otomatis  <KODE-INVENTORY>-<KATEGORI>-<URUT>, contoh ZL-MSN-001
# Tanggal  : tampil dan diketik dd/mm/yyyy (database tetap menyimpan format ISO)
# Tampilan : layar penuh, otomatis menyesuaikan HP, 3 mode (Besar / Kecil / Daftar)
APP_VERSION = '1.5.0'
DEFAULT_APP_NAME = 'Inventory Control'
DATA = Path(os.getenv('DATA_DIR', '/data'))
DATA.mkdir(parents=True, exist_ok=True)
(DATA / 'photos').mkdir(exist_ok=True)
KEY = DATA / 'session.key'
if not KEY.exists():
    KEY.write_text(secrets.token_hex(32))
    KEY.chmod(0o600)
ITEM_PHOTO_MAX = 2 * 1024 * 1024
LOAN_PHOTO_MAX = 8 * 1024 * 1024
MAX_VARIANTS = 50
VARIANT_PHOTOS_TOTAL_MAX = 20 * 1024 * 1024     # batas total foto varian dalam satu kali simpan
VTOKEN_RE = _re.compile(r'[A-Za-z0-9_]{1,24}')
ROLES = {'admin': 'Admin', 'tim': 'Tim Internal', 'borrower': 'Warga'}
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
# Kategori bawaan. Urutan = prioritas pembacaan (yang lebih spesifik di atas,
# misalnya "mata bor" harus dibaca sebelum "bor"). Bisa diubah di menu Pengaturan.
BUILTIN_CATEGORIES = [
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
app = FastAPI(title='Inventory Control', docs_url=None, redoc_url=None)
# Nama cookie login diturunkan dari kunci unik tiap pemasangan, jadi dua pemasangan (atau aplikasi lain)
# di alamat yang sama tidak saling mengeluarkan pengguna dari login.
_SECRET = KEY.read_text().strip()
COOKIE_NAME = 'ic_' + hashlib.sha256(_SECRET.encode()).hexdigest()[:8]
app.add_middleware(SessionMiddleware, secret_key=_SECRET, session_cookie=COOKIE_NAME,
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
def begin(c):
    """Mulai transaksi tulis. Dipanggil sekali di awal blok, sebelum perintah tulis apa pun."""
    c.execute('BEGIN IMMEDIATE')
# ---------------------------------------------------------------- kategori
def _norm(text):
    return ' '.join(_re.sub(r'[^a-z0-9]+', ' ', (text or '').lower()).split())
def load_rules(c):
    rules = []
    for row in c.execute('SELECT code, keywords FROM inv_categories ORDER BY pos, code').fetchall():
        words = [_norm(w) for w in (row['keywords'] or '').split(',')]
        words = [w for w in words if w]
        if words:
            rules.append((row['code'], _re.compile(r'(?<![a-z0-9])(?:' + '|'.join(_re.escape(w) for w in words) + r')(?![a-z0-9])')))
    return rules
def detect_category(c, name, spec='', rules=None):
    """Tebak kategori dari nama. Jika tidak cocok, coba spesifikasi. Jika tetap tidak, 'LNN' (Lainnya)."""
    if rules is None:
        rules = load_rules(c)
    for text in (_norm(name), _norm(spec)):
        if not text:
            continue
        for code, rx in rules:
            if rx.search(text):
                return code
    return FALLBACK_CAT
def cat_labels(c):
    rows = c.execute("SELECT code, name FROM inv_categories ORDER BY CASE code WHEN 'LNN' THEN 1 ELSE 0 END, name COLLATE NOCASE").fetchall()
    return dict((r['code'], r['name']) for r in rows)
def make_cat_code(c, name):
    taken = set(r[0] for r in c.execute('SELECT code FROM inv_categories'))
    base = _re.sub(r'[^A-Z0-9]', '', (name or '').upper()) or 'KAT'
    base = (base + 'XXX')[:12]
    cands = [base[:3]] + [base[:2] + ch for ch in base[3:]] + [base[:2] + str(d) for d in range(1, 10)] + ['K%02d' % d for d in range(10, 100)]
    for cnd in cands:
        if cnd not in taken and cnd != FALLBACK_CAT:
            return cnd
    return 'K' + secrets.token_hex(2).upper()
def ensure_category(c, text):
    """Cari kategori dengan nama itu; jika belum ada, buat baru (kode dibuat otomatis)."""
    name = clean(text, 40)
    if not name:
        return None
    row = c.execute('SELECT code FROM inv_categories WHERE lower(name)=lower(?) OR code=?', (name, name.upper())).fetchone()
    if row:
        return row['code']
    code = make_cat_code(c, name)
    pos = c.execute('SELECT COALESCE(MIN(pos),0)-1 FROM inv_categories').fetchone()[0]
    c.execute('INSERT INTO inv_categories(code,name,keywords,builtin,pos) VALUES(?,?,?,0,?)', (code, name, _norm(name), pos))
    return code
# ---------------------------------------------------------------- database + migrasi
def _unique_code(taken, base):
    base = _re.sub(r'[^A-Z0-9]', '', (base or '').upper()) or 'XX'
    base = (base + 'XX')[:4]
    if base not in taken:
        return base
    for n in range(2, 100):
        cnd = base[:3] + str(n % 10) if n < 10 else base[:2] + str(n)
        if cnd not in taken:
            return cnd
    return 'G' + secrets.token_hex(1).upper()
with db() as c:
    c.executescript('''
    CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, username TEXT UNIQUE NOT NULL, password TEXT NOT NULL, role TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS items(id INTEGER PRIMARY KEY, code TEXT UNIQUE NOT NULL, name TEXT NOT NULL, brand TEXT, spec TEXT, location TEXT, photo TEXT, owner_type TEXT NOT NULL DEFAULT 'pribadi', qty INTEGER NOT NULL DEFAULT 1, category TEXT, buy_date TEXT, price INTEGER);
    CREATE TABLE IF NOT EXISTS loans(id INTEGER PRIMARY KEY, item_id INTEGER NOT NULL REFERENCES items(id), user_id INTEGER NOT NULL REFERENCES users(id), start TEXT, due TEXT, location TEXT, status TEXT, returned TEXT, borrower TEXT, qty INTEGER NOT NULL DEFAULT 1, note TEXT, lost INTEGER NOT NULL DEFAULT 0, variant_id INTEGER, photo TEXT);
    CREATE TABLE IF NOT EXISTS inv_groups(id INTEGER PRIMARY KEY, gkey TEXT UNIQUE NOT NULL, name TEXT NOT NULL, code TEXT NOT NULL, pos INTEGER NOT NULL DEFAULT 0);
    CREATE TABLE IF NOT EXISTS inv_categories(code TEXT PRIMARY KEY, name TEXT NOT NULL, keywords TEXT NOT NULL DEFAULT '', builtin INTEGER NOT NULL DEFAULT 0, pos INTEGER NOT NULL DEFAULT 0);
    CREATE TABLE IF NOT EXISTS item_variants(id INTEGER PRIMARY KEY, item_id INTEGER NOT NULL REFERENCES items(id), name TEXT NOT NULL, qty INTEGER NOT NULL DEFAULT 1, deleted INTEGER NOT NULL DEFAULT 0, photo TEXT, buy_date TEXT, price INTEGER);
    CREATE TABLE IF NOT EXISTS app_settings(k TEXT PRIMARY KEY, v TEXT NOT NULL DEFAULT '');
    DROP INDEX IF EXISTS active_loan;
    ''')
    # migrasi aman untuk database versi lama (hanya menambah kolom, tidak menghapus data)
    have = set(row[1] for row in c.execute('PRAGMA table_info(users)'))
    if 'pwv' not in have:
        c.execute('ALTER TABLE users ADD COLUMN pwv INTEGER NOT NULL DEFAULT 0')
    # v1.5.0: penghubung ke akun Home Assistant (kolom baru, data lama tidak disentuh)
    for col in ('ha_id', 'ha_name'):
        if col not in have:
            c.execute('ALTER TABLE users ADD COLUMN ' + col + ' TEXT')
    c.execute('CREATE UNIQUE INDEX IF NOT EXISTS users_ha_id ON users(ha_id) WHERE ha_id IS NOT NULL')
    have = set(row[1] for row in c.execute('PRAGMA table_info(items)'))
    for col, ddl in (('owner_type', "TEXT NOT NULL DEFAULT 'pribadi'"), ('qty', 'INTEGER NOT NULL DEFAULT 1'),
                     ('category', 'TEXT'), ('buy_date', 'TEXT'), ('price', 'INTEGER')):
        if col not in have:
            c.execute('ALTER TABLE items ADD COLUMN ' + col + ' ' + ddl)
    have = set(row[1] for row in c.execute('PRAGMA table_info(loans)'))
    for col, ddl in (('borrower', 'TEXT'), ('qty', 'INTEGER NOT NULL DEFAULT 1'), ('note', 'TEXT'),
                     ('lost', 'INTEGER NOT NULL DEFAULT 0'), ('variant_id', 'INTEGER'), ('photo', 'TEXT')):
        if col not in have:
            c.execute('ALTER TABLE loans ADD COLUMN ' + col + ' ' + ddl)
    have = set(row[1] for row in c.execute('PRAGMA table_info(item_variants)'))
    if 'deleted' not in have:
        c.execute('ALTER TABLE item_variants ADD COLUMN deleted INTEGER NOT NULL DEFAULT 0')
    # v1.4.0: foto, harga beli per unit, dan tanggal beli tiap varian (kolom baru, data lama tidak disentuh)
    for col, ddl in (('photo', 'TEXT'), ('buy_date', 'TEXT'), ('price', 'INTEGER')):
        if col not in have:
            c.execute('ALTER TABLE item_variants ADD COLUMN ' + col + ' ' + ddl)
    # inventory (grup): pemasangan baru mulai dengan satu inventory yang bisa diganti namanya di Pengaturan.
    # Database lama yang belum punya daftar inventory dibuatkan daftar dari nilai yang sudah dipakai barangnya.
    if not c.execute('SELECT 1 FROM inv_groups').fetchone() and not c.execute('SELECT 1 FROM items').fetchone():
        c.execute('INSERT INTO inv_groups(gkey,name,code,pos) VALUES(?,?,?,?)', ('pribadi', 'Inventaris Utama', 'IN', 10))
    known = set(row[0] for row in c.execute('SELECT gkey FROM inv_groups'))
    taken = set(row[0] for row in c.execute('SELECT code FROM inv_groups'))
    for row in c.execute('SELECT DISTINCT owner_type FROM items').fetchall():
        k = row[0]
        if k not in known:
            code = _unique_code(taken, k)
            taken.add(code)
            c.execute('INSERT INTO inv_groups(gkey,name,code,pos) VALUES(?,?,?,?)', (k, 'Inventaris ' + str(k).title(), code, 90))
    # kategori: isi kategori bawaan (yang sudah ada tidak ditimpa)
    for idx, (code, name, kws) in enumerate(BUILTIN_CATEGORIES):
        c.execute('INSERT OR IGNORE INTO inv_categories(code,name,keywords,builtin,pos) VALUES(?,?,?,1,?)', (code, name, ', '.join(kws), (idx + 1) * 10))
    c.execute('INSERT OR IGNORE INTO inv_categories(code,name,keywords,builtin,pos) VALUES(?,?,?,1,?)', (FALLBACK_CAT, 'Lainnya', '', 9999))
    # barang lama tanpa kategori: isi otomatis. Kode lama TIDAK diubah.
    rules = load_rules(c)
    for row in c.execute("SELECT id,name,spec FROM items WHERE category IS NULL OR category=''").fetchall():
        c.execute('UPDATE items SET category=? WHERE id=?', (detect_category(c, row['name'], row['spec'], rules), row['id']))
def get_groups(c):
    rows = c.execute('SELECT * FROM inv_groups ORDER BY pos, id').fetchall()
    return rows, dict((r['gkey'], r) for r in rows)
BACK_DEFAULT = '/'
BACK_BAD = 'Alamat tidak valid. Tempel alamat lengkap (diawali https://) atau hanya bagian setelah nama domain, contoh /lovelace/0'
# Tombol kembali ke Dashboard Home Assistant.
# Dipasang di <head> supaya tombol kembali langsung tampil (tanpa berkedip) saat halaman dibuka di dalam iframe Home Assistant.
HEAD_JS = ("<script>try{if(window.self!==window.top){document.documentElement.className+=' inframe';}}"
           "catch(e){document.documentElement.className+=' inframe';}</script>")
def get_setting(c, key, default=''):
    row = c.execute('SELECT v FROM app_settings WHERE k=?', (key,)).fetchone()
    return row['v'] if row else default
def clean_back(v):
    """Rapikan alamat Dashboard: hanya jalur di domain yang sama (diawali /). Kosong = sembunyikan tombol."""
    v = (v or '').strip()
    if not v:
        return ''
    if _re.match(r'(?i)^[a-z][a-z0-9+.\-]*:', v):
        if not _re.match(r'(?i)^https?://', v):
            raise HTTPException(400, BACK_BAD)
        try:
            sp = urlsplit(v)
        except ValueError:
            raise HTTPException(400, BACK_BAD)
        v = (sp.path or '/') + ('?' + sp.query if sp.query else '') + ('#' + sp.fragment if sp.fragment else '')
    if not v.startswith('/'):
        v = '/' + v
    if v.startswith('//') or len(v) > 200 or not _re.fullmatch(r'/[A-Za-z0-9_\-./?=&%#:+~@,;]*', v):
        raise HTTPException(400, BACK_BAD)
    return v
def back_strip(path):
    if not path:
        return ''
    return ('<div class="topback"><button type="button" class="backbtn" data-back="' + esc(path) + '">'
            '<span aria-hidden="true">&larr;</span> Kembali ke Dashboard</button></div>')
def app_section(r, name):
    f = field('app_name', 'Nama aplikasi', name, required=False, extra=' maxlength="40" placeholder="' + DEFAULT_APP_NAME + '"')
    return ('<h3>Nama aplikasi</h3><p class="muted">Tampil di judul halaman dan di bagian atas aplikasi. '
            'Kosongkan untuk memakai nama bawaan (' + DEFAULT_APP_NAME + ').</p>'
            '<div class="card">' + form(r, '/settings/appname', f, 'Simpan') + '</div>')
def back_section(r, current):
    f = field('back_path', 'Alamat Dashboard utama', current, required=False, extra=' maxlength="200" placeholder="/lovelace/0"')
    return ('<h3>Tombol kembali ke Dashboard</h3>'
            '<p class="muted">Saat aplikasi ini dibuka dari dalam Home Assistant, muncul tombol kuning "Kembali ke Dashboard" di bagian atas. '
            'Isi dengan alamat Dashboard utama: buka Dashboard itu di browser, lalu salin tulisan setelah nama domain pada kolom alamat '
            '(contoh: /lovelace/0). Alamat lengkap juga boleh ditempel. Bawaan: / (Dashboard utama Home Assistant). '
            'Kosongkan untuk menyembunyikan tombol.</p>'
            '<div class="card">' + form(r, '/settings/back', f, 'Simpan') + '</div>')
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
# ---------------------------------------------------------------- akun Home Assistant (ingress)
# Saat aplikasi dibuka dari dalam Home Assistant, Supervisor (alamat 172.30.32.2) menambahkan identitas
# pengguna HA yang sedang login: X-Remote-User-Id, X-Remote-User-Name, X-Remote-User-Display-Name.
# Identitas ini HANYA dipercaya jika permintaan benar-benar datang dari Supervisor. Permintaan lewat
# port 8090 (atau Docker biasa) tidak pernah dipercaya, jadi tidak bisa dipalsukan dari jaringan.
HA_INGRESS_IP = os.getenv('HA_INGRESS_IP', '172.30.32.2')
HA_AUTH = os.getenv('HA_AUTH', 'on').lower() not in ('off', 'false', '0', 'no')
HA_ID_RE = _re.compile(r'[A-Za-z0-9_-]{6,64}')
NO_PASSWORD = '!'          # akun yang hanya masuk lewat Home Assistant (belum membuat password)
def _hdr(r, name, limit):
    v = r.headers.get(name) or ''
    try:
        v = v.encode('latin-1').decode('utf-8')
    except (UnicodeEncodeError, UnicodeDecodeError):
        pass
    return ' '.join(v.split())[:limit]
def ha_identity(r):
    """Identitas pengguna Home Assistant yang sedang membuka aplikasi lewat ingress, atau None."""
    if not HA_AUTH or not r.client or r.client.host != HA_INGRESS_IP:
        return None
    hid = (r.headers.get('x-remote-user-id') or '').strip()
    if not HA_ID_RE.fullmatch(hid):
        return None
    name = _hdr(r, 'x-remote-user-name', 60)
    disp = _hdr(r, 'x-remote-user-display-name', 80)
    return {'id': hid, 'name': name, 'display': disp or name or 'Pengguna Home Assistant'}
def has_password(u):
    return ':' in (u['password'] or '')
def login_session(r, u, ha_id=None):
    r.session.clear()
    r.session['uid'] = u['id']
    r.session['pwv'] = u['pwv']
    if ha_id:
        r.session['ha'] = ha_id
    csrf(r)
def current_user(r):
    uid = r.session.get('uid')
    ha = ha_identity(r)
    if uid:
        with db() as c:
            u = c.execute('SELECT * FROM users WHERE id=?', (uid,)).fetchone()
        stale = u is None or r.session.get('pwv', 0) != u['pwv']          # akun dihapus, atau password diganti
        switched = bool(r.session.get('ha')) and (ha is None or ha['id'] != r.session.get('ha'))   # pengguna HA berganti
        if not stale and not switched:
            return u
        r.session.clear()
    if ha and not r.session.get('ha_off'):
        with db() as c:
            u = c.execute('SELECT * FROM users WHERE ha_id=?', (ha['id'],)).fetchone()
            if u is not None and (u['ha_name'] or '') != ha['display']:
                c.execute('UPDATE users SET ha_name=? WHERE id=?', (ha['display'], u['id']))
        if u is not None:
            login_session(r, u, ha['id'])
            return u
    return None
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
def clean(v, limit=120):
    return (v or '').strip()[:limit]
# ---------------------------------------------------------------- pembatasan percobaan salah
LOGIN_MAX = 5
LOGIN_WINDOW = 300
_FAILS = {}
def throttle_key(r, name):
    ip = r.client.host if r.client else '?'
    return ip + '|' + (name or '').strip().lower()[:80]
def throttle_check(key):
    now = time.time()
    lst = [t for t in _FAILS.get(key, []) if now - t < LOGIN_WINDOW]
    if lst:
        _FAILS[key] = lst
    else:
        _FAILS.pop(key, None)
    if len(lst) >= LOGIN_MAX:
        wait = int((lst[0] + LOGIN_WINDOW - now) // 60) + 1
        raise HTTPException(429, 'Terlalu banyak percobaan yang salah. Coba lagi dalam ' + str(wait) + ' menit.')
def throttle_fail(key):
    if len(_FAILS) > 5000:
        _FAILS.clear()
    _FAILS.setdefault(key, []).append(time.time())
def throttle_ok(key):
    _FAILS.pop(key, None)
# ---------------------------------------------------------------- tanggal dd/mm/yyyy
def parse_date_in(v):
    """Terima dd/mm/yyyy, d/m/yyyy, dd-mm-yyyy, dd.mm.yyyy, ddmmyyyy, dan yyyy-mm-dd. Kembalikan date atau None."""
    s = (v or '').strip()
    try:
        m = _re.fullmatch(r'(\d{4})-(\d{1,2})-(\d{1,2})', s)
        if m:
            return datetime.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        m = _re.fullmatch(r'(\d{1,2})[/.\-](\d{1,2})[/.\-](\d{4})', s) or _re.fullmatch(r'(\d{2})(\d{2})(\d{4})', s)
        if m:
            return datetime.date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
    except ValueError:
        return None
    return None
def fmt_date(iso):
    """'2026-12-26' -> '26/12/2026'. Kosong tetap kosong."""
    if not iso:
        return ''
    m = _re.fullmatch(r'(\d{4})-(\d{2})-(\d{2})', str(iso))
    return m.group(3) + '/' + m.group(2) + '/' + m.group(1) if m else str(iso)
def parse_dates(start, due):
    a, b = parse_date_in(start), parse_date_in(due)
    if a is None or b is None:
        raise HTTPException(400, 'Tanggal tidak valid. Tulis dengan format dd/mm/yyyy, contoh 26/12/2026')
    if b < a:
        raise HTTPException(400, 'Target kembali tidak boleh sebelum tanggal pinjam')
    return a.isoformat(), b.isoformat()
def parse_buy_date(v):
    """Tanggal beli: opsional. Kosong = tidak diketahui."""
    if not (v or '').strip():
        return None
    d = parse_date_in(v)
    if d is None:
        raise HTTPException(400, 'Tanggal pembelian tidak valid. Tulis dengan format dd/mm/yyyy')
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
# ---------------------------------------------------------------- foto
async def read_image(upload, limit):
    """Baca dan periksa foto unggahan. Kembalikan (isi, ekstensi) atau None jika tidak ada file."""
    if not upload or not upload.filename:
        return None
    raw = await upload.read(limit + 1)
    if len(raw) > limit:
        raise HTTPException(413, 'Foto maksimal ' + str(limit // (1024 * 1024)) + ' MB')
    if raw.startswith(b'\xff\xd8\xff'):
        return raw, '.jpg'
    if raw.startswith(b'\x89PNG\r\n\x1a\n'):
        return raw, '.png'
    if raw.startswith(b'RIFF') and raw[8:12] == b'WEBP':
        return raw, '.webp'
    raise HTTPException(400, 'Format foto tidak didukung (gunakan JPG, PNG, atau WebP)')
def write_image(prefix, img):
    name = prefix + secrets.token_hex(16) + img[1]
    (DATA / 'photos' / name).write_bytes(img[0])
    return name
def unlink_photo(name):
    """Hapus berkas foto (aman jika namanya kosong atau berkasnya sudah tidak ada)."""
    if name:
        try:
            (DATA / 'photos' / Path(name).name).unlink()
        except OSError:
            pass
# ---------------------------------------------------------------- kode barang
def next_code(c, gcode, cat):
    """Kode berikutnya: ZL-MSN-001. Dipanggil di dalam transaksi tulis."""
    prefix = gcode + '-' + cat + '-'
    rx = _re.compile(_re.escape(prefix) + r'(\d+)')
    top = 0
    for row in c.execute('SELECT code FROM items WHERE code LIKE ?', (prefix + '%',)):
        m = rx.fullmatch(row['code'])
        if m:
            top = max(top, int(m.group(1)))
    return prefix + '%03d' % (top + 1)
def insert_item(c, name, brand, location, spec, owner_type, gcode, qty, cat, buy_date, price):
    code = next_code(c, gcode, cat)
    iid = c.execute('INSERT INTO items(code,name,brand,location,spec,owner_type,qty,category,buy_date,price) '
                    'VALUES(?,?,?,?,?,?,?,?,?,?)',
                    (code, name, brand, location, spec, owner_type, qty, cat, buy_date, price)).lastrowid
    return iid, code
# ---------------------------------------------------------------- varian
def held_item(c, item_id):
    return c.execute('SELECT COALESCE(SUM(qty),0) FROM loans WHERE item_id=? AND status IN ' + ACTIVE_SQL, (item_id,)).fetchone()[0]
def held_variant(c, vid):
    return c.execute('SELECT COALESCE(SUM(qty),0) FROM loans WHERE variant_id=? AND status IN ' + ACTIVE_SQL, (vid,)).fetchone()[0]
def variants_for(c, item_id):
    """Varian aktif sebuah barang (varian yang sudah dihapus tidak ikut)."""
    return c.execute('SELECT v.*, COALESCE((SELECT SUM(l.qty) FROM loans l WHERE l.variant_id=v.id AND l.status IN '
                     + ACTIVE_SQL + '),0) AS held FROM item_variants v WHERE v.item_id=? AND v.deleted=0 ORDER BY v.id', (item_id,)).fetchall()
def recalc_item_qty(c, item_id):
    c.execute('UPDATE items SET qty=(SELECT COALESCE(SUM(qty),0) FROM item_variants WHERE item_id=? AND deleted=0) WHERE id=?', (item_id, item_id))
def _money(name, fn, val):
    try:
        return fn(val)
    except HTTPException as e:
        raise HTTPException(e.status_code, 'Varian "' + name + '": ' + str(e.detail))
def collect_variant_rows(v_id, v_name, v_qty, v_price=(), v_date=(), v_row=(), allow_money=False, photo_tokens=()):
    """Gabungkan kolom varian dari form menjadi daftar baris (dict).
    Baris yang benar-benar kosong dilewati. Jumlah kosong dianggap 1.
    Harga dan tanggal beli hanya dibaca untuk admin (allow_money). Jika kolomnya tidak dikirim, nilai lama dipertahankan."""
    n = len(v_id)
    if not (len(v_name) == len(v_qty) == n) or (v_row and len(v_row) != n) or (v_price and len(v_price) != n) or (v_date and len(v_date) != n):
        raise HTTPException(400, 'Data varian tidak lengkap. Muat ulang halaman lalu coba lagi')
    tokens = list(v_row) if v_row else ['r%d' % k for k in range(n)]
    if len(set(tokens)) != n or not all(VTOKEN_RE.fullmatch(t) for t in tokens):
        raise HTTPException(400, 'Data varian tidak valid. Muat ulang halaman lalu coba lagi')
    rows = []
    for k in range(n):
        no = k + 1
        vid, name, qty = (v_id[k] or '').strip(), (v_name[k] or '').strip(), (v_qty[k] or '').strip()
        price_s = (v_price[k] or '').strip() if v_price else ''
        date_s = (v_date[k] or '').strip() if v_date else ''
        if not (vid or name or qty or price_s or date_s) and tokens[k] not in photo_tokens:
            continue
        if not name:
            raise HTTPException(400, 'Varian baris ' + str(no) + ': nama kosong. Isi namanya, atau tekan tombol hapus untuk menghapus varian itu')
        if len(name) > 80:
            raise HTTPException(400, 'Varian baris ' + str(no) + ': nama maksimal 80 karakter')
        if qty == '':
            q = 1
        elif qty.isdigit() and int(qty) <= 100000:
            q = int(qty)
        else:
            raise HTTPException(400, 'Varian "' + name + '": jumlah harus angka 0 sampai 100000')
        if vid and not vid.isdigit():
            raise HTTPException(400, 'Data varian tidak valid. Muat ulang halaman lalu coba lagi')
        row = {'id': int(vid) if vid else None, 'name': name, 'qty': q, 'token': tokens[k],
               'set_price': False, 'set_date': False, 'price': None, 'date': None}
        if allow_money:
            if v_price:
                row['set_price'] = True
                row['price'] = _money(name, parse_price, price_s)
            if v_date:
                row['set_date'] = True
                row['date'] = _money(name, parse_buy_date, date_s)
        rows.append(row)
    if len(rows) > MAX_VARIANTS:
        raise HTTPException(400, 'Varian maksimal ' + str(MAX_VARIANTS) + ' per barang')
    return rows
def sync_variants(c, item_id, rows):
    """Samakan varian barang dengan baris di form (dipanggil di dalam transaksi tulis):
    baris ber-id = ubah, baris tanpa id = tambah, varian lama yang tidak ada lagi di form = dihapus.
    Varian yang sudah punya riwayat pinjam disembunyikan (riwayatnya tetap utuh), bukan dihapus permanen.
    Varian yang sedang dipinjam tidak bisa dihapus.
    Mengembalikan (jumlah total, {token baris: id varian}, daftar berkas foto yang harus dihapus setelah commit)."""
    cur = dict((v['id'], v) for v in variants_for(c, item_id))
    seen_ids, seen_names = set(), set()
    for row in rows:
        vid, name, q = row['id'], row['name'], row['qty']
        if name.lower() in seen_names:
            raise HTTPException(400, 'Varian "' + name + '" ditulis dua kali')
        seen_names.add(name.lower())
        if vid is not None:
            if vid not in cur or vid in seen_ids:
                raise HTTPException(400, 'Data varian tidak valid. Muat ulang halaman lalu coba lagi')
            seen_ids.add(vid)
            if q < cur[vid]['held']:
                raise HTTPException(409, 'Jumlah varian "' + name + '" tidak boleh di bawah jumlah yang sedang dipinjam (' + str(cur[vid]['held']) + ')')
    if rows and not cur and held_item(c, item_id):
        raise HTTPException(409, 'Barang ini masih punya pinjaman aktif tanpa varian. Kembalikan dulu sebelum menambah varian.')
    trash = []
    for vid, v in cur.items():
        if vid in seen_ids:
            continue
        if v['held']:
            raise HTTPException(409, 'Varian "' + v['name'] + '" masih dipinjam (' + str(v['held']) + '), tidak bisa dihapus. Kembalikan dulu.')
        if c.execute('SELECT 1 FROM loans WHERE variant_id=?', (vid,)).fetchone():
            c.execute('UPDATE item_variants SET deleted=1, qty=0, photo=NULL WHERE id=?', (vid,))
        else:
            c.execute('DELETE FROM item_variants WHERE id=?', (vid,))
        if v['photo']:
            trash.append(v['photo'])
    total, tmap = 0, {}
    for row in rows:
        total += row['qty']
        if row['id'] is None:
            tmap[row['token']] = c.execute('INSERT INTO item_variants(item_id,name,qty,buy_date,price) VALUES(?,?,?,?,?)',
                                           (item_id, row['name'], row['qty'], row['date'] if row['set_date'] else None,
                                            row['price'] if row['set_price'] else None)).lastrowid
        else:
            c.execute('UPDATE item_variants SET name=?, qty=? WHERE id=?', (row['name'], row['qty'], row['id']))
            if row['set_price']:
                c.execute('UPDATE item_variants SET price=? WHERE id=?', (row['price'], row['id']))
            if row['set_date']:
                c.execute('UPDATE item_variants SET buy_date=? WHERE id=?', (row['date'], row['id']))
            tmap[row['token']] = row['id']
    return total, tmap, trash
def add_variants(c, item_id, lst):
    """Tambah varian ke barang (dipakai di halaman detail). Jumlah barang menjadi total semua varian."""
    existing = c.execute('SELECT name FROM item_variants WHERE item_id=? AND deleted=0', (item_id,)).fetchall()
    if not existing and held_item(c, item_id):
        raise HTTPException(409, 'Barang ini masih punya pinjaman aktif tanpa varian. Kembalikan dulu sebelum menambah varian.')
    names = set(r['name'].lower() for r in existing)
    if len(existing) + len(lst) > MAX_VARIANTS:
        raise HTTPException(400, 'Varian maksimal ' + str(MAX_VARIANTS) + ' per barang')
    for name, q in lst:
        if name.lower() in names:
            raise HTTPException(409, 'Varian "' + name + '" sudah ada di barang ini')
        names.add(name.lower())
        c.execute('INSERT INTO item_variants(item_id,name,qty) VALUES(?,?,?)', (item_id, name, q))
    recalc_item_qty(c, item_id)
    if c.execute('SELECT qty FROM items WHERE id=?', (item_id,)).fetchone()[0] < 1:
        raise HTTPException(400, 'Jumlah total varian minimal 1')
# ---------------------------------------------------------------- html
EYE_SVG = ('<svg class="eye-on" viewBox="0 0 24 24" width="22" height="22" aria-hidden="true"><path fill="currentColor" d="M12 5C6.5 5 2.7 9.1 1.5 12c1.2 2.9 5 7 10.5 7s9.3-4.1 10.5-7C21.3 9.1 17.5 5 12 5zm0 11.5A4.5 4.5 0 1 1 12 7.5a4.5 4.5 0 0 1 0 9zm0-7a2.5 2.5 0 1 0 0 5 2.5 2.5 0 0 0 0-5z"/></svg>'
           '<svg class="eye-off" viewBox="0 0 24 24" width="22" height="22" aria-hidden="true"><path fill="currentColor" d="M3.3 2 2 3.3l3.2 3.2C3.4 7.9 2.1 9.9 1.5 12c1.2 2.9 5 7 10.5 7 1.9 0 3.6-.5 5.1-1.3l3.6 3.6 1.3-1.3L3.3 2zM12 16.5A4.5 4.5 0 0 1 7.5 12c0-.8.2-1.6.6-2.2l1.5 1.5a2.5 2.5 0 0 0 3.1 3.1l1.5 1.5c-.7.4-1.4.6-2.2.6zM12 5c-1.3 0-2.5.2-3.6.6l2 2c.5-.1 1-.1 1.6-.1a4.5 4.5 0 0 1 4.5 4.5c0 .5-.1 1.1-.2 1.6l3 3c1.5-1.2 2.6-2.6 3.2-3.6C21.3 9.1 17.5 5 12 5z"/></svg>')
def field(name, label, value='', kind='text', required=True, extra=''):
    req = ' required' if required else ''
    inp = ('<input name="' + esc(name) + '" type="' + esc(kind)
           + '" value="' + esc(value) + '"' + req + extra + '>')
    if kind == 'password':
        inp = ('<span class="pw">' + inp + '<button type="button" class="eye" data-eye="1" aria-label="Tampilkan password" '
               'title="Tampilkan / sembunyikan password" aria-pressed="false">' + EYE_SVG + '</button></span>')
    return '<label>' + esc(label) + inp + '</label>'
PW_RULES = (('len', 'Minimal 8 karakter'), ('mix', 'Berisi huruf dan angka'), ('user', 'Tidak sama dengan username'))
def pw_rules(username='', confirm=False):
    """Catatan syarat password. Tanda di depannya berubah hijau saat syarat terpenuhi (dicek ulang di server)."""
    items = list(PW_RULES) + ([('same', 'Ulangan password sama')] if confirm else [])
    return ('<ul class="pwrules" data-pwrules="1" data-username="' + esc(username) + '" aria-live="polite">'
            + ''.join('<li data-r="' + k + '"><span class="ck" aria-hidden="true"></span>' + esc(t) + '</li>' for k, t in items)
            + '</ul>')
def new_pw_field(name, label, required=True):
    return field(name, label, kind='password', required=required,
                 extra=' data-newpw="1" minlength="8" maxlength="128" autocomplete="new-password"')
CAL_SVG = ('<svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true"><path fill="currentColor" d="M7 2v2H5a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2V6a2 2 0 0 0-2-2h-2V2h-2v2H9V2H7zm-2 8h14v10H5V10z"/></svg>')
def date_field(name, label, iso='', required=True):
    """Kolom tanggal dd/mm/yyyy: boleh diketik, atau dipilih lewat ikon kalender."""
    req = ' required' if required else ''
    return ('<label>' + esc(label) + '<span class="dt"><input name="' + esc(name) + '" type="text" data-date="1" placeholder="dd/mm/yyyy" '
            'maxlength="10" autocomplete="off" title="Format dd/mm/yyyy" pattern="[0-9]{1,2}[/.][0-9]{1,2}[/.][0-9]{4}|[0-9]{8}" value="'
            + esc(fmt_date(iso)) + '"' + req + '><button type="button" class="cal" data-cal="1" aria-label="Pilih tanggal">' + CAL_SVG
            + '</button><input type="date" class="pk" tabindex="-1" aria-hidden="true"></span></label>')
def num_field(name, label, value, lo, hi):
    return ('<label>' + esc(label) + '<input name="' + esc(name) + '" type="number" min="' + str(lo)
            + '" max="' + str(hi) + '" value="' + esc(value) + '" required></label>')
def select_field(name, label, options, selected):
    opts = ''
    for k, v in options.items():
        sel = ' selected' if k == selected else ''
        opts += '<option value="' + esc(k) + '"' + sel + '>' + esc(v) + '</option>'
    return '<label>' + esc(label) + '<select name="' + esc(name) + '">' + opts + '</select></label>'
def photo_field(name, label):
    return '<label>' + esc(label) + '<input type="file" name="' + esc(name) + '" accept="image/jpeg,image/png,image/webp"></label>'
def money_text(n):
    return rupiah(n)[3:] if n is not None else ''
def variant_row(token='n0', vid='', name='', qty='', held=0, has_photo=False, price=None, date_iso='', admin=False):
    """Satu baris varian: foto, nama, jumlah, (admin: harga beli per unit, tanggal beli), tombol hapus."""
    thumb = '<img src="/vphoto/' + esc(vid) + '" alt="">' if (has_photo and vid) else '<span class="vph-plus">+</span>'
    out = ('<div class="vrow" data-token="' + esc(token) + '">'
           '<input type="hidden" name="v_id" value="' + esc(vid) + '"><input type="hidden" name="v_row" value="' + esc(token) + '">'
           '<div class="vphwrap"><label class="vph" title="Foto varian (maks 2 MB)"><span class="vph-img">' + thumb + '</span>'
           '<input type="file" name="vp_' + esc(token) + '" accept="image/jpeg,image/png,image/webp" aria-label="Foto varian"></label>'
           + ('<label class="vpd" title="Centang untuk menghapus foto ini saat disimpan"><input type="checkbox" name="vd_' + esc(token) + '" value="1" aria-label="Hapus foto varian"> hapus</label>' if (has_photo and vid) else '')
           + '</div>'
           '<input type="text" class="vn" name="v_name" maxlength="80" placeholder="Nama varian, contoh: Bor 48V" aria-label="Nama varian" value="' + esc(name) + '">'
           '<input type="number" class="vq" name="v_qty" min="' + str(held) + '" max="100000" inputmode="numeric" placeholder="Jumlah" aria-label="Jumlah varian" value="' + esc(qty) + '"'
           + (' title="Sedang dipinjam ' + str(held) + '"' if held else '') + '>')
    if admin:
        out += ('<input type="text" class="vpr" name="v_price" inputmode="numeric" placeholder="Harga/unit" aria-label="Harga beli per unit, Rupiah" value="' + esc(money_text(price)) + '">'
                '<span class="dt vdt"><input type="text" class="vd" name="v_date" data-date="1" placeholder="Tgl beli dd/mm/yyyy" maxlength="10" autocomplete="off" inputmode="numeric" '
                'aria-label="Tanggal beli" title="Format dd/mm/yyyy" pattern="[0-9]{1,2}[/.][0-9]{1,2}[/.][0-9]{4}|[0-9]{8}" value="' + esc(fmt_date(date_iso)) + '">'
                '<button type="button" class="cal" data-cal="1" aria-label="Pilih tanggal">' + CAL_SVG + '</button>'
                '<input type="date" class="pk" tabindex="-1" aria-hidden="true"></span>')
    out += '<button type="button" class="vdel" data-delvar="1" aria-label="Hapus varian" title="Hapus varian">&times;</button></div>'
    return out
def variant_block(vs, admin=False):
    """Kolom varian di form barang: terisi varian yang sudah ada, bisa diubah, dihapus, dan ditambah."""
    rows = (''.join(variant_row('e' + str(v['id']), v['id'], v['name'], v['qty'], v['held'], bool(v['photo']), v['price'], v['buy_date'], admin) for v in vs)
            + variant_row('n0', admin=admin))
    head = ('<div class="vhead"><span>Foto</span><span>Nama varian</span><span>Jumlah</span>'
            + ('<span>Harga beli / unit</span><span>Tanggal beli</span>' if admin else '') + '<span></span></div>')
    return ('<div class="vbox" data-vbox="1"' + (' data-admin="1"' if admin else '') + '><b>Varian (boleh kosong)</b>'
            '<p class="muted">Satu baris untuk satu varian. Ketuk kotak foto untuk memilih gambar (maks 2 MB), berguna untuk membedakan varian yang bentuknya berbeda, '
            'misalnya bor 12V dan 48V. '
            + ('Harga beli dicatat per unit, dan harga serta tanggal beli boleh dikosongkan. ' if admin else '')
            + 'Klik "+ Tambah varian" untuk baris baru dan tombol merah untuk menghapus. '
            'Perubahan baru tersimpan setelah tombol Simpan ditekan.</p>'
            + head + '<div class="vlist" data-vlist="1">' + rows + '</div>'
            '<template data-vtpl="1">' + variant_row('ntpl', admin=admin) + '</template>'
            '<button type="button" class="btn alt" data-addvar="1">+ Tambah varian</button>'
            '<p class="muted" data-vtotal="1"></p><p class="muted" data-vremoved="1"></p></div>')
def form(r, path, fields, button='Simpan', upload=False, confirm=''):
    enctype = ' enctype="multipart/form-data"' if upload else ''
    conf = ' data-confirm="1"' if confirm else ''
    return ('<form method="post" action="' + esc(path) + '"' + enctype + conf + '>'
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
header .brand{margin:0;font-size:18px;letter-spacing:.5px;white-space:nowrap;max-width:100%;overflow:hidden;text-overflow:ellipsis;text-transform:uppercase}
header nav{display:flex;flex-wrap:wrap;align-items:center;gap:2px}
header nav a{color:#fff;text-decoration:none;font-weight:600;padding:7px 11px;border-radius:8px}
header nav a:hover{background:#ffffff26}
header nav a.on{background:#ffffff38}
header .right{margin-left:auto;display:flex;align-items:center;gap:8px}
header .right form{margin:0}
header .right button{margin:0;padding:7px 12px;background:#456b8e}
.who{display:flex;align-items:center;gap:6px;font-weight:600}
.who .tag{background:#dbe8f5;color:#153e69}
.who a{color:#fff;text-decoration:none}
.toolbar{background:#e8eff6;border-bottom:1px solid #cfdae6;padding:8px 16px;display:flex;flex-wrap:wrap;align-items:center;gap:8px 12px}
.toolbar h1{font-size:18px;margin:0 6px 0 0}
.toolbar form.search{display:flex;gap:6px;flex:1 1 220px;max-width:480px;margin:0}
.toolbar form.search input{margin:0;padding:8px 10px}
.toolbar .btn,.toolbar button{margin:0;padding:8px 12px}
.seg{display:inline-flex;border:1px solid #9fb3c8;border-radius:8px;overflow:hidden;background:#fff}
.seg a{padding:7px 12px;color:#17304c;text-decoration:none;font-weight:600;font-size:14px;border-right:1px solid #cfdae6;white-space:nowrap;flex:none}
.seg a:last-child{border-right:0}
.seg a.on{background:#17659d;color:#fff}
.seg.tabs{max-width:100%;min-width:0;overflow-x:auto;overflow-y:hidden;scrollbar-width:thin}
.toolbar .views{margin-left:auto}
.short{display:none}
@media(min-width:761px){.seg.tabs{max-width:40vw}}
@media(max-width:1500px){.toolbar h1{display:none}}
.topback{display:none;background:#0f2f52;padding:6px 16px}
html.inframe .topback{display:block}
.backbtn{display:inline-flex;align-items:center;gap:8px;margin:0;min-height:42px;padding:8px 18px;background:#ffb300;color:#1b1b1b;border:0;border-radius:10px;font:inherit;font-weight:800;font-size:16px;cursor:pointer}
.backbtn:active{background:#e09f00}
@media(max-width:760px){.topback{padding:4px 10px}.backbtn{width:100%;justify-content:center}}
main{padding:14px 16px 40px;margin:0 auto}
main.wide{max-width:none}
main.mid{max-width:1100px}
main.narrow{max-width:760px}
footer.foot{text-align:center;color:#7a8ea4;font-size:12px;padding:0 10px 24px}
.card{background:#fff;border-radius:12px;padding:16px 18px;margin:12px 0;box-shadow:0 1px 6px #0001}
input,textarea,select{display:block;width:100%;padding:10px;margin:6px 0 14px;border:1px solid #c3d0de;border-radius:7px;font:inherit;font-size:16px;background:#fff;color:inherit}
textarea{min-height:80px}
label{display:block;font-weight:600}
button,.btn{background:#17659d;color:#fff;border:0;padding:10px 14px;border-radius:8px;cursor:pointer;display:inline-block;text-decoration:none;margin:4px 0;font:inherit;font-weight:600;font-size:14px}
.btn.alt{background:#6b8097}
button.danger{background:#a33}
.tag{display:inline-block;background:#e3edf7;color:#17304c;border-radius:20px;padding:2px 10px;font-size:12px;font-weight:600}
.late{display:inline-block;background:#fde2e2;color:#a11;border-radius:20px;padding:2px 10px;font-size:12px;font-weight:700}
.muted{color:#566b82;margin:3px 0;font-size:13px}
.code{font-family:ui-monospace,Consolas,monospace;background:#eef3f8;border-radius:6px;padding:1px 7px;font-size:12px}
.vt{display:inline-block;background:#fff4d6;color:#6b4a00;border-radius:6px;padding:1px 8px;font-size:12px;margin:2px 4px 2px 0}
details{margin-top:12px}
summary{cursor:pointer;font-weight:600}
.row2{display:flex;flex-wrap:wrap;gap:0 10px}
.row2>label{flex:1 1 170px}
/* ---- kolom password: tombol mata + syarat ---- */
.pw{position:relative;display:block}
.pw input{padding-right:52px}
.eye{position:absolute;right:4px;top:10px;height:38px;width:44px;margin:0;padding:0;display:flex;align-items:center;justify-content:center;background:transparent;color:#566b82;border-radius:6px}
.eye:hover,.eye:focus-visible{background:#eaf0f6;color:#17304c}
.eye .eye-off{display:none}
.eye[aria-pressed="true"] .eye-on{display:none}
.eye[aria-pressed="true"] .eye-off{display:block}
.pwrules{list-style:none;margin:-6px 0 14px;padding:8px 12px;background:#f8fafc;border:1px solid #dbe5ef;border-radius:8px;font-size:13px;color:#566b82}
.pwrules li{display:flex;align-items:center;gap:8px;margin:2px 0}
.pwrules .ck{flex:none;width:16px;height:16px;border-radius:50%;border:2px solid #9fb3c8;background:#fff}
.pwrules li.ok{color:#1b6b3a}
.pwrules li.ok .ck{border-color:#1b8a4a;background:#1b8a4a;box-shadow:inset 0 0 0 3px #fff}
.pwrules li.bad{color:#a11}
.pwrules li.bad .ck{border-color:#a33}
.habox{border-left:5px solid #ffb300}
.habox form{margin-top:6px}
.tag.ok{background:#dcf3e4;color:#1b6b3a}
details.pwopt{margin:0 0 14px}
.lt{width:44px;height:44px;object-fit:cover;border-radius:6px;display:block}
.lp{max-width:200px;max-height:150px;border-radius:8px;display:block;margin-top:6px}
/* ---- kolom varian di form barang: satu baris (foto, nama, jumlah, harga, tanggal, hapus) ---- */
.vbox{margin:6px 0 14px;padding:12px;border:1px solid #c3d0de;border-radius:10px;background:#f8fafc}
.vbox>b{display:block}
.vhead,.vrow{display:grid;grid-template-columns:58px minmax(0,1fr) 84px 44px;gap:8px;align-items:center}
.vbox[data-admin] .vhead,.vbox[data-admin] .vrow{grid-template-columns:58px minmax(0,1fr) 84px 124px 172px 44px}
.vhead{font-size:12px;font-weight:600;color:#566b82;margin-top:6px}
.vrow{margin:8px 0}
.vrow input[type=text],.vrow input[type=number]{margin:0;padding:10px;min-width:0}
.vphwrap{display:flex;flex-direction:column;align-items:center;gap:2px;min-width:0}
.vph{display:block;position:relative;width:56px;height:56px;margin:0;border:1px dashed #9fb3c8;border-radius:8px;background:#fff;overflow:hidden;cursor:pointer}
.vph-img{display:flex;width:100%;height:100%;align-items:center;justify-content:center;font-size:26px;color:#6b8097}
.vph img{width:100%;height:100%;object-fit:cover;max-width:none}
.vph input[type=file]{position:absolute;left:0;top:0;width:100%;height:100%;margin:0;padding:0;opacity:0;cursor:pointer;font-size:0}
.vpd{display:block;margin:0;font-size:11px;font-weight:400;color:#a33;white-space:nowrap}
.vpd input,.oldnote input{display:inline-block;width:auto;margin:0 4px 0 0;padding:0}
.vdel{margin:0;height:44px;width:44px;padding:0;background:#a33;font-size:22px;line-height:1}
.vrow .vdt{align-items:center;min-width:0}
.vrow .vdt .cal{margin:0;height:44px;padding:0 10px}
.vrow .vdt .pk{bottom:0}
.vbox .btn{margin:4px 0}
.oldnote{background:#fff8e1;border:1px solid #f0d98a;border-radius:8px;padding:10px 12px;margin:6px 0 14px;font-size:13px}
.oldnote label{display:block;margin-top:4px;font-weight:600}
/* ---- kolom tanggal dd/mm/yyyy ---- */
.dt{position:relative;display:flex;gap:6px;align-items:flex-start}
.dt input[type=text]{flex:1;min-width:0}
.dt .cal{margin:6px 0 14px;height:44px;padding:0 12px;display:inline-flex;align-items:center;background:#6b8097}
.dt .pk{position:absolute;left:0;bottom:14px;width:1px!important;height:1px;padding:0;margin:0;border:0;opacity:0;pointer-events:none}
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
/* ---- galeri foto di halaman detail (geser seperti marketplace) ---- */
.dph.gal{display:block;position:relative;font-size:inherit}
.gtrack{position:absolute;left:0;top:0;right:0;bottom:0;display:flex;overflow-x:auto;overflow-y:hidden;scroll-snap-type:x mandatory;-webkit-overflow-scrolling:touch;scrollbar-width:none;outline:none}
.gtrack::-webkit-scrollbar{display:none}
.gs{flex:0 0 100%;min-width:0;scroll-snap-align:center;position:relative;display:flex;align-items:center;justify-content:center}
.gcap{position:absolute;left:8px;top:8px;max-width:75%;background:#000a;color:#fff;border-radius:6px;padding:2px 8px;font-size:12px;font-weight:600;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.gnav{position:absolute;top:50%;transform:translateY(-50%);width:34px;height:34px;padding:0;margin:0;border-radius:50%;background:#fffd;color:#153e69;font-size:22px;line-height:1;box-shadow:0 1px 4px #0004}
.gprev{left:6px}
.gnext{right:6px}
.gdots{position:absolute;left:0;right:0;bottom:8px;display:flex;justify-content:center;gap:6px;pointer-events:none}
.gdot{width:9px;height:9px;padding:0;margin:0;border-radius:50%;background:#ffffffb0;border:1px solid #0005;pointer-events:auto}
.gdot.on{background:#17659d;border-color:#fff}
/* ---- daftar varian di halaman detail ---- */
.vis{display:grid;gap:6px;margin:4px 0 10px}
.vi{display:flex;align-items:center;gap:10px;width:100%;text-align:left;background:#f8fafc;color:inherit;border:1px solid #dbe5ef;border-radius:10px;padding:6px 8px;margin:0;font-weight:400;font-size:14px}
button.vi{cursor:pointer}
button.vi:hover{border-color:#17659d}
.vth{flex:none;width:44px;height:44px;border-radius:8px;overflow:hidden;background:#eaf0f6;display:flex;align-items:center;justify-content:center;font-weight:800;color:#8fa8c2}
.vth img{width:100%;height:100%;object-fit:cover;max-width:none}
.vinfo{display:flex;flex-direction:column;min-width:0}
.vnm{overflow-wrap:anywhere}
.vst,.vmeta{font-size:12px;color:#566b82;font-weight:400}
.vsel-imgs{display:block}
.vsel-ph{width:140px;height:105px;object-fit:contain;background:#eaf0f6;border-radius:8px;display:block;margin:-6px 0 14px}
.vsel-ph[hidden]{display:none}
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
 header nav a{padding:7px 8px;font-size:14px}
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
 .seg a{flex:1 0 auto;text-align:center;padding:7px 8px;font-size:13px}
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
 table.stack td.act:empty,table.stack td.fo:empty{display:none}
}
@media(max-width:400px){
 header nav a{padding:7px 6px;font-size:13px}
 header .right button{padding:7px 8px}
 .seg a{padding:7px 6px}
 .vrow{gap:6px}
 .vdel{width:40px}
}
@media(max-width:480px){
 header.many nav a{padding:7px 4px;font-size:12px}
 header.many nav{gap:0}
 header.many .right button{padding:7px 7px;font-size:12px}
 header.many{gap:2px 2px;padding:6px 6px}
}
@media(max-width:760px){
 .vhead{display:none}
 .vbox .vrow{grid-template-columns:56px minmax(0,1fr) minmax(0,1fr) 40px;grid-template-areas:"ph nm nm dl" "ph qt . ."}
 .vbox[data-admin] .vrow{grid-template-columns:56px minmax(0,1fr) minmax(0,1fr) 40px;grid-template-areas:"ph nm nm dl" "ph qt pr pr" "dt dt dt dt"}
 .vrow .vphwrap{grid-area:ph}
 .vrow .vn{grid-area:nm}
 .vrow .vq{grid-area:qt}
 .vrow .vpr{grid-area:pr}
 .vrow .vdt{grid-area:dt}
 .vrow .vdel{grid-area:dl;width:40px}
}
'''
SCRIPT = r'''
(function(){
var vcnt=0;
function nz(v){v=(v||'').trim();var m=v.match(/^(\d{1,2})[\/.\-](\d{1,2})[\/.\-](\d{4})$/);if(m){return ('0'+m[1]).slice(-2)+'/'+('0'+m[2]).slice(-2)+'/'+m[3];}m=v.match(/^(\d{2})(\d{2})(\d{4})$/);if(m){return m[1]+'/'+m[2]+'/'+m[3];}return v;}
document.addEventListener('focusout',function(e){var t=e.target;if(t&&t.hasAttribute&&t.hasAttribute('data-date')){t.value=nz(t.value);}});
document.addEventListener('submit',function(e){var l=e.target.querySelectorAll?e.target.querySelectorAll('[data-date]'):[];for(var i=0;i<l.length;i++){l[i].value=nz(l[i].value);}},true);
document.addEventListener('click',function(e){var b=e.target.closest?e.target.closest('[data-cal]'):null;if(!b){return;}var w=b.parentNode,t=w.querySelector('[data-date]'),p=w.querySelector('.pk');var m=nz(t.value).match(/^(\d{2})\/(\d{2})\/(\d{4})$/);p.value=m?m[3]+'-'+m[2]+'-'+m[1]:'';try{if(p.showPicker){p.showPicker();}else{p.focus();p.click();}}catch(x){p.focus();p.click();}});
document.addEventListener('change',function(e){var p=e.target;if(p&&p.classList&&p.classList.contains('pk')){var m=p.value.match(/^(\d{4})-(\d{2})-(\d{2})$/);if(m){p.parentNode.querySelector('[data-date]').value=m[3]+'/'+m[2]+'/'+m[1];}}});
function newRow(bx){var tp=bx.querySelector('template[data-vtpl]'),ls=bx.querySelector('[data-vlist]');ls.appendChild(tp.content.cloneNode(true));var all=ls.querySelectorAll('.vrow'),rw=all[all.length-1],tok='n'+Date.now().toString(36)+(++vcnt);rw.setAttribute('data-token',tok);rw.querySelector('[name=v_row]').value=tok;var fi=rw.querySelector('input[type=file]');if(fi){fi.name='vp_'+tok;}return rw;}
function vstate(box){
 var rows=box.querySelectorAll('[data-vlist] .vrow'),n=0,sum=0,i,nm,q;
 for(i=0;i<rows.length;i++){nm=rows[i].querySelector('[name=v_name]').value.trim();if(nm){n++;q=rows[i].querySelector('[name=v_qty]').value.trim();sum+=(q===''?1:(parseInt(q,10)||0));}}
 var f=box.closest('form'),qw=f?f.querySelector('[data-qtywrap]'):null,qi=qw?qw.querySelector('input'):null,t=box.querySelector('[data-vtotal]');
 if(qw){qw.style.display=n?'none':'';if(qi){qi.disabled=n>0;}}
 var pw=f?f.querySelector('[data-pricewrap]'):null;if(pw){pw.style.display=n?'none':'';var pis=pw.querySelectorAll('input');for(var pj=0;pj<pis.length;pj++){pis[pj].disabled=n>0;}}
 if(t){t.textContent=n?('Jumlah barang dihitung otomatis dari varian: '+sum+' ('+n+' varian)'):'';}
}
document.addEventListener('click',function(e){
 var a=e.target.closest?e.target.closest('[data-addvar]'):null;
 if(a){var bx=a.closest('[data-vbox]'),tp=bx.querySelector('template[data-vtpl]'),ls=bx.querySelector('[data-vlist]');
  if(ls.querySelectorAll('.vrow').length>=50){return;}
  var rw=newRow(bx);rw.querySelector('[name=v_name]').focus();vstate(bx);return;}
 var d=e.target.closest?e.target.closest('[data-delvar]'):null;
 if(d){var b2=d.closest('[data-vbox]'),row=d.closest('.vrow'),l2=b2.querySelector('[data-vlist]'),idv=row.querySelector('[name=v_id]').value,nm=row.querySelector('[name=v_name]').value.trim();
  if(idv&&nm){var rm=b2.querySelector('[data-vremoved]'),cur=rm.getAttribute('data-n');rm.setAttribute('data-n',cur?cur+'|'+nm:nm);rm.textContent='Akan dihapus saat disimpan: '+rm.getAttribute('data-n').split('|').join(', ');}
  row.parentNode.removeChild(row);
  if(!l2.querySelector('.vrow')){newRow(b2);}
  vstate(b2);}
});
document.addEventListener('input',function(e){var b=e.target.closest?e.target.closest('[data-vbox]'):null;if(b){vstate(b);}});
document.addEventListener('submit',function(e){var f=e.target;if(!f||!f.getAttribute||!f.getAttribute('data-confirm')){return;}if(f.getAttribute('data-armed')==='1'){return;}e.preventDefault();var b=f.querySelector('button[type=submit]');if(!b){return;}var t=b.textContent;f.setAttribute('data-armed','1');b.textContent='Yakin? Tekan sekali lagi';setTimeout(function(){f.removeAttribute('data-armed');b.textContent=t;},6000);},true);
document.addEventListener('click',function(e){var b=e.target.closest?e.target.closest('[data-eye]'):null;if(!b){return;}e.preventDefault();var i=b.parentNode.querySelector('input');if(!i){return;}var show=i.type==='password';i.type=show?'text':'password';b.setAttribute('aria-pressed',show?'true':'false');b.setAttribute('aria-label',show?'Sembunyikan password':'Tampilkan password');});
function pwcheck(f){var ul=f.querySelector('[data-pwrules]');if(!ul){return;}var ins=f.querySelectorAll('[data-newpw]');if(!ins.length){return;}var p=ins[0].value,p2=ins.length>1?ins[1].value:'',un=f.querySelector('input[name=username]'),u=(un?un.value:ul.getAttribute('data-username')||'').trim().toLowerCase();
 var st={len:p.length>=8,mix:/[A-Za-z]/.test(p)&&/[0-9]/.test(p),user:p.length>0&&(!u||p.trim().toLowerCase()!==u),same:p.length>0&&p===p2};
 var li=ul.querySelectorAll('li');for(var i=0;i<li.length;i++){var k=li[i].getAttribute('data-r'),ok=st[k];li[i].className=ok?'ok':(p.length?'bad':'');}}
document.addEventListener('input',function(e){var t=e.target;if(t&&t.form&&(t.hasAttribute('data-newpw')||t.name==='username')){pwcheck(t.form);}});
document.addEventListener('submit',function(e){var f=e.target;if(!f||!f.querySelector){return;}var ins=f.querySelectorAll('[data-newpw]');if(!ins.length||!ins[0].value&&!ins[0].required){return;}pwcheck(f);var bad=f.querySelector('[data-pwrules] li:not(.ok)');if(bad){e.preventDefault();e.stopImmediatePropagation();var d=f.querySelector('details.pwopt');if(d){d.open=true;}bad.className='bad';ins[0].focus();}},true);
document.addEventListener('click',function(e){var b=e.target.closest?e.target.closest('[data-back]'):null;if(!b){return;}e.preventDefault();var p=b.getAttribute('data-back')||'/';try{window.top.location.href=p;}catch(x){}});
var boxes=document.querySelectorAll('[data-vbox]');for(var k=0;k<boxes.length;k++){vstate(boxes[k]);}
function vsel(s){var w=s.parentNode?s.parentNode.querySelector('[data-vsel]'):null;if(!w){return;}var im=w.querySelectorAll('img'),i;for(i=0;i<im.length;i++){im[i].hidden=(im[i].getAttribute('data-v')!==s.value);}}
document.addEventListener('change',function(e){var s=e.target;if(s&&s.tagName==='SELECT'&&s.name==='variant'){vsel(s);}
 if(s&&s.type==='file'&&s.closest&&s.closest('.vph')){var box=s.closest('.vph').querySelector('.vph-img'),f=s.files&&s.files[0];if(f&&window.URL&&URL.createObjectURL){var im2=document.createElement('img');im2.alt='';im2.src=URL.createObjectURL(f);box.innerHTML='';box.appendChild(im2);}}});
var sels=document.querySelectorAll('select[name=variant]');for(var si=0;si<sels.length;si++){vsel(sels[si]);}
function galGo(t,i){var w=t.clientWidth||1,max=t.children.length-1;i=Math.max(0,Math.min(max,i));try{t.scrollTo({left:i*w,behavior:'smooth'});}catch(x){t.scrollLeft=i*w;}}
function galMark(g){var t=g.querySelector('[data-gtrack]'),ds=g.querySelectorAll('.gdot'),w=t.clientWidth||1,i=Math.round(t.scrollLeft/w),kk;for(kk=0;kk<ds.length;kk++){ds[kk].className='gdot'+(kk===i?' on':'');}}
var gals=document.querySelectorAll('[data-gal]');for(var gi=0;gi<gals.length;gi++){(function(g){var t=g.querySelector('[data-gtrack]');if(!t){return;}t.addEventListener('scroll',function(){galMark(g);},{passive:true});t.addEventListener('keydown',function(ev){var cur=Math.round(t.scrollLeft/(t.clientWidth||1));if(ev.key==='ArrowRight'){galGo(t,cur+1);}else if(ev.key==='ArrowLeft'){galGo(t,cur-1);}});})(gals[gi]);}
document.addEventListener('click',function(e){var n=e.target.closest?e.target.closest('[data-gnav],[data-gdot],[data-goslide]'):null;if(!n){return;}
 var g=n.hasAttribute('data-goslide')?document.querySelector('[data-gal]'):n.closest('[data-gal]');if(!g){return;}var t=g.querySelector('[data-gtrack]'),w=t.clientWidth||1,cur=Math.round(t.scrollLeft/w);
 if(n.hasAttribute('data-gnav')){galGo(t,cur+parseInt(n.getAttribute('data-gnav'),10));}
 else if(n.hasAttribute('data-gdot')){galGo(t,parseInt(n.getAttribute('data-gdot'),10));}
 else{galGo(t,parseInt(n.getAttribute('data-goslide'),10));try{g.scrollIntoView({behavior:'smooth',block:'nearest'});}catch(x){}}});
})();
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
            nav += link('/settings', 'Pengaturan', 'Atur', path.startswith('/settings'))
        nav += link('/account', 'Akun', 'Akun', path.startswith('/account'))
        right = ('<span class="who"><a class="nm-user" href="/account">' + esc(u['username']) + '</a><span class="tag">'
                 + esc(ROLES.get(u['role'], u['role'])) + '</span></span>' + form(r, '/logout', '', 'Keluar'))
    with db() as c:
        back = get_setting(c, 'back_path', BACK_DEFAULT)
        app_name = get_setting(c, 'app_name', '') or DEFAULT_APP_NAME
    head = ('<header' + (' class="hasnav' + (' many' if u['role'] == 'admin' else '') + '"' if u else '') + '><h2 class="brand">' + esc(app_name) + '</h2><nav>' + nav
            + '</nav><div class="right">' + right + '</div></header>')
    title_html = '' if toolbar else '<h1>' + esc(title) + '</h1>'
    return HTMLResponse('<!doctype html><html lang="id"><head><meta charset="utf-8">'
                        '<meta name="viewport" content="width=device-width,initial-scale=1">'
                        '<title>' + esc(title) + ' - ' + esc(app_name) + '</title><style>' + CSS + '</style>' + HEAD_JS + '</head><body>'
                        '<div class="stick">' + back_strip(back) + head + toolbar + '</div>'
                        '<main class="' + width + '">' + title_html + content + '</main>'
                        '<footer class="foot">' + esc(app_name) + ' v' + APP_VERSION + '</footer>'
                        '<script>' + SCRIPT + '</script></body></html>')
# ---------------------------------------------------------------- halaman kesalahan
def error_page(request, status, message):
    msg = esc(message)
    extra = '<a class="btn" href="/login">Login</a> ' if status == 401 else ''
    body = ('<div class="card"><p><b>' + msg + '</b></p><p>' + extra
            + '<button type="button" class="btn alt" onclick="history.back()">Kembali</button> '
            '<a class="btn" href="/">Ke halaman utama</a></p></div>')
    try:
        resp = page(request, 'Terjadi masalah', body)
        resp.status_code = status
        return resp
    except Exception:
        return HTMLResponse('<!doctype html><meta charset="utf-8"><title>Terjadi masalah</title><p>' + msg
                            + '</p><p><a href="/">Kembali</a></p>', status_code=status)
_STD_ERR = {404: 'Halaman atau data tidak ditemukan.', 405: 'Aksi ini tidak dikenali.'}
@app.exception_handler(StarletteHTTPException)
async def http_error(request, exc):
    detail = exc.detail if isinstance(exc.detail, str) else 'Terjadi kesalahan.'
    if exc.status_code in _STD_ERR and detail in ('Not Found', 'Method Not Allowed', ''):
        detail = _STD_ERR[exc.status_code]
    return error_page(request, exc.status_code, detail)
@app.exception_handler(RequestValidationError)
async def validation_error(request, exc):
    return error_page(request, 422, 'Isian formulir belum lengkap atau tidak sesuai. Tekan Kembali, lalu periksa kolom yang wajib diisi.')
@app.exception_handler(Exception)
async def server_error(request, exc):
    return error_page(request, 500, 'Terjadi kesalahan di server. Coba lagi. Jika terus berulang, periksa log aplikasi.')
# ---------------------------------------------------------------- login
@app.get('/setup')
def setup(r: Request):
    with db() as c:
        count = c.execute('SELECT COUNT(*) FROM users').fetchone()[0]
    if count:
        return go('/login')
    fields = field('username', 'Username admin', 'admin') + new_pw_field('password', 'Password') + pw_rules()
    ha = ha_identity(r)
    note = ('<p class="muted">Akun admin ini otomatis terhubung dengan akun Home Assistant Anda (' + esc(ha['display'])
            + '), jadi berikutnya Anda langsung masuk tanpa mengetik password.</p>') if ha else ''
    return page(r, 'Buat Admin Pertama', '<div class="card">' + form(r, '/setup', fields, 'Buat Admin') + note + '</div>')
@app.post('/setup')
def setup_post(r: Request, username: str = Form(...), password: str = Form(...), csrf_value: str = Form(..., alias='csrf')):
    check_csrf(r, csrf_value)
    if len(username.strip()) < 3:
        raise HTTPException(400, 'Username minimal 3 karakter')
    check_new_password(password, username=username)
    ha = ha_identity(r)
    with db() as c:
        begin(c)
        if c.execute('SELECT COUNT(*) FROM users').fetchone()[0] != 0:
            raise HTTPException(403, 'Admin sudah dibuat')
        c.execute('INSERT INTO users(username,password,role,ha_id,ha_name) VALUES(?,?,?,?,?)',
                  (username.strip(), hash_password(password), 'admin', ha['id'] if ha else None, ha['display'] if ha else None))
    return go('/login')
@app.get('/login')
def login(r: Request):
    ha = ha_identity(r)
    if ha and not r.session.get('ha_off'):
        if current_user(r):
            return go('/')
        return go('/ha/join')
    top = ''
    if ha:
        top = ('<div class="card habox"><p>Anda membuka aplikasi ini dari Home Assistant sebagai <b>' + esc(ha['display']) + '</b>.</p>'
               + form(r, '/ha/login', '', 'Masuk dengan akun Home Assistant') + '</div>'
               '<p class="muted">Atau masuk dengan username dan password Inventory Control:</p>')
    fields = (field('username', 'Username', extra=' autocomplete="username"')
              + field('password', 'Password', kind='password', extra=' autocomplete="current-password"'))
    return page(r, 'Login', top + '<div class="card">' + form(r, '/login', fields, 'Masuk') + '</div>'
                + ('' if ha else '<p class="muted">Belum punya akun? Buka aplikasi ini dari dalam Home Assistant untuk mendaftar otomatis, '
                   'atau minta admin membuatkan akun.</p>'))
@app.post('/login')
def login_post(r: Request, username: str = Form(...), password: str = Form(...), csrf_value: str = Form(..., alias='csrf')):
    check_csrf(r, csrf_value)
    key = throttle_key(r, username)
    throttle_check(key)
    with db() as c:
        u = c.execute('SELECT * FROM users WHERE username=?', (username,)).fetchone()
    if not u or not verify_password(password, u['password']):
        throttle_fail(key)
        raise HTTPException(401, 'Username atau password salah')
    throttle_ok(key)
    login_session(r, u)
    return go('/')
@app.post('/logout')
def logout(r: Request, csrf_value: str = Form(..., alias='csrf')):
    check_csrf(r, csrf_value)
    r.session.clear()
    if ha_identity(r):
        r.session['ha_off'] = 1          # jangan langsung masuk lagi otomatis setelah menekan Keluar
    return go('/login')
# ---------------------------------------------------------------- akun sendiri
def password_problem(pw, username=''):
    """Syarat password: minimal 8 karakter, berisi huruf dan angka, tidak sama dengan username."""
    pw = pw or ''
    if len(pw) < 8:
        return 'Password minimal 8 karakter'
    if len(pw) > 128:
        return 'Password maksimal 128 karakter'
    if not _re.search(r'[A-Za-z]', pw) or not _re.search(r'[0-9]', pw):
        return 'Password harus berisi huruf dan angka'
    if username and pw.strip().lower() == username.strip().lower():
        return 'Password tidak boleh sama dengan username'
    return ''
def check_new_password(pw, pw2=None, username=''):
    msg = password_problem(pw, username)
    if msg:
        raise HTTPException(400, msg)
    if pw2 is not None and pw != pw2:
        raise HTTPException(400, 'Password baru dan ulangannya tidak sama')
@app.get('/account')
def account(r: Request, ok: str = ''):
    u = require(r)
    ha = ha_identity(r)
    hp = has_password(u)
    fields = ((field('old_password', 'Password saat ini', kind='password', extra=' autocomplete="current-password"') if hp else '')
              + new_pw_field('new_password', 'Password baru')
              + new_pw_field('new_password2', 'Ulangi password baru') + pw_rules(u['username'], confirm=True))
    msgs = {'1': 'Password berhasil disimpan.', 'ha1': 'Akun Home Assistant berhasil dihubungkan.', 'ha0': 'Akun Home Assistant sudah diputus.'}
    msg = '<div class="card"><b>' + esc(msgs[ok]) + '</b></div>' if ok in msgs else ''
    info = ('<div class="card"><p>Username: <b>' + esc(u['username']) + '</b></p><p>Hak akses: <span class="tag">'
            + esc(ROLES.get(u['role'], u['role'])) + '</span></p></div>')
    if u['ha_id']:
        hab = ('<p>Akun Home Assistant: <span class="tag ok">terhubung</span> ' + esc(u['ha_name'] or '') + '</p>'
               '<p class="muted">Saat dibuka dari Home Assistant, Anda langsung masuk tanpa mengetik password.</p>')
        if hp:
            hab += form(r, '/account/ha/unlink', '', 'Putuskan dari akun Home Assistant', confirm='1')
        else:
            hab += '<p class="muted">Buat password dulu di bawah jika ingin memutus hubungan ini.</p>'
    elif ha:
        hab = ('<p>Akun Home Assistant: <span class="tag">belum terhubung</span></p>'
               + form(r, '/account/ha/link', '', 'Hubungkan dengan ' + ha['display']))
    else:
        hab = ('<p>Akun Home Assistant: <span class="tag">belum terhubung</span></p>'
               '<p class="muted">Buka aplikasi ini dari dalam Home Assistant untuk menghubungkannya.</p>')
    info += '<div class="card"><h3>Login lewat Home Assistant</h3>' + hab + '</div>'
    title = 'Ganti password' if hp else 'Buat password'
    note = ('Setelah diganti, perangkat lain yang sedang login akan keluar otomatis.' if hp else
            'Akun ini belum punya password karena dibuat lewat Home Assistant. Buat password jika ingin bisa login '
            'tanpa Home Assistant (misalnya lewat alamat port 8090).')
    return page(r, 'Akun saya', msg + info + '<div class="card"><h3>' + title + '</h3>' + form(r, '/account/password', fields, title)
                + '<p class="muted">' + note + '</p></div>')
@app.post('/account/password')
def account_password(r: Request, old_password: str = Form(''), new_password: str = Form(''), new_password2: str = Form(''),
                     csrf_value: str = Form(..., alias='csrf')):
    u = require(r)
    check_csrf(r, csrf_value)
    key = 'pw|' + str(u['id'])
    throttle_check(key)
    if has_password(u):
        if not verify_password(old_password, u['password']):
            throttle_fail(key)
            raise HTTPException(400, 'Password saat ini salah')
        if new_password == old_password:
            raise HTTPException(400, 'Password baru tidak boleh sama dengan yang lama')
    throttle_ok(key)
    check_new_password(new_password, new_password2, u['username'])
    with db() as c:
        begin(c)
        c.execute('UPDATE users SET password=?, pwv=pwv+1 WHERE id=?', (hash_password(new_password), u['id']))
        pwv = c.execute('SELECT pwv FROM users WHERE id=?', (u['id'],)).fetchone()[0]
    r.session['pwv'] = pwv
    return go('/account?ok=1')

# ---------------------------------------------------------------- daftar / hubungkan lewat Home Assistant
USERNAME_RE = _re.compile(r'[A-Za-z0-9 ._-]{3,40}')
def suggest_username(c, ha):
    base = _re.sub(r'[^A-Za-z0-9._-]+', '', (ha['name'] or '').strip()) or _re.sub(r'[^A-Za-z0-9 ._-]+', '', ha['display']).strip()
    base = (base or 'warga')[:34]
    if len(base) < 3:
        base = (base + 'warga')[:34]
    cand, n = base, 2
    while c.execute('SELECT 1 FROM users WHERE lower(username)=lower(?)', (cand,)).fetchone():
        cand, n = base + str(n), n + 1
    return cand
def need_ha(r):
    ha = ha_identity(r)
    if not ha:
        raise HTTPException(403, 'Halaman ini hanya bisa dibuka dari dalam Home Assistant (menu samping atau tombol di Dashboard).')
    return ha
@app.get('/ha/join')
def ha_join(r: Request):
    ha = need_ha(r)
    r.session.pop('ha_off', None)
    if current_user(r):
        return go('/')
    with db() as c:
        if not c.execute('SELECT COUNT(*) FROM users').fetchone()[0]:
            return go('/setup')
        sug = suggest_username(c, ha)
    reg = (field('username', 'Username (dipakai sebagai nama peminjam)', sug, extra=' maxlength="40" '
                 'title="3-40 karakter: huruf, angka, spasi, titik, garis bawah, atau strip"')
           + '<details class="pwopt"><summary>Buat password juga (boleh dilewati)</summary>'
             '<p class="muted">Password hanya diperlukan jika ingin login tanpa Home Assistant. Bisa dibuat nanti lewat menu Akun.</p>'
           + new_pw_field('password', 'Password', required=False) + new_pw_field('password2', 'Ulangi password', required=False)
           + pw_rules(sug, confirm=True) + '</details>')
    link = (field('username', 'Username Inventory Control', extra=' autocomplete="username"')
            + field('password', 'Password', kind='password', extra=' autocomplete="current-password"'))
    content = ('<div class="card habox"><p>Halo, <b>' + esc(ha['display']) + '</b>. Akun Home Assistant Anda belum terhubung ke aplikasi ini.</p>'
               '<p class="muted">Cukup sekali. Setelah itu, setiap kali dibuka dari Home Assistant Anda langsung masuk, dan setiap peminjaman tercatat atas nama Anda.</p></div>'
               '<div class="card"><h3>Warga baru: daftar</h3>' + form(r, '/ha/join', reg, 'Daftar')
               + '<p class="muted">Akun baru berperan <b>Warga</b>: bisa melihat barang, mengajukan pinjaman, dan melihat pinjamannya sendiri. '
                 'Hanya admin yang bisa mengubah hak akses.</p></div>'
               '<div class="card"><h3>Sudah punya akun Inventory Control?</h3>'
               '<p class="muted">Masukkan username dan password akun itu sekali saja untuk menghubungkannya (misalnya akun admin).</p>'
               + form(r, '/ha/link', link, 'Hubungkan akun') + '</div>')
    return page(r, 'Masuk lewat Home Assistant', content)
@app.post('/ha/join')
def ha_join_post(r: Request, username: str = Form(...), password: str = Form(''), password2: str = Form(''),
                 csrf_value: str = Form(..., alias='csrf')):
    ha = need_ha(r)
    check_csrf(r, csrf_value)
    username = ' '.join((username or '').split())
    if not USERNAME_RE.fullmatch(username):
        raise HTTPException(400, 'Username harus 3-40 karakter: huruf, angka, spasi, titik, garis bawah, atau strip')
    if password or password2:
        check_new_password(password, password2, username)
        saved = hash_password(password)
    else:
        saved = NO_PASSWORD
    with db() as c:
        begin(c)
        if not c.execute('SELECT COUNT(*) FROM users').fetchone()[0]:
            raise HTTPException(409, 'Admin belum dibuat. Buat admin pertama dulu.')
        if c.execute('SELECT 1 FROM users WHERE ha_id=?', (ha['id'],)).fetchone():
            raise HTTPException(409, 'Akun Home Assistant ini sudah terhubung. Muat ulang halaman.')
        if c.execute('SELECT 1 FROM users WHERE lower(username)=lower(?)', (username,)).fetchone():
            raise HTTPException(409, 'Username "' + username + '" sudah dipakai. Tekan Kembali lalu pilih username lain.')
        uid = c.execute('INSERT INTO users(username,password,role,ha_id,ha_name) VALUES(?,?,?,?,?)',
                        (username, saved, 'borrower', ha['id'], ha['display'])).lastrowid
        u = c.execute('SELECT * FROM users WHERE id=?', (uid,)).fetchone()
    login_session(r, u, ha['id'])
    return go('/')
def link_ha(c, u, ha):
    if u['ha_id'] and u['ha_id'] != ha['id']:
        raise HTTPException(409, 'Akun ini sudah terhubung dengan akun Home Assistant lain. Minta admin memutusnya dulu.')
    other = c.execute('SELECT username FROM users WHERE ha_id=? AND id<>?', (ha['id'], u['id'])).fetchone()
    if other:
        raise HTTPException(409, 'Akun Home Assistant ini sudah terhubung ke akun "' + other['username'] + '".')
    c.execute('UPDATE users SET ha_id=?, ha_name=? WHERE id=?', (ha['id'], ha['display'], u['id']))
@app.post('/ha/link')
def ha_link_post(r: Request, username: str = Form(...), password: str = Form(...), csrf_value: str = Form(..., alias='csrf')):
    ha = need_ha(r)
    check_csrf(r, csrf_value)
    key = throttle_key(r, username)
    throttle_check(key)
    with db() as c:
        begin(c)
        u = c.execute('SELECT * FROM users WHERE username=?', (username,)).fetchone()
        if not u or not verify_password(password, u['password']):
            throttle_fail(key)
            raise HTTPException(401, 'Username atau password salah')
        link_ha(c, u, ha)
    throttle_ok(key)
    login_session(r, u, ha['id'])
    return go('/')
@app.post('/ha/login')
def ha_login_post(r: Request, csrf_value: str = Form(..., alias='csrf')):
    need_ha(r)
    check_csrf(r, csrf_value)
    r.session.pop('ha_off', None)
    return go('/' if current_user(r) else '/ha/join')
@app.post('/account/ha/link')
def account_ha_link(r: Request, csrf_value: str = Form(..., alias='csrf')):
    u = require(r)
    ha = need_ha(r)
    check_csrf(r, csrf_value)
    with db() as c:
        begin(c)
        u = c.execute('SELECT * FROM users WHERE id=?', (u['id'],)).fetchone()
        link_ha(c, u, ha)
    r.session['ha'] = ha['id']
    return go('/account?ok=ha1')
@app.post('/account/ha/unlink')
def account_ha_unlink(r: Request, csrf_value: str = Form(..., alias='csrf')):
    u = require(r)
    check_csrf(r, csrf_value)
    if not has_password(u):
        raise HTTPException(400, 'Buat password dulu lewat menu Akun, supaya akun ini tetap bisa dipakai setelah diputus.')
    with db() as c:
        c.execute('UPDATE users SET ha_id=NULL, ha_name=NULL WHERE id=?', (u['id'],))
    r.session.pop('ha', None)
    if ha_identity(r):
        r.session['ha_off'] = 1
    return go('/account?ok=ha0')
# ---------------------------------------------------------------- daftar barang
def is_late(status, due, today):
    return status in ('approved', 'return_requested') and bool(due) and due < today
def initial(name):
    """Huruf pertama nama barang, dipakai sebagai gambar pengganti jika belum ada foto."""
    name = (name or '').strip()
    return esc(name[0].upper() if name else '?')
def cat_tag(cl, key):
    return '<span class="tag">' + esc(cl.get(key, cl.get(FALLBACK_CAT, 'Lainnya'))) + '</span>'
def group_name(gm, key):
    return gm[key]['name'] if key in gm else str(key)
def tab_label(name):
    m = _re.match(r'(?i)inventory\s+(.+)', name)
    if m:
        return '<span class="long">Inventory </span>' + esc(m.group(1))
    return esc(name)
def home_url(**kw):
    kw = dict((k, val) for k, val in kw.items() if val)
    return '/' + ('?' + urlencode(kw) if kw else '')
def item_card(i, hs, today, gm, cl, vs):
    iid = str(i['id'])
    avail = i['qty'] - i['held']
    late = any(is_late(h['status'], h['due'], today) for h in hs)
    cover = next((v for v in vs if v['photo']), None)
    if i['photo']:
        ph = '<img loading="lazy" alt="" src="/photo/' + iid + '">'
    elif cover:
        ph = '<img loading="lazy" alt="" src="/vphoto/' + str(cover['id']) + '">'
    else:
        ph = '<span class="ic">' + initial(i['name']) + '</span>'
    hold_html = ''
    for h in hs:
        line = (esc(h['who']) + (' [' + esc(h['vname']) + ']' if h['vname'] else '') + ' - ' + esc(h['location']) + ' x' + str(h['qty'])
                + ' (' + esc(STATUS.get(h['status'], h['status'])) + ', batas ' + esc(fmt_date(h['due'])) + ')')
        if is_late(h['status'], h['due'], today):
            line += ' <span class="late">TERLAMBAT</span>'
        hold_html += '<div class="muted">&#8627; ' + line + '</div>'
    brand = '<div class="muted">Merek: ' + esc(i['brand']) + '</div>' if i['brand'] else ''
    var_html = ''
    if vs:
        var_html = '<div class="vts">' + ''.join('<span class="vt">' + esc(v['name']) + ' ' + str(v['qty'] - v['held']) + '/' + str(v['qty']) + '</span>' for v in vs) + '</div>'
    stock = ('<b class="stock' + (' zero' if avail <= 0 else '') + '">Tersedia: ' + str(avail)
             + ' dari ' + str(i['qty']) + '</b>' + (' <span class="late">TERLAMBAT</span>' if late else ''))
    return ('<div class="it"><a class="ph" href="/item/' + iid + '" aria-label="' + esc(i['name']) + '">' + ph + '</a>'
            + '<div class="bd">'
            + '<div class="c1"><a class="nm" href="/item/' + iid + '">' + esc(i['name']) + '</a>'
            + '<div class="meta"><span class="code">' + esc(i['code']) + '</span></div></div>'
            + '<div class="c2 opt"><div class="tags"><span class="tag">' + esc(group_name(gm, i['owner_type'])) + '</span> '
            + cat_tag(cl, i['category']) + '</div>' + brand + var_html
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
        return go('/ha/join' if (ha_identity(r) and not r.session.get('ha_off')) else '/login')
    today = datetime.date.today().isoformat()
    if v in VIEWS:
        r.session['v'] = v
    view = r.session.get('v', 'besar')
    if view not in VIEWS:
        view = 'besar'
    q = clean(q, 80)
    holders, vmap = {}, {}
    with db() as c:
        glist, gm = get_groups(c)
        cl = cat_labels(c)
        jenis = jenis if jenis in gm else ''
        hits = [k for k, label in cl.items() if q.lower() in label.lower() or q.lower() == k.lower()] if q else []
        def fetch(with_cat):
            sql = ('SELECT i.*, COALESCE((SELECT SUM(l.qty) FROM loans l WHERE l.item_id=i.id AND l.status IN '
                   + ACTIVE_SQL + '),0) AS held FROM items i WHERE 1=1')
            params = []
            if jenis:
                sql += ' AND i.owner_type=?'
                params.append(jenis)
            if q:
                cond = 'i.name LIKE ? OR i.code LIKE ? OR i.location LIKE ? OR i.brand LIKE ? OR i.id IN (SELECT item_id FROM item_variants WHERE deleted=0 AND name LIKE ?)'
                params += ['%' + q + '%'] * 5
                if with_cat:
                    cond += ' OR i.category IN (' + ','.join('?' * len(hits)) + ')'
                    params += hits
                sql += ' AND (' + cond + ')'
            return c.execute(sql + ' ORDER BY i.id DESC', params).fetchall()
        rows = fetch(False)
        if not rows and hits:          # kategori hanya cadangan: "piring" cukup mencari nama, "dapur" mencari kategori
            rows = fetch(True)
        for vr in c.execute('SELECT v.*, COALESCE((SELECT SUM(l.qty) FROM loans l WHERE l.variant_id=v.id AND l.status IN '
                            + ACTIVE_SQL + '),0) AS held FROM item_variants v WHERE v.deleted=0 ORDER BY v.id'):
            vmap.setdefault(vr['item_id'], []).append(vr)
        if is_staff(u):
            for h in c.execute('SELECT l.item_id,l.qty,l.status,l.due,l.location,vv.name AS vname,COALESCE(l.borrower,u.username) AS who '
                               'FROM loans l JOIN users u ON u.id=l.user_id LEFT JOIN item_variants vv ON vv.id=l.variant_id '
                               'WHERE l.status IN ' + ACTIVE_SQL + ' ORDER BY l.id'):
                holders.setdefault(h['item_id'], []).append(h)
    def tab(label, key):
        on = ' class="on"' if key == jenis else ''
        return '<a href="' + esc(home_url(jenis=key, q=q)) + '"' + on + '>' + label + '</a>'
    def vtab(key):
        on = ' class="on"' if key == view else ''
        return '<a href="' + esc(home_url(v=key, jenis=jenis, q=q)) + '"' + on + '>' + esc(VIEWS[key]) + '</a>'
    toolbar = ('<div class="toolbar"><h1>Daftar Inventaris</h1>'
               + ('<a class="btn add" href="/item/new">+ Tambah<span class="long"> Barang</span></a>' if is_staff(u) else '')
               + '<div class="seg tabs">' + tab('Semua', '') + ''.join(tab(tab_label(g['name']), g['gkey']) for g in glist) + '</div>'
               + '<form class="search" method="get" action="/"><input type="search" name="q" placeholder="Cari nama, kode, kategori, varian, lokasi" value="' + esc(q) + '">'
               + ('<input type="hidden" name="jenis" value="' + esc(jenis) + '">' if jenis else '')
               + '<button type="submit">Cari</button></form>'
               + '<div class="seg views">' + ''.join(vtab(k) for k in VIEWS) + '</div></div>')
    content = '<p class="muted">' + str(len(rows)) + ' barang' + (' - hasil pencarian "' + esc(q) + '"' if q else '') + '</p>'
    if rows:
        content += '<div class="items ' + view + '">' + ''.join(
            item_card(i, holders.get(i['id'], []), today, gm, cl, vmap.get(i['id'], [])) for i in rows) + '</div>'
    else:
        content += '<div class="card">Belum ada barang yang cocok.</div>'
    return page(r, 'Daftar Inventaris', content, toolbar=toolbar, width='wide')
def editor(r, i=None):
    u = current_user(r)
    admin = bool(u) and u['role'] == 'admin'
    with db() as c:
        glist, gm = get_groups(c)
        cl = cat_labels(c)
        vs = variants_for(c, i['id']) if i else []
    def val(k, default=''):
        return i[k] if i and i[k] is not None else default
    gopts = dict((g['gkey'], g['name']) for g in glist)
    cat_options = dict([('', 'Otomatis (disarankan)')] + list(cl.items()))
    note = ('<p class="muted">Kode barang: <span class="code">' + esc(i['code']) + '</span> (dibuat otomatis, tidak berubah)</p>'
            if i else '<p class="muted">Kode barang dibuat otomatis setelah disimpan.</p>')
    fields = (note + field('name', 'Nama barang', val('name'))
              + '<label>Spesifikasi / deskripsi (boleh kosong)<textarea name="spec">' + esc(val('spec')) + '</textarea></label>'
              + field('brand', 'Merek/model (boleh kosong)', val('brand'), required=False)
              + select_field('owner_type', 'Masuk ke inventory', gopts, val('owner_type', glist[0]['gkey'] if glist else ''))
              + select_field('category', 'Kategori', cat_options, val('category', ''))
              + field('new_category', 'Atau tulis kategori baru (boleh kosong)', '', required=False, extra=' maxlength="40" placeholder="contoh: Alat Taman"')
              + '<div data-qtywrap="1">' + num_field('qty', 'Jumlah (otomatis jika ada varian)', val('qty', 1), 1, 100000) + '</div>'
              + variant_block(vs, admin)
              + field('location', 'Lokasi simpan (boleh kosong)', '' if val('location') == 'Belum diisi' else val('location'), required=False))
    if admin:
        price_val = rupiah(i['price'])[3:] if i and i['price'] is not None else ''
        if vs and i and (i['price'] is not None or i['buy_date']):
            fields += ('<div class="oldnote"><b>Harga lama di barang (belum dipindah ke varian)</b><br>'
                       'Tanggal beli: ' + (esc(fmt_date(i['buy_date'])) if i['buy_date'] else 'belum diisi')
                       + ' | Harga beli: ' + (rupiah(i['price']) if i['price'] is not None else 'belum diisi') + '<br>'
                       '<span class="muted">Harga dan tanggal beli kini diisi di baris varian di atas. '
                       'Centang kotak di bawah lalu Simpan jika catatan lama ini sudah tidak diperlukan.</span>'
                       '<label><input type="checkbox" name="clear_old" value="1"> Hapus catatan harga lama saat disimpan</label></div>')
        fields += ('<div data-pricewrap="1"' + (' style="display:none"' if vs else '') + '>'
                   + date_field('buy_date', 'Tanggal pembelian (boleh kosong)', val('buy_date'), required=False)
                   + '<label>Harga beli, Rupiah (boleh kosong)<input name="price" type="text" inputmode="numeric" '
                     'placeholder="contoh: 1.500.000" value="' + esc(price_val) + '"></label></div>')
    fields += photo_field('photo', 'Foto (maks 2 MB)')
    action = '/item/' + str(i['id']) + '/save' if i else '/item/save'
    extra = ''
    if i and admin:
        extra = ('<div class="card"><h3>Hapus barang</h3><p class="muted">Barang yang belum pernah dipinjam bisa dihapus permanen. '
                 'Barang yang sudah punya riwayat pinjaman tidak bisa dihapus supaya riwayatnya tetap utuh.</p>'
                 + form(r, '/item/' + str(i['id']) + '/delete', '', 'Hapus barang', confirm='1').replace('<button type="submit">', '<button type="submit" class="danger">') + '</div>')
    return page(r, 'Form Barang', '<div class="card">' + form(r, action, fields, 'Simpan', True) + '</div>' + extra, width='mid')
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
async def save_item(r, csrf_value, name, brand, location, spec, photo, owner_type, qty, category, new_category,
                    buy_date, price, v_id, v_name, v_qty, v_price, v_date, v_row, clear_old, iid=None):
    u = require(r, staff=True)
    check_csrf(r, csrf_value)
    is_admin = u['role'] == 'admin'
    name, brand = clean(name), clean(brand)
    location = clean(location) or 'Belum diisi'
    spec = (spec or '').strip()[:1000]
    if not name:
        raise HTTPException(400, 'Nama barang wajib diisi')
    category = (category or '').strip()
    new_category = clean(new_category, 40)
    # foto varian: kolom file bernama vp_<kode baris>, kotak centang hapus foto bernama vd_<kode baris>
    fd = await r.form()
    tokens = list(v_row) if v_row else ['r%d' % k for k in range(len(v_id))]
    uploads, total_bytes, delphoto = {}, 0, set()
    for tok in tokens:
        if not VTOKEN_RE.fullmatch(tok):
            continue
        up = fd.get('vp_' + tok)
        if up is not None and not isinstance(up, str) and getattr(up, 'filename', ''):
            im = await read_image(up, ITEM_PHOTO_MAX)
            if im:
                total_bytes += len(im[0])
                if total_bytes > VARIANT_PHOTOS_TOTAL_MAX:
                    raise HTTPException(413, 'Total foto varian terlalu besar (maksimal 20 MB sekali simpan)')
                uploads[tok] = im
        if fd.get('vd_' + tok):
            delphoto.add(tok)
    vrows = collect_variant_rows(v_id, v_name, v_qty, v_price, v_date, v_row, is_admin, set(uploads))
    # tanggal & harga hanya diproses untuk admin; tim tidak bisa mengisi atau mengubahnya
    bd = parse_buy_date(buy_date) if is_admin else None
    pr = parse_price(price) if is_admin else None
    img = await read_image(photo, ITEM_PHOTO_MAX)
    written, trash = [], []
    try:
        with db() as c:
            begin(c)
            glist, gm = get_groups(c)
            if owner_type not in gm:
                raise HTTPException(400, 'Pilihan inventory tidak valid')
            cl = cat_labels(c)
            cat = None
            if new_category:
                cat = ensure_category(c, new_category)
            elif category:
                if category not in cl:
                    raise HTTPException(400, 'Kategori tidak valid')
                cat = category
            if cat is None:
                cat = detect_category(c, name, spec)
            tmap = {}
            if iid is None:
                if vrows:
                    qty_final = sum(row['qty'] for row in vrows)
                    if qty_final < 1:
                        raise HTTPException(400, 'Jumlah total varian minimal 1')
                else:
                    qty_final = parse_int(qty, 1, 100000, 'Jumlah')
                try:
                    # barang yang memakai varian mencatat harga dan tanggal beli di variannya
                    iid, _code = insert_item(c, name, brand, location, spec, owner_type, gm[owner_type]['code'], qty_final, cat,
                                             None if vrows else bd, None if vrows else pr)
                except sqlite3.IntegrityError:
                    raise HTTPException(409, 'Kode barang bentrok, coba simpan ulang')
                if vrows:
                    total, tmap, tr = sync_variants(c, iid, vrows)
                    trash += tr
            else:
                if not c.execute('SELECT id FROM items WHERE id=?', (iid,)).fetchone():
                    raise HTTPException(404)
                total, tmap, tr = sync_variants(c, iid, vrows)
                trash += tr
                if vrows:
                    qty_final = total
                    if qty_final < 1:
                        raise HTTPException(400, 'Jumlah total varian minimal 1')
                else:
                    qty_final = parse_int(qty, 1, 100000, 'Jumlah')
                    held = held_item(c, iid)
                    if qty_final < held:
                        raise HTTPException(409, 'Jumlah total tidak boleh di bawah jumlah yang sedang dipinjam (' + str(held) + ')')
                c.execute('UPDATE items SET name=?,brand=?,location=?,spec=?,owner_type=?,qty=?,category=? WHERE id=?',
                          (name, brand, location, spec, owner_type, qty_final, cat, iid))
                if is_admin and not vrows:
                    c.execute('UPDATE items SET buy_date=?,price=? WHERE id=?', (bd, pr, iid))
                elif is_admin and clear_old:
                    c.execute('UPDATE items SET buy_date=NULL,price=NULL WHERE id=?', (iid,))
            for row in vrows:
                vid2 = tmap[row['token']]
                old = c.execute('SELECT photo FROM item_variants WHERE id=?', (vid2,)).fetchone()['photo']
                up = uploads.get(row['token'])
                if up:
                    nm = write_image('v_', up)
                    written.append(nm)
                    c.execute('UPDATE item_variants SET photo=? WHERE id=?', (nm, vid2))
                    if old:
                        trash.append(old)
                elif row['token'] in delphoto and old:
                    c.execute('UPDATE item_variants SET photo=NULL WHERE id=?', (vid2,))
                    trash.append(old)
            if img:
                old_item = c.execute('SELECT photo FROM items WHERE id=?', (iid,)).fetchone()['photo']
                nm = write_image('', img)
                written.append(nm)
                c.execute('UPDATE items SET photo=? WHERE id=?', (nm, iid))
                if old_item:
                    trash.append(old_item)
    except BaseException:
        for nm in written:
            unlink_photo(nm)
        raise
    for nm in trash:
        unlink_photo(nm)
    return go('/item/' + str(iid))
@app.post('/item/save')
async def create_item(r: Request, csrf_value: str = Form(..., alias='csrf'), name: str = Form(...),
                      brand: str = Form(''), location: str = Form(''), spec: str = Form(''),
                      owner_type: str = Form(''), qty: str = Form('1'), category: str = Form(''),
                      new_category: str = Form(''), buy_date: str = Form(''), price: str = Form(''),
                      v_id: List[str] = Form([]), v_name: List[str] = Form([]), v_qty: List[str] = Form([]),
                      v_price: List[str] = Form([]), v_date: List[str] = Form([]), v_row: List[str] = Form([]),
                      clear_old: str = Form(''), photo: UploadFile = File(None)):
    return await save_item(r, csrf_value, name, brand, location, spec, photo, owner_type, qty, category, new_category,
                           buy_date, price, v_id, v_name, v_qty, v_price, v_date, v_row, clear_old)
@app.post('/item/{item_id}/save')
async def update_item(r: Request, item_id: int, csrf_value: str = Form(..., alias='csrf'), name: str = Form(...),
                      brand: str = Form(''), location: str = Form(''), spec: str = Form(''),
                      owner_type: str = Form(''), qty: str = Form('1'), category: str = Form(''),
                      new_category: str = Form(''), buy_date: str = Form(''), price: str = Form(''),
                      v_id: List[str] = Form([]), v_name: List[str] = Form([]), v_qty: List[str] = Form([]),
                      v_price: List[str] = Form([]), v_date: List[str] = Form([]), v_row: List[str] = Form([]),
                      clear_old: str = Form(''), photo: UploadFile = File(None)):
    return await save_item(r, csrf_value, name, brand, location, spec, photo, owner_type, qty, category, new_category,
                           buy_date, price, v_id, v_name, v_qty, v_price, v_date, v_row, clear_old, item_id)
@app.post('/item/{item_id}/delete')
def item_delete(r: Request, item_id: int, csrf_value: str = Form(..., alias='csrf')):
    require(r, admin=True)
    check_csrf(r, csrf_value)
    photo_name = None
    with db() as c:
        begin(c)
        i = c.execute('SELECT * FROM items WHERE id=?', (item_id,)).fetchone()
        if not i:
            raise HTTPException(404)
        if c.execute('SELECT 1 FROM loans WHERE item_id=?', (item_id,)).fetchone():
            raise HTTPException(409, 'Barang ini sudah punya riwayat pinjaman sehingga tidak bisa dihapus, supaya riwayatnya tetap utuh. Anda masih bisa mengubah nama atau jumlahnya lewat Edit barang.')
        vph = [x['photo'] for x in c.execute('SELECT photo FROM item_variants WHERE item_id=?', (item_id,)).fetchall()]
        c.execute('DELETE FROM item_variants WHERE item_id=?', (item_id,))
        c.execute('DELETE FROM items WHERE id=?', (item_id,))
        photo_name = i['photo']
    for nm in [photo_name] + vph:
        unlink_photo(nm)
    return go('/')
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
@app.get('/loanphoto/{loan_id}')
def loan_photo(r: Request, loan_id: int):
    u = require(r)
    with db() as c:
        l = c.execute('SELECT user_id, photo FROM loans WHERE id=?', (loan_id,)).fetchone()
    if not l or not l['photo']:
        raise HTTPException(404)
    if not (is_staff(u) or l['user_id'] == u['id']):
        raise HTTPException(403, 'Tidak diizinkan')
    path = DATA / 'photos' / Path(l['photo']).name
    if not path.exists():
        raise HTTPException(404)
    return FileResponse(path)
@app.get('/vphoto/{vid}')
def variant_photo(r: Request, vid: int):
    require(r)
    with db() as c:
        v = c.execute('SELECT photo FROM item_variants WHERE id=? AND deleted=0', (vid,)).fetchone()
    if not v or not v['photo']:
        raise HTTPException(404)
    path = DATA / 'photos' / Path(v['photo']).name
    if not path.exists():
        raise HTTPException(404)
    return FileResponse(path)
# ---------------------------------------------------------------- varian (halaman detail)
@app.post('/variant/{vid}/save')
def variant_save(r: Request, vid: int, name: str = Form(...), qty: str = Form('1'), csrf_value: str = Form(..., alias='csrf')):
    require(r, staff=True)
    check_csrf(r, csrf_value)
    name = clean(name, 80)
    if not name:
        raise HTTPException(400, 'Nama varian wajib diisi')
    q = parse_int(qty, 0, 100000, 'Jumlah')
    with db() as c:
        begin(c)
        v = c.execute('SELECT * FROM item_variants WHERE id=? AND deleted=0', (vid,)).fetchone()
        if not v:
            raise HTTPException(404)
        if c.execute('SELECT 1 FROM item_variants WHERE item_id=? AND deleted=0 AND lower(name)=lower(?) AND id<>?', (v['item_id'], name, vid)).fetchone():
            raise HTTPException(409, 'Varian "' + name + '" sudah ada di barang ini')
        held = held_variant(c, vid)
        if q < held:
            raise HTTPException(409, 'Jumlah varian tidak boleh di bawah jumlah yang sedang dipinjam (' + str(held) + ')')
        c.execute('UPDATE item_variants SET name=?, qty=? WHERE id=?', (name, q, vid))
        recalc_item_qty(c, v['item_id'])
    return go('/item/' + str(v['item_id']))
@app.post('/variant/{vid}/delete')
def variant_delete(r: Request, vid: int, csrf_value: str = Form(..., alias='csrf')):
    require(r, staff=True)
    check_csrf(r, csrf_value)
    with db() as c:
        begin(c)
        v = c.execute('SELECT * FROM item_variants WHERE id=? AND deleted=0', (vid,)).fetchone()
        if not v:
            raise HTTPException(404)
        held = held_variant(c, vid)
        if held:
            raise HTTPException(409, 'Varian "' + v['name'] + '" masih dipinjam (' + str(held) + '), tidak bisa dihapus. Kembalikan dulu.')
        if c.execute('SELECT 1 FROM loans WHERE variant_id=?', (vid,)).fetchone():
            c.execute('UPDATE item_variants SET deleted=1, qty=0, photo=NULL WHERE id=?', (vid,))
        else:
            c.execute('DELETE FROM item_variants WHERE id=?', (vid,))
        if c.execute('SELECT COUNT(*) FROM item_variants WHERE item_id=? AND deleted=0', (v['item_id'],)).fetchone()[0]:
            recalc_item_qty(c, v['item_id'])
        else:
            c.execute('UPDATE items SET qty=1 WHERE id=?', (v['item_id'],))
    unlink_photo(v['photo'])
    return go('/item/' + str(v['item_id']))
@app.post('/item/{item_id}/variants/add')
def variants_add(r: Request, item_id: int, name: str = Form(...), qty: str = Form('1'), csrf_value: str = Form(..., alias='csrf')):
    require(r, staff=True)
    check_csrf(r, csrf_value)
    name = clean(name, 80)
    if not name:
        raise HTTPException(400, 'Nama varian wajib diisi')
    q = parse_int(qty, 0, 100000, 'Jumlah')
    with db() as c:
        begin(c)
        if not c.execute('SELECT id FROM items WHERE id=?', (item_id,)).fetchone():
            raise HTTPException(404)
        add_variants(c, item_id, [(name, q)])
    return go('/item/' + str(item_id))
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
def create_loan(c, item_id, variant_id, user_id, borrower, location, qty, start, due, note, status):
    """Buat pinjaman. Memeriksa stok barang (dan stok varian bila barang punya varian)."""
    begin(c)
    item = c.execute('SELECT * FROM items WHERE id=?', (item_id,)).fetchone()
    if not item:
        raise HTTPException(404)
    vs = c.execute('SELECT * FROM item_variants WHERE item_id=? AND deleted=0', (item_id,)).fetchall()
    vid = None
    if vs:
        vm = dict((v['id'], v) for v in vs)
        try:
            vid = int(str(variant_id).strip())
        except ValueError:
            raise HTTPException(400, 'Pilih varian barang yang dipinjam')
        if vid not in vm:
            raise HTTPException(400, 'Varian tidak valid')
        vavail = vm[vid]['qty'] - held_variant(c, vid)
        if qty > vavail:
            raise HTTPException(409, 'Stok varian "' + vm[vid]['name'] + '" tersedia hanya ' + str(vavail))
    avail = item['qty'] - held_item(c, item_id)
    if qty > avail:
        raise HTTPException(409, 'Stok tersedia hanya ' + str(avail))
    return c.execute('INSERT INTO loans(item_id,variant_id,user_id,borrower,location,qty,start,due,note,status,returned,lost) VALUES(?,?,?,?,?,?,?,?,?,?,?,0)',
                     (item_id, vid, user_id, borrower, location, qty, start, due, note, status, '')).lastrowid
def loan_form_fields(vrows, avail, record):
    """Kolom form peminjaman (ajukan / catat langsung)."""
    td = datetime.date.today().isoformat()
    out = ''
    if record:
        out += field('borrower', 'Nama peminjam')
    if vrows:
        opts = dict((str(v['id']), v['name'] + ' (tersedia ' + str(v['qty'] - v['held']) + ')') for v in vrows if v['qty'] - v['held'] > 0)
        thumbs = ''.join('<img class="vsel-ph" data-v="' + str(v['id']) + '" src="/vphoto/' + str(v['id']) + '" alt="" hidden>'
                         for v in vrows if v['photo'] and v['qty'] - v['held'] > 0)
        out += select_field('variant', 'Varian yang dipinjam', opts, next(iter(opts), '')).replace(
            '</select></label>', '</select><span class="vsel-imgs" data-vsel="1">' + thumbs + '</span></label>')
        maxq = max(v['qty'] - v['held'] for v in vrows)
    else:
        maxq = avail
    out += num_field('qty', 'Jumlah dipinjam', 1, 1, max(maxq, 1))
    if not record:
        out += field('borrower', 'Nama peminjam (boleh kosong, bawaan: nama akun Anda)', '', required=False, extra=' maxlength="80"')
    out += field('location', 'Rumah / lokasi ' + ('barang saat ini' if record else 'penggunaan (contoh: A12)'))
    out += date_field('start', 'Tanggal pinjam', td) + date_field('due', 'Target kembali', td)
    out += field('note', ('Catatan' if record else 'Keperluan') + ' (boleh kosong)', '', required=False)
    out += photo_field('loan_photo', 'Foto barang + peminjam (boleh kosong, maks 8 MB)')
    return out
def gallery_html(slides):
    # Galeri geser: foto barang lalu foto tiap varian. Setiap slide = (alamat, keterangan, id varian atau None).
    parts = []
    for k, (src, cap, vid) in enumerate(slides):
        parts.append('<div class="gs"><img src="' + esc(src) + '" alt="' + esc(cap) + '"' + ('' if k == 0 else ' loading="lazy"') + '>'
                     + ('<span class="gcap">' + esc(cap) + '</span>' if vid is not None else '') + '</div>')
    nav = ''
    if len(slides) > 1:
        nav = ('<button type="button" class="gnav gprev" data-gnav="-1" aria-label="Foto sebelumnya">&#8249;</button>'
               '<button type="button" class="gnav gnext" data-gnav="1" aria-label="Foto berikutnya">&#8250;</button>'
               '<div class="gdots">' + ''.join('<button type="button" class="gdot' + (' on' if k == 0 else '') + '" data-gdot="' + str(k)
                                               + '" aria-label="Foto ' + str(k + 1) + '"></button>' for k in range(len(slides))) + '</div>')
    return '<div class="dph gal" data-gal="1"><div class="gtrack" data-gtrack="1" tabindex="0">' + ''.join(parts) + '</div>' + nav + '</div>'
@app.get('/item/{item_id}')
def detail(r: Request, item_id: int):
    u = require(r)
    today = datetime.date.today().isoformat()
    with db() as c:
        i = c.execute('SELECT * FROM items WHERE id=?', (item_id,)).fetchone()
        if not i:
            raise HTTPException(404)
        glist, gm = get_groups(c)
        cl = cat_labels(c)
        vrows = variants_for(c, item_id)
        rows = c.execute('SELECT l.*, v.name AS vname, COALESCE(l.borrower,u.username) AS who FROM loans l JOIN users u ON u.id=l.user_id '
                         'LEFT JOIN item_variants v ON v.id=l.variant_id WHERE l.item_id=? ORDER BY l.id DESC', (item_id,)).fetchall()
    held = sum(l['qty'] for l in rows if l['status'] in ACTIVE)
    avail = i['qty'] - held
    slides = []
    if i['photo']:
        slides.append(('/photo/' + str(item_id), i['name'], None))
    for v in vrows:
        if v['photo']:
            slides.append(('/vphoto/' + str(v['id']), v['name'], v['id']))
    slide_of = dict((sl[2], k) for k, sl in enumerate(slides) if sl[2] is not None)
    if slides:
        dph_html = gallery_html(slides)
    else:
        dph_html = '<div class="dph"><span class="ic">' + initial(i['name']) + '</span></div>'
    info = ('<h2>' + esc(i['name']) + '</h2>'
            + '<p><span class="code">' + esc(i['code']) + '</span> <span class="tag">'
            + esc(group_name(gm, i['owner_type'])) + '</span> ' + cat_tag(cl, i['category']) + '</p>'
            + ('<p>Merek: ' + esc(i['brand']) + '</p>' if i['brand'] else '')
            + ('<p>Spesifikasi: ' + esc(i['spec']) + '</p>' if i['spec'] else '')
            + '<p>Disimpan di: ' + esc(i['location']) + '</p>'
            + '<p><b>Tersedia: ' + str(avail) + ' dari ' + str(i['qty']) + '</b></p>')
    if vrows:
        vis = ''
        for v in vrows:
            th = '<img src="/vphoto/' + str(v['id']) + '" alt="">' if v['photo'] else '<span>' + initial(v['name']) + '</span>'
            money = ''
            if u['role'] == 'admin':
                parts = []
                if v['price'] is not None:
                    parts.append(rupiah(v['price']) + ' / unit')
                if v['buy_date']:
                    parts.append('beli ' + fmt_date(v['buy_date']))
                if parts:
                    money = '<span class="vmeta">' + esc(' | '.join(parts)) + '</span>'
            body = ('<span class="vth">' + th + '</span><span class="vinfo"><b class="vnm">' + esc(v['name']) + '</b>'
                    '<span class="vst">Tersedia ' + str(v['qty'] - v['held']) + ' dari ' + str(v['qty']) + '</span>' + money + '</span>')
            if v['id'] in slide_of:
                vis += '<button type="button" class="vi" data-goslide="' + str(slide_of[v['id']]) + '">' + body + '</button>'
            else:
                vis += '<div class="vi">' + body + '</div>'
        info += '<p><b>Varian</b></p><div class="vis">' + vis + '</div>'
    if u['role'] == 'admin' and not vrows:
        info += ('<p class="muted">Tanggal beli: ' + (esc(fmt_date(i['buy_date'])) if i['buy_date'] else 'belum diisi')
                 + ' | Harga beli: ' + (rupiah(i['price']) if i['price'] is not None else 'belum diisi') + '</p>')
    elif u['role'] == 'admin' and (i['price'] is not None or i['buy_date']):
        info += ('<p class="muted">Harga lama di barang (belum dipindah ke varian): tanggal beli '
                 + (esc(fmt_date(i['buy_date'])) if i['buy_date'] else 'belum diisi') + ' | harga beli '
                 + (rupiah(i['price']) if i['price'] is not None else 'belum diisi') + '</p>')
    if is_staff(u):
        info += '<a class="btn" href="/item/' + str(item_id) + '/edit">Edit barang</a> '
    info += '<a class="btn alt" href="/">Kembali ke daftar</a>'
    can_loan = (avail > 0) and (not vrows or any(v['qty'] - v['held'] > 0 for v in vrows))
    if can_loan:
        info += ('<details open><summary>Ajukan peminjaman</summary>'
                 + form(r, '/item/' + str(item_id) + '/request', loan_form_fields(vrows, avail, False), 'Ajukan pinjam', True) + '</details>')
        if u['role'] == 'admin':
            info += ('<details><summary>Catat pinjaman langsung (admin)</summary>'
                     + form(r, '/item/' + str(item_id) + '/record', loan_form_fields(vrows, avail, True), 'Catat sebagai sedang dipinjam', True) + '</details>')
    else:
        info += '<p class="muted">Semua stok sedang dipinjam.</p>'
    content = '<div class="card"><div class="detail">' + dph_html + '<div class="info">' + info + '</div></div></div>'
    if is_staff(u):
        vm = ''
        for v in vrows:
            vf = ('<div class="row2">' + field('name', 'Nama varian', v['name'], extra=' maxlength="80"') + num_field('qty', 'Jumlah', v['qty'], 0, 100000) + '</div>')
            vm += ('<div class="card"><span class="muted">Dipinjam ' + str(v['held']) + ' dari ' + str(v['qty']) + '</span>'
                   + form(r, '/variant/' + str(v['id']) + '/save', vf, 'Simpan varian')
                   + form(r, '/variant/' + str(v['id']) + '/delete', '', 'Hapus varian').replace('<button type="submit">', '<button type="submit" class="danger">') + '</div>')
        addf = ('<div class="row2">' + field('name', 'Nama varian baru', extra=' maxlength="80" placeholder="contoh: Baterai 6.0Ah"')
                + num_field('qty', 'Jumlah', 1, 0, 100000) + '</div>')
        content += ('<details><summary>Kelola varian' + (' (' + str(len(vrows)) + ')' if vrows else '') + '</summary>' + vm
                    + '<p class="muted">Foto, harga beli, dan tanggal beli varian diatur lewat Edit barang.</p><div class="card"><b>Tambah varian</b>' + form(r, '/item/' + str(item_id) + '/variants/add', addf, 'Tambah varian') + '</div></details>')
    visible = rows if is_staff(u) else [l for l in rows if l['user_id'] == u['id']]
    content += '<h3>' + ('Riwayat dan posisi barang' if is_staff(u) else 'Pinjaman Anda untuk barang ini') + '</h3>'
    if not visible:
        content += '<div class="card muted">Belum ada riwayat.</div>'
    for l in visible:
        line = (esc(l['who']) + (' [' + esc(l['vname']) + ']' if l['vname'] else '') + ' - ' + esc(l['location']) + ' x' + str(l['qty'])
                + ' | ' + esc(fmt_date(l['start'])) + ' &rarr; ' + esc(fmt_date(l['due'])) + ' | ' + esc(STATUS.get(l['status'], l['status'])))
        if is_late(l['status'], l['due'], today):
            line += ' <span class="late">TERLAMBAT</span>'
        if l['returned']:
            line += ' | kembali ' + esc(fmt_date(l['returned']))
        if l['lost']:
            line += ' | hilang/rusak ' + str(l['lost'])
        if l['note']:
            line += '<br><span class="muted">' + esc(l['note']) + '</span>'
        if l['photo']:
            line += '<a href="/loanphoto/' + str(l['id']) + '"><img class="lp" loading="lazy" alt="Foto peminjaman" src="/loanphoto/' + str(l['id']) + '"></a>'
        content += '<div class="card">' + line + loan_actions(r, u, l) + '</div>'
    return page(r, 'Detail Barang', content, width='mid')
@app.post('/item/{item_id}/request')
async def request_loan(r: Request, item_id: int, start: str = Form(''), due: str = Form(''), location: str = Form(...),
                       qty: str = Form('1'), note: str = Form(''), variant: str = Form(''), borrower: str = Form(''),
                       loan_photo: UploadFile = File(None), csrf_value: str = Form(..., alias='csrf')):
    u = require(r)
    check_csrf(r, csrf_value)
    start, due = parse_dates(start, due)
    qty = parse_int(qty, 1, 100000, 'Jumlah')
    location = clean(location)
    if not location:
        raise HTTPException(400, 'Rumah / lokasi wajib diisi')
    img = await read_image(loan_photo, LOAN_PHOTO_MAX)
    who = clean(borrower, 80) or u['username']
    with db() as c:
        lid = create_loan(c, item_id, variant, u['id'], who, location, qty, start, due, clean(note, 300), 'pending')
        if img:
            c.execute('UPDATE loans SET photo=? WHERE id=?', (write_image('loan_', img), lid))
    return go('/item/' + str(item_id))
@app.post('/item/{item_id}/record')
async def record_loan(r: Request, item_id: int, borrower: str = Form(...), start: str = Form(''), due: str = Form(''),
                      location: str = Form(...), qty: str = Form('1'), note: str = Form(''), variant: str = Form(''),
                      loan_photo: UploadFile = File(None), csrf_value: str = Form(..., alias='csrf')):
    u = require(r, admin=True)
    check_csrf(r, csrf_value)
    start, due = parse_dates(start, due)
    qty = parse_int(qty, 1, 100000, 'Jumlah')
    borrower, location = clean(borrower, 80), clean(location)
    if not borrower or not location:
        raise HTTPException(400, 'Nama peminjam dan lokasi wajib diisi')
    img = await read_image(loan_photo, LOAN_PHOTO_MAX)
    with db() as c:
        lid = create_loan(c, item_id, variant, u['id'], borrower, location, qty, start, due, clean(note, 300), 'approved')
        if img:
            c.execute('UPDATE loans SET photo=? WHERE id=?', (write_image('loan_', img), lid))
    return go('/item/' + str(item_id))
@app.get('/loans')
def loans(r: Request):
    u = require(r)
    today = datetime.date.today().isoformat()
    sql = ('SELECT l.*,i.name,i.code,vv.name AS vname,COALESCE(l.borrower,u.username) AS who FROM loans l '
           'JOIN items i ON i.id=l.item_id JOIN users u ON u.id=l.user_id LEFT JOIN item_variants vv ON vv.id=l.variant_id ')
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
               '<th>Mulai</th><th>Target</th><th>Status</th><th>Foto</th><th>Aksi</th></tr></thead><tbody>')
        for l in items:
            st = esc(STATUS.get(l['status'], l['status']))
            if is_late(l['status'], l['due'], today):
                st += ' <span class="late">TERLAMBAT</span>'
            if l['lost']:
                st += ' (hilang/rusak ' + str(l['lost']) + ')'
            lph = ('<a href="/loanphoto/' + str(l['id']) + '"><img class="lt" loading="lazy" alt="Foto peminjaman" src="/loanphoto/' + str(l['id']) + '"></a>'
                   if l['photo'] else '')
            out += ('<tr><td data-l="Barang"><span><a href="/item/' + str(l['item_id']) + '">' + esc(l['name']) + '</a>'
                    + (' <span class="vt">' + esc(l['vname']) + '</span>' if l['vname'] else '')
                    + '<br><span class="muted">' + esc(l['code']) + '</span></span></td>'
                    + '<td data-l="Peminjam">' + esc(l['who']) + '</td>'
                    + '<td data-l="Lokasi">' + esc(l['location']) + '</td>'
                    + '<td data-l="Jumlah">' + str(l['qty']) + '</td>'
                    + '<td data-l="Mulai">' + esc(fmt_date(l['start'])) + '</td>'
                    + '<td data-l="Target">' + esc(fmt_date(l['due'])) + '</td>'
                    + '<td data-l="Status"><span>' + st + '</span></td>'
                    + '<td data-l="Foto" class="fo">' + lph + '</td>'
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
        begin(c)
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
                if l['variant_id']:
                    c.execute('UPDATE item_variants SET qty=qty-? WHERE id=?', (n_lost, l['variant_id']))
        else:
            c.execute('UPDATE loans SET status=? WHERE id=?', (new, loan_id))
    return go('/loans')
# ---------------------------------------------------------------- pengguna
@app.get('/users')
def users(r: Request):
    me = require(r, admin=True)
    with db() as c:
        rows = c.execute('SELECT id,username,role,ha_id,ha_name,password FROM users ORDER BY id').fetchall()
    fields = (field('username', 'Username baru') + new_pw_field('password', 'Password') + pw_rules()
              + select_field('role', 'Hak akses', ROLES, 'borrower'))
    content = '<div class="card"><h3>Tambah pengguna</h3>' + form(r, '/users', fields, 'Tambah pengguna') + '</div><h3>Daftar pengguna</h3>'
    for x in rows:
        tag = '<span class="tag">' + esc(ROLES.get(x['role'], x['role'])) + '</span>'
        if x['ha_id']:
            tag += ' <span class="tag ok" title="Masuk otomatis lewat Home Assistant">HA: ' + esc(x['ha_name'] or 'terhubung') + '</span>'
        if not has_password(x):
            tag += ' <span class="tag">tanpa password</span>'
        if x['id'] == me['id']:
            content += '<div class="card">' + esc(x['username']) + ' ' + tag + ' (akun Anda. Ganti password lewat menu Akun)</div>'
        else:
            uid = str(x['id'])
            pwf = new_pw_field('new_password', 'Password baru') + pw_rules(x['username'])
            content += ('<div class="card">' + esc(x['username']) + ' ' + tag
                        + form(r, '/users/' + uid + '/role', select_field('role', 'Hak akses', ROLES, x['role']), 'Ubah hak akses')
                        + '<details><summary>Reset password</summary>' + form(r, '/users/' + uid + '/password', pwf, 'Reset password')
                        + '<p class="muted">Pengguna ini akan keluar dari semua perangkat dan harus login dengan password baru.</p></details>'
                        + ('<details><summary>Putuskan akun Home Assistant</summary><p class="muted">Pengguna ini tidak lagi masuk otomatis '
                           'lewat Home Assistant. Lain kali ia membuka aplikasi dari Home Assistant, ia bisa mendaftar atau menghubungkan akun lagi.</p>'
                           + form(r, '/users/' + uid + '/ha-unlink', '', 'Putuskan', confirm='1') + '</details>' if x['ha_id'] else '')
                        + '<details><summary>Hapus pengguna</summary><p class="muted">Hanya pengguna yang belum pernah meminjam yang bisa dihapus.</p>'
                        + form(r, '/users/' + uid + '/delete', '', 'Hapus pengguna', confirm='1').replace('<button type="submit">', '<button type="submit" class="danger">')
                        + '</details></div>')
    return page(r, 'Pengguna', content)
@app.post('/users')
def add_user(r: Request, username: str = Form(...), password: str = Form(...), role: str = Form(...), csrf_value: str = Form(..., alias='csrf')):
    require(r, admin=True)
    check_csrf(r, csrf_value)
    if len(username.strip()) < 3 or role not in ROLES:
        raise HTTPException(400, 'Data pengguna tidak valid')
    check_new_password(password, username=username)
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
@app.post('/users/{user_id}/password')
def reset_password(r: Request, user_id: int, new_password: str = Form(''), csrf_value: str = Form(..., alias='csrf')):
    me = require(r, admin=True)
    check_csrf(r, csrf_value)
    if user_id == me['id']:
        raise HTTPException(400, 'Untuk mengganti password akun sendiri, pakai menu Akun')
    with db() as c:
        begin(c)
        target = c.execute('SELECT id, username FROM users WHERE id=?', (user_id,)).fetchone()
        if not target:
            raise HTTPException(404)
        check_new_password(new_password, username=target['username'])
        c.execute('UPDATE users SET password=?, pwv=pwv+1 WHERE id=?', (hash_password(new_password), user_id))
    return go('/users')
@app.post('/users/{user_id}/ha-unlink')
def user_ha_unlink(r: Request, user_id: int, csrf_value: str = Form(..., alias='csrf')):
    require(r, admin=True)
    check_csrf(r, csrf_value)
    with db() as c:
        begin(c)
        if not c.execute('SELECT id FROM users WHERE id=?', (user_id,)).fetchone():
            raise HTTPException(404)
        c.execute('UPDATE users SET ha_id=NULL, ha_name=NULL, pwv=pwv+1 WHERE id=?', (user_id,))
    return go('/users')
@app.post('/users/{user_id}/delete')
def delete_user(r: Request, user_id: int, csrf_value: str = Form(..., alias='csrf')):
    me = require(r, admin=True)
    check_csrf(r, csrf_value)
    if user_id == me['id']:
        raise HTTPException(400, 'Akun yang sedang dipakai tidak bisa dihapus')
    with db() as c:
        begin(c)
        if not c.execute('SELECT id FROM users WHERE id=?', (user_id,)).fetchone():
            raise HTTPException(404)
        if c.execute('SELECT 1 FROM loans WHERE user_id=?', (user_id,)).fetchone():
            raise HTTPException(409, 'Pengguna ini punya riwayat pinjaman sehingga tidak bisa dihapus. Anda bisa mengganti password atau hak aksesnya.')
        c.execute('DELETE FROM users WHERE id=?', (user_id,))
    return go('/users')
# ---------------------------------------------------------------- pengaturan: inventory (grup) + kategori
def clean_gcode(v):
    code = _re.sub(r'[^A-Z0-9]', '', (v or '').upper())
    if not 2 <= len(code) <= 4:
        raise HTTPException(400, 'Kode inventory harus 2 sampai 4 huruf atau angka (contoh: ZL)')
    return code
def clean_gname(v):
    name = clean(v, 40)
    if not name:
        raise HTTPException(400, 'Nama inventory wajib diisi')
    return name
@app.get('/settings')
def settings(r: Request):
    require(r, admin=True)
    with db() as c:
        glist, gm = get_groups(c)
        gcount = dict((row[0], row[1]) for row in c.execute('SELECT owner_type, COUNT(*) FROM items GROUP BY owner_type'))
        cats = c.execute("SELECT * FROM inv_categories ORDER BY CASE code WHEN 'LNN' THEN 1 ELSE 0 END, name COLLATE NOCASE").fetchall()
        ccount = dict((row[0], row[1]) for row in c.execute('SELECT category, COUNT(*) FROM items GROUP BY category'))
        back = get_setting(c, 'back_path', BACK_DEFAULT)
        app_name = get_setting(c, 'app_name', '') or DEFAULT_APP_NAME
    content = app_section(r, app_name) + back_section(r, back) + ('<h3>Inventory</h3><p class="muted">Tambah inventory sebanyak yang dibutuhkan. Perubahan langsung berlaku, tanpa restart. '
               'Mengubah kode hanya berlaku untuk barang baru. Kode barang lama tidak berubah.</p>')
    for g in glist:
        n = gcount.get(g['gkey'], 0)
        f = '<div class="row2">' + field('name', 'Nama inventory', g['name'], extra=' maxlength="40"') + field('code', 'Kode (2-4 huruf/angka)', g['code'], extra=' maxlength="4"') + '</div>'
        card = ('<div class="card"><span class="muted">' + str(n) + ' barang</span>' + form(r, '/settings/group/' + str(g['id']) + '/save', f, 'Simpan'))
        if n == 0 and len(glist) > 1:
            card += form(r, '/settings/group/' + str(g['id']) + '/delete', '', 'Hapus inventory').replace('<button type="submit">', '<button type="submit" class="danger">')
        else:
            card += '<p class="muted">' + ('Tidak bisa dihapus: masih ada barang.' if n else 'Tidak bisa dihapus: minimal harus ada satu inventory.') + '</p>'
        content += card + '</div>'
    af = '<div class="row2">' + field('name', 'Nama inventory baru', extra=' maxlength="40" placeholder="contoh: Inventory Kantor"') + field('code', 'Kode (2-4 huruf/angka)', extra=' maxlength="4" placeholder="KT"') + '</div>'
    content += '<div class="card"><b>Tambah inventory</b>' + form(r, '/settings/group/add', af, 'Tambah inventory') + '</div>'
    content += ('<h3>Kategori</h3><p class="muted">Kata kunci dipakai untuk menebak kategori dari nama barang (pisahkan dengan koma). '
                'Kategori baru juga bisa ditulis langsung di form barang.</p>')
    for ct in cats:
        n = ccount.get(ct['code'], 0)
        f = '<div class="row2">' + field('name', 'Nama kategori', ct['name'], extra=' maxlength="40"')
        if ct['code'] != FALLBACK_CAT:
            f += field('keywords', 'Kata kunci (pisahkan dengan koma)', ct['keywords'], required=False, extra=' maxlength="400"')
        f += '</div>'
        card = ('<div class="card"><span class="code">' + esc(ct['code']) + '</span> <span class="muted">' + str(n) + ' barang'
                + (' | bawaan' if ct['builtin'] else '') + '</span>' + form(r, '/settings/category/' + esc(ct['code']) + '/save', f, 'Simpan'))
        if not ct['builtin'] and n == 0:
            card += form(r, '/settings/category/' + esc(ct['code']) + '/delete', '', 'Hapus kategori').replace('<button type="submit">', '<button type="submit" class="danger">')
        elif not ct['builtin']:
            card += '<p class="muted">Tidak bisa dihapus: masih dipakai ' + str(n) + ' barang.</p>'
        content += card + '</div>'
    cf = ('<div class="row2">' + field('name', 'Nama kategori baru', extra=' maxlength="40" placeholder="contoh: Alat Taman"')
          + field('keywords', 'Kata kunci (boleh kosong)', '', required=False, extra=' maxlength="400" placeholder="contoh: sekop, cangkul, selang"')
          + field('code', 'Kode (boleh kosong = otomatis)', '', required=False, extra=' maxlength="4"') + '</div>')
    content += '<div class="card"><b>Tambah kategori</b>' + form(r, '/settings/category/add', cf, 'Tambah kategori') + '</div>'
    return page(r, 'Pengaturan', content, width='mid')
@app.post('/settings/appname')
def appname_save(r: Request, app_name: str = Form(''), csrf_value: str = Form(..., alias='csrf')):
    require(r, admin=True)
    check_csrf(r, csrf_value)
    value = clean(app_name, 40)
    with db() as c:
        begin(c)
        c.execute('INSERT OR REPLACE INTO app_settings(k,v) VALUES(?,?)', ('app_name', value))
    return go('/settings')
@app.post('/settings/back')
def back_save(r: Request, back_path: str = Form(''), csrf_value: str = Form(..., alias='csrf')):
    require(r, admin=True)
    check_csrf(r, csrf_value)
    value = clean_back(back_path)
    with db() as c:
        begin(c)
        c.execute('INSERT OR REPLACE INTO app_settings(k,v) VALUES(?,?)', ('back_path', value))
    return go('/settings')
@app.post('/settings/group/add')
def group_add(r: Request, name: str = Form(...), code: str = Form(...), csrf_value: str = Form(..., alias='csrf')):
    require(r, admin=True)
    check_csrf(r, csrf_value)
    name, code = clean_gname(name), clean_gcode(code)
    with db() as c:
        begin(c)
        if c.execute('SELECT 1 FROM inv_groups WHERE code=?', (code,)).fetchone():
            raise HTTPException(409, 'Kode "' + code + '" sudah dipakai inventory lain')
        if c.execute('SELECT 1 FROM inv_groups WHERE lower(name)=lower(?)', (name,)).fetchone():
            raise HTTPException(409, 'Nama inventory "' + name + '" sudah ada')
        pos = c.execute('SELECT COALESCE(MAX(pos),0)+10 FROM inv_groups').fetchone()[0]
        c.execute('INSERT INTO inv_groups(gkey,name,code,pos) VALUES(?,?,?,?)', ('g' + secrets.token_hex(3), name, code, pos))
    return go('/settings')
@app.post('/settings/group/{gid}/save')
def group_save(r: Request, gid: int, name: str = Form(...), code: str = Form(...), csrf_value: str = Form(..., alias='csrf')):
    require(r, admin=True)
    check_csrf(r, csrf_value)
    name, code = clean_gname(name), clean_gcode(code)
    with db() as c:
        begin(c)
        if not c.execute('SELECT 1 FROM inv_groups WHERE id=?', (gid,)).fetchone():
            raise HTTPException(404)
        if c.execute('SELECT 1 FROM inv_groups WHERE code=? AND id<>?', (code, gid)).fetchone():
            raise HTTPException(409, 'Kode "' + code + '" sudah dipakai inventory lain')
        if c.execute('SELECT 1 FROM inv_groups WHERE lower(name)=lower(?) AND id<>?', (name, gid)).fetchone():
            raise HTTPException(409, 'Nama inventory "' + name + '" sudah ada')
        c.execute('UPDATE inv_groups SET name=?, code=? WHERE id=?', (name, code, gid))
    return go('/settings')
@app.post('/settings/group/{gid}/delete')
def group_delete(r: Request, gid: int, csrf_value: str = Form(..., alias='csrf')):
    require(r, admin=True)
    check_csrf(r, csrf_value)
    with db() as c:
        begin(c)
        g = c.execute('SELECT * FROM inv_groups WHERE id=?', (gid,)).fetchone()
        if not g:
            raise HTTPException(404)
        n = c.execute('SELECT COUNT(*) FROM items WHERE owner_type=?', (g['gkey'],)).fetchone()[0]
        if n:
            raise HTTPException(409, 'Inventory ini masih berisi ' + str(n) + ' barang, tidak bisa dihapus')
        if c.execute('SELECT COUNT(*) FROM inv_groups').fetchone()[0] <= 1:
            raise HTTPException(409, 'Minimal harus ada satu inventory')
        c.execute('DELETE FROM inv_groups WHERE id=?', (gid,))
    return go('/settings')
@app.post('/settings/category/add')
def category_add(r: Request, name: str = Form(...), keywords: str = Form(''), code: str = Form(''), csrf_value: str = Form(..., alias='csrf')):
    require(r, admin=True)
    check_csrf(r, csrf_value)
    name = clean(name, 40)
    if not name:
        raise HTTPException(400, 'Nama kategori wajib diisi')
    code = _re.sub(r'[^A-Z0-9]', '', (code or '').upper())
    if code and not 2 <= len(code) <= 4:
        raise HTTPException(400, 'Kode kategori harus 2 sampai 4 huruf atau angka, atau kosongkan agar dibuat otomatis')
    with db() as c:
        begin(c)
        if c.execute('SELECT 1 FROM inv_categories WHERE lower(name)=lower(?)', (name,)).fetchone():
            raise HTTPException(409, 'Kategori "' + name + '" sudah ada')
        if code:
            if c.execute('SELECT 1 FROM inv_categories WHERE code=?', (code,)).fetchone():
                raise HTTPException(409, 'Kode "' + code + '" sudah dipakai kategori lain')
        else:
            code = make_cat_code(c, name)
        pos = c.execute('SELECT COALESCE(MIN(pos),0)-1 FROM inv_categories').fetchone()[0]
        c.execute('INSERT INTO inv_categories(code,name,keywords,builtin,pos) VALUES(?,?,?,0,?)', (code, name, clean(keywords, 400) or _norm(name), pos))
    return go('/settings')
@app.post('/settings/category/{code}/save')
def category_save(r: Request, code: str, name: str = Form(...), keywords: str = Form(None), csrf_value: str = Form(..., alias='csrf')):
    require(r, admin=True)
    check_csrf(r, csrf_value)
    name = clean(name, 40)
    if not name:
        raise HTTPException(400, 'Nama kategori wajib diisi')
    with db() as c:
        begin(c)
        ct = c.execute('SELECT * FROM inv_categories WHERE code=?', (code,)).fetchone()
        if not ct:
            raise HTTPException(404)
        if c.execute('SELECT 1 FROM inv_categories WHERE lower(name)=lower(?) AND code<>?', (name, code)).fetchone():
            raise HTTPException(409, 'Kategori "' + name + '" sudah ada')
        kw = ct['keywords'] if keywords is None else clean(keywords, 400)
        c.execute('UPDATE inv_categories SET name=?, keywords=? WHERE code=?', (name, kw, code))
    return go('/settings')
@app.post('/settings/category/{code}/delete')
def category_delete(r: Request, code: str, csrf_value: str = Form(..., alias='csrf')):
    require(r, admin=True)
    check_csrf(r, csrf_value)
    with db() as c:
        begin(c)
        ct = c.execute('SELECT * FROM inv_categories WHERE code=?', (code,)).fetchone()
        if not ct:
            raise HTTPException(404)
        if ct['builtin']:
            raise HTTPException(409, 'Kategori bawaan tidak bisa dihapus (nama dan kata kuncinya bisa diubah)')
        n = c.execute('SELECT COUNT(*) FROM items WHERE category=?', (code,)).fetchone()[0]
        if n:
            raise HTTPException(409, 'Kategori ini masih dipakai ' + str(n) + ' barang, tidak bisa dihapus')
        c.execute('DELETE FROM inv_categories WHERE code=?', (code,))
    return go('/settings')
# ---------------------------------------------------------------- baris perintah: reset password (lupa password admin)
# Pemakaian di dalam container:  python /app/app.py reset-password NAMA_PENGGUNA [PASSWORD_BARU]
if __name__ == '__main__':
    args = sys.argv[1:]
    if args and args[0] == 'reset-password':
        import getpass
        uname = args[1] if len(args) > 1 else input('Nama pengguna: ')
        newpw = args[2] if len(args) > 2 else getpass.getpass('Password baru (minimal 8 karakter, huruf dan angka): ')
        problem = password_problem(newpw, uname)
        if problem:
            print(problem + '.')
            sys.exit(1)
        with db() as c:
            row = c.execute('SELECT id FROM users WHERE username=?', (uname,)).fetchone()
            if not row:
                print('Pengguna tidak ditemukan: ' + uname)
                sys.exit(1)
            c.execute('UPDATE users SET password=?, pwv=pwv+1 WHERE id=?', (hash_password(newpw), row['id']))
        print('Password pengguna ' + uname + ' berhasil diganti.')
        sys.exit(0)
    print('Pemakaian: python app.py reset-password NAMA_PENGGUNA [PASSWORD_BARU]')
    sys.exit(2)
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
