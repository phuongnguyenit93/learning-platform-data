Một phòng tài chính muốn xây dashboard lợi nhuận từ chứng từ SAP nhưng các bên hiểu doanh thu theo những mốc khác nhau; bạn sẽ chốt định nghĩa chỉ tiêu và nguồn chứng từ như thế nào?
Một báo cáo quản trị có doanh số theo ngày nhưng nhóm nghiệp vụ đang dùng ngày chứng từ, ngày ghi sổ và ngày tạo hệ thống lẫn nhau; bạn sẽ xác định trục thời gian chuẩn ra sao?
Một bảng tổng hợp bán hàng lấy trực tiếp từ dòng hóa đơn và bị nhân số tiền khi nối thêm dữ liệu giao hàng nhiều dòng; bạn sẽ xác định grain và khóa join như thế nào?
Một chỉ tiêu số lượng đơn hàng đếm dòng chứng từ thay vì số chứng từ duy nhất, khiến số liệu tăng khi đơn có nhiều mặt hàng; bạn sẽ định nghĩa phép đếm và kiểm chứng ra sao?
Một hệ thống SAP có nhiều company code và controlling area, nhưng báo cáo hợp nhất đang coi mọi đơn vị tổ chức là cùng cấp; bạn sẽ thiết kế ánh xạ tổ chức và phạm vi dữ liệu như thế nào?
Một tập đoàn dùng nhiều ledger cho các nguyên tắc kế toán khác nhau, nhưng dashboard chỉ lọc company code rồi cộng mọi bút toán; bạn sẽ làm rõ ledger và quy tắc báo cáo ra sao?
Một báo cáo chi phí lấy dữ liệu kế toán sau khi chuyển đổi sang S/4HANA, nhưng team chưa phân biệt Universal Journal với nguồn nghiệp vụ liên quan; bạn sẽ xác định nguồn đáng tin như thế nào?
Một yêu cầu báo cáo từ ACDOCA dùng số dư theo tài khoản nhưng kết quả không khớp báo cáo FI tiêu chuẩn do thiếu các chiều hạch toán; bạn sẽ xác định bộ lọc và hạt dữ liệu ra sao?
Một cuộc kiểm toán yêu cầu đi từ một ô tổng chi phí trên dashboard tới từng chứng từ kế toán đã hạch toán; bạn sẽ thiết kế khóa truy vết và đường drill-through như thế nào?
Một nhân viên đối soát chỉ có mã chứng từ nhưng số này trùng giữa các company code và năm tài chính; bạn sẽ xác định bộ khóa định danh đầy đủ như thế nào?
Một báo cáo mua hàng cộng cả đơn đặt hàng, phiếu nhập kho và hóa đơn nhà cung cấp, khiến giá trị cam kết bị tính thành chi phí nhiều lần; bạn sẽ phân biệt các mốc nghiệp vụ ra sao?
Một đơn mua hàng được giao và xuất hóa đơn từng phần qua nhiều lần, khiến bảng tổng hợp báo thiếu số còn mở; bạn sẽ thiết kế phép đối chiếu giữa các dòng tài liệu như thế nào?
Một báo cáo tồn kho đang tổng hợp số lượng từ chứng từ dịch chuyển vật tư mà không tính điều chỉnh hoặc hủy, làm số tồn khác hệ thống nguồn; bạn sẽ xây logic số dư như thế nào?
Một kho có nhiều đơn vị tính như thùng, chiếc và kilôgam, nhưng nhóm BI cộng trực tiếp tất cả quantity thành một cột; bạn sẽ thiết kế quy đổi và kiểm tra tính hợp lệ ra sao?
Một dashboard doanh thu lấy cả sales order và billing document để tăng độ bao phủ, nhưng người dùng cho rằng tất cả đều là doanh thu đã ghi nhận; bạn sẽ xác định trạng thái nghiệp vụ ra sao?
Một đơn hàng bị trả lại sau khi hóa đơn đã phát hành, nhưng dashboard doanh số không phản ánh chứng từ hoàn hoặc hủy; bạn sẽ mô hình hóa dấu và quan hệ chứng từ như thế nào?
Một báo cáo công nợ khách hàng bỏ qua thời hạn thanh toán và các khoản đã bù trừ, khiến tuổi nợ lệch so với FI; bạn sẽ thiết kế điểm chốt và logic aging ra sao?
Một báo cáo doanh thu muốn so sánh kỳ đóng sổ và dữ liệu realtime, nhưng các chứng từ bổ sung sau ngày chốt làm kỳ trước thay đổi; bạn sẽ thiết kế snapshot và chính sách hồi tố thế nào?
Một công ty áp dụng năm tài chính không trùng năm dương lịch, nhưng mọi dashboard nhóm số liệu theo tháng calendar; bạn sẽ xử lý fiscal year variant và kỳ kế toán ra sao?
Một đơn vị muốn tính chi phí theo profit center tại thời điểm hạch toán, nhưng master data hiện tại đã đổi tổ chức nhiều lần; bạn sẽ chọn chiến lược lịch sử hóa chiều phân tích như thế nào?
Một khách hàng được hợp nhất từ nhiều business partner sau khi dữ liệu đã ghi nhận, khiến số liệu lịch sử bị chia theo nhiều mã; bạn sẽ xây quy tắc định danh và đối soát ra sao?
Một báo cáo vật tư phân tích theo nhóm sản phẩm hiện tại nhưng nghiệp vụ yêu cầu thấy nhóm có hiệu lực vào ngày giao dịch; bạn sẽ thiết kế bảng mapping theo thời gian như thế nào?
Một dashboard về lợi nhuận dùng nhiều loại tiền tệ trong SAP nhưng chỉ hiển thị một ký hiệu tiền và cộng trực tiếp amount; bạn sẽ xác định currency key và phương pháp chuyển đổi như thế nào?
Một báo cáo hiển thị đồng thời transaction currency và company code currency, nhưng người dùng không hiểu vì sao số tiền chênh lệch; bạn sẽ thiết kế chú thích và kiểm tra tỷ giá ra sao?
Một quy trình quy đổi tiền dùng tỷ giá cuối tháng cho toàn bộ giao dịch, trong khi hệ thống nguồn áp dụng tỷ giá theo loại và ngày khác; bạn sẽ xác minh quy tắc chuyển đổi thế nào?
Một dataset cộng doanh thu theo customer nhưng một số số tiền mang dấu đảo do credit memo và reversal, khiến kết quả cao bất thường; bạn sẽ định nghĩa dấu và tổng hợp ra sao?
Một báo cáo KPI có cả giá trị đầu kỳ, biến động trong kỳ và cuối kỳ, nhưng nhóm cộng cả ba thành doanh số tháng; bạn sẽ xác định tính cộng được của từng measure như thế nào?
Một phòng vận hành muốn tính tỷ lệ giao hàng đúng hạn trên dữ liệu đơn, nhưng một đơn có nhiều lần giao và nhiều ngày hẹn; bạn sẽ chốt đơn vị đo cùng mẫu số ra sao?
Một bộ báo cáo SAP cần kết hợp purchase order, goods receipt và invoice, nhưng tài liệu chứng từ có quan hệ một-nhiều ở nhiều bước; bạn sẽ thiết kế mô hình tránh nhân bản measure như thế nào?
Một sản phẩm dữ liệu công bố tổng chi phí theo cost center nhưng người dùng muốn xem thêm nhà cung cấp, khiến số liệu đổi grain; bạn sẽ đánh giá tính hợp lệ của chiều drill-down như thế nào?
Một pipeline báo cáo cần đưa số liệu từ nhiều client hoặc tenant SAP, nhưng mã chứng từ giữa nguồn trùng nhau; bạn sẽ thiết kế định danh nguồn và ranh giới cách ly như thế nào?
Một nhóm nhận yêu cầu báo cáo tổng hợp mà chưa biết kết quả cần cập nhật từng giờ hay từng ngày; bạn sẽ xác định latency, SLA và mức chấp nhận sai lệch ra sao?
Một chỉ tiêu báo cáo được định nghĩa bằng công thức Excel riêng của từng phòng ban, khiến các phiên bản có kết quả khác nhau; bạn sẽ thống nhất semantic definition và quyền phê duyệt như thế nào?
Một chủ sở hữu báo cáo muốn giữ cả số liệu hạch toán thực tế và kế hoạch, nhưng người đọc không biết đâu là dữ liệu xác nhận hay dự kiến; bạn sẽ thiết kế phân loại và metadata ra sao?
Một nhóm chọn CDS view có sẵn trong S/4HANA để làm nguồn BI, nhưng chưa kiểm tra đó là giao diện được hỗ trợ dùng ngoài ứng dụng; bạn sẽ đánh giá độ ổn định và hợp đồng dữ liệu như thế nào?
Một lập trình viên viết CDS đọc thẳng bảng nghiệp vụ vì nhanh, nhưng team muốn giữ logic chuẩn của SAP trong lớp mô hình; bạn sẽ cân nhắc VDM và nguồn tái sử dụng như thế nào?
Một dự án có nhiều CDS basic và composite view, nhưng consumer view đang lặp logic join và tính toán ở mỗi báo cáo; bạn sẽ tổ chức các lớp và trách nhiệm của từng view ra sao?
Một CDS dùng association tới danh mục vật tư, nhưng khai báo cardinality không phản ánh dữ liệu thực khiến kết quả join và phép đếm khó dự đoán; bạn sẽ kiểm tra ràng buộc như thế nào?
Một view CDS nối bảng chứng từ với văn bản mô tả đa ngôn ngữ, khiến mỗi dòng bị nhân theo số ngôn ngữ; bạn sẽ thiết kế bộ lọc language và kiểm tra kết quả ra sao?
Một mô hình CDS có trường amount nhưng thiếu ngữ cảnh currency nên lớp báo cáo hiển thị các số tiền như cùng một đơn vị; bạn sẽ định nghĩa semantic annotation và đo kiểm ra sao?
Một nguồn CDS có quantity theo đơn vị khác nhau nhưng báo cáo SAC dùng tổng đơn thuần, khiến measure sai; bạn sẽ thiết kế thuộc tính unit và quy tắc tổng hợp thế nào?
Một đội muốn CDS analytical query hiển thị measure đã tính, nhưng công thức chỉ đúng ở cấp dòng và sai khi tổng hợp theo năm; bạn sẽ phân tích ngữ nghĩa phép tính và aggregation ra sao?
Một báo cáo tính average price bằng tổng tiền chia tổng số lượng nhưng view lại lấy trung bình các giá dòng, khiến cấp tổng khác nguồn; bạn sẽ phân biệt calculated measure và aggregation ra sao?
Một truy vấn CDS có chỉ tiêu tồn kho tại cuối tháng và người dùng cộng các giá trị tháng thành tổng năm, khiến kết quả vô nghĩa; bạn sẽ thiết kế exception aggregation theo thời gian như thế nào?
Một CDS cần nhận tham số kỳ tài chính và company code nhưng người dùng không truyền đủ khi khai thác qua công cụ báo cáo; bạn sẽ đánh giá hợp đồng parameter và cách công bố ra sao?
Một CDS có trường ngày giờ UTC và consumer hiển thị theo múi giờ công ty, nhưng ngày giao dịch cuối kỳ bị chuyển sang hôm sau; bạn sẽ xác định conversion boundary và kiểm thử ra sao?
Một dịch vụ phân tích cần đọc CDS từ bên ngoài hệ thống, nhưng nhóm chưa phân biệt cách expose qua OData với cơ chế extraction; bạn sẽ chọn giao diện phù hợp nhu cầu như thế nào?
Một view CDS được sửa thêm trường, nhưng consumer BW và Datasphere không tự cập nhật metadata như dự kiến; bạn sẽ tổ chức kiểm soát thay đổi schema và kiểm thử tác động ra sao?
Một nhà phân tích cần xem dữ liệu CDS theo quyền người dùng SAP, nhưng thử bằng tài khoản kỹ thuật có quyền rộng nên kết quả trông hợp lệ; bạn sẽ kiểm tra DCL và cách chạy dưới từng vai trò như thế nào?
Một CDS dùng access control dựa trên tổ chức, nhưng sau khi truyền dữ liệu tới kho ngoài thì người dùng vẫn thấy bản ghi bị giới hạn ở nguồn; bạn sẽ đánh giá việc duy trì phân quyền end-to-end ra sao?
Một báo cáo CDS trả kết quả khác giữa môi trường DEV và PROD do phiên bản view và extension khác nhau; bạn sẽ xây kiểm thử và quản lý vận chuyển nội dung như thế nào?
Một pipeline cần lấy thay đổi dữ liệu CDS thay vì full load mỗi giờ, nhưng nguồn chưa xác định cơ chế delta thích hợp; bạn sẽ đánh giá extraction annotation và khả năng nguồn hỗ trợ ra sao?
Một đợt trích xuất từ CDS có nhiều cập nhật và hủy chứng từ, nhưng job chỉ append hàng mới khiến kho đích lưu bản ghi lỗi thời; bạn sẽ thiết kế xử lý delta và replay như thế nào?
Một dữ liệu nguồn có trường timestamp cập nhật, nhưng vài chỉnh sửa nghiệp vụ không làm thay đổi trường đó, khiến incremental load bỏ sót; bạn sẽ xác minh cam kết delta của nguồn ra sao?
Một tác vụ trích xuất CDS bị ngắt giữa chừng sau khi đích đã nhận một phần batch, nhưng checkpoint lại tiến tới cuối batch; bạn sẽ thiết kế replay và idempotency như thế nào?
Một nhóm dùng CDS analytical query để lấy nhiều triệu dòng chi tiết qua API, khiến thời gian phản hồi không đáp ứng; bạn sẽ đánh giá lựa chọn extraction view và hạt dữ liệu như thế nào?
Một lập trình viên thêm trường mô tả nhạy cảm vào CDS dùng chung, khiến nhiều consumer vô tình nhìn thấy dữ liệu ngoài phạm vi; bạn sẽ thiết kế review và thử quyền truy cập thế nào?
Một CDS có association lồng sâu qua nhiều bảng, query rất chậm khi thêm thuộc tính mô tả; bạn sẽ phân tích execution plan và chiến lược giảm join ra sao?
Một báo cáo SAP trả số tiền khác khi lọc theo đơn vị tổ chức vì phép tính đặt ở lớp CDS khác với lớp SAC; bạn sẽ xác định lớp chịu trách nhiệm measure và kiểm thử nhất quán như thế nào?
Một dự án cần mở rộng CDS chuẩn bằng trường tùy biến nhưng không muốn sửa trực tiếp artifact của SAP, gây khó nâng cấp; bạn sẽ đánh giá cơ chế extension được hỗ trợ ra sao?
Một nguồn S/4HANA thay đổi business logic sau nâng cấp và mô hình dữ liệu dựa vào trường kỹ thuật cũ, khiến BI sai mà không lỗi; bạn sẽ thiết kế kiểm thử hợp đồng nguồn như thế nào?
Một báo cáo từ CDS cần tái dựng trạng thái chứng từ ở ngày chốt quá khứ, nhưng view đang trả trạng thái hiện tại; bạn sẽ xác định khả năng time travel và dữ liệu lưu lịch sử ra sao?
Một nhóm cần đưa dữ liệu S/4HANA sang SAP Datasphere nhưng không biết nên dùng kết nối trực tiếp hay sao chép vào storage; bạn sẽ đánh giá độ trễ, tải nguồn và nhu cầu xử lý như thế nào?
Một workspace Datasphere đang tạo connection bằng tài khoản kỹ thuật dùng chung, nhưng sau này cần biết ai truy cập dữ liệu nhạy cảm; bạn sẽ thiết kế quyền và audit ở các lớp như thế nào?
Một team muốn chia khu vực dữ liệu tài chính và bán hàng trong Datasphere nhưng mọi mô hình nằm chung một space, khiến khó quản trị; bạn sẽ tổ chức spaces và ownership như thế nào?
Một data product cần được tái sử dụng giữa các nhóm Datasphere có quyền khác nhau, nhưng hiện mọi người copy nguyên bảng vào space riêng; bạn sẽ thiết kế chia sẻ có kiểm soát ra sao?
Một mô hình Datasphere dùng remote table liên kết nguồn trực tiếp nhưng báo cáo peak hour làm chậm giao dịch SAP; bạn sẽ đánh giá remote access và persistence khi nào như thế nào?
Một dự án chọn replication cho toàn bộ bảng vì muốn nhanh, nhưng lịch cập nhật và chi phí lưu trữ tăng vượt dự toán; bạn sẽ thiết kế tiêu chí chọn dữ liệu cần nhân bản ra sao?
Một pipeline Datasphere có data flow nối nhiều nguồn nhưng khi load lại bản ghi cũ thì số dòng tăng gấp đôi; bạn sẽ xác định khóa, upsert và chiến lược làm mới như thế nào?
Một bảng đích Datasphere có thể bị thay đổi cấu trúc từ nguồn SAP, khiến data flow chạy lỗi sau một release; bạn sẽ thiết kế schema monitoring và quy trình tương thích như thế nào?
Một dự án đặt transform trong nhiều data flow lặp đi lặp lại, dẫn tới business logic khác nhau giữa các domain; bạn sẽ xây semantic layer và thành phần tái sử dụng ra sao?
Một mô hình Datasphere đang join thông tin đơn hàng với trạng thái giao hàng nhưng join cardinality không được kiểm soát, khiến tổng giá trị tăng; bạn sẽ phân tích grain và phép join như thế nào?
Một chuyên viên muốn tạo analytical model trong Datasphere nhưng bảng nguồn chỉ có các con số không kèm unit, currency hoặc chiều thời gian; bạn sẽ bổ sung semantics và kiểm chứng ra sao?
Một data model có phân cấp tổ chức thay đổi từng năm, nhưng người dùng muốn drill-down theo cấu trúc có hiệu lực trong kỳ báo cáo; bạn sẽ xây hierarchy và lịch sử hóa như thế nào?
Một báo cáo Datasphere dùng chiều khu vực được suy ra từ địa chỉ hiện tại, nhưng lịch sử bán hàng cần khu vực tại thời điểm giao dịch; bạn sẽ thiết kế logic mapping temporal như thế nào?
Một dự án tính KPI ở Datasphere rồi lại tính công thức khác trong SAC, khiến tổng theo tháng không khớp; bạn sẽ quyết định vị trí định nghĩa measure và quản trị phiên bản ra sao?
Một team chia sẻ view dữ liệu nhạy cảm từ một space sang space khác, nhưng cấp quyền rộng ở bên nhận làm mất nguyên tắc least privilege; bạn sẽ kiểm tra quyền xuyên không gian ra sao?
Một bộ báo cáo yêu cầu lọc dữ liệu theo công ty của từng người trong Datasphere, nhưng view chia sẻ không áp dụng cùng quy tắc; bạn sẽ xác định analytic privilege và thử quyền như thế nào?
Một quản trị viên cần phân quyền người dùng xem dữ liệu, người phát triển model và người quản lý connection, nhưng nhóm đang dùng một role quá rộng; bạn sẽ phân tách trách nhiệm như thế nào?
Một bảng dữ liệu trong Datasphere chứa thông tin cá nhân chưa được che, nhưng số liệu tổng hợp lại được mở cho nhiều phòng ban; bạn sẽ thiết kế lớp masking hoặc tổng hợp phù hợp như thế nào?
Một truy vấn federation kết hợp nguồn SAP và ngoài SAP nhưng mỗi nguồn có độ trễ khác nhau, khiến snapshot không đồng nhất; bạn sẽ định nghĩa thời điểm chốt và consistency ra sao?
Một mô hình Datasphere có hai source cùng mã customer nhưng định nghĩa khóa khác nhau, khiến bản ghi bị ghép sai; bạn sẽ chuẩn hóa master key và kiểm tra chất lượng như thế nào?
Một data product Datasphere được dùng bởi nhiều consumer nhưng chưa có owner hoặc SLA, khiến thay đổi view làm hỏng dashboard của đơn vị khác; bạn sẽ thiết kế hợp đồng xuất bản ra sao?
Một tác vụ tải dữ liệu về Datasphere thành công kỹ thuật nhưng vài dòng bị loại vì kiểu số không tương thích, khiến báo cáo thiếu; bạn sẽ thiết kế kiểm soát reject và reconciliation như thế nào?
Một báo cáo lưu dữ liệu chi tiết lâu hơn quy định công ty do replication không có lịch hủy, khiến phát sinh rủi ro tuân thủ; bạn sẽ thiết kế retention và chứng minh việc xóa như thế nào?
Một team kết nối nhiều nguồn SAP vào Datasphere và cần biết chỉ tiêu nào xuất phát từ CDS nào để điều tra sai lệch; bạn sẽ thiết kế lineage và metadata có thể truy vết ra sao?
Một mô hình Datasphere được tạo bởi cá nhân rồi người đó rời dự án, khiến service account và lịch chạy không có chủ; bạn sẽ thiết kế bàn giao ownership và vận hành như thế nào?
Một bộ phân tích hiệu năng thấy query Datasphere chậm sau khi thêm nhiều text join và filter, nhưng nhóm định tăng tài nguyên trước khi đo; bạn sẽ thiết kế cách profiling và tối ưu như thế nào?
Một nhóm dùng BW/4HANA làm kho báo cáo hiện hữu và muốn bổ sung Datasphere, nhưng chưa rõ lớp nào giữ dữ liệu lịch sử đã chuẩn hóa; bạn sẽ phân chia trách nhiệm giữa hai nền tảng ra sao?
Một dự án BW/4HANA cần hợp nhất dữ liệu từ nhiều nguồn vào ADSO, nhưng các bản ghi delta đến sai thứ tự; bạn sẽ thiết kế khóa và cách xử lý activation như thế nào?
Một ADSO lưu fact giao dịch cần giữ lịch sử và phục vụ truy vấn nhanh, nhưng đội dự án chưa chốt loại mô hình lưu trữ; bạn sẽ xác định yêu cầu nghiệp vụ trước khi cấu hình ra sao?
Một mô hình BW dùng InfoObject cho customer nhưng nguồn master data thay đổi thuộc tính khu vực, khiến các báo cáo quá khứ diễn giải sai; bạn sẽ thiết kế thuộc tính thời gian như thế nào?
Một CompositeProvider kết hợp nhiều ADSO có measure cùng tên nhưng khác currency hoặc grain, khiến người dùng cộng nhầm trong query; bạn sẽ làm rõ semantics và rule kết hợp ra sao?
Một báo cáo BW query dùng restricted key figure nhưng filter ở consumer khác với filter của key figure, gây bất ngờ khi drill-down; bạn sẽ kiểm tra interaction của bộ lọc ra sao?
Một BW query dùng calculated key figure tính tỷ lệ lợi nhuận, nhưng tổng tỷ lệ lại không bằng tỷ lệ của tổng doanh thu; bạn sẽ định nghĩa công thức theo cấp aggregation ra sao?
Một quy trình BW dùng DTP từ nguồn delta nhưng request bị lỗi một phần và được chạy lại, khiến số record tải vào ADSO tăng; bạn sẽ thiết kế restart và xử lý duplicate như thế nào?
Một chuỗi xử lý BW chạy theo lịch nhưng bước nguồn đến muộn khiến target nhận dữ liệu thiếu dù process chain báo hoàn thành; bạn sẽ thiết kế dependency và control total như thế nào?
Một dự án muốn chuyển một số workload từ BW sang Datasphere, nhưng vẫn có query và authorization cũ cần tiếp tục hoạt động; bạn sẽ xây lộ trình chuyển đổi và kiểm thử song song ra sao?
Một nhóm xem SAP BW bridge như cách sao chép nguyên mọi đặc điểm BW vào môi trường mới mà không kiểm tra các giới hạn; bạn sẽ đánh giá yêu cầu và bằng chứng tương thích như thế nào?
Một nguồn BW có nhiều query phụ thuộc vào hierarchy và biến người dùng, nhưng sau khi chuyển sang semantic model mới kết quả khác; bạn sẽ lập mapping và đối chiếu như thế nào?
Một kho BW/4HANA có dữ liệu hoạt động tốt nhưng thời gian tải cuối ngày kéo dài vượt khung batch, khiến báo cáo hôm sau muộn; bạn sẽ phân tích DTP, transformation và process chain như thế nào?
Một nhóm muốn giảm dung lượng lịch sử BW bằng lưu trữ hoặc tiering, nhưng báo cáo pháp lý vẫn cần drill-down nhiều năm; bạn sẽ thiết kế chính sách lưu trữ và truy cập như thế nào?
Một mô hình BW không lưu source document ID ở hạt thấp nhất, khiến kiểm toán không thể đối chiếu về chứng từ SAP; bạn sẽ thiết kế lại provenance và kiểm thử đường truy vết ra sao?
Một kiến trúc dữ liệu định dùng SAP Business Data Cloud cùng các mô hình đã có, nhưng nhóm chưa biết những thành phần nào giữ nguồn sự thật; bạn sẽ xây bản đồ năng lực và trách nhiệm ra sao?
Một doanh nghiệp muốn công bố business data product cho phân tích đa phòng ban, nhưng các nhóm chưa thống nhất grain, refresh và owner; bạn sẽ định nghĩa hợp đồng sản phẩm dữ liệu như thế nào?
Một nhóm kết nối dữ liệu từ Business Data Cloud sang công cụ ML ngoài SAP nhưng chưa xét quyền xuất dữ liệu và chính sách cá nhân; bạn sẽ thiết kế kiểm soát truy cập và lineage như thế nào?
Một nhóm nghĩ Business Data Cloud tự loại bỏ mọi yêu cầu kiểm tra chất lượng vì dữ liệu đã được đóng gói thành sản phẩm, khiến báo cáo sai; bạn sẽ xây các lớp kiểm soát như thế nào?
Một dữ liệu tài chính được phân phối qua data product có trường nhạy cảm, trong khi nhóm tiêu thụ chỉ cần aggregate; bạn sẽ thiết kế nguyên tắc tối thiểu hóa dữ liệu như thế nào?
Một công ty dùng nhiều phiên bản cùng khái niệm 'net revenue' từ các domain khác nhau, khiến semantic layer bị phân mảnh; bạn sẽ xây quy tắc đặt tên, công thức và phê duyệt ra sao?
Một nhóm muốn so sánh báo cáo từ Business Data Cloud với BW cũ nhưng các hệ thống có lịch cập nhật khác nhau, khiến chênh lệch khó giải thích; bạn sẽ thiết kế điểm chốt so sánh như thế nào?
Một kiến trúc kết hợp dữ liệu SAP với dữ liệu ngoài SAP trong sản phẩm phân tích, nhưng danh mục thuật ngữ chưa có khóa dùng chung; bạn sẽ thiết kế mô hình master data alignment như thế nào?
Một sản phẩm dữ liệu SAP được nhiều bộ phận dùng trong kế hoạch, nhưng sau thay đổi schema một dashboard SAC hỏng mà không có thông báo; bạn sẽ quản lý version và dependency như thế nào?
Một dự án muốn khai thác metadata và lineage của sản phẩm dữ liệu để phục vụ kiểm toán, nhưng chỉ lưu tài liệu Word rời rạc; bạn sẽ xây quy trình cập nhật metadata có trách nhiệm như thế nào?
Một nhóm chọn báo cáo trực tiếp trong SAP Analytics Cloud từ mô hình nguồn nhưng chưa biết lựa chọn kết nối live hay import ảnh hưởng thế nào; bạn sẽ so sánh độ trễ, chức năng và bảo mật ra sao?
Một model SAC đang trộn dữ liệu kế hoạch và thực tế nhưng đơn vị tiền tệ của hai nguồn khác nhau, khiến biểu đồ variance sai; bạn sẽ thiết kế chuẩn hóa measure và currency như thế nào?
Một câu chuyện SAC hiển thị tổng doanh thu đúng ở cấp năm nhưng sai khi drill đến product vì dimension filter khác hai widget; bạn sẽ tìm khác biệt bộ lọc và dữ liệu thế nào?
Một báo cáo SAC dùng input control lọc theo company code nhưng một widget vẫn hiển thị toàn công ty do chưa gắn cùng nguồn lọc; bạn sẽ kiểm tra phạm vi áp dụng filter như thế nào?
Một dashboard SAC có nhiều biểu đồ từ hai model khác nhau, khiến filter chung theo khu vực không tác động giống nhau; bạn sẽ xác định mapping dimension và tương tác như thế nào?
Một mô hình SAC dùng hierarchy tổ chức nhưng dữ liệu nguồn đã thay đổi cấp quản lý, khiến drill-up sai ở kỳ trước; bạn sẽ quyết định version hierarchy và cách trình bày như thế nào?
Một dashboard yêu cầu hiển thị số dư cuối kỳ, nhưng SAC đang cộng các giá trị từng tháng thành tổng năm; bạn sẽ thiết kế measure bán cộng và xác minh tổng theo thời gian như thế nào?
Một báo cáo SAC cần hiển thị chênh lệch kế hoạch so với thực tế nhưng người dùng không thống nhất chênh lệch thuận lợi với chênh lệch bất lợi; bạn sẽ xác định dấu và format ra sao?
Một chỉ số KPI được format màu xanh khi tăng, nhưng với chi phí tăng là tình huống bất lợi; bạn sẽ thiết kế logic trạng thái phụ thuộc ngữ nghĩa measure như thế nào?
Một tổ chức muốn quản lý nhiều phiên bản kế hoạch như baseline, forecast và approved trong SAC, nhưng người dùng vô tình ghi đè phiên bản đã khóa; bạn sẽ thiết kế vòng đời version ra sao?
Một người lập kế hoạch nhập giá trị trực tiếp vào SAC nhưng dữ liệu chi tiết bị phân bổ xuống các cấp thấp không như mong muốn; bạn sẽ xác định cơ chế disaggregation và quy tắc nghiệp vụ ra sao?
Một quy trình lập kế hoạch chi phí dùng driver headcount và mức lương, nhưng các bộ phận áp dụng công thức riêng làm tổng không nhất quán; bạn sẽ thiết kế calculated planning logic như thế nào?
Một phiên kế hoạch SAC cần phân bổ chi phí dùng chung từ trung tâm sang cost center nhận, nhưng tổng trước và sau không cân; bạn sẽ kiểm tra allocation và quy tắc bảo toàn ra sao?
Một nhóm muốn dùng data action để tính lại forecast, nhưng thao tác chạy nhiều lần cho ra kết quả tăng dần do tính cộng lặp; bạn sẽ xây điều kiện idempotent và test như thế nào?
Một kế hoạch doanh thu được nhập ở quý rồi phân bổ về tháng, nhưng hệ thống dùng trọng số không phù hợp với mùa vụ; bạn sẽ thiết kế quy tắc phân phối và kiểm chứng như thế nào?
Một quá trình nhập kế hoạch SAC có nhiều người chỉnh cùng vùng dữ liệu, khiến giá trị cuối cùng phụ thuộc thứ tự thao tác; bạn sẽ quản lý quyền sửa, khóa và quy trình phê duyệt ra sao?
Một phòng ban muốn nộp bản kế hoạch rồi khóa chỉnh sửa, nhưng vai trò người tổng hợp vẫn cần ghi nhận điều chỉnh được kiểm toán; bạn sẽ thiết kế workflow và audit trail như thế nào?
Một tổ chức cần đồng bộ số thực tế từ SAP vào SAC thường xuyên nhưng tránh thay đổi dữ liệu kế hoạch đang chỉnh; bạn sẽ thiết kế vùng dữ liệu và lịch refresh như thế nào?
Một dashboard SAC chậm khi mở trên điện thoại vì nhiều widget tính toán ở mức chi tiết, khiến người dùng bỏ cuộc; bạn sẽ đo thời gian tải và tối ưu trải nghiệm như thế nào?
Một story SAC có số liệu bị trễ so với bảng gốc nhưng người dùng không biết last refresh, khiến tranh luận về độ đúng; bạn sẽ công bố timestamp và SLA cập nhật như thế nào?
Một nhóm định gửi hình chụp story SAC qua email cho mọi cấp quản lý, nhưng hình có dữ liệu chi tiết họ không có quyền xem trực tiếp; bạn sẽ thiết kế cơ chế phân phối an toàn ra sao?
Một chuyên viên muốn giải thích sự khác biệt của cùng KPI giữa story SAC và BW query, nhưng các lớp dùng filter và snapshot khác nhau; bạn sẽ xây đối chiếu từng tầng như thế nào?
Một ứng dụng SAC cần hiển thị số liệu theo phân cấp đơn vị kinh doanh nhưng người dùng có quyền xem một phần nhánh; bạn sẽ kiểm tra trải nghiệm filter và quyền trên hierarchy thế nào?
Một báo cáo SAC phục vụ quản lý có nhiều thiết kế chart đẹp nhưng tên chỉ tiêu không có đơn vị và ngày chốt, khiến quyết định sai; bạn sẽ thiết kế metadata hiển thị tối thiểu như thế nào?
Một nhóm thiết kế báo cáo theo vai trò tài chính và bán hàng nhưng cùng một story dùng chung mọi widget, gây phức tạp và dễ lộ dữ liệu; bạn sẽ phân chia model, story và role ra sao?
Một doanh nghiệp cần so sánh dự báo với kết quả thực tế sau cuối tháng, nhưng forecast cũ đã bị chỉnh sửa và không còn bản snapshot; bạn sẽ thiết kế lưu version và đo accuracy ra sao?
Một dự án định dùng AI dự báo trên dữ liệu SAP nhưng bộ dữ liệu huấn luyện chỉ chứa thông tin đã biết sau khi kỳ kết thúc, khiến kết quả quá lạc quan; bạn sẽ phát hiện leakage và thiết kế backtest như thế nào?
Một mô hình phân tích chi phí dùng dữ liệu ngoại lệ rất hiếm nhưng báo cáo tổng hợp đã loại các khoản nhỏ, khiến phát hiện bất thường kém; bạn sẽ cân nhắc grain đầu vào và kiểm thử ra sao?
Một chuyên viên cần xác minh nguồn của con số trong SAC nhưng dashboard không hiển thị lineage từ model tới CDS và chứng từ; bạn sẽ tổ chức drill-through hoặc tài liệu truy vết ra sao?
Một nhóm làm báo cáo tài chính dùng quyền người tạo kết nối để chạy mọi query, khiến người khác nhìn thấy dữ liệu ngoài company code của họ; bạn sẽ phân tích security propagation như thế nào?
Một chuyên viên SAP có quyền xem nhiều company code ở S/4HANA nhưng chỉ được xem một khu vực trong Datasphere, khiến tổng báo cáo khác giữa hai lớp; bạn sẽ xác định policy ưu tiên như thế nào?
Một hệ thống phân quyền CDS dùng DCL nhưng báo cáo tải dữ liệu bằng technical user rồi cache chung, khiến row-level security không còn đúng; bạn sẽ thiết kế kiểm tra và phân tách cache ra sao?
Một báo cáo SAC dùng live connection và một bản import cùng nội dung, nhưng quyền dữ liệu khác nhau giữa hai cách truy cập; bạn sẽ lập ma trận quyền xuyên lớp như thế nào?
Một người quản trị tạo analytic privilege theo tổ chức nhưng test chỉ dùng tài khoản admin, làm rò dữ liệu khi go-live; bạn sẽ xây bộ test bằng user có quyền hạn tối thiểu ra sao?
Một dashboard có filter company code ở UI nhưng API nguồn vẫn trả toàn bộ dữ liệu và client có thể bỏ filter, khiến rủi ro lộ thông tin; bạn sẽ thiết kế enforcement ở lớp nào như thế nào?
Một nhà phân tích có thể export dữ liệu chi tiết từ SAC dù được kỳ vọng chỉ xem chỉ tiêu tổng, khiến dữ liệu cá nhân bị tải về; bạn sẽ kiểm tra chính sách export và quyền truy cập ra sao?
Một nhóm tách quyền dev và vận hành nhưng developer có thể publish model lên production và thay đổi định nghĩa KPI không duyệt; bạn sẽ xây segregation of duties và phê duyệt ra sao?
Một report chứa dữ liệu lương nhân viên nhưng thành viên dự án chia sẻ link story với nhóm rộng, khiến cần xác định ai có thể truy cập; bạn sẽ kiểm tra quyền object và nguồn dữ liệu như thế nào?
Một sản phẩm dữ liệu yêu cầu ẩn mã số định danh cá nhân trước khi đưa cho đối tác, nhưng nhóm chỉ che cột ở widget; bạn sẽ thiết kế masking tại nơi xuất dữ liệu như thế nào?
Một kết nối SAP đến nền tảng phân tích dùng credential cá nhân và hết hạn khi người đó rời công ty, khiến lịch tải ngừng; bạn sẽ tổ chức technical identity và rotation ra sao?
Một hệ thống lưu log query có cả bộ lọc mang thông tin cá nhân, nhưng quy trình debug đang lưu vô hạn các bản log; bạn sẽ xác định policy retention và redaction ra sao?
Một tổ chức đặt yêu cầu dữ liệu không rời khu vực pháp lý, nhưng pipeline phân tích chuyển sang dịch vụ cloud khác vùng; bạn sẽ đánh giá data residency và luồng chuyển dữ liệu ra sao?
Một báo cáo liên phòng ban cần chứng minh ai đã sửa định nghĩa KPI và ai phê duyệt, nhưng hiện mọi thay đổi làm trực tiếp trên production; bạn sẽ thiết kế audit và change control như thế nào?
Một hệ thống phân quyền lọc dữ liệu theo master data tổ chức, nhưng người dùng chuyển bộ phận và mapping quyền chưa đồng bộ, khiến họ vẫn thấy số cũ; bạn sẽ xây quy trình cập nhật quyền ra sao?
Một dự án cần kiểm tra sự khác nhau giữa số dòng trong nguồn S/4HANA, CDS và Datasphere, nhưng mỗi lớp áp dụng bộ lọc khác nhau; bạn sẽ lập bảng đối chiếu theo cùng phạm vi thế nào?
Một báo cáo tổng doanh thu khớp nguồn nhưng một số customer sai do join nhân bản và sai mapping, khiến tổng đơn thuần không phát hiện; bạn sẽ xây phép đối chiếu đa cấp như thế nào?
Một tháng kế toán đã đóng nhưng báo cáo ngày hôm sau lại thay đổi do bút toán đảo hoặc điều chỉnh muộn, khiến người dùng mất niềm tin; bạn sẽ thiết kế reconciliation theo cutoff ra sao?
Một pipeline xử lý số lượng âm và dương từ chứng từ nhập xuất kho nhưng bỏ qua movement type, khiến tồn cuối ngày sai; bạn sẽ lập quy tắc biến động và đối chiếu thế nào?
Một dashboard tài chính lấy số liệu chưa quy đổi và quy đổi rồi cộng chung, khiến số tiền cuối không khớp hệ thống gốc; bạn sẽ thiết kế control theo currency và measure category ra sao?
Một báo cáo lợi nhuận có tổng theo profit center nhưng khác tổng công ty vì dữ liệu không gắn profit center bị bỏ qua; bạn sẽ xử lý dòng chưa phân loại và đo độ đầy đủ như thế nào?
Một bảng SAP có số lần thay đổi master data khác nhau giữa bản snapshot và bản hiện tại, khiến số liệu phân loại cũ trượt theo tổ chức mới; bạn sẽ xây kiểm tra as-of data như thế nào?
Một bước incremental extraction đang dùng watermark ngày cuối cùng nhưng nguồn có chứng từ ghi muộn với ngày hạch toán cũ, khiến dữ liệu bỏ sót; bạn sẽ thiết kế delta và backfill ra sao?
Một batch bị retry sau lỗi mạng và tạo hai dòng ở đích cho cùng một chứng từ, khiến tổng sai dù số lần chạy báo thành công; bạn sẽ xây khóa idempotency và đối chiếu ra sao?
Một hệ thống có cả bản giao dịch gốc và bản đảo, nhưng báo cáo chỉ lọc theo trạng thái hiện hành và bỏ sót ảnh hưởng lịch sử; bạn sẽ làm rõ sign convention và trace như thế nào?
Một báo cáo so sánh plan và actual đang dùng fiscal period khác nhau giữa SAC và BW, khiến các tháng bị lệch dù tổng năm đúng; bạn sẽ thiết kế kiểm thử time mapping ra sao?
Một dataset có nhiều company code cùng mã cost center nhưng không cùng ý nghĩa, khiến group-by cost center gộp sai; bạn sẽ thiết kế composite business key và đối chiếu như thế nào?
Một doanh nghiệp muốn chỉ chấp nhận sai lệch giá trị dưới ngưỡng nhưng các khoản chênh lệch nhỏ tích tụ thành trọng yếu, khiến kiểm soát thất bại; bạn sẽ thiết kế threshold nhiều cấp ra sao?
Một dashboard tự động xuất báo cáo lúc 7 giờ nhưng job BW đôi khi hoàn tất sau giờ này, khiến số liệu trong ngày thiếu một phần; bạn sẽ thiết kế readiness gate và cảnh báo như thế nào?
Một chỉ tiêu tính tỷ lệ hủy đơn đang dùng mẫu số theo đơn nhận trong tháng nhưng tử số theo đơn bị hủy trong tháng bất kể tháng nhận, khiến xu hướng sai; bạn sẽ định nghĩa cohort thế nào?
Một pipeline chuyển đổi dấu phân cách số theo locale và đọc 1.234 thành 1,234, gây sai dữ liệu chi phí mà kiểm tra kiểu số vẫn đạt; bạn sẽ xây quy tắc parse và soát biên như thế nào?
Một bảng dữ liệu phát hiện các document ID không tồn tại trong hệ thống nguồn sau một lần migrate, nhưng job vẫn đánh dấu thành công; bạn sẽ thiết kế phép kiểm tra tham chiếu và xử lý ngoại lệ ra sao?
Một báo cáo cần chứng minh dữ liệu nào đã bị loại trong bước làm sạch từ CDS tới Datasphere, nhưng pipeline chỉ ghi số tổng; bạn sẽ xây audit dataset cho record rejects như thế nào?
Một bảng điều khiển có chỉ tiêu tổng giống nguồn nhưng một số bản ghi khách hàng bị ẩn do quyền, khiến người dùng nhầm đó là dữ liệu thiếu; bạn sẽ tách nguyên nhân security với data quality ra sao?
Một dự án cần đảm bảo cùng tiêu chí lọc được áp dụng ở CDS, Datasphere, BW và SAC, nhưng mỗi nhóm đặt tên dimension khác nhau; bạn sẽ quản lý mapping và bộ test hợp đồng ra sao?
Một ca đối soát cuối tháng tìm thấy khác biệt đúng bằng các chứng từ ghi sau cutoff, nhưng báo cáo không lưu version lần chạy; bạn sẽ thiết kế snapshot, manifest và bằng chứng như thế nào?
Một data product có SLA trễ dữ liệu 30 phút nhưng pipeline chỉ đo thành công của job chứ không đo độ mới của record; bạn sẽ thiết kế metric freshness và alert theo nguồn như thế nào?
Một dashboard nhiều phòng ban gặp số liệu lệch khi đọc cùng một thời điểm vì một nguồn đã refresh còn nguồn khác chưa; bạn sẽ thiết kế publish gate đồng bộ và trạng thái dữ liệu ra sao?
Một công ty muốn theo dõi chất lượng dữ liệu nhưng chỉ đo tỷ lệ null, trong khi các quy tắc nghiệp vụ có tính cân đối và tính hợp lệ của chứng từ; bạn sẽ xây bộ kiểm tra chất lượng thế nào?
Một hệ thống cần lưu log truy vết từ cell SAC về query Datasphere và dòng nguồn SAP để hỗ trợ audit, nhưng ID batch không được truyền giữa các lớp; bạn sẽ tổ chức correlation key ra sao?
Một mô hình tính KPI được sửa logic sau khi người dùng đã phê duyệt báo cáo tháng trước, khiến việc chạy lại cho kết quả mới; bạn sẽ version hóa transform và duy trì khả năng tái hiện như thế nào?
Một phòng ban muốn đo hiệu năng load dữ liệu từ CDS đến SAC nhưng mỗi tầng chỉ ghi thời gian riêng và không có trace chung; bạn sẽ thiết kế đo latency theo từng chặng như thế nào?
Một nguồn SAP mới được kết nối nhưng thiếu tài liệu về company code, ledger và fiscal variant, khiến đối soát liên tục sai; bạn sẽ thiết kế onboarding checklist và hợp đồng nguồn thế nào?
Một kế hoạch triển khai sản phẩm dữ liệu có DEV, TEST và PROD, nhưng nhóm thử thay đổi trực tiếp trên dữ liệu thật để tiết kiệm thời gian; bạn sẽ thiết kế môi trường và quy trình chuyển đổi ra sao?
Một mô hình Datasphere hoạt động ở DEV nhưng sang TEST thiếu connection hoặc quyền, khiến deployment không tái lập; bạn sẽ xác định dependency và quy trình transport thế nào?
Một dashboard SAC được phát hành với đường dẫn tới model thử nghiệm, khiến người dùng production nhìn dữ liệu giả lập; bạn sẽ thiết kế release validation và promotion check như thế nào?
Một query BW đã đổi định nghĩa restricted key figure nhưng báo cáo SAC vẫn dùng cache cũ, khiến team tưởng transport thất bại; bạn sẽ tổ chức kiểm tra refresh và so sánh từng tầng ra sao?
Một đợt cập nhật SAP làm thay đổi metadata của CDS nguồn, nhưng job đích vẫn chạy mà mapping một trường bị sai; bạn sẽ thiết kế contract testing trước nâng cấp như thế nào?
Một dự án có nhiều nhóm phát triển CDS, Datasphere và SAC nhưng không thống nhất đặt tên artifact, gây khó quản lý phụ thuộc; bạn sẽ thiết kế convention và registry như thế nào?
Một cuộc kiểm toán yêu cầu xem dữ liệu đã được ai phê duyệt, phép biến đổi nào áp dụng và report nào đã phát hành, nhưng hệ thống chỉ còn file cuối; bạn sẽ xây provenance package ra sao?
Một report quan trọng bị chậm mỗi kỳ cuối quý, trong khi phần lớn thời gian nằm ở query nguồn chứ không phải SAC; bạn sẽ xác định bottleneck bằng evidence và ưu tiên tối ưu như thế nào?
Một workload phân tích đồng thời làm hệ thống nguồn SAP chậm vào giờ giao dịch, khiến bộ phận vận hành muốn chặn mọi báo cáo; bạn sẽ thiết kế capacity plan và giờ làm mới hợp lý ra sao?
Một dự án phân tích cần triển khai phương án phục hồi khi pipeline đã ghi một phần dữ liệu mà job sau đã bắt đầu, gây báo cáo không nhất quán; bạn sẽ thiết kế checkpoint và rollback như thế nào?
Một sản phẩm dữ liệu được giao cho nhóm vận hành nhưng chỉ có sơ đồ kiến trúc, không có hướng dẫn xử lý khi thiếu dữ liệu hoặc lệch tổng; bạn sẽ xây runbook và ngưỡng escalation ra sao?
Một nhóm muốn đo giá trị kinh doanh của dashboard SAP nhưng chỉ đếm lượt mở báo cáo, không đo thời gian đối soát và sai lệch đã giảm; bạn sẽ thiết kế KPI thành công của sản phẩm như thế nào?
Một đơn vị muốn ngừng báo cáo Excel thủ công sau khi go-live SAC, nhưng người dùng vẫn kiểm tra số liệu bằng hai công thức không giống nhau; bạn sẽ lập tiêu chí chấp nhận và kế hoạch chuyển đổi thế nào?