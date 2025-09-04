## Add thư viện venv
python -m venv venv

## Đổi pyvenv trong venv đúng với nơi mà máy bạn lưu trữ
home = C:\Users\daoho\AppData\Local\Programs\Python\Python313
include-system-site-packages = false
version = 3.13.5
executable = C:\Users\daoho\AppData\Local\Programs\Python\Python313\python.exe
command = C:\Users\daoho\AppData\Local\Programs\Python\Python313\python.exe -m venv D:\Ne\web_compare\venv


## Kết quả chính
- PostgreSQL vượt trội hơn MongoDB trong cả thao tác **ghi** và **đọc** trên 1000 bản ghi.
  - Insert: PostgreSQL nhanh hơn MongoDB khoảng 25–30 lần.
  - Read: PostgreSQL nhanh hơn MongoDB khoảng 17 lần.
- Sau khi tối ưu (bulk insert, index, schema hợp lý, connection pool), hiệu năng của MongoDB cải thiện rõ rệt:
  - Thời gian ghi giảm từ **3.46s → 0.24s**.
  - Thời gian đọc giảm hơn **60%**.
- Tỉ lệ rớt gói tin cũng giảm đáng kể sau khi áp dụng tối ưu cấu hình.

📄 Xem chi tiết: [`report/Tối Ưu Hóa Hiệu Năng Mạng Cho Việc Sử Dụng Dữ Liệu NoSQL.docx`]
(report/Tối Ưu Hóa Hiệu Năng Mạng Cho Việc Sử Dụng Dữ Liệu NoSQL.docx)
