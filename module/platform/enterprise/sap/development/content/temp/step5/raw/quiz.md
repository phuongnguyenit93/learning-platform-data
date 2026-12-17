Một dự án S/4HANA muốn bổ sung quy tắc nghiệp vụ nhưng vẫn giữ khả năng nâng cấp theo clean core. Hướng phát triển nào phù hợp nhất?
A. Sửa mã SAP chuẩn trong core để loại bỏ tầng tích hợp
B. Dùng released API và extension point, không sửa core
C. Sao chép mã SAP chuẩn sang package riêng để tự bảo trì
D. Đọc bảng nội bộ trực tiếp để tránh dùng hợp đồng API
Đáp án đúng: B

Một nhóm đang cân nhắc sửa trực tiếp chương trình chuẩn SAP để thêm trường vào quy trình bán hàng. Quyết định nào hạn chế rủi ro khi nâng cấp?
A. Thêm enhancement ngầm tại mọi vị trí đang xử lý dữ liệu
B. Ghi đè chương trình chuẩn rồi đóng băng phiên bản ERP
C. Ưu tiên extension point được hỗ trợ và đánh giá hợp đồng
D. Chép logic chuẩn sang chương trình Z và thay mọi lời gọi
Đáp án đúng: C

Một developer ABAP Cloud tìm thấy function module nội bộ của SAP đáp ứng nghiệp vụ nhưng chưa được phát hành cho sử dụng. Cách nào đúng với clean core?
A. Tìm released API phù hợp rồi mới kết nối
B. Gọi trực tiếp module đó nếu test trong sandbox thành công
C. Sao chép function module vào namespace tùy biến để dùng
D. Bỏ kiểm tra release vì module được phân phối cùng ERP
Đáp án đúng: A

Một ứng dụng phê duyệt trên SAP BTP cần gọi dữ liệu S/4HANA qua API, đồng thời có vòng đời phát hành riêng với ERP. Mô hình nào phù hợp?
A. Dùng side-by-side extension với released API hoặc event
B. Chèn UI tùy biến trực tiếp vào lớp database của ERP
C. Tạo modification trong core và phát hành cùng bản ERP
D. Gắn tiến trình Node.js tùy biến bên trong work process
Đáp án đúng: A

Bộ phận nghiệp vụ chỉ muốn thêm một trường tùy biến được hỗ trợ vào giao diện chuẩn, không cần quy trình riêng. Lựa chọn nào nên xét trước?
A. Viết microservice mới trên BTP cho riêng từng trường
B. Tạo bản sao của ứng dụng SAP chuẩn để sửa HTML nội bộ
C. Xem khả năng key-user extensibility trong ứng dụng SAP
D. Tạo bản sửa trực tiếp trên code chuẩn bằng Standard ABAP
Đáp án đúng: C

Một đội dùng ABAP Cloud để xây extension nhưng code cố truy cập API SAP chưa được phát hành. Nguyên tắc nào giải thích lỗi kiểm tra?
A. ABAP Cloud chỉ cho phép giao tiếp với hệ thống ngoài SAP
B. ABAP Cloud giới hạn cách dùng ngôn ngữ và API được phép
C. ABAP Cloud yêu cầu mọi câu lệnh truy cập phải dùng Java
D. ABAP Cloud bỏ toàn bộ CDS khi triển khai business object
Đáp án đúng: B

Một dịch vụ RAP cần mô hình hóa các trường và quan hệ dữ liệu cho đối tượng đặt hàng trước khi khai báo hành vi giao dịch. Thành phần nào phù hợp?
A. SAPUI5 controller giữ cấu trúc dữ liệu trong browser
B. Destination service lưu định nghĩa quan hệ SQL của ERP
C. Transport request định nghĩa các trường dữ liệu chạy
D. ABAP CDS view entity mô tả mô hình dữ liệu nghiệp vụ
Đáp án đúng: D

Một báo cáo ABAP lặp từng dòng rồi SELECT riêng bảng chi tiết, gây hàng nghìn lượt truy vấn giống nhau. Cải tiến nào nên thử trước?
A. Chuyển toàn bộ SELECT sang UI5 controller ở trình duyệt
B. Thiết kế truy vấn theo tập dữ liệu, giảm SELECT trong loop
C. Tạo nhiều RFC đồng thời cho mỗi bản ghi chi tiết nhỏ
D. Gọi lại cùng SELECT sau mỗi lần xử lý để làm ấm cache
Đáp án đúng: B

Nhóm phát triển RAP tạo business object mới với bảng persistence đơn giản và muốn framework hỗ trợ thao tác lưu tiêu chuẩn. Lựa chọn nào phù hợp?
A. Unmanaged RAP bắt framework tự xây toàn bộ logic lưu
B. RAP chỉ dùng cho đọc, mọi thao tác ghi phải gọi BAPI
C. Managed RAP sử dụng cơ chế lưu của framework
D. Service binding tự cài đặt mọi quy tắc ghi xuống database
Đáp án đúng: C

Một dự án RAP cần dùng logic lưu đặc thù đang nằm trong hệ thống hiện có và framework không thể tự xử lý persistence. Cách nào phù hợp?
A. Dùng unmanaged RAP và tự triển khai hành vi ghi cần thiết
B. Dùng managed RAP rồi bỏ qua mọi yêu cầu xử lý nghiệp vụ
C. Chỉ khai báo CDS projection là đủ cho giao dịch cập nhật
D. Chuyển toàn bộ xử lý ghi xuống SAPUI5 controller của UI
Đáp án đúng: A

Một RAP business object phải cho phép tạo, cập nhật, xóa và khai báo validation trong cùng mô hình nghiệp vụ. Nơi nào định nghĩa các khả năng đó?
A. Trong file manifest.json của ứng dụng SAPUI5
B. Trong destination cấu hình kết nối trên SAP BTP
C. Trong file i18n.properties của giao diện Fiori
D. Trong RAP behavior definition của business object
Đáp án đúng: D

Một RAP service nhận yêu cầu tạo đơn hàng nhưng cần từ chối khi tổng tiền không hợp lệ và trả thông báo lỗi nghiệp vụ. Cơ chế nào phù hợp?
A. Chỉ thêm annotation UI để ẩn nút Lưu khi tiền âm
B. Khai báo validation và báo lỗi qua xử lý hành vi RAP
C. Chỉ kiểm tra dữ liệu trong trình duyệt trước khi gửi
D. Ghi dữ liệu trước rồi sửa lỗi trực tiếp bằng batch job
Đáp án đúng: B

Một RAP business object cần tự điền giá trị mặc định khi dữ liệu thay đổi, còn trường hợp dữ liệu không hợp lệ phải bị chặn khi lưu. Phân biệt nào đúng?
A. Determination tính hoặc cập nhật dữ liệu; validation kiểm tra
B. Validation luôn cấp giá trị mặc định; determination chỉ đọc
C. Projection behavior tự thay thế mọi determination và validation
D. Service binding tự tạo logic mặc định và cả quy tắc xác thực
Đáp án đúng: A

Một ứng dụng Fiori dùng RAP cho phép người dùng sửa bản nháp và chỉ kích hoạt dữ liệu chính thức khi chọn Lưu. Cơ chế nào cần cân nhắc?
A. Một bản sao JSON trong localStorage của trình duyệt
B. RAP draft xử lý trạng thái bản nháp và dữ liệu active
C. Một giao dịch SQL giữ khóa database tới lúc đóng tab
D. Một service binding riêng để lưu mọi thay đổi tạm thời
Đáp án đúng: B

Một chương trình ABAP nội bộ muốn thay đổi RAP business object thông qua mô hình giao dịch, không đi vòng qua HTTP OData. Công cụ nào phù hợp?
A. Dùng ABAP EML để thao tác business object qua RAP
B. Cập nhật trực tiếp bảng persistence để bỏ kiểm tra RAP
C. Gọi hàm SAPUI5 controller từ chương trình ABAP nền
D. Dùng Destination service để sửa bảng trong cùng AS ABAP
Đáp án đúng: A

Một RAP business object có nhiều hành động nhưng dịch vụ dành cho người chỉ đọc không được công bố tất cả thao tác. Lớp nào giúp giới hạn hành vi theo service?
A. Đổi code trong root behavior cho mọi consumer hiện có
B. Ghi nhận quyền trong CSS của giao diện để ẩn thao tác
C. Gán thủ công các endpoint tại reverse proxy của browser
D. Dùng projection behavior chỉ phơi bày thao tác phù hợp
Đáp án đúng: D

Một nhóm thiết kế RAP cần đặt tên các entity sẽ được cung cấp qua giao diện service, trước bước chọn giao thức cụ thể. Đối tượng nào phù hợp?
A. Behavior pool chứa toàn bộ danh sách URI của HTTP API
B. Service definition công bố tập entity cho service
C. UI5 component định tuyến tất cả CDS entity sang HTTP
D. Destination service tự công bố mọi bảng đang được dùng
Đáp án đúng: B

Một service definition RAP đã sẵn sàng, đội kỹ thuật cần đưa nó ra qua giao thức OData và thử endpoint. Thành phần nào cần bổ sung?
A. Draft table để tự động công bố toàn bộ dịch vụ RAP
B. ABAP Unit class để xuất giao thức OData cho CDS view
C. Service binding liên kết service definition với OData
D. CSS theme để định nghĩa đường dẫn API dùng cho Fiori
Đáp án đúng: C

Một extension cần đọc dữ liệu S/4HANA từ bên ngoài nhưng developer định truy vấn trực tiếp bảng cơ sở dữ liệu ERP. Hướng nào đáp ứng ranh giới tích hợp tốt hơn?
A. Tiêu thụ released API với quyền truy cập và hợp đồng rõ
B. Kết nối SQL vào bảng nội bộ để tận dụng toàn bộ trường
C. Đồng bộ toàn bộ bảng SAP sang browser rồi tự kiểm tra quyền
D. Dùng internal RFC chưa phát hành vì ít bước gọi hơn HTTP
Đáp án đúng: A

Một ứng dụng RAP có thao tác nghiệp vụ Duyệt đơn, ngoài create/update/delete chuẩn. Cách mô hình nào phù hợp với dịch vụ giao dịch?
A. Chỉ dùng CSS của Fiori để đổi nhãn nút thành Duyệt
B. Bắt frontend gọi SQL trực tiếp để sửa trạng thái đơn
C. Thay OData action bằng route ẩn không kiểm tra quyền
D. Định nghĩa RAP action và triển khai logic cùng kiểm tra
Đáp án đúng: D

Một hệ thống SAP phải giới hạn quyền xem bản ghi theo tổ chức, nhưng UI Fiori đang ẩn trường và lọc danh sách phía client. Lựa chọn nào an toàn hơn?
A. Chỉ đặt bộ lọc ở UI5 vì người dùng không thể đổi request
B. Thực thi phân quyền ở backend, xét CDS DCL khi phù hợp
C. Trả toàn bộ dữ liệu rồi ẩn các dòng trái quyền bằng CSS
D. Đưa thông tin quyền vào biến JavaScript của trình duyệt
Đáp án đúng: B

Một nhóm muốn xây trang List Report từ RAP OData service mà hạn chế tự viết controller và bảng thủ công. Công cụ nào nên xét?
A. SAPUI5 freestyle luôn bắt viết mọi cột và nút từ đầu
B. SAP Fiori elements dùng metadata và annotation của service
C. SAP GUI screen painter được tự chuyển thành OData table
D. ABAP transport request sinh toàn bộ màn hình React thay thế
Đáp án đúng: B

Một SAPUI5 controller chứa toàn bộ logic vẽ giao diện, xử lý nghiệp vụ và lưu dữ liệu, khiến việc kiểm thử khó khăn. Cấu trúc nào giúp tách trách nhiệm?
A. Dùng duy nhất một view với mọi truy vấn gắn vào CSS
B. Đưa toàn bộ dữ liệu vào localStorage để controller nhỏ
C. Đặt business validation chỉ trong event handler của view
D. Dùng MVC, model/binding cho dữ liệu và service backend
Đáp án đúng: D

Một SAPUI5 view cần hiện danh sách đơn hàng từ OData V4 model và cập nhật khi dữ liệu model thay đổi. Cơ chế nào phù hợp?
A. List binding của OData V4 model tới tập entity đơn hàng
B. Tự chèn chuỗi HTML vào DOM sau mỗi request danh sách
C. Lưu dữ liệu trong CSS class rồi đọc lại để vẽ bảng
D. Dùng event click làm nguồn dữ liệu duy nhất cho bảng
Đáp án đúng: A

Một ứng dụng SAPUI5 chỉ bind giá trị vào control rồi mong sửa ô nhập luôn cập nhật backend, nhưng model chưa có luồng gửi thay đổi phù hợp. Bước nào cần xác định?
A. Đổi mọi binding thành one-time và bỏ trạng thái model
B. Dùng text binding thay input binding để luôn tự gửi
C. Chỉ cần thay theme của UI5 để bật gửi HTTP tự động
D. Kiểm tra binding mode, update group và bước submit changes
Đáp án đúng: D

Một ứng dụng SAP Fiori cần hiển thị nhãn và thông báo bằng tiếng Việt, tiếng Anh, tùy ngôn ngữ của người dùng. Giải pháp nào phù hợp?
A. Lấy tên bản dịch từ CSS selector của từng label khi chạy
B. Sao chép mỗi màn hình sang một controller riêng theo tiếng
C. Dùng i18n resource bundle và binding chuỗi theo locale
D. Hard-code thông báo tiếng Anh rồi dịch bằng browser plugin
Đáp án đúng: C

Một màn hình SAP Fiori được dùng bằng bàn phím và trình đọc màn hình, nhưng dev chỉ dùng icon không có tên truy cập. Biện pháp nào phù hợp?
A. Thêm màu tương phản rồi bỏ nhãn của icon để UI gọn hơn
B. Chỉ gắn mouse hover tooltip mà không đặt accessible name
C. Dùng control đúng ngữ nghĩa và đặt nhãn truy cập phù hợp
D. Chuyển toàn bộ icon thành ảnh background bằng CSS riêng
Đáp án đúng: C

Một ứng dụng SAPUI5 có màn hình chi tiết và danh sách; điều hướng hiện sửa location thủ công khiến back navigation không ổn định. Cách nào phù hợp?
A. Đặt URL đích vào văn bản i18n để tự điều hướng
B. Dùng router và routes trong manifest theo mô hình UI5
C. Thay router bằng một biến global ghi ID màn hình hiện tại
D. Gọi dịch vụ RAP service binding để đổi lịch sử trình duyệt
Đáp án đúng: B

Một SAPUI5 frontend gửi thao tác thay đổi dữ liệu qua OData có bảo vệ CSRF; request thất bại dù quyền người dùng hợp lệ. Điều nào cần xử lý?
A. Quản lý CSRF token theo cơ chế của OData client/backend
B. Đổi mọi thao tác ghi sang GET để tránh token kiểm tra
C. Lưu thông tin đăng nhập trong URL để backend tin cậy
D. Bỏ CSRF vì authentication đã bảo vệ tất cả thay đổi
Đáp án đúng: A

Một SAP BTP extension cần truy cập API của hệ thống SAP với OAuth được cấu hình sẵn cho từng môi trường. Cách thiết kế nào phù hợp?
A. Đưa client secret vào mã SAPUI5 build gửi cho browser
B. Sao chép access token cố định vào repository của project
C. Tắt xác thực khi gọi API từ subaccount của cùng doanh nghiệp
D. Cấu hình authentication và credential an toàn ở backend
Đáp án đúng: D

Một ứng dụng mở rộng trên SAP BTP cần gọi API ERP khác nhau giữa dev, test và production, không muốn sửa URL cứng trong mã. Dịch vụ nào hỗ trợ cấu hình kết nối?
A. SAP HANA calculation view lưu URL và password chạy
B. SAP BTP Destination service quản lý cấu hình đích gọi
C. SAPUI5 i18n model chứa credential theo môi trường
D. SAP Fiori theme designer quản lý endpoint của hệ thống
Đáp án đúng: B

Một ứng dụng trên SAP BTP được phép gọi dịch vụ của hệ thống SAP trong mạng nội bộ doanh nghiệp qua kết nối được kiểm soát. Thành phần nào thường phù hợp?
A. Mở toàn bộ firewall ERP ra Internet để tránh cấu hình
B. Ghi trực tiếp IP mạng nội bộ vào SAPUI5 chạy trên browser
C. SAP Cloud Connector thiết lập kênh kết nối có kiểm soát
D. Tạo bảng persistence trong BTP để thay toàn bộ API cũ
Đáp án đúng: C

Một tổ chức cần kết nối nhiều hệ thống SAP và non-SAP với ánh xạ message, giám sát luồng tích hợp và xử lý lỗi trung tâm. Lựa chọn nào phù hợp?
A. RAP draft service xử lý toàn bộ event giữa các ứng dụng
B. SAP Fiori launchpad để biến UI thành middleware chính
C. SAPUI5 data binding làm hàng đợi message liên hệ thống
D. SAP Integration Suite cho các luồng kết nối, chuyển đổi
Đáp án đúng: D

Một hệ thống ERP phát sự kiện khi đơn hàng được duyệt; extension BTP chỉ cần phản ứng bất đồng bộ và không nên polling liên tục. Thiết kế nào phù hợp?
A. Đọc trực tiếp bảng nghiệp vụ ERP mỗi 100 mili giây
B. Gọi API tạo đơn hàng lặp lại để nhận trạng thái mới nhất
C. Dùng RFC đồng bộ cho mọi subscriber kể cả khi đang offline
D. Tiêu thụ released business event qua kênh event phù hợp
Đáp án đúng: D

Một extension nhận cùng business event nhiều lần do retry, dẫn tới tạo bản ghi trùng khi cập nhật hệ thống đích. Cách xử lý nào nên có?
A. Tăng số worker để các sự kiện đến cùng lúc được xử lý
B. Bỏ ghi log vì việc ghi log tạo ra delay giữa các event
C. Dùng khóa sự kiện/định danh nghiệp vụ để xử lý idempotent
D. Tự động bỏ mọi sự kiện đến sau một khoảng thời gian ngắn
Đáp án đúng: C

Một ứng dụng phụ thuộc API S/4HANA và sắp nâng phiên bản ERP, nhưng code đang dùng endpoint nội bộ không có hợp đồng hỗ trợ. Phương án nào đúng hơn?
A. Giữ API nội bộ vì đường dẫn URL không đổi sau mọi nâng cấp
B. Gửi trực tiếp SQL đến core thay API để tránh đổi đường dẫn
C. Khóa hẳn phiên bản ERP để extension không cần cập nhật
D. Chọn released API, kiểm tra hợp đồng và test tương thích
Đáp án đúng: D

Một đội ABAP muốn kiểm tra logic của class nghiệp vụ trong pipeline mà không phụ thuộc thao tác thủ công trên giao diện. Công cụ nào phù hợp?
A. ABAP Unit với test classes và phụ thuộc được cô lập
B. SAPUI5 OPA5 để kiểm tra trực tiếp mọi method trong class
C. SAP BTP Destination service để mock toàn bộ class
D. SAP Fiori theme editor để chạy các unit test của ABAP
Đáp án đúng: A

Một SAPUI5 app cần kiểm tra luồng nhấn nút, chuyển trang và dữ liệu hiển thị trong trình duyệt, ngoài unit test các hàm nhỏ. Cặp công cụ nào phù hợp?
A. QUnit cho unit test và OPA5 cho integration UI test
B. ABAP Unit cho DOM test và CDS DCL cho navigation test
C. SAP HANA SQLScript cho click test và i18n cho mock
D. RAP draft cho unit test và gCTS cho assert UI tự động
Đáp án đúng: A

Một package ABAP đã vượt kiểm thử và cần đi qua các hệ thống dev, QA, production mà không chép tay code từ IDE. Giải pháp nào phù hợp?
A. Cho mỗi hệ thống tự sửa source rồi đối chiếu bằng email
B. Chỉ export screenshot của chương trình rồi import sang QA
C. Dùng vận chuyển ABAP được quản lý và kiểm tra trước release
D. Gửi toàn bộ source qua email để người dùng dán vào hệ đích
Đáp án đúng: C

Một doanh nghiệp muốn bổ sung workflow tùy biến gắn ERP nhưng vẫn duy trì clean core, theo dõi quyền và triển khai nâng cấp an toàn. Kế hoạch nào phù hợp?
A. Bỏ kiểm soát API và sửa trực tiếp bảng chuẩn để giảm latency
B. Tạo frontend mới và cho gọi bảng ERP từ trình duyệt tùy ý
C. Chọn released API/event, ranh giới extension và test E2E
D. Sao chép toàn bộ chương trình SAP chuẩn rồi phát hành riêng
Đáp án đúng: C
