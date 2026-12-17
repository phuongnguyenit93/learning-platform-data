Khi thiết kế phần mở rộng cho SAP S/4HANA, bạn đánh giá yêu cầu nào nên giải quyết bằng cấu hình chuẩn thay vì phát triển mã tùy chỉnh?
Bạn giải thích nguyên tắc clean core và các rủi ro dài hạn khi sửa trực tiếp đối tượng chuẩn của SAP như thế nào?
Bạn phân biệt in-app extensibility, developer extensibility và side-by-side extensibility theo loại yêu cầu, quyền truy cập dữ liệu và vòng đời ra sao?
Khi hệ thống có enhancement cũ phụ thuộc đối tượng SAP chưa được released, bạn lập kế hoạch chuyển đổi theo clean core như thế nào?
Bạn xác minh một API hoặc extension point đã được SAP phát hành cho mục đích sử dụng dự kiến bằng cách nào?
Bạn xử lý yêu cầu kinh doanh cần trường dữ liệu tùy chỉnh xuất hiện đồng thời trên màn hình Fiori, API và báo cáo như thế nào?
Bạn chọn BAdI được hỗ trợ thay vì sao chép logic chuẩn vào chương trình Z trong những điều kiện nào?
Bạn đánh giá ảnh hưởng của một phần mở rộng tới khả năng nâng cấp SAP S/4HANA trước khi phê duyệt thiết kế như thế nào?
Khi mở rộng xử lý đơn hàng ở nhiều bước, bạn xác định đâu là transaction boundary thuộc core và đâu là bước xử lý ngoài core?
Bạn quyết định lưu dữ liệu tùy chỉnh trong S/4HANA hay một dịch vụ trên SAP BTP dựa trên các tiêu chí nào?
Khi một extension bên ngoài phụ thuộc đồng bộ vào API S/4HANA, bạn đánh giá độ trễ, tính sẵn sàng và khả năng phục hồi như thế nào?
Bạn thiết kế cơ chế đồng bộ dữ liệu giữa S/4HANA và ứng dụng bên ngoài để tránh làm sai dữ liệu chủ như thế nào?
Bạn xử lý yêu cầu tích hợp với một ứng dụng kế thừa chỉ hỗ trợ giao thức riêng mà vẫn giữ core được bảo vệ ra sao?
Khi doanh nghiệp muốn thực hiện logic ở thời điểm posting chứng từ, bạn xác định extension point và giới hạn hỗ trợ ra sao?
Bạn tổ chức việc quản lý version và chủ sở hữu nghiệp vụ cho từng extension trong hệ sinh thái SAP như thế nào?
Bạn giải thích sự khác nhau giữa thay đổi giao diện người dùng và thay đổi quy tắc nghiệp vụ trong thiết kế phần mở rộng ra sao?
Khi quy trình thay đổi làm phát sinh nhu cầu orchestration, bạn cân nhắc workflow bên ngoài core so với phát triển trong ABAP theo tiêu chí nào?
Bạn thiết kế kênh trao đổi lỗi để người dùng Fiori và bộ phận vận hành phân biệt lỗi nghiệp vụ với lỗi kỹ thuật như thế nào?
Bạn chọn chiến lược gradual migration cho các custom object hiện hữu mà không gián đoạn quy trình SAP đang chạy như thế nào?
Bạn lập danh sách những giả định về edition, release và deployment model cần xác minh trước khi chọn kỹ thuật mở rộng SAP ra sao?
Trong ABAP hiện đại, bạn cân nhắc dùng expression-oriented syntax so với code thủ tục dài khi viết logic chuyển đổi dữ liệu như thế nào?
Bạn chọn standard, sorted và hashed internal table khi dữ liệu được đọc theo index, tìm khóa hoặc cập nhật thường xuyên ra sao?
Khi một vòng lặp ABAP xử lý hàng triệu dòng, bạn tìm điểm gây chậm ở internal table và thao tác sao chép như thế nào?
Bạn phân biệt VALUE, CORRESPONDING và constructor expression khác khi ánh xạ cấu trúc dữ liệu ra sao?
Bạn giải thích lợi ích và giới hạn của field-symbol so với data reference khi cần thao tác trực tiếp trên dòng dữ liệu như thế nào?
Khi truyền bảng nội bộ vào method, bạn kiểm soát side effect và chi phí sao chép theo kiểu tham số như thế nào?
Bạn tổ chức class, interface và dependency injection trong ABAP để dễ thay nguồn dữ liệu và kiểm thử như thế nào?
Bạn thiết kế exception class cho lỗi nghiệp vụ và lỗi kỹ thuật trong ứng dụng ABAP như thế nào?
Bạn triển khai quy tắc kiểm tra đầu vào trong ABAP để không phụ thuộc riêng vào một màn hình giao diện ra sao?
Bạn xác định lúc nào nên dùng ABAP SQL join và lúc nào nên xử lý dữ liệu trong internal table như thế nào?
Khi truy vấn ABAP SQL nằm trong một loop và phát sinh hàng nghìn lần round trip, bạn điều tra nguyên nhân bằng cách nào?
Bạn kiểm soát việc chỉ lấy những cột và dòng cần thiết khi đọc bảng SAP dung lượng lớn như thế nào?
Bạn phân tích một truy vấn ABAP SQL có nhiều filter nhưng vẫn quét lượng dữ liệu lớn bằng công cụ nào và tiêu chí nào?
Bạn giải thích sự khác biệt giữa xử lý tập hợp trong database và lặp từng record ở tầng ABAP như thế nào?
Khi dùng CDS hoặc AMDP để đưa logic xuống HANA, bạn cân nhắc khả năng bảo trì, kiểm thử và tính portable ra sao?
Bạn đánh giá rủi ro khi dùng native SQL hoặc truy cập bảng chuẩn trực tiếp thay cho API released như thế nào?
Bạn phân biệt SAP LUW với database LUW khi ứng dụng có nhiều cập nhật cần phối hợp ra sao?
Khi giao dịch ABAP gặp lỗi giữa các bước ghi, bạn xác định đường rollback và tính nhất quán dữ liệu như thế nào?
Bạn sử dụng enqueue lock trong một cập nhật đồng thời để bảo vệ quy tắc nghiệp vụ ra sao?
Khi hai phiên người dùng cùng sửa một đối tượng nghiệp vụ, bạn phân biệt khóa bi quan với kiểm soát xung đột lạc quan như thế nào?
Bạn thiết kế background processing cho khối lượng lớn mà không giữ giao dịch và khóa quá lâu như thế nào?
Bạn viết ABAP Unit test cho một class gọi database hoặc API ngoài bằng cách cô lập phụ thuộc như thế nào?
Bạn phân biệt ATC check với unit test và integration test khi đánh giá chất lượng custom ABAP ra sao?
Khi phải nâng code ABAP truyền thống sang ABAP Cloud, bạn lập danh mục API bị hạn chế và phương án thay thế như thế nào?
Bạn giải thích mối quan hệ giữa CDS view entity, dữ liệu nền và hợp đồng truy cập được công bố ra sao?
Khi thiết kế CDS để dùng lại, bạn quyết định trường nào thuộc mô hình interface và trường nào thuộc projection tiêu thụ như thế nào?
Bạn phân biệt association và join trong CDS theo nhu cầu navigation, filter và hiệu năng truy vấn như thế nào?
Khi association CDS có cardinality không khớp dữ liệu thực tế, bạn phát hiện và giải thích ảnh hưởng như thế nào?
Bạn đặt annotation về nhãn, đơn vị tiền tệ và số lượng trong CDS để công cụ tiêu thụ hiểu đúng dữ liệu ra sao?
Khi API hiển thị giá trị amount nhưng không có currency code thích hợp, bạn kiểm tra semantics trong mô hình dữ liệu như thế nào?
Bạn dùng authorization trong CDS và DCL để bảo vệ dữ liệu theo vai trò người dùng như thế nào?
Bạn phân biệt kiểm soát truy cập ở CDS DCL với kiểm tra authorization ở tầng nghiệp vụ RAP ra sao?
Khi một CDS association lồng nhiều tầng làm chậm truy vấn, bạn phân tích SQL được tạo và số bản ghi trung gian như thế nào?
Bạn đánh giá tác động của path expression trong CDS tới số lượng bản ghi và khả năng lọc như thế nào?
Khi mô hình dữ liệu thay đổi, bạn kiểm tra consumer bị ảnh hưởng bởi trường hoặc tên exposed như thế nào?
Bạn thiết kế khóa kỹ thuật và khóa nghiệp vụ trong CDS cho yêu cầu navigation và object identity ra sao?
Khi tạo projection view cho ứng dụng Fiori, bạn quyết định field nào được expose và annotation nào cần giữ như thế nào?
Bạn phân biệt composition với association thường trong mô hình entity có vòng đời parent-child ra sao?
Bạn mô hình hóa một trạng thái nghiệp vụ có tập giá trị giới hạn trong CDS và service contract như thế nào?
Bạn giải thích điều kiện để CDS view được dùng làm nguồn dữ liệu trong RAP business object ra sao?
Khi join dữ liệu từ nhiều bảng có độ phân quyền khác nhau, bạn tránh làm lộ bản ghi nhạy cảm qua CDS như thế nào?
Bạn đánh giá khả năng tái sử dụng CDS đã công bố khi có yêu cầu thay đổi định nghĩa field như thế nào?
Khi truy vấn CDS trả giá trị trùng do association nhân bản bản ghi, bạn điều tra mô hình và điều kiện nối thế nào?
Bạn chọn phương pháp đo hiệu năng và số bản ghi thực trả về của một CDS service như thế nào?
Bạn mô tả các thành phần chính để triển khai một RAP business object từ CDS đến service binding như thế nào?
Bạn chọn RAP managed scenario thay cho unmanaged scenario dựa trên mức kiểm soát lưu trữ và logic kế thừa ra sao?
Khi dùng unmanaged RAP để bọc logic nghiệp vụ cũ, bạn phân tách phần đọc, chỉnh sửa và lưu dữ liệu như thế nào?
Bạn giải thích vai trò của behavior definition và behavior implementation trong RAP như thế nào?
Bạn thiết kế validation trong RAP để từ chối dữ liệu không hợp lệ ở thời điểm thích hợp như thế nào?
Bạn phân biệt determination với validation trong RAP khi giá trị phát sinh từ trường đầu vào ra sao?
Bạn thiết kế RAP action cho thao tác phê duyệt chỉ được thực hiện từ trạng thái cụ thể như thế nào?
Khi UI cần bật hoặc tắt hành động theo từng dòng dữ liệu, bạn thiết kế instance feature control trong RAP ra sao?
Bạn kiểm soát authorization theo entity và theo instance khi người dùng gọi RAP service bằng API ra sao?
Khi client gửi cập nhật hai record cùng lúc mà một record sai nghiệp vụ, bạn quyết định mức thành công hay thất bại giao dịch ra sao?
Bạn giải thích transactional buffer và save sequence trong RAP khi cập nhật nhiều entity liên quan như thế nào?
Bạn dùng EML để gọi thao tác trên RAP business object từ code ABAP khác và quản lý kết quả lỗi như thế nào?
Khi EML trả các thành phần FAILED và REPORTED, bạn chuyển chúng thành thông tin hữu ích cho caller ra sao?
Bạn phân tích khác biệt giữa commit trong RAP transaction và lời gọi COMMIT WORK thủ công ở tầng consumer như thế nào?
Bạn thiết kế khóa trong RAP khi hai người dùng cùng thay đổi cùng một đối tượng nghiệp vụ ra sao?
Bạn dùng ETag trong OData/RAP để ngăn cập nhật ghi đè dữ liệu cũ giữa nhiều phiên làm việc đồng thời như thế nào?
Khi ứng dụng cần bản nháp nhiều bước trước khi lưu chính thức, bạn chọn draft-enabled RAP và xử lý vòng đời draft ra sao?
Bạn xác định cách resume hoặc xóa draft lâu ngày và kiểm soát quyền truy cập draft của người khác như thế nào?
Bạn cân nhắc early numbering với late numbering khi khóa nghiệp vụ phải được gán theo quy trình nào?
Khi entity con chỉ tồn tại cùng parent, bạn mô hình hóa composition và create-by-association trong RAP như thế nào?
Bạn triển khai deep create cho một đơn hàng và nhiều dòng chi tiết mà vẫn bảo toàn tính nhất quán như thế nào?
Khi một action RAP thay đổi nhiều field, bạn đánh giá lại các validation/determination có liên quan như thế nào?
Bạn giải thích ranh giới giữa projection behavior và interface behavior trong hợp đồng dịch vụ như thế nào?
Bạn lựa chọn service definition và service binding cho yêu cầu API OData V4 và Fiori elements ra sao?
Khi mở rộng behavior của object đã phát hành, bạn đánh giá rủi ro tương thích với các consumer hiện tại thế nào?
Bạn viết integration test cho RAP action để kiểm tra trạng thái, quyền, khóa và thông báo lỗi ra sao?
Khi một RAP BO có logic lưu phức tạp chạy chậm, bạn phân tích điểm nghẽn ở interaction phase và save phase như thế nào?
Bạn xác định nguyên nhân khi dữ liệu thay đổi qua API RAP nhưng không xuất hiện đúng trong draft list của Fiori như thế nào?
Bạn thiết kế cách phát hành sự kiện sau khi RAP business object thay đổi mà tránh thông báo sự kiện khi transaction thất bại như thế nào?
Bạn kiểm soát side effect và tính idempotent khi API caller retry một action RAP có tác động ghi như thế nào?
Bạn quyết định dùng SAP Fiori elements hay SAPUI5 freestyle khi xây màn hình mới dựa trên loại nghiệp vụ nào?
Bạn giải thích vai trò của OData metadata và UI annotations trong việc tạo giao diện Fiori elements như thế nào?
Khi một trường mới trong CDS không xuất hiện trên Fiori object page, bạn lần theo metadata và annotation ở các lớp nào?
Bạn chọn floorplan list report, object page hay analytical page cho các tác vụ sử dụng dữ liệu khác nhau như thế nào?
Bạn tổ chức ứng dụng SAPUI5 theo Component, view, controller và manifest.json để có ranh giới trách nhiệm rõ ràng ra sao?
Bạn lựa chọn XML view và fragment trong SAPUI5 để tái sử dụng thành phần UI mà không nhân đôi logic như thế nào?
Bạn phân biệt property binding, aggregation binding và expression binding trong SAPUI5 theo từng yêu cầu hiển thị ra sao?
Bạn thiết kế model và binding context trong SAPUI5 để tránh hiển thị dữ liệu của dòng vừa bỏ chọn như thế nào?
Khi dùng OData V4 model, bạn xử lý dữ liệu tải bất đồng bộ và trạng thái pending của binding ra sao?
Bạn phân tích một ứng dụng SAPUI5 gửi request OData trùng lặp khi người dùng thao tác nhanh như thế nào?
Bạn kiểm soát batch group và thời điểm submit changes của OData model để phù hợp quy tắc nghiệp vụ như thế nào?
Bạn hiển thị lỗi validation từ backend RAP lên đúng field và message popover trong Fiori như thế nào?
Bạn chọn nơi lưu UI-only state để không ghi nhầm trạng thái giao diện vào mô hình nghiệp vụ ra sao?
Bạn quản lý i18n trong ứng dụng SAPUI5 khi có nhiều ngôn ngữ và thông báo đến từ backend như thế nào?
Bạn tổ chức formatter và value help trong SAPUI5 để xử lý dữ liệu hiển thị mà không trộn validation nghiệp vụ như thế nào?
Bạn đánh giá accessibility của form SAPUI5 về nhãn, thứ tự Tab, focus và thông báo lỗi như thế nào?
Khi UI phải hoạt động trên màn hình nhỏ, bạn chọn responsive control và kiểm chứng layout Fiori như thế nào?
Bạn cấu hình semantic navigation và intent-based navigation qua SAP Fiori launchpad như thế nào?
Khi app chạy qua Fiori launchpad nhưng không chạy trực tiếp, bạn kiểm tra component, destination và quyền khởi chạy ra sao?
Bạn phân quyền truy cập tile hoặc space/page mà vẫn bảo đảm backend authorization không bị bỏ qua như thế nào?
Bạn dùng QUnit và OPA5 cho unit test và integration test giao diện SAPUI5 trong những phần nào?
Khi app SAPUI5 nâng version framework và lỗi binding xuất hiện, bạn cách ly tác động API/manifest và tái hiện lỗi như thế nào?
Bạn thiết kế trải nghiệm xử lý xung đột ETag và trạng thái dữ liệu đã đổi trên Fiori khi người dùng lưu form ra sao?
Bạn chọn cách đưa một SAPUI5 app lên SAP BTP HTML5 repository hoặc nền tảng đích theo mô hình vận hành nào?
Khi xây API cho ứng dụng ngoài SAP, bạn tìm kiếm và đánh giá released API của S/4HANA trước khi tạo custom endpoint như thế nào?
Bạn so sánh OData với REST-style API thông thường và SOAP trong những trường hợp tích hợp SAP khác nhau ra sao?
Bạn xác định yêu cầu về OData filter, select, expand và phân trang để tránh truyền toàn bộ dữ liệu nghiệp vụ ra client như thế nào?
Khi client gọi OData và nhận lỗi 403, bạn phân biệt vấn đề xác thực, phân quyền và CSRF token ở đâu?
Bạn thiết kế hợp đồng API có khả năng mở rộng field mà không phá vỡ consumer đang chạy như thế nào?
Khi đối tác gửi cùng một lệnh tạo đơn hàng hai lần do timeout, bạn xây cơ chế idempotency và phát hiện trùng ra sao?
Bạn phân biệt retry lỗi kết nối tạm thời với retry lỗi validation nghiệp vụ trong tích hợp API SAP như thế nào?
Bạn cấu hình timeout, backoff và circuit breaker cho kết nối từ BTP tới backend S/4HANA như thế nào?
Bạn thiết kế correlation ID xuyên suốt yêu cầu từ Fiori, middleware đến backend ABAP để điều tra sự cố ra sao?
Khi đồng bộ dữ liệu số lượng lớn qua OData, bạn đánh giá batch, delta và watermark để giới hạn tải như thế nào?
Bạn cân nhắc event-driven integration thay cho polling API theo độ trễ, độ tin cậy và khối lượng sự kiện ra sao?
Bạn thiết kế consumer của SAP Event Mesh để xử lý giao nhận lại hoặc sự kiện đến không đúng thứ tự ra sao?
Khi một message được xử lý thành công nhưng consumer crash trước khi xác nhận, bạn tránh tạo giao dịch trùng như thế nào?
Bạn xác định nguồn sự thật và chính sách giải quyết xung đột khi nhiều hệ thống cập nhật cùng một thuộc tính nghiệp vụ ra sao?
Bạn phân biệt synchronous request-response với asynchronous messaging khi nghiệp vụ đòi kết quả ngay và khả năng phục hồi cao như thế nào?
Bạn đánh giá khi nào nên dùng SAP Integration Suite thay cho tích hợp điểm-điểm trong BTP ra sao?
Khi thiết kế integration flow trong Cloud Integration, bạn xử lý mapping, lỗi từng record và retry như thế nào?
Bạn sử dụng API Management để quản lý xác thực, quota và version API mà không nhân đôi quy tắc nghiệp vụ ra sao?
Bạn xây chiến lược nhận diện và lưu trữ lỗi tích hợp để không đưa dữ liệu cá nhân hoặc secret vào log như thế nào?
Bạn thiết kế contract test cho API SAP khi producer và consumer được triển khai bởi hai nhóm độc lập ra sao?
Bạn giải thích vai trò của subaccount, space và service instance trong kiến trúc ứng dụng SAP BTP Cloud Foundry như thế nào?
Khi mở rộng S/4HANA bằng dịch vụ độc lập trên BTP, bạn cân nhắc Cloud Foundry, Kyma và ABAP environment theo tiêu chí nào?
Bạn dùng Destination service để tách cấu hình endpoint và thông tin xác thực ra khỏi source code ứng dụng như thế nào?
Bạn cấu hình SAP Cloud Connector cho kết nối từ BTP tới hệ thống on-premise và giới hạn tài nguyên được expose ra sao?
Bạn phân biệt ứng dụng xác thực bằng technical client credentials với principal propagation cần duy trì danh tính người dùng như thế nào?
Bạn giải thích vai trò của Identity Authentication Service trong luồng đăng nhập ứng dụng Fiori/BTP như thế nào?
Bạn sử dụng XSUAA hoặc cơ chế authorization tương ứng để bảo vệ route và scope của một ứng dụng BTP ra sao?
Bạn tổ chức role collection và quyền truy cập ứng dụng BTP để phù hợp với quyền trên backend SAP như thế nào?
Khi dịch vụ có credential bị lộ, bạn xây phương án xoay secret, giới hạn quyền và kiểm tra tác động như thế nào?
Bạn chọn nơi quản lý cấu hình môi trường và service binding của BTP app để tránh lộ thông tin xác thực ra sao?
Bạn thiết kế side-by-side extension bằng CAP khi cần domain model và API độc lập với S/4HANA như thế nào?
Bạn phân biệt mô hình mở rộng CAP trên BTP với RAP chạy trong ABAP environment cho một yêu cầu quản lý dữ liệu ra sao?
Khi triển khai ứng dụng đa tenant trên BTP, bạn xác định ranh giới dữ liệu, cấu hình và quyền của từng khách hàng như thế nào?
Bạn thiết kế chiến lược migration schema dữ liệu khi phát hành phiên bản mới của extension BTP như thế nào?
Bạn xây pipeline CI/CD cho ứng dụng SAPUI5 và dịch vụ BTP với kiểm thử, scan và kiểm soát môi trường như thế nào?
Bạn phân biệt transport ABAP, deployment ứng dụng BTP và đồng bộ cấu hình giữa các landscape như thế nào?
Bạn dùng ADT và cơ chế transport phù hợp để quản lý thay đổi ABAP có thể truy xuất nguồn gốc như thế nào?
Bạn lựa chọn chiến lược promote từ development sang test rồi production để giảm lỗi cấu hình destination và role ra sao?
Bạn thiết lập monitoring, tracing và alert cho ứng dụng BTP lẫn tích hợp về S/4HANA như thế nào?
Bạn định nghĩa SLI/SLO cho API mở rộng SAP theo throughput, tail latency, tỷ lệ lỗi và khả năng phục hồi ra sao?
Bạn dùng dữ liệu vận hành nào để phân biệt nghẽn từ HANA, application layer, network hay destination service như thế nào?
Bạn tổ chức kiểm thử bảo mật cho API, UI và integration flow nhằm chống truy cập trái phép dữ liệu SAP ra sao?
Bạn đánh giá các check ATC, kiểm thử ABAP Unit, RAP test, UI5 test và end-to-end test bổ sung cho nhau như thế nào?
Khi kiểm thử một extension gọi S/4HANA thật làm dữ liệu thay đổi, bạn tạo test data và cleanup để không ảnh hưởng nghiệp vụ như thế nào?
Bạn xây kế hoạch kiểm tra sau nâng cấp S/4HANA để phát hiện extension không còn tương thích với released API như thế nào?
Bạn phân tích một tình huống Fiori lưu thành công nhưng sự kiện đồng bộ BTP thất bại, cần hiển thị trạng thái nhất quán cho người dùng ra sao?
Bạn thiết kế khả năng rollback deployment khi app Fiori mới kỳ vọng phiên bản API chưa xuất hiện ở backend như thế nào?
Khi lỗi xảy ra trong một transaction xuyên ứng dụng SAP và BTP, bạn giải thích giới hạn distributed transaction và cách khôi phục ra sao?
Bạn xác định chỉ số bảo trì clean core cho danh mục custom code, mức sử dụng released API và nợ kỹ thuật qua mỗi kỳ nâng cấp như thế nào?
Bạn triển khai kiểm soát thay đổi dữ liệu cá nhân và audit log trong ứng dụng mở rộng SAP theo yêu cầu tuân thủ như thế nào?
Khi sản phẩm có yêu cầu hoạt động cả online và khi mạng chập chờn, bạn đặt ranh giới offline/queue/sync trong SAPUI5 và BTP như thế nào?
Bạn lập tiêu chí nghiệm thu từ source ABAP, metadata OData, SAPUI5 cho đến deployment BTP để xác nhận một tính năng end-to-end ra sao?
