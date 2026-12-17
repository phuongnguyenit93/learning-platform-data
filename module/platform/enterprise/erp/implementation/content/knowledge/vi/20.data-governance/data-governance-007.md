# Quản lý dữ liệu nhạy cảm cùng phạm vi truy cập

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Nhận diện dữ liệu nhạy cảm trong ERP theo mức độ ảnh hưởng nếu bị xem, sửa, mất, tiết lộ hoặc sử dụng sai mục đích.
2. Phân loại dữ liệu theo mức công khai, nội bộ, mật, hạn chế và xác định chủ sở hữu dữ liệu, người quản lý, mục đích sử dụng cùng thời hạn lưu giữ.
3. Thiết kế phạm vi truy cập theo vai trò, pháp nhân, chi nhánh, kho, nhóm khách hàng/nhà cung cấp, trường dữ liệu, thao tác và mục đích nghiệp vụ.
4. Áp dụng nguyên tắc quyền tối thiểu, phân tách nhiệm vụ, cấp quyền theo nhu cầu công việc và rà soát/thu hồi quyền trong suốt vòng đời tài khoản.
5. Chọn biện pháp bảo vệ phù hợp như che dữ liệu, mã hóa, tokenization, giới hạn xuất dữ liệu, bảo vệ môi trường phi production và quản lý secret.
6. Kiểm soát việc truy cập dữ liệu qua giao diện ERP, API, báo cáo, tệp xuất, tích hợp, bản sao lưu và công cụ hỗ trợ.
7. Xây dựng tiêu chí chấp nhận, test case, audit và quy trình xử lý sự cố để chứng minh dữ liệu chỉ được truy cập trong phạm vi đã phê duyệt.

Bài thuộc chương **Quản trị dữ liệu** của **ERP_IMPLEMENTATION**. Module tập trung lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống. Dữ liệu ERP thường kết hợp thông tin khách hàng, nhà cung cấp, nhân viên, tài chính, giá bán, tồn kho, hợp đồng và lịch sử giao dịch. Quản lý dữ liệu nhạy cảm cùng phạm vi truy cập giúp bảo vệ thông tin, duy trì kiểm soát nghiệp vụ và bảo đảm người dùng chỉ thấy hoặc thực hiện những gì cần cho công việc được giao.

## 1. Dữ liệu nhạy cảm trong ERP là gì?

Dữ liệu nhạy cảm là dữ liệu mà việc truy cập, tiết lộ, thay đổi, mất mát hoặc sử dụng sai có thể gây ảnh hưởng đến cá nhân, doanh nghiệp, đối tác, hoạt động vận hành, tài chính, an ninh hoặc nghĩa vụ tuân thủ.

Trong ERP, dữ liệu nhạy cảm không chỉ là mật khẩu hay số tài khoản ngân hàng. Một trường dữ liệu riêng lẻ có thể không quá nhạy cảm, nhưng khi kết hợp với các trường khác có thể tiết lộ thông tin đáng kể. Ví dụ, mã khách hàng kết hợp tên, địa chỉ giao hàng, lịch sử mua và mức chiết khấu có thể tiết lộ danh tính, hành vi mua hoặc chiến lược thương mại.

Các nhóm dữ liệu thường gặp:

| Nhóm | Ví dụ trong ERP | Rủi ro nếu truy cập sai |
|---|---|---|
| Thông tin cá nhân | Họ tên, số điện thoại, email, địa chỉ, mã định danh cá nhân | Xâm phạm riêng tư, lừa đảo hoặc sử dụng ngoài mục đích |
| Nhân sự và tiền lương | Hợp đồng lao động, lương, phụ cấp, tài khoản nhận lương, đánh giá nhân viên | Tiết lộ thông tin nhân sự, gây thiệt hại hoặc tranh chấp |
| Khách hàng | Người liên hệ, địa chỉ giao hàng, lịch sử mua, công nợ, hạn mức tín dụng | Lộ dữ liệu khách hàng, gian lận hoặc ảnh hưởng quan hệ thương mại |
| Nhà cung cấp | Người liên hệ, mã số thuế, tài khoản ngân hàng, điều khoản thanh toán | Chuyển tiền sai, giả mạo thay đổi thông tin hoặc gian lận thanh toán |
| Tài chính/kế toán | Số dư, bút toán, tài khoản, báo cáo quản trị, dự báo dòng tiền | Sai lệch báo cáo, tiết lộ tình hình tài chính hoặc thao túng số liệu |
| Giá và thương mại | Giá vốn, giá bán theo khách hàng, chiết khấu, biên lợi nhuận, hợp đồng | Lộ chiến lược giá và bí mật kinh doanh |
| Kho và chuỗi cung ứng | Vị trí hàng giá trị cao, tồn kho, lịch giao, định mức và kế hoạch sản xuất | Thất thoát, gián đoạn hoặc lộ kế hoạch vận hành |
| Bảo mật và vận hành | API key, token, certificate, secret, log có dữ liệu thật | Chiếm quyền hệ thống hoặc truy cập trái phép |
| Dữ liệu giao dịch | Đơn hàng, hóa đơn, phiếu nhận, thanh toán, lịch sử thay đổi | Gian lận, sửa chứng từ, mất dấu vết hoặc sai đối soát |

Không nên coi mọi dữ liệu trong cùng một module có cùng mức nhạy cảm. Một nhân viên bán hàng có thể cần xem tên và địa chỉ giao hàng của khách hàng nhưng không cần xem số tài khoản ngân hàng, thông tin lương hoặc toàn bộ công nợ của khách hàng khác.

### 1.1. Bảo vệ cả tính bí mật, toàn vẹn và sẵn sàng

Quản trị dữ liệu nhạy cảm cần xem ba khía cạnh:

- **Bí mật (Confidentiality):** chỉ người và hệ thống được phép mới được xem hoặc nhận dữ liệu.
- **Toàn vẹn (Integrity):** dữ liệu chỉ được sửa bởi chủ thể có quyền, đúng quy trình và có thể truy vết.
- **Sẵn sàng (Availability):** người có nhiệm vụ vẫn truy cập được dữ liệu cần thiết khi làm việc hoặc xử lý sự cố.

Ví dụ, che toàn bộ số tài khoản nhà cung cấp giúp hạn chế lộ thông tin, nhưng nếu bộ phận thanh toán không thể truy cập dữ liệu cần thiết theo quy trình đã duyệt thì hoạt động thanh toán bị gián đoạn. Ngược lại, cho mọi nhân viên xem toàn bộ tài khoản ngân hàng để tránh chậm xử lý là mở quyền quá rộng. Cần xác định đúng vai trò, thời điểm và mục đích truy cập.

## 2. Phân loại dữ liệu và xác định chủ sở hữu

Trước khi cấu hình quyền, doanh nghiệp cần biết dữ liệu nào tồn tại, ai chịu trách nhiệm, dữ liệu được dùng vào mục đích gì và mức bảo vệ nào phù hợp.

Một mô hình phân loại đơn giản có thể gồm:

| Mức | Mô tả | Ví dụ | Kiểm soát tham khảo |
|---|---|---|---|
| **Công khai** | Có thể chia sẻ công khai sau khi được phê duyệt | Thông tin giới thiệu sản phẩm đã công bố | Kiểm soát tính chính xác và phê duyệt phát hành |
| **Nội bộ** | Chỉ dùng trong hoạt động doanh nghiệp | Hướng dẫn quy trình, danh mục nội bộ không nhạy cảm | Xác thực người dùng, quyền theo nhóm |
| **Mật** | Có thể gây thiệt hại thương mại/vận hành nếu tiết lộ | Giá mua, giá vốn, điều khoản hợp đồng, kế hoạch kinh doanh | Quyền theo vai trò/phạm vi, audit và giới hạn xuất |
| **Hạn chế** | Có tác động cao đến cá nhân, tài chính, an ninh hoặc kiểm soát | Tài khoản ngân hàng, dữ liệu lương, thông tin định danh, credential | Truy cập rất hẹp, che dữ liệu, mã hóa, giám sát và phê duyệt tăng cường |

Tên mức phân loại có thể khác giữa doanh nghiệp. Điều quan trọng là có định nghĩa, ví dụ, owner và quy tắc xử lý rõ; không chỉ gắn nhãn mà không thay đổi cách bảo vệ.

### 2.1. Phân loại theo trường và theo ngữ cảnh

Không nhất thiết gắn một mức cho cả bảng hoặc toàn bộ chứng từ. Ví dụ bản ghi nhà cung cấp có thể chứa:

- Tên pháp lý: mật hoặc nội bộ tùy chính sách.
- Mã số thuế: dữ liệu định danh doanh nghiệp, có phạm vi sử dụng cụ thể.
- Email người liên hệ: thông tin cá nhân cần giới hạn mục đích.
- Số tài khoản ngân hàng: hạn chế.
- Điều khoản thanh toán: mật.
- Trạng thái nhà cung cấp: nội bộ.
- Mã nhà cung cấp: mã tham chiếu không nhất thiết nhạy cảm, nhưng vẫn có thể dùng để liên kết dữ liệu.

Phân loại cần xem cả khả năng kết hợp dữ liệu. Một báo cáo không chứa số định danh trực tiếp nhưng có tên, địa chỉ, ngày giao dịch và số điện thoại vẫn có thể nhận diện một cá nhân.

### 2.2. Chủ sở hữu dữ liệu và người quản lý dữ liệu

Cần phân biệt trách nhiệm:

| Vai trò | Trách nhiệm |
|---|---|
| **Data Owner – Chủ sở hữu dữ liệu** | Chịu trách nhiệm nghiệp vụ về mục đích, chất lượng, phân loại, quyền truy cập và chấp nhận rủi ro trong phạm vi được giao |
| **Data Steward – Người quản lý dữ liệu** | Duy trì định nghĩa, quy tắc, chất lượng, metadata, quy trình thay đổi và xử lý ngoại lệ |
| **Data Custodian/IT** | Vận hành lưu trữ, backup, quyền kỹ thuật, mã hóa, giám sát và phục hồi theo chính sách |
| **Data Consumer – Người sử dụng dữ liệu** | Dùng dữ liệu đúng mục đích, phạm vi, thời hạn và trách nhiệm đã được cấp |
| **Security/Privacy/Compliance** | Tư vấn hoặc giám sát kiểm soát bảo mật, riêng tư và nghĩa vụ tuân thủ theo phân công |

IT không tự quyết định mục đích nghiệp vụ chỉ vì có quyền quản trị database. Chủ quy trình cũng không nên tự cấp quyền kỹ thuật vượt khỏi cơ chế quản trị. Phân công rõ giúp quyết định truy cập có người chịu trách nhiệm.

### 2.3. Danh mục dữ liệu nhạy cảm

Một data inventory tối thiểu nên có:

- Tên tập dữ liệu/trường và mô tả.
- Quy trình, module, bảng hoặc API liên quan.
- Mức phân loại.
- Chủ sở hữu và steward.
- Mục đích sử dụng và nhóm người dùng được phép.
- Nguồn dữ liệu chính thức và hệ thống nhận/chia sẻ.
- Vị trí lưu trữ, bản sao, báo cáo và môi trường sử dụng.
- Thời hạn lưu giữ, cách lưu trữ/ẩn danh/xóa.
- Yêu cầu mã hóa, masking, audit và phê duyệt.
- Rủi ro và biện pháp kiểm soát hiện có.

Danh mục phải bao phủ cả bản xuất Excel, file đính kèm, data warehouse, bản sao UAT, backup, log và dữ liệu do nhà cung cấp xử lý; không chỉ database ERP chính.

## 3. Xác định phạm vi truy cập

“Có quyền vào module” chưa đủ để kết luận người dùng được phép xem mọi dữ liệu trong module. Phạm vi truy cập cần được xác định theo nhiều chiều.

### 3.1. Các chiều phạm vi

| Chiều | Câu hỏi | Ví dụ |
|---|---|---|
| **Chủ thể** | Ai hoặc hệ thống nào truy cập? | Nhân viên bán hàng, kế toán phải thu, service account WMS |
| **Vai trò** | Người đó thực hiện chức năng nào? | Tạo đơn, xem công nợ, duyệt thanh toán |
| **Tổ chức** | Thuộc pháp nhân/chi nhánh/kho nào? | Chỉ công ty E1, chi nhánh HN, kho WH-01 |
| **Đối tượng** | Được xem nhóm bản ghi nào? | Khách hàng được phân công, nhà cung cấp do bộ phận quản lý |
| **Trường dữ liệu** | Được xem trường nào, ở dạng nào? | Xem tên và email nhưng số tài khoản bị che |
| **Thao tác** | Được đọc, tạo, sửa, duyệt, xóa, xuất hay chia sẻ? | Được xem hóa đơn nhưng không sửa tài khoản ngân hàng |
| **Mục đích** | Vì sao cần dữ liệu? | Xử lý đơn bán, đối chiếu hóa đơn, thực hiện thanh toán |
| **Thời gian** | Quyền có hiệu lực khi nào? | Quyền tạm thời đến hết ngày diễn tập |
| **Kênh** | Truy cập qua đâu? | ERP UI, API, báo cáo, mobile, export |
| **Môi trường** | Được dùng ở đâu? | Production, UAT đã ẩn danh, môi trường phát triển |
| **Điều kiện** | Có điều kiện bổ sung nào? | MFA, thiết bị quản lý, phê duyệt bổ sung, ticket hợp lệ |

Một quyết định truy cập tốt trả lời đủ các câu hỏi quan trọng. Ví dụ “kế toán được xem nhà cung cấp” còn quá rộng; cần xác định pháp nhân, trường, mục đích, thao tác và việc có được xem thông tin ngân hàng đầy đủ hay không.

### 3.2. Quyền theo vai trò (RBAC)

RBAC gán quyền theo vai trò công việc. Ví dụ:

- Nhân viên bán hàng: tạo đơn bán và xem khách hàng thuộc phạm vi được phân công.
- Nhân viên kho: xác nhận nhận/xuất hàng tại kho được giao.
- Kế toán phải thu: xem hóa đơn và công nợ khách hàng trong pháp nhân phụ trách.
- Kế toán phải trả: xử lý hóa đơn nhà cung cấp và đối chiếu chứng từ.
- Thủ quỹ/treasury: thực hiện thanh toán theo lệnh đã được duyệt.
- Data steward: quản lý một số trường dữ liệu chủ theo quy trình.
- Quản trị ERP: cấu hình kỹ thuật trong phạm vi được phân quyền, không mặc nhiên có quyền nghiệp vụ.

Ưu điểm của RBAC là dễ quản lý theo công việc và dễ rà soát. Hạn chế là một vai trò có thể cần phạm vi khác nhau theo chi nhánh, dự án, khách hàng hoặc thời gian.

### 3.3. Quyền theo thuộc tính/điều kiện (ABAC)

ABAC quyết định truy cập dựa trên thuộc tính của người dùng, dữ liệu, hành động và ngữ cảnh. Ví dụ:

- Người dùng thuộc pháp nhân E1.
- Bản ghi khách hàng thuộc vùng bán hàng HN.
- Người dùng được phân công phụ trách khách hàng đó.
- Hành động là xem địa chỉ giao hàng.
- Truy cập qua ứng dụng ERP đã xác thực.
- Thời điểm nằm trong thời gian làm việc hoặc phiên truy cập được phê duyệt.

Một chính sách khái niệm:

~~~text
ALLOW nếu:
  user.role = Sales_Representative
  AND user.legal_entity = record.legal_entity
  AND user.sales_region = record.sales_region
  AND action = READ
  AND field nằm trong nhóm trường bán hàng được phép
  AND user.account_status = ACTIVE
NGƯỢC LẠI: DENY
~~~

Đây là mô tả logic để thiết kế chính sách, không phải cú pháp của một sản phẩm ERP cụ thể. Khi triển khai cần xác minh nền tảng hỗ trợ row-level/field-level security hoặc phải bổ sung cơ chế được nhà cung cấp hỗ trợ.

### 3.4. Kết hợp RBAC và ABAC

Nhiều hệ thống dùng RBAC làm nền và thêm thuộc tính để thu hẹp phạm vi:

- RBAC xác định nhân viên thuộc vai trò bán hàng.
- ABAC giới hạn bản ghi theo pháp nhân, vùng và khách hàng được giao.
- Field-level control che trường ngân hàng hoặc định danh.
- Điều kiện thời gian giới hạn quyền tạm thời.
- Audit ghi lại truy cập nhạy cảm và hành động thay đổi.

Không nên xây một ma trận vai trò quá lớn bằng cách tạo một role riêng cho từng người dùng nếu có thể dùng thuộc tính có quản trị. Ngược lại, không dùng thuộc tính phức tạp khi sản phẩm không thể thực thi và kiểm tra chính xác.

## 4. Nguyên tắc quyền tối thiểu và từ chối mặc định

**Least privilege** nghĩa là cấp đúng quyền tối thiểu cần để hoàn thành công việc, trong phạm vi và thời gian cần thiết. Quyền không cần thiết phải được loại bỏ, kể cả khi việc cấp rộng giúp thao tác thuận tiện hơn.

Các nguyên tắc thực hành:

1. **Deny by default:** nếu không có quy tắc cho phép rõ ràng, từ chối truy cập.
2. **Need to know:** chỉ hiển thị dữ liệu cần cho nhiệm vụ.
3. **Need to do:** chỉ cấp thao tác cần thiết; quyền xem không đồng nghĩa quyền sửa/duyệt/xuất.
4. **Scope limitation:** giới hạn theo pháp nhân, chi nhánh, kho, nhóm khách hàng hoặc đối tượng được giao.
5. **Time limitation:** quyền tạm thời có ngày hết hạn và người phê duyệt.
6. **Separation of duties:** tách người tạo, kiểm tra, duyệt và thực hiện giao dịch nhạy cảm.
7. **No implicit admin access:** quyền quản trị kỹ thuật không mặc nhiên cho phép xem hoặc sửa mọi dữ liệu nghiệp vụ.
8. **Periodic review:** rà soát quyền định kỳ và khi thay đổi công việc.
9. **Revoke promptly:** thu hồi quyền khi không còn nhu cầu hoặc tài khoản không còn hợp lệ.
10. **Auditable access:** hành động nhạy cảm phải có thể truy vết.

### 4.1. Đọc, sửa, duyệt và xuất là các quyền khác nhau

Một ma trận quyền nên tách thao tác:

| Thao tác | Ý nghĩa | Ví dụ kiểm soát |
|---|---|---|
| READ | Xem dữ liệu | Chỉ xem khách hàng được giao |
| CREATE | Tạo bản ghi | Tạo yêu cầu mua nhưng chưa phát hành |
| UPDATE | Sửa dữ liệu | Sửa địa chỉ giao hàng theo quyền |
| APPROVE | Phê duyệt | Duyệt đơn theo hạn mức và SoD |
| POST/CONFIRM | Ghi sổ/xác nhận nghiệp vụ | Xác nhận phiếu nhận hoặc ghi sổ |
| CANCEL/REVERSE | Hủy/đảo | Chỉ người có thẩm quyền, có lý do và liên kết |
| EXPORT | Xuất dữ liệu | Giới hạn trường, số dòng, mục đích và nơi lưu |
| SHARE | Chia sẻ ra ngoài | Cần phê duyệt, thời hạn và người nhận xác định |
| ADMINISTER | Quản trị cấu hình | Tách khỏi quyền nghiệp vụ khi có thể |

Đặc biệt, quyền EXPORT và SHARE thường tạo rủi ro lớn vì dữ liệu rời khỏi kiểm soát trực tiếp của ERP. Không nên mặc định người có quyền READ được phép tải toàn bộ danh sách khách hàng hoặc nhà cung cấp.

## 5. Phân tách nhiệm vụ (SoD) đối với dữ liệu nhạy cảm

SoD giúp ngăn một người tự thực hiện toàn bộ chuỗi hành động có thể gây gian lận hoặc che giấu sai sót.

Ví dụ trong thay đổi tài khoản ngân hàng nhà cung cấp:

1. Nhân viên AP tạo yêu cầu thay đổi.
2. Data steward kiểm tra hồ sơ và nguồn xác minh.
3. Người duyệt độc lập phê duyệt.
4. Người có quyền cập nhật master data hoặc quy trình tự động áp dụng sau phê duyệt.
5. Treasury dùng thông tin đã được xác nhận để thanh toán.
6. Audit lưu người tạo, người duyệt, thay đổi và thời điểm.

Không nên để một người vừa nhập tài khoản ngân hàng, vừa duyệt thay đổi, vừa tạo lệnh thanh toán và tự phê duyệt lệnh đó.

### 5.1. Ma trận xung đột tham khảo

| Tổ hợp quyền | Rủi ro | Kiểm soát |
|---|---|---|
| Tạo nhà cung cấp + duyệt nhà cung cấp | Tạo đối tượng giả và tự hợp thức hóa | Tách người tạo/duyệt |
| Sửa tài khoản ngân hàng + duyệt thay đổi | Chuyển tiền tới tài khoản không được xác minh | Maker-checker độc lập, xác minh ngoài kênh thay đổi |
| Tạo hóa đơn + duyệt thanh toán | Ghi nhận nghĩa vụ và tự giải ngân | Tách AP, approver và treasury |
| Tạo đơn bán + duyệt giảm giá ngoại lệ | Tự cấp chiết khấu vượt thẩm quyền | Ngưỡng và phê duyệt độc lập |
| Điều chỉnh tồn kho + duyệt điều chỉnh | Che giấu thất thoát | Tách người lập, kiểm kê và phê duyệt |
| Quản trị quyền + tự cấp quyền nhạy cảm | Tự mở rộng quyền không kiểm soát | Phê duyệt độc lập, audit và rà soát đặc biệt |

Nếu nguồn lực nhỏ khiến không thể tách hoàn toàn, cần kiểm soát bù trừ được phê duyệt: review độc lập, báo cáo giao dịch nhạy cảm, xác nhận hai người hoặc giới hạn giá trị/thời gian. Kiểm soát bù trừ phải có bằng chứng, người thực hiện và tần suất rõ.

## 6. Vòng đời cấp, thay đổi và thu hồi quyền

Quyền truy cập phải theo vòng đời nhân sự và thay đổi tổ chức, không phải cấp một lần rồi giữ mãi.

### 6.1. Cấp quyền (Joiner)

Khi nhân sự mới vào:

- Có yêu cầu từ quản lý hoặc chủ quy trình.
- Xác định vai trò công việc, pháp nhân, chi nhánh, kho và dữ liệu cần dùng.
- Chọn role đã được chuẩn hóa thay vì cấp quyền lẻ tùy tiện.
- Kiểm tra xung đột SoD.
- Phê duyệt bởi người có thẩm quyền.
- Cấp tài khoản định danh cá nhân, xác thực phù hợp và MFA theo chính sách.
- Kiểm tra quyền thực tế sau cấp và lưu ticket/bằng chứng.

Không cấp quyền production nhạy cảm chỉ dựa trên yêu cầu miệng hoặc vì người dùng cần “thử cho nhanh”.

### 6.2. Thay đổi quyền (Mover)

Khi đổi bộ phận, chi nhánh, chức danh hoặc nhiệm vụ:

- Xác định quyền cũ nào không còn cần.
- Thu hồi hoặc hết hiệu lực quyền cũ trước/đồng thời với cấp quyền mới theo quy trình.
- Kiểm tra phạm vi dữ liệu và xung đột mới.
- Xác nhận quyền truy cập theo công việc mới.
- Rà soát quyền tạm, nhóm dùng chung và quyền kế thừa.

Một lỗi thường gặp là chỉ cộng quyền mới mà không loại quyền cũ, khiến nhân viên tích lũy quyền qua nhiều lần chuyển vị trí.

### 6.3. Thu hồi quyền (Leaver)

Khi nghỉ việc hoặc chấm dứt hợp đồng:

- Vô hiệu hóa tài khoản theo thời điểm được HR/đơn vị có thẩm quyền xác nhận.
- Thu hồi session, token, API credential, VPN và quyền bên ngoài liên quan.
- Chuyển giao công việc, dữ liệu sở hữu và workflow đang chờ.
- Thu hồi quyền nhóm, quyền tạm và tài khoản dịch vụ nếu có liên quan.
- Lưu bằng chứng thu hồi và kiểm tra đăng nhập sau thu hồi.

Không xóa lịch sử giao dịch hoặc audit của nhân viên đã nghỉ. Cần giữ dấu vết theo chính sách lưu trữ, đồng thời chấm dứt khả năng xác thực của tài khoản.

### 6.4. Quyền tạm thời và quyền khẩn cấp

Quyền tạm thời cần có:

- Mục đích và phạm vi cụ thể.
- Người yêu cầu và người phê duyệt.
- Thời điểm bắt đầu/kết thúc.
- Điều kiện tự hết hạn hoặc quy trình thu hồi.
- Log truy cập và hành động.
- Rà soát sau khi kết thúc.

Tài khoản khẩn cấp (break-glass) chỉ dùng khi quy trình thông thường không đáp ứng tình huống sự cố. Cần bảo vệ thông tin xác thực, yêu cầu lý do, cảnh báo khi sử dụng, ghi lại phiên thao tác và review độc lập sau sự cố. Không dùng break-glass cho công việc thường ngày.

## 7. Bảo vệ dữ liệu theo trường và theo môi trường

Phân quyền theo module hoặc bảng không phải lúc nào cũng đủ. Cần kết hợp quyền ở mức bản ghi, trường, hiển thị và môi trường.

### 7.1. Field-level access và masking

Ví dụ một nhân viên AP có thể cần xác minh tài khoản ngân hàng nhà cung cấp nhưng không phải lúc nào cũng cần thấy toàn bộ số tài khoản. Có thể:

- Hiển thị một phần số tài khoản, ví dụ chỉ bốn ký tự cuối.
- Chỉ cho một vai trò chuyên trách xem đầy đủ khi có mục đích được phê duyệt.
- Che dữ liệu trong báo cáo và file export.
- Ghi audit khi người dùng mở trường nhạy cảm đầy đủ.
- Không cho sửa trường ngân hàng qua màn hình thông thường; dùng workflow thay đổi riêng.

Masking chỉ kiểm soát hiển thị. Nó không thay thế quyền truy cập phía server, bảo vệ database, API, file export hoặc backup. Nếu người dùng không được phép xem dữ liệu, API cũng phải từ chối hoặc chỉ trả trường đã được phép.

### 7.2. Masking, tokenization và pseudonymization

| Biện pháp | Cách hoạt động | Trường hợp sử dụng |
|---|---|---|
| **Masking** | Ẩn một phần hoặc toàn bộ giá trị khi hiển thị | Màn hình/báo cáo chỉ cần nhận diện một phần |
| **Static data masking** | Thay dữ liệu thật bằng dữ liệu giả/đã biến đổi trong bản sao | UAT, đào tạo, phát triển |
| **Tokenization** | Thay giá trị nhạy cảm bằng token; giá trị gốc được giữ trong vùng kiểm soát riêng | Tích hợp hoặc quy trình không cần biết dữ liệu gốc |
| **Pseudonymization** | Thay định danh trực tiếp bằng mã giả nhưng vẫn có thể liên kết lại bằng thông tin riêng | Phân tích, kiểm thử hoặc nghiên cứu có kiểm soát |
| **Anonymization** | Biến đổi để không còn khả năng nhận diện cá nhân theo tiêu chuẩn áp dụng | Phân tích/chia sẻ khi thực sự đạt điều kiện ẩn danh |

Pseudonymization không đồng nghĩa với anonymization. Nếu vẫn có khóa hoặc dữ liệu bổ sung để liên kết lại, dữ liệu vẫn cần được bảo vệ phù hợp. Không tự gọi dữ liệu đã che tên là “ẩn danh” khi địa chỉ, số điện thoại hoặc mã giao dịch vẫn nhận diện được cá nhân.

### 7.3. Môi trường phi production

UAT, development, training và sandbox thường có nhiều người truy cập hơn production hoặc dùng dữ liệu cho mục đích thử nghiệm. Cần:

- Dùng dữ liệu giả lập hoặc bản sao đã masking theo chính sách.
- Không sao chép nguyên bộ dữ liệu production sang UAT chỉ để tiện kiểm thử.
- Xóa/ẩn credential, token, certificate và endpoint thật khỏi bản sao.
- Giới hạn người có quyền tải dữ liệu test.
- Kiểm tra file export, log, ảnh chụp và báo cáo có chứa dữ liệu thật không.
- Có thời hạn lưu và quy trình xóa dữ liệu thử.
- Rà soát quyền của vendor/consultant và thu hồi sau dự án.

Dữ liệu test phải đủ đại diện cho cấu trúc, phân bố và tình huống nghiệp vụ, nhưng không cần giữ thông tin nhận diện thật nếu mục tiêu kiểm thử không yêu cầu.

## 8. Mã hóa, quản lý khóa và secret

### 8.1. Mã hóa khi truyền và khi lưu

- **In transit:** bảo vệ dữ liệu khi truyền qua mạng, ví dụ sử dụng TLS theo cấu hình được phê duyệt.
- **At rest:** bảo vệ dữ liệu trong database, storage, file, backup và thiết bị lưu trữ.
- **Application-level protection:** bảo vệ trường đặc biệt ở tầng ứng dụng hoặc dịch vụ quản lý dữ liệu nếu cần tách quyền.
- **Key management:** quản lý vòng đời khóa, người được dùng, rotation, backup và thu hồi.

Mã hóa không tự động giải quyết mọi rủi ro. Nếu tài khoản ứng dụng có quyền đọc toàn bộ dữ liệu và khóa luôn được cấp tự động, người chiếm được tài khoản đó vẫn có thể đọc dữ liệu ở dạng rõ qua ứng dụng. Cần kết hợp xác thực, phân quyền, giám sát và kiểm soát khóa.

### 8.2. Quản lý khóa và secret

- Lưu khóa/secret trong hệ thống quản lý bí mật được tổ chức phê duyệt.
- Tách secret giữa UAT và production.
- Giới hạn người và service được đọc secret.
- Không ghi secret vào mã nguồn, file cấu hình công khai, ticket hoặc log.
- Có lịch rotation và quy trình thu hồi khi nghi ngờ lộ.
- Theo dõi version, thời điểm hết hạn và người chịu trách nhiệm.
- Kiểm tra ứng dụng vẫn hoạt động sau rotation và có phương án xử lý khi credential hết hạn.

Không dùng chung tài khoản cá nhân cho nhiều service. Tài khoản dịch vụ cần owner, mục đích, quyền tối thiểu, vòng đời và cách xác minh hoạt động.

## 9. Truy cập qua báo cáo, API và tệp xuất

Một người không xem được trường nhạy cảm trên màn hình ERP vẫn có thể nhận dữ liệu qua báo cáo, API, file export hoặc hệ thống tích hợp nếu các kênh đó không áp dụng cùng chính sách.

### 9.1. Báo cáo và dashboard

Mỗi báo cáo cần xác định:

- Người dùng/role nào được xem.
- Phạm vi pháp nhân, chi nhánh, kho, khách hàng và kỳ.
- Trường nào bị ẩn/che.
- Có hiển thị dữ liệu tổng hợp hay chi tiết?
- Có drill-down về chứng từ không và quyền drill-down có bị giới hạn không?
- Ai được xuất Excel/PDF và giới hạn số dòng?
- Dữ liệu được cache/lưu ở đâu và trong bao lâu?
- Có audit lượt xem/xuất đối với báo cáo nhạy cảm không?

Không cho rằng báo cáo tổng hợp luôn an toàn. Một báo cáo có một dòng duy nhất theo chi nhánh nhỏ có thể tiết lộ thông tin lương hoặc doanh số của một cá nhân.

### 9.2. API và service account

Mỗi API cần có:

- Client/service identity riêng.
- Scope và quyền tối thiểu theo endpoint, đối tượng và thao tác.
- Xác thực, quản lý secret/certificate và rotation.
- Giới hạn tốc độ, phân trang và lọc dữ liệu.
- Kiểm tra quyền ở server-side, không chỉ tin tham số do client gửi.
- Audit hoặc correlation ID để truy vết.
- Quy tắc loại bỏ trường nhạy cảm không cần thiết.
- Xử lý lỗi không tiết lộ dữ liệu hoặc cấu trúc bảo mật.

Ví dụ, connector WMS chỉ cần mã hàng, kho, số lượng, đơn vị tính và trạng thái giao dịch; không cần nhận email cá nhân, lương hoặc tài khoản ngân hàng của nhà cung cấp.

### 9.3. Xuất dữ liệu và chia sẻ file

Xuất dữ liệu tạo bản sao nằm ngoài cơ chế kiểm soát trực tiếp của ERP. Cần:

- Xác định mục đích, người nhận, trường và phạm vi.
- Hạn chế số dòng và loại dữ liệu.
- Che trường không cần thiết.
- Lưu nơi được tổ chức phê duyệt, có quyền và thời hạn.
- Không gửi file nhạy cảm qua email cá nhân hoặc kênh không được phép.
- Ghi nhận ai xuất, khi nào, từ báo cáo nào và lý do nếu chính sách yêu cầu.
- Xóa bản sao khi hết mục đích và thời hạn.
- Kiểm soát liên kết chia sẻ, quyền tải và khả năng chuyển tiếp.

Không mặc định người có quyền xem một bản ghi được phép xuất toàn bộ bảng dữ liệu.

## 10. Kiểm soát truy cập dữ liệu trong tích hợp và di chuyển

ERP thường trao đổi dữ liệu với CRM, WMS, ngân hàng, hóa đơn điện tử, hệ thống nhân sự và nền tảng phân tích. Mỗi luồng cần xác định trường nào được truyền, vì sao, ai sở hữu và hệ thống đích bảo vệ ra sao.

### 10.1. Data flow mapping

Với mỗi luồng dữ liệu, ghi:

1. Hệ thống nguồn và owner.
2. Hệ thống đích và bên nhận.
3. Mục đích xử lý.
4. Trường dữ liệu được gửi.
5. Mức phân loại của từng trường.
6. Giao thức, mã hóa và cơ chế xác thực.
7. Tài khoản dịch vụ và scope.
8. Thời gian lưu ở queue/log/cache.
9. Quy tắc retry, dead-letter và xóa.
10. Cách đối soát và xử lý sự cố.

Ví dụ luồng ERP–WMS chỉ cần thông tin phục vụ nhận/xuất hàng. Nếu connector gửi cả hồ sơ khách hàng đầy đủ vì dùng chung một payload, cần xem lại data minimization.

### 10.2. Dữ liệu trong migration

Khi chuyển dữ liệu sang ERP:

- Phân loại dữ liệu nguồn trước khi trích xuất.
- Xác định ai được đọc file extract và ai được chạy mapping.
- Lưu file trong vùng bảo vệ, có quyền và thời hạn.
- Che hoặc mã hóa dữ liệu khi dùng cho test.
- Không để file staging, log import và file lỗi chứa dữ liệu thật ở thư mục chia sẻ rộng.
- Chỉ nạp vào môi trường/tenant được phê duyệt.
- Kiểm tra quyền sau migration, tránh gán quyền mặc định quá rộng.
- Đối soát dữ liệu và xác nhận owner trước khi mở quyền người dùng.
- Xóa file tạm theo chính sách sau khi hoàn tất và xác minh không còn bản sao ngoài kiểm soát.

Một bản migration thành công về số lượng bản ghi vẫn có thể thất bại về bảo mật nếu quyền trên dữ liệu đích không được kiểm tra.

## 11. Audit, giám sát và rà soát quyền

Quyền được cấp đúng lúc ban đầu có thể trở nên không phù hợp khi nhân sự đổi việc, tổ chức đổi cấu trúc hoặc dự án kết thúc. Cần giám sát liên tục và rà soát định kỳ.

### 11.1. Sự kiện nên audit

- Cấp, sửa, thu hồi vai trò và quyền.
- Truy cập hoặc xuất dữ liệu hạn chế theo chính sách.
- Xem đầy đủ trường nhạy cảm nếu có yêu cầu giám sát.
- Thay đổi tài khoản ngân hàng, hạn mức tín dụng, giá hoặc dữ liệu chủ trọng yếu.
- Duyệt, ghi sổ, hủy, đảo và điều chỉnh giao dịch nhạy cảm.
- Sử dụng tài khoản quản trị hoặc break-glass.
- Thay đổi API scope, service account, secret reference và cấu hình bảo mật.
- Export dữ liệu hàng loạt, tạo liên kết chia sẻ hoặc tải bản sao.

Audit log cần ghi đủ ngữ cảnh nhưng không lưu thêm dữ liệu nhạy cảm không cần thiết. Ví dụ có thể ghi mã bản ghi và tên trường thay đổi, thay vì ghi toàn bộ số tài khoản ngân hàng vào log.

### 11.2. Rà soát quyền định kỳ

Một đợt access review nên kiểm tra:

- Người dùng còn làm việc và đúng đơn vị không?
- Vai trò có còn phù hợp với nhiệm vụ hiện tại không?
- Phạm vi pháp nhân/chi nhánh/kho có đúng không?
- Có quyền trùng, quyền kế thừa hoặc quyền admin không cần thiết không?
- Có xung đột SoD hoặc quyền tạo–duyệt cùng lúc không?
- Quyền tạm đã hết hạn nhưng chưa thu hồi không?
- Service account có owner và còn được sử dụng không?
- Vendor/consultant còn cần quyền không?
- Các lần truy cập/xuất dữ liệu bất thường có được giải thích không?

Kết quả review cần có người xác nhận, danh sách quyền giữ/thu hồi/điều chỉnh, deadline và bằng chứng thực thi. Không chỉ gửi file Excel cho quản lý đánh dấu mà không kiểm tra quyền thực tế sau đó.

## 12. Lưu giữ, lưu trữ và xóa dữ liệu

Bảo vệ dữ liệu không chỉ là ai được xem. Cần xác định dữ liệu được giữ bao lâu, khi nào chuyển archive, khi nào xóa hoặc ẩn danh và ai phê duyệt.

### 12.1. Nguyên tắc vòng đời

- Chỉ thu thập trường cần cho mục đích đã xác định.
- Xác định thời hạn lưu theo nghiệp vụ, hợp đồng và nghĩa vụ áp dụng.
- Hạn chế truy cập dữ liệu đã hết nhu cầu sử dụng thường xuyên.
- Chuyển archive theo chính sách, giữ quyền và tính toàn vẹn.
- Xóa hoặc ẩn danh khi hết thời hạn và không còn nghĩa vụ giữ.
- Xử lý legal hold hoặc yêu cầu điều tra theo quy trình có thẩm quyền.
- Xem cả backup, bản sao, file export và hệ thống nhận dữ liệu.
- Lưu bằng chứng xóa/ẩn danh phù hợp.

Không tự đặt thời hạn pháp lý chung cho mọi loại dữ liệu. Kế toán, hóa đơn, hợp đồng, nhân sự và dữ liệu cá nhân có thể có yêu cầu khác nhau theo loại hồ sơ và bối cảnh. Chủ dữ liệu, pháp chế và bộ phận tuân thủ phải xác nhận thời hạn áp dụng.

### 12.2. Xóa dữ liệu và backup

Xóa một bản ghi khỏi ERP không có nghĩa dữ liệu đã biến mất khỏi backup, replica, data warehouse, log hoặc file đã tải xuống. Chính sách cần nói rõ:

- Bản chính được xóa/ẩn danh thế nào?
- Bản sao được đồng bộ xử lý ra sao?
- Backup hết hạn theo lịch nào?
- Khi restore backup cũ, dữ liệu đã xóa có thể xuất hiện lại không và cần xử lý thế nào?
- File export ở máy người dùng hoặc vùng chia sẻ được thu hồi ra sao?
- Có cần lưu bằng chứng xóa và người phê duyệt không?

Nếu không thể xóa ngay khỏi backup bất biến, cần xác định thời hạn hết vòng đời backup, hạn chế quyền truy cập và ngăn dữ liệu bị đưa trở lại môi trường sử dụng sau restore mà không qua quy trình xử lý.

## 13. Ví dụ xuyên suốt: phạm vi truy cập dữ liệu khách hàng và nhà cung cấp

**Tình huống giả định:** Công ty An Phú có hai pháp nhân E1 và E2, ba chi nhánh HN, HCM, ĐN và hai kho WH-01, WH-02. ERP quản lý:

- Hồ sơ khách hàng: mã, tên, người liên hệ, email, điện thoại, địa chỉ giao hàng, mã số thuế.
- Giao dịch bán: đơn hàng, giá, chiết khấu, hạn mức tín dụng, hóa đơn và công nợ.
- Hồ sơ nhà cung cấp: tên, mã số thuế, người liên hệ, tài khoản ngân hàng, điều khoản thanh toán.
- Giao dịch mua: đơn mua, phiếu nhận, hóa đơn nhà cung cấp và thanh toán.

Chính sách giả định của bài:

- Nhân viên bán hàng chỉ xử lý khách hàng và đơn bán thuộc pháp nhân/vùng được giao.
- Kế toán phải thu xử lý hóa đơn và công nợ trong pháp nhân phụ trách.
- Nhân viên kho chỉ xem dữ liệu cần cho giao/nhận tại kho được giao.
- Nhân viên AP xử lý hóa đơn nhà cung cấp nhưng không tự duyệt thay đổi tài khoản ngân hàng.
- Treasury thực hiện thanh toán theo lệnh đã được duyệt và cần xem thông tin ngân hàng đầy đủ tại thời điểm thực hiện.
- Quản trị ERP có quyền kỹ thuật nhưng không mặc nhiên có quyền nghiệp vụ xem/sửa toàn bộ dữ liệu.
- Dữ liệu thật không được sao chép nguyên trạng sang UAT.

### 13.1. Ma trận quyền tham khảo

| Vai trò | Dữ liệu được xem | Thao tác được phép | Giới hạn |
|---|---|---|---|
| Sales Representative | Tên, liên hệ, địa chỉ giao hàng và đơn bán của khách hàng được giao | Tạo/cập nhật đơn trong phạm vi | Không xem tài khoản ngân hàng, lương, công nợ ngoài phạm vi hoặc khách hàng khác |
| AR Clerk | Hóa đơn, số dư, hạn mức và thông tin cần thu hồi nợ của khách hàng trong pháp nhân | Đối chiếu, ghi nhận nghiệp vụ theo quyền | Không sửa tài khoản ngân hàng nhà cung cấp; không truy cập pháp nhân khác |
| Warehouse Clerk | Mã hàng, số lượng, địa điểm, thông tin giao nhận cần thiết | Xác nhận nhận/xuất theo kho | Không xem giá vốn/biên lợi nhuận hoặc dữ liệu cá nhân không cần thiết |
| AP Clerk | Hồ sơ nhà cung cấp và hóa đơn trong phạm vi; tài khoản ngân hàng có thể bị che | Nhập hóa đơn, đối chiếu, tạo yêu cầu thay đổi | Không tự duyệt thay đổi ngân hàng hoặc tự giải ngân |
| Treasury | Thông tin ngân hàng cần cho lệnh thanh toán đã duyệt | Thực hiện thanh toán theo lệnh hợp lệ | Không tự tạo và duyệt thay đổi master data |
| Data Steward | Trường dữ liệu chủ thuộc phạm vi quản lý | Chuẩn hóa/cập nhật theo workflow | Thay đổi nhạy cảm cần người duyệt độc lập |
| ERP Administrator | Cấu hình và metadata kỹ thuật cần vận hành | Quản trị theo change | Không mặc nhiên có quyền xem toàn bộ dữ liệu nghiệp vụ |

Ma trận chỉ là ví dụ. Doanh nghiệp phải xác nhận role, tổ chức, chính sách dữ liệu và khả năng thực thi của ERP trước khi dùng làm cấu hình thật.

### 13.2. Tình huống truy cập

- Sales HN truy cập khách hàng thuộc vùng HN và pháp nhân E1: được xem trường bán hàng cần thiết.
- Sales HN truy cập khách hàng thuộc E2 hoặc vùng không được giao: bị từ chối.
- Warehouse WH-01 xem phiếu xuất tại WH-01: được xem mã hàng, số lượng và địa điểm cần xử lý; không xem thông tin lương hoặc tài khoản ngân hàng.
- AP Clerk xem hồ sơ nhà cung cấp: xem thông tin cần đối chiếu, số tài khoản bị che theo chính sách.
- AP Clerk thử sửa tài khoản ngân hàng: không được cập nhật trực tiếp; phải tạo yêu cầu thay đổi.
- Treasury mở lệnh thanh toán đã được duyệt: được xem thông tin ngân hàng cần thiết trong phiên và phạm vi được cấp; hành động được audit.
- ERP Administrator truy cập báo cáo lương: bị từ chối nếu không có quyền nghiệp vụ được phê duyệt riêng.

### 13.3. Dữ liệu trong UAT

Bản sao UAT có thể giữ cấu trúc và quan hệ:

- Mã khách hàng và nhà cung cấp giả lập.
- Đơn hàng, hóa đơn, phiếu nhận và trạng thái có liên kết.
- Giá trị tiền tệ và phân bố giao dịch đủ đại diện.
- Vai trò, pháp nhân, chi nhánh và kho mẫu.

Nhưng cần thay hoặc che tên, điện thoại, email, địa chỉ, mã định danh, tài khoản ngân hàng và trường nhận diện khác nếu không cần dữ liệu thật. Nếu cần kiểm tra định dạng hoặc tính duy nhất, dùng dữ liệu giả lập có kiểm soát hoặc token ổn định được phê duyệt, không tự sao chép dữ liệu thật.

## 14. Kiểm soát truy cập khi có nhà cung cấp/đối tác triển khai

Trong dự án ERP, tư vấn triển khai và nhà cung cấp có thể cần quyền cấu hình, kiểm thử, xử lý lỗi hoặc hỗ trợ dữ liệu. Quyền bên ngoài phải được giới hạn theo hợp đồng, công việc và thời gian.

- Tạo danh tính riêng cho từng cá nhân; không dùng chung tài khoản consultant.
- Cấp quyền theo ticket, module, môi trường và thời hạn.
- Dùng dữ liệu đã masking cho UAT khi có thể.
- Không cho truy cập production mặc định; nếu cần, phải có phê duyệt và giám sát.
- Không cấp quyền export toàn bộ dữ liệu chỉ để điều tra lỗi nếu có thể dùng bản ghi đã che.
- Bật audit và ghi lại phiên truy cập hỗ trợ theo chính sách.
- Thu hồi tài khoản, token, VPN, certificate và quyền sau khi kết thúc công việc.
- Kiểm tra file/tài liệu được đối tác tải về và cách hoàn trả/xóa theo thỏa thuận.
- Xác định trách nhiệm thông báo sự cố và phối hợp điều tra.

Nếu cần quyền hỗ trợ production, có thể dùng truy cập tạm thời, giới hạn phiên, người nội bộ giám sát và dữ liệu cụ thể được phê duyệt. Không gửi mật khẩu qua email hoặc tin nhắn để đối tác dùng chung.

## 15. Xử lý sự cố truy cập hoặc lộ dữ liệu

Khi phát hiện người dùng xem sai phạm vi, file nhạy cảm bị chia sẻ nhầm hoặc credential bị lộ, cần hành động theo quy trình incident của tổ chức.

Các bước thường gồm:

1. **Tiếp nhận và ghi nhận:** thời điểm, nguồn phát hiện, hệ thống, loại dữ liệu và phạm vi nghi ngờ.
2. **Khoanh vùng:** tạm khóa session/token/quyền hoặc liên kết chia sẻ có nguy cơ theo thẩm quyền.
3. **Bảo toàn bằng chứng:** log truy cập, audit, file, mã giao dịch và thời điểm; tránh sửa/xóa dấu vết.
4. **Đánh giá phạm vi:** dữ liệu nào, bao nhiêu bản ghi, ai có thể đã truy cập/nhận, trong khoảng thời gian nào.
5. **Ngăn tiếp diễn:** thu hồi credential, sửa quyền, khóa endpoint hoặc dừng luồng xuất bị ảnh hưởng.
6. **Đánh giá tác động:** chủ dữ liệu, bảo mật, pháp chế và đơn vị liên quan xác định rủi ro và nghĩa vụ xử lý/thông báo.
7. **Khắc phục:** sửa chính sách, cấu hình, dữ liệu, workflow và kiểm thử lại.
8. **Rà soát sau sự cố:** nguyên nhân gốc, lỗ hổng quy trình, trách nhiệm, hành động phòng ngừa và bằng chứng đóng.

Không tự kết luận “không có rò rỉ” chỉ vì chưa thấy file bị tải. Cần xem log, API, cache, email, link chia sẻ và các hệ thống nhận dữ liệu trong phạm vi có thể kiểm tra.

## 16. Tiêu chí chấp nhận và kiểm thử quyền truy cập

Yêu cầu quyền truy cập cần kiểm thử cả trường hợp được phép và bị từ chối. Không chỉ xác nhận người dùng đúng role nhìn thấy dữ liệu.

| Mã | Tiêu chí chấp nhận | Bằng chứng |
|---|---|---|
| AC-ACC-01 | Người dùng chỉ xem bản ghi thuộc pháp nhân/chi nhánh/kho được cấp | Kết quả test với bản ghi trong và ngoài phạm vi |
| AC-ACC-02 | Trường hạn chế bị che hoặc từ chối theo role | Ảnh màn hình đã che dữ liệu và kết quả API |
| AC-ACC-03 | Quyền UPDATE/APPROVE/POST/EXPORT được tách theo ma trận đã duyệt | Test từng thao tác bằng tài khoản đại diện |
| AC-ACC-04 | Người tạo không tự duyệt hành động có xung đột SoD | Test từ chối và audit |
| AC-ACC-05 | Service account chỉ truy cập endpoint/trường cần thiết | Scope, policy và log kiểm tra |
| AC-ACC-06 | Quyền tạm hết hiệu lực tại thời điểm đã định nghĩa | Test sau khi hết hạn |
| AC-ACC-07 | Tài khoản bị vô hiệu hóa không thể đăng nhập hoặc dùng token cũ | Test xác thực và revoke session/token |
| AC-ACC-08 | Dữ liệu UAT không chứa trường thật bị cấm theo chính sách | Báo cáo masking/data scan |
| AC-ACC-09 | Export dữ liệu nhạy cảm bị giới hạn theo role, trường và phạm vi | Test export và kiểm tra file |
| AC-ACC-10 | Hành động nhạy cảm được audit mà không ghi secret hoặc dữ liệu thừa | Log review và đối chiếu hành động |
| AC-ACC-11 | API áp dụng cùng phạm vi truy cập như giao diện hoặc policy API được phê duyệt | Test gọi API trực tiếp với role/ID ngoài phạm vi |
| AC-ACC-12 | Quyền đối tác được thu hồi sau thời hạn hoặc khi kết thúc công việc | Danh sách tài khoản, trạng thái và bằng chứng revoke |

### 16.1. Bộ test mẫu

- Người dùng Sales HN xem khách hàng thuộc HN/E1: được phép.
- Người dùng Sales HN xem khách hàng thuộc HCM/E2: bị từ chối.
- Sales HN gọi API trực tiếp với mã khách hàng ngoài phạm vi: bị từ chối hoặc không trả dữ liệu.
- Warehouse WH-01 xem phiếu tại WH-02: bị từ chối.
- AP Clerk xem số tài khoản ngân hàng: chỉ thấy dạng che theo policy.
- AP Clerk thử sửa tài khoản ngân hàng: bị từ chối; workflow thay đổi là con đường hợp lệ.
- Người tạo yêu cầu thử tự duyệt: bị từ chối theo SoD.
- Người dùng hết hạn quyền tạm thử truy cập: bị từ chối.
- Tài khoản nghỉ việc dùng token cũ: token bị thu hồi theo cơ chế đã duyệt.
- Người dùng export báo cáo: chỉ nhận trường và bản ghi trong phạm vi.
- Vendor truy cập sau ngày kết thúc: bị từ chối.
- ERP admin mở dữ liệu lương không có quyền nghiệp vụ: bị từ chối và ghi nhận theo chính sách.

Kiểm thử cần dùng tài khoản, dữ liệu và môi trường được phê duyệt. Không dùng dữ liệu cá nhân thật hoặc tài khoản production của người dùng nếu không cần thiết.

## 17. Rà soát thiết kế và vận hành quyền

Một quy trình quản trị quyền có thể tổ chức như sau:

~~~mermaid
flowchart TD
    A["Yêu cầu truy cập từ quản lý/chủ quy trình"] --> B["Xác định mục đích, dữ liệu và phạm vi"]
    B --> C["Chọn role và thuộc tính cần thiết"]
    C --> D["Kiểm tra least privilege và SoD"]
    D --> E{"Có xung đột hoặc dữ liệu hạn chế?"}
    E -- "Có" --> F["Bổ sung phê duyệt/kiểm soát bù trừ"]
    E -- "Không" --> G["Chủ dữ liệu hoặc người có thẩm quyền duyệt"]
    F --> G
    G --> H["Cấp quyền có thời hạn và audit"]
    H --> I["Kiểm tra quyền thực tế"]
    I --> J["Giám sát và rà soát định kỳ"]
    J --> K{"Còn nhu cầu hợp lệ?"}
    K -- "Có" --> J
    K -- "Không" --> L["Thu hồi quyền và xác nhận"]
~~~

### 17.1. Chu kỳ rà soát tham khảo

Tần suất phải theo rủi ro và chính sách doanh nghiệp. Ví dụ:

- Quyền hạn chế, admin, tài khoản thanh toán: rà soát thường xuyên hơn.
- Quyền nghiệp vụ thông thường: rà soát theo chu kỳ quản trị đã phê duyệt.
- Quyền vendor/consultant: rà soát theo mốc dự án và thu hồi khi kết thúc.
- Quyền tạm thời: tự hết hạn và kiểm tra ngay sau thời điểm kết thúc.
- Sau thay đổi tổ chức hoặc sự cố: rà soát đột xuất phạm vi bị ảnh hưởng.

Không dùng một chu kỳ chung cho tất cả quyền. Tần suất cần xét mức nhạy cảm, khả năng gây tác động, tốc độ thay đổi nhân sự và yêu cầu kiểm soát.

## 18. Bài tập thực hành: thiết kế phạm vi truy cập dữ liệu ERP

### Đề bài

Công ty Minh Phú triển khai ERP cho hai pháp nhân E1 và E2, ba chi nhánh HN, HCM, ĐN. Hệ thống có các dữ liệu:

- Khách hàng: tên, email, điện thoại, địa chỉ giao hàng, mã số thuế, hạn mức tín dụng, lịch sử đơn bán.
- Nhà cung cấp: tên, email người liên hệ, mã số thuế, tài khoản ngân hàng, điều khoản thanh toán.
- Kho: mã hàng, số lượng tồn, vị trí, giá vốn.
- Nhân sự: họ tên, email công ty, phòng ban, lương và tài khoản nhận lương.

Các vai trò:

- **Sales HN:** phụ trách khách hàng và đơn bán vùng HN thuộc E1.
- **AR E1:** xử lý hóa đơn và công nợ khách hàng E1.
- **Warehouse WH-01:** xử lý nhận/xuất tại kho WH-01.
- **AP Clerk:** nhập và đối chiếu hóa đơn nhà cung cấp.
- **Treasury:** thực hiện thanh toán theo lệnh đã duyệt.
- **Data Steward:** quản lý dữ liệu chủ khách hàng/nhà cung cấp theo workflow.
- **ERP Administrator:** vận hành cấu hình kỹ thuật.

Chính sách giả định:

1. Sales chỉ xem dữ liệu khách hàng được phân công trong E1/HN; không xem tài khoản ngân hàng nhà cung cấp, lương hoặc toàn bộ công nợ.
2. AR E1 xem hóa đơn, số dư và hạn mức tín dụng của khách hàng E1; không sửa tài khoản ngân hàng nhà cung cấp.
3. Warehouse WH-01 xem dữ liệu cần cho nhận/xuất tại WH-01; không xem giá vốn nếu nhiệm vụ không yêu cầu.
4. AP xem hồ sơ nhà cung cấp và hóa đơn cần đối chiếu; số tài khoản ngân hàng hiển thị dạng che.
5. Treasury được xem đầy đủ thông tin ngân hàng cần thiết cho lệnh thanh toán đã duyệt; không tự tạo và duyệt thay đổi tài khoản.
6. Data Steward có thể tạo yêu cầu sửa dữ liệu chủ; thay đổi trường nhạy cảm cần người duyệt độc lập.
7. ERP Administrator không mặc nhiên có quyền nghiệp vụ xem dữ liệu lương hoặc tài khoản ngân hàng.
8. UAT dùng dữ liệu đã masking; quyền đối tác chỉ có hiệu lực trong thời gian được duyệt.

**Yêu cầu:**

1. Phân loại ít nhất bốn nhóm dữ liệu theo mức nhạy cảm và nêu biện pháp bảo vệ.
2. Lập ma trận quyền cho bảy vai trò, tối thiểu ở mức xem/sửa/duyệt/xuất.
3. Xác định ít nhất ba xung đột SoD và kiểm soát bù trừ nếu không thể tách hoàn toàn.
4. Nêu sáu test case gồm truy cập đúng phạm vi, ngoài phạm vi, masking, API, quyền hết hạn và export.
5. Nêu cách chuẩn bị dữ liệu UAT và bằng chứng để chủ dữ liệu ký xác nhận.

### Tự đối chiếu

Một phương án tham khảo:

| Nhóm dữ liệu | Mức tham khảo | Kiểm soát |
|---|---|---|
| Tên/mã hàng và tồn theo kho | Nội bộ; một số vị trí/giá trị có thể mật | Quyền theo kho và nhiệm vụ; hạn chế giá vốn |
| Thông tin liên hệ khách hàng | Mật hoặc hạn chế theo loại trường | Role và phạm vi khách hàng; chỉ dùng cho mục đích bán hàng/giao hàng |
| Hạn mức tín dụng/công nợ | Mật | Chỉ AR và vai trò được phê duyệt; audit thay đổi |
| Tài khoản ngân hàng nhà cung cấp | Hạn chế | Masking, maker-checker, quyền treasury theo lệnh thanh toán |
| Lương/tài khoản nhận lương | Hạn chế | Phạm vi HR/payroll, MFA và audit; không dùng trong UAT với dữ liệu thật |
| API secret | Hạn chế | Secret manager, scope tối thiểu, rotation và không log plaintext |

Ma trận quyền rút gọn:

| Vai trò | Xem | Sửa | Duyệt | Xuất |
|---|---|---|---|---|
| Sales HN | Khách hàng/đơn bán được giao trong E1/HN; trường liên hệ cần thiết | Đơn bán trong phạm vi; không sửa trường nhạy cảm | Theo hạn mức được duyệt, không tự duyệt đơn do mình tạo nếu SoD cấm | Chỉ trường bán hàng cần thiết, giới hạn bản ghi |
| AR E1 | Hóa đơn, công nợ, hạn mức khách hàng E1 | Ghi nhận nghiệp vụ AR theo quyền | Duyệt ngoại lệ trong thẩm quyền | Báo cáo công nợ E1, có kiểm soát |
| Warehouse WH-01 | Mã hàng, số lượng và vị trí WH-01 | Xác nhận nhận/xuất theo chứng từ | Không tự duyệt điều chỉnh nếu SoD cấm | Chứng từ kho trong phạm vi, không có giá vốn nếu không cần |
| AP Clerk | Hồ sơ/hóa đơn nhà cung cấp; tài khoản ngân hàng bị che | Nhập hóa đơn, tạo yêu cầu thay đổi | Không duyệt thay đổi ngân hàng hoặc tự giải ngân | Hồ sơ phục vụ đối chiếu, giới hạn trường |
| Treasury | Thông tin ngân hàng đầy đủ khi xử lý lệnh đã duyệt | Thực hiện thanh toán theo quyền | Không tự duyệt thay đổi master bank | Chỉ dữ liệu phục vụ lệnh thanh toán |
| Data Steward | Trường dữ liệu chủ thuộc phạm vi | Tạo/sửa theo workflow | Không tự duyệt thay đổi nhạy cảm do mình tạo | Không xuất hàng loạt nếu không có mục đích |
| ERP Administrator | Metadata/cấu hình kỹ thuật cần thiết | Cấu hình theo change | Không mặc nhiên duyệt nghiệp vụ | Không có quyền xuất dữ liệu nghiệp vụ mặc định |

Xung đột SoD và kiểm soát:

- AP tạo yêu cầu đổi tài khoản ngân hàng và tự duyệt: tách người tạo/duyệt; nếu nhân sự hạn chế, cần xác minh độc lập và báo cáo review sau thay đổi.
- Treasury vừa sửa tài khoản ngân hàng vừa phát hành thanh toán: tách quyền master data khỏi quyền thanh toán.
- Sales tạo đơn và tự duyệt chiết khấu ngoại lệ: giới hạn theo ngưỡng, duyệt độc lập.
- Data Steward sửa trường nhạy cảm và tự phê duyệt: maker-checker.
- ERP Administrator tự cấp quyền xem lương: yêu cầu phê duyệt riêng, audit và rà soát độc lập.

Test case gợi ý:

| Test ID | Hành động | Kết quả mong đợi |
|---|---|---|
| T-01 | Sales HN xem khách hàng được giao tại E1/HN | Được phép với trường đúng phạm vi |
| T-02 | Sales HN truy cập khách hàng E2/HCM qua UI và API | Bị từ chối; không lộ dữ liệu qua thông báo lỗi |
| T-03 | AP xem tài khoản ngân hàng nhà cung cấp | Chỉ thấy dạng che; không sửa trực tiếp |
| T-04 | AP thử duyệt yêu cầu đổi tài khoản do mình tạo | Bị từ chối theo SoD |
| T-05 | Warehouse WH-01 xem phiếu WH-02 | Bị từ chối |
| T-06 | Người dùng có quyền tạm sau thời hạn thử truy cập | Bị từ chối |
| T-07 | Sales export danh sách khách hàng | Chỉ export bản ghi/trường được phép; có audit nếu policy yêu cầu |
| T-08 | ERP Administrator xem dữ liệu lương không có quyền nghiệp vụ | Bị từ chối |

Dữ liệu UAT nên dùng mã giả, tên/email/địa chỉ/tài khoản giả lập, số lượng và giá trị đại diện, liên kết đơn–phiếu–hóa đơn nhất quán. Cần chạy kiểm tra masking và rà soát file/log sau import. Bằng chứng gồm data inventory, ma trận quyền được duyệt, danh sách tài khoản test, kết quả allow/deny, file export đã kiểm tra, API response, audit log, kết quả masking và chữ ký chủ dữ liệu/chủ quy trình.

## 19. Checklist nghiệm thu quản trị dữ liệu nhạy cảm

1. **Inventory:** đã lập danh mục dữ liệu, trường, nguồn, nơi lưu và luồng chia sẻ chưa?
2. **Classification:** mức phân loại có định nghĩa, ví dụ và owner không?
3. **Purpose:** mục đích sử dụng và trường cần thiết đã được xác định chưa?
4. **Ownership:** data owner, steward và custodian có trách nhiệm rõ không?
5. **Access scope:** vai trò, pháp nhân, chi nhánh, kho, bản ghi, trường, thao tác và môi trường có được kiểm soát không?
6. **Least privilege:** quyền mặc định có bị từ chối; quyền xem/sửa/duyệt/xuất có tách không?
7. **SoD:** các tổ hợp quyền xung đột đã được phát hiện và xử lý/kiểm soát bù trừ chưa?
8. **Lifecycle:** cấp, đổi, tạm thời, khẩn cấp và thu hồi quyền có workflow và bằng chứng không?
9. **Masking:** dữ liệu UAT/training đã được che/giả lập; có kiểm tra bản sao, log và file lỗi không?
10. **Encryption/secrets:** dữ liệu truyền/lưu, khóa, secret và rotation có được quản lý không?
11. **API/integration:** service account có quyền tối thiểu; payload có loại trường không cần thiết không?
12. **Export/share:** ai được xuất, dữ liệu nào, lưu ở đâu, thời hạn và audit ra sao?
13. **Audit/monitoring:** truy cập nhạy cảm, thay đổi quyền và hành động trọng yếu có thể truy vết không?
14. **Retention/deletion:** thời hạn, archive, backup, legal hold và xóa bản sao đã được xác định chưa?
15. **Incident:** có quy trình khoanh vùng, bảo toàn bằng chứng, đánh giá phạm vi và khắc phục không?
16. **Testing:** có test allow/deny, cross-entity, field masking, API, export, expired access và SoD không?
17. **Vendor access:** quyền đối tác có danh tính riêng, giới hạn thời gian và quy trình thu hồi không?
18. **Approval:** chủ dữ liệu, chủ quy trình, bảo mật/IT và cấp có thẩm quyền đã ký phần trách nhiệm chưa?

## Ghi nhớ

Quản lý dữ liệu nhạy cảm không dừng ở việc gắn nhãn hoặc tạo role. Cần xác định **dữ liệu nào nhạy cảm, ai sở hữu, ai cần dùng, dùng trường nào, trên đối tượng/pháp nhân nào, qua kênh nào và trong thời gian nào**. Kết hợp RBAC với phạm vi theo thuộc tính, quyền tối thiểu, SoD, masking, mã hóa, kiểm soát export/API, audit và vòng đời thu hồi quyền. Kiểm thử cả truy cập được phép lẫn bị từ chối, kể cả qua API và bản sao dữ liệu. Chỉ nghiệm thu khi quyền thực tế khớp mục đích nghiệp vụ, dữ liệu được bảo vệ trong toàn bộ vòng đời và mọi truy cập/thay đổi nhạy cảm có thể giải thích, truy vết và xử lý.
