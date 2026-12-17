# Ước lượng tác động của tùy chỉnh đến nâng cấp và vận hành

## 1. Mục tiêu bài học và bối cảnh dự án ERP

Trong triển khai ERP, câu trả lời “có thể tùy chỉnh được” mới chỉ giải quyết câu hỏi **làm được hay không**. Hội đồng dự án còn phải biết: tùy chỉnh đó làm hệ thống khó nâng cấp đến mức nào, ai chịu trách nhiệm vận hành khi có sự cố, mất bao nhiêu công duy trì qua nhiều phiên bản, dữ liệu và báo cáo có còn nhất quán không, và liệu giá trị nghiệp vụ có xứng đáng với chi phí vòng đời.

Bài thuộc chương **Phân tích fit-gap** của dịch vụ **ERP_IMPLEMENTATION**. Dịch vụ bao gồm lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống. Vì vậy, đánh giá tùy chỉnh phải nối kết **quy trình nghiệp vụ → giải pháp kỹ thuật → nâng cấp → vận hành → dữ liệu → kiểm thử và nghiệm thu**, thay vì chỉ ghi một ước lượng ngày công lập trình.

Sau bài học, người học có thể:

- Phân biệt cấu hình, mở rộng qua cơ chế được hỗ trợ, tích hợp, tự động hóa ngoài hệ thống và sửa lõi ERP.
- Xác định **blast radius** (phạm vi ảnh hưởng) của một tùy chỉnh đối với quy trình, dữ liệu, bảo mật, tích hợp, báo cáo và phiên bản sản phẩm.
- Ước tính chi phí xây dựng, kiểm thử, tài liệu, giám sát, bảo trì, nâng cấp và chuyển giao trong nhiều năm; tách rõ giả định và phần chưa biết.
- Phân loại tác động nâng cấp, lượng hóa kịch bản rủi ro, đặt điều kiện loại trừ và so sánh phương án xử lý fit-gap.
- Xây dựng hồ sơ quyết định với chủ sở hữu, hợp đồng hỗ trợ, kiến trúc, bằng chứng PoC và tiêu chí SIT/UAT, cutover, hypercare.
- Tránh lựa chọn rẻ ở giai đoạn triển khai nhưng tạo gánh nặng vận hành và chặn nâng cấp trong tương lai.

**Giới hạn:** những mức ngày công, chi phí, xác suất và chu kỳ nâng cấp trong bài chỉ là **ví dụ giả định để luyện phương pháp**, không phải báo giá, cam kết của một nhà cung cấp ERP hay chuẩn định mức ngành. Khả năng hỗ trợ extension, sửa lõi, API và cam kết nâng cấp phải được xác minh theo **sản phẩm, phiên bản, gói license và hợp đồng cụ thể**.

## 2. Phân biệt fit-gap và các dạng đáp ứng yêu cầu

**Fit-gap analysis** bắt đầu bằng một yêu cầu đã được chủ nghiệp vụ xác nhận, đối chiếu với khả năng thực tế của giải pháp ERP rồi đánh giá các cách xử lý khác biệt. “Gap” không có nghĩa mặc định phải viết mã mới; có thể điều chỉnh quy trình đích, dùng cấu hình, mô-đun chuẩn, báo cáo, tích hợp hoặc chấp nhận ngoại lệ có kiểm soát.

| Phương án đáp ứng | Cơ chế điển hình | Đặc điểm cần xác minh | Hệ quả thường gặp |
|---|---|---|---|
| **Thay đổi quy trình / adopt standard** | Điều chỉnh cách làm về quy trình ERP chuẩn mà vẫn bảo đảm yêu cầu nghiệp vụ và kiểm soát | Process owner chấp nhận; pháp lý/kiểm soát cho phép; đào tạo và SOP cập nhật | Thường giảm nợ kỹ thuật nhưng tăng công việc quản trị thay đổi. |
| **Configuration** | Thiết lập tham số, workflow, phân quyền, rule, mẫu chứng từ hoặc báo cáo theo công cụ có sẵn | Có được hãng hỗ trợ, có thể export/version, có hoạt động trên phiên bản cung cấp | Rủi ro nâng cấp thường thấp hơn sửa lõi, nhưng cấu hình phức tạp vẫn có thể gây lỗi. |
| **Supported extension** | Plugin, extension point, event hook, app framework, custom business object được hãng hỗ trợ | API/hook có hợp đồng tương thích, giới hạn, quyền và hỗ trợ phiên bản | Cần phát triển, test, monitor và bảo trì; có thể giảm độ phụ thuộc vào lõi. |
| **Integration / side-by-side** | Tách chức năng đặc thù sang dịch vụ ngoài qua API/event, ERP giữ system of record rõ | Quyền sở hữu dữ liệu, thời gian đồng bộ, idempotency, bảo mật, giám sát và đối soát | Giảm can thiệp ERP lõi nhưng tạo rủi ro phân tán và chi phí vận hành kết nối. |
| **Low-code / automation** | Workflow, RPA, rules engine hoặc tự động hóa giao diện | Công cụ có hỗ trợ nâng cấp không; có phụ thuộc DOM, màn hình, thao tác người dùng không | Nhanh lúc đầu nhưng có thể dễ vỡ khi giao diện/quy trình thay đổi. |
| **Core modification** | Sửa mã lõi, database schema, bảng chuẩn hoặc logic giao dịch ngoài điểm mở rộng | Nhà cung cấp có cho phép và bảo hành hay không; quyền nâng cấp, trách nhiệm khi lỗi | Nguy cơ xung đột khi nâng cấp và mất khả năng hỗ trợ cao; thường là phương án cuối cùng. |
| **Workaround có kiểm soát** | Thao tác thủ công, Excel, phê duyệt ngoài ERP với biên bản đối soát | Khối lượng, SoD, lỗi người dùng, hồ sơ bằng chứng và phương án loại bỏ | Có thể dùng tạm thời nhưng chi phí lặp lại và rủi ro kiểm soát dễ bị đánh giá thấp. |

**Không suy luận “không viết code” là không có chi phí nâng cấp.** Một workflow cấu hình có thể phụ thuộc sâu vào vai trò, bảng điều kiện, quy tắc tính hoặc báo cáo; khi version mới đổi ngữ nghĩa trạng thái hoặc quyền, vẫn phải kiểm thử và chỉnh sửa.

### 2.1. Thứ tự tư duy khi quyết định giải pháp

1. **Xác nhận nhu cầu thật:** yêu cầu bắt buộc về luật, kiểm soát, giá trị khách hàng, hay chỉ là thói quen ở hệ thống cũ?
2. **Thử chức năng chuẩn:** có cách dùng ERP chuẩn để đạt kết quả mà không phá quy trình không?
3. **Đánh giá cấu hình:** workflow, rule, màn hình, mã, extension point có được hỗ trợ không?
4. **Đánh giá mở rộng/tích hợp:** có thể cô lập khác biệt ngành khỏi lõi, không đánh mất quyền kiểm soát và nguồn dữ liệu chuẩn không?
5. **So sánh chi phí vòng đời và rủi ro:** có đủ bằng chứng duy trì trong các đợt nâng cấp và hỗ trợ sản xuất không?
6. **Chỉ xem sửa lõi khi các phương án khác không đáp ứng:** cần ý kiến kiến trúc, an toàn thông tin, vận hành, nhà cung cấp và thẩm quyền chấp thuận.
7. **Ký quyết định:** chấp nhận điều kiện, owner, tiêu chí nghiệm thu và cách chuyển giao; không để “customize later” thành cam kết miệng.

## 3. Xây hồ sơ một gap trước khi ước tính

Không thể ước lượng tác động của một “tính năng tùy chỉnh” khi chưa biết nó thay đổi **bước nào, dữ liệu nào và kiểm soát nào**. Mỗi gap nên có bản ghi đủ truy vết.

| Trường | Cách ghi / câu hỏi |
|---|---|
| Gap ID, phiên bản | Ví dụ FG-P2P-014 v1.2, đường dẫn đến yêu cầu, biên bản khảo sát as-is và quy trình to-be. |
| Mục đích kinh doanh | Giảm rủi ro gì, phục vụ khách hàng nào, lợi ích đo bằng chỉ số nào? |
| Kịch bản và ngoại lệ | Trigger, vai trò, trạng thái, số lượng, đường đúng và đường sai, giao dịch ở nhiều kỳ/chi nhánh. |
| Yêu cầu bắt buộc | Chính sách, kiểm soát, nghĩa vụ pháp lý hoặc điều kiện go-live; owner xác nhận. |
| Cơ chế chuẩn đã thử | Phiên bản ERP, script demo, kết quả và lý do không đáp ứng. |
| Phương án khả thi | Cấu hình, extension, side-by-side, thay đổi quy trình, workaround hoặc sửa lõi. |
| Dữ liệu/hệ thống liên quan | Master data, chứng từ, GL, AP/AR, kho, API, batch, báo cáo và hệ thống vệ tinh. |
| Vai trò/kiểm soát | Người tạo, người duyệt, SoD, quyền override, audit log, chính sách riêng tư. |
| Khối lượng | Số user, giao dịch/ngày, tải đỉnh, kích thước dữ liệu, kỳ đóng, số phiên bản dự kiến. |
| Dấu vết chứng minh | Screenshot, PoC, API spec, test result, tài liệu hỗ trợ/version. |
| Đầu ra mong muốn | Kết quả nghiệm thu, báo cáo, log, đối soát và điều kiện phục hồi. |
| Rủi ro, chi phí, giả định | Estimate có phạm vi, người làm, nguồn dữ liệu, độ tin cậy và open items. |
| Quyết định | Phê duyệt/từ chối, điều kiện kèm theo, chủ xử lý, ngày và thẩm quyền. |

Ví dụ yêu cầu quá mơ hồ: “Cần duyệt đơn mua đặc biệt.”

Phiên bản có thể định lượng: “Với đơn mua của ba chi nhánh, hệ thống phải chọn luồng duyệt theo **tổng giá trị sau quy đổi**, loại chi phí và nguồn ngân sách; người lập không được tự duyệt; khi người duyệt nghỉ phép, ủy quyền có ngày hết hạn và lưu log; trường hợp hủy đơn sau duyệt phải yêu cầu tái xác nhận khi thay đổi thuộc tính trọng yếu. Cần kiểm chứng bằng bộ đơn chuẩn, đơn vượt hạn mức, đơn sửa và đơn từ hai chi nhánh.”

Chỉ khi mô tả rõ như vậy mới có thể xác định phạm vi script, bảng rule, số test, API liên quan và độ phức tạp nâng cấp.

## 4. Nhìn tác động tùy chỉnh qua sáu chiều

Ước lượng tác động không thể chỉ cộng số dòng mã hay số trang màn hình. Một tùy chỉnh có mã ngắn nhưng sửa workflow thanh toán hoặc tồn kho lõi có thể nguy hiểm hơn một báo cáo tùy chỉnh dài.

| Chiều đánh giá | Câu hỏi quan trọng | Chứng cứ ưu tiên |
|---|---|---|
| **1. Phạm vi quy trình (business blast radius)** | Chạm vào bao nhiêu quy trình đầu-cuối, trạng thái, phê duyệt, ngoại lệ hoặc điểm giao liên phòng ban? | BPMN/flow, process mapping, danh sách transaction và negative test. |
| **2. Dữ liệu và hạch toán** | Có đổi schema, master data, trường khóa, thuế, giá vốn, journal, report hoặc migration mapping không? | Data lineage, mapping, đối soát sổ phụ–GL, mẫu dữ liệu và report. |
| **3. Tích hợp và phụ thuộc** | Có API/hook thay đổi, event đến muộn, queue, retry, đụng ứng dụng vệ tinh hay connector khác không? | Contract/API version, dependency map, log và PoC tích hợp. |
| **4. Bảo mật và kiểm soát** | Có tạo đường bypass phê duyệt, SoD, quyền theo pháp nhân/kho, audit hoặc truy xuất dữ liệu nhạy cảm không? | Ma trận quyền, test âm tính, đánh giá bảo mật, audit trail. |
| **5. Nâng cấp/khả năng hỗ trợ** | Can thiệp điểm mở rộng được hỗ trợ hay lõi không chính thức; gắn vào phiên bản cụ thể hay không? | Chính sách vendor, compatibility notes, thử upgrade, danh mục extension. |
| **6. Vận hành/duy trì** | Ai theo dõi, xử lý lỗi, rollback, đào tạo người dùng, chạy batch và bảo trì khi nhân sự thay đổi? | Runbook, RACI, monitoring, ticket lịch sử, tài liệu bàn giao. |

Với mỗi chiều, nêu **tác động trực tiếp và gián tiếp**. Ví dụ tùy chỉnh duyệt mua có thể chỉ thêm hai bước UI, nhưng dữ liệu phê duyệt ảnh hưởng **quyền, đơn mua, API WMS, báo cáo cam kết ngân sách và thời điểm ghi nhận**; các kết nối đó mới tạo phần lớn công kiểm thử.

### 4.1. Bản đồ phụ thuộc (dependency map)

Mẫu mô tả một tùy chỉnh:

**Người lập đề nghị → Workflow duyệt tùy chỉnh → Đơn mua → Nhận hàng/đối chiếu hóa đơn → AP/GL → Báo cáo hạn mức**  
**Workflow → RBAC/SSO, Email, Mobile, Audit log; Đơn mua → API WMS/nhà cung cấp; dữ liệu → kho báo cáo.**

Khi bản phát hành ERP mới đổi interface của đơn mua, không chỉ kiểm thử màn hình workflow. Cần kiểm tra **đường xuyên suốt**: phê duyệt có tạo đúng sự kiện cho hệ thống kho không, journal có lên đúng kỳ không và báo cáo có bỏ sót đơn bị ủy quyền không.

### 4.2. Dùng loại thay đổi để chọn phạm vi thử

| Loại thay đổi | Một số bề mặt dễ bị ảnh hưởng |
|---|---|
| Custom field mới | Import/export, API payload, search, UI, báo cáo, migration, quyền xem/sửa. |
| Workflow phê duyệt | Vai trò, ủy quyền, trạng thái chứng từ, thông báo, audit, khóa kỳ, mobile. |
| Business rule/validation | API, batch, integration, giao dịch lịch sử, performance, lỗi thông báo. |
| Extension xử lý chứng từ | Posting, journal, reversal, sổ phụ, báo cáo, khóa trùng. |
| Tích hợp side-by-side | Đồng bộ, idempotency, data ownership, retry, bảo mật, log, DR và SLA. |
| Thay đổi lõi/schema | Migration, patch, dữ liệu lịch sử, vendor support, test đa phân hệ, rollback. |

## 5. Ước lượng tác động nâng cấp (upgrade impact)

### 5.1. Vì sao một nâng cấp có thể làm hỏng tùy chỉnh?

Nâng cấp ERP có thể thay đổi **API signature, schema, event order, rule execution, quyền, giới hạn extension, màn hình, thuật toán hoặc hành vi business object**. Không phải thay đổi nào cũng được mô tả là “breaking change” trong hợp đồng của mọi sản phẩm. Do đó phải kiểm chứng trên đường nâng cấp thực tế được hỗ trợ.

Rủi ro điển hình:

- **Code xung đột:** tùy chỉnh/sửa lõi đụng phần được vendor chỉnh, patch tự động thất bại.
- **API hoặc hook đổi:** extension biên dịch được nhưng chạy sai do ngữ nghĩa event thay đổi.
- **Thay đổi dữ liệu:** field/enum/schema mới khiến bản ghi lịch sử hoặc mapping hỏng.
- **Workflow và quyền:** vai trò/cơ chế ủy quyền thay đổi gây lọt hoặc chặn sai giao dịch.
- **Report mismatch:** tên field vẫn còn nhưng cách tính, kỳ hoặc trạng thái đã đổi.
- **Thay đổi giao diện:** RPA/script automation không tìm thấy phần tử hoặc click nhầm.
- **Tác động hiệu năng:** logic mở rộng gọi quá nhiều API, làm chậm transaction hoặc job đóng kỳ.
- **Khác biệt môi trường:** tính năng có trên demo tenant nhưng không có ở gói/hạ tầng sản xuất.

**Độ nguy hiểm không tỷ lệ trực tiếp với số dòng mã**: 50 dòng can thiệp posting vào GL thường cần kiểm soát nghiêm hơn 5.000 dòng tạo một dashboard độc lập.

### 5.2. Nhóm mức ảnh hưởng nâng cấp

| Mức | Dấu hiệu | Hướng đánh giá/kiểm thử |
|---|---|---|
| **Thấp** | Cấu hình hỗ trợ chính thức, ít phụ thuộc, không sửa schema/logic transaction lõi | Export cấu hình, chạy smoke/regression theo phạm vi, kiểm tra log và quyền. |
| **Trung bình** | Extension qua API được hỗ trợ, có một vài workflow/giao diện và mapping liên quan | Kiểm tra API contract, test tích hợp, dữ liệu, bảo mật và nghiệp vụ liên quan. |
| **Cao** | Nhiều luồng và hệ thống phụ thuộc, tùy chỉnh ảnh hưởng posting/hạch toán, dữ liệu hoặc nhiều extension chồng nhau | PoC upgrade trên bản sao an toàn, regression E2E, kiểm thử hiệu năng, đối soát dữ liệu. |
| **Rất cao** | Sửa lõi không hỗ trợ, thay schema chuẩn, can thiệp trực tiếp DB, không có nguồn mã/bảo trì độc lập | Cần thẩm định kiến trúc/vendor support và kế hoạch loại bỏ; có thể không qua gate chấp nhận. |

Các mức này là **định tính khởi đầu**, không thay cho chính sách hỗ trợ chính thức. Một extension qua API có thể mang mức rất cao nếu API không ổn định hoặc không có đội vận hành.

### 5.3. Phân biệt môi trường SaaS và tự quản lý

**SaaS:** lịch nâng cấp có thể do nhà cung cấp kiểm soát theo hợp đồng; khách hàng có thể bị giới hạn khả năng trì hoãn. Cần xem có sandbox/pre-release environment, tài liệu thay đổi, thông báo trước, mức lùi phiên bản, API deprecation, extension compatibility và phạm vi rollback không. “SaaS luôn tự nâng cấp miễn phí” là cách hiểu thiếu chính xác khi khách hàng vẫn phải kiểm thử tùy chỉnh, dữ liệu và tích hợp.

**On-premises/private deployment:** khách hàng có thể chủ động lịch hơn nhưng phải gánh thêm backup/restore, database compatibility, patch, middleware, hạ tầng, công cụ migration và runbook. Tùy chỉnh sửa lõi có thể khiến hệ thống kẹt ở phiên bản cũ, kéo dài phơi nhiễm bảo mật và chi phí vận hành.

**Hybrid/side-by-side:** thành phần bên ngoài ERP có vòng đời riêng. Việc nâng phiên bản ERP, middleware, dịch vụ extension hoặc identity provider phải xem **ma trận tương thích đa hệ thống**, không chỉ phiên bản ERP.

### 5.4. Chu trình kiểm tra upgrade cho tùy chỉnh

1. Lấy chính sách hỗ trợ và release note của phiên bản nguồn/đích; định danh những API/đối tượng đang dùng.
2. Trích xuất catalog extension, config, rule, interface và dependency version.
3. Khôi phục một **bản sao dữ liệu kiểm thử được phép**; snapshot, backup và xác định thời gian rollback.
4. Chạy static checks/API contract tests, migration scripts và kiểm tra quyền.
5. Nâng phiên bản trong sandbox; ghi thời gian, lỗi, log và các thay đổi cấu hình.
6. Chạy automated regression + kịch bản đầu-cuối trọng yếu và **negative tests**.
7. Đối soát nguồn–đích, số dư đầu/cuối, trạng thái chứng từ, journal và báo cáo.
8. Thử performance và khôi phục nếu tùy chỉnh liên quan SLA hoặc tải đỉnh.
9. Phân loại defect, khắc phục, retest, thẩm định rủi ro còn lại và quyết định go/no-go.
10. Sau production upgrade, giám sát hypercare, queue lỗi, biến động business KPI và log liên quan.

Một “build thành công” không có nghĩa ERP vẫn thực hiện đúng phê duyệt, kiểm soát, hạch toán và báo cáo.

## 6. Ước lượng tác động đến vận hành sau go-live

### 6.1. Các việc thường trực không có trong báo giá phát triển ban đầu

| Công việc | Ví dụ phát sinh từ tùy chỉnh | Ai thường tham gia |
|---|---|---|
| **Giám sát** | Queue lỗi, API 429/5xx, delay, batch fail, vượt ngưỡng xử lý, bất thường posting | IT Ops, integration, chủ nghiệp vụ. |
| **Xử lý sự cố** | Phê duyệt bị treo, xuất kho sai trạng thái, journal chưa sang GL, notification trùng | L1 support, L2 functional, L3 vendor/developer. |
| **Bảo trì thay đổi** | Quy chế duyệt thay đổi, đơn vị mới, thêm loại hàng/chi nhánh, đổi mapping | Process owner, BA, ERP admin, developer. |
| **Bảo mật và phân quyền** | Thay đổi quyền role, secret rotation, certificate, cập nhật IAM/SSO, rà SoD | Security, identity, ERP admin. |
| **Chạy lại và đối soát** | Reprocess event, kiểm tra giao dịch trùng, đối soát dữ liệu, sửa dữ liệu lỗi có kiểm soát | Integration, data, nghiệp vụ/kế toán. |
| **Kiểm thử hồi quy** | Mỗi patch/nâng cấp phải chạy lại những case bị ảnh hưởng | QA, key user, kỹ thuật. |
| **Tài liệu và đào tạo** | Thay SOP/runbook, bàn giao đội ca trực, đào tạo nhân viên mới | Process owner, change lead, support. |
| **Quản trị phụ thuộc** | Theo dõi license add-on, hợp đồng API, quyền sở hữu source, lịch vendor support | PMO, mua sắm, kiến trúc. |

Khi ước lượng công vận hành, phân biệt **sự kiện có lịch** (bảo trì định kỳ, patch, kiểm tra quyền) với **sự kiện bất thường** (incident, lỗi giao dịch). Các khoản lặp phải có tần suất và đơn giá; không gộp tất cả vào một dòng “maintenance 10%” thiếu căn cứ.

### 6.2. Số đo vận hành có ý nghĩa

| Chỉ số | Định nghĩa cần chốt | Cảnh báo nếu chỉ nhìn một số |
|---|---|---|
| **Incident rate** | Số sự cố liên quan tùy chỉnh theo kỳ, phân loại mức ảnh hưởng | Một lỗi đóng kỳ trọng yếu có thể nghiêm trọng hơn nhiều lỗi UI. |
| **MTTR** | Thời gian trung bình khôi phục từ thời điểm xác định theo quy ước | Phải tách khôi phục dịch vụ và sửa nguyên nhân gốc. |
| **Change lead time** | Thời gian từ yêu cầu nghiệp vụ được duyệt đến triển khai an toàn | Quá nhanh mà thiếu kiểm thử không phải cải thiện bền vững. |
| **Regression coverage** | Tỷ lệ kịch bản rủi ro có test tự động/thủ công và bằng chứng | Số testcase cao không chứng minh chất lượng nếu thiếu nhánh âm tính. |
| **Upgrade effort** | Ngày công phân tích, sửa tương thích, test, deploy/hypercare mỗi đợt | Cần tách phần lõi dự án và phần **tăng thêm do tùy chỉnh**. |
| **Data reconciliation defects** | Số lượng/giá trị chênh lệch nguồn–ERP–GL do tùy chỉnh | “Queue empty” chưa có nghĩa sổ đã đúng. |
| **SLA support achievement** | Thời gian phản hồi/khôi phục và điều kiện trách nhiệm | Cần ranh giới trách nhiệm giữa vendor, SI và đội nội bộ. |

### 6.3. Quyền sở hữu và cơ chế hỗ trợ nhiều lớp

- **L1 – Service desk/key user:** nhận ticket, phân loại lỗi, làm theo runbook được phép, giữ evidence.
- **L2 – Functional/ERP admin/data/integration:** kiểm tra cấu hình, mapping, quyền, trạng thái, đối soát và cách xử lý nghiệp vụ.
- **L3 – Developer/đối tác/vendor:** sửa lỗi code hoặc kiến trúc, đánh giá version compatibility, patch và kiểm tra hồi quy.
- **Process owner:** quyết định xử lý ngoại lệ nghiệp vụ, rủi ro chấp nhận, thay đổi chính sách.
- **Security và kiểm soát nội bộ:** chấp thuận truy cập đặc biệt, xem log, kiểm tra SoD, dữ liệu cá nhân.
- **Change advisory/governance:** phê duyệt release vào sản xuất, lịch blackout đóng kỳ, cơ chế rollback.

Một tùy chỉnh mà chỉ một lập trình viên hoặc một đối tác biết cách xử lý tạo **single point of failure**. Chi phí chuyển giao source, pipeline, tài liệu, quyền repo và khả năng hỗ trợ sau khi kết thúc hợp đồng cần tính ngay ở bước fit-gap.

## 7. Mô hình hóa chi phí vòng đời (incremental TCO)

### 7.1. TCO không chỉ gồm chi phí build

**Total cost of ownership (TCO)** trong bài tập là chi phí vòng đời **tăng thêm do phương án xử lý gap**, so với một baseline ERP chung đã thống nhất, trong một chân trời đánh giá xác định. Không tự trộn với chi phí license/nền tảng vốn như nhau ở mọi phương án.

Các thành phần:

1. **Discovery/design:** workshop, kiến trúc, đánh giá bảo mật, data mapping và PoC.
2. **Build/config:** ngày công cấu hình, phát triển, integration, license/add-on chuyên biệt.
3. **Test và triển khai:** unit, SIT, UAT, performance, SoD, regression, migration, cutover, release.
4. **Tài liệu và adoption:** SOP, runbook, huấn luyện, tài liệu vận hành, chuyển giao.
5. **Run/maintain:** support định kỳ, giám sát, sửa defect, thay đổi rule và xử lý exception.
6. **Upgrade:** impact assessment, sửa tương thích, chạy regression, dữ liệu, rollback rehearsal, hypercare từng phiên bản.
7. **Infrastructure/service:** tính toán, lưu trữ, middleware, logging, API, bảo mật và license không nằm trong baseline chung.
8. **Exit/decommission:** di chuyển rời khỏi extension, xuất dữ liệu, đóng dependency khi thay nền tảng.
9. **Rủi ro ngoài kế hoạch:** chi phí sự cố theo kịch bản; trình bày tách biệt với baseline TCO để tránh đếm hai lần.

Tùy chính sách tài chính, có thể cần ước tính thuế, chiết khấu dòng tiền, lạm phát, dự phòng và chi phí cơ hội. Đối với bài học này, mô hình đơn giản dùng số tiền danh nghĩa, **không chiết khấu**, minh họa phép so sánh ba năm.

### 7.2. Công thức và nguyên tắc tránh đếm hai lần

Ký hiệu:

- \(C_0\): thiết kế, xây dựng, kiểm thử, triển khai và đào tạo ban đầu.
- \(O_y\): chi phí duy trì thường xuyên trong năm \(y\), **không bao gồm** công riêng của đợt nâng cấp.
- \(U_k\): công kiểm thử/sửa tương thích, triển khai và ổn định ở lần nâng cấp \(k\), **không trùng** phạm vi support thường xuyên.
- \(I_y\): hạ tầng/license bổ sung năm \(y\).
- \(E\): chi phí kết thúc/thoái lui nếu dự kiến trong chân trời kế hoạch.

\[
TCO_{N\text{ năm}}=C_0+\sum_{y=1}^{N}(O_y+I_y)+\sum_{k=1}^{m}U_k+E.
\]

Nếu dùng mô hình có chiết khấu, quy đổi từng dòng tiền theo thời điểm phát sinh với lãi suất chiết khấu được bộ phận tài chính phê duyệt, chứ không dùng bừa một tỷ lệ “ngành”.

**Quan trọng:** nếu hợp đồng support đã bao gồm hai đợt upgrade regression, không cộng thêm cùng số công vào \(U_k\); nếu có phí API add-on đã tính trong chi phí license của ERP chung, không cộng lại vào extension. Dòng dự phòng sự cố cần ghi rõ đã gồm hay chưa gồm trong phí support.

### 7.3. Ma trận thu thập dữ liệu ước lượng

| Dòng chi phí | Cơ sở estimate | Nguồn xác minh |
|---|---|---|
| Build/config | Số đối tượng, rule, workflow, giao diện, complexity, ngày công theo vai trò | Estimate của SI/nhóm delivery, PoC và backlog. |
| Initial testing | Số E2E/negative case, dữ liệu mock, số pháp nhân, tích hợp, cycle | QA plan và thẩm định lead nghiệp vụ. |
| Support thường xuyên | Số incident, giờ theo role, ca trực, giám sát, sửa rule theo năm | SLA/runbook, kinh nghiệm nội bộ hoặc báo giá minh bạch. |
| Mỗi lần upgrade | Số dependency, quy mô regression, sửa API/schema, migration, rehearsal | Release policy vendor, thử sandbox, lịch nâng cấp. |
| License/infra | Gói add-on, API usage, compute, logging, backup và DR | Điều khoản báo giá, kiến trúc được duyệt. |
| Thoái lui | Export data, loại dependency, thay thế workflow/integration | Exit plan, hợp đồng về quyền sở hữu và dữ liệu. |
| Rủi ro | Xác suất và hậu quả theo sự kiện; biện pháp giảm thiểu | Risk workshop với owner và dữ liệu sự cố hợp lệ nếu có. |

### 7.4. Mức độ tin cậy của estimate

| Tình trạng bằng chứng | Cách báo cáo |
|---|---|
| **Có PoC đo được và báo giá/contract rõ** | Base estimate theo khối lượng đã chứng minh, lưu phạm vi áp dụng. |
| **Chưa PoC nhưng có kiến trúc và tương quan từ dự án tương tự** | Khoảng ước lượng thấp–cơ sở–cao, nêu điều kiện so sánh. |
| **Phụ thuộc roadmap, API chưa công bố, hoặc hỗ trợ chưa rõ** | Không đưa một số chắc chắn; ghi giả định rủi ro, lên lịch PoC/đàm phán. |
| **Phương án core modification không được hỗ trợ** | Không hợp thức hóa bằng cách gán giá thấp; xem gate hỗ trợ/bảo mật. |

Có thể dùng **three-point estimate**: thấp/khả dĩ/cao hoặc phân tích kịch bản. Nếu tổ chức áp dụng kỹ thuật PERT, cần quy định rõ tính chất xác suất và nguồn số liệu; không coi phép trung bình là sự chắc chắn.

## 8. Định lượng rủi ro, mức trọng yếu và sự phụ thuộc

### 8.1. Ma trận rủi ro sơ bộ

Một mô hình chấm rủi ro có thể dùng \(R=P\times I\), với khả năng xảy ra \(P\) và mức ảnh hưởng \(I\) đều là **thang định tính 1–5** đã được định nghĩa trước. Ví dụ:

| Mức | Khả năng xảy ra (định tính) | Ảnh hưởng (định tính) |
|---|---|---|
| 1 | Hiếm trong điều kiện hệ thống đánh giá | Giao diện phụ, không ảnh hưởng tác nghiệp trọng yếu. |
| 2 | Không thường xuyên | Một nhóm người dùng bị ảnh hưởng, có quy trình khôi phục. |
| 3 | Có khả năng trong chu kỳ vận hành | Gián đoạn một nghiệp vụ, cần hỗ trợ liên phòng ban. |
| 4 | Khả năng cao khi đổi phiên bản/tải | Gián đoạn hoạt động trọng yếu hoặc sai dữ liệu đáng kể. |
| 5 | Gần như chắc trong tình huống xác định | Chặn go-live/đóng kỳ, tổn thất trọng yếu hoặc kiểm soát bắt buộc thất bại. |

Đây chỉ là cách **ưu tiên rủi ro**, không phải xác suất phần trăm và không được quy trực tiếp \(R=16\) thành tổn thất 16%. Rủi ro có thể có nhiều tác động khác nhau (pháp lý, khách hàng, vận hành, dữ liệu, bảo mật); không rút gọn bằng một tổng điểm nếu có điều kiện bắt buộc.

### 8.2. Expected risk cost: khi có giả định xác suất rõ

Nếu xác định được xác suất \(p_j\) của **một sự kiện cụ thể** và chi phí bổ sung \(L_j\) nếu sự kiện xảy ra:

\[
E(C_{\text{risk}})=\sum_j p_j L_j.
\]

Chỉ cộng kỳ vọng cho **các sự kiện hoặc lần tiếp xúc được định nghĩa rõ** và tránh trùng với chi phí đã bao trong baseline TCO. Kỳ vọng chi phí không phải mức dự phòng bảo đảm đủ để ứng phó sự cố nghiêm trọng và **không thay** yêu cầu bảo mật, pháp định hoặc gate go-live.

Ví dụ: mỗi trong hai đợt upgrade có xác suất giả định 20% gây một sự cố tương thích cần xử lý bổ sung 100 triệu đồng (số này **không có trong effort nâng cấp định kỳ**). Kỳ vọng chi phí sự cố của hai đợt:

\[
2\times0{,}20\times100=40\text{ triệu đồng}.
\]

Không được nói chắc dự án sẽ mất 40 triệu; sự cố có thể không xảy ra, hoặc có thể mất 100 triệu ở một lần và hơn nữa ở lần khác. Khi sai khác tác động lớn, trình bày thêm kịch bản xấu nhất có căn cứ, khả năng khôi phục và giới hạn chấp nhận.

### 8.3. Dấu hiệu một tùy chỉnh có blast radius lớn

- Nằm ngay trước/giữa **posting, đóng kỳ, duyệt thanh toán, xuất hàng hoặc bàn giao khách**.
- Thay **quy tắc sở hữu dữ liệu hoặc ID nghiệp vụ**, làm các hệ thống vệ tinh phải đổi theo.
- Điều khiển trạng thái mà **nhiều API và batch** có quyền thay đổi.
- Có bản ghi lịch sử khó chuyển đổi, liên quan serial/lot/chất lượng hoặc tài sản cần truy vết lâu.
- Cần quyền admin, sửa trực tiếp database hoặc bypass workflow chuẩn.
- Là dịch vụ bên ngoài nhưng **không có cơ chế reprocess/idempotency**, không có monitoring hoặc người trực.
- Chưa có source, tài liệu, môi trường test, đường nâng cấp/rollback hoặc điều khoản hỗ trợ.

Khi nhiều dấu hiệu xuất hiện, tăng mức ưu tiên PoC và kiểm soát thay vì chỉ cộng thêm vài ngày công tùy ý.

## 9. Ví dụ thực hành định lượng: ba phương án xử lý một gap duyệt mua

### 9.1. Bối cảnh và yêu cầu

Doanh nghiệp giả định có **ba chi nhánh**, cần duyệt đơn mua theo tổng tiền và loại ngân sách. Process owner xác nhận: người lập đơn không được tự duyệt, có ủy quyền theo thời hạn, sửa đơn sau duyệt có thể phải duyệt lại, log truy vết bắt buộc; dữ liệu phải tiếp tục qua nhận hàng và AP. ERP chuẩn mới chỉ đáp ứng một phần luồng.

Đội dự án xét ba phương án đã qua PoC về **functional outcome và SoD** trong giả định của bài:

- **A – Cấu hình:** dùng workflow và rule chuẩn, chấp nhận thay đổi nhỏ trong cách người dùng thao tác nhưng không vi phạm yêu cầu bắt buộc.
- **B – Extension qua cơ chế được hỗ trợ:** giữ quy trình quen thuộc hơn, thêm plugin và logic kiểm soát; phụ thuộc API/hook.
- **C – Sửa lõi:** can thiệp vào logic duyệt/transaction hiện hữu. Đây là lựa chọn rủi ro cao; chỉ được coi là phương án kỹ thuật để so sánh nếu nhà cung cấp và thẩm quyền dự án cho phép. Nếu chính sách vendor cấm, C sẽ **Fail gate hỗ trợ** dù chi phí tưởng như hấp dẫn.

Giả định để so sánh chi phí tăng thêm: **chân trời ba năm**, dự kiến **hai đợt nâng cấp lớn**, đơn giá nội bộ quy đổi **4 triệu đồng/ngày công** cho tất cả công việc, không chiết khấu và không có license/infra chênh lệch. Các chi phí chung của ERP được loại khỏi bảng; chúng giống nhau giữa ba lựa chọn.

### 9.2. Bảng ngày công đã phân phạm vi

| Hạng mục | A: Cấu hình | B: Extension | C: Sửa lõi |
|---|---:|---:|---:|
| Thiết kế và thực hiện ban đầu (ngày công) | 12 | 32 | 28 |
| SIT/UAT, bảo mật, đối soát, cutover ban đầu (ngày công) | 8 | 14 | 16 |
| Tài liệu, SOP, huấn luyện, bàn giao (ngày công) | 6 | 8 | 10 |
| Support/bảo trì định kỳ **mỗi năm** (ngày công/năm) | 7 | 14 | 20 |
| Phân tích tương thích + sửa + regression **mỗi lần nâng cấp** (ngày công/lần) | 3 | 8 | 22 |

Phân biệt: các ngày công support định kỳ **không bao gồm** ngày công cho hai đợt nâng cấp; mục “thiết kế và thực hiện” đã gồm cả phần cấu hình/phát triển; không tính thêm lần thứ hai.

### 9.3. Tính incremental TCO ba năm

Quy đổi đơn vị là **triệu đồng** và số đợt upgrade \(m=2\):

| Khoản mục | Công thức A | A | Công thức B | B | Công thức C | C |
|---|---|---:|---|---:|---|---:|
| Build/design | \(12\times4\) | 48 | \(32\times4\) | 128 | \(28\times4\) | 112 |
| Test ban đầu | \(8\times4\) | 32 | \(14\times4\) | 56 | \(16\times4\) | 64 |
| Documentation/adoption | \(6\times4\) | 24 | \(8\times4\) | 32 | \(10\times4\) | 40 |
| Support 3 năm | \(7\times3\times4\) | 84 | \(14\times3\times4\) | 168 | \(20\times3\times4\) | 240 |
| 2 lần upgrade | \(3\times2\times4\) | 24 | \(8\times2\times4\) | 64 | \(22\times2\times4\) | 176 |
| **Incremental TCO 3 năm** | | **212** | | **448** | | **632** |

Kiểm tra phép cộng:

- **A = 48 + 32 + 24 + 84 + 24 = 212 triệu đồng.**
- **B = 128 + 56 + 32 + 168 + 64 = 448 triệu đồng.**
- **C = 112 + 64 + 40 + 240 + 176 = 632 triệu đồng.**

Trong giả định này **A rẻ nhất theo incremental TCO**, **B đắt hơn A 236 triệu**, **C đắt hơn A 420 triệu**. Quyết định chỉ hợp lệ nếu A đã chứng minh đạt các yêu cầu nghiệp vụ/kiểm soát bắt buộc. Không thể tiết kiệm bằng cách bỏ SoD, đối soát AP hoặc logic duyệt lại cần thiết.

### 9.4. Phân tích rủi ro bổ sung theo từng đợt nâng cấp

Giả định mỗi upgrade có xác suất phát sinh **chi phí khắc phục sự cố tương thích ngoài gói regression đã tính** như sau:

| Kịch bản | Xác suất sự cố **mỗi** upgrade | Chi phí ngoài kế hoạch khi xảy ra (triệu) | Kỳ vọng cho 2 upgrade (triệu) |
|---|---:|---:|---:|
| A | 5% | 50 | \(2\times0{,}05\times50=5\) |
| B | 20% | 100 | \(2\times0{,}20\times100=40\) |
| C | 50% | 160 | \(2\times0{,}50\times160=160\) |

Nếu trình bày một chỉ số **TCO + chi phí rủi ro kỳ vọng**, các kết quả giả định là:

- **A: 212 + 5 = 217 triệu đồng**.
- **B: 448 + 40 = 488 triệu đồng**.
- **C: 632 + 160 = 792 triệu đồng**.

Đây chỉ là **phân tích nhạy theo giả định xác suất**, không phải tỷ lệ sự cố thực tế của cấu hình, extension hoặc sửa lõi. Không được dùng expected value để tuyên bố C “an toàn” hoặc “đạt hỗ trợ” nếu vendor không công nhận loại sửa đổi này.

### 9.5. Kiểm tra độ nhạy chu kỳ nâng cấp

Nếu kế hoạch thay đổi từ **2 lên 4 đợt nâng cấp** trong ba năm, còn ngày công từng đợt và các khoản khác giữ nguyên:

| Kịch bản | TCO với 2 upgrade | Thêm 2 upgrade | TCO với 4 upgrade |
|---|---:|---:|---:|
| A | 212 | \(2\times3\times4=24\) | **236** |
| B | 448 | \(2\times8\times4=64\) | **512** |
| C | 632 | \(2\times22\times4=176\) | **808** |

Khi tần suất nâng cấp tăng, chi phí của phương án phụ thuộc sâu vào lõi tăng nhanh hơn theo giả định công sức mỗi lần. Tuy vậy, nếu A cần license workflow đắt, B có extension có thể dùng lại cho nhiều quy trình hoặc việc thay đổi quy trình A gây mất năng suất, phải bổ sung **dòng chi phí khác biệt có căn cứ** trước khi chốt. Ví dụ định lượng không thay kết luận kiến trúc có kiểm chứng.

### 9.6. Khuyến nghị theo điều kiện, không chỉ theo số tiền

Với dữ kiện giả định, đề xuất **A** nếu PoC chứng minh đáp ứng workflow, SoD, audit, AP, phân quyền/ủy quyền và trải nghiệm người dùng được chấp nhận. Nếu A không đạt một **gate bắt buộc**, không chọn A vì TCO thấp; đánh giá B cùng rủi ro và chi phí bổ sung. C cần kiểm tra chính sách hỗ trợ/lộ trình nâng cấp: phương án sửa lõi **không được hỗ trợ** có thể bị loại hoàn toàn. Kết luận phải ghi những giả định còn thiếu: phí add-on, hiệu năng, hỗ trợ của SI, thay đổi quy trình, exit cost, chi phí license và rủi ro pháp lý (nếu có).

## 10. Một khung chấm điểm tác động có trọng số

### 10.1. Chấm theo chiều rủi ro, tách gate và điểm

Một hội đồng có thể dùng **điểm tác động 1–5**: 1 ít ảnh hưởng, 5 ảnh hưởng rất lớn, cùng mô tả neo theo phạm vi dự án. Đây **không phải** điểm năng lực ERP, cũng không phải xác suất phần trăm.

| Tiêu chí tác động | Trọng số ví dụ | Điểm 1 (ít ảnh hưởng) | Điểm 5 (rất lớn) |
|---|---:|---|---|
| Phụ thuộc lõi/khả năng tương thích | 25% | Chỉ dùng extension point đã được hỗ trợ ổn định | Sửa trực tiếp lõi/schema, không có cam kết hỗ trợ |
| Phạm vi quy trình và tài chính | 20% | Báo cáo phụ ít người dùng | Nhiều bước P2P/O2C/R2R, ảnh hưởng posting/khóa kỳ |
| Độ phức tạp tích hợp và dữ liệu | 15% | Một đầu ra không ghi ngược | Nhiều hệ thống, thay ID/schema, đồng bộ hai chiều |
| Bảo mật/SoD/audit | 15% | Không tạo quyền hoặc luồng duyệt mới | Có nguy cơ bypass kiểm soát trọng yếu |
| Công hồi quy và triển khai upgrade | 15% | Có test tự động và dễ reset | Cần retest nhiều hệ thống, khó rollback |
| Khả năng vận hành và thay thế nhân sự | 10% | Runbook/source rõ, vận hành chuẩn | Chỉ một đối tác biết, thiếu giám sát/hỗ trợ |
| **Tổng** | **100%** | | |

\[
\text{Điểm tác động (1–5)} = \sum_i w_i s_i/100.
\]

Giả sử một phương án có điểm sáu chiều tương ứng **(4, 3, 4, 5, 4, 3)** thì:

\[
0{,}25\times4+0{,}20\times3+0{,}15\times4+
0{,}15\times5+0{,}15\times4+0{,}10\times3
=3{,}85/5.
\]

Số **3,85/5** là chỉ số ưu tiên thẩm định/rủi ro ở khung ví dụ. Không có chuẩn phổ quát cho “an toàn dưới 3,0”; ngưỡng low/medium/high và người quyết định phải được dự án chốt trước. Nếu vi phạm **gate pháp lý, dữ liệu hoặc hỗ trợ bắt buộc**, điểm bình quân thấp không làm phương án đủ điều kiện.

### 10.2. Điều kiện loại trừ cần xem xét độc lập

Tùy dự án, các gate có thể là:

- Không được sửa lõi không được hãng hỗ trợ nếu tổ chức yêu cầu giữ bảo hành và lộ trình cập nhật.
- Không bypass phê duyệt thanh toán, quyền, phân tách nhiệm vụ hoặc kiểm soát hàng chất lượng bị hold.
- Không tạo giao dịch trùng/mất dữ liệu trong tích hợp và có cách đối soát phục hồi được chứng minh.
- Phải truy vết nguồn chứng từ tới sổ cái/báo cáo theo nhu cầu kiểm toán.
- Không làm vượt RTO/RPO, giới hạn hiệu năng hoặc nghĩa vụ bảo vệ dữ liệu **đã được duyệt**.
- Phải có chủ sở hữu nguồn mã, tài liệu, hỗ trợ, quyền truy xuất và phương án khắc phục sau bàn giao.

Các gate không được thêm tùy tiện sau khi biết ứng viên nào có điểm cao; thay đổi cần phê duyệt và áp dụng công bằng cho các phương án tương đương.

## 11. Thiết kế kiểm thử để chứng minh tác động thực tế

### 11.1. Các lớp kiểm thử tùy chỉnh

| Cấp kiểm thử | Mục tiêu | Bằng chứng |
|---|---|---|
| **Unit/component** | Rule, validation, tính toán, mapping, hành vi lỗi đơn lẻ | Kết quả test tự động và coverage theo logic quan trọng. |
| **Integration / contract** | API/event, thay đổi schema, phiên bản, retry, timeouts | Trace ID, payload mẫu đã ẩn danh, bảng đối soát và log lỗi. |
| **SIT end-to-end** | Luồng nhiều phân hệ, trạng thái và bút toán đi đúng | Chứng từ nguồn → nghiệp vụ → GL/report; negative test. |
| **UAT** | Key user xác nhận yêu cầu và ngoại lệ bằng dữ liệu thực tế đại diện | Biên bản nghiệm thu, expected/actual và owner. |
| **Security/SoD** | Người không có quyền không thể bypass, lộ dữ liệu hoặc thay đổi rule | Kiểm thử với account theo vai trò, audit log và báo cáo kiểm tra. |
| **Performance/scale** | Tải đỉnh, batch, số lượng rule và dữ liệu có vượt SLA không | Benchmark với môi trường, khối lượng, ngưỡng đã chốt. |
| **Migration/reconciliation** | Dữ liệu cũ–mới, số dư, trạng thái, mapping không sai | So sánh record count/value và ngoại lệ đã duyệt. |
| **Upgrade/rollback rehearsal** | Sau patch/version mới vẫn hoạt động, có phương án phục hồi an toàn | Checklist, log test, thời gian và chứng cứ phục hồi. |

Mỗi thay đổi phải có **ma trận ảnh hưởng để chọn regression**, không chỉ chạy lại một màn hình vừa sửa. Tùy chỉnh nằm trên P2P có thể đòi test O2C/R2R nếu dùng chung nhà cung cấp, tài khoản hoặc dữ liệu thuế. Chạy test “đường đúng” mà không thử tài khoản không có quyền, sự kiện gửi lặp và chứng từ đóng kỳ sẽ bỏ sót lỗi trọng yếu.

### 11.2. Test script cho ví dụ duyệt đơn mua

| Mã | Input và bước | Expected result |
|---|---|---|
| FG-P2P-T01 | Người lập tạo đơn dưới ngưỡng theo chính sách | Workflow chọn đúng tuyến phê duyệt và ghi log nguồn. |
| FG-P2P-T02 | Tạo đơn vượt ngưỡng theo pháp nhân/cost center | Đúng cấp phê duyệt, không tự duyệt và không bị bỏ qua qua API. |
| FG-P2P-T03 | Người duyệt vắng mặt, ủy quyền trong thời hạn | Chỉ người được ủy quyền hợp lệ duyệt, đủ vết audit. |
| FG-P2P-T04 | Ủy quyền đã hết hạn hoặc trái vai trò | Phê duyệt bị chặn và có thông báo rõ. |
| FG-P2P-T05 | Sửa giá/đối tượng sau khi đã duyệt | Workflow đánh giá lại theo quy tắc; không giữ duyệt cũ nếu thay đổi trọng yếu. |
| FG-P2P-T06 | API gửi cùng đơn hai lần hoặc lỗi timeout | Không sinh hai đơn/bút toán sai; có event ID và logic retry. |
| FG-P2P-T07 | Nhận hàng, hóa đơn và thanh toán theo đơn đã duyệt | P2P–AP/GL liên kết đủ, mapping, kỳ và đối soát đúng. |
| FG-P2P-T08 | Nâng phiên bản ERP trên sandbox | Các case T01–T07 vẫn đạt hoặc có defect/biện pháp được xác nhận. |

Cần chốt dữ liệu mẫu cụ thể và kết quả theo chính sách đã phê duyệt; bảng là **khung kịch bản**, không tự quy định hạn mức mua hàng của một công ty.

## 12. Kiến trúc giảm nợ tùy chỉnh và nguyên tắc thiết kế

### 12.1. Sử dụng điểm mở rộng chính thức

Ưu tiên **contract được nhà cung cấp hỗ trợ**: API, extension point, event, cấu hình exportable, migration tooling và chính sách versioning. Không truy cập trực tiếp bảng DB chuẩn chỉ vì thao tác nhanh hơn API.

Khi extension được tách riêng, cần:
- Cơ chế idempotency và correlation ID cho giao dịch ghi.
- Retry có giới hạn, dead-letter queue hoặc bảng lỗi và quy trình reprocess.
- Bảo mật máy–máy, quyền tối thiểu, quản lý secrets, mã hóa theo kiến trúc duyệt.
- Các trạng thái nhất quán; nguồn dữ liệu chính (system of record) xác định rõ.
- Đối soát nghiệp vụ, không chỉ đối soát HTTP status.
- Monitor, alert, tracing và dashboard số giao dịch chờ/lỗi.
- CI/CD, kiểm thử contract và lưu phiên bản cấu hình.
- Tài liệu fallback, cách tắt an toàn hoặc rollback trong phạm vi cho phép.

**Side-by-side không miễn phí:** nó giúp giảm tác động sửa lõi nhưng tăng chi phí runtime, integration, bảo mật, quan sát và vận hành đa hệ thống. Phải đưa các khoản đó vào bảng TCO.

### 12.2. Giảm tùy chỉnh bằng chuẩn hóa nghiệp vụ

Trước khi lập trình, chủ quy trình cần hỏi:

- Yêu cầu bắt nguồn từ nghĩa vụ bắt buộc hay từ một biểu mẫu lịch sử?
- Có thể đạt kiểm soát tương đương bằng quy trình chuẩn và cấu hình không?
- Những ngoại lệ hiện tại có cần giữ nguyên trong ERP mới không?
- Sự thay đổi có thể thực hiện ở **một luồng bên ngoài ERP** mà vẫn giữ dữ liệu chuẩn, SoD và báo cáo không?
- Việc giảm tùy chỉnh cần đào tạo bao nhiêu người, sửa SOP nào và hỗ trợ giai đoạn chuyển đổi thế nào?

Chi phí đào tạo và đổi quy trình cần được lượng hóa, không “cho không” phương án standard; nhưng nếu quy trình cũ không còn cần thiết thì không nên tái tạo chỉ để giảm phản đối người dùng.

## 13. Quản trị thay đổi khi từ fit-gap sang triển khai

### 13.1. Mẫu quyết định thiết kế cho một tùy chỉnh

| Mục | Nội dung yêu cầu |
|---|---|
| Decision ID | Liên kết gap ID, yêu cầu nguồn và bản to-be đã duyệt. |
| Phương án đánh giá | Standard/configuration/extension/integration/core/workaround và lý do loại phương án. |
| Lợi ích và KPI | Giá trị/kiểm soát đạt được, cách đo, chủ sở hữu. |
| Kiến trúc/dữ liệu | Ảnh hưởng CoA, AP/AR, kho, báo cáo, API, các hệ thống. |
| Chính sách hỗ trợ | Điểm mở rộng, phiên bản, license, giới hạn nâng cấp, cam kết vendor/SI. |
| Ước lượng TCO | Base case, biến số, khoản ngoài phạm vi, kịch bản thay đổi chu kỳ upgrade. |
| Rủi ro | Gate, xác suất/ảnh hưởng khi có cơ sở, residual risk, mitigation, owner. |
| Kiểm thử và nghiệm thu | SIT, UAT, performance, SoD, regression upgrade, migration đối soát. |
| Vận hành | Monitoring, support L1–L3, runbook, SLA, backlog bảo trì, rollback. |
| Quyết định và điều kiện | Người phê duyệt, ngày, điều kiện trước design sign-off/go-live, hạn và chủ xử lý. |

### 13.2. Baseline và kiểm soát phát sinh

Sau khi quyết định, tạo **customization register** với:
- Mã, mô tả, phiên bản, đơn vị sở hữu, ưu tiên và liên kết yêu cầu.
- Cơ chế thực hiện, mức hỗ trợ, source repo/config, version ERP và extension dependency.
- Estimate hiện hành, ngân sách/đơn giá, mốc hoàn thành, người triển khai.
- Test case E2E/negative, defects, chứng cứ và mức độ regression cần thiết.
- Kế hoạch nâng cấp, tài liệu hỗ trợ và lịch rà soát sunset/retire.
- Các thay đổi về scope, thiết kế và chi phí được duyệt theo quy trình thay đổi.

Không để một thay đổi vài dòng rule không có phê duyệt trôi vào hệ thống sản xuất. **Nhỏ về mã không đồng nghĩa nhỏ về nghiệp vụ hoặc kiểm soát**. Mỗi thay đổi trên quy trình tài chính, kho và kiểm soát phải được đánh giá tác động tương ứng.

### 13.3. Điều khoản hợp đồng và bàn giao

Khi dùng đối tác triển khai, cần làm rõ trong phạm vi đàm phán/hợp đồng:

1. Thành phần nào là **standard**, **configuration**, **extension**, **core modification**; quyền sở hữu và quyền truy cập source/config.
2. Trách nhiệm khi vendor nâng cấp làm extension không tương thích; phạm vi miễn phí và phí phát sinh.
3. Cam kết hỗ trợ phiên bản, thông báo deprecation, thời gian cung cấp sandbox và khắc phục lỗi.
4. Tài liệu kỹ thuật, sơ đồ dữ liệu, API, runbook, monitoring, SOP, test suite và chuyển giao.
5. Ai chịu phí license, cloud, monitoring, bảo mật, certificate và integration middleware.
6. Cơ chế kiểm tra nghiệm thu bằng expected results; không chỉ bàn giao “module đã cài”.
7. RTO/RPO và SLA vận hành nếu thuộc phạm vi, thời gian phản hồi/khôi phục, escalation.
8. Hỗ trợ chuyển đổi sang nhà cung cấp khác hoặc loại bỏ customization nếu hết hạn hợp đồng.

Đây là danh sách **yêu cầu thương lượng**, không khẳng định mọi điều khoản đều sẵn có từ nhà cung cấp.

## 14. Cutover, go-live và hỗ trợ sau triển khai

Một tùy chỉnh quan trọng chỉ được coi sẵn sàng vận hành khi:

- **Master data và mapping** đã được làm sạch, chuyển đổi và phê duyệt; trường tùy chỉnh có quy tắc chuyển đổi từ dữ liệu cũ.
- **Số dư đầu kỳ và open transactions** đã đối soát; không tạo chứng từ/GL hai lần khi chạy mock cutover và tải lại.
- **Quyền theo vai trò** đã được thử bằng account thích hợp, đặc biệt quyền override, duyệt, sửa rule và xuất dữ liệu.
- **Kịch bản E2E** và tình huống bị từ chối đạt theo điều kiện nghiệm thu, defect trọng yếu có quyết định minh bạch.
- **Khả năng phục hồi** được diễn tập theo môi trường đại diện; nếu rollback ERP không khả thi sau khi dữ liệu đã ghi, phải có phương án forward-fix và đối soát được duyệt.
- **Người vận hành, vendor/SI** đã nhận runbook, tài liệu, monitoring và cơ chế sự cố.
- **Lịch đóng kỳ/cutover blackout** đã ghi, tránh upgrade tùy chỉnh giữa giai đoạn khóa sổ hoặc chuyển hệ thống khi không được cho phép.
- **Hypercare** có KPI theo dõi riêng các tùy chỉnh: lỗi workflow, event trùng, queue pending, AP/GL mismatch, thời gian xử lý và phản hồi người dùng.

**Không dùng “deploy thành công” làm tiêu chí nghiệm thu duy nhất.** Cần kiểm tra tác động thực tế trên quy trình, kiểm soát và số liệu, cùng khả năng hỗ trợ sau khi đội dự án rời đi.

## 15. Bài tập độc lập và hướng dẫn tự đối chiếu

### 15.1. Đề bài

Một doanh nghiệp sản xuất cân nhắc **một extension được hỗ trợ chính thức** để bổ sung rule cách ly lô hàng không đạt chất lượng. Quy định nghiệp vụ: lot trạng thái Hold không được xuất cho bán hàng hoặc sản xuất, kể cả khi lệnh đi qua WMS API. Đội dự án chưa kiểm thử đầy đủ kịch bản WMS offline.

Dự toán **tăng thêm**, đơn vị **triệu đồng**:

| Thành phần | Giá trị |
|---|---:|
| Thiết kế và build extension ban đầu | 90 |
| SIT/UAT, phân quyền, đối soát và tài liệu ban đầu | 45 |
| Phí license/infra riêng cho extension mỗi năm | 18 |
| Support định kỳ mỗi năm, không tính các đợt upgrade | 24 |
| Công tương thích và regression mỗi lần ERP upgrade | 30 |
| Chân trời xem xét | 4 năm |
| Số lần upgrade dự kiến | 3 |

Giả định rủi ro: ở **mỗi** lần upgrade có xác suất 15% phát sinh lỗi tương thích khiến phải chi **80 triệu đồng** ngoài các khoản đã tính; không giả định có thêm sự cố nào khác. Không chiết khấu.

**Câu hỏi:**

1. Tính incremental TCO 4 năm trước rủi ro.
2. Tính chi phí rủi ro kỳ vọng theo giả định và chỉ số TCO cộng rủi ro kỳ vọng.
3. Nếu tăng thành **5 upgrade** trong cùng bốn năm, TCO trước rủi ro tăng bao nhiêu?
4. Có được chốt phương án này để go-live khi chưa chứng minh WMS API từ chối lot Hold không? Cần PoC gì?
5. Nếu nhà cung cấp đề xuất dùng trực tiếp database update để đổi trạng thái Hold thành Released, hãy giải thích tác động đến nâng cấp và vận hành, nêu một hướng xử lý tốt hơn.

### 15.2. Gợi ý đáp án tự đối chiếu

1. **Base incremental TCO** = 90 + 45 + 4×18 + 4×24 + 3×30 = 135 + 72 + 96 + 90 = **393 triệu đồng**.
2. **Kỳ vọng chi phí sự cố** = 3×0,15×80 = **36 triệu**. Chỉ số TCO + chi phí rủi ro kỳ vọng = **429 triệu đồng**. Đây không phải chi phí chắc chắn phát sinh và không thay thế mức dự phòng hoặc quyết định gate.
3. Hai lần upgrade bổ sung mỗi lần 30 triệu → **tăng 60 triệu**; TCO trước rủi ro mới **453 triệu**. Nếu tính cả rủi ro kỳ vọng cho 5 lần upgrade, cần cập nhật lại thành 5×0,15×80=60 triệu, tổng minh họa 513 triệu; không được giữ 36 khi số lần tiếp xúc thay đổi.
4. **Chưa thể chấp nhận go-live đối với một kiểm soát bắt buộc chưa được chứng minh.** PoC phải tạo lot Hold, gửi lệnh xuất từ UI và từ WMS API trong các trạng thái online/offline/retry, xác nhận nghiệp vụ bị chặn ở nơi thực thi, không trừ tồn và không sinh giao dịch/GL sai; kiểm tra log, phân quyền release, đồng bộ sau reconnect và đối soát hai hệ thống. Nếu chính sách nghiệp vụ coi đây là gate, trạng thái là **Pending/Blocked** cho đến khi có bằng chứng Pass hoặc quyết định thay đổi yêu cầu đúng thẩm quyền.
5. Sửa trực tiếp DB có nguy cơ vượt qua logic nghiệp vụ, audit, quyền, kiểm soát nhất quán và hỏng khi schema đổi; còn có thể làm WMS–ERP bất nhất. Ưu tiên **workflow release và API/extension point chính thức** có xác thực, phê duyệt, audit, event đồng bộ và đối soát. Nếu không có điểm mở rộng phù hợp, đánh giá gap/kiến trúc và trình hội đồng quyết định, không tự thực hiện database update.

## 16. Sai lầm thường gặp khi ước lượng tùy chỉnh

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Chỉ báo số ngày công lập trình | Bỏ qua SIT/UAT, migration, quyền, tài liệu, support, upgrade | Dùng TCO vòng đời với nhóm cost rõ và owner xác nhận. |
| Coi “configuration = không rủi ro” | Khi đổi version rule/role vẫn có thể sai nghiệp vụ | Quản lý phiên bản cấu hình, test E2E và negative. |
| Coi side-by-side là miễn nợ nâng cấp | Thêm API, middleware, cloud, token, đối soát và DR | Ước lượng cả hai vòng đời và tổng số điểm phụ thuộc. |
| Tính upgrade bằng một tỷ lệ cố định không căn cứ | Thiếu công hồi quy hoặc dự trù quá cao | Dựng danh mục dependency/testcase và chạy upgrade sandbox. |
| Đếm trùng phí hỗ trợ và upgrade | Phóng đại TCO hoặc báo số không rõ | Gắn phạm vi từng dòng chi phí và trách nhiệm hợp đồng. |
| Không tính thay đổi quy trình của phương án chuẩn | So sánh thiên lệch bất lợi cho configuration | Đưa đào tạo, SOP, trải nghiệm và năng suất có chứng cứ vào estimate. |
| Chấm điểm tổng để che vi phạm SoD/gate | Có thể lựa chọn giải pháp không an toàn hoặc không được hỗ trợ | Tách gate Pass/Fail/Pending khỏi các điểm có trọng số. |
| Chưa rõ ownership source và license | Khó sửa, không nâng cấp, lệ thuộc một đối tác | Chốt quyền, tài liệu, repo, CI/CD, support và exit plan. |
| Chỉ test khi mới triển khai | Lỗi có thể xuất hiện sau patch hoặc dữ liệu lớn lên | Lập bộ regression định kỳ, sandbox upgrade và giám sát vận hành. |
| Bỏ qua dữ liệu chuyển đổi và báo cáo | Số mới không khớp lịch sử/GL, kiểm toán không truy được | Mapping và reconcile từ nguồn–sổ phụ–GL–report. |
| Sửa dữ liệu bằng truy vấn trực tiếp khi lỗi | Có thể phá audit, trạng thái và tính nhất quán | Cơ chế correction/reversal được phê duyệt, log và retest. |
| Dùng một số TCO như điều chắc chắn | Kỳ vọng sai, thiếu kiểm soát rủi ro | Nêu giả định, mức tin cậy, kịch bản, contingency và gate. |

## 17. Checklist ra quyết định một tùy chỉnh ERP

- [ ] Gap có ID, mô tả yêu cầu, người chịu trách nhiệm, kịch bản ngoại lệ và bằng chứng hiện trạng.
- [ ] Đã thử hoặc phân tích phương án dùng quy trình ERP chuẩn, cấu hình, extension và tích hợp; lý do loại phương án được ghi lại.
- [ ] Có kiến trúc/dep map nêu rõ điểm thay đổi, dữ liệu, API, hệ thống, báo cáo, quyền và SoD liên quan.
- [ ] Hình thức tùy chỉnh được nhà cung cấp hỗ trợ trong phiên bản, gói và deployment mục tiêu, hoặc được đánh dấu rõ rủi ro không hỗ trợ.
- [ ] Danh mục custom/config/extension có source/version, quyền sở hữu, tài liệu và lộ trình retire/upgrade.
- [ ] Ước lượng ban đầu gồm build, test, dữ liệu, security, deployment, tài liệu, đào tạo và chuyển giao.
- [ ] TCO vòng đời có support từng năm, chi phí riêng mỗi upgrade, license/infra, exit cost khi phù hợp và tránh trùng khoản.
- [ ] Có giả định số lần nâng cấp, tình huống thay đổi lịch và mức độ tin cậy ước tính.
- [ ] Các rủi ro pháp lý, bảo mật, SoD, tính toàn vẹn giao dịch và yêu cầu go-live bắt buộc được xét dưới dạng gate riêng.
- [ ] Có kế hoạch PoC đối với điểm hỗ trợ/độ tương thích chưa rõ; không chuyển claim thành Pass khi thiếu bằng chứng.
- [ ] Regression test có đường đúng/âm tính, tác động liên phân hệ, API, migration, số dư và quyền.
- [ ] Có phương án backup/rollback hoặc forward-fix phù hợp; xác nhận khả năng khôi phục sau nâng cấp.
- [ ] Support L1–L3, escalation, monitoring, runbook, SLA và hypercare có chủ sở hữu, ngân sách.
- [ ] Điều khoản hợp đồng về versioning, trách nhiệm nâng cấp, license, source, bảo trì và chuyển giao đã được làm rõ.
- [ ] Hội đồng có thẩm quyền phê duyệt phương án, rủi ro còn lại và điều kiện trước khi chốt thiết kế, SIT/UAT, cutover và go-live.

**Kết luận:** Giá trị của một tùy chỉnh ERP được đo không chỉ bằng việc nó giải quyết một gap hôm nay, mà bằng khả năng **vận hành đúng, kiểm soát được, nâng cấp an toàn và rời bỏ/thay thế được** trong nhiều năm. Phân tích fit-gap chất lượng cần đưa chi phí vòng đời, blast radius, tương thích phiên bản, chứng cứ kiểm thử, trách nhiệm hỗ trợ và rủi ro dữ liệu vào cùng hồ sơ quyết định. Khi thông tin còn thiếu, trạng thái **Pending evidence** và một kế hoạch PoC rõ ràng tốt hơn một cam kết tùy chỉnh không kiểm chứng.
