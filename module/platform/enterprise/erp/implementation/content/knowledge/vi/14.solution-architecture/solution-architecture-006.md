# Ranh giới dữ liệu, danh tính và kiểm soát truy cập

## 1. Vì sao phải thiết kế ranh giới dữ liệu và truy cập từ kiến trúc?

ERP thường tập trung dữ liệu của nhiều pháp nhân, đơn vị kinh doanh, nhà máy, kho, bộ phận và vai trò vào một nền tảng. Người dùng cần xem đủ dữ liệu để hoàn thành công việc, nhưng không phải ai cũng được xem mọi công ty, sửa mọi thông tin nhà cung cấp, phê duyệt mọi khoản chi hoặc truy cập dữ liệu lương và tài chính. Một thiết kế cho phép đăng nhập thành công nhưng không kiểm soát đúng **người dùng nào được làm gì trên dữ liệu nào, trong ngữ cảnh nào** vẫn là một kiến trúc chưa an toàn.

Ranh giới dữ liệu và kiểm soát truy cập phải được quyết định trước khi cấu hình chi tiết. Chúng ảnh hưởng đến mô hình tổ chức, cách triển khai ERP, cấu trúc dữ liệu chủ, tích hợp, báo cáo, di chuyển dữ liệu, kiểm thử, hỗ trợ vận hành và cả khả năng mở rộng sau này. Nếu chỉ xử lý quyền ở cuối dự án, doanh nghiệp có thể phải sửa lại mô hình công ty, tách dữ liệu, thiết kế lại giao diện hoặc chạy lại UAT.

Trong dịch vụ **ERP_IMPLEMENTATION**, kiến trúc giải pháp cần kết nối lựa chọn nền tảng, khảo sát fit–gap, thiết kế To-Be, cấu hình, tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban, chuyển đổi hệ thống và hỗ trợ vận hành. Bài này tập trung vào ba câu hỏi kiến trúc liên quan chặt chẽ với nhau:

1. **Ranh giới dữ liệu:** dữ liệu thuộc pháp nhân, đơn vị hoặc miền nghiệp vụ nào; ai sở hữu, ai được chia sẻ và dữ liệu được lưu ở đâu?
2. **Danh tính:** hệ thống xác định một người, một tài khoản kỹ thuật hoặc một đối tác bên ngoài là ai như thế nào?
3. **Kiểm soát truy cập:** danh tính đó được phép xem, tạo, sửa, phê duyệt hoặc xuất dữ liệu nào, trong điều kiện nào và có dấu vết gì?

### Kết quả học tập

Sau bài này, người học có thể:

- Phân biệt tenant, pháp nhân, company code, đơn vị kinh doanh, nhà máy, kho và miền dữ liệu.
- Chọn mô hình dữ liệu dùng chung, tách biệt hoặc kết hợp dựa trên rủi ro và yêu cầu vận hành.
- Thiết kế luồng danh tính tập trung, SSO, MFA và vòng đời cấp/thu hồi tài khoản.
- Chọn cách phân quyền RBAC, ABAC hoặc kết hợp; xác định phạm vi dữ liệu và quyền thao tác.
- Thiết kế SoD, quản lý quyền đặc quyền, tài khoản dịch vụ và truy cập của bên thứ ba.
- Xác định yêu cầu audit, kiểm thử truy cập và bằng chứng nghiệm thu.

## 2. Phân biệt các ranh giới tổ chức và dữ liệu

Các khái niệm dưới đây thường xuất hiện cùng nhau trong ERP nhưng không thể thay thế lẫn nhau:

| Khái niệm | Ý nghĩa | Ví dụ | Ảnh hưởng kiến trúc |
| --- | --- | --- | --- |
| **Tenant** | Phạm vi khách hàng/đơn vị thuê dịch vụ trong nền tảng SaaS hoặc phạm vi cô lập logic của một giải pháp | Tập đoàn T dùng một tenant ERP SaaS | Ranh giới cấu hình, danh tính, dữ liệu và quản trị cấp cao |
| **Pháp nhân (legal entity)** | Tổ chức có tư cách pháp lý và nghĩa vụ kế toán/thuế riêng theo luật áp dụng | Công ty T Việt Nam, Công ty T Singapore | Báo cáo, hóa đơn, sổ sách, quyền phê duyệt và trách nhiệm dữ liệu |
| **Company code / đơn vị ghi sổ** | Đơn vị tổ chức kế toán trong ERP; cách ánh xạ cụ thể tùy sản phẩm | Mã công ty VN01 | Sổ cái, kỳ kế toán, tiền tệ, công nợ và báo cáo |
| **Business unit** | Đơn vị quản trị theo ngành hàng hoặc hoạt động kinh doanh | Bán lẻ, phân phối, dịch vụ | Phân quyền theo phạm vi nghiệp vụ và báo cáo quản trị |
| **Plant / nhà máy / cơ sở** | Địa điểm sản xuất, cung ứng hoặc quản lý tồn kho | Nhà máy HN01 | Quy trình sản xuất, hoạch định, kho và vận chuyển |
| **Warehouse / kho** | Địa điểm hoặc cấu trúc lưu trữ hàng | K01, K02 | Xem tồn, điều chỉnh, xuất/nhập và kiểm kê |
| **Profit center / cost center** | Chiều quản trị lợi nhuận hoặc chi phí | PC-RETAIL, CC-FIN | Phân tích kết quả và phân bổ chi phí |
| **Data domain / miền dữ liệu** | Nhóm dữ liệu có owner, chính sách và vòng đời riêng | Nhà cung cấp, nhân sự, khách hàng, sản phẩm | Quyền tạo/sửa, chất lượng, chia sẻ và lưu trữ |

**Không được mặc định một kho là một pháp nhân, hoặc một business unit là một tenant.** Một pháp nhân có thể có nhiều kho; một tenant có thể chứa nhiều pháp nhân; một miền dữ liệu nhà cung cấp có thể được dùng chung nhưng mỗi công ty có điều khoản mua hàng và tài khoản kế toán riêng.

### 2.1. Xác định ranh giới theo mục đích

Trước khi chọn cấu hình, hãy trả lời:

- **Ranh giới pháp lý:** ai là chủ thể chịu trách nhiệm đối với hóa đơn, hợp đồng, nhân sự và dữ liệu?
- **Ranh giới kế toán:** dữ liệu nào phải được ghi sổ và báo cáo riêng theo pháp nhân?
- **Ranh giới vận hành:** đơn vị nào quản lý kho, mua hàng, bán hàng, sản xuất và phê duyệt?
- **Ranh giới bảo mật:** người dùng thuộc đơn vị nào được phép truy cập dữ liệu nào?
- **Ranh giới chia sẻ:** dữ liệu nào cần dùng chung, dữ liệu nào chỉ được chia sẻ một phần hoặc sau khi che/mã hóa?
- **Ranh giới lưu trữ:** dữ liệu phải được lưu ở khu vực, hệ thống hoặc thời hạn nào theo yêu cầu áp dụng?

Các câu trả lời cần được chủ quy trình, kế toán, pháp chế/tuân thủ, bảo mật, chủ dữ liệu và kiến trúc sư giải pháp thống nhất. Không nên để một mình đội kỹ thuật tự suy ra ranh giới pháp lý từ cấu trúc menu hoặc tên công ty trong ERP.

## 3. Chọn mô hình triển khai và cô lập dữ liệu

Mô hình triển khai ảnh hưởng trực tiếp đến mức độ cô lập, khả năng chia sẻ dữ liệu, chi phí vận hành và độ phức tạp tích hợp.

### 3.1. Ba mô hình kiến trúc thường gặp

| Mô hình | Mô tả | Ưu điểm | Đánh đổi/rủi ro |
| --- | --- | --- | --- |
| **Một instance/tenant, nhiều pháp nhân** | Các công ty dùng chung một môi trường ERP, phân vùng theo cấu trúc tổ chức và quyền | Dữ liệu dùng chung thuận tiện, báo cáo hợp nhất dễ hơn, vận hành tập trung | Cấu hình và phân quyền phức tạp; lỗi quyền có thể ảnh hưởng nhiều đơn vị; phụ thuộc vào khả năng cô lập của sản phẩm |
| **Nhiều instance/tenant tách biệt** | Mỗi pháp nhân hoặc nhóm pháp nhân có môi trường riêng | Cô lập mạnh hơn, linh hoạt theo pháp lý/phiên bản và lịch vận hành | Tăng chi phí, nhân bản master data, tích hợp và hợp nhất dữ liệu phức tạp |
| **Hybrid** | Một số đơn vị dùng chung, một số đơn vị tách riêng; kết nối qua lớp tích hợp và quản trị dữ liệu | Cân bằng yêu cầu cô lập và chia sẻ | Cần quản trị danh tính, master data, API, báo cáo và đối soát xuyên môi trường |

Không có mô hình nào luôn tốt nhất. Quyết định cần dựa trên **yêu cầu pháp lý, mức nhạy cảm dữ liệu, quy mô, mô hình kinh doanh, năng lực vận hành, khả năng của sản phẩm và tổng chi phí sở hữu**.

### 3.2. Ma trận lựa chọn

| Tiêu chí | Một instance nhiều pháp nhân | Nhiều instance | Hybrid |
| --- | --- | --- | --- |
| Chia sẻ master data | Thường thuận lợi nếu thiết kế owner và quyền đúng | Cần đồng bộ hoặc quản lý riêng | Chia sẻ theo miền và phạm vi |
| Cô lập dữ liệu | Phụ thuộc khả năng phân vùng và kiểm soát quyền | Có ranh giới môi trường rõ hơn | Khác nhau theo nhóm đơn vị |
| Hợp nhất báo cáo | Có thể thuận tiện trong cùng nền tảng | Cần data warehouse/ETL hoặc lớp hợp nhất | Cần mô hình dữ liệu hợp nhất |
| Triển khai nâng cấp | Có thể ảnh hưởng nhiều pháp nhân cùng lúc | Lịch nâng cấp linh hoạt theo instance | Phức tạp do phiên bản và kết nối |
| Quản trị danh tính | Có thể tập trung trong một tenant | Cần federation/SSO xuyên tenant | Cần quy tắc nhất quán xuyên môi trường |
| Chi phí vận hành | Ít hạ tầng trùng lặp hơn, nhưng yêu cầu governance cao | Có thể cao do nhiều môi trường và hỗ trợ | Trung bình đến cao tùy thiết kế |
| Phù hợp khi | Quy trình và chính sách tương đồng, chia sẻ dữ liệu có kiểm soát | Cần cô lập mạnh hoặc khác biệt đáng kể | Tập đoàn có nhiều nhóm pháp nhân với nhu cầu khác nhau |

### 3.3. Câu hỏi bắt buộc trước khi quyết định

1. Có yêu cầu lưu trữ hoặc xử lý dữ liệu ở một khu vực địa lý nhất định không?
2. Pháp nhân có cần quản trị người dùng, khóa mã hóa hoặc lịch nâng cấp độc lập không?
3. Có dữ liệu nào tuyệt đối không được truy cập chéo giữa công ty?
4. Có cần dùng chung khách hàng, nhà cung cấp, sản phẩm hoặc biểu đồ tài khoản không?
5. Các giao dịch liên công ty cần trao đổi dữ liệu nào và ai được xem từng phía?
6. Báo cáo hợp nhất cần dữ liệu ở mức chi tiết nào và ai được truy cập?
7. Khi một pháp nhân rời tập đoàn hoặc thay đổi nhà cung cấp, có thể tách dữ liệu và danh tính như thế nào?

## 4. Thiết kế phân vùng và quyền sở hữu dữ liệu

### 4.1. Mô hình owner – steward – custodian

Mỗi miền dữ liệu nên có ba vai trò được phân biệt:

- **Data Owner (chủ sở hữu dữ liệu):** chịu trách nhiệm về mục đích sử dụng, chất lượng, quyền chia sẻ và quyết định nghiệp vụ.
- **Data Steward (điều phối/quản trị dữ liệu):** duy trì định nghĩa, chuẩn hóa, kiểm tra chất lượng và xử lý ngoại lệ theo chính sách.
- **Data Custodian (đơn vị lưu giữ/vận hành):** quản trị kỹ thuật, lưu trữ, sao lưu, truy cập và bảo vệ dữ liệu.

Ví dụ, chủ dữ liệu nhà cung cấp có thể là bộ phận mua hàng hoặc master data; kế toán xác nhận thuộc tính thanh toán; IT quản lý nền tảng và tài khoản dịch vụ. Không nên để quản trị viên hệ thống tự quyết định nhà cung cấp nào được dùng cho công ty nào chỉ vì họ có quyền kỹ thuật.

### 4.2. Phân loại dữ liệu

Một taxonomy đơn giản có thể gồm:

| Nhóm | Ví dụ | Nguyên tắc truy cập |
| --- | --- | --- |
| **Công khai nội bộ** | Danh mục quy trình, mã đơn vị đã công bố | Người dùng nội bộ theo nhu cầu |
| **Nội bộ** | Danh mục sản phẩm, lịch giao hàng, báo cáo vận hành | Theo vai trò và phạm vi đơn vị |
| **Bảo mật** | Giá mua, chiết khấu, công nợ, hợp đồng | Giới hạn theo công việc, pháp nhân và mức phê duyệt |
| **Rất nhạy cảm** | Lương, thông tin cá nhân nhạy cảm, tài khoản ngân hàng, thông tin xác thực | Quyền tối thiểu, kiểm soát tăng cường, log và giám sát |

Doanh nghiệp cần sử dụng phân loại phù hợp chính sách và luật áp dụng. Không đưa dữ liệu thật nhạy cảm vào sandbox, log hoặc tệp xuất nếu không có căn cứ, biện pháp bảo vệ và quyền truy cập phù hợp.

### 4.3. Mức độ cô lập dữ liệu

| Mức | Cách cô lập | Ví dụ áp dụng |
| --- | --- | --- |
| **Tenant-level** | Tách môi trường/tenant và danh tính quản trị | Hai tổ chức cần ranh giới dịch vụ độc lập |
| **Company/legal-entity-level** | Phân vùng theo pháp nhân/company code | Kế toán và hóa đơn riêng |
| **Organization-unit-level** | Phân vùng theo đơn vị, nhà máy, kho | Quản lý tồn kho và lệnh sản xuất |
| **Record/row-level** | Lọc bản ghi theo thuộc tính tổ chức hoặc quan hệ sở hữu | Nhân viên chỉ xem đơn hàng của đơn vị được giao |
| **Field-level** | Ẩn/giới hạn trường nhạy cảm | Chỉ một số vai trò xem tài khoản ngân hàng hoặc lương |
| **Action-level** | Giới hạn tạo/sửa/xóa/duyệt/xuất | Người lập chứng từ không được tự phê duyệt |

Các lớp này có thể kết hợp. Một người có quyền xem company VN01 vẫn có thể bị ẩn trường tài khoản ngân hàng; một kế toán AP có thể xem công nợ nhưng không được thay đổi master nhà cung cấp.

**Ẩn menu không phải là cô lập dữ liệu.** Kiểm soát phải được thực thi ở lớp dịch vụ/dữ liệu tương ứng để ngăn truy cập qua API, báo cáo, export, truy vấn hoặc giao diện khác.

## 5. Ranh giới dữ liệu trong kiến trúc nhiều pháp nhân

### 5.1. Mô hình tổ chức và phạm vi truy cập

Một người dùng có thể được gán:

- Một hoặc nhiều pháp nhân.
- Một hoặc nhiều business unit.
- Một hoặc nhiều nhà máy/kho.
- Một hoặc nhiều miền dữ liệu hoặc chức năng.
- Một vai trò nghiệp vụ và một phạm vi dữ liệu cho vai trò đó.

Ví dụ, nhân viên mua hàng của VN01 có thể tạo PO cho VN01 tại kho K01; nhân viên kế toán tập đoàn có thể xem báo cáo tổng hợp nhưng không được sửa chứng từ gốc của từng công ty. Phạm vi truy cập báo cáo tổng hợp phải được thiết kế riêng; không nên mở quyền xem mọi giao dịch chi tiết chỉ vì người dùng cần một báo cáo cấp tập đoàn.

### 5.2. Ma trận dữ liệu mẫu

| Dữ liệu | Chủ sở hữu | Phạm vi mặc định | Chia sẻ có điều kiện |
| --- | --- | --- | --- |
| Nhà cung cấp | Master Data/Mua hàng | Theo pháp nhân và miền mua | Dùng chung định danh; điều khoản, tài khoản thanh toán theo công ty |
| Khách hàng | Bán hàng/CRM | Theo pháp nhân hoặc thị trường | Chia sẻ thông tin liên hệ theo mục đích được duyệt |
| Sản phẩm | Product/Data Owner | Danh mục tập đoàn | Giá bán, giá vốn, cấu hình thương mại theo đơn vị |
| Tồn kho | Kho/SCM | Theo pháp nhân, nhà máy, kho, lô | Báo cáo tổng hợp theo vai trò; chi tiết theo quyền |
| Công nợ | Kế toán | Theo công ty, đối tác, tài khoản | Báo cáo hợp nhất cho vai trò được ủy quyền |
| Nhân sự/lương | HR | Theo pháp nhân và nhóm nhân sự | Chỉ chia sẻ phần tối thiểu cho payroll/finance theo chính sách |
| Giá và hợp đồng | Sales/Procurement | Theo hợp đồng, khách hàng, nhà cung cấp, đơn vị | Quyền xem/duyệt riêng theo ngưỡng |

### 5.3. Dữ liệu dùng chung không có nghĩa quyền dùng chung

Một danh mục sản phẩm có thể dùng chung cho toàn tập đoàn, nhưng giá mua, giá bán, điều khoản thanh toán và mức chiết khấu có thể khác theo pháp nhân hoặc thị trường. Kiến trúc nên phân biệt:

1. **Global identity/master:** mã định danh và thuộc tính chuẩn dùng chung.
2. **Local attributes:** thuộc tính theo công ty, kho hoặc thị trường.
3. **Transactional data:** chứng từ và giao dịch thuộc đơn vị phát sinh.
4. **Derived/aggregated data:** dữ liệu tổng hợp hoặc phân tích, có chính sách truy cập riêng.

Nếu chỉ có một bản ghi master dùng chung nhưng không có quyền quản trị theo thuộc tính, một công ty có thể vô tình sửa dữ liệu ảnh hưởng công ty khác. Nếu nhân bản toàn bộ master cho mỗi pháp nhân, có nguy cơ trùng mã và lệch dữ liệu. Cần quyết định rõ **nguồn sự thật, quyền sửa, luồng phê duyệt và cơ chế đồng bộ**.

## 6. Danh tính: xác thực một người hay một tài khoản?

### 6.1. Các loại danh tính

| Loại | Mô tả | Ví dụ | Nguyên tắc |
| --- | --- | --- | --- |
| **Human identity** | Danh tính của cá nhân | Nhân viên kế toán, key user kho | Gắn với người thật, vòng đời nhân sự và xác thực cá nhân |
| **Workload/service identity** | Danh tính cho ứng dụng, dịch vụ hoặc tiến trình tự động | ERP gọi WMS API | Không dùng chung với tài khoản người; có chủ sở hữu, quyền tối thiểu và xoay vòng bí mật |
| **External/partner identity** | Danh tính bên ngoài tổ chức | Chuyên gia triển khai, kiểm toán viên | Có sponsor nội bộ, thời hạn, phạm vi và giám sát |
| **Privileged identity** | Danh tính có quyền quản trị hoặc quyền nhạy cảm cao | ERP security admin, database admin | Tách tài khoản thường, kiểm soát tăng cường và ghi log |
| **Emergency identity** | Danh tính khẩn cấp khi cơ chế bình thường không dùng được | Break-glass account | Bảo quản, phê duyệt, cảnh báo và rà soát sau sử dụng |

Một người có thể có nhiều vai trò nhưng không nên tạo nhiều tài khoản cá nhân tùy tiện để né kiểm soát. Tài khoản quản trị riêng có thể được dùng cho tác vụ đặc quyền, nhưng phải liên kết với người chịu trách nhiệm và có quy trình cấp quyền.

### 6.2. Identity Provider và Single Sign-On

Trong kiến trúc doanh nghiệp, hệ thống ERP thường tích hợp với một **Identity Provider (IdP)** hoặc nền tảng danh tính trung tâm để xác thực người dùng. **Single Sign-On (SSO)** cho phép người dùng xác thực qua IdP rồi truy cập ứng dụng theo cơ chế liên kết đã cấu hình.

SSO giúp tập trung chính sách đăng nhập, MFA, khóa tài khoản và vòng đời danh tính. Tuy nhiên:

- SSO chỉ giải quyết **xác thực**; không tự xác định người dùng được xem công ty nào hoặc được duyệt khoản chi nào.
- ERP vẫn cần **authorization** theo vai trò, tổ chức, dữ liệu và hành động.
- Phải kiểm soát session, logout, timeout, token lifetime, thiết bị và quy trình thu hồi phiên.
- Nếu IdP ngừng hoạt động, cần phương án phục hồi danh tính phù hợp, không mở một lối vào không kiểm soát.

### 6.3. MFA và xác thực tăng cường

**Multi-Factor Authentication (MFA)** yêu cầu nhiều yếu tố xác minh độc lập theo chính sách. Nên áp dụng mức bảo vệ phù hợp với rủi ro:

- Bắt buộc hoặc tăng cường MFA cho quản trị viên, truy cập từ xa, người dùng bên thứ ba và hành động nhạy cảm.
- Cân nhắc xác thực lại khi thay đổi tài khoản ngân hàng, phê duyệt thanh toán lớn, xuất dữ liệu nhạy cảm hoặc dùng quyền đặc biệt.
- Ưu tiên phương thức chống lừa đảo khi tổ chức có khả năng triển khai; tránh dựa duy nhất vào SMS cho tài khoản có rủi ro cao nếu chính sách bảo mật yêu cầu phương án mạnh hơn.
- Có quy trình đăng ký, mất thiết bị, khôi phục yếu tố và thu hồi phương thức cũ.

MFA không thay thế quyền tối thiểu, SoD, audit hoặc kiểm soát dữ liệu.

## 7. Vòng đời danh tính: Joiner – Mover – Leaver

Danh tính phải được quản lý từ lúc một người bắt đầu làm việc đến khi rời tổ chức hoặc thay đổi nhiệm vụ.

~~~mermaid
flowchart TD
    A["HR / sponsor tạo yêu cầu danh tính"] --> B["Xác minh người, đơn vị, quản lý và ngày hiệu lực"]
    B --> C["IdP tạo hoặc liên kết identity"]
    C --> D["Provision tài khoản ERP và nhóm quyền cơ bản"]
    D --> E["Owner phê duyệt role và phạm vi dữ liệu"]
    E --> F["Người dùng đăng nhập SSO/MFA"]
    F --> G{"Thay đổi vị trí hoặc đơn vị?"}
    G -- "Có" --> H["Rà soát quyền cũ, thu hồi và cấp quyền mới"]
    H --> F
    G -- "Không" --> I{"Nghỉ việc/hết hợp đồng?"}
    I -- "Có" --> J["Khóa identity, thu hồi session/token và quyền ứng dụng"]
    I -- "Không" --> K["Rà soát quyền định kỳ và chứng nhận lại"]
    K --> G
~~~

### 7.1. Joiner – cấp quyền khi bắt đầu

- Có yêu cầu từ nguồn nhân sự hoặc sponsor hợp lệ.
- Xác định pháp nhân, đơn vị, chức danh, quản lý, địa điểm và ngày bắt đầu.
- Gán nhóm quyền cơ bản theo job function, không cấp quyền rộng theo tiện lợi.
- Chủ quy trình/data owner duyệt quyền nhạy cảm và phạm vi dữ liệu.
- Kiểm tra đăng nhập, MFA, SSO và khả năng truy cập đúng công việc.
- Lưu người yêu cầu, người duyệt, người cấp, ngày hiệu lực và bằng chứng.

### 7.2. Mover – thay đổi vị trí

Khi một nhân viên chuyển từ kho sang kế toán, quyền cũ cần được **thu hồi hoặc điều chỉnh** trước khi cấp quyền mới. Nếu chỉ thêm vai trò kế toán mà không gỡ quyền kho, người dùng có thể tích lũy quyền xung đột. Quy trình cần xác định ngày hiệu lực, quyền giữ lại có lý do, người phê duyệt và thời hạn của ngoại lệ.

### 7.3. Leaver – chấm dứt

Khi nhân viên hoặc đối tác rời tổ chức:

- Khóa hoặc vô hiệu hóa danh tính theo thời điểm hiệu lực.
- Thu hồi session, refresh token, API key hoặc chứng chỉ liên quan.
- Thu hồi quyền ở ERP, IdP, công cụ báo cáo, VPN, WMS, ngân hàng và ứng dụng kết nối.
- Chuyển giao tác vụ, phê duyệt đang chờ và quyền sở hữu dữ liệu/quy trình.
- Rà soát tài khoản dịch vụ hoặc bí mật mà người đó từng quản lý.
- Lưu bằng chứng thu hồi và kiểm tra tài khoản không còn truy cập được.

Đối tác triển khai có thời hạn phải được cấp quyền theo ngày hết hạn; không để tài khoản dự án tồn tại vô thời hạn sau nghiệm thu.

## 8. Mô hình kiểm soát truy cập: RBAC, ABAC và kết hợp

### 8.1. RBAC – phân quyền theo vai trò

**Role-Based Access Control (RBAC)** gán quyền cho vai trò; người dùng được gán vai trò theo công việc.

Ví dụ:

| Vai trò | Quyền chức năng minh họa |
| --- | --- |
| Buyer | Tạo/sửa yêu cầu mua và PO trong phạm vi được giao |
| Warehouse Receiver | Ghi nhận nhận hàng và tra cứu chứng từ liên quan |
| AP Accountant | Nhập/đối chiếu hóa đơn, xem công nợ phải trả |
| AP Approver | Duyệt hóa đơn theo ngưỡng và pháp nhân |
| Inventory Controller | Điều chỉnh tồn theo quyền và quy trình |
| ERP Security Admin | Quản trị cấu hình bảo mật; không mặc nhiên được duyệt nghiệp vụ |

Ưu điểm là dễ hiểu và quản trị theo chức năng. Hạn chế là số lượng vai trò có thể tăng mạnh khi phải biểu diễn nhiều chiều tổ chức, kho, pháp nhân, ngưỡng và điều kiện.

### 8.2. ABAC – phân quyền theo thuộc tính

**Attribute-Based Access Control (ABAC)** quyết định quyền dựa trên thuộc tính của người dùng, tài nguyên, hành động và ngữ cảnh:

- Thuộc tính người dùng: công ty, phòng ban, vai trò, cấp bậc, địa điểm.
- Thuộc tính tài nguyên: pháp nhân sở hữu, kho, loại chứng từ, mức nhạy cảm, trạng thái.
- Hành động: xem, tạo, sửa, duyệt, xuất, xóa/đảo.
- Ngữ cảnh: thời gian, thiết bị, vị trí truy cập, mức rủi ro, trạng thái MFA.

Ví dụ chính sách minh họa:

> Người dùng có role AP Accountant chỉ được xem hóa đơn có company_code nằm trong danh sách pháp nhân được giao; chỉ được sửa hóa đơn ở trạng thái Draft; không được tự duyệt chứng từ do chính mình tạo.

ABAC linh hoạt hơn với nhiều chiều dữ liệu nhưng cần quản trị thuộc tính chuẩn, chính sách rõ, công cụ đánh giá và khả năng giải thích quyết định.

### 8.3. Mô hình kết hợp RBAC + phạm vi dữ liệu

Trong nhiều ERP, cách thực tế là dùng RBAC cho **hành động** và phạm vi tổ chức/dữ liệu cho **đối tượng được thao tác**:

\[
\text{Quyền hiệu lực} = \text{Role permissions} \cap \text{Data scope} \cap \text{Context/policy constraints}
\]

Ví dụ: role Buyer cho phép tạo PO; phạm vi chỉ gồm VN01 và kho K01; policy ngăn tạo PO khi nhà cung cấp bị hold. Người dùng chỉ có quyền nếu cả ba điều kiện đều thỏa mãn.

Không phải sản phẩm ERP nào cũng hỗ trợ ABAC tổng quát. Khi khảo sát giải pháp, cần xác minh cách sản phẩm biểu diễn role, company scope, row/field security, workflow, điều kiện và quyền API ở đúng phiên bản.

## 9. Thiết kế role và entitlement có kiểm soát

### 9.1. Tách vai trò nghiệp vụ và vai trò kỹ thuật

Không nên gom tất cả quyền vào một vai trò “Power User”. Nên phân biệt:

- **Business role:** quyền thực hiện công việc nghiệp vụ.
- **Data scope:** pháp nhân, đơn vị, kho, đối tác hoặc miền dữ liệu được phép truy cập.
- **Approval authority:** hạn mức và loại quyết định được phép phê duyệt.
- **Technical role:** cấu hình, vận hành, tích hợp, giám sát hoặc quản trị hệ thống.
- **Temporary entitlement:** quyền có thời hạn cho dự án, kiểm toán hoặc xử lý sự cố.

### 9.2. Ma trận vai trò và phạm vi

| Người dùng mẫu | Role | Phạm vi dữ liệu | Hành động được phép | Giới hạn |
| --- | --- | --- | --- | --- |
| Buyer VN01 | Buyer | VN01, kho K01 | Tạo PO, sửa nháp, xem nhà cung cấp được phép | Không tự duyệt PO vượt ngưỡng |
| Receiver K01 | Warehouse Receiver | VN01/K01 | Nhận hàng, xem PO liên quan | Không tự sửa PO hoặc ghi hóa đơn |
| AP Accountant VN01 | AP Accountant | VN01 | Nhập hóa đơn, đối chiếu, xem AP | Không tự duyệt hóa đơn do mình nhập |
| Finance Controller | Finance Reviewer | Các pháp nhân được ủy quyền | Xem báo cáo và đối chiếu tổng hợp | Không mặc nhiên sửa chứng từ gốc |
| ERP Admin | Technical Admin | Phạm vi quản trị nền tảng | Quản lý cấu hình kỹ thuật | Quyền nghiệp vụ nhạy cảm phải tách riêng |

### 9.3. Quy tắc thiết kế role

1. Thiết kế role theo **công việc thực tế**, không theo tên cá nhân.
2. Gán quyền tối thiểu cần thiết để hoàn thành tác vụ.
3. Phân biệt xem, tạo, sửa, duyệt, ghi sổ, xuất và quản trị.
4. Phạm vi pháp nhân/kho phải được kiểm thử bằng dữ liệu của cả đơn vị được phép và đơn vị không được phép.
5. Hạn mức duyệt cần có owner, ngưỡng, tiền tệ, phạm vi và cơ chế thay thế.
6. Role tạm thời có ngày bắt đầu/kết thúc và tự động thu hồi nếu nền tảng hỗ trợ.
7. Tránh cấp quyền trực tiếp cho cá nhân nếu có thể quản lý qua role/group có owner.
8. Kiểm tra quyền kế thừa, quyền mặc định, quyền API và quyền export.

## 10. Segregation of Duties (SoD) – phân tách nhiệm vụ

SoD giảm nguy cơ một cá nhân tự thực hiện toàn bộ chuỗi có thể tạo sai sót hoặc gian lận mà không bị phát hiện. Cần xác định **cặp quyền xung đột**, mức rủi ro, ngoại lệ và kiểm soát bù trừ.

### 10.1. Ví dụ cặp quyền xung đột

| Nhóm quy trình | Cặp quyền cần xem xét | Rủi ro |
| --- | --- | --- |
| Nhà cung cấp | Tạo/sửa master nhà cung cấp + duyệt thay đổi tài khoản ngân hàng | Chuyển tiền tới tài khoản không được xác minh |
| Mua hàng | Tạo PO + tự duyệt PO vượt ngưỡng | Cam kết chi không có kiểm soát độc lập |
| Kho | Nhận hàng + tự duyệt điều chỉnh tồn lớn | Che giấu thiếu hụt hoặc nhận sai |
| Công nợ phải trả | Nhập hóa đơn + tự duyệt/ghi sổ hóa đơn của chính mình | Ghi nhận nghĩa vụ không hợp lệ |
| Thanh toán | Tạo lệnh chi + duyệt lệnh chi | Thanh toán trái phép |
| Bán hàng | Tạo khách hàng/đổi hạn mức + tự duyệt ngoại lệ tín dụng | Bán vượt rủi ro được phê duyệt |
| Kế toán | Tạo bút toán thủ công + duyệt bút toán của chính mình | Điều chỉnh sổ không độc lập |

### 10.2. Ma trận SoD mẫu

Ký hiệu **X** là tổ hợp cần xem xét xung đột; quyết định cuối phụ thuộc quy trình, quy mô và kiểm soát của doanh nghiệp.

| Quyền A | Quyền B | Rủi ro | Kiểm soát đề xuất |
| --- | --- | --- | --- |
| Tạo/sửa nhà cung cấp | Duyệt tài khoản thanh toán | Rất cao | Hai người độc lập; xác minh qua kênh đã đăng ký |
| Tạo PO | Duyệt PO | Theo ngưỡng | Workflow duyệt theo cấp |
| Nhận hàng | Điều chỉnh tồn lớn | Cao | QC/Inventory Controller duyệt độc lập, log |
| Nhập hóa đơn | Duyệt/ghi sổ hóa đơn | Cao | Tách người nhập và approver |
| Tạo lệnh thanh toán | Phê duyệt thanh toán | Rất cao | Dual control, MFA tăng cường |
| Tạo bút toán | Duyệt bút toán | Cao | Maker-checker |

### 10.3. Ngoại lệ SoD

Trong đơn vị nhỏ, không phải lúc nào cũng có đủ người để tách mọi nhiệm vụ. Khi cần ngoại lệ:

- Có đánh giá rủi ro bằng văn bản.
- Người có thẩm quyền phê duyệt và đặt thời hạn.
- Có kiểm soát bù trừ như báo cáo độc lập, xác minh giao dịch, giới hạn số tiền và rà soát định kỳ.
- Có log để người kiểm soát không phụ thuộc vào lời xác nhận của người thực hiện.
- Tự động thu hồi hoặc rà soát lại khi hết thời hạn.

Không ghi “đã chấp nhận rủi ro” chung chung. Phải chỉ rõ cặp quyền, người dùng, phạm vi, giao dịch, thời hạn và người chịu trách nhiệm giám sát.

## 11. Quản trị quyền đặc quyền và truy cập khẩn cấp

### 11.1. Privileged Access Management

Tài khoản có quyền quản trị có thể thay đổi role, cấu hình, tích hợp, log hoặc dữ liệu. Cần:

- Tách tài khoản thường và tài khoản đặc quyền; không dùng tài khoản admin cho email hoặc tác vụ hằng ngày.
- Cấp quyền theo yêu cầu, mục đích, thời hạn và phê duyệt.
- MFA mạnh và xác thực lại cho hành động nhạy cảm.
- Ghi log phiên, lệnh hoặc thay đổi quan trọng; hạn chế truy cập dữ liệu bí mật.
- Quản lý mật khẩu/secret trong kho bí mật phù hợp; không chia sẻ qua chat hoặc tài liệu.
- Rà soát tài khoản không dùng, quyền rộng và nhóm quản trị định kỳ.
- Kiểm tra độc lập các thay đổi trực tiếp trên production.

### 11.2. Break-glass / tài khoản khẩn cấp

Tài khoản khẩn cấp chỉ dùng khi cơ chế truy cập bình thường không khả dụng và cần hành động để bảo vệ hoạt động. Quy trình phải có:

1. Điều kiện kích hoạt và người có quyền yêu cầu.
2. Cơ chế bảo quản thông tin xác thực và kiểm soát truy cập.
3. Cảnh báo tức thời khi tài khoản được sử dụng.
4. Giới hạn phạm vi và thời gian phiên.
5. Lưu log và lý do, chứng từ/incident liên quan.
6. Rà soát độc lập sau sử dụng, đổi bí mật nếu cần và thu hồi phiên.

Không dùng break-glass để né workflow phê duyệt thông thường hoặc hoàn thành công việc tồn đọng.

## 12. Danh tính máy, tài khoản dịch vụ và tích hợp

Các tiến trình tự động cần danh tính riêng. Không dùng tài khoản cá nhân của nhân viên hoặc tài khoản admin chung để chạy API, batch hoặc job.

### 12.1. Các nguyên tắc

- Mỗi service identity có **owner, mục đích, hệ thống gọi/đích, quyền và thời hạn**.
- Dùng cơ chế xác thực phù hợp như OAuth client credentials, certificate hoặc cơ chế được nền tảng hỗ trợ; tránh secret tĩnh dùng chung nếu có phương án an toàn hơn.
- Cấp quyền tối thiểu theo API/resource/action; tách read-only và write.
- Lưu secret trong vault hoặc kho bí mật được quản trị; xoay vòng và thu hồi theo lịch/chính sách.
- Giới hạn mạng và môi trường; tách credential sandbox, test và production.
- Gắn mã tương quan (correlation ID), event ID và service identity vào log để truy vết.
- Có quy trình thay owner, xoay secret và ứng phó khi lộ credential.

### 12.2. Ma trận tích hợp mẫu

| Kết nối | Danh tính gọi | Quyền tối thiểu | Kiểm soát |
| --- | --- | --- | --- |
| ERP → WMS | svc-erp-wms | Gửi lệnh xuất/nhập theo API đã duyệt | OAuth/certificate, allowlist, log, idempotency |
| WMS → ERP | svc-wms-erp | Gửi xác nhận giao nhận | Chỉ ghi đối tượng liên quan, chống gửi trùng |
| ERP → ngân hàng | svc-erp-bank | Gửi lệnh theo quy trình được phép | Phê duyệt nghiệp vụ tách khỏi tài khoản tích hợp |
| ERP → BI | svc-erp-bi | Đọc tập dữ liệu đã được phê duyệt | Dataset scope, masking, giới hạn export |
| ERP → IdP | Service/federation trust | Xác thực theo giao thức hỗ trợ | Certificate/key rotation, metadata và giám sát |

**Tài khoản tích hợp không được tự phê duyệt giao dịch tài chính** chỉ vì cần quyền ghi dữ liệu. Phê duyệt phải được thực hiện bởi vai trò nghiệp vụ hoặc workflow có thẩm quyền, còn service identity chỉ thực thi phần kỹ thuật được ủy quyền.

## 13. Kiểm soát truy cập báo cáo, export và dữ liệu phân tích

Ranh giới dữ liệu không kết thúc ở màn hình giao dịch. Người dùng có thể truy cập dữ liệu qua:

- Báo cáo ERP, dashboard và truy vấn ad-hoc.
- Tệp Excel/CSV/PDF được xuất hoặc gửi qua email.
- Data warehouse, lakehouse, ETL/ELT và công cụ BI.
- API, data extract, replication hoặc bản sao phục vụ phân tích.
- Log, file đính kèm, bản sao lưu và môi trường kiểm thử.

### 13.1. Chính sách cần xác định

1. Dataset nào được phép chia sẻ giữa pháp nhân; chi tiết hay tổng hợp?
2. Người xem dashboard có cần quyền xem từng giao dịch nguồn không?
3. Trường nhạy cảm có cần masking, tokenization hoặc loại bỏ khỏi tập dữ liệu không?
4. Ai được export, giới hạn số dòng/khoảng thời gian và lưu ở đâu?
5. Có cần phê duyệt trước khi trích xuất dữ liệu lương, khách hàng hoặc tài khoản ngân hàng không?
6. Tệp xuất có thời hạn, nhãn phân loại, mã người xuất và dấu vết truy cập không?
7. Data warehouse có áp dụng row-level security và chính sách xóa/retention tương ứng không?

### 13.2. Ví dụ quyền xem báo cáo

Kế toán VN01 có thể xem công nợ chi tiết VN01; CFO tập đoàn có thể xem số tổng hợp của VN01, SG01 và TH01; nhưng không mặc nhiên được tải danh sách chi tiết lương hoặc tài khoản ngân hàng của mọi nhân viên. Nếu CFO cần drill-down vào một giao dịch, phải có quyền được phê duyệt cho loại dữ liệu đó và được log.

**Bảo mật ở ERP nhưng mở toàn bộ dữ liệu trong BI là một lỗi kiến trúc.** Chính sách phải được truyền xuyên từ nguồn đến bản sao, báo cáo, export và backup.

## 14. Mã hóa, lưu trữ, sao lưu và vòng đời dữ liệu

Kiểm soát truy cập cần đi cùng các biện pháp bảo vệ dữ liệu:

- **Mã hóa khi truyền:** TLS hoặc cơ chế phù hợp cho người dùng, API, tích hợp và quản trị.
- **Mã hóa khi lưu:** áp dụng cho database, file, backup và thiết bị theo chính sách; quản lý khóa riêng và phân tách quyền quản lý khóa.
- **Secret management:** không lưu password, token hoặc private key trong mã nguồn, tệp cấu hình công khai hay ticket.
- **Data minimization:** chỉ thu thập và chia sẻ dữ liệu cần cho mục đích đã xác định.
- **Retention/disposal:** thời hạn lưu theo loại hồ sơ và quy định; xóa hoặc ẩn danh theo quy trình được duyệt.
- **Backup/restore:** backup phải được bảo vệ, quyền truy cập hạn chế và thử khôi phục định kỳ.
- **Non-production:** dữ liệu test phải được tạo giả lập hoặc che/mã hóa phù hợp; không sao chép nguyên dữ liệu production thiếu kiểm soát.
- **Data residency:** xác định yêu cầu địa lý và nhà cung cấp/đơn vị xử lý liên quan; kiểm tra cả bản sao, backup và log.

Mã hóa không thay thế phân quyền. Người có quyền giải mã hoặc quyền truy vấn vẫn cần bị giới hạn theo mục đích và vai trò.

## 15. Nhật ký, giám sát và khả năng kiểm toán

### 15.1. Sự kiện cần ghi nhận

- Đăng nhập thành công/thất bại, MFA, thay đổi phương thức xác thực và khóa tài khoản.
- Cấp, sửa, thu hồi role, group, phạm vi công ty/kho và quyền đặc quyền.
- Tạo/sửa/duyệt/xóa/đảo chứng từ nhạy cảm, thay đổi master data và tài khoản ngân hàng.
- Xem hoặc export dữ liệu nhạy cảm nếu chính sách yêu cầu.
- Thay đổi cấu hình bảo mật, policy, API credential, certificate và secret.
- Sử dụng break-glass, quyền tạm thời và phiên quản trị.
- Truy cập hoặc thao tác qua service identity và hệ thống bên thứ ba.

### 15.2. Nội dung log hữu ích

| Trường | Mục đích |
| --- | --- |
| Event ID / timestamp | Nhận diện sự kiện và thời điểm |
| Identity / actor | Ai hoặc service nào thực hiện |
| Action / object | Hành động trên đối tượng nào |
| Tenant/company/data scope | Phạm vi tổ chức liên quan |
| Result | Thành công, bị từ chối, lỗi hoặc chờ |
| Source/session/correlation ID | Truy ngược phiên, IP/thiết bị theo chính sách và luồng tích hợp |
| Approval/change reference | Liên kết tới yêu cầu, phê duyệt hoặc CR |

Log phải có cơ chế bảo vệ tính toàn vẹn, giới hạn người xem và thời hạn lưu. Tránh ghi password, token, dữ liệu cá nhân nhạy cảm hoặc nội dung bí mật đầy đủ vào log.

### 15.3. Giám sát và phản ứng

Các cảnh báo cần cân nhắc: đăng nhập bất thường, nhiều lần truy cập chéo pháp nhân bị từ chối, thay đổi role quản trị, export khối lượng lớn, service account hoạt động ngoài mẫu, tài khoản cũ vẫn đăng nhập, sử dụng break-glass và thay đổi chính sách truy cập. Cảnh báo phải có **owner, mức ưu tiên, kênh xử lý, thời hạn và quy trình điều tra**.

## 16. Sơ đồ kiến trúc tham chiếu

Sơ đồ sau mô tả một mô hình phổ biến, không khẳng định mọi sản phẩm ERP triển khai các thành phần theo cùng cách:

~~~mermaid
flowchart TB
    U["Nhân viên / đối tác"] --> IDP["Identity Provider: SSO, MFA, lifecycle"]
    IDP --> ERP["ERP application"]
    ADM["Privileged Access / Admin workflow"] --> ERP
    ERP --> AUTH["Authorization: RBAC + data scope + policy"]
    AUTH --> DATA["ERP data domains"]
    DATA --> ORG["Pháp nhân / company / business unit / kho"]
    DATA --> CLASS["Phân loại, masking, retention"]
    ERP <--> INT["Integration/API gateway"]
    INT <--> WMS["WMS / CRM / ngân hàng / hóa đơn"]
    ERP --> BI["Data platform / BI"]
    BI --> BISEC["Dataset security / row-level / export control"]
    ERP --> LOG["Audit log / SIEM / monitoring"]
    IDP --> LOG
    INT --> LOG
    ADM --> LOG
~~~

Kiến trúc phải xác định **thành phần nào là nguồn sự thật** cho danh tính, role, tổ chức, master data và log; cách đồng bộ và thời gian thu hồi quyền; điểm thực thi policy; cách xử lý khi IdP hoặc một dịch vụ bảo mật không khả dụng.

## 17. Quy trình thiết kế kiến trúc ranh giới và truy cập

### Bước 1 – Khảo sát tổ chức, pháp lý và dữ liệu

Thu thập sơ đồ pháp nhân, đơn vị, nhà máy, kho, miền dữ liệu, luồng chia sẻ, loại dữ liệu nhạy cảm, nhà cung cấp xử lý dữ liệu và yêu cầu lưu trữ. Ghi owner và căn cứ của từng ranh giới.

### Bước 2 – Lập data classification và access matrix

Phân loại dữ liệu, xác định ai là owner/steward/custodian, hành động được phép, phạm vi dữ liệu và quy tắc export/chia sẻ. Tách quyền xem, tạo, sửa, duyệt và quản trị.

### Bước 3 – Chọn mô hình tenant/instance

So sánh mô hình một instance, nhiều instance hoặc hybrid theo rủi ro, yêu cầu pháp lý, chia sẻ master, hợp nhất báo cáo, chi phí và khả năng vận hành.

### Bước 4 – Thiết kế identity architecture

Chọn IdP/SSO, MFA, federation, provisioning, quy trình joiner-mover-leaver, danh tính đối tác, service identity và quản trị đặc quyền.

### Bước 5 – Thiết kế authorization và SoD

Xác định role, data scope, approval matrix, cặp quyền xung đột, ngoại lệ và kiểm soát bù. Kiểm tra khả năng thực thi ở giao diện, API, báo cáo và batch.

### Bước 6 – Thiết kế bảo vệ và audit

Chốt mã hóa, secret management, log, monitoring, retention, backup, export và ứng phó sự cố.

### Bước 7 – Xác minh fit–gap và PoC

Với mỗi yêu cầu, xác định chức năng chuẩn, cấu hình, module bổ sung, tùy biến hoặc tích hợp. Thử đúng phiên bản, role, phạm vi dữ liệu và hành động; không chỉ xem demo bằng tài khoản admin.

### Bước 8 – Liên kết vào RTM, SIT/UAT và migration

Gắn yêu cầu bảo mật/dữ liệu tới design, cấu hình, role, interface, test case, evidence và sign-off. Di chuyển role và dữ liệu theo nguyên tắc tối thiểu; đối soát quyền sau chuyển đổi.

## 18. Kiểm thử ranh giới dữ liệu và truy cập

Kiểm thử phải bao gồm cả **truy cập được phép** và **truy cập bị cấm**. Chỉ thử một người dùng thành công không chứng minh dữ liệu đã được cô lập.

### 18.1. Bộ ca kiểm thử mẫu

| ID | Kịch bản | Kết quả mong đợi |
| --- | --- | --- |
| SEC-T01 | Buyer VN01 xem PO thuộc VN01 | Được phép theo role và scope |
| SEC-T02 | Buyer VN01 truy cập trực tiếp PO của SG01 qua URL/API | Bị từ chối; không lộ dữ liệu |
| SEC-T03 | Receiver K01 xem tồn kho K01 nhưng thử điều chỉnh kho K02 | Chỉ được xem/thao tác trong scope được cấp |
| SEC-T04 | AP Accountant nhập hóa đơn rồi tự duyệt | Bị chặn hoặc chuyển người duyệt độc lập |
| SEC-T05 | Người dùng không có quyền export tải dữ liệu công nợ hàng loạt | Bị từ chối hoặc yêu cầu phê duyệt theo policy |
| SEC-T06 | Nhân viên chuyển từ kho sang AP | Quyền kho cũ được rà soát/thu hồi, quyền mới được duyệt |
| SEC-T07 | Nhân viên nghỉ việc | ERP, IdP, VPN, token và session bị thu hồi theo SLA |
| SEC-T08 | Đối tác triển khai hết hạn hợp đồng đăng nhập | Bị khóa; quyền tạm không còn hiệu lực |
| SEC-T09 | Service account WMS gọi API không thuộc phạm vi | Bị từ chối và có log |
| SEC-T10 | Gửi lại cùng event ID | Không tạo giao dịch nghiệp vụ trùng |
| SEC-T11 | Admin thay đổi role người dùng | Có phê duyệt, log và cảnh báo theo policy |
| SEC-T12 | Break-glass được kích hoạt | Có cảnh báo, log phiên và hậu kiểm |
| SEC-T13 | CFO xem dashboard hợp nhất | Chỉ thấy mức dữ liệu được phê duyệt; drill-down bị kiểm soát |
| SEC-T14 | Thử truy cập trường lương/tài khoản ngân hàng | Chỉ vai trò được ủy quyền mới xem được |

### 18.2. Kiểm tra nhiều lớp

Mỗi ca nên thử qua các đường truy cập có liên quan:

- Giao diện ERP.
- Deep link hoặc URL trực tiếp.
- API và tích hợp.
- Báo cáo, export và BI.
- Batch/job hoặc tài khoản dịch vụ.
- Công cụ quản trị và hỗ trợ.

Nếu giao diện chặn nhưng API vẫn trả dữ liệu, kiểm soát chưa đạt. Nếu quyền đã thu hồi trong IdP nhưng token còn hiệu lực quá lâu, cần kiểm tra thời gian thu hồi và session invalidation.

### 18.3. Bằng chứng nghiệm thu

Mỗi test phải lưu ID, phiên bản ERP/IdP, môi trường, role, data scope, danh tính thử, dữ liệu được phép/bị cấm, thao tác, kết quả, log, thời điểm, người chạy và người xác nhận. Với ca truy cập bị cấm, cần bằng chứng **không tiết lộ dữ liệu** chứ không chỉ thông báo lỗi chung.

## 19. Rủi ro kiến trúc và biện pháp giảm thiểu

| Rủi ro | Dấu hiệu | Biện pháp |
| --- | --- | --- |
| Cô lập dữ liệu chỉ ở giao diện | API hoặc báo cáo vẫn truy cập chéo | Thực thi authorization ở service/data layer và kiểm thử trực tiếp |
| Role quá rộng | Nhiều người dùng có quyền admin/Power User | Phân rã role, rà soát entitlement, least privilege |
| Quyền tích lũy sau chuyển vị trí | Nhân viên giữ quyền cũ và nhận quyền mới | Quy trình mover thu hồi trước/cùng thời điểm cấp quyền mới |
| Tài khoản đối tác không hết hạn | Vendor còn truy cập sau dự án | Sponsor, expiry, recertification và tự động thu hồi |
| Service account dùng chung | Không truy được actor và khó xoay secret | Danh tính riêng theo workload, owner và credential riêng |
| SoD chỉ tồn tại trên tài liệu | ERP vẫn cho cùng người tạo và duyệt | Cấu hình workflow, conflict check và test bằng role thật |
| Dữ liệu BI không theo chính sách ERP | Export chứa dữ liệu của pháp nhân khác | Data classification, row-level security, masking và audit |
| Secret trong mã nguồn/ticket | Token hoặc password bị lộ | Vault, rotation, scanning và quy trình ứng phó |
| Log quá ít hoặc quá nhiều dữ liệu | Không điều tra được hoặc log lộ thông tin | Chuẩn sự kiện, minimization, integrity và retention |
| Tách tenant nhưng không có mô hình hợp nhất | Số liệu và master data lệch | Data governance, MDM, integration và reconciliation |
| Một instance có thay đổi chung gây ảnh hưởng nhiều pháp nhân | Nâng cấp/cấu hình làm gián đoạn diện rộng | Quản lý release, sandbox, regression và rollout có kiểm soát |

## 20. Hồ sơ kiến trúc và quyết định cần bàn giao

Hồ sơ kiến trúc tối thiểu nên gồm:

- Sơ đồ pháp nhân, tenant/instance, business unit, company code, nhà máy và kho.
- Data domain map, data classification, owner/steward/custodian và chính sách chia sẻ.
- Mô hình identity/IdP/SSO/MFA, federation và vòng đời danh tính.
- Role catalog, access matrix, data scope, approval authority và SoD matrix.
- Danh sách service identity, API scope, owner, credential lifecycle và hệ thống kết nối.
- Chính sách export, BI, masking, encryption, retention, backup và data residency.
- Audit event catalog, dashboard/cảnh báo và quy trình incident.
- Architecture Decision Record (ADR) cho các quyết định tenant, cô lập dữ liệu, IAM và authorization.
- RTM liên kết yêu cầu → thiết kế → cấu hình → test → evidence → sign-off.
- Runbook cấp/thu hồi quyền, xử lý tài khoản đặc quyền, break-glass và sự cố truy cập.

### 20.1. Mẫu Architecture Decision Record

| Trường | Nội dung cần ghi |
| --- | --- |
| ADR ID / tiêu đề | ADR-SEC-004 – Mô hình nhiều pháp nhân trong ERP |
| Bối cảnh | Số pháp nhân, loại dữ liệu, nhu cầu chia sẻ, yêu cầu pháp lý |
| Các phương án | Một instance, nhiều instance, hybrid |
| Quyết định | Phương án được chọn và phạm vi áp dụng |
| Lý do | Cô lập, chi phí, tích hợp, vận hành và rủi ro |
| Hệ quả tích cực/tiêu cực | Những gì thuận lợi và đánh đổi phải quản lý |
| Kiểm soát bù | Policy, role, monitoring, reconciliation |
| Người phê duyệt | Sponsor, chủ dữ liệu, bảo mật, kiến trúc sư theo thẩm quyền |
| Ngày/version | Ngày hiệu lực và phiên bản |
| Điều kiện xem xét lại | Thêm pháp nhân, thay đổi luật, tăng mức nhạy cảm hoặc đổi nền tảng |

## 21. Bài tập thực hành

### 21.1. Đề bài

Một tập đoàn có ba pháp nhân **VN01, SG01 và TH01**, dùng chung một nền tảng ERP. Có các vai trò:

- Buyer VN01 tạo đơn mua cho kho K01.
- Receiver K01 nhận hàng và xác nhận QC.
- AP Accountant VN01 nhập hóa đơn nhà cung cấp.
- AP Approver có quyền duyệt theo ngưỡng.
- Finance Controller xem báo cáo tổng hợp cả ba pháp nhân.
- ERP Admin quản trị kỹ thuật.
- Đối tác triển khai hỗ trợ trong 60 ngày sau Go-live.
- Một service account kết nối ERP với WMS.

Yêu cầu thiết kế:

1. Xác định ranh giới dữ liệu cho PO, GR, hóa đơn, công nợ, master nhà cung cấp và báo cáo hợp nhất.
2. Đề xuất cách phân biệt role với data scope.
3. Chỉ ra ít nhất bốn cặp SoD cần kiểm soát.
4. Thiết kế vòng đời danh tính cho đối tác triển khai và service account.
5. Nêu cách Finance Controller xem tổng hợp mà không tự động có quyền sửa giao dịch chi tiết.
6. Viết tối thiểu sáu test case gồm truy cập được phép, truy cập bị cấm, thay đổi vị trí và thu hồi quyền.
7. Liệt kê hồ sơ cần có trước khi nghiệm thu kiến trúc bảo mật.

### 21.2. Gợi ý tự đối chiếu

- PO/GR/hóa đơn/công nợ phải gắn pháp nhân sở hữu; kho K01 là phạm vi vận hành của VN01 nếu tổ chức xác nhận như vậy. Master nhà cung cấp có thể dùng chung định danh nhưng thông tin thanh toán và điều khoản theo pháp nhân cần quyền riêng.
- Buyer có role tạo PO nhưng data scope chỉ VN01/K01; Receiver chỉ ghi nhận trong kho được giao; AP Accountant nhập hóa đơn nhưng không tự duyệt; AP Approver có ngưỡng và phạm vi pháp nhân.
- SoD điển hình: tạo nhà cung cấp và duyệt thay đổi ngân hàng; tạo PO và duyệt PO; nhập hóa đơn và duyệt; tạo lệnh thanh toán và phê duyệt.
- Đối tác có danh tính cá nhân, sponsor, MFA, quyền tối thiểu, ngày hết hạn 60 ngày và rà soát/thu hồi. Service account là workload identity riêng, có owner, API scope tối thiểu, secret vault và rotation.
- Finance Controller có quyền đọc dataset tổng hợp được phê duyệt; drill-down vào chứng từ chi tiết cần policy/role riêng. Không cấp quyền admin chỉ để xem dashboard.
- Test phải thử cả đường UI/API/export và log; ca thu hồi cần xác nhận token/session không còn hiệu lực theo thời hạn đã quy định.
- Hồ sơ nghiệm thu gồm sơ đồ tenant/organization, data classification, IAM, role/access matrix, SoD, service identity, audit, test evidence và sign-off của owner.

## 22. Checklist trước khi chốt kiến trúc

- [ ] Đã phân biệt tenant, pháp nhân, company code, business unit, nhà máy, kho và miền dữ liệu.
- [ ] Mỗi miền dữ liệu có owner, steward, custodian, phân loại và quy tắc chia sẻ.
- [ ] Mô hình một instance/nhiều instance/hybrid được đánh giá theo pháp lý, rủi ro, chi phí và vận hành.
- [ ] Ranh giới dữ liệu được thực thi ở lớp dịch vụ/dữ liệu, không chỉ ẩn menu.
- [ ] Có IdP/SSO/MFA và quy trình joiner-mover-leaver.
- [ ] Danh tính con người, đối tác, service account, admin và break-glass được tách biệt.
- [ ] Role và data scope được thiết kế riêng; có kiểm soát hành động và hạn mức phê duyệt.
- [ ] SoD có ma trận xung đột, ngoại lệ, kiểm soát bù và người giám sát.
- [ ] Quyền API, batch, BI, export và báo cáo tuân theo cùng chính sách dữ liệu.
- [ ] Secret, certificate, encryption, backup, retention và data residency được xác định.
- [ ] Audit log đủ để truy vết nhưng không làm lộ bí mật hoặc dữ liệu nhạy cảm.
- [ ] Đã thử truy cập hợp lệ và truy cập bị cấm trên UI, API, báo cáo và tích hợp.
- [ ] Có bằng chứng thu hồi quyền sau thay đổi vị trí, nghỉ việc và hết hợp đồng đối tác.
- [ ] Quyết định kiến trúc có ADR, owner, người phê duyệt và điều kiện xem xét lại.
- [ ] RTM liên kết yêu cầu bảo mật/dữ liệu với thiết kế, cấu hình, kiểm thử và nghiệm thu.

**Nguyên tắc cần nhớ:** kiến trúc ERP an toàn phải kết hợp đúng **ranh giới dữ liệu, danh tính đáng tin cậy và quyền được cấp có điều kiện**. Người dùng được xác thực không có nghĩa họ được xem mọi dữ liệu; dữ liệu dùng chung không có nghĩa mọi pháp nhân được sửa như nhau; tài khoản tích hợp không được thay người có thẩm quyền phê duyệt nghiệp vụ. Khi các ranh giới được xác định từ đầu, kiểm soát được thực thi xuyên UI/API/báo cáo và có bằng chứng kiểm thử, hệ thống sẽ dễ mở rộng, đối soát và vận hành hơn.
