# Workbook cấu hình cùng lý do, người xác nhận và ca kiểm thử

> **Chương:** Cấu hình nghiệp vụ  
> **Học phần:** ERP_IMPLEMENTATION — Lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Thiết kế workbook cấu hình ERP có cấu trúc rõ ràng, truy vết được từ yêu cầu đến giá trị cấu hình và kết quả kiểm thử.
2. Xác định các sheet, cột, mã định danh và quy tắc nhập liệu để nhiều nhóm cùng cập nhật mà không làm mất tính nhất quán.
3. Ghi được lý do nghiệp vụ, phạm vi áp dụng, nguồn chính sách, người xác nhận và người phê duyệt cho từng tham số.
4. Liên kết tham số với dependency, ca SIT/UAT, dữ liệu kiểm thử, bằng chứng và trạng thái release.
5. Quản lý phiên bản, thay đổi, ngoại lệ, giá trị theo môi trường và sign-off để workbook trở thành hồ sơ kiểm soát cấu hình.

## 2. Workbook cấu hình giải quyết vấn đề gì?

Trong dự án ERP, quyết định cấu hình thường nằm rải rác ở biên bản workshop, email, ticket, file mapping, ảnh chụp màn hình và ghi chú của chuyên gia. Khi tới SIT/UAT, nhóm kiểm thử khó biết giá trị nào đã được duyệt, ai xác nhận, áp dụng cho pháp nhân nào và phải kiểm thử trường hợp nào. Khi go-live hoặc kiểm toán, nhóm vận hành khó chứng minh cấu hình đang chạy đúng với quyết định thiết kế.

**Workbook cấu hình** là bộ bảng tính có cấu trúc để quản lý xuyên suốt các thông tin:

- Yêu cầu và quy trình TO-BE cần được hỗ trợ.
- Tham số, giá trị, kiểu dữ liệu, đơn vị tính và phạm vi hiệu lực.
- Lý do chọn giá trị, chính sách hoặc nguồn quyết định.
- Người đề xuất, người xác nhận nghiệp vụ, người phê duyệt và người cấu hình.
- Phụ thuộc giữa tham số, dữ liệu chủ, phân hệ và tích hợp.
- Ca kiểm thử, dữ liệu đầu vào, kết quả mong đợi, kết quả thực tế và bằng chứng.
- Giá trị theo môi trường, version, thay đổi và trạng thái triển khai.

Workbook không thay thế tài liệu quy trình, thiết kế giải pháp, công cụ quản lý source hoặc hệ thống ticket. Nó là **bản ghi có cấu trúc và điểm liên kết** để các tài liệu đó cùng tham chiếu một quyết định cấu hình.

### 2.1. Khi nào workbook được xem là có thể sử dụng?

Một tham số quan trọng chỉ được coi là sẵn sàng cấu hình khi có tối thiểu:

1. ID duy nhất và mô tả đủ rõ.
2. Quy trình/yêu cầu gốc và mục đích nghiệp vụ.
3. Giá trị, kiểu, đơn vị/cơ sở tính và phạm vi.
4. Lý do và nguồn chính sách hoặc quyết định.
5. Người chịu trách nhiệm nghiệp vụ và người xác nhận.
6. Dependency và ảnh hưởng tới các phân hệ khác.
7. Ca kiểm thử cùng expected result.
8. Trạng thái phê duyệt và version có hiệu lực.

Nếu thiếu một thông tin trọng yếu, ghi **OPEN / NEED CONFIRMATION**; không tự suy ra giá trị hoặc để nhóm kỹ thuật tự quyết thay chủ quy trình.

## 3. Nguyên tắc thiết kế workbook

### 3.1. Một dòng là một quyết định có phạm vi rõ

Đối với parameter register, mỗi dòng đại diện cho **một tham số tại một phạm vi áp dụng và một khoảng hiệu lực cụ thể**. Nếu ngưỡng PO khác theo pháp nhân, không ghi nhiều pháp nhân trong cùng một ô rồi để người cấu hình tự hiểu. Tạo dòng riêng hoặc bảng scope mapping có khóa liên kết rõ.

Ví dụ:

| Parameter ID | Scope | Value | Effective from |
|---|---|---:|---|
| P2P-APP-TH-01 | Legal entity C01 | 100.000.000 VND | 2027-01-01 |
| P2P-APP-TH-02 | Legal entity C02 | 150.000.000 VND | 2027-01-01 |

Không gộp giá trị của hai pháp nhân thành “C01/C02: 100/150 triệu” trong một dòng nếu workbook cần lọc, đối soát hoặc nạp dữ liệu tự động.

### 3.2. Phân biệt giá trị, lý do và quyết định

- **Value:** hệ thống cần nhận giá trị nào, theo kiểu và đơn vị nào.
- **Rationale:** vì sao giá trị đó phù hợp với quy trình hoặc kiểm soát.
- **Source:** chính sách, requirement, biên bản hoặc quy định làm căn cứ.
- **Decision:** ai đã chọn/phê duyệt phương án nào và khi nào.
- **Test evidence:** bằng chứng chứng minh hành vi thực tế đúng kỳ vọng.

Không dùng một ô “Notes” dài để trộn tất cả thông tin. Khi cần thay đổi, phải nhìn ra giá trị cũ, giá trị mới, lý do, người phê duyệt và ca kiểm thử bị ảnh hưởng.

### 3.3. Giữ workbook có thể lọc và kiểm tra

- Dùng một hàng tiêu đề, không merge cell trong vùng dữ liệu.
- Mỗi cột chỉ chứa một loại thông tin; ngày lưu dưới kiểu ngày, số dưới kiểu số.
- Dùng ID ổn định thay vì chỉ tham chiếu tên hiển thị.
- Dùng danh sách giá trị cho status, module, scope type, priority và test result.
- Không xóa dòng đã được duyệt; đánh dấu retired/superseded và liên kết phiên bản thay thế.
- Không dùng màu sắc làm thông tin duy nhất; status phải có chữ.
- Không lưu password, token, private key hoặc dữ liệu cá nhân không cần thiết trong workbook.
- Ghi rõ đơn vị tiền, phần trăm, cơ sở tính và múi giờ khi có liên quan.

## 4. Cấu trúc workbook đề xuất

Một workbook thực dụng có thể gồm các sheet sau. Tên sheet có thể rút gọn theo giới hạn của công cụ, nhưng ý nghĩa và ID cần được giữ nhất quán.

| Sheet | Mục đích | Ai thường cập nhật |
|---|---|---|
| **00_ReadMe_Control** | Hướng dẫn, phạm vi, owner, version, quy ước và lịch sử phát hành workbook | Workbook Owner/PMO |
| **01_Process_Scope** | Phạm vi pháp nhân, phân hệ, quy trình, bước TO-BE và requirement | Process Owner/Business Analyst |
| **02_Parameter_Register** | Danh mục tham số và giá trị được đề xuất/duyệt | Configuration Lead + Process Owner |
| **03_Decision_Log** | Lý do, phương án, người xác nhận, quyết định và ngày hiệu lực | Business Analyst/Decision Owner |
| **04_Roles_RACI** | Người đề xuất, xác nhận, phê duyệt, cấu hình, kiểm thử và vận hành | PMO/Process Owner |
| **05_Dependencies** | Quan hệ phụ thuộc giữa tham số, master data, role, module và API | Solution Architect/Integration Lead |
| **06_Test_Matrix** | SIT/UAT, boundary, negative, scope và expected result | Test Lead/Key User |
| **07_Environment_Values** | Giá trị business baseline và override được phép theo môi trường | Configuration Lead/Release Lead |
| **08_Exceptions_Changes** | Ngoại lệ, change request, thay đổi khẩn và tác động | Change Manager/Owner |
| **09_Evidence_Defects** | Link bằng chứng, defect, kết quả retest và trạng thái đóng | Test Lead/PMO |
| **10_Signoff** | Xác nhận nghiệp vụ, kiểm soát, kỹ thuật, release và vận hành | Process Owner/Change Authority |

Không bắt buộc mỗi dự án phải dùng đúng 11 sheet. Dự án nhỏ có thể gộp sheet nếu vẫn giữ được các trường bắt buộc và truy vết. Dự án nhiều pháp nhân, nhiều quy trình hoặc nhiều môi trường thường cần tách rõ để tránh một sheet quá rộng và khó quản trị.

## 5. Sheet 00 — ReadMe và kiểm soát workbook

Sheet đầu tiên cho người dùng biết workbook nào đang được sử dụng, phạm vi và quy tắc cập nhật.

| Trường | Ví dụ | Ý nghĩa |
|---|---|---|
| Workbook ID | ERP-CFG-WB-001 | Mã hồ sơ duy nhất |
| Workbook title | Cấu hình P2P/O2C/Inventory/Finance | Phạm vi nội dung |
| Module/project | ERP_IMPLEMENTATION / An Phú ERP | Dự án/học phần |
| Workbook version | 1.2.0 | Version của workbook |
| Baseline ID | CFG-BASE-2027-01 | Mốc cấu hình được duyệt |
| Owner | Configuration Manager | Người chịu trách nhiệm |
| Business sponsor | ERP Program Sponsor | Người bảo trợ/phê duyệt cấp dự án |
| Scope | C01, WH-HN, WH-BD; P2P/O2C/Inventory/Finance | Đơn vị và quy trình áp dụng |
| Status | Draft / In Review / Approved / Superseded | Trạng thái |
| Effective date | 2027-01-01 | Ngày hiệu lực baseline |
| Last reviewed | 2026-12-15 | Ngày rà soát gần nhất |
| Source repository | Link đến nơi lưu hồ sơ chuẩn | Nguồn chuẩn và quyền truy cập |

### 5.1. Quy ước nhập liệu

Đặt ngay trên sheet ReadMe:

- Ngày theo định dạng thống nhất, ví dụ YYYY-MM-DD.
- Tiền tệ ghi mã ISO hoặc mã tiền tệ được dự án thống nhất; không chỉ ghi dấu đô la.
- Phần trăm lưu dạng số, ví dụ 0,01 tương ứng 1%, và định dạng hiển thị nhất quán.
- Boolean chỉ dùng một bộ giá trị, ví dụ TRUE/FALSE hoặc Yes/No.
- Status chỉ chọn từ danh sách đã thống nhất.
- Mọi thay đổi sau phê duyệt phải có Change ID và không ghi đè lịch sử.
- Link evidence phải dẫn tới nguồn có quyền truy cập và tên file/version rõ ràng.

### 5.2. Các trạng thái chuẩn

| Status | Ý nghĩa |
|---|---|
| **Draft** | Đang soạn, chưa gửi xác nhận |
| **Needs clarification** | Thiếu dữ kiện hoặc quyết định |
| **In review** | Đã gửi owner/approver rà soát |
| **Approved** | Đã được người có thẩm quyền phê duyệt |
| **Configured** | Đã cấu hình trên môi trường được chỉ định |
| **Tested** | Ca kiểm thử bắt buộc đã chạy và đạt |
| **Released** | Đã triển khai theo release được duyệt |
| **Rejected** | Không chấp nhận, có lý do |
| **Retired** | Không còn hiệu lực, giữ lại để truy vết |
| **Superseded** | Được thay bằng ID/version mới |

Không dùng một status chung cho mọi khía cạnh nếu nó gây nhầm lẫn. Trạng thái phê duyệt, trạng thái cấu hình và trạng thái test có thể được lưu ở các cột riêng.

## 6. Sheet 01 — Process scope và requirement mapping

Sheet này liên kết cấu hình với quy trình TO-BE, tránh việc workbook chỉ liệt kê các con số mà không nói chúng hỗ trợ bước nghiệp vụ nào.

### 6.1. Các cột đề xuất

| Cột | Nội dung |
|---|---|
| Process ID | Mã quy trình, ví dụ P2P |
| Process name | Tên quy trình |
| Subprocess ID | Mã nhánh, ví dụ P2P-AP-MATCH |
| Step ID | Mã bước TO-BE |
| Step description | Mô tả đầu vào, thao tác, đầu ra và ngoại lệ |
| Requirement ID | Mã yêu cầu nghiệp vụ |
| Legal entity/site | Pháp nhân, business unit, kho hoặc địa điểm |
| Process owner | Chủ quy trình |
| Criticality | Critical / High / Medium / Low |
| In-scope release | Release/wave áp dụng |
| Related parameter IDs | Danh sách ID tham số liên quan |

### 6.2. Ví dụ liên kết

| Process ID | Step ID | Bước TO-BE | Requirement ID | Parameter IDs |
|---|---|---|---|---|
| P2P | P2P-APP-01 | Duyệt PO theo hạn mức và pháp nhân | REQ-P2P-004 | P2P-APP-TH-01 |
| P2P | P2P-MATCH-03 | Đối chiếu invoice với PO/GR | REQ-AP-009 | P2P-MATCH-01, P2P-MATCH-02 |
| O2C | O2C-CREDIT-02 | Kiểm tra exposure trước khi release đơn | REQ-AR-006 | O2C-CREDIT-01 |
| INV | INV-TRANSFER-04 | Xác nhận nhận hàng điều chuyển | REQ-INV-012 | INV-TRANSFER-01 |
| FIN | FIN-PERIOD-02 | Chặn posting vào kỳ đã đóng | REQ-GL-003 | FIN-PERIOD-01 |

Một requirement có thể cần nhiều tham số; một tham số cũng có thể hỗ trợ nhiều bước. Dùng ID liên kết thay vì chép lại mô tả ở mọi sheet.

## 7. Sheet 02 — Parameter Register

Đây là sheet trọng tâm. Mỗi dòng phải đủ thông tin để người đọc hiểu **tham số nào được cấu hình, vì sao, ở đâu, ai xác nhận và kiểm thử bằng cách nào**.

### 7.1. Bộ cột khuyến nghị

| Nhóm | Cột | Ý nghĩa |
|---|---|---|
| Định danh | Parameter ID | Mã duy nhất, không đổi khi sửa mô tả |
| Định danh | Parameter name | Tên nghiệp vụ dễ hiểu |
| Định danh | ERP object/field | Tên màn hình, object hoặc technical field đã xác minh |
| Phân loại | Process/module | P2P, O2C, Inventory, AP, AR, GL |
| Phân loại | Parameter type | Threshold, tolerance, flag, lookup, workflow, date, rate… |
| Mục đích | Business purpose | Hành vi hệ thống cần điều khiển |
| Mục đích | Rationale | Lý do chọn giá trị và lợi ích/kiểm soát |
| Giá trị | Data type | Integer, decimal, boolean, date, text, lookup |
| Giá trị | Value | Giá trị được đề xuất hoặc phê duyệt |
| Giá trị | Unit/basis | VND, %, ngày, số lượng, trước/sau thuế, trên dòng/tổng chứng từ |
| Phạm vi | Scope type | Global, legal entity, BU, site, warehouse, transaction type |
| Phạm vi | Scope ID | Mã phạm vi cụ thể |
| Hiệu lực | Effective from/to | Khoảng thời gian có hiệu lực |
| Căn cứ | Requirement ID | Yêu cầu gốc |
| Căn cứ | Policy/source ID | Chính sách, biên bản hoặc nguồn pháp lý |
| Trách nhiệm | Business owner | Người chịu trách nhiệm nội dung |
| Trách nhiệm | Confirmer | Người xác nhận giá trị và lý do |
| Trách nhiệm | Approver | Người phê duyệt theo thẩm quyền |
| Trách nhiệm | Configurator | Người thực hiện cấu hình |
| Phụ thuộc | Dependency IDs | Tham số, role, master data hoặc API liên quan |
| Kiểm thử | Test case IDs | Các ca kiểm thử bắt buộc |
| Kiểm thử | Expected behavior | Hành vi phải xảy ra |
| Trạng thái | Approval/config/test status | Trạng thái từng giai đoạn |
| Phiên bản | Baseline/version | Version chứa quyết định |
| Thay đổi | Change ID/previous value | Liên kết thay đổi và giá trị trước |
| Bằng chứng | Evidence link | Biên bản, test result, ảnh/log hoặc ticket |

Không phải mọi ERP đều cho phép người dùng cấu hình trực tiếp một technical field. Cột ERP object/field chỉ điền sau khi Solution Architect hoặc Configuration Lead xác minh tên và khả năng sản phẩm; không suy đoán tên field từ cách gọi nghiệp vụ.

### 7.2. Ví dụ Parameter Register

| Parameter ID | Process | Parameter | Value/type | Scope | Rationale | Confirmer/owner | Test IDs |
|---|---|---|---|---|---|---|---|
| P2P-APP-TH-01 | P2P | Ngưỡng PO cần duyệt quản lý | 100.000.000 / VND | C01 | Giao dịch từ ngưỡng này cần người có thẩm quyền kiểm tra | Procurement Owner | P2P-T-01, 02, 03 |
| P2P-MATCH-PR-01 | P2P/AP | Dung sai đơn giá invoice | 0,01 / % | PO hàng hóa C01 | Chênh trên 1% cần review độc lập | AP Owner/Controller | AP-T-04, 05, 06 |
| INV-REC-TOL-01 | Inventory | Dung sai nhận hàng | 0,02 / % | Nhóm nguyên vật liệu | Cho phép sai lệch nhỏ theo chính sách nhận hàng | Warehouse Owner | INV-T-02, 03 |
| O2C-CREDIT-01 | O2C/AR | Hạn mức tín dụng mẫu | 500.000.000 / VND | Customer class B2B | Giới hạn exposure theo chính sách tín dụng | Credit Controller | O2C-T-01, 02, 03 |
| INV-NEG-01 | Inventory | Cho phép tồn âm | FALSE / Boolean | WH-HN, WH-BD | Tránh xuất hàng vượt tồn khả dụng | Inventory Controller | INV-T-05 |
| FIN-PER-01 | GL | Cho phép posting vào kỳ đóng | FALSE / Boolean | Ledger C01 | Bảo vệ kỳ kế toán sau khi đóng | Controller | FIN-T-01, 02 |

Các giá trị trên là **ví dụ học tập**, không phải mặc định nên dùng cho doanh nghiệp. Workbook thật phải có source/policy, effective date, người xác nhận và chữ ký phê duyệt.

### 7.3. Cách viết lý do cấu hình đủ tốt

Một rationale có thể kiểm chứng nên theo cấu trúc:

**Bối cảnh → rủi ro/mục tiêu → lý do chọn giá trị → phạm vi → hành vi mong đợi.**

Ví dụ:

> C01 yêu cầu giao dịch mua hàng hóa từ 100 triệu VND phải có quản lý duyệt để tăng kiểm soát ngân sách. Ngưỡng được xác nhận theo Approval Matrix phiên bản FIN-POL-07, áp dụng trên tổng giá trị PO trước thuế theo VND. PO dưới ngưỡng đi theo cấp duyệt của Buyer Manager; PO từ ngưỡng trở lên phải có thêm cấp Department Head. Người tạo không được tự duyệt giao dịch của mình. Áp dụng từ ngày 01/01/2027.

Rationale yếu như “theo yêu cầu khách hàng”, “theo best practice” hoặc “vendor khuyến nghị” chưa đủ. Cần tên người/đơn vị xác nhận, nguồn, ngày và điều kiện áp dụng.

### 7.4. Các giá trị không rõ phải được giữ ở trạng thái mở

Nếu workshop chưa chốt cơ sở tính ngưỡng PO, ghi:

| Field | Giá trị |
|---|---|
| Parameter ID | P2P-APP-TH-01 |
| Proposed value | 100.000.000 VND |
| Open question | Tính trên từng dòng hay tổng PO? Trước hay sau thuế? |
| Owner | Procurement Owner |
| Confirmer | Finance Controller |
| Status | NEEDS CLARIFICATION |
| Required by | Trước SIT cycle 1 |

Không cho phép configurator chọn một cơ sở tính rồi chuyển trạng thái sang Approved mà không có quyết định.

## 8. Sheet 03 — Decision Log

Decision Log lưu **quá trình chọn phương án**, đặc biệt khi có nhiều lựa chọn hợp lý hoặc khác biệt giữa các pháp nhân.

### 8.1. Các cột đề xuất

| Cột | Ý nghĩa |
|---|---|
| Decision ID | Mã quyết định duy nhất |
| Related Parameter IDs | Tham số bị ảnh hưởng |
| Question/problem | Vấn đề cần quyết định |
| Options considered | Các phương án đã xem xét |
| Decision | Phương án được chọn |
| Rationale | Lý do, bằng chứng và trade-off |
| Scope | Pháp nhân/quy trình/đơn vị áp dụng |
| Business confirmer | Người xác nhận nghiệp vụ |
| Control/legal confirmer | Người xác nhận Finance/Legal/Security nếu liên quan |
| Approver | Người có thẩm quyền phê duyệt |
| Decision date/effective date | Ngày quyết định và ngày hiệu lực |
| Conditions/limitations | Điều kiện hoặc giới hạn |
| Evidence | Link biên bản/chính sách |
| Status | Proposed, approved, rejected, superseded |

### 8.2. Ví dụ quyết định

| Decision ID | Question | Options | Decision | Confirmer/approver |
|---|---|---|---|---|
| DEC-P2P-014 | Dung sai invoice tính theo dòng hay tổng chứng từ? | Theo dòng; theo tổng invoice; theo cả hai lớp | Theo từng dòng cho price variance và tổng invoice cho amount control | AP Owner xác nhận; Controller phê duyệt |
| DEC-INV-006 | Điều chuyển kho có dùng in-transit không? | Một bước; hai bước xuất/nhận | Hai bước vì hai kho có người chịu trách nhiệm độc lập | Warehouse Owner xác nhận; Supply Chain Head duyệt |
| DEC-GL-009 | Có cho posting hồi tố vào kỳ đóng? | Cho phép; chặn; ngoại lệ có phê duyệt | Chặn mặc định; ngoại lệ cần Controller duyệt và audit | Controller xác nhận/phê duyệt |

### 8.3. Ghi nhận phương án bị từ chối

Không chỉ lưu phương án được chọn. Ghi cả phương án đã cân nhắc và lý do loại bỏ khi quyết định có tác động lớn. Điều này giúp dự án hiểu vì sao không chọn một cấu hình đơn giản hơn và tránh mở lại cùng tranh luận ở wave sau.

Nếu quyết định thay đổi, tạo Decision ID mới hoặc version mới theo quy ước; liên kết quyết định cũ với trạng thái superseded. Không xóa lịch sử phê duyệt.

## 9. Sheet 04 — Roles và RACI

Workbook cần phân biệt **người đề xuất**, **người xác nhận nghiệp vụ**, **người phê duyệt**, **người cấu hình**, **người kiểm thử** và **người vận hành**. Một người có thể kiêm nhiều vai trò, nhưng các quyết định có rủi ro cần được kiểm tra SoD.

### 9.1. Ma trận trách nhiệm mẫu

| Hoạt động | Process Owner | Finance/Control | Config Lead | Test Lead/Key User | Change Authority |
|---|---|---|---|---|---|
| Đề xuất giá trị nghiệp vụ | A/R | C | C | C | I |
| Xác nhận chính sách và cơ sở tính | C | A/R khi thuộc tài chính/kiểm soát | I | C | I |
| Xác nhận scope địa phương | A/R | C | C | I | I |
| Thực hiện cấu hình | I | C | A/R | I | I |
| Thiết kế và chạy test | C | C | C | A/R | I |
| Chấp nhận kết quả UAT | A | C | I | R | I |
| Phê duyệt thay đổi baseline | C | C | R chuẩn bị | C | A |
| Promote PROD | I | I | R theo runbook | C | A theo quy trình release |

RACI trên là mẫu. Mỗi dự án phải xác định một Accountable cho từng hoạt động và người có thẩm quyền theo chính sách. Không mặc định Configuration Lead có quyền quyết định chính sách chỉ vì người đó thao tác hệ thống.

### 9.2. Cột trách nhiệm trong Parameter Register

Nên có tối thiểu các cột riêng:

- **Proposed by:** người đề xuất.
- **Business owner:** người chịu trách nhiệm nghiệp vụ.
- **Confirmer:** người xác nhận nội dung, cơ sở và phạm vi.
- **Approver:** người phê duyệt theo thẩm quyền.
- **Configured by:** người thực hiện cấu hình.
- **Tested by:** người chạy hoặc điều phối test.
- **Accepted by:** người ký chấp nhận kết quả.

Không thay tất cả bằng một cột “Owner”. Khi xảy ra sai lệch, phải xác định được ai quyết định, ai thao tác và ai kiểm chứng.

## 10. Sheet 05 — Dependencies

Sheet này thể hiện quan hệ giữa tham số và các đối tượng cần có trước khi cấu hình hoặc kiểm thử.

### 10.1. Các loại dependency

| Loại | Ví dụ | Câu hỏi cần xác minh |
|---|---|---|
| **Organization** | Legal entity, BU, ledger, warehouse | Phạm vi tổ chức đã tồn tại và đúng quan hệ chưa? |
| **Master/reference data** | Supplier, customer, item, UoM, tax code | Dữ liệu đã được duyệt, mapping và ngày hiệu lực chưa? |
| **Security/role** | Buyer, AP, Approver, Warehouse Clerk | Role, data scope và SoD đã sẵn sàng chưa? |
| **Process/workflow** | PR approval, invoice exception, credit hold | Workflow có điều kiện và người nhận đúng không? |
| **Module/feature** | Procurement, Inventory, AR, Cash Management | Module/feature có trong phạm vi và được bật không? |
| **Integration/API** | WMS receiving, bank statement, tax service | Contract, endpoint, auth và retry đã kiểm tra chưa? |
| **Accounting** | Chart, account mapping, period, currency | Bút toán và kỳ kế toán đã được Finance xác nhận chưa? |
| **Release/environment** | Package, platform version, endpoint | Môi trường đích có đúng version và dependency không? |

### 10.2. Các cột của Dependencies sheet

| Cột | Nội dung |
|---|---|
| Dependency ID | Mã duy nhất |
| Dependent Parameter ID | Tham số cần dependency |
| Dependency type | Organization, data, role, workflow, module, API… |
| Dependency object/ID | Đối tượng hoặc ID cụ thể |
| Required state/version | Trạng thái/version cần có |
| Sequence/relationship | Must exist before, deploy before, tested with |
| Dependency owner | Người chịu trách nhiệm |
| Status | Open, ready, blocked, verified |
| Evidence/test ID | Bằng chứng xác nhận |
| Impact if missing | Hành vi lỗi hoặc rủi ro |

### 10.3. Ví dụ dependency

| Dependency ID | Parameter ID | Dependency | Quan hệ | Owner | Status |
|---|---|---|---|---|---|
| DEP-001 | P2P-APP-TH-01 | Approval hierarchy C01 | Phải có trước test duyệt PO | Procurement Owner | Open |
| DEP-002 | P2P-MATCH-PR-01 | Supplier site + PO + GR | Phải có trước invoice matching | AP/Data Steward | Open |
| DEP-003 | INV-NEG-01 | Warehouse WH-HN/WH-BD + on-hand | Phải có trước test xuất kho | Inventory Owner | Open |
| DEP-004 | FIN-PER-01 | Ledger C01 + period calendar | Phải có trước test posting | Controller | Open |
| DEP-005 | O2C-CREDIT-01 | AR opening balance + customer credit profile | Phải nạp/đối soát trước credit test | AR Owner | Open |

Một dependency chỉ chuyển sang Verified khi có bằng chứng. Không đánh dấu Ready chỉ vì nhóm phụ trách nói đã cấu hình; phải xác nhận trong môi trường và version có liên quan.

## 11. Sheet 06 — Test Matrix

Test Matrix biến quyết định cấu hình thành ca kiểm thử có thể chạy lại. Mỗi tham số trọng yếu cần ít nhất một positive test và các negative/boundary/scope test phù hợp.

### 11.1. Các cột cần có

| Cột | Ý nghĩa |
|---|---|
| Test ID | Mã duy nhất |
| Parameter ID | Tham số được kiểm chứng |
| Requirement/Step ID | Yêu cầu và bước quy trình |
| Test type | Positive, negative, boundary, scope, effective date, E2E |
| Environment | SIT/UAT/PRE-PROD |
| Precondition | Role, dữ liệu, trạng thái, version và dependency |
| Input | Giá trị/giao dịch thử |
| Steps | Các thao tác cần thực hiện |
| Expected result | Hành vi mong đợi, có thể quan sát |
| Actual result | Hành vi thực tế |
| Result | Not Run, Pass, Fail, Blocked, Retest |
| Defect ID | Mã lỗi nếu không đạt |
| Evidence link | Log, screenshot, report, transaction ID |
| Tester | Người thực hiện |
| Business witness/acceptor | Người xác nhận nghiệp vụ |
| Execution date | Ngày chạy và version cấu hình |

### 11.2. Thiết kế test theo biên

Nếu ngưỡng PO là 100.000.000 VND, tối thiểu thử:

- 99.999.999 VND: dưới ngưỡng.
- 100.000.000 VND: đúng ngưỡng.
- 100.000.001 VND: vượt ngưỡng.

Cần xác định chính sách dùng dấu lớn hơn hay lớn hơn/bằng; không để người kiểm thử tự suy luận. Đồng thời thử tổng PO nhiều dòng, thuế, ngoại tệ và PO sửa đổi nếu chúng ảnh hưởng cơ sở tính.

### 11.3. Ví dụ Test Matrix cho P2P

| Test ID | Parameter ID | Type | Input | Expected result |
|---|---|---|---:|---|
| P2P-T-01 | P2P-APP-TH-01 | Boundary | 99.999.999 VND | Không phát sinh cấp duyệt bổ sung theo ngưỡng 100 triệu |
| P2P-T-02 | P2P-APP-TH-01 | Boundary | 100.000.000 VND | Áp dụng đúng quy tắc tại ngưỡng, theo policy đã duyệt |
| P2P-T-03 | P2P-APP-TH-01 | Boundary | 100.000.001 VND | Chuyển cấp duyệt bổ sung |
| AP-T-04 | P2P-MATCH-PR-01 | Positive | Invoice lệch 0,5% | Xử lý trong dung sai theo policy |
| AP-T-05 | P2P-MATCH-PR-01 | Boundary | Invoice lệch đúng 1,0% | Hành vi đúng dấu biên đã duyệt |
| AP-T-06 | P2P-MATCH-PR-01 | Negative | Invoice lệch 1,1% | Vào exception/approval; không tự ghi AP trái chính sách |

### 11.4. Test phải kiểm chứng cả hành vi và dữ liệu

Expected result không nên chỉ viết “thành công” hoặc “bị lỗi”. Cần ghi:

- Trạng thái chứng từ sau thao tác.
- Người nhận task/phê duyệt.
- Giá trị hoặc tài khoản được tính.
- Dữ liệu được ghi hoặc không được ghi.
- Log/audit trail được tạo.
- Hàng đợi ngoại lệ và thông báo.
- Bút toán hoặc tồn kho liên quan.

Ví dụ khi invoice vượt tolerance, kết quả mong đợi phải chỉ rõ invoice ở trạng thái nào, ai nhận duyệt, AP có được post hay chưa và có log về chênh lệch không.

## 12. Sheet 07 — Environment Values

Workbook cần phân biệt **business baseline** và **giá trị kỹ thuật theo môi trường**. Không để người dùng hiểu rằng tất cả giá trị trong PROD phải giống hệt DEV hoặc UAT.

### 12.1. Cấu trúc sheet

| Cột | Ý nghĩa |
|---|---|
| Parameter ID | Tham chiếu Parameter Register |
| Environment | DEV, SIT, UAT, PRE-PROD, PROD |
| Business value | Giá trị nghiệp vụ cần duy trì |
| Environment override | Giá trị riêng được phép |
| Override reason | Lý do khác baseline |
| Secret reference | Tên tham chiếu vault, không ghi secret |
| Endpoint/tenant | URL hoặc tenant identifier không chứa credential |
| Configured by/date | Người cấu hình và thời điểm |
| Compared to baseline | Match, expected difference, unexpected drift |
| Evidence | Snapshot/export/compare result |
| Approval/change ID | Phê duyệt nếu có khác biệt |

### 12.2. Ví dụ phân biệt giá trị

| Parameter | DEV | SIT | UAT | PROD | Phân loại |
|---|---|---|---|---|---|
| P2P-APP-TH-01 — ngưỡng duyệt PO | 100 triệu | 100 triệu | 100 triệu | 100 triệu | Business baseline |
| WMS endpoint | Sandbox DEV | SIT endpoint | UAT endpoint | Production endpoint | Environment-specific |
| Notification mailbox | dev-test mailbox | sit-test mailbox | uat-test mailbox | mailbox vận hành | Environment-specific |
| AP workflow rule | Baseline 2.4 | Baseline 2.4 | Baseline 2.4 | Baseline 2.4 | Business configuration |
| API credential | Vault ref DEV | Vault ref SIT | Vault ref UAT | Vault ref PROD | Secret reference |

Các giá trị endpoint và mailbox chỉ là mô tả minh họa; workbook thật phải dùng endpoint đã được Integration Owner xác nhận. Không lưu token/password/private key trong ô hoặc file đính kèm.

### 12.3. So sánh và xử lý drift

Trước mỗi lần promote:

1. Export/snapshot cấu hình hiện tại của môi trường đích nếu nền tảng hỗ trợ.
2. So sánh với baseline và danh sách override được duyệt.
3. Phân loại khác biệt thành expected hoặc unexpected.
4. Điều tra thay đổi trực tiếp, hotfix hoặc refresh môi trường.
5. Phê duyệt cách xử lý; không tự ghi đè giá trị PROD chưa hiểu rõ.
6. Cập nhật baseline, decision/change log và bằng chứng sau khi xử lý.

Workbook phải lưu **khác biệt có chủ đích**, không che giấu drift. Endpoint khác nhau giữa môi trường là expected; ngưỡng duyệt khác UAT/PROD ngoài phê duyệt là unexpected.

## 13. Sheet 08 — Exceptions và Change Register

Sheet này theo dõi các yêu cầu khác chuẩn, thay đổi sau khi đã duyệt và quyết định tạm thời.

### 13.1. Phân biệt exception và change

- **Exception:** cho phép áp dụng một quy tắc khác trong phạm vi cụ thể, có căn cứ, người duyệt và thời hạn.
- **Change request:** thay đổi giá trị, logic, scope hoặc baseline đã được phê duyệt.
- **Emergency change:** thay đổi khẩn để khắc phục sự cố hoặc rủi ro vận hành, cần hậu kiểm theo quy trình.
- **Deviation:** khác biệt thực tế so với baseline, chưa chắc đã được phê duyệt.

Không gọi một deviation là exception đã duyệt. Nếu phát hiện PROD có giá trị khác workbook mà không có Change ID, cần điều tra và xử lý như sai lệch cấu hình.

### 13.2. Các cột đề xuất

| Cột | Nội dung |
|---|---|
| Change/Exception ID | Mã duy nhất |
| Type | Exception, CR, Emergency, Deviation |
| Related Parameter IDs | Tham số liên quan |
| Current value/baseline | Giá trị hiện tại |
| Proposed value | Giá trị đề xuất |
| Reason/source | Lý do và căn cứ |
| Scope/effective period | Phạm vi và thời hạn |
| Impact assessment | Tác động tới quy trình, dữ liệu, role, tích hợp, báo cáo |
| Risk/compensating control | Rủi ro và kiểm soát bù trừ |
| Owner/confirmer/approver | Người chịu trách nhiệm, xác nhận và phê duyệt |
| Test/regression IDs | Ca kiểm thử cần chạy |
| Release/version | Release đưa thay đổi vào |
| Decision/status | Proposed, approved, rejected, implemented, expired |
| Supersedes/expiry | Tham chiếu quyết định cũ hoặc ngày hết hạn |

### 13.3. Ví dụ change record

| Change ID | Parameter | Current | Proposed | Reason | Decision |
|---|---|---:|---:|---|---|
| CR-ERP-021 | P2P-APP-TH-01 | 100 triệu | 150 triệu | Chính sách hạn mức mới có hiệu lực từ kỳ sau | Chờ Controller và Procurement Owner xác nhận; chưa được cấu hình |
| EX-ERP-004 | INV-NEG-01 | FALSE | Không thay đổi | Một kho yêu cầu xử lý giao dịch gấp khi tồn chưa đồng bộ | Không cho phép tồn âm; thiết kế quy trình nhận/đối soát trước |

Giá trị proposed không đồng nghĩa đã được duyệt. Workbook phải giữ trạng thái rõ để người cấu hình không thực hiện thay đổi sớm.

## 14. Sheet 09 — Evidence và Defects

### 14.1. Evidence Register

Mỗi bằng chứng cần có:

- Evidence ID.
- Parameter/Test/Decision/Change ID liên quan.
- Loại bằng chứng: policy, meeting minutes, configuration snapshot, log, report, screenshot, UAT sign-off.
- Môi trường, version/baseline và ngày tạo.
- Người tạo, người xác nhận và kết quả.
- Link tới nơi lưu chuẩn, tên file và quyền truy cập.
- Trạng thái: valid, superseded, rejected, expired.

Ảnh chụp màn hình chỉ chứng minh một góc nhìn tại một thời điểm. Với tham số trọng yếu, nên kèm export, log hoặc transaction ID để có thể tái kiểm chứng hành vi.

### 14.2. Defect Register liên kết test

| Cột | Nội dung |
|---|---|
| Defect ID | Mã lỗi |
| Test ID | Ca test phát hiện |
| Parameter ID | Tham số liên quan |
| Severity | Critical/High/Medium/Low theo quy ước dự án |
| Description | Expected vs actual |
| Root cause | Cấu hình, dữ liệu, quyền, code, tích hợp hay test data |
| Owner | Người xử lý |
| Fix version/change ID | Bản sửa và thay đổi liên quan |
| Retest result | Kết quả kiểm thử lại |
| Regression scope | Những ca cần chạy lại |
| Closure approval | Người xác nhận đóng |

Không đóng defect chỉ vì đã sửa giá trị trong môi trường DEV. Cần chạy lại ca thất bại trên môi trường thích hợp và kiểm thử hồi quy những luồng phụ thuộc.

## 15. Sheet 10 — Sign-off

Sign-off phải cho thấy **đúng người đã xác nhận đúng phạm vi và đúng version**. Không dùng một chữ ký chung cho cả workbook nếu các nhóm chịu trách nhiệm khác nhau.

### 15.1. Các loại xác nhận

| Sign-off | Người ký | Nội dung xác nhận |
|---|---|---|
| Process design | Global/Local Process Owner | Quy trình TO-BE và scope đúng |
| Parameter decision | Business Owner | Giá trị, lý do, scope và ngày hiệu lực |
| Finance/control | Controller/Finance Control | Tài khoản, kỳ, thuế, tolerance, đối soát và SoD |
| Data | Data Owner/Steward | Master/reference data, mapping và chất lượng |
| Security | Security Owner | Role, data scope, SoD và quyền quản trị |
| Configuration | Configuration Lead | Cấu hình đúng baseline, version và môi trường |
| Test/UAT | Test Lead/Key User/Business Owner | Ca test đạt, ngoại lệ và bằng chứng đầy đủ |
| Release | Change Authority/Release Manager | Dependency, deployment, rollback và go/no-go |
| Operations | Service Owner | Monitoring, runbook, known issue, support và ownership |

### 15.2. Các cột Sign-off Register

| Cột | Nội dung |
|---|---|
| Signoff ID | Mã duy nhất |
| Scope | Quy trình, pháp nhân, phân hệ và release |
| Baseline/workbook version | Version được xác nhận |
| Signoff type | Process, parameter, finance, security, UAT, release, operations |
| Signer/name/role | Người ký và vai trò |
| Decision | Approved, approved with conditions, rejected |
| Conditions/open items | Điều kiện và hạng mục còn mở |
| Date | Ngày ký |
| Evidence | Link biên bản/chữ ký |
| Review/expiry date | Ngày rà soát nếu có điều kiện hoặc ngoại lệ |

**Approved with conditions** phải ghi rõ điều kiện, owner, hạn hoàn thành và cơ chế theo dõi. Không coi chữ ký có điều kiện là chấp nhận vô thời hạn một rủi ro không kiểm soát.

## 16. Quy trình tạo và sử dụng workbook trong dự án

### Bước 1 — Chuẩn bị phạm vi và cấu trúc

Workbook Owner tạo ID, version, scope, sheet, data dictionary, danh sách status và quyền cập nhật. Xác định nguồn lưu chuẩn, người có quyền sửa và cách lưu lịch sử.

### Bước 2 — Nạp quy trình và yêu cầu

Business Analyst liên kết process step với requirement, pháp nhân, kho, release và process owner. Kiểm tra mỗi yêu cầu có tiêu chí chấp nhận và chủ sở hữu.

### Bước 3 — Thu thập tham số và lý do

Configuration Lead cùng process owner lập parameter register. Mỗi tham số phải có value/type/unit/scope/effective date, rationale, source, confirmer và approver. Câu hỏi chưa chốt được đưa vào Needs clarification.

### Bước 4 — Xác nhận dependency và quyết định

Solution Architect, Data Owner, Security, Finance và Integration Owner xác nhận các phụ thuộc. Các lựa chọn quan trọng được ghi trong Decision Log; ngoại lệ hoặc thay đổi được ghi riêng.

### Bước 5 — Phê duyệt baseline

Người có thẩm quyền xem xét giá trị, lý do, scope, rủi ro và test plan. Khi được duyệt, đóng băng version baseline; thay đổi sau đó phải có Change ID.

### Bước 6 — Cấu hình và đối chiếu

Configurator nhập giá trị theo baseline trên môi trường được chỉ định. Configuration Lead đối chiếu export/snapshot với workbook, ghi kết quả và giải thích mọi khác biệt.

### Bước 7 — Chạy SIT/UAT và lưu evidence

Test Lead chạy positive, negative, boundary, scope, effective-date và end-to-end tests. Defect liên kết với Test ID và Parameter ID. Người dùng nghiệp vụ xác nhận expected/actual.

### Bước 8 — Sign-off và promote

Các owner ký đúng phạm vi/version. Release Manager kiểm tra dependency, manifest, môi trường, change approval, rollback và runbook trước khi promote.

### Bước 9 — Bàn giao vận hành

Service Owner nhận workbook baseline, parameter owner, lịch review, change procedure, known issues và evidence. Sau go-live, cập nhật workbook theo change control, không sửa lịch sử của baseline đã phát hành.

~~~mermaid
flowchart TD
    A[Chốt scope và tạo workbook] --> B[Map TO-BE và requirements]
    B --> C[Lập Parameter Register và rationale]
    C --> D[Xác nhận owner, source và dependencies]
    D --> E[Decision Log và phê duyệt baseline]
    E --> F[Cấu hình theo baseline]
    F --> G[Compare và chạy SIT/UAT]
    G --> H{Test đạt và evidence đủ?}
    H -->|Không| I[Defect/clarification/change]
    I --> C
    H -->|Có| J[Sign-off theo phạm vi]
    J --> K[Release, smoke test và handover]
    K --> L[Review và change control sau go-live]
~~~

## 17. Quy tắc kiểm tra chất lượng workbook

### 17.1. Kiểm tra dữ liệu đầu vào

Thiết lập data validation cho các cột có miền giá trị:

| Cột | Quy tắc kiểm tra |
|---|---|
| Parameter ID | Bắt buộc, duy nhất, theo pattern đã thống nhất |
| Process/module | Chỉ chọn từ danh sách mã được quản lý |
| Parameter type | Chọn từ danh mục kiểu tham số |
| Data type | Integer, decimal, boolean, date, text, lookup |
| Scope type | Global, legal entity, BU, site, warehouse, transaction type |
| Value | Phải đúng kiểu dữ liệu; numeric không nhận text tự do |
| Currency/unit | Chọn mã tiền tệ/đơn vị từ danh mục |
| Effective from/to | Ngày kết thúc không trước ngày bắt đầu |
| Confirmer/approver | Phải là người có vai trò trong Roles/RACI |
| Approval status | Chỉ dùng status chuẩn |
| Test result | Not Run, Pass, Fail, Blocked, Retest |
| Evidence link | Bắt buộc với trạng thái Tested/Approved/Released theo quy ước |

Không dùng validation để hợp thức hóa một quyết định chưa được xác nhận. Dropdown chỉ giới hạn giá trị nhập; nó không chứng minh giá trị đúng chính sách.

### 17.2. Kiểm tra tính duy nhất và trường bắt buộc

Các kiểm tra có thể triển khai bằng công thức, conditional formatting hoặc script tùy công cụ:

- Parameter ID không trùng.
- Một Parameter ID + Scope ID + Effective From không có hai giá trị đang cùng hiệu lực.
- Parameter đã Approved phải có owner, confirmer, approver, rationale, source và effective date.
- Parameter có status Configured phải có environment và configured by/date.
- Parameter có status Tested phải liên kết ít nhất một Test ID có kết quả Pass.
- Parameter có status Released phải có baseline/release ID và evidence.
- Change có status Approved phải có decision date, approver và test impact.
- Sign-off phải khớp workbook version và baseline version.

Ví dụ công thức kiểm tra thiếu trường bắt buộc trong một bảng Excel có structured references:

~~~excel
=IF(OR([@[Parameter ID]]="",[@[Business Owner]]="",[@Rationale]="",[@Confirmer]="",[@Approver]="",[@[Test Case IDs]]=""),"INCOMPLETE","READY FOR REVIEW")
~~~

Ví dụ kiểm tra ID trùng trong cột Parameter ID:

~~~excel
=COUNTIF(Parameter_ID_Column,Current_Parameter_ID)>1
~~~

Tên hàm, dấu phân cách đối số và cách tham chiếu có thể khác theo ứng dụng/ngôn ngữ. Cần kiểm tra công thức trên bản workbook thực tế; không coi công thức minh họa là một rule đã được triển khai.

### 17.3. Kiểm tra chéo giữa các sheet

| Kiểm tra | Điều kiện đạt |
|---|---|
| Parameter → Process Scope | Mọi parameter quan trọng liên kết được process step/requirement |
| Parameter → Decision Log | Giá trị cần phê duyệt có Decision ID hoặc nguồn chính sách |
| Parameter → Roles/RACI | Có business owner, confirmer, approver và configurator |
| Parameter → Dependencies | Dependency trọng yếu được xác nhận trước test/release |
| Parameter → Test Matrix | Có ca test và expected result |
| Test → Defect | Test Fail có Defect ID hoặc lý do Blocked |
| Environment → Baseline | Mọi override có reason và approval/change ID |
| Sign-off → Version | Chữ ký gắn đúng workbook/baseline version |

Một workbook có thể có đủ dữ liệu từng sheet nhưng vẫn thiếu liên kết. Kiểm tra chéo mới chứng minh chuỗi traceability có thể đi từ yêu cầu đến cấu hình, test và sign-off.

### 17.4. Chỉ số chất lượng workbook

Có thể theo dõi:

- **Parameter completeness:** số tham số có đủ trường bắt buộc / tổng tham số trong scope.
- **Approval coverage:** số tham số trọng yếu đã được phê duyệt / tổng tham số trọng yếu.
- **Test coverage:** số tham số trọng yếu có test case / tổng tham số trọng yếu.
- **Evidence coverage:** số kết quả test có evidence hợp lệ / tổng kết quả đã chạy.
- **Dependency readiness:** số dependency trọng yếu đã Verified / tổng dependency trọng yếu.
- **Change traceability:** số thay đổi có Change ID và decision / tổng thay đổi phát hiện.
- **Sign-off coverage:** số phạm vi đã được đúng owner ký / tổng phạm vi cần ký.

Không chỉ nhìn tỷ lệ hoàn thành tổng. Một workbook có 98% completeness nhưng còn thiếu approval cho tham số thanh toán hoặc thuế vẫn chưa sẵn sàng phát hành.

## 18. Ví dụ tổng hợp: workbook cấu hình cho doanh nghiệp hai kho

> **Tình huống giả định:** Công ty Minh Phát có pháp nhân C01, hai kho WH-HN và WH-BD, quy trình P2P, O2C, Inventory và Finance. Nhóm dự án chuẩn bị baseline cấu hình cho release đầu tiên. Dữ liệu dưới đây chỉ phục vụ học cách ghi workbook; giá trị thực tế phải do owner có thẩm quyền xác nhận.

### 18.1. Thông tin workbook

| Trường | Giá trị minh họa |
|---|---|
| Workbook ID | MP-ERP-CFG-001 |
| Workbook version | 1.0.0 |
| Baseline ID | MP-CFG-BASE-01 |
| Scope | C01, WH-HN, WH-BD |
| Process | P2P, O2C, Inventory, Finance |
| Status | In Review |
| Owner | Configuration Manager |
| Effective date dự kiến | 2027-01-01 |

### 18.2. Một số dòng Parameter Register

| Parameter ID | Parameter | Value | Scope | Rationale/source | Confirmer | Approval |
|---|---|---:|---|---|---|---|
| MP-P2P-01 | Ngưỡng PO cần quản lý duyệt | 100.000.000 VND | C01 | Approval Matrix đã được Finance/Procurement thống nhất | Procurement Owner | Pending |
| MP-P2P-02 | Dung sai đơn giá invoice | 1% | PO hàng hóa C01 | Chênh vượt ngưỡng cần review độc lập | AP Owner + Controller | Pending |
| MP-INV-01 | Dung sai nhận hàng | 2% | Nhóm nguyên vật liệu | Chính sách receiving được duyệt | Warehouse Owner | Pending |
| MP-INV-02 | Cho phép tồn âm | FALSE | WH-HN, WH-BD | Không xuất khi tồn khả dụng không đủ | Inventory Controller | Pending |
| MP-O2C-01 | Hạn mức khách hàng B2B mẫu | 500.000.000 VND | Customer class B2B | Chính sách tín dụng mẫu | Credit Controller | Pending |
| MP-FIN-01 | Posting vào kỳ đã đóng | FALSE | Ledger C01 | Bảo vệ kỳ kế toán | Controller | Pending |

Các trạng thái Pending nhắc người học rằng dòng ví dụ chưa phải cấu hình đã được duyệt. Khi workbook thật được ký, phải ghi Decision ID, approver, ngày hiệu lực và evidence.

### 18.3. Một dòng lý do và người xác nhận đầy đủ

| Trường | Nội dung mẫu |
|---|---|
| Parameter ID | MP-P2P-01 |
| Business purpose | Chuyển PO có giá trị lớn qua cấp quản lý để kiểm soát ngân sách |
| Proposed value | 100.000.000 VND |
| Basis | Tổng giá trị PO trước thuế, theo VND |
| Scope | Pháp nhân C01 |
| Rationale | Approval Matrix của C01 quy định giao dịch mua từ ngưỡng này cần Department Head duyệt |
| Source | FIN-POL-07, phiên bản được phê duyệt |
| Business owner | Procurement Owner |
| Confirmer | Procurement Director |
| Control confirmer | Financial Controller |
| Approver | Người có thẩm quyền theo Approval Matrix |
| Effective date | 2027-01-01 |
| Test cases | MP-P2P-T-01, MP-P2P-T-02, MP-P2P-T-03 |
| Status | In Review |

### 18.4. Liên kết test case

| Test ID | Parameter ID | Input | Expected result | Evidence |
|---|---|---:|---|---|
| MP-P2P-T-01 | MP-P2P-01 | 99.999.999 VND | Không kích hoạt cấp duyệt bổ sung theo ngưỡng này | Chờ chạy |
| MP-P2P-T-02 | MP-P2P-01 | 100.000.000 VND | Hành vi đúng dấu biên theo policy đã duyệt | Chờ chạy |
| MP-P2P-T-03 | MP-P2P-01 | 100.000.001 VND | Chuyển tới cấp quản lý bổ sung | Chờ chạy |
| MP-AP-T-04 | MP-P2P-02 | Lệch 0,5% | Trong dung sai theo policy | Chờ chạy |
| MP-AP-T-05 | MP-P2P-02 | Lệch 1,0% | Xử lý đúng tại biên đã duyệt | Chờ chạy |
| MP-AP-T-06 | MP-P2P-02 | Lệch 1,1% | Vào exception; chưa tự ghi AP | Chờ chạy |
| MP-INV-T-07 | MP-INV-02 | Xuất vượt tồn khả dụng | Bị chặn | Chờ chạy |
| MP-FIN-T-08 | MP-FIN-01 | Posting vào kỳ đã đóng | Bị chặn hoặc đi theo ngoại lệ được duyệt | Chờ chạy |

### 18.5. Tính toán đối chiếu trong workbook

PO-001 có 100 đơn vị, đơn giá 125.000 VND; tổng giá trị trước thuế:

\[
100\times125.000=12.500.000\ \mathrm{VND}
\]

Invoice có 100 đơn vị, đơn giá 127.000 VND:

\[
100\times127.000=12.700.000\ \mathrm{VND}
\]

Tỷ lệ lệch đơn giá:

\[
\frac{127.000-125.000}{125.000}\times100\%=1,6\%
\]

Với dung sai 1%, invoice vượt ngưỡng và phải vào exception/approval theo policy. Workbook cần liên kết dòng tính này với Parameter ID, Test ID và evidence thực tế; phép tính trong tài liệu chỉ là expected result.

Nếu khách hàng có hạn mức 500.000.000 VND, AR chưa thu 420.000.000 VND và đơn mới 120.000.000 VND, exposure đơn giản là:

\[
420.000.000+120.000.000=540.000.000\ \mathrm{VND}
\]

Phần vượt là 40.000.000 VND. Workbook phải ghi rõ policy tính exposure có bao gồm đơn mới, đơn chưa giao, tiền nhận trước và giao dịch liên kết hay không; không mặc định công thức đơn giản này là cách tính của mọi ERP.

### 18.6. Kết quả workbook trước khi promote

Trước khi baseline được Approved, nhóm dự án phải:

- Chốt các dòng Pending với đúng owner và approver.
- Xác minh scope pháp nhân/kho và effective date.
- Xác nhận dependency master data, role, workflow và ledger.
- Cấu hình trên môi trường thử và đối chiếu với register.
- Chạy test biên, âm tính, scope và luồng đầu cuối.
- Gắn defect/evidence và retest nếu có lỗi.
- Lấy sign-off theo từng phạm vi, rồi mới tạo baseline release.

## 19. Sai lầm thường gặp khi dùng workbook cấu hình

| Sai lầm | Hệ quả | Cách phòng tránh |
|---|---|---|
| Chỉ ghi tên và giá trị tham số | Không biết lý do, phạm vi và ai chịu trách nhiệm | Bắt buộc rationale, source, owner và confirmer |
| Dùng một dòng cho nhiều pháp nhân | Không lọc được scope và dễ nạp sai | Một dòng cho từng scope/effective period |
| Chỉ có một cột Owner | Nhầm người đề xuất, xác nhận, cấu hình và phê duyệt | Tách vai trò rõ ràng |
| Ghi “theo yêu cầu khách hàng” | Không có căn cứ kiểm chứng | Gắn requirement, policy, biên bản và người xác nhận |
| Test chỉ có kết quả Pass | Không tái tạo được kịch bản | Ghi input, precondition, expected/actual và evidence |
| Không có test âm tính hoặc biên | Bỏ sót bypass và sai dấu ngưỡng | Boundary, negative, scope và effective-date test |
| Dùng màu làm trạng thái | Mất ý nghĩa khi lọc, in hoặc chuyển công cụ | Status text và danh sách giá trị chuẩn |
| Ghi secret trong sheet môi trường | Rò rỉ credential | Chỉ ghi secret reference |
| Ghi đè giá trị cũ sau thay đổi | Mất lịch sử và không giải thích được giao dịch cũ | Change log, effective dating và version |
| Đánh dấu Approved khi thiếu confirmer | Cấu hình chưa có quyết định nghiệp vụ | Gate bắt buộc owner/approver |
| Chỉ so workbook với DEV | PROD có thể drift hoặc khác baseline | Compare từng môi trường trước promote |
| Coi workbook là nguồn duy nhất cho mọi thứ | Tài liệu thiết kế, code, ticket và log bị sao chép/không đồng bộ | Workbook liên kết nguồn chuẩn và giữ phạm vi rõ |

## 20. Bài tập thực hành

### Đề bài

Một nhóm dự án ERP chuẩn bị cấu hình cho pháp nhân C01 với hai kho. Workbook hiện có ba dòng:

| Parameter ID | Parameter | Value | Scope | Rationale | Confirmer | Test |
|---|---|---:|---|---|---|---|
| P2P-01 | Ngưỡng PO | 100 triệu | C01 | Theo yêu cầu | Trống | Trống |
| INV-01 | Tồn âm | FALSE | Tất cả | Không cho phép | Warehouse Manager | Chỉ test màn hình |
| AP-01 | Dung sai invoice | 1% | C01 | Theo policy | AP Owner | Pass |

Yêu cầu:

1. Chỉ ra ít nhất sáu thiếu sót trong workbook.
2. Viết lại dòng P2P-01 với rationale, source, confirmer, approver, basis và ba ca test biên.
3. Với INV-01, đề xuất các test cần thiết ngoài test màn hình.
4. Với AP-01, liệt kê bằng chứng cần có trước khi chuyển status thành Tested.
5. Nêu các sheet cần cập nhật nếu ngưỡng PO thay đổi từ 100 triệu lên 150 triệu.
6. Xác định ai cần ký xác nhận trước khi promote baseline lên PROD.

### Gợi ý tự đối chiếu

1. Thiếu requirement ID, source/policy ID, data type/unit/basis, effective date, business owner, approver, dependency, test ID/expected result/evidence, version và trạng thái approval riêng.
2. Ghi rõ tổng PO trước thuế hay sau thuế, tiền tệ, dấu biên, phạm vi C01, nguồn Approval Matrix, người đề xuất/xác nhận/phê duyệt và các test dưới/bằng/trên ngưỡng.
3. Thử xuất vượt tồn, API/import nếu có, kho ngoài scope, hàng đang chuyển, reservation, role không có quyền và audit log; xác nhận không phát sinh giao dịch sai.
4. Có input, precondition, role, PO/GR/invoice, chênh lệch thực tế, expected/actual, trạng thái invoice, AP posting, người chạy, ngày, môi trường/version và evidence link.
5. Parameter Register, Decision Log, Dependencies nếu logic thay đổi, Test Matrix, Environment Values, Exceptions/Changes, Evidence/Defects và Signoff nếu baseline đã duyệt.
6. Process Owner/Procurement, Finance Controller, Configuration Lead, Test Lead/Key User, Security nếu quyền bị ảnh hưởng, Release Manager/Change Authority và Service Owner theo scope.

## 21. Checklist bàn giao workbook cấu hình

- [ ] Workbook có ID, version, owner, scope, baseline và ngày hiệu lực.
- [ ] Có data dictionary, status list, quy ước ID, ngày, tiền tệ, đơn vị và phần trăm.
- [ ] Process Scope liên kết bước TO-BE, requirement và pháp nhân.
- [ ] Parameter Register có value/type/unit/basis/scope/effective date.
- [ ] Mỗi tham số trọng yếu có rationale, source, owner, confirmer và approver.
- [ ] Decision Log ghi phương án, trade-off, lý do và lịch sử quyết định.
- [ ] RACI tách người đề xuất, xác nhận, phê duyệt, cấu hình, test và vận hành.
- [ ] Dependency được xác nhận trước khi cấu hình/test/release.
- [ ] Test Matrix có positive, negative, boundary, scope, effective-date và E2E tests.
- [ ] Environment Values tách business baseline, override và secret reference.
- [ ] Exception/Change Register ghi tác động, rủi ro, phê duyệt và ngày hiệu lực.
- [ ] Evidence/Defect liên kết được với Parameter ID và Test ID.
- [ ] Sign-off đúng người, đúng phạm vi và đúng version.
- [ ] Data validation, duplicate check và cross-sheet validation đã chạy.
- [ ] Baseline được lưu ở nguồn chuẩn, có quyền truy cập và lịch sử version.
- [ ] Workbook được bàn giao cùng parameter owner, change procedure và lịch review sau go-live.

**Điểm cốt lõi:** Workbook cấu hình có giá trị khi mỗi tham số trả lời được **giá trị nào, vì sao chọn, áp dụng ở đâu, ai xác nhận, ai phê duyệt và kiểm thử bằng cách nào**. Liên kết Parameter Register với Decision Log, Dependency, Test Matrix, Evidence và Sign-off giúp dự án kiểm soát cấu hình có thể truy vết từ thiết kế tới vận hành, thay vì dựa vào ghi chú rời rạc hoặc trí nhớ của từng thành viên.
