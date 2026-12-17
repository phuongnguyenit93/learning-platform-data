# Ma trận truy vết từ yêu cầu đến thiết kế, cấu hình và kiểm thử

## 1. Vai trò của ma trận truy vết trong triển khai ERP

Một yêu cầu ERP thường đi qua nhiều nhóm và nhiều giai đoạn: người dùng nêu nhu cầu, chủ quy trình xác nhận quy tắc, nhóm thiết kế mô hình To-Be, tư vấn cấu hình hoặc phát triển, nhóm tích hợp kết nối hệ thống, đội kiểm thử xác minh kết quả, rồi chủ nghiệp vụ nghiệm thu. Nếu mỗi nhóm quản lý yêu cầu bằng một danh sách riêng, rất dễ xảy ra tình trạng một yêu cầu bị đổi nghĩa, không có thiết kế thực hiện, không có ca kiểm thử hoặc có ca kiểm thử nhưng không ai biết nó chứng minh yêu cầu nào.

**Ma trận truy vết yêu cầu (Requirements Traceability Matrix – RTM)** là cấu trúc liên kết có kiểm soát giữa yêu cầu và các hiện vật trong vòng đời dự án. RTM giúp trả lời:

- Yêu cầu này xuất phát từ ai, quy trình hoặc mục tiêu nào?
- Ai đã xác nhận nội dung và tiêu chí chấp nhận?
- Yêu cầu được xử lý bằng thiết kế, cấu hình, tùy biến, tích hợp hay quy trình vận hành nào?
- Thay đổi nào đã tác động đến yêu cầu và các hiện vật phụ thuộc?
- Ca kiểm thử nào xác minh yêu cầu, kết quả và bằng chứng ở đâu?
- Còn yêu cầu nào chưa được thiết kế, chưa cấu hình, chưa kiểm thử hoặc chưa nghiệm thu?

Trong dịch vụ **ERP_IMPLEMENTATION**, RTM kết nối việc lựa chọn giải pháp, khảo sát fit–gap, thiết kế quy trình đích, cấu hình, tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban, cutover, nghiệm thu và hỗ trợ vận hành. Ma trận là công cụ kiểm soát xuyên suốt để nhóm dự án chứng minh **đã chuyển yêu cầu được duyệt thành giải pháp có thể kiểm tra và có người chấp nhận**.

RTM không thay thế tài liệu yêu cầu, thiết kế chi tiết, đặc tả cấu hình, test script hay biên bản nghiệm thu. Nó **liên kết và chỉ ra vị trí của những hiện vật đó**, giúp phát hiện khoảng trống và kiểm soát thay đổi.

### Kết quả học tập

Sau bài học, người đọc có thể:

1. Xây dựng cấu trúc ID và phân rã yêu cầu ERP theo mục tiêu, quy trình, chức năng, dữ liệu, tích hợp, bảo mật và vận hành.
2. Tạo liên kết hai chiều từ nguồn yêu cầu đến thiết kế, cấu hình/phát triển, kiểm thử, lỗi và nghiệm thu.
3. Viết tiêu chí chấp nhận có thể quan sát, đo lường và dùng làm cơ sở kiểm thử.
4. Phân biệt trạng thái yêu cầu, trạng thái thực hiện và trạng thái kiểm chứng.
5. Phân tích tác động khi một yêu cầu thay đổi và cập nhật các hiện vật liên quan.
6. Dùng RTM để quản lý độ phủ kiểm thử, khoảng trống nghiệm thu và mức sẵn sàng Go-live.

## 2. Các lớp thông tin trong một yêu cầu có thể truy vết

Một yêu cầu tốt không chỉ là một câu mô tả chức năng. Nó cần có **nguồn, mục tiêu, phạm vi, điều kiện, tiêu chí chấp nhận và người chịu trách nhiệm**.

| Lớp | Câu hỏi | Ví dụ minh họa |
| --- | --- | --- |
| **Mục tiêu kinh doanh** | Doanh nghiệp muốn cải thiện kết quả nào? | Giảm sai lệch giữa hàng nhận và hóa đơn nhà cung cấp |
| **Quy trình** | Yêu cầu áp dụng ở bước nào, đơn vị nào? | Mua hàng đến thanh toán (Procure-to-Pay – P2P) |
| **Yêu cầu nghiệp vụ** | Người dùng cần hệ thống/quy trình làm gì? | Theo dõi số lượng đặt, nhận, chấp nhận và còn mở |
| **Quy tắc nghiệp vụ** | Điều kiện, ngưỡng và ngoại lệ là gì? | Hóa đơn chỉ được ghi trong dung sai đã phê duyệt so với lượng nhận |
| **Yêu cầu hệ thống** | Hệ thống phải cung cấp hành vi nào? | Hiển thị lượng nhận và chặn ghi hóa đơn vượt ngưỡng |
| **Thiết kế** | Giải pháp xử lý ở phân hệ/đối tượng nào? | Luồng PO–GR–Invoice và kiểm soát đối chiếu |
| **Cấu hình/phát triển/tích hợp** | Thực hiện bằng cơ chế nào? | Tham số đối chiếu, workflow phê duyệt hoặc phần mở rộng |
| **Kiểm thử** | Làm thế nào chứng minh hành vi đúng? | Test nhận một phần và hóa đơn vượt lượng nhận |
| **Nghiệm thu** | Ai xác nhận kết quả và bằng chứng nào? | Chủ quy trình mua hàng và kế toán phải trả ký xác nhận |

Các lớp có thể có quan hệ một-nhiều hoặc nhiều-nhiều. Một yêu cầu có thể cần nhiều thành phần thiết kế; một thiết kế dùng chung có thể đáp ứng nhiều yêu cầu. Vì vậy, không nên ép toàn bộ mối liên hệ vào một cột văn bản tự do.

## 3. Phân loại và phân cấp yêu cầu ERP

### 3.1. Các nhóm yêu cầu thường gặp

| Nhóm | Nội dung | Ví dụ |
| --- | --- | --- |
| **Business requirement (BR)** | Mục tiêu và kết quả kinh doanh | Rút ngắn thời gian xử lý đơn mua |
| **Functional requirement (FR)** | Hành vi chức năng của hệ thống | Cho phép nhận hàng một phần và theo dõi số còn mở |
| **Business rule (BRL)** | Quy tắc, điều kiện và giới hạn | Không cho ghi hóa đơn vượt dung sai được duyệt |
| **Data requirement (DR)** | Dữ liệu, chất lượng, cấu trúc, lưu trữ và chuyển đổi | Mã hàng, đơn vị tính, lô và số dư đầu kỳ phải được ánh xạ |
| **Integration requirement (IR)** | Trao đổi dữ liệu và sự kiện giữa hệ thống | Gửi phiếu nhận sang hệ thống kế toán, chống giao dịch trùng |
| **Security/control requirement (SR)** | Phân quyền, SoD, nhật ký, bảo mật | Người tạo nhà cung cấp không tự duyệt thay đổi tài khoản thanh toán |
| **Reporting requirement (RR)** | Báo cáo, chỉ số, truy vấn và phân tích | Báo cáo PO còn mở theo nhà cung cấp và kho |
| **Non-functional requirement (NFR)** | Hiệu năng, khả dụng, khả năng mở rộng, bảo trì, trải nghiệm | Báo cáo trọng yếu hoàn tất trong ngưỡng thời gian đã thỏa thuận |
| **Migration requirement (MR)** | Di chuyển dữ liệu và đối soát | Số dư công nợ chuyển đổi phải truy được tới chứng từ nguồn |
| **Operational requirement (OR)** | Hỗ trợ, giám sát, sao lưu, phục hồi, bàn giao | Lỗi giao diện có cảnh báo và runbook xử lý |
| **Compliance/legal requirement (CR)** | Nghĩa vụ tuân thủ được xác nhận | Lưu trữ chứng từ theo chính sách và quy định áp dụng |

Một yêu cầu có thể mang nhiều nhãn, nhưng nên có **một loại chính** để phân công owner và báo cáo nhất quán. Ví dụ kiểm soát hóa đơn có thể vừa là FR vừa có thuộc tính control; đừng tạo bản ghi trùng chỉ vì yêu cầu có nhiều khía cạnh.

### 3.2. Phân cấp yêu cầu

Một cấu trúc phân cấp có thể dùng:

1. **Business objective:** mục tiêu cấp chương trình hoặc doanh nghiệp.
2. **Business requirement:** năng lực/quy trình cần có.
3. **Stakeholder requirement:** nhu cầu của vai trò hoặc đơn vị cụ thể.
4. **System requirement:** hành vi/chất lượng hệ thống phải đáp ứng.
5. **Design element:** thành phần thiết kế thực hiện yêu cầu.
6. **Build/configuration item:** cấu hình, mã, giao diện, báo cáo hoặc quyền được triển khai.
7. **Verification/validation:** ca kiểm thử, kết quả và xác nhận người dùng.

Không phải dự án nào cũng cần đủ bảy tầng. Dự án nhỏ có thể gộp một số tầng, nhưng **không được làm mất khả năng truy ngược từ yêu cầu tới bằng chứng và người chấp nhận**.

### 3.3. Quy tắc đặt mã ID

ID cần ổn định, duy nhất, không phụ thuộc câu mô tả có thể thay đổi. Ví dụ:

| Tiền tố | Loại bản ghi | Ví dụ |
| --- | --- | --- |
| OBJ | Mục tiêu | OBJ-P2P-01 |
| BR | Yêu cầu nghiệp vụ | BR-P2P-004 |
| FR | Yêu cầu chức năng | FR-P2P-012 |
| NFR | Yêu cầu phi chức năng | NFR-SEC-003 |
| DR | Yêu cầu dữ liệu | DR-MDM-008 |
| IR | Yêu cầu tích hợp | IR-INT-006 |
| DSN | Thành phần thiết kế | DSN-P2P-021 |
| CFG | Hạng mục cấu hình | CFG-ERP-015 |
| DEV | Hạng mục phát triển | DEV-ERP-009 |
| INT | Hạng mục giao diện | INT-WMS-004 |
| TC | Test case | TC-P2P-034 |
| DEF | Defect/issue kiểm thử | DEF-UAT-018 |
| CRQ | Change request | CRQ-ERP-007 |
| ACC | Tiêu chí/biên bản chấp nhận | ACC-P2P-005 |

Không tái sử dụng ID đã hủy cho yêu cầu mới. Nếu yêu cầu được thay thế hoặc chia tách, giữ ID cũ ở trạng thái Superseded/Retired và liên kết tới các ID mới để bảo toàn lịch sử.

## 4. Viết yêu cầu có thể kiểm chứng

### 4.1. Cấu trúc câu yêu cầu

Một mẫu câu có thể dùng:

> **Hệ thống/quy trình phải [hành vi] khi [điều kiện], đối với [đối tượng/phạm vi], và phải [kết quả/kiểm soát quan sát được].**

Ví dụ chưa đủ rõ: “Hệ thống quản lý nhận hàng tốt và đối chiếu hóa đơn chính xác.”

Ví dụ rõ hơn:

> “Khi nhân viên kho ghi nhận phiếu nhận một phần cho đơn mua, hệ thống phải cập nhật số lượng đã nhận và số lượng còn mở theo từng dòng hàng. Khi kế toán nhập hóa đơn, hệ thống phải hiển thị lượng đã nhận và áp dụng dung sai đối chiếu được chủ quy trình phê duyệt; giao dịch vượt ngưỡng phải bị giữ hoặc chuyển phê duyệt theo ma trận quyền.”

### 4.2. Những thuộc tính cần tránh

- Từ mơ hồ: “nhanh”, “thân thiện”, “linh hoạt”, “đầy đủ”, “dễ dùng”, “chính xác tuyệt đối”.
- Nhiều yêu cầu độc lập trong một câu dài, không thể kiểm thử riêng.
- Nêu giải pháp kỹ thuật quá sớm khi chưa xác định vấn đề nghiệp vụ.
- Dùng từ “tự động” nhưng không nói sự kiện kích hoạt, dữ liệu đầu vào và điều kiện lỗi.
- Không chỉ rõ pháp nhân, đơn vị, vai trò, khối lượng hoặc ngoại lệ áp dụng.
- Không có người xác nhận hoặc nguồn phát sinh.

Nếu một câu có nhiều kết quả chấp nhận độc lập, tách thành các ID con. Giữ quan hệ Parent/Child để vẫn truy vết về mục tiêu ban đầu.

### 4.3. Tiêu chí chấp nhận

Tiêu chí chấp nhận (acceptance criteria) phải đủ cụ thể để hai người kiểm thử độc lập có thể xác định cùng một kết quả:

| Thành phần | Câu hỏi |
| --- | --- |
| Tiền điều kiện | Master data, kỳ, trạng thái, quyền và dữ liệu đầu vào đã sẵn sàng chưa? |
| Sự kiện kích hoạt | Người dùng hoặc hệ thống thực hiện hành động gì? |
| Kết quả mong muốn | Trạng thái, số lượng, giá trị, thông báo và bút toán nào phải xuất hiện? |
| Trường hợp biên | Nhận thiếu, gửi trùng, vượt ngưỡng, kỳ khóa hoặc mất kết nối xử lý ra sao? |
| Quyền | Vai trò nào được thực hiện, vai trò nào bị chặn/chuyển duyệt? |
| Bằng chứng | Chứng từ, log, báo cáo, ảnh hoặc chữ ký nào chứng minh? |
| Người chấp nhận | Ai có thẩm quyền xác nhận nghiệp vụ và kiểm soát? |

Có thể dùng cách viết Given–When–Then:

~~~text
Given: PO đã duyệt 100 chiếc, giá 100.000 đồng/chiếc; chưa có lần nhận nào.
When: Thủ kho ghi nhận GR 60 chiếc và xác nhận phiếu.
Then:
  - Số lượng đã nhận là 60 chiếc.
  - Số lượng còn mở là 40 chiếc.
  - Giá trị tương ứng lượng nhận là 6.000.000 đồng.
  - Chứng từ nhận tham chiếu đúng PO và kho.
  - Không thể ghi nhận cùng sự kiện nhận lần thứ hai bằng cách gửi lại thông điệp cũ.
~~~

Các số liệu trên chỉ là **ví dụ minh họa** để diễn đạt tiêu chí; dự án thực phải dùng dữ liệu đã được chủ quy trình phê duyệt.

## 5. Cấu trúc một ma trận truy vết hiệu quả

### 5.1. Các nhóm cột nên có

| Nhóm trường | Cột gợi ý | Mục đích |
| --- | --- | --- |
| Nhận diện | Requirement ID, Title, Type, Parent ID | Định danh và phân cấp |
| Nguồn gốc | Source ID, Source document, Stakeholder, Process | Biết yêu cầu đến từ đâu |
| Quản trị | Owner, Approver, Priority, Status, Baseline version | Kiểm soát nội dung và phê duyệt |
| Mô tả | Statement, Rationale, Scope, Assumption, Constraint | Hiểu chính xác yêu cầu |
| Chấp nhận | Acceptance criteria, Verification method, Acceptance owner | Biết thế nào là đạt |
| Thiết kế | Process ID, Design ID, Solution component, Fit-gap status | Truy tới giải pháp |
| Thực hiện | Config ID, Dev ID, Interface ID, Role ID, Report ID | Truy tới cấu hình/phát triển |
| Kiểm thử | Test case ID, Test level, Test result, Evidence link | Chứng minh kết quả |
| Vấn đề/thay đổi | Defect ID, Change Request ID, Impact status | Quản lý sai lệch và thay đổi |
| Nghiệm thu | Acceptance status, Sign-off reference, Date | Chứng minh được chấp nhận |

Không nhất thiết tất cả cột đều nằm trong một bảng tính. Với dự án lớn, có thể lưu yêu cầu trong công cụ quản lý yêu cầu, thiết kế trong kho tài liệu, test trong hệ thống test management và cấu hình trong backlog; RTM phải giữ **ID và liên kết ổn định** giữa các nguồn.

### 5.2. Mô hình liên kết nhiều-nhiều

Một yêu cầu có thể ánh xạ đến nhiều design element và test case; một test case có thể kiểm chứng nhiều yêu cầu. Vì vậy nên dùng bảng liên kết riêng khi cần chi tiết:

| Requirement ID | Artifact type | Artifact ID | Quan hệ | Ghi chú |
| --- | --- | --- | --- | --- |
| FR-P2P-012 | Design | DSN-P2P-021 | Implemented by | Luồng PO–GR–Invoice |
| FR-P2P-012 | Config | CFG-ERP-015 | Configured by | Dung sai đối chiếu |
| FR-P2P-012 | Test | TC-P2P-034 | Verified by | Nhận một phần |
| FR-P2P-012 | Test | TC-P2P-035 | Verified by | Hóa đơn vượt lượng nhận |
| NFR-SEC-003 | Role | ROLE-AP-02 | Enforced by | Phân tách nhập và duyệt |
| NFR-SEC-003 | Test | TC-SEC-018 | Verified by | Người nhập thử tự duyệt |

Các quan hệ nên được chuẩn hóa, ví dụ **derived from, decomposed into, implemented by, configured by, integrated through, verified by, accepted by, supersedes, conflicts with**. Đừng chỉ ghi một danh sách ID trong ô ghi chú mà không xác định ý nghĩa quan hệ.

## 6. Truy vết hai chiều

### 6.1. Truy vết xuôi (forward traceability)

Đi từ mục tiêu/yêu cầu tới thiết kế, cấu hình, test và nghiệm thu. Nó trả lời:

- Yêu cầu đã được giải quyết bằng thành phần nào?
- Đã có test case chưa?
- Test case đã chạy trên môi trường và phiên bản nào?
- Kết quả có đạt và ai xác nhận?
- Còn phần nào chưa được kiểm thử hoặc chưa nghiệm thu?

Truy vết xuôi giúp phát hiện **yêu cầu bị bỏ quên**: yêu cầu tồn tại trong danh sách nhưng không có design/config/test.

### 6.2. Truy vết ngược (backward traceability)

Đi từ cấu hình, code, test, báo cáo hoặc chứng từ trở về yêu cầu đã được phê duyệt. Nó trả lời:

- Cấu hình hoặc tùy biến này phục vụ yêu cầu nào?
- Tại sao có một báo cáo, field hoặc role mới?
- Test case đang kiểm thử yêu cầu nào?
- Một thay đổi kỹ thuật có được phê duyệt và có căn cứ nghiệp vụ không?

Truy vết ngược giúp phát hiện **phạm vi phát sinh không có căn cứ**: code hoặc cấu hình không gắn với yêu cầu, có nguy cơ tăng chi phí, rủi ro nâng cấp và gánh nặng vận hành.

### 6.3. Sơ đồ luồng truy vết

~~~mermaid
flowchart LR
    A["Mục tiêu / nguồn yêu cầu"] --> B["Requirement ID và tiêu chí chấp nhận"]
    B --> C["Quy trình To-Be / quy tắc"]
    C --> D["Thiết kế giải pháp / fit-gap"]
    D --> E["Cấu hình / tùy biến / tích hợp / quyền"]
    E --> F["Test case và dữ liệu kiểm thử"]
    F --> G["Kết quả, defect và bằng chứng"]
    G --> H["Nghiệm thu / sign-off"]
    H --> I["Vận hành / runbook / KPI"]
    I -. "phản hồi thay đổi" .-> B
~~~

Khi một yêu cầu thay đổi, phải lần theo cả hai hướng để xác định các hiện vật cần sửa và các test cần chạy lại. Sơ đồ chỉ mô tả quan hệ khái niệm; trong RTM thực tế mỗi mũi tên phải gắn với ID và trạng thái.

## 7. Quy trình lập RTM từ đầu dự án

### Bước 1 – Thu thập nguồn và xác định chủ sở hữu

Nguồn có thể là business case, hợp đồng, quy trình hiện tại, workshop, biên bản quyết định, quy định áp dụng, yêu cầu của phòng ban, kết quả fit–gap và các vấn đề đã phát hiện. Mỗi yêu cầu cần ghi **nguồn cụ thể**, người đề xuất và người có thẩm quyền xác nhận.

Không biến mọi ý kiến phỏng vấn thành yêu cầu đã duyệt. Gắn trạng thái **Draft/Proposed** cho yêu cầu mới, và giữ nguồn gốc để truy lại khi có xung đột.

### Bước 2 – Chuẩn hóa và phân rã

Loại bỏ trùng lặp, tách câu nhiều ý, làm rõ phạm vi, đối tượng, điều kiện và ngoại lệ. Gắn loại, mức ưu tiên, owner, rationale và tiêu chí chấp nhận.

### Bước 3 – Phân tích phụ thuộc và xung đột

Một yêu cầu có thể mâu thuẫn với yêu cầu khác, chính sách hiện hành hoặc giới hạn sản phẩm. Ghi rõ conflict ID, bên cần quyết, phương án và quyết định. Không tự chọn một quy tắc rồi xóa yêu cầu còn lại.

### Bước 4 – Đánh giá fit–gap và thiết kế To-Be

Mỗi yêu cầu phải có kết quả đánh giá:

- **Fit chuẩn:** đáp ứng bằng khả năng sẵn có đã được xác minh trong phạm vi phiên bản.
- **Fit cấu hình:** đáp ứng bằng tham số/quy trình cấu hình được hỗ trợ.
- **Gap tùy biến:** cần phát triển thêm.
- **Gap tích hợp:** cần hệ thống hoặc giao diện khác.
- **Workaround:** quy trình thủ công/ngoài hệ thống được chấp nhận có kiểm soát.
- **Pending/Unknown:** chưa đủ bằng chứng hoặc chưa có quyết định.

Liên kết từng kết luận tới design ID, giải pháp, phiên bản và bằng chứng. Một lời hứa từ nhà cung cấp chưa phải là Fit đã kiểm chứng.

### Bước 5 – Liên kết cấu hình và phát triển

Gắn requirement với config item, code/story, API, role, workflow, báo cáo, migration mapping và tài liệu vận hành. Nếu một cấu hình phục vụ nhiều yêu cầu, tạo nhiều quan hệ thay vì sao chép cấu hình thành nhiều bản ghi.

### Bước 6 – Xác định phương pháp xác minh

Mỗi yêu cầu cần phương pháp phù hợp: inspection, analysis, demonstration hoặc test. Yêu cầu tài chính, dữ liệu và quyền thường cần test với bằng chứng; yêu cầu về tài liệu có thể cần inspection; yêu cầu hiệu năng cần phép đo với tải và điều kiện xác định.

### Bước 7 – Liên kết test case và kết quả

Test case phải chỉ rõ yêu cầu được kiểm tra, tiền điều kiện, dữ liệu, vai trò, bước chạy, expected result và evidence. Sau khi chạy, ghi **Pass/Fail/Blocked/Not Run**, defect nếu có và lần chạy lại.

### Bước 8 – Xác nhận và nghiệm thu

Chủ quy trình xác nhận kết quả nghiệp vụ; kế toán/chủ dữ liệu xác nhận dữ liệu và số liệu thuộc phạm vi; IT xác nhận kỹ thuật; người có thẩm quyền ký nghiệm thu theo điều lệ. RTM phải liên kết tới **biên bản hoặc quyết định sign-off** có thể truy cập.

## 8. Ví dụ RTM xuyên suốt: kiểm soát nhận hàng và hóa đơn mua

Ví dụ dưới đây dùng dữ liệu giả định để minh họa cách lập ma trận, không đại diện cho dữ liệu thật của doanh nghiệp.

### 8.1. Yêu cầu nguồn

Mục tiêu kinh doanh **OBJ-P2P-01**: giảm sai lệch giữa hàng nhận và hóa đơn nhà cung cấp.

Yêu cầu nghiệp vụ **BR-P2P-004**: bộ phận mua hàng và kế toán phải theo dõi được lượng đặt, lượng nhận, lượng bị từ chối và lượng còn mở theo từng dòng PO.

Yêu cầu chức năng **FR-P2P-012**:

> Khi nhân viên kho ghi nhận nhận hàng một phần cho đơn mua, ERP phải cập nhật số lượng đã nhận và số lượng còn mở. Khi kế toán phải trả nhập hóa đơn, ERP phải hiển thị lượng nhận được chấp nhận và áp dụng dung sai đối chiếu đã được phê duyệt. Giao dịch vượt dung sai phải được giữ hoặc chuyển phê duyệt, không được tự ghi sổ như giao dịch đạt.

Quy tắc **BRL-P2P-006**: trong ví dụ, dung sai số lượng bằng **0**; hóa đơn chỉ được ghi cho số lượng đã nhận và được chấp nhận. Đây là giả định riêng của bài tập, không phải quy tắc bắt buộc cho mọi doanh nghiệp.

### 8.2. Tiêu chí chấp nhận

| ID | Tiêu chí | Cách xác minh |
| --- | --- | --- |
| AC-012-01 | PO đặt 100 chiếc, nhận 60 chiếc thì PO hiển thị đã nhận 60 và còn mở 40 | Đối chiếu PO trước/sau GR |
| AC-012-02 | Với giá 100.000 đồng/chiếc, giá trị tương ứng lượng nhận là 6.000.000 đồng | Tính lại từ số lượng và đơn giá, so với báo cáo |
| AC-012-03 | Hóa đơn 61 chiếc bị giữ/chặn vì vượt dung sai 0 | Test bản nháp/ghi sổ bằng tài khoản kế toán |
| AC-012-04 | Hóa đơn đúng 60 chiếc có thể được xử lý theo workflow phê duyệt | Test vai trò, trạng thái và bút toán |
| AC-012-05 | Gửi lại cùng sự kiện nhận không tạo phiếu nhận thứ hai | Test idempotency và đối soát chứng từ |

### 8.3. Bảng RTM minh họa

| Requirement ID | Design ID | Config/Build ID | Test ID | Kết quả minh họa | Bằng chứng/owner |
| --- | --- | --- | --- | --- | --- |
| BR-P2P-004 | DSN-P2P-021 | CFG-ERP-015 | TC-P2P-034 | Pending | Sơ đồ luồng PO–GR–Invoice; owner mua hàng |
| FR-P2P-012 | DSN-P2P-021 | CFG-ERP-015 | TC-P2P-034, TC-P2P-035 | Chưa chạy | Cấu hình đối chiếu; owner kế toán AP |
| BRL-P2P-006 | DSN-CTRL-009 | CFG-ERP-015 | TC-P2P-035 | Chưa chạy | Quyết định dung sai; chủ quy trình |
| NFR-SEC-003 | DSN-SEC-004 | ROLE-AP-02 | TC-SEC-018 | Chưa chạy | Ma trận quyền/SoD; IT Security |
| IR-INT-006 | DSN-INT-011 | INT-WMS-004 | TC-INT-022 | Chưa chạy | Hợp đồng sự kiện và log retry; Integration Lead |

**Các ID design/config/test và trạng thái trong bảng chỉ là ví dụ về cấu trúc RTM.** Chúng không khẳng định một cấu hình ERP thật đã tồn tại hay test đã được chạy. Trong dự án, không điền Pass cho đến khi có run ID, kết quả quan sát, evidence link và người xác nhận.

### 8.4. Ví dụ lần theo một yêu cầu

Với **FR-P2P-012**:

1. Nguồn: workshop P2P và biên bản chủ quy trình phê duyệt BR-P2P-004.
2. Thiết kế: DSN-P2P-021 mô tả trạng thái PO/GR/Invoice và quy tắc dung sai.
3. Cấu hình: CFG-ERP-015 thiết lập đối chiếu theo lượng nhận; ROLE-AP-02 giới hạn quyền ghi hóa đơn.
4. Kiểm thử: TC-P2P-034 kiểm nhận 60/100; TC-P2P-035 thử hóa đơn 61; TC-SEC-018 kiểm soát vai trò.
5. Bằng chứng: phiếu nhận, PO sau nhận, trạng thái hóa đơn, log và kết quả test.
6. Nghiệm thu: chủ quy trình mua hàng và kế toán AP ký xác nhận theo tiêu chí; issue còn mở được ghi rõ.

Nếu TC-P2P-034 đạt nhưng TC-P2P-035 chưa chạy, yêu cầu chỉ được xác nhận **một phần**. Không dùng một test case thành công để kết luận toàn bộ FR-P2P-012 đã đạt.

## 9. Trạng thái yêu cầu, trạng thái thực hiện và trạng thái kiểm thử

Ba nhóm trạng thái này nên tách riêng vì chúng trả lời các câu hỏi khác nhau.

### 9.1. Trạng thái yêu cầu

| Trạng thái | Ý nghĩa |
| --- | --- |
| Draft | Đang soạn, chưa xác nhận |
| Proposed | Đã đề xuất, chờ owner/phê duyệt |
| Approved/Baselined | Đã được phê duyệt và đưa vào baseline |
| Changed | Có thay đổi đang chờ phê duyệt hoặc đánh giá tác động |
| Superseded | Được thay thế bởi yêu cầu mới, giữ liên kết lịch sử |
| Rejected/Deferred | Bị từ chối hoặc hoãn theo quyết định |

### 9.2. Trạng thái thực hiện

| Trạng thái | Ý nghĩa |
| --- | --- |
| Not assessed | Chưa đánh giá giải pháp |
| Fit – standard | Đáp ứng bằng chức năng chuẩn đã xác minh |
| Fit – configuration | Đáp ứng bằng cấu hình |
| Gap – customization | Cần tùy biến |
| Gap – integration | Cần tích hợp |
| Workaround | Có giải pháp tạm hoặc thao tác ngoài hệ thống |
| In design / In build | Đang thiết kế hoặc thực hiện |
| Implemented | Đã cấu hình/phát triển, chưa mặc nhiên là đã kiểm thử |
| Blocked | Bị chặn bởi phụ thuộc hoặc quyết định |

### 9.3. Trạng thái kiểm chứng

| Trạng thái | Ý nghĩa |
| --- | --- |
| Not planned | Chưa có phương pháp/test |
| Not run | Đã có test nhưng chưa chạy |
| Passed | Đã chạy và đạt tiêu chí |
| Failed | Đã chạy nhưng không đạt |
| Blocked | Không thể chạy do điều kiện chưa sẵn sàng |
| Partial | Chỉ một phần tiêu chí được chứng minh |
| Accepted with deviation | Được chấp nhận ngoại lệ theo đúng thẩm quyền |

Một yêu cầu có thể là **Approved + Implemented + Not run**; không được hiển thị như đã hoàn tất. Tương tự, test Passed không có nghĩa yêu cầu đã được chủ nghiệp vụ ký nghiệm thu nếu quy trình yêu cầu sign-off.

## 10. Quản lý thay đổi yêu cầu và phân tích tác động

Yêu cầu ERP thường thay đổi khi phát hiện ngoại lệ, thay chính sách, thay nhà cung cấp, bổ sung pháp nhân hoặc có kết quả kiểm thử mới. RTM phải giúp trả lời **một thay đổi kéo theo những gì** trước khi được phê duyệt.

### 10.1. Quy trình thay đổi

1. Tạo Change Request (CRQ) với lý do, người đề xuất và ngày.
2. Xác định yêu cầu gốc, baseline hiện hành và khác biệt trước/sau.
3. Truy ngược các quy trình, design, config, code, API, role, data mapping, report, test case, tài liệu và hợp đồng liên quan.
4. Đánh giá tác động lịch, chi phí, nguồn lực, dữ liệu, bảo mật, hiệu năng, migration, vận hành và nghiệm thu.
5. Lập phương án, phân tích rủi ro, xác định tiêu chí test hồi quy và người phê duyệt.
6. Cập nhật requirement version và các liên kết sau khi CR được chấp thuận.
7. Chạy lại test bị ảnh hưởng, đóng issue và cập nhật RTM.

### 10.2. Ví dụ phân tích tác động

Giả sử dung sai hóa đơn ban đầu bằng **0**, sau workshop kế toán đề xuất cho phép lệch tối đa **1 chiếc** nếu có phê duyệt. Thay đổi này ảnh hưởng:

- **BRL-P2P-006:** quy tắc dung sai cần version mới và quyết định của owner.
- **DSN-P2P-021:** thiết kế luồng giữ/chuyển duyệt.
- **CFG-ERP-015:** tham số dung sai và workflow.
- **ROLE-AP-02:** quyền phê duyệt ngoại lệ và giới hạn giá trị.
- **TC-P2P-035:** test 61 chiếc phải cập nhật expected result; thêm test đúng 61 nhưng chưa được duyệt và sau duyệt.
- **Tài liệu vận hành:** runbook xử lý invoice variance.
- **Đào tạo:** hướng dẫn kế toán và người phê duyệt.

Không chỉ sửa con số trong cấu hình. Nếu bỏ qua quyền duyệt hoặc test hồi quy, yêu cầu mới có thể mở ra lỗ hổng kiểm soát.

### 10.3. Quản lý phiên bản và baseline

Mỗi baseline cần mã phiên bản, ngày hiệu lực, người phê duyệt và phạm vi. Không ghi đè lịch sử câu yêu cầu cũ; lưu **version, change reason, approved by, effective date**. Khi yêu cầu bị thay thế, trạng thái cũ là Superseded và liên kết đến ID mới. Các test và tài liệu phải chỉ rõ đang kiểm tra version nào.

## 11. RTM cho dữ liệu, tích hợp và phân quyền

### 11.1. Truy vết yêu cầu dữ liệu

Yêu cầu dữ liệu không chỉ là “chuyển đủ dữ liệu”. Cần liên kết:

- Nguồn dữ liệu, chủ dữ liệu, hệ thống nguồn và kỳ chốt.
- Data dictionary, định dạng, đơn vị tính, quy tắc mã và chất lượng.
- Mapping nguồn–đích, chuyển đổi, default, loại bỏ, deduplication và xử lý lỗi.
- Batch/migration object, lần chạy, số bản ghi thành công/thất bại.
- Báo cáo đối soát số lượng, giá trị, quan hệ chứng từ và chữ ký chủ dữ liệu.
- Test case kiểm tra bản ghi thiếu/trùng, giá trị biên và khả năng chạy lại an toàn.

Ví dụ **DR-MIG-008**: “Mọi số dư công nợ mở tại thời điểm cutover phải được chuyển với mã đối tác, tiền tệ, ngày đến hạn và tham chiếu chứng từ nguồn; tổng số dư theo tài khoản/cặp pháp nhân phải đối soát theo ngưỡng được duyệt.” RTM phải liên kết đến mapping, file/batch, báo cáo và biên bản đối soát.

### 11.2. Truy vết yêu cầu tích hợp

Một yêu cầu tích hợp nên liên kết đến:

1. Sự kiện và nguồn sự thật.
2. API/message contract, schema, field mapping và version.
3. Xác thực, quyền, mã lỗi, timeout, retry, idempotency và thứ tự sự kiện.
4. Log, cảnh báo, hàng đợi lỗi và runbook.
5. Test thành công, test lỗi, gửi trùng, mất kết nối và đối soát hai đầu.

Ví dụ **IR-INT-006**: “Khi WMS gửi cùng mã sự kiện nhận hàng lại do timeout, ERP không được tạo phiếu nhận thứ hai.” Test cần chứng minh **một giao dịch nghiệp vụ duy nhất**, không chỉ API trả HTTP 200.

### 11.3. Truy vết bảo mật và SoD

Với yêu cầu quyền, RTM cần liên kết **vai trò → chức năng/dữ liệu được truy cập → quy tắc phê duyệt → test trái quyền → log → người chấp nhận**. Ví dụ một yêu cầu cấm người tạo nhà cung cấp tự sửa tài khoản ngân hàng rồi tự duyệt thanh toán cần ít nhất:

- Thiết kế ma trận vai trò và xung đột quyền.
- Cấu hình role/approval workflow.
- Tài khoản thử đúng vai trò.
- Test hành động hợp lệ và hành động bị cấm.
- Audit log thể hiện người, thời gian, thay đổi và kết quả.

Một test chạy bằng super-admin không chứng minh yêu cầu SoD đã đạt.

## 12. Độ phủ truy vết và chỉ số kiểm soát

RTM giúp định lượng khoảng trống, nhưng phải xác định mẫu số và điều kiện trước khi báo cáo.

### 12.1. Chỉ số thường dùng

| Chỉ số | Công thức gợi ý | Ý nghĩa |
| --- | --- | --- |
| **Design coverage** | Số yêu cầu đã liên kết thiết kế được chấp nhận / tổng yêu cầu trong phạm vi | Phát hiện yêu cầu chưa có cách giải quyết |
| **Build/config coverage** | Số yêu cầu có hiện vật thực hiện được xác nhận / tổng yêu cầu trong phạm vi | Phát hiện khoảng trống triển khai |
| **Test coverage** | Số yêu cầu có ít nhất một test case phù hợp / tổng yêu cầu cần kiểm chứng | Phát hiện yêu cầu chưa có cách xác minh |
| **Execution coverage** | Số yêu cầu có test đã chạy / tổng yêu cầu cần kiểm chứng | Phân biệt có test với đã thực thi |
| **Pass rate** | Số lần chạy đạt / tổng lần chạy hợp lệ | Đánh giá kết quả test, cần phân tích theo mức trọng yếu |
| **Acceptance coverage** | Số yêu cầu đã được người có thẩm quyền chấp nhận / tổng yêu cầu cần nghiệm thu | Theo dõi readiness nghiệm thu |
| **Orphan design/build** | Số design/config/code không liên kết yêu cầu hoặc change được duyệt | Phát hiện phạm vi không có căn cứ |
| **Open trace links** | Số liên kết thiếu, hỏng hoặc chưa xác nhận | Phát hiện dữ liệu RTM chưa đáng tin |

Ví dụ có **80 yêu cầu** trong baseline; **68** có thiết kế được duyệt, **60** có cấu hình/phát triển được xác nhận, **64** có test case, **52** đã chạy và **49** đã pass. Khi đó:

- Design coverage = 68/80 = **85%**.
- Build/config coverage = 60/80 = **75%**.
- Test coverage = 64/80 = **80%**.
- Execution coverage = 52/80 = **65%**.
- Pass coverage trên toàn baseline = 49/80 = **61,25%**.
- Pass rate trên các lần chạy đã thực hiện (nếu đúng một lần cho mỗi yêu cầu trong ví dụ) = 49/52 ≈ **94,23%**.

Hai con số **61,25%** và **94,23%** trả lời hai câu hỏi khác nhau. Pass rate cao không che được việc còn nhiều yêu cầu chưa chạy. Nếu một yêu cầu có nhiều test case, cần định nghĩa cách tổng hợp: yêu cầu chỉ “đạt” khi tất cả test bắt buộc của nó đạt, hoặc khi các tiêu chí chấp nhận đã được chứng minh đầy đủ.

### 12.2. Không để phần trăm che khuất yêu cầu trọng yếu

Một yêu cầu bảo mật hoặc đối soát tài chính bắt buộc chưa có test không thể được bù bởi hàng chục yêu cầu giao diện đã pass. Báo cáo nên phân tầng:

- **Must-have / regulatory / financial control:** tiêu chí gate riêng.
- **High priority:** yêu cầu trọng yếu về vận hành.
- **Medium/Low:** các cải tiến hoặc tiện ích.

Luôn trình bày danh sách ID chưa đạt, owner, hạn xử lý và quyết định rủi ro bên cạnh phần trăm tổng.

## 13. Quản lý chất lượng dữ liệu RTM

Một ma trận nhiều dòng nhưng thiếu liên kết, dùng ID trùng hoặc trạng thái không cập nhật có thể tạo **cảm giác kiểm soát giả**.

### 13.1. Quy tắc kiểm soát

- Mỗi Requirement ID duy nhất, không tái sử dụng sau khi retire.
- Mỗi yêu cầu có owner, nguồn, trạng thái, ưu tiên và tiêu chí chấp nhận.
- Mọi yêu cầu đã baselined phải có đường truy vết tới thiết kế và phương pháp xác minh; ngoại lệ phải được ghi nhận.
- Mỗi test case liên kết đúng requirement/version và có expected result.
- Mỗi defect liên kết test run, requirement bị ảnh hưởng và phiên bản sửa.
- Mỗi cấu hình/phát triển trọng yếu có nguồn yêu cầu hoặc CR được phê duyệt.
- Không dùng đường dẫn tệp dễ thay đổi làm ID duy nhất; lưu cả ID hiện vật và link.
- Kiểm tra liên kết hỏng, ID không tồn tại, test không có requirement, requirement không có test.
- Giữ lịch sử thay đổi và người cập nhật; không ghi đè bằng chứng đã ký.

### 13.2. Kiểm tra tự động có thể áp dụng

Với dự án dùng công cụ hoặc bảng dữ liệu có cấu trúc, có thể tạo các kiểm tra:

| Kiểm tra | Điều kiện phát hiện |
| --- | --- |
| ID trùng | Hai bản ghi có cùng Requirement ID |
| Yêu cầu thiếu owner | Owner rỗng hoặc không còn hiệu lực |
| Yêu cầu Approved không có acceptance criteria | Không có tiêu chí để kiểm chứng |
| Requirement không có design | Không có quan hệ Implemented by |
| Requirement không có test | Không có test case hợp lệ |
| Test Pass không có evidence | Thiếu run ID, thời gian hoặc evidence link |
| Defect không liên kết requirement | Không đánh giá được tác động và regression |
| Build không có nguồn phê duyệt | Không rõ vì sao có chức năng/config/code |
| Link trỏ tới version cũ | Kết quả kiểm thử không khớp baseline hiện tại |

Kiểm tra tự động chỉ phát hiện **cấu trúc và tính đầy đủ của liên kết**; người có chuyên môn vẫn cần đánh giá liên kết có đúng ý nghĩa hay không.

## 14. Vai trò và trách nhiệm quản trị RTM

| Vai trò | Trách nhiệm chính | Quyết định/đầu ra |
| --- | --- | --- |
| **Business owner / Process owner** | Đề xuất, làm rõ, ưu tiên và xác nhận yêu cầu nghiệp vụ | Yêu cầu và tiêu chí chấp nhận được duyệt |
| **Business analyst** | Chuẩn hóa, phân rã, gán ID, duy trì trace links | Requirement baseline và RTM nhất quán |
| **Solution architect / Functional lead** | Ánh xạ yêu cầu vào To-Be và thiết kế giải pháp | Design ID, fit–gap, kiến trúc |
| **Configuration/Development lead** | Liên kết yêu cầu tới cấu hình, code, báo cáo và workflow | Build/config evidence |
| **Data owner / Data lead** | Xác nhận dữ liệu, mapping và đối soát | DR, migration mapping, sign-off dữ liệu |
| **Integration lead** | Quản lý yêu cầu và hiện vật tích hợp | Interface contract, test và log |
| **Test manager / QA** | Xây test strategy, liên kết test, theo dõi coverage và defect | Test evidence, test exit report |
| **Security / Control owner** | Xác nhận SoD, quyền, audit và kiểm soát | Ma trận quyền và bằng chứng kiểm soát |
| **PMO / Project manager** | Quản trị baseline, thay đổi, báo cáo khoảng trống | Quyết định, change log và readiness |
| **Sponsor / Steering Committee** | Quyết định thay đổi lớn, phạm vi, rủi ro và nghiệm thu theo thẩm quyền | Phê duyệt baseline, gate và risk acceptance |

RTM có thể được BA quản trị hằng ngày, nhưng **BA không tự sở hữu nội dung nghiệp vụ**. Owner của yêu cầu phải xác nhận ý nghĩa và tiêu chí; người có thẩm quyền phê duyệt phải ký theo governance dự án.

## 15. Liên kết RTM với kiểm thử, nghiệm thu và Go-live

### 15.1. Trước SIT

- Yêu cầu trong phạm vi SIT đã được baseline hoặc có version được phê duyệt.
- Design, cấu hình, giao diện và dữ liệu thử có liên kết.
- Test case có tiền điều kiện, bước, expected result, vai trò và dữ liệu.
- Các phụ thuộc môi trường, quyền, API và master data đã được xác nhận.
- Có tiêu chí exit và cách xử lý test blocked.

### 15.2. Trước UAT

- Chủ quy trình đã xác nhận yêu cầu và acceptance criteria.
- Test cover luồng bình thường, ngoại lệ và quyền theo vai trò.
- Dữ liệu UAT được phê duyệt, có thể đối soát và không chứa dữ liệu nhạy cảm ngoài phạm vi.
- Defect có mức độ, owner, hạn và tác động requirement rõ.
- Key user biết yêu cầu nào cần ký và bằng chứng nào cần lưu.

### 15.3. Trước nghiệm thu/Go-live

- Yêu cầu bắt buộc đã có kết quả kiểm chứng và sign-off phù hợp.
- Yêu cầu chưa đạt hoặc chưa chạy có quyết định rõ: khắc phục, hoãn, chấp nhận ngoại lệ hay loại khỏi phạm vi theo đúng thẩm quyền.
- Dữ liệu chuyển đổi và đối soát có liên kết tới yêu cầu migration.
- Quyền, audit, tích hợp và runbook có test/evidence.
- RTM phản ánh đúng baseline cuối cùng, không còn liên kết mồ côi trọng yếu.
- Các yêu cầu vận hành sau Go-live có owner, SLA/OLA, tài liệu và kế hoạch tiếp nhận.

Không dùng một tỷ lệ pass tổng để thay cho quyết định Go/No-Go. Một tiêu chí tài chính, bảo mật hoặc dữ liệu trọng yếu chưa đạt có thể là **gate**, dù phần trăm chung cao.

## 16. Mẫu biểu RTM có thể áp dụng

### 16.1. Mẫu danh mục yêu cầu

| Requirement ID | Tên ngắn | Loại | Nguồn | Owner | Ưu tiên | Acceptance criteria | Status/version |
| --- | --- | --- | --- | --- | --- | --- | --- |
| FR-P2P-012 | Nhận hàng một phần và đối chiếu hóa đơn | Functional | Workshop P2P-03 | Process Owner P2P | Must | AC-012-01 đến AC-012-05 | Approved v1.0 |
| DR-MIG-008 | Chuyển số dư công nợ có chi tiết | Data/Migration | Data workshop-02 | Data Owner AP | Must | Đối soát theo đối tác, tiền tệ và chứng từ | Proposed v0.3 |
| IR-INT-006 | Chống ghi nhận trùng sự kiện WMS | Integration | Interface inventory-04 | Integration Owner | High | Cùng event ID chỉ tạo một giao dịch | Approved v1.0 |

Các dòng là ví dụ cấu trúc, không phải yêu cầu đã được phê duyệt trong dự án thật.

### 16.2. Mẫu liên kết hiện vật

| Requirement ID | Process ID | Design ID | Config/Dev/Interface ID | Test ID | Defect ID | Acceptance reference |
| --- | --- | --- | --- | --- | --- | --- |
| FR-P2P-012 | PROC-P2P-01 | DSN-P2P-021 | CFG-ERP-015 | TC-P2P-034/035 | DEF-UAT-018 | ACC-P2P-005 |
| DR-MIG-008 | PROC-MIG-02 | DSN-DATA-006 | MIG-LOAD-011 | TC-MIG-022 | — | Chưa ký |
| IR-INT-006 | PROC-INT-03 | DSN-INT-011 | INT-WMS-004 | TC-INT-022 | — | Chưa ký |

### 16.3. Mẫu báo cáo khoảng trống

| Requirement ID | Khoảng trống | Mức ảnh hưởng | Owner | Hành động | Hạn | Trạng thái |
| --- | --- | --- | --- | --- | --- | --- |
| FR-P2P-012 | Chưa chạy test hóa đơn vượt lượng nhận | Cao – kiểm soát AP | Test Lead / AP Owner | Bổ sung TC-P2P-035 và chạy UAT | Ngày được duyệt | Open |
| DR-MIG-008 | Thiếu đối soát chi tiết theo chứng từ | Rất cao – dữ liệu đầu kỳ | Data Lead | Bổ sung báo cáo và chữ ký Data Owner | Ngày được duyệt | Blocked |
| IR-INT-006 | Chưa thử gửi lại cùng event ID | Cao – nguy cơ trùng giao dịch | Integration Lead | Chạy SIT retry/idempotency | Ngày được duyệt | Open |

### 16.4. Mẫu sign-off yêu cầu

Biên bản xác nhận một nhóm yêu cầu nên ghi:

1. Mã dự án, phạm vi/phân hệ, baseline/version.
2. Danh sách Requirement ID và acceptance criteria.
3. Design/config/build version liên quan.
4. Test ID, lần chạy, môi trường, kết quả và evidence link.
5. Defect còn mở, mức độ, workaround và quyết định ngoại lệ.
6. Người xác nhận nghiệp vụ, dữ liệu, kế toán, bảo mật hoặc IT tùy yêu cầu.
7. Người phê duyệt cuối, ngày ký và điều kiện kèm theo.

## 17. Bài tập thực hành

### 17.1. Đề bài

Một doanh nghiệp phân phối triển khai ERP cho quy trình mua hàng, kho và kế toán phải trả. Sau workshop, nhóm có ba nhu cầu:

- **Nhu cầu A:** kho nhận hàng nhiều đợt; kế toán chỉ được ghi hóa đơn theo lượng đã nhận và chấp nhận, trong dung sai đã phê duyệt.
- **Nhu cầu B:** khi WMS gửi lại cùng thông điệp nhận hàng sau timeout, ERP không được tạo phiếu nhận trùng.
- **Nhu cầu C:** người lập nhà cung cấp không được tự thay tài khoản ngân hàng và tự duyệt thanh toán cho nhà cung cấp đó.

Nhóm dự án đã có các hiện vật sau (giả định):

| ID hiện vật | Mô tả |
| --- | --- |
| DSN-01 | Thiết kế luồng PO–GR–Invoice |
| CFG-01 | Cấu hình đối chiếu hóa đơn theo lượng nhận |
| INT-01 | API nhận sự kiện từ WMS |
| ROLE-01 | Ma trận quyền AP và nhà cung cấp |
| TC-01 | Test nhận hàng một phần |
| TC-02 | Test gửi lại cùng event ID |
| TC-03 | Test người tạo nhà cung cấp tự duyệt thanh toán |
| EVD-01 | Phiếu nhận và PO sau nhận của một lần chạy |
| EVD-02 | Log giao diện của lần gửi lại |

**Yêu cầu bài tập:**

1. Tạo ba Requirement ID và phân loại đúng cho nhu cầu A, B, C.
2. Viết acceptance criteria có thể đo/quan sát cho mỗi yêu cầu.
3. Ánh xạ các requirement tới design/config/integration/role và test ID phù hợp.
4. Xác định EVD-01 và EVD-02 chứng minh được gì, chưa chứng minh được gì.
5. Giả sử TC-01 Pass nhưng TC-02 chưa chạy; trạng thái yêu cầu A và B cần ghi thế nào?
6. Nếu nhu cầu A thay dung sai từ 0 lên 1 chiếc, liệt kê các liên kết cần phân tích tác động và test hồi quy.
7. Nêu điều kiện nào phải đạt trước khi chủ quy trình ký UAT.

### 17.2. Gợi ý tự đối chiếu

Có thể đặt **FR-P2P-001** cho nhu cầu A, **IR-WMS-002** cho B và **SR-SEC-003** cho C. A cần test lượng nhận, số còn mở, hóa đơn đúng và vượt dung sai; B cần chứng minh cùng event ID không tạo giao dịch thứ hai và có log; C cần thử cả quyền hợp lệ và hành động bị cấm bằng tài khoản đúng vai trò.

EVD-01 chỉ có thể chứng minh các số liệu PO/GR được hiển thị trong lần chạy đó nếu chứng từ có ID, môi trường và thời gian. Nó chưa chứng minh hóa đơn bị chặn khi vượt lượng nhận. EVD-02 có thể chứng minh một thông điệp được xử lý hoặc phản hồi ở mức kỹ thuật, nhưng cần kiểm tra chứng từ đích để xác nhận không tạo nhận hàng trùng.

TC-01 Pass không chứng minh B đạt; B vẫn **Not run/Not verified**. Khi đổi dung sai, phải truy tới business rule, design, CFG, workflow/quyền, test đúng ngưỡng, test vượt ngưỡng, test retry và tài liệu vận hành. UAT chỉ được ký khi tiêu chí bắt buộc có bằng chứng phù hợp, lỗi trọng yếu được xử lý hoặc có quyết định ngoại lệ hợp lệ, và đúng owner xác nhận.

## 18. Sai lầm thường gặp khi quản lý RTM

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ có một cột Requirement ID trong bảng test | Không truy được design, config và nghiệm thu | Dùng các quan hệ/ID riêng cho từng loại hiện vật |
| Một yêu cầu quá dài, nhiều ý | Không thể biết phần nào đạt hoặc không đạt | Phân rã thành yêu cầu nguyên tử và liên kết Parent/Child |
| Coi cấu hình hoàn tất là yêu cầu đã đạt | Chưa chứng minh hành vi thực tế | Tách trạng thái implementation và verification |
| Dùng tên file làm khóa duy nhất | Đường dẫn đổi làm hỏng truy vết | Dùng ID ổn định, link chỉ là vị trí hiện tại |
| Không có owner/acceptance criteria | Không ai chịu trách nhiệm và không biết thế nào là đạt | Bổ sung owner, approver và tiêu chí trước baseline |
| Chỉ truy vết xuôi, không truy vết ngược | Code/config ngoài phạm vi không bị phát hiện | Kiểm tra orphan design/build/test |
| Ghi Pass không có run ID hoặc evidence | Không thể kiểm toán hoặc tái hiện | Bắt buộc evidence, môi trường, thời điểm và người chạy |
| Gộp DOC-only với LAB-PASS | Lời hứa bị coi là đã chứng minh | Ghi nguồn và trạng thái kiểm chứng riêng |
| Thay yêu cầu nhưng không chạy regression | Lỗi cũ tái xuất hiện hoặc kiểm soát bị bỏ | Impact analysis và liên kết test hồi quy |
| Chỉ báo phần trăm tổng | Yêu cầu trọng yếu chưa đạt bị che | Phân tầng Must/High, nêu danh sách ID và gate |
| RTM không cập nhật sau UAT/CR | Báo cáo sai baseline và nghiệm thu | Chỉ định owner cập nhật, kiểm tra định kỳ |

## 19. Checklist kiểm soát ma trận truy vết

- [ ] Mỗi yêu cầu có ID duy nhất, loại, nguồn, owner, ưu tiên và trạng thái.
- [ ] Câu yêu cầu rõ phạm vi, điều kiện, vai trò và kết quả cần đạt.
- [ ] Acceptance criteria đo được, có phương pháp xác minh và người chấp nhận.
- [ ] Các yêu cầu đã duyệt được liên kết với quy trình To-Be và design ID.
- [ ] Mỗi giải pháp có trạng thái fit–gap, phiên bản và bằng chứng phù hợp.
- [ ] Cấu hình, tùy biến, tích hợp, role, report và migration item có truy ngược về yêu cầu/CR.
- [ ] Test case liên kết tới đúng requirement/version và có expected result.
- [ ] Test run có trạng thái, môi trường, dữ liệu, người chạy, thời điểm và evidence link.
- [ ] Defect và CR liên kết tới các requirement/test/design bị ảnh hưởng.
- [ ] Các yêu cầu chưa có design/build/test/sign-off được liệt kê với owner và hạn.
- [ ] Có kiểm tra liên kết mồ côi, ID trùng, link hỏng và phiên bản sai.
- [ ] Các thay đổi baseline có impact analysis, phê duyệt và test hồi quy.
- [ ] Các tiêu chí trọng yếu có gate riêng trước UAT exit, nghiệm thu và Go-live.
- [ ] Chủ quy trình, dữ liệu, kế toán, bảo mật và IT ký đúng phần trách nhiệm.

**Nguyên tắc cần nhớ:** RTM có giá trị khi một yêu cầu có thể được lần theo từ **nguồn và mục tiêu** đến **quy trình, thiết kế, cấu hình/thực hiện, kiểm thử, bằng chứng và nghiệm thu**, đồng thời có thể đi ngược từ bất kỳ hiện vật nào về căn cứ đã phê duyệt. Đừng đánh đồng “đã ghi trong danh sách”, “đã cấu hình” và “đã chứng minh đạt”. Duy trì ma trận hai chiều, phiên bản và người chịu trách nhiệm giúp dự án ERP kiểm soát phạm vi, thay đổi, chất lượng và điều kiện bàn giao một cách minh bạch.
