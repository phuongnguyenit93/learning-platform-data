# Công cụ và quy trình làm việc với CSS

Khi chạy thử trên máy, nút mua hàng có màu của thương hiệu. Sau khi build, nút lại mang màu mặc định của thư viện. Muốn tìm đúng chỗ cần sửa, bạn phải lần theo đường đi của CSS từ tệp nguồn đến trình duyệt. Module này dành cho người đã biết CSS cơ bản và muốn tự thiết lập, kiểm tra hoặc nâng cấp quy trình đó.

Để kiểm tra nhanh, hãy chọn nút trong DevTools, tìm khai báo màu đang thắng ở Styles rồi lần theo source map về tệp nguồn. Dùng WebAIM Contrast Checker để thử màu chữ trên nền nút. Nếu cần giảm dung lượng CSS, hãy ghi Coverage cả lúc tải trang lẫn khi mở hộp thoại và đổi chủ đề. Một quy tắc chưa dùng lúc tải trang có thể cần cho bước tiếp theo.

Bạn thực hành biên dịch SCSS bằng Dart Sass, xử lý CSS bằng PostCSS hoặc Lightning CSS và dùng CSS Modules để giới hạn phạm vi tên lớp. Sau khi tích hợp với công cụ build, bạn dùng source map để truy ngược về mã nguồn. Phần thực hành giao diện có hai nhánh độc lập. Với Tailwind CSS v4, bạn ghép các lớp tiện ích và định nghĩa biến chủ đề. Với Bootstrap 5, bạn tùy chỉnh bố cục và thành phần có sẵn qua biến CSS hoặc mã nguồn Sass.

Ở mỗi nhánh, bạn có thể dựng cùng một trang danh mục để so sánh cách tùy biến, lượng CSS sinh ra và công sức bảo trì. Trước khi phát hành, bạn chạy Stylelint, đo dung lượng CSS và kiểm tra giao diện trên các trình duyệt đích. Khi thay công cụ, bạn đối chiếu kết quả trước và sau mỗi lần thay đổi để có thể quay lại bản ổn định nếu cần.
