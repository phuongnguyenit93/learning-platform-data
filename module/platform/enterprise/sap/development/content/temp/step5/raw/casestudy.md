Một doanh nghiệp nâng cấp SAP S/4HANA và phát hiện chương trình ABAP tùy biến đã sửa trực tiếp đối tượng chuẩn, khiến bản vá mới ghi đè logic cũ và nhóm cần đánh giá lại cách mở rộng theo nguyên tắc clean core.
Một nhóm muốn bổ sung trường phân loại khách hàng vào giao diện và báo cáo của SAP S/4HANA, nhưng đang định sửa trực tiếp bảng chuẩn thay vì xác định khả năng mở rộng được hỗ trợ trong phiên bản đang dùng.
Một chức năng đặt hàng tùy biến gọi trực tiếp một function module nội bộ chưa được SAP công bố là API ổn định, khiến việc nâng cấp hệ thống có nguy cơ làm thay đổi hợp đồng gọi và gây lỗi production.
Một hệ thống mới sử dụng ABAP for Cloud Development nhưng đoạn mã chuyển từ chương trình cổ điển có câu lệnh không thuộc tập cú pháp được phép, khiến đối tượng không được kích hoạt trong môi trường ABAP Cloud.
Một dự án sử dụng released API của SAP nhưng bỏ qua thông tin release contract và trạng thái deprecated, khiến kế hoạch hỗ trợ lâu dài không theo kịp thay đổi hợp đồng khi nâng cấp phiên bản.
Một nhóm chọn mở rộng tại chỗ cho một quy trình nghiệp vụ độc lập dù logic cần nhiều thư viện ngoài và lịch phát hành riêng, khiến thời gian deploy phụ thuộc chu kỳ của hệ thống SAP lõi.
Một công ty định xây mọi chức năng mới bên SAP BTP kể cả trường nhập liệu đơn giản đã có key-user extensibility, khiến tổng số thành phần tích hợp tăng và trải nghiệm người dùng không nhất quán.
Một đội chuyển từ SAP ECC lên SAP S/4HANA nhưng bê nguyên các enhancement cổ điển sang môi trường mới, khiến ATC phát hiện nhiều phụ thuộc vào đối tượng không được phép trong mô hình cloud-ready.
Một nhóm triển khai SAP Business Add-In cho quy tắc kiểm tra chứng từ nhưng lựa chọn điểm mở rộng không đúng thời điểm thực thi, khiến các bản ghi bị từ chối sau khi một số tác vụ liên quan đã chạy.
Một ứng dụng cần thay đổi quy tắc tính phí theo từng khách hàng nhưng đội ngũ chưa xác định BAdI hoặc điểm mở rộng được công bố, nên dự kiến can thiệp trực tiếp vào đường xử lý chuẩn của SAP.
Một bộ báo cáo dùng bảng cơ sở dữ liệu chuẩn không được phát hành làm nguồn truy cập trực tiếp, khiến thay đổi cấu trúc nội bộ sau nâng cấp làm truy vấn lỗi dù nghiệp vụ không thay đổi.
Một hệ thống tạo custom CDS view trên một thực thể dữ liệu SAP chưa được công bố cho kịch bản mở rộng, khiến kiểm tra clean core báo vấn đề và nhóm phải xác định mô hình dữ liệu được hỗ trợ.
Một dự án muốn đưa đối tượng ABAP tùy biến từ môi trường phát triển sang hệ thống khác nhưng không thống nhất package và transport ownership, khiến các thay đổi phụ thuộc được chuyển thiếu và kích hoạt thất bại.
Một nhóm phát triển tùy biến trên SAP BTP ABAP environment nhưng giả định có thể dùng mọi công cụ quản trị và lệnh ABAP cổ điển như hệ thống on-premise, khiến công việc không phù hợp hạn chế của môi trường.
Một dịch vụ tùy biến sử dụng released API để đọc đối tác kinh doanh nhưng vẫn ghi trực tiếp vào dữ liệu chuẩn khi cập nhật, khiến hai đường truy cập có hợp đồng bảo trì và kiểm tra nhất quán khác nhau.
Một doanh nghiệp yêu cầu tùy biến quy trình phê duyệt đơn mua hàng nhưng nhóm chọn sửa một màn hình chuẩn trước khi phân tích extension point và các API nghiệp vụ đã được cung cấp.
Một nhóm phát triển bổ sung logic cho SAP S/4HANA Cloud Public Edition nhưng sao chép mẫu code từ hệ thống private cloud, khiến nhiều đối tượng và kỹ thuật mở rộng không tồn tại trong môi trường đích.
Một chương trình ABAP lấy dữ liệu đối tác bằng một lớp nội bộ không có release contract, nhưng đội ngũ chỉ chạy kiểm thử chức năng và không đưa ABAP Test Cockpit vào kiểm soát phát hành.
Một kiến trúc sư muốn phân loại một mở rộng theo mức độ tuân thủ clean core nhưng nhóm chỉ đếm số dòng code tùy biến mà chưa phân tích các phụ thuộc vào API, bảng và enhancement point.
Một đơn vị cần thêm quy tắc xác thực dữ liệu đơn hàng trong ứng dụng chuẩn, nhưng chưa đánh giá khả năng mở rộng không mã, key-user và developer extensibility trước khi phát triển dịch vụ riêng.
Một dịch vụ tùy biến đã dùng API công khai nhưng thông điệp trả lỗi bị nhóm bắt và bỏ qua, khiến một số thao tác nghiệp vụ có vẻ thành công mặc dù SAP từ chối cập nhật dữ liệu.
Một chương trình cũ phụ thuộc trực tiếp vào màn hình và mã giao dịch SAP GUI, nhưng yêu cầu mới là chạy trên Fiori và nhiều thiết bị, khiến nhóm phải xem xét lại ranh giới giữa giao diện và nghiệp vụ.
Một bản phát hành mới thêm enhancement cho nhiều công ty con dùng chung hệ thống, nhưng điều kiện áp dụng được hardcode theo mã công ty khiến quy trình ở công ty khác bị ảnh hưởng ngoài ý muốn.
Một nhóm tạo đối tượng Z dùng chung cho nhiều extension nhưng không quản lý rõ API nội bộ nào được phép tái sử dụng, khiến mỗi nhóm phụ thuộc vào chi tiết triển khai và gây xung đột khi chỉnh sửa.
Một doanh nghiệp bắt đầu dự án S/4HANA và muốn chuyển mọi Z-report thành ứng dụng mới ngay lập tức, nhưng chưa phân loại báo cáo thực sự được dùng, đối tượng lỗi thời và mức độ ưu tiên nâng cấp.
Một đội triển khai mở rộng trực tiếp trong hệ thống lõi vì muốn dữ liệu luôn nhất quán tức thời, nhưng phần chức năng thực chất chỉ tổng hợp dữ liệu lịch sử và có lưu lượng tính toán rất lớn.
Một hệ thống tuân thủ ABAP Cloud ở mã nguồn mới nhưng các thư viện kế thừa bên dưới vẫn gọi API chưa phát hành, khiến kiểm tra phụ thuộc toàn chuỗi phát hiện các đường truy cập không sạch.
Một bản nâng cấp SAP làm thay đổi ý nghĩa của một trường nghiệp vụ trong API được hỗ trợ, nhưng các quy tắc tùy biến không kiểm tra hợp đồng dữ liệu đầu vào nên tạo kết quả không mong đợi.
Một nhóm muốn mở rộng giao diện và xử lý phía server cùng lúc nhưng chọn hai điểm tùy biến ở hai vòng đời khác nhau, khiến dữ liệu nhập trên Fiori không được kiểm tra như quy trình SAP chuẩn.
Một kiến trúc mở rộng có cả phần ABAP trong hệ thống và dịch vụ bên SAP BTP, nhưng quyền sở hữu dữ liệu và logic cập nhật chưa rõ nên cùng một quy tắc nghiệp vụ được thực thi khác nhau ở hai nơi.
Một nhóm phát triển ứng dụng quản lý yêu cầu mua hàng bằng RAP managed business object nhưng bổ sung thao tác ghi trực tiếp vào bảng trong behavior implementation, khiến hành vi lưu không còn phù hợp cơ chế quản lý giao dịch của framework.
Một dịch vụ RAP dùng unmanaged implementation vì dữ liệu nằm sau một API nghiệp vụ cũ, nhưng nhóm vẫn kỳ vọng framework tự thực hiện mọi thao tác lưu, khiến dữ liệu thay đổi ở bộ nhớ mà không được ghi bền vững.
Một đối tượng RAP cho phép tạo chứng từ mới nhưng chưa thống nhất khóa nghiệp vụ và khóa kỹ thuật, khiến hai request đồng thời sinh bản ghi trùng và việc liên kết mục chi tiết thất bại.
Một ứng dụng RAP có phần header và nhiều item, nhưng composition association chưa thể hiện đúng quan hệ sở hữu, khiến người dùng xóa header rồi các item liên quan còn tồn tại ngoài dự kiến.
Một CDS view entity được xây trên nhiều bảng để hiển thị đơn hàng, nhưng association được đặt cardinality không phản ánh dữ liệu thực, khiến kết quả truy vấn và số lượng bản ghi trở nên khó dự đoán.
Một nhóm xây CDS projection view cho API bên ngoài nhưng vô tình phơi bày các trường kế toán nội bộ không phục vụ người dùng, khiến hợp đồng dịch vụ và quyền truy cập vượt quá yêu cầu nghiệp vụ.
Một dịch vụ RAP expose một CDS entity qua service definition nhưng nhóm quên cấu hình service binding tương ứng, khiến người dùng Fiori không thể truy cập endpoint dù dữ liệu đọc trong ABAP vẫn đúng.
Một service binding đã được tạo và kiểm thử trong môi trường phát triển nhưng chưa được kích hoạt đúng ở môi trường đích, khiến ứng dụng Fiori hiển thị metadata service không tồn tại sau transport.
Một nhóm dùng OData V4 cho một RAP service nhưng ứng dụng cũ vẫn giả định metadata và cách gọi theo OData V2, khiến những thao tác tạo và cập nhật không khớp hợp đồng giao tiếp.
Một nghiệp vụ RAP có trường ngày giao hàng không được trước ngày đặt hàng, nhưng nhóm chỉ kiểm tra điều kiện trong SAPUI5 nên lời gọi trực tiếp API vẫn lưu được dữ liệu không hợp lệ.
Một RAP validation cần báo lỗi chi tiết cho nhiều item cùng lúc nhưng implementation chỉ ném một lỗi chung, khiến người dùng không xác định được trường và bản ghi cần chỉnh sửa.
Một determination tự điền ngày xác nhận khi người dùng thay trạng thái chứng từ, nhưng nhóm đặt logic ở thời điểm không phù hợp nên nó chạy lại và ghi đè dữ liệu do người dùng đã nhập.
Một nghiệp vụ yêu cầu người dùng nhấn hành động Approve trên một chứng từ, nhưng ứng dụng biểu diễn approval chỉ là cập nhật trực tiếp trường trạng thái và bỏ qua điều kiện chuyển tiếp hợp lệ.
Một RAP action thay đổi trạng thái hàng loạt đối tượng, nhưng nhóm không báo trạng thái từng bản ghi thất bại và coi toàn bộ tác vụ đã thành công, khiến bảng công việc không phản ánh kết quả thực.
Một ứng dụng bật draft cho quy trình điền form dài, nhưng nhóm đọc nhầm bản nháp đang chỉnh như bản đã kích hoạt, khiến người dùng khác thấy dữ liệu chưa hoàn tất trong báo cáo.
Một RAP business object có draft được lưu tự động trong khi nhân viên chỉnh sửa, nhưng nhóm chưa xác định chính sách hủy và kích hoạt draft nên các bản ghi tạm tồn tại quá lâu sau khi người dùng rời trang.
Một dịch vụ quản lý hợp đồng cho phép hai nhân viên sửa cùng bản ghi, nhưng không cấu hình kiểm tra ETag và optimistic concurrency phù hợp khiến dữ liệu người lưu trước bị ghi đè im lặng.
Một RAP business object có các thành phần parent và child, nhưng thiết kế khóa và khóa bảo vệ sửa không thống nhất, khiến hai người cập nhật các item gây xung đột khó chẩn đoán.
Một nhóm muốn gọi logic nghiệp vụ RAP từ một chương trình ABAP nền và dùng truy cập SQL trực tiếp để đổi trạng thái, khiến validation và authorization trong behavior không được áp dụng như đường gọi chuẩn.
Một ứng dụng ABAP điều phối thao tác tạo và cập nhật nhiều RAP entity qua EML nhưng không xử lý đầy đủ kết quả failed và reported, khiến job ghi nhận thành công dù một số đối tượng không qua kiểm tra.
Một dịch vụ RAP kiểm tra quyền truy cập đối tượng chỉ bằng cách ẩn nút trên Fiori, khiến người dùng gọi API trực tiếp vẫn có thể kích hoạt hành động mà vai trò của họ không được phép.
Một nhóm cấu hình CDS access control nhưng chỉ thử bằng tài khoản quản trị, khiến người dùng doanh nghiệp xem được những trường hợp dữ liệu khác quyền dự kiến mà không ai phát hiện trước release.
Một báo cáo ABAP sử dụng SELECT trong vòng lặp để đọc thông tin sản phẩm cho từng dòng đơn hàng, khiến thời gian xử lý tăng mạnh khi số item từ vài trăm lên hàng chục nghìn.
Một CDS view cho dashboard liên kết nhiều association trong một truy vấn phức tạp, nhưng không kiểm tra execution plan của HANA nên phản hồi chậm dù dữ liệu gốc tương đối nhỏ.
Một nhóm tạo custom entity với query provider cho nguồn dữ liệu ngoài, nhưng không xử lý phân trang và điều kiện lọc do OData gửi đến, khiến danh sách trả toàn bộ dữ liệu và timeout khi tải lớn.
Một RAP service dùng dữ liệu lấy từ API bên ngoài không hỗ trợ transaction cùng SAP, nhưng UI kỳ vọng thay đổi nhiều đối tượng là một thao tác nguyên tử, khiến nhóm chưa định rõ giới hạn nhất quán.
Một chương trình ABAP xử lý số tiền trong chuỗi rồi chuyển sang kiểu thập phân thiếu quy tắc làm tròn, khiến dữ liệu chứng từ qua nhiều loại tiền xuất hiện sai lệch so với kết quả nghiệp vụ mong muốn.
Một nhóm tự tính trường tổng giá trị hợp đồng trong nhiều lớp ABAP và CDS khác nhau, khiến cùng một chứng từ có số tổng khác nhau giữa trang chi tiết và báo cáo.
Một API RAP có nhiều tham số lọc nhưng CDS view không hỗ trợ tốt các chỉ mục và đường truy vấn thường dùng, khiến thời gian mở list report tăng bất thường khi dữ liệu lớn.
Một nhóm muốn bổ sung trường mới vào behavior của RAP business object đang được nhiều ứng dụng sử dụng, nhưng không đánh giá tác động lên projection và hợp đồng OData dẫn tới lỗi mapping ở một số client cũ.
Một nhóm tạo ứng dụng SAP Fiori elements dạng List Report từ RAP service nhưng các cột quan trọng không xuất hiện, vì metadata UI annotations trên CDS projection chưa phản ánh trường người dùng cần xem.
Một ứng dụng Fiori elements có trang Object Page nhưng dữ liệu chi tiết được đặt trong một section lớn không chia nhóm, khiến người dùng phải cuộn dài và khó xác định thông tin chứng từ quan trọng.
Một nhóm cần thêm trường vào bộ lọc của List Report nhưng chỉ đặt nhãn hiển thị trong SAPUI5, khiến filter bar do Fiori elements sinh không nhận biết ý nghĩa lọc từ OData annotations.
Một ứng dụng Fiori dùng value help để chọn nhà cung cấp nhưng dịch vụ chỉ trả mã mà không trả tên hiển thị, khiến người dùng phải nhớ mã và chọn nhầm đối tác có tên gần giống nhau.
Một Fiori elements app hiển thị action Approve cho mọi chứng từ, nhưng một số trạng thái không được phép phê duyệt nên người dùng liên tục nhận lỗi từ RAP behavior khi nhấn nút.
Một nhóm muốn thêm logic giao diện phức tạp vào ứng dụng Fiori elements nhưng đã sửa trực tiếp file sinh tự động, khiến lần tái sinh ứng dụng từ metadata làm mất các thay đổi và gây lỗi merge.
Một ứng dụng SAPUI5 freestyle cần hiển thị danh sách đơn hàng nhưng controller gọi API từng dòng rồi tự ghép mảng, khiến giao diện chậm khi số kết quả tăng và bỏ qua khả năng binding phù hợp.
Một màn hình SAPUI5 dùng OData V4 model với đường binding không trùng tên entity set của service, khiến danh sách không có dữ liệu dù request metadata đã tải thành công.
Một ứng dụng dùng JSONModel cục bộ chứa dữ liệu từ nhiều service nhưng controller cập nhật sai đường dẫn binding, khiến ô tổng hợp và bảng chi tiết hiển thị hai phiên bản dữ liệu khác nhau.
Một nhóm đặt logic nghiệp vụ và phép tính giá vào formatter JavaScript của UI5, khiến cùng một quy tắc cho kết quả khác khi gọi RAP API trực tiếp hoặc mở ứng dụng từ giao diện.
Một component SAPUI5 lưu trạng thái tạm trong biến toàn cục của trang, khiến người dùng mở hai tab giao diện có thể nhìn thấy dữ liệu không phù hợp hoặc gặp lỗi khi reload.
Một ứng dụng UI5 có nhiều fragment dialog chứa control có cùng id được tạo lặp lại, khiến việc tìm control và thao tác mở lần thứ hai có thể xảy ra xung đột định danh.
Một nhóm tạo dialog trong controller mỗi lần nhấn nút nhưng không dọn lifecycle khi view bị hủy, khiến giao diện giữ nhiều control và sự kiện sau khi chuyển trang liên tục.
Một ứng dụng Fiori sử dụng routing qua manifest nhưng một route yêu cầu tham số chứng từ chưa được map đúng, khiến người dùng mở bookmark trực tiếp vào trang chi tiết gặp màn hình trống.
Một danh sách đơn mua hàng trong SAPUI5 cần dùng cùng URL sâu ở nhiều môi trường, nhưng nhóm hardcode hostname backend trong controller khiến app hoạt động ở dev rồi thất bại sau deploy.
Một ứng dụng Fiori đặt tất cả chuỗi tiếng Việt trực tiếp trong XML view thay vì sử dụng resource bundle, khiến bản dịch cho chi nhánh nước ngoài không được đưa vào quy trình phát hành.
Một bảng dữ liệu SAPUI5 hiển thị số tiền bằng chuỗi ghép tay với dấu phân tách cố định, khiến người dùng ở locale khác nhìn sai định dạng tiền tệ và số thập phân.
Một màn hình cập nhật chứng từ có nút Save nhưng không hiển thị busy state khi chờ server, khiến người dùng nhấn nhiều lần và tạo những thao tác trùng ở phía backend.
Một ứng dụng Fiori thực hiện batch OData nhiều thay đổi nhưng UI chỉ thông báo thao tác chung thành công, khiến người dùng không nhận được danh sách dòng bị validation từ chối.
Một form SAPUI5 hiển thị thông báo lỗi trong console thay vì gắn vào trường nhập và Message Manager, khiến người sử dụng không biết cách sửa dữ liệu không hợp lệ.
Một nhóm làm giao diện SAPUI5 có bảng chứa nhiều cột nhưng chọn loại table tối ưu desktop cho nhân viên dùng điện thoại, khiến các hành động chính bị che khuất trên màn hình nhỏ.
Một màn hình Fiori có vùng thao tác chỉ xuất hiện khi hover bằng chuột, khiến người dùng bàn phím và thiết bị cảm ứng không thể kích hoạt hành động xem chi tiết.
Một SAPUI5 application hiển thị biểu tượng chỉ để trang trí nhưng sử dụng text thay thế dài, khiến trình đọc màn hình lặp lại nội dung và làm quy trình thao tác chậm.
Một ứng dụng Fiori elements có trường chỉ đọc theo trạng thái nghiệp vụ nhưng annotation UI và behavior API không thống nhất, khiến giao diện cho phép nhập rồi nhận lỗi khi lưu.
Một nhóm muốn tùy biến giao diện của ứng dụng SAP Fiori chuẩn và cân nhắc sửa trực tiếp mã nguồn được cung cấp, khiến nguy cơ mất thay đổi khi SAP cập nhật phiên bản tăng cao.
Một ứng dụng SAPUI5 dùng thư viện kiểm thử mock server để phát triển giao diện nhưng bộ dữ liệu mock không có trường hợp lỗi, khiến màn hình không xử lý được response lỗi thực từ RAP service.
Một nhân viên tạo chứng từ ở Fiori rồi mở app khác trong cùng launchpad nhưng điều hướng không truyền đúng business object ID, khiến người nhận phải tìm lại hồ sơ bằng tay.
Một ứng dụng Fiori chạy đúng khi mở URL riêng nhưng không xuất hiện cho người dùng trên SAP Fiori launchpad, vì nhóm chưa thống nhất cấu hình nội dung, role và quyền truy cập ứng dụng.
Một màn hình báo cáo dùng OData trả hơn mười nghìn dòng, nhưng frontend tải toàn bộ rồi mới lọc và sắp xếp trong JavaScript, khiến thời gian mở trang tăng rõ rệt trên kết nối chậm.
Một nhóm cập nhật SAPUI5 dependencies và phiên bản thư viện nhưng một extension controller dựa vào hành vi nội bộ không được bảo đảm, khiến vài tương tác cũ thất bại sau build mới.
Một ứng dụng mở rộng SAP BTP cần đọc thông tin khách hàng từ SAP S/4HANA qua OData nhưng developer hardcode URL và thông tin đăng nhập trong mã nguồn, khiến việc chuyển giữa môi trường và xoay khóa gặp rủi ro bảo mật.
Một dịch vụ chạy trên SAP BTP Cloud Foundry muốn gọi API SAP S/4HANA nằm trong mạng nội bộ, nhưng hệ thống chưa có đường kết nối được cấu hình nên request chỉ thành công khi chạy trên máy VPN của lập trình viên.
Một nhóm tạo destination trên SAP BTP trỏ tới backend đúng địa chỉ nhưng chọn cơ chế xác thực không khớp với dịch vụ S/4HANA, khiến API trả 401 dù URL và payload đều hợp lệ.
Một ứng dụng cần gọi OData với danh tính người dùng cuối nhưng connector đang dùng tài khoản kỹ thuật chung, khiến backend không áp dụng quyền xem dữ liệu theo từng nhân viên như yêu cầu.
Một hệ thống mở rộng BTP dùng dịch vụ identity để xác thực, nhưng các role collection chưa được gán cho nhóm người dùng thực tế nên họ đăng nhập được mà không thể thực hiện chức năng nghiệp vụ.
Một dịch vụ tích hợp nhận token hợp lệ nhưng chỉ kiểm tra chữ ký mà bỏ qua audience hoặc scope, khiến API tùy biến có nguy cơ chấp nhận token không dành cho chức năng được gọi.
Một web application SAPUI5 trên BTP gọi API riêng bằng URL trực tiếp từ trình duyệt và gặp lỗi CORS, khiến nhóm cân nhắc định tuyến qua app router và phân biệt client-side với server-side integration.
Một hệ thống đưa UI5 app lên HTML5 Application Repository nhưng manifest vẫn trỏ tới backend ở localhost, khiến ứng dụng mở được từ SAP Build Work Zone mà mọi request nghiệp vụ đều thất bại.
Một dự án dùng SAP Integration Suite để chuyển dữ liệu giữa hệ thống ERP và CRM, nhưng payload phía nguồn đổi tên một trường mà luồng mapping không kiểm tra version nên dữ liệu đơn hàng bị mất trường bắt buộc.
Một luồng tích hợp xử lý thông điệp từ nhiều hệ thống có định dạng khác nhau nhưng không ghi ID tương quan, khiến khi một bản ghi sai dữ liệu nhóm vận hành không thể lần theo đường chuyển đổi qua các bước.
Một middleware trên BTP tự retry mọi response HTTP lỗi, kể cả lỗi validation 400, khiến số request lỗi tăng và dịch vụ đích bị quá tải dù dữ liệu nguồn chưa được sửa.
Một integration flow gửi lệnh tạo nhà cung cấp rồi timeout trước khi nhận response, khiến lần retry tạo đối tượng trùng vì không có cơ chế idempotency hoặc tìm đối tượng đã tạo.
Một API OData trả tập dữ liệu theo từng trang có nextLink nhưng client chỉ đọc kết quả đầu tiên, khiến báo cáo BTP thiếu nhiều đơn hàng khi số bản ghi vượt giới hạn một response.
Một ứng dụng gọi API S/4HANA thường xuyên nhưng luôn lấy mọi trường và mọi bản ghi rồi lọc tại BTP, khiến băng thông và thời gian trả dữ liệu tăng mạnh so với truy vấn có điều kiện.
Một service mở rộng dùng OData query options để lọc theo ngày nhưng tự ghép chuỗi truy vấn từ input của client, khiến một số ký tự đặc biệt làm bộ lọc bị diễn giải khác dự kiến.
Một ứng dụng BTP gửi nhiều cập nhật OData cùng lúc nhưng không xử lý ETag hoặc trạng thái tiền điều kiện, khiến nhân viên vô tình ghi đè thay đổi vừa được người khác thực hiện.
Một luồng tích hợp nhận HTTP 429 từ API SAP nhưng retry ngay lập tức trên hàng nghìn message, khiến giới hạn lưu lượng tiếp tục bị vượt ngay cả khi hệ thống đã giảm tải.
Một nhóm muốn truyền dữ liệu giá bán mới gần thời gian thực qua event-driven architecture nhưng chỉ có batch API định kỳ, khiến độ trễ cập nhật ở hệ thống nhận không đáp ứng mục tiêu kinh doanh.
Một dịch vụ nhận sự kiện từ SAP qua event broker rồi xử lý lỗi sau khi ghi một phần dữ liệu, khiến message được phát lại và tạo bản ghi trùng khi consumer không lưu trạng thái đã xử lý.
Một hệ thống phát sự kiện BusinessPartnerChanged sau giao dịch nhưng dịch vụ BTP nhận được trước khi bản sao dữ liệu có thể đọc đủ thông tin mới, khiến bước làm giàu dữ liệu thất bại không thường xuyên.
Một nhóm dùng SAP Event Mesh để tách các dịch vụ nhưng thiết kế queue không có luồng xử lý message lỗi lâu dài, khiến cùng một event liên tục retry và chặn các message khác.
Một bên tích hợp yêu cầu phản hồi đồng bộ tức thì trong khi SAP backend có thao tác nền kéo dài, khiến ứng dụng BTP giữ kết nối đến hết timeout thay vì quản lý trạng thái công việc rõ ràng.
Một luồng SAP Integration Suite chuyển đổi tiền tệ và ngày giờ nhưng không lưu quy tắc làm tròn và múi giờ nguồn, khiến hệ thống nhận báo số tiền và ngày chứng từ khác SAP gốc.
Một ứng dụng side-by-side trên BTP có cơ sở dữ liệu riêng để lưu dữ liệu bổ sung, nhưng nhóm sao chép toàn bộ thông tin nhạy cảm từ S/4HANA sang đó mà chưa xác định mục đích và thời hạn lưu trữ.
Một dịch vụ trên BTP gọi đồng thời ba API nghiệp vụ ở S/4HANA và một API gặp sự cố, khiến người dùng nhận phản hồi thiếu dữ liệu mà không biết phần nào là kết quả tạm hay lỗi.
Một nhóm phát hành phiên bản mới của API tích hợp nhưng đổi tên trường bắt buộc trên response mà không quản lý hợp đồng với client cũ, khiến các ứng dụng Fiori đang hoạt động không parse được dữ liệu.
Một ứng dụng phụ thuộc API tiêu chuẩn SAP trong hệ thống khách hàng nhưng chưa kiểm tra API có được cung cấp trong phiên bản và edition cụ thể, khiến giải pháp chạy ở một tenant mà lỗi ở tenant khác.
Một dịch vụ BTP phải truy cập hệ thống nội bộ qua Cloud Connector nhưng cấu hình resource path chỉ cấp quyền quá rộng, khiến phạm vi tài nguyên được phơi ra lớn hơn nhu cầu của ứng dụng.
Một doanh nghiệp cần mở rộng quy trình thông báo phê duyệt bằng sự kiện nhưng đội ngũ chưa xác định phía nào là nguồn dữ liệu chuẩn, khiến hai hệ thống SAP và BTP cùng phát sinh trạng thái phê duyệt xung đột.
Một ứng dụng BTP cung cấp nhiều chức năng cho các đơn vị độc lập nhưng dùng cùng dữ liệu và cấu hình kết nối cho tất cả tenant, khiến khả năng phân tách danh tính và dữ liệu không đáp ứng yêu cầu đa thuê.
Một nhóm triển khai RAP business object đã kiểm thử bằng tay trên Fiori nhưng không có ABAP Unit cho các quy tắc nghiệp vụ, khiến bản sửa nhỏ ở determination làm sai dữ liệu chứng từ mà pipeline vẫn báo thành công.
Một lớp ABAP tùy biến đọc trực tiếp dữ liệu thật trong phương thức cần test, khiến bài ABAP Unit phụ thuộc trạng thái database của từng môi trường và chạy không ổn định khi dữ liệu thay đổi.
Một nhóm muốn kiểm thử RAP validation bằng nhiều trường hợp sai đầu vào nhưng chỉ tạo bản ghi qua giao diện Fiori, khiến mỗi lần chạy lại tốn công và khó xác minh thông điệp lỗi ở cấp business object.
Một dịch vụ RAP có kiểm tra quyền theo từng công ty, nhưng test chỉ dùng tài khoản kỹ thuật toàn quyền khiến lỗi lộ dữ liệu giữa các tổ chức không được phát hiện trước khi deploy.
Một dự án có nhiều CDS view chứa logic tính toán doanh thu nhưng kiểm thử chỉ đối chiếu dữ liệu trả từ một report, khiến thay đổi join hoặc filter ở CDS khác không có bài test bảo vệ.
Một ứng dụng SAPUI5 có controller tùy biến phức tạp nhưng không có unit test cho formatter và xử lý sự kiện, khiến sau khi refactor một nhánh hiếm của form không hiển thị lỗi validation.
Một nhóm viết OPA test cho Fiori nhưng dùng selector phụ thuộc ID sinh ngẫu nhiên, khiến bài test giao diện thất bại sau mỗi thay đổi nhỏ dù quy trình người dùng vẫn hoạt động bình thường.
Một ứng dụng Fiori elements thay đổi metadata và annotations từ RAP backend nhưng không chạy kiểm thử hợp đồng OData, khiến trường bắt buộc ở frontend không còn ánh xạ tới thuộc tính được expose.
Một nhóm xây mock response cố định cho SAP S/4HANA API và không cập nhật khi backend nâng phiên bản, khiến ứng dụng BTP vượt qua tất cả unit test nhưng gặp lỗi parse với dữ liệu thực.
Một pipeline CI chỉ kiểm tra build TypeScript và SAPUI5 nhưng không chạy kiểm tra ABAP Cloud hoặc ATC, khiến mở rộng có phụ thuộc API không phát hành được chuyển tới môi trường kiểm thử.
Một hệ thống yêu cầu kiểm tra clean core trước mỗi release, nhưng nhóm bỏ qua các finding ATC theo danh sách miễn trừ không có thời hạn, khiến các phụ thuộc rủi ro tồn tại nhiều bản phát hành.
Một dự án chứa nhiều ABAP package và RAP service trong các transport khác nhau, nhưng thứ tự đưa transport lên môi trường đích không được kiểm soát, khiến service binding được kích hoạt trước đối tượng phụ thuộc.
Một nhóm quản lý ứng dụng side-by-side trên Cloud Foundry và UI5 app bằng hai pipeline khác nhau, nhưng không đồng bộ version API, khiến giao diện mới gọi backend cũ trong khoảng thời gian rolling deploy.
Một bộ đóng gói extension thành multi-target application có module và resource phụ thuộc, nhưng manifest trỏ sai service instance của environment production khiến app khởi động mà không truy cập được destination.
Một dự án deploy lên SAP BTP subaccount mới nhưng chưa cấp entitlement cho dịch vụ cần thiết, khiến CI/CD chỉ thất bại ở bước tạo service instance dù mã ứng dụng đã được kiểm thử đầy đủ.
Một nhóm sao chép environment variables từ tài khoản thử nghiệm vào production, khiến URL backend và cấu hình xác thực trỏ về hệ thống sandbox trong khi người dùng tưởng đang cập nhật dữ liệu thật.
Một ứng dụng SAPUI5 được deploy và hoạt động khi mở URL riêng nhưng không hiện trong SAP Build Work Zone, khiến nhóm phải rà soát cấu hình nội dung, role collection và quyền truy cập theo người dùng.
Một dịch vụ tích hợp BTP lưu mật khẩu kết nối ERP trong file cấu hình của repository, khiến việc rotate secret và hạn chế quyền truy cập vào môi trường chạy không được quản lý đầy đủ.
Một hệ thống cần truy cập dữ liệu khách hàng từ nhiều SAP landscape nhưng dùng chung một destination name và credentials theo môi trường, khiến công việc test có thể tác động nhầm vào dữ liệu production.
Một nhóm triển khai microservice BTP có nhiều replica nhưng dùng bộ nhớ trong process để lưu trạng thái phê duyệt đang chờ, khiến request chuyển sang replica khác không tìm thấy quy trình trước đó.
Một ứng dụng SAP trên BTP thường xuyên gọi backend S/4HANA và gặp thời gian chờ cao, nhưng log chỉ ghi status HTTP tổng thể mà không lưu correlation ID để kết nối sự kiện giữa hai hệ thống.
Một hệ thống SAP Integration Suite xử lý hàng nghìn thông điệp mỗi giờ nhưng không có cảnh báo cho dead-letter queue, khiến bản ghi lỗi tồn tại nhiều ngày trước khi nghiệp vụ phát hiện dữ liệu bị thiếu.
Một API RAP trả lỗi 500 ở production nhưng đội vận hành không thể truy ra trace và thông điệp ABAP phía server, khiến chỉ có hình chụp màn hình của người dùng làm bằng chứng điều tra.
Một ứng dụng BTP được scale tăng replica khi tải cao nhưng connection pool của từng replica cũng tăng cùng lúc, khiến tổng số kết nối tới SAP backend vượt quota và tạo chuỗi lỗi timeout.
Một nhóm đánh dấu health check ứng dụng thành công nếu process còn chạy, dù destination hoặc backend S/4HANA không sẵn sàng, khiến router tiếp tục phân phối request vào instance không thực hiện được nghiệp vụ.
Một dịch vụ SAP BTP đang xử lý thông điệp nền khi phiên bản mới được deploy, nhưng không có cơ chế dừng nhận việc và hoàn tất công việc đang chạy, khiến một phần dữ liệu bị xử lý dở.
Một doanh nghiệp đặt mục tiêu phục hồi ứng dụng mở rộng sau sự cố vùng BTP nhưng chỉ sao lưu code mà không có kế hoạch tái tạo service bindings, destinations và dữ liệu tùy biến.
Một dự án SAP xử lý dữ liệu cá nhân trong bảng custom và log ứng dụng, nhưng không xác định chính sách lưu giữ và xóa dữ liệu khi yêu cầu của khách hàng thay đổi.
Một nhóm nâng phiên bản SAPUI5 và ABAP backend cùng lúc ngay trước kỳ quyết toán nhưng không có kế hoạch rollback dữ liệu và hợp đồng API, khiến việc khôi phục khi có lỗi trở nên phức tạp.
Một đội SAP dự định mở rộng solution sang nhiều công ty con nhưng không có checklist phân quyền, edition, released APIs, locale và tenant configuration, khiến mỗi lần triển khai lại xuất hiện lỗi tích hợp khác nhau.
