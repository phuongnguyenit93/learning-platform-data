Một website cần khối điều hướng chính vẫn mở được trang đích khi JavaScript bị tắt. Mẫu HTML nào đáp ứng tốt nhất?
A. Dùng nav có tên rõ ràng, chứa các liên kết a có href
B. Dùng div role navigation với span nhận phím Enter riêng
C. Dùng header chứa button và chuyển trang bằng click handler
D. Dùng danh sách li gắn onclick để chuyển sang trang đích
Đáp án đúng: A

Logo ở đầu trang phải đưa người dùng về trang chủ bằng chuột lẫn bàn phím, kể cả khi không có JavaScript. Cách đánh dấu nào phù hợp?
A. Bọc ảnh logo trong liên kết a có href và tên thay thế rõ
B. Đặt role link lên ảnh và dùng script xử lý phím Enter
C. Đặt ảnh trong button rồi đổi location khi được nhấn
D. Chỉ đặt ảnh trong header và bắt sự kiện click trên ảnh
Đáp án đúng: A

Trang tin có menu điều hướng dài, người dùng bàn phím muốn đi thẳng tới nội dung chính trước khi duyệt hết menu. Mẫu nào thích hợp?
A. Thêm tabindex dương cho các liên kết ở cuối bài viết
B. Chuyển thứ tự tab bằng CSS order trên các mục menu
C. Đặt một span không tương tác trước phần nội dung bài
D. Đặt link href="#main" ở đầu và main có id="main"
Đáp án đúng: D

Thanh breadcrumb hiển thị Trang chủ, Sản phẩm, Máy ảnh và cần thông báo trang hiện tại cho công nghệ hỗ trợ. Mẫu nào phù hợp?
A. Gán aria-selected cho mỗi li trong danh sách điều hướng
B. Dùng nav có nhãn, danh sách ol và aria-current="page"
C. Gán aria-expanded lên breadcrumb cuối của đường dẫn
D. Dùng ba button thay liên kết vì breadcrumb có thứ bậc
Đáp án đúng: B

Trang hỗ trợ có phần câu hỏi thường gặp cần mở và đóng bằng bàn phím, ngay cả khi JavaScript không chạy. Bạn chọn mẫu nào?
A. Dùng div có onclick để ẩn hoặc hiện phần câu trả lời
B. Dùng details với summary làm nhãn cho nội dung mở rộng
C. Dùng a href="#" rồi gọi preventDefault trong handler
D. Dùng section có thuộc tính hidden và hàm đổi trạng thái
Đáp án đúng: B

Một thẻ sản phẩm trong danh sách phải dẫn đến trang chi tiết, không thực hiện thao tác thay đổi dữ liệu. Phần tử tương tác chính nên là gì?
A. Một liên kết a có href bao quanh tiêu đề sản phẩm
B. Một button có handler thay đổi địa chỉ của trình duyệt
C. Một span với role link nhưng không có thuộc tính href
D. Một div với tabindex và onclick để chuyển đường dẫn
Đáp án đúng: A

Biểu mẫu đăng ký có ô email và cần người dùng đọc màn hình nhận biết nhãn, đồng thời bấm nhãn sẽ đưa focus vào ô. Cách viết nào phù hợp?
A. Đặt nhãn bằng CSS ::before cho trường nhập email
B. Chỉ dùng placeholder "Email" trong trường nhập liệu
C. Liên kết label for với id duy nhất của input email
D. Gán title cho input nhưng bỏ hẳn phần tử label
Đáp án đúng: C

Trang tìm kiếm tài liệu phải gửi từ khóa đến máy chủ khi JavaScript bị tắt và cho phép lưu URL kết quả. Cấu hình nào phù hợp?
A. Dùng form method post và input không có tên trường
B. Dùng div chứa ô nhập và xử lý fetch trong keydown
C. Dùng form method get, action hợp lệ và input name="q"
D. Dùng button type button rồi tạo URL trong click handler
Đáp án đúng: C

Biểu mẫu chọn phương thức giao hàng có ba radio cùng nhóm và cần công nghệ hỗ trợ đọc được câu hỏi của nhóm. Mẫu nào đúng?
A. Đặt mỗi radio vào một form riêng và cùng giá trị id
B. Đặt tên nhóm trong placeholder của từng input radio
C. Dùng ba button có role radio mà không xử lý phím mũi tên
D. Bọc radio cùng name trong fieldset và dùng legend
Đáp án đúng: D

Form thanh toán dùng type=email và required để kiểm tra cơ bản trên trình duyệt. Điều gì phải bổ sung khi gửi dữ liệu thật?
A. Chỉ tin thuộc tính required vì trình duyệt chặn mọi dữ liệu sai
B. Kiểm tra và xác thực lại dữ liệu ở máy chủ trước khi dùng
C. Đổi mọi input sang type=text để máy chủ dễ đọc hơn
D. Bỏ thuộc tính name để người dùng không sửa được dữ liệu
Đáp án đúng: B

Một trường nhập số điện thoại bị lỗi và cần thông báo lỗi cụ thể gắn với ô nhập, dễ đọc bằng trình đọc màn hình. Mẫu nào phù hợp?
A. Chỉ đổi border sang màu đỏ bằng class của input
B. Chỉ thêm biểu tượng chấm than bên cạnh input lỗi
C. Gắn aria-describedby tới thông báo và aria-invalid khi lỗi
D. Chèn thông báo vào placeholder rồi bỏ label ban đầu
Đáp án đúng: C

Trang đăng hồ sơ nhận tệp PDF qua biểu mẫu HTML và phải gửi nội dung file đến backend khi không có JavaScript. Cấu hình nào đúng?
A. Dùng form POST với enctype="multipart/form-data"
B. Dùng form GET với enctype="application/json" cho file
C. Dùng input type=file nhưng bỏ name khỏi trường tải lên
D. Dùng link có thuộc tính download để gửi file lên máy chủ
Đáp án đúng: A

Biểu mẫu có nút Gửi và nút Xem hướng dẫn; nút Xem hướng dẫn không được tự gửi form. Kiểu button nào nên dùng?
A. Đặt type="button" cho nút không thực hiện submit
B. Đặt type="submit" cho cả hai vì nằm trong form
C. Bỏ thuộc tính type vì mặc định button không gửi
D. Đặt type="reset" để xem hướng dẫn mà giữ dữ liệu
Đáp án đúng: A

Một biểu mẫu dùng chung trên điện thoại và desktop có ô email cần gợi ý dữ liệu đã lưu nhưng vẫn giữ nhãn có thể đọc. Mẫu nào phù hợp?
A. Dùng input type=text với placeholder thay cho nhãn
B. Dùng input type=hidden kèm một span hiển thị email
C. Dùng label, input type=email và autocomplete="email"
D. Dùng div contenteditable có style như ô nhập email
Đáp án đúng: C

Form yêu cầu họ tên nhưng địa chỉ phụ là tùy chọn; người dùng cần phân biệt hai trường khi không có màu sắc hoặc CSS. Cách nào phù hợp?
A. Gắn required cho họ tên và ghi rõ địa chỉ phụ tùy chọn
B. Đánh dấu required cho cả hai rồi bỏ qua địa chỉ phụ
C. Dùng placeholder màu xám cho địa chỉ phụ nhưng bỏ label
D. Chỉ thêm dấu sao bằng CSS mà không giải thích ý nghĩa
Đáp án đúng: A

Biểu mẫu chọn một trong 180 quốc gia và phải thao tác được bằng bàn phím trong HTML thuần. Thành phần nào là lựa chọn phù hợp?
A. Tạo 180 span có onclick và nhóm theo từng lục địa
B. Dùng một div role listbox nhưng không xây keyboard logic
C. Dùng input text rồi chỉ tìm kiếm bằng JavaScript
D. Dùng select có label và các option là tên quốc gia
Đáp án đúng: D

Bảng doanh số có ba cột Tháng, Đơn hàng, Doanh thu và cần người đọc màn hình hiểu tiêu đề cột. Mẫu nào phù hợp?
A. Đặt tiêu đề thành thẻ b trong hàng đầu của tbody
B. Đặt tiêu đề trong div đứng trước bảng với cùng độ rộng
C. Dùng caption, thead và th có scope="col" thích hợp
D. Chỉ dùng td rồi tạo kiểu chữ đậm bằng CSS cho hàng đầu
Đáp án đúng: C

Trong bảng nhân viên, mỗi hàng bắt đầu bằng tên nhân viên và sau đó là hai ô dữ liệu. Làm sao nhận diện tên là tiêu đề hàng?
A. Dùng th scope="col" cho tên trong mỗi hàng dữ liệu
B. Dùng td có role="button" để đánh dấu tên nhân viên
C. Đặt th trong caption để tạo nhãn cho từng hàng dữ liệu
D. Dùng th scope="row" cho ô tên của từng nhân viên
Đáp án đúng: D

Bảng báo cáo có tiêu đề hai cấp, mỗi ô số liệu liên quan nhiều tiêu đề ở các hàng và cột khác nhau. Cách nào giúp liên kết chính xác?
A. Chỉ đặt màu khác nhau cho ô thuộc cùng nhóm tiêu đề
B. Gán id cho th và headers cho các ô dữ liệu liên quan
C. Thêm tabindex vào từng td để thay mối liên hệ tiêu đề
D. Dùng aria-label giống nhau cho mọi ô trong bảng dữ liệu
Đáp án đúng: B

Một trang dùng table để chia hai cột giới thiệu sản phẩm dù dữ liệu không có quan hệ hàng-cột. Phương án nào giữ ngữ nghĩa phù hợp?
A. Giữ table và thêm scope vào mọi td dùng để bố cục
B. Dùng phần tử nội dung phù hợp rồi bố trí cột bằng CSS
C. Đổi tất cả ô bảng thành th để tạo cấu trúc hiển thị
D. Gắn role grid vào table dù không có dữ liệu dạng bảng
Đáp án đúng: B

Bảng dữ liệu cho phép sắp xếp theo cột bằng cách nhấn tiêu đề, nhưng nội dung phải đọc được khi JavaScript tắt. Mẫu nào phù hợp?
A. Thay th bằng div click được và cập nhật thứ tự hàng
B. Đặt onclick trực tiếp trên th và bỏ trạng thái sắp xếp
C. Thêm tabindex cho mọi td để mô phỏng phím tắt sắp xếp
D. Dùng button trong th, cập nhật aria-sort khi có script
Đáp án đúng: D

Bảng nhiều cột không vừa màn hình di động; nhóm định đổi DOM thành các div rồi sắp lại chỉ bằng CSS. Phương án nào an toàn hơn?
A. Ẩn các cột không vừa rồi bỏ hoàn toàn dữ liệu đó
B. Chuyển td thành span nhưng giữ tiêu đề chỉ bằng màu sắc
C. Đặt tabindex dương lên ô đầu để sửa thứ tự đọc tự động
D. Giữ table ngữ nghĩa và cung cấp vùng cuộn ngang khi cần
Đáp án đúng: D

Một bài viết có biểu đồ quan trọng và chú thích mô tả nguồn dữ liệu nằm ngay dưới hình. Cấu trúc nào phù hợp?
A. Dùng ảnh với alt rỗng rồi chỉ hiển thị chú thích bằng CSS
B. Dùng figure chứa img có alt và figcaption giải thích
C. Dùng div nền background-image và thêm caption bằng title
D. Dùng picture nhưng chỉ cung cấp source, không có thẻ img
Đáp án đúng: B

Trang du lịch cần ảnh hero phù hợp nhiều chiều rộng, vẫn hiển thị ảnh và văn bản thay thế ở trình duyệt không hỗ trợ source phù hợp. Mẫu nào đúng?
A. Dùng div background-image và đặt nội dung vào aria-label
B. Chỉ dùng source với srcset, bỏ img vì browser tự tạo ảnh
C. Tạo nhiều img cùng alt rồi giấu ảnh thừa bằng JavaScript
D. Dùng picture, source theo media và img fallback có alt
Đáp án đúng: D

Một khóa học phát video bài giảng có lời thoại và cần thao tác phát bằng bàn phím, đồng thời hỗ trợ người không nghe được âm thanh. Mẫu nào phù hợp?
A. Dùng video autoplay muted nhưng không hiển thị controls
B. Dùng video controls kèm track captions phù hợp nội dung
C. Dùng iframe không title và bật phát tự động khi tải
D. Dùng canvas vẽ các khung hình với nút phát tự tạo
Đáp án đúng: B

Trang phỏng vấn có bản ghi âm cần phát bằng điều khiển mặc định và có bản chép lời cho người không nghe được. Cách nào hợp lý?
A. Dùng audio controls cùng liên kết tới bản chép lời
B. Dùng audio autoplay và ẩn toàn bộ bộ điều khiển
C. Dùng file audio trong video không controls và không transcript
D. Dùng div có onclick gọi play nhưng không có keyboard support
Đáp án đúng: A

Một trang nhúng bản đồ từ nguồn được cấp phép; khi người dùng dùng trình đọc màn hình, iframe phải có tên phân biệt với iframe khác. Cách nào đúng?
A. Dùng iframe không title nhưng có kích thước được khai báo
B. Đặt placeholder trong iframe để làm tên truy cập cho nó
C. Đặt title mô tả nội dung của iframe và xét quyền nhúng
D. Chỉ thêm class map vào iframe để CSS hiển thị nhãn
Đáp án đúng: C

Một biểu tượng ngôi sao chỉ dùng trang trí bên cạnh tiêu đề đã chứa đầy đủ ý nghĩa, không nên được đọc thành nội dung mới. Mẫu ảnh nào phù hợp?
A. Dùng alt="ngôi sao trang trí" để trình đọc màn hình đọc đủ
B. Bỏ thuộc tính alt để trình đọc màn hình dùng tên file ảnh
C. Đặt aria-label cho ảnh và dùng alt với cùng nội dung
D. Dùng img alt="" nếu ảnh không truyền thông tin bổ sung
Đáp án đúng: D

Trang báo cáo cung cấp tệp CSV cùng nguồn để tải bằng một cú nhấp, phải dùng được khi JavaScript bị tắt. Mẫu nào phù hợp?
A. Dùng a href tới file CSV cùng nguồn với download phù hợp
B. Dùng div role button và xử lý click để tải tệp CSV
C. Dùng form rỗng với button không có action tải xuống
D. Dùng button và tạo file Blob bên trong click handler
Đáp án đúng: A

Trang cần hộp thoại xác nhận hành động quan trọng; JavaScript có thể mở hộp thoại modal và người dùng phải thoát được bằng bàn phím. Phương án nào đúng?
A. Dùng dialog với showModal(), kiểm tra focus và lối đóng
B. Dùng div có z-index lớn nhưng không quản lý focus
C. Dùng section aria-modal="true" rồi chỉ ẩn nền bằng CSS
D. Dùng dialog open và coi nó luôn có cơ chế modal như showModal
Đáp án đúng: A

Mục hướng dẫn cần cho phép mở rộng thông tin bổ sung mà không phải viết mã xử lý click, vẫn có điều khiển bằng phím. Mẫu nào đúng?
A. Dùng một span có CSS cursor:pointer và listener click
B. Dùng details chứa summary mô tả nội dung có thể mở
C. Dùng div có aria-expanded nhưng không tạo hành vi bàn phím
D. Dùng button không type và ẩn phần nội dung bằng hidden
Đáp án đúng: B

Nút chỉ chứa biểu tượng kính lúp để mở bộ lọc; người dùng đọc màn hình cần biết tác vụ và có thể thao tác bằng phím. Mẫu nào hợp lý?
A. Dùng span role img với SVG và tự bắt phím Space
B. Dùng SVG có title nhưng không bọc trong phần tử tương tác
C. Dùng button type=button có aria-label, SVG aria-hidden
D. Dùng a không href kèm onclick để mở bộ lọc tức thời
Đáp án đúng: C

Một trang hoàn chỉnh có đầu trang, điều hướng chính, khu vực nội dung và chân trang; nhóm muốn tạo landmarks rõ ràng. Mẫu nào phù hợp?
A. Dùng header, nav, main và footer với vai trò đúng nghĩa
B. Dùng toàn bộ div và chỉ phân biệt bằng màu nền mỗi khu
C. Dùng section cho từng phần nhưng bỏ heading và label
D. Dùng một main bọc thêm nhiều main cho từng widget bên trong
Đáp án đúng: A

Trang sản phẩm hiển thị các thẻ bằng CSS grid theo thứ tự khác thứ tự HTML, người dùng dùng Tab gặp trình tự khó hiểu. Cách xử lý nào đúng?
A. Đặt tabindex tăng dần cho từng liên kết theo vị trí hình ảnh
B. Dùng CSS order cho phần tử có thể focus để sửa thứ tự Tab
C. Bỏ href của các link để tất cả không nhận focus khi dùng Tab
D. Sắp xếp DOM theo thứ tự đọc và thao tác có ý nghĩa từ đầu
Đáp án đúng: D

Một giao diện có chữ Xem chi tiết để chuyển trang và nút Xóa để thực hiện thao tác trên dữ liệu hiện tại. Chọn HTML nào theo đúng mục đích?
A. Dùng hai button rồi chuyển trang bằng location cho Xem
B. Dùng hai liên kết a vì cả hai đều là hành động người dùng
C. Dùng a href cho Xem chi tiết và button cho thao tác Xóa
D. Dùng hai div có role button để đồng nhất xử lý CSS
Đáp án đúng: C

Một form lọc danh sách trên website cần hoạt động ngay cả khi bundle JavaScript chưa tải được, sau đó có thể được nâng cấp thành tương tác động. Thiết kế nào đúng?
A. Chỉ tạo ô input rồi gọi fetch khi script hoàn tất tải
B. Có form action, method và name hợp lệ để server xử lý
C. Dùng div contenteditable và gửi giá trị bằng event listener
D. Chỉ đặt form action="#" và chặn submit bằng preventDefault
Đáp án đúng: B

Một email HTML quảng bá có hai cột nội dung và phải giữ thứ tự đọc khi ứng dụng email bỏ qua nhiều tính năng CSS hiện đại. Mẫu nào hợp lý?
A. Dùng iframe để tải trang web đầy đủ vào phần thân email
B. Dùng CSS grid phụ thuộc media query và bỏ nội dung dự phòng
C. Dùng bảng bố cục role=presentation và nội dung theo thứ tự đọc
D. Dùng div position:absolute để đặt từng chữ vào tọa độ cố định
Đáp án đúng: C

Email xác nhận đơn hàng có nút "Xem đơn" cần hoạt động trong ứng dụng mail không chạy JavaScript. Phần tử nào phù hợp?
A. Dùng button có handler chuyển trang khi người dùng nhấn
B. Dùng a href tới URL HTTPS thật, tạo kiểu giống nút
C. Dùng span role button và listener cho phím Enter
D. Dùng div với onclick và CSS làm màu nền nổi bật
Đáp án đúng: B

Trong email HTML, ảnh sản phẩm có thể bị trình đọc thư chặn tải; người nhận vẫn phải hiểu thông tin quan trọng. Cách tổ chức nào phù hợp?
A. Dùng CSS background-image và để mô tả sản phẩm trong ảnh
B. Dùng src đường dẫn tương đối và chỉ đặt chữ bên trong ảnh
C. Dùng file ảnh nhúng JS để tự tải lại nếu bị ứng dụng mail chặn
D. Dùng URL ảnh tuyệt đối, alt phù hợp và văn bản nội dung riêng
Đáp án đúng: D

Một email mời khảo sát muốn người nhận điền nhiều trường; nhóm định nhúng form cần JavaScript vào email. Phương án nào đáng tin cậy hơn?
A. Đặt form AJAX và phụ thuộc script trong mọi ứng dụng email
B. Dùng iframe trang khảo sát để mở trong email lúc người dùng đọc
C. Dùng liên kết HTTPS tới form trên web có HTML tương tác chuẩn
D. Dùng div contenteditable rồi gửi nội dung bằng onclick handler
Đáp án đúng: C
