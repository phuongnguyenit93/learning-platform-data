# Danh mục yêu cầu có mã định danh và chủ sở hữu

## 1. Vì sao dự án ERP cần một danh mục yêu cầu có quản lý?

Triển khai ERP tác động đồng thời đến quy trình nghiệp vụ, dữ liệu, phân quyền, tích hợp, báo cáo, kế toán, hạ tầng và cách nhân viên làm việc. Một yêu cầu như “đơn mua phải được kiểm soát trước khi đặt hàng” có thể liên quan đến ngưỡng phê duyệt, vai trò người dùng, ngân sách, nhà cung cấp, luồng ngoại lệ, thông báo và bằng chứng kiểm toán. Nếu yêu cầu chỉ nằm trong biên bản họp, email hoặc lời trao đổi giữa tư vấn và người dùng, nhóm dự án khó biết phiên bản nào là đúng, ai có quyền quyết định, ai phải thực hiện và làm sao chứng minh đã đáp ứng.

**Danh mục yêu cầu (requirements catalog/register)** là tập hợp có cấu trúc các yêu cầu đã được nhận diện, mô tả, định danh, phân công, ưu tiên, phê duyệt và theo dõi xuyên suốt vòng đời dự án. Mỗi yêu cầu có mã duy nhất và một **chủ sở hữu yêu cầu (requirement owner)** chịu trách nhiệm về ý nghĩa nghiệp vụ, tính cần thiết và quyết định chấp nhận trong phạm vi thẩm quyền.

Trong phạm vi **ERP_IMPLEMENTATION** — lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống — danh mục yêu cầu là điểm nối giữa nhu cầu kinh doanh với blueprint, cấu hình, SOW, dữ liệu, giao diện, SIT/UAT, cutover và hỗ trợ sau go-live.

Một danh mục tốt phải trả lời được:

- Doanh nghiệp cần kết quả gì, trong quy trình và phạm vi nào?
- Yêu cầu đến từ ai, vì sao cần và ai có quyền xác nhận?
- Ai chịu trách nhiệm làm rõ, ai phê duyệt, ai triển khai và ai kiểm thử?
- Yêu cầu nào bắt buộc, yêu cầu nào có thể hoãn hoặc loại khỏi giai đoạn?
- Yêu cầu được giải quyết bằng chức năng chuẩn, cấu hình, thay đổi quy trình, tích hợp hay phát triển bổ sung?
- Bằng chứng nào chứng minh yêu cầu đã được thiết kế, thực hiện và nghiệm thu?
- Nếu yêu cầu thay đổi, các tài liệu, chi phí, tiến độ và kiểm thử nào phải cập nhật?

### Kết quả học tập

Sau bài học, người học có thể thiết kế cấu trúc danh mục yêu cầu ERP; tạo mã định danh ổn định; phân loại yêu cầu; xác định chủ sở hữu và quyền phê duyệt; viết yêu cầu rõ, đơn nghĩa và kiểm thử được; thiết lập liên kết truy vết; kiểm soát baseline và thay đổi; và sử dụng danh mục để quản lý phạm vi, fit-gap, nghiệm thu.

## 2. Yêu cầu là gì và đâu là ranh giới với giải pháp?

**Yêu cầu** mô tả điều doanh nghiệp cần đạt hoặc điều kiện mà hệ thống/quy trình phải thỏa mãn. **Giải pháp** mô tả cách đáp ứng yêu cầu bằng quy trình, chức năng chuẩn, cấu hình, tích hợp, dữ liệu, báo cáo hoặc phần mở rộng.

| Câu phát biểu | Phân loại | Vì sao |
|---|---|---|
| “Kế toán phải đối chiếu hóa đơn nhà cung cấp với đơn mua và phiếu nhận trước khi ghi nhận thanh toán.” | Yêu cầu nghiệp vụ/kiểm soát | Mô tả kết quả và quy tắc cần đạt. |
| “Bật tham số three-way matching trong ERP.” | Đề xuất giải pháp/cấu hình | Nêu cách thực hiện, chưa đủ để xác định toàn bộ yêu cầu. |
| “Đơn bán hợp lệ phải được ghi nhận vào ERP một lần, kể cả khi CRM gửi lại thông điệp.” | Yêu cầu chức năng và toàn vẹn giao dịch | Có thể kiểm thử qua retry và chống ghi trùng. |
| “Dùng middleware X với API Y.” | Lựa chọn kiến trúc/giải pháp | Chỉ trở thành quyết định khi được đánh giá và phê duyệt. |
| “Người duyệt không được tự phê duyệt chứng từ do mình tạo.” | Yêu cầu kiểm soát/SoD | Mô tả hành vi bị cấm và mục tiêu kiểm soát. |
| “Tạo role AP_MANAGER.” | Hạng mục thiết kế/cấu hình | Là một cách hiện thực hóa quyền, không thay thế chính sách SoD. |

Không nên đưa tên màn hình, nút bấm hoặc công nghệ vào mọi yêu cầu nếu chưa cần thiết. Khi yêu cầu bị gắn chặt với một phương án quá sớm, nhóm lựa chọn ERP khó so sánh giải pháp khác và có thể tùy chỉnh không cần thiết.

Tuy nhiên, yêu cầu cũng không nên mơ hồ đến mức không thể thiết kế. Ví dụ “hệ thống phải nhanh” cần được chuyển thành chỉ tiêu có phạm vi và cách đo: “Trong giờ cao điểm đã thống nhất, 95% yêu cầu tìm đơn hàng trong tập dữ liệu kiểm thử có tối đa N bản ghi phải trả kết quả trong không quá X giây tại môi trường và cấu hình được mô tả.” Giá trị N, X, thời gian cao điểm và môi trường phải được chủ nghiệp vụ/kiến trúc phê duyệt, không tự đặt như cam kết chung.

## 3. Phân loại yêu cầu trong triển khai ERP

Phân loại giúp lọc, phân công chuyên gia và thiết kế bộ kiểm thử. Một yêu cầu có thể mang nhiều nhãn, ví dụ yêu cầu chức năng đồng thời liên quan bảo mật và dữ liệu.

| Nhóm | Nội dung | Ví dụ ERP |
|---|---|---|
| **Business requirement** | Kết quả kinh doanh hoặc kiểm soát cần đạt | Giảm thời gian xử lý đơn mua, bảo đảm truy vết phê duyệt. |
| **Functional requirement** | Hành vi hệ thống/quy trình phải thực hiện | Tạo đơn mua từ yêu cầu đã duyệt; tự tính số lượng còn mở. |
| **Process/control requirement** | Luồng công việc, điểm kiểm soát, vai trò và ngoại lệ | Người tạo nhà cung cấp không tự duyệt thay đổi tài khoản ngân hàng. |
| **Data requirement** | Dữ liệu, chất lượng, định danh, lưu trữ, chuyển đổi | Mã vật tư duy nhất theo pháp nhân, đơn vị tính chuẩn, trường bắt buộc. |
| **Integration requirement** | Trao đổi sự kiện/dữ liệu giữa ERP và hệ thống khác | CRM gửi đơn bán có khóa giao dịch; ERP trả trạng thái ghi nhận. |
| **Reporting/analytics requirement** | Báo cáo, chỉ số, chiều phân tích và thời điểm cập nhật | Báo cáo công nợ theo tuổi nợ, pháp nhân và đồng tiền. |
| **Security/privacy requirement** | Định danh, quyền, bảo mật, riêng tư và audit | Người dùng chỉ xem dữ liệu thuộc đơn vị được phân quyền. |
| **Non-functional requirement (NFR)** | Hiệu năng, khả dụng, khả năng mở rộng, khôi phục, khả năng sử dụng | Thời gian đáp ứng, RTO/RPO, tải đồng thời, thời gian lưu log. |
| **Migration/transition requirement** | Dữ liệu và hoạt động cần để chuyển từ hệ thống cũ | Chuyển số dư công nợ, đơn mở và dữ liệu lô còn truy vết. |
| **Operational/support requirement** | Điều kiện giám sát, hỗ trợ và vận hành | Cảnh báo giao diện lỗi, quy trình replay và đầu mối xử lý. |
| **Regulatory/legal requirement** | Nghĩa vụ pháp lý hoặc chính sách được xác định là áp dụng | Lưu trữ chứng từ, quyền truy cập và dấu vết theo yêu cầu doanh nghiệp. |

Không nên coi mọi yêu cầu là một dòng chức năng. Một dự án ERP có thể có hàng trăm chức năng nhưng vẫn thất bại nếu thiếu NFR, kiểm soát quyền, dữ liệu mở, khả năng phục hồi hoặc điều kiện hỗ trợ sau go-live.

### Cấp độ phân rã

Có thể tổ chức theo cấu trúc:

1. **Business objective:** mục tiêu kinh doanh cấp cao.
2. **Business requirement:** năng lực/quy trình cần có để đạt mục tiêu.
3. **Stakeholder/process requirement:** yêu cầu cụ thể của nhóm nghiệp vụ hoặc vai trò.
4. **System/interface/data requirement:** hành vi và điều kiện hệ thống cần đáp ứng.
5. **Acceptance criteria/test case:** điều kiện kiểm chứng kết quả.

Ví dụ:

    Mục tiêu: Giảm sai lệch đơn hàng giữa CRM và ERP.
      BR-O2C-01: Đơn bán đã xác nhận phải được ghi nhận đầy đủ và đúng một lần.
        FR-INT-01: ERP nhận mã giao dịch duy nhất từ CRM.
        FR-INT-02: Gửi lại cùng mã giao dịch không tạo đơn thứ hai.
        NFR-INT-01: Thông điệp lỗi phải được lưu và có thể tra cứu theo mã tương quan.
        AC-INT-01: Gửi cùng một yêu cầu ba lần chỉ có một đơn ERP hợp lệ.

Đây là cấu trúc minh họa. Khi triển khai thật, mỗi dòng có mã riêng, owner, trạng thái, phiên bản và liên kết cha/con. Không biến mọi tiêu chí kiểm thử thành một yêu cầu nghiệp vụ độc lập nếu chúng chỉ là bằng chứng cho cùng một yêu cầu.

## 4. Mã định danh: ổn định, duy nhất và có thể truy vết

Mã định danh cho phép các nhóm tham chiếu chính xác một yêu cầu trong biên bản họp, gap register, blueprint, SOW, backlog, test case, defect và báo cáo thay đổi.

### 4.1. Cấu trúc mã tham khảo

Một mẫu dễ đọc:

    REQ-[PROCESS]-[TYPE]-[SEQUENCE]

    REQ-P2P-FN-001     Yêu cầu chức năng mua hàng
    REQ-O2C-INT-004    Yêu cầu tích hợp đơn bán
    REQ-INV-DAT-012    Yêu cầu dữ liệu tồn kho
    REQ-R2R-CTRL-003   Yêu cầu kiểm soát kế toán
    REQ-SEC-NFR-002    Yêu cầu bảo mật/phi chức năng

Các tiền tố P2P, O2C, INV, R2R, SEC chỉ là quy ước ví dụ:

- **P2P (Procure-to-Pay):** từ yêu cầu mua đến thanh toán.
- **O2C (Order-to-Cash):** từ đơn bán đến thu tiền.
- **INV:** tồn kho.
- **R2R (Record-to-Report):** ghi nhận đến báo cáo tài chính.
- **SEC:** bảo mật/kiểm soát truy cập.

### 4.2. Quy tắc cấp và quản lý ID

- ID được cấp từ một nguồn quản lý duy nhất, không để mỗi phòng ban tự tạo mã trùng.
- ID **không đổi khi mô tả, owner, mức ưu tiên hoặc trạng thái thay đổi**.
- Không tái sử dụng ID đã xóa, hủy hoặc thay thế; giữ trạng thái và liên kết tới yêu cầu kế nhiệm.
- Nếu một yêu cầu quá rộng phải tách, cấp ID mới cho các yêu cầu con và giữ quan hệ parent/derived-from.
- Nếu hai yêu cầu trùng nhau, chọn một ID chuẩn, đánh dấu ID còn lại Merged/Superseded và giữ liên kết để không mất lịch sử.
- Không nhúng thông tin hay số phiên bản thay đổi thường xuyên vào ID; version được quản lý ở trường riêng.
- ID xuất hiện nhất quán trong tài liệu và công cụ quản lý; khi xuất Excel/CSV phải giữ định dạng, không làm mất số 0 đầu.

**Không xóa yêu cầu đã được phê duyệt chỉ vì không còn thực hiện.** Đánh dấu Rejected, Cancelled, Superseded hoặc Deferred với quyết định và lý do để audit trail vẫn phản ánh lịch sử.

## 5. Chủ sở hữu yêu cầu và các vai trò liên quan

**Requirement owner** chịu trách nhiệm về nội dung và kết quả nghiệp vụ của yêu cầu. Owner không nhất thiết là người viết mô tả, người cấu hình ERP hay người chạy test. Phân biệt các vai trò:

| Vai trò | Trách nhiệm |
|---|---|
| **Requirement owner** | Xác nhận nhu cầu, ý nghĩa, ưu tiên và tiêu chí chấp nhận; xử lý xung đột trong phạm vi được giao. |
| **Requester/stakeholder** | Nêu vấn đề, bối cảnh, lợi ích và ví dụ; cung cấp phản hồi. |
| **Business analyst (BA)** | Khai thác, làm rõ, phân rã, ghi nhận, kiểm tra tính nhất quán và duy trì liên kết. |
| **Process owner** | Chịu trách nhiệm quy trình đầu-cuối và quyết định thay đổi quy trình. |
| **Solution architect** | Đánh giá kiến trúc, dữ liệu, tích hợp, khả thi và tác động liên hệ thống. |
| **ERP vendor/implementation partner** | Làm rõ khả năng chuẩn, đề xuất thiết kế và thực hiện phần việc theo hợp đồng/SOW. |
| **Data owner** | Phê duyệt định nghĩa, chất lượng, quyền sử dụng và quy tắc chuyển đổi dữ liệu thuộc phạm vi. |
| **Security/control owner** | Đánh giá quyền truy cập, SoD, bảo mật, audit và rủi ro kiểm soát. |
| **Test lead/tester** | Xây test case, quản lý bằng chứng, defect và báo cáo kết quả; không tự thay owner chấp nhận nghiệp vụ. |
| **Approver/steering committee** | Phê duyệt thay đổi phạm vi, ngân sách, ngoại lệ hoặc rủi ro theo thẩm quyền. |

Một yêu cầu có thể cần nhiều người tham vấn, nhưng cần xác định **một owner chịu trách nhiệm cuối cùng** cho nội dung trong danh mục. Với yêu cầu liên phòng ban, có thể chỉ định owner cấp quy trình đầu-cuối và các đồng chủ thể cho từng quyết định chuyên môn. Không giao một tư vấn của nhà cung cấp quyền tự chấp nhận chính sách kinh doanh thay doanh nghiệp.

### Ví dụ phân công

| Yêu cầu | Owner | Người tham vấn | Người thực hiện thường gặp |
|---|---|---|---|
| Ngưỡng duyệt đơn mua theo giá trị | Chủ mua hàng hoặc chủ quy trình P2P | Tài chính, kiểm soát nội bộ | Nhóm cấu hình ERP |
| Mapping tài khoản kế toán từ hệ thống cũ | Kế toán trưởng/chủ dữ liệu tài chính | Data lead, tư vấn ERP | Nhóm migration |
| Gửi đơn bán CRM → ERP | Chủ quy trình O2C | IT, bảo mật, chủ CRM | Nhóm tích hợp |
| Tách quyền tạo và duyệt điều chỉnh kho | Chủ kho/kiểm soát nội bộ theo thẩm quyền | IT, kế toán kho | Nhóm cấu hình |
| Thời gian phục hồi dịch vụ | Chủ dịch vụ/IT có thẩm quyền | Vận hành, nhà cung cấp, bảo mật | Kiến trúc và đội hạ tầng |

## 6. Viết yêu cầu rõ ràng và có thể kiểm thử

Một yêu cầu tốt phải đủ rõ để các bên hiểu cùng một ý và đủ cụ thể để xác định cách kiểm tra.

### 6.1. Tiêu chí chất lượng

| Tiêu chí | Câu hỏi kiểm tra | Ví dụ dấu hiệu không đạt |
|---|---|---|
| Cần thiết | Có vấn đề, mục tiêu hoặc nghĩa vụ cụ thể? | “Thêm màn hình vì người dùng thích.” |
| Đơn nghĩa | Một người khác đọc có hiểu cùng cách? | “Hệ thống xử lý nhanh chóng.” |
| Nguyên tử | Có thể chấp nhận hoặc từ chối độc lập? | Một dòng gộp quyền, báo cáo, tích hợp và đào tạo. |
| Nhất quán | Có mâu thuẫn yêu cầu khác hoặc chính sách? | Kho vừa cấm vừa cho phép tồn âm mà không có điều kiện. |
| Khả thi | Có công nghệ, dữ liệu, nguồn lực và thời gian thực hiện? | Đòi hỏi nguồn hệ thống không cung cấp. |
| Kiểm chứng được | Có tiêu chí và bằng chứng đạt/không đạt? | “Phải thân thiện với người dùng.” |
| Truy vết được | Có nguồn, owner, mục tiêu cha và test liên quan? | Một dòng không có người chịu trách nhiệm. |
| Có thể quản lý | Có ID, version, trạng thái và lịch sử thay đổi? | Sửa trực tiếp trong file mà không ghi quyết định. |

### 6.2. Mẫu câu yêu cầu

Một cấu trúc thực hành:

> Với **[vai trò/quy trình]**, khi **[điều kiện/sự kiện]**, hệ thống/quy trình phải **[hành vi hoặc kết quả]**, áp dụng cho **[phạm vi/dữ liệu]**, với **[quy tắc/ngoại lệ]**; kết quả được xác nhận bằng **[tiêu chí và bằng chứng]**.

Ví dụ chưa tốt:

> Hệ thống phải quản lý phê duyệt mua hàng linh hoạt.

Ví dụ tốt hơn:

> Với yêu cầu mua hàng thuộc pháp nhân VN01, hệ thống phải xác định tuyến phê duyệt theo nhóm hàng và tổng giá trị trước thuế; người tạo yêu cầu không được tự phê duyệt yêu cầu của mình; khi một người duyệt vắng mặt, chỉ người được ủy quyền hợp lệ mới được xử lý thay. Hệ thống lưu người tạo, người duyệt, thời điểm, quyết định và lý do từ chối để truy xuất khi kiểm tra.

Ví dụ này vẫn cần làm rõ bảng ngưỡng, nhóm hàng, đơn vị tiền, quy tắc cộng dồn, cấp ủy quyền, thời hạn và xử lý giao dịch khẩn cấp. Các chi tiết đó cần được owner phê duyệt trước khi chốt blueprint.

### 6.3. Viết tiêu chí chấp nhận theo điều kiện

Có thể dùng cấu trúc Given–When–Then:

    Given: Yêu cầu mua hàng VN01 có tổng giá trị 120 triệu đồng,
           người tạo là USER-A, người duyệt cấp 1 là USER-B.
    When: USER-A gửi yêu cầu và thử phê duyệt chính yêu cầu đó.
    Then: Hệ thống không cho USER-A tự duyệt, ghi nhận lần từ chối
          quyền và giữ yêu cầu ở trạng thái chờ người có thẩm quyền.

Đây là ca kiểm tra hành vi bị cấm. Cần thêm ca hợp lệ để xác nhận người có quyền đúng được phê duyệt; nếu chỉ test từ chối, chưa chứng minh quy trình hoạt động đầy đủ.

Một tiêu chí chấp nhận cần nêu:

- Điều kiện trước (vai trò, dữ liệu, trạng thái, thời điểm).
- Hành động hoặc sự kiện kích hoạt.
- Kết quả mong đợi và trạng thái sau giao dịch.
- Trường dữ liệu/chứng từ/log phải được lưu.
- Quy tắc ngoại lệ và quyền được phép.
- Ngưỡng định lượng nếu yêu cầu có hiệu năng, dung lượng hoặc thời gian.

## 7. Trường dữ liệu đề xuất cho requirements catalog

Không phải mọi dự án đều cần một công cụ phức tạp. Spreadsheet có kiểm soát hoặc công cụ ALM/requirements phù hợp đều có thể dùng, miễn trường dữ liệu, quyền sửa và lịch sử rõ.

| Trường | Bắt buộc? | Cách dùng |
|---|---|---|
| Requirement ID | Có | Mã duy nhất, ổn định |
| Title | Có | Tên ngắn, nêu kết quả |
| Requirement statement | Có | Mô tả đầy đủ, đơn nghĩa |
| Requirement type | Có | Business, functional, data, integration, NFR, control… |
| Process / module | Có | P2P, O2C, INV, R2R, HR, CRM interface… |
| Source / requester | Có | Người/nhóm và nguồn biên bản/yêu cầu |
| Requirement owner | Có | Người chịu trách nhiệm nghiệp vụ |
| Approver | Có | Vai trò có thẩm quyền ký |
| Business rationale / value | Có | Vấn đề, lợi ích, nghĩa vụ hoặc rủi ro cần xử lý |
| Priority | Có | Must/Should/Could/Won't hoặc thang đã thống nhất |
| Scope / release | Có | Pháp nhân, địa điểm, module, wave và giai đoạn |
| Acceptance criteria | Có | Điều kiện pass/fail |
| Dependencies | Có | Gap, dữ liệu, API, yêu cầu khác, bên thứ ba |
| Solution disposition | Khi đã đánh giá | Standard, configure, process change, integrate, customize, defer, reject |
| Implementation owner | Khi đã phân công | Người/nhóm thực hiện |
| Status | Có | Trạng thái vòng đời |
| Version / change reference | Có khi thay đổi | Version hiện tại và CR/decision liên quan |
| Blueprint / SOW reference | Khi đã thiết kế | Mục thiết kế và phạm vi hợp đồng |
| Test case / evidence | Khi kiểm thử | SIT/UAT ID, kết quả, đường dẫn bằng chứng |
| Risk / issue link | Khi liên quan | Mã rủi ro, blocker, defect |
| Target milestone | Có khi lập kế hoạch | Ngày cần quyết định/thực hiện/kiểm thử |
| Comments / decision history | Có | Lý do thay đổi và người ghi |

**Tách owner khỏi implementation owner:** owner quyết định yêu cầu có đúng nhu cầu và kết quả chấp nhận hay không; implementation owner chịu trách nhiệm triển khai. Một người có thể kiêm cả hai trong một dự án nhỏ, nhưng hai trách nhiệm vẫn phải được hiểu và ghi nhận riêng.

### Mẫu catalog rút gọn

| ID | Tên yêu cầu | Loại/quy trình | Owner | Ưu tiên | Tiêu chí chấp nhận | Trạng thái |
|---|---|---|---|---|---|---|
| REQ-P2P-FN-001 | Phê duyệt yêu cầu mua | Functional/P2P | Chủ mua hàng | Must | Tuyến duyệt theo ngưỡng; người tạo không tự duyệt; có audit | Approved |
| REQ-O2C-INT-004 | Chống tạo đơn bán trùng | Integration/O2C | Chủ O2C | Must | Gửi cùng khóa 3 lần chỉ tạo 1 đơn hợp lệ | In analysis |
| REQ-INV-DAT-012 | Truy lô xuất kho | Data/INV | Chủ kho | Must | Truy từ lô tới dòng giao, kho và khách nhận | Approved |
| REQ-R2R-NFR-003 | Thời gian đáp ứng báo cáo | NFR/R2R | Chủ tài chính | Should | Đạt ngưỡng đã duyệt trên volume/môi trường kiểm thử | Proposed |

Các trạng thái và nội dung ở bảng chỉ là ví dụ. Không dùng Approved khi chưa có người phê duyệt thật; không dùng In analysis để che việc chưa có owner hoặc không có hạn quyết định.

## 8. Ưu tiên yêu cầu và xác định phạm vi phát hành

Danh mục cần cho biết yêu cầu nào phải có ở go-live, yêu cầu nào có thể triển khai sau. Một cách phổ biến là MoSCoW:

- **Must have:** không thể vận hành an toàn/đạt mục tiêu đợt triển khai nếu thiếu.
- **Should have:** rất quan trọng nhưng có thể có phương án tạm được chấp nhận trong thời hạn cụ thể.
- **Could have:** hữu ích, có thể dời nếu nguồn lực hoặc thời gian hạn chế.
- **Won't have this release:** đã quyết định không đưa vào đợt này; vẫn lưu lý do và cách xem xét lại.

Không gắn Must chỉ vì người yêu cầu là lãnh đạo hoặc Should chỉ vì giải pháp tốn kém. Mức ưu tiên phải xét:

1. Tác động đến giao dịch cốt lõi và kết quả kinh doanh.
2. Nghĩa vụ pháp lý/chính sách và rủi ro kiểm soát.
3. Phụ thuộc của yêu cầu khác và khả năng chạy đầu-cuối.
4. Tác động tài chính, khách hàng, dữ liệu và vận hành.
5. Chi phí, thời gian, độ chắc chắn và nguồn lực.

**Điều kiện loại trừ:** một yêu cầu Must về kiểm soát hoặc đối soát không thể được bù bằng điểm tổng cao của các yêu cầu tiện ích. Nếu không thể đáp ứng trước go-live, cần quyết định có thẩm quyền về phương án thay thế an toàn, phạm vi bị giữ hoặc lùi chuyển đổi; không tự đổi Must thành Could để giữ lịch.

### Ví dụ phân loại

| Yêu cầu | Ưu tiên gợi ý | Lý do cần owner xác nhận |
|---|---|---|
| Ghi nhận chính xác số dư công nợ đầu kỳ | Must | Nếu sai, ảnh hưởng tài chính và vận hành. |
| Chống gửi trùng giao dịch tích hợp | Must nếu luồng tự động thuộc go-live | Ngăn tạo chứng từ/đặt tồn trùng. |
| Dashboard drill-down nhiều chiều | Could/Should tùy nhu cầu | Có thể dùng báo cáo tối thiểu ở đợt đầu nếu được chấp nhận. |
| Quy trình phê duyệt truy cập admin | Must | Kiểm soát quyền nhạy cảm. |
| Cá nhân hóa màu sắc màn hình | Could | Không phải điều kiện vận hành cốt lõi. |

## 9. Vòng đời yêu cầu và quản lý trạng thái

Một vòng đời điển hình:

1. **Captured:** ghi nhận yêu cầu từ workshop, hợp đồng, người dùng hoặc nguồn chính sách.
2. **Clarifying:** làm rõ thuật ngữ, phạm vi, điều kiện và ví dụ.
3. **Analyzed:** đánh giá khả thi, phụ thuộc, tác động và các phương án.
4. **Proposed:** đưa ra giải pháp và tiêu chí chấp nhận.
5. **Approved / Baseline:** được người có thẩm quyền chấp thuận và đưa vào baseline phạm vi.
6. **Designed:** được ánh xạ vào blueprint, kiến trúc, dữ liệu, quyền hoặc giao diện.
7. **Implemented:** phần việc đã xây/cấu hình/tích hợp.
8. **Verified:** SIT/UAT hoặc bằng chứng tương ứng đã đạt.
9. **Accepted / Closed:** owner/approver xác nhận kết quả trong phạm vi đã duyệt.
10. **Deferred / Rejected / Superseded:** có quyết định và lý do, giữ lịch sử.

Nên tách trạng thái quyết định, thực hiện và kiểm chứng để tránh mâu thuẫn. Ví dụ, yêu cầu có thể Approved nhưng Implementation status = Not started; hoặc Implemented nhưng Verification status = Failed. Một trường Status duy nhất có thể không đủ để mô tả mọi chiều.

### Quy tắc chuyển trạng thái

| Chuyển trạng thái | Điều kiện tối thiểu |
|---|---|
| Captured → Clarifying | Có ID, requester, mô tả ban đầu và người tiếp nhận |
| Clarifying → Analyzed | Có owner, phạm vi, rationale và acceptance criteria sơ bộ |
| Analyzed → Proposed | Có phương án, tác động, phụ thuộc và ước lượng |
| Proposed → Approved | Người có thẩm quyền ký, mức ưu tiên và release được chốt |
| Approved → Designed | Có liên kết blueprint/interface/data/security design |
| Designed → Implemented | Có phiên bản cấu hình/code/tài liệu và người thực hiện |
| Implemented → Verified | Có test case, môi trường, dữ liệu và bằng chứng chạy |
| Verified → Accepted | Owner/approver chấp nhận kết quả; ngoại lệ được xử lý đúng quyền |
| Bất kỳ trạng thái phù hợp → Reopened | Có thay đổi/thiếu sót được xác nhận, nêu lý do và tác động |

Rejected, Deferred và Superseded cần quyết định được lưu, không phải trạng thái để xóa khỏi báo cáo. Với yêu cầu bị thay thế, lưu mã yêu cầu mới và đường dẫn truy vết.

## 10. Truy vết yêu cầu từ mục tiêu đến nghiệm thu

**Requirements traceability** là khả năng lần theo mối liên hệ giữa yêu cầu và các tài liệu/công việc tạo ra hoặc chứng minh kết quả. Mỗi yêu cầu nên có đường truy vết phù hợp:

    Business objective
        ↓
    Requirement ID + owner + acceptance criteria
        ↓
    Fit-gap / solution decision
        ↓
    Blueprint / interface / data / security design
        ↓
    WBS / SOW / configuration / integration / migration
        ↓
    SIT / UAT test cases
        ↓
    Test evidence / defect / retest
        ↓
    Business acceptance / operational handover

### Ma trận truy vết mẫu

| Requirement ID | Gap/decision | Blueprint/SOW | Thực hiện | Test | Nghiệm thu |
|---|---|---|---|---|---|
| REQ-P2P-FN-001 | GAP-P2P-004 / DEC-012 | BP-P2P-3.2 / CFG-AP-01 | Cấu hình workflow duyệt | UAT-P2P-011, SEC-005 | Chủ mua hàng ký |
| REQ-O2C-INT-004 | GAP-O2C-017 / DEC-027 | BP-O2C-4.2 / INT-CRM-01 | API + idempotency + log | SIT-INT-008, UAT-O2C-012 | Chủ O2C và IT ký |
| REQ-INV-DAT-012 | GAP-INV-006 / DEC-031 | BP-INV-2.4 / MIG-LOT-02 | Mapping lô, chuyển dữ liệu | SIT-INV-014, UAT-INV-020 | Chủ kho ký |

Các mã ở đây chỉ là ví dụ. Một yêu cầu có thể liên kết nhiều hạng mục triển khai và test; một test case cũng có thể kiểm tra nhiều yêu cầu liên quan. Quan hệ phải rõ ở cấp **tiêu chí chấp nhận**, không chỉ gắn chung với tên phân hệ.

### Kiểm tra độ bao phủ

    Coverage thiết kế =
      Số yêu cầu đã duyệt có liên kết thiết kế / Tổng số yêu cầu đã duyệt trong phạm vi
      × 100%

    Coverage kiểm thử =
      Số yêu cầu đã duyệt có ít nhất một test case phù hợp / Tổng số yêu cầu đã duyệt trong phạm vi
      × 100%

    Coverage nghiệm thu =
      Số yêu cầu bắt buộc đã được nghiệm thu / Tổng số yêu cầu bắt buộc trong phạm vi
      × 100%

Phải công bố rõ mẫu số: chỉ tính yêu cầu trong baseline của release nào, có bao gồm Deferred, Rejected hoặc Superseded không. Thông thường, các yêu cầu bị loại khỏi phạm vi bằng quyết định hợp lệ được báo riêng; không âm thầm đưa chúng vào mẫu số làm giảm tỷ lệ. **Coverage 100% không tự chứng minh chất lượng**: một test case không kiểm tra đúng tiêu chí vẫn tạo liên kết hình thức. Cần rà tính phù hợp và kết quả thực tế.

## 11. Quản lý yêu cầu theo các giai đoạn ERP

### 11.1. Khảo sát và fit-gap

Workshop theo quy trình cần thu thập người tham gia, vai trò, sự kiện, dữ liệu, ngoại lệ, kiểm soát và chỉ số thành công. BA ghi yêu cầu vào catalog, owner xác nhận, kiến trúc/nhà cung cấp đánh giá khả năng chuẩn. Mọi gap phải liên kết tới requirement ID để không tách rời nhu cầu với quyết định giải pháp.

### 11.2. Blueprint và baseline

Khi yêu cầu đã đủ rõ và có quyết định, ánh xạ chúng vào blueprint: quy trình to-be, cấu hình, role/SoD, dữ liệu, interface, báo cáo và ngoại lệ. **Baseline** là phiên bản phạm vi/yêu cầu được phê duyệt làm mốc kiểm soát. Biên bản baseline cần ghi phiên bản, ngày hiệu lực, phạm vi release/pháp nhân/module, người ký và quy tắc thay đổi.

Không đóng băng yêu cầu khi owner chưa xác nhận; không coi việc gửi tài liệu để review là phê duyệt. Nếu còn gap quan trọng, ghi trạng thái và quyết định go/conditional go/no-go riêng theo phần thiết kế.

### 11.3. Cấu hình, tích hợp và migration

Mỗi hạng mục triển khai tham chiếu requirement ID. Cấu hình phải ghi tham số và role liên quan; tích hợp phải ghi nguồn/đích, schema, khóa giao dịch, retry và đối soát; migration phải ghi mapping, quy tắc làm sạch, số lượng và giá trị đối soát. Nếu phát hiện yêu cầu không khả thi hoặc thiếu trường dữ liệu, mở gap/change item có liên kết chứ không sửa catalog âm thầm.

### 11.4. SIT, UAT và nghiệm thu

Test lead tạo test case từ acceptance criteria, bao gồm happy path, negative path, quyền bị cấm, giao dịch trùng, timeout, dữ liệu sai, ngoại lệ và kiểm thử hồi quy. Tester ghi actual result và evidence. Owner nghiệp vụ xác nhận kết quả đúng mục tiêu; test lead không tự ký thay chủ quy trình. Lỗi không đạt liên kết lại requirement, defect và quyết định sửa/ngoại lệ.

### 11.5. Cutover và vận hành

Các yêu cầu chuyển đổi cần chỉ rõ dữ liệu nào được chuyển, nguồn có thẩm quyền, thời điểm snapshot, delta, số dư, chứng từ mở, lô/serial và cách đối soát. Yêu cầu vận hành phải chỉ rõ ai theo dõi interface, ai xử lý lỗi, quyền replay, thời hạn lưu log, backup/restore và SLA. Sau go-live, catalog trở thành đầu vào cho quản lý thay đổi và đánh giá yêu cầu cải tiến.

## 12. Quy trình thay đổi yêu cầu và kiểm soát baseline

Yêu cầu thường thay đổi khi fit-gap phát hiện thêm, luật/chính sách thay đổi, người dùng phản hồi, dữ liệu thực tế khác giả định hoặc nhà cung cấp giới hạn chức năng. Thay đổi không mặc nhiên sai; **thay đổi không có đánh giá và phê duyệt mới tạo mất kiểm soát**.

### Luồng Change Request (CR)

1. **Ghi nhận:** tạo CR ID, requester, ngày, lý do, requirement ID liên quan và phiên bản hiện hành.
2. **Làm rõ:** thay đổi nội dung, thêm/bỏ yêu cầu, đổi mức ưu tiên, release hay tiêu chí chấp nhận?
3. **Phân tích tác động:** phạm vi, blueprint, kiến trúc, dữ liệu, quyền, tích hợp, test, đào tạo, cutover, vận hành, chi phí và tiến độ.
4. **Đề xuất:** chấp nhận ngay, hoãn release, thay giải pháp, từ chối hoặc xử lý như lỗi thuộc nghĩa vụ hợp đồng hiện có.
5. **Phê duyệt:** đúng cấp thẩm quyền; thay đổi lớn có thể cần CCB/steering committee và phụ lục SOW.
6. **Cập nhật baseline:** version mới, lịch sử thay đổi, ma trận truy vết, kế hoạch và thông báo các nhóm liên quan.
7. **Triển khai và xác minh:** cập nhật design, build, test, tài liệu đào tạo, nghiệm thu và runbook.

### Những câu hỏi phân tích tác động

| Chiều | Câu hỏi |
|---|---|
| Nghiệp vụ | Quy trình/role/ngoại lệ nào thay đổi? Có xung đột với yêu cầu khác không? |
| Dữ liệu | Có đổi trường, định nghĩa, khóa, mapping, dữ liệu lịch sử hoặc quyền truy cập? |
| Tích hợp | API/schema/event/volume/retry có thay đổi? Hệ thống thứ ba có cần sửa? |
| Bảo mật | Role, SoD, audit, privacy hoặc secret có bị ảnh hưởng? |
| Kiểm thử | Test nào phải viết mới/chạy lại? Regression scope nào? |
| Tiến độ/nguồn lực | Có ảnh hưởng critical path, key user, chuyên gia, cửa sổ cutover? |
| Tài chính/hợp đồng | Có phát sinh license, ngày công, hạ tầng, phí vận hành hoặc CR? |
| Đào tạo/vận hành | Tài liệu, người dùng, SLA, monitoring và runbook có cần cập nhật? |

**Phân biệt change với defect:** nếu hệ thống không đáp ứng yêu cầu đã duyệt thì có thể là defect hoặc không hoàn thành SOW; không tự động tính thành yêu cầu mới. Nếu người dùng bổ sung hành vi chưa nằm trong baseline, đó thường là CR. Cần đối chiếu requirement version, blueprint, hợp đồng và evidence.

## 13. Quản trị chất lượng catalog và các chỉ số theo dõi

Danh mục yêu cầu phải được duy trì như một tài sản dự án, không phải file được lập ở đầu dự án rồi bỏ quên.

| Chỉ số | Cách đo | Ý nghĩa |
|---|---|---|
| Tỷ lệ yêu cầu có owner | Số yêu cầu trong phạm vi có owner hợp lệ / tổng yêu cầu trong phạm vi × 100% | Phát hiện yêu cầu không ai chịu trách nhiệm. |
| Tỷ lệ yêu cầu có acceptance criteria | Số yêu cầu có tiêu chí kiểm chứng / tổng yêu cầu trong phạm vi × 100% | Đánh giá mức sẵn sàng để thiết kế/test. |
| Tỷ lệ phê duyệt baseline | Số yêu cầu đã duyệt / tổng yêu cầu dự kiến đưa vào baseline × 100% | Theo dõi độ chín của phạm vi. |
| Coverage thiết kế | Yêu cầu đã duyệt có liên kết blueprint/solution / yêu cầu đã duyệt trong release × 100% | Phát hiện yêu cầu chưa có thiết kế. |
| Coverage test | Yêu cầu đã duyệt có test phù hợp / yêu cầu đã duyệt trong release × 100% | Phát hiện khoảng trống kiểm thử. |
| Tỷ lệ pass UAT | Số test đạt / tổng test đã thực hiện hợp lệ × 100% | Phản ánh kết quả chạy test; không thay coverage. |
| Yêu cầu thay đổi sau baseline | Số CR được duyệt hoặc số yêu cầu bị sửa sau baseline trong kỳ | Theo dõi độ ổn định phạm vi. |
| Yêu cầu không có bằng chứng nghiệm thu | Số yêu cầu bắt buộc chưa có evidence/approval | Rủi ro trước readiness gate. |

Khi báo cáo, ghi rõ kỳ đo, phạm vi release, trạng thái được tính, cách xử lý yêu cầu bị loại và nguồn dữ liệu. Không sử dụng một tỷ lệ trung bình để che yêu cầu trọng yếu chưa có owner hoặc chưa được kiểm thử.

### Nhịp quản trị đề xuất

- **Hằng tuần:** BA và workstream rà yêu cầu mới, trạng thái, owner, hạn, blocker, phụ thuộc và CR.
- **Mỗi cổng thiết kế:** chủ quy trình ký các yêu cầu thuộc phạm vi; kiến trúc, dữ liệu, bảo mật và nhà cung cấp xác nhận phương án.
- **Trước SIT/UAT:** rà coverage, tiêu chí, dữ liệu test, người kiểm thử và liên kết defect.
- **Trước go-live:** rà yêu cầu Must, test/evidence, ngoại lệ và người chấp nhận rủi ro.
- **Sau go-live:** giữ catalog làm cơ sở hỗ trợ, quản lý thay đổi, nâng cấp và đánh giá lợi ích.

## 14. Tình huống thực hành: xây catalog cho quy trình mua hàng đến thanh toán

**Bối cảnh giả định:** Công ty phân phối An Phú triển khai ERP cho một pháp nhân và hai kho. Quy trình P2P gồm yêu cầu mua, phê duyệt, đơn mua, nhận hàng, kiểm tra chất lượng, hóa đơn nhà cung cấp và thanh toán. CRM không tham gia quy trình này. Dự án muốn kiểm soát đơn mua, dữ liệu nhà cung cấp và đối chiếu PO–receipt–invoice.

Workshop ghi nhận bốn yêu cầu ban đầu:

1. Người dùng muốn tạo yêu cầu mua từ phòng ban và theo dõi trạng thái.
2. Người tạo yêu cầu không được tự phê duyệt yêu cầu của mình.
3. Nhận hàng một phần phải cập nhật số lượng còn mở của PO; hàng chưa đạt chất lượng không được cấp phát.
4. Kế toán phải đối chiếu PO, phiếu nhận và hóa đơn trước khi ghi nhận thanh toán; chênh lệch vượt ngưỡng cần phê duyệt.

### 14.1. Mẫu danh mục đã phân rã

| ID | Yêu cầu | Loại | Owner | Ưu tiên | Tiêu chí chấp nhận tóm tắt |
|---|---|---|---|---|---|
| REQ-P2P-FN-001 | Tạo và theo dõi yêu cầu mua | Functional | Chủ mua hàng | Must | Có mã, requester, pháp nhân, mặt hàng, số lượng, trạng thái và lịch sử. |
| REQ-P2P-CTRL-002 | Tách quyền tạo và phê duyệt | Control/Security | Chủ kiểm soát mua hàng | Must | Người tạo không tự duyệt; quyền ủy quyền có thời hạn và audit. |
| REQ-INV-FN-003 | Nhận một phần và giữ hàng QC | Functional/Inventory | Chủ quy trình nhận hàng | Must | PO còn lượng mở; hàng hold không khả dụng; có kết quả QC. |
| REQ-AP-CTRL-004 | Đối chiếu PO–receipt–invoice | Control/Finance | Chủ kế toán phải trả | Must | Chênh trong ngưỡng được xử lý; chênh vượt ngưỡng bị chặn/chờ duyệt. |

Mỗi yêu cầu sau đó cần thêm source, approver, scope, dependency, version, blueprint, implementation owner, test ID và evidence. Với REQ-INV-FN-003, chủ quy trình nhận hàng là một owner duy nhất; QA tham gia xác nhận tiêu chí chất lượng và người có thẩm quyền phê duyệt kết quả QC được ghi riêng theo chính sách.

### 14.2. Tách yêu cầu rộng thành các tiêu chí nhỏ

REQ-AP-CTRL-004 có thể phân thành các tiêu chí kiểm chứng:

- Hệ thống xác định đúng PO, phiếu nhận và hóa đơn thuộc cùng giao dịch/nhà cung cấp.
- Hóa đơn không vượt số lượng nhận hợp lệ theo quy tắc đã duyệt, trừ trường hợp ngoại lệ được phê duyệt.
- Chênh lệch giá và số lượng được tính theo đơn vị/đồng tiền và dung sai đã cấu hình.
- Giao dịch vượt dung sai được chuyển trạng thái chờ xử lý, không tự động đưa vào thanh toán.
- Người có quyền phê duyệt ngoại lệ được lưu cùng thời điểm và lý do.
- Kế toán truy được chứng từ gốc và báo cáo các trường hợp còn treo.

Ngưỡng dung sai cụ thể phải do chủ tài chính/mua hàng phê duyệt; không lấy con số minh họa từ tư vấn làm chính sách doanh nghiệp.

### 14.3. Liên kết tới blueprint và test

| Requirement ID | Blueprint/config | Test case gợi ý | Evidence |
|---|---|---|---|
| REQ-P2P-FN-001 | BP-P2P-1.1 / CFG-REQ-01 | UAT-P2P-001: tạo và theo dõi yêu cầu | Request ID, trạng thái, audit history |
| REQ-P2P-CTRL-002 | BP-SEC-2.3 / ROLE-P2P-01 | UAT-SEC-004: người tạo thử tự duyệt; người được ủy quyền duyệt | Kết quả từ chối/cho phép và log |
| REQ-INV-FN-003 | BP-INV-3.1 / CFG-GR-02 | UAT-INV-006: nhận một phần; UAT-QA-003: hold không được xuất | PO open quantity, GR, QC status |
| REQ-AP-CTRL-004 | BP-AP-4.2 / CFG-AP-03 | UAT-AP-008: hóa đơn lệch trong/ngoài dung sai | Kết quả match, approval, payment block |

### 14.4. Thay đổi sau baseline

Giả sử sau khi blueprint được duyệt, kế toán đề nghị bổ sung đối chiếu **phí vận chuyển trên hóa đơn** vào REQ-AP-CTRL-004. Đây không nên được thêm trực tiếp vào mô tả hiện hành mà không đánh giá. Tạo CR liên kết REQ-AP-CTRL-004, phân tích:

- Phí vận chuyển được ghi trên PO, receipt hay hóa đơn riêng?
- Cần phân bổ chi phí vào giá trị tồn kho hay hạch toán riêng theo chính sách?
- Có ảnh hưởng thuế, định giá hàng tồn, báo cáo và kỳ khóa sổ?
- Cần thêm trường dữ liệu, mapping, cấu hình, test và đào tạo nào?
- Có thay đổi SOW, ngân sách hoặc mốc SIT/UAT không?

Chỉ cập nhật requirement version và blueprint sau khi người có thẩm quyền phê duyệt. Test case cũ phải được rà lại vì tiêu chí match thay đổi.

## 15. Bài tập tự đối chiếu

1. Một yêu cầu ghi “ERP phải linh hoạt, dễ dùng và nhanh”. Hãy nêu ít nhất ba câu hỏi để chuyển nó thành yêu cầu kiểm chứng được.
2. Phòng kho đề xuất REQ-INV-005; phòng tài chính cũng tự tạo REQ-INV-005 cho một yêu cầu khác. Cần xử lý ID thế nào để không mất lịch sử?
3. Một yêu cầu đã Approved nhưng chưa có cấu hình. Trạng thái đó có mâu thuẫn không? Cần tách những chiều trạng thái nào?
4. Nhà tích hợp đã viết API chống tạo đơn trùng nhưng chưa có test timeout và retry. Có thể đóng yêu cầu là Accepted không? Vì sao?
5. Một yêu cầu Must được đề nghị chuyển sang release 2 để giữ ngày go-live. Ai phải quyết định và cần phân tích tác động nào?

<details>
<summary>Gợi ý đáp án</summary>

1. Hỏi vai trò và giao dịch nào cần dùng; “dễ dùng” được đánh giá qua tác vụ/tỷ lệ hoàn thành/lỗi nào; “nhanh” áp dụng cho thao tác nào, bao nhiêu người dùng/dữ liệu, thời gian đáp ứng bao nhiêu và đo ở môi trường nào. Owner phê duyệt ngưỡng trước khi baseline.
2. Kiểm tra nguồn cấp ID trung tâm và catalog hiện hành; giữ một ID cho yêu cầu chuẩn, cấp ID khác cho yêu cầu thứ hai, liên kết nguồn/requester; nếu phát hiện trùng nội dung thì merge/supersede có decision log, không tái sử dụng ID.
3. Không mâu thuẫn: Decision status = Approved, Implementation status = Not started, Verification status = Not run. Yêu cầu chỉ Accepted khi tiêu chí đã được kiểm chứng và người có thẩm quyền chấp nhận.
4. Chưa. Cần kiểm thử gửi lặp, timeout sau khi ERP đã ghi nhưng phản hồi bị mất, retry, trạng thái tra cứu và đối soát; evidence phải chứng minh một giao dịch hợp lệ, không tạo trùng.
5. Chủ quy trình/owner và cấp phê duyệt phạm vi hoặc steering committee theo thẩm quyền phải quyết định. Phân tích tác động đến vận hành, kiểm soát, dữ liệu, tích hợp, hợp đồng, chi phí, lịch, phụ thuộc và phương án tạm. Nếu Must là điều kiện an toàn hoặc tuân thủ, không thể tự hoãn để giữ lịch.

</details>

## 16. Checklist nghiệm thu và bàn giao requirements catalog

Trước khi ký baseline, SIT/UAT hoặc bàn giao vận hành, kiểm tra:

1. **Mỗi yêu cầu có ID duy nhất**, title, mô tả, loại, quy trình, nguồn và version.
2. **Có owner và approver đúng thẩm quyền**, người thực hiện và người kiểm thử được phân biệt.
3. **Yêu cầu rõ, đơn nghĩa, có rationale và acceptance criteria**, có ví dụ/ngoại lệ cần thiết.
4. **Ưu tiên và release đã được duyệt**, Must và điều kiện loại trừ được báo cáo riêng.
5. **Gap/solution disposition có bằng chứng**, biết dùng chuẩn, cấu hình, đổi quy trình, tích hợp, tùy chỉnh hay hoãn.
6. **Baseline có version và lịch sử**, không ghi đè âm thầm; CR có tác động và phê duyệt.
7. **Traceability đầy đủ** tới blueprint, SOW, WBS, dữ liệu, giao diện, quyền, test, defect và nghiệm thu.
8. **Coverage có mẫu số rõ**, không dùng liên kết hình thức hoặc phần trăm tổng để che yêu cầu trọng yếu.
9. **Kết quả SIT/UAT có evidence**, actual result, defect, retest và chữ ký owner.
10. **Yêu cầu vận hành có owner sau go-live**, runbook, SLA, log, quyền truy cập và cơ chế xử lý thay đổi.

Danh mục yêu cầu có mã định danh và chủ sở hữu giúp dự án duy trì một nguồn tham chiếu thống nhất từ lúc phát hiện nhu cầu đến khi vận hành ERP. Mỗi yêu cầu cần **một ý nghĩa được xác nhận, một người chịu trách nhiệm, một quyết định có dấu vết và một cách chứng minh kết quả**. Khi các liên kết đó được giữ xuyên suốt, doanh nghiệp có thể kiểm soát phạm vi, tránh bỏ sót yêu cầu, giảm tranh chấp và nghiệm thu hệ thống dựa trên bằng chứng.
