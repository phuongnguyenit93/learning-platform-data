Khi template chèn tên sản phẩm từ CMS vào nội dung văn bản HTML, biện pháp nào giúp tránh diễn giải tên như thẻ?
A. Chỉ loại bỏ xuống dòng trước khi chèn
B. Chỉ encode dấu cách thành ký tự phần trăm
C. Chèn nguyên văn rồi kiểm tra ở phía trình duyệt
D. Escape dữ liệu theo ngữ cảnh văn bản HTML
Đáp án đúng: D

Khi đưa tên người dùng vào thuộc tính title của HTML, giải pháp an toàn nào phù hợp nhất?
A. Chỉ escape ký tự nhỏ hơn trong phần body
B. Chỉ chuẩn hóa khoảng trắng trước khi chèn
C. Escape theo ngữ cảnh của thuộc tính HTML
D. Chỉ chuyển ký tự Unicode sang dạng NFC
Đáp án đúng: C

Khi CMS cho biên tập viên nhập URL của liên kết, bước nào cần làm bên cạnh HTML escaping?
A. Chỉ cho phép scheme URL an toàn
B. Chỉ bỏ khoảng trắng trong URL trước khi lưu
C. Chỉ thay dấu & bằng thực thể HTML hợp lệ
D. Chỉ kiểm tra URL có chứa dấu chấm hay không
Đáp án đúng: A

Một CMS cho phép người dùng nhập đoạn HTML có định dạng, trước khi xuất bản cần xử lý gì?
A. Chỉ xóa chuỗi script từ nội dung đã nhập
B. Sanitize phần tử và thuộc tính theo allowlist
C. Chỉ chạy Prettier trên HTML được cung cấp
D. Chỉ chuyển toàn bộ nội dung sang chữ hoa
Đáp án đúng: B

Nhiều trang HTML có cùng header và footer nhưng nội dung khác nhau; mẫu template nào giúp giảm trùng lặp?
A. Sao chép nguyên header vào từng file HTML
B. Đặt header cố định bằng CSS trong mỗi file
C. Dùng layout chung và partial tái dùng
D. Chèn nội dung từng trang bằng CSS content
Đáp án đúng: C

Một template yêu cầu trường title và slug nhưng dữ liệu CMS thiếu slug; nên kiểm tra ở bước nào?
A. Chỉ ẩn thông báo lỗi sau khi xuất bản
B. Chỉ chạy định dạng HTML bằng Prettier
C. Kiểm tra schema dữ liệu trước khi render
D. Chỉ thêm khoảng trắng thay cho giá trị thiếu
Đáp án đúng: C

Một template engine có cú pháp xuất HTML không escape và nội dung đến từ comment người dùng; lựa chọn nào đúng?
A. Dùng nội suy raw cho mọi nội dung từ comment
B. Escape nội dung comment trước khi xuất HTML
C. Dùng CSS để chặn thực thi mọi đoạn HTML
D. Dùng thuộc tính hidden cho tất cả comment
Đáp án đúng: B

Để build HTML từ CMS tái lập được trên CI, yếu tố nào cần kiểm soát?
A. Dùng thời gian hiện tại làm ID cho mọi trang
B. Cố định dữ liệu và cấu hình build
C. Dựa vào locale mặc định của từng máy build
D. Đổi tên thư mục output ngẫu nhiên mỗi lần
Đáp án đúng: B

Một bài Markdown có tiêu đề cấp một nhưng trang HTML đã có tiêu đề chính; cần rà gì khi chuyển đổi?
A. Rà cấp heading theo cấu trúc trang
B. Đổi tất cả heading thành văn bản in đậm
C. Dùng toàn bộ heading ở cấp h1 cho thống nhất
D. Ẩn các heading khỏi cây accessibility
Đáp án đúng: A

Đoạn mã trong Markdown code fence chứa dấu nhỏ hơn và dấu &; renderer nên xuất thế nào?
A. Render code với nội dung được HTML-escape
B. Render thành HTML có thể thực thi trực tiếp
C. Render thành script rồi gắn vào cuối trang
D. Render thành thuộc tính style của phần tử
Đáp án đúng: A

Một bài Markdown ở thư mục con tham chiếu ảnh bằng đường dẫn tương đối; bước nào giúp kiểm tra link sau xuất bản?
A. Resolve theo thư mục làm việc của máy tác giả
B. Đổi toàn bộ đường dẫn thành file:// nội bộ
C. Resolve theo URL đích đã publish rồi check
D. Giữ nguyên đường dẫn mà không kiểm tra output
Đáp án đúng: C

Một pipeline Markdown cho phép raw HTML từ nội dung không đáng tin cậy; điều gì cần làm trước khi dùng output?
A. Tin raw HTML vì Markdown đã parse thành công
B. Sanitize raw HTML trước khi hiển thị
C. Chỉ bỏ comment HTML mà giữ mọi thuộc tính
D. Chỉ format output để loại nội dung nguy hiểm
Đáp án đúng: B

Trang sinh từ Markdown có các link đến heading bằng dấu #, nhưng slug heading đổi sau khi chuyển đổi; nên làm gì?
A. Chỉ kiểm tra số lượng heading trong bản nguồn
B. Đối chiếu fragment với id có trong HTML
C. Chỉ chuyển mọi fragment thành đường dẫn gốc
D. Chỉ thêm rel=noopener cho liên kết nội bộ
Đáp án đúng: B

Trong Emmet, viết `ul>li*3` và mở rộng trong ngữ cảnh HTML thường tạo cấu trúc nào?
A. Ba ul, mỗi ul có một phần tử li trực tiếp
B. Một ul chứa một li lồng qua ba cấp
C. Ba phần tử li đứng trước một phần tử ul
D. Một ul chứa ba li con trực tiếp bên trong
Đáp án đúng: D

Trong Emmet, abbreviation `.notice#warning` trong HTML thường tạo phần tử nào?
A. div có class notice và id warning
B. div có id notice và class warning
C. span có class notice và id warning
D. Hai div cùng cấp với tên notice, warning
Đáp án đúng: A

Trong Emmet, ký hiệu `h2+p` có ý nghĩa gì đối với hai phần tử được tạo?
A. p được đặt nằm bên trong phần tử h2
B. h2 được đặt nằm bên trong phần tử p
C. p trở thành thuộc tính của phần tử h2
D. h2 và p là hai phần tử cùng cấp
Đáp án đúng: D

Trong Emmet, dấu ngoặc ở `(li>a)*3` giúp điều gì khi mở rộng abbreviation?
A. Lặp nhóm li chứa a thành ba bản giống nhau
B. Chỉ lặp ba thẻ a trong một thẻ li
C. Chỉ lặp ba thuộc tính của một thẻ li
D. Gộp ba thẻ li thành một thẻ a duy nhất
Đáp án đúng: A

Khi dùng Emmet để viết HTML, tại thời điểm nào abbreviation trở thành các thẻ HTML đầy đủ?
A. Browser nhận abbreviation từ server rồi parse
B. Trình kiểm tra link tải trang đã xuất bản
C. Editor thực hiện lệnh mở rộng abbreviation
D. CSS parser đọc ký hiệu lớn hơn rồi mở rộng
Đáp án đúng: C

Trong CI, lệnh `prettier --check` được dùng để làm gì với các tệp HTML?
A. Tự viết lại mọi tệp HTML theo cấu hình
B. Kiểm tra mọi ảnh có văn bản alt phù hợp
C. Kiểm tra mọi URL trả mã HTTP thành công
D. Báo sai format mà không viết lại file HTML
Đáp án đúng: D

Khi tác giả muốn Prettier trực tiếp định dạng lại các tệp HTML, lựa chọn CLI nào phù hợp?
A. Dùng prettier --check cho tệp được chọn
B. Dùng prettier --list-different để ghi lại
C. Dùng prettier --write cho tệp được chọn
D. Dùng prettier --find-config-path để ghi lại
Đáp án đúng: C

Để cả nhóm dùng cùng thiết lập format HTML trong Prettier, nên đặt cấu hình ở đâu?
A. Lưu tùy chọn trong thuộc tính style của body
B. Đặt tùy chọn trong tệp .prettierrc dự án
C. Lưu tùy chọn trong tệp sitemap.xml của dự án
D. Lưu tùy chọn trong thuộc tính lang của html
Đáp án đúng: B

Một thư mục HTML được sinh tự động không nên bị Prettier sửa lại; cơ chế nào phù hợp?
A. Thêm đường dẫn thư mục vào .prettierignore
B. Thêm đường dẫn vào thuộc tính hidden của HTML
C. Thêm đường dẫn vào danh sách robots meta
D. Thêm đường dẫn vào phần tử noscript
Đáp án đúng: A

Sau khi Prettier format thành công, nhóm kết luận HTML đã đúng ngữ nghĩa và accessibility; nhận định nào đúng?
A. Format không thay kiểm tra cấu trúc và a11y
B. Format bảo đảm mọi id được đặt duy nhất
C. Format tự thêm label cho tất cả input
D. Format tự kiểm tra mọi hyperlink bên ngoài
Đáp án đúng: A

Validator HTML báo hai phần tử cùng dùng `id=signup` trên một trang; cần chỉnh gì trước phát hành?
A. Đổi cả hai phần tử sang cùng một class mới
B. Đặt hai phần tử trong những section khác nhau
C. Dùng CSS selector mạnh hơn cho cả hai id
D. Mỗi id phải là duy nhất trong tài liệu HTML
Đáp án đúng: D

Một HTML template tạo thẻ a nằm bên trong một thẻ a khác và validator báo lỗi; cách sửa nào hợp lệ?
A. Tách liên kết, không lồng thẻ a trong a
B. Thêm role=link cho thẻ a nằm phía trong
C. Thêm tabindex=0 cho cả hai thẻ liên kết
D. Chỉ thêm display:block lên thẻ a bên ngoài
Đáp án đúng: A

Một form có `<label for=email>` nhưng trường input có `id=user-email`; lỗi nào cần sửa?
A. Cho for khớp thuộc tính name của toàn form
B. Cho for khớp placeholder của input
C. Cho for khớp id của input cần gắn nhãn
D. Cho for khớp nội dung value của input
Đáp án đúng: C

Một bảng dữ liệu có hàng tiêu đề cột bằng td nên trình đọc màn hình khó phân biệt; nên dùng gì?
A. Dùng td với role=button cho ô tiêu đề
B. Dùng th scope=col cho các ô tiêu đề cột
C. Dùng span với tabindex=0 cho ô tiêu đề
D. Dùng caption thay cho từng ô tiêu đề
Đáp án đúng: B

Một trang tiếng Việt được sinh từ template nhưng `<html>` thiếu lang; nên bổ sung gì?
A. Đặt dir=auto trên mọi đoạn văn của trang
B. Đặt lang=vi trên phần tử html của trang
C. Đặt rel=vi cho tất cả liên kết trong trang
D. Đặt charset=vi trong thuộc tính của body
Đáp án đúng: B

Một icon chỉ dùng trang trí nằm cạnh text đã nói rõ cùng ý; giá trị alt nào phù hợp?
A. Dùng alt là đường dẫn của tệp icon gốc
B. Dùng alt là từ icon cho mọi ảnh trang trí
C. Dùng alt lặp lại nguyên câu text nằm cạnh
D. Đặt alt rỗng cho hình chỉ mang tính trang trí
Đáp án đúng: D

Một hình ảnh biểu đồ mang thông tin nhưng CMS xuất `alt=chart.jpg`; cách cải thiện nào đúng?
A. Viết alt phản ánh ý nghĩa ảnh trong ngữ cảnh
B. Giữ alt là tên file để dễ dò đường dẫn
C. Đặt alt rỗng cho mọi biểu đồ dữ liệu
D. Dùng title thay hoàn toàn nội dung mô tả
Đáp án đúng: A

Một ô bấm gửi biểu mẫu được tạo bằng div có click handler, nhưng bàn phím khó kích hoạt; cấu trúc nào nên dùng?
A. Dùng a href=# cho thao tác gửi biểu mẫu
B. Dùng div tabindex=-1 cho thao tác gửi
C. Dùng button type=submit cho chức năng gửi
D. Dùng span contenteditable để nhận lệnh
Đáp án đúng: C

Sau khi chạy công cụ quét accessibility tự động đạt, nhóm muốn chắc form dùng được với bàn phím; cần làm gì tiếp?
A. Chỉ nhìn vào ảnh chụp layout trên desktop
B. Chỉ xác nhận HTML qua Prettier --check
C. Chỉ kiểm tra kích cỡ các tệp CSS trên máy
D. Thử Tab, Shift+Tab và cách kích hoạt thủ công
Đáp án đúng: D

Một link `href=#contact` từ HTML đầu ra không nhảy được đến biểu mẫu; kiểm tra nào sát lỗi nhất?
A. Xác minh trang có meta description phù hợp
B. Xác minh ảnh trong trang có width và height
C. Kiểm tra phần tử có id contact trong HTML
D. Xác minh link có thuộc tính download hợp lệ
Đáp án đúng: C

Công cụ kiểm tra link nhận HTTP 403 từ website ngoài có cơ chế chặn bot; nhóm nên đánh giá thế nào?
A. Kết luận ngay trang đích không còn tồn tại
B. Bỏ toàn bộ link ngoài khỏi bản phát hành
C. Xem 403 là chưa kết luận, cần kiểm tra tay
D. Chuyển tất cả link ngoài sang fragment
Đáp án đúng: C

Một liên kết từ bài CMS đúng ở máy dev nhưng 404 khi site deploy dưới đường dẫn `/docs/`; cần rà gì?
A. Chỉ đổi font-size của phần tử a liên quan
B. Chỉ thay tất cả a thành phần tử button
C. Chỉ thêm target=_blank cho từng liên kết
D. Kiểm tra base path và URL của bản deploy
Đáp án đúng: D

Một template HTML email dùng Grid và CSS trong stylesheet ngoài; nhiều ứng dụng email hiển thị sai; hướng nào phù hợp?
A. Dựa hoàn toàn vào CSS Grid hiện đại
B. Dùng inline CSS và bố cục tương thích
C. Dựa hoàn toàn vào stylesheet ngoài email
D. Dùng JavaScript để sửa layout ở client
Đáp án đúng: B

Ảnh trong HTML email có `src=../assets/logo.png`, người nhận ngoài website không xem được; nên thay bằng gì?
A. Dùng URL HTTPS tuyệt đối tới ảnh công khai
B. Đường dẫn tương đối từ máy người biên tập
C. Đường dẫn file:// trỏ tới máy phát hành
D. Đường dẫn thư mục tạm trong bộ build CI
Đáp án đúng: A

Một HTML email cần kiểm tra xem hình ảnh, liên kết và nút hành động hoạt động trong nhiều ứng dụng thư; cách nào tốt?
A. Chỉ xem HTML trong một tab trình duyệt mới
B. Gửi thử và kiểm tra trên nhiều email client
C. Chỉ chạy bộ định dạng Prettier trước khi gửi
D. Chỉ mở file HTML bằng trình biên tập mã
Đáp án đúng: B

Khi CMS thêm đoạn văn có script vào trang xem trước, nhóm muốn không để mã đó chạy cả ở bản preview; nguyên tắc nào đúng?
A. Chỉ sanitize dữ liệu lúc tạo bản phát hành
B. Chỉ ẩn script bằng CSS ở trang xem trước
C. Chỉ khóa nút Publish trong giao diện quản trị
D. Sanitize cả nội dung preview và publish
Đáp án đúng: D

Trước khi publish hàng trăm trang HTML sinh tự động, gate CI nào giúp phát hiện lỗi chất lượng sớm?
A. Chỉ so tổng số byte của output với lần build trước
B. Chỉ đếm số trang có tên tệp chứa chữ index
C. Chỉ đo thời gian chạy Markdown parser trên CI
D. Chạy format, HTML, link và a11y checks
Đáp án đúng: D
