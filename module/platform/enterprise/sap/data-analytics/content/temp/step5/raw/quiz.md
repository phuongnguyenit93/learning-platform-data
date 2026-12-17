Câu 1: Một nhóm SAP tạo CDS view cho báo cáo kế toán và muốn gắn ý nghĩa nghiệp vụ cho các trường; annotation trong CDS chủ yếu làm gì?
A. Gắn ngữ nghĩa cho các trường của mô hình CDS
B. Thay cơ chế DCL bằng quyền của người tạo view
C. Tự nhập chứng từ từ hệ ngoài vào SAP
D. Ép các trường văn bản thành measure cộng dồn
Đáp án đúng: A

Câu 2: Một CDS entity có access control được định nghĩa qua DCL; điều gì thường xảy ra khi người dùng truy vấn entity đó?
A. Sao chép dữ liệu ra space riêng theo người dùng
B. Lọc bản ghi theo điều kiện quyền của người dùng
C. Cho mọi vai trò xem toàn bộ bản ghi đã lưu
D. Chuyển mọi khóa sang dạng văn bản hiển thị
Đáp án đúng: B

Câu 3: Một nhóm triển khai báo cáo tổng hợp từ ABAP CDS analytical query; loại mô hình nào phù hợp làm nền cho query?
A. Tệp xuất thô chưa định nghĩa số đo, chiều dữ liệu
B. Bảng nhật ký ghi quá trình nạp dữ liệu hằng đêm
C. Danh sách cấu hình quyền của mọi tài khoản
D. Cube phân tích với measure và dimension
Đáp án đúng: D

Câu 4: Báo cáo doanh thu cần chia theo công ty và kỳ kế toán; cách phân loại thuộc tính nào đúng nhất?
A. Doanh thu là measure; công ty, kỳ là dimension
B. Kỳ kế toán là measure; doanh thu là thuộc tính
C. Công ty là measure; doanh thu là dimension
D. Tất cả cột đều là dimension vì cùng nằm trong CDS
Đáp án đúng: A

Câu 5: Một report ghép header hóa đơn với nhiều dòng hàng và tổng tiền bị nhân lên; nên kiểm tra điều gì trước?
A. Xét grain của số tiền và cardinality của join
B. Tắt bộ lọc thời gian của toàn bộ dữ liệu nguồn
C. Đổi mọi số tiền sang văn bản có chiều dài cố định
D. Tăng số cột hiển thị trên biểu đồ để dễ đọc
Đáp án đúng: A

Câu 6: Khi tính doanh thu từ chứng từ SAP chứa VND và USD, thao tác nào quan trọng trước khi cộng tổng?
A. Cộng số tiền trước rồi gắn nhãn tiền VND
B. Kiểm tra currency và chọn quy tắc quy đổi
C. Ẩn trường đồng tiền khỏi mô hình dữ liệu nguồn
D. Làm tròn mọi số tiền sang số nguyên trước khi cộng
Đáp án đúng: B

Câu 7: Một mô hình SAP có số lượng theo kilogram và theo chiếc; yêu cầu nào giúp tổng hợp không gây hiểu sai?
A. Bỏ hẳn đơn vị khỏi dữ liệu để dễ đặt lên biểu đồ
B. Chuyển số lượng sang chuỗi trước khi cộng các dòng
C. Cộng các số lượng rồi lấy đơn vị kilogram mặc định
D. Bảo toàn đơn vị đo khi quy đổi và cộng số lượng
Đáp án đúng: D

Câu 8: Một CDS query trả doanh thu khác báo cáo giao dịch gốc; kiểm tra đầu tiên phù hợp nhất là gì?
A. Đối chiếu kỳ, filter, quyền và grain dữ liệu
B. Nâng giới hạn dòng preview lên mức tối đa có thể
C. Xóa hết điều kiện DCL để hai báo cáo bằng nhau
D. Đối chiếu chỉ số sau khi bỏ các điều kiện lọc nguồn
Đáp án đúng: A

Câu 9: Một pipeline chỉ muốn nạp chứng từ SAP phát sinh thay đổi từ lần nạp trước; khái niệm nào phù hợp?
A. Bỏ khóa chứng từ và chỉ giữ các trường mô tả
B. Trích delta dựa trên dấu vết thay đổi dữ liệu
C. Chỉ chọn ngẫu nhiên một phần hóa đơn trong mỗi lần
D. Tải lại tất cả bản ghi bất kể mốc cập nhật
Đáp án đúng: B

Câu 10: Hai người dùng chạy cùng một CDS query nhưng nhìn thấy số dòng khác nhau; nguyên nhân nào cần kiểm tra?
A. Chiều rộng trình duyệt khi hiển thị bảng dữ liệu
B. Thứ tự sắp xếp nhưng cùng tập bản ghi query
C. Điều kiện lọc dữ liệu theo quyền từng người dùng
D. Chế độ sáng tối của thiết bị người dùng sử dụng
Đáp án đúng: C

Câu 11: Một báo cáo lấy thời điểm chứng từ từ các hệ thống ở nhiều múi giờ; cách đối chiếu ngày nào hợp lý?
A. Cộng timestamp giữa các vùng như số lượng
B. Dùng timestamp UTC mà không quy đổi kỳ địa phương
C. Chuẩn hóa múi giờ và mốc cắt kỳ nghiệp vụ
D. Dùng chuỗi giờ địa phương và bỏ thông tin offset
Đáp án đúng: C

Câu 12: Một nhóm hiểu CDS view là bảng vật lý chứa bản sao dữ liệu mọi lúc; cách giải thích nào chính xác hơn?
A. CDS view tự chuyển mọi chứng từ sang kho BI
B. CDS view chỉ đặt tên cho một biểu đồ trong SAC
C. CDS view luôn lưu dòng dữ liệu vào file CSV riêng
D. CDS view mô tả logic, không mặc định lưu bản sao
Đáp án đúng: D

Câu 13: Một truy vấn nguồn SAP phải lọc dữ liệu theo công ty và kỳ trước khi tính toán; cách tối ưu nào thường phù hợp?
A. Bỏ bộ lọc nguồn để tăng số bản ghi đem so sánh
B. Đổi mệnh đề WHERE thành mô tả của báo cáo
C. Đẩy điều kiện lọc xuống nguồn khi thực hiện được
D. Tải toàn bộ dữ liệu lên client rồi lọc tại biểu đồ
Đáp án đúng: C

Câu 14: Báo cáo kế toán phân nhóm theo ngày chứng từ nhưng báo cáo chuẩn dùng ngày hạch toán; khác biệt nào cần làm rõ?
A. Dùng thời điểm ETL thay cho ngày hạch toán nguồn
B. Lấy trung bình hai trường ngày để làm ngày báo cáo
C. Chọn trường ngày theo định nghĩa KPI được duyệt
D. Dùng ngày hệ thống thay cho mọi trường ngày chứng từ
Đáp án đúng: C

Câu 15: Một chứng từ đã đảo bút toán vẫn nằm trong dữ liệu giao dịch; xử lý đối soát nào phù hợp?
A. Tính tác động bút toán đảo theo quy tắc kế toán
B. Loại hết chứng từ đảo không cần xem quan hệ hạch toán
C. Chuyển mọi bút toán đảo thành doanh thu dương
D. Bỏ mọi dòng tiền âm trước khi tính tổng doanh thu
Đáp án đúng: A

Câu 16: Một trường số tiền trong CDS cần được hiểu cùng đơn vị tiền tệ liên quan; loại metadata nào hữu ích?
A. Annotation ghi số lượt người mở CDS view
B. Annotation định nghĩa trường text thay cho currency
C. Annotation ngữ nghĩa cho amount và currency
D. Annotation về kích thước biểu đồ trên màn hình
Đáp án đúng: C

Câu 17: Một phép join từ header sang item làm COUNT chứng từ cao hơn hệ thống nguồn; cách đếm nào hợp lý?
A. Đếm các dòng không rỗng trong mọi dimension
B. Đếm mọi dòng item như chứng từ độc lập
C. Đếm số cột sau join thay cho số bản ghi nguồn
D. Đếm định danh chứng từ duy nhất ở đúng grain
Đáp án đúng: D

Câu 18: Một doanh nghiệp cần hạn chế truy cập bản ghi CDS theo vùng kinh doanh; lớp kiểm soát nào liên quan trực tiếp?
A. Trường phân loại vùng ở tầng trình bày báo cáo
B. Cấu hình kích thước một trang của report
C. Tên file xuất dữ liệu của người vận hành
D. Điều kiện quyền theo dòng trong CDS DCL
Đáp án đúng: D

Câu 19: Một báo cáo SAP và kho dữ liệu ngoài được trích tại hai thời điểm khác nhau; điều gì cần thống nhất khi so khớp?
A. Thống nhất cách sắp xếp bảng xuất của hai bên
B. Mốc snapshot và độ trễ nạp ở hai hệ thống
C. So tên cột nhưng bỏ qua chứng từ phát sinh trong kỳ
D. Số biểu đồ được đặt trên trang phân tích cuối
Đáp án đúng: B

Câu 20: Một CDS analytical query có measure và nhiều dimension; khi chọn thêm dimension vào kết quả, điều gì thường đổi?
A. Mọi dòng giao dịch nguồn đều được cập nhật sau query
B. Grain nhóm dữ liệu và cách tổng hợp measure
C. Dữ liệu luôn được nhân bản thành một bảng vật lý
D. Công cụ tự tạo chứng từ phát sinh trong kỳ kế toán
Đáp án đúng: B

Câu 21: Một tổ chức muốn các nhóm dữ liệu làm việc độc lập trong SAP Datasphere; space chủ yếu giúp mục tiêu nào?
A. Tổ chức đối tượng, quyền và chia sẻ theo space
B. Dùng một vùng dữ liệu chung cho mọi nhóm không tách quyền
C. Xóa nhu cầu phân quyền vai trò của người sử dụng
D. Tự biến mọi báo cáo thành chứng từ phát sinh mới
Đáp án đúng: A

Câu 22: Một nhóm cân nhắc truy vấn remote data thay vì replicate vào Datasphere; điểm khác biệt chính là gì?
A. Remote đọc nguồn; replication lưu bản sao dữ liệu
B. Remote tạo bảng tạm, replication chỉ định nghĩa view
C. Replication loại bỏ việc cập nhật dữ liệu về sau
D. Remote không cần kết nối nào tới hệ thống nguồn
Đáp án đúng: A

Câu 23: Một bộ dữ liệu đơn hàng cần tổ chức theo fact và dimension trong Datasphere; cách mô hình nào phù hợp?
A. Fact chỉ có mã khách, dimension chỉ có số tiền
B. Trường mô tả phải chuyển thành measure cộng dồn
C. Fact chứa số đo, dimension mô tả theo grain đã chọn
D. Mọi dữ liệu được gộp vào một bảng không có khóa
Đáp án đúng: C

Câu 24: Một analytic model trong SAP Datasphere dùng để cung cấp dữ liệu cho BI; thành phần nào thường làm điểm xuất phát?
A. Tệp log chứa lỗi xử lý trong ca vận hành BI
B. Bảng thực thể thiếu measure và chiều dữ liệu
C. Nguồn staging chỉ có metadata mà không có số liệu
D. Fact với measure và các dimension được liên kết
Đáp án đúng: D

Câu 25: Khi liên kết fact với dimension trong Datasphere và số tiền bị lặp, yếu tố nào cần xác minh?
A. Bỏ kiểm tra cardinality, chỉ đối chiếu tên khóa
B. Thứ tự các biểu đồ trên trang phân tích đã tạo
C. Khóa join và số bản ghi khớp ở mỗi quan hệ
D. Số lượng người có quyền truy cập tên dimension
Đáp án đúng: C

Câu 26: Một view trong Datasphere chỉ thực hiện các phép biến đổi logic và chưa materialize; nên hiểu điều gì?
A. Nguồn gốc dữ liệu hết cần sau khi tạo view
B. View phải tự lưu bản sao mới sau mỗi giờ chạy
C. Dữ liệu có thể được tính lúc truy vấn view
D. View chỉ có hiệu lực khi xuất ra tệp Excel
Đáp án đúng: C

Câu 27: Một doanh nghiệp cần nạp dữ liệu đã biến đổi thành bảng lưu trữ trong Datasphere; loại quy trình nào phù hợp?
A. Role hiển thị tự tạo bản sao sau mỗi lần truy vấn
B. Data flow để biến đổi và nạp dữ liệu đích
C. Caption của biểu đồ để thêm dòng vào bảng nguồn
D. Chỉ tạo analytic model mà không có bước ghi dữ liệu
Đáp án đúng: B

Câu 28: Một Datasphere view cần giới hạn bản ghi theo người dùng khi được tiêu thụ; tính năng nào phù hợp?
A. Đổi nhãn trường nhạy cảm để giấu nội dung nguồn
B. Data Access Control dựa vào điều kiện bảng quyền
C. Bộ lọc cá nhân của một story do người xem tự chọn
D. Ẩn cột nhạy cảm khi xuất báo cáo cho consumer
Đáp án đúng: B

Câu 29: Một nhóm chỉ kiểm thử quyền truy cập đối tượng mà bỏ qua quyền theo dòng; bài kiểm tra nào nên bổ sung?
A. So tập bản ghi khi đăng nhập bằng nhiều danh tính
B. Chỉ xem quyền space trên trang quản trị
C. Thử bằng đúng tài khoản modeler có quyền rộng
D. So quyền dashboard mà bỏ qua phân quyền theo dòng
Đáp án đúng: A

Câu 30: Người quản trị muốn biết dòng doanh thu trong dashboard đến từ nguồn nào; công cụ mô hình nên hỗ trợ gì?
A. Chỉ kiểm tra measure mà bỏ qua nguồn gốc dữ liệu
B. Cấu hình view chỉ dựa trên tên bảng đích
C. Đối chiếu KPI mà không truy các bước biến đổi
D. Lineage theo nguồn và các phép biến đổi dữ liệu
Đáp án đúng: D

Câu 31: Một data flow không ghép được một số mã công ty từ nguồn ngoài vào SAP; bước kiểm tra nào phù hợp?
A. Đổi kiểu join nhưng không đối soát dòng bị mất
B. Chỉ lọc bản ghi đã match để kiểm tra kết quả
C. Bỏ các mã thiếu và công bố tổng như bình thường
D. Đối chiếu khóa mapping và dòng chưa khớp
Đáp án đúng: D

Câu 32: Một dashboard lấy dữ liệu từ bảng replicated trong Datasphere nhưng doanh số chưa cập nhật; cần kiểm tra gì?
A. Chỉ refresh story mà không cập nhật bảng replicated
B. Lịch nạp, tình trạng refresh và mốc dữ liệu
C. Chỉ xác minh kết nối nguồn vẫn có thể truy cập
D. Chỉ xem schema mà bỏ qua lần nạp gần nhất
Đáp án đúng: B

Câu 33: Một tổ chức có doanh thu VND, USD và EUR trong Datasphere; trước phép cộng tổng cần định nghĩa gì?
A. Số trang của report và tên của từng biểu đồ
B. Số dòng mô tả được đặt cho mỗi measure
C. Tiền đích, tỷ giá và cách thực hiện quy đổi
D. Chỉ thay nhãn currency mà không chuyển đổi giá trị
Đáp án đúng: C

Câu 34: Hai hệ thống gọi cùng mã bộ phận nhưng định nghĩa tổ chức khác nhau; xử lý nào giúp mô hình tích hợp đúng?
A. Mapping theo quy tắc và ngữ nghĩa của bộ phận
B. Coi mọi mã cùng ký tự là một đơn vị kinh doanh
C. Xóa mã bộ phận khỏi các fact trước khi nối
D. Chuyển tất cả mã sang chữ hoa là đã đủ
Đáp án đúng: A

Câu 35: Một analytic model cần chỉ tính doanh số cho nhóm sản phẩm ưu tiên; khái niệm nào phù hợp?
A. Chỉ đặt filter ở story thay vì measure có điều kiện
B. Restricted measure áp điều kiện lên số đo được chọn
C. Chỉ đổi tên cột fact mà không sửa điều kiện tính
D. Chỉ cấp quyền cho các user quản trị hệ thống
Đáp án đúng: B

Câu 36: Một báo cáo có filter trên story khác với filter trong analytic model; bước xử lý nào quan trọng?
A. Đếm số biểu đồ xuất hiện trên trang cuối cùng
B. Ẩn mọi điều kiện rồi đối chiếu kết quả bằng mắt
C. Chỉ so bảng hiển thị thay vì điều kiện phân tích
D. Xác định bộ lọc ở mỗi tầng và phạm vi áp dụng
Đáp án đúng: D

Câu 37: Một dimension sản phẩm có thuộc tính thay đổi theo thời gian; báo cáo quá khứ nên kiểm tra yếu tố nào?
A. Hiệu lực thời gian và reference date của thuộc tính
B. Luôn dùng thuộc tính mới nhất cho mọi kỳ quá khứ
C. Không xét reference date của master data đã đổi
D. Số người đã thích sản phẩm khi mở báo cáo
Đáp án đúng: A

Câu 38: Một đơn vị muốn tái dùng mô hình dữ liệu đã kiểm chứng qua nhiều báo cáo; thực hành nào phù hợp?
A. Cho mỗi người tạo bản sao không có quy tắc quản trị
B. Để từng story có công thức doanh thu riêng biệt
C. Không lưu mô tả phép tính để giảm thời gian triển khai
D. Công bố mô hình có chủ sở hữu và ngữ nghĩa thống nhất
Đáp án đúng: D

Câu 39: Một dữ liệu ngoài SAP được nối với chứng từ SAP theo customer ID; điều gì cần rà soát trước join?
A. Định dạng hiển thị ngày ở màn hình ứng dụng nguồn
B. Chuẩn khóa khách hàng, phạm vi và tính duy nhất
C. Dùng tên khách trùng chữ thay cho khóa định danh
D. Loại biểu đồ cuối cùng phù hợp với người xem báo cáo
Đáp án đúng: B

Câu 40: Một nhóm kiểm tra preview bằng tài khoản modeler trong Datasphere rồi công bố báo cáo; kiểm thử nào cần bổ sung?
A. Chỉ đếm record trong space của account modeler
B. Thử role modeler thay cho role của người tiêu thụ
C. Thử quyền của consumer ngoài space khi dùng dữ liệu
D. Chỉ mở lại preview bằng cùng quyền modeler cũ
Đáp án đúng: C

Câu 41: Một mô hình BW/4HANA cần lưu dữ liệu đã nạp và biến đổi để phục vụ báo cáo; đối tượng nào phù hợp?
A. Metadata BDC thay thế mọi tầng lưu trữ BW
B. Dùng story SAC làm tầng lưu trữ chứng từ lâu dài
C. Advanced DataStore Object lưu dữ liệu theo thiết kế
D. Story SAC chứa toàn bộ chứng từ nguồn để tính toán
Đáp án đúng: C

Câu 42: Một nhà phân tích muốn kết hợp nhiều InfoProvider để phục vụ BW query; mô hình nào liên quan trực tiếp?
A. Tệp CSV xuất ra để thay metadata InfoProvider
B. CompositeProvider kết hợp nguồn phân tích
C. Role quản trị để thực hiện phép join dữ liệu
D. Data action SAC tự sinh InfoObject cho BW query
Đáp án đúng: B

Câu 43: Một pipeline BW/4HANA cần chuyển dữ liệu từ nguồn đến đích theo quy tắc; thành phần nào cần xem?
A. Chỉ đổi tổng hợp của query mà không nạp nguồn
B. Vai trò xem của người dùng trên SAP Analytics Cloud
C. Chỉ sửa InfoObject mà không cập nhật luồng nạp
D. Transformation và DTP phục vụ luồng nạp BW
Đáp án đúng: D

Câu 44: Một BW query cần mô tả mã khách hàng kèm text, thuộc tính và phân cấp; khái niệm nào phù hợp?
A. InfoObject cùng master data liên quan
B. Chỉ sửa mô tả cột trong BW query hiện có
C. Tệp log của tiến trình kiểm thử phân quyền
D. Biểu đồ chỉ chứa một measure doanh thu duy nhất
Đáp án đúng: A

Câu 45: Một báo cáo BW có dữ liệu đã ghi vào ADSO và chứng từ nguồn vừa thay đổi; trước đối chiếu cần xem gì?
A. So kết quả query nhưng không xem request nạp
B. Kích thước màn hình dùng để mở report BI
C. Kiểm tra số liệu hôm trước mà bỏ qua delta mới
D. Trạng thái nạp và mức sẵn sàng của ADSO
Đáp án đúng: D

Câu 46: Trong BW query cần tính doanh thu riêng của một vùng bán hàng; cách tạo key figure nào phù hợp?
A. Restricted key figure với lọc theo vùng bán hàng
B. Dùng calculated key figure không giới hạn vùng
C. Tên trường doanh thu được thay trên màn hình
D. Key figure bỏ toàn bộ điều kiện theo vùng
Đáp án đúng: A

Câu 47: Báo cáo đếm khách hàng duy nhất theo tháng rồi cộng các tháng dẫn đến sai tổng năm; cần xem xét gì?
A. Thay đơn vị từ khách hàng sang nghìn khách
B. Làm tròn lượng khách từng tháng rồi cộng
C. Cộng distinct count hằng tháng như phép SUM
D. Exception aggregation cho phép đếm đúng theo kỳ
Đáp án đúng: D

Câu 48: Một BW query tổng hợp số tiền có nhiều currency key; trước khi đối chiếu sổ cái cần làm gì?
A. Chỉ đổi thứ tự các cột tiền trên màn hình
B. Xem currency translation và đơn vị của measure
C. Gộp số tiền rồi gắn một đồng tiền tùy ý
D. Xóa currency key trước mọi phép cộng tổng
Đáp án đúng: B

Câu 49: Một job nạp dữ liệu BW chạy sai thứ tự gây ra báo cáo thiếu số liệu; thông tin nào hữu ích để truy vết?
A. Số phiên đăng nhập của người xem báo cáo
B. Chỉ kiểm tra BW query mà không xem log của DTP
C. Process chain và trạng thái các bước nạp
D. Chỉ rà lại filter ở tầng trình bày của query
Đáp án đúng: C

Câu 50: Hai nhóm người dùng cần xem những vùng khác nhau trong cùng một BW query; lớp quyền nào liên quan?
A. Chỉ khóa quyền chạy query mà không giới hạn vùng
B. Gán cùng một analysis role cho mọi người dùng
C. Breakpoint trình duyệt khi mở ứng dụng BW
D. Analysis authorizations đối với dữ liệu BW
Đáp án đúng: D

Câu 51: Một BW query và giao dịch SAP nguồn hiển thị khác nhau ở tháng chốt sổ; bước so sánh nào phù hợp?
A. Đối chiếu selection, kỳ và trạng thái số liệu
B. Ẩn các cột đang khác nhau rồi công bố
C. Đặt hai bảng trên màn hình có cùng độ phân giải
D. Dùng tổng cả năm để bỏ qua chênh lệch tháng
Đáp án đúng: A

Câu 52: Một hệ BW muốn khai thác dữ liệu ngoài mà chưa cần lưu vật lý toàn bộ; đối tượng nào hữu ích?
A. Open ODS View kết nối dữ liệu theo nhu cầu
B. Chỉ kết nối dữ liệu bằng story SAC không có provider
C. Dùng BW query để sao chép toàn bộ nguồn bên ngoài
D. Tạo ADSO để lưu hết nguồn trước khi xem dữ liệu
Đáp án đúng: A

Câu 53: Một nhóm thay đổi mô hình BW ở môi trường phát triển rồi chuyển sang kiểm thử; cơ chế quản trị nào quan trọng?
A. Điều chỉnh múi giờ của màn hình người xem
B. Transport và kiểm tra các dependency của BW
C. Chỉ chuyển BW query mà chưa chuyển InfoProvider
D. Chỉ sửa metadata tại môi trường test thủ công
Đáp án đúng: B

Câu 54: Một hệ thống BW nạp delta nhưng chứng từ cập nhật không xuất hiện; cần đối soát gì?
A. Mốc delta, cơ chế trích và request nạp
B. Chỉ tăng kích thước gói DTP mà bỏ qua delta
C. Bố cục tab của ứng dụng báo cáo người xem
D. Độ dài nhãn doanh thu của một query BW
Đáp án đúng: A

Câu 55: SAP Business Data Cloud phù hợp với mục tiêu quản trị dữ liệu doanh nghiệp nào?
A. Chỉ đồng bộ file export mà không quản trị nguồn
B. Chuyển toàn bộ nguồn SAP thành các bản xuất tĩnh
C. Lưu bảng tính riêng trên các máy cá nhân
D. Dữ liệu được quản trị với ngữ nghĩa thống nhất
Đáp án đúng: D

Câu 56: Một nhóm muốn phát hành dữ liệu SAP dùng chung cho analytics và AI trong BDC; sản phẩm dữ liệu nên có gì?
A. Chỉ số dòng mà không có chiều phân tích
B. Metadata, ngữ nghĩa, nguồn gốc và quyền dùng
C. Chỉ một tệp CSV không mô tả các trường
D. Chỉ công bố mẫu báo cáo mà không kèm lineage
Đáp án đúng: B

Câu 57: Một doanh nghiệp dùng Datasphere và SAC cùng SAP Business Data Cloud; cách hiểu nào phù hợp?
A. SAC thay toàn bộ tầng nguồn và chứng từ giao dịch
B. BDC chỉ cung cấp báo cáo in giấy dạng tĩnh
C. Datasphere mô hình, SAC phân tích và lập kế hoạch
D. Chỉ dùng Datasphere làm giao diện và SAC lưu fact
Đáp án đúng: C

Câu 58: Một đơn vị triển khai intelligent application trong SAP Business Data Cloud; lợi ích nào liên quan trực tiếp?
A. Tự xóa các bảng SAP nguồn sau triển khai
B. Gói ứng dụng và dữ liệu đã được quản lý
C. Không còn cần thống nhất bất kỳ KPI nào
D. Bỏ toàn bộ nhu cầu kiểm tra phân quyền
Đáp án đúng: B

Câu 59: Một doanh nghiệp muốn liên kết dữ liệu SAP với dữ liệu ngoài và giữ KPI nhất quán; nguyên tắc nào quan trọng?
A. Đổi tên cột nghiệp vụ thành giá trị ngẫu nhiên
B. Cộng số đo khác đơn vị mà không chuyển đổi
C. Giữ ngữ nghĩa kinh doanh qua các nguồn
D. Chỉ giữ tên cột, bỏ business semantics gốc
Đáp án đúng: C

Câu 60: Một data product trong BDC có số liệu tuần trước dù nguồn đã cập nhật; cần xem xét gì?
A. Kích thước chữ trên bảng số liệu của sản phẩm
B. Chỉ kiểm tra ngày sửa tên của data product
C. Kiểm tra freshness, lịch nạp và SLA sản phẩm
D. Chỉ xem định dạng xuất mà bỏ qua mốc nạp
Đáp án đúng: C

Câu 61: Một story SAC cho phép lọc theo công ty và vùng; khi đối chiếu KPI cần kiểm tra điều gì?
A. Chỉ dùng filter trong mô hình, bỏ bộ lọc của story
B. Giữ filter người dùng dù khác báo cáo nguồn
C. Đổi toàn bộ bộ lọc thành tham số tùy chọn
D. Phạm vi filter của widget, trang và story
Đáp án đúng: D

Câu 62: Một dashboard SAC dùng live connection thay vì imported data; khác biệt nào cần hiểu?
A. Live luôn sao chép snapshot nguồn mỗi phút
B. Import luôn đọc trực tiếp giao dịch mới nhất
C. Hai loại kết nối đều lưu bản sao giống nhau
D. Live truy vấn nguồn, import dùng bản sao dữ liệu
Đáp án đúng: D

Câu 63: Một mô hình SAC dùng dữ liệu được import nhưng chứng từ SAP nguồn vừa thay đổi; bước nào cần xem?
A. Chỉ kiểm tra cache của trình duyệt người dùng
B. Chỉ tải lại trang mà không chạy import nguồn
C. Lịch refresh và mốc nạp gần nhất của mô hình
D. Thời gian mở lại tab không tải dữ liệu mới
Đáp án đúng: C

Câu 64: Một nhóm dùng analytic model trong SAC nhưng muốn nhập ngân sách và quản lý phiên bản; hướng nào phù hợp?
A. Chỉ thêm measure Budget vào analytic model
B. Đưa bảng nhập lên story với analytic model
C. Dùng planning model có khả năng ghi số liệu
D. Chuyển live query sang bộ lọc theo người dùng
Đáp án đúng: C

Câu 65: Một doanh nghiệp cần so sánh Actual, Budget và Forecast trong SAC; thành phần nào nên dùng?
A. Version dimension cho các kịch bản kế hoạch
B. Chỉ định cùng một measure không có version
C. Một hierarchy công ty dùng làm loại ngân sách
D. Tạo measure riêng mà không quản lý version
Đáp án đúng: A

Câu 66: Một chuyên viên cần thử phương án ngân sách riêng trước khi chia sẻ cho nhóm; loại phiên bản nào phù hợp?
A. Public version đã phát hành cho mọi người
B. Private version để chỉnh và thử trước khi công bố
C. Live actuals version để ghi đè dữ liệu gốc
D. Snapshot nguồn không có quyền chỉnh sửa
Đáp án đúng: B

Câu 67: Một người lập kế hoạch muốn sao chép số liệu kỳ trước và phân bổ theo quy tắc trong SAC; tính năng nào phù hợp?
A. Data action có bước sao chép và phân bổ
B. CDS DCL để cập nhật các dòng kế hoạch
C. Chỉ dùng filter story để thay thao tác ghi kế hoạch
D. BW analysis authorization để ghi số liệu
Đáp án đúng: A

Câu 68: Một quy trình phân bổ chi phí chung theo doanh số của các chi nhánh; điều gì cần định nghĩa trước?
A. Đổi tên vùng nhưng giữ doanh số nguồn
B. Chỉ chọn tỷ lệ cố định cho mọi chi nhánh
C. Driver phân bổ, phạm vi và quy tắc tính
D. Chỉ nhập tổng chi phí ở cấp công ty
Đáp án đúng: C

Câu 69: Một planning model SAC có phân cấp sản phẩm và tổng tại cấp cha; quy tắc dữ liệu nào quan trọng?
A. Ghi giá trị cấp cha và lá độc lập rồi cộng
B. Cấp lá và quy tắc phân rã số liệu cấp cha
C. Chỉ lưu mỗi giá trị tổng, bỏ toàn bộ cấp lá
D. Chỉ lưu node cha, bỏ số liệu ở cấp lá
Đáp án đúng: B

Câu 70: Một story SAC tổng doanh thu từ thị trường khác tiền tệ; bước cần làm trước khi công bố KPI?
A. Kiểm tra chuyển đổi currency của từng measure
B. Tự coi số tiền cùng loại vì đều là số thập phân
C. Dùng tỷ giá cố định không xét ngày chứng từ
D. Chỉ đổi format tiền mà không quy đổi dữ liệu
Đáp án đúng: A

Câu 71: Một nhân viên có quyền xem story SAC nhưng được yêu cầu chỉnh forecast; yếu tố nào cần xác minh?
A. Chỉ quyền mở các nguồn live từ hệ thống SAP
B. Chỉ quyền tải xuống bảng dữ liệu kế hoạch
C. Quyền ghi kế hoạch và loại phiên bản được sửa
D. Chỉ có quyền xem story mà không có quyền lập kế hoạch
Đáp án đúng: C

Câu 72: Một SAC story tiêu thụ Datasphere model đã áp data access control; cách kiểm chứng nào phù hợp?
A. Chỉ xem preview với quyền của người dựng mô hình
B. Chỉ dựa vào filter story thay data access control
C. Chỉ kiểm tra metadata role trên modeler account
D. Thử với user thực tế và so bản ghi được phép
Đáp án đúng: D

Câu 73: Một báo cáo nhân sự SAC cho phép xuất dữ liệu nhân viên chi tiết; biện pháp nào cần kiểm tra?
A. Chỉ bảo vệ nội dung ở tầng đồ thị, không model
B. Quyền xem và export của dữ liệu nhạy cảm
C. Xuất toàn bộ bản ghi vì story đã được chia sẻ
D. Chỉ ẩn trường nhạy cảm ở giao diện story
Đáp án đúng: B

Câu 74: Một báo cáo từ SAP có tổng doanh thu khác dashboard vì nhóm theo dòng hàng thay vì chứng từ; phép đối chiếu nào đúng?
A. So cùng grain, kỳ và định nghĩa measure
B. So số dòng sau join bất kể cardinality
C. So tổng trước khi áp các filter của hai nguồn
D. So số ô kết quả mà không xét khóa giao dịch
Đáp án đúng: A

Câu 75: Một tập dữ liệu ghi nhận chứng từ đảo và số tiền âm, nhưng dashboard chỉ lấy dòng dương; nên kiểm tra gì?
A. Chỉ lấy chứng từ không có loại giao dịch đảo
B. Đổi giá trị âm sang số dương trước khi tổng
C. Coi mọi giá trị âm là lỗi nạp cần bỏ khỏi nguồn
D. Quy tắc reversal và dấu tiền theo sổ cái
Đáp án đúng: D

Câu 76: Một phép nối khách hàng với nhiều địa chỉ làm doanh thu gấp đôi; kiểm tra chất lượng nào quan trọng?
A. Đếm số dòng kết quả thay cho doanh thu nguồn
B. Kiểm tra khóa join và nhân bản fact sau nối
C. Chỉ lấy một địa chỉ tùy ý không xét hiệu lực
D. Bỏ tất cả khách có hơn một địa chỉ liên hệ
Đáp án đúng: B

Câu 77: Một hệ thống báo cáo SAP có dữ liệu ngày mới nhất chậm hơn nguồn sáu giờ; nên công bố thông tin nào?
A. Ngày khởi tạo mô hình thay cho timestamp nạp
B. Mốc refresh, độ trễ và cam kết freshness
C. Thời gian user đăng nhập lần cuối vào SAC
D. Chỉ hiện ngày cuối người dùng mở dashboard
Đáp án đúng: B

Câu 78: Một quy trình SAC planning dùng Actual làm dữ liệu tham chiếu cho Forecast; kiểm tra nào cần ưu tiên?
A. Nguồn actuals, kỳ gốc và cách copy sang forecast
B. Chỉ kiểm tra tổng Forecast mà bỏ nguồn Actual
C. Chỉ so nhãn Actual và Forecast trên story
D. Chỉ kiểm tra tên version, bỏ kỳ dữ liệu actuals
Đáp án đúng: A

Câu 79: Hai phòng ban tính doanh thu thuần khác nhau do xử lý chiết khấu và thuế khác nhau; bước nào quan trọng nhất?
A. Chỉ tăng số chữ số thập phân ở màn hình
B. Chọn tổng lớn hơn làm doanh thu chuẩn mặc định
C. Chỉ đổi nhãn KPI để hai báo cáo trông giống nhau
D. Thống nhất công thức KPI và chủ sở hữu định nghĩa
Đáp án đúng: D

Câu 80: Trước khi bàn giao sản phẩm báo cáo SAP tích hợp, bộ bằng chứng nào phù hợp nhất?
A. File export đầy đủ nhưng không đối chiếu nguồn
B. Chỉ kiểm thử với admin thay vì từng vai trò
C. Đối soát số liệu, quyền, freshness và quy tắc KPI
D. Chỉ có hình dashboard, thiếu biên bản đối soát
Đáp án đúng: C
