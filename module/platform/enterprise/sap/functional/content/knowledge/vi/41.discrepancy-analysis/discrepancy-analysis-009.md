# Xây dựng cách sửa giữ nguyên dấu vết và có khả năng kiểm thử lại

## 1. Mục tiêu: sửa đúng nguyên nhân, không chỉ làm số liệu hết lệch

Trong **chẩn đoán sai lệch SAP**, phát hiện một số dư không khớp mới là điểm bắt đầu. Nếu phát hiện tồn kho thực tế 110 kg trong khi Inventory Management (IM) ghi 120 kg, người xử lý có thể bị cám dỗ ghi một bút toán giảm 10 kg để hai báo cáo bằng nhau. Nhưng nếu trước đó đã có **goods receipt (GR)**, **supplier invoice**, **GR/IR** và **FI accounting document** liên quan, một điều chỉnh không đúng đường nghiệp vụ có thể làm hết lệch số lượng nhưng để lại sai công nợ, thuế, tài khoản tồn kho hoặc dấu vết không thể kiểm toán.

Bài thuộc chương **Chẩn đoán sai lệch**, module **SAP_FUNCTIONAL**: cấu hình và kiểm chứng nghiệp vụ **tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics**; đối chiếu **dữ liệu chủ, chứng từ và bút toán liên phân hệ** để xác định sai lệch. Chủ đề trực tiếp là **xây dựng cách sửa giữ nguyên dấu vết và có khả năng kiểm thử lại**.

Sau bài học, người học có thể:

1. Khoanh vùng **sự kiện nguồn**, chứng từ liên quan, kỳ hạch toán và nguyên nhân gốc trước khi đề nghị sửa.
2. Chọn cách xử lý phù hợp trong nhóm **sửa dữ liệu chủ/cấu hình, hoàn tất chứng từ còn thiếu, đảo chứng từ, lập chứng từ điều chỉnh, xử lý lại interface hoặc điều chỉnh báo cáo**.
3. Bảo toàn **chuỗi tham chiếu cũ–mới, lịch sử người thực hiện, posting date, reversal reason, phê duyệt và chứng từ tác động FI/CO**.
4. Xây dựng **test case tái hiện lỗi → thực hiện sửa → đối chiếu lại → hồi quy**, có tiêu chí PASS/FAIL định lượng, kể cả gửi lặp sự kiện và dữ liệu đến muộn.
5. Phân định rõ trách nhiệm **chủ nghiệp vụ, SAP functional, FI/CO, tích hợp, kiểm soát nội bộ và người phê duyệt**, tránh một người vừa sửa vừa tự đóng ngoại lệ.
6. Báo cáo được **hiệu quả khắc phục** mà không nhầm “số dư tạm bằng 0” với “quy trình đã hoạt động đúng”.

> **Nguyên tắc nền tảng:** chứng từ đã post là một **sự kiện nghiệp vụ có lịch sử**. Cách sửa phù hợp thường là một **sự kiện đối ứng hoặc điều chỉnh có tham chiếu** theo chức năng SAP và chính sách kế toán; không xóa, sửa trực tiếp bảng dữ liệu hay tạo một nghiệp vụ giả chỉ để kết quả đối chiếu khớp.

## 2. Phân biệt hiện tượng, nguyên nhân, phạm vi và phương án sửa

Một hồ sơ sai lệch nên tách bốn lớp thông tin:

| Lớp | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| **Triệu chứng (symptom)** | Báo cáo nào lệch, lệch bao nhiêu, tại thời điểm nào? | IM ghi 120 kg, kiểm đếm hợp lệ chỉ 110 kg |
| **Nguyên nhân (root cause)** | Sự kiện/thiết lập đầu tiên khiến kết quả sai là gì? | GR nhập nhầm 120 thay vì 110 từ chứng từ nhận hàng |
| **Phạm vi ảnh hưởng (impact)** | Những phân hệ, kỳ, tài khoản và bên thứ ba nào bị tác động? | Stock, GR/IR, supplier invoice, AP và thuế |
| **Phương án sửa (remediation)** | Khôi phục trạng thái đúng bằng giao dịch nào, ai duyệt, kiểm chứng thế nào? | Điều chỉnh chứng từ nhập và hóa đơn bằng quy trình nguồn thích hợp, đối chiếu lại |

Không gọi “lỗi dữ liệu chủ” chỉ vì một trường master xuất hiện trong transaction sai. Ví dụ **valuation class** được đổi sau GR không tự chứng minh nguyên nhân của posting trước đó; phải kiểm **giá trị tại thời điểm chứng từ**, change history và account determination có hiệu lực.

### 2.1. Phân loại nguyên nhân gốc

| Nhóm | Dấu hiệu thường gặp | Hành động điều tra đầu tiên |
| --- | --- | --- |
| **Master data** | Sai material, plant, UoM, business partner, valuation class, tax classification | Đối chiếu bản ghi và lịch sử thay đổi tại lúc post |
| **Customizing / rules** | Account determination, movement, pricing/tax, billing relevance hoặc settlement rule sai có hệ thống | Dùng ví dụ chứng từ tái hiện và version cấu hình |
| **Transaction sai** | GR/PGI/invoice/confirmation nhầm lượng, batch, SLoc, ngày, đối tượng chi phí | Mở document flow và bản chứng từ đầu tiên sai |
| **Thiếu transaction** | Có hàng thực nhưng chưa GR, PGI rồi chưa billing, invoice chưa transfer FI | Kiểm trạng thái nguồn, posting và pending documents |
| **Integration / replay** | Queue lỗi, duplicate document, thiếu acknowledgment, mapping source–target sai | Tra event ID, message log, SAP document và retry history |
| **Thời điểm / kỳ** | Giao dịch ở hai kỳ, backdate, snapshot trước posting | Kiểm event time, document date, posting date, fiscal period |
| **Presentation / reporting** | Tổng vẫn cân nhưng FS item hoặc stock type lọc sai | So bộ lọc, grain dữ liệu, logic dấu và mapping báo cáo |
| **Actual physical discrepancy** | Kiểm đếm được xác nhận khác book stock, không có movement sai xác định được | Điều tra kiểm kê, hàng đang chuyển, loss/damage và phê duyệt difference |

**Sai lệch báo cáo** không nhất thiết cần **posting điều chỉnh**: nếu nguyên nhân chỉ là báo cáo bỏ một bin staging hoặc dùng sai currency, phải sửa bộ lọc/mapping và xác minh lại trước khi làm thay đổi sổ.

### 2.2. Quy tắc chọn “sửa tại nguồn hay ở tầng nhận”

- Nếu **chứng từ nguồn chưa post**: sửa trực tiếp dữ liệu/chứng từ đang được phép chỉnh theo workflow, rồi post sau khi kiểm soát.
- Nếu **chứng từ nguồn đã post sai**: dùng **reversal/cancellation/correction** phù hợp với loại nghiệp vụ và trạng thái của nó; đánh giá chuỗi downstream.
- Nếu **nguồn đúng nhưng giao tiếp chưa hoàn tất**: khắc phục mapping/queue và **reprocess có kiểm tra idempotency**, không post lại một bản tương đương thủ công.
- Nếu **cấu hình sai**: sửa qua change management, xác định từ thời điểm nào có hiệu lực; **cấu hình mới không tự sửa các chứng từ lịch sử**.
- Nếu **sổ nguồn đúng nhưng báo cáo sai**: sửa logic báo cáo/FS mapping, tái chạy và đối chiếu; không tạo FI journal giả để làm report hết lệch.
- Nếu **nghiệp vụ thật phát sinh sau kỳ đã khóa**: quyết định accounting treatment với FI/controller; không tự ý backdate để biến sự kiện mới thành chứng từ cũ.

## 3. Dấu vết phải giữ: từ sự kiện vật lý tới FI/CO

### 3.1. Mô hình truy vết trước – trong – sau khi sửa

```mermaid
flowchart TD
    A["Bằng chứng thực tế / yêu cầu nguồn<br/>PO, SO, vận đơn, kiểm đếm, production order"] --> B["Chứng từ vận hành SAP<br/>GR, GI, delivery, billing, confirmation"]
    B --> C["Chứng từ kế toán / cost object<br/>FI document, G/L, AP, AR, CO"]
    B --> D["Bản ghi ngoại lệ<br/>triệu chứng, kỳ, delta, root cause"]
    C --> D
    D --> E{"Chọn cách sửa<br/>đúng tầng và được duyệt"}
    E --> F["Reversal / correction / reprocess<br/>chứng từ mới có reference"]
    F --> G["Đối chiếu sau sửa<br/>nguồn, kho, subledger, G/L, CO"]
    G --> H["Kiểm thử hồi quy và ký đóng<br/>audit trail không đứt"]
```

“Dấu vết” là **mối liên hệ kiểm chứng được**, không chỉ screenshot trạng thái thành công. Tối thiểu cần lưu:

- **Nguồn:** source system, client, interface event ID/correlation ID, chứng từ ngoài SAP và bằng chứng vật lý.
- **Vận hành:** loại chứng từ SAP, số/chỉ tiêu item, material, plant, storage location, batch, movement type, lượng và đơn vị tính.
- **Kế toán:** company code, fiscal year, posting date, document type, FI document number, G/L accounts, debit/credit, currencies, tax code, cost center/order/profit center khi có.
- **Liên kết sửa:** original document, reversal/cancellation document, replacement document, reason code và người phê duyệt; số chứng từ mới không được coi là bản sao không nguồn.
- **Điểm chụp:** báo cáo trước/sau, thời gian hệ thống và timezone, kỳ hạch toán, tiêu chí lọc và data extraction ID.
- **Triển khai:** change request, transport/version, test run/build, ai thực hiện, ai rà soát và ngày giờ đóng.

Trong SAP, **material document** và **FI accounting document** là các đối tượng khác nhau. Số chứng từ FI phải được xác định cùng **company code và fiscal year**; quan hệ một–nhiều giữa chứng từ logistics với accounting/CO có thể khác theo loại movement và kiến trúc S/4HANA/ECC. Các bảng như **MATDOC/ACDOCA** ở các kiến trúc S/4HANA là dữ liệu phục vụ truy vết, **không phải nơi để UPDATE trực tiếp sửa posting**.

### 3.2. Mẫu hồ sơ một sai lệch

```text
DISCREPANCY_ID:       DISC-2026-017
BUSINESS_PROCESS:     P2P / GR / Supplier Invoice
SYSTEM_CLIENT:        ERP-TEST / 100
COMPANY_PLANT_SLOC:   C100 / 1100 / 0001
FISCAL_PERIOD:        2026 / P12 (giả định)
SOURCE_REFERENCE:     PO item + delivery note + actual count
ORIGINAL_DOCS:        GR material doc / invoice doc / FI doc
SYMPTOM:              Book GR 120 kg; actual received 110 kg
ROOT_CAUSE_EVIDENCE:  Proof of delivery 110 kg, original posting 120 kg
IMPACT:               Quantity 10 kg; inventory, GR/IR, AP, VAT
PROPOSED_FIX:         Authorized source corrections and linked documents
APPROVALS:            Warehouse/MM owner + AP/FI controller
RETEST_CASES:         T01, T02, T04, T06, T08
AFTER_EVIDENCE:       Stock, PO history, GR/IR, AP, FI, audit links
STATUS:               OPEN / APPROVED / FIXED / RETESTED / CLOSED
```

Mã và thông tin là **dữ liệu minh họa**, không phải định dạng SAP bắt buộc. Trong thực hành, nên có **một nơi quản lý case** liên kết tới các chứng từ SAP thay vì sao chép thông tin không kiểm soát giữa nhiều bảng Excel.

## 4. Chọn phương pháp sửa không xóa lịch sử

### 4.1. Ma trận phương pháp

| Tình huống và trạng thái | Phương pháp thường phù hợp | Rủi ro cần kiểm soát |
| --- | --- | --- |
| Nhập sai trên **draft/parked/unposted** | Sửa theo quyền và workflow trước khi post | Không “chỉnh” lại dữ liệu đã post như thể draft |
| GR/GI sai đã **post** | Reverse/correct goods movement bằng quy trình logistics phù hợp; sau đó post đúng nếu có nghiệp vụ thực | Tồn, GR/IR, valuation, QM/WM/EWM và kỳ hạch toán bị ảnh hưởng |
| PGI delivery sai | Đánh giá **reverse PGI**, sửa delivery và post đúng qua luồng SD/LE phù hợp | Không nhầm reverse với **customer return** thực sự |
| Supplier invoice đã post sai | **Cancel/reverse invoice verification** hoặc supplier credit/debit memo theo tình huống và quy định | AP, input tax, GR/IR, invoice reference, payment/clearing |
| Billing/customer invoice sai | **Billing cancellation** hoặc credit/debit memo hợp lệ | Doanh thu, output tax, AR, pháp lý hóa đơn, tình trạng đã thanh toán |
| FI journal độc lập sai | **FI reversal/correction** có reason và reference phù hợp | Ledger, kỳ, currency, clearing, tax và phân quyền |
| PP backflush/confirmation lỗi | Sửa nghiệp vụ production/confirmation, xử lý error movements theo công cụ hỗ trợ | Component stock, order cost, yield, WIP/variance |
| QM UD/stock posting chưa đúng | Điều tra stock posting, lot và quy tắc QM; xử lý bằng movement/điều chỉnh được phép | Không sửa QM status để che lượng QI/blocked sai |
| EWM/WM và IM chưa đồng bộ | Khắc phục queue/warehouse posting reference, reprocess theo cơ chế tích hợp | Duplicate GI/GR, lệch trạng thái bin, khác cutoff |
| Báo cáo lấy sai account/FS item | Sửa mapping/report calculation, re-run và đối chiếu | Không tạo bút toán tài chính giả để bù lỗi trình bày |

**Ví dụ giao dịch thường gặp, tùy release/quy trình**: **MIGO** và movement reversal phù hợp cho goods movements; **VL09** cho reversal goods issue từ delivery; **VF11** cho hủy billing; **MR8M** cho cancellation Logistics Invoice Verification; **FB08** cho những FI documents được phép reverse trực tiếp theo nghiệp vụ FI. Việc một transaction tồn tại không bảo đảm nó là công cụ đúng để đảo **chứng từ phát sinh từ phân hệ khác**. Cần ưu tiên chức năng đảo ở **phân hệ nguồn** và xác nhận trạng thái phụ thuộc; một số quy trình không cho phép đảo sau khi có chứng từ sau, clearing hoặc kỳ bị khóa.

### 4.2. Reversal khác return, credit memo và physical inventory difference

- **Reversal:** đảo một posting thực hiện sai hoặc không còn hiệu lực theo quy định, có **reference tới original document**. Với movement **101**, movement **102** thường là movement đảo trong luồng phù hợp; với **261**, thường có **262** để đảo. Tính khả dụng và cách đảo một phần phụ thuộc trạng thái chứng từ và quy trình; không tự suy cứ dùng mã là giải quyết mọi trường hợp.
- **Return:** có **hàng thực trả** cho nhà cung cấp/khách; cần chứng từ return, vận chuyển, kho và accounting đúng. Không dùng return để sửa lỗi đánh máy GR nếu **hàng chưa từng nhận** lượng đó.
- **Credit/debit memo:** điều chỉnh giá trị/thuế/công nợ theo căn cứ nghiệp vụ và pháp lý, có thể **không làm thay đổi tồn kho vật lý**.
- **Inventory difference:** điều chỉnh sau **kiểm kê hợp lệ** khi có chênh thực tế chưa gắn được với movement cụ thể, theo workflow được duyệt. Không dùng kiểm kê để che duplicate GR đã tìm thấy.
- **Reclassification / transfer posting:** thay đổi account assignment/stock type/SLoc hoặc phân loại có căn cứ; không tự xóa lỗi ở transaction trước nếu hậu quả còn ở AP, AR hay CO.
- **Manual journal:** có thể là phương án đúng trong **kế toán điều chỉnh/accrual** khi có phê duyệt, nhưng không thay thế việc sửa **lượng tồn, chứng từ MM/SD và interface chưa khép**.

**Mục tiêu không phải xóa dữ liệu cũ**, mà hình thành một chuỗi **original → approved reversal/correction → valid final state** mà kiểm toán viên có thể đọc lại.

### 4.3. Khi kỳ cũ đã khóa

Không đổi **posting date** hoặc mở kỳ FI/MM trái quyền chỉ để cho phép reversal. Cần đánh giá:

1. Kỳ kế toán gốc, kỳ còn mở và **chính sách cut-off**; movement logistics có thể bị điều khiển bởi các kỳ MM khác với FI.
2. Ảnh hưởng tới **báo cáo đã ký, VAT, AP/AR, valuation, Material Ledger actual costing, WIP/settlement và financial close**.
3. Phương án theo chính sách: mở lại có phê duyệt, ghi bút toán điều chỉnh kỳ hiện tại, hoặc xử lý bằng chứng từ nghiệp vụ mới có reference thích hợp.
4. Có phải **tái chạy báo cáo, costing, clearing, reconciliation hoặc consolidation** cho kỳ bị ảnh hưởng hay không.
5. Trạng thái **đã thanh toán, clearing, bank reconciliation hoặc kê khai thuế** có yêu cầu bước phụ trợ khác không.

Không cam kết “đảo xong là không ảnh hưởng kỳ đã chốt”. Khi tác động có tính trọng yếu, **FI controller và chủ sở hữu quy trình** phải quyết định cách sửa hợp lệ trước khi thực thi.

## 5. Lưu đồ quyết định cách sửa

```mermaid
flowchart TD
    A["Có discrepancy, đã lưu baseline<br/>và chuỗi chứng từ?"] --> B{"Chỉ sai cách hiển thị<br/>lọc, grain hoặc mapping report?"}
    B -->|Có| R["Sửa báo cáo / mapping trình bày<br/>rerun, không post sổ giả"]
    B -->|Không| C{"Nguồn nghiệp vụ có đúng<br/>so với bằng chứng thực tế?"}
    C -->|Đúng| D{"Sự kiện đã post ở hệ thống đích?"}
    D -->|Chưa| E["Khắc phục interface / queue / missing posting<br/>kiểm nguồn đích rồi reprocess"]
    D -->|Rồi| F["Kiểm kỳ, stock type, valuation,<br/>account mapping và reporting"]
    C -->|Sai| G{"Chứng từ nguồn đã post?"}
    G -->|Chưa| H["Sửa draft theo workflow<br/>và post sau kiểm soát"]
    G -->|Rồi| I["Chọn reversal/correction<br/>ở phân hệ nguồn và approval"]
    I --> J{"Đã có invoice, clearing,<br/>kỳ khóa hoặc downstream?"}
    J -->|Có| K["Lập plan xử lý phụ thuộc FI/CO,<br/>thuế, kỳ và sequence"]
    J -->|Không| L["Thực hiện sửa có reference"]
    K --> L
    H --> M["Reconcile before/after<br/>đúng chứng từ và kỳ"]
    E --> M
    F --> M
    L --> M
    R --> M
    M --> N["Retest + regression<br/>review bằng chứng và sign-off"]
```

Lưu đồ là **khung ra quyết định**, không thay thế authorization và nghiệp vụ pháp lý. Trường hợp “nguồn đúng, đích đã post nhưng số liệu vẫn lệch” có thể đòi hỏi tìm **bút toán đảo, currency, account determination, period hoặc transaction type** chứ không tự ghi bổ sung.

**Ba câu hỏi cần trả lời trước khi bấm Post/Cancel:** _Chứng từ gốc nào? Sẽ ảnh hưởng những chứng từ downstream nào? Test nào chứng minh tình trạng cuối là đúng và không nhân đôi?_

## 6. Đặt cách sửa tại đúng điểm tích hợp FI–CO–MM–SD–PP–QM–Warehouse

### 6.1. Mua hàng (P2P): PO → GR → invoice verification → FI-AP

Một PO vật tư tồn kho có thể dẫn đến **material document**, **inventory/GR-IR**, **supplier invoice**, **input tax** và **AP**. Khi GR sai lượng:

- **Tìm chứng từ GR đầu tiên sai** theo PO item, material/plant/SLoc, batch, movement và actual receipt evidence; không bắt đầu bằng cách chỉnh G/L.
- Kiểm có **invoice verification** đã post hay chưa, invoice block, GR-based IV, hàng đã được consume/chuyển kho/kiểm định chưa, và whether reversal được hệ thống cho phép.
- Chọn reversal/partial correction/return/claim hoặc replacement posting theo bản chất vật lý và thiết kế. Nếu invoice đã thanh toán, phải xử lý tác động **vendor credit và clearing/payment** theo chính sách; không xóa AP đã thanh toán.
- Đối chiếu **PO history (GR/returns/reversal), IM quantity, GR/IR cleared/open, invoice document, AP/tax và FI posting** theo kỳ.
- Với GR có định giá, một **sửa lượng** có thể làm thay đổi **giá trị tồn, price differences và chi phí sản xuất** khi vật tư đã dùng, không chỉ tăng/giảm số lượng.

**Lưu ý:** invoice có trạng thái **payment blocked** vẫn có thể đã tạo accounting entries. Phân biệt “blocked for payment”, “parked” và “posted” trước khi thiết kế cách sửa.

### 6.2. Bán hàng (O2C): SO → delivery/PGI → billing → FI-AR

Một sales order có thể giao từng phần, được billing nhiều lần hợp lệ hoặc phát sinh duplicate billing từ interface:

- **Delivery created** không đồng nghĩa đã PGI; **warehouse task confirmed** có thể chỉ là di chuyển vật lý.
- Nếu **PGI sai**: kiểm số lượng thực xuất, batch, plant/SLoc, material document, inventory/COGS và tình trạng billing; chọn sửa theo luồng SD/LE, không tạo một delivery “bù” trái thực tế.
- Nếu **billing sai hoặc trùng** nhưng PGI đúng: thường sửa **billing/revenue/AR/tax** theo đúng chứng từ, không đảo PGI vốn đúng. Việc dùng **billing cancellation hay credit memo** phụ thuộc tình trạng hóa đơn, pháp luật thuế, clearing và chính sách.
- Nếu **customer return** thực sự xảy ra: tạo **return flow** có bằng chứng vật lý, kiểm inspection/stock posting và credit/refund; không coi return như công cụ chung để sửa mọi invoice sai.
- Kiểm **SO/delivery/billing item references**, FI document, customer open items, VAT và ngày ghi nhận; một billing document có thể tồn tại nhưng **chưa transfer accounting thành công**.

### 6.3. Sản xuất và CO: production order, consumption, yield, settlement

Với PP, một lỗi **backflush 261** hoặc **confirmation** có thể tạo sai **component stock**, **actual order costs**, **activity costs**, **WIP/variance** và **settlement**. Phương án sửa cần xem:

1. Production order/operation, quantity yield/scrap, material/component, reservation, material documents, confirmation và error records.
2. Nếu **goods movement chưa post** do lỗi tự động, xử lý đúng **failed goods movement** (ví dụ theo chức năng giám sát sửa lỗi tương ứng) mà không phát sinh một movement trùng từ thao tác khác.
3. Nếu **đã post sai**, thực hiện reversal/correction theo document/confirmation được phép, rồi kiểm **cumulative GI/GR, yield, order balance và activity cost**.
4. Nếu order đã **WIP calculation, variance calculation hoặc settlement**, định danh các bước phải **recalculate/re-settle** theo thiết kế; không kết luận FI/CO đúng chỉ vì component stock đã khớp.
5. Nếu **Material Ledger actual costing** đang sử dụng, kiểm ảnh hưởng tới material price differences và kỳ actual costing trước khi ký đóng.

Không sửa **BOM hoặc activity rate hiện tại** rồi mặc định nó sẽ tính lại mọi chứng từ historical. Xác định đối tượng, kỳ, hiệu lực và chức năng định giá đã chạy.

### 6.4. QM và WM/EWM: quantity ở đâu, trạng thái gì?

- Một **usage decision** trong QM có thể đã ghi nhận quyết định nhưng stock posting còn lại; đối chiếu **lot quantity, QI/unrestricted/blocked và chứng từ chuyển loại** trước khi sửa.
- Một **warehouse task/transfer order** giữa bins có thể không làm đổi tổng tồn IM; thiếu FI document ở bước chuyển bin không mặc nhiên là lỗi.
- Với **decentralized EWM**, kho có thể xác nhận thao tác nhưng **ERP message còn pending/failed**; cần kiểm **warehouse posting status, ERP material document và queue reference** trước khi reprocess.
- Chênh do **filter warehouse, stock type, owner, batch hoặc staging/interim area** có thể là lỗi reporting, không cần post hàng bù.
- Nếu là **physical inventory difference** được chứng minh, thực hiện count/approve/post difference theo quyền và đúng stock type; không dùng quy trình kiểm kê để che lỗi interface trùng đã biết.

### 6.5. FI/CO và báo cáo: số tiền, số lượng và kỳ

Đối chiếu **stock ↔ G/L**, **GR/IR ↔ AP**, **PGI/COGS ↔ billing/AR**, **production order cost ↔ settlement/WIP/variance** theo cùng company code, currency và fiscal period. Khi sửa báo cáo hoặc FS mapping, không cần làm biến đổi FI nếu **journal nguồn đã đúng**. Ngược lại, khi sửa dữ liệu tài chính thật, không được chỉ thay đổi transformation layer mà để G/L gốc vẫn sai.

**Không phải mọi material movement sinh bút toán FI**: các movement không định giá, hàng đặc biệt hoặc chuyển bin thuần túy có cách xử lý khác. Expected FI impact phải được suy từ **tình huống, valuation và customizing đã xác minh**, không chỉ từ một mã movement.

## 7. Sửa lỗi tích hợp: retry an toàn, event identity và chống post trùng

### 7.1. Tách trạng thái message với trạng thái nghiệp vụ

Một message báo **timeout** có thể đồng nghĩa:

- Request chưa tới SAP;
- Request đã tới SAP nhưng bị reject trước posting;
- SAP **đã post thành công** nhưng response không về nguồn;
- SAP post một phần các bước downstream hoặc message đang chờ tiếp tục xử lý.

Do đó **“không có acknowledgment” ≠ “chưa có chứng từ SAP”**. Trước retry phải tra **source event ID / external reference**, SAP target document, business object status, queue và transaction log. Trong một số interface, idempotency được thiết kế trong middleware; **không mặc định mọi API/IDoc SAP tự chống duplicate theo business key ngoài hệ thống**.

### 7.2. State machine kiểm soát

```mermaid
flowchart LR
    A["NEW event<br/>source + business key"] --> B["VALIDATED"]
    B --> C{"Đích đã có effect<br/>theo identity?"}
    C -->|Có| D["ACK_EXISTING<br/>không post lại"]
    C -->|Không| E["POST_REQUESTED"]
    E --> F{"Post outcome"}
    F -->|Confirmed| G["POSTED<br/>lưu SAP doc reference"]
    F -->|Rejected| H["FAILED<br/>root cause + corrective action"]
    F -->|Timeout/unknown| I["UNCERTAIN<br/>query SAP & queue"]
    I --> C
    H --> J["APPROVED_REPROCESS"]
    J --> C
```

Khi sửa **lỗi mapping** dẫn tới message bị reject, việc reprocess phải giữ **identity gốc**, hoặc có relationship rõ ràng giữa bản sửa và event ban đầu theo hợp đồng interface. Một source event hợp lệ mới phải có **event key khác** với replay cũ; không dùng duy nhất **quantity + timestamp** để phân biệt.

### 7.3. Bộ test quan trọng cho recovery

| Ca | Tình huống lỗi | Hành vi mong đợi sau sửa |
| --- | --- | --- |
| INT-01 | Target chưa post, source timeout | Reprocess tạo **một** target effect hợp lệ |
| INT-02 | Target đã post, acknowledgment mất | Retry trả về reference/status cũ; không tạo duplicate |
| INT-03 | Cùng event ID nhưng payload đổi quantity | Phát hiện xung đột, không tự âm thầm sửa document đã post |
| INT-04 | Event mới có ID khác, cùng material và quantity | Xử lý như nghiệp vụ mới nếu nguồn chứng minh hợp lệ |
| INT-05 | Event đến sai trình tự phụ thuộc | Queue/reject và reprocess theo business sequencing, không ghi sổ sai |
| INT-06 | Hai worker cùng xử lý event đồng thời | Unique key/locking/idempotency đủ để không có hai postings |
| INT-07 | Message cũ được retry sau khi kỳ kế toán đóng | Tạo exception có phê duyệt period/treatment, không tự backdate |
| INT-08 | Document đã reversal, lại nhận replay event cũ | Không tự tái tạo posting đã hủy; áp dụng policy lifecycle/cancellation |
| INT-09 | Partial document flow: inventory posted, FI transfer failed | Phát hiện đúng trạng thái từng bước, không nhân đôi inventory posting |
| INT-10 | Chạy lại batch toàn bộ sau sửa mapping | Chỉ những records cần xử lý được cập nhật; records đã post không bị nhân đôi |

**PASS** phải kiểm ở **SAP chứng từ đích** và tác động **quantity/value**, không chỉ message status đổi sang green. Trước khi bật retry tự động với số lượng lớn, dùng **mẫu đơn** và quan sát đầy đủ original/ref/reversal.

## 8. Quy trình remediation chuẩn: từ RCA tới đóng ngoại lệ

### Bước 1 — Khóa phạm vi và chụp baseline

Định nghĩa **system/client, company code, plant/SLoc, material, batch, partner, fiscal year/period, currency, source document/item và cut-off**. Lưu snapshot stock, PO/SO/PP, FI/AP/AR/GR-IR/CO, cùng tài liệu vật lý. Ghi chính xác chênh lệch **signed amount** và **UoM**, không chỉ dòng “lệch 10”.

Nếu là chênh lệch giữa hai báo cáo, kiểm trước rằng cả hai có **cùng thời điểm, stock type, ledger, posting level và đơn vị đo**.

### Bước 2 — Dựng document lineage

Lần ngược từ nơi phát hiện về **chứng từ đầu tiên có sai lệch**. Ví dụ:

```text
Delivery note 110 kg
  → PO item 120 kg
  → GR material doc sai: 120 kg
  → IM stock +120 kg
  → GR/IR +24.000.000 VND
  → Supplier invoice 120 kg
  → AP + VAT đầu vào theo invoice
```

Xác định từng mũi tên theo reference thực, không ghép chỉ vì cùng số lượng, ngày hoặc material. Ghi cả **reversals, canceled documents, credit memos và clearing** đã có trước đó để tránh đảo hai lần.

### Bước 3 — Xác nhận RCA và ảnh hưởng dây chuyền

Dùng **bằng chứng nguồn**, lần thay đổi master/config, queue log và tài liệu liên quan để bác bỏ giả thuyết khác: hàng đang ở bin khác? Receipt đã nhập kỳ mới? Invoice đã có credit? PO item chứa split batch? Nếu không chứng minh được nguyên nhân, đánh dấu **RCA_PENDING** thay vì post “để thử”.

Bảng **impact analysis** phải bao gồm nguồn, tài khoản, subledger, thuế, cost object, kỳ/ledger và báo cáo liên quan; nêu **khối lượng giao dịch lịch sử** cần sửa hay chỉ trường hợp hiện tại.

### Bước 4 — Lập kế hoạch sửa có kiểm soát

Tài liệu kế hoạch cần mô tả:

- **Proposed action sequence:** điều chỉnh chứng từ nào trước/sau; xác định ràng buộc khi invoice/clearing/billing đã post.
- **Preconditions:** quyền, trạng thái document, kỳ hạch toán, QM/EWM tasks, inventory còn đủ để reverse, không có downstream chưa đánh giá.
- **Expected changes:** số lượng, giá trị, FI/CO debit/credit và reference của mỗi action.
- **Không được phép:** sửa bảng dữ liệu trực tiếp, tạo GR/PGI khống, đảo nghiệp vụ của bên thứ ba ngoài phạm vi.
- **Approval & rollback/compensation:** ai phê duyệt; nếu bước thứ hai fail sau khi bước đầu đã post, cách đưa case về trạng thái kiểm soát.
- **Test matrix:** kịch bản tái hiện, happy path, negative, partial/duplicate, closed period, rights và regression.

Một giao dịch reversal có thể **không dễ “undo” đảo nữa** sau khi downstream thay đổi. Vì vậy **backout plan** cần nói rõ có thể dùng correction/repost nào hợp pháp, không chỉ ghi “restore database”.

### Bước 5 — Tái hiện trên môi trường kiểm thử

Dùng test client với master/config tương đương, dữ liệu có trạng thái đủ để tái hiện **root cause**. Trước khi sửa, chạy test gốc và xác minh nó **FAIL theo cách đã quan sát**; nếu không tái hiện, ghi giới hạn và chỉ ra evidence khác. Tránh sửa production trước khi hiểu rõ ảnh hưởng kế toán hoặc nguyên nhân.

### Bước 6 — Thực thi sửa theo chuỗi đã duyệt

Dùng SAP-supported transactions/apps và interface workflow. Lưu **original/reversal/new document**, movement, reason, posting date, accounting status và message ID. Phân biệt **người thao tác**, **người duyệt** và **reviewer**. Kiểm ngay kết quả từng bước để không để một chuỗi nửa chừng không có owner.

### Bước 7 — Đối chiếu lại toàn chuỗi

Đọc lại **chứng từ nguồn, material/warehouse stock, subledgers, FI/CO postings, interface queue và báo cáo** sau correction. Tính delta mới, ghi tình trạng **reversal included**, kỳ và số tiền. Không chỉ kiểm số cuối: đối chiếu **đúng document references, không trùng, account assignment đúng và trạng thái hợp lệ**.

### Bước 8 — Hồi quy và triển khai có kiểm soát

Chạy test **luồng chuẩn, biến thể giao/nhận từng phần, retry, đảo chứng từ và các phân hệ chịu ảnh hưởng**. Khi thay đổi config hoặc custom integration, thực hiện change transport/release process, kiểm thử ở hệ thống liên quan và theo dõi sau chuyển giao. Không hạ severity khi còn bút toán trùng chưa giải thích.

### Bước 9 — Đóng ngoại lệ theo quyết định rõ

Chỉ đóng case khi **root cause được xác định**, action được duyệt, không còn blocking differences và evidence before/after đã lưu. Nếu có dư khác biệt được chấp thuận theo materiality/timing, phải ghi **tác động còn lại, kỳ xử lý, owner và approver**; không ghi PASS tuyệt đối.

## 9. Ví dụ số học A: GR sai lượng, invoice đã post

### 9.1. Dữ kiện tình huống giả định

Tại plant **1100**, storage location **0001**, công ty **C100** đặt PO nguyên liệu **120 kg**, đơn giá trước VAT **200.000 VND/kg**, VAT đầu vào minh họa **10%**. Bằng chứng giao hàng và kiểm đếm xác nhận **chỉ nhận thực tế 110 kg**. Tuy vậy người dùng đã **post GR 120 kg** và invoice verification cho **120 kg** đúng giá. Giả định **valuated GR**, giá trị hạch toán theo đúng giá PO, hàng chưa tiêu hao/bán/chuyển kho, invoice chưa thanh toán/clearing, kỳ đang mở và các chức năng correction được phép; không có cước, price difference hay transaction khác.

**Trạng thái sai trước sửa:**

| Chỉ tiêu | Hệ thống ghi | Thực tế/bản chất |
| --- | ---: | ---: |
| PO ordered | 120 kg | 120 kg |
| GR có hiệu lực | **120 kg** | **110 kg đã nhận** |
| GR value / inventory tăng | **24.000.000 VND** | **22.000.000 VND** |
| Supplier invoice net | **24.000.000 VND** | **22.000.000 VND phù hợp số nhận** theo giả định xử lý |
| Input VAT | **2.400.000 VND** | **2.200.000 VND** theo giả định |
| AP gross | **26.400.000 VND** | **24.200.000 VND** |
| GR/IR net | 0 sau invoice đủ 120 | Cần giữ kết quả net 0 sau correction đúng cặp |

**Sai lệch:** **120 − 110 = 10 kg**, giá trị trước thuế **10 × 200.000 = 2.000.000 VND**, thuế theo giả định **200.000 VND**, tổng AP **2.200.000 VND** bị ghi tăng.

Lưu ý: việc thực tế nhận 110 kg không tự chứng minh nhà cung cấp phải phát hành credit theo mọi hợp đồng. **Phương án minh họa** giả định doanh nghiệp và nhà cung cấp đã thống nhất **điều chỉnh invoice về 110 kg**, 10 kg còn lại chưa được giao; các biện pháp pháp lý/tax phải theo chính sách và chứng từ hợp lệ.

### 9.2. Thiết kế chuỗi sửa

1. **Chứng minh nguồn:** delivery note 110 kg, count được xác nhận, PO item 120, original GR material doc, invoice verification doc và FI postings; loại trừ hàng đang ở staging.
2. **Chặn xử lý chồng:** xác minh chưa có GR reversal, vendor credit memo hay phát sinh 10 kg khác; kiểm trạng thái invoice và quyền sửa từng phần.
3. **Chốt cách sửa ở MM/AP:** theo thiết kế cho phép, thực hiện **correction/reversal có liên kết** cho 10 kg GR ghi dư (ví dụ movement đảo thích hợp nếu đủ điều kiện), đồng thời xử lý **supplier credit memo/điều chỉnh invoice net 10 kg** theo invoice reference và thủ tục thuế.
4. **Đối chiếu documents:** PO history net GR **110 kg**, open receipt quantity theo giả định **10 kg**, invoice net **110 kg**, inventory tăng net **22.000.000 VND**, VAT net **2.200.000**, AP net **24.200.000**.
5. **Kiểm GR/IR net và FI:** các bút toán đối ứng phải giải thích được; không cho phép số GR/IR chỉ “trông bằng 0” vì một journal không reference PO.

Nếu trong mô hình đơn giản một nghiệp vụ đảo GR 10 kg và một vendor credit 10 kg được phép xử lý, các **tác động bút toán minh họa** là:

```text
Original valuated GR:
  Dr Inventory            24.000.000
  Cr GR/IR                24.000.000

Original supplier invoice:
  Dr GR/IR                24.000.000
  Dr Input VAT             2.400.000
  Cr Vendor AP            26.400.000

Correction of excess GR 10 kg (illustrative):
  Dr GR/IR                 2.000.000
  Cr Inventory             2.000.000

Supplier credit for 10 kg (illustrative):
  Dr Vendor AP             2.200.000
  Cr GR/IR                 2.000.000
  Cr Input VAT               200.000

After:
  Net inventory from this PO:         22.000.000
  Net input VAT:                       2.200.000
  Net vendor AP:                      24.200.000
  Net GR/IR from this matched flow:            0
```

Đây là **bút toán mô hình học tập**, không phải chỉ dẫn để nhập thủ công bốn dòng trực tiếp vào FI. Trong SAP thực tế, **GR-based IV, material price control, stock consumption, invoice status, tax rules và kỳ** có thể thay đổi số tài khoản, khả năng partial reversal hoặc trình tự. Kết quả phải được đối chiếu từ **transaction MM/LIV thật** và tài khoản liên quan, không cố ép hệ thống theo ví dụ.

### 9.3. Tiêu chí kiểm thử lại

- Số nhận có hiệu lực của PO item **110 kg**, không **100** hay **120**; 10 kg chưa nhận được phản ánh đúng theo PO completion rules.
- Stock 1100/0001 tăng net **110 kg** trong phạm vi case, không có movement 10 kg khác bị post trùng.
- Tồn/G-L và GR/IR được giải thích với cùng company code, currency, kỳ và chứng từ.
- Vendor invoice net, input tax, AP và mọi credit/reversal có reference đúng và chưa bị duplicate.
- Original GR/invoice **vẫn truy ra được** cùng reversal/credit, reason, user, posting dates và approval.
- Chạy lại GR hợp lệ cho **10 kg mới thật sự được giao** là **nghiệp vụ mới** nếu về sau có hàng đến; không bị chặn như replay của correction.
- Thử gửi lại cùng corrective interface event không sinh thêm GR reversal hoặc credit một lần nữa.

## 10. Ví dụ số học B: billing bị tạo trùng sau retry, PGI đúng

### 10.1. Dữ kiện độc lập với ví dụ A

Một sales order đặt **100 EA**, đợt đầu đã PGI **60 EA** và còn **40 EA** chưa giao. Với quy trình giả định **delivery-related billing**, giá chưa VAT **400.000 VND/EA**, thuế VAT đầu ra **10%**, chưa nhận tiền. Billing đầu tiên cho 60 EA đã được post FI thành công. Sau timeout, interface lại tạo **billing thứ hai cho cùng source shipment event và cùng 60 EA**, do thiết kế chống duplicate bị lỗi. Giả định việc nhân đôi vượt qua validation/copy control của cấu hình đang kiểm; đây là **lỗi giả lập**, không phải cam kết rằng SAP chuẩn cho phép bill trùng theo reference trong mọi thiết kế.

| Chỉ tiêu | Đúng sau một billing 60 EA | Sai sau hai billing 60 EA |
| --- | ---: | ---: |
| PGI có hiệu lực | 60 EA | 60 EA (không lặp PGI) |
| SO còn chưa giao | 40 EA | 40 EA |
| Billed quantity hợp lệ | 60 EA | 120 EA trên hai documents |
| Revenue net | **24.000.000 VND** | **48.000.000 VND** |
| VAT output | **2.400.000 VND** | **4.800.000 VND** |
| AR gross chưa thu | **26.400.000 VND** | **52.800.000 VND** |

**Chênh cần sửa:** revenue tăng giả **24.000.000**, VAT **2.400.000**, AR **26.400.000 VND**; **PGI, inventory và COGS không bị tác động bởi duplicate billing này** trong giả định.

### 10.2. Cách sửa và phòng ngừa

1. Lần theo **source event ID, delivery item, hai billing document numbers và accounting documents**; chứng minh chúng thuộc **cùng một business effect**, không phải hai shipment hợp lệ.
2. Kiểm billing nào là bản hợp lệ; trạng thái phát hành hóa đơn, thuế, clearing và thanh toán. Chọn **billing cancellation/credit memo** theo chính sách/pháp lý, bảo toàn cả billing sai và chứng từ đối ứng.
3. Không reverse PGI 60 EA vốn đã đúng và không tạo thêm delivery 40 EA “để khớp” hai billing.
4. Đối chiếu sau sửa: một billing net **60 EA**, revenue **24.000.000**, VAT **2.400.000**, AR **26.400.000**, PGI **60**, SO open **40** trong giả định.
5. Khắc phục **root cause interface** bằng event identity, source-to-target correlation, idempotent processing, duplicate-check và outcome query trước retry; thử cả timeout khi target đã post.
6. Chạy regression: event mới hợp lệ cho **40 EA còn lại** phải được xử lý, không bị nhầm là duplicate chỉ vì cùng material hoặc SO.

**Điểm tinh tế:** nếu duplicate invoice đã được gửi khách hoặc đã kê khai thuế, việc chọn cancellation so với credit memo có hậu quả pháp lý và thời điểm khác nhau. Không chỉ nhìn báo cáo FI đã về đúng số để cho phép đóng case.

## 11. Thiết kế kiểm thử lại và regression đủ để nghiệm thu

### 11.1. Bộ test đầu–cuối theo hai lớp

**Lớp 1 – Reproduction/fix test:** tái tạo chính xác defect với dữ liệu kiểm soát được; sau sửa, **cùng đầu vào** phải tạo kết quả đúng. Nếu không thể tái tạo dữ liệu lịch sử (ví dụ kỳ production đã khóa), kiểm thử bằng **kịch bản tương đương có chứng cứ** và nêu rõ giới hạn.

**Lớp 2 – Regression:** chứng minh việc sửa không phá **happy path, partial processing, rejection, reversal, kỳ kế toán và downstream FI/CO**. Đặc biệt thay đổi mapping chung có thể sửa một công ty nhưng làm hỏng công ty khác.

| Test ID | Mục đích | Preconditions | Expected result / assertion |
| --- | --- | --- | --- |
| **T01 – Baseline** | Chứng minh defect trước sửa | Dữ liệu nguồn và trạng thái cũ tái hiện được | Lệch được tái hiện đúng số, đúng item/kỳ |
| **T02 – Correct source** | Sửa đúng chứng từ gốc | Authority, documents và period hợp lệ | Original + correction reference đầy đủ; quantity/value đúng |
| **T03 – FI impact** | Không bỏ sót kế toán | Posting/valuation được xác định | G/L, GR/IR hoặc AR/AP/CO khớp sau sửa; không FI entry trùng |
| **T04 – Reversal only once** | Không đảo nhiều lần | Một correction đã post | Replay action không tạo corrective document thứ hai |
| **T05 – New valid event** | Phân biệt nghiệp vụ mới | Có event mới khác identity | Được post hợp lệ, không bị gạt nhầm là duplicate |
| **T06 – Partial quantities** | Phần đã xử lý và còn mở | SO/PO 100, thực hiện 60 + 40 | Cumulative/open đúng, không nhân quantity item |
| **T07 – Timeout uncertain** | Target đã post, sender mất response | Có source ID và SAP document | Retry không nhân đôi business effect; trả reference đúng |
| **T08 – Closed period** | Kiểm controls kỳ | Kỳ P đã khóa theo policy | Không post trái phép/backdate; exception có owner |
| **T09 – Permission/SoD** | Ngăn tự duyệt/tự sửa không có quyền | User roles riêng biệt | Thiếu quyền bị chặn; approvals và logs chính xác |
| **T10 – Warehouse/QM** | Đảm bảo stock status và bin không lệch | Vật tư QM/EWM-managed nếu dùng | QI/blocked/unrestricted và ERP warehouse stock khớp |
| **T11 – Costing downstream** | Chứng minh PP/CO còn đúng | Order đã nhận cost liên quan | Order cost, settlement/variance được xử lý/tính lại nếu cần |
| **T12 – Cross-module regression** | Không ảnh hưởng P2P/O2C chuẩn | Happy path và split/reversal test data | Đầy đủ documents; số lượng/giá trị/kỳ đúng |
| **T13 – Duplicate correction** | Idempotency của chính sự kiện sửa | Một cancellation/credit đã post | Same correction event không nhân đôi điều chỉnh |
| **T14 – Reporting scope** | Loại trừ sai lệch do lọc dữ liệu | Cùng report dates/ledger/currency | Reconciliation ở item và tổng đồng nhất |

Không bắt mọi hệ thống phải có đúng những transaction codes của ví dụ. **Assert tính chất nghiệp vụ** (quantity, value, status, reference, period) và ghi app/API cụ thể của môi trường.

### 11.2. Mẫu checklist cho một test run

```text
TEST_RUN_ID:        SIT-DISC-017-R2
ENVIRONMENT:        SAP QA client / interface build / transport version
SCOPE:              C100, plant 1100, period P12, test partner/material
BASELINE:           stock, AP/AR, GR/IR, FI/CO balances before
STEPS:              original → correction → reprocess → regression
EXPECTED:           signed delta per document, amount, UoM, account, period
ACTUAL:             list SAP doc item IDs, statuses, FI postings and queue logs
DEFECTS:            linked issue IDs (if mismatch)
RESULT:             PASS / FAIL / BLOCKED / APPROVED_EXCEPTION
REVIEWED_BY:        Functional owner + FI reviewer
EVIDENCE:           report run IDs, screenshots/exports, before/after
```

Một test case **không đạt** nếu chỉ có status “Document saved” mà thiếu kết quả thực tế về **inventory, invoice, FI document và effect downstream**. Với bài test âm tính, PASS có thể là **hệ thống từ chối giao dịch như mong đợi** và lưu lý do rõ ràng.

## 12. Đối chiếu sau sửa: phép kiểm định lượng và tính nhất quán

### 12.1. Chỉ so cùng phạm vi và cùng grain

Một sai lệch có thể biến mất ở tổng nhưng còn sai ở item hoặc phân hệ. Cần so theo:

```text
system/client + company code + fiscal year/period
+ source document / item / event identity
+ material + plant + storage location + batch (nếu có)
+ stock category / special stock / owner (nếu áp dụng)
+ currency / currency type / valuation scope / base UoM
+ FI account / partner / cost object / reversal reference
+ snapshot timestamp và trạng thái posting
```

**Không gộp debit/credit bằng cách bỏ dấu** hoặc cộng quantity nhiều lần khi join **SO→delivery→billing→FI** dạng 1–n. Đối chiếu lượng tại grain phù hợp với chứng từ nguồn, tổng hợp độc lập từng phía rồi nối theo reference.

### 12.2. Các chỉ số trước – sau

| Kiểm chứng | Công thức hoặc điều kiện | Rủi ro nếu chỉ xem số tổng |
| --- | --- | --- |
| **Inventory quantity** | Book cuối = book đầu + GR net − GI net ± adjustments phù hợp | Bỏ stock type, batch, interim, reversal hoặc khác cutoff |
| **PO received/open** | Cumulative effective GR và open receipt theo PO item/completion policy | Đảo/return không được net, GR duplicate |
| **Delivery PGI/open** | PGI net và trạng thái delivery item | Delivery created nhưng chưa PGI bị tính như đã xuất |
| **GR/IR** | Tài khoản GR/IR line items với PO/item và clearing | Bút toán bù tay làm zero nhưng sai chứng từ nguồn |
| **AP/AR** | Invoice/credit/payments/clearing theo partner và kỳ | Tổng hóa đơn ≠ open balance nếu đã thanh toán |
| **FI debit/credit** | Journal balanced và account assignment đúng, giá trị reversal/adjustment đúng | Hai lỗi khác chiều tự bù nhau |
| **PP/CO** | Actual costs, order balance, WIP/variance, settlement status | Stock được sửa nhưng costing downstream chưa re-run |
| **Interface** | Mỗi business event hợp lệ sinh đúng số business effects theo contract | Status success nhưng message retry tạo duplicate |
| **Audit trace** | Original ↔ reversal/correction ↔ final doc đầy đủ | Chỉnh trực tiếp mà không có nguyên nhân/approver |

**Chênh lệch sau sửa = giá trị đúng theo bằng chứng – giá trị sau correction**, cả ở **quantity** và **value**, với dấu thống nhất. Sau khi tất cả delta bằng 0 hoặc được giải thích/chấp thuận, kiểm thêm **không duplicate, không thiếu reference, không sai posting period, không phát sinh ngoại lệ mới**.

### 12.3. Cổng nghiệm thu hai chiều

**Cổng nghiệp vụ:** vật tư thực nhận/đã giao, chứng từ và trạng thái người dùng khớp; không tạo hàng/đơn hàng/hóa đơn giả.

**Cổng kế toán:** subledger, G/L, FI/CO, valuation, tax và kỳ theo đúng quy định, documents/reversals có thể truy vết.

Chỉ khi cả hai cổng phù hợp mới ký **RETESTED**. **Status kỹ thuật hoàn tất** không thay cho một trong hai cổng.

## 13. Governance: phê duyệt, triển khai và học từ lỗi

### 13.1. Vai trò thường gặp

| Công việc | Người thực hiện chủ yếu | Người kiểm/chấp thuận |
| --- | --- | --- |
| Đo discrepancy & thu bằng chứng | Key user, operations analyst | Process owner |
| Dựng document lineage, RCA | SAP functional consultant + integration support | Module lead |
| Định lượng FI/CO/tax/period impact | FI/CO/AP/AR controller | Financial controller |
| Đề xuất reversal/correction theo nghiệp vụ | MM/SD/PP/QM owner | Process owner + FI nếu ảnh hưởng sổ |
| Sửa cấu hình/interface và transport | Functional/configuration/integration team | Change advisory / IT lead |
| Chạy SIT/UAT và hồi quy | Test analyst + business tester | UAT lead và affected owners |
| Xác nhận evidence và đóng ngoại lệ | Discrepancy owner | Reviewer độc lập hoặc người có quyền ký |

Bảng chỉ minh họa cách phân công; thực tế công ty có thể dùng cơ cấu khác. **Không để người trực tiếp tạo/sửa một khoản trọng yếu là người duy nhất chấp thuận và tự xóa lịch sử exception**. Với quyền khẩn cấp, lưu lý do cấp quyền, phạm vi và hậu kiểm.

### 13.2. Kiểm soát sau triển khai

- **Change record:** mô tả root cause, tài liệu version, transport, hệ thống và thời gian có hiệu lực.
- **Release evidence:** test runs và ký duyệt của FI/business, danh sách documents đã/đang ảnh hưởng.
- **Monitoring:** trong những chu kỳ đầu, theo dõi queue fail, duplicate reference, unexplained GR/IR, billing–AR mismatch, stock–G/L delta.
- **Recurring issue control:** nếu lỗi cùng loại tái diễn, mở lại problem/root cause theo quy trình; không chỉ tạo thêm các adjustment cuối tháng.
- **KPI hữu ích:** số case theo loại lỗi, tuổi exception, tỷ lệ tái diễn, khối lượng manual corrections, thời gian từ phát hiện đến nghiệm thu và số downstream reruns. KPI không thay thế chứng từ gốc.

### 13.3. Những việc tuyệt đối cần tránh

1. **UPDATE/DELETE** trực tiếp dữ liệu kế toán/kho hoặc ép trạng thái bảng mà không có document flow.
2. Post **goods receipt, goods issue, invoice hoặc credit giả** nhằm cân tổng không dựa sự kiện hợp lệ.
3. Chạy **FB08** hoặc manual journal để “sửa” một lỗi xuất phát từ MM/SD khi chưa kiểm nghĩa vụ sửa nghiệp vụ nguồn.
4. Retry message chỉ vì “timeout” mà chưa tra hệ thống đích.
5. Đổi **posting date, batch, stock type, UoM hoặc currency** mà không có cơ sở và phê duyệt.
6. Sửa mapping hiện tại rồi nói mọi chứng từ lịch sử đã tự động được hồi tố.
7. Xóa hoặc cập nhật case thành **PASS** trước khi retest các effects FI/CO/GR-IR/AR/AP.
8. Lấy **tổng cuối bằng 0** để bỏ qua dòng item sai, lặp hoặc mất tham chiếu.

## 14. Bài tập tự kiểm tra

Hai bài dưới đây là **hai tình huống độc lập**. Đọc yêu cầu, tính số và thiết kế chuỗi bằng chứng trước khi xem đáp án; không cộng các giá trị của bài A với bài B.

### 14.1. Đề bài A — nhận hàng bị post dư, invoice đang chờ xử lý

Một PO đặt **80 kg** nguyên liệu, đơn giá **150.000 VND/kg**, input VAT giả định **10%**. Warehouse có delivery note và kiểm đếm hợp lệ **70 kg**. SAP đã post GR **80 kg** với điều kiện valuated GR, nhưng **supplier invoice chưa được post**. Kỳ đang mở, vật tư chưa tiêu hao và không có movement khác. Không có credit/return/reversal trước đó.

Yêu cầu:

1. Chênh lệch quantity và giá trị inventory/GR-IR do GR dư là bao nhiêu?
2. Những chứng từ/bằng chứng cần nối với nhau trước khi sửa là gì?
3. Chọn cách sửa giữ lịch sử thay vì dùng kiểm kê khống. Sau correction, PO received/open và giá trị GR/IR trước invoice sẽ là bao nhiêu theo giả định?
4. Gợi ý ba test cases cần chạy: một correction, một retry cùng event và một GR hợp lệ khi 10 kg còn lại thực sự được giao.
5. Nếu FI period đã khóa, người xử lý có được tự đổi posting date về kỳ trước không?

### 14.2. Đề bài B — duplicate invoice từ cùng shipment event

Một SO đặt **90 EA**, đã PGI **50 EA** vào đúng kỳ, còn 40 chưa giao. Giá bán trước VAT **300.000 VND/EA**, VAT đầu ra giả định **10%**. Một billing cho 50 EA đã transfer FI thành công, khách chưa trả tiền. Do replay từ interface, một billing khác cũng cho **50 EA thuộc cùng shipment event** được post; không có PGI thứ hai.

Yêu cầu:

1. Tính revenue net, VAT, AR gross **đúng** sau một billing và số **sai tăng** do billing trùng.
2. Có nên đảo PGI hoặc tạo thêm delivery 40 để hai billing “có nguồn” không?
3. Phải giữ những references nào khi hủy/điều chỉnh billing sai?
4. Mô tả kiểm thử hồi quy chứng minh replay không post lần hai và event mới cho 40 EA vẫn hợp lệ.
5. Nếu invoice trùng đã được kê khai hoặc thanh toán, cần thêm bên phê duyệt/kiểm soát gì?

### 14.3. Đáp án tự đối chiếu

**Bài A:**

1. Chênh lệch **80 − 70 = 10 kg**; giá trị trước VAT **10 × 150.000 = 1.500.000 VND**. Với valuated GR theo giá PO giả định, tồn kho và GR/IR đều bị ghi tăng **1.500.000 VND** theo hai chiều phù hợp. **Chưa có invoice**, nên không được tự tính AP/VAT đã post.
2. PO/item, delivery note và kiểm đếm 70 kg, original material document GR 80, IM stock report, FI inventory/GR-IR posting, chứng từ movement/period và approval.
3. Dùng **đảo/chỉnh GR dư 10 kg bằng chức năng logistics phù hợp** theo trạng thái, giữ reference và posting date; nếu SAP không cho partial correction theo cách dự tính, dùng quy trình thay thế được phê duyệt. Sau cùng net GR **70 kg**, PO open receipt **10 kg** theo giả định, giá trị GR/IR còn Có **70 × 150.000 = 10.500.000 VND** chưa có invoice; inventory nhận net cùng giá trị theo giả định.
4. Test correction: original/reversal net 70, GR/IR 10.500.000, không còn 80; test replay: cùng corrective event ID không tạo reversal mới; test hàng thật đến: event GR 10 kg mới post thành công, net GR **80 kg**, không bị coi là replay.
5. **Không** tự sửa ngày hoặc mở kỳ. Controller quyết định xử lý kỳ đóng theo chính sách và lưu tác động kế toán.

**Bài B:**

1. Một billing 50 EA: revenue net **50 × 300.000 = 15.000.000 VND**; VAT **1.500.000**, AR gross **16.500.000 VND**. Billing thứ hai cùng 50 EA làm **ghi tăng giả** đúng các số **15.000.000 / 1.500.000 / 16.500.000**; nếu cả hai còn hiệu lực, totals sai là net **30.000.000**, VAT **3.000.000**, AR **33.000.000 VND**.
2. **Không.** PGI 50 EA là giao thực, còn 40 chưa giao; duplicate chỉ nằm ở billing/AR, không có căn cứ đảo GI hoặc tạo delivery mới.
3. Source shipment event ID, SO/delivery item, PGI material document, billing hợp lệ, billing trùng, FI accounting documents, cancellation/credit memo reference, tax treatment, phê duyệt và snapshot before/after.
4. Replay cùng event không tạo doanh thu/AR thêm; event mới **khác identity** cho 40 EA (khi đủ điều kiện PGI/bill theo quy trình) phải được xử lý đúng. Kiểm cả API/message log lẫn FI/AR line items.
5. Cần **SD Billing, FI-AR và tax/legal controller** đánh giá cách cancellation/credit và clearing/refund nếu có; không chỉ tạo FI journal đối ứng rồi xóa dấu vết invoice.

## 15. Checklist nghiệm thu cuối cùng

- **RCA:** đã chứng minh sự kiện đầu tiên sai bằng chứng từ nguồn và loại trừ các giả thuyết reporting/cut-off/interface khác chưa?
- **Phạm vi:** system/client, document/item, material/plant/SLoc/batch, company code, currency, kỳ, valuation và stock status đã chốt?
- **Hậu quả:** đã định lượng quantity, inventory value, GR/IR, AP/AR, tax, revenue/COGS, order cost và các kỳ downstream liên quan?
- **Phương pháp:** sửa ở đúng tầng; phân biệt reversal, return, credit/debit memo, reprocess, report mapping và manual FI adjustment?
- **Audit trail:** original–reversal/correction–replacement references, reason, user, approval, posting date, test/change logs đều truy được?
- **Thực thi:** có preconditions, rollback/compensation path, idempotency, xử lý message unknown, kế hoạch khi partial failure?
- **Số liệu:** sau sửa đã đối chiếu cả item và tổng, signed quantities và amounts, không missing/duplicate, không lệch kỳ?
- **Regression:** đã chạy happy path, partial, replay, timeout, negative, reversal, closed-period, permissions và downstream FI/CO khi applicable?
- **Nghiệm thu:** kết quả PASS/FAIL/BLOCKED có evidence, owner và reviewer độc lập; mọi ngoại lệ còn lại có phê duyệt rõ?
- **Phòng ngừa tái diễn:** rule/config/interface được sửa hoặc có kiểm soát bù; có dashboard giám sát và tiêu chí mở lại problem?

**Tiêu chí đạt bài học:** người học phải có thể từ **một sai lệch đã quan sát** truy về **chứng từ và nguyên nhân gốc**, thiết kế **chuỗi correction/reversal/reprocess giữ nguyên lịch sử**, lượng hóa tác động tới **FI/CO và vận hành**, rồi chứng minh bằng **test tái hiện, kết quả trước–sau và regression** rằng sai lệch đã được khép mà không tạo lỗi mới hoặc xóa dấu vết kiểm toán.

