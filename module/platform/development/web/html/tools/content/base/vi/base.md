# Công cụ tạo và xuất bản HTML

Khi một liên kết trong mục lục bị hỏng, lỗi có thể nằm trong bài Markdown, trong template tạo mục lục hoặc ở bước đổi đường dẫn khi xuất bản. Module này dành cho người đã biết HTML cơ bản và muốn tạo nhiều trang từ cùng một nguồn dữ liệu. Bạn học cách đối chiếu tệp nguồn, HTML đã xuất và cây DOM trong trình duyệt để tìm đúng nơi cần sửa.

Nếu đang sửa một trang có sẵn, hãy mở trang bằng Live Preview trong VS Code và xem yêu cầu bị lỗi trong Network. So sánh đường dẫn trong phản hồi HTML với thuộc tính trên phần tử đang hiển thị. Khi cần chia sẻ lỗi, hãy tạo ví dụ nhỏ trên MDN Playground bằng dữ liệu mẫu. Chạy lại Nu Html Checker và thử liên kết trên bản đã sửa.

Bạn dùng Emmet để dựng khung trang, Prettier để định dạng mã và template để kết hợp nội dung từ Markdown hoặc CMS. Khi tạo trang tĩnh, bạn giữ cho ID, liên kết và đường dẫn tài nguyên ổn định qua các lần build. Với email, bạn có thể dùng MJML hoặc Maizzle để tạo HTML, rồi kiểm tra URL tuyệt đối, bản văn bản thuần và nội dung khi ứng dụng nhận thư chặn ảnh.

Trước khi xuất bản, bạn dùng Nu Html Checker để tìm lỗi cấu trúc và lychee để rà liên kết. Bạn kết hợp Playwright và axe với việc thử trang bằng bàn phím và trình đọc màn hình. Cuối cùng, bạn đưa các kiểm tra tự động vào CI, lưu HTML cùng báo cáo của từng bản phát hành và kiểm tra lại các URL cũ sau khi chuyển trang.
