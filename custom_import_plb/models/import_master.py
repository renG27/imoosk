from odoo import models, fields, api
from odoo.exceptions import ValidationError

# --- PARTNER CUSTOM (Importir/Supplier/PLB) ---
from odoo import api, fields, models, _
from odoo.exceptions import ValidationError

class ImportPartner(models.Model):
    _name = 'import.partner'
    _description = 'Data Partner Ekspor Impor'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _rec_name = 'name'

    name = fields.Char('Nama Perusahaan', required=True, tracking=True)
    address = fields.Text('Alamat Lengkap', required=True)
    
    # Peran (Menentukan field mana yang muncul)
    type = fields.Selection([
        ('importir', 'Importir (Pemilik Barang)'),
        ('supplier', 'Supplier Luar Negeri'),
        ('ppjk', 'PPJK (Jasa Kepabeanan)'),
        ('plb', 'Pengusaha PLB (Gudang)'),
        ('buyer', 'Pembeli / Customer Lokal')
    ], string='Tipe Partner', required=True, default='importir', tracking=True)

    # === 1. IDENTITAS LOKAL (Importir, PLB, PPJK, Buyer) ===
    country_code = fields.Char('Kode Negara (ISO 2)', size=2, default='ID', 
                               help="ID untuk Indonesia, CN untuk China, dll.")
    
    npwp = fields.Char('NPWP (15/16 Digit)', tracking=True)
    nitku = fields.Char('NITKU (22 Digit)', help="Nomor Identitas Tempat Kegiatan Usaha (Pengganti NPWP Cabang)")
    nib = fields.Char('NIB (Nomor Induk Berusaha)')
    
    identitas_type = fields.Selection([
        ('0', 'NPWP 12 Digit'),
        ('1', 'NPWP 10 Digit'),
        ('5', 'NPWP 15 Digit (Standar Baru)')
    ], string='Jenis Identitas Ceisa', default='5')

    # === 2. IDENTITAS KEPABEANAN (Importir, PLB, PPJK) ===
    # Wajib untuk submit dokumen ke CEISA
    customs_registration_no = fields.Char('Nomor Registrasi Kepabeanan (NIK)', tracking=True,
                                          help="Nomor registrasi dari Bea Cukai (NIK Importir/PPJK)")
    
    customs_status = fields.Selection([
        ('active', 'Aktif'),
        ('suspend', 'Suspend / Blokir'),
        ('revoked', 'Dicabut')
    ], string='Status Kepabeanan', default='active', tracking=True,
       help="Jika Suspend, sistem akan memblokir transaksi baru.")

    # === 3. IZIN IMPOR (Khusus Importir) ===
    api_type = fields.Selection([
        ('u', 'API-U (Umum)'),
        ('p', 'API-P (Produsen)'),
        ('t', 'API-T (Terdaftar)'),
        ('k', 'API-K (Khusus)')
    ], string='Jenis API')

    api_number = fields.Char('Nomor API', help="Angka Pengenal Importir")

    # === VALIDASI LOGIC (PYTHON CONSTRAINS) ===
    @api.constrains('type', 'npwp', 'customs_registration_no', 'api_number', 'country_code')
    def _check_requirements(self):
        for rec in self:
            # A. VALIDASI SUPPLIER LUAR NEGERI
            if rec.type == 'supplier':
                if not rec.country_code or rec.country_code == 'ID':
                    raise ValidationError("Untuk Supplier Luar Negeri, Kode Negara wajib diisi dan bukan 'ID' (Indonesia).")

            # B. VALIDASI ENTITAS LOKAL (Importir, PLB, PPJK)
            if rec.type in ['importir', 'plb', 'ppjk']:
                if not rec.npwp:
                    raise ValidationError(f"NPWP Wajib diisi untuk tipe {rec.type}!")
                if not rec.customs_registration_no:
                    raise ValidationError(f"Nomor Registrasi Kepabeanan (NIK) Wajib diisi untuk tipe {rec.type} agar valid di CEISA!")

            # C. VALIDASI KHUSUS IMPORTIR
            if rec.type == 'importir':
                if not rec.api_number or not rec.api_type:
                    raise ValidationError("Data API (Jenis & Nomor) Wajib diisi untuk Importir!")

    @api.onchange('type')
    def _onchange_type(self):
        """ Reset default value based on type """
        if self.type == 'supplier':
            self.country_code = False # Biar user isi manual
        else:
            self.country_code = 'ID'
# --- PRODUK CUSTOM ---
class ImportProduct(models.Model):
    _name = 'import.product'
    _description = 'Master Barang & HS Code'
    _inherit = ['mail.thread']
    
    code = fields.Char('Kode Barang Internal', required=True, index=True)
    name = fields.Char('Uraian Barang (Indonesia)', required=True)
    hs_code = fields.Char('HS Code (8-10 Digit)', required=True)
    
    # Relasi ke referensi satuan
    uom_id = fields.Many2one('import.reference', string='Satuan Default', domain=[('category', '=', 'uom')])
    
    price_estim = fields.Float('Harga Estimasi (Satuan)')

    # >>> NEW: Field tambahan agar sesuai dengan Form View XML
    brand = fields.Char('Merk/Brand')
    lartas = fields.Boolean('Lartas?', default=False, help="Centang jika barang ini terkena aturan Lartas")
    description = fields.Text('Spesifikasi Teknis', help="Deskripsi detail barang untuk keperluan Bea Cukai")

# --- KANTOR PABEAN ---
class ImportOffice(models.Model):
    _name = 'import.office'
    _description = 'Kantor Pabean'
    _rec_name = 'display_name'
    
    code = fields.Char('Kode Kantor', required=True)
    name = fields.Char('Nama Kantor')
    display_name = fields.Char(compute='_compute_name', store=True)

    # >>> NEW: Field tambahan
    address = fields.Text('Alamat Kantor')
    phone = fields.Char('No. Telepon')
    
    @api.depends('code', 'name')
    def _compute_name(self):
        for rec in self: rec.display_name = f"[{rec.code}] {rec.name}"

# --- PELABUHAN ---
class ImportPort(models.Model):
    _name = 'import.port'
    _description = 'Pelabuhan Dunia'
    _rec_name = 'display_name'
    
    code = fields.Char('Kode Pelabuhan', required=True)
    name = fields.Char('Nama Pelabuhan')
    
    # >>> UPDATE: Menggunakan Many2one ke res.country lebih standar daripada Char manual
    country_id = fields.Many2one('res.country', string='Negara')
    
    # Opsi: Jika mau tetap simpan kode negara string manual (legacy), biarkan ini. 
    # Tapi di XML saya pakai country_id. 
    # country_code = fields.Char('Kode Negara') 

    display_name = fields.Char(compute='_compute_name', store=True)

    # >>> NEW: Field flag lokal/internasional (opsional, ada di XML form)
    is_local = fields.Boolean('Pelabuhan Lokal', default=False)

    @api.depends('code', 'name')
    def _compute_name(self):
        for rec in self: rec.display_name = f"[{rec.code}] {rec.name}"

# --- REFERENSI GENERIK ---
class ImportReference(models.Model):
    _name = 'import.reference'
    _description = 'Referensi Umum Ceisa'
    _rec_name = 'name'
    
    category = fields.Selection([
        ('uom', 'Satuan Barang'),
        ('packaging', 'Jenis Kemasan'),
        ('doc_type', 'Jenis Dokumen Pelengkap'),
        ('transport', 'Cara Angkut'),
        ('container', 'Ukuran Kontainer'),
        ('valuta', 'Mata Uang')
    ], string="Kategori", required=True, index=True)
    
    code = fields.Char('Kode Ceisa', required=True)
    name = fields.Char('Uraian', required=True)
    
    # >>> NEW: Field tambahan standar Odoo
    description = fields.Text('Keterangan')
    active = fields.Boolean('Active', default=True) # Agar bisa di-archive kalau sudah tidak dipakai

    required_for_pib = fields.Boolean('Wajib untuk PIB?', default=False, 
                                help="Jika dicentang, Job Order TIDAK BISA CONFIRM sebelum dokumen ini diupload.")
    
    required_for_warehouse = fields.Boolean('Wajib untuk Gudang?', default=False,
                                help="Jika dicentang, Job Order TIDAK BISA RELEASE ke Gudang sebelum dokumen ini ada.")
    
    kemenkeu_alias = fields.Char('Kode/Nama di Web Kemenkeu')
    
    kurs_history_ids = fields.One2many(
        'import.kurs.kemenkeu.line', 
        'valuta_id', 
        string='Riwayat Kurs Pajak',
        domain=[('state', '=', 'confirmed')]
    )
    
    def name_get(self):
        return [(rec.id, f"[{rec.code}] {rec.name}") for rec in self]