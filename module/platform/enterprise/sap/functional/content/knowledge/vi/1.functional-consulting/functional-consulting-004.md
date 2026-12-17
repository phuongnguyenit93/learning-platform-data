# Xác định chủ quy trình, người dùng nghiệp vụ và trách nhiệm giữa các nhóm

## 1. Vì sao phải xác định trách nhiệm trước khi cấu hình?

Một quy trình SAP có thể chạy qua nhiều phòng ban và nhiều phân hệ. Mua hàng tạo đơn mua, kho ghi nhận nhận hàng, kế toán công nợ xử lý hóa đơn, bộ phận thanh toán thực hiện chi trả. Nếu chỉ giao việc theo màn hình hoặc phân hệ, nhóm dự án có thể bỏ trống các câu hỏi nằm giữa các bước: ai xác nhận đã nhận đủ hàng, ai quyết định cách xử lý chênh lệch, ai chấp nhận kết quả kiểm thử và ai chịu trách nhiệm khi số liệu không khớp?

Xác định trách nhiệm giúp mỗi vấn đề có người xử lý, mỗi quyết định có người có thẩm quyền và mỗi lần bàn giao có tiêu chí hoàn tất. Đây là công việc thiết kế cách phối hợp, không chỉ lập danh sách người tham gia họp.

Trong **SAP_FUNCTIONAL**, mục tiêu là cấu hình và kiểm chứng nghiệp vụ tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics. Vì vậy, functional cần biết ai có thể xác nhận quy tắc ở từng điểm, ai sở hữu dữ liệu, ai thực hiện trên hệ thống và ai có quyền chấp nhận kết quả đối chiếu giữa các phân hệ.

Sau bài này, người học có thể:

- Phân biệt chủ quy trình, người dùng nghiệp vụ, key user và functional consultant.
- Xác định trách nhiệm theo kết quả nghiệp vụ thay vì chỉ theo tên phân hệ.
- Lập ma trận trách nhiệm và quyền quyết định cho một quy trình xuyên phòng ban.
- Thiết kế điểm bàn giao giữa các nhóm với bằng chứng có thể kiểm tra.
- Giải quyết tình huống thiếu người quyết định hoặc xung đột giữa các nhóm.

## 2. Phân biệt những vai trò thường bị gọi lẫn

### 2.1. Chủ quy trình nghiệp vụ

**Chủ quy trình**, hay business process owner, là vai trò chịu trách nhiệm về kết quả của một quy trình trong phạm vi được giao. Người này cần có thẩm quyền xác nhận cách vận hành, cân bằng yêu cầu giữa các bộ phận và quyết định hoặc trình cấp có thẩm quyền quyết định các thay đổi nghiệp vụ.

Ví dụ, chủ quy trình mua hàng đến thanh toán cần quan tâm đến toàn bộ chuỗi từ nhu cầu mua đến hoàn tất nghĩa vụ thanh toán. Người phụ trách riêng khâu mua hàng có thể là chủ một đoạn quy trình, nhưng chưa chắc có quyền quyết định chính sách kế toán hoặc thanh toán. Khi tổ chức chưa có một người bao quát toàn chuỗi, cần xác định cơ chế phối hợp và cấp phân xử rõ ràng.

Chức danh quản lý không tự chứng minh quyền sở hữu quy trình. Phải xác nhận phạm vi, quyền quyết định, thời gian tham gia và người thay thế. Một người được ghi tên nhưng không thể ra quyết định sẽ không giải quyết được khoảng trống trách nhiệm.

### 2.2. Người dùng nghiệp vụ

**Người dùng nghiệp vụ**, hay business user, là người thực hiện hoặc giám sát công việc thực tế: nhân viên mua hàng, thủ kho, kế toán công nợ, nhân viên bán hàng, điều độ sản xuất hoặc kế toán quản trị.

Họ cung cấp thông tin mà sơ đồ cấp cao thường bỏ sót: chứng từ đến chậm, hàng giao từng phần, đổi đơn vị tính, xử lý cuối kỳ, hoặc ngoại lệ tại một nhà máy. Functional cần quan sát và hỏi người thực hiện, vì quy trình được mô tả trong quy định có thể khác cách vận hành đang diễn ra.

Người dùng hiểu một thao tác không đồng nghĩa có thẩm quyền thay đổi chính sách cho toàn doanh nghiệp. Khi ghi nhận yêu cầu, cần phân biệt đề xuất của người dùng với quyết định đã được phê duyệt.

### 2.3. Key user hoặc chuyên gia nghiệp vụ đại diện

**Key user** là người đại diện cho một phạm vi nghiệp vụ, hỗ trợ làm rõ yêu cầu, kiểm thử, hướng dẫn người dùng và kết nối với nhóm dự án. Có tổ chức gọi vai trò này là super user hoặc chuyên gia nghiệp vụ; phạm vi thực tế phải được thống nhất thay vì suy từ tên gọi.

Key user tốt cần biết các tình huống thường gặp và ngoại lệ, có khả năng giải thích, được người dùng tin cậy và có đủ thời gian tham gia. Không nên chọn chỉ vì người đó sử dụng máy tính nhanh hoặc đang rảnh.

Một key user có thể được ủy quyền xác nhận một số nội dung. Tuy nhiên, quyền phê duyệt chính sách, nghiệm thu hoặc chấp nhận rủi ro phải được nêu rõ; không tự động đi kèm danh xưng key user.

### 2.4. Functional consultant

Functional phân tích yêu cầu, giải thích lựa chọn của hệ thống, thiết kế quy trình, cấu hình trong phạm vi được giao và tổ chức kiểm chứng nghiệp vụ. Khi vấn đề liên quan nhiều phân hệ, functional phối hợp truy vết dữ liệu chủ, chứng từ và bút toán để xác định nguyên nhân.

Functional cần đề xuất phương án và chỉ ra tác động, nhưng không tự thay doanh nghiệp quyết định quy tắc thương mại, kế toán hoặc mức chấp nhận rủi ro. Ngược lại, người dùng cũng không cần tự biết cấu hình nào đáp ứng quy tắc; đó là phần chuyên môn của nhóm giải pháp.

### 2.5. Các nhóm hỗ trợ chuyên môn

| Vai trò hoặc nhóm | Trách nhiệm điển hình | Đầu vào cần nhận từ nghiệp vụ và functional |
|---|---|---|
| Trưởng nhóm functional hoặc đầu mối giải pháp | Giữ nhất quán thiết kế và giải quyết phụ thuộc xuyên phân hệ | Yêu cầu, quyết định, phạm vi tác động và các phương án |
| Nhóm phát triển, tích hợp | Xây dựng phần mở rộng, chương trình hoặc giao diện | Quy tắc, dữ liệu vào/ra, xử lý lỗi, tiêu chí kiểm thử |
| Nhóm dữ liệu và chủ dữ liệu | Chuẩn bị, quản lý chất lượng và chuyển đổi dữ liệu theo phân công | Định nghĩa dữ liệu, ánh xạ, kiểm tra và tiêu chí đối chiếu |
| Nhóm phân quyền | Thiết kế và quản lý quyền theo nhiệm vụ được duyệt | Vai trò nghiệp vụ, phạm vi tổ chức, hành động được phép và giới hạn |
| Nhóm nền tảng, vận hành kỹ thuật | Quản lý môi trường, dịch vụ và các hoạt động kỹ thuật được giao | Phụ thuộc, trình tự thay đổi, nhu cầu vận hành và mức ảnh hưởng |
| Quản lý kiểm thử | Điều phối kế hoạch, môi trường, thực thi và theo dõi lỗi | Yêu cầu cần bao phủ, tình huống nghiệp vụ và người xác nhận |
| Quản lý dự án, quản lý thay đổi | Điều phối phạm vi, nguồn lực, tiến độ và ảnh hưởng tổ chức | Rủi ro, quyết định còn thiếu, phụ thuộc và nhu cầu đào tạo |

Các vai trò này là cách tổ chức tham khảo. Một dự án nhỏ có thể giao nhiều vai trò cho cùng một người; dự án lớn có thể tách thành nhiều nhóm. Điều cần giữ rõ là trách nhiệm và quyền quyết định cho từng đầu việc.

## 3. Xác định chủ quy trình theo đầu ra và ranh giới

Không nên bắt đầu bằng câu hỏi “đây thuộc MM hay FI?”. Hãy bắt đầu bằng bốn câu hỏi:

1. Quy trình bắt đầu bởi sự kiện nào và kết thúc khi đạt kết quả gì?
2. Bộ phận nào thực hiện từng bước, bộ phận nào nhận kết quả của bước đó?
3. Ai chịu trách nhiệm khi kết quả toàn chuỗi không đạt yêu cầu?
4. Ai có quyền quyết định tại các điểm xung đột giữa các bộ phận?

### 3.1. Lập bản đồ quy trình trước khi gán tên

Ví dụ, có thể định nghĩa phạm vi mua hàng đến thanh toán là: bắt đầu từ nhu cầu mua được chấp nhận, kết thúc khi hàng hoặc dịch vụ, hóa đơn và thanh toán được xử lý theo quy tắc đã thống nhất. Dự án cần làm rõ có bao gồm lựa chọn nhà cung cấp, quản lý hợp đồng, trả hàng và xử lý khoản ứng trước hay không.

| Thành phần phạm vi | Câu hỏi cần làm rõ |
|---|---|
| Điểm bắt đầu | Nhu cầu do ai tạo và ai xác nhận hợp lệ? |
| Điểm kết thúc | Thanh toán xong là đủ hay còn phải đối chiếu và giải quyết khoản chênh lệch? |
| Đơn vị áp dụng | Công ty, nhà máy, kho hoặc khu vực nào nằm trong phạm vi? |
| Biến thể | Mua nhập kho, mua tiêu dùng, mua dịch vụ có cùng người phụ trách không? |
| Ngoại lệ | Nhận từng phần, trả hàng, hóa đơn đến trước và điều chỉnh do ai xử lý? |
| Chỉ tiêu kết quả | Theo dõi độ đúng dữ liệu, thời gian xử lý hay khoản treo như thế nào? |

Không cần mọi biến thể có cùng một chủ sở hữu vận hành. Có thể có chủ quy trình cấp toàn doanh nghiệp và chủ quy trình theo đơn vị, nhưng phải xác định nội dung nào do cấp nào quyết định.

### 3.2. Tiêu chí chọn người chịu trách nhiệm

Người được giao cần đáp ứng những điều kiện phù hợp với phạm vi:

- Hiểu mục tiêu và ảnh hưởng của quy trình tới các bộ phận liên quan.
- Có quyền quyết định hoặc một cơ chế trình quyết định khả thi.
- Có khả năng huy động người dùng tham gia thiết kế và kiểm thử.
- Có thời gian theo dõi vấn đề và xác nhận kết quả.
- Có người thay thế hoặc cách xử lý khi vắng mặt.

Nếu quyền quyết định nằm rải rác ở nhiều phòng ban, không nên ghi một người làm chủ toàn bộ rồi bỏ qua giới hạn quyền hạn. Có thể tách các quyết định cụ thể và chỉ định cấp điều phối chung.

### 3.3. Trách nhiệm xuyên phân hệ

| Quy trình | Nhóm nghiệp vụ cần đại diện | Điểm phối hợp SAP cần quan tâm |
|---|---|---|
| Mua hàng đến thanh toán | Mua hàng, kho, kế toán công nợ, thanh toán | Dữ liệu đối tác, vật tư, đơn mua, nhận hàng, hóa đơn và bút toán |
| Bán hàng đến thu tiền | Bán hàng, kho, giao nhận, kế toán phải thu | Khách hàng, giá, giao hàng, xuất hàng, hóa đơn và thu tiền |
| Sản xuất đến ghi nhận chi phí | Kế hoạch, sản xuất, kho, kiểm soát chi phí | Định mức, lệnh, tiêu hao, xác nhận, nhập thành phẩm và chi phí |
| Khóa kỳ và báo cáo | Kế toán, quản trị chi phí và các bộ phận phát sinh dữ liệu | Giao dịch chưa hoàn tất, kỳ ghi nhận, số dư và đối chiếu |

Chuyên môn phân hệ vẫn cần thiết. Tuy nhiên, khi kết quả sai ở cuối chuỗi, cần có đầu mối giữ trách nhiệm phối hợp, ngay cả khi nguyên nhân cuối cùng thuộc một nhóm khác.

## 4. Chọn người dùng đại diện đủ bao phủ thực tế

Một người dùng tại trụ sở không nhất thiết đại diện cho tất cả nhà máy. Cần lựa chọn đại diện theo những khác biệt thực sự ảnh hưởng đến quy trình.

Các chiều cần xem xét gồm:

- Công việc: người lập, người kiểm tra, người phê duyệt và người nhận kết quả.
- Đơn vị: công ty, nhà máy, kho, khu vực hoặc ca làm việc.
- Biến thể: mua vật tư khác mua dịch vụ; bán nội địa khác một biến thể xuất khẩu trong phạm vi dự án.
- Tần suất và mức độ phức tạp: giao dịch hàng ngày, ngoại lệ hiếm nhưng ảnh hưởng lớn, hoạt động cuối kỳ.
- Kinh nghiệm: người nắm quy tắc và người trực tiếp thao tác.

Trong hướng dẫn Fit-to-Standard cho SAP S/4HANA Cloud Public Edition, SAP phân biệt chuyên gia cấu hình phía triển khai với chuyên gia nghiệp vụ phía khách hàng đại diện cho các công việc trong quy trình; đầu mối cấu hình chính còn phụ trách chủ đề xuyên chức năng. Điều này cho thấy cần mời đúng người hiểu nghiệp vụ và đúng người hiểu giải pháp, thay vì chỉ chọn một đại diện theo tên phân hệ. [SAP Learning — Fit-to-Standard Analysis](https://learning.sap.com/courses/implementing-sap-s-4hana-cloud-public-edition/providing-an-overview-of-the-fit-to-standard-analysis-process_aa2f7030-617a-4679-997f-c937f8a8cc03).

### Ví dụ chọn đại diện

Một quy trình nhận hàng dùng tại hai nhà máy: nhà máy A nhận hàng nguyên xe vào ban ngày, nhà máy B thường nhận nhiều lần trong ca đêm. Nếu chỉ mời người từ A, dự án dễ bỏ sót việc xác nhận giao từng phần, người thay thế ngoài giờ và thời điểm chuyển thông tin cho kế toán.

Không cần mời mọi người vào mọi cuộc họp. Có thể giữ nhóm nòng cốt, sau đó mời đại diện phù hợp khi kiểm chứng biến thể. Quan trọng là có bằng chứng phạm vi nào đã được đại diện và phạm vi nào còn thiếu.

## 5. Dùng RACI để làm rõ trách nhiệm

### 5.1. Ý nghĩa của bốn ký hiệu

| Ký hiệu | Ý nghĩa | Câu hỏi kiểm tra |
|---|---|---|
| R — Responsible | Người hoặc nhóm trực tiếp thực hiện đầu việc | Ai làm và giao sản phẩm? |
| A — Accountable | Người chịu trách nhiệm cuối cùng đối với đầu việc trong phạm vi được xác định | Ai có thẩm quyền xác nhận hoàn thành hoặc quyết định? |
| C — Consulted | Người cần được tham vấn trước khi quyết định hoặc hoàn tất | Ý kiến của ai là đầu vào cần thiết? |
| I — Informed | Người cần được thông báo kết quả hoặc thay đổi | Ai cần biết để tiếp tục công việc? |

Trong ma trận của bài này, mỗi đầu việc có **một vai trò A** để tránh mơ hồ về đầu mối chịu trách nhiệm cuối cùng. Đây là quy ước thiết kế ma trận; nếu doanh nghiệp yêu cầu nhiều phê duyệt độc lập, cần tách thành các đầu việc hoặc quyết định riêng thay vì gom nhiều người vào một ô A.

Một người có thể đồng thời là A và R nếu phù hợp. Tuy nhiên, các bước cần kiểm tra hoặc phê duyệt độc lập phải tuân theo quy định phân công và phân quyền của tổ chức.

### 5.2. Ma trận minh họa cho một dự án

Bảng sau là phân công giả định. Các tên vai trò và quyền quyết định cần được dự án xác nhận trước khi áp dụng.

| Đầu việc hoặc kết quả | R | A | C | I |
|---|---|---|---|---|
| Mô tả quy trình hiện tại và ngoại lệ | Key user | Chủ quy trình | Người dùng trực tiếp, functional | Quản lý dự án |
| Phê duyệt quy tắc nghiệp vụ mục tiêu | Functional tổng hợp và trình phương án | Chủ quy trình có thẩm quyền | Key user, kế toán hoặc kiểm soát liên quan, trưởng nhóm giải pháp | Nhóm thực hiện |
| Xác nhận thiết kế giải pháp đáp ứng quy tắc đã duyệt | Functional phụ trách | Trưởng nhóm giải pháp | Chủ quy trình, các nhóm phân hệ và kỹ thuật bị ảnh hưởng | Quản lý dự án |
| Cấu hình và ghi hồ sơ thay đổi | Functional phụ trách | Trưởng nhóm functional được giao | Nhóm phân hệ liên quan, kỹ thuật khi cần | Quản lý kiểm thử |
| Xác nhận quy tắc và chất lượng dữ liệu chủ | Data steward hoặc người quản lý dữ liệu được giao | Chủ dữ liệu | Key user, functional | Nhóm dữ liệu |
| Xây dựng chương trình hoặc giao diện | Nhóm phát triển, tích hợp | Trưởng nhóm kỹ thuật phụ trách | Functional, đầu mối hệ thống nguồn và đích | Quản lý kiểm thử |
| Chạy kiểm thử tích hợp theo kịch bản | Functional và nhóm liên quan | Quản lý kiểm thử | Key user, chủ quy trình, nhóm kỹ thuật | Quản lý dự án |
| Xác nhận chấp nhận nghiệp vụ sau UAT | Key user thực hiện và tổng hợp | Chủ quy trình hoặc người được ủy quyền | Functional, quản lý kiểm thử | Quản lý dự án |
| Xác nhận dữ liệu chuyển đổi đạt tiêu chí nghiệp vụ | Nhóm dữ liệu lập đối chiếu, key user kiểm tra | Chủ dữ liệu | Functional, chủ quy trình | Quản lý cutover |
| Phê duyệt cấp quyền theo nhiệm vụ | Nhóm phân quyền lập phương án và thực hiện theo phê duyệt | Người phê duyệt quyền theo quy định tổ chức | Chủ quy trình, functional, nhóm kiểm soát liên quan | Người dùng và bộ phận hỗ trợ |
| Điều phối quyết định đưa hệ thống vào vận hành | Quản lý dự án hoặc đầu mối cutover | Người hoặc cấp quản trị được chỉ định cho quyết định go-live | Chủ quy trình, phụ trách kỹ thuật, kiểm thử và hỗ trợ | Các bên bị ảnh hưởng |

Cần đọc rõ kết quả của từng dòng. “Chạy kiểm thử tích hợp” khác “chấp nhận nghiệp vụ”. Quản lý kiểm thử có thể chịu trách nhiệm về việc thực thi và báo cáo, còn chủ quy trình chịu trách nhiệm chấp nhận kết quả nghiệp vụ trong thẩm quyền.

### 5.3. Kiểm tra chất lượng ma trận

Sau khi lập, hãy tìm những dấu hiệu sau:

- **Không có A:** đầu việc có thể bị treo vì không ai quyết định.
- **Có A nhưng không có R:** có người chịu trách nhiệm trên giấy nhưng không ai thực hiện.
- **Quá nhiều R không có đầu mối giao sản phẩm:** mỗi nhóm tưởng nhóm khác sẽ tổng hợp.
- **A không đủ thẩm quyền:** kết quả vẫn phải chờ một người chưa xuất hiện trong ma trận.
- **C quá rộng:** mọi việc phải chờ nhiều nhóm dù họ không cung cấp đầu vào cần thiết.
- **Thiếu I ở điểm bàn giao:** nhóm nhận không biết đầu vào đã thay đổi.
- **Không có người thay thế:** một người nghỉ phép làm ngừng cả chuỗi.

RACI hữu ích khi gắn với đầu việc có sản phẩm rõ ràng. Một dòng như “chịu trách nhiệm SAP” quá rộng để giúp điều phối.

## 6. Tách quyền quyết định khỏi trách nhiệm thực hiện

RACI không thay thế danh mục quyết định. Đặc biệt với quy trình xuyên phân hệ, cần biết ai quyết định nội dung gì và theo điều kiện nào.

| Loại quyết định | Người hoặc nhóm cần có thẩm quyền | Functional chuẩn bị gì? |
|---|---|---|
| Chính sách nghiệp vụ | Chủ quy trình và chủ chính sách liên quan | Vấn đề, phương án, tác động và ví dụ ngoại lệ |
| Thiết kế đáp ứng chính sách | Đầu mối giải pháp theo mô hình dự án | Khả năng hệ thống, phụ thuộc và bằng chứng thử nghiệm |
| Ý nghĩa và chất lượng dữ liệu | Chủ dữ liệu trong phạm vi tương ứng | Định nghĩa trường, quy tắc kiểm tra và sai lệch mẫu |
| Chấp nhận kết quả UAT | Chủ quy trình hoặc người được ủy quyền | Kết quả kiểm thử, phạm vi bao phủ và lỗi còn mở |
| Thay đổi phạm vi hoặc nguồn lực | Cấp quản lý có thẩm quyền theo dự án | Lợi ích, công sức, phụ thuộc và ảnh hưởng tiến độ |
| Chấp nhận rủi ro còn tồn tại | Vai trò có thẩm quyền với loại rủi ro đó | Mức ảnh hưởng, điều kiện sử dụng, biện pháp giảm và thời hạn xử lý |
| Cấp quyền hoặc giải phóng một giao dịch | Người được phân công theo chính sách vận hành | Nhiệm vụ, căn cứ và bằng chứng cần thiết |

Một chuyên gia kỹ thuật có thể xác nhận giao diện xử lý thành công, nhưng không tự xác nhận số liệu kế toán đã phù hợp với yêu cầu. Một chủ quy trình có thể duyệt quy tắc, nhưng việc đó không tự cấp quyền truy cập hệ thống cho họ hoặc cho nhân viên.

### Nội dung tối thiểu của một quyết định

Có thể ghi theo mẫu:

```text
Mã quyết định:
Vấn đề và phạm vi:
Các phương án đã xem xét:
Phương án được chọn và lý do:
Người có thẩm quyền quyết định:
Ngày quyết định và thời điểm hiệu lực:
Nhóm bị ảnh hưởng:
Việc cần thực hiện và người phụ trách:
Liên kết yêu cầu, thiết kế và kiểm thử:
Giới hạn, ngoại lệ hoặc điều kiện cần xem lại:
```

Mẫu này giúp tránh việc một ý kiến trao đổi miệng được hiểu thành phê duyệt áp dụng toàn hệ thống.

## 7. Thiết kế điểm bàn giao giữa các nhóm

Bàn giao tốt phải làm rõ **đầu vào**, **đầu ra**, **tiêu chí nhận**, **thời điểm** và **người xử lý khi không đạt**.

### 7.1. Ví dụ từ kho sang kế toán công nợ

| Thành phần | Nội dung cần thống nhất |
|---|---|
| Bên giao | Nhóm kho phụ trách nhận hàng |
| Bên nhận | Kế toán công nợ đối chiếu hóa đơn |
| Đầu ra bàn giao | Chứng từ nhận hàng đúng đơn mua, dòng hàng, số lượng, đơn vị tính và ngày |
| Tiêu chí nhận | Có thể truy vết giao dịch, không còn sai lệch chưa được giải thích ảnh hưởng tới đối chiếu |
| Thời điểm | Theo lịch hoặc thời hạn đã thống nhất trong quy trình |
| Ngoại lệ | Nhận chưa đủ, nhận sai, nhận bị đảo hoặc trả hàng phải có thông tin cập nhật |
| Đầu mối xử lý | Key user kho và kế toán công nợ; functional hỗ trợ khi nghi ngờ hành vi hệ thống |
| Bằng chứng | Chứng từ, trạng thái và thông tin xử lý ngoại lệ trong công cụ được sử dụng |

Việc một chứng từ đã lưu không tự chứng minh bên nhận đã có đầu vào phù hợp. Ví dụ, ghi nhận nhầm đơn vị tính có thể tạo chứng từ hợp lệ về kỹ thuật nhưng sai ý nghĩa nghiệp vụ.

### 7.2. Bàn giao vấn đề giữa các nhóm hỗ trợ

Khi functional chuyển một vấn đề cho nhóm kỹ thuật, cần kèm ca tái hiện, kết quả mong đợi, kết quả thực tế, môi trường, chứng từ và dữ liệu liên quan. Khi nhóm kỹ thuật báo đã sửa, functional cần xác minh hành vi nghiệp vụ trước khi đề nghị người dùng xác nhận.

Nhóm gửi cần giữ trách nhiệm phối hợp cho tới khi nhóm nhận xác nhận đã tiếp nhận. Sau đó, trách nhiệm theo dõi, điều tra và quyết định phải được ghi rõ theo quy trình hỗ trợ. Tránh để người dùng phải tự tìm nhóm tiếp theo vì mỗi nhóm đều cho rằng vấn đề không thuộc mình.

## 8. Phân biệt chủ quy trình, chủ dữ liệu và người ghi nhận

Một giao dịch có thể do một người thực hiện nhưng dùng dữ liệu do nhiều nhóm quản lý.

| Đối tượng hoặc dữ liệu | Các trách nhiệm cần tách |
|---|---|
| Vật tư | Ai định nghĩa thuộc tính dùng chung; ai quản lý thông tin theo nhà máy; ai xác nhận thuộc tính ảnh hưởng định giá hoặc kế hoạch |
| Khách hàng hoặc nhà cung cấp | Ai yêu cầu tạo; ai xác minh thông tin; ai quản lý điều kiện thương mại; ai quản lý thông tin kế toán hoặc thanh toán |
| Trung tâm chi phí | Ai định nghĩa mục đích và người phụ trách; ai quản lý hiệu lực; ai xác nhận việc sử dụng khi ghi nhận |
| Định mức và dữ liệu sản xuất | Ai xác nhận nội dung kỹ thuật; ai quản lý phiên bản hoặc hiệu lực; ai kiểm tra tác động đến kế hoạch và chi phí |
| Đơn mua, đơn bán hoặc lệnh | Ai lập; ai phê duyệt trong phạm vi quy định; ai tiếp nhận đầu ra; ai được sửa hoặc hủy |

Không phải đối tượng nào cũng có một chủ dữ liệu duy nhất cho mọi trường. Có thể tách theo miền thuộc tính, miễn là việc tạo, sửa, xác nhận và xử lý xung đột được mô tả rõ.

Nếu thuộc tính vật tư gây sai tài khoản hoặc sai kế hoạch, functional phải phối hợp với chủ dữ liệu và nhóm phân hệ bị ảnh hưởng. Không nên tự sửa dữ liệu chủ chỉ để vượt qua một ca kiểm thử mà không ghi lại lý do và phạm vi tác động.

Một hồ sơ quản trị dữ liệu tối thiểu nên có đối tượng, phạm vi tổ chức, chủ dữ liệu, người thực hiện, nguồn tham chiếu, tiêu chí chất lượng và cách xử lý yêu cầu thay đổi.

## 9. Ví dụ xuyên phòng ban: xử lý hàng khách trả lại

### 9.1. Bối cảnh học tập

Doanh nghiệp đã giao 20 sản phẩm cho khách. Khách thông báo trả lại 3 sản phẩm vì nghi ngờ lỗi chất lượng. Hàng vật lý đã đến kho, nhưng chưa có kết luận có thể bán lại hay phải xử lý theo cách khác. Bộ phận bán hàng muốn giải quyết nhanh cho khách; kho cần nơi lưu và trạng thái quản lý; bộ phận chất lượng cần kiểm tra; kế toán cần căn cứ cho điều chỉnh tài chính nếu phát sinh.

Đây là tình huống giả định để thiết kế trách nhiệm. Bài không quy định một luồng chứng từ hoặc thời điểm ghi nhận kế toán bắt buộc cho mọi hệ thống SAP.

### 9.2. Những câu hỏi không thể giao riêng cho một phân hệ

- Ai xác nhận yêu cầu trả hàng hợp lệ và liên hệ với khách?
- Ai xác nhận đã nhận đúng 3 sản phẩm và đúng hàng từng giao?
- Ai quyết định hàng được đưa lại vào sử dụng, sửa chữa hoặc xử lý khác?
- Khi nào có đủ điều kiện chấp nhận điều chỉnh cho khách?
- Ai xác nhận số lượng và giá trị liên quan đã được đối chiếu?
- Ai quyết định ngoại lệ khi muốn hoàn tiền trước kết luận chất lượng?

Nhóm SD không tự quyết định kết luận chất lượng; kho không tự quyết định chính sách điều chỉnh công nợ; kế toán không thể xác nhận đã nhận hàng chỉ bằng thông báo của khách.

### 9.3. Phân công minh họa

| Kết quả cần có | Người thực hiện | Người chịu trách nhiệm quyết định hoặc xác nhận | Bằng chứng bàn giao |
|---|---|---|---|
| Yêu cầu trả hàng được xác minh | Nhân viên bán hàng | Chủ quy trình trả hàng hoặc người được ủy quyền | Tham chiếu giao dịch gốc, lý do và phạm vi chấp nhận |
| Hàng trả thực nhận và được quản lý đúng | Nhân viên kho | Người phụ trách kho trong thẩm quyền | Số lượng 3 sản phẩm, nhận dạng hàng và trạng thái quản lý |
| Kết luận chất lượng và hướng xử lý | Nhân sự chất lượng được giao | Người có thẩm quyền chất lượng | Kết quả kiểm tra, quyết định xử lý và điều kiện liên quan |
| Điều chỉnh cho khách theo quy tắc đã duyệt | Nhóm nghiệp vụ được giao phối hợp kế toán | Người phê duyệt theo chính sách điều chỉnh | Căn cứ phê duyệt, chứng từ và giá trị được chấp nhận |
| Đối chiếu toàn chuỗi hoàn tất | Key user bán hàng và kế toán, phối hợp kho | Chủ quy trình trả hàng | Liên kết chứng từ, số lượng và giá trị được giải thích đầy đủ |
| Thiết kế và cấu hình hỗ trợ luồng đã duyệt | Các functional liên quan | Trưởng nhóm giải pháp | Thiết kế, thay đổi và kết quả kiểm thử xuyên quy trình |

### 9.4. Xử lý xung đột

Nếu bán hàng yêu cầu điều chỉnh ngay nhưng kế toán chỉ chấp nhận sau kiểm tra, functional nên:

1. Ghi rõ hai mục tiêu và tình huống ngoại lệ, không quy kết nhóm nào gây chậm.
2. Xác định chính sách hiện có và người có thẩm quyền với từng quyết định.
3. Mô tả các phương án vận hành cùng ảnh hưởng đến khách hàng, tồn kho và số liệu tài chính.
4. Trình đúng cấp quyết định; nếu vượt thẩm quyền từng chủ bộ phận, dùng cơ chế phân xử của dự án hoặc doanh nghiệp.
5. Chỉ sau khi có quyết định, cập nhật thiết kế, vai trò, dữ liệu và kiểm thử liên quan.
6. Thông báo cho các nhóm nhận đầu ra và xác nhận họ hiểu cùng một quy tắc.

Functional có thể đề xuất cơ chế phân biệt trạng thái tiếp nhận, kết luận xử lý và điều chỉnh tài chính để các nhóm nhìn rõ tiến độ. Việc chọn cơ chế cụ thể phải được kiểm chứng với khả năng của hệ thống đang triển khai.

## 10. Tổ chức workshop và nghiệm thu đúng người

### 10.1. Trước workshop

Mỗi buổi cần có phạm vi, câu hỏi cần giải quyết, quyết định dự kiến và người cần tham gia. Gửi trước tình huống, sơ đồ hoặc chứng từ mẫu để người dùng chuẩn bị bằng chứng.

Một cuộc họp cần ra quyết định nhưng chỉ có người cung cấp thông tin sẽ dễ kết thúc bằng danh sách câu hỏi chưa giải quyết. Nếu người quyết định không tham gia, cần thống nhất cách trình sau họp và thời hạn phản hồi.

### 10.2. Trong workshop

Functional nên phân biệt bốn loại kết quả:

- Thông tin thực tế đã được xác nhận.
- Giả định còn cần kiểm tra.
- Quyết định đã được người có thẩm quyền chấp nhận.
- Vấn đề còn mở, có người phụ trách và hạn xử lý.

Cần làm rõ ngoại lệ bằng ví dụ cụ thể: ai làm gì, dùng dữ liệu nào, khi nào và chuyển cho ai. Câu “bộ phận kế toán sẽ xử lý” chưa đủ nếu gồm nhiều nhóm công nợ, sổ cái và thanh toán.

### 10.3. Khi kiểm thử và nghiệm thu

Người từng giải thích nghiệp vụ nên tham gia kiểm tra giải pháp tương ứng, đồng thời cần có đại diện cho các biến thể chưa được người đó bao phủ. Người thực hiện kiểm thử, người tổng hợp kết quả và người phê duyệt nghiệm thu có thể khác nhau.

Tài liệu SAP về triển khai Public Edition mô tả chuyên gia nghiệp vụ phía khách hàng thực hiện kiểm thử chấp nhận và xác nhận kết quả. Dự án vẫn cần xác định phạm vi ủy quyền và người có thẩm quyền nghiệm thu trong tổ chức của mình. [SAP Learning — Core Fit-to-Standard Activities](https://learning.sap.com/courses/exploring-core-sap-cloud-implementation-tasks/providing-an-overview-of-the-fit-to-standard-analysis-process_c87983ca-450e-4fb3-b5aa-4f58405f811b).

Một xác nhận nghiệm thu cần nêu phạm vi đã kiểm, kết quả, lỗi còn mở, giới hạn và điều kiện chấp nhận. Chữ ký hoặc trạng thái “đã duyệt” không làm rõ các nội dung đó nếu thiếu bằng chứng đi kèm.

## 11. Duy trì trách nhiệm khi chuyển sang vận hành

Vai trò dự án không tự động trở thành vai trò hỗ trợ lâu dài. Trước khi bàn giao, cần xác định:

| Nội dung | Điều cần làm rõ |
|---|---|
| Tiếp nhận yêu cầu | Người dùng báo ở đâu, ai theo dõi và thông tin nào bắt buộc? |
| Hỗ trợ nghiệp vụ ban đầu | Key user nào hỗ trợ theo đơn vị hoặc ca làm việc? |
| Điều tra chức năng | Nhóm functional nào phân tích quy trình, dữ liệu và cấu hình? |
| Điều tra kỹ thuật | Khi nào chuyển nhóm phát triển, tích hợp, phân quyền hoặc nền tảng? |
| Quyết định nghiệp vụ | Ai phê duyệt cách xử lý ngoại lệ hoặc thay đổi quy tắc? |
| Xác nhận phục hồi | Ai kiểm tra kết quả và xác nhận nghiệp vụ tiếp tục được? |
| Chuyển thay đổi | Ai phê duyệt và ai thực hiện theo cơ chế vận hành? |
| Người thay thế | Khi đầu mối vắng mặt hoặc ngoài giờ, chuyển cho ai? |

Một phiếu sự cố cần có đầu mối theo dõi, nhóm đang điều tra, người được yêu cầu quyết định và trạng thái rõ ràng. Có thể đổi nhóm xử lý khi có bằng chứng mới, nhưng không để mất trách nhiệm điều phối trong quá trình chuyển.

Cũng cần tách sự cố khỏi yêu cầu thay đổi. Nếu hệ thống chạy đúng quy tắc đã được nghiệm thu nhưng người dùng muốn một cách làm mới, đó là nội dung cần được đánh giá thay đổi. Nếu quy tắc đã thống nhất bị thực hiện sai, cần điều tra nguyên nhân và khắc phục theo quy trình sự cố hoặc lỗi.

## 12. Những lỗi phân công thường gặp

| Biểu hiện | Hệ quả | Cách sửa |
|---|---|---|
| Ghi “business” là người phê duyệt | Không biết ai có quyền quyết định | Ghi vai trò cụ thể, phạm vi và người đảm nhiệm |
| Chỉ có functional trong workshop | Thiết kế dựa vào giả định của nhóm triển khai | Mời người thực hiện và người có quyền xác nhận nghiệp vụ |
| Key user bị giao toàn bộ quyết định | Có thể vượt thẩm quyền và thiếu đại diện | Xác định ủy quyền, người trình và người phê duyệt |
| Chia trách nhiệm chỉ theo phân hệ | Bỏ trống điểm bàn giao và kết quả toàn chuỗi | Lập bản đồ end-to-end và chỉ định đầu mối phối hợp |
| Để nhóm kỹ thuật quyết định quy tắc | Giải pháp có thể đúng kỹ thuật nhưng sai ý định nghiệp vụ | Functional mô tả phương án, chủ nghiệp vụ quyết định trong thẩm quyền |
| Có tên người nhưng không có thời gian | Phản hồi và kiểm thử bị chậm | Xác nhận năng lực tham gia và nguồn lực với quản lý |
| Không cập nhật sau thay đổi nhân sự | Phiếu việc và phê duyệt gửi sai người | Có người thay thế và lịch rà soát danh sách |
| Nghiệm thu theo lời nói | Khó biết đã chấp nhận gì và còn giới hạn nào | Ghi phạm vi, bằng chứng, lỗi mở và người xác nhận |
| Nhầm RACI với quyền hệ thống | Người có trách nhiệm vẫn không thao tác được hoặc có quyền quá rộng | Thiết kế và kiểm thử quyền riêng theo nhiệm vụ |

## 13. Bài tập thực hành

### Đề bài

Một nhà máy muốn thay đổi cách xử lý nguyên vật liệu xuất cho sản xuất. Tổ trưởng sản xuất nói số lượng thực tế thường khác kế hoạch; kho muốn ghi nhận nhanh theo yêu cầu trên ca; kế toán quản trị muốn nhìn thấy lý do chênh lệch để phân tích chi phí. Functional PP đề xuất thay đổi một bước trong luồng, trong khi functional MM cho rằng dữ liệu vật tư và đơn vị tính cần được kiểm tra trước.

Giám đốc nhà máy có thể điều phối các bộ phận tại nhà máy. Quy tắc phân tích chi phí dùng chung nhiều nhà máy thuộc thẩm quyền của phụ trách kiểm soát chi phí cấp công ty. Chưa có kết luận nguyên nhân là dữ liệu, thao tác hay thiết kế. Dự án có nhóm dữ liệu, nhóm phân quyền và nhóm phát triển riêng.

Hãy thực hiện:

1. Xác định chủ quy trình hoặc cơ chế chịu trách nhiệm xuyên bộ phận, đồng thời nêu giới hạn thẩm quyền.
2. Chọn những người dùng cần tham gia làm rõ tình huống.
3. Lập tối thiểu sáu đầu việc, mỗi đầu việc có R, A và sản phẩm bàn giao.
4. Nêu hai điểm bàn giao cần kiểm chứng giữa sản xuất, kho và kế toán quản trị.
5. Đề xuất cách xử lý bất đồng giữa hai nhóm functional.
6. Xác định người có thể nghiệm thu nghiệp vụ và các bằng chứng cần trước nghiệm thu.

### Gợi ý tự đối chiếu

**Về chủ quy trình:** Có thể giao đầu mối nhà máy điều phối chuỗi xuất vật tư và sử dụng trong sản xuất, nhưng phải làm rõ quyết định nào thuộc nhà máy. Quy tắc phân tích chi phí dùng chung cần phụ trách kiểm soát chi phí cấp công ty quyết định. Nếu thay đổi vượt ranh giới này, cần phối hợp hoặc trình đúng cấp, không để một functional tự quyết.

**Về đại diện người dùng:** Cần tổ trưởng hoặc người ghi nhận tại sản xuất, người xuất kho, key user kế hoạch nếu bước đó liên quan, kế toán quản trị và chủ dữ liệu vật tư. Nên có đại diện ca làm việc có ngoại lệ thực tế. Nhóm kỹ thuật hoặc phân quyền tham gia khi có vấn đề thuộc chuyên môn tương ứng.

**Ví dụ phân công:**

| Đầu việc | R | A | Sản phẩm |
|---|---|---|---|
| Thu thập các giao dịch chênh lệch và cách làm thực tế | Key user sản xuất và kho | Đầu mối quy trình tại nhà máy | Mẫu chứng từ, trình tự và ngoại lệ |
| Kiểm tra đơn vị tính và thuộc tính dữ liệu vật tư liên quan | Nhóm dữ liệu phối hợp functional | Chủ dữ liệu được giao | Kết quả đối chiếu và sai lệch xác nhận |
| Xác định nhu cầu phân tích chênh lệch chi phí | Kế toán quản trị và functional CO | Phụ trách kiểm soát chi phí cấp công ty | Quy tắc và tiêu chí chấp nhận |
| So sánh phương án xử lý xuyên PP, MM và CO | Các functional liên quan | Trưởng nhóm giải pháp | Phương án, tác động và đề xuất |
| Thực hiện cấu hình hoặc sửa theo phương án được duyệt | Nhóm thực hiện tương ứng | Trưởng nhóm chuyên môn được giao | Thay đổi có hồ sơ và kết quả kiểm tra |
| Chạy kiểm thử xuyên quy trình | Functional cùng key user | Quản lý kiểm thử | Kịch bản, chứng từ và kết quả đối chiếu |
| Nghiệm thu phần vận hành tại nhà máy | Key user tổng hợp kết quả | Chủ quy trình trong thẩm quyền | Xác nhận phạm vi vận hành và giới hạn |
| Nghiệm thu phần phân tích chi phí dùng chung | Kế toán quản trị kiểm tra | Phụ trách kiểm soát chi phí cấp công ty | Xác nhận số liệu và quy tắc phân tích |

**Về bàn giao:** Cần kiểm chứng yêu cầu hoặc căn cứ xuất vật tư từ sản xuất sang kho, sau đó đối chiếu số lượng và giá trị ghi nhận với đối tượng chi phí liên quan. Bằng chứng phải cùng vật tư, đơn vị tính, đối tượng sản xuất và thời gian phù hợp; không chỉ so tổng của hai báo cáo có phạm vi khác nhau.

**Về bất đồng:** Hai nhận định PP và MM là giả thuyết cần kiểm chứng. Thu thập giao dịch mẫu, đối chiếu dữ liệu và trình tự, tái hiện vấn đề rồi đánh giá phương án. Trưởng nhóm giải pháp điều phối quyết định chuyên môn; chủ nghiệp vụ xác nhận quy tắc. Không chọn phương án dựa vào nhóm nào báo lỗi trước.

**Về nghiệm thu:** Người có thẩm quyền từng phạm vi xác nhận phần tương ứng. Cần kết quả cho luồng thường và ngoại lệ, dữ liệu dùng kiểm thử, chứng từ, số liệu chi phí liên quan và danh sách giới hạn. Nếu thay đổi ảnh hưởng quyền hoặc chương trình, cần bổ sung bằng chứng kiểm thử tương ứng.

## 14. Mẫu kiểm tra trước khi chốt phân công

Một danh sách trách nhiệm có thể dùng để làm việc khi đáp ứng các điều kiện sau:

- Quy trình có điểm bắt đầu, điểm kết thúc và biến thể nằm trong phạm vi.
- Có người chịu trách nhiệm cho kết quả xuyên các bước, cùng giới hạn thẩm quyền rõ ràng.
- Người dùng đại diện đủ cho công việc và ngoại lệ quan trọng.
- Mỗi đầu việc có người thực hiện, người xác nhận và sản phẩm cụ thể.
- Chủ dữ liệu, người phê duyệt quyền và người thực hiện hệ thống được phân biệt.
- Điểm bàn giao có tiêu chí nhận và cách xử lý khi đầu vào không đạt.
- Quyết định còn thiếu có người phụ trách và thời hạn.
- Có người thay thế, cách phân xử xung đột và cơ chế cập nhật khi chuyển sang vận hành.

Khi những điều này được làm rõ, functional có thể tập trung vào thiết kế và kiểm chứng giải pháp với đúng người, đồng thời truy được trách nhiệm từ dữ liệu chủ đến chứng từ, bút toán và kết quả nghiệp vụ.
