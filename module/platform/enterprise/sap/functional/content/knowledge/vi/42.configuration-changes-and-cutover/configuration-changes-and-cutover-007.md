# Chuẩn bị phương án xử lý lỗi và tiêu chí quyết định tiếp tục hoặc dừng chuyển đổi

## 1. Bối cảnh: cutover là một quyết định nghiệp vụ có kiểm soát

Trong dự án triển khai SAP, **cutover** là tập hợp công việc đưa tổ chức từ môi trường/quy trình cũ sang trạng thái sẵn sàng vận hành trên hệ thống đích: đóng băng thay đổi, chuyển cấu hình, chuẩn bị dữ liệu chủ, tải số dư và chứng từ mở, xác minh tích hợp, phân quyền, kiểm tra nghiệp vụ và bàn giao cho bộ phận vận hành. **Go-live** là mốc cho phép sử dụng hệ thống mới theo phạm vi đã được phê duyệt; nó không đơn thuần là thời điểm nhóm kỹ thuật hoàn thành một script.

Một đợt cutover có thể gặp các tình huống:

- Đã tải đủ **1.000 chiếc nguyên vật liệu** nhưng thiếu **5 chiếc thành phẩm** ở một plant.
- Tổng số dư **G/L inventory** khớp số nguồn, nhưng **giá trị tồn kho định giá MM** chưa khớp FI.
- Một hóa đơn phải thu mở chưa được chuyển, dù số khách hàng đã tải đủ.
- Tất cả purchase orders đã được tạo nhưng nhà cung cấp quan trọng bị **purchasing block** hoặc thiếu dữ liệu ở purchasing organization.
- Hệ thống kho **EWM/3PL** báo đã gửi sự kiện nhưng SAP MM-IM chưa có material document; gửi lại thiếu kiểm soát có thể làm tăng tồn kho hai lần.
- Một transport cấu hình đã import thành công nhưng không có G/L account determination phù hợp, làm GR lỗi trong smoke test.

Trong phạm vi **SAP_FUNCTIONAL**, người học phải biết **cấu hình và kiểm chứng nghiệp vụ trên SAP** về tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics; đối chiếu **dữ liệu chủ, chứng từ và bút toán** giữa các phân hệ để chỉ rõ sai lệch. Bài này thuộc chương **Thay đổi và chuyển đổi**, tập trung vào hai đầu ra: **phương án ứng phó lỗi cutover** và **bộ tiêu chí Go/No-Go có thể kiểm toán**.

Sau bài học, người học có thể:

1. Thiết kế **runbook cutover** có thứ tự, mốc kiểm soát, người chịu trách nhiệm, bằng chứng và điểm chặn.
2. Phân loại lỗi theo **mức độ tác động, nguyên nhân, khả năng phục hồi và thời gian còn lại**, không chỉ theo số lượng defect.
3. Chọn đúng phương án **fix-and-retest, rerun dữ liệu có kiểm soát, roll-forward, rollback hoặc trì hoãn**, kể cả với chứng từ đã post.
4. Đưa ra quyết định **GO, GO WITH APPROVED EXCEPTIONS, NO-GO** theo ngưỡng đã được chủ sở hữu nghiệp vụ phê duyệt trước.
5. Lập bảng đối chiếu **stock MM–FI, AR/AP open items, GR/IR, PP/SD documents và trạng thái tích hợp**, tránh xóa chênh lệch chỉ để báo cáo đẹp.
6. Lưu dấu vết quyết định và bàn giao lỗi còn mở cho **hypercare** sau go-live.

> **Nguyên tắc trọng yếu:** Một chuyển đổi thành công không phải là “chạy hết checklist” mà là chứng minh **dữ liệu, giao dịch, hạch toán, phân quyền và kết nối** đủ đáng tin cậy để tiếp tục kinh doanh. Nếu không chứng minh được tính đúng đắn của một điều kiện bắt buộc, cần **NO-GO** hoặc tạm dừng đúng phạm vi theo thẩm quyền, dù hệ thống kỹ thuật vẫn truy cập được.

## 2. Các khái niệm phải phân biệt

| Thuật ngữ | Ý nghĩa | Không được đồng nhất với |
|---|---|---|
| **Cutover plan** | Kế hoạch chuyển đổi đã xác định nhiệm vụ, lịch, phụ thuộc, owner, checkpoint, điều kiện thành công và fallback | Một danh sách các lệnh hệ thống chạy lần lượt |
| **Cutover window** | Khoảng thời gian được phép triển khai chuyển đổi và ngừng/hạn chế vận hành một số quy trình | Thời gian vô hạn để thử đi thử lại |
| **Data freeze** | Mốc/điều kiện dừng cập nhật dữ liệu nguồn hoặc kiểm soát phát sinh delta | Mặc định mọi giao dịch phát sinh sau freeze đều đã biến mất |
| **Checkpoint / reconciliation gate** | Điểm có kết quả kiểm chứng và người ký xác nhận trước bước phụ thuộc tiếp theo | Dấu tích "Done" chưa có bằng chứng |
| **Go/No-Go gate** | Điểm quyết định có chuyển sang hoạt động kinh doanh thật hay không | Quyết định riêng của người import transport |
| **Rollback / backout** | Quay lại trạng thái hoặc nền tảng đã được xác định trong kế hoạch phục hồi, khi khả thi | Đảo bừa toàn bộ material/FI documents đã post |
| **Roll-forward / remediation** | Tiếp tục trên trạng thái hiện có sau khi sửa dữ liệu/quy trình và kiểm chứng lại | Bỏ qua lỗi và sửa sau mà không có owner |
| **Contingency / workaround** | Cách vận hành thay thế có thời hạn, được phê duyệt và có đối soát bù | Quy trình thủ công vĩnh viễn ngoài kiểm soát |
| **Hypercare** | Hỗ trợ tăng cường sau go-live, theo dõi dữ liệu, incidents, KPI và trách nhiệm khắc phục | Lý do hợp thức hóa P0/P1 để đưa vào vận hành |

**Tính khả thi của rollback phụ thuộc mốc đã đi qua.** Trước khi có giao dịch kinh doanh thật, môi trường đích có thể có khả năng khôi phục từ bản sao lưu/snapshot theo kế hoạch. Sau khi khách hàng nhận hóa đơn, ngân hàng xử lý thanh toán, kho xuất hàng hoặc nhà cung cấp nhận chứng từ, việc quay hệ thống về ảnh chụp cũ **không tự hoàn tác hậu quả bên ngoài**. Khi đó cần phương án xử lý chứng từ, đối chiếu và truyền thông được duyệt, không gọi đơn giản là “restore database”.

## 3. Phạm vi và phụ thuộc: đâu là bước không thể chạy trước?

Một cutover plan tốt phải mô tả **đối tượng nghiệp vụ nào tạo tiền điều kiện cho bước nào**.

~~~mermaid
flowchart TD
    A["Phê duyệt scope, baseline, backup và freeze"] --> B["Import cấu hình / transport được phê duyệt"]
    B --> C["Xác nhận tổ chức, phân quyền, G/L & account determination"]
    C --> D["Nạp master data, giá và cấu trúc cần thiết"]
    D --> E["Nạp opening stocks, AR/AP, số dư và chứng từ mở"]
    E --> F["Đối chiếu số lượng, giá trị, currency, kỳ và trạng thái"]
    F --> G{"Financial / operational gates đạt?"}
    G -->|Không| H["Incident triage, fix / restore / no-go decision"]
    H --> F
    G -->|Có| I["Kích hoạt kết nối, xử lý delta/queues và smoke tests"]
    I --> J{"End-to-end / security / reporting gates đạt?"}
    J -->|Không| H
    J -->|Có| K["Go/No-Go board phê duyệt GO"]
    K --> L["Mở vận hành theo phạm vi đã duyệt"]
    L --> M["Hypercare và reconciliation sau go-live"]
~~~

Sơ đồ là **mô hình tham khảo**, không khẳng định mọi dự án phải tải G/L balances sau stock ở cùng một thứ tự. Thiết kế migration có thể yêu cầu thứ tự khác cho **opening stock và inventory G/L** để tránh ghi đôi. Thứ tự thực tế phải được thử qua **mock cutover**, làm rõ postings được sinh tự động và các reconciliation controls.

### 3.1. Các workstream và điểm bàn giao

| Workstream | Đầu vào | Đầu ra bắt buộc trước khi bàn giao |
|---|---|---|
| **Basis/Platform** | Môi trường đích, transport sequence, backup, giao thức kết nối | Hệ thống khả dụng, transport import logs, backup/restore point hợp lệ |
| **Security/IAM** | Vai trò, user, company code/plant/warehouse scope, SoD requirements | Key users chạy được nghiệp vụ được phép, admin quyền rộng được kiểm soát |
| **Master Data** | Business Partner, material, BOM/routing, pricing, valuation, source list | Counts, key mapping, tổ chức, validity và block flags đã kiểm chứng |
| **MM/EWM/Logistics** | Opening stock, stock types, batches/HUs, PO/STO/deliveries mở | Quantity/value đối chiếu, warehouse availability và interface readiness |
| **FI/CO** | G/L openings, AR/AP, fixed assets, cost/production objects, tax/currency, GR/IR | Trial balance, subledger, inventory/GL và posting reconciliation; kỳ mở đúng |
| **SD/PP/QM** | Sales orders, pricing, inventory readiness, production orders, QM stock | Document flow có thể thực hiện từ đầu đến cuối; constraints được xử lý |
| **Integration** | Interfaces, source/target mappings, queues, external partner handshake | Kết nối và thông điệp thử được theo dõi tới chứng từ đích, không duplicate |
| **Business/Operations** | Test scripts, quyết định fallback, key-user availability, SOPs | Business validation, owner sign-off, kế hoạch ca trực và hypercare |

Trong cutover có thể có việc **thực hiện tại nhiều nước hoặc nhiều plant theo từng wave**. Nếu vậy, phải ghi rõ **phạm vi Go/No-Go theo wave, legal entity, logistics network và giao dịch liên công ty**, không giả định một plant có thể GO độc lập nếu phụ thuộc một plant đang NO-GO.

## 4. Chuẩn bị runbook lỗi trước ngày chuyển đổi

Mỗi nhiệm vụ trong cutover runbook cần mô tả:

| Trường | Ví dụ |
|---|---|
| Task ID / dependency | CUT-MM-040, chỉ chạy sau CUT-MD-020 |
| Scope / target | Company code VN01, plant 1000, storage location RM01 |
| Owner và backup owner | MM Data Lead / Warehouse Lead |
| Start/stop condition | Source freeze và plant open; stock migration file được duyệt |
| Expected output | Stock theo material/batch/type và valuation đúng baseline |
| Procedure / tool | Migration object, upload/app hoặc quy trình hệ thống được hỗ trợ |
| Validation | Number of records; quantity, value; FI accounting documents phát sinh và mapping |
| Evidence | Job/run ID, control totals, document references, application log |
| Timeout / escalation | Thời điểm cuối xử lý trước gate; gọi Cutover Manager + FI Lead |
| Failure mode / contingency | Missing valuation class, duplicate file, posting period closed |
| Rollback/roll-forward | Phương án áp dụng với bước này, điều kiện và người phê duyệt |
| Status | Not started, Running, Completed, Blocked, Reconciled, Signed-off |

**Completed** nghĩa là bước kỹ thuật đã chạy; **Reconciled** nghĩa là kết quả đã khớp với expected, hoặc chênh đã có giải thích theo chính sách; **Signed-off** là có người có thẩm quyền chấp nhận. Không đưa tất cả trạng thái này vào một cột “Done/Not Done”.

### 4.1. Mẫu kế hoạch ứng phó một lỗi

~~~text
ERROR SCENARIO: Opening inventory value khác FI BSX
DETECTION:
  Số dư MM stock valuation theo plant/valuation area/currency
  khác tổng BSX inventory G/L cùng company code/ledger/kỳ
STOP CONDITION:
  Chặn bước phê duyệt financial baseline; chưa mở live goods movements
TRIAGE:
  FI + MM + Migration kiểm tra source counts, material docs,
  valuation class/price, ledger/currency, duplicate GL loading
REMEDIATION:
  Sửa dữ liệu nguồn/config hoặc bút toán sai bằng quy trình được duyệt;
  nếu cần rerun phải có reset/reversal hợp lệ
RETEST:
  MM–FI stock value khớp theo cùng scope, chứng từ nguồn/đích đủ
DECISION:
  Chỉ chuyển sang gate tiếp theo sau khi Finance Controller sign-off,
  hoặc No-Go nếu chưa thể chứng minh reconciliation
EVIDENCE:
  Before/after, run IDs, document IDs, journal references, approval
~~~

Các phương án sửa phải được **thiết kế trước và diễn tập ở mock cutover**. Không nên đợi tới giờ mở hệ thống mới phát hiện không có quyền chạy reset, không biết queue nào đang chứa giao dịch hoặc thiếu người có thẩm quyền phê duyệt bút toán.

## 5. Phân loại mức độ lỗi và tác động

Mức độ nghiêm trọng phải dựa trên **rủi ro nghiệp vụ**, không chỉ vào việc màn hình có hiện thông báo đỏ hay không.

| Mức | Định nghĩa tham khảo | Ví dụ | Hành động trước GO |
|---|---|---|---|
| **P0 / Critical** | Nguy cơ ảnh hưởng tính toàn vẹn dữ liệu, an toàn, pháp lý/bảo mật hoặc hoạt động cốt lõi trên phạm vi đáng kể; không có biện pháp an toàn được phê duyệt | Mở giao dịch vào dữ liệu sai, leak quyền truy cập diện rộng, stock/GL không đáng tin để vận hành | **Hard blocker**; dừng gate, kích hoạt phương án NO-GO/contingency theo thẩm quyền |
| **P1 / High** | Quy trình cốt lõi hoặc đối chiếu tài chính bắt buộc thất bại, chưa có workaround chấp nhận được | AR open items thiếu chứng từ; không post GR do account mapping; EWM chưa đồng bộ hàng tồn quan trọng | **Hard blocker** theo policy mẫu; chỉ thay trạng thái sau fix và retest |
| **P2 / Medium** | Lỗi có phạm vi hạn chế và **workaround đã được phê duyệt, có kiểm soát**, không ảnh hưởng điều kiện bắt buộc | Báo cáo quản trị phụ chậm nhưng dữ liệu kế toán chính xác, có xuất báo cáo thay thế hợp lệ | Có thể là **conditional GO** nếu đạt tiêu chí và có owner/deadline |
| **P3 / Low** | Ảnh hưởng nhỏ, không làm sai giao dịch, chứng từ, kiểm soát hay báo cáo bắt buộc | Nhãn màn hình không nhất quán, hướng dẫn sử dụng thiếu ảnh | Có thể đưa sang hypercare, với ticket và kế hoạch |

Đây là **ma trận tham khảo cho bài học**; mức P0–P3 và quyền phê duyệt phải được chốt trong project governance. Một lỗi “báo cáo” có thể thành **P0/P1** nếu đó là báo cáo pháp định hoặc control bắt buộc; một lỗi ít người dùng cũng có thể làm **NO-GO** nếu liên quan truy cập trái phép hoặc nguy cơ sai sổ.

### 5.1. Phân biệt mức độ và nguyên nhân

| Chiều | Ghi như thế nào | Ví dụ |
|---|---|---|
| **Severity/priority** | P0–P3 dựa trên tác động và độ khẩn | P1 – không hạch toán GR tại plant 1000 |
| **Detection layer** | Tầng phát hiện (MM, FI, interface, report) | FI document posting |
| **Root cause** | Master, config, authorization, integration, sequence, program hoặc unknown | Valuation class có nhưng thiếu BSX account determination |
| **Business impact** | Quy trình nào bị chặn và hậu quả nếu bỏ qua | Không thể nhận hàng nên PP thiếu nguyên vật liệu |
| **Recoverability** | Có thể sửa/rerun không, có tạo giao dịch ngoài hay chưa | Có thể sửa config trước khi tạo bất kỳ material document |

Không nâng một lỗi lên “Resolved” chỉ vì **thông báo trên giao diện biến mất**. Cần xác minh chứng từ đã tạo một lần, số lượng/giá trị đúng và các nghiệp vụ downstream được cập nhật.

## 6. Các tiêu chí quyết định Go/No-Go

**Tiêu chí nên được phê duyệt trước cutover**, gắn từng nhóm với owner, bằng chứng, ngưỡng và cách xử lý ngoại lệ. Không sửa ngưỡng sau khi thấy kết quả chỉ để đạt màu xanh.

### 6.1. Mẫu gate matrix

| Gate | Điều kiện đạt mẫu | Bằng chứng và người ký | Xử lý nếu không đạt |
|---|---|---|---|
| **G1 – Hệ thống và phục hồi** | Hệ thống khả dụng; backup/restore hoặc contingency đã diễn tập; monitoring và quyền vận hành đúng | Basis run log, restore test, Cutover Manager | NO-GO nếu chưa có phương án khôi phục đáng tin |
| **G2 – Cấu hình và bảo mật** | Transport/activation đã xác minh; cấm quyền không phù hợp; key roles chạy được phạm vi bắt buộc | Transport log, security tests, Functional Leads/IAM | Fix và retest; P0/P1 còn mở thì NO-GO |
| **G3 – Master data** | 100% dữ liệu chủ **thuộc tập critical được định nghĩa** có org, validity, status đúng; noncritical theo tolerance đã duyệt | Load/reconciliation report, business data owners | Chặn luồng phụ thuộc; không dùng thiếu master để tạo workaround tùy tiện |
| **G4 – Số dư và tồn kho** | **Inventory MM value = G/L inventory theo scope**, subledger AR/AP đối chiếu với FI control accounts, không có sai lệch chưa giải thích | MM/FI balance bridge, GL Controller, AP/AR Leads | **Hard stop** nếu lệch không giải thích; điều tra, sửa, kiểm lại |
| **G5 – Chứng từ mở và delta** | Critical PO/SO/production orders, inbound/outbound, GR/IR, AR/AP được chuyển chính xác theo trạng thái và cutoff | Source–target document mapping, operations/Finance | Nếu thiếu chứng từ có tác động cốt lõi: NO-GO hoặc tách scope theo phê duyệt |
| **G6 – Tích hợp** | Interfaces cốt lõi chạy thông điệp hai chiều khi cần, không stuck critical queue, có kiểm soát retry/duplicate | Source/target IDs, logs, Integration Lead | Không mở luồng liên quan khi chưa xác minh |
| **G7 – Smoke E2E** | Các luồng P2P, PP, SD, FI/CO bắt buộc hoạt động và bút toán đúng | Test evidence, Business Process Owners | Không chấp nhận chỉ vì PO/SO được tạo mà không post được downstream |
| **G8 – Vận hành/hypercare** | Helpdesk, roster, monitoring, approval path, communication và workaround hợp lệ sẵn sàng | Support Lead, Business Operations | Bổ sung trước khi bàn giao |

Các ngưỡng như **100% dữ liệu critical**, **khớp hoàn toàn về số dư**, hoặc **0 P0/P1 mở** ở bảng là **đề xuất quản trị mẫu**, không phải quy định SAP áp dụng cho mọi dự án. Các sai biệt do làm tròn hoặc quy định nghiệp vụ có thể được chấp thuận nếu **ngưỡng, phạm vi, nguyên nhân và bút toán đã được định nghĩa trước**, không phải vì “lệch nhỏ chắc không sao”.

### 6.2. Mô hình quyết định

~~~text
GO:
  Tất cả hard gates PASS
  0 P0, 0 P1 còn mở trong scope GO theo tiêu chí đã phê duyệt
  Không có rủi ro tài chính/bảo mật/pháp lý chưa kiểm soát
  Decision board ký xác nhận, kế hoạch vận hành và hypercare sẵn sàng

GO WITH APPROVED EXCEPTIONS:
  Mọi hard gate vẫn PASS
  Chỉ còn các lỗi được policy cho phép chấp nhận
  Mỗi lỗi có workaround đã thử, owner, thời hạn, monitoring,
  tiêu chí đóng, người duyệt và điều kiện dừng nếu workaround thất bại

NO-GO / HOLD:
  Bất kỳ hard gate FAIL hoặc chưa đủ evidence
  P0/P1 ảnh hưởng phạm vi bắt buộc còn mở theo policy mẫu
  Không có khả năng phục hồi hoặc không có decision authority hợp lệ
  Hoặc không đủ thời gian để fix + retest trước deadline đã định
~~~

**Conditional GO không phải cách bỏ qua một hard gate.** Nếu cửa sổ triển khai bị thu hẹp, có thể xem xét **phân kỳ go-live theo scope** khi các luồng và đối tượng dữ liệu được tách độc lập, có phê duyệt và kiểm chứng tác động liên phân hệ. Không được tách scope nếu tồn kho, intercompany, warehouse hoặc reporting còn phụ thuộc chặt chẽ.

## 7. Ứng phó lỗi: fix, rerun, roll-forward, rollback và contingency

### 7.1. Chọn phương án theo trạng thái thực tế

| Trạng thái | Phương án thường phù hợp | Kiểm soát bắt buộc |
|---|---|---|
| **Config sai, chưa phát sinh chứng từ** | Fix transport/customizing có kiểm soát, chạy lại tests phụ thuộc | Transport/approval, regression, record of change |
| **Master thiếu, chưa giao dịch** | Bổ sung/mở rộng đúng organization, validity, role/status | Data owner sign-off, duplicate check, kiểm chứng test |
| **File migration lỗi trước khi post** | Sửa mapping/file tại nguồn, rerun theo cơ chế load idempotent | Kiểm tra record count/checksum/key, log và phạm vi load |
| **Đã post một phần dữ liệu migration** | Phân loại committed vs uncommitted; reversal/reset theo quy trình được hỗ trợ hoặc controlled delta/roll-forward | Document IDs, accounting impacts, balance bridge, quyền và kỳ |
| **Message tích hợp pending/failed** | Xác định đã commit ở đích chưa, fix root cause rồi retry an toàn | Correlation ID, idempotency, source–target reconciliation |
| **Đã phát sinh giao dịch ngoài SAP** | Phương án forward recovery/compensating business documents hoặc contingency theo chính sách | Thông báo đối tác, đối chiếu thanh toán/hóa đơn/giao hàng, audit trail |
| **Không đủ thời gian hoặc chưa biết root cause** | Dừng gate, đề xuất NO-GO/rollback khả thi theo checkpoint | Decision board, impact analysis, cutover timeline, owner |

Một **reload** vào hệ thống đã có posting có thể tạo **duplicate AR/AP, stock, G/L** nếu đối tượng load không tự chặn trùng. Không chạy lại chỉ vì công cụ thông báo “failed” khi chưa xác định có record đã được commit. SAP không có nút **“undo all cutover”** an toàn cho mọi luồng.

### 7.2. Rollback khác restore và khác reversal

- **Restore/snapshot kỹ thuật:** trả môi trường về trạng thái được sao lưu trong điều kiện phục hồi phù hợp. Phải xét **RPO/RTO, dữ liệu đến sau snapshot, giao tiếp với hệ thống khác** và khả năng cho phép của deployment.
- **Reversal nghiệp vụ:** tạo chứng từ hủy/đảo có tham chiếu theo logic MM/FI/SD được phép; phụ thuộc trạng thái chứng từ, stock, posting period, thuế và giao dịch đã phát sinh tiếp.
- **Roll-forward:** giữ trạng thái đúng đã post, bổ sung phần thiếu và đối chiếu theo bằng chứng; ví dụ nạp delta một AR invoice chưa được chuyển, **không nạp lại toàn bộ AR**.
- **Fallback vận hành:** tạm sử dụng hệ thống cũ hoặc kênh được phê duyệt cho một số nghiệp vụ với **dual-entry prevention, numbering, data capture và quy trình chuyển bù**.

Nếu đã giao hàng, phát hành e-invoice, chuyển tiền ngân hàng hoặc gửi dữ liệu cho đối tác, khả năng rollback về hệ thống cũ phải xét **tính nhất quán pháp lý và bên ngoài**. Không tự tạo hóa đơn âm, đảo PGI hoặc xóa dữ liệu do hệ thống ngoài đã nhận để ép “quay về đầu”.

### 7.3. Mẫu playbook cho lỗi tích hợp nghiêm trọng

**Tình huống:** warehouse system đã xác nhận 60 EA xuất kho, SAP IM chưa có goods issue:

1. **Chặn phát sinh lặp:** tạm giữ retry tự động có kiểm soát nếu cần; bảo đảm không gửi thêm thông điệp cùng business key.
2. **Xác định đã post chưa:** tra source event, message/correlation ID, inbound queue, application log, delivery/material document và tồn kho target tại đúng thời điểm.
3. **Khoanh nguyên nhân:** lỗi network, mapping, master data, stock type, document status hay authorization.
4. **Chọn xử lý:** retry idempotent nếu target **chưa** post; nếu đã post nhưng acknowledgment lỗi, sửa status/matching theo quy trình thay vì post lại.
5. **Retest:** tồn và document flow đúng, số lượng 60 EA chỉ trừ **một lần**, bút toán FI/CO nếu có đúng; queue không còn message critical.
6. **Quyết định gate:** nếu không thể chứng minh on-hand giữa kho và SAP đáng tin cậy, **không GO** với luồng warehouse liên quan.

Mỗi bước phải có log và owner. Việc người dùng nói “số lượng trên màn hình đã đúng” không chứng minh warehouse tasks, SAP material documents và FI postings đã hoàn thành cùng một nghiệp vụ.

## 8. Dữ liệu tài chính và tồn kho: không chỉ kiểm tra số dòng

Đối chiếu migration phải có **số lượng record, tổng số tiền, trạng thái và phân loại tài khoản**, ở đúng company code, plant/valuation area, currency, ledger, cutoff và posting period.

| Đối tượng | Khóa và cách đối chiếu | Điểm dễ sai |
|---|---|---|
| **Opening G/L** | Company code, G/L, ledger, currency; debit/credit, opening trial balance | Ghi đôi tài khoản inventory hoặc subledger control khi load số dư và chứng từ mở |
| **MM stock** | Material, plant, valuation area, storage location, batch/stock type và quantity/value | Khớp tổng quantity nhưng lệch valuation class, standard price hoặc stock type |
| **AR open items** | Company code, customer, document reference, posting/due dates, currency, amount và clearing status | Tổng khách hàng khớp nhưng mất một hóa đơn đang mở |
| **AP open items** | Supplier, invoice/reference, tax/WHT khi liên quan, amount, currency, due date | Chứng từ bị duplicate hoặc được load là cleared thay vì open |
| **GR/IR** | PO/item, GR/IR quantities/values, invoice status và GL control | Chỉ so số dư thuần WRX, bỏ qua hai khoản Nợ/Có đối ứng khác PO |
| **Open PO/SO/STO** | Document/item, plant, quantity open, status, incoterms/pricing, partner | Chuyển toàn bộ lượng order thay vì lượng còn mở |
| **Production/CO** | Production order status, WIP/variance nếu áp dụng, cost objects, goods movements | Số dư CO không khớp với FI hoặc order chưa GR đủ |
| **Fixed assets/tax/other** | Sổ tài sản, tax registration/reporting và nguồn pháp định khi thuộc scope | Giá trị mở lệch giữa subledger và G/L hoặc kỳ thuế |

**Không nên tạo direct G/L journal để ép MM inventory khớp FI** nếu nguyên nhân là opening stock thiếu hoặc migration account logic sai. Tương tự, không tạo stock adjustment để “sửa” một khoản AR bị thiếu. Từng sai lệch phải được xử lý tại **đúng nguồn có trách nhiệm**.

### 8.1. Phân biệt kiểm tra tổng và kiểm tra theo chứng từ

Một bảng cân đối có thể khớp tổng G/L dù **hai hóa đơn cùng tiền bị đảo chỗ**, một khoản đã cleared nhưng được tải là open hoặc document dates bị chuyển sai kỳ. Vì vậy:

1. **Control totals:** tổng số lượng/giá trị, Nợ/Có, currency và record counts.
2. **Record-level reconciliation:** chứng từ từng dòng được map source → target, đúng business key và status.
3. **Cross-module reconciliation:** stock value MM ↔ inventory GL, AR/AP open items ↔ control accounts, GR/IR ↔ PO/GR/invoice, PP/CO ↔ FI và stock.
4. **Exception classification:** delta after freeze, rounding đã duyệt, missing/duplicate, valuation difference, mapping error.
5. **Independent sign-off:** Finance/Business owner xác nhận; không để người load tự duyệt mọi kết quả.

Đối với **stock ở quality inspection**, hệ thống có thể giữ một phần chưa khả dụng; số lượng tổng tồn đúng nhưng smoke test bán hàng vẫn thất bại. Phải xác minh **stock type, QM lot và khả năng xuất** phù hợp.

## 9. Kịch bản định lượng: quyết định NO-GO và GO sau xử lý

### 9.1. Bộ dữ liệu giả định

Xét **wave đầu** chuyển công ty **VN01**, plant **1000**, đồng tiền **VND**, cùng một valuation area và ledger; không có split valuation, special stock, thuế/phí, FX hoặc các giao dịch khác ngoài dữ kiện. Tập đoàn đã phê duyệt **hard gates**: (i) stock quantity và value cho mọi item critical phải khớp; (ii) tổng stock value MM bằng số dư các G/L inventory FI; (iii) AR/AP open items phải được đối chiếu cả số chứng từ lẫn số tiền; (iv) supplier critical đủ purchasing data để P2P chạy; (v) không có P0/P1 mở.

Nguồn tại **cutoff được phê duyệt** có:

| Đối tượng nguồn | Số lượng / số item | Giá trị |
|---|---:|---:|
| RM-100: nguyên vật liệu, 1.000 EA × 80.000 VND/EA | **1.000 EA** | **80.000.000 VND** |
| FG-200: thành phẩm, 200 EA × 250.000 VND/EA | **200 EA** | **50.000.000 VND** |
| **Tổng opening inventory định giá** | **1.200 EA trên hai material** | **130.000.000 VND** |
| AR open items | **24 chứng từ** | **145.000.000 VND** |
| AP open items | **18 chứng từ** | **72.000.000 VND** |
| Supplier critical SUP-01 | 1 đối tượng, cần purchasing data ở **P100** | Không áp dụng |

**Lưu ý:** 1.200 EA ở hai material chỉ là số lượng tổng **trong ví dụ**, không phải chỉ tiêu định giá có thể cộng vô điều kiện cho vật tư khác base UoM. Đối chiếu thực tế phải chi tiết theo material, UoM và valuation class trước khi cộng value.

Nhóm migration đã tải các dữ kiện vào hệ thống đích và kết quả trước quyết định GO như sau:

| Đối tượng | Nguồn tại cutoff | Đích sau load | Chênh / trạng thái |
|---|---:|---:|---|
| RM-100 | 1.000 EA / 80.000.000 VND | 1.000 EA / 80.000.000 VND | Khớp |
| FG-200 | 200 EA / 50.000.000 VND | **195 EA / 48.750.000 VND** | **Thiếu 5 EA / 1.250.000 VND** |
| Tổng **MM stock valuation** | **130.000.000 VND** | **128.750.000 VND** | **−1.250.000 VND** |
| G/L inventory FI được tải/ghi nhận | **130.000.000 VND** | **130.000.000 VND** | Khớp nguồn FI nhưng **lệch MM đích** |
| AR open items | 24 / 145.000.000 | **23 / 142.000.000** | **Thiếu 1 item / 3.000.000 VND** |
| AP open items | 18 / 72.000.000 | 18 / 72.000.000 | Khớp |
| SUP-01 có purchasing data tại P100 | Có | **Chưa có** | P2P critical không sẵn sàng |

Giả sử G/L opening inventory được nạp theo thiết kế riêng của môi trường này và hiện số dư FI **130 triệu**. Đây là dữ kiện kiểm toán chứ **không khuyến nghị** vừa nạp G/L stock trực tiếp vừa chạy một migration stock tạo bút toán inventory bổ sung. Trong triển khai thật cần có **accounting migration design** để loại bỏ mọi nguy cơ **double-posting**; nếu dữ kiện nhập và số dư GL có cơ chế khác, phải cập nhật bảng cầu tương ứng.

### 9.2. Tính các chênh lệch

~~~text
MM stock value đích = 80.000.000 + 48.750.000
                    = 128.750.000 VND

Chênh MM đích - nguồn = 128.750.000 - 130.000.000
                      = -1.250.000 VND

Chênh FI inventory - MM stock đích
                      = 130.000.000 - 128.750.000
                      = +1.250.000 VND

AR nguồn - đích        = 145.000.000 - 142.000.000
                      = 3.000.000 VND (1 open item bị thiếu)

AP nguồn - đích        = 72.000.000 - 72.000.000 = 0 VND
~~~

Chênh **1.250.000 VND** ở MM–FI là chênh tồn định giá cần xác minh. Chênh **3.000.000 VND** ở AR là một vấn đề **khác**; không được cộng hai khoản thành **4.250.000 VND** rồi tạo một journal FI để làm tất cả các báo cáo bằng nhau.

### 9.3. Root-cause hypotheses và xử lý

| Lỗi | Giả thuyết cần kiểm chứng | Phương án an toàn sau khi xác nhận |
|---|---|---|
| FG-200 thiếu 5 EA | Delta goods movement xảy ra quanh source freeze chưa vào extraction; hoặc dòng stock load bị rejected | Truy source document và migration log, xác định 5 EA hợp lệ; load bổ sung theo object và posting process được hỗ trợ, **không tải lại toàn bộ 200 EA** |
| FI inventory cao hơn MM 1.250.000 | Do FG thiếu hoặc FI stock load chưa phản ánh cùng phạm vi, có thể có double-post/mapping | Đối chiếu từng material valuation và GL; sửa **nguyên nhân** thay vì journal bù mù |
| AR thiếu 1 item 3.000.000 | Invoice post sau snapshot, lỗi filter/status hoặc lỗi load dòng | Đối chiếu source AR document, clearing status, target key; nạp delta đúng một item nếu được duyệt |
| SUP-01 thiếu purchasing extension | BP role/data ở P100 chưa nằm trong scope migration hoặc bị reject | Bổ sung role/purchasing data qua quy trình BP được phép; kiểm tra purchasing block và test tạo PO |

Khi xử lý FG, cần xác minh **giá trị tồn được phản ánh trong FI như thế nào** sau khi load bổ sung. Nếu posting stock tự phát sinh bút toán FI, không giữ nguyên số dư FI ban đầu một cách máy móc; phải xét lại phương pháp opening GL load, reversal/reclassification phù hợp và đối chiếu sau cùng để tránh **FI inventory tăng hai lần**.

### 9.4. Quyết định tại Gate G4/G5 trước khi sửa

Theo hard gates đã định nghĩa:

- **G4 stock/FI:** FAIL, vì MM thiếu 5 EA và lệch GL 1.250.000 VND.
- **G5 AR open items:** FAIL, vì thiếu một chứng từ 3.000.000 VND.
- **G3 master data critical:** FAIL, vì SUP-01 chưa sẵn sàng cho P100.
- **P0/P1:** ít nhất một lỗi chặn nghiệp vụ/đối chiếu critical còn mở theo ma trận severity đã được phê duyệt.

**Quyết định đúng là NO-GO/HOLD cho wave VN01 tại thời điểm này**, dù AP khớp và FI inventory balance đơn lẻ khớp số nguồn. Không gọi đây là conditional GO vì **hard gates vẫn FAIL**.

### 9.5. Kết quả giả định sau remediate và retest

Giả sử đội có quyền đã xử lý chính xác 5 EA FG, AR item và SUP-01 theo chứng từ nguồn, phương pháp load được duyệt; kỳ và ledger giữ nguyên, không tạo duplicate:

| Gate / đối tượng sau xử lý | Giá trị hoặc trạng thái sau retest | Kết luận |
|---|---|---|
| FG-200 | **200 EA = 50.000.000 VND** | Khớp nguồn |
| RM-100 | **1.000 EA = 80.000.000 VND** | Khớp nguồn |
| MM stock valuation | **130.000.000 VND** | Khớp |
| FI inventory theo G/L liên quan | **130.000.000 VND** | Khớp MM và nguồn, không double-post |
| AR open items | **24 = 145.000.000 VND** | Khớp theo từng document |
| AP open items | **18 = 72.000.000 VND** | Khớp theo từng document |
| SUP-01 | Có purchasing data P100, không bị chặn | P2P critical có thể chạy |
| Critical end-to-end tests / interfaces | **PASS** theo evidence | Đủ điều kiện nếu các gate khác cũng PASS |
| Open P0/P1 | **0** theo kết quả kiểm soát được duyệt | Đạt điều kiện mẫu |

Khi **G1–G8 đều PASS**, cutover board có thể ký **GO**. Điều này **không có nghĩa** cứ chỉnh 5 EA + 3 triệu AR là tự GO; phải có **bằng chứng readback sau sửa, smoke test, trạng thái tích hợp, phân quyền, backup/contingency và người có thẩm quyền xác nhận**.

## 10. Smoke test trước GO và retest sau sửa

Smoke test cutover nên ngắn, tập trung vào những **business-critical paths** có tính kiểm chứng tài chính, stock và tích hợp. Mỗi test cần **test document ID, expected quantity/value, actual document status và người xác nhận**.

| Luồng bắt buộc | Test gợi ý | Bằng chứng PASS |
|---|---|---|
| **P2P** | Tạo PO từ supplier được phép, GR 101, supplier invoice, đối chiếu GR/IR | BP purchasing data, PO/GR/invoice IDs, MM quantity, FI BSX/WRX/AP |
| **MM stock** | Kiểm tra stock theo material/plant/batch/stock type và value | MM valuation vs FI inventory bridge, không âm/thiếu ở hàng critical |
| **PP** | Lệnh sản xuất hợp lệ, GI 261, confirmation/GR 101 theo thiết kế | Production order status, material documents, CO cost và GR credit |
| **QM** | GR sinh inspection lot theo chính sách và usage decision/stock posting khi bắt buộc | Lot, stock type, chuyển tồn được phép, không release trái quy trình |
| **SD** | Sales order/delivery, pick/PGI, billing cho luồng thiết yếu | Document flow và FI inventory/COGS/revenue/AR đúng |
| **FI/CO** | Posting, clearing, G/L drillback, AP/AR control, ledger/period | Accounting documents đúng Nợ/Có, company code/currency |
| **Integration/EWM** | Một thông điệp đại diện qua từng kết nối critical | Source event → message/queue → target business document, no duplicates |
| **Security** | User role được phép làm việc, role không được phép bị chặn | Authorization evidence, SoD checks và escalation path |

**Kiểm thử phải có kế hoạch tránh làm bẩn opening balance.** Có thể sử dụng môi trường rehearsal/QA với dữ liệu tương đương, hoặc thực hiện **post-load smoke được kiểm soát tại production** theo phương pháp đã phê duyệt, có ghi nhận và xử lý các chứng từ thử. Không tự tạo giao dịch thử vào production rồi xóa trực tiếp, vì chứng từ FI/MM đã post có lịch sử kiểm toán và có thể kích hoạt tích hợp bên ngoài.

### 10.1. Khi retest một lỗi cần kiểm gì ngoài màn hình lỗi?

Ví dụ fix account determination cho GR 101:

1. **Before:** log cho biết transaction key/valuation class và account assignment bị thiếu; chứng từ chưa post thành công.
2. **Change:** transport hoặc cấu hình đã phê duyệt; không cấp quyền rộng hay đổi valuation class của material chỉ để chạy qua.
3. **Retest:** GR hợp lệ theo đúng material/plant, quantity và posting date được ghi nhận **một lần**.
4. **Accounting:** FI document đi vào tài khoản tồn kho/GRIR phù hợp, giá trị đúng theo price control, không có duplicate postings.
5. **Regression:** kiểm thử một material/valuation class khác và nghiệp vụ liên quan có thể bị tác động.
6. **Evidence:** lưu transport ID, before/after logs, material/FI document IDs và sign-off.

## 11. Governance: ai có quyền quyết định GO hoặc NO-GO?

Một cutover có nhiều nhóm chuyên môn nhưng cần **một điểm quyết định chính thức**. Cơ cấu thường có:

| Vai trò | Trách nhiệm quyết định |
|---|---|
| **Cutover Manager** | Điều phối runbook, thời gian, phụ thuộc, mốc gate, escalations và chuẩn bị decision pack |
| **Business Sponsor / Go-Live Authority** | Chấp nhận hoặc từ chối rủi ro vận hành theo governance đã phê duyệt |
| **Finance Controller** | Ký đối chiếu opening balances, AR/AP, stock valuation, tax/GL và kiểm soát tài chính |
| **MM/SD/PP/QM/CO Process Owners** | Ký kết quả smoke tests và trạng thái phục hồi nghiệp vụ |
| **Technical/Basis Lead** | Xác nhận hệ thống, monitoring, backup/restore, performance và tính khả thi kỹ thuật |
| **Security Lead** | Xác nhận truy cập tối thiểu, user readiness và rủi ro quyền |
| **Integration Lead** | Xác nhận thông điệp, queues, external systems và xử lý duplicate/retry |
| **Migration/Data Leads** | Cung cấp control totals, record reconciliation, mapping và remediation evidence |
| **Hypercare Lead** | Tiếp nhận lỗi được chấp thuận, giám sát, lịch trực và escalation sau GO |

**RACI và thẩm quyền phải được dự án quy định trước**. Người nhập dữ liệu hoặc chạy transport **không tự tuyên bố GO** cho toàn bộ doanh nghiệp. Nếu chưa có Finance sign-off cho tồn kho/AR/AP, một cuộc họp đồng thuận miệng không thay thế được bằng chứng.

### 11.1. Mẫu decision record

~~~text
Cutover ID / Wave: WAVE-VN01
Decision gate: G8 - Final Go/No-Go
Cutoff snapshot: 2027-01-14 22:00 (+07:00) [giả định]
Scope: VN01 / Plant 1000 / interfaces critical P2P, O2C, PP
Gate results: G1 PASS, G2 PASS, G3 PASS, G4 PASS, ...
Open defects: P0 0, P1 0; P2 2 (approved with controls)
Exception approvals: ticket IDs, owner, ETA/condition, sign-off
Evidence links: balance bridges, smoke test IDs, queue logs,
                security checks, backup/contingency proof
Recommendation: GO / GO WITH APPROVED EXCEPTIONS / NO-GO
Decision authority & timestamp: [role, identity, timestamp]
Contingency trigger and owner: [explicit threshold/action]
Communication recipients: Business, Finance, IT, partners
~~~

Ngày và định danh trong mẫu là dữ kiện **minh họa**, không lấy làm mốc thực tế của bất kỳ hệ thống nào. Decision record phải chỉ tới **bằng chứng đã lưu** và có lịch sử thay đổi; không tự điền “PASS” trước khi gate được kiểm chứng.

## 12. Khi quyết định NO-GO: thực hiện gì tiếp theo?

**NO-GO không đơn giản là dừng họp.** Cần có kế hoạch bảo vệ dữ liệu và tiếp tục kinh doanh:

1. **Đóng gate và công bố phạm vi dừng:** công ty, plant, warehouse, interfaces, nhóm người dùng và loại giao dịch nào bị ảnh hưởng.
2. **Khoanh trạng thái hệ thống:** cấu hình đã transport, dữ liệu đã load, documents đã post, interface queues đang mở, các hệ thống bên ngoài đã nhận event nào.
3. **Ngăn giao dịch không kiểm soát:** chuyển trạng thái interface, quyền vận hành hoặc điều phối cutover theo kế hoạch được duyệt, không tự tắt kết nối khi đối tác đang xử lý.
4. **Chọn fallback có tính khả thi:** tiếp tục trên hệ thống cũ, kế hoạch thủ công hợp lệ hoặc tạm ngừng luồng cần thiết; bảo vệ document numbering và dữ liệu phát sinh.
5. **Bảo toàn chứng cứ và khả năng đối chiếu:** backup/log, file extract, job IDs, message IDs, source–target mapping và thời điểm cutoff mới.
6. **Lập replan:** phân công root cause, remediation, regression, dry run mới, cửa sổ triển khai và điều kiện vào lại gate.
7. **Truyền thông chính thức:** thông báo Finance, Warehouse, Purchasing, Sales, partners và helpdesk về kênh vận hành được phép, thời gian/mốc quyết định lại.

Nếu có **dual system hoặc giao dịch ngoài hệ thống**, phải giữ **một nguồn ghi nhận chính cho từng nghiệp vụ** trong thời kỳ fallback, xác định ai nhập và ai đối chiếu lại. Không để cùng một phiếu nhận hàng được post ở cả hai hệ thống mà thiếu cơ chế chống trùng.

### 12.1. Những điều không nên làm trong tình huống gấp

- Không thay ngưỡng chấp nhận từ **0 chênh chưa giải thích** thành **5%** sau khi phát hiện lỗi để đạt gate.
- Không **xóa trực tiếp database, cập nhật bảng SAP hoặc chỉnh balance G/L** bằng thủ thuật không có chứng từ.
- Không nạp lại file opening balances hoặc gửi lại interface **khi chưa kiểm tra postings đã commit**.
- Không mở rộng quyền admin/SAP_ALL để người dùng tiếp tục công việc mà không qua Security approval.
- Không trộn lẫn **posting date** giữa hai kỳ hoặc chuyển lỗi sang kỳ khác mà không theo policy Finance.
- Không gọi lỗi P1 là P2 chỉ vì thời điểm go-live sắp đến.
- Không tuyên bố restore thành công trước khi kiểm tra trạng thái **external transactions** và reconciliation sau khôi phục.

## 13. Hypercare: GO không kết thúc trách nhiệm đối chiếu

Sau khi mở vận hành, cần có **monitoring chủ động theo chu kỳ** cho những chỉ tiêu có thể báo lỗi trước người dùng:

| Theo dõi | Chỉ tiêu/trigger tham khảo | Phản ứng |
|---|---|---|
| **Stock MM–FI** | Chênh valuation MM và inventory G/L theo plant/currency/ledger tại mốc chốt | Mở ticket và chặn adjustment không có nguồn; Finance/MM triage |
| **AR/AP** | Item count/value thay đổi bất thường, open items thiếu đối ứng, clearing thất bại | AP/AR controller truy chứng từ, source–target mapping |
| **GR/IR** | WRX tồn đọng, PO/GR/invoice khác nhau hoặc aging vượt policy | AP/Purchasing xử lý theo chứng từ, không xóa số dư tùy ý |
| **Warehouse/EWM** | Failed interface/queue, open WT quá ngưỡng, source–target stock lệch | Warehouse/Integration điều tra theo event và document |
| **SD** | PGI/billing jobs lỗi, delivery không thể xuất, tax/revenue posting failure | SD/FI owner xử lý và kiểm chứng document flow |
| **PP/QM** | Order confirmations/GR backlog, batch/inspection stock bị giữ bất thường | PP/QM đối chiếu lot/order và tồn khả dụng |
| **Security** | Role requests bất thường, users thiếu quyền critical hoặc được cấp quyền ngoài scope | IAM rà soát và theo dõi SoD |
| **P2 defects/workarounds** | Hết hạn workaround, tăng volume, quy trình thủ công không đối chiếu | Escalate, kích hoạt fallback trigger đã chấp thuận |

Mỗi **P2 được chấp nhận** phải có **owner, ngày đóng mục tiêu, tần suất kiểm soát, bằng chứng đối chiếu, mức rủi ro còn lại và người duyệt**. Nếu workaround thất bại hoặc rủi ro vượt ngưỡng, cần **escalate theo kill-switch/contingency** đã định nghĩa, không đợi đến hết hypercare.

## 14. Bài thực hành: ra quyết định GO/NO-GO từ số liệu thực chứng

### Đề bài

Một wave triển khai SAP cho **company code VN20**, **plant 2000**, sử dụng **VND**, đã hoàn tất phần lớn kế hoạch. **Quy tắc phê duyệt giả định**: (i) chênh **stock MM–FI = 0** theo cùng scope; (ii) **AR/AP open item counts và values khớp 100% ở tập critical**; (iii) các tích hợp kho và FI có chứng từ đích xác minh được; (iv) **không còn P0/P1**; (v) tối đa **hai P2** nếu workaround đã thử, owner/ETA và approval đầy đủ.

Dữ liệu tại cutoff:

| Đối tượng | Nguồn | Đích sau load |
|---|---:|---:|
| RM-20 | 500 EA × 60.000 VND = **30.000.000 VND** | 500 EA = 30.000.000 |
| FG-30 | 100 EA × 200.000 VND = **20.000.000 VND** | **97 EA = 19.400.000** |
| Inventory G/L | **50.000.000 VND** | **50.000.000 VND** |
| AR open items | **12 chứng từ = 84.000.000 VND** | **11 chứng từ = 81.500.000 VND** |
| AP open items | **15 chứng từ = 62.000.000 VND** | 15 chứng từ = 62.000.000 |

Kết quả các bài smoke: **P2P PASS**, **PP PASS**, **FI basic posting PASS**, **SD billing chỉ chậm xuất báo cáo quản trị bổ sung** (P2, có workaround đã thử); **warehouse → SAP IM có một thông điệp outbound delivery critical báo sent nhưng chưa có chứng từ PGI ở target** (P1, không có workaround được duyệt). Cuộc họp Go/No-Go sắp bắt đầu.

**Yêu cầu:**

1. Tính **MM stock value đích**, **chênh FI–MM**, số lượng/value thành phẩm thiếu và AR còn thiếu.
2. Liệt kê **những hard gates FAIL** và quyết định GO/NO-GO theo chính sách giả định.
3. Đề xuất **hai kiểm tra chứng từ nguồn–đích** cần ưu tiên trước khi sửa FG/AR; giải thích nguy cơ nạp lại toàn bộ file.
4. Với thông điệp warehouse “sent”, những trạng thái nào phải xác minh trước khi retry?
5. Giả sử sau remediation và retest: FG-30 đạt **100 EA/20.000.000 VND**, inventory G/L vẫn **50.000.000 VND** mà không double-post, AR đạt **12/84.000.000**, AP vẫn khớp, interface đã tạo **đúng một PGI**, P1 đóng, chỉ còn P2 có workaround/owner/approval. Gate quyết định thế nào nếu các điều kiện khác đều PASS?

<details>
<summary><strong>Đáp án tự đối chiếu</strong></summary>

**1.**

~~~text
MM stock value đích = 30.000.000 + 19.400.000
                    = 49.400.000 VND

FI - MM             = 50.000.000 - 49.400.000
                    = +600.000 VND

FG thiếu            = 100 - 97 = 3 EA
Giá trị FG thiếu    = 3 x 200.000 = 600.000 VND
AR thiếu            = 12 - 11 = 1 open item
AR value thiếu      = 84.000.000 - 81.500.000
                    = 2.500.000 VND
~~~

**2.** Stock MM–FI **FAIL** (+600.000 VND), FG critical thiếu **3 EA**, AR critical **FAIL** (1 item/2,5 triệu), warehouse integration/PGI **FAIL** (P1 còn mở). Theo policy đã cho: **NO-GO/HOLD**. AP và vài smoke PASS, P2 có workaround không thể vượt qua hard gate.

**3.** Với FG, kiểm tra **source stock/movements quanh freeze**, migration file + job log + target material documents theo material/plant/stock type; xác định có **delta hay rejected row**. Với AR, kiểm tra **source invoice ID/clearing status/posting date**, target open-item mapping và load log để xác định đúng chứng từ thiếu. Nạp toàn bộ file lần hai có thể tạo **duplicate stock/G/L hoặc AR open items** nếu một phần đã post.

**4.** Xem source event/reference, outbound/inbound status, message/correlation ID, queue/application log, delivery/Picking/PGI status và material/accounting documents ở đích. Nếu đích đã post PGI nhưng acknowledgment lỗi, **không retry tạo PGI lần nữa**; dùng quy trình khôi phục trạng thái được phê duyệt. Nếu chưa post và nguyên nhân đã xử lý, retry có kiểm soát chống trùng.

**5.** Tất cả hard gates đã PASS, P0/P1 = 0, P2 còn lại nằm trong policy và đã có workaround, owner, ETA, approval. Decision board có thể ký **GO WITH APPROVED EXCEPTION** (hoặc GO theo cách gọi governance) **chỉ nếu các gate khác, monitoring, backup, quyền và business sign-offs cũng PASS**. Không tự tuyên bố GO chỉ dựa trên số đã được sửa.

</details>

## 15. Checklist cuối cùng trước quyết định

- [ ] **Scope/wave, legal entities, plants, warehouses, systems và external partners** đã rõ; dependency giữa các wave đã được phân tích.
- [ ] Có **runbook** với task IDs, thứ tự, owners, deadlines, status, checkpoint và contingency riêng cho các bước critical.
- [ ] **Source freeze/delta capture**, extract baseline, load IDs và audit trail được lưu có thể tái kiểm tra.
- [ ] **Backup/restore/fallback** đã diễn tập đủ cho kiến trúc hiện tại; không nhầm snapshot với khả năng đảo giao dịch đã gửi ra ngoài.
- [ ] **Security, org structure, transports, master data và user access** đã qua kiểm soát; không có P0/P1 còn mở.
- [ ] **MM stock valuation – FI inventory G/L**, AR/AP, GR/IR, PO/SO, PP/CO và các sổ phụ đã đối chiếu ở cùng kỳ/currency/ledger.
- [ ] Những khoản missing/duplicate được xác định bằng **business key và chứng từ**, không chỉ record count hoặc net balance.
- [ ] Các **interfaces, warehouse tasks và queues** đã được xác minh đến business documents đích; có kiểm soát retry/idempotency.
- [ ] **E2E smoke tests** P2P, PP, SD, FI/CO, QM/EWM trong scope đã có expected/actual, document IDs và sign-off.
- [ ] Mọi **P2/P3 được chấp thuận** có workaround, owner, deadline, monitoring, điều kiện escalation và approval.
- [ ] **Go/No-Go authority** đã nhận decision pack, hiểu rủi ro còn lại và ký quyết định có timestamp.
- [ ] Khi **NO-GO**, fallback/replan và truyền thông đã được thực hiện; khi **GO**, support/hypercare có trực và theo dõi đối chiếu.

**Kết luận nghiệp vụ:** Chuẩn bị phương án xử lý lỗi cutover trong SAP không chỉ là danh sách cách “sửa lỗi nhanh”, mà là **quy trình xác định điểm dừng, bảo toàn dữ liệu, phục hồi an toàn, đối chiếu trước–sau và trao quyền quyết định rõ ràng**. Một quyết định GO chỉ có căn cứ khi các điều kiện bắt buộc về **dữ liệu chủ, tồn kho MM–FI, công nợ mở, chứng từ MM/PP/SD, quyền và tích hợp** đã được chứng minh bằng hồ sơ nhất quán. Nếu còn rủi ro tài chính hoặc nghiệp vụ không kiểm soát được, **NO-GO là một kết quả kiểm soát đúng**, không phải thất bại của công tác chuyển đổi.
