# Che dữ liệu khi sử dụng bản sao production cho kiểm thử

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao bản sao production đưa sang DEV, TEST, SIT, UAT hoặc môi trường hỗ trợ có thể làm lộ thông tin cá nhân, tài chính và bí mật kinh doanh.
2. Phân loại dữ liệu ERP theo mức nhạy cảm, mục đích sử dụng và khả năng nhận diện trực tiếp hoặc gián tiếp; xác định dữ liệu nào cần loại bỏ, che, tổng hợp hoặc thay bằng dữ liệu giả lập.
3. Chọn phương pháp phù hợp giữa synthetic data, masking, tokenization, pseudonymization, generalization và data minimization.
4. Thiết kế quy tắc che dữ liệu nhất quán giữa các bảng và phân hệ, giữ quan hệ khóa, quy tắc nghiệp vụ, tính toán và khả năng kiểm thử.
5. Lập quy trình sao chép, biến đổi, kiểm tra, cấp quyền, lưu giữ và xóa dữ liệu kiểm thử có người chịu trách nhiệm và bằng chứng.
6. Xây dựng tiêu chí nghiệm thu để chứng minh bản sao đã được xử lý trước khi người dùng, đối tác hoặc nhà phát triển được truy cập.

Bài thuộc chương **Môi trường và phát hành** của module **ERP_IMPLEMENTATION**. Khi triển khai ERP, nhóm dự án cần quản lý môi trường, cấu hình, tích hợp, phân quyền, di chuyển dữ liệu, kiểm thử liên phòng ban, cutover và hỗ trợ vận hành. Bản sao production thường giúp tái hiện lỗi khó, kiểm tra hiệu năng và thử quy trình gần thực tế; đồng thời nó có thể mang theo tên, địa chỉ, mã số thuế, lương, tài khoản ngân hàng, công nợ, giá mua, hợp đồng và lịch sử giao dịch thật. Vì vậy, **quyền truy cập production không tự động kéo theo quyền xem dữ liệu production ở môi trường kiểm thử**.

## 1. Vì sao bản sao production cần được che?

**Production** là môi trường đang xử lý giao dịch thật. **Bản sao production** là tập dữ liệu được trích xuất hoặc phục hồi sang môi trường khác nhằm tái hiện trạng thái, lỗi, khối lượng hoặc quan hệ dữ liệu. Bản sao có thể gồm cơ sở dữ liệu chính, tệp đính kèm, tài liệu quét, log, dữ liệu tích hợp, bản sao lưu và dữ liệu ở công cụ báo cáo.

Môi trường không phải production vẫn có rủi ro cao:

- DEV/TEST có nhiều tài khoản kỹ thuật, quyền quản trị rộng và nhiều người dùng hơn production.
- Nhà phát triển, tư vấn, nhà cung cấp phần mềm hoặc đơn vị kiểm thử bên ngoài có thể không được phép xem dữ liệu thật.
- Dữ liệu thường được xuất ra máy cá nhân, tệp Excel, log, ảnh chụp màn hình hoặc công cụ phân tích.
- Môi trường thử có thể kết nối nhầm email, SMS, ngân hàng, cổng thanh toán, nhà vận chuyển hoặc dịch vụ hóa đơn thật.
- Bản sao cũ có thể bị quên sau khi dự án kết thúc, không có thời hạn xóa hoặc chủ sở hữu.
- Dữ liệu đã che một bảng nhưng vẫn còn nguyên trong bảng liên quan, tệp đính kèm, lịch sử thay đổi hoặc bản sao lưu.

### 1.1. Ví dụ rủi ro theo phân hệ ERP

| Phân hệ | Dữ liệu có thể lộ | Hậu quả nếu không kiểm soát |
|---|---|---|
| **Tài chính – kế toán** | Số tài khoản, số dư, khoản vay, hóa đơn, công nợ, giá vốn, báo cáo quản trị | Gian lận, lộ tình hình tài chính, truy cập trái phép hoặc tiết lộ bí mật kinh doanh |
| **Nhân sự – tiền lương** | Họ tên, địa chỉ, số định danh, lương, phụ cấp, tài khoản nhận lương, thông tin nghỉ phép | Xâm phạm đời tư, lộ thu nhập, nguy cơ mạo danh hoặc lừa đảo |
| **Mua hàng** | Nhà cung cấp, báo giá, điều khoản, tài khoản nhận tiền, hợp đồng | Lộ chiến lược mua, điều khoản thương mại và thông tin thanh toán |
| **Bán hàng/CRM** | Khách hàng, người liên hệ, lịch sử mua, giá riêng, chiết khấu, hạn mức tín dụng | Lộ danh sách khách, chính sách giá và quan hệ thương mại |
| **Kho và vận tải** | Địa chỉ giao, người nhận, lịch giao, lô hàng, vị trí kho, hàng giá trị cao | Lộ tuyến vận chuyển, tồn kho, địa điểm và hoạt động kinh doanh |
| **Tích hợp và hỗ trợ** | Token API, mật khẩu, log request/response, tệp đính kèm, thông tin định danh | Chiếm quyền kết nối, rò rỉ dữ liệu qua log hoặc hệ thống bên ngoài |

### 1.2. Mục tiêu của masking

Che dữ liệu không chỉ là thay tên người thành chuỗi ký tự. Một bộ dữ liệu kiểm thử tốt cần đồng thời đạt:

1. **Giảm khả năng nhận diện:** người không có thẩm quyền không thể dễ dàng xác định cá nhân, tổ chức hoặc tài khoản thật.
2. **Giữ tính nhất quán:** cùng một khách hàng xuất hiện trong đơn bán, hóa đơn, công nợ và CRM vẫn được thay bằng cùng một mã giả.
3. **Giữ đủ tính hữu ích:** quan hệ, kiểu dữ liệu, quy tắc kiểm tra, phân bố và tình huống nghiệp vụ cần thiết cho test vẫn hoạt động.
4. **Không tạo tác động thật:** không phát hành hóa đơn thật, chuyển tiền thật, gửi email/SMS thật hoặc gọi API production ngoài ý muốn.
5. **Có thể kiểm chứng và xóa:** biết dữ liệu lấy từ đâu, ai xử lý, ai truy cập, dùng đến khi nào và cách hủy an toàn.

Che dữ liệu không tự động làm cho mọi bản sao trở thành dữ liệu ẩn danh. Nếu một người vẫn có thể được nhận diện bằng cách kết hợp các trường, hoặc có thể tra ngược bằng bảng ánh xạ/khóa bí mật, dữ liệu vẫn có thể là dữ liệu cá nhân hoặc dữ liệu cần bảo vệ theo chính sách áp dụng.

## 2. Phân loại trước khi sao chép

Không nên chạy một công cụ masking chung cho toàn bộ cơ sở dữ liệu khi chưa hiểu cấu trúc và mục đích kiểm thử. Trước hết lập **data inventory** theo phân hệ, bảng, trường, tệp và luồng tích hợp.

### 2.1. Nhóm dữ liệu cần nhận diện

| Nhóm | Ví dụ ERP | Rủi ro/biện pháp xem xét |
|---|---|---|
| **Định danh trực tiếp** | Họ tên, số định danh, mã số thuế cá nhân, email, số điện thoại | Thay bằng dữ liệu giả, token hoặc xóa nếu không cần |
| **Định danh liên hệ/địa điểm** | Địa chỉ nhà, địa chỉ giao hàng, tọa độ, người nhận | Làm giả hoặc tổng quát hóa; cân nhắc bỏ chi tiết không cần |
| **Thông tin tài chính** | Tài khoản ngân hàng, số thẻ, lương, số dư, công nợ | Dùng giá trị thử không thể thanh toán; biến đổi số tiền theo kịch bản |
| **Thông tin thương mại** | Giá mua, giá bán riêng, chiết khấu, hạn mức, hợp đồng | Che, thay bằng giá giả có quan hệ hợp lý hoặc tổng hợp |
| **Thông tin xác thực/bảo mật** | Mật khẩu, API key, refresh token, private key, cookie, chứng thư | Xóa/thu hồi; tạo credential riêng cho môi trường thử, không chỉ đổi vài ký tự |
| **Dữ liệu giao dịch** | Đơn hàng, hóa đơn, phiếu nhập, phiếu xuất, thanh toán | Giữ cấu trúc và liên kết nếu cần kiểm thử; thay dữ liệu nhạy cảm và vô hiệu hóa tác động bên ngoài |
| **Dữ liệu tự do/tệp** | Ghi chú, email, PDF hợp đồng, ảnh CCCD, bản scan, nội dung ticket | Quét nội dung và metadata; redact hoặc loại bỏ toàn bộ tệp không cần |
| **Dữ liệu kỹ thuật** | Log, trace, URL, payload, thông báo lỗi | Loại token/PII, kiểm soát log và bản dump; giới hạn thời gian lưu |

### 2.2. Ma trận phân loại theo mục đích

Với mỗi trường, ghi ít nhất:

- Tên bảng/trường hoặc vị trí tệp.
- Ý nghĩa và chủ sở hữu dữ liệu.
- Mức nhạy cảm theo chính sách nội bộ.
- Có phải dữ liệu cá nhân, tài chính, bí mật kinh doanh hoặc thông tin xác thực không?
- Có cần giữ trong test không? Nếu có, phục vụ test case nào?
- Phương pháp xử lý, người duyệt, môi trường được phép nhận và thời hạn lưu.

Ví dụ:

| Trường | Có cần cho test? | Cách xử lý đề xuất | Lý do |
|---|---|---|---|
| Mã khách hàng | Có, để giữ khóa tham chiếu | Token ổn định như CUST-T0001 | Kiểm tra liên kết đơn hàng/công nợ |
| Tên khách hàng | Thường không cần tên thật | Sinh tên giả | Kiểm tra hiển thị và tìm kiếm |
| Mã số thuế | Chỉ cần định dạng hoặc tình huống kiểm tra | Dùng mã giả không thuộc đối tượng thật hoặc bộ test được quản lý | Không đưa mã thật vào môi trường rộng |
| Email/số điện thoại | Cần định dạng và kiểm tra gửi nhận | Dùng miền/số thử không định tuyến đến người thật | Tránh gửi thông báo thật |
| Tài khoản ngân hàng | Cần thử cấu trúc, không cần tài khoản thật | Dùng tài khoản sandbox/giả được ngân hàng mô phỏng chấp nhận | Không tạo giao dịch tiền thật |
| Số dư công nợ | Có, để kiểm thử đối soát | Giữ số liệu giả lập hoặc biến đổi theo kịch bản có kiểm soát | Giữ phép cân đối và tình huống quá hạn |
| Token API production | Không | Thu hồi/xóa, cấp token sandbox riêng | Credential không được mang sang môi trường khác |
| Ghi chú tự do | Chỉ khi test tìm kiếm/hiển thị | Quét, thay thông tin định danh hoặc bỏ nội dung | PII thường bị bỏ sót trong văn bản tự do |

### 2.3. Phân loại theo khả năng nhận diện

- **Nhận diện trực tiếp:** một trường riêng lẻ có thể chỉ ra chủ thể, ví dụ số định danh hoặc email cá nhân.
- **Nhận diện gián tiếp:** một nhóm trường kết hợp có thể nhận diện, ví dụ chức danh hiếm + chi nhánh nhỏ + ngày nghỉ + mức lương.
- **Dữ liệu nhạy cảm theo ngữ cảnh:** giá mua của một hợp đồng, mức chiết khấu cho khách chiến lược hoặc lịch sản xuất có thể không phải dữ liệu cá nhân nhưng vẫn là bí mật kinh doanh.
- **Thông tin xác thực:** có thể không phải PII nhưng có khả năng mở quyền truy cập; cần xóa/thu hồi thay vì chỉ che hiển thị.

Không được kết luận dữ liệu an toàn chỉ vì đã thay tên. Một bản ghi vẫn có thể nhận diện qua mã, địa chỉ, lịch sử giao dịch, ngày tháng hoặc kết hợp với nguồn khác.

## 3. Chọn phương pháp che phù hợp

### 3.1. Các phương pháp thường dùng

| Phương pháp | Cách hoạt động | Khi phù hợp | Hạn chế cần biết |
|---|---|---|---|
| **Synthetic data** | Tạo dữ liệu giả hoàn toàn theo mô hình và quy tắc nghiệp vụ | DEV, demo, test chức năng, đào tạo | Có thể thiếu phân bố hoặc ngoại lệ giống production nếu tạo không tốt |
| **Static masking** | Biến đổi dữ liệu một lần trước khi nạp vào môi trường không production | Bản sao phục vụ SIT/UAT hoặc tái hiện lỗi | Cần kiểm soát mọi bản sao và tệp phát sinh; không đảo ngược nếu thiết kế đúng |
| **Dynamic masking** | Che dữ liệu khi truy vấn/hiển thị theo vai trò | Môi trường có nhiều nhóm quyền, hỗ trợ giới hạn | Dữ liệu gốc vẫn còn trong kho; người có quyền cao hoặc đường xuất khác có thể thấy |
| **Tokenization** | Thay giá trị thật bằng token, có thể có kho ánh xạ riêng | Giữ quan hệ và đôi khi cần quy trình truy xuất có kiểm soát | Kho token là tài sản nhạy cảm; nếu tra ngược được thì không phải ẩn danh |
| **Pseudonymization** | Thay định danh bằng mã giả ổn định | Phân tích chuỗi giao dịch, đối chiếu cùng chủ thể | Có thể nhận diện lại nếu còn khóa hoặc dữ liệu phụ trợ |
| **Generalization** | Giảm độ chi tiết, ví dụ tuổi thành nhóm, địa chỉ thành tỉnh | Báo cáo, phân tích xu hướng, kiểm thử phân nhóm | Có thể làm mất tình huống biên cần kiểm thử |
| **Suppression/deletion** | Bỏ trường, bản ghi hoặc tệp không cần thiết | Khi dữ liệu không có giá trị cho mục đích test | Có thể làm gãy quan hệ hoặc không tái hiện được nghiệp vụ |
| **Shuffling/permutation** | Hoán đổi giá trị giữa các bản ghi | Một số trường số liệu hoặc phân phối thống kê | Có thể vô tình ghép lại danh tính hoặc phá tính hợp lệ nếu áp dụng không đúng |

### 3.2. Static masking, pseudonymization và anonymization khác nhau

- **Static masking** là cách biến đổi bản sao trước khi người dùng kiểm thử truy cập. Mục tiêu là không để giá trị thật xuất hiện trong môi trường đích.
- **Pseudonymization** thay định danh bằng mã giả nhưng vẫn giữ khả năng liên kết hoặc khôi phục thông qua thông tin bổ sung/khóa. Vì vậy vẫn phải kiểm soát như dữ liệu có thể nhận diện.
- **Anonymization** hướng tới việc không còn khả năng nhận diện cá nhân một cách hợp lý trong bối cảnh sử dụng, kể cả khi kết hợp dữ liệu phụ trợ. Đây là tiêu chuẩn khó hơn việc thay tên hoặc xóa một trường.

Một bảng hash không muối của số điện thoại hoặc mã số thuế không mặc nhiên an toàn: không gian giá trị có thể đoán được và bị dò ngược. Nếu cần token ổn định, dùng cơ chế được thiết kế cho mục đích đó, quản lý khóa riêng, giới hạn người truy cập và không đưa bảng ánh xạ vào bản sao kiểm thử.

### 3.3. Chọn phương pháp theo loại kiểm thử

| Mục tiêu test | Cách xử lý phù hợp |
|---|---|
| Kiểm thử giao diện và workflow cơ bản | Synthetic data, xóa dữ liệu thật không cần |
| Kiểm thử luồng đơn hàng–giao hàng–hóa đơn–công nợ | Static masking ổn định, giữ khóa liên kết và quan hệ nghiệp vụ |
| Tái hiện lỗi hiếm chỉ xảy ra với cấu trúc dữ liệu production | Bản sao chọn lọc, masking tĩnh, giới hạn quyền và thời hạn rất rõ |
| Kiểm thử báo cáo tổng hợp | Generalization, aggregation hoặc dữ liệu tổng hợp |
| Kiểm thử tích hợp email/SMS/ngân hàng | Endpoint sandbox và địa chỉ/credential thử; không dùng đích thật |
| Kiểm thử hiệu năng | Dữ liệu tổng hợp có phân bố và khối lượng gần mục tiêu; chỉ dùng bản sao đã xử lý khi thật sự cần |
| Hỗ trợ nhà cung cấp bên ngoài | Synthetic data hoặc bản sao đã masking; không cấp quyền production mặc định |

**Ưu tiên dùng dữ liệu tổng hợp hoặc dữ liệu giả lập.** Chỉ dùng bản sao production khi có lý do cụ thể, dữ liệu cần thiết không thể tạo hợp lý bằng cách khác và đã có phê duyệt phù hợp.

## 4. Giữ tính nhất quán và giá trị kiểm thử

Masking làm dữ liệu ít nhạy cảm hơn nhưng có thể phá hỏng quan hệ ERP nếu biến đổi tùy tiện. Cần thiết kế **quy tắc biến đổi theo miền dữ liệu**, không chỉ theo từng cột riêng lẻ.

### 4.1. Giữ khóa và quan hệ giữa phân hệ

Ví dụ cùng khách hàng xuất hiện ở:

**Customer master → Sales order → Delivery → Invoice → AR ledger → Receipt → CRM activity.**

Nếu tên/mã khách được thay khác nhau ở từng bảng, các báo cáo và luồng đối chiếu sẽ không chạy. Dùng một bảng token hóa nhất quán trong job masking:

| Giá trị gốc trong vùng xử lý hạn chế | Giá trị trong môi trường test |
|---|---|
| Mã khách hàng thật | CUST-T0001 |
| Tên khách hàng thật | Công ty Kiểm thử Sao Bắc |
| Email thật | buyer-0001@example.invalid |
| Số điện thoại thật | 0000000001 (chỉ dùng nếu hệ thống chấp nhận số thử không định tuyến) |
| Địa chỉ thật | 12 Đường Mô phỏng, Phường Kiểm thử, TP. Mẫu |

Trong toàn bộ bảng đơn hàng, hóa đơn, công nợ và thu tiền, khóa khách hàng được thay **cùng một giá trị CUST-T0001**. Giá trị minh họa không đại diện cho cá nhân hoặc doanh nghiệp có thật. Nếu cột bị ràng buộc định dạng, hãy tạo bộ giá trị thử được dành riêng và bảo đảm không thể kích hoạt giao dịch thật.

### 4.2. Giữ quy tắc nghiệp vụ

Một bộ dữ liệu được che vẫn nên giữ các quan hệ cần thiết:

- Tổng dòng hàng = số lượng × đơn giá, sau đó áp dụng chiết khấu/thuế theo kịch bản.
- Tổng hóa đơn, công nợ, khoản thu và số dư còn lại phải đối chiếu được.
- Đơn bán phải tham chiếu đúng khách; giao hàng phải tham chiếu đơn; hóa đơn phải tham chiếu giao hàng/đơn; thu tiền phải tham chiếu công nợ.
- PO, GR, hóa đơn nhà cung cấp và thanh toán phải giữ đúng quan hệ.
- Lô, serial, vị trí kho và trạng thái kiểm định phải còn phù hợp với số lượng.
- Vai trò tạo, duyệt và ghi sổ phải giữ được các trường hợp phân tách nhiệm vụ.

Nếu cần thay số tiền để che bí mật thương mại, không nên cộng/trừ độc lập từng dòng. Chọn một chiến lược có kiểm soát, ví dụ thay đơn giá theo tỷ lệ nhất quán cho cùng nhóm hàng, giữ công thức thuế và kiểm tra tổng ở mọi chứng từ liên quan. Nếu mục tiêu test cần giá trị chính xác, dùng bộ dữ liệu tổng hợp đã xác định thay vì cố giữ mọi giá trị production.

### 4.3. Ngày tháng và thời gian

Ngày sinh, ngày tuyển dụng, ngày giao dịch, ngày nghỉ phép, ngày đến hạn và ngày hóa đơn có thể giúp nhận diện chủ thể hoặc làm lộ hoạt động kinh doanh. Có thể:

- Dịch ngày theo một độ lệch nhất quán cho cùng miền dữ liệu để giữ thứ tự và khoảng thời gian.
- Thay ngày bằng các mốc giả lập có kiểm soát, đồng thời giữ quan hệ trước/sau, hạn thanh toán và kỳ kế toán.
- Tổng quát hóa thời gian thành tuần/tháng nếu chỉ cần kiểm thử báo cáo tổng hợp.
- Giữ các mốc đặc biệt của test case nhưng tạo dữ liệu chủ thể giả và tách môi trường khỏi lịch thật.

Không dịch ngày tùy tiện từng bảng. Nếu ngày đơn hàng dịch 10 ngày nhưng ngày giao, ngày hóa đơn và ngày thu tiền không đổi, quy trình sẽ trở nên vô lý hoặc tạo sai kỳ kế toán.

### 4.4. Văn bản tự do và tệp đính kèm

Các trường dễ bị bỏ sót:

- Ghi chú trên đơn mua/đơn bán, nội dung email, ticket hỗ trợ.
- Tên người trong phần mô tả, chữ ký email, số điện thoại trong ghi chú.
- PDF hợp đồng, hóa đơn scan, phiếu giao hàng, ảnh chứng từ, hồ sơ nhân sự.
- Metadata của tệp: tên file, tác giả, đường dẫn, thời gian, comment và thuộc tính tài liệu.
- Log request/response, stack trace, payload API, bản dump và báo cáo xuất ra.

Quy trình masking phải quét cả **bảng, tệp, log và vùng lưu tạm**. Nếu không thể che tệp một cách đáng tin cậy, bỏ tệp khỏi bản sao và thay bằng tài liệu mẫu. Không coi việc thay tên trong bảng chính là đã xử lý hết dữ liệu nhạy cảm.

## 5. Quy trình sao chép và masking có kiểm soát

### Bước 1 — Nêu mục đích và xin phê duyệt

Yêu cầu phải nêu:

- Mục tiêu kiểm thử: lỗi nào, luồng nào, phiên bản nào, cần bao nhiêu dữ liệu?
- Vì sao synthetic data hoặc dữ liệu ít nhạy cảm hơn không đáp ứng?
- Các môi trường đích, nhóm người dùng và nhà cung cấp sẽ truy cập.
- Trường/bảng/tệp cần giữ, trường cần che, thời hạn và cách xóa.
- Người phê duyệt nghiệp vụ, data owner, IT/security và đầu mối bảo vệ dữ liệu theo quy định nội bộ.

Không tạo bản sao chỉ vì “có thể cần sau này”. Phạm vi dữ liệu phải tương xứng với mục đích test.

### Bước 2 — Lập data inventory và mapping

Liệt kê nguồn, bảng, trường, tệp, khóa ngoại, bảng lịch sử, bảng audit, kho dữ liệu, log và các hệ thống tích hợp. Xác định dữ liệu nào có thể bị lộ qua liên kết gián tiếp. Đánh dấu owner, phương pháp masking và kiểm tra cần chạy.

### Bước 3 — Chuẩn bị vùng staging hạn chế

Nếu cần trích xuất dữ liệu thật, đưa dữ liệu vào vùng staging được bảo vệ với:

- Mã hóa khi truyền và khi lưu; khóa được quản lý tách khỏi dữ liệu.
- Quyền tối thiểu, tài khoản cá nhân, xác thực mạnh và log truy cập.
- Hạn chế xuất file, clipboard, tải xuống hoặc kết nối không cần thiết.
- Không gửi dữ liệu staging đến nhà phát triển/nhà cung cấp nếu chưa được phép.
- Thời gian tồn tại ngắn; chỉ người được phân công mới chạy job biến đổi.

**Không phục hồi nguyên bản vào một môi trường DEV/TEST có nhiều người truy cập rồi mới tính chuyện che.** Nếu bản sao chưa được xử lý đã được đưa vào môi trường thiếu kiểm soát, rủi ro đã phát sinh trước khi masking hoàn tất.

### Bước 4 — Vô hiệu hóa tác động bên ngoài

Trước khi nạp dữ liệu vào môi trường đích:

- Chặn route tới endpoint production; thay bằng sandbox hoặc mock service.
- Xóa/thu hồi token, mật khẩu, khóa riêng, chứng thư và thông tin kết nối production.
- Tắt job gửi email/SMS, thanh toán, hóa đơn, vận tải, đồng bộ đối tác và batch tự động không cần cho test.
- Thay địa chỉ nhận mặc định bằng hộp thư thử; thêm banner “TEST – KHÔNG PHÁT HÀNH THẬT”.
- Kiểm tra webhook, lịch chạy, queue, retry và tài khoản service.

### Bước 5 — Thực hiện masking theo thứ tự phụ thuộc

Một trình tự thường dùng:

1. Khóa/đóng băng bản trích xuất và tạo mã RUN.
2. Xóa credential và cấu hình tích hợp production.
3. Xác định master data và token map cho khách hàng, nhà cung cấp, nhân viên, hàng hóa.
4. Biến đổi các bảng master và giữ khóa tham chiếu ổn định.
5. Biến đổi giao dịch, lịch sử, audit và dữ liệu liên quan theo cùng mapping.
6. Che văn bản tự do, tệp đính kèm, log, dữ liệu tìm kiếm và cache.
7. Nạp dữ liệu đã xử lý vào môi trường đích.
8. Xóa dữ liệu staging và bảng ánh xạ theo chính sách; nếu phải giữ mapping để tái lập thì lưu ở kho tách biệt, hạn chế quyền và có thời hạn.

### Bước 6 — Kiểm tra sau masking

Không chỉ chạy script thành công. Cần kiểm tra:

- Các trường nhạy cảm không còn giá trị thật trong mọi bảng, tệp, log và export thuộc phạm vi.
- Không còn credential hoặc endpoint production hoạt động.
- Khóa chính/khóa ngoại và quan hệ nghiệp vụ vẫn hợp lệ.
- Số lượng bản ghi, tổng giá trị và quy tắc cân đối nằm trong ngưỡng được phê duyệt.
- Các test case trọng yếu chạy được bằng dữ liệu đã che.
- Quyền người dùng và log truy cập đúng chính sách.
- Không thể gửi giao dịch thử ra khách hàng, nhà cung cấp, ngân hàng hoặc cơ quan bên ngoài thật.

### Bước 7 — Cấp quyền, theo dõi và thu hồi

Chỉ mở môi trường khi người chịu trách nhiệm đã ký kết quả kiểm tra. Cấp quyền theo nhóm và thời hạn; theo dõi tải xuống, truy vấn lớn, thay đổi quyền và xuất dữ liệu. Khi hết mục đích, khóa truy cập, xóa môi trường/tệp/bản sao lưu theo quy trình, ghi nhận bằng chứng và xử lý khóa token nếu không còn cần.

## 6. Ví dụ quy tắc masking cho một bản sao ERP

Giả sử dự án cần tái hiện lỗi đối chiếu từ luồng **đơn bán → giao hàng → hóa đơn → công nợ → thu tiền**. Mục tiêu là giữ được quan hệ giao dịch và các trường hợp hóa đơn một phần, trả hàng, thanh toán thiếu; không cần biết danh tính khách hàng thật.

### 6.1. Quy tắc mẫu

| Nhóm dữ liệu | Trước masking | Sau masking | Kiểm tra |
|---|---|---|---|
| Khách hàng | Mã/tên/địa chỉ/email/điện thoại thật | Mã token ổn định, tên giả, địa chỉ mẫu, email miền example.invalid, số thử không định tuyến | Cùng khách trong SO, invoice, AR, receipt dùng một token |
| Người liên hệ | Tên và số cá nhân thật | Tên giả và số thử | Không còn tên/số thật trong ghi chú hoặc tệp |
| Nhà cung cấp | Mã, người liên hệ, tài khoản ngân hàng thật | Token nhà cung cấp, người liên hệ giả, tài khoản sandbox | PO/AP/payment liên kết đúng; không thể chuyển tiền thật |
| Nhân viên | Tên, số định danh, lương, email thật | Mã EMP-T, tên giả; lương thay bằng bộ giá trị test nếu không cần số thật | Phân quyền, phê duyệt và tổng payroll vẫn chạy theo kịch bản |
| Đơn hàng/hóa đơn | Số chứng từ và quan hệ thật | Mã test hoặc giữ mã nội bộ đã được duyệt, không thể nhầm chứng từ thật | Liên kết chứng từ, tổng tiền và trạng thái vẫn hợp lệ |
| Giá thương mại | Giá mua/giá bán/chiết khấu thật | Bộ giá giả theo tỷ lệ hoặc bộ dữ liệu tổng hợp | Công thức chiết khấu, thuế, lãi gộp và tổng tiền khớp |
| Ghi chú/tệp | Email, PDF, chữ ký, địa chỉ thật | Redact hoặc thay tài liệu giả | Quét lại nội dung và metadata |
| Token/API | Credential production | Xóa/thu hồi, tạo credential sandbox | Thử kết nối chỉ tới endpoint giả lập |

### 6.2. Ví dụ giữ đối soát sau khi che

Dữ liệu giả lập:

| Chứng từ | Số lượng/giá trị |
|---|---:|
| SO-T0001 | 10 chiếc × 500.000 = **5.000.000 đồng** |
| DL-T0001 | Giao 8 chiếc |
| INV-T0001 | Lập hóa đơn 8 chiếc = **4.000.000 đồng** |
| RT-T0001 | Khách trả 1 chiếc |
| CM-T0001 | Giảm công nợ 1 × 500.000 = **500.000 đồng** |
| RC-T0001 | Khách thanh toán **2.000.000 đồng** |

Kết quả kiểm tra:

- Số đã giao: 8 chiếc; số trả: 1 chiếc; còn 2 chiếc chưa giao theo trạng thái đơn hàng.
- Doanh thu sau giảm: 4.000.000 − 500.000 = **3.500.000 đồng**.
- Phải thu còn lại sau thanh toán: 3.500.000 − 2.000.000 = **1.500.000 đồng**.
- Tất cả chứng từ cùng tham chiếu một mã khách giả, không còn tên, địa chỉ, email hoặc số điện thoại thật.

Số liệu là ví dụ huấn luyện, không phản ánh một doanh nghiệp. Mục tiêu là chứng minh masking giữ được **logic và quan hệ**, không phải giữ danh tính hoặc số tiền production.

## 7. Kiểm thử chất lượng masking

### 7.1. Kiểm tra mức che và rò rỉ

| Kiểm tra | Cách thực hiện | Tiêu chí đạt |
|---|---|---|
| Quét trường định danh | Tìm mẫu email, số điện thoại, mã số thuế, số định danh, địa chỉ và tên theo quy tắc đã lập | Không còn giá trị thật trong phạm vi cần che; ngoại lệ có owner và căn cứ |
| Quét tệp đính kèm | OCR/tìm kiếm nội dung, tên file, metadata và comment | Không còn tài liệu nhận diện thật không được phép |
| Quét log và export | Kiểm tra payload, trace, báo cáo, file tạm và bản dump | Không lộ PII, token, mật khẩu, khóa hoặc endpoint production |
| Kiểm tra khóa | Đối chiếu PK/FK và quan hệ nghiệp vụ | Không có khóa mồ côi hoặc liên kết sai ngoài ngưỡng được duyệt |
| Kiểm tra tính nhất quán | Cùng một thực thể xuất hiện ở nhiều phân hệ | Cùng token/mã giả trên tất cả quan hệ |
| Kiểm tra utility | Chạy SIT/UAT, báo cáo và tình huống biên | Ca trọng yếu vẫn thực hiện được và số liệu cân đối |
| Kiểm tra môi trường | Thử email, webhook, API, thanh toán, hóa đơn | Không có tác động ra hệ thống production |
| Kiểm tra quyền | Thử tài khoản theo vai trò, thử truy cập trái phép | Chỉ người được cấp mới truy cập; thao tác được ghi log |

### 7.2. Phát hiện dữ liệu thật còn sót

Một vài trường hợp cần đặc biệt lưu ý:

- Bảng chính đã che nhưng bảng lịch sử/audit vẫn giữ giá trị cũ.
- Tên người trong ghi chú hoặc mô tả không nằm trong danh mục trường đã lập.
- Ảnh chụp chứng từ và PDF không bị script SQL xử lý.
- Bản sao lưu trước masking vẫn còn trong kho lưu trữ hoặc snapshot.
- Cache, search index, data warehouse và báo cáo đã nạp dữ liệu thật.
- Bảng token map bị sao chép cùng database sang môi trường test.
- Credential production nằm trong file cấu hình, biến môi trường, secret store hoặc log.

**Nếu phát hiện dữ liệu thật sau khi mở môi trường**, phải xử lý như một sự cố dữ liệu: hạn chế truy cập, bảo toàn log, xác định phạm vi và người đã truy cập, thông báo theo quy trình nội bộ/pháp lý, sửa và kiểm tra lại trước khi mở lại. Không xóa log sự cố để che dấu việc lộ dữ liệu.

### 7.3. Tiêu chí nghiệm thu bản sao đã che

Một bản sao chỉ được cấp cho nhóm test khi hồ sơ có:

1. Yêu cầu và phê duyệt sử dụng dữ liệu cho mục đích cụ thể.
2. Data inventory và mapping trường nhạy cảm.
3. Mã RUN, nguồn và thời điểm trích xuất, phiên bản job masking.
4. Báo cáo số bản ghi, lỗi biến đổi và ngoại lệ được duyệt.
5. Kết quả quét rò rỉ trên bảng, tệp, log, export và bản sao lưu trong phạm vi.
6. Kết quả kiểm tra khóa, quan hệ, số liệu và test case nghiệp vụ.
7. Xác nhận đã thay endpoint/credential và vô hiệu hóa tác động production.
8. Danh sách nhóm/người được cấp quyền, thời hạn, nơi lưu và thời điểm xóa.
9. Người có thẩm quyền chấp nhận kết quả trước khi mở môi trường.

## 8. Quản lý refresh, retention và xóa dữ liệu

### 8.1. Không refresh tùy tiện

Mỗi lần refresh production copy có thể đưa dữ liệu thật mới vào môi trường test. Cần xem refresh như một **quy trình phát hành dữ liệu**:

- Có lịch và mục đích rõ, không tự động đồng bộ liên tục.
- Mỗi lần chạy có mã yêu cầu, phê duyệt, snapshot, job version và người chịu trách nhiệm.
- Bản sao mới đi qua staging/masking/validation trước khi người dùng truy cập.
- Quyền truy cập cũ được rà soát; tài khoản đã rời dự án bị thu hồi.
- Bản sao cũ, tệp export và snapshot cũ được xóa theo lịch, không để tồn song song vô thời hạn.

### 8.2. Thời hạn lưu theo mục đích

| Mục đích | Cách xác định thời hạn |
|---|---|
| Tái hiện lỗi cụ thể | Giữ đến khi issue được xác minh/đóng và hoàn tất nhu cầu điều tra đã duyệt |
| SIT/UAT theo đợt | Giữ trong thời gian test, retest và sign-off cần thiết |
| Hiệu năng | Chỉ giữ khối lượng/dataset đủ cho phép đo; xóa sau khi báo cáo được chấp nhận |
| Hỗ trợ nhà cung cấp | Chỉ cấp dữ liệu tối thiểu trong thời hạn hợp đồng/ticket và thu hồi sau bàn giao |
| Đào tạo/demo | Ưu tiên dữ liệu tổng hợp; không giữ production copy chỉ để tiện demo |

Không có một thời hạn chung phù hợp cho mọi loại dữ liệu. Cần tuân thủ yêu cầu pháp luật áp dụng, hợp đồng, chính sách lưu trữ và quyết định của chủ sở hữu dữ liệu. Nếu dữ liệu vẫn có thể nhận diện lại, không được coi là đã xóa nghĩa vụ bảo vệ chỉ vì đã token hóa.

### 8.3. Xóa an toàn và bằng chứng

Khi hết mục đích:

1. Ngừng truy cập và thu hồi tài khoản/secret liên quan.
2. Xóa database, object storage, tệp export, cache, search index và bản sao làm việc.
3. Xử lý snapshot/backup theo lịch vòng đời; bảo đảm dữ liệu đã xóa không được phục hồi trở lại môi trường đang mở.
4. Xóa bảng ánh xạ token nếu không còn mục đích hợp lệ; nếu phải lưu riêng, giữ quyền và thời hạn được duyệt.
5. Lưu biên bản xóa, phạm vi, người thực hiện, người xác nhận và các bản sao còn trong chu kỳ backup.

Không tuyên bố “đã xóa hoàn toàn” nếu backup bất biến còn tồn tại; phải mô tả chính xác lịch hết hạn và cách ngăn phục hồi dữ liệu chưa che.

## 9. Vai trò và trách nhiệm

| Vai trò | Trách nhiệm |
|---|---|
| **Data owner** | Xác định dữ liệu cần dùng, phân loại, phê duyệt quy tắc biến đổi và chấp nhận chất lượng sau masking. |
| **Process owner/key user** | Xác nhận các kịch bản nghiệp vụ phải được giữ để kiểm thử; không yêu cầu giữ dữ liệu thật nếu dữ liệu giả đáp ứng mục đích. |
| **IT/DBA** | Trích xuất trong vùng được phép, thực hiện job, quản lý khóa, quyền, log, môi trường và xóa bản sao. |
| **Security/privacy/legal** | Thẩm định rủi ro, cơ sở sử dụng, quyền truy cập, nhà cung cấp, biện pháp bảo vệ và quy trình sự cố theo thẩm quyền. |
| **Đối tác ERP** | Chỉ nhận dữ liệu đã được phép và đã xử lý theo hợp đồng; tuân thủ môi trường, quyền, lưu trữ và xóa. |
| **PM/PMO** | Quản lý yêu cầu, lịch refresh, phụ thuộc, bằng chứng, thời hạn và cổng cấp quyền. |
| **QA/test lead** | Kiểm tra utility, tính nhất quán, báo cáo lỗi và xác nhận bộ dữ liệu đủ cho test case. |

Người viết hoặc chạy script masking không nên tự là người duy nhất xác nhận an toàn. Cần kiểm tra độc lập bởi owner hoặc người được giao trách nhiệm, nhất là khi bản sao chứa dữ liệu cá nhân, tài chính hoặc bí mật thương mại.

## 10. Mẫu runbook và checklist bàn giao

### 10.1. Mẫu yêu cầu tạo bản sao kiểm thử

| Trường | Nội dung cần ghi |
|---|---|
| Mã yêu cầu | MASK-REQ-001 |
| Mục tiêu | Tái hiện lỗi đối soát AR trong phiên bản ERP đang thử |
| Nguồn | Production database và tệp liên quan, ghi rõ thời điểm snapshot |
| Phạm vi | Customer, SO, Delivery, Invoice, AR, Receipt; bỏ các bảng không liên quan |
| Môi trường đích | TEST-ERP-02, vùng lưu và nhóm người dùng được phép |
| Trường cần che | Tên, email, điện thoại, địa chỉ, mã định danh, tài khoản ngân hàng, ghi chú, file đính kèm |
| Quy tắc giữ utility | Giữ khóa liên kết, trạng thái, quan hệ chứng từ, công thức tiền và ngày tương đối |
| Phương pháp | Static masking; token ổn định; dữ liệu giả; loại bỏ credential |
| Người duyệt | Data owner, IT/security và process owner theo thẩm quyền |
| Thời hạn | Ngày bắt đầu, ngày hết hạn, điều kiện xóa |
| Bằng chứng cần có | Job log, masking report, scan report, reconciliation, UAT smoke test |

### 10.2. Checklist trước khi mở quyền

- [ ] Có yêu cầu và phê duyệt đúng mục đích, phạm vi, môi trường và thời hạn.
- [ ] Đã lập inventory cho bảng, trường, tệp, log, cache, index và backup liên quan.
- [ ] Đã loại bỏ/thu hồi credential và kết nối production.
- [ ] Đã che định danh trực tiếp, gián tiếp, thông tin tài chính và bí mật thương mại theo quy tắc.
- [ ] Cùng thực thể có token nhất quán giữa các phân hệ.
- [ ] Đã kiểm tra khóa, số liệu, trạng thái và quan hệ giao dịch.
- [ ] Đã quét dữ liệu còn sót trong tệp, ghi chú, log và export.
- [ ] Đã thử endpoint để xác nhận không gửi email/SMS/tiền/hóa đơn/giao dịch thật.
- [ ] Quyền được cấp theo vai trò, người dùng và thời hạn; có log.
- [ ] Có kế hoạch refresh, retention, xóa và xử lý sự cố.
- [ ] Owner độc lập đã xem bằng chứng và ký cho phép mở môi trường.

## 11. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách tránh |
|---|---|---|
| Phục hồi nguyên production vào TEST rồi mới che | Dữ liệu thật đã có thể bị truy cập hoặc sao chép trước khi masking | Biến đổi trong vùng staging hạn chế trước khi mở môi trường |
| Chỉ che tên và email | Có thể nhận diện qua số định danh, địa chỉ, tài khoản, ghi chú hoặc dữ liệu kết hợp | Dùng inventory và kiểm tra cả định danh gián tiếp |
| Hash trường định danh rồi gọi là ẩn danh | Có thể dò ngược, đặc biệt khi miền giá trị nhỏ | Dùng tokenization/pseudonymization có quản lý khóa hoặc synthetic data; đánh giá khả năng tái nhận diện |
| Che mỗi bảng chính | Bảng audit, log, file và cache còn nguyên dữ liệu | Quét toàn bộ bản sao, tệp và luồng dữ liệu liên quan |
| Random hóa khóa từng bảng | Gãy quan hệ đơn hàng–hóa đơn–công nợ | Dùng mapping ổn định theo thực thể và miền dữ liệu |
| Che số tiền độc lập từng chứng từ | Sai tổng, công nợ và báo cáo | Biến đổi theo quy tắc nhất quán hoặc tạo dữ liệu tổng hợp |
| Để credential production trong bản sao | Người test có thể tác động hệ thống thật | Thu hồi secret, thay endpoint sandbox và kiểm tra kết nối |
| Cấp quyền quản trị cho tất cả tester | Khó kiểm soát xem/tải/sửa dữ liệu | RBAC, least privilege, tài khoản cá nhân và thời hạn |
| Refresh không qua masking | Đưa dữ liệu thật mới trở lại môi trường test | Refresh luôn đi qua staging, masking, validation và phê duyệt |
| Không xóa bản sao cũ | Rủi ro tồn tại lâu dài, khó biết ai đang giữ dữ liệu | Lịch retention, xóa có bằng chứng và quản lý backup |

## 12. Bài tập ứng dụng và tự đối chiếu

### Bài 1 — Xác định trường cần che

Một bản sao ERP có các trường: mã khách hàng, tên công ty, mã số thuế, email người liên hệ, số điện thoại, địa chỉ giao hàng, tổng giá trị đơn, mã lô hàng, ghi chú giao hàng và token API.

**Yêu cầu:** Phân loại trường nào cần che/xóa, trường nào có thể giữ hoặc biến đổi, và trường nào phải thu hồi hoàn toàn.

**Tự đối chiếu:** Mã khách có thể token ổn định nếu cần giữ quan hệ; tên, mã số thuế, email, điện thoại và địa chỉ cần che/thay hoặc tổng quát hóa theo mục đích. Tổng giá trị đơn và mã lô có thể giữ hoặc biến đổi theo yêu cầu test, nhưng giá thương mại có thể nhạy cảm. Ghi chú cần quét văn bản tự do. **Token API production phải thu hồi/xóa**, thay bằng credential sandbox; không chỉ đổi vài ký tự.

### Bài 2 — Giữ liên kết giữa phân hệ

Khách hàng thật xuất hiện trong customer master, SO, invoice, AR và receipt. Script tạo năm mã giả khác nhau cho năm bảng, khiến báo cáo tuổi nợ không liên kết được.

**Yêu cầu:** Nêu nguyên nhân và cách sửa.

**Tự đối chiếu:** Script đã biến đổi theo từng bảng thay vì theo thực thể. Cần tạo một mapping token ổn định cho khách hàng trong vùng xử lý hạn chế, dùng cùng token ở tất cả bảng liên quan và kiểm tra lại khóa ngoại, báo cáo AR, receipt allocation. Không đưa bảng mapping ngược vào môi trường test.

### Bài 3 — Tính toán sau masking

Một bộ test giả có hóa đơn **4.000.000 đồng**, hàng trả lại **500.000 đồng**, khách đã thanh toán **2.000.000 đồng**.

**Yêu cầu:** Tính doanh thu sau giảm và phải thu còn lại. Nêu bằng chứng cần lưu để chứng minh masking không làm hỏng nghiệp vụ.

**Tự đối chiếu:** Doanh thu sau giảm = **3.500.000 đồng**; phải thu còn lại = **1.500.000 đồng**. Cần lưu báo cáo masking, token mapping theo quyền hạn, liên kết hóa đơn–hàng trả–credit note–receipt, kết quả đối soát AR và test case đã chạy. Không cần giữ danh tính khách hàng thật để chứng minh phép tính.

### Bài 4 — Refresh dữ liệu trước UAT

Nhóm dự án muốn refresh TEST bằng production copy vào tối thứ Sáu để chạy UAT sáng thứ Hai. Nhà phát triển đề nghị khôi phục thẳng bản backup vào TEST để tiết kiệm thời gian, rồi chạy script che trong sáng thứ Hai.

**Yêu cầu:** Có thể mở quyền cho UAT ngay sau restore không? Hãy nêu thứ tự và các cổng phải qua.

**Tự đối chiếu:** Không mở quyền khi bản sao còn dữ liệu thật. Phải phê duyệt mục đích/phạm vi, phục hồi vào vùng staging hạn chế, vô hiệu hóa endpoint/credential production, chạy masking, quét trường/tệp/log, kiểm tra khóa và số liệu, smoke test, xác nhận độc lập rồi mới mở quyền. Nếu không đủ thời gian cho các bước này, dùng dataset đã masking từ trước hoặc dữ liệu tổng hợp để UAT; không bỏ qua cổng an toàn vì áp lực lịch.

### Bài 5 — Dữ liệu đã thay tên nhưng vẫn nhận diện được

Một bảng nhân sự đã thay họ tên thành EMP-0001, nhưng vẫn giữ nguyên ngày sinh, chức danh hiếm, địa điểm làm việc nhỏ và mức lương chính xác. Người dùng nội bộ có thể đoán ra nhân viên.

**Yêu cầu:** Vì sao masking chưa đủ? Đề xuất cách giảm rủi ro mà vẫn kiểm thử được báo cáo lương.

**Tự đối chiếu:** Các thuộc tính kết hợp vẫn có thể nhận diện gián tiếp. Có thể tổng quát hóa tuổi/địa điểm, thay mức lương bằng phân bố hoặc dữ liệu tổng hợp, giảm chi tiết chức danh, chỉ giữ các nhóm cần cho test, hạn chế quyền và kiểm tra nguy cơ tái nhận diện. Nếu test cần một trường hợp lương đặc biệt, tạo hồ sơ nhân viên giả đáp ứng điều kiện thay vì giữ người thật.

## Ghi nhớ

Không đưa bản sao production vào môi trường kiểm thử có nhiều người truy cập trước khi xử lý dữ liệu. Hãy bắt đầu từ **mục đích, inventory, owner và phê duyệt**, ưu tiên dữ liệu tổng hợp, chỉ sao chép phần cần thiết, che định danh trực tiếp và gián tiếp, giữ quan hệ ERP bằng token ổn định, loại credential production, quét cả tệp/log/cache/backup và kiểm tra lại tính hữu ích nghiệp vụ. Mỗi lần refresh phải qua quy trình staging → masking → validation → cấp quyền; mỗi bản sao phải có thời hạn, kế hoạch xóa và bằng chứng. **Masking thành công phải vừa giảm khả năng nhận diện, vừa giữ đủ dữ liệu và quan hệ để kiểm thử đúng mục tiêu.**
