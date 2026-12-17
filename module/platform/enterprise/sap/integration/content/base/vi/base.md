# Tích hợp hệ thống với SAP Integration Suite

Đối tác gửi lại đơn hàng sau khi hết thời gian chờ. SAP S/4HANA có thể đã tạo đơn ngay từ lần gửi đầu tiên. Làm thế nào để trả đúng số chứng từ cho đối tác mà không tạo thêm đơn? Tình huống này dẫn người học từ việc chọn giao diện đến cách kiểm chứng kết quả ở cả hai hệ thống.

Người học thiết kế hợp đồng trao đổi, cấu hình kết nối và xây luồng tích hợp (iFlow) trong Cloud Integration. Với cùng một đơn hàng, người học thử công bố API, ánh xạ thông điệp EDI theo thỏa thuận với đối tác và chuyển sự kiện đến các hệ thống cần cập nhật. Mỗi cách trao đổi có tiêu chí riêng để xác định khi nào thông điệp đã tới nơi và khi nào nghiệp vụ đã hoàn tất.

Cuối khóa, người học dùng mã tham chiếu để lần theo các lần gửi, khoanh vùng lỗi và quyết định khi nào có thể xử lý lại. Hồ sơ bàn giao gồm luồng đã kiểm thử, bảng đối soát giữa đơn của đối tác và chứng từ SAP, cùng hướng dẫn phục hồi khi mất phản hồi hoặc khi chỉ một phần lô gặp lỗi.
