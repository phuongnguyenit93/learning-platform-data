Khi xây một thư viện CSS recipes dùng HTML và CSS thuần, bạn sẽ xác định cấu trúc tối thiểu của từng mẫu gồm bản xem trước, mã nguồn chạy được và phần giải thích để người học dễ kiểm chứng như thế nào?
Một mẫu giao diện trông đúng trong bản xem trước nhưng sai khi người dùng sao chép HTML và CSS sang trang khác, bạn sẽ điều tra các style phụ thuộc ngầm và xây dựng ví dụ độc lập ra sao?
Bạn sẽ giải thích cách box model, box-sizing và kích thước nội dung phối hợp để một thẻ card có padding và border không vượt chiều rộng cột đã định như thế nào?
Khi trình duyệt áp dụng margin mặc định của heading và paragraph làm các recipe có khoảng cách khác nhau, bạn sẽ quyết định phần reset và phần style minh họa ở phạm vi nào?
Một thành phần bị thay đổi kích thước do phần tử con có nội dung dài không ngắt được, bạn sẽ dùng khái niệm intrinsic sizing để phân tích nguyên nhân và giới hạn khung như thế nào?
Khi hai margin dọc của các block liền nhau không cộng như dự kiến, bạn sẽ giải thích margin collapsing và cách lựa chọn cấu trúc layout phù hợp cho recipe ra sao?
Một container có phần tử float làm nền của nó bị co chiều cao, bạn sẽ phân tích block formatting context và cách khắc phục mà không tạo hiệu ứng ngoài ý muốn như thế nào?
Bạn sẽ thiết kế hệ biến CSS custom properties cho spacing, màu, radius và shadow để các recipe có thể đổi theme mà không cần sửa nhiều selector riêng lẻ như thế nào?
Khi một recipe hoạt động nhờ selector có specificity quá cao và khó tái sử dụng, bạn sẽ so sánh chiến lược đặt tên lớp, cascade layers và :where() để kiểm soát khả năng ghi đè như thế nào?
Một trang demo nạp nhiều đoạn CSS độc lập với nhau, nhưng selector chung cho button làm biến dạng mẫu khác, bạn sẽ tổ chức phạm vi style và quy tắc đặt tên class ra sao?
Bạn sẽ dùng @layer để sắp xếp reset, token, component và utility trong một bộ sưu tập recipe, đồng thời xác định cách người dùng tùy chỉnh mà không cần !important như thế nào?
Khi một quy tắc CSS không áp dụng dù selector đúng, bạn sẽ lần theo cascade origin, specificity, inheritance và thứ tự khai báo trong DevTools như thế nào?
Một mẫu component có biến thể dark và light nhưng các giá trị custom property được thừa kế từ trang ngoài, bạn sẽ xác định điểm đặt token và hợp đồng theme như thế nào?
Bạn sẽ so sánh display: block, inline, inline-block, flow-root và contents khi lựa chọn cấu trúc HTML cho một recipe cần vừa dễ bố trí vừa giữ ý nghĩa ngữ nghĩa như thế nào?
Khi một phần tử đặt width: 100% cộng padding và border làm tràn container trên màn hình hẹp, bạn sẽ xây ca tái hiện và xác nhận nguyên nhân bằng box-sizing như thế nào?
Một bố cục danh sách thẻ sản phẩm dùng Flexbox, số lượng thẻ biến động và các thẻ cần xuống hàng; bạn sẽ thiết kế flex-wrap, gap và giới hạn kích thước ra sao?
Khi một item Flexbox chứa tiêu đề dài và đẩy toàn bộ layout vượt màn hình, bạn sẽ phân tích min-width: auto, min-width: 0 và cơ chế shrink như thế nào?
Bạn sẽ phân biệt flex-basis với width khi tạo thanh bên cố định và vùng nội dung linh hoạt, và lựa chọn thuộc tính nào để giữ bố cục ổn định ở nhiều chiều rộng?
Một hàng nút có nhãn dịch sang tiếng Đức dài gấp đôi, bạn sẽ đánh giá tác động của justify-content, align-items và flex-wrap để tránh bị che hoặc cắt chữ như thế nào?
Khi một container Flexbox có nhiều hàng và align-content không tạo hiệu ứng như mong đợi, bạn sẽ giải thích điều kiện kích thước dư và sự khác biệt với align-items ra sao?
Một layout dashboard dùng CSS Grid với vùng header, sidebar, main và footer, bạn sẽ thiết kế grid-template-areas để dễ đọc và đổi bố cục ở breakpoint hẹp như thế nào?
Bạn sẽ giải thích sự khác nhau giữa repeat(auto-fit, minmax(...)) và repeat(auto-fill, minmax(...)) khi tạo lưới card tự co giãn mà không viết nhiều media query như thế nào?
Một grid dùng cột 1fr nhưng nội dung dài làm vùng chính tràn khỏi viewport, bạn sẽ kiểm tra minmax(0, 1fr), min-content và giới hạn phần tử con như thế nào?
Khi cần các nhãn trong nhiều hàng form thẳng cột dù mỗi hàng có markup riêng, bạn sẽ cân nhắc CSS subgrid và phương án tương thích khi không có hỗ trợ như thế nào?
Một bố cục masonry được đề xuất cho gallery có ảnh tỷ lệ khác nhau, bạn sẽ xác định giới hạn của CSS Grid/Flexbox và kiểm chứng thứ tự đọc bằng bàn phím như thế nào?
Bạn sẽ lựa chọn gap thay cho margin giữa các item trong Grid hoặc Flexbox khi xây recipe danh sách responsive, đồng thời xử lý khoảng cách ở mép ngoài ra sao?
Một thiết kế cần card có tỷ lệ 16:9 nhưng ảnh có kích thước gốc khác nhau, bạn sẽ phối hợp aspect-ratio, object-fit và giới hạn chiều cao như thế nào?
Khi một ảnh hero dùng object-position để giữ khuôn mặt ở vùng thấy được, bạn sẽ xây các phiên bản desktop/mobile và kiểm tra trường hợp crop khó nhất ra sao?
Một trang có sticky sidebar nhưng thuộc tính position: sticky không hoạt động do ancestor, bạn sẽ rà overflow, chiều cao container và điều kiện bám dính như thế nào?
Bạn sẽ phân biệt position: fixed, sticky, absolute và relative khi tạo thanh điều hướng, badge trên card và nút nổi, nhất là khi trang được cuộn?
Một modal CSS thuần có overlay và panel nhưng bị che bởi header dù z-index rất lớn, bạn sẽ phân tích stacking context, transform và giới hạn của z-index như thế nào?
Khi dùng container queries thay cho viewport media queries để bố trí card nhúng trong nhiều vùng, bạn sẽ xác định query container và ngưỡng chuyển layout như thế nào?
Một thành phần được đặt trong sidebar rộng 320 px hoặc main rộng 900 px, nhưng viewport không đổi, bạn sẽ chứng minh ưu điểm của @container bằng một recipe có hai bản xem trước ra sao?
Bạn sẽ dùng CSS logical properties như margin-inline, padding-block và inset-inline để cùng một mẫu hỗ trợ ngôn ngữ viết trái sang phải và phải sang trái như thế nào?
Khi bố cục có phần tử dùng 100vw làm xuất hiện thanh cuộn ngang do scrollbar, bạn sẽ kiểm tra giới hạn viewport và các đơn vị chiều rộng thay thế ra sao?
Một trang cao toàn màn hình trên điện thoại bị thanh địa chỉ trình duyệt làm nội dung nhảy vị trí, bạn sẽ so sánh vh với svh, lvh và dvh trong việc chọn chiều cao thích hợp như thế nào?
Bạn sẽ thiết kế layout hai cột đổi thành một cột khi chiều rộng nhỏ, đồng thời giải thích tiêu chí chọn breakpoint theo nội dung thay vì theo nhãn thiết bị ra sao?
Khi ảnh và văn bản đổi thứ tự hiển thị bằng thuộc tính order của Flexbox, bạn sẽ xác minh sự khác biệt giữa thứ tự trực quan và thứ tự đọc/bàn phím như thế nào?
Một giao diện có thanh menu và logo căn giữa tuyệt đối, nhưng số mục menu hai bên không đều làm logo lệch, bạn sẽ lựa chọn phương pháp căn giữa ổn định như thế nào?
Bạn sẽ xây một recipe bố cục holy grail bằng Grid nhưng vẫn giữ HTML semantic, và kiểm thử hành vi của header, main, nav, aside và footer trên màn hình hẹp ra sao?
Một trang có footer cần nằm cuối viewport khi nội dung ngắn mà không đè lên nội dung dài, bạn sẽ phân tích giải pháp layout bằng min-height và Flexbox như thế nào?
Khi một sidebar có chiều rộng cố định làm vùng nội dung không đủ chỗ cho bảng dữ liệu, bạn sẽ đưa ra phương án overflow và chuyển bố cục theo không gian còn lại ra sao?
Một bảng giá cần giữ ba cột trên màn hình lớn và chuyển thành card trên điện thoại, bạn sẽ đánh giá tác động lên semantic table và khả năng đọc bằng công nghệ hỗ trợ như thế nào?
Bạn sẽ thiết kế navbar responsive không dùng JavaScript bằng HTML semantic và CSS, đồng thời chỉ ra giới hạn tương tác khi muốn menu đóng bằng Escape hoặc click ra ngoài như thế nào?
Khi dùng phần tử details và summary để làm accordion CSS thuần, bạn sẽ kiểm tra khả năng mở bằng Enter/Space, trạng thái focus và cấu trúc heading ra sao?
Một accordion có biểu tượng mũi tên xoay khi mở, bạn sẽ tạo hiệu ứng bằng CSS mà vẫn bảo toàn dấu hiệu trạng thái khi người dùng chọn giảm chuyển động như thế nào?
Bạn sẽ so sánh cách tạo dropdown bằng :hover, :focus-within và phần tử HTML tương tác gốc để người dùng chuột, bàn phím và màn hình cảm ứng đều tiếp cận được như thế nào?
Một nút điều hướng có icon trước text, khi văn bản thay đổi độ dài thì icon bị co méo, bạn sẽ lựa chọn Flexbox và các thuộc tính kích thước tối thiểu như thế nào?
Khi thiết kế badge thông báo nằm ở góc avatar, bạn sẽ kiểm tra vị trí tuyệt đối, mức chồng lấn và hành vi khi trình duyệt phóng to chữ lên 200% ra sao?
Một recipe tạo card có ảnh, tiêu đề, mô tả và nút hành động, nhưng mô tả mỗi card dài khác nhau, bạn sẽ duy trì hàng nút thẳng đều mà không đặt chiều cao cứng như thế nào?
Bạn sẽ xây tooltip bằng HTML/CSS thuần để hiển thị cả khi hover lẫn focus, đồng thời đánh giá điều gì không thể bảo đảm về nội dung, Escape và tương tác chạm như thế nào?
Một form login dùng floating label dựa trên :placeholder-shown, nhưng nhãn che dữ liệu autofill hoặc trường đã có giá trị, bạn sẽ kiểm tra các trạng thái nhập liệu và accessibility như thế nào?
Bạn sẽ thiết kế nhóm radio tùy chỉnh nhưng giữ input native có thể nhận focus, chọn bằng bàn phím và được screen reader công bố đúng trạng thái như thế nào?
Khi thay checkbox native bằng hình biểu tượng CSS, bạn sẽ kiểm tra :checked, :focus-visible, forced-colors và vùng nhấn để không đánh mất khả năng thao tác như thế nào?
Một nút đang disabled dùng opacity quá thấp khiến nhãn không còn đọc được, bạn sẽ phân tích sự khác nhau giữa trạng thái disabled, aria-disabled và tương phản màu như thế nào?
Bạn sẽ tạo một thanh tiến độ chỉ bằng HTML semantic và CSS, đồng thời phân biệt tiến độ có giá trị đo được với hiệu ứng loading không xác định như thế nào?
Một spinner CSS quay liên tục khiến một số người dùng khó chịu, bạn sẽ xử lý prefers-reduced-motion và khả năng truyền đạt trạng thái tải khi animation bị tắt như thế nào?
Khi tạo skeleton loading bằng gradient chuyển động, bạn sẽ kiểm tra xem mẫu có bị hiểu nhầm là nội dung thực và có đường thay thế cho người dùng giảm chuyển động ra sao?
Bạn sẽ thiết kế tabs bằng HTML/CSS thuần và đánh giá giới hạn về quản lý focus, điều hướng mũi tên và trạng thái ARIA khi so với widget tabs đầy đủ như thế nào?
Một gallery dùng scroll-snap để chuyển giữa các ảnh, nhưng nội dung bị cắt ở viewport nhỏ và thao tác bàn phím khó định vị, bạn sẽ xác minh các trạng thái cuộn ra sao?
Khi thiết kế carousel không JavaScript, bạn sẽ đánh giá những khả năng không tự đáp ứng được về tự động phát, dừng phát, nút điều hướng và thông báo slide như thế nào?
Một hộp thoại dùng phần tử dialog gốc với phần CSS hiển thị đẹp, bạn sẽ làm rõ phần nào thuộc HTML interaction API và phần nào không thể chỉ dùng CSS để xử lý như thế nào?
Bạn sẽ thiết kế nút dạng pill có icon và nhãn dịch dài, đồng thời kiểm tra vùng click tối thiểu, trạng thái hover, active và focus-visible trên cả thiết bị chạm ra sao?
Một component có nhiều biến thể kích thước small, medium và large, bạn sẽ tổ chức class modifier và CSS custom properties để mã ví dụ không nhân bản quy tắc như thế nào?
Khi tạo notification toast bằng CSS, bạn sẽ xác định các giới hạn của CSS thuần về thời gian tồn tại, live region và quản lý focus để tránh quảng bá mẫu không thể truy cập như thế nào?
Một trường tìm kiếm có nút xóa nội dung đặt chồng bên phải, bạn sẽ kiểm tra vùng gõ văn bản, padding, độ lớn nút và thứ tự tab như thế nào?
Bạn sẽ tạo menu danh sách có separator, icon và trạng thái selected bằng HTML/CSS, đồng thời phân biệt nó với vai trò menu ARIA đòi hỏi hành vi bàn phím riêng như thế nào?
Một recipe làm switch dạng trượt từ checkbox, bạn sẽ giữ accessible name, trạng thái checked và focus outline khi phần track được vẽ hoàn toàn bằng pseudo-element như thế nào?
Khi dùng pseudo-element ::before và ::after cho icon trang trí, bạn sẽ phân biệt icon có ý nghĩa cần text thay thế với hình chỉ mang tính thẩm mỹ như thế nào?
Một component có placeholder và error text dưới input, nhưng message dài đẩy layout nhảy mạnh, bạn sẽ bố trí vùng thông báo mà vẫn giữ ngữ nghĩa và liên kết mô tả như thế nào?
Bạn sẽ thiết kế hệ kiểu chữ với font hệ thống và web font để giữ hierarchy cho heading, paragraph và caption, đồng thời hạn chế sai khác kích thước giữa hệ điều hành như thế nào?
Khi chọn rem, em, px và ch cho font-size, line-height và chiều rộng đoạn văn, bạn sẽ giải thích tác động của việc người dùng đổi cỡ chữ mặc định như thế nào?
Một trang recipe dùng clamp() để tạo fluid typography, bạn sẽ đặt giới hạn nhỏ/lớn và kiểm tra ở mức zoom 200% hoặc viewport rất hẹp để tránh chữ tràn ra sao?
Bạn sẽ xác định chiều dài dòng tối ưu cho bài viết, dùng max-inline-size và đơn vị ch, rồi kiểm thử sự khác biệt giữa font chữ thật và số ký tự giả định như thế nào?
Khi một tiêu đề dài phải xuống nhiều dòng, bạn sẽ so sánh text-wrap: balance với giải pháp chèn line break thủ công và kiểm tra bản dịch tiếng khác như thế nào?
Một UI có font web tải chậm làm layout thay đổi sau khi hiển thị, bạn sẽ đánh giá font-display, fallback metrics và mức độ dịch chuyển bố cục như thế nào?
Bạn sẽ giải thích vai trò của font-weight, font-variation-settings và variable fonts khi tạo nhiều biến thể typography từ một file font mà vẫn có fallback ra sao?
Một tiêu đề dùng gradient text với background-clip, nhưng ở chế độ forced colors chữ không còn rõ, bạn sẽ kiểm tra khả năng hiển thị và màu dự phòng như thế nào?
Khi một nút viết toàn chữ hoa bằng text-transform nhưng screen reader vẫn đọc nội dung gốc, bạn sẽ phân biệt kiểu hiển thị với nội dung văn bản có ý nghĩa như thế nào?
Một màn hình hiển thị giá tiền và mã đơn hàng, bạn sẽ chọn font-feature-settings hoặc font-variant-numeric để các chữ số thẳng hàng mà vẫn duy trì font fallback như thế nào?
Bạn sẽ xử lý tiếng Việt có dấu và các ký tự tổ hợp trong tiêu đề cỡ lớn để tránh mất dấu do line-height, overflow hoặc giới hạn height không phù hợp như thế nào?
Một thiết kế dùng text-overflow: ellipsis để cắt tên sản phẩm, bạn sẽ bảo đảm người dùng vẫn xem được tên đầy đủ và tránh cắt mất thông tin quan trọng như thế nào?
Bạn sẽ cân nhắc hyphens, overflow-wrap, word-break và white-space khi làm recipe thẻ chứa URL hoặc từ dài, đặc biệt với nhiều ngôn ngữ như thế nào?
Khi cần tạo chữ nổi trên ảnh nền, bạn sẽ chọn overlay, text-shadow hoặc nền mờ để bảo đảm tương phản ở cả vùng ảnh sáng và vùng ảnh tối như thế nào?
Một mẫu nền có nhiều lớp linear-gradient và radial-gradient, bạn sẽ kiểm tra thứ tự chồng lớp, ảnh hưởng của opacity và cách đổi theme bằng token ra sao?
Bạn sẽ phân biệt background-size: cover và contain khi thiết kế hero, banner và thumbnail có tỷ lệ khác nhau, đồng thời xác định tình huống ảnh bị cắt như thế nào?
Một card sử dụng glassmorphism với backdrop-filter nhưng nội dung phía sau rất sáng hoặc môi trường không hỗ trợ thuộc tính này, bạn sẽ thiết kế fallback về tương phản ra sao?
Khi tạo họa tiết nền chỉ bằng repeating-linear-gradient, bạn sẽ kiểm tra hiện tượng răng cưa, mật độ pixel và ảnh hưởng tới khả năng đọc nội dung đè lên như thế nào?
Một recipe sử dụng CSS mask để bo viền hình đặc biệt, nhưng trình duyệt khác nhau hiển thị sai vùng trong suốt, bạn sẽ xây bản kiểm chứng và phương án thay thế ra sao?
Bạn sẽ dùng clip-path để tạo hình cắt góc của một panel, đồng thời đánh giá liệu vùng tương tác và focus outline có bị ảnh hưởng bởi hình dạng hiển thị như thế nào?
Một nút có border gradient và bo góc, bạn sẽ so sánh các cách tạo border bằng background nhiều lớp, pseudo-element hoặc border-image theo tiêu chí dễ tùy chỉnh như thế nào?
Khi một card có nhiều box-shadow xếp chồng làm giao diện nặng và khó nhìn trên nền tối, bạn sẽ tổ chức token elevation và điều chỉnh theo màu nền ra sao?
Một thiết kế sử dụng mix-blend-mode để tạo hiệu ứng chữ trên ảnh, nhưng kết quả thay đổi khi có ancestor tạo stacking context, bạn sẽ phân tích cơ chế pha màu và phương án dự phòng như thế nào?
Bạn sẽ xây trạng thái hover có chuyển màu và đổ bóng cho button bằng transition, đồng thời tránh làm các thuộc tính không liên quan bị chuyển động ngoài ý muốn như thế nào?
Khi một card phóng to bằng transform: scale lúc hover và che phần tử bên cạnh, bạn sẽ kiểm tra stacking context, khoảng cách, overflow và vùng focus ra sao?
Một menu mở bằng transition của opacity và transform nhưng vẫn có thể nhận focus lúc đang ẩn, bạn sẽ xác định khác biệt giữa hiển thị, hit testing và khả năng truy cập bàn phím như thế nào?
Bạn sẽ so sánh animation bằng transform và opacity với animation thay đổi width, top hoặc left, đồng thời xác minh tác động tới layout, paint và composite trong DevTools như thế nào?
Một animation kiểu typewriter dùng steps() khiến văn bản tiếng Việt bị cắt ở vị trí dấu hoặc ký tự không đều, bạn sẽ đánh giá giới hạn cách dựng hiệu ứng bằng CSS như thế nào?
Khi tạo hiệu ứng bập bênh của biểu tượng bằng @keyframes, bạn sẽ xác định trạng thái đầu/cuối, transform-origin và cách hiệu ứng kết thúc mà không gây nhảy hình như thế nào?
Một giao diện dùng animation-delay để tạo hiệu ứng xuất hiện lần lượt, nhưng một phần nội dung bị trì hoãn dù người dùng đã bắt đầu thao tác bàn phím, bạn sẽ điều chỉnh ưu tiên hiển thị ra sao?
Bạn sẽ thiết kế chuyển động accordion hoặc disclosure mà chiều cao nội dung thay đổi theo bản dịch, và giải thích giới hạn của việc animate từ height: 0 đến auto như thế nào?
Một hiệu ứng scroll-linked animation không chạy trên một số trình duyệt, bạn sẽ xác định feature detection, tính năng cốt lõi và fallback không dựa vào chuyển động như thế nào?
Khi dùng position: sticky kết hợp animation khi cuộn, bạn sẽ kiểm tra liệu chuyển động có làm che nội dung hoặc gây khó định hướng cho người dùng bàn phím như thế nào?
Một nút microinteraction có transition 200 ms đẹp trên desktop nhưng tạo cảm giác trễ khi nhấn trên thiết bị yếu, bạn sẽ đánh giá thời gian phản hồi và độ trễ cảm nhận ra sao?
Bạn sẽ xây quy tắc @media (prefers-reduced-motion: reduce) cho một recipe có cả transition và keyframes, đồng thời quyết định hiệu ứng nào phải bỏ, rút ngắn hoặc giữ thông tin tĩnh như thế nào?
Một slideshow CSS có ảnh tự chuyển nhưng khi bật giảm chuyển động vẫn tự chạy, bạn sẽ đánh giá yêu cầu dừng chuyển động tự động và cung cấp lựa chọn tĩnh như thế nào?
Bạn sẽ kiểm tra trạng thái animation khi tab trình duyệt chuyển sang nền rồi quay lại, và phân tích liệu thời gian animation có ảnh hưởng tới trạng thái nghiệp vụ quan trọng như thế nào?
Một recipe tạo loading dots bằng keyframes với nhiều phần tử, bạn sẽ tổ chức custom properties để biến đổi nhịp độ và số lượng mà không thêm CSS trùng lặp như thế nào?
Một trang dùng scroll-behavior: smooth cho anchor links, người dùng giảm chuyển động muốn nhảy ngay đến mục tiêu; bạn sẽ thiết kế fallback và kiểm tra focus sau điều hướng như thế nào?
Khi dùng :focus-visible để thay viền focus mặc định, bạn sẽ kiểm tra các con đường di chuyển bằng Tab, Shift+Tab, Enter và click chuột để bảo đảm trạng thái dễ nhận biết như thế nào?
Một bộ component chỉ có trạng thái :hover đẹp mắt, nhưng người dùng bàn phím không thấy phản hồi khi tập trung vào link và button, bạn sẽ bổ sung các trạng thái focus như thế nào?
Bạn sẽ đánh giá độ tương phản màu của text, icon và đường viền trên nhiều nền sáng tối, rồi chọn ngưỡng kiểm tra phù hợp với kích thước chữ và trạng thái điều khiển như thế nào?
Một công thức button dùng background image làm dấu hiệu duy nhất của trạng thái selected, nhưng ở forced-colors hình nền biến mất, bạn sẽ thiết kế dấu hiệu trạng thái dự phòng ra sao?
Khi người dùng đặt chế độ high contrast của hệ điều hành, bạn sẽ kiểm tra các CSS color và border trong form cùng cách forced-colors ảnh hưởng tới background và shadow như thế nào?
Một cửa sổ chat có danh sách tin nhắn rất dài, khi zoom 400% phần header sticky che khuất ô nhập, bạn sẽ thiết kế vùng cuộn và khả năng truy cập bàn phím ra sao?
Bạn sẽ kiểm thử một recipe không dùng chuột từ lúc tải trang đến thao tác cuối bằng Tab, Enter, Space và Escape, đồng thời phân biệt lỗi CSS với thiếu hành vi HTML gốc như thế nào?
Một modal giả bằng div và CSS thuần chỉ có hiệu ứng phủ màn hình nhưng không giữ focus trong hộp thoại, bạn sẽ xác định giới hạn accessibility và lựa chọn cấu trúc semantic phù hợp như thế nào?
Một nút chứa icon SVG chỉ có hình mà không có văn bản hiển thị, bạn sẽ làm rõ cách cung cấp accessible name và trạng thái focus trong một ví dụ HTML/CSS chạy độc lập như thế nào?
Bạn sẽ dùng accent-color để đồng bộ checkbox, radio và progress với màu thương hiệu, đồng thời đánh giá giới hạn trình duyệt và mức tương phản khi người dùng đổi theme như thế nào?
Khi hệ thống sử dụng color-scheme để hỗ trợ form controls ở dark mode, bạn sẽ kiểm tra sự phù hợp giữa màu native control và nền tự thiết kế như thế nào?
Một form nhiều trường dùng CSS :user-invalid hoặc :invalid để tạo trạng thái lỗi, bạn sẽ phân biệt thời điểm hiển thị thông báo và trách nhiệm native constraint validation ra sao?
Bạn sẽ dùng :has() để style card khi checkbox bên trong được chọn, đồng thời xác định fallback và cách giữ input native có thể thao tác khi selector không hỗ trợ như thế nào?
Một trang bán hàng có thẻ giảm giá được đặt bằng pseudo-element nhưng thiếu thông tin trong DOM, bạn sẽ đánh giá rủi ro screen reader không nhận nội dung quan trọng như thế nào?
Khi một recipe dùng text bị ẩn bằng display: none hoặc visibility: hidden, bạn sẽ giải thích khác biệt với nội dung visually hidden dành cho công nghệ hỗ trợ như thế nào?
Bạn sẽ thiết kế bản preview cho cùng một component ở kích thước 320 px, 768 px và chiều rộng container bất kỳ để phát hiện điểm gãy nội dung trước khi phát hành recipe như thế nào?
Một bộ mẫu responsive hoạt động ở các breakpoint cố định nhưng bị tràn tại chiều rộng 375 px và font zoom lớn, bạn sẽ xây ma trận kiểm thử dựa trên nội dung ra sao?
Bạn sẽ so sánh responsive bằng media queries với container queries khi tạo cùng một card có thể nhúng trên dashboard hoặc trang giới thiệu, và đo mức tái sử dụng thế nào?
Một ảnh có độ phân giải cao làm trang demo tải chậm trên mạng di động dù kích thước hiển thị nhỏ, bạn sẽ giải thích cách HTML srcset, sizes và CSS phối hợp để chọn tài nguyên phù hợp như thế nào?
Một recipe dùng icon font ngoài CDN nhưng bản preview offline mất toàn bộ biểu tượng, bạn sẽ thiết kế bản chạy được không phụ thuộc tài nguyên ngoài hoặc có fallback như thế nào?
Bạn sẽ xây demo HTML/CSS mở trực tiếp bằng file tĩnh mà vẫn có thể tương tác bằng bàn phím, đồng thời xác định các recipe nào cần giải thích giới hạn không JavaScript như thế nào?
Khi đưa CSS recipe vào hệ thống thiết kế hiện có, bạn sẽ kiểm tra xung đột global styles, reset và token mà không thay đổi cấu trúc semantic của thành phần như thế nào?
Một nhóm muốn thêm nút sao chép mã từ bản preview, nhưng yêu cầu mỗi recipe chỉ dùng HTML/CSS thuần, bạn sẽ tách phần công cụ trình bày khỏi code recipe cốt lõi như thế nào?
Bạn sẽ xác minh phần HTML và CSS được công bố khớp hoàn toàn với bản preview, tránh trường hợp demo còn dùng script hoặc stylesheet ẩn mà người học không sao chép như thế nào?
Một recipe có ba biến thể màu, kích thước và trạng thái tương tác, bạn sẽ tổ chức trình bày để người học thấy điểm khác trong CSS mà không bị lặp hàng trăm dòng mã ra sao?
Bạn sẽ viết phần giải thích kỹ thuật của một CSS recipe theo thứ tự mục tiêu, nguyên lý bố cục, CSS quyết định và giới hạn truy cập, để người học hiểu thay vì chỉ sao chép như thế nào?
Một component chạy đúng trong Chrome nhưng sai ở Firefox và Safari do hỗ trợ tính năng CSS khác nhau, bạn sẽ xác định cách kiểm tra tương thích và thiết kế graceful degradation thế nào?
Bạn sẽ dùng @supports hoặc @supports selector(...) để cung cấp bản nâng cao cho một recipe mới, đồng thời giữ giao diện nền hoạt động trong trình duyệt thiếu hỗ trợ như thế nào?
Khi CSS sử dụng custom properties với fallback, bạn sẽ xác định trường hợp biến đã định nghĩa nhưng có giá trị không hợp lệ để tránh hiểu nhầm cách var() fallback hoạt động như thế nào?
Một recipe dùng calc(), min(), max() và clamp() để giữ kích thước linh hoạt, bạn sẽ so sánh kết quả ở kích thước container cực nhỏ và cực lớn cùng khả năng zoom ra sao?
Bạn sẽ xác định các đơn vị cqw, cqh và container-relative sizes phù hợp cho typography hoặc spacing của card, đồng thời kiểm tra khi không có query container như thế nào?
Một gallery đa cột cần thứ tự DOM dễ hiểu khi CSS Grid tự đặt các item, bạn sẽ đánh giá grid-auto-flow: dense và tác động của việc đổi thứ tự trực quan lên trải nghiệm bàn phím như thế nào?
Một recipe dùng content-visibility: auto để tối ưu một trang nhiều ví dụ, nhưng khi bấm anchor đến phần chưa render người dùng thấy nhảy bố cục; bạn sẽ đánh giá intrinsic size và đo ảnh hưởng như thế nào?
Một trang CSS recipe có hàng trăm ví dụ animation cùng chạy khi mở trang, khiến CPU cao trên máy yếu; bạn sẽ phân tích chiến lược chỉ chạy khi cần và kiểm tra mức tiêu thụ tài nguyên ra sao?
Khi in một trang chứa nhiều recipe card, sticky header và gradient nền gây khó đọc trên giấy, bạn sẽ xây print stylesheet và kiểm tra nội dung không bị cắt như thế nào?
Một form có dấu bắt buộc được vẽ bằng CSS ::after nhưng khi xuất bản in lại mất ý nghĩa, bạn sẽ quyết định dữ liệu semantic cần nằm trong HTML ở đâu và style ở đâu như thế nào?
Bạn sẽ tổ chức hệ thống kiểm tra ảnh chụp trước/sau chỉnh CSS cho các recipe, đồng thời phân biệt regression thật với sai khác font, DPI và nền tảng như thế nào?
Một bản screenshot của component đẹp nhưng nút không thể nhận focus, bạn sẽ xây quy trình QA kết hợp kiểm tra trực quan, DOM semantic và hành trình chỉ dùng bàn phím như thế nào?
Bạn sẽ xác định các tiêu chí hoàn thành của một recipe gồm bản preview, mã HTML/CSS độc lập, giải thích, biến thể, thử màn hình hẹp và thử giảm chuyển động để người khác kiểm tra như thế nào?
