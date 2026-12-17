# Liên kết gap với yêu cầu, thiết kế, kiểm thử và tiêu chí nghiệm thu trong triển khai ERP

## 1. Từ phát hiện chênh lệch đến bằng chứng nghiệm thu

Trong dự án ERP, **gap** là chênh lệch đã được khảo sát giữa năng lực/quy trình hiện có với kết quả nghiệp vụ cần đạt. Một dòng “chưa đáp ứng” trong bảng fit–gap chưa đủ để bảo đảm rằng vấn đề kinh doanh được giải quyết. Để triển khai có kiểm soát, phải nối được **gap → quyết định xử lý → yêu cầu → thiết kế → kiểm thử → bằng chứng → nghiệm thu → theo dõi kết quả sau go-live**.

Chủ đề này thuộc phạm vi **ERP_IMPLEMENTATION**: lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống.

Một gap chỉ được xem là đã xử lý trong phạm vi dự án khi:

1. Vấn đề, phạm vi và tác động kinh doanh được mô tả có bằng chứng.
2. Phương án xử lý được người có thẩm quyền phê duyệt.
3. Những yêu cầu có thể kiểm tra đã được liên kết với thiết kế và cấu hình có phiên bản.
4. Các tình huống bình thường, ngoại lệ và kiểm soát liên quan đã được kiểm thử.
5. Kết quả thực tế đạt tiêu chí nghiệm thu đã thống nhất; bằng chứng và người xác nhận đầy đủ.
6. Những rủi ro còn lại được chấp nhận đúng thẩm quyền; các chỉ số lợi ích sau go-live có người đo.

**Cấu hình xong hoặc chạy demo thành công chưa đồng nghĩa gap đã đóng.** Điều kiện hoàn thành là kết quả được kiểm chứng trong phạm vi đã cam kết.

### Phân biệt những tài liệu dễ nhầm lẫn

| Khái niệm | Mục đích | Ví dụ trong luồng đơn bán–kho |
|---|---|---|
| **Vấn đề kinh doanh** | Tác động phải cải thiện | Đơn bị sửa vì tồn bán được không cập nhật kịp. |
| **Gap** | Chênh lệch được xác minh | ERP chưa được chứng minh có thể xử lý retry khi kênh bán mất phản hồi. |
| **Yêu cầu (REQ)** | Hành vi/ràng buộc phải đáp ứng | Cùng sự kiện đặt hàng không được tạo hai lần giữ tồn. |
| **Thiết kế (DES)** | Cách triển khai yêu cầu | API, mapping SKU, khóa idempotency, hàng đợi lỗi. |
| **Ca kiểm thử (TEST)** | Tình huống xác minh | ERP đã nhận đơn nhưng phản hồi bị mất, nguồn gửi lại cùng ID. |
| **Tiêu chí nghiệm thu (AC)** | Điều kiện đo được để quyết định | Trong các ca retry trọng yếu đã thống nhất, không tạo đơn/giữ tồn trùng. |
| **Bằng chứng (EV)** | Kết quả thực tế có thể truy vết | Log, mã đơn, bút toán, báo cáo đối soát, người chạy. |
| **Outcome/KPI** | Giá trị kinh doanh sau vận hành | Tỷ lệ đơn phải sửa do sai tồn giảm so với baseline. |

**Gap không phải một yêu cầu tính năng.** “Cần nút xuất Excel” chưa nói lên vấn đề thực. Có thể mục tiêu là đối soát công nợ nhanh và chính xác; giải pháp phù hợp có thể là báo cáo chuẩn, tích hợp hoặc quy trình mới.

## 2. Chuỗi truy vết và trách nhiệm của từng mối nối

~~~mermaid
flowchart LR
    B["BG: Vấn đề và mục tiêu"] --> G["GAP: Chênh lệch có bằng chứng"]
    G --> D["DEC: Quyết định xử lý"]
    D --> R["REQ: Yêu cầu được duyệt"]
    R --> S["DES: Thiết kế có phiên bản"]
    R --> A["AC: Tiêu chí nghiệm thu"]
    S --> T["SIT/UAT: Ca kiểm thử"]
    A --> T
    T --> E["EV: Kết quả và đối soát"]
    E --> P["SIGN: Phê duyệt / ngoại lệ"]
    P --> K["KPI: Đo sau go-live"]
~~~

| Liên kết | Câu hỏi phải kiểm chứng | Hồ sơ hỗ trợ |
|---|---|---|
| BG → GAP | Vấn đề này ảnh hưởng kết quả kinh doanh nào? | Baseline, giao dịch mẫu, biên bản khảo sát. |
| GAP → DEC | Vì sao chọn cấu hình, đổi quy trình, tích hợp, tùy chỉnh hoặc hoãn? | Fit–gap decision log, phân tích chi phí/rủi ro. |
| DEC → REQ | Giải pháp phải làm gì và trong điều kiện nào? | Requirement specification, chủ nghiệp vụ ký. |
| REQ → DES | Cấu hình, quy tắc hoặc giao diện nào đáp ứng? | Blueprint, API spec, role matrix, mapping, posting rules. |
| REQ/AC → TEST | Ca nào kiểm chứng hành vi và xử lý lỗi? | SIT/UAT plan, test data và ca âm tính. |
| TEST → EV | Kết quả thật có đạt và truy được nguồn không? | Test run, log, chứng từ, sổ phụ–GL, defect/retest. |
| EV → SIGN | Ai xác nhận chất lượng và rủi ro còn lại? | Biên bản nghiệm thu, quyết định gate hoặc waiver. |
| SIGN → KPI | Giải pháp cải thiện vận hành theo thời hạn nào? | Báo cáo cùng công thức baseline và nguồn dữ liệu. |

Trong thực tế, một gap có thể sinh nhiều yêu cầu và nhiều ca thử; một yêu cầu cũng có thể giải quyết nhiều gap. Cần lưu **liên kết nhiều–nhiều**, không ép mỗi gap chỉ gắn một màn hình hoặc một test case.

## 3. Bước 1 – Ghi gap đủ bằng chứng

### 3.1. Khảo sát chênh lệch có kiểm chứng

Chọn một luồng đầu–cuối (ví dụ nhận đơn → giữ tồn → giao hàng → hóa đơn → thu tiền), rồi đối chiếu **as-is**, **to-be cần đạt** và **năng lực ERP đã xác minh**. Phải quan sát ít nhất một giao dịch đại diện, kiểm tra chứng từ và log khi có thể, làm rõ ngoại lệ cùng cả bên giao và bên nhận dữ liệu.

Nếu lỗi xuất phát từ mã hàng trùng, đơn vị tính khác nhau hoặc quy tắc ghi nhận chưa thống nhất, không mặc định ERP thiếu chức năng. Phân loại theo: năng lực chuẩn, cấu hình, dữ liệu, quy trình, tích hợp, phân quyền/kiểm soát hoặc yêu cầu chưa rõ.

### 3.2. Mẫu gap register

| Trường | Nội dung phải ghi | Ví dụ giả định |
|---|---|---|
| Gap ID | Mã ổn định, không tái sử dụng | GAP-ORD-017 |
| Quy trình/phạm vi | Pháp nhân, kho, phân hệ, giao dịch | Kênh online → ERP Sales → WMS |
| Vấn đề và KPI | Ảnh hưởng kinh doanh | BG-02: đơn phải sửa do sai giữ tồn |
| As-is và nguồn | Bước hiện hành, thời điểm, người dùng, dữ liệu | Gửi lại đơn sau timeout; có log mẫu |
| Kết quả cần đạt | Hành vi mong muốn và ngoại lệ | Không tạo giữ tồn trùng; tra được trạng thái |
| Mức phù hợp ERP | Fit/partial fit/gap/chưa xác minh | Partial fit; API có nhưng retry chưa kiểm chứng |
| Nguyên nhân và tin cậy | Bằng chứng thực/giả thuyết | Timeout quan sát được; nguyên nhân trùng cần xác minh |
| Tác động/rủi ro | Tần suất, dữ liệu, kiểm soát, ưu tiên | Cao vì ảnh hưởng đơn và tồn |
| Chủ và quyết định | Ai xác nhận, ai duyệt phương án | Trưởng bán hàng, CNTT, DEC-017 |
| Trạng thái và liên kết | Requirement, thiết kế, test, nghiệm thu | REQ-INT-022; SIT-INT-014 |

Nếu thiếu baseline hoặc giao dịch mẫu, ghi **chưa xác minh** và giao việc thu thập. Không suy luận số lỗi của cả doanh nghiệp từ một cuộc phỏng vấn.

### 3.3. Vòng đời một gap

**New → Under review → Decision approved → In delivery → Ready for test → Verified → Accepted/Closed**.

Các trạng thái khác gồm **Blocked, Reopened, Deferred, Rejected**. Verified có thể chỉ là đã kiểm thử đạt; Closed cần chủ nghiệp vụ/người có thẩm quyền ký và điều kiện đóng được thỏa. Deferred là **hoãn có quyết định, phạm vi, chủ nhận rủi ro và hạn xem lại**, không được coi như giải quyết xong.

## 4. Bước 2 – Chọn cách xử lý và lập hồ sơ quyết định

| Phương án | Thích hợp khi | Điều cần đánh giá |
|---|---|---|
| **Dùng chức năng chuẩn** | ERP đáp ứng luồng/kiểm soát bằng tính năng sẵn có | Demo/POC với ngoại lệ, thay đổi cách làm và đào tạo. |
| **Cấu hình** | Tham số, workflow, role, posting rule giải được vấn đề | Tác động liên phân hệ, quyền, lịch nâng cấp. |
| **Thay đổi quy trình** | Chuẩn hóa thao tác đạt mục tiêu với rủi ro chấp nhận | Quy định nghiệp vụ, tác động người dùng, kiểm soát. |
| **Chuẩn hóa dữ liệu** | Lỗi do mã trùng, mapping, nguồn có thẩm quyền | Chủ dữ liệu, đối soát, dữ liệu lịch sử. |
| **Tích hợp** | Cần nối ERP với POS, WMS, ngân hàng hoặc ứng dụng khác | API, độ trễ, retry, bảo mật, vận hành. |
| **Extension/tùy chỉnh** | Yêu cầu quan trọng chưa được giải bằng cách chuẩn | Chi phí vòng đời, năng lực nâng cấp, phụ thuộc đối tác. |
| **Kiểm soát tạm** | Có thể vận hành trong thời hạn với rủi ro được duyệt | SOP, phân quyền, đối soát, ngày bỏ giải pháp tạm. |
| **Hoãn/loại khỏi phạm vi** | Lợi ích thấp, chưa sẵn sàng hoặc phụ thuộc khác | Tác động KPI và cam kết theo wave. |

Đừng mặc định “gap = phải phát triển mới”. Nếu doanh nghiệp chuyển từ file thủ công sang quy trình ERP chuẩn, cần kiểm chứng cả độ đúng và khả năng tuân thủ. Nếu chọn tùy chỉnh, phải biết ai duy trì khi nâng cấp hoặc đổi đối tác.

~~~text
DEC-017
Linked gap          : GAP-ORD-017
Business problem    : Đơn trùng và sai giữ tồn sau timeout
Options reviewed    : API chuẩn; tích hợp mới; nhập file có kiểm soát
Selected option     : Tích hợp với idempotency, log và đối soát
Reasons             : Cần giữ kênh bán ngoài ERP và kiểm soát retry
Dependencies        : SKU/UoM, quyền API, trạng thái đơn, cutover
Risk/cost assumptions: [Căn cứ, độ tin cậy, điểm còn mở]
Approving authority : Chủ nghiệp vụ và CNTT theo quy chế
Version/date        : [Phiên bản, thời điểm duyệt]
Resulting REQs      : REQ-INT-022, REQ-DATA-023, REQ-OPS-024
~~~

Không thay đổi quyết định hoặc thêm tùy chỉnh bằng trao đổi miệng. Quyết định phải lưu phương án đã loại, lý do, chi phí/rủi ro, người duyệt và tác động tới phạm vi, lịch cùng chỉ tiêu.

## 5. Bước 3 – Viết yêu cầu thực thi và có thể kiểm thử

Một gap có thể sinh nhiều loại yêu cầu:

- **Chức năng:** tạo/chuyển trạng thái chứng từ, giữ tồn, phê duyệt, ghi nhận hàng, đối chiếu.
- **Dữ liệu:** danh mục chuẩn, mã định danh, UoM, mapping, ngày hiệu lực và chống mã trùng.
- **Tích hợp:** định dạng/luồng truyền, idempotency, retry, giám sát và đối soát.
- **Kiểm soát:** phân tách nhiệm vụ, khóa kỳ, audit trail, hạn mức và ngoại lệ.
- **Phi chức năng:** tải, độ trễ, bảo mật, khả năng phục hồi và tính sẵn sàng.
- **Cutover/vận hành:** giao dịch mở, nạp và đối soát dữ liệu, runbook, SLA và hỗ trợ.

### 5.1. Yêu cầu mơ hồ và yêu cầu kiểm tra được

| Mơ hồ | Cách diễn đạt rõ hơn |
|---|---|
| “Đồng bộ ngay lập tức.” | “Đơn hợp lệ thuộc phạm vi A có trạng thái tiếp nhận, ID đối chiếu và độ trễ không vượt ngưỡng do hai bên duyệt.” |
| “Không để sai tồn.” | “Khi SKU/UoM thiếu ánh xạ, không ghi thay đổi tồn trái quy tắc; giao dịch vào hàng đợi lỗi có mã và chủ xử lý.” |
| “Không tạo giao dịch trùng.” | “Khi nhận lại cùng source system + external order ID + event version, không ghi thêm chứng từ hoặc tác động giữ tồn.” |
| “Phân quyền chặt chẽ.” | “Người vừa sửa tài khoản ngân hàng của NCC không được tự phê duyệt thanh toán liên quan theo ma trận SoD đã duyệt.” |
| “Di chuyển đủ dữ liệu.” | “Đơn mở được chuyển cùng ID nguồn, dòng đã thực hiện/còn mở, số dư và kết quả đối soát được ký theo thời điểm chốt.” |

Mẫu câu: **Khi [sự kiện] xảy ra trong [phạm vi/điều kiện], [hệ thống/vai trò] phải [hành vi quan sát được]; nếu [ngoại lệ] thì [xử lý/trạng thái], theo [ngưỡng và nguồn đo].**

**REQ-INT-022 (minh họa):** Khi kênh bán gửi sự kiện đặt hàng hợp lệ, ERP phải tạo hoặc tra được kết quả xử lý theo khóa nguồn. Nếu phản hồi bị mất và cùng sự kiện được gửi lại, ERP phải bảo toàn **một** tác động nghiệp vụ, truy xuất được ID chứng từ đã ghi và không giữ tồn hoặc hạch toán trùng. Nếu SKU/UoM sai, hệ thống phải giữ sự kiện ở trạng thái ngoại lệ có thể theo dõi và không ghi nhận sai tồn.

### 5.2. Yêu cầu và thiết kế là hai tầng khác nhau

“Không tạo trùng một sự kiện” là yêu cầu nghiệp vụ; “dùng bảng event inbox có khóa duy nhất” là một phương án kỹ thuật. Thiết kế có thể thay nhưng yêu cầu về tính đúng vẫn còn. Nếu doanh nghiệp bắt buộc dùng một API/hạ tầng có sẵn, ghi ràng buộc và quyết định đã duyệt, không ngầm coi lựa chọn kỹ thuật là yêu cầu kinh doanh.

### 5.3. Một mẫu specification gọn

| Thuộc tính | Minh họa |
|---|---|
| Requirement ID | REQ-INT-022 |
| Liên kết | GAP-ORD-017, DEC-017, BG-02 |
| Vai trò/trigger | Kênh bán gửi đặt hàng hoặc gửi lại sau timeout |
| Dữ liệu bắt buộc | Legal entity, external order ID, event version, customer, SKU, UoM, warehouse |
| Kết quả cần có | Một tác động nghiệp vụ; ERP ID truy vết được |
| Ngoại lệ | Mã không hợp lệ, timeout, gửi lại, sự kiện ngoài thứ tự |
| Ràng buộc | Quyền API, nhật ký, phạm vi dữ liệu được phép lưu |
| AC liên quan | AC-ORD-01, AC-ORD-02 |
| Người xác nhận | Chủ bán hàng + kiến trúc/CNTT |

Nếu chưa biết tải tối đa, thời hạn phản hồi hoặc ngưỡng được chấp nhận, đánh dấu **TBD có chủ và hạn làm rõ**, không tự bịa số đo rồi ký.

## 6. Bước 4 – Liên kết requirement với thiết kế và cấu hình

Mỗi yêu cầu cần chỉ ra **nơi hiện thực hóa, phiên bản đang áp dụng và người có thẩm quyền xác nhận**. Nhiều vấn đề ERP thực chất liên quan đồng thời quy trình, dữ liệu, quyền, tích hợp và sổ cái.

| Tài liệu/thiết kế | Liên kết cần có | Bằng chứng phiên bản |
|---|---|---|
| **Blueprint to-be** | Luồng nghiệp vụ, người tạo/duyệt, bàn giao và ngoại lệ | Sơ đồ, SOP tương lai và biên bản chủ quy trình |
| **ERP configuration** | Workflow, chứng từ, kiểm soát tồn, posting rule | ID tham số, export cấu hình, build môi trường |
| **Interface specification** | Nguồn–đích, schema, ID, retry, lỗi, bảo mật và đối soát | API/file mapping, connector version |
| **Master data design** | Nguồn có thẩm quyền, mã, UoM, ngày hiệu lực, sửa trùng | Data dictionary, mapping version |
| **Phân quyền/SoD** | Ai tạo, duyệt, post, sửa dữ liệu chủ hoặc đảo chứng từ | Role matrix và kiểm tra quyền |
| **Kế toán** | Sự kiện hạch toán, pháp nhân, tài khoản, kỳ, thuế, đối chiếu | Posting matrix kế toán ký |
| **Migration/cutover** | Đơn mở, số dư, chuyển ID nguồn–đích, kiểm soát nạp | Mapping, số kiểm soát, biên bản diễn tập |
| **Vận hành/hypercare** | Cảnh báo, xử lý giao dịch lỗi, phân công và hồi phục | Runbook, dashboard, SLA đã chốt |

Ví dụ bản thiết kế **DES-INT-011 v1.2**:

~~~text
Source → target     : Kênh online → ERP Sales
Unique key          : source_system + legal_entity + external_order_id + event_version
Mapping             : customer, SKU, UoM, quantity, price, tax, warehouse
Preconditions       : SKU/UoM tồn tại và hiệu lực; khách hợp lệ
Processing          : validate → kiểm khóa đã nhận → ghi kết quả gắn ERP ID
Retry               : cùng event trả lại kết quả đã ghi, không post lần hai
Error handling      : hàng đợi ngoại lệ có mã, mức độ, chủ xử lý, log
Reconciliation      : số event nguồn, số ERP order, lỗi còn treo, chênh lượng
Access/audit        : tài khoản dịch vụ quyền tối thiểu, correlation ID
Traceability        : GAP-ORD-017, REQ-INT-022, SIT-INT-014
~~~

Cần đặc biệt kiểm tra **timeout sau commit**: nếu ERP đã ghi đơn nhưng phản hồi mất, bên nguồn gửi lại có thể tạo trùng nếu kết quả xử lý không được ghi và tra cứu nhất quán. Mô tả “API trả thành công” không đủ chứng minh cơ chế này.

### Thay đổi thiết kế có thể làm mất hiệu lực bằng chứng cũ

Khi thay mapping v1.2 sang v1.3, kiểm tra yêu cầu, ca thử, phân quyền và bút toán bị ảnh hưởng; thực hiện retest/hồi quy trước khi dùng bằng chứng cho quyết định go-live. Mỗi test run phải gắn **ERP build, connector version, data mapping version, môi trường và thời điểm**; không dùng chứng cứ từ cấu hình khác mà không đánh giá tác động.

## 7. Bước 5 – Tạo và kiểm tra ma trận truy vết RTM

**Requirement Traceability Matrix (RTM)** cho phép đi **từ gap xuống chứng cứ nghiệm thu** và **từ test/defect ngược về nhu cầu ban đầu**. Có thể quản lý trong công cụ ALM hoặc bảng quan hệ có kiểm soát, miễn ID và lịch sử phiên bản ổn định.

| Gap | Decision | Requirement | Design | Tests | AC | Evidence/Status | Chủ nghiệm thu |
|---|---|---|---|---|---|---|---|
| GAP-ORD-017 | DEC-017: tích hợp | REQ-INT-022: chống trùng | DES-INT-011 | SIT-INT-014, UAT-ORD-008 | AC-ORD-02 | EV-014: chưa chạy | Bán hàng + CNTT |
| GAP-MD-009 | DEC-025: chuẩn hóa | REQ-DATA-016: SKU/UoM | DES-MD-004 | SIT-DATA-006, UAT-WH-003 | AC-DATA-01 | EV-006: chưa chạy | Chủ dữ liệu + kho |
| GAP-AP-012 | DEC-031: matching | REQ-AP-020: PO–GR–AP | DES-AP-009 | SIT-AP-011, UAT-AP-005 | AC-AP-01 | EV-011: chưa chạy | Mua hàng + kế toán |
| GAP-SEC-005 | DEC-039: SoD | REQ-SEC-007: quyền thanh toán | DES-ROLE-008 | SIT-SEC-004, UAT-SEC-002 | AC-SEC-01 | EV-004: chưa chạy | Tài chính + kiểm soát |

Mã và trạng thái chỉ là **ví dụ**, chưa phải test PASS. Một gap có thể liên kết nhiều requirement; một test có thể bao phủ nhiều requirement; phải lưu các quan hệ đó thay vì chỉ ghi một tên mô tả chung.

### 7.1. Hai chiều cần kiểm tra

**Forward traceability:** mọi gap thuộc phạm vi có decision; yêu cầu cần triển khai có design, AC, test case, bằng chứng và người xác nhận. Gap Deferred có người nhận rủi ro và mốc xem lại.

**Backward traceability:** mỗi thiết kế/ca thử/defect trọng yếu truy ngược được về requirement và gap hoặc một quy định kiểm soát đã duyệt. Nếu kỹ thuật bổ sung chức năng không gắn yêu cầu, phải rà soát như một thay đổi phạm vi.

Một báo cáo kiểm tra RTM nên chỉ ra:

1. Gap trọng yếu chưa có quyết định.
2. Requirement đã duyệt nhưng thiếu design hoặc test.
3. Test chỉ kiểm happy path, thiếu dữ liệu lỗi, retry, phần còn mở hoặc quyền.
4. Test đã FAIL/BLOCKED nhưng gap lại gắn Closed.
5. Bằng chứng PASS thuộc build cũ hoặc pháp nhân/wave khác.
6. Gap Deferred vẫn được tính trong cam kết tính năng đợt đầu.

Đếm số link giúp phát hiện thiếu sót, nhưng **có link không đồng nghĩa đã thực thi và đạt**. Cần lưu riêng trạng thái Not run, Blocked, FAIL, PASS và Accepted.

## 8. Bước 6 – Từ requirement đến SIT và UAT

### Khác biệt vai trò của SIT và UAT

**SIT** kiểm tra luồng kỹ thuật giữa phân hệ/hệ thống, gồm dữ liệu, khóa, API, retry, bút toán, lỗi và đối soát. **UAT** là kiểm chứng nghiệp vụ bằng người dùng đại diện, với quy trình, quyền, ngoại lệ và chứng từ sát thực tế.

Ví dụ API trả mã thành công nhưng ERP giữ tồn hai lần vẫn là lỗi. Một màn hình hóa đơn hiển thị đúng giá trị nhưng bút toán ghi sai kỳ cũng chưa thể nghiệm thu.

### Mẫu test case

| Trường | Ví dụ |
|---|---|
| Test ID/Trace | SIT-INT-014 ↔ REQ-INT-022 ↔ AC-ORD-02 |
| Tiền điều kiện | Seed rõ, không có đơn nguồn trước test; build và mapping đã chốt |
| Dữ liệu | External ID, khách, SKU, kho, số lượng, tiền tệ |
| Các bước | Gửi đơn → ERP commit → giả lập mất phản hồi → gửi lại cùng ID |
| Kỳ vọng | Một đơn, một lần giữ tồn; retry tra được ERP ID cũ |
| Kết quả thật | Điền từ log và trạng thái ERP, không sao chép kỳ vọng |
| Bằng chứng | Payload, correlation ID, order ID, inventory, journal nếu có |
| Kết luận | PASS/FAIL/BLOCKED, defect, retest, người ký |

### Phủ đủ các tình huống rủi ro

| Nhóm | Tình huống phải cân nhắc |
|---|---|
| Luồng thường | Đơn hợp lệ → giữ hàng → giao và lập hóa đơn đúng. |
| Dữ liệu lỗi | SKU/UoM không mapping, khách bị khóa, mã tài khoản sai. |
| Giao dịch từng phần | Giao 20/30 rồi 10; PO nhận 60/100, hóa đơn 50. |
| Kết nối lỗi | Timeout sau commit, retry cùng ID, batch lỗi một phần. |
| Sự kiện ngoài thứ tự | Hủy đơn đến trước cập nhật cũ, không hồi sinh đơn hủy. |
| SoD/phân quyền | Người không đủ quyền cố duyệt thanh toán hoặc đảo chứng từ. |
| Migration | Đơn 50 đã giao 20 còn mở 30; không nhân đôi lúc chuyển đổi. |
| Đối soát | Source–destination, tồn kho, AR/AP, GR/IR và GL. |
| Hiệu năng/khôi phục | Giờ cao điểm, job gián đoạn, restart không tạo trùng. |

Mỗi ca phải xác định **điểm chốt dữ liệu và thời gian** phù hợp với thiết kế. Một sự kiện đang chờ batch nhưng chưa vượt SLA không tự động là dữ liệu thất lạc; ngược lại không được chấm PASS khi số liệu sai hoặc hàng đợi đã quá hạn.

## 9. Bước 7 – Chuyển yêu cầu thành tiêu chí nghiệm thu

Tiêu chí nghiệm thu (acceptance criteria – AC) cần được thống nhất **trước khi chạy kiểm thử**; nêu rõ đối tượng, phạm vi, điều kiện, phép đo, nguồn và người chịu trách nhiệm xác nhận. Nếu thiếu dữ liệu để định nghĩa ngưỡng thực tế, phải ghi TBD với chủ xử lý và thời hạn, không tự tạo chỉ tiêu rồi coi là cam kết.

### 9.1. Điều kiện nghiệp vụ theo Given–When–Then

~~~gherkin
Feature: Đồng bộ đơn không tạo trùng khi có retry

Scenario: Phản hồi bị mất sau ERP commit
  Given ERP đã ghi nhận sự kiện SO-LAB-001 phiên bản V1
    And dòng đơn có 30 chiếc SKU-A, kho WH-A
  When bên gửi phát lại chính event ID V1 sau timeout
  Then ERP không tạo thêm đơn, dòng đơn hoặc giữ tồn trùng
    And kết quả xử lý có thể truy ra ERP order ID đã có
    And log liên kết hai lần gửi với một kết quả nghiệp vụ
~~~

Đây là **điều kiện dự kiến**, không phải bằng chứng test đã đạt. Một sự kiện V2 thay đổi số lượng hợp lệ có thể phải được xử lý như **thay đổi nghiệp vụ**, không được coi là bản trùng V1.

### 9.2. Mẫu tiêu chí đo được

| AC ID | Tiêu chí minh họa | Bằng chứng | Người xác nhận |
|---|---|---|---|
| AC-ORD-01 | Mọi sự kiện trọng yếu thuộc bộ thử có trạng thái và ID truy vết | Event log, source/ERP ID | Chủ bán hàng + CNTT |
| AC-ORD-02 | **0** chứng từ/giữ tồn/bút toán trùng trong các ca retry trọng yếu đã chốt | Log + đếm theo external ID, đối soát | Trưởng tích hợp + chủ nghiệp vụ |
| AC-DATA-01 | Các ca lỗi SKU/UoM được từ chối hoặc vào ngoại lệ, không tạo tác động sai | Mapping, log, trạng thái chứng từ/tồn | Chủ dữ liệu + kho |
| AC-AP-01 | Dòng PO/GR/AP và số lượng/giá trị mở khớp ở toàn bộ ca trọng yếu | Chứng từ, GR/IR, AP subledger, GL | Kế toán + mua hàng |
| AC-SEC-01 | Ca xung đột quyền trọng yếu bị chặn hoặc chuyển qua kiểm soát đã duyệt | Role matrix, log, chứng từ phê duyệt | Chủ kiểm soát |
| AC-MIG-01 | Đơn/số dư mở khớp phạm vi và điểm chốt; không có chênh chưa giải thích | Báo cáo nạp, ID mapping, đối soát | Chủ dữ liệu + kế toán |

Các ngưỡng là **mẫu bài học**, không phải tiêu chuẩn bắt buộc của mọi ERP. “0 lỗi trong bộ thử” không đảm bảo thực tế không bao giờ xảy ra lỗi; còn cần kiểm thử tải, theo dõi lỗi và cơ chế hỗ trợ.

### 9.3. Tách ba lớp chấp nhận

1. **Phê duyệt requirement/design:** thống nhất cần làm gì và làm như thế nào; chưa chứng minh hệ thống đã hoạt động.
2. **Nghiệm thu giải pháp và sẵn sàng go-live:** ca SIT/UAT, dữ liệu, phân quyền, tích hợp, cutover và hỗ trợ đạt ngưỡng đã duyệt.
3. **Xác nhận lợi ích sau go-live:** KPI hoạt động thực tế được đo theo kỳ so với baseline; có chủ kết quả và điều kiện kiểm chứng.

Ký UAT chỉ chứng minh kết quả của phạm vi và ca đã chạy, **không tự động chứng minh đạt KPI sau 90 ngày**.

## 10. Ví dụ A – Truy vết gap lỗi đồng bộ đơn bán

### 10.1. Bối cảnh và baseline giả định

Công ty phân phối dùng một kênh bán online, ERP Sales và WMS. Trong tuần khảo sát **giả định**, kênh bán gửi **2.000 sự kiện đơn**. Có **40 lần phản hồi timeout**; sau thao tác gửi lại xuất hiện **8 đơn bị tạo trùng** làm sai lượng giữ tồn. Chưa đủ dữ liệu khẳng định toàn bộ timeout đều gây lỗi hoặc số giờ phải sửa là bao nhiêu.

Tỷ lệ trùng trong phạm vi giả định = **8 / 2.000 × 100% = 0,4%**. Khi dùng làm baseline thực tế phải xác định rõ mẫu số là số đơn duy nhất hay số sự kiện và đối chiếu log trước khi phê duyệt.

**BG-02:** giảm đơn phải sửa do trùng/sai giữ tồn.

**GAP-ORD-017:** luồng hiện tại chưa chứng minh khả năng xử lý cùng sự kiện gửi lại sau khi ERP đã commit nhưng phản hồi bị thất lạc.

### 10.2. Chuỗi liên kết được đề xuất

| Mã | Nội dung |
|---|---|
| **DEC-017** | Bổ sung kiểm soát idempotency, log, đối soát; vẫn dùng kênh bán hiện tại. |
| **REQ-INT-022** | Cùng event ID chỉ có một tác động nghiệp vụ; truy ra ERP ID đã ghi. |
| **REQ-DATA-023** | Kiểm tra SKU, UoM, kho; dữ liệu sai vào ngoại lệ an toàn. |
| **DES-INT-011** | Khóa external ID/event version, kết quả commit, correlation ID, retry và hàng đợi lỗi. |
| **DES-MD-006** | Mapping mã hàng/đơn vị tính có ngày hiệu lực và chủ phê duyệt. |
| **SIT-INT-014** | Timeout sau commit rồi gửi lại; kiểm tra không tạo trùng. |
| **SIT-DATA-009** | Gửi SKU/UoM thiếu ánh xạ; kiểm tra không ghi tồn sai. |
| **UAT-ORD-008** | Người bán và kho xử lý giữ hàng, giao từng phần, hủy và lỗi. |
| **AC-ORD-02** | Không có chứng từ hoặc giữ tồn trùng trong ca retry trọng yếu. |
| **EV-014/SIGN-014** | Log, phiếu giao dịch, đối soát và xác nhận chủ quy trình. |

### 10.3. Một ca SIT có thể thực hiện và đối chiếu

**Seed:** nguồn có đơn SO-EXT-001 gồm **30 chiếc SKU-A** tại kho WH-A; ERP chưa có chứng từ ứng với ID đó. Dữ liệu khách, giá, tồn và mapping hợp lệ; cấu hình và quyền có phiên bản đã khóa.

1. Gửi event V1; ERP tạo đơn tương ứng 30 chiếc.
2. Mô phỏng mất phản hồi **sau khi ERP đã ghi dữ liệu**.
3. Gửi lại chính event V1 với cùng khóa định danh.
4. Truy số đơn, dòng, lượng giữ tồn, trạng thái WMS và bút toán nếu có.
5. Xác minh retry trả về hoặc có thể tra lại **ERP ID cũ**, không tạo chứng từ thứ hai.
6. Chạy riêng V2 thay đổi 30 thành 35 chiếc với luồng thay đổi đã duyệt, bảo đảm V2 không bị xóa nhầm như sự kiện trùng.

| Chỉ tiêu sau retry V1 | Kỳ vọng | Quan sát thật | Kết luận |
|---|---:|---|---|
| Đơn ERP theo external ID | 1 | [điền khi chạy] | [PASS/FAIL] |
| Lượng giữ tồn liên quan V1 | 30 chiếc | [điền khi chạy] | [PASS/FAIL] |
| Số tác động nghiệp vụ của V1 | 1 | [điền khi chạy] | [PASS/FAIL] |
| Truy được correlation ID hai lần gửi | Có | [link log] | [PASS/FAIL] |
| Bằng chứng xử lý lỗi và retry | Đầy đủ | [link chứng cứ] | [PASS/FAIL] |

Nếu WMS cập nhật theo batch, phải dùng **điểm chốt và giới hạn độ trễ đã thống nhất**. Không kết luận FAIL chỉ vì kiểm tra sớm hơn lịch đồng bộ, cũng không tự cho PASS khi quá hạn hoặc sai dữ liệu.

KPI kinh doanh có thể đo lại trong 30/60/90 ngày: tỷ lệ đơn phải sửa do trùng/sai giữ tồn theo cùng nguồn, cách phân loại và phạm vi so với baseline. **SIT PASS không đồng nghĩa KPI đã cải thiện**.

## 11. Ví dụ B – Gap đối chiếu PO, nhận hàng và hóa đơn

### 11.1. Từ vấn đề đến yêu cầu

Doanh nghiệp đang dùng Excel để theo dõi số lượng nhận hàng chưa hóa đơn. ERP dự kiến hỗ trợ đối chiếu **Purchase Order (PO) – Goods Receipt (GR) – Accounts Payable invoice (AP)**, nhưng chưa có bằng chứng đủ cho trường hợp nhiều phiếu nhận và hóa đơn một phần.

**GAP-AP-012:** chưa chứng minh ERP giữ đúng quan hệ theo dòng và phần còn mở khi PO được nhận nhiều lần và hóa đơn không trùng lượng đã nhận.

**DEC-031:** kiểm chứng chức năng chuẩn/cấu hình trước, chỉ xem xét phát triển thêm nếu thiếu năng lực bắt buộc.

**REQ-AP-020:** mỗi dòng PO phải truy được các dòng GR và AP liên quan, tính đúng lượng chưa nhận, lượng đã nhận chưa hóa đơn, giá trị AP và số dư trung gian theo chính sách kế toán đã duyệt.

**DES-AP-009:** trạng thái PO/GR/AP, bảng liên kết theo dòng, ngưỡng chênh giá/lượng, quyền phê duyệt, mapping tài khoản và quy tắc ghi sổ. Việc sử dụng **GR/IR** trong ví dụ sau là giả định cho mô hình hàng tồn kê khai thường xuyên; không áp đặt cho mọi sản phẩm hoặc chuẩn kế toán.

### 11.2. Dữ liệu thử và tính toán

Giả sử PO đặt **100 chiếc**, đơn giá **200.000 đồng/chiếc chưa thuế**, cùng pháp nhân và kỳ; nhận GR1 **60 chiếc**, GR2 **40 chiếc**; một hóa đơn AP1 cho **80 chiếc**; thuế mô phỏng **10%** và giả định thuế đầu vào đủ điều kiện hạch toán riêng. Chưa thanh toán, không có chi phí phụ, chiết khấu, chênh tỷ giá.

| Số liệu | Công thức | Kỳ vọng |
|---|---|---:|
| Đã nhận | 60 + 40 | **100 chiếc** |
| Đã lập hóa đơn | Theo AP1 | **80 chiếc** |
| Chưa nhận | 100 − 100 | **0 chiếc** |
| Đã nhận chưa hóa đơn | 100 − 80 | **20 chiếc** |
| Giá trị tồn đã nhận | 100 × 200.000 | **20.000.000 đồng** |
| Hóa đơn chưa thuế | 80 × 200.000 | **16.000.000 đồng** |
| Thuế đầu vào giả định | 16.000.000 × 10% | **1.600.000 đồng** |
| AP chưa thanh toán | 16.000.000 + 1.600.000 | **17.600.000 đồng Có** |
| GR/IR còn mở | 20.000.000 − 16.000.000 | **4.000.000 đồng Có** |

Theo giả định, khi nhận hàng: **Nợ hàng tồn 20.000.000 / Có GR/IR 20.000.000**. Khi ghi AP1: **Nợ GR/IR 16.000.000 + Nợ thuế đầu vào 1.600.000 / Có AP 17.600.000**. Tổng Nợ–Có cân; GR/IR còn Có 4 triệu tương ứng 20 chiếc đã nhận chưa hóa đơn.

Không tự đóng nghĩa vụ nhận hóa đơn chỉ vì PO đã nhận đủ. Nếu ERP dùng cách định khoản khác, đối chiếu theo **chính sách đã được kế toán duyệt** và chứng minh kết quả tương đương.

### 11.3. Từ tính toán đến ca thử và nghiệm thu

| Mã | Ca hoặc điều kiện | Bằng chứng |
|---|---|---|
| SIT-AP-011 | PO 100, GR 60 + 40, AP 80; đối chiếu đúng | Quan hệ PO/GR/AP theo dòng, GR/IR, AP và GL |
| SIT-AP-012 | Hóa đơn vượt lượng/giá cho phép | Thông báo/tuyến duyệt, không ghi sổ trái ngưỡng |
| SIT-AP-013 | Retry gửi lại AP1 sau timeout | Không tạo hai hóa đơn và hai lần AP |
| UAT-AP-005 | Người mua, kho, kế toán xử lý nhận/hóa đơn từng phần | Biên bản UAT và chứng từ giao dịch thực hiện |
| AC-AP-01 | Số còn mở và bút toán khớp trong các ca trọng yếu được duyệt | Báo cáo đối soát có chủ nghiệp vụ/kế toán ký |

Ví dụ này cho thấy một gap cần **nhiều góc kiểm chứng**: nghiệp vụ dòng chứng từ, dữ liệu, kiểm soát vượt ngưỡng, retry và tài chính.

## 12. Ví dụ C – Gap phân quyền cần thử trường hợp bị từ chối

**GAP-SEC-005:** người dùng có thể vừa sửa tài khoản ngân hàng nhà cung cấp vừa duyệt thanh toán cho nhà cung cấp đó, trái ma trận phân tách nhiệm vụ (SoD) được tổ chức duyệt.

| Liên kết | Nội dung |
|---|---|
| DEC-039 | Chỉnh vai trò và luồng duyệt, quy định ngoại lệ nếu được phép. |
| REQ-SEC-007 | Người sửa dữ liệu thanh toán NCC không tự phê duyệt khoản chi xung đột theo SoD. |
| DES-ROLE-008 | Role–permission matrix, workflow, điều kiện cùng đối tượng, audit trail. |
| SIT-SEC-004 | Cố làm hai thao tác bằng tài khoản có tổ hợp quyền xung đột; kiểm tra từ chối. |
| UAT-SEC-002 | Chủ kiểm soát tài chính xác nhận luồng chuẩn và xử lý ngoại lệ. |
| AC-SEC-01 | 100% ca xung đột quyền trọng yếu được chặn/kiểm soát theo chính sách đã duyệt. |

Chỉ chạy thử người đủ quyền thành công là **không đủ**. Phải có ca từ chối thao tác trái quyền, thử thay người phê duyệt, tài khoản tích hợp, quyền quản trị và nhật ký. Nếu dùng kiểm soát bù trừ, cần người nhận rủi ro, phạm vi, hạn, cách đối soát và bằng chứng chấp thuận.

## 13. Kiểm soát thay đổi và gap phát hiện muộn

Sau khi blueprint được ký, UAT hoặc migration có thể phát hiện chênh lệch mới do dữ liệu thực, một nhánh quy trình hiếm gặp, thay đổi quy định hoặc thay đổi tích hợp. Không tự sửa âm thầm mục “đã đáp ứng” để tránh báo lỗi. Cần xác định đây là **gap mới, lỗi triển khai, giả định sai hay yêu cầu thay đổi**.

### Luồng xử lý thay đổi có truy vết

~~~text
Phát hiện mới / test FAIL / thay đổi quy tắc
  → Ghi gap, defect hoặc change request có bằng chứng nguồn
  → Phân tích tác động: quy trình, requirement, design, dữ liệu, role, GL
  → Ước lượng chi phí, thời gian, rủi ro, phạm vi wave và cutover
  → Xin quyết định đúng thẩm quyền
  → Cập nhật REQ + DES + AC + TEST + RTM theo phiên bản
  → Thực hiện và chạy retest/regression
  → Lưu bằng chứng và nghiệm thu hoặc hoãn có kiểm soát
~~~

| Tình huống | Hướng xử lý chính |
|---|---|
| Thiết kế đúng nhưng chạy sai | Defect; sửa triển khai, retest và kiểm thử hồi quy. |
| Nhu cầu được phê duyệt thay đổi | Change request; điều chỉnh requirement, AC, thiết kế, kế hoạch và phạm vi. |
| Gap quan trọng chưa được quyết định | Giữ trạng thái Blocked/Under review, không đánh dấu hoàn tất. |
| Gap được hoãn theo wave | Deferred có chủ nhận rủi ro, xử lý tạm, tác động KPI và kỳ xem lại. |
| Ngoại lệ nghiệm thu được phép | Waiver có rủi ro, người chấp thuận, hạn, phạm vi và biện pháp kiểm soát. |
| Điều kiện bắt buộc chưa đạt | Không tự dùng waiver để vượt yêu cầu pháp lý, kiểm soát hoặc điều kiện no-go đã được duyệt. |

Ví dụ, đổi mapping SKU có thể ảnh hưởng đơn bán, giữ tồn, giao hàng, giá vốn, trả hàng, dữ liệu cutover và báo cáo. RTM cho phép chọn **các ca chịu ảnh hưởng cần chạy lại**, tránh chỉ thử đúng màn hình vừa sửa. Đổi posting rule phải kiểm tra GL, subledger và kỳ sổ; đổi role phải thử cả thao tác được phép và bị cấm.

### Quy tắc giữ lịch sử

Giữ lại gap ID, quyết định cũ, version yêu cầu, kết quả FAIL và bằng chứng retest. Một lần kiểm thử PASS sau khi sửa không xóa đi lần FAIL; nó chứng minh **lỗi đã được khắc phục trên cấu hình và dữ liệu mới**. Chỉ đóng defect khi có kết quả tái hiện, người kiểm tra và căn cứ tương ứng.

## 14. Gắn chuỗi gap với cổng nghiệm thu theo giai đoạn

Nghiệm thu ERP không xảy ra trong một cuộc họp duy nhất. Cổng kiểm soát được xây theo mức rủi ro của từng giai đoạn:

| Cổng | Câu hỏi kiểm soát | Bằng chứng cần có |
|---|---|---|
| **Sau fit–gap/blueprint** | Gap trọng yếu có quyết định, requirement và chủ sở hữu chưa? | Gap/decision log, blueprint, requirement baseline, RTM. |
| **Trước SIT** | Thiết kế đã đủ ổn định và ca thử đủ dữ liệu không? | Build, config, API spec, test plan, seed và điều kiện đầu. |
| **Sau SIT** | Luồng kỹ thuật, tích hợp, ngoại lệ và đối soát đã đạt chưa? | Test run, log, defect/retest, số liệu nguồn–đích. |
| **Sau UAT** | Người dùng có thực hiện được quy trình đúng chính sách không? | Biên bản UAT, trạng thái chứng từ, quyền, chữ ký chủ nghiệp vụ. |
| **Trước go-live** | Dữ liệu, cutover, quyền, hỗ trợ và lỗi còn mở có chấp nhận được không? | Đối soát migration, rehearsal, backup/restore, go/no-go pack. |
| **Sau go-live** | Vận hành đã ổn định và KPI có cải thiện theo baseline không? | Log thực tế, báo cáo lỗi/đối soát, KPI theo kỳ. |

**Quyết định có điều kiện** phải chỉ rõ việc được phép làm tiếp, điều kiện chưa đóng, chủ xử lý, hạn và cấp nhận rủi ro. Không thể dùng “đã hoàn tất 95% công việc” để thay thế điều kiện nghiệm thu về sai lệch tài chính, chứng từ trùng hay quyền truy cập.

### Điều kiện đóng một gap đã cam kết trong wave

1. Gap có bằng chứng nguồn và quyết định xử lý đã duyệt.
2. Requirement/thiết kế/config triển khai đúng phiên bản và phạm vi đã chốt.
3. Ca SIT/UAT trọng yếu và ca ngoại lệ liên quan đã **thực thi**.
4. Kết quả thực tế đạt AC, có log/chứng từ/đối soát được kiểm tra.
5. Tồn, AR/AP, GL, phân quyền và migration bị ảnh hưởng được xác minh nếu có.
6. Defect chưa đóng hoặc rủi ro còn lại có xử lý hợp lệ theo quy chế.
7. Chủ nghiệp vụ, kế toán, CNTT hoặc người chịu kiểm soát ký đúng phần.
8. RTM, runbook và kế hoạch hỗ trợ/cutover đã cập nhật nếu gap tác động đến chúng.

Nếu điều kiện còn thiếu, trạng thái phù hợp có thể là **Verified pending sign-off**, **In test** hoặc **Blocked**, theo hệ thống quản lý của dự án; không đóng gap chỉ nhờ một bản demo.

## 15. Ai chịu trách nhiệm từng phần của chuỗi?

Có thể dùng RACI: người thực hiện (R), người chịu trách nhiệm cuối (A), người được tham vấn (C), người nhận thông tin (I). Mỗi quyết định phải có người chịu trách nhiệm rõ ràng ngay cả khi nhiều nhóm cùng tham gia.

| Hạng mục | Người chuẩn bị/kiểm tra | Vai trò phê duyệt chính |
|---|---|---|
| Xác minh hiện trạng, gap và tác động | BA, key users, nhóm triển khai | Chủ quy trình nghiệp vụ |
| Quyết định fit–gap, phạm vi/chi phí | Solution architect, PMO, nghiệp vụ | Nhà tài trợ/ban chỉ đạo hoặc người được ủy quyền |
| Requirement và AC | BA, chủ nghiệp vụ, QA | Chủ quy trình |
| Thiết kế tích hợp/cấu hình | Tư vấn ERP, kiến trúc sư, CNTT | Chủ CNTT/kiến trúc theo phân quyền |
| Dữ liệu chủ và migration | Data lead, chuyên viên dữ liệu | Chủ dữ liệu; kế toán với số dư tài chính |
| Quy tắc định khoản và đối soát GL | Tư vấn tài chính, nhóm kế toán | Kế toán trưởng |
| Phân quyền và SoD | CNTT, bảo mật, kiểm soát nội bộ | Chủ kiểm soát được ủy quyền |
| SIT và hồi quy | QA, đội tích hợp, kỹ thuật | Trưởng kiểm thử và chủ hệ thống liên quan |
| UAT | Key users, BA, QA | Chủ quy trình nghiệp vụ |
| Go/no-go | PMO tổng hợp, các nhóm trình bằng chứng | Ban chỉ đạo/nhà tài trợ theo quy chế |

**Người phát triển/tư vấn** có thể tạo chứng cứ kỹ thuật, nhưng không tự thay kế toán xác nhận đúng số dư hoặc thay bộ phận nghiệp vụ ký quy trình. Nếu tổ chức nhỏ không thể tách người, cần kiểm soát bù trừ và hồ sơ người nhận trách nhiệm.

## 16. Dashboard fit–gap phải phản ánh chất lượng bằng chứng

| Chỉ số | Cách tính hoặc cách đọc | Điều không được hiểu sai |
|---|---|---|
| Gap đã có quyết định | Số gap trong phạm vi có decision được duyệt / tổng gap phạm vi | Deferred không phải “đã giải quyết”. |
| Requirement có thiết kế | Requirement có DES version hợp lệ / tổng requirement đã duyệt | Có link không chứng minh cấu hình chạy đúng. |
| Độ bao phủ ca thử | Requirement trọng yếu có các loại ca theo rủi ro / tổng requirement trọng yếu | Test viết xong chưa nghĩa là đã chạy. |
| Tỷ lệ PASS trọng yếu | Ca trọng yếu PASS / tổng ca trọng yếu phải chạy | Cần báo riêng Not run, Blocked, FAIL. |
| Gap trọng yếu chưa nghiệm thu | Số gap còn AC không đạt/chưa ký | Một lỗi sai bút toán có thể quan trọng hơn nhiều lỗi UI. |
| Tuổi defect | Ngày mở, mức độ, người phụ trách và ngày dự kiến xử lý | Không chỉ đếm số lượng lỗi. |
| Chênh lệch chưa giải thích | Lượng/giá trị theo pháp nhân, kho, tài khoản, kỳ | Tổng tiền khớp có thể che sai lệch theo dòng. |
| Chứng cứ đúng phiên bản | Test run được gắn build/config hiện hành | PASS ở build cũ cần đánh giá hiệu lực. |

### Bảng trạng thái minh họa

| Gap | Quyết định | Thiết kế | Kiểm thử | Nghiệm thu | Kết luận |
|---|---|---|---|---|---|
| GAP-ORD-017 | Đã duyệt | DES-INT-011 v1.2 | SIT PASS, UAT chưa chạy | Chưa ký | **Chưa đóng** |
| GAP-MD-009 | Đã duyệt | DES-MD-004 v2 | SIT FAIL do mã chưa mapping | Không đạt | **Đang sửa lỗi** |
| GAP-AP-012 | Đã duyệt | DES-AP-009 v1 | SIT/UAT PASS, GL đối soát | Chủ nghiệp vụ ký | **Có thể đóng** |
| GAP-REP-011 | Hoãn có phê duyệt | Chưa làm | Ngoài wave hiện tại | Chủ nhận rủi ro | **Deferred** |

Số liệu trên chỉ minh họa trạng thái, không phải kết quả hệ thống thật. Khi họp ban chỉ đạo, trình bày **gap/rủi ro → bằng chứng → tiêu chí còn thiếu → đề xuất quyết định → chủ và hạn**, thay vì chỉ phần trăm tiến độ.

## 17. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Phòng tránh |
|---|---|---|
| Gap chỉ được ghi “không đáp ứng” | Không biết tại sao phải xử lý | Gắn tác động, bằng chứng và mục tiêu kinh doanh. |
| Biến mọi gap thành tùy chỉnh | Tốn chi phí và tăng phụ thuộc | So sánh chuẩn/cấu hình/thay đổi quy trình/dữ liệu trước. |
| Requirement mơ hồ, chứa toàn tên công nghệ | Không kiểm tra được hành vi mong đợi | Viết theo tác nhân, điều kiện, hành vi, ngoại lệ, phép đo. |
| Mỗi gap chỉ có một ca happy path | Bỏ sót giao từng phần, dữ liệu lỗi, retry, SoD | Phủ ca thường và âm tính theo rủi ro. |
| Chỉ nhìn API trả thành công | ERP đích hoặc GL vẫn có thể sai | Đối chiếu chứng từ nguồn–đích, lượng, giá trị, journal. |
| Chép kết quả kỳ vọng vào cột thực tế | Không có bằng chứng test | Lưu log, transaction ID, expected/actual và người chạy. |
| Đóng gap khi code đã merge | Chưa nghiệm thu nghiệp vụ | Đòi hỏi SIT/UAT, AC và người ký phù hợp. |
| Dùng bằng chứng của build khác | Chứng cứ có thể hết hiệu lực | Gắn version; retest khi thay đổi ảnh hưởng. |
| Hoãn gap nhưng giữ nguyên cam kết KPI | Kết quả hứa không còn phù hợp phạm vi | Cập nhật phạm vi, lợi ích, rủi ro và lịch. |
| Defect không có liên kết requirement | Sửa cục bộ làm hỏng luồng khác | RTM hai chiều và regression test. |

## 18. Bài tập: tự xây chuỗi truy vết từ một gap

**Tình huống giả định:** Công ty thương mại triển khai ERP nối CRM, WMS và kế toán. Trong một tháng khảo sát, có **1.500 đơn hàng**, trong đó **90 đơn** phải sửa vì trạng thái xuất kho về CRM chậm hoặc mất liên kết mã đơn. Mỗi lần sửa mất trung bình **12 phút**. Nhà cung cấp ERP đã demo API đọc trạng thái giao hàng, nhưng chưa chứng minh được hành vi khi WMS gửi trùng, mất kết nối hoặc giao từng phần.

Ban điều hành đặt mục tiêu giảm tỷ lệ đơn phải sửa vì **đúng nhóm nguyên nhân trên** xuống **không quá 2% sau 90 ngày vận hành ổn định**. Nhóm dự án phải nghiệm thu khả năng tích hợp trước go-live. Các dữ liệu và ngưỡng trong tình huống chỉ dùng cho thực hành, không phải cam kết của doanh nghiệp thật.

### Yêu cầu thực hiện

1. Tính baseline tỷ lệ đơn phải sửa và tổng giờ công xử lý lại trong tháng.
2. Viết một gap statement phân biệt **vấn đề thật**, **khả năng đã được demo** và **khả năng chưa được kiểm chứng**.
3. Đề xuất ít nhất hai hướng xử lý; nêu tác động về thời gian, chi phí, dữ liệu và kiểm soát trước khi chọn.
4. Viết hai requirement: một về liên kết trạng thái/dòng đơn, một về retry, lỗi và truy vết.
5. Nêu hai tài liệu thiết kế và những cấu hình/phiên bản cần lưu.
6. Thiết kế ba ca SIT/UAT: luồng bình thường, timeout và gửi lại, giao hàng từng phần; nêu bằng chứng nguồn–đích.
7. Viết tiêu chí nghiệm thu **trước go-live** và KPI **sau 90 ngày** thành hai nhóm riêng, có chủ xác nhận.
8. Nếu SIT đạt nhưng **năm ca UAT trọng yếu còn Not run**, gap có thể đánh dấu Closed không?

### 18.1. Tự đối chiếu phép tính

- Tỷ lệ đơn sửa ban đầu: **90 / 1.500 × 100% = 6%**.
- Giờ xử lý lại: **90 × 12 / 60 = 18 giờ/tháng**.
- Với giả định khối lượng vẫn 1.500 đơn, tỷ lệ mục tiêu 2% tương ứng **tối đa 30 đơn/tháng**.
- Nếu giảm từ 90 còn 30 đơn và thời gian sửa không đổi: giảm **60 đơn**, tương đương **12 giờ xử lý lại/tháng**.

Đây là **tiềm năng tiết kiệm giờ công theo giả định**, chưa phải lợi ích tài chính đã hiện thực hóa. Khi đo thật, cần kiểm tra phân loại lý do sửa đơn, loại đơn, khối lượng giao dịch và chất lượng dữ liệu của cả hai thời kỳ.

### 18.2. Gợi ý chuỗi truy vết

**BG-DEL-01:** giảm sửa đơn do trạng thái giao hàng thiếu nhất quán.

**GAP-DEL-01:** API đọc trạng thái đã có trong demo, nhưng **chưa có bằng chứng** việc đồng bộ WMS–CRM bảo toàn external order ID, lượng giao và trạng thái khi giao từng phần hoặc gửi lại sau timeout. Đây là gap về khả năng chưa được kiểm chứng; cần POC để kết luận chức năng ERP có thực sự thiếu.

**DEC-DEL-01:** Có thể chọn (A) connector/sự kiện chuẩn với mapping, retry an toàn và đối soát, hoặc (B) batch API theo lịch với điểm chốt, đối soát và xử lý ngoại lệ. Quyết định cần dựa trên yêu cầu độ trễ, khối lượng, khả năng hỗ trợ và rủi ro; không mặc định phải tùy chỉnh.

**REQ-DEL-01:** Khi WMS xác nhận xuất theo external order ID/dòng đơn, CRM phải thể hiện lượng đã giao và phần còn mở đúng theo quy tắc, có trạng thái cập nhật và ID liên kết.

**REQ-DEL-02:** Nếu một event được gửi lại sau timeout, chỉ một lần thay đổi nghiệp vụ được ghi; nếu lỗi dữ liệu hoặc không đồng bộ, phải có mã lỗi, thời gian, người xử lý và báo cáo đối soát.

**DES-DEL-01:** ma trận trạng thái giao hàng và mapping order/line ID. **DES-INT-02:** hợp đồng API/event, idempotency key, version/sequence, hàng đợi lỗi, giám sát, batch schedule và cảnh báo; lưu build/mapping/connector version.

Các ca thử gợi ý:

| Ca thử | Dữ liệu, thao tác | Kết quả và bằng chứng |
|---|---|---|
| SIT-DEL-01 | Một đơn 50 chiếc được giao đủ một lần | CRM có đúng ID, trạng thái giao đủ, lượng đã giao 50; đối chiếu WMS. |
| SIT-DEL-02 | Đơn đã được cập nhật tại CRM nhưng phản hồi bị mất; gửi lại cùng event ID | Không tăng lượng giao lần hai; log hai lần gửi và một lần xử lý hợp lệ. |
| UAT-DEL-03 | Đơn 50 chiếc, giao 20 trước rồi 30 sau | Sau đợt đầu còn mở 30; sau đợt hai còn mở 0; chủ kho/bán hàng xác nhận. |
| UAT-DEL-04 (bổ sung) | Mã đơn hoặc SKU không hợp lệ | Vào trạng thái ngoại lệ; không ghi sai chứng từ, có người xử lý. |

**AC trước go-live:** tất cả ca quan trọng thuộc phạm vi được thực thi đạt theo tiêu chí đã chốt, liên kết ID/dòng đúng, không ghi trùng do retry, mọi sai lệch chưa giải thích được xử lý, có log và đối soát; chủ bán hàng, kho và CNTT xác nhận phần liên quan.

**KPI sau 90 ngày:** tỷ lệ đơn sửa vì nhóm nguyên nhân đã định nghĩa ≤ 2%, dùng nguồn và phạm vi nhất quán với baseline, có kỳ đo, người chịu trách nhiệm và quy tắc loại trừ.

**Câu 8:** **Không được đóng gap** nếu còn năm ca UAT trọng yếu chưa chạy, vì chưa có đủ bằng chứng nghiệp vụ để nghiệm thu. Giữ trạng thái phù hợp (chờ UAT hoặc Blocked nếu bị chặn), ghi ai chạy, khi nào và điều kiện chấp nhận.

## 19. Checklist trước khi trình nghiệm thu một gap

- [ ] Gap có ID, phạm vi, chủ sở hữu, bằng chứng hiện trạng và tác động kinh doanh.
- [ ] Đã phân biệt lỗi dữ liệu/quy trình/tích hợp/quyền với việc thiếu năng lực ERP.
- [ ] Quyết định xử lý có phương án đã cân nhắc, rủi ro/chi phí và thẩm quyền phê duyệt.
- [ ] Requirement mô tả hành vi, ngoại lệ, ràng buộc và phép đo có thể xác minh.
- [ ] Mỗi requirement liên kết blueprint, config, mapping hoặc thiết kế đúng phiên bản.
- [ ] RTM truy được từ mục tiêu → gap → decision → requirement → design → test → evidence → nghiệm thu.
- [ ] Test gồm happy path và ca âm tính/từng phần/retry/SoD/đối soát theo rủi ro.
- [ ] AC được duyệt trước khi test; nguồn đo, đối tượng, mẫu số và điểm chốt rõ.
- [ ] Test run ghi input, expected/actual, build, log, chứng từ, bút toán và defect.
- [ ] Các lỗi đã sửa có retest; thay đổi cấu hình được đánh giá hồi quy.
- [ ] Gap trọng yếu chưa bị đóng khi còn AC chưa đạt, ca chưa chạy hoặc thiếu chữ ký.
- [ ] Gap Deferred hoặc waiver có người nhận rủi ro, biện pháp tạm và hạn xem lại.
- [ ] Yêu cầu migration, cutover, hỗ trợ/hypercare đã được cập nhật nếu chịu tác động.
- [ ] KPI sau go-live có baseline, mục tiêu, thời hạn và chủ đo, tách khỏi nghiệm thu hệ thống.

**Đầu ra của fit–gap có chất lượng** là một cam kết có thể kiểm chứng: vấn đề nào cần giải quyết, giải pháp được phê duyệt phải đáp ứng yêu cầu gì, thiết kế nào thực hiện, ca kiểm thử và chứng cứ nào chứng minh, ai được quyền nghiệm thu và kết quả kinh doanh nào sẽ được theo dõi sau triển khai. Chuỗi này giúp ERP kiểm soát thay đổi và ra quyết định go-live dựa trên bằng chứng thay vì chỉ dựa vào tiến độ.
