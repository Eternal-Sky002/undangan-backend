# Backend Undangan

REST API FastAPI untuk mengelola undangan berdasarkan slug dan RSVP tamu. Database menggunakan SQLite melalui SQLAlchemy. Untuk deployment Render, database disimpan pada persistent disk agar tidak hilang saat service restart atau deploy ulang.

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

## Deploy ke Render

Repository ini menyediakan [render.yaml](./render.yaml) sebagai Blueprint. File tersebut mengonfigurasi:

- Build command: `python -m pip install -r requirements.txt`
- Start command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
- Health check: `/health`
- Persistent disk 1 GB yang di-mount pada `/var/data`
- SQLite database di `/var/data/undangan.db` melalui `DATABASE_URL=sqlite:////var/data/undangan.db`

Langkah deploy:

1. Push repository ke GitHub.
2. Di Render, pilih **New +** → **Blueprint** dan hubungkan repository.
3. Isi `CORS_ORIGINS` dengan origin frontend production, misalnya `https://nama-frontend.onrender.com`.
4. Deploy dan verifikasi status service pada `/health`.

**Penting:** persistent disk memerlukan tipe service Render berbayar yang mendukung disk; free web service tidak menyediakan persistent disk. Jika menjalankan service tanpa persistent disk, file SQLite di filesystem instance dapat hilang saat restart, deploy, atau perubahan instance. Jangan hapus disk yang terpasang karena file database berada di sana. `DATABASE_URL` di Render harus menunjuk ke path dalam mount disk, bukan lokasi default aplikasi.

Environment variable:

| Variable | Default/lokasi | Keterangan |
|---|---|---|
| `DATABASE_URL` | Lokal: `sqlite:///./undangan.db`; Render: `sqlite:////var/data/undangan.db` | URL database SQLAlchemy. |
| `CORS_ORIGINS` | `http://localhost:5173,http://127.0.0.1:5173` | Daftar origin frontend dipisahkan koma. |

Database `undangan.db` lama tetap menggunakan format SQLite dan dapat dipakai lokal. Untuk membawa data lokal ke Render, pindahkan/cadangkan database secara aman ke persistent disk sebelum service menerima data produksi. Jangan commit database berisi data tamu ke repository.

## Endpoint

| Method | Path | Keterangan |
|---|---|---|
| `POST` | `/api/invitations` | Buat undangan dengan `name` dan `slug` |
| `GET` | `/api/invitations` | Daftar undangan |
| `GET` | `/api/invitations/{slug}` | Ambil detail undangan untuk custom URL |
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

Contoh mengirim RSVP:

```json
{
  "guest_name": "Nama Tamu",
  "attendance": "yes",
  "message": "Selamat menempuh hidup baru!"
}
```

Frontend dapat mengambil data undangan dengan `GET /api/invitations/{slug}` dan mengelola RSVP secara mandiri melalui `/api/rsvps`. RSVP tidak memiliki relasi ke undangan; membuat, membaca, mengubah, dan menghapus RSVP tidak memerlukan slug undangan. Slug duplikat menghasilkan `409 Conflict`, data tidak ditemukan menghasilkan `404 Not Found`, dan input tidak valid menghasilkan `422 Unprocessable Entity`.

## Tes

Test menggunakan SQLite sementara dan tidak memerlukan database eksternal:

```powershell
python -m pip install -r requirements-dev.txt
python -m pytest
```
