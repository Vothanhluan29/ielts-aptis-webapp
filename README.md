# IELTS & APTIS Preparation Platform

Hệ thống luyện thi IELTS và APTIS trên web, gồm giao diện học viên, khu vực quản trị và các API phục vụ bài thi, chấm bài, tài khoản và nội dung học tập.

## Thành phần hệ thống

- **Frontend:** React 19, Vite, React Router và Ant Design.
- **Backend:** FastAPI, SQLAlchemy và Python 3.11.
- **Cơ sở dữ liệu:** PostgreSQL.
- **Triển khai bằng Docker:** Docker Compose khởi chạy database, API và Nginx phục vụ frontend; Nginx chuyển tiếp các yêu cầu `/api/` và `/static/` tới backend.

### Chức năng chính

- Đăng ký, đăng nhập, hồ sơ và phân quyền người dùng.
- Bài luyện IELTS: Reading, Listening, Writing, Speaking và bài thi tổng hợp.
- Bài luyện APTIS: Grammar & Vocabulary, Reading, Listening, Writing, Speaking và bài thi tổng hợp.
- Quản lý ngân hàng câu hỏi, nội dung bài thi và bài nộp.
- Khu vực quản trị, thống kê, quản lý người dùng, góp ý, mẹo học và thông báo.
- Tích hợp Google OAuth và các tính năng chấm/nhận xét bằng Gemini khi được cấu hình API key.

## Cấu trúc thư mục

```text
.
├── backend/          # API FastAPI, nghiệp vụ và cấu hình backend
├── frontend/         # Giao diện React/Vite
├── postgres_init/    # Dockerfile PostgreSQL và init.sql
├── docker-compose.yml
└── README.md
```

## Yêu cầu

### Chạy toàn bộ hệ thống bằng Docker

- Docker Desktop hoặc Docker Engine có Docker Compose v2.

### Chạy để phát triển riêng từng thành phần

- Python 3.11 trở lên.
- Node.js 22 trở lên và npm.
- PostgreSQL. Có thể dùng dịch vụ `db` trong Docker Compose làm database khi chạy backend trực tiếp trên máy.

## Chạy toàn bộ hệ thống bằng Docker

Thực hiện các lệnh tại thư mục gốc dự án.

1. Nếu máy chạy chưa có `backend/.env`, tạo file từ mẫu:

   ```powershell
   Copy-Item backend/.env.example backend/.env
   ```

   Mở hoặc cập nhật `backend/.env`, đặt `SECRET_KEY` riêng và điền `GOOGLE_CLIENT_ID`. Có thể để `GEMINI_API_KEY` trống nếu không dùng tính năng AI. Không gửi file `.env` chứa khóa hoặc thông tin đăng nhập cùng mã nguồn.

2. Nếu cần đăng nhập Google trên giao diện Docker, tạo file `.env` ở thư mục gốc hoặc thêm biến sau vào file đã có:

   ```dotenv
   GOOGLE_CLIENT_ID=your_google_client_id
   ```

   Dùng cùng Google Client ID trong `backend/.env`. Nếu không dùng Google OAuth, có thể để biến này trống. Docker Compose dùng biến ở thư mục gốc làm cấu hình build cho frontend.

3. Build và khởi động các dịch vụ:

   ```powershell
   docker compose up -d --build
   ```

4. Mở ứng dụng và kiểm tra dịch vụ:

   - Giao diện: `http://localhost`
   - API health: `http://localhost/api/health`
   - Tài liệu API khi backend chạy ở development: `http://localhost:8000/docs`

Các cổng được khai báo trong `docker-compose.yml`: frontend `80`, backend `8000` và PostgreSQL `5433` trên máy host. Backend kết nối PostgreSQL qua mạng Docker nội bộ.

Một số lệnh quản lý thường dùng:

```powershell
docker compose ps
docker compose logs -f
docker compose down
```

`docker compose down` giữ lại dữ liệu trong Docker volumes. `docker compose down -v` xóa cả các volume, bao gồm dữ liệu PostgreSQL và file upload.

### Cấu hình backend

Backend đọc biến môi trường từ `backend/.env`. Các biến chính:

| Biến | Bắt buộc | Mục đích |
|---|---|---|
| `DATABASE_URL` | Có | Chuỗi kết nối PostgreSQL. Docker Compose ghi đè biến này cho backend container. Khi chạy backend trực tiếp trên máy, dùng địa chỉ database có thể truy cập từ máy host, thường là `localhost:5433` với cấu hình Compose hiện tại. |
| `SECRET_KEY` | Có | Khóa ký token đăng nhập; thay bằng giá trị riêng trước khi sử dụng. |
| `GOOGLE_CLIENT_ID` | Có | Google Client ID dùng để xác thực Google ở backend. |
| `GEMINI_API_KEY` | Không | Bật các tính năng AI dùng Gemini. |
| `ENVIRONMENT` | Không | Đặt `production` để tắt trang tài liệu `/docs` và `/redoc`. Mặc định là `development`. |
| `BASE_URL` | Không | Địa chỉ gốc của backend, dùng khi tạo URL cho media. |

`backend/.env.example` liệt kê thêm các tùy chọn thời hạn token, lưu trữ media, log và giới hạn xử lý upload/chấm Speaking.

### Cơ sở dữ liệu và file upload

- `postgres_init/init.sql` được PostgreSQL chạy khi khởi tạo một data volume mới. Nếu volume đã có dữ liệu, thay đổi file này sẽ không tự chạy lại.
- Dữ liệu PostgreSQL và file upload được lưu trong các Docker volumes `postgres_data` và `uploads_data`.
- Backend cũng tạo các bảng model khi khởi động. Dùng database riêng và sao lưu dữ liệu trước khi nâng cấp hoặc thay đổi schema.

## Chạy frontend và backend riêng để phát triển

### 1. Khởi động PostgreSQL

Tại thư mục gốc dự án:

```powershell
docker compose up -d db
```

### 2. Cài đặt và chạy backend

Tạo `backend/.env` từ mẫu như ở phần Docker. Khi backend chạy trực tiếp trên máy, đặt `DATABASE_URL` trỏ tới PostgreSQL đang mở ở cổng host `5433` (hoặc cổng database bạn tự cấu hình).

Trong PowerShell:

```powershell
cd backend
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

API sẽ chạy tại `http://localhost:8000`; tài liệu API tại `http://localhost:8000/docs`.

### 3. Cài đặt và chạy frontend

Mở một terminal PowerShell khác tại thư mục gốc dự án. Tạo `frontend/.env.local`:

```dotenv
VITE_API_BASE_URL=http://localhost:8000/api
VITE_GOOGLE_CLIENT_ID=your_google_client_id
```

Sau đó chạy:

```powershell
cd frontend
npm ci
npm run dev
```

Vite sẽ in địa chỉ phát triển trong terminal, thường là `http://localhost:5173`.

## Build frontend

```powershell
cd frontend
npm ci
npm run build
```

Các file build được tạo trong `frontend/dist/`. Khi chạy qua Docker, bước build frontend được thực hiện trong `frontend/Dockerfile`.

## Cấu hình trước khi triển khai

Trước khi đưa hệ thống lên môi trường thật, cấu hình các khóa riêng cho môi trường đó, đặt URL và domain phù hợp trong `BASE_URL`, cấu hình danh sách CORS trong `backend/main.py`, và dùng HTTPS. Không đưa file `.env`, khóa API, khóa ký token hoặc dữ liệu người dùng vào gói mã nguồn.
