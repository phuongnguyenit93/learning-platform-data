Một trang công ty mới có đủ logo và nội dung nhưng thiếu doctype, khiến chế độ hiển thị khác nhau giữa các trình duyệt; bạn sẽ xây khung HTML tối thiểu và kiểm tra chế độ render như thế nào?
Một website đa ngôn ngữ viết tiếng Việt nhưng thẻ html chưa đặt lang, khiến công cụ đọc màn hình phát âm sai; bạn sẽ xác định ngôn ngữ trang và đánh dấu đoạn ngoại ngữ ra sao?
Một trang được gửi từ server có tiêu đề tiếng Việt nhưng không khai báo mã hóa sớm trong head, dẫn tới ký tự hiển thị lỗi; bạn sẽ tổ chức charset và kiểm chứng response như thế nào?
Một giao diện chạy tốt trên desktop nhưng trên điện thoại bị thu nhỏ toàn bộ trang, dù CSS responsive đã có; bạn sẽ rà thẻ viewport và hành vi zoom của người dùng ra sao?
Một bộ HTML recipes có nhiều trang con cùng title mặc định, khiến tab trình duyệt và kết quả tìm kiếm khó phân biệt; bạn sẽ thiết kế title và mô tả trang theo ngữ cảnh như thế nào?
Một trang landing page dùng nhiều thẻ h1 cho từng card để phóng chữ, làm cấu trúc nội dung khó hiểu khi đọc bằng danh sách heading; bạn sẽ thiết kế thứ bậc tiêu đề thế nào?
Một mẫu bài viết dài dùng div cho mọi vùng rồi phụ thuộc class để tạo ý nghĩa, khiến người dùng screen reader khó điều hướng; bạn sẽ chọn các landmark và phần tử ngữ nghĩa ra sao?
Một trang tài liệu có header chung, menu bên, nội dung chính và footer, nhưng nhiều phần tử main được lồng lẫn nhau; bạn sẽ xác định vai trò và cấu trúc landmark hợp lý như thế nào?
Một nội dung tin tức có thể đứng riêng khi được nhúng sang trang tổng hợp, trong khi khối chú thích chỉ phục vụ bố cục hiện tại; bạn sẽ phân biệt article và section như thế nào?
Một sidebar chứa bài viết liên quan và một khối quảng cáo, nhưng team dùng aside cho mọi cột CSS bất kể quan hệ nội dung; bạn sẽ quyết định ngữ nghĩa của aside theo bối cảnh ra sao?
Một thư viện mẫu có thanh điều hướng chính và điều hướng ở chân trang, nhưng cả hai cùng được công cụ hỗ trợ đọc là navigation không phân biệt; bạn sẽ đặt accessible name ra sao?
Một website cần liên kết bỏ qua menu để tới nội dung chính cho người dùng chỉ dùng bàn phím, nhưng anchor hiện không tìm được đích; bạn sẽ xây skip link và kiểm tra hành vi thế nào?
Một trang dùng thẻ br liên tiếp để tạo khoảng cách giữa các section, khiến khi tắt CSS nội dung bị rời rạc; bạn sẽ thiết kế các khối ngữ nghĩa và khoảng cách như thế nào?
Một đoạn cảnh báo nghiệp vụ đang dùng thẻ strong chỉ để làm chữ đậm, còn nội dung trang trí dùng em vô tội vạ; bạn sẽ phân biệt ngữ nghĩa nhấn mạnh với trình bày như thế nào?
Một danh sách các bước thao tác cần người học thực hiện theo thứ tự, nhưng template dùng nhiều đoạn p và số tự gõ; bạn sẽ chọn cấu trúc danh sách để giữ thứ tự đọc ra sao?
Một card sản phẩm có ảnh, tiêu đề và giá nhưng toàn bộ card được lồng trong button chứa thêm link mua, làm HTML tương tác không hợp lệ; bạn sẽ thiết kế ranh giới click thế nào?
Một logo dẫn về trang chủ được tạo bằng div có onclick nên không mở được ở tab mới bằng bàn phím; bạn sẽ chuyển sang thành phần HTML phù hợp và kiểm tra thế nào?
Một nút lưu thay đổi được xây từ anchor href="#" vì dễ style, khiến kích hoạt bằng Space không nhất quán với button; bạn sẽ quyết định khi nào dùng liên kết và khi nào dùng nút ra sao?
Một breadcrumb cho trang tài liệu được nối bằng dấu gạch chéo trong chuỗi văn bản, khiến trình đọc màn hình không nhận biết danh sách điều hướng; bạn sẽ thiết kế markup như thế nào?
Một thanh phân trang sử dụng liên kết Next và Previous nhưng trang hiện tại không được thông báo rõ cho công nghệ hỗ trợ; bạn sẽ cấu trúc nav và aria-current ra sao?
Một menu tài khoản bị triển khai bằng select chỉ để điều hướng sang trang khác, khiến thao tác keyboard và submit khác kỳ vọng; bạn sẽ đánh giá mẫu navigation có ý nghĩa như thế nào?
Một danh mục tài liệu có các mục cha chỉ mở nhóm con, nhưng team gắn href vào chúng dù không có đích điều hướng; bạn sẽ phối hợp button và list như thế nào?
Một menu mobile chỉ hiện bằng JavaScript và khi script bị chặn người dùng không thể tới trang quan trọng; bạn sẽ thiết kế progressive enhancement cho điều hướng ra sao?
Một trang hướng dẫn tạo menu xổ xuống thuần HTML bằng details và summary, nhưng bản thiết kế lại cần chọn mục bằng bàn phím; bạn sẽ kiểm tra giới hạn và hành vi mặc định thế nào?
Một bảng mục lục dùng anchor với fragment ID nhưng ID bị lặp qua nhiều phần trên trang, khiến cuộn tới sai mục; bạn sẽ xác định quy tắc định danh và kiểm thử liên kết nội bộ ra sao?
Một trang có header sticky che tiêu đề khi người dùng mở liên kết tới section, khiến nội dung đích không nhìn thấy; bạn sẽ phối hợp HTML anchor và CSS thế nào?
Một liên kết mở trang ngoài bằng target="_blank" nhưng thiếu thông báo trong ngữ cảnh và kiểm soát bảo mật, khiến người dùng khó dự đoán; bạn sẽ thiết kế hành vi và nhãn link ra sao?
Một trang có nhiều liên kết chỉ ghi 'Xem thêm' nên khi screen reader liệt kê links không phân biệt được đích; bạn sẽ đặt accessible link text có ngữ cảnh như thế nào?
Một danh mục bài học có nhiều link lồng vào vùng chỉ cần một hành động, nhưng mã tạo ra các anchor lồng nhau; bạn sẽ thay cấu trúc để hợp lệ và dễ dùng ra sao?
Một trang điều hướng dựa trên icon SVG không có chữ, khiến screen reader chỉ đọc 'link' mà không nêu chức năng; bạn sẽ thiết kế tên truy cập cho liên kết như thế nào?
Một bộ recipes tạo trang tìm kiếm bằng form với method GET, nhưng người dùng nhập xong không thể chia sẻ URL kết quả; bạn sẽ thiết kế name, action và query string ra sao?
Một mẫu gửi thông tin liên hệ dùng form method POST nhưng nhóm nhầm rằng nó tự bảo đảm xác thực và chống CSRF; bạn sẽ phân biệt khả năng HTML với trách nhiệm backend ra sao?
Một biểu mẫu đăng ký có ô email chỉ đứng cạnh đoạn chữ 'Email' mà không liên kết label, khiến click chữ không focus ô; bạn sẽ thiết kế label và id ra sao?
Một form có hai input cùng id vì clone template cho nhiều người tham gia, khiến label chọn sai ô; bạn sẽ kiểm tra tính duy nhất và ánh xạ nhãn như thế nào?
Một biểu mẫu tìm kiếm có nút chỉ hiện biểu tượng kính lúp, nhưng nút không có accessible name và người dùng screen reader không nhận ra; bạn sẽ bổ sung nhãn thế nào?
Một trường điện thoại bị gán type=number để hiện bàn phím số, khiến mất số 0 đầu và cho phép thao tác tăng giảm; bạn sẽ chọn type và inputmode ra sao?
Một trường mã bưu chính có độ dài cố định, nhưng biểu mẫu dùng type=number và cắt số không đầu khi gửi; bạn sẽ chọn kiểu nhập và ràng buộc dữ liệu như thế nào?
Một trường email dùng input type=email và required, nhưng nhóm nghĩ trình duyệt kiểm tra được địa chỉ thực sự tồn tại; bạn sẽ giải thích phạm vi constraint validation ra sao?
Một form đặt mua vé muốn chặn số lượng âm và giới hạn tối đa, nhưng chỉ áp dụng quy tắc ở JavaScript mà bỏ qua attributes HTML; bạn sẽ sử dụng min, max và step như thế nào?
Một trường mật khẩu muốn gợi ý độ dài tối thiểu và hiển thị lỗi rõ khi không đạt, nhưng UI chỉ đổi border đỏ; bạn sẽ kết hợp minlength và phần mô tả lỗi ra sao?
Một ô nhập mã hội viên cần khớp mẫu định dạng nhưng lỗi pattern hiện không giải thích vì sao nhập bị từ chối; bạn sẽ thiết kế pattern, title và trợ giúp như thế nào?
Một nhóm radio chọn phương thức vận chuyển có nhãn riêng nhưng thiếu tên nhóm và khó hiểu khi tab bằng bàn phím; bạn sẽ dùng fieldset và legend thế nào?
Một biểu mẫu khảo sát có nhiều checkbox độc lập, nhưng developer đặt cùng name và tưởng chỉ có một giá trị được gửi; bạn sẽ giải thích serialization và cách xử lý nhóm chọn ra sao?
Một form yêu cầu chọn đúng một tùy chọn từ danh sách dài, nhưng team dùng nhiều checkbox rồi viết JavaScript để tự bỏ chọn các ô khác; bạn sẽ thiết kế control có ngữ nghĩa phù hợp ra sao?
Một trường select có lựa chọn placeholder 'Vui lòng chọn' nhưng giá trị rỗng vẫn được chấp nhận khi submit, dù người dùng chưa quyết định; bạn sẽ kiểm tra required và option ra sao?
Một danh sách select gồm hàng trăm nghề nghiệp cần nhóm theo lĩnh vực, nhưng đội ngũ muốn dùng tiêu đề chỉ để trang trí ở giữa option; bạn sẽ tổ chức optgroup có nhãn như thế nào?
Một textarea lưu ghi chú nhiều dòng nhưng team dùng input type=text và thay xuống dòng bằng ký tự lạ; bạn sẽ chọn control và kiểm tra dữ liệu gửi như thế nào?
Một form đăng ký hiển thị giá trị gợi ý bằng placeholder thay vì label, khiến thông tin hướng dẫn biến mất khi người dùng gõ; bạn sẽ tổ chức nhãn và mô tả hỗ trợ ra sao?
Một biểu mẫu nhiều bước có thông báo lỗi cuối trang nhưng người dùng bàn phím không biết trường nào sai; bạn sẽ liên kết error text với control qua các thuộc tính phù hợp thế nào?
Một form đánh dấu trường bắt buộc bằng dấu sao màu đỏ nhưng không có thông tin bằng chữ hay thuộc tính required, khiến người dùng không hiểu yêu cầu; bạn sẽ thiết kế lại ra sao?
Một input đang bị disabled để khóa sau khi tính toán, nhưng backend không nhận giá trị đó khi submit và đơn hàng thiếu dữ liệu; bạn sẽ so sánh disabled với readonly như thế nào?
Một biểu mẫu có trường giá được tính từ dữ liệu khác và muốn hiển thị nhưng không cho sửa, trong khi giá trị vẫn được gửi; bạn sẽ chọn thuộc tính HTML và kiểm tra hành vi như thế nào?
Một form có nút Lưu và nút Hủy, nhưng cả hai là button không ghi type nên người dùng bấm Hủy lại submit; bạn sẽ đặt type cho từng nút ra sao?
Một form đặt hàng cần gửi lên endpoint khác khi người dùng chọn Lưu nháp, nhưng cả hai nút đều thuộc cùng form; bạn sẽ áp dụng các thuộc tính override của submit button thế nào?
Một biểu mẫu thanh toán có nhiều phần, nhưng khi nhấn Enter ở một input thì hành vi gửi mặc định không đúng ý định; bạn sẽ xác định submit button mặc định và luồng phím ra sao?
Một form đang được xử lý bằng JavaScript và vô tình chặn submit native, khiến khi script lỗi toàn bộ dữ liệu không thể gửi; bạn sẽ thiết kế action/method dự phòng thế nào?
Một component có input đứng ngoài thẻ form vì bố cục Grid, nhưng vẫn phải được submit cùng form tương ứng; bạn sẽ sử dụng thuộc tính form để liên kết thế nào?
Một form tải ảnh hồ sơ nhận file qua input type=file nhưng server thấy tên file thay vì nội dung, vì form dùng sai encoding; bạn sẽ thiết kế enctype và phương thức gửi ra sao?
Một control chọn nhiều file cần hỗ trợ tải một lượt nhiều ảnh, nhưng handler chỉ đọc một file rồi bỏ qua các file còn lại; bạn sẽ thiết kế multiple và kiểm tra dữ liệu như thế nào?
Một form có trường chọn ngày nhưng sản phẩm dùng nhiều múi giờ; team cho rằng giá trị date luôn là timestamp UTC của một instant; bạn sẽ phân biệt ngày lịch với thời điểm ra sao?
Một form có trường ngày giờ địa phương nhưng server cần mốc thời gian thống nhất cho lịch họp; bạn sẽ bổ sung ngữ cảnh timezone và xác minh dữ liệu nhập như thế nào?
Một trang đăng ký muốn tận dụng autofill cho tên, email và địa chỉ, nhưng đặt name ngẫu nhiên và autocomplete=off mọi nơi; bạn sẽ thiết kế autocomplete tokens ra sao?
Một input gợi ý giá trị bằng datalist nhưng sản phẩm cần buộc người dùng chọn đúng một mã trong danh sách; bạn sẽ kiểm tra giới hạn datalist và xác thực server ra sao?
Một form hiển thị mức hoàn thành tác vụ và điểm đánh giá cùng dạng thanh ngang, nhưng dùng progress cho cả hai dù bản chất khác; bạn sẽ chọn progress hay meter như thế nào?
Một trình tính giá dùng output gắn với hai input nhưng hiện chỉ dùng span nên không thể hiện liên kết điều khiển; bạn sẽ cấu trúc output và cập nhật giá trị như thế nào?
Một bộ lọc sản phẩm có nhiều control nhưng nhóm muốn tránh submit khi người dùng chỉ bấm 'Xóa lọc'; bạn sẽ chọn button type và chính sách reset ra sao?
Một trang cần hiển thị lỗi chung của form sau khi gửi nhưng tránh chiếm focus bất ngờ, khiến người dùng bàn phím bỏ lỡ trạng thái; bạn sẽ thiết kế cơ chế thông báo và focus ra sao?
Một form có các trường ẩn chứa ID phiên và tổng tiền, khiến nhóm tin chúng không thể bị người dùng sửa vì không thấy trên trang; bạn sẽ giải thích ranh giới bảo mật của hidden input ra sao?
Một mẫu form gồm nhiều lần lặp địa chỉ nhận hàng và mỗi trường có id tạo từ template cố định, khiến nhãn lẫn nhau; bạn sẽ thiết kế ID ổn định và test từng bản sao thế nào?
Một form dùng input type=search và muốn nút Enter gửi truy vấn khi tắt JavaScript, nhưng cấu trúc form thiếu action và button; bạn sẽ kiểm tra đường xử lý thuần HTML ra sao?
Một bảng doanh thu có hàng và cột rõ ràng nhưng được dựng bằng div để dễ responsive, khiến screen reader không thể hiểu quan hệ ô; bạn sẽ lựa chọn table và tiêu đề như thế nào?
Một bảng báo cáo có tiêu đề 'Doanh số theo tháng' ở ngoài bảng nhưng công cụ hỗ trợ không tự gắn đó là tên bảng; bạn sẽ dùng caption như thế nào?
Một bảng có phần tên cột, dữ liệu và tổng cuối, nhưng nhóm dùng nhiều bảng riêng để dễ style khiến không thể đọc theo một cấu trúc; bạn sẽ tổ chức thead, tbody, tfoot ra sao?
Một bảng có cột đầu tiên là tên nhân viên, nhưng các ô được đánh dấu td như dữ liệu thường, khiến thiếu header hàng; bạn sẽ xác định th và scope=row như thế nào?
Một bảng có hàng header tên quý nằm trên nhóm cột tháng, nhưng screen reader không hiểu quan hệ nhiều cấp; bạn sẽ dùng scope=colgroup hoặc headers/id ra sao?
Một bảng có một ô header điều khiển cả nhóm hàng dưới dạng rowspan, nhưng nhiều cell không xác định được header liên quan; bạn sẽ kiểm tra id và headers ra sao?
Một bảng dữ liệu có ô gộp colspan và rowspan phức tạp, khiến công cụ đọc màn hình thông báo nhầm tiêu đề; bạn sẽ thiết kế lại quan hệ header và kiểm tra thế nào?
Một bảng được sắp xếp theo cột giá bằng JavaScript, nhưng người dùng screen reader không biết trạng thái sắp xếp hiện tại; bạn sẽ đặt aria-sort ở đâu như thế nào?
Một bảng có nút sort nằm trong th, nhưng cả ô th được dùng làm click target không focus được bằng bàn phím; bạn sẽ tổ chức control thao tác ra sao?
Một bảng có hàng nghìn dữ liệu nên team ẩn hàng bằng CSS nhưng vẫn muốn hỗ trợ phân trang khi script không chạy; bạn sẽ thiết kế điều hướng trang và fallback như thế nào?
Một bảng số liệu có nhiều cột khiến viewport di động phải cuộn ngang, nhưng phần đầu bảng bị cắt mà người dùng không biết có thể cuộn; bạn sẽ xây wrapper và kiểm tra ra sao?
Một bảng có cột số liệu được căn phải để dễ so nhưng nội dung nguồn lại chứa ký hiệu đơn vị không nhất quán; bạn sẽ xác định markup giá trị và nhãn đơn vị thế nào?
Một bảng trống khi API không trả dữ liệu nhưng vẫn hiển thị header mà không giải thích vì sao, khiến người dùng không biết trạng thái; bạn sẽ thiết kế empty state ngữ nghĩa ra sao?
Một giao diện muốn giấu dữ liệu chi tiết cho từng hàng bằng accordion nhưng gắn phần tử details bên trong vị trí HTML không hợp lệ của table; bạn sẽ bố trí chi tiết như thế nào?
Một bảng biểu dùng màu đỏ và xanh để mã hóa trạng thái nhưng không có chữ mô tả, làm thông tin mất khi in trắng đen; bạn sẽ thiết kế nội dung HTML độc lập màu sắc ra sao?
Một template so sánh thông số sản phẩm dùng table dù bố cục nhiều cột đẹp trên desktop; bạn sẽ đánh giá cách giữ mối quan hệ nhãn và giá trị khi chuyển sang mobile ra sao?
Một bảng định dùng role=grid chỉ để có giao diện chuyên nghiệp, nhưng không có tương tác ô theo phím mũi tên như widget grid; bạn sẽ xác định vai trò ARIA phù hợp như thế nào?
Một thẻ img có nội dung mô tả quan trọng nhưng alt lại chỉ ghi 'image1', khiến người dùng screen reader không nhận được thông tin; bạn sẽ viết alt theo mục đích của ảnh ra sao?
Một ảnh hoa văn thuần trang trí đứng cạnh heading và không mang thông tin, nhưng alt dài làm người dùng nghe nội dung lặp; bạn sẽ đánh dấu ảnh trang trí như thế nào?
Một biểu đồ doanh thu được xuất thành ảnh nhưng alt không đủ mô tả xu hướng và số liệu, khiến người đọc không thể phân tích; bạn sẽ bổ sung nội dung thay thế chi tiết ra sao?
Một ảnh sản phẩm nằm trong liên kết tới chi tiết sản phẩm nhưng không có văn bản nào khác, khiến tên link phụ thuộc hoàn toàn vào alt; bạn sẽ lựa chọn alt có ngữ nghĩa thế nào?
Một bộ hình ảnh có caption là lời giải thích nguồn và bối cảnh, nhưng team dùng div và text rời thay vì liên kết trực tiếp; bạn sẽ dùng figure và figcaption ra sao?
Một trang hiển thị ảnh theo tỷ lệ khác nhau trên điện thoại và desktop, nhưng chỉ đặt width CSS rồi ảnh vẫn tải bản rất lớn trên mobile; bạn sẽ sử dụng srcset và sizes thế nào?
Một thiết kế cần cắt khung hình khác giữa mobile và desktop, không chỉ chọn ảnh có độ phân giải khác; bạn sẽ tổ chức picture và source media ra sao?
Một thẻ ảnh chưa tải làm nội dung bên dưới dịch chuyển mạnh do không dự trù chỗ trong layout, khiến chỉ số CLS xấu; bạn sẽ đặt width, height hoặc aspect-ratio thế nào?
Một ảnh hero quan trọng xuất hiện ngay đầu viewport nhưng được gắn loading=lazy nên thời gian nhìn thấy nội dung tăng; bạn sẽ đánh giá chính sách tải ảnh theo vai trò ra sao?
Một trang có 200 thumbnail ngoài viewport và tất cả được tải ngay lập tức, khiến mạng di động chậm; bạn sẽ cân nhắc loading=lazy và cách kiểm tra khi script không chạy thế nào?
Một ảnh dùng SVG làm icon thao tác nhưng thiếu tên truy cập khi không có văn bản bên cạnh, khiến button chỉ đọc 'button'; bạn sẽ bố trí nhãn cho hành động ra sao?
Một video đào tạo tự động phát không có controls, khiến người dùng bàn phím không thể tạm dừng hoặc tua lại; bạn sẽ thiết kế thẻ video và controls như thế nào?
Một video có lời thoại quan trọng nhưng không có phụ đề, khiến người không nghe âm thanh bỏ lỡ nội dung; bạn sẽ tổ chức track, kind=captions và file VTT ra sao?
Một video hướng dẫn thao tác trực quan không được giải thích bằng tiếng nói, dù đã có phụ đề, làm người khiếm thị khó theo dõi; bạn sẽ thiết kế mô tả âm thanh hoặc nội dung tương đương ra sao?
Một trang học có audio bài giảng nhưng control player tự viết chỉ hoạt động với chuột, khiến bàn phím không thể play; bạn sẽ đánh giá việc dùng audio controls native thế nào?
Một podcast có nội dung phỏng vấn dài và người dùng muốn tìm đoạn cụ thể mà không nghe hết; bạn sẽ tổ chức transcript liên kết với audio như thế nào?
Một video tự động phát trên mobile gây khó chịu và bị trình duyệt chặn do có tiếng, nhưng nhóm muốn giữ hành vi tôn trọng người dùng; bạn sẽ xác định autoplay và muted thế nào?
Một trang cung cấp nhiều định dạng nguồn video, nhưng trình duyệt không hỗ trợ codec đầu tiên nên player trống; bạn sẽ tổ chức source type và fallback text thế nào?
Một iframe nhúng bản đồ được triển khai không có title, khiến screen reader không mô tả được nội dung vùng nhúng; bạn sẽ đặt tên cho iframe như thế nào?
Một iframe nhúng công cụ bên thứ ba có quyền thực thi và điều hướng không giới hạn, khiến bảo mật yêu cầu cô lập; bạn sẽ đánh giá sandbox và permissions policy thế nào?
Một trang nhúng nội dung qua iframe và bố trí ở dưới cùng trang dài, nhưng tải iframe ngay khi mở gây tốn tài nguyên; bạn sẽ sử dụng loading và kiểm tra fallback ra sao?
Một trang có liên kết tải file PDF nhưng người dùng tưởng nhấp sẽ mở báo cáo trực tiếp, khiến kỳ vọng không đúng; bạn sẽ thể hiện mục đích và kiểm tra thuộc tính download ra sao?
Một component card có biểu tượng trạng thái được mô tả chỉ bằng emoji, nhưng hệ hỗ trợ đọc phát âm tên emoji không phù hợp với nghiệp vụ; bạn sẽ thiết kế văn bản trạng thái như thế nào?
Một website trình bày công thức toán bằng ảnh không có mô tả, khiến người dùng không hiểu khi tắt ảnh; bạn sẽ xây nội dung văn bản tương đương hoặc markup phù hợp ra sao?
Một trang hỏi đáp dùng details và summary để mở câu trả lời, nhưng summary chỉ ghi 'Mở' ở mọi mục nên khó phân biệt; bạn sẽ thiết kế nhãn và kiểm tra bàn phím ra sao?
Một nhóm dùng details làm menu pop-up phức tạp có nhiều tương tác, rồi cho rằng phần tử này thay thế được mọi hành vi menu ARIA; bạn sẽ đánh giá ranh giới của mẫu native như thế nào?
Một hộp thoại xác nhận xóa được tạo bằng div phủ màn hình và chỉ lắng nghe click, khiến focus vẫn đi ra nền trang; bạn sẽ đánh giá cách sử dụng dialog showModal như thế nào?
Một dialog native được mở bằng thuộc tính open trong HTML nhưng sản phẩm muốn hành vi modal khóa nền, và team cho rằng open tương đương showModal; bạn sẽ phân biệt chúng ra sao?
Một form trong dialog muốn nút Hủy đóng hộp thoại mà không gửi request lên server, nhưng hiện nút Hủy kích hoạt submit thông thường; bạn sẽ thiết kế method=dialog thế nào?
Một hộp thoại có nút Xác nhận và nhiều input, nhưng khi mở focus rơi vào vùng không phù hợp với tác vụ, khiến người dùng phải tab qua nhiều mục; bạn sẽ chọn focus ban đầu ra sao?
Một modal được đóng sau khi xác nhận, nhưng focus không trở về nút Mở và người dùng bàn phím mất vị trí tiếp tục; bạn sẽ kiểm tra vòng đời focus như thế nào?
Một team tạo dialog có nội dung dài nhưng khóa cuộn không đúng, khiến màn hình di động không thấy nút xác nhận; bạn sẽ phối hợp cấu trúc dialog và bố cục ra sao?
Một yêu cầu cảnh báo mất dữ liệu bắt buộc người dùng phải hiểu trước khi rời form, nhưng nhóm dùng alert() của browser gây trải nghiệm khó kiểm soát; bạn sẽ cân nhắc dialog và thông báo ra sao?
Một trang dùng popover attribute cho bảng tùy chọn, nhưng sản phẩm lại yêu cầu nó hoạt động như modal dialog với focus bị giới hạn; bạn sẽ phân biệt popover và dialog ra sao?
Một popover được kích hoạt từ nút nhưng khi JavaScript bị tắt nút không mở được, dù cấu hình HTML có thể hỗ trợ hành vi khai báo; bạn sẽ đánh giá popovertarget như thế nào?
Một thông báo thành công được tạo động ở cuối trang nhưng screen reader không đọc vì không đổi focus, khiến trạng thái không được nhận ra; bạn sẽ thiết kế live region phù hợp ra sao?
Một cảnh báo lỗi nghiêm trọng xuất hiện khi gửi đơn nhưng được gắn role=alert ở mọi ký tự gõ, khiến screen reader liên tục ngắt lời; bạn sẽ kiểm soát thời điểm thông báo thế nào?
Một trang tài liệu có các khối code và nút Copy, nhưng nếu JavaScript bị chặn người dùng vẫn cần chọn và sao chép nội dung; bạn sẽ thiết kế markup nguyên bản thế nào?
Một mẫu landing page dùng toàn bộ section với background image chứa chữ quan trọng, khiến khi CSS không tải người dùng mất nội dung; bạn sẽ bố trí text trong HTML như thế nào?
Một trang sản phẩm có tên, giá, ảnh, đặc điểm và CTA nhưng thứ tự DOM khác hoàn toàn thứ tự nhìn thấy khi dùng CSS Grid; bạn sẽ kiểm chứng thứ tự đọc và tab như thế nào?
Một bài viết có mục lục, heading, chú thích và bài liên quan, nhưng bộ template đặt aside trước h1 chỉ để đáp ứng desktop; bạn sẽ thiết kế thứ tự nguồn hợp lý ra sao?
Một trang tìm kiếm có bộ lọc ở sidebar và danh sách kết quả, nhưng khi zoom lên 400% thứ tự focus nhảy giữa hai vùng khó hiểu; bạn sẽ đánh giá bố cục và markup thế nào?
Một trang giới thiệu công ty có nhiều nhãn landmark navigation giống nhau sau khi thêm footer, khiến menu chọn landmark khó phân biệt; bạn sẽ đặt nhãn theo vai trò cụ thể ra sao?
Một trang tải nội dung qua JavaScript nhưng khi script bị tắt chỉ còn màn hình trống dù dữ liệu cơ bản có thể trả từ server; bạn sẽ lập kế hoạch progressive enhancement như thế nào?
Một template trang thanh toán dùng div làm control và click handler thay vì button hay input thực, khiến người dùng không thao tác được bằng bàn phím; bạn sẽ sửa ngữ nghĩa ra sao?
Một trang lỗi 404 có nút Back tự viết chỉ chạy JavaScript nhưng người dùng có thể mở URL trực tiếp không có lịch sử; bạn sẽ thiết kế đường điều hướng dự phòng thế nào?
Một bài viết chứa đoạn trích dẫn dài cần nêu rõ nguồn, nhưng nhóm chỉ dùng dấu ngoặc kép trong paragraph; bạn sẽ chọn blockquote và cite phù hợp như thế nào?
Một trang tài liệu kỹ thuật dùng pre và code nhưng CSS bật white-space không phù hợp, khiến khi không tải CSS đoạn code bị mất ý nghĩa xuống dòng; bạn sẽ kiểm tra HTML gốc ra sao?
Một mẫu thông báo giờ mở cửa hiển thị ngày giờ bằng chuỗi địa phương mà không có dạng máy đọc được, khiến tích hợp lịch khó parse; bạn sẽ dùng time datetime như thế nào?
Một danh sách câu hỏi thường gặp có thuật ngữ và giải thích, nhưng team dùng table để bố trí hai cột dù không phải dữ liệu ma trận; bạn sẽ cân nhắc dl, dt và dd ra sao?
Một trang danh bạ hiển thị địa chỉ liên lạc và thông tin bản quyền chung nhưng dùng address để bao toàn bộ footer, khiến ngữ nghĩa bị sai; bạn sẽ dùng address thế nào?
Một website cần đánh dấu nội dung được sửa hoặc xóa trong phiên bản mới của điều khoản, nhưng chỉ dùng màu xanh đỏ để biểu đạt thay đổi; bạn sẽ cân nhắc ins và del ra sao?
Một trang có nút tìm kiếm nhưng accessible name lấy từ thuộc tính title thay vì nhãn rõ ràng, khiến người dùng trên thiết bị cảm ứng khó hiểu; bạn sẽ thiết kế nhãn thế nào?
Một bộ recipe có biến thể không CSS, nhưng nhóm chỉ chụp screenshot phiên bản đầy đủ và không nhìn vào DOM semantic; bạn sẽ xây checklist kiểm thử các biến thể như thế nào?
Một mẫu email marketing dùng div và Flexbox hiện đẹp trên Chrome nhưng vỡ trong Outlook desktop, khiến người nhận không đọc được CTA; bạn sẽ thiết kế cấu trúc HTML email như thế nào?
Một email có logo và ảnh banner quan trọng nhưng người nhận mặc định chặn tải ảnh, khiến nội dung mất hoàn toàn; bạn sẽ tạo alt text và phần chữ dự phòng ra sao?
Một email quảng bá có nút mua chỉ tồn tại dưới dạng ảnh nền, khiến khi ảnh bị chặn người nhận không thấy cách hành động; bạn sẽ thiết kế CTA bằng HTML text như thế nào?
Một email cần hiển thị tốt trên màn hình di động lẫn client email cổ điển, nhưng chỉ dùng media query và không có fallback; bạn sẽ đánh giá layout có bảng và chiều rộng ra sao?
Một email HTML có ký tự tiếng Việt và emoji, nhưng client cũ hiển thị sai dấu do header MIME khai báo không khớp nội dung; bạn sẽ kiểm tra charset và encoding như thế nào?
Một email chỉ gửi bản HTML nhưng người nhận dùng client không hỗ trợ hoặc muốn chế độ chỉ văn bản, khiến thông tin không truy cập được; bạn sẽ cấu trúc multipart alternative ra sao?
Một email có link hủy đăng ký chỉ trong ảnh cuối thư, khiến khi ảnh bị chặn người dùng không tìm thấy; bạn sẽ thiết kế phần liên kết bằng văn bản như thế nào?
Một mẫu email chèn tên khách hàng trực tiếp từ dữ liệu không tin cậy vào HTML, khiến dấu ngoặc và dấu nháy làm hỏng markup; bạn sẽ thiết kế escaping ở bước render ra sao?
Một email chứa mã khuyến mại và giá, nhưng nội dung HTML và bản plain text không đồng bộ sau khi tạo biến thể, khiến người nhận nhận thông tin khác; bạn sẽ xây quy trình đồng bộ thế nào?
Một email xác nhận đơn có bảng sản phẩm dài và tổng tiền, nhưng chỉ có đường viền màu để phân biệt subtotal và grand total; bạn sẽ tổ chức heading và text như thế nào?
Một thông báo qua email dùng font web độc quyền và chỉ thử trên trình duyệt, khiến client mail không tải font dẫn tới vỡ dòng; bạn sẽ thiết kế font stack và fallback như thế nào?
Một email có CSS inline nhưng một số client loại bỏ style trong head, khiến thứ tự đọc và đường link trở nên khó hiểu; bạn sẽ kiểm tra nội dung khi mất CSS ra sao?
Một email có giao diện tối được thiết kế bằng ảnh nền tối cố định, nhưng dark mode của ứng dụng email tự đảo màu text; bạn sẽ lựa chọn màu và kiểm chứng từng client như thế nào?
Một newsletter có nhiều heading tạo bằng chữ lớn đậm trong td, nhưng screen reader khó tìm phần tin chính; bạn sẽ cải thiện thứ bậc nội dung mà vẫn tương thích email ra sao?
Một email thông báo nội bộ có nhiều link cùng ghi 'Click here', khiến người dùng screen reader liệt kê link không thể biết đích; bạn sẽ xây câu chữ và markup thế nào?
Một mẫu email có khoảng trắng đầu thư để tạo preheader preview, nhưng văn bản xem trước chứa thông tin nhạy cảm không nên xuất hiện trên notification; bạn sẽ quản lý preheader ra sao?
Một email có nút trỏ tới một domain rút gọn không khớp thương hiệu, khiến người nhận khó xác định đích liên kết; bạn sẽ thiết kế URL CTA dễ kiểm tra như thế nào?
Một email cần gửi biểu mẫu phản hồi nhưng form HTML thường bị nhiều mail client vô hiệu hóa; bạn sẽ xây link sang trang form và fallback nào như thế nào?
Một team chỉ xem email trong Gmail web rồi phát hành, nhưng Outlook và Apple Mail hiển thị khác nhau; bạn sẽ tổ chức ma trận kiểm thử đa client và thiết bị như thế nào?
Một bộ thư viện recipes muốn mỗi ví dụ có bản render, source HTML, biến thể và bài kiểm tra, nhưng hiện chỉ lưu screenshot không thể tái sử dụng; bạn sẽ thiết kế cấu trúc mẫu ra sao?
Một nhóm copy mẫu HTML từ thư viện recipes mà không biết các attribute bắt buộc hay phụ thuộc JavaScript, gây lỗi khi tích hợp; bạn sẽ viết hợp đồng và điều kiện sử dụng thế nào?
Một quy trình QA kiểm tra HTML bằng trình duyệt nhưng không phát hiện duplicate id, thẻ lồng sai và nhãn form thiếu; bạn sẽ phối hợp validator với kiểm thử thực hành như thế nào?
Một nhà phát triển xem DOM Inspector sau khi browser tự sửa HTML lồng sai rồi tin rằng source ban đầu hợp lệ, khiến lỗi xuất hiện ở client khác; bạn sẽ kiểm tra source và DOM đã parse thế nào?
Một trang có thứ tự heading đúng nhưng thứ tự focus sai do CSS order và tabindex dương, khiến người dùng bàn phím phải nhảy ngược; bạn sẽ kiểm tra và sửa thứ tự tương tác ra sao?
Một template cho trang có nhiều control tương tác nhưng chỉ kiểm thử bằng chuột; bạn sẽ xây chuỗi thử Tab, Shift+Tab, Enter, Space và Escape theo từng component như thế nào?
Một mẫu nội dung khi tắt CSS vẫn có tất cả chữ nhưng một số nhóm thông tin mất quan hệ vì thứ tự nguồn sai, khiến khó đọc; bạn sẽ kiểm tra cấu trúc đọc tuyến tính như thế nào?
Một form thông báo lỗi bằng màu và biểu tượng, nhưng khi dùng screen reader không có mô tả, đồng thời khi tắt CSS biểu tượng mất; bạn sẽ thiết kế nội dung lỗi như thế nào?
Một thư viện dựa hoàn toàn vào thuộc tính ARIA để bù cho HTML không ngữ nghĩa, dù nhiều control native đã có hành vi đúng; bạn sẽ quyết định khi nào dùng HTML native ra sao?
Một nhóm triển khai component dialog có nhiều biến thể, nhưng chỉ kiểm tra hình ảnh của modal mở và không kiểm tra mở/đóng bằng bàn phím; bạn sẽ xây test plan như thế nào?
Một trang sử dụng tabindex=0 cho các span trang trí, khiến số điểm focus tăng mà không có hành động; bạn sẽ kiểm tra danh sách tab stops và loại bỏ như thế nào?
Một template sử dụng tabindex=-1 để điều hướng focus sau khi gửi form, nhưng team nghĩ điều đó làm phần tử không thể nhận focus bằng script; bạn sẽ giải thích và kiểm chứng thế nào?
Một website kiểm tra bộ đọc màn hình trên mỗi trang nhưng không kiểm tra khi hình ảnh bị chặn, mạng chậm và script thất bại, khiến fallback thiếu; bạn sẽ thiết kế ma trận suy giảm như thế nào?
Một bộ recipe cần chứng minh cả HTML hiển thị và hành vi form khi không có script, nhưng test tự động chỉ kiểm tra DOM sau hydration; bạn sẽ xây phép thử baseline ra sao?
Một component được tái sử dụng ở nhiều hướng ngôn ngữ LTR và RTL, nhưng icon điều hướng và thứ tự DOM gây khó hiểu khi chuyển; bạn sẽ kiểm tra thuộc tính dir và thứ tự đọc như thế nào?
Một website có nội dung động hiển thị qua template HTML nhưng không có bản trạng thái loading hay empty khi API chậm, khiến người dùng khó biết đang xảy ra gì; bạn sẽ chuẩn hóa các trạng thái ra sao?
Một thư viện HTML recipes muốn tránh sự khác biệt giữa code mẫu và code chạy thật sau khi cập nhật, nhưng README được sửa tay riêng; bạn sẽ xây quy trình lấy source và test cùng một nguồn như thế nào?
Một nhóm định dùng screenshot đẹp làm tiêu chí nghiệm thu duy nhất cho toàn bộ recipe, nhưng bộ mẫu còn yêu cầu semantic, keyboard và fallback; bạn sẽ xây rubric kiểm tra đầy đủ ra sao?