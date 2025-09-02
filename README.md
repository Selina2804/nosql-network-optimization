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
