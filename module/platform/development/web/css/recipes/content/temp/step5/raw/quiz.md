Một khối thông báo cần căn giữa nội dung theo cả hai trục trong vùng có chiều cao xác định; mẫu CSS nào phù hợp?
A. Dùng display:grid với place-items:center
B. Dùng display:block với text-align:center
C. Dùng position:static với margin-inline:auto
D. Dùng float:center với vertical-align:middle
Đáp án đúng: A

Một gallery cần tự sinh số cột theo chỗ trống, mỗi cột tối thiểu 15rem và không giữ cột rỗng; dùng mẫu nào?
A. Dùng repeat(auto-fill,minmax(15rem,1fr))
B. Dùng repeat(4,minmax(15rem,1fr)) cố định
C. Dùng repeat(auto-fit,minmax(15rem,1fr))
D. Dùng grid-auto-flow:column với 15rem
Đáp án đúng: C

Trong Flexbox, dòng tiêu đề dài khiến phần nội dung không co được và đẩy nút ra ngoài card; chỉnh gì ở flex item?
A. Đặt min-width:0 cho phần tử cần co
B. Đặt flex-shrink:0 cho phần tử cần co
C. Đặt white-space:nowrap cho mọi phần tử
D. Đặt width:max-content cho phần tử dài
Đáp án đúng: A

Một trang có footer cần nằm cuối viewport khi nội dung ngắn nhưng theo nội dung khi dài; bố cục nào phù hợp?
A. Dùng footer position:fixed sát đáy viewport
B. Dùng cột flex, main flex:1, min-height:100dvh
C. Dùng footer position:absolute theo body
D. Dùng margin-top:100vh cho footer cuối
Đáp án đúng: B

Một thanh công cụ phải giữ cạnh trên khi cuộn nhưng lại nằm trong cha có overflow:auto; điều gì cần kiểm tra?
A. Giá trị z-index lớn nhất trong toàn trang
B. Thuộc tính flex-basis của mọi con trực tiếp
C. Mức độ trong suốt của nền thanh công cụ
D. Vùng cuộn tổ tiên mà sticky bám theo
Đáp án đúng: D

Một card ảnh cần luôn duy trì tỉ lệ 16:9 khi chiều rộng thay đổi, không áp chiều cao cố định; nên dùng gì?
A. Đặt max-height:16vw cho mọi kích thước
B. Đặt object-position:center cho khung ảnh
C. Đặt aspect-ratio:16 / 9 cho khung ảnh
D. Đặt height:100% lên ảnh không có cha cao
Đáp án đúng: C

Ảnh sản phẩm phải nằm trọn khung 1:1, chấp nhận khoảng trống nhưng không bị cắt; mẫu nào đúng?
A. Dùng object-fit:cover cho thẻ img
B. Dùng background-size:cover cho img
C. Dùng object-fit:fill cho thẻ img
D. Đặt object-fit:contain trên img
Đáp án đúng: D

Một avatar phải lấp đầy khung vuông, giữ tỉ lệ ảnh và có thể cắt mép; mẫu nào đúng?
A. Dùng object-fit:cover trên ảnh
B. Dùng object-fit:contain trên ảnh
C. Dùng object-fit:fill trên ảnh
D. Dùng object-fit:scale-down trên ảnh
Đáp án đúng: A

Một card lồng trong sidebar cần đổi bố cục theo chiều rộng chính card, không theo cửa sổ; cần cơ chế nào?
A. Dùng media query theo width của viewport
B. Dùng grid-template-columns cố định cho card
C. Dùng orientation query theo thiết bị
D. Dùng container query và container-type
Đáp án đúng: D

Một bảng rộng phải xem được trên điện thoại mà không làm toàn bộ trang cuộn ngang; cách tổ chức nào đúng?
A. Đặt width:1200px cho phần tử body
B. Đặt overflow:hidden trên toàn bộ trang
C. Bọc bảng trong vùng overflow-x:auto riêng
D. Đặt white-space:nowrap cho container trang
Đáp án đúng: C

Một header đặt position:sticky che tiêu đề khi người dùng nhảy tới anchor; chỉnh gì cho điểm đến?
A. Đặt scroll-margin-top cho mục đến
B. Dùng z-index lớn hơn cho mục được nhảy
C. Dùng scroll-snap-align:center ở trang
D. Dùng overflow:clip cho phần tử header
Đáp án đúng: A

Một giao diện hai cột có sidebar cố định 16rem và nội dung linh hoạt, không muốn nội dung tràn khi hẹp; chọn gì?
A. Dùng grid-template-columns:16rem 1fr không giới hạn
B. Dùng grid-auto-flow:column với width cố định
C. Dùng grid-template-columns:16rem minmax(0,1fr)
D. Dùng position:absolute cho cột nội dung
Đáp án đúng: C

Một thành phần thông báo trong Grid cần đặt lên trên các ô khác nhưng z-index cao vẫn bị che bởi cha bên ngoài; cần xét gì?
A. Kiểm tra stacking context của tổ tiên
B. Chỉ tăng z-index của phần tử con thêm nữa
C. Chỉ thêm opacity:1 vào phần tử con
D. Chỉ đổi order của mọi phần tử Grid
Đáp án đúng: A

Một card chứa menu tuyệt đối phải định vị menu dựa trên góc card thay vì trang; thiết lập nào quan trọng?
A. Đặt position:static cho card làm mốc
B. Đặt transform:none cho menu làm mốc
C. Đặt position:relative lên card
D. Đặt display:contents cho card làm mốc
Đáp án đúng: C

Một modal CSS có lớp backdrop nhưng click và Tab vẫn tới nút ở nền; phát biểu nào đúng về riêng z-index?
A. z-index tự chặn được mọi lần chuyển focus
B. z-index tự gắn inert cho mọi phần tử nền
C. z-index không điều khiển focus hay tương tác
D. z-index tự chuyển modal thành dialog native
Đáp án đúng: C

Một accordion chỉ cần mở/đóng bằng HTML/CSS thuần, có tương tác bàn phím mặc định; nên ưu tiên markup nào?
A. Dùng details với summary cho tiêu đề
B. Dùng div với :hover cho tiêu đề
C. Dùng span với :active cho tiêu đề
D. Dùng label không gắn control cho tiêu đề
Đáp án đúng: A

Một menu xuất hiện chỉ khi :hover nên không truy cập được bằng bàn phím; bổ sung cơ chế CSS nào hợp lý?
A. Chỉ thêm pointer-events:none khi mất hover
B. Hiển thị cả với :hover và :focus-within
C. Chỉ tăng transition-duration cho menu
D. Chỉ đặt cursor:pointer cho mục menu
Đáp án đúng: B

Một nút được focus bằng Tab cần viền rõ nhưng không muốn luôn hiện với click chuột; selector nào phù hợp?
A. Dùng :hover cho mọi trạng thái focus
B. Dùng :checked cho mọi nút được focus
C. Dùng :focus-visible cho outline nút
D. Dùng :disabled cho mọi nút được focus
Đáp án đúng: C

Một link bỏ qua điều hướng được ẩn lúc bình thường nhưng phải hiện khi nhận focus; cách nào phù hợp?
A. Dùng display:none cho cả trạng thái focus
B. Dùng vị trí off-screen rồi hiện ở :focus
C. Dùng visibility:hidden cho mọi trạng thái
D. Dùng pointer-events:none cho liên kết
Đáp án đúng: B

Một card clickable được làm bằng div và CSS cursor:pointer, nhưng không hoạt động khi nhấn Enter; điều gì cần thay?
A. Dùng thẻ a hoặc button theo hành động
B. Dùng thêm user-select:none cho thẻ div
C. Dùng thêm :hover cho phần tử đang chọn
D. Dùng thêm transform:scale cho card
Đáp án đúng: A

Một trang cần cỡ chữ tiêu đề tăng theo viewport nhưng luôn trong khoảng 1.5rem đến 3rem; cách nào đúng?
A. Dùng font-size:max(4vw,3rem) cho mọi cỡ
B. Dùng font-size:clamp(1.5rem,4vw,3rem)
C. Dùng font-size:min(1.5rem,4vw) cho mọi cỡ
D. Dùng font-size:4vw không có giới hạn
Đáp án đúng: B

Một tiêu đề ngắn bị ngắt dòng xấu ở chiều rộng hẹp; thuộc tính CSS nào có thể cân bằng các dòng?
A. Dùng white-space:nowrap cho tiêu đề
B. Dùng text-wrap:balance cho tiêu đề
C. Dùng word-break:break-all cho tiêu đề
D. Dùng overflow:hidden cho tiêu đề
Đáp án đúng: B

Một URL rất dài không có khoảng trắng làm tràn khung văn bản; phương án nào cho phép ngắt khi cần?
A. Dùng white-space:nowrap cho văn bản
B. Dùng text-overflow:clip cho văn bản
C. Dùng hyphens:none cho toàn bộ văn bản
D. Dùng overflow-wrap:anywhere cho text
Đáp án đúng: D

Một đoạn văn tiếng Việt cần tránh co ngang thành một dòng khi user zoom lên 200%; cần ưu tiên gì?
A. Khóa font-size:px và giữ chiều rộng cố định
B. Đặt white-space:nowrap lên toàn đoạn
C. Cho chữ tự reflow mà không bị tràn
D. Dùng transform:scale để thu nhỏ chữ
Đáp án đúng: C

Một web font tải chậm làm văn bản vô hình trước khi hiện font chính; muốn hiển thị fallback trước, dùng gì?
A. Đặt font-weight:swap trên thẻ body
B. Đặt text-rendering:swap trên font
C. Đặt font-display:swap cho @font-face
D. Đặt font-style:swap trên thẻ html
Đáp án đúng: C

Một layout đa ngôn ngữ cần khoảng cách ở đầu dòng phù hợp cả giao diện RTL; property nào nên dùng?
A. Dùng margin-top thay cho margin-left
B. Dùng margin-block-end thay cho margin-left
C. Dùng border-left-width thay cho margin-left
D. Dùng margin-inline-start cho đầu dòng
Đáp án đúng: D

Một banner cần phủ ảnh nền kín khung mà vẫn giữ tỉ lệ gốc, chấp nhận cắt ảnh; thuộc tính nào đúng?
A. Dùng background-size:contain cho banner
B. Dùng background-size:100% 100% cho banner
C. Dùng background-attachment:fixed cho banner
D. Dùng background-size:cover cho banner
Đáp án đúng: D

Một banner có ảnh nền và lớp phủ tối để chữ trắng dễ đọc; cách tổ chức thuần CSS nào phù hợp?
A. Dùng mix-blend-mode trên toàn bộ văn bản
B. Xếp linear-gradient trước url() ở background
C. Dùng background-repeat trên hình ảnh nền
D. Dùng opacity:0.5 cho cả banner và chữ
Đáp án đúng: B

Một thẻ sản phẩm cần bóng đổ bên ngoài mà không dịch chuyển phần tử trong luồng bố cục; property nào phù hợp?
A. Dùng margin cho bóng của card
B. Dùng outline-offset cho bóng của card
C. Dùng translate cho bóng của card
D. Dùng box-shadow cho bóng của card
Đáp án đúng: D

Một bảng giá cần tạo đường viền gradient có góc bo mà không dùng ảnh; nên thử cơ chế CSS nào?
A. Dùng nền nhiều lớp với background-clip
B. Dùng border-style:gradient cho đường viền
C. Dùng outline-style:gradient cho phần viền
D. Dùng border-collapse:gradient trên card
Đáp án đúng: A

Một nút chỉ thay đổi trạng thái khi hover và focus, cần chuyển tiếp màu nền nhẹ không làm lệch layout; dùng gì?
A. Transition thuộc tính display trực tiếp
B. Transition thuộc tính background-color
C. Animation liên tục trên margin-left
D. Transition thuộc tính font-family
Đáp án đúng: B

Một hiệu ứng hover nâng card lên vài pixel, mục tiêu là tránh liên tục tính lại layout; thuộc tính nên animate là gì?
A. Dùng top trên phần tử position:static
B. Dùng margin-top để đẩy cả bố cục
C. Dùng height để làm lệch các khối khác
D. Animate transform:translateY trên card
Đáp án đúng: D

Một skeleton loading đang nhấp nháy vô hạn, người dùng bật giảm chuyển động; cần đáp ứng gì?
A. Tăng animation-duration khi giảm chuyển động
B. Giảm animation khi prefers-reduced-motion:reduce
C. Đặt animation-iteration-count:infinite
D. Chuyển animation sang filter:blur lớn
Đáp án đúng: B

Một nút có transition và animation, khi người dùng chọn giảm chuyển động cần áp dụng cách kiểm tra nào?
A. Chỉ kiểm tra animation mà bỏ qua transition
B. Chỉ ẩn nút trong chế độ reduced motion
C. Chỉ chuyển đổi background mà không cần thử
D. Kiểm tra transition và animation khi reduce
Đáp án đúng: D

Một cửa sổ thông tin bật hiệu ứng fade, nhưng trên máy bật forced-colors viền gần như biến mất; nên làm gì?
A. Dùng box-shadow làm dấu hiệu duy nhất
B. Dùng viền hệ thống khi forced-colors
C. Dùng gradient làm đường viền duy nhất
D. Dùng opacity nhỏ cho toàn bộ hộp
Đáp án đúng: B

Một menu sticky che nội dung dưới chân trang khi người dùng zoom và dùng màn hình thấp; cần kiểm tra gì?
A. Chỉ thử cùng một viewport desktop rộng
B. Chỉ tăng z-index menu lên giá trị cực lớn
C. Thử zoom, viewport thấp và vùng cuộn
D. Chỉ tăng chiều cao menu cố định bằng px
Đáp án đúng: C

Một carousel ảnh dùng cuộn ngang native, muốn các item dừng ở vị trí rõ ràng khi vuốt; dùng gì?
A. Dùng position:sticky cho mọi slide
B. Dùng overflow:hidden để tắt thao tác cuộn
C. Dùng background-position cho từng slide
D. Dùng scroll-snap-type và scroll-snap-align
Đáp án đúng: D

Một gallery thiết kế desktop có sidebar và vùng thumbnail, khi xuống 360px muốn ảnh chính lên đầu; cách nào dễ bảo trì?
A. Đặt grid-template-areas theo breakpoint
B. Dùng z-index thay đổi thứ tự đọc DOM
C. Dùng opacity:0 ẩn ảnh chính ở 360px
D. Dùng float:right cho mọi phần tử nhỏ
Đáp án đúng: A

Một component dùng hiệu ứng blur sau lưng qua backdrop-filter nhưng trình duyệt đích không hỗ trợ; cách ứng xử nào đúng?
A. Bắt buộc trình duyệt hỗ trợ backdrop-filter
B. Tạo nền dự phòng rồi dùng @supports
C. Ẩn text khi @supports trả về false
D. Dùng opacity:0 để bỏ hoàn toàn nền
Đáp án đúng: B

Một trang chứa nhiều recipe HTML/CSS và muốn so ảnh chụp giao diện ở 320px, 768px, 1440px; điều gì cần đối chiếu?
A. Bố cục, focus, overflow, reduced motion
B. Chỉ so màu nền ở mỗi chiều rộng viewport
C. Chỉ so số dòng CSS của từng bản recipe
D. Chỉ so kích thước ảnh nguồn trong dự án
Đáp án đúng: A
