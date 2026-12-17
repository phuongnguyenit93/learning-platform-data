# Hướng dẫn người dùng bằng quy trình, điều kiện kiểm soát và cách xử lý ngoại lệ

## 1. Vì sao hướng dẫn người dùng là một phần của thay đổi và cutover?

Một doanh nghiệp vừa thay đổi cấu hình **SAP S/4HANA** hoặc chuẩn bị chuyển hoạt động từ hệ thống cũ sang SAP. Tài liệu cấu hình cho biết *hệ thống được thiết lập như thế nào*; nhưng nhân viên kho, mua hàng, bán hàng, sản xuất và kế toán còn cần biết **khi nào được phép thao tác, phải dùng chức năng nào, bước nào cần người khác phê duyệt, kết quả sau khi lưu nằm ở chứng từ nào và nếu xuất hiện ngoại lệ thì phải làm gì**.

Ví dụ: kho nhập 100 EA theo purchase order (PO), nhưng supplier invoice đến chỉ ghi 95 EA. Một hướng dẫn đơn giản “vào MIGO để nhập hàng, sau đó MIRO để nhập hóa đơn” không giải thích được điều kiện so số lượng, nguyên nhân 5 EA chênh, phương án hạch toán invoice hợp lệ hay cách tạo ticket. Một hướng dẫn tốt phải phân biệt **được phép tiếp tục**, **cần tạm dừng để kiểm tra** và **phải chuyển cho chủ quy trình**.

Bài thuộc chương **Thay đổi và chuyển đổi** của dịch vụ **SAP_FUNCTIONAL**: cấu hình và kiểm chứng các quy trình SAP về tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics; đối chiếu dữ liệu chủ, chứng từ và bút toán để phát hiện sai lệch. Trọng tâm là cách **thiết kế, sử dụng và kiểm chứng hướng dẫn người dùng dựa trên quy trình + điều kiện kiểm soát + xử lý ngoại lệ**, nhất là trong **configuration change, cutover, go-live và hypercare**.

Sau bài, người học có thể:

1. Viết một **SOP/work instruction** cho một bước SAP, gắn **vai trò, trigger, input, precondition, control gate, thao tác, kết quả, bằng chứng và escalation**.
2. Chuyển yêu cầu thay đổi cấu hình thành **quy trình người dùng trước/sau**, test cases và thông báo triển khai.
3. Phân biệt **business rule**, **SAP validation**, **quy tắc phân quyền**, **kiểm soát thủ công** và điều kiện cutover.
4. Phân loại ngoại lệ, lựa chọn **retry an toàn, reversal/correction hoặc escalation**, không tự tạo chứng từ để vượt chặn.
5. Kiểm soát các hoạt động chuyển đổi, chạy thử go-live, kiểm chứng dữ liệu/chứng từ và bàn giao sang hỗ trợ thường xuyên.

**Phạm vi áp dụng:** tư duy này dùng được cho SAP ERP/ECC, SAP S/4HANA on-premise/private cloud và SAP S/4HANA Cloud Public Edition. Các mã giao dịch như **ME23N, MIGO, MIRO, VA03, VL03N, VF03, FB03, CO03** là ví dụ **SAP GUI ở những hệ thống hỗ trợ**; môi trường Fiori/Public Cloud dùng ứng dụng và business roles tương ứng. Các mã giả định (plant VN01, vật tư RM-A, chứng từ PO-T01, v.v.) chỉ dùng trong bài tập; không phải dữ liệu thực tế.

## 2. Phân biệt năm loại tài liệu thường bị trộn lẫn

| Loại tài liệu | Người dùng chính | Trả lời câu hỏi | Không nên thay thế |
|---|---|---|---|
| **Functional Design / Configuration Rationale** | SAP Functional, process owner, kiểm soát thay đổi | **Vì sao** chọn cấu hình, quy tắc tác nghiệp, field và tích hợp này? | Hướng dẫn người dùng cuối từng bước. |
| **Business Process Flow** | Process owner, end user, tester | Ai làm trước, ai làm sau; chứng từ đi qua MM/PP/SD/FI như thế nào? | Quy tắc xử lý ngoại lệ chi tiết. |
| **SOP / Work Instruction** | End user, key user, nhân sự hỗ trợ tuyến đầu | **Khi nào làm – làm gì – kiểm gì – không đạt thì làm gì?** | Tài liệu thiết kế cấu hình hoặc hướng dẫn quyền admin. |
| **UAT / SIT Test Script** | Tester, key user, QA lead | Với dữ liệu kiểm thử, **expected/actual** và bằng chứng PASS/FAIL là gì? | Quy trình vận hành có phê duyệt và trách nhiệm thật. |
| **Cutover Runbook / Hypercare Playbook** | Cutover manager, command center, support | Thứ tự task chuyển đổi, checkpoint, người quyết định go/no-go, escalation và continuity ra sao? | SOP của mọi giao dịch hàng ngày. |

**Quy tắc liên kết:** một SOP nên chứa **Process ID** và **Control ID**, dẫn tới functional design tương ứng, bộ UAT được phê duyệt và runbook cutover khi bước đó có điều kiện chuyển đổi. Tránh tạo năm tài liệu mâu thuẫn về thời điểm hoặc người được phép bấm **Post**.

### 2.1. Dạng một câu hướng dẫn thiếu và đủ

**Chưa đủ:** “Mở MIGO, nhập PO, nhấn Post. Nếu báo lỗi thì liên hệ IT.”

**Có thể kiểm chứng:**

> Khi kho đã kiểm nhận hàng và PO ở trạng thái cho phép nhận, người dùng vai trò **Goods Receipt Operator** mở nghiệp vụ **Post Goods Receipt for Purchase Order** bằng MIGO/Fiori tương ứng. Đối chiếu **PO item, plant, SLoc, batch, số lượng thực nhận, UoM và posting date** với phiếu nhận hàng trước khi Post. Sau Post lưu **material document number + fiscal year**, đối chiếu **PO history và stock**. Nếu số nhận thực tế khác PO, ghi **số nhận thực tế**, không tự sửa PO hoặc ghi phần chưa nhận; báo buyer/process owner theo quy trình partial/overdelivery. Nếu hệ thống chặn do kỳ đóng, không lùi ngày hoặc mở kỳ thủ công; chuyển FI lead xác nhận.

Câu thứ hai vừa giải thích **nghiệp vụ**, vừa cho phép **kiểm tra trước và sau** và **chỉ rõ ngoại lệ**.

## 3. Mô hình hướng dẫn chuẩn: Quy trình → Kiểm soát → Ngoại lệ → Bằng chứng

Một bước thao tác có thể biểu diễn bằng:

~~~text
TRIGGER (sự kiện nào)
  ↓
INPUT + OWNER (tài liệu nào, ai chịu trách nhiệm)
  ↓
PRECONDITION / CONTROL GATE (đủ điều kiện chưa?)
  ├─ KHÔNG → STOP / HOLD → phân loại ngoại lệ → người có thẩm quyền
  └─ CÓ
      ↓
    ACTION (làm đúng chức năng SAP, không bỏ kiểm soát)
      ↓
    SYSTEM RESPONSE + DOCUMENT (số chứng từ, trạng thái, thông điệp)
      ↓
    POST-CHECK (đối chiếu lượng, giá trị, tài khoản, nguồn/chứng từ sau)
      ├─ PASS → ký xác nhận, chuyển bước sau
      └─ FAIL → ghi ticket, hạn chế giao dịch tiếp theo, sửa theo quy trình
~~~

### 3.1. Những trường bắt buộc của một SOP

| Trường | Ví dụ cần ghi | Ý nghĩa thực thi |
|---|---|---|
| **Process/Step ID** | P2P-GR-03 | Khóa truy vết tới process flow, test và change request. |
| **Purpose / business trigger** | PO đã giao, hàng đến khu nhận | Không cho thực hiện sai thời điểm. |
| **Actor / backup / approver** | Storekeeper / Key User / Warehouse Lead | Có người làm, người thay thế, người được quyết định ngoại lệ. |
| **System & role** | S/4HANA QA/PRD, business role nhập kho | Giao diện và quyền thao tác phù hợp; không dùng tài khoản admin chung. |
| **Entry criteria** | PO release hợp lệ, plant/SLoc đúng, hàng thực nhận | Ngăn post khi thiếu điều kiện đầu vào. |
| **Control conditions** | Quantity trong tolerance, kỳ mở, material/batch hợp lệ | Quy tắc được SAP kiểm tự động hoặc con người kiểm thủ công. |
| **Procedure** | 4–8 bước có tên màn hình/app, trường nhập và điểm kiểm | Người dùng mới có thể làm mà không suy đoán. |
| **Expected result** | Material document được tạo, PO history tăng đúng lượng | Xác định lúc nào bước được xem là xong. |
| **Post-check / reconciliation** | Stock 95 EA, PO open 5 EA, FI nếu valuation | Đảm bảo tác động liên phân hệ nhất quán. |
| **Exception path** | Overdelivery, wrong plant, block, timeout, duplicate | Hướng xử lý có kiểm soát; không mặc định “retry”. |
| **Evidence & closure** | Document no., date, user, screenshot/export, ticket | Hỗ trợ audit, SIT/UAT và hypercare. |
| **Version / effective date** | SOP v2.1 có hiệu lực sau change CR-104 | Tránh người dùng làm theo bản cũ ngay sau deployment. |

### 3.2. Phân loại điều kiện kiểm soát

| Loại điều kiện | Ai/đâu thực thi | Ví dụ | Hành động khi FAIL |
|---|---|---|---|
| **Master-data control** | Dữ liệu chủ + business validation | Vendor block, material plant view, customer credit data, G/L assignment | Dừng, yêu cầu chủ master data xác minh/sửa bằng quy trình phê duyệt. |
| **Document-status control** | SAP document flow/status | PO chưa release, invoice đã cleared, delivery đã billing, order chưa release | Không bỏ qua; xử lý trạng thái theo workflow hoặc nghiệp vụ nguồn. |
| **Quantity/value tolerance** | Pricing, MM Invoice Verification, inventory, policy | PO 100 EA nhưng nhận 105 EA; chênh invoice price/quantity | Kiểm số thực tế, tolerance và phê duyệt; không sửa chứng từ để khớp máy. |
| **Time/cutoff control** | FI posting periods, cutover window | Kỳ kế toán đóng, thời gian freeze | Chuyển FI/cutover lead; không tự backdate hoặc mở kỳ. |
| **Segregation of Duties (SoD)** | PFCG/business roles, approval workflow | Người tạo PO không tự phê duyệt PO khi policy cấm | Chuyển người duyệt đủ quyền, không chia sẻ user/password. |
| **Integration/technical gate** | Queue/API/job monitoring và hệ đích | EWM đã GI nhưng ERP chưa có material document | Tra message ID trước khi retry; không post tay để tạo trùng. |
| **Reconciliation gate** | Control totals và báo cáo đối chiếu | Stock migrated khác legacy; GR/IR không khớp | Giữ hold, lập delta và xác nhận owner trước khi tiếp tục. |
| **Legal/compliance gate** | Thuế, chứng từ điện tử, policy tài chính | Thay ngày thuế, hủy invoice đã phát hành | Escalate tax/FI/compliance; chỉ thao tác theo quy định áp dụng. |

**Không nhầm “SAP cho phép Post” với “nghiệp vụ đã được phê duyệt”.** Một số quy tắc là **kiểm soát thủ công** hoặc quy trình phê duyệt ngoài hệ thống; tài liệu cần ghi rõ ai xác nhận và bằng chứng.

### 3.3. Cách ra quyết định tại một control gate

~~~mermaid
flowchart TD
  A["Bắt đầu bước SOP"] --> B{"Đủ input, role, trạng thái, kỳ?"}
  B -->|Không| C["STOP: lưu dữ liệu và lý do, không Post"]
  B -->|Có| D{"Quantity/value/tax/master data đúng?"}
  D -->|Không| E["HOLD: đối chiếu tài liệu nguồn, gửi owner"]
  D -->|Có| F["Thao tác trên SAP"]
  F --> G{"Có chứng từ / log thành công?"}
  G -->|Không hoặc chưa rõ| H["Xem log/document flow trước khi retry"]
  G -->|Có| I{"Stock/FI/SD/PP hậu kiểm khớp?"}
  I -->|Không| J["Exception ticket và điều tra tại đúng nguồn"]
  I -->|Có| K["Ghi chứng từ, xác nhận PASS, sang bước sau"]
~~~

**Một thông báo timeout không chứng minh SAP chưa ghi chứng từ.** Người dùng cần tìm số chứng từ hoặc kiểm transaction log trước khi thử lại để tránh **duplicate posting**.

## 4. Phân vai: ai được làm, ai được quyết định?

### 4.1. Mẫu RACI đơn giản

| Hoạt động | End user | Key user | Process owner | SAP Functional | Basis/Integration | Cutover manager |
|---|---|---|---|---|---|---|
| Thực hiện bước nghiệp vụ theo SOP | **R** | C | A | C | I | I |
| Kiểm số nhập và lưu chứng từ | **R** | C | A | C | I | I |
| Phê duyệt ngoại lệ vượt tolerance | I | C | **A/R** | C | I | I |
| Điều tra lỗi cấu hình / mapping | C | **R** | A | **R** | C | I |
| Điều tra queue/API hoặc job | I | C | A | C | **R** | I |
| Chạy cutover và quản lý gate | I | R | C | R | R | **A/R** |
| Quyết định Go/No-Go | I | C | A (business sponsor) | C | C | R (điều phối) |
| Bàn giao hypercare sang BAU | I | R | A | R | R | C |

**R** = Responsible (thực hiện), **A** = Accountable (chịu trách nhiệm cuối), **C** = Consulted, **I** = Informed. Đây là **mẫu tham khảo**, không áp đặt một doanh nghiệp có hai người A cho một quyết định. Khi áp dụng, điều chỉnh ma trận sao cho **mỗi hoạt động có rõ người A cuối cùng**. Không cho end user tự phê duyệt ngoại lệ do mình tạo nếu policy phân tách nhiệm vụ cấm.

### 4.2. Nguyên tắc chỉ dẫn theo vai trò

- **Người dùng cuối:** biết thao tác thường ngày, kiểm kết quả, dừng khi vượt quyền và tạo ticket có chứng cứ.
- **Key user:** xác minh lại dữ liệu và quy trình, hỗ trợ tuyến đầu, chỉ sửa những trường/nghiệp vụ thuộc quyền; tập hợp yêu cầu đổi SOP.
- **Process owner:** quyết định các ngoại lệ nghiệp vụ như vượt tolerance, phân loại hàng trả, chấp nhận chênh hoặc cho phép workaround.
- **SAP Functional:** phân tích customizing, dữ liệu chủ, mối nối FI/CO/MM/SD/PP và đề xuất sửa bằng change request; không tự thực thi nghiệp vụ nhạy cảm thay người dùng.
- **Basis/Integration:** kiểm transport, quyền kỹ thuật, logs, job, RFC/API và hệ thống; không tự hạch toán thay nghiệp vụ.
- **Cutover manager / command center:** sắp xếp timeline, hold/unhold, ghi quyết định và quyền Go/No-Go theo governance.

## 5. Vòng đời thay đổi và cutover: nơi SOP phải được cập nhật

### 5.1. Từ yêu cầu thay đổi đến sử dụng thực tế

~~~mermaid
flowchart LR
  A["Change request + business impact"] --> B["Approve scope & control design"]
  B --> C["DEV config / build / unit test"]
  C --> D["SIT + UAT + regression"]
  D --> E["SOP, role, training, cutover rehearsal"]
  E --> F["Go/No-Go + freeze"]
  F --> G["Release/transport + data cutover"]
  G --> H["Smoke test + business sign-off"]
  H --> I["Go-live + hypercare"]
  I --> J["BAU handover & lessons learned"]
~~~

Theo cách tiếp cận **SAP Activate**, giai đoạn **Realize** xác minh giải pháp bằng kiểm thử; giai đoạn **Deploy** chú trọng cutover, đào tạo, sẵn sàng vận hành và go-live; giai đoạn **Run** ổn định/vận hành và tiếp tục cải tiến. Lịch triển khai cụ thể do dự án phê duyệt; không tự coi mỗi pha luôn kéo dài cùng số ngày. SAP Learning nhấn mạnh kế hoạch cutover gồm **timeline, trách nhiệm, nguồn lực, contingency** và **Go/No-Go acceptance criteria** được duyệt trước thời điểm go-live.

### 5.2. Ma trận thay đổi → người dùng → kiểm soát

| Thay đổi cấu hình (minh họa) | Tác động người dùng | SOP/test phải cập nhật | Điều kiện cutover |
|---|---|---|---|
| **Tolerance nhập kho/PO** thay đổi | Người nhập hàng có thể thấy warning/error khi overdelivery | Điều kiện nhận hàng, escalation buyer, negative tests | Transport được duyệt; PO đang mở được phân tích. |
| **Tax determination / tax code** thay đổi | Billing hoặc supplier invoice có thuế mới | Cách kiểm tax base, tax code và FI tax lines | Effective date, hóa đơn đang mở và nghĩa vụ pháp lý. |
| **Credit management** thay đổi | Sales order có thể bị block trước delivery | Hướng dẫn nhận biết block, người được release | Customer master/credit data, roles và UAT. |
| **EWM delivery integration** đổi logic | Warehouse pick/GI đã xong nhưng ERP có thể nhận xác nhận khác thời điểm | Kiểm trạng thái ở cả hai hệ, queue/escalation | Interface test, open deliveries, reconcile GI/GR. |
| **Account determination** đổi | FI posting vào G/L mới | Post-check G/L/tax/cost center và phương án reversal | G/L master, CO objects, opening balance/reconciliation. |
| **Production order confirmation** đổi | Tự động backflush hoặc GR thay đổi | Quy định lúc xác nhận yield, kiểm movement/CO | BOM/routing/master, tồn nguyên liệu và order đang chạy. |
| **Authorization/approval workflow** đổi | Một số nút/field/approval role bị ẩn hoặc chặn | Các bước theo role, quy trình ủy quyền khi người duyệt vắng | User/role assignment, SoD, thử login với user thật. |

**Nguyên tắc:** điều khiển đổi ở DEV/QA có thể làm SOP cũ trở nên sai. Yêu cầu triển khai cần có **process ID, affected user roles, old/new behavior, effective date, UAT evidence, SOP version và training sign-off**. Không phát hành transport mà chưa xác định ai sẽ dùng chức năng mới hoặc chức năng cũ bị thay đổi.

### 5.3. Versioning và cutover freeze

Mỗi SOP nên ghi:

~~~text
SOP ID: P2P-GR-03
Version: 2.0
Owner: Warehouse Process Owner
SAP system/release: <điền hệ thống áp dụng>
Effective from: <go-live timestamp được duyệt>
Change reference: CR-104
Approved by: <role/person theo governance>
Supersedes: SOP v1.3
Affected roles: Goods Receipt Operator, Buyer, FI Reviewer
Related tests: SIT-P2P-03, UAT-P2P-08
Support channel: <service desk/command center của tổ chức>
Exception annex: EX-GR-01..EX-GR-06
~~~

Không gửi bản SOP 2.0 thành “đang có hiệu lực” trước khi transport, dữ liệu và quyền mới được xác nhận **ready**. Trong cửa sổ **freeze**, người dùng phải được thông báo **nghiệp vụ nào dừng, nghiệp vụ nào được phép hoàn tất, cách xử lý urgent transaction và người có quyền override**. Freeze là một **quyết định vận hành**, không đồng nghĩa tự động khóa mọi transaction SAP.

## 6. Hướng dẫn mẫu quy trình **mua hàng – nhận hàng – hóa đơn** (P2P)

Để bài hướng dẫn thực sự dùng được, mỗi ví dụ dưới đây gắn **trigger → điều kiện → thao tác → kết quả → ngoại lệ**. Tên ứng dụng có thể khác tùy triển khai; người dùng chỉ thực hiện khi đã được cấp quyền và hoàn thành đào tạo.

### 6.1. Bối cảnh giả định

Plant **VN01** mua nguyên liệu **RM-A** theo **PO-T01/item 10** với số lượng **100 EA**, đơn giá chưa thuế **80.000 VND/EA**. Nhà cung cấp giao thực tế **95 EA**, chưa có chi phí khác. Thuế đầu vào giả định **10% được khấu trừ** nếu có hóa đơn hợp lệ; đây chỉ là giả định đào tạo, không phải mức thuế suất pháp định. Giá trị được xác định cho **95 EA**:

~~~text
PO planned = 100 EA × 80.000 VND = 8.000.000 VND chưa thuế
Actual GR  =  95 EA × 80.000 VND = 7.600.000 VND chưa thuế
Open PO quantity                 = 100 − 95 = 5 EA (nếu chưa điều chỉnh)
Input VAT (giả định)             = 7.600.000 × 10% = 760.000 VND
Supplier invoice gross cho 95 EA = 7.600.000 + 760.000 = 8.360.000 VND
~~~

**Không** hạch toán 100 EA chỉ để PO có trạng thái hoàn tất. Nếu giao hàng thiếu 5 EA, quyết định chờ giao tiếp hoặc giảm PO thuộc **buyer/process owner**, không phải người nhập kho.

### 6.2. SOP P2P-GR-03 – Nhập kho theo PO

| Mục | Hướng dẫn cho người dùng |
|---|---|
| **Trigger** | Hàng đã đến khu nhận, có biên bản đếm/kiểm hàng; tồn tại PO được duyệt. |
| **Người làm** | Goods Receipt Operator thuộc plant VN01. |
| **Entry criteria** | PO đúng supplier, material, plant, UoM; item được release, kỳ nhận mở; không có block bắt buộc ngăn GR; stock type/QM rule đã rõ. |
| **Ứng dụng** | **MIGO → Goods Receipt → Purchase Order**, hoặc ứng dụng Fiori Post Goods Receipt for Purchasing Document tương ứng. |
| **Input** | PO-T01/item 10, thực nhận 95 EA, posting date, storage location, batch/serial nếu bắt buộc. |
| **Pre-post control** | So phiếu nhận 95 với chứng từ nhà cung cấp/PO, kiểm 100 EA là lượng đặt **không phải lượng nhận**; kiểm item, plant, batch, tax/QM/stock type liên quan. |
| **Action** | Nhập **95 EA** rồi kiểm thông báo; chỉ Post khi dữ liệu đã được xác nhận. |
| **Expected output** | Material document **GR-T01** được tạo; PO history có GR 95 EA; stock/quality inspection stock tăng đúng quy tắc; FI/GR-IR ghi nhận nếu material valuated và config áp dụng. |
| **Post-check** | Tồn tăng ròng **95 EA** trong đúng phân loại; lượng PO còn mở theo rule là **5 EA**; FI material posting/GR-IR khớp 7.600.000 VND theo giả định giá. |
| **Evidence** | Số material document, fiscal year, PO item, stock overview, FI doc nếu có, timestamp và người post. |

**Nếu nhập đủ 95 EA nhưng vật tư bị kích hoạt SAP QM:** hàng có thể được đưa vào **quality inspection stock**, chưa phải **unrestricted-use stock**. SOP cần ghi rõ kết quả được phép đạt là “GR posted và số tồn QI đúng” thay vì yêu cầu “cấp ngay 95 EA cho sản xuất”. Bước **usage decision/stock posting** thuộc SOP QM riêng.

### 6.3. SOP P2P-IV-05 – Kiểm và ghi nhận supplier invoice

| Mục | Hướng dẫn cho AP accountant |
|---|---|
| **Trigger** | Nhà cung cấp gửi invoice hợp lệ cho 95 EA; PO history đã có GR tương ứng. |
| **Preconditions** | Vendor không bị chặn, company code/tax code đúng, invoice number chưa nạp trùng, posting date hợp lệ và invoice nằm trong kỳ được phép. |
| **Ứng dụng** | **MIRO / Create Supplier Invoice – Advanced** hoặc app phù hợp. |
| **So trước khi Post** | Match **95 EA invoice** với **95 EA GR**, item net **7.600.000**, giả định input VAT **760.000**, gross **8.360.000**; kiểm price/quantity tolerance. |
| **Action** | Nhập header amount/invoice date/reference, PO item, tax code, kiểm balance, Post nếu đạt. |
| **Expected output** | Supplier invoice document và FI document; PO history cập nhật IR, AP + input VAT + GR/IR theo giá trị thực tế. |
| **Evidence** | PO history, invoice document, FI accounting document, vendor open item, tax amount và trạng thái. |

Nếu invoice ghi **100 EA** nhưng GR mới **95 EA**, phải xác minh **GR-based invoice verification**, tolerance, yêu cầu ghi nhận invoice theo hàng thực nhận và chính sách doanh nghiệp. Không được sửa lượng GR thành 100 EA khi thực tế chưa nhận. **Invoice price/quantity block** có thể là chặn đúng thiết kế; người dùng cần chuyển buyer/AP lead để có quyết định hợp lệ.

### 6.4. Các ngoại lệ P2P và đường xử lý

| Tình huống | Cần kiểm | Người xử lý/điểm dừng |
|---|---|---|
| **E-P2P-01: PO chưa release** | PO status, workflow, người duyệt | **Dừng GR** nếu business rule yêu cầu; buyer xử lý phê duyệt. |
| **E-P2P-02: Nhà cung cấp giao thiếu 5 EA** | Biên bản nhận, open PO qty, delivery complete indicator | Nhập 95 thực nhận; buyer quyết định chờ phần còn lại hay close item. |
| **E-P2P-03: Giao vượt 100 EA** | Overdelivery tolerance, PO item, biên bản nhận | Không tự sửa tolerance hoặc nhập giả; buyer/process owner quyết định nhận/trả/phê duyệt. |
| **E-P2P-04: Sai plant/SLoc/batch** | Stock segment và label hàng | Dừng trước Post; nếu đã Post sai, mở **controlled correction/reversal** qua MM. |
| **E-P2P-05: Invoice blocked** | Quantity/price variance, tax code, vendor data | AP và buyer phân tích; không dùng override ngoài quyền. |
| **E-P2P-06: Posting period closed** | Posting date, FI open period và cutoff | Dừng, chuyển FI/cutover lead; không backdate tùy tiện. |
| **E-P2P-07: App timeout sau Post** | PO history, material/invoice document, system messages | Tra chứng từ trước khi retry; ghi ticket nếu chưa rõ. |
| **E-P2P-08: GR đã vào QI stock** | Inspection lot, QM status, stock type | Chuyển bộ phận QM làm UD; không cố dùng stock chưa được release. |

### 6.5. Vì sao người dùng cần đối chiếu liên phân hệ?

Một **material document** xác nhận GR không thay thế **supplier invoice**; một **supplier invoice** có FI AP không tự chứng minh kho đã nhận đúng hàng; một **PO history** có 95 EA GR cũng không chứng minh toàn bộ đã ở unrestricted stock. Bộ bằng chứng cần liên kết **PO → GR/material document → invoice → FI/stock/QM**.

## 7. Hướng dẫn mẫu quy trình **đơn hàng – giao hàng – hóa đơn** (O2C)

### 7.1. Bối cảnh giả định và control gate về tồn kho

Khách đặt **40 EA** thành phẩm **FG-B**, giá bán chưa thuế **250.000 VND/EA**, VAT giả định **10%**, plant **VN01**. Ở kho đúng stock type/batch chỉ có **38 EA** khả dụng và không có hàng khác có thể được dùng. Đây là **ca độc lập** với P2P.

~~~text
Sales order requested qty = 40 EA
Available for delivery    = 38 EA
Shortfall                 = 2 EA

Nếu process owner chấp thuận giao 38 EA:
Net billing = 38 × 250.000 = 9.500.000 VND
Output VAT  = 9.500.000 × 10% = 950.000 VND
Gross AR    = 9.500.000 + 950.000 = 10.450.000 VND
Remaining demand = 40 − 38 = 2 EA (nếu chưa hủy/điều chỉnh)
~~~

**Không** đổi quantity giao thành 40 EA chỉ để phản ánh full sales order khi kho thực tế chỉ có 38 EA. Trường hợp ATP, backorder processing, shipping split, credit block hoặc warehouse-managed stock, quantity có thể bị giới hạn bởi nhiều cơ chế khác nhau; SOP phải dựa trên **quy trình doanh nghiệp đã phê duyệt**.

### 7.2. Hướng dẫn từng bước

| Bước | Vai trò và điều kiện trước | Hành động SAP | Expected và điểm kiểm soát |
|---|---|---|---|
| **O2C-01 – Sales order** | Sales admin, customer/material hợp lệ, price/tax/date đúng | Tạo/xem SO qua VA01/VA03 hoặc app sales orders | SO 40 EA, đúng customer, partner, plant, pricing/tax; lưu số SO. |
| **O2C-02 – Availability & delivery plan** | Sales/warehouse lead, ATP hoặc stock visibility đúng | Xem availability và open requirements | Quyết định được phê duyệt: giao một phần 38 EA, điều chỉnh kế hoạch, hoặc chờ bổ sung. |
| **O2C-03 – Outbound delivery** | Shipping clerk, không có block bắt buộc, có delivery window | Tạo/xem delivery qua VL01N/VL03N hoặc app | Delivery có số tham chiếu SO, item/quantity **38 EA** theo quyết định. |
| **O2C-04 – Warehouse picking** | Kho có stock đúng batch/serial và authority | Picking/packing trong LE/WM/EWM phù hợp | Confirm **38 EA** nếu thực tế đúng; nếu pick thiếu, phân luồng exception. |
| **O2C-05 – PGI** | Shipping/warehouse owner, picking/quality gate và block đã thỏa | Post Goods Issue trong đúng hệ thống sở hữu | GI document xuất đúng **38 EA**, delivery status phù hợp; inventory/COGS hạch toán theo config. |
| **O2C-06 – Billing** | Billing clerk, PGI/reference và pricing/tax được phép | Tạo/xem billing VF01/VF03 hoặc app | Net **9.500.000**, VAT **950.000**, gross **10.450.000** nếu không có charge khác; FI AR/revenue/tax đúng. |
| **O2C-07 – Hậu kiểm** | AR/key user và sales owner | So SO, delivery, GI, billing, FI, stock | 38 EA đã giao, còn **2 EA** open hoặc đã xử lý bằng một quyết định business được lưu. |

**Kiểm soát khác giữa SAP và kho:** **picking completed không tự đồng nghĩa PGI completed**, nhất là khi có SAP EWM hoặc WMS bên thứ ba. Billing document không chứng minh giao hàng vật lý nếu hệ thống cho phép những biến thể quy trình khác. Với một delivery đã billing, yêu cầu đảo GI phải kiểm **billing cancellation và document flow** trước khi dùng chức năng reverse theo nghiệp vụ.

### 7.3. Ngoại lệ O2C

| Ngoại lệ | Hướng dẫn người dùng | Điều không nên làm |
|---|---|---|
| Customer **credit block** | Tra trạng thái và chuyển người có quyền credit release. | Tự thay credit limit, dùng user khác để bypass. |
| Delivery **pick short** | Xác minh hàng thực, quantity theo HU/batch; xử lý split/backorder/quantity adjustment đúng thiết kế. | Post GI lượng chưa nhặt/không có thực. |
| **Serial/batch/QM block** | Kiểm batch status, serial assignment, inspection decision và delivery item. | Thay batch không có xác nhận, dùng hàng ở QI/blocked stock trái quy định. |
| **EWM đã GI, ERP chưa update** | Tìm warehouse event, queue/message và ERP material document; lập ticket integration. | PGI thủ công lần hai ở ERP khi message gốc còn pending. |
| **Billing sai tax/price** | Dừng phát hành tiếp, truy pricing/tax, billing reference, xin quyết định cancel/rebill hoặc credit memo. | Sửa trực tiếp FI tax line để “khớp tổng” mà bỏ qua SD. |
| **Delivery đã billing nhưng cần reverse PGI** | Kiểm FI clearing/billing, thực hiện cancellation đúng chuỗi nếu được phép, rồi reversal GI. | VL09/ERP posting tùy ý mà bỏ qua billing/EWM. |

## 8. Hướng dẫn mẫu **sản xuất – xác nhận – nhập thành phẩm** (PP)

### 8.1. Bối cảnh giả định

Production order **PP-T01** cần sản xuất **50 EA** thành phẩm **FG-C** tại VN01. Mỗi thành phẩm cần **2 EA** linh kiện **RM-C** (BOM), không có scrap và chưa tính stock khác. Theo stock overview hiện có **90 EA RM-C** đúng SLoc/batch khả dụng.

~~~text
Nhu cầu linh kiện cho 50 FG-C = 50 × 2 = 100 EA RM-C
Available component stock     = 90 EA
Thiếu nguyên liệu              = 100 − 90 = 10 EA
Theo định mức 2 EA/FG, chỉ đủ linh kiện cho tối đa 45 EA
  (90 / 2 = 45), nếu không có nguồn khác và không đổi BOM/alternative.
~~~

**Lưu ý SAP:** xác định đủ nguyên liệu có thể phụ thuộc **MRP, availability check, reservations, substitution, BOM alternatives, stock quality, batch determination và backflush**. Việc order đã **Release** không tự chứng minh mọi component đã sẵn có hoặc có thể thực hiện đủ 50 EA ngay lập tức. Không dùng ca học này để quyết định đổi BOM thực tế.

### 8.2. Hướng dẫn SOP PP-CONF-04

| Điểm kiểm | Người dùng phải xác minh |
|---|---|
| **Trigger** | Operation đã thực hiện thực tế, có phiếu báo sản lượng và số giờ. |
| **Preconditions** | Production order đúng status, operation/routing, work center; component availability, batch và kết quả QM phù hợp. |
| **Action** | Xem order qua **CO03**, xác nhận operation/yield/scrap theo app **CO11N/CO15** hoặc Fiori equivalent trong các hệ thống hỗ trợ. |
| **Quantity control** | Chỉ ghi **yield đã thực sự đạt**, không tự confirm 50 EA nếu mới hoàn thành 45 EA. |
| **Integration control** | Nếu backflush/auto GR được bật, kiểm material movements như **261 (component GI)** và **101 (FG GR)** theo cấu hình. |
| **CO control** | Kiểm activity quantities, actual costs và cost object; confirmation không tự chứng minh FI/CO và stock đều đã post thành công. |
| **Post-check** | Order/operation status, confirmation document, material documents/stock, work center/CO actual, lỗi postprocessing nếu có. |
| **Exception** | Nếu goods movement bị lỗi hoặc đang pending, ghi confirmation ID và liên hệ PP/key user; tra **COGI/CO1P/COFC** ở những môi trường có chức năng đó. |

**Ví dụ kết quả hợp lệ:** người dùng thực hiện và xác nhận **45 EA**, linh kiện backflush **90 EA**, GR thành phẩm **45 EA** nếu auto GR được cấu hình và movements post thành công. Phần **5 EA** chưa hoàn tất không được tùy tiện xem như scrap; phải xử lý theo kết quả sản xuất và quyết định planning/process owner.

### 8.3. Ngoại lệ đặc thù PP

- **Thiếu linh kiện:** PP planner kiểm MRP, stock/quyết định cấp bù, không sửa định mức hoặc xác nhận yield ảo.
- **Hàng lỗi chất lượng:** QM kiểm inspection lot, usage decision/rework; không đưa thẳng batch vào unrestricted nếu chưa được cho phép.
- **Backflush GI không post:** xác minh confirmation record đã có hay chưa, goods movement overview và queue/postprocessing; **không chạy xác nhận lần hai** khi có nguy cơ tạo yield trùng.
- **Order bị TECO hoặc status cấm:** chuyển planner/process owner xem điều kiện cho phép mở lại/xử lý, không tự đổi status bằng quyền cao.
- **Xác nhận sai số lượng:** đánh giá **cancel confirmation (CO13)**, tác động GI/GR/CO và dữ liệu tiếp theo; không chỉ sửa một FI journal.

## 9. Hướng dẫn mẫu **FI: kiểm kỳ, chứng từ và đối chiếu khi thay đổi**

Một SOP FI cần bao gồm **posting date, document type, account determination, tax code, currency, approval và nguồn chứng từ**. Ví dụ nhân viên AP phát hiện **một accrual 1.200.000 VND** đã post sai cost center trong kỳ mở.

| Gate | Hướng dẫn |
|---|---|
| **F0 – Xác minh nguồn** | Tìm FI document gốc, fiscal year/company code, G/L/cost center, posting date và người phê duyệt. |
| **F1 – Trạng thái** | Document đã post hay parked? Có clearing, settlement hoặc FI downstream không? |
| **F2 – Đường xử lý** | Nếu có sai hạch toán cần điều chỉnh, chọn reversal/reposting hoặc cost reallocation **đúng nghiệp vụ**, theo FI/CO owner. |
| **F3 – Thực thi** | App reverse journal entries/FB08 chỉ khi phù hợp; kiểm reason/date/period và reference, không đảo document nguồn MM/SD bằng FI nếu cần cập nhật logistics. |
| **F4 – Hậu kiểm** | Original/reversal/correction documents, amount ở G/L/cost center, local/document currency và ảnh hưởng kỳ; chứng từ vẫn còn dấu vết. |

Một **FI reversal sang kỳ sau** có thể làm số ròng hai kỳ bằng 0 nhưng tháng gốc vẫn chứa bút toán. **SOP cuối kỳ** cần nói rõ được phép posting/reversal ở kỳ nào và ai có quyền giải quyết ngoại lệ. Không tự mở posting period hoặc backdate chỉ để số báo cáo “về 0” theo mong muốn.

### 9.1. Câu hỏi hậu kiểm liên phân hệ

| Nghiệp vụ | Bằng chứng phải đối chiếu | Tại sao không chỉ xem một màn hình? |
|---|---|---|
| **MM GR/IR** | PO history, GR/material document, invoice document, FI/GR-IR, stock | GR đúng lượng nhưng invoice/tax hoặc stock type vẫn sai. |
| **SD Billing/PGI** | Sales order, delivery, GI/material doc, billing, AR/revenue/VAT/COGS | Billing đã post không chứng minh PGI/stock nhất quán. |
| **PP Confirmation** | Order status, confirmation ID, goods movements 261/101, CO actual | Confirmation success nhưng backflush/GR có thể pending/error. |
| **FI Posting/Reversal** | Original + reversal, G/L line items, clearing, posting dates | Balance ròng có thể đúng mà open item/cost center/kỳ chưa đúng. |
| **Cutover Migration** | Legacy extract, staging/transform, SAP master/open items/stock, load log | Job success không chứng minh đủ và đúng dữ liệu. |

## 10. Hệ thống xử lý ngoại lệ: định nghĩa để người dùng biết khi nào dừng

### 10.1. Phân loại theo tác động, không chỉ theo nội dung thông báo

| Mã phân loại (mẫu) | Dấu hiệu | Mức xử lý mẫu | Ví dụ |
|---|---|---|---|
| **EX-BUS** – Business rule | Hệ thống hoặc policy không cho tiếp tục | Dừng bước, xin quyết định business owner | PO chưa release; customer credit block. |
| **EX-MD** – Master data | Thiếu/sai dữ liệu chủ | Dừng, gửi master data steward, kiểm propagation | Material thiếu plant view; vendor/payment data sai. |
| **EX-AUTH** – Authorization/SoD | Không có quyền hoặc workflow không khớp | Xin role/approval hợp lệ; không mượn user khác | AP clerk không được duyệt invoice của chính mình. |
| **EX-VAL** – Quantity/Value/Tax | Dữ liệu so tài liệu không khớp | Giữ chứng từ chưa post, đối chiếu và phê duyệt ngoại lệ | GR 95 EA nhưng invoice 100 EA. |
| **EX-PER** – Period/Cutoff | Kỳ đóng hoặc ngoài freeze window | Escalate FI/cutover manager | Posting date thuộc kỳ đã đóng. |
| **EX-INT** – Integration | Nguồn/đích lệch, queue/API lỗi | Xác minh posted/acknowledged theo event ID trước retry | EWM GI complete, ERP GI open. |
| **EX-TECH** – Application/timeout | UI timeout/dump hoặc app lỗi | Kiểm chứng từ đã post, log, sau đó tạo ticket | Người dùng không thấy số chứng từ sau khi Post. |
| **EX-DATA** – Migration/Reconciliation | Chênh opening balances/stock/open items | Giữ hold, kiểm legacy extract và mapping | SAP stock thiếu 10 EA sau load. |
| **EX-COMP** – Compliance | Thuế, hóa đơn điện tử, quy định pháp lý | Dừng, hỏi FI/tax/compliance | Hủy hóa đơn đã phát hành với khách. |

Đây là **bộ mã phân loại do bài học đề xuất**, không phải mã chuẩn trong SAP. Doanh nghiệp có thể dùng hệ thống ITSM/Cloud ALM với nhóm/priority khác. Mức ưu tiên phải dựa trên **ảnh hưởng thực tế tới vận hành, số lượng người dùng, an toàn dữ liệu và khả năng khôi phục**, không chỉ thông báo màu đỏ hay vàng.

### 10.2. “Stop, Hold, Proceed, Escalate” phải có điều kiện rõ

| Quyết định | Khi nào phù hợp | Ai có quyền |
|---|---|---|
| **Proceed** | Đầu vào và hậu kiểm cần thiết đã PASS, không có block, không có ngoại lệ chưa duyệt. | Vai trò thao tác được cấp quyền. |
| **Hold** | Có lệch dữ liệu/thiếu chứng từ nhưng chưa post; cần xác minh, có thể tiếp tục khi duyệt. | End user chủ động giữ, key user/process owner xử lý. |
| **Stop** | Có nguy cơ tạo stock ảo, duplicate FI, vượt quyền SoD, vi phạm freeze hoặc pháp lý. | End user phải dừng; owner quyết định việc khôi phục. |
| **Escalate** | Không thể xử lý trong SOP hoặc cần thay đổi cấu hình/data, quyền, tích hợp, legal. | Ticket tới đúng resolver group; process owner giữ trách nhiệm nghiệp vụ. |

**Không để “warning” có nghĩa mặc định là Proceed.** Một warning SAP có thể cho phép post về mặt kỹ thuật, nhưng policy doanh nghiệp vẫn yêu cầu phê duyệt.

### 10.3. Trình tự xử lý ngoại lệ tối thiểu

~~~mermaid
flowchart TD
    A["Phát hiện lỗi/ngoại lệ"] --> B["Lưu source data, screenshot, message, thời điểm"]
    B --> C{"Đã nhấn Post? Có thể đã tạo chứng từ?"}
    C -->|Chưa| D["Giữ Hold; không thay đổi input tùy ý"]
    C -->|Có/Không rõ| E["Tra document flow / material-FI document / message log"]
    D --> F{"Lỗi master/process hay integration/technical?"}
    E --> F
    F --> G["Tạo ticket, phân loại và gán process owner"]
    G --> H{"Có hướng dẫn được duyệt và đủ quyền?"}
    H -->|Có| I["Thực hiện correction/retry/reversal theo source app"]
    H -->|Không| J["Escalate, tạm dừng giao dịch liên quan"]
    I --> K["Đối chiếu chứng từ, quantity, FI/CO và trạng thái"]
    K --> L{"Re-test PASS?"}
    L -->|Có| M["Đóng ticket, cập nhật SOP/FAQ nếu cần"]
    L -->|Không| J
~~~

### 10.4. Sáu playbook ngắn cho ngoại lệ thường gặp

**EX-01 – Người dùng không có quyền**

- **Dấu hiệu:** Fiori tile không xuất hiện; giao dịch SAP báo authorization failure; workflow approval không tới người duyệt.
- **Kiểm:** user ID, role nghiệp vụ, system/client, app/transaction, bước nào cần quyền, message/time. Trong các môi trường SAP GUI phù hợp, bộ phận bảo mật có thể dùng **SU53** hoặc công cụ trace được cấp quyền; end user không tự yêu cầu SAP_ALL.
- **Xử lý:** yêu cầu role qua **access request được phê duyệt**, kiểm SoD và re-test với user thực. Trong khi chờ, chuyển công việc cho **backup role được ủy quyền** nếu quy trình cho phép; không chia sẻ mật khẩu.

**EX-02 – Posting date bị khóa**

- **Dấu hiệu:** không post được FI/material movement do kỳ đã đóng.
- **Kiểm:** posting date, company code, fiscal year/period, material management period nếu liên quan, thời điểm cutover/freeze.
- **Xử lý:** hỏi FI lead/cutover manager về việc dùng kỳ đang mở hoặc xử lý đúng quy trình. **Không tự backdate**, mở kỳ hoặc sửa hệ thống chỉ để qua lỗi.

**EX-03 – UI timeout sau khi nhấn Post**

- **Dấu hiệu:** màn hình treo, không hiện số chứng từ.
- **Kiểm:** document flow, material/FI/invoice document theo reference + timestamp + user; job/application log; tích hợp nếu có.
- **Xử lý:** nếu chứng từ **đã tồn tại**, lấy số và hậu kiểm, **không nhấn Post lại**. Nếu chắc chắn chưa ghi, xác minh với key user hoặc Basis rồi mới thao tác lại. Nếu không xác định được, giữ Hold và tạo ticket với correlation data.

**EX-04 – Stock không đủ dù có số tồn tổng**

- **Dấu hiệu:** delivery/production/transfer báo thiếu stock nhưng báo cáo tổng plant có hàng.
- **Kiểm:** material/plant/SLoc/batch, stock type (unrestricted, QI, blocked), reservations, HU/EWM, serial, special stock và ATP.
- **Xử lý:** hỏi warehouse/planner/QM về hàng có thể sử dụng. **Không coi QI hoặc blocked stock là unrestricted** và không tự chuyển stock type.

**EX-05 – Hóa đơn không khớp PO/GR**

- **Dấu hiệu:** invoice amount/quantity variance, tax code sai, invoice blocked.
- **Kiểm:** PO item, PO history, GR 101/102, invoice reference, vendor, tax base/code, tolerance settings, posting date.
- **Xử lý:** AP giữ invoice nếu chưa post; buyer xác minh giá/lượng/contract, FI xác minh thuế. Nếu đã post sai, dùng **invoice cancellation/subsequent debit-credit hoặc correction** hợp lệ, không sửa FI trực tiếp để bỏ MM invoice history.

**EX-06 – EWM/WMS đã hoàn tất nhưng ERP chưa cập nhật**

- **Dấu hiệu:** kho báo GI/GR posted, ERP còn delivery open hoặc chưa có material document.
- **Kiểm:** ERP delivery reference/item, warehouse delivery, GI/GR event ID, quantity net, **queue/IDoc/API**, document status và source timestamp.
- **Xử lý:** chuyển Integration/EWM + ERP Functional, phân biệt **message pending** với **message đã post nhưng acknowledgement lỗi**. Retry chỉ khi có bằng chứng đích chưa ghi hoặc cơ chế idempotent được phê duyệt; không làm GI/GR thủ công để “khớp nhanh”.

### 10.5. Mẫu ticket giúp hỗ trợ giải quyết ngay

~~~text
Incident ID / Type / Severity / Business impact:
SOP ID / Step / Effective version:
SAP system/client / Company code / Plant / User role:
Business transaction / Source document + item:
Material / Vendor/Customer / Quantity / Currency:
Time / Posting date / Cutover phase:
Expected behavior and control condition:
Actual result and exact message text/ID:
Has POST been clicked? Original document exists?:
Related material/FI/invoice/warehouse documents:
Integration correlation ID / Queue / Job log (nếu có):
Screenshots and log attachments:
Action already attempted (including retry/reversal):
Owner / Approver / Next safe action / Target response:
Retest evidence / Closure result:
~~~

**Người dùng không cần gửi mật khẩu, khóa truy cập hoặc dữ liệu cá nhân không cần thiết** trong screenshot/ticket. Ẩn thông tin nhạy cảm theo quy định bảo mật; lưu đường dẫn nội bộ phù hợp.

## 11. Cutover Runbook: đưa SOP mới vào hoạt động an toàn

### 11.1. Cấu trúc cổng kiểm soát cutover

| Cổng kiểm soát | Nội dung | Bằng chứng để đi tiếp | Người quyết định |
|---|---|---|---|
| **G0 – Scope/Change approved** | Đóng phạm vi thay đổi, quy trình/mapping, rủi ro, phương án truyền thông. | Change request, functional sign-off và change impact list. | Change manager/process owner. |
| **G1 – Test readiness** | DEV/QA đã test, regression/SIT/UAT cần thiết đạt, lỗi nghiêm trọng được xử lý. | Test run, defect tracker, UAT acceptance. | QA lead/business sponsor theo governance. |
| **G2 – Business readiness** | User/role, training, SOP đúng version, backup approver, support roster. | Training attendance, role test, SOP publication readiness. | Business/process owner. |
| **G3 – Technical/data readiness** | Transport, interface, jobs, master/open transactions, reconciliation đã chuẩn bị. | Transport/import logs, migration rehearsal, control totals, queue health. | Basis/Functional/data owner. |
| **G4 – Go/No-Go** | Xem mọi điều kiện chấp nhận và residual risks. | Bảng quyết định ký duyệt, known issues, contingency/rollback. | Nhóm có thẩm quyền Go/No-Go. |
| **G5 – Go-live validation** | Smoke test sau cutover, số liệu/chứng từ và tích hợp đúng. | Test transactions, document flow, stock/FI reconciliation, sign-off. | Business lead/cutover manager. |
| **G6 – Hypercare → BAU** | Vận hành ổn định, tài liệu và issue được chuyển chủ. | KPI, backlog, lessons learned, support handover. | Operations/support owner. |

Đây là **mã gate minh họa**, không phải ID chuẩn trong SAP Activate. Một dự án có thể định nghĩa thêm gate theo pháp nhân, plant, hệ thống kho, tháng kế toán hoặc quốc gia; quan trọng nhất là **điều kiện đo được và owner rõ ràng**.

### 11.2. Runbook theo mốc thời gian tương đối

| Mốc minh họa | Hoạt động | SOP liên quan | Output/check |
|---|---|---|---|
| **Trước freeze** | Chốt change scope, transport dependency và business approval; công bố SOP dự kiến. | Config/change SOP | CR, transport list, test evidence. |
| **Freeze được kích hoạt** | Thông báo nghiệp vụ được dừng/tiếp tục và hệ thống nào là system of record. | P2P/O2C/PP/FI freeze notice | Không phát sinh nguồn mới ngoài phạm vi hoặc có log ngoại lệ được duyệt. |
| **Chốt dữ liệu nguồn** | Lấy cuối kỳ dữ liệu chủ, tồn kho, open PO/SO, AR/AP, GR/IR, order/WIP theo design. | Data extraction & reconciliation | Source totals được ký chốt và timestamp. |
| **Load/transport theo trình tự** | Deploy được phê duyệt, chạy migration/integration, ghi log. | Basis/Functional/data runbook | Version/config, số record accepted/rejected, job status. |
| **Validation checkpoint** | So legacy vs SAP theo đơn vị, stock/category, FI balances, open items; smoke test. | Cutover validation SOP | Delta tính được, lỗi trong tolerance hoặc có quyết định. |
| **Go/No-Go decision** | Đánh giá các gate, contingency, khả năng vận hành. | Decision record | Biên bản ký và giờ mở hệ thống. |
| **Go-live** | Mở nghiệp vụ theo vai trò; phát hành SOP chính thức và thông báo support. | End-user SOP v2.0 | User truy cập, giao dịch đầu tiên và posting được xác nhận. |
| **Hypercare** | Theo dõi lỗi, training bổ sung, dữ liệu và backlog. | Incident/exception playbook | Dashboard và ticket có owner. |
| **BAU handover** | Bàn giao cho đội support thường xuyên. | Knowledge base + escalation | Runbook, SOP, ticket và trạng thái hệ thống được nhận bàn giao. |

**Cutover execution bắt đầu sau khi test chính đã hoàn tất và tiêu chí chấp nhận được thống nhất.** Thời điểm freeze/load/unfreeze phụ thuộc khối lượng dữ liệu và nhu cầu doanh nghiệp; không tự áp thời lượng một ngày hoặc cuối tuần cho mọi tổ chức.

### 11.3. Kiểm nguồn dữ liệu trước/sau migration

| Dữ liệu | Khóa và lượng cần so | Chênh thường gặp |
|---|---|---|
| **Material master** | Material + plant + SLoc/view/status, UoM, MRP/procurement/valuation | Mã bị trùng, plant view thiếu, sai base UoM. |
| **Business Partner (customer/vendor)** | BP/role + company code/sales/purchasing views, block, payment terms | Sai reconciliation account, tax data hoặc approval status. |
| **Inventory opening** | Material/plant/SLoc/batch/stock type, base UoM, value | Thiếu batch, QI vs unrestricted, valuation sai, stock trùng. |
| **PO/SO mở** | Source document/item mapping, open qty, price, delivery/invoice status | Đưa cả phần đã nhận/giao vào open quantity. |
| **AR/AP open items** | Business partner, company code, invoice ID, currency, posting/due date, amount, clearing | Import cả invoice đã thanh toán; chênh tỷ giá hoặc công nợ trùng. |
| **GR/IR** | PO/item và các GR–IR receipts, unbilled/unreceived amount | Đối chiếu thiếu invoice hoặc GR reversal. |
| **Production orders** | Order status, BOM/routing, component reservation, WIP và confirmations | Order đã hoàn thành vẫn nhập vào open list; thiếu WIP/số lượng. |
| **FI opening balances** | Company code, ledger, G/L, fiscal period, document/local currency | Tổng Nợ/Có cân nhưng một G/L hoặc partner/cost center sai. |

### 11.4. Tình huống số học migration giả định

**Ca độc lập:** cuối ngày chốt nguồn, kho ghi **1.250 EA** nguyên liệu **RM-MIG** theo một plant/SLoc/batch/stock type; sau khi load, SAP hiện **1.240 EA** đúng cùng khóa. Không có giao dịch hợp lệ phát sinh sau cutoff.

~~~text
Legacy closing quantity   = 1.250 EA
SAP opening quantity      = 1.240 EA
Delta = SAP − Legacy      = 1.240 − 1.250 = −10 EA

Tỷ lệ lệch trên nguồn     = |−10| / 1.250 × 100% = 0,8%
~~~

**Kỳ vọng:** bước inventory reconciliation **FAIL** nếu acceptance criteria yêu cầu **0 EA chênh**. Kiểm file extract, chuyển đổi UoM, dòng load bị từ chối, batch/stock type và file version. **Không tự post inventory adjustment +10 EA để ép khớp**, vì stock thực tế cần được xác minh; nếu xác nhận có thiếu file load phải thực hiện **approved corrective load/posting** với audit trail. Nếu nguồn cuối kỳ có giao dịch bổ sung hợp lệ, cần giải thích delta theo cutoff thay vì gọi là lỗi.

### 11.5. Ví dụ open AR/AP và FI

Giả định legacy AR open items của customer **C-MIG** trong VND có tổng **300.000.000 VND**, nhưng báo cáo SAP sau load là **299.700.000 VND**, cùng điều kiện cutoff. **Delta = −300.000 VND**. Số tổng có thể chưa đủ: một hóa đơn thiếu **300.000**, hoặc hai lỗi đối ứng dương/âm. Phải so **invoice reference, due date, company code, currency và clearing status** từng item, sau đó so G/L reconciliation account.

Một **trial balance FI bằng 0** vẫn có thể chứa **AR sai và AP sai bù nhau**. Cutover gate yêu cầu **chất lượng dữ liệu theo từng phân hệ và control totals**, không chỉ FI tổng.

### 11.6. Khi nào rollback, khi nào dùng compensating transaction?

Phải phân biệt:

- **Technical rollback trước go-live:** có thể khôi phục snapshot/backup hoặc triển khai lại config/data khi vẫn kiểm soát được cửa sổ cutover, nếu kế hoạch phục hồi và giới hạn thời gian cho phép.
- **Business compensation sau khi vận hành đã phát sinh giao dịch thật:** không thể tùy ý “restore toàn bộ hệ thống” mà bỏ mất SO/PO/GR/GI/invoice/payment đã được post. Có thể cần **reverse/cancel/repost theo ứng dụng nguồn**, batch correction, data fix được duyệt và đối chiếu liên hệ thống.
- **Forward fix:** khi rollback không an toàn/không khả thi, dùng một thay đổi được phê duyệt để sửa lỗi và kiểm lại downstream, với ticket/traceability.
- **No-Go:** nếu chưa đạt tiêu chí bắt buộc và rủi ro vượt ngưỡng chấp nhận, chủ dự án có thể quyết định **không mở hệ thống**; không ép người dùng tiếp tục chỉ vì lịch đã công bố.

**Rollback plan không phải danh sách câu lệnh kỹ thuật chung.** Nó cần nêu *điểm có thể quay lại*, **dữ liệu sẽ bị mất/không mất**, hệ thống nào là source of truth, phương án bảo toàn giao dịch thực, trình tự phục hồi và người có quyền kích hoạt.

## 12. Mẫu quyết định Go/No-Go: điều kiện đo được, không dựa trên cảm tính

Kế hoạch cutover phải định nghĩa **acceptance criteria** trước khi triển khai, được process owner/sponsor phê duyệt. Các ngưỡng dưới đây là **giả định minh họa**, phải sửa cho phù hợp rủi ro, chính sách chốt sổ và loại hệ thống:

| Tiêu chí | Ngưỡng giả định của một dự án | Bằng chứng | Nếu không đạt |
|---|---|---|---|
| **Critical UAT** | 100% kịch bản nghiệp vụ critical PASS; lỗi severity 1 chưa giải quyết = 0 | Test execution, defect tracker và sign-off | No-Go hoặc phê duyệt ngoại lệ ở cấp có thẩm quyền theo policy. |
| **Role readiness** | 100% vai trò vận hành trọng yếu có user/role và backup hợp lệ | Login test/authorization trace và SoD check | Hold nghiệp vụ liên quan cho đến khi có người thực hiện hợp lệ. |
| **SOP/training readiness** | 100% critical SOP xuất bản đúng phiên bản, user được đào tạo/đánh giá | SOP version, attendance, knowledge check | Bổ sung đào tạo và kiểm readiness, không tự xác nhận thay user. |
| **Inventory opening** | 0 EA chênh ở item/batch/stock type thuộc critical scope | Legacy vs SAP stock by key | No-Go/hold quy trình theo ảnh hưởng; điều tra delta. |
| **AR/AP open items** | 0 chênh ở các hóa đơn thuộc phạm vi bắt buộc đối chiếu | Invoice-level reconciliation, FI G/L balances | Hold nếu có chênh ảnh hưởng collection/payment. |
| **Master-data completeness** | 100% customer/material/vendor critical có đủ views/roles | Mapping và load reconciliation | Chặn luồng có master thiếu; bổ sung theo quyền. |
| **Interface readiness** | Không còn queue lỗi nghiêm trọng thuộc luồng critical | Integration log, end-to-end smoke test | Hold giao dịch hoặc No-Go theo quyết định. |
| **Recovery & support** | Contingency được diễn tập, support roster/approver đã xác nhận | Runbook, contact tree, escalation drill | Không mở luồng thiếu phương án ứng cứu. |

**Đừng đưa một “tỷ lệ chấp nhận mặc định” của SAP vào quy trình nếu dự án chưa phê duyệt.** Mỗi gate có thể là **mandatory** hoặc **waivable**, nhưng waiver cần ghi **rủi ro, business impact, owner, thời hạn xử lý và người có quyền phê duyệt**. Nếu liên quan pháp lý, SoD hoặc chứng từ tài chính, waiver có thể không được phép.

### 12.1. Go/No-Go Decision Record

~~~text
Project / Release / SAP System:
Cutover window / go-live target:
Change scope / Transport list / Configuration baseline:
Critical processes and users:
UAT / Regression results / Open critical defects:
Legacy freeze confirmation / Source-of-truth statement:
Data load status / Control totals / Reconciliation sign-offs:
Interface and batch job status:
Business role and SOP/training readiness:
Open exceptions and risk treatment:
Rollback / Forward-fix / Fallback owner:
Decision: GO / CONDITIONAL GO / NO-GO:
Approvers / Timestamp / Conditions:
Next checkpoint and communication owner:
~~~

**Conditional GO** chỉ là trạng thái quản trị dự án nếu được governance định nghĩa; không mặc định cho phép bỏ qua một điều kiện bảo vệ dữ liệu, an toàn, thuế hoặc phân quyền.

## 13. Hypercare: biến SOP thành công cụ xử lý sự cố thực tế

### 13.1. Vai trò của hypercare

**Hypercare** là giai đoạn hỗ trợ tăng cường ngay sau go-live để ổn định các quy trình, xử lý sự cố và chuyển giao kiến thức cho đội **business-as-usual (BAU)**. Không dùng hypercare để đưa **tính năng mới hoặc thay đổi phạm vi lớn chưa phê duyệt** vào môi trường sản xuất; các yêu cầu đó phải qua change management.

Một vòng hỗ trợ phù hợp:

~~~text
End user phát hiện vấn đề
  → tra SOP/FAQ và xác nhận preconditions
  → kiểm có chứng từ đã post hay chưa
  → tạo ticket theo mẫu; đánh giá business impact
  → key user triage
  → Functional/Basis/Integration xử lý theo owner
  → process owner phê duyệt điều chỉnh nếu cần
  → người dùng xác nhận re-test bằng chứng từ thật/QA phù hợp
  → support đóng ticket và cập nhật SOP/FAQ
~~~

### 13.2. Hypercare dashboard tối thiểu

| Chỉ số | Định nghĩa cần thống nhất | Quyết định có thể hỗ trợ |
|---|---|---|
| **Critical open incidents** | Số ticket nghiệp vụ mức cao chưa có phương án an toàn | Nên hạn chế/stop quy trình nào? |
| **Incident age vs SLA** | Thời gian từ phát hiện đến triage/resolve theo priority | Cần tăng nguồn lực/escalate tới ai? |
| **Duplicate-posting risk** | Các retry/reverse chưa xác định chứng từ đích | Dừng action nào để bảo toàn sổ sách? |
| **Migration reconciliation** | Số item có delta khác 0 theo material/FI/open items | Mở luồng nào an toàn và hold luồng nào? |
| **Integration queue backlog** | Số và tuổi queue/message lỗi, phân theo chiều | ERP/WMS đã nhất quán chưa? |
| **SOP adoption** | User trained, SOP version accessed, lỗi thao tác lặp | Cần training lại bước nào? |
| **First-transaction success** | Các giao dịch đầu tiên sau mở hệ thống có downstream posting/flow đầy đủ | Có thể mở rộng rollout sang đơn vị/kho khác không? |
| **Workaround debt** | Ngoại lệ đã tạm chấp nhận, hạn xử lý và owner | Đủ điều kiện kết thúc hypercare/BAU chưa? |

Không chỉ đếm “ticket đã đóng”; cần xem **cùng lỗi có tái phát ở nhiều người**, stock/FI có bị lệch sau workaround và SOP có thiếu control gate không.

### 13.3. Bàn giao sang BAU

Trước khi đóng hypercare, bàn giao:

1. **SOP và process flows bản có hiệu lực**, version, owner, user role, FAQ, ngoại lệ được phê duyệt.
2. **Configuration baseline**, danh mục change requests, transport/deployment references, integration landscape và thông tin support owner.
3. **Danh sách ticket còn mở** (tình trạng, mức nghiêm trọng, giải pháp tạm, kế hoạch khắc phục và phê duyệt).
4. **Reconciliation reports**, known risks, lần chạy job/queue, operational monitoring và lịch đóng kỳ.
5. **Đào tạo và trợ giúp**: knowledge check, training records, backup approver, onboarding người mới.
6. **Quy trình thay đổi tiếp theo**: ai phê duyệt khi muốn cập nhật SOP, role, tax/account mapping hoặc transport mới.

**Mục tiêu:** nhóm hỗ trợ BAU có thể tiếp nhận và xử lý theo quy trình mà **không phụ thuộc vào một cá nhân triển khai duy nhất**.

## 14. Cách viết tài liệu dễ dùng cho người không chuyên SAP

### 14.1. Cấu trúc một trang “Quick Reference”

Một trang hướng dẫn gọn cho từng bước trọng yếu nên có:

~~~text
TÊN QUY TRÌNH: [P2P – Nhập kho theo PO]
ROLE: [Goods Receipt Operator]   SOP VERSION: [2.0]
KHI NÀO DÙNG: [Hàng đã đến, PO hợp lệ]
PHẢI CÓ: [PO number/item, phiếu đếm, plant, SLoc, batch]

TRƯỚC KHI NHẤN POST:
  [ ] PO/plant/material/batch đúng?
  [ ] Số lượng nhập = số đếm thực tế?
  [ ] Kỳ mở và stock/QM rule phù hợp?
  [ ] Không có block/ngoại lệ chưa duyệt?

THỰC HIỆN:
  1. [App/transaction theo release]
  2. [Chọn chứng từ nguồn + item]
  3. [Nhập quantity, posting date, storage location, batch]
  4. [Kiểm dữ liệu rồi Post nếu được phép]

SAU KHI POST:
  [ ] Lưu material document và fiscal year
  [ ] PO history/stock khớp?
  [ ] Có FI material posting/QM lot liên quan cần kiểm?

NẾU KHÔNG ĐẠT:
  [STOP/HOLD hoặc contact nhóm nào theo EX-ID]
  [Không nhấn lại Post nếu chưa xác định chứng từ tồn tại]

EVIDENCE/TICKET: [Số chứng từ, ảnh phù hợp, time, error message]
~~~

Đây là **mẫu khung**, người viết phải điền giá trị, ứng dụng và quy tắc thực tế trước khi phát hành cho user. Nội dung dài hơn về lý do cấu hình, chi tiết tax/tolerance nằm ở SOP chính và functional design.

### 14.2. Kỹ thuật diễn đạt trong giao diện nhiều phiên bản

Nên ghi **ý định nghiệp vụ trước, mã thao tác sau**:

- Tốt: **“Post Goods Receipt for Purchase Order”** – dùng ứng dụng GR của đơn vị (SAP GUI MIGO ở hệ thống có hỗ trợ; Fiori tương ứng ở hệ thống Cloud).
- Tránh: **“Bấm MIGO”** mà không biết user dùng Public Cloud hoặc không có quyền MIGO.
- Tốt: **“Kiểm PO history và material document sau GR”**, giúp user biết outcome phải nhìn.
- Tránh: **“Save thành công là xong”**, vì Save có thể chỉ tạo draft hoặc chưa cập nhật downstream.

Ảnh chụp giao diện cần **version, hệ thống/app, role, chú thích trường cần kiểm**, không dùng screenshot có thông tin mật/nhạy cảm. Nếu app được nâng cấp, rà lại ảnh và bước thao tác nhưng giữ nguyên **business control** nếu yêu cầu không đổi.

### 14.3. Biến một control thành câu hỏi người dùng tự trả lời

| Control logic | Câu hỏi dễ hiểu cho end user | Bằng chứng |
|---|---|---|
| Supplier invoice phải match đúng nghiệp vụ | “Invoice đang ghi số lượng/đơn giá cho hàng nào, đã GR bao nhiêu?” | PO history + invoice item. |
| PGI chỉ khi giao hàng sẵn sàng | “Từng batch/serial đã pick đủ và được phép xuất chưa?” | Delivery picking/quality/GI status. |
| Chứng từ chưa được post trùng | “Số chứng từ đã được tạo từ lần trước chưa?” | Document flow + timestamp/reference. |
| FI không được post vào kỳ đóng | “Ngày hạch toán có thuộc kỳ đơn vị được phép ghi sổ không?” | Posting date + period status. |
| Cutover data phải đủ | “Số liệu SAP mới có khớp nguồn đã ký chốt theo item không?” | Control totals và reconciliation sign-off. |

## 15. Kiểm thử chính tài liệu hướng dẫn trước khi phát hành

Một tài liệu có thể đúng tiếng Việt và đẹp nhưng **không thực thi được**. Trong **UAT/training rehearsal**, cho người dùng thuộc đúng vai trò dùng SOP để hoàn thành một case mà **không nhờ tác giả gợi ý**.

| Phép thử SOP | Điều kiện PASS |
|---|---|
| **Đúng vai trò** | User thực có thể vào app và các quyền liên quan; phê duyệt đúng người. |
| **Đủ dữ liệu đầu vào** | Không cần tự đoán plant, SLoc, tax code, quantity hoặc mapping. |
| **Đúng đường đi** | Người dùng biết bắt đầu ở chứng từ nào, thực hiện ở hệ nào, kết thúc ở chứng từ nào. |
| **Rõ control gate** | User chủ động dừng khi gặp một điều kiện FAIL, không làm theo hướng dẫn “cứ Post”. |
| **Rõ kết quả** | Có bằng chứng số chứng từ và trạng thái, không chỉ màn hình thông báo. |
| **Xử lý exception** | Gặp warning/error, user biết **Hold/Stop/Escalate** và ticket cần cung cấp gì. |
| **Đối chiếu liên phân hệ** | Source và downstream MM/SD/PP/FI/CO được kiểm đúng phạm vi. |
| **Không tạo posting trùng** | Retry sau timeout chỉ khi xác minh giao dịch đầu chưa được post. |
| **Tài liệu phiên bản đúng** | SOP có hiệu lực khớp configuration release và app/role của hệ thống QA/PRD. |
| **Kết thúc an toàn** | Có người phê duyệt step nếu bắt buộc; lỗi còn mở được ghi nhận, không tự đóng giả. |

Theo SAP Learning, **SAP Cloud ALM** hỗ trợ test cases, test plans, test execution, defect tracking và traceability; test có thể gắn với process activities. Khi doanh nghiệp không dùng Cloud ALM, vẫn phải có cách ghi **expected/actual, tester, evidence, defect ID và retest** tương đương.

## 16. Bộ kiểm thử UAT cho hướng dẫn người dùng và cutover

Tất cả ca dưới đây là **những ca độc lập**, trừ khi một nhóm test nêu rõ quan hệ trước–sau của cùng chứng từ. Chạy trong **DEV/QA/training** với test user theo role, không tự đưa số liệu giả định vào production.

| ID | Tình huống / input | Kiểm soát và expected result | Bằng chứng |
|---|---|---|---|
| **U01 – User đúng vai trò** | Goods Receipt Operator login đúng client, được đào tạo | Mở app GR và chỉ thấy chức năng được cấp; không có quyền tự thay approval. | User role, app, login test và access matrix. |
| **U02 – User thiếu quyền** | AP user không có quyền post inventory movement | Bị chặn theo policy; hướng dẫn ticket/access request, không chia sẻ tài khoản. | Message/trace qua security owner, ticket. |
| **U03 – PO đã release** | PO 100 EA, thực nhận 95 EA | Post **95 EA**, stock/QM và PO history đúng; còn 5 EA open nếu áp rule. | PO item, material document, stock, posting date. |
| **U04 – PO chưa release** | PO chưa qua workflow approval | SOP yêu cầu Hold/Stop; không tạo GR trái policy. | PO status, warning/error hoặc dấu vết hold thủ công. |
| **U05 – PO overdelivery** | Giao 105 EA khi order 100 EA | Kiểm tolerance, chỉ nhận vượt khi business rule/approval cho phép. | PO item, biên bản nhận và quyết định owner. |
| **U06 – GR sai plant/SLoc** | Chọn VN02 thay VN01 trong dữ liệu test | Pre-post checklist phát hiện và sửa trước Post; nếu đã Post phải theo MM correction có kiểm soát. | Form đầu vào, material document và reversal nếu có. |
| **U07 – QM inspection stock** | Material active QM tại GR | GR vào đúng stock type; SOP không chỉ dẫn dùng QI stock như unrestricted. | Inspection lot, stock overview, UD status. |
| **U08 – Invoice match** | Invoice cho 95 EA × 80.000, VAT giả định 10% | Net 7.600.000, VAT 760.000, gross 8.360.000 VND; FI/GRIR/AP đúng khi đủ điều kiện. | Invoice, PO history, FI posting. |
| **U09 – Invoice sai quantity** | Invoice 100 EA nhưng GR 95 EA | Kiểm matching/tolerance; xử lý block/approval đúng, không GR giả 5 EA. | MIRO/app log, PO history và ticket. |
| **U10 – Duplicate supplier invoice** | Nhập lại invoice reference đã post | Kiểm duplicate rule và document history; không post thêm khi không hợp lệ. | Invoice number, vendor, FI/PO history. |
| **U11 – Sales order hợp lệ** | SO 40 EA, vật tư FG-B | Customer, material, price, tax và ngày đúng; SOP bắt đầu từ SO. | SO item/conditions. |
| **U12 – Stock thiếu khi giao** | 40 EA order, 38 EA available | Không PGI 40; Hold hoặc partial delivery 38 theo phê duyệt, 2 open. | ATP/stock, approval, delivery quantity. |
| **U13 – Partial delivery billing** | Delivery/PGI 38 EA × 250.000 VND | Nếu bill 38 và thuế 10%, net 9.500.000, VAT 950.000, gross 10.450.000. | GI material doc, billing, FI, SO open qty. |
| **U14 – Credit block** | Customer không được giao do credit status | Bị chặn; hướng dẫn đúng approver/credit release; không dùng workaround trái policy. | Credit status, workflow và ticket. |
| **U15 – Warehouse GI pending ERP** | WMS đã GI nhưng ERP còn open | Xác minh event/message và ERP material doc trước retry; không PGI tay. | Delivery flow, warehouse event ID, queue. |
| **U16 – Production component shortage** | PP order 50 EA, RM 90 EA, BOM 2/FG | Báo thiếu 10 EA RM; không confirm 50 thành phẩm khi chỉ làm 45 EA. | Order, availability, confirmation/yield. |
| **U17 – Production backflush** | Confirm 45 EA thật, auto GI/GR đã bật | Kiểm 261 component 90 EA, 101 FG 45 EA **nếu đã post**; nếu pending phải tạo ticket. | Confirmation ID, goods movement overview/CO. |
| **U18 – PP goods movement lỗi** | Confirmation successful nhưng 261 chưa post | Không chạy confirmation lần hai; tra COGI/queue/log. | Confirmation + lỗi material movement. |
| **U19 – FI kỳ đóng** | Người dùng chọn posting date vào kỳ đã khóa | Không backdate/khai thông kỳ trái quyền; chuyển FI lead. | SAP message, posting period và ticket. |
| **U20 – Giao dịch timeout** | Nhấn Post, UI treo, không có số doc | SOP hướng dẫn tìm chứng từ đã tạo trước retry; không có duplicate. | Timestamp, source reference, doc search/log. |
| **U21 – Cutover legacy stock match** | Legacy 1.250 EA, SAP 1.250 EA cùng stock key | Delta 0 EA, PASS với control totals và source sign-off. | Legacy extract, load log, SAP stock. |
| **U22 – Cutover stock mismatch** | Legacy 1.250 EA, SAP 1.240 EA | Delta −10 EA, FAIL theo giả định ngưỡng 0; không inventory adjustment bừa. | Báo cáo sai lệch, file/mapping/item log. |
| **U23 – AR migration mismatch** | Legacy 300.000.000, SAP 299.700.000 VND | Delta −300.000; truy invoice-level và FI, giữ Hold nếu critical. | AR line items, reconciliation ledger. |
| **U24 – Transport chưa đủ** | SOP v2 yêu cầu field/config chưa deploy | G3 Fail; không mở SOP mới hay đào tạo theo giao diện chưa tồn tại. | Transport status, QA/PRD comparison, change record. |
| **U25 – Role chưa sẵn sàng** | Người duyệt mua hàng vắng và không có backup | G2 Fail; phân công backup/approval hợp lệ trước Go. | Role test, approval workflow, RACI. |
| **U26 – Queue lỗi trước Go** | Interface EWM→ERP chưa hoàn tất GI/GR smoke test | G3/G4 giữ Hold/No-Go theo criticality; lưu ID và remediation. | Queue/log, source/target material docs. |
| **U27 – Negative test bị chặn đúng** | User thiếu control precondition nhưng thử tiếp | Hệ thống hoặc SOP phải đưa tới Stop/Hold; negative PASS khi chặn đúng. | Test evidence và thông báo. |
| **U28 – Escalation drill** | Không tìm được root cause FI after Post | User tạo ticket đúng ID, queue owner xử lý, business owner quyết định; không bị mất dữ liệu. | Ticket timeline và owner/approval. |
| **U29 – SOP revision** | Thay đổi tax code/pricing đã được phê duyệt | SOP đúng version, effective date; chỉ bản có hiệu lực được dùng. | Change CR, training, UAT & doc version. |
| **U30 – Hypercare handover** | Hết giai đoạn hỗ trợ tăng cường | Backlog còn mở có owner/plan, SOP/FAQ cập nhật, đội BAU tiếp nhận. | Handover checklist và sign-off. |

### 16.1. Phân biệt PASS của test và quyết định Go/No-Go

- **UAT PASS** nghĩa là **expected behavior** được chứng minh bằng dữ liệu/ảnh/log, kể cả ca âm **đúng khi bị chặn**. Một SOP chưa được người dùng thực hiện thành công không được xem là PASS chỉ vì Functional đã viết đủ bước.
- **Go/No-Go** dựa trên tổng hợp **nhiều gate và business risk**. Một ca UAT nhẹ FAIL không đương nhiên tạo No-Go nếu policy có waiver được duyệt; ngược lại một critical failure có thể khiến No-Go dù tỷ lệ PASS chung rất cao.
- **Issue closure** là bước sau khi đã có **fix, retest và sign-off**. Đừng đóng ticket vì có workaround tạm nếu còn open risk mà process owner chưa chấp thuận.

### 16.2. Mẫu execution record

~~~text
Test ID / Related SOP ID / Change Request:
SAP release, system, client and cutover wave:
Business process / Plant / Company code / User role:
Source document and item / Master data reference:
Entry criteria / Preconditions verified:
Action performed / App or transaction:
Expected SAP business outcome:
Actual document IDs / Fiscal year / Status:
Expected vs actual quantity, value, currency, tax:
Related inventory, FI/CO, workflow, integration evidence:
Control gate decision: PROCEED / HOLD / STOP / ESCALATE:
Error message / Incident ID / Owner:
Screenshot/export/log references:
Tester / Business approver / Timestamp:
Result: PASS / FAIL / BLOCKED-AS-EXPECTED:
Retest and sign-off:
~~~

## 17. Bài thực hành tổng hợp: cutover, kiểm tồn và giao hàng sau go-live

### 17.1. Đề bài

Tập đoàn chuyển một kho thành phẩm sang SAP mới theo một đợt cutover giả định. Quy tắc nghiệm thu **đã được process owner duyệt**: tồn đầu kỳ của vật tư trọng yếu phải **khớp tuyệt đối theo material/plant/SLoc/batch/stock type** trước khi mở nghiệp vụ outbound. SAP mới kết nối một hệ thống **EWM phân tán**; kho nắm quyền post GI và ERP nhận xác nhận qua giao tiếp bất đồng bộ.

Giả sử cùng vật tư **FG-X**, plant **VN01**, SLoc **FG01**, stock type **unrestricted**, một batch **B-01**, đơn vị **EA**, không có giao dịch xen giữa các mốc dưới đây:

| Dữ kiện | Giá trị |
|---|---|
| Tồn legacy đã khóa số và ký duyệt | **250 EA** |
| Tồn SAP sau lần load đầu | **245 EA** |
| Giá trị đơn vị dùng để kiểm soát tồn giả định | **120.000 VND/EA** |
| Sales order đầu tiên sau go-live | **60 EA** |
| Giá bán chưa thuế | **150.000 VND/EA** |
| VAT đầu ra giả định | **10%** |
| Điều kiện No-Go | Bất kỳ chênh tồn bắt buộc chưa xử lý tại item này → **không mở outbound** |

Sau khi đội migration điều tra, phát hiện **một dòng nguồn 5 EA không được load** do lỗi mapping batch. Business owner xác nhận hàng thực có đủ **250 EA**, duyệt **corrective load theo runbook**, và báo cáo SAP sau khắc phục đạt đúng 250 EA cùng stock key. Sau đó một outbound delivery 60 EA được tạo và EWM thực hiện GI đúng **60 EA**. Tại mốc **T1**, ERP chưa có material document PGI vì queue confirmation đang lỗi; sau khi integration xử lý an toàn đúng event, ERP nhận đủ 60 EA tại mốc **T2**.

**Câu hỏi:**

1. Tính delta tồn sau lần load đầu và giá trị chênh theo đơn giá giả định. Tại sao tại thời điểm này người dùng không được phép PGI 60 EA dù SAP có 245 EA?
2. Viết quyết định control gate và người cần phê duyệt để xử lý dòng 5 EA. Có được dùng movement điều chỉnh tồn thủ công chỉ để “khớp” không?
3. Sau khi corrective load được duyệt và trước GI, số tồn đúng là bao nhiêu? Lập một dòng bằng chứng phải lưu.
4. Tính net billing, VAT giả định và gross AR cho delivery 60 EA.
5. Tại **T1**, EWM đã GI 60 EA nhưng ERP chưa có material document PGI: số tồn ERP còn báo bao nhiêu và EWM còn bao nhiêu nếu không có movement khác? Cần xử lý ngoại lệ nào? Có nên PGI lại bằng tay trên ERP không?
6. Tại **T2**, sau khi ERP nhận xác nhận và post thành công, tồn ERP ròng dự kiến bằng bao nhiêu? Nêu các chứng từ cần kiểm trước khi đóng ticket.

### 17.2. Tự đối chiếu và giải thích

**Câu 1 – Cutover delta:**

~~~text
Legacy closing stock = 250 EA
SAP first load       = 245 EA
Delta SAP − Legacy   = 245 − 250 = −5 EA
Giá trị thiếu giả định = 5 × 120.000 = 600.000 VND
~~~

**Giữ No-Go/Hold outbound** vì acceptance criteria yêu cầu **0 EA chênh** tại material/batch trọng yếu. SAP có 245 EA không phải bằng chứng rằng 245 EA đã được migration đúng, và giao dịch tiếp theo có thể che lỗi nguồn. Người dùng không được tự override gate.

**Câu 2 – Đường xử lý:** migration/data owner xác định batch mapping làm mất 5 EA, warehouse owner xác nhận hàng thật, FI/valuation owner kiểm giá trị nếu có, process owner/cutover manager duyệt **corrective load**. Phải lưu source row, mapping fix, load job ID, reconciliation trước/sau và decision. Không tự post +5 EA để ép số nếu đó không phải nghiệp vụ điều chỉnh tồn được phê duyệt.

**Câu 3 – Sau correction:**

~~~text
SAP stock trước correction = 245 EA
Corrective load hợp lệ     =  +5 EA
SAP stock sau correction   = 250 EA
Delta sau correction       = 250 − 250 = 0 EA
~~~

Bằng chứng: cùng material FG-X/plant VN01/SLoc FG01/batch B-01/stock unrestricted, số 250 EA từ legacy approved extract và SAP stock overview tại cùng cutoff, run ID và chữ ký owner.

**Câu 4 – Billing 60 EA:**

~~~text
Net sales   = 60 × 150.000 = 9.000.000 VND
Output VAT  = 9.000.000 × 10% = 900.000 VND
Gross AR    = 9.000.000 + 900.000 = 9.900.000 VND
~~~

**Lưu ý:** các giá trị hóa đơn là kỳ vọng sau khi billing đúng quy trình. Ở thời điểm kho mới GI và ERP chưa PGI, **không tự coi invoice đã post**. Cần kiểm pricing/billing document, tax date và FI journal khi billing thật sự được tạo.

**Câu 5 – T1 khi confirmation chưa sang ERP:**

~~~text
SAP ERP IM stock reported (chưa PGI) = 250 EA
EWM stock sau kho GI 60 EA           = 250 − 60 = 190 EA
Delta ERP − EWM tại cùng event scope = +60 EA
~~~

Đây là **integration pending/mismatch**, không phải lệnh yêu cầu nhập/xuất thêm 60 EA. Tra EWM GI event, delivery/warehouse document reference, queue ID và ERP material document theo cùng thời điểm. **Không PGI lại bằng tay trên ERP** khi confirmation có thể được xử lý sau, vì dễ tạo xuất kho gấp đôi.

**Câu 6 – T2 sau khi message được xử lý:**

~~~text
ERP stock sau PGI = 250 − 60 = 190 EA
EWM stock         = 190 EA
Delta ERP − EWM  = 0 EA
~~~

Để đóng issue, kiểm **sales order → outbound delivery → EWM GI event → ERP material document PGI → stock/COGS**; thêm billing/FI AR/revenue/VAT khi nghiệp vụ billing được thực hiện. Ticket phải có original message ID, queue log trước/sau, người xử lý và bằng chứng không có duplicate movement.

### 17.3. Hai biến thể để rèn tư duy

1. **Nếu legacy source được điều chỉnh xuống 245 EA sau khi đã có kiểm đếm mới**, acceptance criteria vẫn yêu cầu **nguồn và SAP cùng được xác nhận**. Không tự chọn bên có số thấp hơn; phải làm rõ cutoff, stock type và phê duyệt thay source of truth.
2. **Nếu EWM GI 60 EA nhưng ERP đã post 60 EA và chỉ acknowledgement bị mất**, retry không được tạo thêm GI. Phải xác minh material document **đã có**, tính idempotency và hướng xử lý log/acknowledgement thay vì post lại nghiệp vụ.

## 18. Checklist hoàn thành hướng dẫn và vận hành

| Nội dung | Kiểm tra cuối cùng |
|---|---|
| **Process narrative** | Người dùng biết từ đầu vào nào tới chứng từ cuối nào, ai chịu trách nhiệm từng bước. |
| **Control gates** | Đã ghi điều kiện trước Post, các chặn policy, vai trò approver và trường hợp bắt buộc Stop. |
| **SAP transaction/app** | Tên ứng dụng phù hợp release/role; không chỉ liệt kê mã T-code của một landscape. |
| **Cross-module post-check** | MM/SD/PP/FI/CO/QM/EWM được đối chiếu tại các điểm phát sinh chứng từ, stock và bút toán. |
| **Exception handling** | Có error classification, hướng xử lý đầu tiên, owner, không retry/reverse tùy tiện. |
| **Change control** | SOP được versioned, có effective date/CR, approved và khớp configuration. |
| **Cutover readiness** | Freeze, migration, reconcile, transport, role, UAT, Go/No-Go và contingency có bằng chứng. |
| **Training** | User thật thử theo hướng dẫn và tự xử lý một ca negative được kiểm soát. |
| **Hypercare** | Ticket template, severity/escalation, support roster, backlog và kế hoạch BAU handover. |
| **Audit** | Mọi thay đổi/ngoại lệ có chứng từ, người duyệt, ngày và trước/sau đo được. |

## 19. Ghi nhớ để hướng dẫn người dùng đúng nghiệp vụ

- **Một SOP hữu ích** luôn trả lời: *Khi nào – Ai – Điều kiện gì – Làm gì – Kiểm gì – Ngoại lệ làm sao?*
- **Nút Post không phải kết quả cuối:** phải có document ID và downstream status/quantity/FI check phù hợp.
- **Tài liệu theo role** tốt hơn một bản cấu hình kỹ thuật dài cho mọi nhân viên; phần cấu hình và root cause chuyên sâu thuộc functional runbook.
- **Điều kiện kiểm soát** có thể là SAP validation hoặc business approval ngoài hệ thống; ghi rõ loại và người chịu trách nhiệm.
- **Stop/Hold** là hành vi đúng khi thiếu quyền, sai master, lệch stock/công nợ, kỳ đã khóa hoặc chưa đủ phê duyệt.
- **Cutover** chỉ an toàn khi dữ liệu nguồn được khóa số, load có log, đối chiếu theo khóa và có điều kiện Go/No-Go.
- **Retry sau timeout hoặc lỗi interface** chỉ khi đã xác minh giao dịch chưa được post hoặc có cơ chế replay an toàn, tránh duplicate.
- **Hypercare** tập trung ổn định và chuyển giao hỗ trợ, không thay thế quy trình thay đổi chính thức.
- **Mọi ngoại lệ có thể kiểm toán:** source document, actual vs expected, delta, owner, action, retest và sign-off.

## Tài liệu tham khảo

1. **SAP Learning – [Preparing for Cutover](https://learning.sap.com/courses/cloud-onboarding-for-sap-cloud-erp-private/preparing-for-cutover-3)**: cấu trúc kế hoạch cutover, trách nhiệm, contingency, tiêu chí Go/No-Go, readiness từ UAT/training/data.
2. **SAP Learning – [Utilizing SAP Activate Methodology and SAP Cloud ALM](https://learning.sap.com/courses/exploring-sap-cloud-erp/utilizing-the-sap-activate-implementation-methodology-and-sap-cloud-alm_a68867ac-cb61-44de-b358-5114b6ebd68e)**: các giai đoạn Discover/Prepare/Explore/Realize/Deploy/Run, vai trò cutover, end-user training và vận hành.
3. **SAP Learning – [Planning Cutover and Go-Live Activities](https://learning.sap.com/courses/implementing-sap-fieldglass/planning-cutover-and-go-live-activities_bf031685-ad43-49b1-aaa6-65fe4c3d9a48)**: lập kế hoạch cutover, đánh giá readiness, freeze, truyền thông và contingency (minh họa trên SAP Fieldglass).
4. **SAP Learning – [Executing the Production Cutover](https://learning.sap.com/courses/managing-human-capital-management-implementations-with-sap-activate/executing-the-production-cutover_e41274f6-02a0-4e73-ac13-654f399ff241)**: thực thi runbook, variance, sign-off, Go/No-Go và xác minh hệ thống (minh họa SAP Activate trong HCM).
5. **SAP Learning – [Mitigating Go-Live Related Risks](https://learning.sap.com/courses/acting-as-professional-change-manager-in-sap-cloud-projects/mitigating-go-live-related-risks)**: đánh giá readiness, adoption, đào tạo, hỗ trợ sau khi chuyển đổi.
6. **SAP Learning – [Preparing Test Cases and Plans for UAT in SAP Cloud ALM](https://learning.sap.com/courses/exploring-core-sap-cloud-implementation-tasks/preparing-test-cases-and-plans-for-user-acceptance-testing-in-sap-cloud-alm_d25a7b96-4936-4be2-b06e-7565cf16e2ae)**: tạo test case theo scope/process, test plan, test execution và defect/retest.
7. **SAP Learning – [Planning and Executing Testing](https://learning.sap.com/courses/implementing-with-sap-cloud-alm/planning-and-executing-testing_ef46a49b-9885-4aaa-841d-5ac9c80a3681)**: test traceability, manual/automated execution, test history và quản lý lỗi.
8. **SAP Learning – [Explaining the Test Strategy](https://learning.sap.com/courses/exploring-core-sap-cloud-implementation-tasks/explaining-the-test-strategy_fb9683e8-ed78-4fbe-adf3-7499715e7061)**: test tích hợp, data migration và UAT trước khi Deploy, regression khi nâng cấp.
9. **SAP Learning – [Managing Hypercare and Transitioning to Support](https://learning.sap.com/courses/managing-human-capital-management-implementations-with-sap-activate/managing-hypercare-and-transitioning-to-support_f7d4240b-8ed5-41bf-aad3-24ab31f3d41b)**: ticket, escalation, training completion, chuyển giao BAU và handover checklist.
10. **SAP Learning – [Transitioning to Hypercare and Post-Go-Live Support](https://learning.sap.com/courses/implementing-sap-fieldglass/transitioning-to-hypercare-and-post-go-live-support_dc544086-11ec-4152-9688-7db08a67208c)**: mục tiêu stabilization, tăng hỗ trợ và giới hạn hypercare với scope change.
11. **SAP Learning – [Ensuring Quality with SAP Cloud ALM](https://learning.sap.com/courses/introducing-sap-cloud-alm/ensuring-quality_cbc05b42-20ab-4f36-8818-80d414c32120)**: quản lý test, defect, analytics và process traceability.
12. **SAP Learning – [Preparing Test Plans in SAP Cloud ALM](https://learning.sap.com/courses/implementing-sap-s-4hana-cloud-private-edition/preparing-test-plans-in-sap-cloud-alm_f75b41fd-3b98-4b3c-bf78-6513dc97a88c)**: gán tester, test execution và documented retest với SAP S/4HANA Cloud Private Edition.

> **Nguyên tắc áp dụng:** Mẫu SOP, cổng kiểm soát và ngưỡng Go/No-Go trong bài là khung học tập; không tự xem chúng là cấu hình chuẩn hoặc policy bắt buộc của SAP. Khi triển khai phải xác nhận **process design, release, localization, quyền truy cập, tiêu chí phê duyệt và số liệu thực tế** của tổ chức trước khi người dùng thao tác hoặc cutover.
