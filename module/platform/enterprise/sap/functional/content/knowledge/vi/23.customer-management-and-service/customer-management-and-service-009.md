# Xác minh quyền bảo hành theo số máy, duyệt dự toán sửa chữa và lập hóa đơn phần khách phải trả

## 1. Bài toán nghiệp vụ và kết quả cần đạt

Đối với dịch vụ sửa chữa, việc thiết bị có “bảo hành” **không có nghĩa mọi vật tư và công sửa đều miễn phí**. Quyền bảo hành thường cần được xác minh dựa trên **số máy (serial number)**, thiết bị, khách sở hữu, thời điểm yêu cầu và điều khoản áp dụng cho **từng hạng mục**. Sau khi xác minh, doanh nghiệp phải tách **phần bảo hành doanh nghiệp chịu chi phí** khỏi **phần khách chấp thuận trả tiền**, lưu **hai loại phê duyệt**, tổ chức sửa chữa, có xác nhận hoàn thành rồi mới lập hóa đơn đúng số.

Trong module **SAP_FUNCTIONAL**, chương **Khách hàng và dịch vụ**, người học thực hành **cấu hình và kiểm chứng quy trình SAP về tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics**, kết nối dữ liệu chủ, chứng từ phục vụ và bút toán FI/CO. Đề bài trực tiếp là **“Xác minh quyền bảo hành theo số máy, duyệt dự toán sửa chữa và lập hóa đơn phần khách phải trả”**.

Bài sử dụng nhánh sửa chữa có bảo hành của tình huống thực hành **du-an-dich-vu (DV-07)**: hồ sơ **SC-07**, khách **KH-07**, thiết bị **TB-07**, kỹ thuật viên **KTV-07**. Đây là **nhánh độc lập với dự án PS-07**; không cộng chi phí, doanh thu, phải thu hay số giờ của dự án vào hồ sơ sửa chữa.

Kết thúc bài, người học cần:

1. Truy từ **KH-07 → thiết bị TB-07 → số máy/serial → entitlement** để quyết định hạng mục nào thuộc bảo hành, hạng mục nào khách thanh toán.
2. Thiết kế gate **trưởng dịch vụ phê duyệt phần bảo hành** và **khách phê duyệt báo giá 1.200.000 đồng** trước khi phát hành lệnh; trường hợp thiếu một phê duyệt phải nằm trạng thái chờ.
3. Phân biệt **giữ vật tư (reservation)**, **xuất/tiêu hao vật tư thực tế**, **xác nhận 2 giờ công**, **ký nghiệm thu** và **lập hóa đơn**.
4. Đối chiếu hóa đơn **1.200.000 đồng** với phần khách chịu, đồng thời truy chi phí thực **1.300.000 đồng**, giải thích được **lỗ 100.000 đồng** mặc dù hóa đơn không sai.
5. Tạo test case dương tính, âm tính và hồi quy theo thời gian và chứng từ để ngăn hóa đơn trước phê duyệt, ghi trùng vật tư/giờ công hoặc ghi nhận sai FI/CO.

**Nguyên tắc:** xác minh quyền bảo hành, phê duyệt dự toán và tính đúng lợi nhuận là **ba phép kiểm độc lập**. Hóa đơn đúng 1.200.000 đồng không chứng minh mọi hạng mục miễn phí đã được áp dụng đúng hoặc toàn bộ chi phí đã được ghi nhận.

## 2. Dữ kiện gốc phải giữ nguyên của hồ sơ SC-07

### 2.1. Danh tính và dòng thời gian

Trong bối cảnh năm **2026**, hồ sơ sửa chữa SC-07 có những mốc sau trong **ngày 14/07**. Không tự đưa các mốc của dự án PS-07 vào luồng sửa chữa.

| Thời điểm ngày 14/07/2026 | Sự kiện đã cho | Kết quả cần kiểm |
| --- | --- | --- |
| **08:00** | Tiếp nhận yêu cầu SC-07 của khách **KH-07** cho thiết bị **TB-07** | Đúng customer/equipment và ngày giờ tiếp nhận |
| **08:30** | Điều phối viên **xác minh số máy**, giao **KTV-07** và **giữ hai vật tư** | Có bằng chứng entitlement check, phân công và reservation; chưa coi đó là đã tiêu hao |
| **09:00** | **Trưởng dịch vụ duyệt phần bảo hành**; **khách duyệt báo giá 1.200.000 đồng** | Có **hai xác nhận tách biệt**; **chỉ khi cả hai có đủ** mới phát hành lệnh |
| **10:00–12:00** | **KTV-07 sửa chữa tại hiện trường** | Hai giờ công thực hiện, không suy thêm giờ |
| **12:10** | **Khách ký nhận hai vật tư và 2 giờ công** | Bằng chứng hoàn tất khối lượng sửa chữa |
| **Sau khi đủ điều kiện** | Nhân viên dịch vụ kiểm tra phạm vi bảo hành theo số máy và lập hóa đơn phần khách trả | Giá trị hóa đơn **1.200.000 đồng**, không đưa vật tư bảo hành vào phần thu khách |

**Nhánh âm tính bắt buộc:** nếu **khách chưa duyệt báo giá**, giữ lệnh ở trạng thái **chờ**, **không phát hành lệnh theo quy tắc case** và **không xuất hóa đơn**. Không suy diễn một thời điểm khách sẽ duyệt nếu đề không cung cấp.

### 2.2. Hạng mục, giá thu và giá vốn

| Hạng mục | Phạm vi bảo hành trong case | Giá vốn doanh nghiệp (đồng) | Giá thu khách (đồng) |
| --- | --- | ---: | ---: |
| **VT-1** | **Thuộc bảo hành**, khách không trả | **600.000** | **0** |
| **VT-2** | **Ngoài bảo hành**, khách phải trả | **300.000** | **500.000** |
| **Công sửa** | **2 giờ**, tính phí theo báo giá | **200.000/giờ × 2 = 400.000** | **350.000/giờ × 2 = 700.000** |
| **Tổng SC-07** | Một hồ sơ sửa chữa | **1.300.000** | **1.200.000** |

Tình huống **không có khoản bồi hoàn từ hãng**. Vì vậy phần VT-1 giá vốn 600.000 là chi phí mà doanh nghiệp chịu trong phạm vi case, **không tạo một khoản phải thu hãng giả định**.

**Chênh lệch kết quả dịch vụ:** 1.200.000 − 1.300.000 = **−100.000 đồng** (lỗ). Giá bán công sửa đã có trong báo giá được khách chấp thuận; không cộng thêm một khoản phí công khác. Không tự đặt VAT/tỷ lệ thuế hoặc phí phát sinh khi nhánh sửa chữa không cung cấp dữ liệu thuế; khi kiểm hệ thống thật, thuế và điều kiện ghi nhận doanh thu phải được xác minh theo cấu hình/chính sách riêng.

### 2.3. Những thông tin không được tự bịa

Bài có **mã thiết bị TB-07**, nhưng **không cung cấp chuỗi serial cụ thể**, ngày bắt đầu/kết thúc bảo hành, hợp đồng bảo hành, số hóa đơn SAP hay tài khoản G/L. Vì vậy:

- **TB-07 không được tự đồng nhất với giá trị serial number**; phải tra trường số máy thực của hồ sơ thiết bị và chứng minh nó khớp bằng chứng KH-07.
- Không tự ghi một ngày hết bảo hành hoặc giả định có nhà sản xuất chịu hoàn chi phí.
- Các tên chứng từ SAP, mã trạng thái, tài khoản FI/CO trong bài là **mẫu kiểm thử/thiết kế**, không giả vờ đã có document number thật.
- Không có dữ kiện về phí di chuyển, phụ tùng thứ ba, giảm giá, thanh toán hay hoàn tiền; không tự cộng các khoản này vào kết quả SC-07.

## 3. Các đối tượng cần liên kết trong SAP

### 3.1. Từ hồ sơ khách đến entitlement

Tùy giải pháp doanh nghiệp đang dùng, quy trình có thể dựa trên **SAP Customer Service (CS)/PM truyền thống** hoặc **SAP S/4HANA Service**, với service request/notification, equipment, serial number, warranty/service contract, service quotation, service order, service confirmation và billing. **Ứng dụng, transaction codes và khả năng automation khác nhau theo release và các scope item được triển khai**.

| Đối tượng | Câu hỏi xác minh | Bằng chứng tối thiểu |
| --- | --- | --- |
| **Khách hàng KH-07 (BP/customer)** | Có phải đối tượng yêu cầu và được phép nhận dịch vụ? | Customer/BP key, địa chỉ/đầu mối và quan hệ với thiết bị |
| **Thiết bị TB-07 / equipment** | Là sản phẩm nào, được gắn với serial nào? | Equipment record, material/serial, installed-base/ownership nếu có |
| **Số máy/serial** | Chuỗi serial thực và bằng chứng vật lý có khớp? | Serial từ thiết bị và master, ảnh/biên bản hợp lệ |
| **Warranty/entitlement** | Vật tư nào được bảo hành theo thời điểm và điều khoản? | Warranty terms, coverage, exclusions, hiệu lực và quyết định xét |
| **Service request SC-07** | Lỗi/triệu chứng, khách, thiết bị và trạng thái tiếp nhận? | Service case reference, logged timestamp 08:00 |
| **Service quotation / estimate** | Đúng VT-2 và 2 giờ công, phần bảo hành miễn phí? | Quote lines, total 1.200.000 và approval 09:00 |
| **Service order** | Chỉ được release khi đủ hai phê duyệt? | Status history, authorization/workflow logs |
| **Material reservation** | Giữ VT-1, VT-2 cho việc sửa? | Reservation/stock assignment, quantity và tình trạng kho |
| **Goods issue / consumption** | Vật tư đã thực dùng theo lệnh, đúng số? | Material document, item, cost object, stock delta |
| **Service/labor confirmation** | KTV-07 đã làm đúng 2 giờ? | Start/end 10:00–12:00, work record và order reference |
| **Customer acceptance** | Khách xác nhận đủ hai vật tư và 2 giờ công? | Biên bản ký lúc 12:10 |
| **Billing / FI–CO** | Chỉ thu phần khách chịu, phản ánh đủ 1,3 triệu giá vốn? | Billing item/amount, accounting status, order actual costs |

**Một mã service request không tự thay thế service order**, và một service confirmation không nhất thiết tự tạo FI invoice. Trong thiết kế SAP thật cần xác minh process flow và quan hệ nguồn–đích; một số hệ thống tạo billing document từ billing request, một số dùng resource-related billing, một số có quy tắc giá theo service contract.

### 3.2. Bản đồ luồng chứng từ

~~~mermaid
flowchart TD
    A["SC-07 / KH-07<br/>08:00 yêu cầu sửa TB-07"] --> B["Equipment + serial number<br/>warranty check 08:30"]
    B --> C["Reservation VT-1 + VT-2<br/>giao KTV-07"]
    C --> D{"Trưởng dịch vụ<br/>duyệt VT-1 bảo hành?"}
    D -->|Không| HOLD["HOLD<br/>chưa release, chưa billing"]
    D -->|Có| E{"KH-07 duyệt báo giá<br/>1.200.000 lúc 09:00?"}
    E -->|Không| HOLD
    E -->|Có| F["Release service order<br/>2 vật tư, công sửa 2 giờ"]
    F --> G["KTV-07 sửa tại hiện trường<br/>10:00–12:00"]
    G --> H["Xác nhận vật tư, giờ công<br/>khách ký 12:10"]
    H --> I["Actual costs<br/>VT-1 600k + VT-2 300k + labor 400k"]
    H --> J["Billable lines<br/>VT-2 500k + labor 700k"]
    J --> K["Billing 1.200.000<br/>FI-AR theo thiết kế"]
    I --> L["Service order result<br/>1.200.000 - 1.300.000"]
    K --> L
    L --> M["Đối chiếu lỗ 100.000<br/>và audit trail"]
~~~

Sơ đồ mô tả **cổng kiểm soát của tình huống**, không khẳng định SAP tự dựng sẵn một approval workflow có đúng hai người. Nếu hệ thống không hỗ trợ đúng các bước, phải cấu hình status/workflow hoặc thực hiện kiểm soát phê duyệt có thể truy vết, rồi **kiểm thử cổng trước khi release và billing**.

## 4. Bước 1 — Xác minh bảo hành theo số máy

### 4.1. Trình tự tra cứu

1. Mở **SC-07** và đọc customer **KH-07**, equipment **TB-07**, ngày tiếp nhận **14/07/2026 08:00**.
2. Tra record thiết bị và **serial number thực**. Đối chiếu serial của máy tại hiện trường/biên bản tiếp nhận với serial trong SAP, material number/model, partner được gán và lịch sử thiết bị nếu hệ thống quản lý.
3. Tìm chứng cứ warranty/entitlement gắn với serial/equipment/customer/contract. Xác minh **thời hạn hiệu lực tại 14/07**, điều kiện sử dụng, bộ phận có trong phạm vi, điều kiện loại trừ và quyền lợi của khách.
4. Kiểm **từng dòng** yêu cầu sửa: **VT-1 thuộc bảo hành**, **VT-2 ngoài bảo hành**, và **2 giờ công có đơn giá thu khách** trong case.
5. Lưu kết luận với người kiểm, thời gian, serial đã kiểm, nguồn điều khoản và người chịu trách nhiệm khi có ngoại lệ. Nếu thiếu serial hoặc thiếu bằng chứng quyền bảo hành, **không tự chọn một serial trông gần đúng để chấp thuận**.
6. Chỉ chuyển sang phân loại giá khi kết quả warranty coverage đủ tin cậy và có status/approval cần thiết.

**Case đã quy định kết quả phân loại:** VT-1 miễn phí cho KH-07, VT-2 bán 500.000 đồng và công sửa 2 giờ thu 700.000 đồng. Việc tra serial là **bước chứng minh quyết định đó có căn cứ**, không phải cơ hội tự thay đổi phạm vi đã cho.

### 4.2. Ma trận kiểm tra quyền lợi

| Điểm kiểm | Điều kiện PASS với hồ sơ SC-07 | Nếu FAIL |
| --- | --- | --- |
| Cùng customer/equipment | KH-07 và TB-07 khớp service record | Giữ case để xác minh đúng chủ sở hữu/thiết bị |
| Số máy | Có serial thực, nhất quán với thiết bị và chứng cứ | Không duyệt entitlement khi chưa xác thực |
| Thời điểm kiểm | Ngày 14/07 nằm trong điều kiện warranty áp dụng, nếu có giới hạn ngày | Tra điều khoản/đơn vị bảo hành; không tự bịa thời hạn |
| Vật tư VT-1 | Được xác nhận nằm trong phạm vi bảo hành của case | Chuyển kiểm tra với trưởng dịch vụ, không tự tính phí |
| Vật tư VT-2 | Được xác nhận **ngoài bảo hành** | Không miễn phí bằng một chính sách chung cho cả thiết bị |
| Công sửa 2 giờ | Là hạng mục thu khách theo dự toán đã duyệt | Không nhân giờ hoặc tính phí khi thiếu approval |
| Bồi hoàn hãng | Trong case **không có** khoản nhận từ hãng | Không ghi receivable/reimbursement giả định |

Có thể có nhiều nguồn warranty trong hệ thống (warranty của nhà sản xuất, warranty doanh nghiệp bán, hợp đồng dịch vụ, extended warranty). Khi triển khai phải định nghĩa **thứ tự ưu tiên và rule kiểm entitlement**, tránh hưởng hai lần hoặc miễn phí sai. Bài này **không cung cấp điều khoản cụ thể** nên kết quả nghiệp vụ chỉ dùng coverage được nêu, không dựng giả một hợp đồng nào.

### 4.3. Những sai sót phổ biến

- Dựa vào **mã thiết bị** thay vì **serial thực**, hoặc dùng serial của thiết bị thay thế.
- Chỉ kiểm “warranty active” toàn máy rồi cho **VT-2 và công sửa miễn phí**, dù phạm vi chỉ chấp thuận VT-1.
- Không kiểm khách KH-07 có quan hệ hợp lệ với TB-07.
- Không lưu phiên bản điều khoản, ngày kiểm và người ra quyết định khi thay đổi quyền lợi.
- Lấy tình trạng được hãng chấp thuận bồi hoàn làm điều kiện mặc định; **SC-07 không có bồi hoàn hãng**.

## 5. Bước 2 — Lập dự toán và phân loại billable/non-billable

### 5.1. Thiết kế dòng dự toán

Một dự toán minh họa cần phân biệt **chi phí cho doanh nghiệp** và **giá thu của khách**, không ghi tất cả thành các dòng invoice:

| Dòng | Mô tả | Số lượng | Cost basis | Giá thu đơn vị | Thành tiền KH-07 |
| --- | --- | ---: | ---: | ---: | ---: |
| 10 | **VT-1 — bảo hành** | Một vật tư theo hồ sơ | **600.000** | **0** | **0** |
| 20 | **VT-2 — ngoài bảo hành** | Một vật tư theo hồ sơ | **300.000** | **500.000** | **500.000** |
| 30 | **Công sửa KTV-07** | **2 giờ** | **200.000/giờ** | **350.000/giờ** | **700.000** |
| | **Dự toán khách thanh toán** | | | | **1.200.000 đồng** |

**Hai vật tư** là số lượng vật tư thực sử dụng của case; không tự coi 600.000 hoặc 300.000 là số lượng, và không suy thêm phụ tùng thứ ba. Lập pricing conditions/chargeability categories tùy service solution: **warranty-covered / non-billable** cho VT-1; **billable** cho VT-2 và labor.

### 5.2. Kiểm tra dự toán trước phê duyệt

Kiểm rằng:

- Cùng **SC-07, KH-07, TB-07, serial và service line references**.
- VT-1 có **giá thu bằng 0**, nhưng **giá vốn 600.000 vẫn tồn tại** trên material/order cost report. Không loại bỏ VT-1 khỏi chứng từ tiêu hao chỉ vì khách không thanh toán.
- VT-2 có **giá thu 500.000**, giá vốn **300.000**; không nhập 500.000 vào trường cost.
- Labor **2 × 350.000 = 700.000** billable; cost **2 × 200.000 = 400.000**.
- Tổng khách trả **500.000 + 700.000 = 1.200.000**, **không phải 1.800.000**. Lỗi cộng 600.000 bảo hành vào hóa đơn có thể khiến khách bị thu thừa.
- Không đặt thuế suất, phí ngoài hợp đồng hay chiết khấu mới khi không có dữ kiện. Các xử lý thuế thực tế phải được kiểm qua tax determination của môi trường.

**Gate Q1 – QUOTE_READY** khi tất cả price/coverage/quantity đúng. Đây vẫn **chưa đủ** để tự động release order: còn **hai phê duyệt** của mục tiếp theo.

## 6. Bước 3 — Hai phê duyệt bắt buộc và điều kiện phát hành lệnh

### 6.1. Phê duyệt độc lập tại 09:00

Theo tình huống, **09:00 ngày 14/07** có **hai xác nhận**:

1. **Trưởng dịch vụ** xác nhận phần **VT-1 thuộc bảo hành**, doanh nghiệp chịu giá vốn 600.000 và chấp thuận xử lý theo chính sách.
2. **KH-07** chấp thuận **báo giá khách trả 1.200.000**, gồm VT-2 **500.000** và công sửa **700.000**.

Mỗi phê duyệt cần gắn với **đúng bản dự toán và service order version**. Cách lưu có thể là approval workflow, digital signature/khách ký báo giá, hoặc tài liệu đính kèm được kiểm soát theo giải pháp thực tế. **Một chữ ký của trưởng dịch vụ không thay thế chữ ký khách**; ngược lại khách chấp nhận giá không cho phép nhân viên tự duyệt entitlement VT-1.

### 6.2. Bảng điều kiện release

| Trưởng dịch vụ duyệt phần bảo hành | Khách duyệt báo giá | Quyết định với SC-07 | Cho billing? |
| --- | --- | --- | --- |
| **Có** | **Có** | **Được phát hành lệnh** sau các kiểm khác | Chỉ sau khi thực hiện và xác nhận hợp lệ |
| Có | **Không** | **HOLD / chờ khách** | **Không** |
| Không | Có | **HOLD / chờ nội bộ** | **Không** |
| Không | Không | **HOLD** | **Không** |

**Case âm tính đã nêu rõ “khách chưa duyệt”**: dù serial đã xác minh, KTV-07 đã được phân công và hai vật tư đã được giữ lúc 08:30, **lệnh vẫn phải chờ và không xuất hóa đơn**. Trong trường hợp chưa duyệt, không được giả lập vật tư đã GI, labor đã cung cấp hoặc invoice đã được post như thể lịch 10:00–12:10 đã diễn ra. Đây là **nhánh kiểm thử độc lập**, không cộng số liệu của nhánh HOLD vào nhánh thành công.

### 6.3. Thiết kế workflow có bằng chứng

~~~text
INPUT:
  Case ID: SC-07
  Customer: KH-07
  Equipment: TB-07
  Serial: giá trị đã xác minh thực tế, không tự tạo
  Warranty line: VT-1 (600.000 cost, 0 charge)
  Billable quote: 1.200.000
  Version: một bản dự toán được duyệt

RELEASE CONDITIONS:
  warranty_approval_by_service_manager = TRUE
  quote_approval_by_customer = TRUE
  correct_serial_and_entitlement = TRUE
  quote_lines_and_totals_valid = TRUE

ON FAILURE:
  service_order_status = HOLD / PENDING_APPROVAL
  no release for field work in SC-07
  no billing document

AFTER SUCCESS:
  release service order; work and proof of acceptance
  confirm actual material/labor costs; bill only eligible lines
~~~

Đây là **logic thiết kế nghiệp vụ**, không phải tên trường/giá trị status chuẩn cố định của SAP. Kiểm giải pháp tại dự án: có thể dùng **service order approval**, **service quotation acceptance**, hoặc enhancement/workflow được kiểm soát; phải test cả **tạo lệnh mới lẫn retry/update** để không vòng qua gate.

## 7. Bước 4 — Điều phối kỹ thuật và phân biệt giữ vật tư với xuất vật tư

### 7.1. Tại 08:30: giữ hai vật tư, chưa tự động ghi giá vốn

Điều phối viên đã phân **KTV-07** và **giữ VT-1, VT-2** phục vụ SC-07. Đây là sự kiện **reservation/stock allocation**, không mặc nhiên là **goods issue**, **customer delivery** hay **billing**. Kịch bản kiểm thử cần hỏi:

- Vật tư đã được đặt trước cho **đúng service order** và serial/equipment?
- Có đủ tồn tại plant/SLoc/warehouse phù hợp và stock category được phép dùng?
- Lượng đã giữ có làm giảm **available-to-promise/available stock** theo chính sách, nhưng **book quantity và FI inventory value** đã đổi chưa?
- Có lần giữ vật tư thứ hai do retry message không, khiến lượng reserved bị nhân đôi?
- Nếu nhánh HOLD không nhận được approval, vật tư được duy trì reservation/giải phóng theo quy trình nào và ai chịu trách nhiệm? **Không tự suy việc release vật tư ngay tại 09:00** nếu đề không nêu.

**Nguyên tắc đối chiếu:** reservation và actual goods movement có bằng chứng khác nhau. Nếu đến khi sửa xong vẫn chưa có material document ghi tiêu hao, phải xử lý thiếu posting trước khi báo chi phí đã đầy đủ.

### 7.2. Tại 10:00–12:00: thực hiện đúng 2 giờ

Sau khi đủ phê duyệt, KTV-07 tiến hành sửa tại hiện trường từ **10:00 đến 12:00**, tương đương **2 giờ**. Hệ thống cần có service confirmation hoặc work time report với:

- Case/order **SC-07**, technician **KTV-07**, equipment **TB-07**;
- Actual start/end đúng hồ sơ **10:00–12:00**;
- **2 giờ công**, không khai thêm giờ chờ hoặc tự sửa hồ sơ ngoài dữ kiện;
- Giá vốn công **200.000/giờ** và đơn giá thu khách **350.000/giờ** theo dòng dự toán được duyệt;
- Đúng cost object, cost center/activity type nếu có phân bổ CO;
- Không ghi nhận **cả automatic labor confirmation và một manual activity allocation lặp lại** cho cùng 2 giờ.

Nếu hệ thống có giao việc qua mobile/field-service app, cần đối chiếu **source confirmation ID ↔ SAP service confirmation**; retry sau timeout không được tạo thêm 2 giờ.

### 7.3. Tại 12:10: khách ký xác nhận

Bằng chứng ngày **14/07 lúc 12:10** xác nhận khách nhận **hai vật tư** và **2 giờ công**. Đây là cơ sở quan trọng để:

- Kiểm vật tư **VT-1 và VT-2 thực đã sử dụng**, có goods issue/consumption hợp lệ theo hệ thống;
- Kiểm thời gian công đã làm là **2 giờ**, không phải 3 giờ;
- Chốt service confirmation và trạng thái hoàn thành phù hợp;
- Cho phép lập billing theo **khối lượng và chargeability đã duyệt**.

Không suy rằng chữ ký 12:10 tự động tạo hóa đơn trong mọi giải pháp. Cần kiểm **billing eligibility, reference và FI posting status** thực tế sau khi service order/confirmation hoàn thành.

## 8. Bước 5 — Tách chi phí doanh nghiệp khỏi số khách phải trả

### 8.1. Kiểm chi phí theo từng nguồn

| Nguồn chi phí | Cách tính theo case | Chi phí của SC-07 |
| --- | --- | ---: |
| Material consumption **VT-1** | Giá vốn bảo hành | **600.000 đồng** |
| Material consumption **VT-2** | Giá vốn ngoài bảo hành | **300.000 đồng** |
| Labor **KTV-07** | 2 giờ × 200.000 | **400.000 đồng** |
| **Tổng chi phí thực tế** | 600.000 + 300.000 + 400.000 | **1.300.000 đồng** |

**Không có khoản bồi hoàn của hãng** để trừ đi 600.000. Nếu service order cost report chỉ hiện **700.000** (VT-2 300.000 + labor 400.000), nhiều khả năng **VT-1 miễn phí đã bị loại nhầm khỏi actual costs**; không được báo lãi 500.000 chỉ vì bỏ qua vật tư bảo hành.

### 8.2. Kiểm phần chargeable cho khách

| Dòng có thể tính tiền | Khối lượng | Đơn giá | Giá trị billing |
| --- | ---: | ---: | ---: |
| VT-1 bảo hành | Một vật tư | **0** | **0** |
| VT-2 ngoài bảo hành | Một vật tư | **500.000** | **500.000** |
| Công sửa | **2 giờ** | **350.000/giờ** | **700.000** |
| **Tổng KH-07 phải trả** | | | **1.200.000 đồng** |

Khoản **VT-1** vẫn cần có **dòng vật tư và tiêu hao/chi phí** cho mục đích trace; có thể hiện dòng zero-value trên báo cáo dịch vụ hay không phụ thuộc giải pháp, nhưng **không được chuyển giá vốn 600.000 thành doanh thu billable**.

### 8.3. Phân tích lãi/lỗ theo hạng mục

| Hạng mục | Doanh thu | Chi phí | Lãi/lỗ gộp |
| --- | ---: | ---: | ---: |
| **VT-1 bảo hành** | 0 | 600.000 | **−600.000** |
| **VT-2 ngoài bảo hành** | 500.000 | 300.000 | **+200.000** |
| **Công sửa 2 giờ** | 700.000 | 400.000 | **+300.000** |
| **Tổng SC-07** | **1.200.000** | **1.300.000** | **−100.000 đồng** |

**Đây là kết quả chi phí/doanh thu của case**, không nhất thiết là biên lợi nhuận pháp lý cuối cùng của một công ty khi có overhead hoặc thuế ngoài dữ kiện. Không kết luận “hóa đơn sai vì lỗ”: hai dòng thu khách có lời **500.000**, nhưng vật tư bảo hành doanh nghiệp chịu **600.000**, nên cả lệnh lỗ **100.000**.

~~~text
Giá khách được duyệt
  VT-2                         500.000
  Labor (2 × 350.000)          700.000
  Invoice amount             1.200.000

Cost doanh nghiệp chịu
  VT-1 bảo hành                600.000
  VT-2                         300.000
  Labor (2 × 200.000)          400.000
  Actual total cost          1.300.000

Result = 1.200.000 − 1.300.000 = −100.000 đồng
OEM/manufacturer reimbursement = 0 theo tình huống.
~~~

## 9. Bước 6 — Lập hóa đơn và đối chiếu FI/CO

### 9.1. Điều kiện trước khi tạo billing

Ở nhánh đã duyệt, trước khi yêu cầu billing, kiểm đủ:

1. **SC-07 thuộc KH-07/TB-07**, serial được chứng minh.
2. **Warranty approval** của trưởng dịch vụ và **quote acceptance** của KH-07 cùng bản dự toán, đều có từ mốc **09:00**.
3. Service order đã **release** sau hai phê duyệt, không có bypass workflow.
4. Actual confirmation có **KTV-07, 2 giờ (10:00–12:00)**; material usage **VT-1, VT-2** khớp và không duplicate.
5. **Customer acceptance 12:10** có bằng chứng cho hai vật tư và hai giờ công.
6. Dòng billing chỉ gồm **VT-2 500.000** và **labor 700.000**, hoặc cách biểu diễn tương đương có tổng charge **1.200.000** và warranty item không tính phí.
7. Price/tax/currency/account determination và posting period hợp lệ; nếu hệ thống có tax determination, kiểm riêng, không tự gán VAT trong bài.

**Không phát hành invoice** khi thiếu duyệt giá của khách, ngay cả khi phần bảo hành đã được trưởng dịch vụ chấp thuận. Nếu công việc thực tế chưa hoàn thành hoặc khách chưa ký xác nhận, cần giải quyết đúng trạng thái thay vì tự post invoice sớm.

### 9.2. Đường đi từ service order tới FI-AR

Tùy solution:

- **Classic SAP CS/PM/SD integration:** order/service confirmation và dữ liệu phục vụ có thể đi qua **resource-related billing hoặc sales billing** theo cấu hình.
- **SAP S/4HANA Service:** service order/confirmation, billing request và billing document có thể đi qua apps/process tương ứng.
- **Tích hợp ERP/field service ngoài:** service completion và billing có thể truyền qua middleware; cần xác nhận source–target và idempotency.

Trong cả ba, kiểm **số chứng từ service, item reference, billable amounts, accounting transfer status và FI customer open item**. **Billing document tạo được nhưng FI posting lỗi** thì không thể tuyên bố toàn bộ luồng đã khép.

### 9.3. Bút toán mô hình minh họa

Để đối chiếu doanh thu/chi phí, có thể sử dụng những effect khái niệm sau (chưa xét thuế và các lớp cost settlement cụ thể):

~~~text
Vật tư sử dụng đúng lệnh (nếu inventory-managed):
  Dr Service order / Warranty cost VT-1    600.000
  Dr Service order / Repair cost VT-2      300.000
  Cr Material inventory                   900.000

Ghi chi phí 2 giờ công:
  Dr Service order labor cost             400.000
  Cr Sender cost center/activity clearing 400.000

Billing phần khách trả, ví dụ sau FI transfer:
  Dr Customer AR KH-07                  1.200.000
  Cr Billable service revenue           1.200.000

Kết quả phục vụ để quản trị:
  Billable revenue 1.200.000
  Actual service costs 1.300.000
  Loss                   100.000
~~~

**Đây không phải hướng dẫn hạch toán thủ công trực tiếp.** Với từng SAP solution, vật tư và labor có thể được hạch toán trước vào **service order/cost object**, rồi phân bổ, settle hoặc ghi chi phí theo cấu hình; timing của **revenue recognition** có thể khác thời điểm billing. Muốn xác nhận FI/CO thật, phải đối chiếu **journal/CO actual costs và settlement results** thực tế, không ép hệ thống dùng đúng tài khoản tên trong ví dụ.

Bài không cung cấp khoản thanh toán: **không được mặc định KH-07 đã trả 1.200.000**. Nếu FI invoice đã post và không có payment, theo mô hình đơn giản **AR mở 1.200.000 đồng** ở thời điểm kiểm; số dư thực tế còn phụ thuộc payment, credit/clearing chưa có trong dữ kiện.

### 9.4. Chứng minh giá hóa đơn đúng nhưng lệnh vẫn lỗ

**Ba phép kiểm tách biệt:**

- **Billing check:** 500.000 + (2 × 350.000) = **1.200.000**; không billing VT-1.
- **Cost check:** 600.000 + 300.000 + (2 × 200.000) = **1.300.000**; không bỏ VT-1.
- **Margin check:** 1.200.000 − 1.300.000 = **−100.000**; không có manufacturer reimbursement.

Đây là câu trả lời đúng cho việc **hóa đơn đã đúng nhưng có lỗ trên lệnh sửa chữa**; không thêm khoản phải thu hãng hoặc đẩy chi phí bảo hành vào một dự án khác để xóa lỗ.

## 10. Ma trận bằng chứng từ đầu đến cuối

### 10.1. Khóa truy vết

Một lần đối chiếu cần giữ khóa nhất quán:

~~~text
Business case ID:            SC-07
Customer:                    KH-07
Equipment:                   TB-07
Serial number:               tra trong SAP/biên bản (không có giá trị ở đề)
Warranty decision:           VT-1 có, VT-2 không
Technician:                  KTV-07
Service date:                14/07/2026
Manager approval:            09:00
Customer quote approval:     09:00, amount 1.200.000
Work confirmation:           10:00–12:00, 2 giờ
Customer acceptance:         12:10, 2 vật tư + 2 giờ
Material cost:               VT-1 600.000, VT-2 300.000
Labor cost:                  2 × 200.000 = 400.000
Billing:                     500.000 + 700.000 = 1.200.000
Order cost / margin:         1.300.000 / −100.000
Manufacturer reimbursement:  Không
SAP docs:                    order, reservation, material, labor,
                             billing, FI/CO và settlement nếu có
~~~

Lấy **SAP document numbers** thực cùng company code/fiscal year, item, status, currency, ledger, posting date, reference; không ghép chỉ theo ngày và số tiền. Một service order có thể có nhiều material movements hoặc nhiều labor records, nên tổng hợp theo **grain** từng item/confirmation trước khi so.

### 10.2. Ma trận kiểm soát

| Kiểm soát | Trigger | Expected result | Evidence |
| --- | --- | --- | --- |
| **C01 Serial** | 08:30, xác minh TB-07 | Serial thực khớp equipment và case KH-07 | Equipment/serial record, ảnh hoặc biên bản |
| **C02 Warranty** | Trước báo giá/release | VT-1 miễn phí, VT-2 ngoài bảo hành | Warranty terms và quyết định theo item |
| **C03 Manager approval** | Trước phát hành lệnh | Trưởng dịch vụ chấp thuận phần bảo hành | Workflow/user/time/version |
| **C04 Customer approval** | Trước phát hành lệnh | KH-07 duyệt quote 1.200.000 lúc 09:00 | Quote acceptance, người ký và version |
| **C05 Release gate** | Hai approval status | Chỉ release khi cả hai có, nếu thiếu HOLD | Order status history và rejection test |
| **C06 Reservation** | 08:30 | Giữ đúng hai VT, chưa tự hạch toán tiêu hao | Reservation/stock allocation log |
| **C07 Materials actual** | Khi dùng/xác nhận sửa | VT-1/VT-2 mỗi loại đúng một lần, costs 600k/300k | GI material docs, stock và cost object |
| **C08 Labor actual** | 10:00–12:00 | KTV-07 2h, cost 400k | Confirmation/CO actual cost |
| **C09 Customer acceptance** | 12:10 | Ký đủ hai VT và 2h | Signed proof |
| **C10 Billing** | Sau completion/eligibility | VT-2 500k + labor 700k, total 1.2M | Billing doc/item, price conditions |
| **C11 FI/CO** | Sau postings | Cost 1.3M; revenue 1.2M; result −100k | FI AR/revenue, cost object, GL/CO |
| **C12 No OEM claim** | Khi tính kết quả | Reimbursement = 0 | Không phát sinh claim/vendor receivable giả |

Mỗi kiểm soát phải có người sở hữu. Ví dụ: service coordinator giữ C01/C06; manager giữ C02/C03; khách hoặc người đại diện xác nhận C04/C09; kỹ thuật giữ C07/C08; billing/FI/CO giữ C10/C11. Khi môi trường có nhiều nhóm, ghi rõ owner và reviewer, không giao chung chung “SAP xử lý”.

## 11. Kiểm thử luồng chuẩn và biến thể chưa duyệt

### 11.1. Kịch bản tích cực — đầy đủ chứng cứ

Chạy trên **sandbox/QA** với dữ liệu tương ứng SC-07; không tự tạo một giao dịch production khi chưa được phép.

| Test ID | Thao tác | Expected tại checkpoint |
| --- | --- | --- |
| **POS-01** | Tạo service request 08:00 | SC-07 gắn KH-07/TB-07, chưa hóa đơn |
| **POS-02** | Kiểm serial, entitlement 08:30 | VT-1 warranty, VT-2 chargeable; serial có bằng chứng |
| **POS-03** | Assign KTV-07, reserve hai VT | Reservation hợp lệ, không tự sinh cost consumption hoặc invoice |
| **POS-04** | Trưởng dịch vụ duyệt warranty, KH duyệt quote lúc 09:00 | Hai approval riêng, cùng version; quote 1.2M |
| **POS-05** | Release service order | Chỉ sau POS-04; có status change log |
| **POS-06** | Confirm work 10:00–12:00 | Labor 2h, cost 400k, không confirmation trùng |
| **POS-07** | Post material consumption | VT-1 cost 600k; VT-2 cost 300k, đúng order/stock |
| **POS-08** | Khách ký 12:10 | Hai VT và hai giờ được xác nhận |
| **POS-09** | Tạo billing request/invoice | Đúng billable 500k + 700k = 1.2M |
| **POS-10** | Đối chiếu FI/CO | Cost 1.3M, revenue 1.2M, loss 100k và no OEM claim |

**Quan sát:** các sự kiện 08:30, 09:00, 10:00, 12:10 đã cho là **thời gian nghiệp vụ**, không bảo đảm ERP system timestamp giống tuyệt đối trong một lần dựng lại test. Khi mô phỏng, lưu actual timestamp và xác minh **trật tự/điều kiện**; nếu hệ thống thật đã có chứng từ gốc, dùng chứng từ đó thay vì tự backdate theo bài.

### 11.2. Nhánh âm tính bắt buộc — khách chưa duyệt

Từ **trạng thái trước duyệt** ở 08:30, kiểm:

1. Service manager có thể đã approve phần warranty VT-1.
2. **Customer quote approval chưa có**; số quote vẫn 1.200.000 nhưng **chưa được khách chấp thuận**.
3. Thử **release order**: theo rule case, hệ thống/workflow phải **chặn hoặc giữ trạng thái chờ**, có lý do.
4. Thử tạo billing trực tiếp hoặc qua batch/API: **không được có invoice 1.200.000** và không FI-AR từ việc chưa được duyệt.
5. Kiểm reservation hai VT theo chính sách chờ, không tự chuyển chúng thành consumption.
6. Khi có approval hợp lệ trong một **test riêng**, chỉ xử lý tiếp theo trạng thái và chứng từ thực; không gộp kết quả từ nhánh HOLD vào nhánh chuẩn.

**Không tính lỗ 100.000 của nhánh HOLD như chi phí đã thực phát sinh**, vì nhánh này không có dữ kiện thực hiện sửa hoặc GI. Lỗ 100.000 thuộc **nhánh được thực hiện đầy đủ** của hồ sơ theo tình huống.

### 11.3. Kiểm thử lỗi thường gặp

| ID | Tình huống lỗi | Kết quả đúng/biện pháp kiểm |
| --- | --- | --- |
| **NEG-01** | Serial không khớp TB-07 | Không xác nhận entitlement; tìm thiết bị/serial đúng |
| **NEG-02** | Một serial khác có bảo hành nhưng không thuộc KH-07 | Kiểm quyền của khách/installed base trước khi miễn phí |
| **NEG-03** | Hệ thống đánh VT-2 cũng thuộc bảo hành | Phát hiện invoice thiếu 500k; sửa phân loại/quotation theo phê duyệt |
| **NEG-04** | VT-1 bị đưa vào invoice 600k | Phát hiện billed amount **1.800.000** nếu các dòng khác giữ nguyên; chặn/correct |
| **NEG-05** | Trưởng dịch vụ duyệt nhưng khách chưa duyệt | **HOLD**, không release và không billing |
| **NEG-06** | Khách duyệt giá nhưng manager chưa duyệt warranty | **HOLD**, không tự chuyển VT-1 thành thu phí |
| **NEG-07** | Đổi quote sau khi khách đã ký mà không reapprove | Chặn thay đổi hoặc yêu cầu duyệt lại đúng version |
| **NEG-08** | Reservation được ghi như goods issue | Phát hiện cost/tồn đổi trước khi thực sử dụng; kiểm material document |
| **NEG-09** | Labor confirmation bị post hai lần | Chi phí/giờ tăng sai, có hai business effects cùng source identity |
| **NEG-10** | Billing labor thành 3 giờ | Tính tiền 1.050.000 cho labor thay 700k; invoice tổng 1.550.000 — FAIL |
| **NEG-11** | Billing đúng 1.2M nhưng bỏ cost VT-1 | Cost report chỉ 700k, lợi nhuận giả +500k; cần bổ sung ghi nhận chi phí đúng |
| **NEG-12** | Hệ thống tự tạo khoản phải thu hãng 600k | Sai vì case không có manufacturer reimbursement; không tạo claim |
| **NEG-13** | Billing document có nhưng FI transfer lỗi | Không báo hoàn tất kế toán; kiểm accounting document/status |
| **NEG-14** | Request retry sau timeout tạo invoice hai lần | Kiểm event ID/reference, chỉ một effect billing hợp lệ |
| **NEG-15** | Khách ký chưa đủ hai vật tư/2h | Chưa đủ chứng cứ nghiệm thu; xử lý chứng từ thực, không tự ký thay |
| **NEG-16** | Hạch toán chi phí vào PS-07 thay vì SC-07 | Sai cost object và kết quả, phải xử lý bằng correction có reference |

Các lỗi kiểm thử **không phải dữ kiện đã xảy ra trong case**. Chúng là đầu vào âm tính hoặc fault injection của bộ SIT/UAT, cần dựng trên **bản sao dữ liệu riêng**, không cộng bút toán thử vào kết quả SC-07 chuẩn.

### 11.4. Idempotency và xử lý retry

Nếu mobile app/field service/middleware gửi lại một confirmation hoặc yêu cầu billing sau timeout, cần kiểm:

~~~text
Identity của business event = source system + event ID + service order/item
                              + event type + version (theo interface contract)

Một event confirmation của 2 giờ:
  retry cùng event ID -> không được ghi thêm 2 giờ.

Một event material GI cho VT-1:
  retry cùng event ID -> không được giảm tồn và ghi cost 600.000 lần hai.

Một event billing SC-07 đã post:
  retry cùng event ID -> không được tạo thêm invoice 1.200.000.

Event điều chỉnh hợp lệ:
  dùng identity/reference của nghiệp vụ correction, không giả là retry cũ.
~~~

Không mặc định SAP có cơ chế chống trùng cho mọi API/IDoc. Nếu ứng dụng đích báo timeout, **query document theo external/business reference trước khi retry**. Kết quả PASS được đo ở actual documents và FI/CO, không chỉ message status “Success”.

## 12. Cách nhận diện sai lệch và xử lý mà không phá dấu vết

### 12.1. Hóa đơn quá cao do đưa VT-1 vào phần thu khách

Nếu hệ thống tính cả **600.000 của VT-1** như billable trong khi vẫn tính VT-2 500k và công 700k:

- Invoice tính sai = **600.000 + 500.000 + 700.000 = 1.800.000**.
- Phần thu thừa = **600.000**; cần chặn ngay trước billing nếu chưa post.
- Nếu đã billing/FI-post, dùng **billing cancellation/credit memo phù hợp theo policy và pháp lý**, giữ reference đến billing gốc; không xóa cost VT-1 600k hoặc giả vờ nó không được dùng.
- Đối chiếu AR/revenue/tax status, không làm thay đổi vật tư thực tế chỉ để sửa đơn giá.

### 12.2. Hóa đơn đúng nhưng chi phí báo cáo thiếu

Nếu billing = **1.200.000** nhưng cost report chỉ thấy VT-2 **300.000** và labor **400.000**, lãi giả = 1.200.000 − 700.000 = **+500.000**. So với lỗ đúng **−100.000**, chênh kết quả **+600.000**. Kiểm:

- VT-1 đã reservation nhưng chưa **material GI** hoặc GI post nhầm cost object?
- Có cost element/valuation/mapping bỏ VT-1 khỏi order cost report?
- Có WIP/settlement hoặc account assignment chuyển 600k sang nơi khác cần đối chiếu?
- Kho thực tế đã xuất đúng VT-1 theo ký nhận 12:10 nhưng chứng từ SAP thiếu không?
- Có duplicate/return/reversal cần net không?

Nếu nguyên nhân là thiếu actual consumption, xử lý qua **đường chứng từ MM/service order hợp lệ** trong kỳ và quyền cho phép; **không tự post FI journal 600k chỉ để làm báo cáo lỗ** mà không xác định tình trạng kho và cost object.

### 12.3. Sai giờ công hoặc hóa đơn tạo trùng

- Nếu báo labor **3 giờ** ở đơn giá 350.000/giờ, phần labor sai tăng **350.000**, invoice thành **1.550.000**; nếu cost cùng bị tính 3 giờ, cost tăng **200.000**. Hai delta này khác bản chất.
- Nếu billing được tạo **hai lần 1.200.000** cho cùng completion, tổng hóa đơn sai **2.400.000**, cần phân biệt **duplicate** với hai đợt dịch vụ thực sự (case chỉ có một lần hoàn tất).
- Nếu chỉ **reservation 2 vật tư** mà chưa có GI, không lấy tồn đã giữ làm giá vốn; xác minh actual movement.
- Nếu đổi quote sau approval, kiểm **đúng quote version** trước khi phát hành invoice.

Mọi correction phải nối **original → cancellation/reversal/credit → final document**, giữ timestamps, reason, approval và bút toán tác động FI/CO. Không sửa trực tiếp SAP tables hay đổi dấu bút toán thủ công để che lỗi.

## 13. Bài tập thực hành theo SC-07

### 13.1. Đề bài

Sử dụng **duy nhất nhánh sửa chữa SC-07** với KH-07 và TB-07 ngày 14/07/2026. Các thông tin đã cho: 08:00 nhận yêu cầu; 08:30 xác minh số máy, giao KTV-07, giữ hai vật tư; 09:00 trưởng dịch vụ và khách lần lượt duyệt đúng phạm vi; KTV làm 10:00–12:00; 12:10 khách ký nhận hai vật tư và 2 giờ công. VT-1 thuộc bảo hành, cost **600.000**, khách trả **0**; VT-2 ngoài bảo hành, cost **300.000**, khách trả **500.000**; labor cost **200.000/giờ**, bill **350.000/giờ**. Không có khoản bồi hoàn hãng.

**Yêu cầu:**

1. Viết **bốn điều kiện kiểm soát** cần PASS trước khi lệnh sửa chữa được phát hành; điều kiện nào là hai xác nhận bắt buộc?
2. Tính **hóa đơn KH-07 phải trả** theo dòng VT-1/VT-2/labor; có được tính VT-1 theo giá vốn không?
3. Tính **chi phí thực**, kết quả lãi/lỗ chung và lãi/lỗ từng hạng mục. Giải thích vì sao hóa đơn đúng vẫn lỗ.
4. Nếu khách **chưa duyệt quote** nhưng manager đã duyệt VT-1, trạng thái release/billing phải ra sao? Có được dùng bảng chi phí nhánh chuẩn làm chi phí đã phát sinh của nhánh chờ không?
5. Từ chứng từ hệ thống, nêu ít nhất **sáu bằng chứng** để chứng minh quyền bảo hành, khối lượng sửa, invoice và FI/CO đều đúng.
6. Một report hiện invoice 1.200.000 và actual cost **700.000**. Kết luận bước nào có thể đã bị bỏ và kết quả kinh doanh đang được **thổi lên bao nhiêu**?
7. Nếu cùng event billing đã post mà sender timeout, vì sao không lập lại invoice mới ngay?

### 13.2. Đáp án tự đối chiếu

**Câu 1.** Các điều kiện chính: (i) **KH-07/TB-07 và serial thực được xác thực**; (ii) entitlement **VT-1 thuộc bảo hành, VT-2 ngoài bảo hành** được chứng minh; (iii) **trưởng dịch vụ duyệt phần bảo hành**; (iv) **KH-07 duyệt đúng bản dự toán 1.200.000**. Trong đó (iii) và (iv) là **hai phê duyệt độc lập bắt buộc** trước khi release.

**Câu 2.** VT-1 **0**, VT-2 **500.000**, labor **2 × 350.000 = 700.000**; invoice **1.200.000 đồng**. Không thu VT-1 **600.000** vì đó là **giá vốn bảo hành**, không phải khoản khách phải trả.

**Câu 3.** VT-1 cost **600.000**, VT-2 **300.000**, labor **2 × 200.000 = 400.000**, tổng **1.300.000**. Lãi/lỗ: VT-1 **−600.000**; VT-2 **+200.000**; labor **+300.000**; tổng **−100.000 đồng**. Không có OEM reimbursement bù phần bảo hành.

**Câu 4.** Lệnh ở trạng thái **HOLD/PENDING_APPROVAL**, **không release, không billing**. Reservation có thể được duy trì/giải phóng theo chính sách nhưng không tự xem như GI; **không cộng chi phí của nhánh sửa thành công** vào nhánh chưa có approval.

**Câu 5.** (1) SC-07 customer/equipment; (2) serial và warranty terms; (3) manager approval + quote acceptance 09:00; (4) reservation VT-1/VT-2; (5) material issue/consumption đúng hai VT; (6) confirmation KTV-07 **2 giờ**; (7) ký nhận **12:10**; (8) billing/price conditions **1.200.000**; (9) FI/CO cost **1.300.000**, revenue **1.200.000**, margin **−100.000**.

**Câu 6.** Có thể thiếu cost **VT-1 bảo hành 600.000** (hoặc nó đã post sang cost object khác/bị lọc khỏi báo cáo). Lợi nhuận hiển thị sai **+500.000**, trong khi đúng **−100.000**; bị **thổi lên 600.000**. Phải truy material document, cost assignment và report scope, không tự kết luận thiếu GI khi chưa kiểm.

**Câu 7.** Timeout không chứng minh SAP chưa post. Kiểm **source event ID, service order/billing reference, FI accounting status và queue**; retry cùng event phải **không tạo business effect thứ hai**. Duplicate invoice 1.200.000 là lỗi nghiêm trọng dù message thứ hai báo success.

## 14. Checklist bàn giao và tiêu chí nghiệm thu

### 14.1. Kiểm soát nghiệp vụ

- **Số máy:** có serial thật, đối chiếu với thiết bị TB-07 và customer KH-07; không đánh đồng TB-07 với serial.
- **Entitlement:** vật tư VT-1 thuộc bảo hành, VT-2 ngoài bảo hành, labor tính theo dự toán; không tự mở rộng quyền lợi.
- **Hai phê duyệt:** manager xác nhận bảo hành và KH-07 chấp thuận quote **1.200.000 lúc 09:00**, cùng bản dự toán.
- **Gate:** thiếu một approval thì giữ **HOLD**, không release và không billing.
- **Lịch:** 08:00 request; 08:30 assign/reserve; 10:00–12:00 KTV-07 làm; 12:10 ký nhận; không lẫn timestamps của các nghiệp vụ khác.
- **Vật tư:** reservation khác goods issue; đủ hai dòng vật tư/actual consumption, không ghi trùng.
- **Công sửa:** actual 2 giờ, labor cost 400.000 và giá billable 700.000.

### 14.2. Kiểm soát FI/CO và nghiệm thu

- **Hóa đơn:** phần KH-07 trả **500.000 VT-2 + 700.000 labor = 1.200.000**; **VT-1 = 0 billable**.
- **Giá vốn:** **600.000 VT-1 + 300.000 VT-2 + 400.000 labor = 1.300.000**, đủ actual cost và đúng cost object.
- **Margin:** **−100.000 đồng**, không có manufacturer claim/reimbursement; không xóa lỗ bằng cách bỏ chi phí bảo hành.
- **Billing/FI:** invoice và accounting status có thể truy, AR/revenue đối chiếu đúng theo thiết kế; không suy rằng invoice đã thanh toán.
- **Audit:** serial evidence, approver/quote version, reservation, material docs, labor confirmation, ký nhận, invoice/FI, snapshots và người xác nhận.
- **Hồi quy:** nhánh chờ phê duyệt, mismatch serial, sai warranty classification, thừa giờ công, duplicate GI/billing và FI transfer failure đều có expected result.
- **Kết thúc:** chỉ ký PASS khi **cổng nghiệp vụ** và **cổng FI/CO** cùng đạt; ngoại lệ được ghi owner, tác động và biện pháp xử lý có tham chiếu.

**Tiêu chí hoàn thành bài học:** người học phải lần được **quyền bảo hành của TB-07 theo serial**, chặn release/billing nếu chưa đủ hai approval, chứng minh hai vật tư và hai giờ công đã được khách xác nhận, lập hóa đơn **đúng 1.200.000 đồng** cho KH-07, và đối chiếu đủ chi phí **1.300.000 đồng** để giải thích **lỗ 100.000 đồng** của SC-07 mà không trộn giao dịch với PS-07.

