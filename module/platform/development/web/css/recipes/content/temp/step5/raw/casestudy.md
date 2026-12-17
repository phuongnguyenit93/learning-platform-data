Một trang giới thiệu sản phẩm dùng khối hero chiếm toàn chiều cao màn hình, nhưng thanh địa chỉ trên điện thoại làm nút đăng ký bị đẩy ra khỏi vùng nhìn khi dùng đơn vị vh truyền thống.
Một biểu mẫu đăng nhập cần căn giữa cả hai chiều trên màn hình lớn, nhưng khi bàn phím ảo mở ở điện thoại, các trường dưới cùng bị che và trang không còn cuộn được.
Một danh mục sản phẩm cần hiển thị từ một đến bốn cột theo không gian thực tế, nhưng bố cục Grid hiện tại tạo cột quá hẹp khi tên sản phẩm dài.
Một thẻ thông tin có chuỗi mã đơn hàng không có khoảng trắng khiến cột Grid tràn khỏi container, dù các track đang được khai báo theo đơn vị fr.
Một thanh công cụ dùng Flexbox chứa ô tìm kiếm dài, nhưng thuộc tính kích thước tối thiểu mặc định khiến nút hành động bị đẩy khỏi màn hình hẹp.
Một trang tài liệu có thanh điều hướng bên trái cố định khi cuộn, nhưng position: sticky không hoạt động vì một phần tử tổ tiên thiết lập overflow không phù hợp.
Một ứng dụng quản trị có header, nội dung ngắn và footer, nhưng footer nổi giữa màn hình khi trang ít dữ liệu thay vì nằm sát đáy vùng xem.
Một trang bài viết cần giới hạn chiều rộng dòng để dễ đọc, nhưng trên điện thoại phần đệm hai bên làm nội dung chỉ còn một cột chữ rất hẹp.
Một màn hình thanh toán đặt tóm tắt đơn hàng cạnh biểu mẫu địa chỉ ở desktop, nhưng tóm tắt che nút xác nhận khi chuyển sang chiều rộng nhỏ.
Một banner khuyến mãi chồng nhẹ lên ảnh hero, nhưng các lớp stacking context mới từ transform khiến phần banner bị ẩn dưới nền không mong muốn.
Một thanh điều hướng chứa nhãn được dịch sang ngôn ngữ dài hơn, khiến các mục Flexbox không xuống dòng và che mất nút đăng nhập ở mức zoom 200%.
Một dãy thẻ gói dịch vụ cần có chân thẻ chứa nút nằm ngang nhau, nhưng phần mô tả có số dòng khác nhau làm chiều cao từng thẻ lệch đáng kể.
Một thanh điều hướng ở đáy điện thoại dùng position: fixed, nhưng vùng an toàn của thiết bị có home indicator khiến các nút nằm quá sát cạnh màn hình.
Một trang mục lục có liên kết anchor tới các đề mục, nhưng header sticky che mất tiêu đề sau khi người dùng mở liên kết trực tiếp.
Một biểu mẫu đăng ký chia hai cột và phải hỗ trợ nội dung tiếng Ả Rập, nhưng margin-left và các vị trí hardcode khiến bố cục đảo chiều không đúng.
Một gallery ảnh sản phẩm chứa ảnh chân dung và phong cảnh, khiến hàng thẻ nhảy chiều cao vì thiếu tỷ lệ khung hình ổn định trước khi tải ảnh.
Một dashboard có sidebar với chiều rộng cố định, nhưng trên màn hình laptop nhỏ phần nội dung chính không đủ chỗ hiển thị biểu đồ.
Một trang sự kiện có ảnh đại diện vượt khỏi thẻ bằng margin âm, nhưng vùng tương tác và đường viền bo tròn bị cắt khi container đặt overflow: hidden.
Một bảng sản phẩm sắp xếp lại thứ tự thẻ bằng grid-auto-flow: dense để lấp chỗ trống, nhưng người dùng bàn phím di chuyển focus theo thứ tự DOM khác thứ tự trực quan.
Một dãy card dùng margin riêng trên từng thẻ để tạo khoảng cách, nhưng khi chuyển từ bố cục ngang sang dọc xuất hiện lề thừa ở cuối hàng.
Một bảng dữ liệu có nhiều cột cần xem trên điện thoại, nhưng phương án co toàn bảng thành chữ rất nhỏ làm người dùng không thể đọc và thao tác.
Một card có thể xuất hiện trong cột sidebar hoặc nội dung rộng, nhưng breakpoint dựa trên viewport không phản ánh chiều rộng thực sự của chính card.
Một mẫu Grid dùng container query để đổi hướng thành phần, nhưng quy tắc không bao giờ áp dụng vì tổ tiên cần theo dõi chưa được thiết lập làm query container.
Một bộ lọc đặt bên cạnh danh sách sản phẩm thay đổi chiều rộng theo ngăn chứa, nhưng media query chỉ dựa vào màn hình nên bố cục gãy trong cửa sổ chia đôi.
Một dashboard yêu cầu các nhãn biểu đồ trong card con bám lưới của phần cha, nhưng trình duyệt được hỗ trợ không đồng đều với subgrid và cần biến thể dự phòng.
Một bố cục biểu mẫu nhiều cột có nhãn dài khác nhau, nhưng các hàng không căn thẳng do mỗi nhóm trường tự xác định độ rộng nhãn.
Một header có logo, tìm kiếm và giỏ hàng, nhưng tại kích thước trung gian ô tìm kiếm chiếm quá nhiều không gian khiến giỏ hàng nằm ngoài vùng xem.
Một trang giới thiệu có ít nội dung ở vài chuyên mục và rất nhiều nội dung ở chuyên mục khác, nhưng giải pháp footer dùng position: absolute làm nội dung dài bị đè lên.
Một bài báo có ảnh tác giả nổi bên trái đoạn đầu, nhưng ảnh float khiến tiêu đề phụ và nội dung bên dưới bị quấn chữ không đúng ý thiết kế.
Một dòng thời gian có các mốc và đường nối trang trí, nhưng đường nối chồng lên chữ khi nội dung mô tả ở mỗi mốc dài khác nhau.
Một danh sách bộ lọc dạng chip cuộn ngang trên điện thoại, nhưng thao tác cuộn bị giật vì mỗi chip bật scroll snap ở vị trí không phù hợp.
Một menu thả xuống CSS-only mở bằng hover nhưng không thể giữ mở khi người dùng di chuyển focus qua các liên kết con bằng bàn phím.
Một trang tạp chí dùng CSS columns để tạo nhiều cột văn bản, nhưng hình ảnh và tiêu đề mục bị tách qua hai cột không mong muốn.
Một sidebar có vùng nội dung cuộn riêng, nhưng người dùng cuộn đến cuối sidebar rồi không thể tiếp tục cuộn trang chính trên thiết bị cảm ứng.
Một video giới thiệu phải giữ tỷ lệ khung hình khi thay đổi chiều rộng, nhưng iframe nhúng dùng chiều cao cố định gây khoảng trắng hoặc crop không đúng.
Một thư viện ảnh hiển thị thumbnail thống nhất kích thước, nhưng object-fit: cover cắt mất mặt người ở một số ảnh và cần tùy chỉnh vị trí trọng tâm.
Một bộ mẫu ảnh yêu cầu cùng một cấu trúc HTML hiển thị khung ngang và khung vuông, nhưng giá trị aspect-ratio hiện tại áp dụng cứng cho mọi biến thể.
Một giao diện đạt chuẩn ở zoom 100% nhưng vỡ lưới khi người dùng phóng to 400%, khiến nút quan trọng không còn nhìn thấy hoặc truy cập được.
Một trang dùng Flexbox order để đưa nút mua lên đầu trên điện thoại, nhưng trình tự đọc và tab vẫn theo mã HTML, gây lệch giữa điều hướng và hiển thị.
Một trang đa ngôn ngữ cần hỗ trợ writing-mode dọc cho một phần nội dung, nhưng kích thước và vị trí đang phụ thuộc hoàn toàn vào top, left và width.
Một hóa đơn HTML cần bản in A4 rõ ràng, nhưng màu nền, menu điều hướng và các khối sticky vẫn xuất hiện khi người dùng in hoặc lưu PDF.
Một hộp thoại nổi có z-index rất lớn nhưng vẫn ở sau thanh header, vì một phần tử tổ tiên tạo stacking context tách biệt.
Một thanh điều hướng sticky nằm trong wrapper có overflow: auto, khiến hành vi bám dính khác với yêu cầu bám theo viewport khi trang cuộn.
Một menu mobile được xây chỉ bằng checkbox và CSS, nhưng khi mở không quản lý focus hoặc đóng bằng Escape như người dùng kỳ vọng ở một navigation drawer.
Một trang quản trị đặt danh sách mục bên trái và nội dung chi tiết bên phải, nhưng trên điện thoại cả hai khối vẫn chen cùng một hàng.
Một cảnh báo ở đầu viewport dùng position: fixed và phủ lên vùng focus của nút đóng popup khi người dùng tab qua giao diện.
Một mẫu card đặt icon trước văn bản bằng margin-left, nhưng trong giao diện RTL khoảng cách và vị trí icon trở nên sai chiều.
Một bộ card cần nền và bóng thống nhất dù nội dung mỗi card có độ dài khác nhau, nhưng min-height cố định gây tràn nội dung khi font tăng.
Một landing page dùng nhiều font-size pixel cố định, khiến tỷ lệ tiêu đề và khoảng cách không hài hòa khi người dùng thay đổi kích thước chữ mặc định.
Một trang nội dung sử dụng margin-top cho từng thành phần nhưng gặp hiện tượng margin collapsing giữa tiêu đề đầu và container cha, tạo khoảng trắng ngoài dự kiến.
Một thư viện mẫu cần tạo layout ba cột với cột giữa ưu tiên nội dung và hai cột phụ co giãn, nhưng breakpoint cứng khiến các vùng đè lên nhau ở độ rộng trung gian.
Một nút chính có hiệu ứng nâng nhẹ khi hover, nhưng người dùng bàn phím không nhận được tín hiệu focus-visible tương đương.
Một hệ thống thiết kế có nút primary và secondary trên cả nền sáng lẫn tối, nhưng chỉ đổi màu nền mà chưa bảo đảm tương phản chữ và trạng thái focus.
Một icon button chỉ chứa hình kính lúp và không có văn bản, khiến người dùng công nghệ hỗ trợ không biết đây là nút tìm kiếm mặc dù CSS hiển thị đẹp.
Một nút đang disabled giảm opacity quá thấp làm chữ khó đọc, trong khi bản xem trước chưa phân biệt trạng thái vô hiệu với trạng thái đang tải.
Một danh sách liên kết có trạng thái visited và focus gần giống nhau, khiến người dùng bàn phím khó nhận diện vị trí hiện tại khi duyệt trang.
Một bộ nhãn trạng thái nhỏ nằm bên cạnh tiêu đề có nhiều dòng, nhưng badge không xuống hàng và tràn ra ngoài card ở màn hình hẹp.
Một nhóm tag có thể xóa được dùng nút đóng rất nhỏ trong mỗi tag, khiến vùng chạm trên điện thoại quá bé và focus ring bị clip.
Một breadcrumb gồm nhiều cấp đường dẫn nhưng khi dịch nhãn sang tiếng dài, cấu trúc buộc nằm một dòng và đẩy nội dung chính khỏi viewport.
Một hệ tab được làm từ liên kết anchor và CSS :target, nhưng khi đổi tab trang nhảy vị trí cuộn và hành vi bàn phím không giống một tab widget có quản lý focus.
Một nhóm tùy chọn được dựng thành tab bằng radio button và CSS, nhưng nhãn có thể nhấn được trong khi các thành phần không thể hiện ngữ nghĩa tab rõ ràng với trình đọc màn hình.
Một mục FAQ dùng details và summary cho cơ chế đóng mở không cần JavaScript, nhưng icon mũi tên chưa phản ánh đúng trạng thái open và nội dung bị mất khoảng cách.
Một thành phần details muốn thay marker mặc định bằng icon tùy chỉnh, nhưng khi ẩn marker quá mạnh sẽ làm mất dấu hiệu có thể mở rộng với người dùng.
Một công tắc điều khiển tùy chọn được thiết kế bằng checkbox ẩn khỏi màn hình, nhưng cách ẩn khiến người dùng bàn phím không thể lấy focus để bật tắt.
Một nhóm radio chọn hình thức giao hàng có thiết kế thẻ lớn, nhưng CSS tùy biến làm mất vòng focus và vùng bấm của input native.
Một giao diện upload cần kiểu nút chọn tệp phù hợp thương hiệu, nhưng cách ẩn input file khiến nhãn không kích hoạt được bộ chọn trên một số trình duyệt.
Một select native dùng mũi tên trang trí tự vẽ, nhưng trong chế độ forced-colors biểu tượng biến mất và vùng tương tác thiếu chỉ dấu focus.
Một biểu mẫu có trường lỗi sau khi nhập dữ liệu, nhưng CSS dùng :invalid ngay từ khi mở trang làm mọi trường bắt buộc đều hiện màu đỏ trước tương tác.
Một ô nhập có floating label dựa vào :placeholder-shown, nhưng khi trình duyệt autofill, nhãn bị đè lên giá trị được điền tự động.
Một form đăng ký dùng dấu sao cho trường bắt buộc mà không có cách chú thích nhất quán, khiến trạng thái required chỉ thể hiện qua màu và ký hiệu nhỏ.
Một nhóm input có prefix đơn vị tiền tệ và suffix chọn mã tiền, nhưng focus-within chỉ đổi viền của ô input chứ không đổi cả container.
Một thành phần thông báo lỗi chỉ có border đỏ, khiến người bị giảm thị lực hoặc dùng chế độ tương phản cao không phân biệt được trạng thái lỗi.
Một biểu mẫu thanh toán có hai cột tên và họ trên desktop, nhưng ở điện thoại trường ngắn vẫn đặt cạnh nhau khiến vùng chạm bị thu hẹp.
Một ô tìm kiếm có gợi ý tự hoàn thành cần hiện theo từ khóa, nhưng nhóm chỉ cho phép HTML/CSS thuần nên cần làm rõ phần logic động không thể tái hiện chỉ bằng style.
Một nhóm cần mô phỏng một popover thông tin bằng thuộc tính HTML popover và CSS, nhưng bản xem trước chưa có biến thể khi trình duyệt không hỗ trợ đầy đủ.
Một tooltip cần neo cạnh nút nhỏ, nhưng phương án CSS anchor positioning chưa được bảo đảm trên toàn bộ danh sách trình duyệt mục tiêu.
Một tooltip hướng dẫn mở khi hover, nhưng người dùng chỉ dùng bàn phím không thể xem nội dung vì không có trạng thái focus và quan hệ mô tả rõ ràng.
Một card được làm toàn bộ thành vùng nhấn đồng thời chứa link đọc thêm, khiến phần tử tương tác lồng nhau và thứ tự tab trở nên khó đoán.
Một mẫu bảng giá sử dụng checkbox để đổi chu kỳ tháng và năm bằng CSS, nhưng thay đổi giá hiển thị không tương ứng với dữ liệu tính phí thực tế.
Một hàng bảng giá có ba gói khác nhau và nút lựa chọn, nhưng khi mô tả tính năng dài hơn các cột không còn đồng đều và nút lệch hàng.
Một bảng so sánh tính năng có hàng chục cột, nhưng khi màn hình hẹp CSS ép chữ nhỏ đến mức người dùng không thể đọc tiêu đề cột.
Một progress bar chỉ dùng màu xanh để diễn đạt mức hoàn thành, khiến người dùng không biết phần trăm nếu không nhìn được màu hoặc nghe được trạng thái.
Một thành phần các bước thanh toán đánh dấu bước hiện tại bằng CSS class, nhưng cấu trúc HTML không cung cấp thông tin bước hiện tại cho công nghệ hỗ trợ.
Một card tải dữ liệu dùng skeleton shimmer liên tục, nhưng khi người dùng bật giảm chuyển động hiệu ứng vẫn chạy và gây khó chịu.
Một thông báo toast mẫu được hiển thị bằng CSS với animation tự biến mất, nhưng khi chưa có JavaScript để thông báo trạng thái thật, nội dung và thời điểm ẩn gây hiểu lầm.
Một danh sách avatar được tạo từ tên viết tắt trong HTML và có màu nền CSS, nhưng khi ảnh cá nhân hỏng phần thay thế không còn nhãn có nghĩa.
Một trạng thái online được vẽ bằng chấm màu xanh cạnh tên người dùng, nhưng trong chế độ không màu không có văn bản nào phân biệt trạng thái.
Một menu con dài dùng details để mở, nhưng khi cuộn bằng bàn phím phần nội dung bị cắt do container giới hạn chiều cao và overflow.
Một thanh điều hướng mobile chỉ mở qua :hover hoặc :focus-within, nhưng không có cơ chế đóng và quản lý trạng thái tương đương menu dialog hoàn chỉnh.
Một form tìm kiếm cần giãn rộng khi nhận focus, nhưng transition width làm các nút cạnh bên di chuyển và tạo layout shift gây mất vị trí tương tác.
Một mẫu ô nhập mã xác thực gồm sáu ô trang trí nhưng không có logic chuyển focus hoặc dán mã, khiến ví dụ thuần CSS bị hiểu nhầm là component nhập OTP hoàn chỉnh.
Một thanh phân trang có nhiều nút số nhỏ, nhưng phiên bản mobile không bảo đảm vùng chạm và làm mất chỉ dấu trang đang được chọn.
Một dãy chip bộ lọc có trạng thái selected, nhưng CSS chỉ đổi màu nền mà không biểu đạt trạng thái đã chọn thông qua nhãn hoặc thuộc tính HTML.
Một timeline dọc có các mốc và ảnh minh họa xen kẽ, nhưng phần tử trang trí pseudo-element che mất nội dung khi người dùng zoom chữ.
Một bộ đánh giá sao dùng radio buttons và CSS để tô số sao được chọn, nhưng việc đặt input ẩn làm mất khả năng chọn bằng bàn phím.
Một bộ testimonial hiển thị theo carousel chỉ dùng scroll snap, nhưng không có dấu chỉ vị trí slide và thứ tự focus không phù hợp khi cuộn ngang.
Một khối accordion nhiều tầng dùng details lồng nhau, nhưng icon xoay và margin của các cấp làm người dùng khó biết đang mở cấp nào.
Một trang FAQ có liên kết trực tiếp tới từng câu hỏi details, nhưng khi truy cập bằng hash mục cần xem không tự mở như thiết kế kỳ vọng.
Một bảng điều khiển có popup giới thiệu CSS-only dùng popover, nhưng người dùng yêu cầu hành vi modal chặn focus nền mà HTML popover thông thường không bảo đảm.
Một mẫu menu tooltip hiển thị trên thiết bị cảm ứng, nhưng không thể dựa vào hover để kích hoạt và cần phân biệt hover-capable với coarse pointer.
Một nút CTA dài được dịch sang tiếng Đức làm vỡ thẻ do padding và white-space: nowrap, trong khi thiết kế cần phù hợp ở màn hình 320px.
Một bộ thẻ thông tin có nhiều nội dung ẩn khi collapsed, nhưng nút mở rộng CSS-only phải có trạng thái và nhãn HTML rõ ràng thay vì chỉ dùng biểu tượng.
Một hộp thoại thiết kế đẹp nhưng các nút đóng và xác nhận không có focus ring, khiến yêu cầu điều hướng chỉ bằng bàn phím không được đáp ứng.
Một biểu mẫu áp dụng ::placeholder làm nhãn thay thế, khiến khi bắt đầu nhập người dùng không còn biết trường dữ liệu yêu cầu gì.
Một bộ thành phần cần hiển thị thông báo thành công tạm thời, nhưng HTML/CSS thuần không tự phát sinh thông báo khi lưu dữ liệu xong nên bản xem trước phải xác định rõ phạm vi trình diễn.
Một blog có hệ thống tiêu đề H1-H4 nhưng CSS dùng chung font-size làm mất thứ bậc thị giác, khiến người đọc khó nhận ra cấu trúc bài viết.
Một tiêu đề hero dùng font-size rất lớn bằng đơn vị vw, nhưng trên điện thoại chữ quá nhỏ và trên màn hình siêu rộng chữ đè lên ảnh.
Một tiêu đề dài trên card cần được cân bằng số dòng, nhưng khi dùng text-wrap: balance kết quả khác nhau tùy khả năng hỗ trợ trình duyệt.
Một khối mô tả dài bị xuất hiện từ đơn lẻ trên dòng cuối, khiến nhóm muốn thử text-wrap: pretty nhưng phải giữ phương án fallback cho trình duyệt không hỗ trợ.
Một giao diện tiếng Việt dùng font có dấu thanh cao, nhưng line-height quá thấp làm dấu bị cắt khi văn bản hiển thị hai dòng trong nút.
Một bảng dữ liệu chứa URL và mã hash dài không có điểm ngắt, khiến cột vượt khỏi viewport mặc dù đã giới hạn max-width của container.
Một thư viện mẫu typography dùng font variable, nhưng khi khai báo @font-face sai khoảng font-weight, các weight trung gian bị trình duyệt tổng hợp ngoài ý muốn.
Một trang có font web được preload bằng loại tài nguyên hoặc crossorigin không khớp, khiến trình duyệt tải lại font và làm chậm thời điểm hiển thị chữ.
Một website chuyển sang font web khác nhưng font fallback có metric lệch nhiều, khiến layout shift xảy ra khi font tải xong trên mạng chậm.
Một bài viết dùng font-display: swap để hiện chữ sớm, nhưng sau khi font thay thế vào các dòng chữ đổi vị trí và làm ảnh hưởng đến bố cục.
Một khối code dài trong bài hướng dẫn bị tràn khỏi màn hình hẹp, khiến thanh cuộn ngang phải được giới hạn trong khối code chứ không làm cả trang cuộn ngang.
Một trang đọc sách cần giới hạn dòng khoảng dễ đọc theo đơn vị ch, nhưng ở kích thước chữ lớn nội dung vẫn phải co theo chiều rộng viewport.
Một đoạn văn có cả tiếng Anh và ngôn ngữ viết từ phải sang trái, khiến dấu câu và thành phần inline bị đặt sai chiều do bố cục chưa tính tới direction.
Một danh sách tiêu đề sản phẩm chỉ được hiện tối đa hai dòng, nhưng sau khi cắt bằng line-clamp người dùng không thể truy cập phần tên đầy đủ trong giao diện.
Một label form có tên trường rất dài do yêu cầu pháp lý, nhưng thiết kế flex đặt chiều rộng cố định cho label làm phần chữ che input.
Một mẫu typography có chữ màu xám nhạt trên nền trắng để trông tinh tế, nhưng độ tương phản không đủ khi kiểm tra trong các điều kiện hiển thị khác nhau.
Một bảng giá phải căn thẳng hàng các con số, nhưng font tỷ lệ làm vị trí chữ số thay đổi chiều rộng khi giá cập nhật trong bản xem trước.
Một trang cho phép người dùng chọn văn bản để sao chép, nhưng màu ::selection hiện tại khiến chữ gần như không đọc được khi được bôi đen.
Một bài viết có drop cap lớn ở đầu đoạn, nhưng trên màn hình hẹp ký tự đầu phủ lên chữ xung quanh và phá bố cục dòng.
Một trang tin có trích dẫn blockquote với đường viền trái, nhưng khi hiển thị RTL đường viền không chuyển sang cạnh hợp lý.
Một giao diện dùng hyphens: auto cho đoạn văn dài, nhưng tài liệu HTML không có lang đúng nên ngắt từ không hoạt động như mong đợi.
Một hệ thống thiết kế dùng rem cho font nhưng định nghĩa chiều cao button cứng bằng px, khiến chữ phóng to bị cắt mất dòng.
Một biểu mẫu có thông báo lỗi dạng đoạn văn nhỏ hơn chữ input rất nhiều, khiến người dùng tăng text size vẫn khó đọc nội dung hướng dẫn.
Một hero có ảnh nền sáng phía bên trái và tối bên phải, khiến chữ trắng nằm trên vùng sáng mất tương phản khi background-position thay đổi theo màn hình.
Một mẫu nền sọc chéo bằng repeating-linear-gradient trông tốt ở desktop, nhưng trên màn hình mật độ điểm ảnh cao sọc mảnh xuất hiện hiện tượng moiré.
Một trang landing dùng radial-gradient để tạo điểm sáng sau tiêu đề, nhưng khi nội dung dài hoặc ngôn ngữ đổi điểm sáng nằm lệch khỏi phần cần nhấn mạnh.
Một thành phần cần nền chấm bi bằng CSS gradient để không dùng ảnh, nhưng kích thước lặp và độ tương phản khiến nền gây rối mắt phía sau nội dung.
Một thẻ thành viên có đường viền gradient bo góc, nhưng cách kết hợp border-image và border-radius làm góc không khớp với thiết kế.
Một thanh thông tin dùng hiệu ứng kính mờ backdrop-filter, nhưng trên thiết bị không hỗ trợ hoặc trong chế độ giảm trong suốt, chữ khó đọc vì nền không đủ đặc.
Một ảnh hero dùng mask-image để làm mờ cạnh trái, nhưng khi thiếu hỗ trợ mask lớp chữ đặt bên cạnh có nguy cơ mất tương phản.
Một nền background-attachment: fixed cho hiệu ứng chuyển động khi cuộn, nhưng trên thiết bị di động hành vi hiển thị không ổn định và có thể gây khó chịu.
Một trang sản phẩm có ảnh dùng object-fit: cover, nhưng sản phẩm bị cắt khỏi khung khi xem theo orientation dọc và cần biến thể bố cục.
Một hero dùng CSS background-image và media query để đổi ảnh theo màn hình, nhưng ảnh mang ý nghĩa nội dung lại không có văn bản thay thế nên cần cân nhắc cấu trúc picture và source.
Một thư viện mẫu nhúng video làm nền bằng HTML và CSS, nhưng trên màn hình hẹp video che nút và người dùng bật giảm chuyển động cần trải nghiệm thay thế.
Một logo đơn sắc đặt trên nền sáng và nền tối, nhưng CSS filter đảo màu làm phiên bản có màu thương hiệu bị biến dạng ngoài mong muốn.
Một bộ thẻ dùng ::before và ::after tạo hình minh họa, nhưng pseudo-element che nút khi nằm trên cùng lớp hiển thị và nhận pointer events.
Một banner có khối góc nhọn vẽ bằng clip-path, nhưng phần bóng đổ và vùng nhấn không khớp hình trang trí khi bo góc.
Một hệ thống màu dùng CSS custom properties kết hợp color-mix để tạo biến thể hover, nhưng fallback trên trình duyệt cũ không bảo đảm màu tương phản.
Một website theo màu hệ điều hành qua prefers-color-scheme, nhưng các control native vẫn mang theme khác vì thuộc tính color-scheme chưa được phối hợp.
Một trang ở chế độ forced-colors dùng background-image gradient để diễn đạt trạng thái quan trọng, nhưng nền trang trí bị loại và trạng thái không còn phân biệt được.
Một nút có màu nền động theo biến --brand, nhưng các biến thể thương hiệu có độ sáng rất khác nhau khiến màu chữ cố định không đủ tương phản.
Một theme thử màu oklch để tạo các bậc sắc đồng đều, nhưng bản xem trước cần xử lý trình duyệt cũ chưa hiểu color space này.
Một thẻ ảnh dùng filter: grayscale để mô tả sản phẩm hết hàng, nhưng người dùng không nhìn được màu không có cách nhận diện trạng thái tương đương.
Một trang in bị mất nội dung quan trọng vì màu chữ trong print stylesheet phụ thuộc background không được trình duyệt in ra theo mặc định.
Một tiêu đề dùng chữ tô gradient với background-clip: text, nhưng trong chế độ tương phản cao chữ có thể biến mất hoặc mất khả năng đọc.
Một trường input dùng box-shadow nhiều lớp làm viền focus, nhưng phần tử cha đặt overflow: hidden khiến focus indicator bị cắt mất.
Một trang có ảnh nền dạng pattern phủ toàn bộ, nhưng khi in tài liệu pattern tiêu tốn mực và che nội dung cần đọc.
Một card nổi có box-shadow rất nặng và nhiều lớp, nhưng khi cuộn hàng trăm card thiết bị cấu hình thấp xuất hiện tình trạng giật hình.
Một nút có hiệu ứng translateY khi hover và focus, nhưng người dùng đã bật prefers-reduced-motion vẫn phải xem chuyển động bật nảy.
Một link trong menu có transition thay đổi kích thước chữ khi focus, khiến các mục menu xê dịch và làm người dùng mất vị trí đang chọn.
Một icon mũi tên trong details xoay theo trạng thái open, nhưng CSS keyframe không phản ánh khi người dùng chọn giảm chuyển động.
Một accordion muốn chuyển động mượt khi mở, nhưng việc dùng height: auto trong transition có khả năng hỗ trợ khác nhau và có thể làm nội dung bị cắt.
Một skeleton loading dùng animation shimmer lặp vô hạn, nhưng khi một thiết bị cấu hình yếu chạy nhiều skeleton cùng lúc trang bị tụt FPS.
Một spinner biểu thị đang xử lý có hiệu ứng xoay liên tục, nhưng khi người dùng giảm chuyển động mẫu vẫn phải giữ tín hiệu trạng thái rõ ràng.
Một panel trượt từ cạnh vào với transform trong bản xem trước, nhưng nếu bỏ toàn bộ animation mà vẫn để panel ở trạng thái offscreen thì nội dung không còn truy cập được.
Một progress bar dùng animation thay đổi chiều rộng liên tục mà không có trạng thái tiến độ thực, khiến người xem hiểu nhầm tác vụ đã gần hoàn thành.
Một trang kể chuyện dùng scroll-driven animation để hiện nội dung từng phần, nhưng trên trình duyệt chưa hỗ trợ tính năng này các đoạn văn bị ẩn vô thời hạn.
Một gallery dùng CSS scroll snap khi cuộn ngang, nhưng khi focus chuyển qua các link trong slide khác trình duyệt cuộn đột ngột làm mất định hướng.
Một hero dùng parallax với background-position khi cuộn, nhưng khi bật prefers-reduced-motion hiệu ứng vẫn còn và gây khó chịu cho người xem.
Một header muốn đổi bóng khi bắt đầu cuộn bằng CSS scroll timeline, nhưng bản xem trước cần có kiểu mặc định khi tính năng chưa được hỗ trợ.
Một card muốn đổi màu viền khi input con có focus bằng :has, nhưng trình duyệt mục tiêu không đồng nhất mức hỗ trợ và cần phương án fallback.
Một khu vực form dùng :focus-within để tô nền cả nhóm, nhưng khi các input disabled hoặc không thể focus trạng thái nhóm lại thiếu chỉ dẫn trực quan.
Một thẻ hiệu ứng hover thay đổi top và left để di chuyển liên tục, khiến layout và paint bị tính lại quá nhiều trong quá trình tương tác.
Một ảnh giới thiệu áp blur rồi chuyển sang rõ nét khi hover, nhưng trải nghiệm bàn phím thiếu cách xem ảnh không bị blur.
Một thanh nổi dùng backdrop-filter với vùng blur lớn, nhưng các điện thoại yếu xử lý cuộn chậm hơn đáng kể khi hiệu ứng bật.
Một animation keyframes làm ba lớp trang trí chuyển động ở các tốc độ khác nhau, nhưng tổ hợp chuyển động gây rối mắt ở chế độ bình thường và cần bản giảm chuyển động.
Một loader CSS-only có ba chấm nhấp nháy, nhưng công nghệ hỗ trợ không nhận thông tin đang tải vì chỉ có pseudo-elements trang trí.
Một banner quảng cáo chạy ngang bằng animation và lặp liên tục, nhưng người dùng cần có cách dừng nội dung chuyển động hoặc tắt animation theo tùy chọn truy cập.
Một vòng focus được vẽ bằng outline ở nút đang transform, nhưng khi nút phóng to lớp focus nằm dưới card bên cạnh và biến mất một phần.
Một nhóm muốn animate CSS custom property bằng @property cho hiệu ứng màu, nhưng bản dựng cần tránh mất hiệu ứng hoặc lỗi hiển thị trên trình duyệt không hỗ trợ.
Một card chỉ thể hiện thông tin bổ sung khi hover, nhưng thiết bị cảm ứng không có hover ổn định khiến người dùng không thể đọc nội dung.
Một trang có custom scrollbar rất mảnh và tương phản thấp, khiến người dùng khó nhận biết vùng cuộn và các trình duyệt khác nhau hiển thị không giống nhau.
Một nút dùng animation màu quá nhanh khi được nhấn, nhưng hành vi nhấp nháy làm tăng nguy cơ khó chịu và không cần thiết cho tác vụ.
Một thư viện mẫu yêu cầu chuyển từ chế độ sáng sang tối bằng biến CSS, nhưng khi thay đổi theme các hiệu ứng transition trên toàn trang gây nhấp nháy chữ khó đọc.
Một giao diện dùng transform: scale cho card trên hover, nhưng card mở rộng che đường focus và nút của các card kề bên.
Một trang dùng animation delay để lần lượt xuất hiện các khối nội dung, nhưng khi người dùng giảm chuyển động một số khối vẫn bị ẩn cho đến hết thời gian delay.
Một menu tương tác chỉ xuất hiện bằng CSS :hover, nhưng khi thử Tab và Shift+Tab các mục con bị thu lại giữa chuỗi focus.
Một trang xem trước ở chiều rộng 320px có thanh cuộn ngang không mong muốn, nhưng nhóm chưa xác định phần tử nào tạo overflow do width cố định hoặc chuỗi dài.
Một bộ recipe đạt yêu cầu tại mức zoom 100% nhưng khi trình duyệt phóng 400% thẻ, biểu mẫu và nút điều hướng chồng lên nhau.
Một thanh modal dùng CSS-only không giữ focus trong vùng thoại, khiến người dùng Tab tới các liên kết phía sau dù modal đang hiển thị.
Một nút được tạo bằng div có onclick trong demo thay vì button, khiến mẫu giao diện không nhận thao tác Enter hoặc Space bằng bàn phím.
Một thành phần status chỉ dùng pseudo-element vẽ icon cảnh báo, khiến khi tắt CSS hoặc dùng trình đọc màn hình thông điệp trạng thái không được truyền đạt.
Một bộ recipe hoạt hình đẹp ở chế độ bình thường nhưng khi bật prefers-reduced-motion vẫn có chuyển động lặp vì media query chỉ tắt transition chứ không tắt animation.
Một giao diện màu tối dễ đọc trong theme tiêu chuẩn nhưng khi hệ điều hành bật forced-colors đường viền phân cách và vùng focus gần như biến mất.
Một trang mobile dùng font-size nhỏ để nhét vừa nhiều nội dung, nhưng khi người dùng tăng kích thước văn bản hệ điều hành các label và nút bị cắt.
Một bộ layout dùng ảnh và font tải chậm khiến nội dung nhảy vị trí khi tài nguyên đến, nhưng bản xem trước localhost chưa thể hiện CLS trên mạng yếu.
Một hồ sơ được in từ giao diện nhiều cột, nhưng khi dùng print preview các cột bị tách giữa trang và nút không cần thiết vẫn xuất hiện.
Một mẫu interface dùng màu và vị trí left/right cố định, nhưng khi đổi dir sang rtl các nút và biểu tượng hướng đi vẫn đặt ngược ý nghĩa.
Một trang điền form dùng thứ tự CSS order khác thứ tự DOM, khiến người dùng bàn phím phải Tab qua các trường theo thứ tự không tương ứng bố cục trực quan.
Một bộ component cần bảo đảm khả năng truy cập khi người dùng chỉ dùng bàn phím, nhưng bản xem trước chỉ có ảnh chụp tĩnh và không cung cấp cách kiểm tra thứ tự focus.
Một gallery muốn giữ phong cách tối giản bằng cách bỏ outline ở nút, nhưng không có chỉ dấu focus thay thế đạt độ tương phản khi điều hướng bằng bàn phím.
Một thiết kế sử dụng icon bên trong nút với chiều rộng 24px, nhưng trên điện thoại mục tiêu chạm quá nhỏ gây nhấn nhầm ở các nút đặt cạnh nhau.
Một trang có nhiều khối văn bản tự động thay đổi chiều cao, nhưng người dùng dùng chế độ phóng chữ khiến phần nội dung bị cắt do max-height cố định.
Một stylesheet toàn cục dùng selector button để trang trí mọi nút, nhưng trong bản xem trước nhiều recipe các định dạng vô tình ảnh hưởng lẫn nhau.
Một thư viện recipe cần phân phối mã HTML/CSS độc lập, nhưng mỗi ví dụ đang dựa vào các class và CSS custom properties không có trong phần mã được cung cấp.
Một danh mục recipe dựng bản xem trước trực tiếp trong document trang chủ thay vì cách ly bằng iframe, khiến CSS global ghi đè style của snippet và làm lệch kết quả khi sao chép.
Một ví dụ card CSS có nhiều biến thể màu và kích thước, nhưng người học chỉ thấy ảnh chụp mà không biết thay đổi biến CSS nào để tùy chỉnh.
Một thư viện bố cục ghi chú breakpoint duy nhất theo pixel cố định, nhưng các ví dụ được nhúng trong container nhỏ khiến hành vi responsive không giống trình duyệt toàn màn hình.
Một trang giới thiệu mỗi recipe bằng mã nguồn có thể sao chép, nhưng khi người học chạy HTML độc lập còn thiếu thẻ meta viewport và font fallback nên bố cục mobile khác bản xem trước.
Một mẫu bố cục sử dụng font từ dịch vụ bên ngoài không có fallback, khiến khi offline toàn bộ kích thước chữ thay đổi và ví dụ khó tái hiện.
Một recipe dùng ảnh URL bên ngoài không tồn tại lâu dài, khiến bản xem trước vỡ sau vài tháng dù mã HTML/CSS chính vẫn hợp lệ.
Một bộ recipe gồm nhiều animation nhưng bản xem trước không có cách mô phỏng prefers-reduced-motion, khiến người học không phát hiện lỗi chuyển động khi kiểm tra.
Một thành phần CSS dùng :has và container query nhưng tài liệu không chỉ ra môi trường hỗ trợ tối thiểu, khiến người dùng đem mã sang trình duyệt cũ gặp giao diện khác.
Một ví dụ sử dụng CSS anchor positioning thử nghiệm mà không có @supports fallback, khiến tooltip không ở đúng vị trí trên môi trường không hỗ trợ.
Một bộ mẫu chia style thành các cascade layers, nhưng khi người học thêm quy tắc ngoài layer thứ tự ưu tiên thay đổi làm nút mất màu thương hiệu.
Một CSS recipe cố làm selector rất đặc hiệu để chống override, nhưng khi tích hợp vào ứng dụng lớn nhóm không tùy chỉnh được màu và khoảng cách bằng lớp theme.
Một thư viện mẫu áp dụng :where để giảm specificity, nhưng quy tắc của host application vô tình ghi đè style quan trọng vì không có ranh giới và hướng dẫn tích hợp.
Một hệ thống dùng CSS custom properties làm token giao diện, nhưng các biến thể spacing nhỏ, vừa và lớn không được kiểm tra với nội dung tiếng Việt dài và font phóng to.
Một mẫu dropdown phụ thuộc JavaScript để quản lý trạng thái nhưng được gắn nhãn HTML/CSS thuần, khiến người học sao chép chỉ phần mã CSS và nhận giao diện không thể mở.
Một bộ bài thực hành có bản xem trước bàn phím nhưng chỉ kiểm tra click chuột, khiến lỗi focus-visible, tab order và trạng thái details chưa được phát hiện.
Một mẫu card dùng media query theo viewport, nhưng khi người học chỉ thu hẹp container của card bên trong iframe mà không đổi viewport của iframe, bố cục card vẫn giữ nguyên.
Một recipe nền gradient kết hợp chữ nổi không có biến thể sáng/tối, khiến khi người học đổi theme màu chữ và background không còn đủ tương phản.
Một dự án muốn cho người học tái hiện cùng một hiệu ứng trên Chrome, Firefox và Safari, nhưng ảnh chụp so sánh chưa kiểm tra các khác biệt về rendering của font, blur và clip-path.
Một bộ ví dụ cần trình bày giải thích kỹ thuật kèm mã HTML/CSS chạy độc lập, nhưng phần mô tả chưa nêu lý do chọn Grid, Flexbox hay positioning cho bài toán bố cục.
Một trang giới thiệu mẫu animation có nút phát lại nhưng chỉ dùng HTML/CSS, khiến yêu cầu phát lại theo click không thể hoàn thành bằng kiểu hover hiện có và cần nêu rõ ranh giới tương tác.
Một thư viện snippet dùng selector trùng tên .card và .button cho mọi mẫu, khiến khi dán hai snippet vào cùng một trang các bộ quy tắc của chúng ghi đè nhau.
Một recipe có ảnh minh họa nhỏ dễ hiểu nhưng không có bộ nội dung biên như từ dài, số lượng item thay đổi và ảnh thiếu, khiến bản tùy chỉnh dễ tràn.
Một nhóm muốn thử recipe ở thiết bị di động và bàn phím, nhưng chưa có ma trận kiểm tra màn hình hẹp, hover không khả dụng, zoom, trạng thái focus và giảm chuyển động.
Một thư viện mẫu giới thiệu hiệu ứng skeleton và loader nhưng không có nhãn nêu đây chỉ là trình diễn thị giác, khiến người dùng nhầm chúng với trạng thái tải thật từ API.
