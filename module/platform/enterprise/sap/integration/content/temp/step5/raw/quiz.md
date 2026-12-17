Một iFlow nhận đơn hàng JSON để tạo sales order ở SAP S/4HANA qua OData, nhưng đích từ chối cấu trúc body; cần điều chỉnh bước nào?
A. Thêm header Accept trên phản hồi gửi về website
B. Tăng thời gian chờ kết nối của iFlow tới SAP
C. Map dữ liệu theo entity OData đích của SAP
D. Đổi HTTP sender sang SFTP để backend nhận JSON
Đáp án đúng: C

URL receiver của iFlow khác nhau ở tenant thử nghiệm và production, nhưng đội đang sửa mô hình cho mỗi lần deploy; giải pháp quản lý nào phù hợp?
A. Nhân đôi mapping script rồi thay chuỗi URL trong code
B. Đổi tên iFlow theo hệ thống đích trong mỗi lần deploy
C. Đặt URL môi trường vào body đơn hàng phía nguồn
D. Dùng externalized parameters riêng từng môi trường
Đáp án đúng: D

Một iFlow dùng tài khoản kỹ thuật để gọi đối tác nhưng mật khẩu đang hardcode trong Groovy script; cách bảo vệ credential nào phù hợp?
A. Đặt tài khoản trong externalized parameter dạng rõ
B. Lưu credential trong Security Material của tenant
C. Lưu mật khẩu trong header tùy biến của mọi thông điệp
D. Ghi mật khẩu vào log để dễ đối chiếu sau kết nối
Đáp án đúng: B

Payload SOAP có XML namespace khác với XSD được cấu hình trong Message Mapping, khiến trường không được lấy; nên kiểm tra gì?
A. Thêm header Content-Encoding vào request SOAP đầu vào
B. Tắt kiểm tra chứng chỉ TLS để nhận đủ phần tử XML
C. Chỉ đổi độ dài timeout của SOAP receiver channel
D. So namespace SOAP với schema trong Message Mapping
Đáp án đúng: D

iFlow cần thêm mã nguồn cố định và property lấy từ header mà không cần biến đổi payload phức tạp; nên chọn bước nào?
A. Viết Groovy script để sửa mọi phần tử của payload
B. Đổi message body thành JSON rồi map ngược sang XML
C. Dùng Content Modifier để đặt header và property
D. Thêm JMS queue dù chỉ cần gán giá trị vào property
Đáp án đúng: C

iFlow chỉ được gửi đơn sang một trong hai backend theo company code, nhưng phương án hiện tại gọi cả hai; nên thay bằng gì?
A. Dùng Router với biểu thức điều kiện theo company code
B. Dùng Content Modifier để xóa company code khỏi payload
C. Dùng Multicast để luôn gửi cả hai hệ thống nhận
D. Dùng Gather để ghép hai response thành một message
Đáp án đúng: A

Exception Subprocess của iFlow ghi nhận lỗi backend nhưng kết thúc bằng End event khiến MPL báo Completed; muốn MPL báo Failed nên làm gì?
A. Bỏ mọi bước xử lý exception và chỉ trả HTTP 200
B. Bật Trace cho toàn bộ iFlow để trạng thái chuyển Failed
C. Kết thúc exception subprocess bằng Error End event
D. Đổi receiver adapter sang HTTP để tự đánh dấu Failed
Đáp án đúng: C

Hai iFlow cùng tenant cần gọi nhau đồng bộ và bên gọi phải chờ bên nhận hoàn tất để xử lý response; adapter nào phù hợp?
A. Dùng AS2 adapter để đồng bộ trực tiếp giữa hai iFlow
B. Dùng JMS queue và mặc định nhận kết quả đồng bộ ngay
C. Gọi đồng bộ qua ProcessDirect giữa các iFlow
D. Dùng Timer sender để gọi flow kia theo lịch phút
Đáp án đúng: C

iFlow nhận số lượng lớn đơn nhưng SAP xử lý chậm, cần lưu thông điệp khi backend gián đoạn và xử lý lại bất đồng bộ; thiết kế nào phù hợp?
A. Dùng ProcessDirect và chờ đồng bộ vô thời hạn
B. Đệm bất đồng bộ trong JMS queue và cấu hình retry
C. Dùng Content Modifier thay thế hàng đợi thông điệp
D. Tạo message property rồi coi như đã lưu bền vững
Đáp án đúng: B

Tệp đầu vào chứa 500 đơn còn OData endpoint chỉ nhận một đơn mỗi lần gọi, khiến iFlow hiện gửi cả tệp và bị lỗi; nên làm gì?
A. Chỉ lấy đơn đầu tiên để các đơn còn lại sang kỳ sau
B. Split từng đơn rồi theo dõi kết quả theo mã lô gốc
C. Nhân bản cùng một payload cho tất cả các lần gọi
D. Gửi nguyên payload 500 đơn và tăng timeout của API
Đáp án đúng: B

Mỗi bước trong iFlow đang tạo correlation ID khác nhau, khiến truy vết một giao dịch qua SAP và đối tác khó khăn; nên thiết kế thế nào?
A. Đổi ID mỗi khi đi qua adapter để tránh lộ thông tin
B. Dùng số thứ tự dòng mapping làm ID chung cho cả lô
C. Chỉ giữ ID của lần HTTP request cuối cùng gửi đi
D. Mang một correlation ID xuyên suốt và gắn vào log
Đáp án đúng: D

Đội vận hành bật Trace liên tục trên iFlow xử lý dữ liệu ngân hàng và payload lộ thông tin nhạy cảm; chính sách logging nào phù hợp?
A. Luôn ghi toàn bộ message body vào audit log dài hạn
B. Bỏ correlation ID và chỉ giữ bản chụp payload thô
C. Giới hạn thời gian trace và che payload nhạy cảm
D. Chuyển mọi token truy cập thành header để trace dễ hơn
Đáp án đúng: C

iFlow đọc đơn hàng qua OData SAP S/4HANA nhưng chỉ xử lý trang đầu nên tổng số đơn thiếu; cách lấy đủ dữ liệu nào phù hợp?
A. Bỏ điều kiện lọc để một trang luôn chứa hết dữ liệu
B. Tăng timeout để service tự trả tất cả trang còn lại
C. Lặp cùng URL trang đầu rồi ghép các bản ghi trùng
D. Theo nextLink phân trang được OData trả về
Đáp án đúng: D

Hai ứng dụng cùng cập nhật customer master khiến bản sửa sau ghi đè bản trước dù dùng phiên bản cũ; nên áp dụng kiểm soát nào?
A. Dùng ETag với If-Match để kiểm soát phiên bản bản ghi
B. Bỏ kiểm tra phản hồi để client không thấy lỗi xung đột
C. Chỉ thêm header Accept-Language cho mọi yêu cầu PUT
D. Đọc dữ liệu từ cache lâu hơn trước khi cập nhật lên SAP
Đáp án đúng: A

Đối tác trả HTTP 429 có Retry-After, nhưng iFlow retry ngay nhiều lần làm backend nghẽn hơn; nên điều chỉnh thế nào?
A. Tôn trọng Retry-After và giới hạn retry với backoff
B. Gửi lặp song song để tăng cơ hội có request thành công
C. Tăng số luồng gửi mà không giới hạn phía đối tác
D. Thay mọi HTTP 429 thành 200 ở tầng mapping của iFlow
Đáp án đúng: A

SAP S/4HANA on-prem chỉ cho phép iFlow trên BTP gọi các endpoint nội bộ được phê duyệt; cách kết nối nào phù hợp?
A. Dùng public DNS để bỏ bước kiểm soát tài nguyên SAP
B. Tắt TLS cho tất cả các cuộc gọi đi vào mạng nội bộ
C. Dùng Cloud Connector với endpoint SAP được duyệt
D. Mở toàn bộ cổng database nội bộ trực tiếp ra Internet
Đáp án đúng: C

API SAP nhận request tạo chứng từ và trả HTTP 202 Accepted, nhưng nguồn báo nghiệp vụ đã post xong ngay; cần sửa hợp đồng trạng thái nào?
A. Bỏ xác minh ứng dụng đích nếu iFlow đã nhận phản hồi
B. Chuyển 202 thành 201 ở proxy để xác nhận lưu chứng từ
C. Coi mọi HTTP 202 là bằng chứng chứng từ đã được hạch toán
D. Kiểm kết quả ghi SAP trước khi báo hoàn tất
Đáp án đúng: D

Doanh nghiệp cần đưa SAP API qua một endpoint công khai có policies và vòng đời API nhưng không muốn sửa backend; nên dùng khả năng nào?
A. Tạo bản sao dữ liệu SAP trong API product và bỏ backend
B. Đưa toàn bộ logic billing vào message mapping của iFlow
C. Dùng chỉ certificate store để thay toàn bộ API proxy
D. Tạo API proxy với policies và route tới backend SAP
Đáp án đúng: D

API bị request burst trong vài giây làm SAP quá tải nhưng tổng mức sử dụng cả ngày chưa cao; chính sách nào bảo vệ đích?
A. Dùng Spike Arrest để làm mượt tốc độ request tức thời
B. Dùng Response Cache để tự xác thực mọi client mới
C. Dùng Quota theo tháng để phân đều từng request mỗi mili giây
D. Dùng Verify API Key để giới hạn độ trễ truy vấn SAP
Đáp án đúng: A

Đối tác được phép gọi API tối đa 30.000 lần mỗi ngày và cần bị từ chối khi vượt tổng số lượt gọi trong kỳ; policy nào phù hợp?
A. Dùng Message Mapping để gắn quota trong payload
B. Dùng Spike Arrest để đếm tổng lượt gọi mỗi tháng
C. Dùng Quota policy để đếm số request theo chu kỳ
D. Dùng CORS policy để lưu bộ đếm ở trình duyệt
Đáp án đúng: C

API proxy dùng Verify API Key để nhận diện client và đội vận hành muốn bỏ kiểm soát quyền người dùng trong SAP; đánh giá nào đúng?
A. API key bắt buộc chứa scope nghiệp vụ của token OAuth
B. API key nhận diện app, cần phân quyền bổ sung
C. API key luôn chứng minh người dùng đã đăng nhập hợp lệ
D. API key tự phân quyền truy cập mọi công ty trong SAP
Đáp án đúng: B

Proxy ERP chấp nhận bearer JWT chỉ vì payload có role phù hợp sau khi decode Base64, mà chưa xác minh token; nên bổ sung gì?
A. Đưa JWT vào query string để backend có thể tự kiểm tra
B. Chỉ kiểm tra JWT có ba đoạn phân cách bằng dấu chấm
C. Chuyển JWT thành Base64 rồi so độ dài với token mẫu
D. Kiểm chữ ký, issuer, audience và quyền của token
Đáp án đúng: D

SAP API thay tên field trong response mới nhưng hàng loạt đối tác chưa thể thay client cùng lúc; nên phát hành thay đổi ra sao?
A. Chỉ cập nhật tài liệu OpenAPI mà giữ response tùy ý
B. Duy trì version API và chuyển đổi hợp đồng có lộ trình
C. Ghi đè định dạng cũ để mọi client tự chấp nhận field mới
D. Tắt validate schema để response mới không gây lỗi
Đáp án đúng: B

API Management báo gần như toàn bộ request 2xx nhưng đơn chưa tạo trong SAP do backend async lỗi; cần đo kết quả ở lớp nào?
A. Đối chiếu kết quả tạo đơn trong SAP với HTTP
B. Chỉ kiểm tra latency gateway mà bỏ log xử lý phía đích
C. Dựa vào tỷ lệ HTTP 2xx để xác nhận mọi đơn đã đăng sổ
D. Tăng lượng cache response để đơn không phải ghi vào SAP
Đáp án đúng: A

Một iFlow B2B phục vụ nhiều nhà bán lẻ với ID, đường truyền và hợp đồng EDI khác nhau nhưng hardcode một cấu hình chung; nên dùng gì?
A. Đặt toàn bộ bản đồ EDI vào trường description của iFlow
B. Tạo lại mã đối tác ngẫu nhiên cho từng interchange mới
C. Dùng một header cố định để đại diện mọi trading partner
D. Dùng TPM cho profile và agreement đối tác
Đáp án đúng: D

Trading Partner Agreement đã được soạn nhưng runtime của iFlow vẫn dùng cấu hình cũ, dù các mapping đã kiểm thử; nhóm cần xác minh gì?
A. Chỉ đổi tên agreement thì adapter sẽ tự lấy profile mới
B. Thay mã control number trong EDI để kích hoạt cấu hình
C. Kiểm trạng thái activate và Partner Directory
D. Xóa message processing log để làm mới partner mapping
Đáp án đúng: C

Nhiều đối tác gửi biến thể EDI khác nhau, khiến nhóm phải sửa mapping lặp lại khi đổi chuẩn; khả năng nào hỗ trợ guideline và mapping?
A. Dùng API Quota để suy ra schema nguồn và schema đích
B. Đổi EDI sang text thuần và gửi tiếp không cần mapping
C. Chỉ tăng retry time trong iFlow để tự sửa cấu trúc EDI
D. Dùng Integration Advisor với MIG và MAG có phiên bản
Đáp án đúng: D

Đối tác bán lẻ gửi X12 850 Purchase Order nhưng iFlow lại tạo hóa đơn phải trả trong SAP; loại chứng từ nào đúng với vai trò bên nhận?
A. Chuyển đơn mua của đối tác thành sales order phía nhận
B. Chuyển trực tiếp X12 850 thành phiếu thanh toán tiền mặt
C. Chuyển X12 850 thành xác nhận đã giao hàng cho đối tác
D. Chuyển X12 850 thành bút toán khấu hao tài sản cố định
Đáp án đúng: A

Đội bán hàng coi X12 997 Functional Acknowledgment là xác nhận sales order đã tạo trong SAP, dù mới nhận EDI; cần hiểu thế nào?
A. 997 xác nhận EDI, không xác nhận SAP đã post
B. 997 đồng nghĩa đơn bán đã được kế toán hạch toán đủ
C. 997 yêu cầu ngân hàng xác nhận thanh toán của đơn hàng
D. 997 bảo đảm mọi dòng đơn đã được giao cho khách hàng
Đáp án đúng: A

Đối tác trả AS2 MDN thành công nhưng không có chứng từ tương ứng trong SAP S/4HANA; trạng thái MDN thực sự chứng minh gì?
A. MDN đồng nghĩa SAP đã tạo hóa đơn và trả mã chứng từ
B. MDN thay thế mọi kiểm tra dữ liệu và đối chiếu chứng từ
C. MDN chỉ xác nhận truyền nhận, không xác nhận post
D. MDN chỉ được phát sau khi hàng hóa đã giao thực tế
Đáp án đúng: C

Đối tác thay certificate dùng ký AS2 và iFlow từ chối xác minh chữ ký dù HTTP vẫn 200; nhóm cần làm gì trước khi xử lý tiếp?
A. Tăng dung lượng hàng đợi để chữ ký tự trở nên hợp lệ
B. Cập nhật certificate và lịch chuyển khóa với đối tác
C. Đổi mã loại EDI trên message để bỏ quy trình xác thực
D. Tắt xác minh chữ ký để tiếp tục nhận file ngay lập tức
Đáp án đúng: B

Nhiều đối tác dùng mã đơn vị khác nhau cho cùng hàng hóa, mapping chung khiến SAP nhận sai company code; nguyên tắc code conversion nào phù hợp?
A. Chuyển đổi code theo đối tác với version và phạm vi rõ
B. Bỏ company code khỏi mọi chứng từ để tránh khác biệt
C. Suy ra company code từ thời gian file đến hệ thống
D. Giữ một bảng mặc định cho mọi nguồn không phân biệt
Đáp án đúng: A

EDIFACT thiếu segment bắt buộc nhưng iFlow vẫn chuyển tiếp và SAP báo thiếu trường; nên đặt điểm kiểm tra nào trước khi ghi ERP?
A. Chỉ kiểm tra size của file trước khi tạo bút toán SAP
B. Validate cấu trúc EDI trước mapping và cách ly bản lỗi
C. Bỏ trường thiếu bằng text rỗng mà không lưu cảnh báo
D. Gửi tiếp EDI gốc rồi chờ SAP tự bổ sung segment
Đáp án đúng: B

Hai trading partner cùng gửi interchange control number 000123 và bộ lọc trùng toàn cục chặn nhầm đối tác thứ hai; khóa nào phù hợp?
A. Bỏ bộ lọc trùng và cho phép mọi chứng từ được post lại
B. Dùng giờ nhận file để thay định danh của mọi interchange
C. Dùng control number một mình làm khóa duy nhất toàn hệ thống
D. Ghép partner identity với control number và phạm vi phù hợp
Đáp án đúng: D

Một đối tác đổi version EDI trong khi các đối tác khác giữ bản cũ và có thể cần rollback nhanh; nên triển khai version thế nào?
A. Chỉ thay header HTTP mà không thay kiểm tra schema EDI
B. Xóa profile đối tác cũ rồi cấu hình lại bằng tay khi lỗi
C. Version hóa mapping/agreement theo partner rồi regression test
D. Sửa thẳng mapping chung để mọi partner nhận version mới
Đáp án đúng: C

Đối tác gửi lại hóa đơn X12 810 vì không nhận ACK nhưng SAP đã post lần đầu, khiến iFlow có nguy cơ ghi công nợ hai lần; nên ngăn thế nào?
A. Chống trùng theo business key và đối chiếu chứng từ đích
B. Chỉ thêm số lần retry vào nội dung EDI để phân biệt
C. Tạo số hóa đơn SAP mới cho mọi lần đối tác gửi lại
D. Bỏ số hóa đơn gốc để mỗi lần gửi được coi là hợp lệ
Đáp án đúng: A

SAP S/4HANA công bố event thay đổi đơn và có nhiều consumer độc lập, nhưng phương án hiện tại gọi đồng bộ từng ứng dụng; mô hình nào tốt hơn?
A. Dùng publish-subscribe để tách bên phát và các consumer
B. Chuyển sự kiện thành thao tác ghi lại đơn trong SAP
C. Dùng một kết nối HTTP chờ tất cả consumer xác nhận ngay
D. Dùng shared database để mọi consumer sửa cùng bản ghi
Đáp án đúng: A

Một event được broker gửi lại theo bảo đảm at-least-once làm consumer tạo hóa đơn lần hai; biện pháp bảo vệ nào phù hợp?
A. Tin vào broker để bảo đảm một lần xử lý nghiệp vụ tuyệt đối
B. Xóa message ID khỏi event để bỏ mọi kiểm tra trùng
C. Tạo invoice ID mới để mỗi event được ghi nhận riêng
D. Lưu event/business key và xử lý idempotent ở consumer
Đáp án đúng: D

Hai event thay đổi sales order đến sai thứ tự, khiến bản cũ ghi đè trạng thái mới của đơn; consumer nên dựa trên gì?
A. Dùng thời điểm restart consumer làm mốc đúng cho mọi event
B. Dùng version hoặc sequence theo aggregate để từ chối bản cũ
C. Sắp xếp mọi event theo timestamp của máy nhận tại đích
D. Giảm timeout của iFlow để sự kiện luôn đến đúng thứ tự
Đáp án đúng: B

Event schema thêm một trường mới khiến consumer dùng validator strict bị lỗi; nhóm phát triển nên điều chỉnh hợp đồng như thế nào?
A. Thiết kế thay đổi tương thích và version contract khi cần
B. Xóa toàn bộ validator cho mọi loại sự kiện về sau
C. Gửi schema mới mà không cần thông báo cho consumer nào
D. Đổi event ID sau mỗi lần sửa trường để ép xử lý lại
Đáp án đúng: A

iFlow gọi SAP tạo chứng từ, SAP đã commit nhưng kết nối ngắt trước response và queue chuẩn bị retry; cách xử lý nào hạn chế tạo trùng?
A. Tạo chứng từ mới với ID bất kỳ vì đã gặp lỗi mạng
B. Kiểm chứng từ theo external ID trước khi retry
C. Tắt ghi log và tăng số lần retry lên vô hạn
D. Coi timeout luôn đồng nghĩa SAP chưa ghi dữ liệu
Đáp án đúng: B

Message sai schema bị retry mãi từ queue, chặn nhiều message hợp lệ phía sau và tăng backlog; nhóm cần chính sách nào?
A. Bỏ mọi thông báo lỗi và tiếp tục gửi lại không giới hạn
B. Tắt queue để mất toàn bộ message chưa được xử lý
C. Tăng số lần retry càng nhiều thì lỗi schema càng giảm
D. Retry hữu hạn rồi cách ly message lỗi và cảnh báo
Đáp án đúng: D

Đối tác không nhận ACK vì mạng lỗi dù SAP đã tạo sales order thành công ở lần đầu; xử lý retry nào đúng với nghiệp vụ?
A. Xóa tham chiếu đơn gốc trước khi chạy lại từ đầu
B. Trả lại trạng thái/chứng từ đã tạo theo idempotency key
C. Bỏ đối chiếu SAP và chỉ sửa mã HTTP response về 200
D. Gửi lại nghiệp vụ như đơn mới để đối tác nhận ACK mới
Đáp án đúng: B

Sau khi sửa mapping, đội vận hành muốn replay mọi message lỗi nhưng một số đã được nhân viên post thủ công trong SAP; cần làm gì trước?
A. Tạo document number mới cho mọi bản tin được replay
B. Replay tất cả ngay để không bỏ sót thông điệp lỗi
C. Đối chiếu từng business key ở nguồn và đích trước replay
D. Chỉ lọc theo thời gian đến mà bỏ trạng thái SAP hiện tại
Đáp án đúng: C

iFlow gián đoạn sáu giờ và đã xử lý queue còn tồn, nhưng số hóa đơn trong SAP thấp hơn số đối tác gửi; bước kiểm chứng nào phù hợp?
A. So theo business ID, trạng thái và ngoại lệ giữa hai bên
B. Coi queue trống là bằng chứng đủ mọi hóa đơn đã ghi
C. Đếm HTTP 200 trong log và bỏ kết quả kế toán SAP
D. Chỉ đối chiếu tổng thông điệp mà broker đã từng nhận
Đáp án đúng: A

MPL hiển thị Completed nhưng SAP từ chối post một số hóa đơn do lỗi dữ liệu nghiệp vụ; điều kiện thành công nào cần bổ sung?
A. Dùng số lượng adapter deployed thay cho kết quả chứng từ
B. Xác nhận chứng từ nghiệp vụ đã được ghi trong SAP
C. Chỉ đo dung lượng message và xem như đã hạch toán
D. Chỉ dựa vào Completed của transport để đóng sự cố
Đáp án đúng: B

MPL có nhiều request 200 và CPU tenant bình thường nhưng queue giữ thông điệp của một đối tác suốt nhiều giờ; metric nào hữu ích?
A. Chỉ tính số lần iFlow đã được triển khai lên tenant
B. Theo dõi queue age, backlog, lỗi và SLA theo partner
C. Chỉ tăng log level của CPU mà không kiểm hàng đợi
D. Chỉ đo tốc độ đọc file mapping trên máy developer
Đáp án đúng: B

Log iFlow chứa số tài khoản của khách hàng và quyền đọc log đang mở rộng cho mọi developer; thay đổi kiểm soát nào phù hợp?
A. Tắt kiểm soát truy cập để đội support tự tra dữ liệu
B. Bật trace vĩnh viễn để mọi người xem được message body
C. Mask dữ liệu nhạy cảm và giới hạn quyền xem payload/log
D. Đưa toàn bộ mật khẩu vào header theo dõi correlation
Đáp án đúng: C
