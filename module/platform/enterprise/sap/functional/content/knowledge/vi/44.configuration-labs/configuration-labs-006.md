# Chẩn đoán billing không chuyển sang FI và kiểm chứng sau khi sửa

## 1. Bối cảnh bài thực hành và mục tiêu

Trong quy trình **SAP Sales and Distribution (SD)**, một **billing document** đã được tạo thành công không đồng nghĩa với việc sổ cái **Financial Accounting (FI)** đã nhận bút toán. Nhân viên có thể nhìn thấy hóa đơn bán hàng trên SD, nhưng **customer open item** không xuất hiện, doanh thu trên G/L bằng 0, hoặc màn hình báo **accounting document not created**. Trước khi sửa, tư vấn SAP Functional phải xác định liệu vấn đề xuất phát từ **account determination**, **dữ liệu Business Partner (BP)/material**, **thuế**, **kỳ hạch toán**, **trạng thái chứng từ**, **quyền**, hay **giao tiếp tích hợp**.

Bài thuộc chương **Thực hành cấu hình** trong nghiệp vụ **SAP_FUNCTIONAL**: cấu hình và kiểm chứng quy trình tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất, logistics; **đối chiếu dữ liệu chủ, chứng từ và bút toán giữa các phân hệ** để xác định sai lệch. Bài lab này đặt trọng tâm vào **ranh giới SD billing → FI accounting** và cách chứng minh sau khi khắc phục rằng **đúng hóa đơn, đúng khách hàng, đúng tài khoản, đúng số tiền và đúng kỳ**, không tạo duplicate hay tác động bất thường đến PP/MM/CO.

**Kết quả cần đạt:**

1. Diễn đạt đúng thế nào là **billing chưa chuyển FI**, phân biệt với billing chưa tạo, billing bị hủy, hoặc FI đã post nhưng báo cáo lọc sai.
2. Truy vết **sales order/delivery/PGI → billing document → FI accounting document**, xác định **checkpoint đầu tiên lỗi**.
3. Đọc **accounting transfer status**, **error/application log**, **pricing/account determination analysis**, dữ liệu BP/material và cấu hình liên quan.
4. Phân loại nguyên nhân **CONFIG**, **MASTER_DATA**, **TRANSACTION**, **AUTHORIZATION/TECHNICAL**; tránh mặc định lỗi nào cũng do VKOA.
5. Đề nghị thay đổi tối thiểu theo **change request**, tái hiện trong hệ thống kiểm thử và kiểm chứng cả **bút toán lẫn document flow**.
6. Xây dựng **bằng chứng UAT/regression** và kế hoạch xử lý chứng từ bị treo trong backlog sau khi sửa.

> **Giới hạn về hệ thống:** Lab dùng ví dụ gần với SAP S/4HANA on-premise/Private Edition có quy trình **SD billing thông thường** và FI accounting tích hợp. Transaction **VF03/VF02, VFX3, VKOA, V/08, BP, FB03** được nêu để định hướng cho các hệ thống có SAP GUI; trên S/4HANA Cloud Public Edition phải dùng các **ứng dụng Fiori và configuration activities được hỗ trợ**. Một số hệ thống triển khai **Revenue Accounting and Reporting (RAR)**, **external tax**, eDocument, middleware hoặc luồng billing đặc thù, làm thay đổi thời điểm ghi doanh thu và các bước tích hợp. Không tự áp các bút toán minh họa cho mọi loại hóa đơn hoặc chuẩn kế toán.

## 2. Xác định chính xác vấn đề: những trạng thái dễ bị nhầm

### 2.1. Sáu tình huống khác nhau

| Triệu chứng | Điều có thể kết luận | Điều **chưa** thể kết luận |
|---|---|---|
| Sales order đã tạo nhưng **không có billing document** | Chưa hoàn thành bước billing | Không thể nói billing đã thất bại khi chuyển FI |
| Billing document tồn tại, **accounting status chưa post** | FI transfer chưa hoàn thành hoặc đang bị chặn | Chưa rõ root cause VKOA, master, kỳ, thuế hay kỹ thuật |
| Billing tồn tại, có **error khi release to accounting** | Application validation/posting chưa thành công | Error text ngắn chưa đủ để sửa config |
| Billing đã **canceled/reversed** | Cần kiểm tra document flow và hiệu lực chứng từ | Không tự coi original billing là doanh thu chưa chuyển |
| Billing báo **accounting posted**, FI document tồn tại | Đã có accounting document theo quan hệ gốc–đích | Không bảo đảm G/L, customer, tiền, kỳ đúng |
| FI journal có thật nhưng báo cáo doanh thu/AP-AR không thấy | Có thể do filter company/ledger/period, quyền hoặc account mapping | Không được tạo FI posting lần hai |

Ở **billing thông thường**, khi chuyển accounting thành công, hệ thống tạo chứng từ kế toán liên kết với billing và cập nhật trạng thái. Tuy vậy việc có billing item **chưa đồng nghĩa** phải có dòng revenue trong FI ở mọi kịch bản: có thể là pro forma, billing bị hủy, hoặc một cơ chế ghi nhận doanh thu/thuế đặc thù. Phải đọc **billing type và quy trình doanh nghiệp** trước khi yêu cầu transfer.

### 2.2. Các checkpoint end-to-end

```mermaid
flowchart TD
    A["SD Sales Order / hợp đồng"] --> B["Outbound Delivery nếu theo giao hàng"]
    B --> C["Picking / PGI nếu có"]
    A --> D["Billing dựa trên order, tùy quy trình"]
    C --> E["Billing dựa trên delivery"]
    D --> F["Billing document đã tạo"]
    E --> F
    F --> G["Pricing, tax, partner, accounting checks"]
    G --> H{"Accounting transfer thành công?"}
    H -->|Không| I["Accounting status / error log / blocked billing"]
    I --> J["CONFIG, MASTER, TRANSACTION hoặc TECHNICAL"]
    H -->|Có| K["FI accounting document"]
    K --> L["AR + Revenue + Tax theo loại nghiệp vụ"]
    C --> M["MM/FI: GI giảm tồn và COGS riêng"]
    L --> N["Reconcile SD–FI, ledger, kỳ, currency"]
    M --> N
```

**Phân biệt PGI và billing:** Với bán hàng từ tồn kho, **Post Goods Issue** thường hạch toán giảm tồn và giá vốn; billing thường tạo công nợ phải thu, doanh thu và thuế nếu áp dụng. PGI hoàn tất **không** chứng minh đã ghi doanh thu. Billing chuyển FI thành công **không** chứng minh giá vốn đã hạch toán đúng. Đây là hai đường chứng từ phải kiểm tra độc lập khi đối chiếu.

### 2.3. Những khóa phải ghi ngay từ đầu

| Cấp | Trường cần ghi | Tại sao |
|---|---|---|
| Hệ thống | System/client, release, deployment, integration design | Tránh áp công cụ/quy tắc của môi trường khác |
| Tổ chức | Company code, sales organization, distribution channel, division, plant, controlling area nếu cần | Xác định đúng rule và phạm vi FI/CO |
| Nguồn | Sales order/item, delivery/item, billing document/item, document type | Giữ document flow, loại bỏ nhầm invoice |
| Thời gian | Billing date, posting date, fiscal year/period, pricing date, exchange rate date | Tách kỳ và thời điểm áp dụng giá/tỷ giá |
| Đối tác/vật tư | Sold-to, bill-to, payer, material, tax classification, account assignment groups | Tìm đúng master và account determination |
| Giá trị | Billed quantity, base UoM, net, discount, tax, gross, document currency, local currency | Kiểm chứng tiền và điều kiện tính |
| Trạng thái | Billing, cancellation, accounting transfer, FI document, log timestamp | Xác định bước đầu tiên chưa hoàn tất |
| Liên kết | FI accounting document ID, reference/assignment, reversal/clearing | Kiểm soát không post trùng và có thể truy vết |

**Cảnh báo về thời điểm:** Một số màn hình SD hiển thị dữ liệu theo billing date, FI báo cáo theo **posting period**, còn aging theo trạng thái open/cleared tại một thời điểm. Trước khi tuyên bố “không có FI”, phải tìm FI bằng **tham chiếu chứng từ nguồn** và scope đúng, không chỉ nhìn một dashboard.

## 3. Dữ liệu bài lab: một hóa đơn giả định và một lỗi chuyển FI

### 3.1. Thiết lập môi trường đào tạo

Giả sử môi trường thử nghiệm **QAS**, company code **C001**, sales organization **S100**, distribution channel **10**, division **00**, currency chính **VND**, plant **VN01**, một sales area được gán hợp lệ theo thiết kế. Khách hàng **BP-C101** là payer/bill-to phù hợp và vật tư bán **FG-110**. Hóa đơn bán hàng loại thông thường được phép ghi doanh thu/công nợ; không áp dụng RAR, external tax hoặc giao dịch liên công ty cho **ca chính**.

| Đối tượng | Mã giả định | Vai trò |
|---|---|---|
| Sales order | **SO-701001**, item 10 | Yêu cầu bán 40 EA |
| Outbound delivery | **OD-801001**, item 10 | Giao đủ 40 EA |
| PGI | **GI-601001** | Đã post; đánh giá COGS theo material valuation, **ngoài phép tính billing** |
| Billing | **BIL-901001**, item 10 | Đã tạo, chưa chuyển FI |
| Customer/Payer | **BP-C101** | Customer account assignment group **01** hợp lệ |
| Material | **FG-110** | Material account assignment group **02** hợp lệ |
| Pricing account key | **ERL** | Revenue condition trong cấu hình mô phỏng |
| Chart of accounts | **YCOA** | Chart giả định cho company code C001 |
| Currency | **VND** | Bỏ qua tỷ giá để cô lập lỗi |
| Billing date/posting date | **15/01/2027** | Kỳ **2027/01** giả định đang mở |

**Các mã chỉ phục vụ thực hành**. Chúng không phải số chứng từ thật, không chứng minh rằng mọi company code/sales area/chart đều tồn tại ở SAP. Trong hệ thống thực, hãy thay bằng mã được cấp trên **training client** và đối chiếu dữ liệu master/config đã duyệt.

### 3.2. Giá bán và bút toán mong đợi

Giả sử item có **40 EA**, đơn giá cơ sở **1.250.000 VND/EA**; giảm giá **4%** trên base; VAT đầu ra **8%** *chỉ là giả định riêng của bài học*. Không có phụ phí, freight, nhiều tax jurisdiction, rounding khác hay credit memo.

| Chỉ tiêu | Công thức | VND |
|---|---|---:|
| Base gross before discount | 40 × 1.250.000 | **50.000.000** |
| Discount 4% | 50.000.000 × 4% | **−2.000.000** |
| Net sales / revenue base | 50.000.000 − 2.000.000 | **48.000.000** |
| Output VAT 8% | 48.000.000 × 0,08 | **3.840.000** |
| Customer receivable / invoice total | 48.000.000 + 3.840.000 | **51.840.000** |

Trong mô hình định khoản đơn giản, các account giả định được FI owner xác nhận:

| Định khoản mong đợi khi billing chuyển FI | Nợ (VND) | Có (VND) |
|---|---:|---:|
| **131100 – Phải thu khách hàng** (reconciliation G/L qua BP) | **51.840.000** | |
| **511100 – Doanh thu bán hàng** (qua revenue account determination) | | **48.000.000** |
| **333110 – Thuế GTGT đầu ra** (qua tax account determination) | | **3.840.000** |
| **Tổng** | **51.840.000** | **51.840.000** |

Các số G/L trên chỉ là **dữ liệu giả định** trong QAS. Không coi chúng là tài khoản bắt buộc trong mọi hệ thống hoặc mặc định mọi khoản chiết khấu phải được net trực tiếp vào một tài khoản doanh thu. Trong pricing/accounting thực tế có thể phát sinh thêm dòng doanh thu giảm trừ, freight, tax hoặc account khác; điều cần khẳng định là **net 48 triệu, tax 3,84 triệu, total receivable 51,84 triệu** theo định nghĩa lab và **tổng Nợ = tổng Có**.

### 3.3. Lỗi giả định để học cách khoanh vùng

**BIL-901001 đã tồn tại và còn hiệu lực**, giá và thuế kiểm tra đúng; accounting transfer không thành công. Application log cho biết hệ thống **không tìm được G/L revenue account cho tổ hợp determination key đã chọn**. Dữ liệu BP-C101 và FG-110 được xác nhận có **account assignment groups 01/02**, pricing procedure đã chọn account key **ERL**, sales organization và chart of accounts đúng. Trong ca chính, giả sử **entry VKOA phù hợp với tổ hợp key này còn thiếu**.

Đây là **giả thuyết lab cần xác minh bằng phân tích rule** trước khi thay đổi. Không kết luận chỉ từ câu “Account determination failed” bởi các ca mở rộng ở phần sau có thể giống triệu chứng nhưng do **BP thiếu reconciliation account**, **tax mapping**, **kỳ đóng** hoặc **billing block**.

## 4. Chuẩn bị và quy tắc an toàn trước khi cấu hình

### 4.1. Preflight môi trường

1. Xác nhận **QAS/training tenant, system/client và quyền được cấp**; không trực tiếp sửa production hoặc thử post bằng invoice giả trên production.
2. Đã có **billing document hiện hữu, chưa cancel, FI chưa post**; ghi number/item và timestamp.
3. Có **baseline snapshot**: billing status, document flow, pricing conditions, tax, customer/material/account group, G/L chart và posting period.
4. Định nghĩa **expected result** từ FI/business owner: G/L revenue, AR, tax, net/gross và các tổ hợp cần regression.
5. Ghi **change request / test script / người duyệt**; phân biệt quyền chỉ xem, quyền duy trì customizing và quyền release/post.
6. Có kế hoạch **rollback** (reversal/correction/transport nếu được duyệt) và phương án xử lý chứng từ đã post lỡ hoặc các invoice tồn đọng.

### 4.2. Không tác động sai lớp

| Tình trạng tìm thấy | Lớp xử lý | Tránh làm |
|---|---|---|
| Chứng từ nguồn chưa đủ điều kiện billing/accounting | **TRANSACTION** | Tạo account mapping mới để bỏ qua block |
| VKOA thiếu entry cho một key hợp lệ theo thiết kế | **CONFIG – SD/FI** | Gán account group khác cho customer chỉ để né lỗi |
| Material/customer assignment group sai hoặc thiếu | **MASTER_DATA** | Thêm nhiều entry VKOA để hợp thức hóa master sai |
| Payer BP thiếu company-code data/reconciliation account | **MASTER_DATA – FI/AP-AR** | Chỉnh revenue account trong VKOA |
| FI posting period không mở đúng quy trình | **PERIOD CONTROL/TRANSACTION** | Mở kỳ tùy tiện không có FI approval |
| Tax code/account determination chưa hợp lệ | **TAX CONFIG hoặc MASTER/TRANSACTION** | Sửa giá bán để bù khoản thuế |
| FI document có thật nhưng dashboard không thấy | **REPORT/SCOPE** | Release/post billing lần hai |
| Interface/queue callback đang lỗi | **TECHNICAL/INTEGRATION** | Gửi lại như invoice mới khi chưa tìm target document |

**Nguyên tắc cốt lõi:** Chỉ thay đổi cấu hình sau khi có **business key thực tế đã được xác nhận**, **mục tiêu hạch toán**, và **bằng chứng hiện trạng rule thiếu/sai**. Thay đổi master/config có thể tác động **tất cả billing documents cùng tổ hợp**, vì thế cần phép thử hồi quy.

## 5. Lab 1 — Xác minh billing đã tạo nhưng chưa chuyển FI

### 5.1. Truy document flow thay vì suy từ báo cáo

Trên hệ thống hỗ trợ SAP GUI, có thể mở billing bằng **VF03** hoặc ứng dụng Fiori để xem billing document. Hãy đối chiếu **header và item** của BIL-901001 với source reference:

1. Billing type có thuộc **nhóm hóa đơn phải tạo accounting** theo nghiệp vụ hay chỉ là **pro forma** hoặc chứng từ có xử lý đặc biệt?
2. Billing **còn hiệu lực hay đã bị cancel**? Có cancellation document, credit/debit memo hay invoice kế tiếp không?
3. Accounting status chính xác là gì: **not transferred, error, blocked, posted** hay trạng thái chuyên biệt của bản phát hành?
4. Item có **quantity 40 EA**, net 48 triệu, tax 3,84 triệu, payer BP-C101, currency VND, company code C001 và posting date kỳ 2027/01 không?
5. Source sales order/delivery/PGI hợp lệ và không có document reference bị thiếu hoặc bị thay đổi không?
6. Trong document flow có **accounting document** không? Nếu có, hãy kiểm tra quan hệ và status thực, **không post/release lần hai**.

**Bằng chứng cần lưu:** Billing header/item, document flow, accounting status, tình trạng cancel/reversal, số document và item, snapshot timestamp. Mục tiêu là chỉ ra: **SD billing có, FI target chưa có**, không phải chỉ là một dashboard chưa refresh.

### 5.2. Tìm danh sách billing blocked for accounting

Trong một số hệ thống, **VFX3** giúp xem danh sách **billing documents bị chặn/chưa chuyển sang accounting**; nếu deployment không có thì dùng app **Manage Billing Documents/Release Billing Documents to Accounting** hoặc chức năng giám sát tương đương được cấp quyền. Tra BIL-901001 và:

- Ghi **billing number/type, company code, accounting transfer status, error text**, business context và thời điểm cuối được thử.
- Phân biệt **chưa từng release** với **đã release nhưng lỗi**; một số quy trình có **posting block** do loại billing hoặc workflow, không phải lỗi xác định G/L.
- Nếu có nút **Release to Accounting**, **không bấm thử liên tiếp** trước khi xác minh error và FI target. Chạy thử có kiểm soát ở QAS khi đã bảo đảm kịch bản được phép.
- Nếu document không nằm trong danh sách blocked nhưng FI vẫn chưa thấy, tìm theo **document reference, company code, fiscal year, ledger và ngày post**. Không coi danh sách vắng mặt là bằng chứng FI không tồn tại.

**Điểm dừng an toàn:** Nếu đã có FI accounting document liên kết, chuyển thẳng sang **đối chiếu nội dung bút toán** ở phần 11; không coi đây là case release bị lỗi.

### 5.3. Đọc error log theo nguyên văn

Ghi **message class/number, field/key, log object, timestamp, user/process** nếu có. Một lỗi “G/L account is missing” có thể xuất hiện tại:

| Vị trí thông báo | Hướng phân tích ban đầu |
|---|---|
| SD revenue account determination | Pricing account key, account determination procedure, tổ hợp VKOA và master assignment groups |
| Customer line / receivables | BP payer/company code role, reconciliation G/L, account status |
| Tax line | Tax code, tax procedure, account key và tax account determination |
| FI validation/substitution | Profit center, cost center, segment, business area, CO requirement |
| Posting period/authorization | Kỳ FI, user quyền post, document type/company code |
| Interface/middleware | Receiver application error, status queue, target journal, duplicate check |

Không gán nhãn lỗi chỉ bằng **đoạn text rút gọn**. Với application log, cần tra **thành phần nào đang xác định account**, **input của determination** và **account được kỳ vọng**.

### 5.4. Xác định “chưa chuyển” hay “đã chuyển nhưng report sai”

Thực hiện ba phép tìm độc lập:

1. **Document flow** của billing: FI document ID hoặc accounting reference đã có chưa?
2. **FI journal display** (ví dụ FB03 hoặc Fiori journal display nếu có): có document với billing reference, company code và fiscal year đúng không?
3. **FI line-item report**: chọn đúng **ledger, posting period, company code, G/L, payer/customer, debit/credit và reversal**. Nếu journal có mà báo cáo không thấy, kiểm tra báo cáo trước khi thử transfer lại.

Trong ví dụ chính, kết quả tiền đề phải là: **BIL-901001 tồn tại, accounting transfer failed và chưa có FI target hợp lệ**. Nếu tiền đề không đúng, không tiếp tục lab theo nhánh VKOA.

## 6. Lab 2 — Truy account determination: từ condition đến VKOA

### 6.1. Vai trò của pricing procedure trong revenue account

Ở quy trình SD billing thông thường, **pricing procedure** xác định các condition tính giá/giảm trừ/thuế. Một số condition liên quan accounting có **account key** như **ERL** cho revenue trong các cấu hình chuẩn. SAP sử dụng **account determination logic/condition technique** để xác định G/L theo account key và các thuộc tính của billing. **Không phải mọi pricing condition tạo một G/L line trực tiếp**; một số condition chỉ là thống kê, inactive, hoặc được net/aggregate theo rule.

Chuỗi phân tích khái quát cho ca chính:

```mermaid
flowchart LR
    A["Billing BIL-901001 / item 10"] --> B["Pricing procedure + active conditions"]
    B --> C["Account key ERL"]
    A --> D["Payer BP-C101, customer account group 01"]
    A --> E["Material FG-110, material account group 02"]
    A --> F["Sales area + chart of accounts YCOA"]
    C --> G["Revenue account determination procedure / access"]
    D --> G
    E --> G
    F --> G
    G --> H{"Entry phù hợp được tìm thấy?"}
    H -->|Không| I["Error: missing account mapping"]
    H -->|Có| J["Revenue G/L theo chính sách"]
    J --> K["FI posting validation và journal"]
```

Sơ đồ phản ánh **ý nghĩa** của quá trình; trong một SAP client có thể có nhiều **condition tables/access sequences**, quy tắc dùng **KOFI/KOFK** hoặc cấu hình khác, và không phải tất cả thuộc tính được sử dụng trong mọi access. **Key thực tế phải được đọc từ account determination analysis** của chính document.

### 6.2. Thu thập từng đầu vào trước khi sửa

| Thông tin | Ca lab giả định | Cần xác minh trên hệ thống |
|---|---|---|
| Billing type | Invoice thông thường, post FI | Có bị posting block hoặc loại trừ accounting? |
| Pricing procedure | Đã xác định phù hợp | Condition active nào tạo revenue? |
| Account key | **ERL** | Có đúng ở condition cần accounting không? |
| Customer account assignment group | **01** | Lấy từ customer/BP sales-area data và chứng từ thực tế |
| Material account assignment group | **02** | Lấy từ material sales data và item thực tế |
| Chart of accounts | **YCOA** | Company code mapping đang dùng trong FI |
| Sales organization | **S100** | Có nằm trong access key theo customizing thực tế? |
| Expected revenue G/L | **511100** | FI owner đã phê duyệt, tồn tại và hợp lệ trong company code |
| Actual determination result | **No entry found** | Log/analysis chỉ ra access step/key thiếu |

**Chốt thiết kế account mapping:** Không tự lấy G/L từ một hóa đơn thành công có **account key hoặc organizational key khác**, rồi kết luận account đó phù hợp. Phải có **chart of accounts và nghiệp vụ** đã được duyệt cho tổ hợp đang lỗi.

### 6.3. Kiểm tra pricing/account assignment trước VKOA

1. Xem **pricing conditions ở billing item**; kiểm tra base price, discount, tax, account key và trạng thái **active/inactive/statistical**.
2. Truy **account determination analysis** nếu môi trường cho phép; ghi rõ **procedure, condition type, access step**, bảng khóa đã thử và tổ hợp không tìm thấy.
3. Xem **payer/customer sales area data**: customer account assignment group có phải 01 không; chú ý sold-to và payer có thể khác nhau.
4. Xem **material sales data**: material account assignment group có phải 02 không; kiểm tra sales organization/distribution channel có phù hợp không.
5. Xem **company code/chart of accounts**, revenue account master và điều kiện FI đối với G/L.
6. Xác minh account determination rule thực hiện cho billing item/condition nào; **nếu có nhiều item hoặc nhiều account keys**, kiểm tra từng dòng. Một item thành công không bảo đảm toàn header chuyển FI được.

**Đối chứng:** Chọn một billing item hợp lệ trước đó trong QAS có **cùng tổ hợp determination key**, chỉ dùng để đọc. Nếu item đối chứng post FI thành công, phải so thêm **validity, billing type, condition, user exit/enhancement, document status** trước khi kết luận thiếu entry.

### 6.4. Kiểm tra cấu hình VKOA ở môi trường có hỗ trợ

Trong SAP GUI của một số deployment, **VKOA** là điểm vào để hiển thị hoặc duy trì **revenue account determination**. Khi đọc, ghi:

- **Account determination procedure/condition type**, account key và thứ tự các access liên quan.
- **Chart of accounts, sales organization** và các trường khóa thực sự có trong access; không ghép tùy ý nhiều trường nếu rule không xét chúng.
- **Customer/material account assignment group** tại **billing runtime**.
- **G/L account** được mapping, tình trạng G/L master, restriction hoặc validity liên quan.
- **Existing entries** cho các tổ hợp gần kề để kiểm thử phạm vi ảnh hưởng.

Trong ca chính, giả sử analysis xác nhận access áp dụng cần tổ hợp **YCOA / S100 / 01 / 02 / ERL** và hiện không có entry phù hợp, trong khi kế toán duyệt G/L **511100**. Điều quan trọng không phải việc “điền số tài khoản 511100” mà là **chứng minh đúng access key và tính phù hợp của tài khoản theo business design**.

### 6.5. Không đồng nhất VKOA với tất cả các tài khoản FI

| Dòng FI cần tạo | Nguồn determination thường gặp | Nếu lỗi, kiểm tra |
|---|---|---|
| **Revenue** | SD revenue account determination theo account key/assignments, ví dụ VKOA | Pricing condition, account key, customer/material account groups, chart/entry |
| **Customer receivable** | BP/customer master, reconciliation account và FI rules | Payer BP company code view, reconciliation G/L, posting block |
| **Output tax** | Tax procedure/code/account key và tax account determination | Tax base, tax code, tax account mapping, country/jurisdiction |
| **Profitability/CO assignment** | Document assignment, profitability segment, profit center derivation, validation | Mandatory CO fields, substitutions và controlling master |
| **COGS và giảm inventory tại PGI** | MM valuation/account determination theo GI | PGI material document, price control, inventory/COGS G/L; **không phải VKOA revenue** |

Nếu **revenue account** đã được tìm thấy nhưng vẫn không post FI, kiểm tra **bước FI validation tiếp theo** thay vì thêm nhiều VKOA entries.

## 7. Lab 3 — Xác minh master data và transaction dependencies

### 7.1. Customer/BP: người chịu công nợ có đủ dữ liệu?

Kiểm tra **BP-C101** đúng vai trò **customer/payer** và company code/sales area tương ứng. Tùy triển khai, BP cần dữ liệu sales area, company code, reconciliation account, tax classification, payment terms, posting block và các thuộc tính khác. Một billing document có **revenue VKOA đúng** vẫn có thể lỗi nếu **FI không tạo được customer receivable line**.

Thực hành đối chứng:

- Nếu billing khác cho **cùng company/sales key** và **payer BP-C101** đều lỗi, nhưng với payer có dữ liệu FI đầy đủ lại thành công, kiểm tra **BP master**.
- Nếu BP-C101 chỉ có sales data, **thiếu reconciliation account ở company-code view**, đây là vấn đề **master data/FI**, không phải “VKOA thiếu doanh thu”.
- Nếu payer có **posting block** hoặc customer master không hợp lệ cho kỳ đó, kiểm tra reason/status và quy định mở khóa; không chỉnh cấu hình account determination để vượt block.

**Không được tự tạo vendor/customer line bằng G/L journal thủ công để thay transfer**: cần giữ **AR subledger** khớp FI-GL và customer open item.

### 7.2. Material: account assignment group và dữ liệu bán hàng

Kiểm tra **FG-110** tại đúng sales organization/distribution channel; **material account assignment group 02** phải đúng thiết kế. Nếu master bị nhập thành group 03 và key 03 không có revenue G/L, việc **thêm một VKOA entry cho group 03 chỉ để billing chạy** có thể khiến cả nhóm 03 được hạch toán sai. Sửa **master** khi nhóm 02 mới là giá trị nghiệp vụ đúng; ngược lại nếu 03 thực sự hợp lệ và thiếu cấu hình theo thiết kế, cần chỉnh **CONFIG**.

Kiểm tra thêm material status, tax classification, UoM và các thông tin cần cho billing. Khi có **nhiều items**, một item master lỗi có thể chặn việc transfer accounting của **toàn chứng từ**, tùy cơ chế xử lý.

### 7.3. Transaction status, kỳ và quyền

| Nguyên nhân | Bằng chứng cần lấy | Cách xử lý định hướng |
|---|---|---|
| **Billing posting block** | Billing type, header/item status, reason, workflow | Gỡ block bằng bước/phê duyệt nghiệp vụ được quy định |
| **Posting period closed** | Company code, fiscal period, accounting posting date, FI posting control | Chọn kỳ hợp lệ theo chính sách hoặc xin FI approval; không tự mở kỳ |
| **Document cancelled** | Cancellation reference, document flow | Xác định bản có hiệu lực và cần post hay không |
| **Accounting already posted** | FI document ID, status và G/L lines | Đối chiếu target, không release lần hai |
| **Pricing/quantity incomplete** | Condition mandatory, billing item values, source document | Sửa nguồn/rebill theo quy trình, không tạo mapping bừa |
| **Authorization** | User/role, business catalog, authorization message | Security owner xử lý, không đổi FI account để né quyền |
| **Profit center/cost object required** | FI validation message, derivation, master validity | Kiểm tra assignment/substitution và object master |
| **Business data cross-company** | Company code assignment, partner/sales org, intercompany billing type | Định tuyến đúng quy trình liên công ty hoặc chứng từ cần dùng |

**Phải đọc chính xác message và trạng thái**: cùng symptom “không chuyển FI” có thể cần **gỡ posting block**, **bổ sung master**, **mở kỳ theo phê duyệt**, hoặc **sửa account mapping**. Một bút toán không thành công **không chứng minh** tất cả checks khác sẽ thành công sau sửa đầu tiên.

### 7.4. Thuế và tiền tệ

Trong ca chính, output VAT giả định **3.840.000 VND** và document currency VND. Nếu SD pricing tính VAT đúng nhưng FI tax posting báo **missing tax G/L**, phải điều tra **tax determination/account mapping**, không thay revenue VKOA. Nếu company code currency khác billing currency, phải đối chiếu **exchange rate type/date/quotation, local/group currency amounts và rounding**; không cộng hai currency types vào revenue.

Nếu **tax rate phụ thuộc luật/quy trình địa phương**, chỉ FI/Tax owner được xác nhận rate và tax code áp dụng theo **ngày nghiệp vụ**. Số 8% ở đây là giả định số học, không phải khuyến nghị pháp lý.

## 8. Lab 4 — Lập và áp dụng thay đổi cấu hình tối thiểu có kiểm soát

### 8.1. Tiền điều kiện trước khi sửa

Chỉ tiếp tục nhánh **VKOA** nếu có đủ bằng chứng:

1. Billing **BIL-901001/item 10 còn hiệu lực** và chưa có FI posting hợp lệ.
2. Giá, thuế, currency, payer, material và accounting date đúng kịch bản.
3. Pricing condition tạo revenue dùng **account key ERL** hợp lệ.
4. Customer account assignment group **01** và material group **02** được xác nhận đúng.
5. Analysis chỉ ra **entry revenue account determination thiếu/sai**, **không phải** customer reconciliation, tax, CO hoặc posting period.
6. G/L dự kiến **511100** được FI/business owner phê duyệt cho chart **YCOA**, account group và posting scenario.

Nếu bất kỳ điều kiện nào chưa đạt, đánh dấu **ROOT_CAUSE_UNCONFIRMED** và hoàn thiện điều tra. Không thay đổi customizing bằng thử–sai.

### 8.2. Phiếu thay đổi cấu hình

| Trường | Nội dung cho lab |
|---|---|
| Change ID | **CR-SD-FI-202701-006** (giả định) |
| Mục đích | Bổ sung revenue G/L mapping cho invoice thường |
| Source | Billing BIL-901001/item 10, tài liệu error analysis |
| Determination key | **YCOA / S100 / group customer 01 / group material 02 / ERL** theo access thật sự |
| G/L target | **511100** (được duyệt trong hệ thống giả định) |
| Lý do | Entry cần có theo business design nhưng thiếu ở QAS |
| Môi trường thực hiện | DEV/config environment theo quy trình, transport/test sang QAS nếu áp dụng |
| Người phê duyệt | SD Functional owner + FI GL owner; change manager nếu yêu cầu |
| Rủi ro | Ảnh hưởng hóa đơn khác cùng determination key |
| Đối chứng | Billing cùng key và billing khác account key/material group |
| Rollback | Phương án change/reverse được xét theo transport và chứng từ đã post |

### 8.3. Trình tự thay đổi trong môi trường được cấp quyền

1. Trên **configuration client phù hợp**, đọc entry hiện có và export/screenshot baseline, giữ transaction key/access step.
2. Xác nhận **G/L 511100** tồn tại cho chart/company code tương ứng, account type/posting rule hợp lệ và có quyền post theo yêu cầu.
3. Bổ sung/chỉnh **duy nhất entry được phê duyệt** bằng VKOA/configuration activity phù hợp cho đúng access. **Không tạo account-key mới** nếu không có yêu cầu và không sửa các tổ hợp khác.
4. Gắn thay đổi với **transport/change request** nếu quy trình vận hành yêu cầu; quản lý sequencing với các config thay đổi phụ thuộc.
5. Cho **FI checker** so **key trước/sau**, account target, tác động trên các nhóm khách hàng/vật tư khác.
6. Chuyển sang QAS bằng cách quản trị được phép; xác minh entry đúng client/tenant đang dùng để test.
7. Thực hiện **account determination analysis lại** trên ca chính và trường hợp đối chứng, tìm được **G/L mong đợi** trước khi release billing.

**Lưu ý quan trọng:** Đây là checklist thực hành cấu hình, không phải một lệnh thao tác cụ thể có thể chạy ở mọi môi trường. SAP Cloud Public Edition có thể không cung cấp VKOA hoặc transport theo cách truyền thống; dùng **SSCUI/configuration activity/workflow của tenant** khi được hỗ trợ.

### 8.4. Kiểm soát không tạo side effect

Lập bảng ảnh hưởng trước khi test:

| Scenario | Key khác biệt | Dự kiến |
|---|---|---|
| **S1 – Ca chính** | YCOA/S100/01/02/ERL | Revenue 511100, transfer FI thành công |
| **S2 – Cùng tổ hợp** | Một billing khác cùng key, chưa post | Chọn cùng revenue G/L theo thiết kế |
| **S3 – Material group khác** | 01/03/ERL | Giữ nguyên mapping hiện có của group 03 |
| **S4 – Customer group khác** | 02/02/ERL | Giữ nguyên mapping của customer group 02 |
| **S5 – Account key khác** | 01/02/key khác | Không vô tình chuyển sang account 511100 |
| **S6 – Payer thiếu FI data** | Revenue mapping đúng, reconciliation master thiếu | Vẫn phải phát hiện/chặn lỗi BP, không “pass” giả |

Một entry **quá tổng quát ở access có độ ưu tiên cao hơn** có thể bắt các tổ hợp ngoài mong muốn. Regression phải kiểm tra **account determination result** cho những case lân cận, không chỉ ca chính.

## 9. Lab 5 — Release billing to accounting sau khi sửa

### 9.1. Kiểm tra cuối ngay trước khi release

Sau khi configuration entry được duyệt và đã có ở **QAS**, cần một checkpoint **Go/No-Go**:

| Điều kiện | Giá trị mong đợi |
|---|---|
| Billing document | **BIL-901001** chưa bị hủy, item 10 hợp lệ |
| Accounting status | Chưa post FI, đang chờ xử lý lỗi cũ |
| FI target | **Chưa có FI accounting document hợp lệ** tham chiếu billing |
| Revenue determination | ERL và key được duyệt tìm G/L **511100** |
| Payer/company data | BP-C101 đủ dữ liệu FI, reconciliation G/L giả định **131100** |
| Tax | VAT đầu ra **3.840.000 VND**, tax G/L giả định **333110** có mapping phù hợp |
| Currency | VND, không có conversion trong ca chính |
| Accounting date | 15/01/2027, kỳ 2027/01 được kiểm soát và **mở** trong training system |
| Approval | CR-SD-FI-202701-006 đã được FI và SD owner chấp thuận |

Nếu cùng billing đã post FI, **dừng ngay**. Lỗi dashboard, sai report filter hay thông điệp phản hồi chậm **không** cho phép tạo lại business posting.

### 9.2. Thực hiện release trong hệ thống được cấp quyền

1. Mở **billing document** bằng transaction/app được hỗ trợ; ghi số chứng từ, type, trạng thái và thông báo lần cuối.
2. Trên QAS, chọn tác vụ **Release to Accounting** hoặc xử lý lại blocked billing bằng cơ chế chuẩn tương ứng. Trong một số môi trường SAP GUI có thể dùng **VF02** đối với billing riêng lẻ hoặc **VFX3** để theo dõi/giải quyết backlog; không giả định mọi tenant có cùng nút.
3. Quan sát **kết quả release**; nếu có lỗi mới, ghi nguyên văn error và **không sửa thêm bừa**. Một lần sửa revenue account có thể làm lộ bước kiểm tra FI tiếp theo (tax, cost center, reconciliation account, period).
4. Khi hệ thống báo thành công, mở lại **document flow/accounting transfer status** bằng thao tác đọc độc lập, không dựa vào một thông báo popup.
5. Ghi **FI accounting document number + fiscal year + company code**, reference billing, posting date, user/time và nguồn log.
6. Kiểm tra các dòng accounting trên FI/GL. Chỉ khi journal đã được tìm thấy với đủ bút toán và trạng thái, mới đánh dấu **TRANSFER_POSTED**.

**Tránh xử lý “release hàng loạt” ngay sau thay đổi**: thử đúng một billing được kiểm soát, kiểm tra hồi quy, rồi lập danh sách backlog và phạm vi release có phê duyệt. Nếu có job chạy song song, phải biết liệu job đã tự xử lý chứng từ trước khi người dùng bấm release.

### 9.3. Điều kiện thành công của riêng ca chính

Với giả định tính toán mục 3, kết quả mong đợi:

\[
\text{AR}=40\times1.250.000\times(1-0{,}04)\times(1+0{,}08)
=51.840.000\ \text{VND}.
\]

\[
\text{Revenue}=48.000.000\ \text{VND},
\quad
\text{Output VAT}=3.840.000\ \text{VND}.
\]

**Kết quả kế toán minh họa:** Nợ **131100 = 51.840.000**, Có **511100 = 48.000.000**, Có **333110 = 3.840.000**. Tổng hai bên cùng **51.840.000 VND**. Phép tính này kiểm soát **số học**; người kiểm thử vẫn phải chứng minh **các G/L đó đúng theo chart/accounting policy**, không chỉ cân bằng.

Nếu FI chia revenue thành nhiều tài khoản theo điều kiện, chênh lệch giảm trừ hoặc segment mà chính sách cho phép, cần đối chiếu **các thành phần hợp lệ** thay vì ép mọi dòng đúng về mô hình ba dòng.

### 9.4. Nếu release vẫn thất bại

Không coi đổi VKOA là sửa thành công chỉ vì revenue determination giờ tìm được account. Thực hiện:

1. Ghi **new error message**, xác định checkpoint mới.
2. So **current runtime key** với kết quả trước sửa — master/condition đã bị thay đổi trong lúc test hay chưa?
3. Kiểm tra **reconciliation account BP, tax account mapping, FI validations, profit center/CO assignment và kỳ**.
4. Xác nhận **target journal** vẫn chưa được post trước khi thử lại.
5. Cập nhật incident với **root cause thứ hai nếu có**; request/phê duyệt thay đổi thêm nếu vượt phạm vi CR ban đầu.
6. Chỉ test lại khi nguyên nhân mới được xác nhận và cách xử lý được duyệt.

Một hóa đơn có thể lần lượt lỗi **revenue account**, sau đó **tax account**, rồi **period**. Cần lưu **chuỗi phát hiện**, không báo thành công giả sau sửa đầu tiên.

## 10. Lab 6 — Đối chiếu SD billing với FI, AR, thuế và giá vốn

### 10.1. Xác minh accounting transfer thật sự

Sau release, thu ít nhất **ba lớp bằng chứng**:

**Lớp SD:** BIL-901001/accounting transfer status biểu hiện thành công, document flow hiển thị FI document và không có cancellation. Quantity, net, tax, gross ở billing item đúng giá đã duyệt.

**Lớp FI-GL:** Journal ID có reference tới billing, đúng company code C001, kỳ 2027/01, currency VND và sổ/ledger thích hợp; amount debit-credit cân bằng, G/L/account assignment đúng, không có bất thường tax hoặc validation.

**Lớp FI-AR:** BP-C101 có một **customer open item** hợp lệ với **51.840.000 VND** trước thanh toán, đúng due date/payment terms theo master và billing; nếu đã được clearing, phải đọc clearing document thay vì buộc open item còn tồn tại. Không kết luận FI thành công chỉ dựa trên revenue line mà thiếu AR.

### 10.2. Mẫu reconciliation theo nguồn

| Chỉ tiêu | SD billing | FI/AR/tax mong đợi | Kết luận khi đúng |
|---|---:|---:|---|
| Billing quantity | **40 EA** | Không đối chiếu với số tiền FI trực tiếp | Quantity khớp source document |
| Net amount | **48.000.000 VND** | Có revenue net phù hợp **48.000.000** | Không nhầm discount/base |
| Output tax | **3.840.000 VND** | Có output tax theo rule **3.840.000** | Tax base/rate/G/L đúng |
| Gross amount | **51.840.000 VND** | Customer AR debit **51.840.000** | Payer/reconciliation đúng |
| FI posting date | 15/01/2027 | 15/01/2027 trong kỳ được duyệt | Không lệch cut-off |
| Currency | VND | VND | Không trộn local/group amounts |
| Document status | Posted; not canceled | FI posted, không có reversal ngoài dự kiến | Có liên kết nguồn–đích |
| Accounting reference | BIL-901001 | Một FI journal tương ứng theo quy tắc | Không tạo thêm duplicate |

Chênh lệch kiểm soát đối với ca minh họa:

\[
\Delta_{\text{Revenue}}
=\text{FI revenue compatible total}-\text{SD net billed}
=48.000.000-48.000.000=0.
\]

\[
\Delta_{\text{AR}}
=\text{FI customer amount}-\text{SD gross}
=51.840.000-51.840.000=0.
\]

\[
\Delta_{\text{Tax}}
=3.840.000-3.840.000=0\ \text{VND}.
\]

Trong production, phép so phải đồng nhất **status/cancel/credit, billing/posting date, currency type, accounting principle, tax rule và rounding**. Đừng lấy một revenue G/L line nếu billing có nhiều revenue account hợp lệ; tổng theo nhóm account được duyệt mới là baseline.

### 10.3. Đối chiếu inventory và COGS riêng

Giả sử ca đào tạo có **standard cost = 750.000 VND/EA** và PGI 40 EA đã thành công. Chi phí giá vốn kinh tế đơn giản:

\[
\text{COGS}=40\times750.000=30.000.000\ \text{VND}.
\]

Trong kịch bản GI hàng hóa chuẩn được định giá theo standard price, có thể có bút toán **Nợ COGS 30 triệu / Có Inventory 30 triệu** tại PGI (tài khoản và kỳ tùy cấu hình). **Đây là bút toán từ goods issue**, không phải dòng doanh thu mới khi release billing.

| Nhánh | Được kiểm tra ở đâu? | Kết quả trong giả định |
|---|---|---|
| **SD billing → FI** | Billing/accounting doc, AR, revenue, tax | 51,84 triệu AR, 48 triệu revenue, 3,84 triệu tax |
| **Delivery PGI → MM/FI** | Goods movement/material document, inventory/COGS | Giảm tồn và COGS 30 triệu |
| **Gross profit sơ bộ** | Doanh thu chưa thuế − COGS trên cùng cơ sở | 48 − 30 = **18 triệu VND** |

**Không** lấy gross invoice 51,84 triệu trừ COGS 30 triệu làm gross margin; **3,84 triệu VAT không phải revenue**. Chênh lệch giá thành thực tế, freight, returns, allocations hoặc khác kỳ có thể làm lợi nhuận thực tế khác ví dụ. Nếu PGI/COGS sai mà billing→FI đã đúng, phải mở **issue riêng** ở MM valuation/logistics, không sửa VKOA để bù.

### 10.4. Đối chiếu profit center, segment và CO/PA

Nếu môi trường dùng **profit center reporting** hoặc **Margin Analysis/CO-PA**, ngoài việc G/L và net đúng, cần kiểm tra:

- Profit center/segment trên journal có thuộc đúng sales item/material/business responsibility không?
- Các tài khoản revenue/cost dùng đúng **CO/PA characteristics và profitability segment** theo thiết kế không?
- Dòng FI có bị **validation/substitution** đổi object mà màn hình billing không thể hiện không?
- Giá vốn từ PGI và doanh thu billing có được so trên **cùng product, plant/profit center, posting period** không?

**Tổng doanh thu toàn company có thể đúng** nhưng doanh thu từng profit center sai. Nghiệm thu không chỉ nhìn grand total mà cần drill xuống **document/item/account assignment**.

## 11. Ma trận root cause khi billing không chuyển FI

| Nhóm | Triệu chứng cụ thể | Bằng chứng quyết định | Owner/hướng xử lý |
|---|---|---|---|
| **CONFIG – Revenue determination** | Missing revenue G/L cho key hợp lệ | Pricing account key và VKOA analysis không tìm entry cần có | SD/FI Functional, sửa rule có change request |
| **MASTER – Customer/BP** | Không post customer receivable line | Payer thiếu company-code view hoặc reconciliation account | BP/FI master owner bổ sung theo duyệt |
| **MASTER – Material** | Account group thiếu/sai gây tìm sai entry | Material sales-area assignment group không hợp lệ | Product master owner sửa đúng group |
| **CONFIG/MASTER – Pricing** | Condition account key không được xác định | Pricing procedure, condition type, access và condition record | Pricing Functional xác định rule hay record sai |
| **TAX** | Tax condition có nhưng không tìm được tax account | Tax code, procedure/account key, tax posting log | Tax/FI Functional, kiểm chứng tax mapping |
| **TRANSACTION – Posting block** | Billing đã tạo nhưng bị chặn accounting | Billing header/type, block reason/status | Sales billing owner release theo approval |
| **PERIOD** | FI posting period closed | Posting date, company code period settings | FI close owner, chọn kỳ đúng/xử lý ngoại lệ |
| **TRANSACTION – Cancelled** | Hóa đơn gốc bị hủy | Cancellation document reference | Xác định invoice có hiệu lực trước khi post |
| **FI VALIDATION/CO** | Missing required profit center/cost center | Validation log, accounting object derivation | FI/CO owner kiểm tra master/config/assignment |
| **AUTHORIZATION** | User không được post/transfer | Authorization error/role | Security owner, không đổi account |
| **TECHNICAL/INTERFACE** | Có outbound request nhưng chưa có target | Queue/message/application error, correlation | Integration owner, reprocess chống trùng |
| **REPORTING** | FI journal tồn tại nhưng report không có | Document flow, ledger/company/date/filter | Report owner sửa query/filter |
| **ACCOUNT POSTING RESTRICTION** | G/L xác định được nhưng không cho hạch toán | G/L master/status, company-specific settings, validations | FI master owner xử lý theo policy |
| **MULTI-CAUSE** | Sửa VKOA xong lỗi tax/reconciliation account | Chuỗi errors trước/sau và log theo checkpoint | Phân rã từng root cause, không bỏ qua kiểm chứng |

### 11.1. Cây quyết định thực hành

```mermaid
flowchart TD
    A{"Billing document có và còn hiệu lực?"} -->|Không| B["Sửa nghiệp vụ tạo/cancel billing"]
    A -->|Có| C{"Có FI accounting document liên kết?"}
    C -->|Có| D["Đối chiếu FI/AR/tax và report filters"]
    C -->|Không| E{"Accounting status có block/error?"}
    E -->|Block| F["Kiểm tra loại billing, workflow, posting block"]
    E -->|Error| G["Đọc error log và account derivation"]
    E -->|Không rõ| H["Kiểm tra background job, queue, status"]
    G --> I{"Lỗi ở dòng nào?"}
    I -->|Revenue| J["Pricing account key + VKOA + assignments"]
    I -->|Customer| K["BP payer + reconciliation G/L"]
    I -->|Tax| L["Tax code + tax account mapping"]
    I -->|FI/CO validation| M["Period, profit center, object, auth"]
    J --> N["Sửa đúng root cause được phê duyệt"]
    K --> N
    L --> N
    M --> N
    F --> N
    H --> N
    N --> O["Controlled release + readback + reconciliation"]
```

**Heuristic không phải quyết định tự động:** Nếu lỗi báo missing G/L, cần biết là **G/L revenue, customer recon, tax, hay cost object**. Không có thông tin này thì trạng thái điều tra còn **UNDETERMINED**.

## 12. Những lỗi phổ biến khi “sửa xong” nhưng vẫn sai

### 12.1. Transfer success không đồng nghĩa accounting đúng

Hệ thống có thể post journal thành công nhưng vào **G/L revenue không phù hợp** nếu người cấu hình mapping nhầm tài khoản. Bằng chứng cần có:

- Accounting document có **một reference** đúng tới billing còn hiệu lực.
- **G/L 511100** đã được FI owner duyệt cho key 01/02/ERL; không chỉ là account active bất kỳ.
- Tổng **Nợ/Có 51,84 triệu**, doanh thu net 48 triệu, thuế 3,84 triệu, BP-C101 đúng và có cost/profit assignment theo business rule.
- Company/ledger/period/currency đúng; FI không có chứng từ trùng/đảo ngoài kỳ vọng.

Nếu document đã post **sai G/L** trước khi phát hiện, thay đổi VKOA **không tự sửa bút toán đã hạch toán**. Cần đánh giá **reversal/correction** theo quy trình SD/FI và xử lý ảnh hưởng thuế, AR, audit trail theo phê duyệt.

### 12.2. Không tạo lại invoice để né backlog

Khi billing BIL-901001 đang bị lỗi transfer, tạo **billing BIL-901002** cùng source delivery rồi chuyển FI có thể gây **double invoicing** nếu bản cũ không được hủy đúng và document flow cho phép. Không dùng cách này để “làm nhanh”. Ưu tiên xử lý **tài liệu đang có** theo chức năng release/cancel hợp lệ, kiểm tra duplicate document references và trách nhiệm thuế.

### 12.3. Không “chữa” lỗi FI bằng journal tách rời SD

Ghi Nợ AR/Có revenue bằng manual journal không gắn billing có thể làm **customer subledger và billing accounting status không nhất quán**; tax reporting, open items và clearing cũng có thể sai. Với invoice đã transfer sai, cần xem **nghiệp vụ correction** được SAP hỗ trợ; không lấy journal tổng tiền làm bằng chứng SD–FI đã hoàn thành.

### 12.4. Sửa VAT hoặc net để làm bút toán cân

Nếu FI tax account không được xác định, giảm giá hoặc đổi VAT percentage để journal “post được” là sai lớp. Bài toán là **tax account determination**, không phải **pricing** nếu net/tax base/rate đã đúng. Ngược lại, nếu discount tính sai, sửa revenue account sẽ không làm **net amount** đúng.

### 12.5. Khác currency, fiscal period hoặc ledger

Khi company code currency không phải billing currency hoặc có parallel ledgers, FI có thể có **amount fields** khác nhau nhưng tương ứng cùng chứng từ. Không cộng document currency với local/group currency, hoặc cộng nhiều ledger như nhiều hóa đơn. Nếu billing date 31/12 nhưng FI posting date 01/01 theo chính sách, báo cáo tháng 12 có thể khác **vì cut-off** — cần giải thích thay vì release lại.

### 12.6. Đã release nhưng không thấy ở tài khoản người dùng mong đợi

Kiểm tra **G/L line item report filter, authorization, chart of accounts, profit center, cost center, currency, ledger và account category**. Nếu FI đã post đúng theo rule nhưng người dùng nhìn nhầm report, không được thay đổi VKOA chỉ để khiến báo cáo đó có số; sửa **định nghĩa KPI/filter/permission** phù hợp.

## 13. Bộ test case UAT, negative test và regression

### 13.1. Mục tiêu kiểm thử

Lab không đạt chỉ vì một hóa đơn post được sau khi cấu hình. Cần chứng minh **tổ hợp key lỗi đã được sửa**, **tổ hợp hợp lệ khác không đổi**, **lỗi dữ liệu chủ vẫn bị phát hiện** và **số liệu FI–SD đúng**. Mỗi test nên có expected, actual, environment, user, document ID, screenshot/log, kết quả PASS/FAIL và người duyệt.

| Test ID | Tình huống | Kỳ vọng | Bằng chứng |
|---|---|---|---|
| **U01** | Billing BIL-901001, key 01/02/ERL trước sửa | Accounting transfer báo lỗi revenue determination | Error log và key được chọn |
| **U02** | Analysis sau thay đổi VKOA | G/L **511100** được xác định cho đúng key | Determination analysis, cấu hình QAS |
| **U03** | Controlled release BIL-901001 | FI document được tạo **một lần** | Accounting status, FI document ID và reference |
| **U04** | Net/revenue reconciliation | **48.000.000 VND** | SD item net = FI compatible revenue |
| **U05** | Output tax | **3.840.000 VND** | Billing tax condition = FI tax line |
| **U06** | Customer AR | **51.840.000 VND** | BP-C101 open/clearing item và FI customer line |
| **U07** | FI debit-credit balance | Nợ = Có = **51.840.000 VND** | FI line items, correct sign và accounts |
| **U08** | Posting date/currency/ledger | C001, kỳ 2027/01, VND, ledger phù hợp | Journal header, posting period, currency type |
| **U09** | Same revenue key, billing hợp lệ khác | Map 511100 theo thiết kế, không duplicate | Source/target documents của đối chứng |
| **U10** | Material account group khác 03 | Mapping hiện hành của 03 không bị thay đổi | Determination result trước/sau |
| **U11** | Customer account group khác | Mapping hiện hành của nhóm khác không bị thay đổi | Rule và FI target đối chứng |
| **U12** | Payer thiếu reconciliation account trong QAS | Không được giả vờ thành công khi BP master còn thiếu | Error FI/BP, không có AR posting giả |
| **U13** | Tax account mapping bị thiếu ở ca âm có kiểm soát | Phải hiển thị lỗi tax; sửa đúng nhánh | Tax log, không tạo revenue mapping bừa |
| **U14** | Billing có posting block hợp lệ | Không transfer cho tới khi block được xử lý theo approval | Billing block status và quy trình release |
| **U15** | Cố xử lý lại invoice đã FI posted | Không sinh thêm FI posting mới | FI reference, số document/amount không đổi |
| **U16** | Một invoice gồm 2 items, account keys khác nhau | Mỗi item/condition xác định G/L theo rule riêng | Accounting lines, totals, no missing account |
| **U17** | Invoice bị canceled/reversed theo test plan | Original/cancellation không bị đếm hai lần trong revenue | Document flow, reversal reference, báo cáo FI |
| **U18** | PGI và billing cùng source | COGS không bị post lần nữa khi release billing | GI material doc, inventory/COGS, journal billing |
| **U19** | Profit center/CO characteristics bắt buộc | đúng assignment theo chính sách, không chỉ đúng G/L | FI/CO report, journal characteristics |
| **U20** | Một billing trong scope QAS có lỗi khác còn mở | Phân loại đúng, không mass release không kiểm soát | Backlog register, status và owner |

**Negative tests** chỉ sử dụng **dữ liệu thử có kiểm soát**, ví dụ BP/master hoặc rule riêng trong QAS. Không xóa G/L account mapping hiện hành hoặc mở khóa kỳ thật chỉ để tạo lỗi. Khi không thể thay đổi master/config để giả lập, dùng **log lịch sử/đối chứng đã được cấp quyền**.

### 13.2. Test matrix theo nhóm account determination

Một thay đổi VKOA được xem là **không gây hồi quy** khi các tổ hợp được yêu cầu vẫn map đúng:

| Tổ hợp thử | Revenue account mong đợi | Kết quả cần chứng minh |
|---|---|---|
| S100 / customer 01 / material 02 / ERL | **511100** | Mapping mới đã được nhận |
| S100 / customer 01 / material 03 / ERL | Theo entry đã duyệt của 03 | Không bị entry mới bắt nhầm |
| S100 / customer 02 / material 02 / ERL | Theo entry đã duyệt của 02 | Không đổi kết quả do rule quá tổng quát |
| S100 / customer 01 / material 02 / account key khác | Theo rule của key đó | Không chuyển mọi condition vào revenue 511100 |
| Một company/chart khác | Theo company/chart tương ứng | Không áp sai chart of accounts |

Nếu access không sử dụng sales organization hoặc customer/material group theo cách bảng thể hiện, hãy thay bằng **đúng fields của determination key thực tế**. Mục đích là kiểm thử **vùng ảnh hưởng** của rule, không phải đoán cấu trúc bảng VKOA.

### 13.3. Kiểm thử sau khi accounting transfer được chạy hàng loạt

Khi FI/SD đã duyệt xử lý backlog, nhóm các billing bị chặn theo:

- **Root cause** đã xác nhận và change ID; không gộp lỗi VKOA với lỗi BP, tax, period.
- **Company code/billing type/period/account determination key**; kiểm tra khóa riêng cho từng nhóm.
- **Invoice đã có target FI hay chưa**, canceled/reversal status và FI posting date.
- **Currency, tax và net/gross**; so tổng trước/sau release trên cùng tập item.
- **Danh sách fail còn lại** với status, message và owner để không âm thầm bỏ sót.

Một mẫu báo cáo tiến độ backlog:

| Nhóm | Before | Sau xử lý | Điều kiện đóng |
|---|---:|---:|---|
| Billing thiếu revenue account cùng key đã sửa | 10 documents (giả định) | 9 posted, 1 tax error | 9 đủ FI/AR/tax, 1 tách incident tax |
| Billing chưa được phê duyệt bỏ posting block | 3 documents | 3 vẫn blocked | **Không** mass release nếu chưa có approval |
| FI đã có nhưng report lọc sai | 2 documents | 2 reconciled | Không tạo target mới |

Số lượng ở bảng chỉ minh họa cách quản lý; không kết luận thành công “10/10” nếu một chứng từ mới chuyển từ lỗi revenue sang lỗi thuế. Chứng từ có lỗi mới phải có owner và next action.

## 14. Quy trình phân loại, rollback và phòng ngừa

### 14.1. Xử lý lỗi trước và sau posting

| Tình trạng | Hướng xử lý chung | Rủi ro nếu xử lý sai |
|---|---|---|
| **Billing có, FI chưa post** | Sửa root cause, release được duyệt, đọc lại target | Tạo billing mới gây trùng hóa đơn |
| **Billing có, FI post đúng** | Đối chiếu và khóa case | Release lại hoặc tạo journal khiến ghi trùng |
| **Billing có, FI post sai G/L** | Xem cancellation/reversal/correction theo SD/FI policy | Sửa VKOA rồi tưởng journal cũ tự đổi |
| **Billing đã cancel** | Truy cancellation và FI reversal, tìm chứng từ thay thế hợp lệ | Ghi nhận canceled invoice thành doanh thu |
| **FI journal thiếu trong reporting** | Kiểm tra ledger, company, date, G/L, permissions | Tạo chứng từ “bù” không có nghiệp vụ thật |
| **Technical timeout** | Tìm target document và correlation trước retry | Sinh duplicate invoice/FI nếu lần đầu đã post |
| **Posting period closed** | Phê duyệt cut-off và kỳ kế toán, chọn cách xử lý hợp lệ | Tự mở kỳ hoặc backdate sai chính sách |

### 14.2. Rollback thay đổi cấu hình không đồng nghĩa đảo bút toán

Giả sử sau khi thay đổi VKOA, UAT phát hiện invoice thuộc **material group 03** bị map nhầm G/L. Cần tách:

1. **Rollback/chỉnh sửa customizing:** Khôi phục rule có kiểm soát qua change/transport theo quy trình; kiểm thử lại access sequence, các tổ hợp đã duyệt.
2. **Xử lý invoice chưa post:** Có thể chỉnh đúng config/master rồi release từng billing sau khi xác minh.
3. **Xử lý invoice đã post sai:** Cần **chứng từ correction/reversal phù hợp nghiệp vụ và chính sách kế toán/thuế**, không giả định đổi config làm retroactively update FI document.
4. **Ngăn phát sinh mới:** Tạm dừng job/batch bị ảnh hưởng theo phê duyệt, thông báo owner và kiểm tra backlog trước khi tiếp tục.

Đặc biệt, không thay đổi trực tiếp **posted accounting document** hoặc xóa audit history để che việc account determination sai.

### 14.3. Các kiểm soát giảm lỗi tương tự

- **Change control** cho VKOA, pricing procedure, account key, tax account và master account assignment groups; phải có **impact analysis** trước vận chuyển.
- **BP/material master validation**: đủ company code/sales area, reconciliation account, tax classification, account assignment group và trạng thái hợp lệ.
- **Monitoring blocked billing** theo business day/close calendar; phân loại lỗi theo account/period/BP/tax/technical.
- **Reconciliation SD–FI** theo company, posting period, tax, revenue và customer AR; có owner cho lệch số liệu.
- **Prevent duplicates**: tìm target trước retry/reprocess, lưu billing/FI reference và idempotency/correlation nếu có interface.
- **End-to-end tests** sau thay đổi: invoice thông thường, credit memo/cancellation, một hóa đơn nhiều items, khác material/customer group, khác tax/ledger, và PGI/COGS độc lập.
- **Segregation of Duties (SoD)**: người phát hiện lỗi, người thay cấu hình, người duyệt G/L và người thực hiện posting có trách nhiệm rõ ràng.

## 15. Mẫu biên bản hoàn thành lab

### 15.1. Nhật ký điều tra và fix

| Trường | Dữ liệu ví dụ |
|---|---|
| Incident | **INC-SD-FI-202701-006** (giả định) |
| Process | Sales order → delivery/PGI → billing → FI |
| System/client | QAS / training client |
| Company / sales area | C001 / S100–10–00 |
| Billing reference | BIL-901001/item 10 |
| Posting date/period | 15/01/2027 / 2027-01 |
| Source status | Billing created, FI transfer failed |
| First error evidence | Revenue G/L không xác định cho access/key đã chọn |
| Business input | BP group 01, material group 02, account key ERL, chart YCOA |
| Confirmed root cause | Missing revenue account mapping cho valid determination key |
| Change request | CR-SD-FI-202701-006 |
| Approved mapping | 511100 cho đúng rule/key |
| Change owner | SD Functional + FI G/L owner |
| Release proof | Document flow và một FI accounting document được post |
| Expected amounts | Revenue 48.000.000, Tax 3.840.000, AR 51.840.000 VND |
| Actual amounts | Lấy trực tiếp từ FI document, không điền theo dự đoán |
| Regression proof | U01–U20 phù hợp phạm vi |
| Residual exceptions | Không; hoặc danh sách open issues, owner, deadline |
| Business sign-off | FI controller + SD billing owner theo quy trình |

Trong biên bản thật phải lưu **số FI document thực tế**, application log, determination analysis, bằng chứng phê duyệt và outcome từng test. Không tự ghi **PASS** hoặc **actual equals expected** trước khi có hệ thống chứng minh.

### 15.2. Điều kiện nghiệm thu cuối cùng

**Một case được đóng khi đồng thời đáp ứng:**

1. Billing **còn hiệu lực** và được chuyển FI **đúng quy trình**.
2. Có **FI accounting document đúng reference**, đúng company code, ledger, posting date và period.
3. AR/customer, revenue, tax được ghi **đúng tài khoản và số tiền**, Nợ = Có.
4. Báo cáo **SD billing net/tax/gross ↔ FI revenue/tax/AR** khớp trong scope đã quy định; nếu không khớp do cấu hình đặc thù phải có explanation được phê duyệt.
5. **PGI/COGS** nếu có được đối chiếu riêng, không bị nhân đôi hoặc lẫn sang billing.
6. **Không có FI posting trùng**, cancellation/reversal được xử lý đúng và reporting filters không che chứng từ.
7. Regression với tổ hợp account khác và negative tests không bị phá vỡ.
8. Change request, log, evidence, owner và sign-off hoàn chỉnh; backlog còn lỗi có incident riêng.

### 15.3. Tiêu chí dừng lab nếu dữ liệu không như giả định

Nếu môi trường training thực tế không có **customer group 01/material group 02**, hoặc **billing type dùng RAR/không hạch toán doanh thu trực tiếp**, thì **không tạo bừa entry VKOA** để ép kết quả minh họa. Thay bằng mã training được FI owner cung cấp và **tài liệu hóa khác biệt** giữa quy trình thực tế và kịch bản này. Điều quan trọng là **phương pháp xác minh**, không phải ép giao diện tạo đúng các số account giả định.

## 16. Bài tập thực hành: phân loại, xử lý và kiểm chứng

**Quy ước:** Mỗi bài sau là **tình huống độc lập**, không cộng số tiền, số lượng hoặc chứng từ giữa các bài. Các account IDs, số hóa đơn và thuế suất đều là **dữ liệu giả định**; đối với mỗi ca, hãy xác định: **(a)** checkpoint thất bại, **(b)** nguyên nhân gốc hoặc bằng chứng cần bổ sung, **(c)** owner và hành động đúng, **(d)** kiểm thử sau sửa.

### Ca A — Revenue account determination thiếu

Billing **BIL-A01** đã tạo, kế toán chưa nhận journal. Pricing analysis xác nhận active revenue condition dùng account key ERL; BP payer group 01, material group 02, chart YCOA và sales org S100 đều đúng thiết kế. FI owner phê duyệt account 511100. Account determination analysis cho thấy không có entry VKOA phù hợp cho **đúng key đang chạy**. Cần xử lý ở lớp nào? Có được sửa customer/material account assignment group để “đổi đường” tìm account không?

### Ca B — Cùng lỗi bề ngoài nhưng payer thiếu dữ liệu

Billing **BIL-B01** có net/tax/gross đúng, revenue account được xác định **511100**, nhưng FI transfer báo **không tìm được reconciliation account cho payer BP-B01** ở company code C001. BP này có sales-area data nhưng chưa có company-code receivables data cần thiết. Nêu root cause, nơi sửa và điều kiện nghiệm thu.

### Ca C — Tax account thiếu dù revenue đúng

Hóa đơn **BIL-C01** có net **20.000.000 VND** và giả định output VAT **8%**, pricing revenue account hợp lệ. FI transfer lỗi **tax account not determined**. Tính tax, gross, và xác định cần xem tax configuration hay VKOA doanh thu.

### Ca D — Tính số trước khi release

Billing **BIL-D01** bán **24 EA** với giá cơ sở **1.100.000 VND/EA**, discount **5% trên base**, giả định output VAT **8% trên net sau discount**, không có phụ phí, thanh toán, currency conversion hoặc nhiều tax lines. Tính base, discount, net revenue, tax và gross AR. Nêu cặp Nợ/Có theo một bút toán minh họa nếu transfer thành công.

### Ca E — Bị chặn do posting period

Billing **BIL-E01** được tạo với posting date **31/01/2027**. Kỳ **2027/01** đã đóng hợp lệ theo lịch close, còn kỳ 2027/02 mở. Master và revenue determination đều đúng. FI transfer báo posting period closed. Đây có phải lỗi VKOA không? Có thể tự mở lại kỳ 01 hay đổi posting date tùy ý để post không?

### Ca F — FI có thật nhưng báo cáo trống

Billing **BIL-F01** được xác nhận có FI accounting document liên kết tại **company code C001**, **ledger 0L**, **posting period 2027/02**. Người dùng chỉ xem báo cáo lọc kỳ **2027/01** và kết luận billing chưa chuyển FI. Nêu bước kiểm tra và nguy cơ nếu người dùng bấm release lại.

### Ca G — Billing bị hủy

Original billing **BIL-G01** đã được cancel bằng **BIL-G02** theo quy trình. Sau đó tạo một replacement billing **BIL-G03** có document flow hợp lệ; giả sử BIL-G03 đã chuyển FI. Báo cáo UAT nhìn thấy cả ba billing numbers và cộng net của BIL-G01, BIL-G02, BIL-G03 như ba hóa đơn bán mới. Cách đối chiếu nào đúng?

### Ca H — Currency khác nhưng tiền hàng đúng

Một billing dịch vụ **USD 1.000** theo tỷ giá hạch toán được FI duyệt **25.100 VND/USD** có document currency amount **1.000 USD**. Dashboard lấy tỷ giá kiểm thử **25.300 VND/USD**, báo chênh **200.000 VND**. Có đủ bằng chứng kết luận revenue account mapping sai không? Cần so trường nào?

### Ca I — Tổng FI đúng nhưng profit center sai

Billing **BIL-I01** được post FI thành công: net revenue **30.000.000 VND**, customer AR và tax đúng. Tuy nhiên journal revenue gán **profit center PC-02**, còn theo source item và thiết kế phải là **PC-01**. Phân loại lỗi và giải thích vì sao chỉ kiểm tra tổng G/L là chưa đủ.

### Ca J — Hai items và hai accounting keys

Billing **BIL-J01** có **item 10 net 12.000.000 VND** và **item 20 net 8.000.000 VND**, cùng giả định output VAT **8%**, không discount. Revenue account của item 10 xác định thành công, nhưng item 20 dùng account key/assignment group khác **chưa có mapping hợp lệ**. Toàn billing chưa chuyển FI. Tính net/tax/gross tổng, cho biết nên sửa một item hay thêm mapping rộng cho toàn company, và cách chứng minh sau sửa.

## 17. Đáp án tự đối chiếu

**A — CONFIG, nhánh revenue account determination.** Vì key thực tế, master groups và G/L được duyệt đã được xác nhận, lỗi đầu tiên là **thiếu entry có hiệu lực trong quy tắc revenue mapping**. SD/FI Functional lập change request, bổ sung đúng mapping/access key theo thiết kế, kiểm thử tổ hợp lân cận rồi release billing có kiểm soát. **Không** đổi group của BP/material để né lỗi, vì sẽ làm sai phân loại master và có thể khiến các hóa đơn khác đi vào G/L sai.

**B — MASTER_DATA, nhánh customer receivable.** Revenue 511100 đã được xác định, nhưng payer **BP-B01 thiếu reconciliation account/company code data**. Owner BP/FI master cập nhật dữ liệu theo phê duyệt và kiểm tra master có hiệu lực. Sau đó release theo quy trình, xác minh **FI journal + customer AR open item + revenue/tax**; không chỉnh VKOA để giải quyết lỗi BP.

**C — TAX ACCOUNT DETERMINATION.** Tax = 20.000.000 × 8% = **1.600.000 VND**, gross = **21.600.000 VND**. Tax/FI Functional kiểm tra **tax code, tax procedure, account key và tax G/L mapping** (cùng trạng thái tax classification, nếu liên quan). Revenue account đã đúng; thêm VKOA revenue không tạo được tax G/L. Sau sửa, đối chiếu tax line **1,6 triệu**, revenue **20 triệu**, AR **21,6 triệu**.

**D — Tính theo pricing đã duyệt.** Base = 24 × 1.100.000 = **26.400.000 VND**. Discount 5% = **1.320.000 VND**. Net = **25.080.000 VND**. VAT 8% = **2.006.400 VND**. Gross AR = **27.086.400 VND**. Bút toán minh họa: **Nợ customer AR 27.086.400 / Có revenue net 25.080.000 / Có output tax 2.006.400 VND**. Chứng minh journal posted một lần và G/L/company/period/currency đúng, không chỉ số học.

**E — PERIOD/TRANSACTION CONTROL, không có bằng chứng VKOA sai.** Kỳ 2027/01 đã đóng theo chính sách; không được **tự mở lại** hoặc backdate/chọn ngày khác tùy tiện. FI close owner xác định nghiệp vụ thuộc kỳ nào, yêu cầu điều chỉnh cut-off nếu có, phê duyệt posting date/kỳ hợp lệ hoặc quy trình xử lý ngoại lệ. Sau đó kiểm tra journal đúng kỳ và AR/revenue/tax.

**F — REPORTING FILTER.** FI accounting document **đã có** ở kỳ 2027/02, nhưng người dùng lọc 2027/01. Tìm bằng billing reference/document flow, FI journal ID, company, ledger và posting date. Không release lại để sửa màn hình; nếu chạy lại mù có thể gặp lỗi hoặc tạo **duplicate posting** trong một thiết kế/luồng sai. Nghiệm thu sửa filter, không tạo thêm journal.

**G — CANCELLATION/DOCUMENT FLOW.** Original BIL-G01 và cancellation BIL-G02 cần được xử lý **theo dấu/trạng thái và quan hệ đảo**, không phải hai lần doanh thu bán mới; BIL-G03 là replacement có hiệu lực theo giả định. Đối chiếu **billing có hiệu lực ↔ FI journal tương ứng**, và cancellation/reversal nếu original đã post. Không cộng ba gross amounts không xét dấu, cũng không post BIL-G01 lần nữa.

**H — CURRENCY/SCOPE cần xác minh, chưa chứng minh VKOA sai.** Giá trị quy đổi theo rate được duyệt = **25.100.000 VND**; dashboard theo 25.300 = **25.300.000 VND**; delta **200.000 VND**. Cần đối chiếu **document currency amount, local currency amount, exchange rate type/date, quotation, currency type, ledger, posting period**. Nếu FI journal sử dụng đúng 25.100 và G/L đúng thì lỗi nằm ở dashboard/rate benchmark; không sửa revenue G/L.

**I — ACCOUNT ASSIGNMENT/DERIVATION.** Tổng revenue và AR đúng nhưng **profit center PC-02** khác PC-01 đã duyệt. Kiểm tra source item, material/customer/profit center derivation, FI substitution/validation và journal characteristics. Cần correction/reversal/assignment adjustment theo nghiệp vụ được phê duyệt nếu journal đã post; không post revenue thêm **30 triệu** hoặc coi grand total khớp là nghiệm thu.

**J — MULTI-ITEM revenue determination.** Net tổng = 12.000.000 + 8.000.000 = **20.000.000 VND**. Tax 8% = **1.600.000 VND**. Gross AR = **21.600.000 VND**. Cần xác định **key của item 20**, master và rule thiếu/sai đúng tổ hợp rồi sửa **entry tương ứng**, không tạo mapping rộng cho cả company. Sau release, kiểm tra account của **cả hai revenue items**, tổng FI revenue 20 triệu, output tax 1,6 triệu, AR 21,6 triệu, document flow có một target FI hợp lệ.

## 18. Nguồn tham khảo theo chủ đề và thuật ngữ

Khi triển khai trên hệ thống cụ thể, đối chiếu **SAP Help Portal đúng release/deployment**, tài liệu cấu hình đã được phê duyệt và quy trình vận hành:

- **SAP S/4HANA Sales and Distribution – Billing and Accounting Integration:** tạo billing, accounting status, release to accounting, blocked billing và document flow.
- **SAP S/4HANA – Revenue Account Determination:** pricing account key, account determination procedure, account assignment groups và maintenance condition records.
- **SAP S/4HANA – Business Partner / Customer Master:** payer, company code data, reconciliation account, posting block và tax classifications.
- **SAP S/4HANA Financial Accounting – General Ledger and Accounts Receivable:** accounting document, customer open items, posting period, currency/ledger và reconciliation.
- **SAP S/4HANA – Tax Determination and Posting:** condition/tax code, tax base, output tax line và tax account determination.
- **SAP S/4HANA Logistics / Inventory Management:** delivery, PGI material document, goods issue/COGS postings và quan hệ với billing.
- **SAP S/4HANA Revenue Accounting and Reporting (nếu áp dụng):** xác định liệu posting revenue đi qua revenue contract/performance obligation thay vì revenue journal trực tiếp từ billing.

**Thuật ngữ:** **Billing** = chứng từ lập hóa đơn trong SD; **FI transfer/accounting transfer** = xử lý chuyển billing thành chứng từ kế toán; **AR** = Accounts Receivable (phải thu); **G/L** = tài khoản sổ cái; **PGI** = Post Goods Issue; **COGS** = Cost of Goods Sold; **account key** = khóa dùng trong điều kiện xác định tài khoản; **VKOA** = điểm vào xác định tài khoản doanh thu trong hệ thống hỗ trợ; **reconciliation account** = tài khoản kiểm soát phải thu liên kết subledger; **tax code** = mã xử lý thuế; **posting period** = kỳ hạch toán; **CONFIG** = lỗi quy tắc/cấu hình; **MASTER_DATA** = lỗi bản ghi chủ; **TRANSACTION** = lỗi chứng từ/trình tự giao dịch; **UAT** = User Acceptance Testing; **SoD** = Segregation of Duties.

**Nguyên tắc quyết định:** Một billing được coi là **chuyển FI thành công và đúng nghiệp vụ** chỉ khi **chứng từ SD còn hiệu lực**, có **FI document tham chiếu đúng**, kế toán đã post **đúng payer/AR, revenue, tax, kỳ, currency, G/L và account assignment**, các kiểm tra khác như **PGI/COGS** được phân biệt, **không có duplicate** và regression/approval được lưu vết. Chẩn đoán phải đi từ **error thực tế → determination key → master/config/transaction → thay đổi được duyệt → release có kiểm soát → đối chiếu SD–FI**, không dừng ở việc hết một thông báo lỗi.
