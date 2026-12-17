# Quy tắc tạo, thay đổi, khóa và hợp nhất dữ liệu chủ

> **Chương:** Quản trị dữ liệu  
> **Học phần:** ERP_IMPLEMENTATION — Lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vai trò của dữ liệu chủ (master data) và phân biệt dữ liệu chủ với dữ liệu tham chiếu, dữ liệu giao dịch.
2. Thiết kế vòng đời dữ liệu chủ gồm yêu cầu tạo, xác minh, phê duyệt, kích hoạt, thay đổi, khóa, mở khóa, ngừng hiệu lực và hợp nhất.
3. Phân công data owner, data steward, requester, approver, custodian và các bên kiểm soát theo từng đối tượng dữ liệu.
4. Thiết lập quy tắc định danh, kiểm tra trùng, chất lượng, trường bắt buộc, phạm vi pháp nhân và ngày hiệu lực.
5. Kiểm soát thay đổi nhạy cảm, khóa dữ liệu và hợp nhất bản ghi trùng mà vẫn bảo toàn lịch sử giao dịch, liên kết và audit trail.
6. Tổ chức kiểm thử, tích hợp, chuyển đổi dữ liệu và giám sát chất lượng sau go-live.

## 2. Dữ liệu chủ là gì và vì sao cần quản trị vòng đời?

**Dữ liệu chủ (master data)** mô tả những đối tượng nghiệp vụ được sử dụng lặp lại trong nhiều giao dịch và phân hệ. Ví dụ:

- **Supplier/vendor:** nhà cung cấp, địa chỉ, thông tin thuế, tài khoản thanh toán, điều khoản và trạng thái.
- **Customer:** khách hàng, địa chỉ giao/nhận hóa đơn, điều kiện tín dụng, phân loại và trạng thái.
- **Item/product/material:** mặt hàng, mô tả, đơn vị tính, nhóm hàng, lô/serial, trạng thái mua/bán.
- **Organization:** tập đoàn, pháp nhân, business unit, cost center, site và kho.
- **Employee/person:** nhân viên, đơn vị, vị trí và quan hệ quản lý, theo phạm vi dữ liệu được phép xử lý.
- **Asset:** tài sản, loại tài sản, vị trí và đơn vị chịu trách nhiệm.

Master data thường được tham chiếu bởi nhiều giao dịch. Một supplier record có thể xuất hiện trong hàng nghìn PO và invoice; một item có thể liên kết tồn kho, mua hàng, bán hàng, định giá và kế hoạch sản xuất. Nếu tạo trùng, thay đổi sai hoặc khóa nhầm, tác động có thể lan rộng qua nhiều quy trình.

Quản trị vòng đời xác định **ai được yêu cầu, ai kiểm tra, ai phê duyệt, hệ thống nào là nguồn chuẩn, trạng thái nào được phép sử dụng và bằng chứng nào phải lưu**. Mục tiêu là dữ liệu đúng, duy nhất trong phạm vi phù hợp, có trách nhiệm rõ ràng và có thể truy vết.

### 2.1. Phân biệt các lớp dữ liệu

| Lớp dữ liệu | Mô tả | Ví dụ |
|---|---|---|
| **Master data** | Đối tượng nghiệp vụ được tái sử dụng | Supplier SUP-001, Customer CUS-015, Item ITM-210 |
| **Reference data** | Danh mục/mã chuẩn dùng để phân loại hoặc quy định giá trị | Currency, UoM, country code, payment terms, tax category |
| **Transactional data** | Sự kiện hoặc chứng từ phát sinh | PR, PO, GR, invoice, sales order, payment |
| **Configuration/policy** | Quy tắc điều khiển cách hệ thống xử lý | Approval threshold, tolerance, credit rule |
| **Analytical/derived data** | Dữ liệu tính toán từ nguồn khác | KPI mua hàng, customer segment score, forecast |

Ví dụ, mã đơn vị tính EA là reference data; mặt hàng vòng bi là master data; PO mua 100 vòng bi là transaction data; quy tắc cho phép nhận dư 2% là configuration. Không đưa mọi thứ vào cùng một quy trình phê duyệt dữ liệu chủ.

### 2.2. Nguyên tắc quản trị

1. Mỗi đối tượng có định danh ổn định và owner.
2. Mỗi trường dữ liệu có nguồn chuẩn và quy tắc chất lượng.
3. Tạo mới phải kiểm tra trùng trước khi cấp ID hoặc kích hoạt.
4. Thay đổi phải có lý do, phạm vi, hiệu lực và phê duyệt phù hợp mức rủi ro.
5. Khóa/ngừng hiệu lực phải ngăn giao dịch mới theo chính sách nhưng giữ lịch sử.
6. Hợp nhất phải bảo toàn liên kết chứng từ, lịch sử, audit và khả năng truy ngược.
7. Không dùng xóa vật lý để che giấu lỗi hoặc loại bỏ dấu vết giao dịch.
8. Đồng bộ giữa các hệ thống phải có source of truth, mapping, trạng thái và đối soát.

## 3. Phân loại dữ liệu chủ và phạm vi sở hữu

### 3.1. Các nhóm dữ liệu thường gặp trong ERP

| Đối tượng | Thuộc tính toàn cục thường có | Thuộc tính theo đơn vị/pháp nhân |
|---|---|---|
| Supplier/party | Global party ID, tên pháp lý chuẩn, phân loại, quan hệ tập đoàn | Mã supplier local, site, mã thuế, tài khoản ngân hàng, điều khoản thanh toán |
| Customer/party | Global party ID, tên, quan hệ tập đoàn, phân khúc | Mã customer local, địa chỉ hóa đơn/giao hàng, hạn mức tín dụng, tax setup |
| Item/product | Global item ID, mô tả chuẩn, product family, thuộc tính cốt lõi | Local item code, trạng thái mua/bán, tax category, kho, giá và nguồn cung |
| Organization | Global organization ID, loại đơn vị, quan hệ cha-con | Mã đăng ký pháp nhân, địa chỉ, ledger, calendar, local reporting |
| Warehouse/location | Global location ID, loại địa điểm | Mã kho địa phương, địa chỉ, subinventory/bin, lịch vận hành |
| Employee/person | Person ID, quan hệ tổ chức cần thiết | Mã nhân viên local, vị trí, manager, trạng thái làm việc |
| Asset | Asset ID, mô tả, nhóm tài sản | Pháp nhân sở hữu, cost center, vị trí, sổ khấu hao |

“Dùng chung” không có nghĩa mọi trường phải giống nhau. Một đối tác có thể được nhận diện bằng global party ID nhưng cần nhiều local supplier records do các pháp nhân khác nhau ký hợp đồng, kê khai thuế hoặc thanh toán theo tài khoản riêng.

### 3.2. Xác định phạm vi bản ghi

Trước khi tạo hoặc thay đổi, phải xác định record thuộc:

- Toàn tập đoàn (global).
- Một hoặc nhiều pháp nhân (legal entity).
- Business unit hoặc đơn vị vận hành.
- Một site, kho hoặc địa điểm.
- Một nhóm nghiệp vụ, kênh bán hoặc loại giao dịch.

Không tạo một supplier local rồi cho tất cả pháp nhân dùng nếu hợp đồng, mã số thuế, điều khoản thanh toán hoặc quyền truy cập cần tách riêng. Ngược lại, không tạo nhiều global party chỉ vì các pháp nhân sử dụng mã local khác nhau cho cùng một đối tác.

### 3.3. Data owner và data steward

| Vai trò | Trách nhiệm |
|---|---|
| **Data owner** | Chịu trách nhiệm định nghĩa, chính sách, chất lượng và quyền quyết định của một nhóm dữ liệu |
| **Data steward** | Kiểm tra yêu cầu, chuẩn hóa, phát hiện trùng, xử lý ngoại lệ và duy trì dữ liệu hằng ngày |
| **Requester** | Gửi yêu cầu tạo/sửa/khóa, cung cấp căn cứ và thông tin đầu vào |
| **Approver** | Phê duyệt theo thẩm quyền, độc lập với requester khi cần |
| **Data custodian/IT** | Quản trị nền tảng, quyền, luồng đồng bộ, backup, audit và công cụ |
| **Control/Compliance/Legal/Finance** | Xác nhận các trường nhạy cảm, pháp lý, tài chính hoặc kiểm soát |
| **Consumer system owner** | Xác nhận tác động và trạng thái nhận dữ liệu ở hệ thống sử dụng |

IT không tự quyết định nội dung nghiệp vụ thay data owner. Nhà cung cấp ERP có thể tư vấn khả năng sản phẩm nhưng không thay tổ chức phê duyệt tính đúng của dữ liệu.

## 4. Vòng đời dữ liệu chủ và trạng thái

### 4.1. Mô hình trạng thái tham khảo

Một record không nên chỉ có hai trạng thái “có” và “không”. Cần phân biệt trạng thái xử lý yêu cầu, trạng thái sử dụng và trạng thái hiệu lực.

| Trạng thái | Ý nghĩa | Có được dùng trong giao dịch mới? |
|---|---|---|
| **Draft** | Đang nhập, chưa gửi kiểm tra | Không |
| **Submitted** | Requester đã gửi yêu cầu | Không |
| **Pending validation** | Steward đang kiểm tra dữ liệu, trùng và căn cứ | Không |
| **Pending approval** | Đã kiểm tra, chờ người có thẩm quyền duyệt | Không |
| **Approved** | Đã được phê duyệt nhưng chưa kích hoạt hoặc chưa tới ngày hiệu lực | Theo cấu hình và ngày hiệu lực |
| **Active** | Đủ điều kiện sử dụng trong phạm vi/ngày hiệu lực | Có, trong phạm vi cho phép |
| **Blocked** | Tạm ngăn một hoặc nhiều loại giao dịch | Không với giao dịch bị chặn |
| **On hold** | Đang chờ xác minh/điều tra; có thể chặn theo chính sách | Theo phạm vi hold |
| **Inactive/Expired** | Hết hiệu lực hoặc không còn dùng cho giao dịch mới | Không |
| **Merged** | Đã hợp nhất vào record sống sót | Không dùng record cũ để tạo giao dịch |
| **Rejected** | Yêu cầu bị từ chối | Không |

Trạng thái thực tế của ERP có thể khác. Dự án phải định nghĩa mapping giữa trạng thái nghiệp vụ và trạng thái hệ thống, đặc biệt khi có nhiều cờ riêng như active, purchasing enabled, payment hold hoặc sales hold.

### 4.2. Vòng đời tổng quát

~~~mermaid
flowchart TD
    A[Phát sinh nhu cầu dữ liệu] --> B[Requester gửi yêu cầu]
    B --> C[Data steward kiểm tra trường và phạm vi]
    C --> D[Kiểm tra trùng và chất lượng]
    D --> E{Đạt điều kiện?}
    E -->|Không| F[Trả bổ sung hoặc từ chối]
    F --> B
    E -->|Có| G[Owner/approver xác nhận]
    G --> H{Được duyệt?}
    H -->|Không| I[Rejected và lưu lý do]
    H -->|Có| J[Approved / chờ hiệu lực]
    J --> K[Active và đồng bộ consumer]
    K --> L[Thay đổi hoặc rà soát định kỳ]
    L --> M{Cần khóa, ngừng hay hợp nhất?}
    M -->|Khóa| N[Blocked / điều tra / mở khóa có duyệt]
    M -->|Ngừng| O[Inactive / expired]
    M -->|Hợp nhất| P[Merge, giữ ID và lịch sử]
    N --> L
~~~

### 4.3. Tách trạng thái record và trạng thái từng chức năng

Một supplier có thể còn tồn tại nhưng bị chặn mua hàng, trong khi vẫn cần thanh toán hóa đơn đã ghi nhận. Một customer có thể bị hold đơn bán mới nhưng vẫn cần thu hồi công nợ. Vì vậy cần phân biệt:

- **Record status:** bản ghi tồn tại, active hay inactive.
- **Business usage status:** được dùng cho mua, bán, nhận hàng, thanh toán hoặc giao dịch nào.
- **Compliance/risk status:** đang xác minh, bị cấm giao dịch, chờ hồ sơ hoặc có cảnh báo.
- **Effective status:** trạng thái tại một ngày/thời điểm cụ thể.

Không dùng một cờ Blocked chung để ngăn mọi hoạt động nếu doanh nghiệp vẫn cần xử lý nghĩa vụ còn mở. Phải xác định giao dịch mới nào bị chặn và nghiệp vụ hậu kiểm nào vẫn được phép.

## 5. Quy tắc tạo dữ liệu chủ

### 5.1. Điều kiện trước khi tạo

Requester cần chứng minh nhu cầu bằng một căn cứ nghiệp vụ:

- Có giao dịch hoặc hoạt động được phê duyệt cần đối tượng mới.
- Đối tượng chưa tồn tại trong phạm vi phù hợp sau khi kiểm tra trùng.
- Xác định đúng loại record, pháp nhân, site và owner.
- Có thông tin tối thiểu theo loại dữ liệu.
- Có tài liệu hỗ trợ theo chính sách, ví dụ hợp đồng, hồ sơ đăng ký, thông tin kỹ thuật hoặc yêu cầu nội bộ.

Không tạo record chỉ để “giữ chỗ” khi chưa có thông tin hoặc chưa có owner. Nếu cần chuẩn bị trước cho một đợt triển khai, dùng trạng thái Draft/Pending và không cho phép phát sinh giao dịch cho tới khi phê duyệt.

### 5.2. Trường dữ liệu tối thiểu theo đối tượng

| Đối tượng | Trường cốt lõi thường cần | Trường cần kiểm soát riêng |
|---|---|---|
| **Supplier** | Tên, loại đối tác, quốc gia, địa chỉ, global/local ID, trạng thái | Mã đăng ký/mã thuế, tài khoản ngân hàng, điều khoản, site mua, hồ sơ tuân thủ |
| **Customer** | Tên, loại khách hàng, địa chỉ, quốc gia, sales area/pháp nhân | Mã thuế, địa chỉ hóa đơn, credit profile, hạn mức, payment terms |
| **Item** | Mô tả, nhóm hàng, base UoM, loại item, trạng thái | UoM conversion, lot/serial, shelf life, costing, tax/category, mua/bán |
| **Warehouse** | Mã, tên, loại, địa chỉ, pháp nhân/organization | Location hierarchy, owner, inventory status, lịch nhận/xuất |
| **Cost center** | Mã, tên, pháp nhân, parent, owner | Ngày hiệu lực, người quản lý, account assignment |
| **Employee/person** | ID nhân sự, trạng thái, đơn vị và thông tin cần cho quy trình | Quyền, manager, dữ liệu cá nhân và ngày hiệu lực |

Đây là danh sách tham khảo. Trường bắt buộc phải được xác định theo ERP, loại đối tượng, pháp nhân, yêu cầu nghiệp vụ và quy định hiện hành. Không thu thập dữ liệu cá nhân hoặc dữ liệu nhạy cảm vượt quá mục đích đã xác định.

### 5.3. Quy tắc định danh và mã

- Ưu tiên ID nội bộ ổn định, không mang ý nghĩa có thể thay đổi.
- Mã hiển thị có thể theo quy tắc nghiệp vụ, nhưng không dùng tên làm khóa.
- Không tái sử dụng mã/ID đã ngừng hoặc đã hợp nhất nếu điều đó làm nhập nhằng lịch sử.
- Có bảng cross-reference giữa global ID, local ID và ID của hệ thống nguồn.
- Kiểm tra uniqueness theo phạm vi đúng: một mã có thể duy nhất trong pháp nhân nhưng không duy nhất toàn tập đoàn.
- Không dùng số giấy tờ, mã thuế hoặc thông tin định danh cá nhân làm ID kỹ thuật duy nhất nếu không có cơ sở và kiểm soát phù hợp.

### 5.4. Phát hiện trùng trước khi tạo

Quy trình kiểm tra trùng nên kết hợp nhiều thuộc tính:

| Đối tượng | Thuộc tính so khớp gợi ý | Cảnh báo |
|---|---|---|
| Supplier/company | Mã đăng ký pháp lý, mã thuế theo phạm vi, tên chuẩn hóa, địa chỉ, tài khoản đã xác minh | Cùng tập đoàn nhưng khác pháp nhân hợp đồng có thể cần local record riêng |
| Customer/company | Mã thuế, mã đăng ký, tên, địa chỉ và global party ID | Chi nhánh/địa điểm giao dịch không nhất thiết là pháp nhân khác |
| Item | Manufacturer part number, barcode, thuộc tính kỹ thuật, UoM, kích thước | Cùng tên nhưng khác quy cách có thể là item khác |
| Employee | HR/person ID và phạm vi tổ chức | Không dùng tên/ngày sinh làm bằng chứng duy nhất |
| Warehouse | Mã tổ chức, địa điểm, loại kho và quan hệ sở hữu | Kho vật lý chung có thể phục vụ nhiều đơn vị |

Có thể dùng exact match cho mã định danh đáng tin cậy và fuzzy matching cho tên/địa chỉ. Kết quả fuzzy chỉ là tín hiệu để steward xem xét, không tự động hợp nhất nếu chưa có xác minh.

### 5.5. Quy trình phê duyệt tạo mới

1. Requester nhập form đúng loại dữ liệu và phạm vi.
2. Hệ thống kiểm tra trường bắt buộc, kiểu, định dạng và miền giá trị.
3. Steward kiểm tra trùng, chất lượng, tài liệu và source of truth.
4. Data owner hoặc approver chuyên môn xác nhận các trường nghiệp vụ.
5. Finance/Tax/Legal/Security tham gia nếu có thuộc tính thuộc trách nhiệm của họ.
6. Hệ thống cấp ID, tạo record ở trạng thái Approved/Active theo ngày hiệu lực.
7. Đồng bộ tới hệ thống tiêu thụ và ghi nhận kết quả.
8. Requester nhận thông báo ID, trạng thái và phạm vi sử dụng.

Không để một người vừa yêu cầu, tự xác minh, tự phê duyệt và tự kích hoạt supplier bank details hoặc quyền tài chính nhạy cảm nếu chính sách yêu cầu kiểm soát độc lập.

## 6. Quy tắc thay đổi dữ liệu chủ

### 6.1. Phân loại thay đổi theo mức rủi ro

Không phải thay đổi nào cũng cần cùng một cấp phê duyệt. Phải phân loại theo trường dữ liệu và tác động.

| Mức | Ví dụ | Kiểm soát tham khảo |
|---|---|---|
| **Low** | Sửa mô tả hiển thị, cách viết tên không làm đổi danh tính | Steward kiểm tra và lưu audit |
| **Medium** | Đổi địa chỉ giao hàng, nhóm hàng, contact hoặc thuộc tính vận hành | Owner xác nhận, kiểm tra tác động giao dịch |
| **High** | Đổi mã thuế, payment terms, credit limit, UoM conversion, account assignment | Owner chuyên môn/Finance/Tax phê duyệt, test và ngày hiệu lực |
| **Critical** | Đổi tài khoản ngân hàng supplier, global identity, pháp nhân sở hữu, role/authority hoặc dữ liệu ảnh hưởng thanh toán | Xác minh độc lập qua kênh tin cậy, phê duyệt nhiều cấp, audit và kiểm soát sau thay đổi |

Mức rủi ro cụ thể do tổ chức quy định. Một trường địa chỉ có thể là Low nếu chỉ là mô tả liên hệ, nhưng High nếu đó là địa chỉ hóa đơn pháp lý hoặc nơi xác định thuế.

### 6.2. Quy trình thay đổi chuẩn

1. Requester chọn record và trường cần sửa; không gửi yêu cầu tạo record mới nếu đối tượng đã tồn tại.
2. Ghi giá trị hiện tại, giá trị đề xuất, lý do, tài liệu và ngày hiệu lực.
3. Hệ thống kiểm tra quyền, trạng thái record, kiểu dữ liệu và xung đột.
4. Steward đánh giá completeness, duplication, scope và ảnh hưởng tới giao dịch mở.
5. Owner/approver theo field ownership xác nhận.
6. Trường nhạy cảm được xác minh độc lập theo chính sách.
7. Thay đổi được áp dụng theo effective date, lưu before/after và decision ID.
8. Consumer systems nhận thay đổi; kết quả đồng bộ được đối soát.
9. Owner xem xét các giao dịch bị ảnh hưởng và đóng yêu cầu.

### 6.3. Quản lý thay đổi theo trường

Không nên chỉ gán một owner cho toàn bộ record. Một supplier record có thể có nhiều nhóm trường thuộc nhiều owner:

| Trường/nhóm | Owner xác nhận | Kiểm soát bổ sung |
|---|---|---|
| Tên pháp lý, mã đăng ký | Legal/Compliance hoặc Data Owner được chỉ định | Tài liệu đăng ký và kiểm tra trùng |
| Mã thuế/tax classification | Tax/Finance | Xác minh theo pháp nhân và ngày hiệu lực |
| Tài khoản ngân hàng | Treasury/AP control | Xác minh độc lập với đầu mối đã biết, phê duyệt tách biệt |
| Payment terms | Procurement/AP/Finance theo policy | Kiểm tra hợp đồng và tác động đến hạn thanh toán |
| Supplier status/block | Procurement/Risk/Compliance | Lý do, phạm vi và giao dịch đang mở |
| Địa chỉ/site | Local business owner | Kiểm tra phạm vi mua/giao hàng/hóa đơn |
| Item description/category | Product/Inventory owner | Kiểm tra ảnh hưởng mua, bán, kho và báo cáo |
| UoM conversion | Product/Inventory/Finance theo costing | Kiểm tra quy đổi, tồn và giá trị |

### 6.4. Effective dating và lịch sử

Mỗi thay đổi có thể cần:

- Effective from/to: ngày hiệu lực nghiệp vụ.
- Recorded at: thời điểm hệ thống ghi nhận.
- Changed by/approved by: người thực hiện và phê duyệt.
- Previous/new value: giá trị trước/sau.
- Change ID/decision ID: căn cứ thay đổi.
- Impacted transactions: các giao dịch đang mở hoặc bị ảnh hưởng.

Phân biệt **ngày hiệu lực nghiệp vụ** với **ngày nhập dữ liệu**. Ví dụ, hợp đồng mới có hiệu lực từ ngày 01/04 nhưng được nhập ngày 28/03; hệ thống phải lưu cả hai mốc. Không sửa lịch sử một cách âm thầm để làm cho giao dịch cũ trông như đã dùng chính sách mới.

### 6.5. Thay đổi có tác động tới giao dịch đang mở

Trước khi áp dụng, cần xác định:

- PO đã phát hành có giữ payment terms cũ không?
- Invoice đang chờ duyệt dùng thông tin supplier tại thời điểm tạo hay tại thời điểm post?
- Customer đổi credit limit thì đơn đang hold được đánh giá lại thế nào?
- Item đổi UoM conversion có ảnh hưởng tồn và chứng từ đang mở không?
- Đổi warehouse ownership có cần điều chuyển tồn hoặc cập nhật quyền không?
- Đổi tax code có áp dụng cho chứng từ đã phát hành hay chỉ giao dịch mới?

Đây là quyết định nghiệp vụ/kế toán cần được owner xác nhận. Không mặc định mọi giao dịch tự động lấy giá trị master data mới nhất.

## 7. Quy tắc khóa, hold và ngừng hiệu lực

### 7.1. Phân biệt các hành động

| Hành động | Mục đích | Ví dụ |
|---|---|---|
| **Block** | Tạm thời ngăn một loại giao dịch | Chặn mua hàng từ supplier đang điều tra |
| **Hold** | Tạm giữ để xác minh hoặc xử lý ngoại lệ | Giữ thanh toán khi thay đổi bank details chưa xác minh |
| **Deactivate/Inactive** | Ngăn sử dụng cho giao dịch mới trong tương lai | Ngừng item không còn kinh doanh |
| **Expire/end-date** | Kết thúc hiệu lực từ ngày xác định | Cost center đóng từ đầu kỳ mới |
| **Delete** | Xóa record khỏi hệ thống | Chỉ trong trường hợp được phép, thường là record chưa từng được dùng và đáp ứng chính sách |

Khóa không đồng nghĩa xóa. Nếu record đã được tham chiếu bởi giao dịch, thông thường phải giữ record và lịch sử để báo cáo, kiểm toán và xử lý nghĩa vụ còn mở.

### 7.2. Khi nào cần khóa?

- Có nghi ngờ gian lận, giả mạo hoặc rủi ro tuân thủ.
- Supplier/customer không còn được phép giao dịch theo quyết định có thẩm quyền.
- Tài khoản ngân hàng hoặc thông tin thuế cần xác minh lại.
- Item bị thu hồi, lỗi chất lượng hoặc không còn được phép mua/bán.
- Warehouse/site đóng cửa hoặc không còn đủ điều kiện vận hành.
- Dữ liệu sai có thể làm phát sinh giao dịch mới không hợp lệ.
- Nhân sự rời tổ chức hoặc thay đổi vai trò cần thu hồi quyền/liên kết.

### 7.3. Quyết định phạm vi khóa

Trước khi block, phải trả lời:

1. Khóa toàn record hay chỉ một chức năng (purchasing, sales, payment, receiving)?
2. Áp dụng toàn tập đoàn hay một pháp nhân/site?
3. Áp dụng ngay hay từ ngày hiệu lực?
4. Giao dịch mới nào bị chặn?
5. Giao dịch đang mở, hóa đơn chưa thanh toán, công nợ và hàng đang vận chuyển được xử lý ra sao?
6. Ai có quyền mở khóa và điều kiện bằng chứng nào cần có?
7. Consumer systems nào cần nhận trạng thái block?

Ví dụ supplier bị chặn tạo PO mới nhưng AP vẫn cần thanh toán hóa đơn đã được ghi nhận hợp lệ. Chính sách phải phân biệt **purchasing block** và **payment block**, không áp một trạng thái chung gây ngừng xử lý nghĩa vụ hợp lệ.

### 7.4. Quy trình block/unblock

~~~mermaid
flowchart TD
    A[Phát hiện lý do cần block] --> B[Đánh giá đối tượng, scope và giao dịch mở]
    B --> C[Owner/Control xác nhận căn cứ]
    C --> D{Có thẩm quyền block?}
    D -->|Không| E[Escalate hoặc bổ sung bằng chứng]
    D -->|Có| F[Block chức năng/phạm vi phù hợp]
    F --> G[Đồng bộ tới hệ thống tiêu thụ]
    G --> H[Theo dõi giao dịch bị từ chối và nghĩa vụ còn mở]
    H --> I[Điều tra/khắc phục]
    I --> J{Đủ điều kiện mở khóa?}
    J -->|Không| H
    J -->|Có| K[Approver phê duyệt unblock]
    K --> L[Kiểm thử và mở theo ngày hiệu lực]
    L --> M[Đối soát, lưu audit và thông báo]
~~~

### 7.5. Điều kiện mở khóa

Không tự động mở khóa chỉ vì hết thời gian hold. Cần:

- Nguyên nhân block đã được giải quyết hoặc có quyết định cho phép tiếp tục.
- Thông tin mới được xác minh bởi owner phù hợp.
- Rủi ro còn lại được chấp nhận đúng thẩm quyền.
- Quyền, chức năng và phạm vi mở khóa được xác định.
- Các hệ thống tiêu thụ đã nhận trạng thái mới.
- Có test giao dịch phù hợp và bằng chứng.

## 8. Quy tắc hợp nhất dữ liệu chủ trùng lặp

### 8.1. Hợp nhất là gì?

**Hợp nhất (merge)** là quy trình xử lý hai hoặc nhiều record đại diện cho cùng một đối tượng nghiệp vụ, chọn một record sống sót (survivor/master record), chuyển hoặc liên kết các tham chiếu hợp lệ, lưu bí danh và lịch sử, rồi đánh dấu record còn lại là merged/duplicate.

Ví dụ cùng một nhà cung cấp bị tạo hai mã local do hai bộ phận không kiểm tra trùng. Nếu xác minh được đó là cùng một pháp nhân/đối tác, có thể cần hợp nhất global party hoặc supplier identity. Nhưng mỗi pháp nhân mua hàng vẫn có thể cần local supplier record riêng với điều khoản, tax data hoặc bank setup khác nhau.

**Không hợp nhất chỉ vì tên giống nhau.** Hai công ty có tên gần giống có thể là hai pháp nhân khác nhau; hai mã hàng có tên giống nhau có thể khác quy cách, UoM, chất lượng hoặc nhà sản xuất.

### 8.2. Phân biệt merge, link và deactivate

| Hành động | Khi dùng |
|---|---|
| **Merge** | Các record đã được xác minh là cùng một đối tượng trong cùng phạm vi định danh |
| **Link/relate** | Hai record khác nhau nhưng có quan hệ, ví dụ công ty mẹ-con hoặc cùng tập đoàn |
| **Cross-reference** | Giữ nhiều mã local/ngoài hệ thống cùng trỏ tới một global identity |
| **Deactivate** | Record không còn sử dụng cho giao dịch mới nhưng không phải bản trùng |
| **Block** | Ngăn giao dịch vì rủi ro hoặc điều tra, không khẳng định record trùng |

Không merge hai supplier chỉ vì cùng tập đoàn nếu chúng là hai pháp nhân ký hợp đồng khác nhau. Có thể liên kết chúng dưới một global corporate group/party relationship và giữ local record riêng.

### 8.3. Các điều kiện trước khi merge

1. Xác minh danh tính và phạm vi trùng bằng nguồn đáng tin cậy.
2. Kiểm tra giao dịch mở: PO, GR, invoice, payment, credit memo, shipment, inventory và hợp đồng.
3. Kiểm tra quan hệ: parent/child, intercompany, site, contact, bank, tax, item substitution.
4. Chọn survivor ID theo quy tắc định danh, mức đầy đủ, lịch sử và phụ thuộc.
5. Quyết định survivorship theo từng trường; không mặc định lấy toàn bộ dữ liệu từ record mới nhất.
6. Xác định cách chuyển tham chiếu và giữ alias/old ID.
7. Đánh giá tác động tới hệ thống ngoài, báo cáo, workflow, quyền và audit.
8. Phê duyệt bởi data owner và các owner trường nhạy cảm.
9. Chạy thử, đối soát và chỉ thực hiện trong change window đã duyệt.

### 8.4. Quy tắc chọn record sống sót (survivorship)

Không dùng một quy tắc “lấy record mới nhất” cho tất cả trường. Có thể chọn theo nguồn đáng tin cậy, người sở hữu trường, tính đầy đủ, xác minh và ngày hiệu lực.

| Trường | Quy tắc survivorship tham khảo |
|---|---|
| Global ID | Giữ ID đã được hệ thống MDM/owner xác nhận làm survivor |
| Tên pháp lý | Lấy từ hồ sơ pháp lý đã xác minh, không lấy theo tên viết tắt |
| Mã thuế/đăng ký | Giữ theo từng pháp nhân/quốc gia và phạm vi hợp lệ |
| Địa chỉ | Phân biệt địa chỉ pháp lý, hóa đơn, giao hàng và site |
| Tài khoản ngân hàng | Không tự gộp; xác minh theo pháp nhân, currency và hợp đồng |
| Payment terms | Giữ theo local supplier/customer record và thỏa thuận |
| Item/UoM | Chỉ hợp nhất khi thuộc tính kỹ thuật và quy đổi tương đương đã được xác nhận |
| Contact | Gộp hoặc giữ riêng theo vai trò, trạng thái và consent/purpose phù hợp |

Nếu hai record có dữ liệu mâu thuẫn mà không có nguồn ưu tiên, đưa trường đó vào conflict queue để owner quyết định. Không tự ghi đè trường nhạy cảm.

### 8.5. Bảo toàn tham chiếu và lịch sử giao dịch

Trước khi merge, lập inventory tất cả nơi đang tham chiếu record:

- PO, GR, invoice, payment, credit memo và hợp đồng.
- Sales order, shipment, return, AR receipt và dispute.
- On-hand balance, lot/serial, reservation và warehouse movement.
- Tài sản, cost center, project, workflow task và approval history.
- CRM, WMS, MES, e-commerce, bank, tax/e-invoice và data warehouse.
- Báo cáo lịch sử, audit log, data mart và tài liệu đính kèm.

Nguyên tắc:

1. Không xóa transaction history.
2. Giữ old ID như alias/cross-reference để tra cứu và nhận thông điệp đến muộn.
3. Chuyển foreign key hoặc quan hệ theo kế hoạch đã kiểm thử; không sửa trực tiếp database nếu nền tảng yêu cầu API/service.
4. Kiểm tra unique constraint, open transaction và trạng thái workflow trước/sau.
5. Giữ audit record ghi survivor, duplicate IDs, lý do, người duyệt, thời điểm và số tham chiếu đã chuyển.
6. Đồng bộ merge/redirect tới consumer systems theo thứ tự và có đối soát.

Một số ERP không cho đổi khóa master đã được giao dịch tham chiếu. Khi đó có thể giữ record cũ ở trạng thái merged/inactive và tạo quan hệ redirect/canonical ID. Phải dùng cơ chế được sản phẩm hỗ trợ; không ép đổi primary key bằng thao tác cơ sở dữ liệu.

### 8.6. Quy trình merge chuẩn

~~~mermaid
flowchart TD
    A[Phát hiện nghi trùng] --> B[Đối chiếu định danh và phạm vi]
    B --> C{Cùng một đối tượng?}
    C -->|Không| D[Giữ riêng hoặc link quan hệ]
    C -->|Chưa rõ| E[Đưa conflict queue và yêu cầu xác minh]
    C -->|Có| F[Kiểm tra giao dịch mở và tham chiếu]
    F --> G[Chọn survivor và quy tắc từng trường]
    G --> H[Đánh giá impact và kế hoạch chuyển liên kết]
    H --> I[Data owner/field owner phê duyệt]
    I --> J[Test merge và reconciliation]
    J --> K{Đạt điều kiện?}
    K -->|Không| L[Rollback/forward-fix theo kế hoạch, giữ trạng thái]
    L --> E
    K -->|Có| M[Thực hiện merge]
    M --> N[Đánh dấu duplicate là merged, lưu alias]
    N --> O[Đồng bộ consumer và xác minh]
    O --> P[Đóng hồ sơ và theo dõi]
~~~

### 8.7. Khi nào không nên merge?

- Chưa xác minh được danh tính pháp lý hoặc kỹ thuật.
- Hai record là hai pháp nhân/đối tượng độc lập dù tên gần giống.
- Có tranh chấp hợp đồng, gian lận hoặc điều tra đang mở.
- Tài khoản ngân hàng, tax profile hoặc quyền sở hữu không thể xác định.
- Các item khác quy cách, đơn vị tính, chất lượng hoặc costing.
- Hệ thống tiêu thụ chưa có khả năng nhận redirect/alias và chưa có phương án tương thích.
- Không thể bảo toàn audit, transaction reference hoặc nghĩa vụ lưu trữ.

Trong các trường hợp này, giữ record riêng, đánh dấu nghi trùng hoặc link quan hệ cho tới khi có quyết định đủ căn cứ.

## 9. Quản trị dữ liệu chủ theo trường và nguồn chuẩn

### 9.1. Field ownership

Một đối tượng có thể được quản lý bởi nhiều hệ thống và bộ phận. Cần chỉ rõ owner theo từng trường hoặc nhóm trường.

| Đối tượng/trường | Nguồn chuẩn có thể là | Owner xác nhận |
|---|---|---|
| Supplier legal identity | MDM hoặc ERP master được chỉ định | Procurement/Legal |
| Supplier bank account | Quy trình xác minh ngân hàng có kiểm soát | Treasury/AP Control |
| Customer credit profile | ERP/credit management được chỉ định | Credit Controller |
| Item technical specification | PLM/PIM hoặc item master owner | Engineering/Product |
| Item inventory attributes | ERP item master | Inventory/Supply Chain |
| Employee employment status | HRIS | HR Data Owner |
| Organization hierarchy | MDM/ERP organization master được chỉ định | Group Finance/HR |
| Tax classification | Tax service/ERP theo quy định tổ chức | Tax Owner |

Đây là ví dụ phân công, không phải mặc định cho mọi doanh nghiệp. Mỗi trường phải có một nguồn chuẩn duy nhất hoặc một quy tắc giải quyết xung đột được phê duyệt.

### 9.2. Quy tắc source of truth

Với từng trường, ghi:

- Hệ thống được quyền tạo/sửa.
- Hệ thống nhận bản sao và chỉ đọc.
- Cách đồng bộ: API, event, batch hoặc thủ công có kiểm soát.
- Tần suất và SLA.
- Quy tắc xử lý lỗi, retry, duplicate message và out-of-order update.
- Cơ chế xác nhận nguồn/đích và đối soát.
- Quy tắc ưu tiên khi hai hệ thống cùng gửi thay đổi.

Không tuyên bố “ERP là nguồn chuẩn cho mọi dữ liệu” nếu nhân sự nằm trong HRIS, thông số kỹ thuật nằm trong PLM hoặc thông tin ngân hàng có quy trình xác minh riêng. Source of truth cần được xác định theo **đối tượng và trường**.

### 9.3. Data dictionary và chuẩn hóa

Data dictionary cần mô tả:

- Tên trường nghiệp vụ và technical name đã xác minh.
- Định nghĩa, kiểu dữ liệu, độ dài và đơn vị.
- Trường bắt buộc/tùy chọn theo loại record.
- Miền giá trị, format, validation và normalization.
- Scope, owner, source system và effective date.
- Mức phân loại bảo mật và mục đích sử dụng.
- Quy tắc lưu giữ, audit và xử lý khi hết hiệu lực.

Ví dụ, trường tên supplier cần quy tắc xử lý khoảng trắng, chữ hoa/thường và hậu tố pháp lý; nhưng chuẩn hóa hiển thị không được làm mất tên pháp lý nguyên gốc. Nên giữ cả legal name và normalized search key nếu cần.

## 10. Kiểm soát thay đổi nhạy cảm và gian lận

### 10.1. Thay đổi tài khoản ngân hàng nhà cung cấp

Đây là ví dụ có rủi ro cao vì thay đổi sai có thể chuyển tiền tới tài khoản không đúng.

Quy trình tham khảo:

1. Supplier hoặc đầu mối được xác minh gửi yêu cầu qua kênh chính thức.
2. Requester không được tự sửa trường bank account đang dùng.
3. Steward kiểm tra tính đầy đủ và so sánh với hồ sơ hiện tại.
4. AP/Treasury xác minh qua kênh độc lập đã biết trước; không chỉ gọi số điện thoại/email nằm trong chính yêu cầu thay đổi.
5. Người có thẩm quyền độc lập phê duyệt.
6. Áp dụng effective date, lưu giá trị trước/sau và evidence.
7. Thực hiện kiểm soát sau thay đổi theo chính sách, ví dụ rà soát lệnh thanh toán đầu tiên.
8. Thông báo và đồng bộ consumer systems; theo dõi lỗi.

Không gửi hoặc lưu toàn bộ số tài khoản nhạy cảm trong email/ticket/workbook nếu công cụ không được phê duyệt. Chỉ lưu tham chiếu tới kho hồ sơ an toàn và thông tin đã mask phù hợp.

### 10.2. Thay đổi hạn mức tín dụng

Đổi credit limit cần ghi:

- Cơ sở đánh giá và ngày hiệu lực.
- Pháp nhân chịu rủi ro, nhóm khách hàng và currency.
- Số dư AR, đơn chưa giao, exposure và tiền nhận trước theo policy.
- Người đề xuất, Credit Controller xác nhận và approver theo thẩm quyền.
- Cách xử lý sales order đang hold và giao dịch đang mở.
- Test dưới/bằng/trên hạn mức, trường hợp ngoại lệ và audit.

### 10.3. Thay đổi item/UoM conversion

UoM conversion ảnh hưởng số lượng tồn, giá trị tồn, PO, shipment, costing và báo cáo. Trước khi đổi cần xác minh quy cách thực tế, đơn vị cơ sở, hệ số quy đổi, precision, giao dịch mở và tồn hiện tại. Không thay hệ số 1 thùng = 12 cái thành 1 thùng = 10 cái mà không đánh giá các chứng từ và số dư đã phát sinh.

## 11. Chất lượng dữ liệu và kiểm soát trước khi kích hoạt

### 11.1. Các chiều chất lượng

| Chiều | Câu hỏi | Ví dụ kiểm tra |
|---|---|---|
| **Completeness** | Trường bắt buộc có đủ không? | Supplier thiếu legal entity/site |
| **Validity** | Giá trị đúng format và miền cho phép không? | Currency code, email, ngày hiệu lực |
| **Uniqueness** | Có record trùng trong phạm vi không? | Mã thuế hoặc manufacturer part number |
| **Consistency** | Có mâu thuẫn giữa trường/hệ thống không? | Country không khớp tax setup |
| **Accuracy** | Giá trị có đúng với nguồn xác minh không? | Tên pháp lý và tài khoản ngân hàng |
| **Timeliness** | Dữ liệu có cập nhật đúng thời điểm không? | Supplier đã hết hiệu lực nhưng vẫn active |
| **Referential integrity** | Quan hệ tham chiếu có hợp lệ không? | Supplier site thuộc đúng legal entity |
| **Traceability** | Có biết nguồn và lịch sử thay đổi không? | Owner, approver, source, timestamp |

### 11.2. Quy tắc validation

Validation có thể gồm:

- Required field theo record type và scope.
- Format, length, allowed values và range.
- Cross-field rule, ví dụ currency phải phù hợp với bank account/country khi policy yêu cầu.
- Uniqueness theo global/local scope.
- Effective date không chồng lấn ngoài quy tắc.
- Parent organization hoặc site phải tồn tại và đang hiệu lực.
- Tax/bank/credit field phải có owner và approval phù hợp.
- Không cho Active nếu còn lỗi Critical hoặc dependency bắt buộc chưa sẵn sàng.

Không dùng validation đơn giản để thay xác minh nguồn. Một mã thuế đúng định dạng vẫn có thể thuộc pháp nhân khác hoặc đã hết hiệu lực.

### 11.3. Chỉ số chất lượng dữ liệu

Theo dõi:

- Tỷ lệ record thiếu trường bắt buộc.
- Tỷ lệ duplicate candidate và duplicate đã xác nhận.
- Tỷ lệ yêu cầu bị trả lại do thiếu dữ liệu.
- Thời gian xử lý create/change/block/merge.
- Số thay đổi nhạy cảm không có đủ evidence.
- Số record active nhưng hết hiệu lực hoặc không có giao dịch trong thời hạn quy định.
- Số lỗi đồng bộ và thời gian xử lý.
- Số merge phải mở lại hoặc gây lỗi tham chiếu.

Không tối ưu chỉ tiêu “thời gian tạo record” bằng cách giảm bước kiểm tra. Với dữ liệu nhạy cảm, chất lượng và kiểm soát quan trọng hơn việc kích hoạt nhanh.

## 12. Bảo mật, quyền riêng tư và audit trail

### 12.1. Phân loại dữ liệu

Phân loại theo mức độ nhạy cảm và mục đích sử dụng, ví dụ:

- Dữ liệu công khai hoặc danh mục không nhạy cảm.
- Dữ liệu nội bộ về tổ chức, hàng hóa và quy trình.
- Dữ liệu thương mại/tài chính như điều khoản, hạn mức và tài khoản ngân hàng.
- Dữ liệu cá nhân hoặc dữ liệu nhạy cảm cần hạn chế truy cập theo chính sách.
- Bí mật xác thực như password, token, private key và certificate.

Không lưu credential trong master record. Không cho mọi người dùng xem toàn bộ thông tin ngân hàng hoặc dữ liệu cá nhân chỉ vì họ có quyền xem supplier/customer.

### 12.2. Nguyên tắc bảo vệ

- Thu thập đúng mục đích và tối thiểu trường cần thiết.
- Phân quyền theo role và phạm vi pháp nhân/đối tượng.
- Mask dữ liệu khi hiển thị, export hoặc dùng cho kiểm thử nếu phù hợp.
- Mã hóa khi truyền/lưu theo tiêu chuẩn tổ chức và nền tảng.
- Ghi audit cho truy cập hoặc thay đổi trường nhạy cảm.
- Đặt thời hạn lưu giữ và quy trình xử lý khi hết mục đích.
- Kiểm soát export/download và chia sẻ file.
- Xác minh yêu cầu truy cập, sửa hoặc hạn chế xử lý dữ liệu cá nhân theo chính sách và luật áp dụng.

Không tự suy đoán thời hạn lưu trữ hoặc căn cứ pháp lý. Legal/Compliance và Data Protection Owner phải xác nhận theo quốc gia, loại dữ liệu và mục đích xử lý.

### 12.3. Audit trail tối thiểu

Mỗi thay đổi cần lưu:

| Trường audit | Nội dung |
|---|---|
| Record ID/type | Đối tượng bị thay đổi |
| Field name | Trường thay đổi |
| Old value/new value | Giá trị trước/sau; mask khi cần |
| Action | Create, change, block, unblock, deactivate, merge |
| Request/Change ID | Yêu cầu và quyết định liên quan |
| Requested by | Người đề xuất |
| Reviewed/approved by | Người kiểm tra và phê duyệt |
| Executed by | Người hoặc service thực hiện |
| Timestamp | Thời điểm ghi nhận và thời điểm hiệu lực |
| Source/channel | Portal, API, batch, migration hoặc giao diện |
| Reason/evidence | Lý do và tham chiếu bằng chứng |
| Result | Thành công, lỗi, đồng bộ consumer và trạng thái sau xử lý |

Audit log cần được bảo vệ khỏi sửa/xóa trái phép, có retention theo chính sách và có thể tra cứu khi kiểm toán hoặc điều tra. Không dùng screenshot đơn lẻ thay thế lịch sử thay đổi có định danh và thời gian.

## 13. Đồng bộ dữ liệu chủ giữa ERP và hệ thống liên quan

### 13.1. Thiết kế luồng tạo/thay đổi

Một quy trình MDM có thể là nguồn tạo dữ liệu, sau đó publish tới ERP, CRM, WMS, MES, e-commerce, ngân hàng hoặc data warehouse. Nếu ERP là nguồn chuẩn cho một số đối tượng, các hệ thống khác nhận bản sao và gửi yêu cầu thay đổi về đúng nơi sở hữu.

~~~text
Requester / Source System
          |
          v
   MDM / Master Data Workflow
   - validation
   - duplicate check
   - approval
   - effective dating
          |
          v
      Canonical Master ID
          |
     Event / API / Batch
       /      |       \
      v       v        v
     ERP     CRM      WMS
      \       |        /
       \      |       /
        Reconciliation
~~~

Đây là mô hình logic. Kiến trúc thật có thể dùng ERP master, MDM hub hoặc domain service. Điều quan trọng là xác định **hệ thống nào được quyền tạo/sửa từng trường**, ID liên kết và cách xử lý khi đồng bộ lỗi.

### 13.2. Trường thông tin trong thông điệp đồng bộ

Thông điệp nên có:

- Global/local master ID và source system.
- Event/action: create, update, block, unblock, merge, expire.
- Version/sequence hoặc timestamp có quy tắc rõ.
- Effective date.
- Changed fields hoặc snapshot theo contract.
- Correlation ID/idempotency key.
- Scope/organization ID.
- Reference tới approval/change ID nếu chính sách yêu cầu.

Không gửi toàn bộ record nếu chỉ cần một nhóm trường và điều đó làm tăng nguy cơ ghi đè. Consumer phải biết event là snapshot hay patch và cách xử lý event đến sai thứ tự.

### 13.3. Idempotency, retry và thứ tự sự kiện

- Cùng một event được gửi lại không tạo record hoặc thay đổi lặp ngoài ý muốn.
- Update đến trước create phải được đưa vào retry/holding queue hoặc xử lý theo contract.
- Block event không được bị một update cũ đến muộn ghi đè thành Active.
- Merge event phải cập nhật alias/redirect và tham chiếu ở consumer.
- Consumer xác nhận đã nhận và áp dụng version nào.
- Lỗi mapping, validation hoặc schema phải vào error queue có owner.
- Có đối soát định kỳ giữa source of truth và consumer.

Ví dụ, supplier bị block ở MDM nhưng event block bị trễ tại ERP. Nếu không có cơ chế version/sequence và giám sát, người dùng có thể tiếp tục tạo PO trong khoảng thời gian chưa đồng bộ. Cần xác định SLA đồng bộ và biện pháp tạm thời cho trường hợp block khẩn.

### 13.4. Xử lý merge ở các hệ thống tiêu thụ

Consumer cần hiểu:

- Survivor global ID.
- Duplicate/old IDs và alias.
- Ngày hiệu lực của merge.
- Cách chuyển tham chiếu giao dịch.
- Cách xử lý message đến muộn có old ID.
- Cách trả lời truy vấn cũ để không làm hỏng tích hợp hoặc báo cáo lịch sử.

Không chỉ sửa record tại ERP rồi coi việc merge đã hoàn tất. Phải xác nhận các hệ thống quan trọng đã nhận redirect hoặc mapping và không còn tạo record trùng mới.

## 14. Chuyển đổi và làm sạch dữ liệu chủ khi triển khai ERP

### 14.1. Quy trình migration

1. Lập inventory nguồn: ERP cũ, bảng tính, CRM, WMS, HRIS và các ứng dụng liên quan.
2. Xác định owner, phạm vi, trạng thái và nguồn chuẩn của từng đối tượng.
3. Profiling dữ liệu: completeness, validity, uniqueness, consistency và referential integrity.
4. Chuẩn hóa format, mã, đơn vị, địa chỉ và thuộc tính theo data dictionary đích.
5. Phát hiện duplicate và phân loại: exact, probable, related-but-distinct, unknown.
6. Quyết định merge/link/keep separate với owner và bằng chứng.
7. Mapping global ID, local ID, mã legacy và cross-reference.
8. Nạp thử vào môi trường migration, chạy validation và kiểm tra quan hệ.
9. Đối soát số lượng, thuộc tính, trạng thái, scope và các tham chiếu.
10. Lấy sign-off từ data owner trước cutover.
11. Nạp production theo runbook, lưu lỗi và reconciliation.
12. Theo dõi lỗi dữ liệu sau go-live và xử lý theo stewardship workflow.

### 14.2. Không hợp nhất dữ liệu chỉ để giảm số lượng record

Mục tiêu không phải làm số lượng master record nhỏ nhất. Một tập đoàn có thể cần nhiều local supplier/customer records hợp lệ cho cùng global party vì khác pháp nhân, hợp đồng, thuế hoặc tài khoản thanh toán. Gộp sai làm mất ranh giới kế toán, pháp lý và quyền truy cập.

### 14.3. Đối soát sau migration

Đối soát tối thiểu:

- Số lượng record nguồn/đích theo loại, pháp nhân và trạng thái.
- Số record tạo mới, cập nhật, loại bỏ, merge, link và bị từ chối.
- Tỷ lệ duplicate còn mở và số conflict chưa quyết định.
- Trường bắt buộc, mapping, ngày hiệu lực và owner.
- Số giao dịch mở tham chiếu master đã chuyển.
- Tổng số dư/tồn hoặc giá trị liên quan nếu master migration ảnh hưởng giao dịch.
- Trạng thái đồng bộ sang consumer systems.

Tổng số record bằng nhau không chứng minh dữ liệu đúng. Phải kiểm tra nội dung, phạm vi, trạng thái, quan hệ và khả năng giao dịch.

## 15. Quản trị ngoại lệ và xử lý khẩn

### 15.1. Ngoại lệ cần hồ sơ

Một yêu cầu tạo/sửa/khóa/merge ngoài quy trình chuẩn phải ghi:

- Exception ID và record ID.
- Lý do khẩn/ngoại lệ và phạm vi ảnh hưởng.
- Bằng chứng, nguồn yêu cầu và người xác minh.
- Rủi ro nếu thực hiện hoặc không thực hiện.
- Biện pháp kiểm soát tạm.
- Người phê duyệt theo thẩm quyền.
- Ngày hết hạn và hậu kiểm.
- Change/audit ID và consumer systems cần đồng bộ.

### 15.2. Emergency block

Khi có dấu hiệu gian lận hoặc rủi ro tức thời, tổ chức có thể cần block nhanh theo quy trình khẩn. Quy trình phải xác định trước:

1. Vai trò nào được kích hoạt emergency block.
2. Phạm vi tối thiểu cần chặn.
3. Kênh thông báo và người nhận.
4. Cách đồng bộ khẩn tới hệ thống liên quan.
5. Thời hạn hậu kiểm và người phê duyệt xác nhận.
6. Cách xử lý giao dịch đang mở và nghĩa vụ hợp lệ.

Emergency block không đồng nghĩa cho phép bỏ qua audit. Mọi thao tác phải được ghi nhận ngay và rà soát độc lập sau đó theo chính sách.

### 15.3. Không xóa dấu vết để sửa sai

Nếu record được tạo sai và chưa có giao dịch, có thể deactivate hoặc xử lý theo chính sách xóa được phép. Nếu record đã được tham chiếu, cần giữ ID, đánh dấu trạng thái, liên kết record thay thế và lưu lịch sử. Không xóa trực tiếp để che lỗi, tránh kiểm toán hoặc làm biến mất lịch sử chứng từ.

## 16. Ma trận quy tắc theo hành động

Ma trận dưới đây là điểm khởi đầu để tổ chức thiết kế workflow theo loại dữ liệu và mức rủi ro.

| Hành động | Điều kiện đầu vào | Kiểm tra bắt buộc | Người xác nhận/phê duyệt | Kết quả và bằng chứng |
|---|---|---|---|---|
| **Create supplier** | Có nhu cầu mua và hồ sơ đối tác | Trùng, pháp nhân, tax, site, bank, payment terms | Procurement; Tax/Legal/AP theo trường | ID, trạng thái, source, approval và audit |
| **Create customer** | Có nhu cầu bán/hợp đồng | Trùng, site, tax, credit, payment terms | Sales + Credit/Finance/Tax | ID, sales area, credit profile và approval |
| **Create item** | Có nhu cầu mua/bán/sản xuất/tồn | Trùng kỹ thuật, UoM, category, lot/serial, costing | Product/Engineering + Inventory/Finance | Item ID, thuộc tính và test |
| **Change supplier bank** | Yêu cầu có nguồn xác minh | Xác minh độc lập, fraud check, giao dịch thanh toán đang mở | Treasury/AP Control + approver độc lập | Old/new value, evidence, effective date |
| **Change credit limit** | Đánh giá tín dụng và exposure | Số dư, đơn mở, currency, policy | Credit Controller + authorized approver | Decision, limit, scope, date |
| **Block supplier** | Rủi ro hoặc quyết định ngừng mua | Phạm vi giao dịch, PO/invoice/payment mở | Procurement/Risk/Compliance | Block scope, reason, consumer acknowledgement |
| **Deactivate item** | Ngừng kinh doanh/sản xuất | Tồn, PO/SO mở, BOM, substitution | Product/Inventory/Planning | End date, replacement, stock disposition |
| **Merge supplier** | Xác minh trùng cùng đối tượng | Transaction reference, survivor, bank/tax, consumers | Data Owner + field owners | Merge map, alias, reconciliation, audit |
| **Unblock** | Nguyên nhân đã xử lý | Evidence, risk clearance, downstream state | Owner/approver có thẩm quyền | Effective date, test, notification |

Không dùng một workflow chung cho tất cả hành động nếu nó không phân biệt trường nhạy cảm, loại đối tượng và giao dịch đang mở.

## 17. Ví dụ thực hành: tạo, thay đổi và khóa supplier

> **Tình huống giả định:** Công ty Minh Phát có pháp nhân C01 và C02. Bộ phận mua hàng cần tạo nhà cung cấp mới cho C01. Sau đó supplier yêu cầu đổi tài khoản ngân hàng; một tháng sau, Compliance yêu cầu tạm ngừng giao dịch mới trong khi xác minh hồ sơ. Dữ liệu dưới đây chỉ phục vụ học tập.

### 17.1. Tạo supplier mới

| Trường | Giá trị minh họa |
|---|---|
| Request ID | MDM-SUP-001 |
| Requester | Buyer C01 |
| Supplier legal name | Minh Long Industrial Supplies Ltd. |
| Scope | Legal entity C01 |
| Supplier type | Domestic material supplier |
| Country | VN |
| Tax/registration reference | Hồ sơ đã được xác minh trong kênh được duyệt |
| Purchasing site | C01-HN |
| Payment terms | NET30 theo hợp đồng đã duyệt |
| Duplicate check | Không tìm thấy bản ghi cùng pháp nhân sau khi steward kiểm tra |
| Approvers | Procurement Owner; Tax/Finance theo trường |
| Initial status | Pending approval |

Sau khi phê duyệt, hệ thống cấp Supplier ID. Record chỉ được kích hoạt khi các trường bắt buộc, site và dependency đã sẵn sàng. Nếu C02 cũng mua từ cùng đối tác, cần xác định C02 có dùng local supplier record riêng không; không sao chép nguyên trạng bank/tax/terms nếu chưa được xác nhận.

### 17.2. Thay đổi tài khoản ngân hàng

Yêu cầu MDM-SUP-014 đề nghị đổi bank account. Trường này được xếp Critical:

1. Yêu cầu được gửi qua kênh chính thức.
2. AP không sửa trực tiếp dữ liệu trong ERP.
3. Treasury xác minh độc lập với đầu mối đã biết từ hồ sơ trước đó.
4. Người duyệt độc lập phê duyệt thay đổi.
5. Hệ thống lưu giá trị cũ/mới ở dạng được bảo vệ, người duyệt và ngày hiệu lực.
6. Thực hiện kiểm soát sau thay đổi theo policy trước khi thanh toán vào tài khoản mới.

Nếu không xác minh được, giữ payment hold theo phạm vi chính sách và tiếp tục xử lý các nghiệp vụ không bị ảnh hưởng nếu được phép.

### 17.3. Block supplier trong khi điều tra

Compliance yêu cầu block giao dịch mua mới cho C01. Quyết định cần ghi:

- Block purchasing cho C01 từ ngày/giờ được phê duyệt.
- Không tự động block C02 nếu chưa có căn cứ/phạm vi.
- Rà soát PO chưa nhận, hàng đang vận chuyển, invoice đã ghi nhận và payment đã duyệt.
- AP tiếp tục xử lý nghĩa vụ hợp lệ theo quyết định riêng; không tự mở payment hold.
- Gửi event block tới ERP, procurement portal và hệ thống liên quan.
- Theo dõi acknowledgement và báo cáo các giao dịch bị từ chối.

Khi điều tra kết thúc, Compliance/Procurement xác nhận điều kiện mở khóa. Unblock phải có approver, effective date, test và bằng chứng đồng bộ.

## 18. Ví dụ thực hành: hợp nhất supplier trùng

> **Tình huống giả định:** Trong pháp nhân C01, hai nhóm mua hàng tạo hai supplier record cho cùng một pháp nhân cung cấp vật tư. Hai record có tên gần giống và cùng hồ sơ đăng ký đã được xác minh. Một record có PO/invoice history; record còn lại mới tạo và chưa có giao dịch. C02 cũng mua từ cùng tập đoàn nhà cung cấp nhưng là local supplier relationship riêng.

### 18.1. Dữ liệu trước hợp nhất

| Trường | Supplier SUP-C01-017 | Supplier SUP-C01-044 |
|---|---|---|
| Pháp nhân sử dụng | C01 | C01 |
| Tên hiển thị | Minh Long Industrial | Minh Long Industrial Supplies |
| Hồ sơ định danh | Cùng pháp nhân theo tài liệu đã xác minh | Cùng pháp nhân theo tài liệu đã xác minh |
| PO/invoice history | Có giao dịch lịch sử | Chưa có giao dịch |
| Payment terms | NET30 đã được duyệt | NET30 nhập theo yêu cầu mới |
| Bank details | Đã xác minh | Chưa xác minh |
| Status | Active | Pending validation |

### 18.2. Quyết định merge

Chọn SUP-C01-017 làm survivor vì có lịch sử giao dịch và bank details đã xác minh. SUP-C01-044 được đánh dấu merged vào SUP-C01-017, old ID được lưu làm alias. Không tạo record mới cho C01 chỉ vì cách viết tên khác.

Các kiểm tra trước merge:

- Xác nhận hai record cùng một pháp nhân/đối tượng.
- Kiểm tra không có PO, invoice, payment hoặc workflow đang mở trên record duplicate.
- So sánh từng trường; không lấy bank details từ record chưa xác minh.
- Kiểm tra supplier site, tax, payment terms và quyền theo C01.
- Đảm bảo mã SUP-C01-044 vẫn tra cứu được trong audit và thông điệp đến muộn.
- Xác nhận local supplier record của C02 vẫn tách riêng nếu có cơ sở hợp đồng/pháp nhân.

### 18.3. Đối soát sau merge

| Hạng mục | Điều kiện đạt |
|---|---|
| Survivor ID | SUP-C01-017 vẫn active đúng phạm vi |
| Duplicate ID | SUP-C01-044 ở trạng thái merged, trỏ về survivor |
| Transaction history | PO/invoice/payment lịch sử vẫn tra cứu được |
| Open transactions | Không mất hoặc chuyển sai chứng từ mở |
| Bank/tax/payment terms | Chỉ dùng giá trị đã được owner xác minh |
| Consumer systems | ERP, procurement portal và báo cáo nhận alias/redirect |
| Audit | Có người yêu cầu, người duyệt, mapping và số lượng tham chiếu |
| New transaction | Giao dịch mới không thể vô tình dùng duplicate ID |

Nếu phát hiện duplicate thực ra là hai pháp nhân khác nhau, hủy quyết định merge và giữ riêng; có thể tạo relationship tới cùng global corporate group nếu phù hợp.

## 19. Kiểm thử quy trình dữ liệu chủ

### 19.1. Bộ test tạo mới

| Test ID | Kịch bản | Kết quả mong đợi |
|---|---|---|
| MDM-CRT-01 | Tạo supplier đủ trường, không trùng | Được duyệt và cấp ID |
| MDM-CRT-02 | Thiếu trường bắt buộc | Không chuyển sang Approved/Active |
| MDM-CRT-03 | Có exact duplicate candidate | Chặn tạo tự động, chuyển steward review |
| MDM-CRT-04 | Requester không có quyền tạo loại record | Bị từ chối và lưu audit |
| MDM-CRT-05 | Tạo local supplier cho pháp nhân khác | Áp dụng scope/approval của pháp nhân đích |
| MDM-CRT-06 | Ngày hiệu lực ở tương lai | Approved nhưng chưa dùng trước ngày hiệu lực |

### 19.2. Bộ test thay đổi

| Test ID | Kịch bản | Kết quả mong đợi |
|---|---|---|
| MDM-CHG-01 | Sửa mô tả không nhạy cảm | Lưu giá trị cũ/mới và audit |
| MDM-CHG-02 | Đổi bank details không có xác minh | Không được kích hoạt |
| MDM-CHG-03 | Người tạo tự phê duyệt thay đổi nhạy cảm | Bị chặn theo SoD |
| MDM-CHG-04 | Thay đổi có effective date tương lai | Giao dịch trước/sau dùng đúng giá trị |
| MDM-CHG-05 | Thay đổi UoM khi có tồn/giao dịch mở | Cảnh báo/chặn theo policy và yêu cầu đánh giá tác động |
| MDM-CHG-06 | Hai update cùng version hoặc sai thứ tự | Phát hiện conflict, không ghi đè âm thầm |

### 19.3. Bộ test khóa và mở khóa

| Test ID | Kịch bản | Kết quả mong đợi |
|---|---|---|
| MDM-BLK-01 | Block purchasing cho C01 | Không tạo PO mới ở C01 |
| MDM-BLK-02 | C02 không thuộc phạm vi block | Giao dịch C02 vẫn theo policy C02 |
| MDM-BLK-03 | AP xử lý invoice hợp lệ đã ghi nhận | Chỉ tiếp tục nếu không thuộc payment hold và được policy cho phép |
| MDM-BLK-04 | Consumer chưa nhận block event | Có cảnh báo/đối soát và biện pháp khẩn |
| MDM-BLK-05 | Unblock thiếu approval | Không mở khóa |
| MDM-BLK-06 | Unblock có hiệu lực ngày mai | Không cho giao dịch trước thời điểm hiệu lực |

### 19.4. Bộ test hợp nhất

| Test ID | Kịch bản | Kết quả mong đợi |
|---|---|---|
| MDM-MRG-01 | Hai record được xác minh là cùng đối tượng | Cho phép quy trình merge sau phê duyệt |
| MDM-MRG-02 | Hai công ty cùng tập đoàn nhưng khác pháp nhân | Không merge; giữ local records và link relationship |
| MDM-MRG-03 | Duplicate có PO/invoice history | Giữ transaction reference và audit |
| MDM-MRG-04 | Trường bank/tax xung đột | Đưa conflict queue, không tự chọn |
| MDM-MRG-05 | Consumer nhận merge event hai lần | Idempotent, không tạo redirect trùng |
| MDM-MRG-06 | Message cũ tới sau merge | Old ID được nhận diện qua alias/redirect |

## 20. Bài tập thực hành

### Đề bài

Một tập đoàn có pháp nhân C01 và C02. Cùng một nhà cung cấp được tạo thành SUP-001 ở C01 và SUP-088 ở C02. Sau đó, trong C01 phát hiện thêm SUP-105 có tên gần giống SUP-001. SUP-001 có PO và invoice lịch sử; SUP-105 chưa có giao dịch. Supplier gửi yêu cầu đổi tài khoản ngân hàng và Compliance yêu cầu block mua hàng tại C01 trong lúc xác minh.

1. SUP-001 và SUP-088 có nên merge không? Giải thích theo phạm vi pháp nhân.
2. Những bằng chứng nào cần có trước khi merge SUP-105 vào survivor?
3. Ai cần xác nhận và phê duyệt thay đổi bank details?
4. Khi block purchasing tại C01, các giao dịch nào cần rà soát và phạm vi nào không tự động bị block?
5. Nêu tối thiểu sáu trường audit cần lưu cho quy trình merge.
6. Thiết kế bốn test case để chứng minh block/unblock được áp dụng đúng phạm vi và ngày hiệu lực.

### Gợi ý tự đối chiếu

1. Không tự động merge SUP-001 và SUP-088 vì chúng là local records theo hai pháp nhân; có thể liên kết cùng global party nếu đã xác minh cùng đối tác và quan hệ pháp lý phù hợp.
2. Xác minh pháp nhân và hồ sơ định danh; kiểm tra PO/invoice/payment/workflow mở; chọn survivor; so sánh bank/tax/terms; xác nhận owner; đánh giá consumer references và lưu merge map.
3. Requester cung cấp yêu cầu; Data Steward kiểm tra; Treasury/AP Control xác minh độc lập qua kênh đã biết; người có thẩm quyền độc lập phê duyệt; IT thực hiện và lưu audit. Không để requester tự sửa và tự duyệt.
4. Rà soát PO chưa nhận, hàng đang vận chuyển, invoice đã ghi nhận, payment đã duyệt và workflow đang mở. Chỉ block purchasing của C01 theo quyết định; không tự động block C02 hoặc payment nghĩa vụ hợp lệ nếu chưa có quyết định riêng.
5. Record IDs, survivor/duplicate mapping, old/new field values, action, reason, requester, steward, approver, timestamp/effective date, evidence, consumer acknowledgement và result.
6. Block C01 và kiểm tra PO mới bị chặn; C02 vẫn theo policy; invoice/AP hợp lệ được xử lý theo payment status; unblock thiếu approval bị chặn; unblock effective date tương lai chỉ có hiệu lực từ thời điểm đã duyệt.

## 21. Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách phòng tránh |
|---|---|---|
| Tạo record trước khi kiểm tra trùng | Supplier/customer/item duplicate | Matching, steward review và uniqueness theo scope |
| Một người tạo và tự duyệt | Gian lận hoặc dữ liệu sai khó phát hiện | SoD và approval độc lập |
| Một owner cho mọi trường | Thuế, ngân hàng, tín dụng không được chuyên gia xác nhận | Field ownership và chuyên gia theo trường |
| Dùng một trạng thái Blocked cho mọi nghiệp vụ | Ngừng cả xử lý nghĩa vụ hợp lệ | Tách record status và usage-specific block |
| Xóa record đã có giao dịch | Mất lịch sử, lỗi tham chiếu và kiểm toán | Deactivate/merge/alias, giữ transaction history |
| Merge theo tên giống nhau | Gộp nhầm hai pháp nhân hoặc hai item khác nhau | Xác minh định danh và phạm vi |
| Chọn survivor theo record mới nhất | Mất dữ liệu đã xác minh hoặc quan hệ lịch sử | Survivorship theo từng trường và owner |
| Không giữ old ID | Message đến muộn và báo cáo lịch sử không tra được | Alias/cross-reference và redirect |
| Chỉ cập nhật ERP, bỏ qua consumer | Các hệ thống tiếp tục dùng dữ liệu cũ | Acknowledgement, retry và reconciliation |
| Không quản lý effective date | Giao dịch lịch sử bị áp chính sách mới sai thời điểm | Effective dating và audit |
| Lưu bank/PII trong file chia sẻ không bảo vệ | Rò rỉ dữ liệu | Masking, vault và quyền tối thiểu |
| Đóng yêu cầu khi mới cập nhật màn hình | Đồng bộ hoặc test consumer chưa đạt | End-to-end confirmation và evidence |

## 22. Checklist quản trị vòng đời dữ liệu chủ

- [ ] Phân loại rõ master, reference, transaction và configuration data.
- [ ] Mỗi domain có data owner, steward và field owner.
- [ ] Xác định global ID, local ID, scope và source of truth.
- [ ] Có data dictionary, trường bắt buộc, format, miền giá trị và quy tắc chất lượng.
- [ ] Quy trình create kiểm tra trùng trước khi cấp ID/kích hoạt.
- [ ] Quy trình change ghi giá trị cũ/mới, lý do, owner, approver và effective date.
- [ ] Trường nhạy cảm như bank, tax, credit và quyền có xác minh/phê duyệt độc lập.
- [ ] Block/hold/deactivate/expire/delete được phân biệt và có scope.
- [ ] Giao dịch đang mở và nghĩa vụ còn lại được rà soát trước khi khóa.
- [ ] Unblock có bằng chứng, người duyệt, ngày hiệu lực và test.
- [ ] Merge có xác minh danh tính, survivor, survivorship theo trường và approval.
- [ ] Giữ transaction history, alias, cross-reference và audit sau merge.
- [ ] Consumer systems nhận create/change/block/merge và có acknowledgement.
- [ ] Có idempotency, retry, error queue và reconciliation.
- [ ] Migration có profiling, duplicate resolution, mapping và sign-off.
- [ ] Audit trail có requester, reviewer, approver, executor, timestamp, reason và evidence.
- [ ] Có phân loại bảo mật, masking, retention và access review.
- [ ] Có KPI chất lượng, backlog ngoại lệ và lịch rà soát định kỳ.

**Điểm cốt lõi:** Quản trị dữ liệu chủ là quản lý vòng đời và quyền quyết định đối với những đối tượng được nhiều quy trình ERP sử dụng. Tạo mới phải đúng và không trùng; thay đổi phải có căn cứ, owner và hiệu lực; khóa phải đúng phạm vi mà vẫn xử lý được nghĩa vụ còn mở; hợp nhất phải bảo toàn định danh, lịch sử và mọi tham chiếu. Khi quy tắc, trách nhiệm, audit và đồng bộ được thiết kế rõ, dữ liệu chủ mới đủ tin cậy để hỗ trợ mua hàng, bán hàng, kho, tài chính và báo cáo tập đoàn.
