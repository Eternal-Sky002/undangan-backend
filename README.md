# Backend Undangan

REST API FastAPI untuk mengelola undangan berdasarkan slug dan RSVP tamu. Aplikasi menggunakan SQLAlchemy, dengan SQLite untuk pengembangan lokal dan PostgreSQL untuk deployment.

## Menjalankan lokal (Windows)

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
uvicorn app.main:app --reload
```

Secara default aplikasi menggunakan file `undangan.db` di folder kerja. Untuk menentukan lokasi database lain, atur `DATABASE_URL` sebelum menjalankan aplikasi:

```powershell
$env:DATABASE_URL = "sqlite:///./undangan.db"
uvicorn app.main:app --reload
```

API tersedia di `http://localhost:8000`, dokumentasi interaktif di `/docs`, dan pemeriksaan status di `/health`. CORS lokal mengizinkan `localhost:5173` dan `127.0.0.1:5173`. Atur `CORS_ORIGINS` untuk origin frontend lain; beberapa origin dipisahkan koma:

```powershell
$env:CORS_ORIGINS = "http://localhost:5173,https://frontend-contoh.onrender.com"
```

## Deploy ke Fly.io

Repository menyertakan `Dockerfile` dan `fly.toml`. Konfigurasi default memakai SQLite pada Fly Volume di `/data`, satu machine di region Singapore (`sin`), dan health check pada `/health`. SQLite pada volume cocok untuk deployment satu machine; volume tidak dibagikan antar-machine dan bukan pengganti backup. Untuk high availability atau scale-out, gunakan PostgreSQL terkelola melalui `DATABASE_URL`.

1. Install Fly CLI, lalu autentikasi:

   ```powershell
   fly auth login
   ```
2. Ubah nilai `app` di `fly.toml` menjadi nama aplikasi Fly yang unik, lalu buat aplikasinya:

   ```powershell
   fly apps create nama-aplikasi-unik
   ```

   Nama pada `fly apps create` harus sama dengan nilai `app` di `fly.toml`.
3. Buat volume pada region yang sama dengan `primary_region`:

   ```powershell
   fly volumes create undangan_data --region sin --size 1
   ```
4. Atur URL frontend untuk CORS dan tautan undangan:

   ```powershell
   fly secrets set CORS_ORIGINS="https://domain-frontend-anda" INVITATION_BASE_URL="https://domain-frontend-anda"
   ```
5. Deploy dan cek status:

   ```powershell
   fly deploy
   fly status
   fly logs
   ```

Setelah deploy, API tersedia di `https://nama-aplikasi-unik.fly.dev`. `undangan.db` lokal tidak ikut masuk ke image; deploy pertama membuat database kosong pada volume. Migrasikan data lokal secara terpisah jika perlu. Untuk memakai PostgreSQL, atur `DATABASE_URL` dengan `fly secrets set DATABASE_URL="..."`, lalu hapus bagian `[[mounts]]` dari `fly.toml` jika volume tidak lagi diperlukan. Jangan simpan kredensial database di repository.

## Deploy ke Render dengan PostgreSQL

Deployment dapat dilakukan manual dari Render Dashboard; tidak perlu Blueprint atau persistent disk. Render Web Service Free memiliki filesystem sementara, jadi SQLite lokal tidak cocok untuk penyimpanan data yang harus bertahan. Gunakan PostgreSQL terkelola seperti Render Postgres atau Neon dan hubungkan melalui `DATABASE_URL`.

1. Siapkan database PostgreSQL di Render atau Neon. Untuk Neon, buat project dan database di Neon Console lalu pilih **Connect** untuk mendapatkan connection string. Pilih pooled connection string yang hostname-nya menyertakan `-pooler`; connection string Neon menyertakan `sslmode=require`.
2. Push repository ke GitHub.
3. Dari Render Dashboard pilih **New +** → **Web Service**, hubungkan repository, lalu pilih plan **Free**. Jika memungkinkan, pilih region yang dekat dengan region database.
4. Atur:
   - Build command: `python -m pip install -r requirements.txt`
   - Start command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
   - Health check path: `/health`
5. Pada pengaturan Environment service, tambahkan `DATABASE_URL`:
   - Render Postgres: gunakan **Internal Database URL** jika Web Service dan database berada dalam akun serta region Render yang sama.
   - Neon: masukkan pooled connection string dari Neon Console.
   
   Simpan sebagai environment variable di Render; jangan menaruh URL/kredensial di Git.
6. Tambahkan `CORS_ORIGINS` dengan origin frontend production, misalnya `https://nama-frontend.onrender.com`, lalu deploy.

Render Postgres internal URL memakai jaringan privat Render. Untuk Neon, Render terhubung melalui endpoint publik Neon; URL harus mengaktifkan TLS seperti connection string bawaan Neon. Aplikasi otomatis mengubah format `postgres://`/`postgresql://` menjadi URL driver Psycopg 3. Saat startup, tabel aplikasi dibuat otomatis jika belum ada.

| Variable | Keterangan |
|---|---|
| `DATABASE_URL` | Lokal default `sqlite:///./undangan.db`; di Render isi dengan Internal Database URL PostgreSQL; pada Fly default ke SQLite di volume persisten `/data`. |
| `CORS_ORIGINS` | Daftar origin frontend, dipisahkan koma. Default lokal: `http://localhost:5173,http://127.0.0.1:5173`. |
| `INVITATION_BASE_URL` | URL dasar frontend untuk tautan dalam ucapan undangan. Default lokal: `http://localhost:5173`; di production isi dengan URL frontend, tanpa slug. |

**Batasan paket:** Free Web Service Render dapat sleep setelah idle dan filesystem lokalnya tidak persisten. Render Postgres Free memiliki batas masa berlaku, jadi cek [dokumentasi Render tentang paket Free](https://render.com/docs/free) sebelum digunakan. Neon menawarkan paket Free yang bukan trial 30 hari, tetapi memiliki batas pemakaian dan compute dapat scale-to-zero setelah idle; periksa [pricing Neon](https://neon.com/pricing) untuk kuota dan ketentuan terkini. Paket Free dari kedua penyedia memiliki batas kapasitas/availability dan tidak boleh dianggap sebagai backup produksi.

`undangan.db` lokal tidak otomatis disalin atau dimigrasikan ke Render Postgres. Tabel kosong akan dibuat saat aplikasi mulai; migrasikan data lokal secara terpisah jika ingin mempertahankannya. Jangan commit database berisi data tamu ke repository.

## Endpoint

| Method | Path | Keterangan |
|---|---|---|
| `POST` | `/api/invitations` | Buat undangan dengan `name` dan `slug` |
| `GET` | `/api/invitations` | Daftar undangan |
| `GET` | `/api/invitations/{slug}` | Ambil detail undangan untuk custom URL |
| `GET` | `/api/invitations/{slug}/message` | Ambil ucapan sebagai teks biasa dengan baris baru, siap disalin |
| `PATCH` | `/api/invitations/{slug}` | Ubah nama atau slug undangan |
| `DELETE` | `/api/invitations/{slug}` | Hapus undangan |
| `POST` | `/api/rsvps` | Buat RSVP |
| `GET` | `/api/rsvps` | Daftar semua RSVP |
| `GET` | `/api/rsvps/{rsvp_id}` | Ambil satu RSVP |
| `PATCH` | `/api/rsvps/{rsvp_id}` | Ubah RSVP |
| `DELETE` | `/api/rsvps/{rsvp_id}` | Hapus RSVP |

Slug harus unik dan hanya boleh berisi huruf kecil, angka, serta tanda hubung (contoh: `alya-bima`). Status kehadiran menerima `yes` atau `no`.

Contoh membuat undangan:

```json
{
  "name": "Alya & Bima",
  "slug": "alya-bima"
}
```

Respons undangan juga menyertakan `invitation_message`, ucapan siap dibagikan dengan tautan lengkap yang dibentuk dari `INVITATION_BASE_URL` dan slug. Nilai ini tersedia pada endpoint daftar, detail, dan perubahan undangan juga.

Contoh mengirim RSVP:

```json
{
  "guest_name": "Nama Tamu",
  "guest_count": 2,
  "attendance": "yes",
  "message": "Selamat menempuh hidup baru!"
}
```

`guest_count` adalah jumlah tamu bertipe integer dan bernilai `1` jika tidak dikirim. Field ini juga dapat diubah melalui `PATCH /api/rsvps/{rsvp_id}` dan dikembalikan pada seluruh respons RSVP.

Frontend dapat mengambil data undangan dengan `GET /api/invitations/{slug}` dan mengelola RSVP secara mandiri melalui `/api/rsvps`. RSVP tidak memiliki relasi ke undangan; membuat, membaca, mengubah, dan menghapus RSVP tidak memerlukan slug undangan. Slug duplikat menghasilkan `409 Conflict`, data tidak ditemukan menghasilkan `404 Not Found`, dan input tidak valid menghasilkan `422 Unprocessable Entity`.

## Tes

Test menggunakan SQLite sementara dan tidak memerlukan database eksternal:

```powershell
python -m pip install -r requirements-dev.txt
python -m pytest
```
