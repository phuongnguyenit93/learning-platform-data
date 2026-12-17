# Tách lỗi cấu hình tích hợp khỏi lỗi dữ liệu chủ hoặc thao tác giao dịch

## 1. Mục tiêu trong bài toán tích hợp liên phân hệ

Trong **SAP Functional**, một nghiệp vụ xuyên phân hệ có thể bắt đầu từ chứng từ mua hàng ở **MM**, cập nhật tồn kho trong **Inventory Management**, tạo bút toán **FI**, phân bổ chi phí vào **CO**, hoặc từ đơn bán **SD** đi qua giao hàng, xuất kho và lập hóa đơn. Khi một bước thất bại, thông báo lỗi thường xuất hiện ở hệ thống hoặc phân hệ **nhận**; nơi hiển thị lỗi chưa chắc là nơi gây ra lỗi.

Chủ đề **Tích hợp liên phân hệ** đòi hỏi tư vấn có khả năng **cấu hình và kiểm chứng quy trình tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất, logistics**; đồng thời **đối chiếu dữ liệu chủ, chứng từ và bút toán giữa các phân hệ để xác định sai lệch**. Năng lực cốt lõi của bài này là tách ba nhóm nguyên nhân:

1. **Lỗi cấu hình tích hợp hoặc customizing**: quy tắc chuyển, ánh xạ, xác định tài khoản, định tuyến, tham số xử lý hoặc ràng buộc tổ chức chưa đúng với kịch bản đã phê duyệt.
2. **Lỗi dữ liệu chủ (master data)**: quy tắc đúng nhưng bản ghi material, business partner, plant, cost center, activity type, BOM, routing... thiếu, sai, hết hiệu lực hoặc không tồn tại ở nơi cần dùng.
3. **Lỗi thao tác giao dịch (transaction/execution)**: chứng từ nguồn hoặc chuỗi thao tác được nhập/xử lý sai, thiếu bước bắt buộc, sai trạng thái, ngày hạch toán, số lượng, tham chiếu hoặc đã có xử lý trùng/đảo.

Người học cần trả lời được: **lỗi phát sinh ở checkpoint nào, đối tượng nào, giá trị đầu vào nào, quy tắc nào đã được áp dụng và bằng chứng nào đủ để kết luận nguồn gốc?** Kết quả mong đợi là một **root cause** có thể kiểm chứng, thay vì phán đoán “lỗi SAP” hoặc sửa tùy tiện master/config cho đến khi chứng từ chạy được.

> **Giới hạn:** Các ví dụ dưới đây giả định SAP S/4HANA với các quy trình MM, SD, PP, CO và FI phổ biến. Tên transaction, Fiori app, API, bảng dữ liệu, chức năng IDoc/AIF hoặc SAP Integration Suite còn tùy hệ thống on-premise, Private Edition, Public Edition, release và gói tích hợp. Một vấn đề có thể có **nhiều nguyên nhân kết hợp** hoặc thuộc nhóm thứ tư như quyền truy cập, sự cố hạ tầng/kết nối hay lỗi chương trình; không ép mọi lỗi vào ba nhóm nếu bằng chứng chưa đủ.

## 2. Nhìn một nghiệp vụ như chuỗi checkpoint

### 2.1. Lỗi phải được gắn với một điểm kiểm tra cụ thể

```mermaid
flowchart TD
    A["B0: Yêu cầu nghiệp vụ / dữ liệu đầu vào"] --> B["B1: Chứng từ nguồn đã tạo và hợp lệ?"]
    B --> C["B2: Quy tắc cấu hình và dữ liệu chủ được xác định"]
    C --> D["B3: Mapping / outbound / giao tiếp tích hợp"]
    D --> E["B4: Inbound và kiểm tra ứng dụng đích"]
    E --> F["B5: Ghi chứng từ, hạch toán và cập nhật trạng thái"]
    F --> G["B6: Đối chiếu nghiệp vụ và chứng từ FI/CO/MM/SD"]
    B -.-> H["Lỗi nhập liệu / trạng thái / tài liệu nguồn"]
    C -.-> I["Lỗi customizing hoặc master data"]
    D -.-> J["Lỗi routing / mapping / transport / queue"]
    E -.-> K["Lỗi validation, khóa, master hoặc config đích"]
    F -.-> L["Lỗi posting, kỳ, tài khoản, quyền, bút toán"]
    H --> M["Xác minh nguyên nhân bằng bằng chứng"]
    I --> M
    J --> M
    K --> M
    L --> M
```

Sơ đồ là **mô hình phân tích logic**. Không phải mọi quy trình có middleware, outbound và inbound riêng; nhiều luồng MM–FI hoặc SD–FI trong cùng S/4HANA xử lý đồng bộ khi người dùng post chứng từ. Khi đó, B3/B4 được hiểu là tầng điều phối hoặc chuyển dữ liệu giữa các thành phần ứng dụng; chỉ tra message/queue nếu luồng thực tế sử dụng chúng.

| Checkpoint | Câu hỏi kiểm tra | Bằng chứng cần giữ |
|---|---|---|
| **B0 – Yêu cầu** | Sự kiện nghiệp vụ mong đợi là gì; sản phẩm, công ty, số lượng và kỳ nào? | Quy trình được duyệt, yêu cầu nghiệp vụ, test case, giả định |
| **B1 – Nguồn** | Chứng từ có tồn tại, đúng loại, tổ chức, trạng thái và tham chiếu không? | PO, sales order, delivery, production order, billing request, thay đổi chứng từ |
| **B2 – Quy tắc và master** | Quy tắc account/movement/tax/partner/organization nào áp dụng; master có dữ liệu đúng không? | Customizing hoặc mapping đã xuất bản; bản ghi master theo thời điểm |
| **B3 – Giao tiếp** | Dữ liệu thực gửi có đầy đủ; middleware/IDoc/API/queue có chạy không? | Message ID, payload, interface run, thời điểm, mapping version |
| **B4 – Nhận** | Ứng dụng đích có nhận và kiểm tra bản ghi thành công không? | Inbound/application log, trạng thái, lỗi item, correlation ID |
| **B5 – Post** | Chứng từ đích đã được tạo và ghi sổ đúng chưa? | Target document, posting date, material/accounting document, status |
| **B6 – Đối chiếu** | Giá trị, số lượng, thuế, người nhận chi phí và trạng thái cuối có đúng không? | Document flow, line items, FI/CO posting, stock/settlement report |

**Đừng đồng nhất “gửi thành công” với “xử lý nghiệp vụ thành công”.** Với API, IDoc hoặc queue, một thông điệp đã truyền có thể vẫn bị từ chối khi kiểm tra material, đơn vị, partner hoặc tài khoản tại ứng dụng nhận. Ngược lại, một chứng từ đã được post nhưng báo cáo người dùng chưa thấy có thể do quyền lọc, sai kỳ, sai company code, độ trễ chỉ mục/báo cáo hoặc thiếu đồng bộ trạng thái.

### 2.2. Xác định “đường đi” của một số chứng từ điển hình

| Luồng | Chứng từ/đối tượng nguồn | Kết quả cần đối chiếu | Vùng cấu hình và dữ liệu liên quan |
|---|---|---|---|
| **MM → IM/FI** | Purchase order → goods receipt | Material document; tăng tồn/ghi GR/IR hoặc bút toán phù hợp | Movement type, valuation, **OBYC**, material accounting view, PO item |
| **SD → MM/FI** | Sales order → outbound delivery → PGI | Giảm tồn; hạch toán giá vốn theo định giá hàng | Item/schedule-line category, movement, account determination, plant, SLoc, stock |
| **SD → FI** | Billing document | AR/revenue/tax theo điều kiện và G/L account | **VKOA**, pricing/account key, sales org, material/customer account assignment, BP |
| **PP → MM/CO/FI** | Production order → GI, confirmation, GR | Lượng nguyên liệu/TP; hoạt động chi phí; actual cost của lệnh | BOM/routing, work center, cost center, activity type, material valuation, posting |
| **CO → FI/receiver** | Allocation, variance/WIP, settlement | Giá trị nhận ở đối tượng đích, chứng từ theo kỳ | Settlement rule/profile, cost element, receiver, posting period |
| **Hệ thống ngoài → S/4HANA** | IDoc/API/event/job | Đối tượng đích có nguồn tham chiếu; status cập nhật | Interface partner, communication arrangement, message mapping, master mapping |

**Một luồng có thể gồm nhiều bút toán**. Ví dụ, PGI bán hàng thường sinh giảm tồn và hạch toán chi phí hàng bán; **doanh thu thường được ghi khi hóa đơn billing được hạch toán FI**, không mặc định ngay ở PGI. Muốn phân tích lệch doanh thu không thể chỉ nhìn một material document.

## 3. Tiêu chí nhận diện từng nhóm nguyên nhân

### 3.1. Nhóm A — Cấu hình tích hợp và customizing

Lỗi thuộc nhóm **CONFIG** khi **quy tắc hệ thống phải sử dụng** cho một tổ hợp nghiệp vụ đã được duyệt nhưng quy tắc đó **thiếu hoặc sai** trong môi trường đang xử lý. Các trường hợp điển hình:

- **MM–FI account determination:** thiếu ánh xạ G/L cho transaction key, valuation grouping code và valuation class tương ứng trong cấu hình **OBYC**, hoặc cấu hình nhóm giá trị/tài khoản không phù hợp.
- **SD–FI revenue account determination:** thiếu tổ hợp xác định tài khoản doanh thu trong **VKOA** tương ứng với chart of accounts, sales organization, customer/material account assignment group, account key và các trường đã được thiết kế.
- **Organizational/customizing:** thiếu gán sales area–plant, plant–company code, shipping point determination, item category/schedule-line category, movement type hoặc copy control cần cho quy trình.
- **PP–CO:** thông số xác định activity allocation, costing sheet, valuation/costing variant hoặc settlement configuration không hỗ trợ nghiệp vụ đã định.
- **Middleware và tích hợp ứng dụng:** mapping trường/đơn vị/ngày sai; thiếu định tuyến sender–receiver, partner profile, service endpoint, communication configuration, quy tắc chuyển đổi mã, serialization hoặc retry.

**Dấu hiệu gợi ý**, chưa phải bằng chứng kết luận: lỗi lặp ở **nhiều chứng từ độc lập nhưng cùng tổ hợp cấu hình**; đổi material/customer vẫn lỗi nếu cùng account determination key; cấu hình UAT khác PRD; không có quy tắc mapping cho một loại chứng từ mới. Cần chứng minh **rule được lựa chọn**, **đầu vào của rule**, **entry cần có** và sự thiếu/sai entry đó.

### 3.2. Nhóm B — Dữ liệu chủ

Lỗi thuộc nhóm **MASTER_DATA** khi quy tắc tích hợp đúng nhưng **một bản ghi chủ hoặc thuộc tính của nó** không đáp ứng điều kiện dùng trong luồng. Ví dụ:

- **Material master:** thiếu accounting/purchasing/sales/plant view cần thiết, không mở rộng tới plant/SLoc phù hợp, valuation class không hợp lệ, base UoM/alternative UoM thiếu hoặc sai, trạng thái material chặn sử dụng.
- **Business Partner (BP)/customer/vendor:** thiếu vai trò, organizational data, purchasing/sales area hoặc company code data; sai payment term/tax classification hoặc reconciliation account trong kịch bản áp dụng.
- **PP master:** BOM/routing chưa hiệu lực, production version không chọn được, work center chưa gắn cost center/activity type hợp lệ; activity price thiếu trong kỳ nếu cơ chế yêu cầu.
- **Logistics master:** thông tin source determination, storage, shipping hoặc batch/serial không khớp quy tắc.
- **Dữ liệu mã đối chiếu liên hệ thống:** material hoặc partner tồn tại ở nguồn nhưng chưa được tạo/đồng bộ đúng ở đích; key mapping chưa có hoặc bản ghi đã bị khóa.

Không gọi mọi giá trị trong bản ghi master là “lỗi dữ liệu chủ” theo phản xạ. Ví dụ **valuation class lưu trên material** là master data, nhưng **thiếu G/L mapping cho valuation class hợp lệ** là lỗi customizing. Nếu material mang valuation class không đúng vì được tạo sai, đó là master data; nếu thiết kế valuation class được phép áp cho material type còn thiếu, đó có thể là customizing. Phải truy đến trường và quy tắc cụ thể.

### 3.3. Nhóm C — Thao tác và trạng thái giao dịch

Lỗi thuộc nhóm **TRANSACTION** khi **quy tắc và master phù hợp**, nhưng chứng từ hoặc trình tự xử lý không đúng:

- Người dùng chọn sai **movement type**, plant, SLoc, tax code, account assignment, số lượng, đơn vị, ngày hạch toán hoặc document reference.
- Chứng từ ở trạng thái **blocked, incomplete, chưa release**, hoặc chưa thực hiện bước bắt buộc như GR, picking confirmation, PGI, billing release, production confirmation.
- Dữ liệu nguồn có dòng sai, giao trùng, retry không kiểm tra chứng từ đã tồn tại; chứng từ trước đã reversal/cancel nhưng báo cáo vẫn cộng.
- **Posting period** người dùng chọn đã khóa hoặc sai kỳ. Đây là lỗi *điều kiện xử lý ở thời điểm giao dịch* nếu kỳ đóng đúng theo chính sách; nếu lịch đóng/mở kỳ được cấu hình sai so chính sách, có thể là lỗi cấu hình/quản trị kỳ.
- Chứng từ source đúng về master nhưng **sai tổ hợp nghiệp vụ**, ví dụ chọn account assignment category không tương thích với mục đích mua hoặc chưa duyệt delivery block.

Nhóm **TRANSACTION** không đồng nghĩa “do người dùng có lỗi”. Có thể có chương trình tự động chọn sai tham chiếu hoặc một bước hậu kiểm thiếu trong tích hợp. Dùng bằng chứng status, document flow và audit log trước khi xác định trách nhiệm.

### 3.4. Các trường hợp ngoài ba nhóm

| Loại sự cố | Tại sao phải tách riêng | Hướng kiểm tra |
|---|---|---|
| **AUTHORIZATION** | User không được quyền thao tác; cấu hình nghiệp vụ có thể đúng | Thông báo quyền, SU53 hoặc công cụ tương đương, role và tổ chức |
| **TECHNICAL_TRANSPORT** | Timeout, kết nối, chứng chỉ, hạ tầng, queue tắc; chưa vào application validation | RFC/HTTP status, SM58/SMQ*, communication log, middleware |
| **CODE_DEFECT** | Enhancement/BAdI/custom logic sai hoặc lỗi chương trình | Application log, dump/trace, change set và reproduction |
| **REPORTING/SNAPSHOT** | Bút toán đúng nhưng truy vấn sai kỳ, ledger, data source hoặc thời điểm | Chứng từ gốc, điều kiện lọc, currency, ledger, message lag |
| **MIXED_CAUSE** | Thiếu master gây chọn nhánh config khác, đồng thời transaction sai | Lập cây nguyên nhân, chứng minh từng điều kiện độc lập |

Trong báo cáo có thể gắn nhãn **UNDETERMINED** khi thiếu bằng chứng; đừng tự đổi thành CONFIG chỉ vì lỗi xuất hiện trên màn hình hệ thống.

## 4. Bộ quy tắc chẩn đoán có thể lặp lại

### 4.1. Đặt câu hỏi theo thứ tự

1. **Đối tượng kỳ vọng là gì?** Ví dụ GR material document và bút toán FI, hoặc billing document đã post vào FI. Định nghĩa rõ tiêu chí thành công.
2. **Bước đầu tiên không khớp ở đâu?** So B0→B1→B2→B3→B4→B5→B6, đừng nhảy đến báo cáo FI khi source chưa tạo chứng từ.
3. **Thông báo lỗi trỏ đến trường gì?** G/L account, material, partner, organization, fiscal period, document status, message mapping, authorization?
4. **Đầu vào thực tế của rule là gì?** Material valuation class, account key, company code, sales area, movement type... lấy từ **chứng từ tại thời điểm lỗi**, không suy từ screenshot của một bản master đã sửa.
5. **Có chứng từ thành công để đối chiếu cùng điều kiện không?** Giữ cùng company code, material type, valuation class, transaction key và kỳ; thay đổi **một biến** để tìm phạm vi lỗi.
6. **Thiếu quy tắc hay thiếu giá trị đầu vào?** Nếu tổ hợp cấu hình được duyệt nhưng entry không tồn tại → CONFIG; nếu rule đầy đủ nhưng material chưa có trường bắt buộc → MASTER_DATA; nếu tất cả đúng nhưng document bị blocked → TRANSACTION.
7. **Có ngoại lệ tích hợp hoặc môi trường không?** Kiểm tra message/queue/API, role, enhancement, sự khác nhau giữa DEV/QAS/PRD; báo riêng nếu ngoài phạm vi ba nhóm.
8. **Hành động sửa và kiểm chứng là gì?** Sửa đúng nguồn gây lỗi rồi chạy lại trong phạm vi được cho phép; kiểm tra chứng từ nguồn/đích và bút toán chứ không chỉ thông báo “Success”.

### 4.2. Cây quyết định phân loại bước đầu

```mermaid
flowchart TD
    A["Có sự kiện hoặc chứng từ nguồn hợp lệ?"] -->|Không| B["TRANSACTION: source chưa tạo, thiếu trạng thái hoặc tham chiếu"]
    A -->|Có| C{"Thông điệp/đầu vào tới đích?"}
    C -->|Không| D["Kiểm tra routing, interface, authorization, network, queue"]
    C -->|Có| E{"Validation của đích lỗi ở đâu?"}
    E -->|"Bản ghi chủ hoặc thuộc tính thiếu/sai"| F["MASTER_DATA"]
    E -->|"Không tìm được rule cho key hợp lệ"| G["CONFIG"]
    E -->|"Document, date, quantity, reference không hợp lệ"| H["TRANSACTION"]
    E -->|"Không rõ / nhiều yếu tố"| I["UNDETERMINED; thêm log và đối chiếu kiểm soát"]
    E -->|"Validation thành công"| J{"Đích đã post/hiển thị đúng?"}
    J -->|Không| K["Kiểm tra posting period, rule, quyền, queue, report/snapshot"]
    J -->|Có| L["Đối chiếu FI/CO/MM/SD và đóng sự cố"]
```

Nhánh này là **heuristic tìm nguồn điều tra**, không phải bộ phân loại có thể chạy tự động chỉ dựa vào thông báo lỗi. Ví dụ “Account not found” có thể là **material thiếu valuation class**, **OBYC/VKOA thiếu entry**, **nhánh tổ chức sai trên chứng từ**, hoặc **BP thiếu reconciliation account**; phải xác định đã tìm account bằng key nào.

### 4.3. Thiết kế phép thử đối chứng

Để giảm sai sót, tạo một **ma trận một biến** trong môi trường thử nghiệm được cấp quyền:

| Test case | Product/partner | Organizational key | Transaction context | Kết quả |
|---|---|---|---|---|
| T0 – Chứng từ lỗi | Material A | Plant VN01, class 3000 | GR 101 đúng PO | Error “G/L not found” |
| T1 – Đối chứng cùng rule | Material B, **cùng class 3000** | VN01 | GR 101 đúng PO | Cũng lỗi |
| T2 – Đối chứng khác rule | Material C, **class 3100** | VN01 | GR 101 đúng PO | Thành công |
| T3 – Tổ chức khác | Material A mở rộng cho plant VN02, class 3000 | VN02 | GR 101 đúng PO | Thành công |

Mẫu trên **gợi ý** entry account determination cho tổ hợp VN01/class 3000 thiếu hoặc sai, nhưng vẫn phải kiểm tra **valuation grouping code, account modifier, chart of accounts, transaction key** và log. Nếu T1 thành công, cần đi sâu khác biệt material hoặc chứng từ. Nếu T0 thiếu accounting view, cấu hình có thể vẫn hoàn chỉnh.

Các test tạo bút toán phải thực hiện trên môi trường phù hợp và có biện pháp dọn dữ liệu thử. Trong môi trường thật, ưu tiên **đọc chứng từ lịch sử hợp lệ** như đối chứng; không phát sinh GR/hóa đơn giả để chẩn đoán.

## 5. Ví dụ MM–FI: không hạch toán được GR do xác định tài khoản

### 5.1. Mô tả tình huống và luồng kỳ vọng

Nhà máy **VN01**, company code **C001** mua vật tư **RM-100** theo PO **4500001001**, item **10**, số lượng **20 EA**, giá giả định **200.000 VND/EA**. Vật tư là hàng tồn kho được định giá, **standard price bằng giá PO**, không có chênh lệch giá/thuế/chi phí khác. Kịch bản giả định là **goods receipt có định giá cho PO**, movement **101**, không phải mua tiêu dùng trực tiếp hoặc special stock.

Khi GR đủ 20 EA, giá trị dự kiến:

\[
20\ \text{EA}\times200.000\ \text{VND/EA}=4.000.000\ \text{VND}.
\]

Ở mô hình định khoản điển hình:

| Giao dịch | Ghi Nợ | Ghi Có | Giá trị giả định |
|---|---|---|---:|
| GR 101 tham chiếu PO | Tài khoản tồn kho, xác định qua **BSX** | Tài khoản GR/IR, xác định qua **WRX** | 4.000.000 VND |

**BSX** và **WRX** là các transaction key thường dùng trong **automatic account determination** của MM/FI; G/L cụ thể do customizing và valuation xác định. Việc một chứng từ có phát sinh các dòng bổ sung như price difference hoặc tài khoản đặc thù phụ thuộc price control, PO, valuation, transaction và thiết lập thực tế. Không áp dụng bảng định khoản này cho mọi loại hàng hóa, mọi movement type.

Giả sử người dùng nhận lỗi **“Không xác định được G/L account cho bút toán tồn kho”** khi post GR. Phân tích phải bắt đầu từ **account determination key thực tế**:

```text
Purchase Order item / Goods Movement 101
   -> Material + Plant + Valuation area
   -> Price control / Valuation class của material
   -> Valuation grouping code và Chart of Accounts
   -> Transaction key (ví dụ BSX hoặc WRX; có modifier nếu áp dụng)
   -> Account determination entry
   -> G/L account hợp lệ trong company code
   -> Material document / FI accounting document theo quy trình
```

### 5.2. Ba nguyên nhân có thể tạo lỗi trông giống nhau

**Trường hợp A — CONFIG.** Material RM-100 có accounting view hợp lệ, **valuation class 3000** đúng thiết kế. Công ty quy định material class 3000 tại valuation grouping code tương ứng phải ghi vào tài khoản tồn kho **150100**; tuy nhiên entry **OBYC/BSX** cho tổ hợp đó chưa được duy trì, hoặc ánh xạ đến G/L không phù hợp. Những material khác cùng tổ hợp cũng lỗi. Đã có bằng chứng truy rule và entry thiếu/sai → **CONFIG**.

**Trường hợp B — MASTER_DATA.** Tổ hợp OBYC/BSX cho class 3000 đã hợp lệ và material đối chứng post được, nhưng RM-100 chưa có accounting view cho valuation area VN01, bị trống valuation class hoặc class đang lưu sai so thiết kế. Lỗi nằm ở **material master/extension**; giải pháp là hoàn thiện, sửa hoặc đồng bộ master theo quyền và phê duyệt, **không tạo thêm G/L mapping tùy tiện để hợp thức hóa class sai**.

**Trường hợp C — TRANSACTION.** Master và rule đều phù hợp, nhưng người nhập đang thực hiện **goods movement không đúng nghiệp vụ**, tham chiếu nhầm PO item, nhập vào plant khác, hoặc chọn **posting date ở kỳ đã đóng**. Khi đó hệ thống có thể chọn một nhánh account determination khác hoặc chặn ngay trước posting. Cần sửa **loại giao dịch/ngày/chứng từ nguồn** theo nghiệp vụ; không sửa valuation class chỉ vì thử lại không thành công.

**Một lỗi có thể kéo theo lỗi khác:** Material thiếu valuation class có thể khiến log nói “No account determined”; bản chất ban đầu là thiếu dữ liệu chủ. Nếu material đã được sửa nhưng OBYC vẫn thiếu entry cho class đúng, còn tồn tại **hai root cause kế tiếp**. Biên bản phải ghi từng lần kiểm tra và kết quả sau sửa, không chỉ nhãn cuối cùng.

### 5.3. Bộ chứng cứ để kết luận

| Dữ liệu cần thu | Để trả lời câu hỏi gì? |
|---|---|
| PO header/item, account assignment, material, plant | Người dùng có chọn đúng nghiệp vụ mua nhập kho và tổ chức không? |
| Material accounting view, valuation area, valuation class, price control | Master đầu vào cho account determination đã đầy đủ, hợp lệ chưa? |
| Transaction key, valuation grouping code, chart of accounts, entry account determination | Cấu hình OBYC có entry cho **đúng tổ hợp đang lỗi** không? |
| Posting date/fiscal period, movement type, reversal, material document | Giao dịch đã post hay chưa; có chọn sai ngày/loại nghiệp vụ không? |
| FI/accounting document hoặc error log | G/L thực dùng là gì; FI đã ghi sổ hay chưa? |
| Chứng từ đối chứng cùng rule | Phạm vi lỗi một material, một company/plant hay cả một rule? |

### 5.4. Phép tính và kết luận sau khắc phục

Trong giả định tình huống, thành công không chỉ là màn hình không còn lỗi: phải có **GR net 20 EA**, material document hợp lệ và chứng từ kế toán ghi nhận **Nợ tồn kho 4.000.000 VND / Có GR/IR 4.000.000 VND** theo cấu hình. Nếu GR chỉ có 18 EA, giá trị tương ứng **3.600.000 VND** trong giả định đơn giá không đổi; **không cộng thêm 2 EA** để làm khớp PO nếu kho thực nhận 18.

Nếu tổ chức chỉ chấp nhận GR 18 EA vì thiếu thực tế, phần 2 EA còn mở là **sai khác về giao nhận**, không phải lỗi OBYC. Đây là ví dụ về việc tách **nghiệp vụ chưa hoàn tất** khỏi **lỗi xác định tài khoản**.

## 6. Ví dụ SD–FI: billing đã tạo nhưng không chuyển được sang FI

### 6.1. Chia rõ PGI và billing

Một quy trình bán hàng điển hình:

```mermaid
flowchart LR
  A["Sales Order"] --> B["Outbound Delivery"]
  B --> C["Picking / Packing"]
  C --> D["Post Goods Issue"]
  D --> E["MM: Giảm tồn / FI: Giá vốn"]
  B --> F["Billing Document"]
  F --> G["Xác định tài khoản doanh thu"]
  G --> H["FI: AR / Revenue / Tax theo quy tắc"]
```

Trong nhiều kịch bản, billing dựa trên delivery sau PGI; một số loại billing có cơ sở khác. Mũi tên biểu thị hai nhánh kế toán cần đối chiếu, không khẳng định thứ tự chứng từ có thể thay thế cho tất cả billing types.

Giả sử bán **30 EA** của vật tư **FG-200**, giá trước thuế **500.000 VND/EA**; standard cost giả định **300.000 VND/EA**. Không xét thuế, giảm giá hay chi phí vận chuyển. Khi thực hiện đúng:

| Mốc | Giá trị kỳ vọng | Cặp đối chiếu |
|---|---:|---|
| PGI 30 EA | 30 × 300.000 = **9.000.000 VND** | Giảm tồn và giá vốn theo quy tắc định giá |
| Billing 30 EA | 30 × 500.000 = **15.000.000 VND** | Khoản phải thu và doanh thu, không xét thuế |

Nếu **PGI đã hoàn tất 30 EA** nhưng billing **chưa post FI**, không kết luận giá vốn sai chỉ vì doanh thu chưa có. Phải tách hai sự kiện, hai chứng từ, hai cơ chế account determination và ngày hạch toán.

### 6.2. Ba nhóm nguyên nhân ở nhánh billing

| Giả định chứng cứ | Phân loại ban đầu | Bằng chứng xác nhận |
|---|---|---|
| Billing đầy đủ, material/customer có account assignment group phù hợp nhưng **VKOA thiếu entry** cho tổ hợp account key và sales/COA được chọn | **CONFIG** | Phân tích determination và entry tương ứng; đối chứng cùng tổ hợp |
| Cấu hình VKOA hợp lệ, nhưng **customer/material account assignment group** còn thiếu/sai hoặc BP thiếu company-code data/reconciliation account theo quy trình | **MASTER_DATA** | Bản master tại thời điểm billing và chứng từ đối chứng |
| Sales order/delivery chưa đạt điều kiện billing, **billing block**, billing chưa tạo, billing document bị cancel hoặc chưa release/accounting transfer | **TRANSACTION** | Document flow, billing status, blocking reason, posting log |
| Có billing document và application report thành công nhưng FI chưa hiển thị ở một báo cáo | **CẦN XÁC MINH** | Accounting document, company code, period, ledger, filter và thời điểm |

**VKOA** được dùng cho xác định tài khoản doanh thu của SD theo các bảng/quy tắc xác định tài khoản mà doanh nghiệp cấu hình. Nó khác **OBYC** cho các nghiệp vụ tự động hạch toán vật tư. Trước khi xử lý, xác nhận account key/pricing condition thực sự tạo posting, sales organization, chart of accounts và nhóm xác định tài khoản của material/customer.

Trong S/4HANA có thể phải kiểm tra đồng thời **tài khoản công nợ (reconciliation account)** trên BP/các dữ liệu company code, **revenue account determination** từ SD, **tax determination** và **FI posting period**. Thông báo “No account” không tự chỉ rõ lớp nào nếu chưa xem accounting transfer log.

### 6.3. Ví dụ đối chứng giúp loại suy luận sai

Giả sử vật tư **FG-200** và **FG-201** cùng sales organization, cùng material account assignment group, cùng pricing account key, billing cùng loại:

- **FG-200** không có tài khoản doanh thu khi post, **FG-201** post được: so BP, material master, pricing, company code và account determination key từ **hai chứng từ thực tế**. Không thể kết luận VKOA thiếu chỉ từ một lỗi.
- Cả hai đều lỗi với **cùng tổ hợp key**, trong khi loại bán hàng khác có account key khác chạy được: tìm entry VKOA tương ứng trước.
- Billing từ một customer cụ thể lỗi vì **company-code view của BP thiếu reconciliation account**, nhưng customer khác cùng VKOA đã post được: vấn đề nằm ở **BP master**, dù màn hình lỗi xuất hiện khi chuyển billing sang FI.
- Billing document còn **billing block** hoặc chưa có accounting transfer nhưng master/cấu hình đã đúng: xử lý **trạng thái giao dịch**, không tạo thêm entry VKOA.

### 6.4. Điều kiện kiểm chứng thành công

Sau khắc phục, báo cáo phải nối được **sales order item → outbound delivery item → PGI material document → billing document → FI accounting document**; đồng thời bảo đảm số lượng và giá trị riêng theo từng mốc. Với giả định trên, kiểm chứng **30 EA PGI** và **9.000.000 VND giá vốn**; **billing 15.000.000 VND doanh thu trước thuế** kèm khoản phải thu thích hợp. Không suy ra lãi kế toán cuối cùng chỉ bằng 15 triệu trừ 9 triệu nếu còn chiết khấu, thuế, chi phí phân phối, giá vốn bổ sung hoặc điều chỉnh.

## 7. Ví dụ PP–CO và logistics: khi chi phí hoặc vật tư không xuất hiện

### 7.1. Lệnh sản xuất và xác nhận hoạt động

Một lệnh sản xuất **PRD-7001**, vật tư **FG-310**, plant **VN01**, số lượng dự kiến **100 EA**, có operation hàn ở work center **WC-WELD**. Xác nhận 10 giờ máy, đơn giá hoạt động giả định **150.000 VND/giờ** nên kỳ vọng CO ghi nhận:

\[
10\ \text{giờ}\times150.000\ \text{VND/giờ}
=1.500.000\ \text{VND}.
\]

Để xác nhận khoản actual activity allocation, cần kiểm tra **work center → cost center → activity type**, công thức phân bổ từ routing/standard values, giá hoạt động có hiệu lực trong kỳ, kết quả confirmation và chứng từ CO. Ba nhóm lỗi:

1. **CONFIG:** Quy tắc xác định hoạt động hoặc công thức/time-ticket assignment sai thiết kế; cơ chế tính giá/định mức/settlement không phù hợp với order type hoặc costing scenario.
2. **MASTER_DATA:** Work center thiếu gán cost center hoặc activity type cần dùng, cost center không có hiệu lực, activity price chưa được duy trì trong kỳ nếu hệ thống yêu cầu.
3. **TRANSACTION:** Operation chưa được xác nhận, nhập 8 giờ thay vì 10, confirmation bị hủy, chọn nhầm order/operation hoặc còn lỗi hậu hạch toán.

Nếu thực tế chỉ xác nhận **8 giờ**, theo giả định đơn giá không đổi, khoản phân bổ kỳ vọng từ **actual confirmed hours** là **1.200.000 VND**, không phải 1.500.000 VND. Đây có thể là giao dịch đúng với thực tế 8 giờ; muốn kết luận thiếu **300.000 VND** phải xác định giờ thực tế và trạng thái xác nhận.

### 7.2. Xuất nguyên liệu cho lệnh sản xuất

Trường hợp order cần **50 KG** nguyên liệu nhưng cost report không có giá trị tiêu hao:

| Bằng chứng | Khả năng nguyên nhân | Kiểm tra đầu tiên |
|---|---|---|
| Reservation đúng, chưa có material document GI **261** | Bước thực thi thiếu hoặc goods movement lỗi | Chứng từ vật tư và log backflush/COGI nếu dùng |
| Material không được mở rộng cho plant/valuation area phù hợp | Dữ liệu chủ | Material master, trạng thái và valuation |
| GI được tạo nhưng account determination không tìm được G/L theo key hợp lệ | Cấu hình | Movement type/transaction key, OBYC và vật tư |
| GI 261 được post và sau đó đảo **262** | Diễn tiến giao dịch, không nhất thiết lỗi tích hợp | Net GI, reversal reference và cost report |
| GI đúng nhưng cost report lọc kỳ trước hoặc CO object khác | Reporting/reference | Posting date, fiscal period, order/account assignment |

**Số lượng reservation không phải số lượng đã xuất**. Trong thực tế có thể dùng backflush từ confirmation; nếu backflush post thất bại, một confirmation thành công chưa chắc GI đã phát sinh đầy đủ. Kiểm tra **cả material document và xác nhận**.

### 7.3. Kho EWM và MM-IM: tách trạng thái kho với ghi sổ

Một delivery có **picking confirmed 40 EA** trong EWM nhưng **PGI chưa post** trên S/4HANA. Nếu người dùng nói “tồn ERP sai vì chưa giảm 40 EA”, cần xem quy trình cho phép khi nào GI thực sự phát sinh. Đây có thể là **mốc giao dịch chưa hoàn tất**, không phải lỗi cấu hình liên phân hệ.

Ngược lại, nếu **EWM đã phát sinh sự kiện GI hợp lệ** nhưng message/queue đến S/4HANA lỗi, phải xác minh **technical integration** và status inbound trước khi suy thiếu vật tư master hoặc sửa bằng GI thủ công. Tránh **post hai lần** khi lần đầu đã xử lý ở một hệ thống nhưng chưa phản hồi hoàn tất.

## 8. Khi lỗi xuất hiện trong IDoc, API, middleware hoặc batch job

### 8.1. Phân biệt lỗi truyền với lỗi ứng dụng nhận

Trong luồng bất đồng bộ, kết quả “HTTP success”, “IDoc đã đến” hoặc “job completed” chỉ là bằng chứng ở checkpoint tương ứng. Phân tích cần phân biệt:

| Tình trạng | Điều có thể kết luận | Điều chưa thể kết luận |
|---|---|---|
| Chưa có outbound message | Đã lỗi hoặc bị lọc trước thời điểm phát | Master đích sai |
| Outbound tạo thành công, gửi thất bại | Có vấn đề ở kết nối, endpoint, xác thực, format hoặc retry | Chứng từ nghiệp vụ đích đã tạo |
| Message đến đích, application validation lỗi | Đã đến B4 nhưng một điều kiện xử lý không đạt | Chắc chắn là lỗi interface mapping |
| Application processed/success | B4 cho thấy xử lý thành công theo semantics của interface | FI/CO/MM posting có đủ mọi hậu xử lý/đối chiếu |
| Có target document, status nguồn vẫn pending | Có thể thiếu phản hồi, correlation hoặc synchronization | Phải tạo lại chứng từ |

**IDoc inbound status 51** thường báo lỗi ứng dụng, có thể do **CONFIG, MASTER_DATA hoặc TRANSACTION**; số 51 không chỉ định tự động nguyên nhân. **IDoc status 53** thường phản ánh application document đã được xử lý thành công theo interface, song vẫn cần tìm **chứng từ đích, trạng thái business và bút toán** để nghiệm thu toàn bộ quy trình.

### 8.2. Nơi tìm dấu vết theo kiến trúc

| Hạ tầng/quy trình | Công cụ hoặc loại log ví dụ | Cần đọc |
|---|---|---|
| **Application log** | **SLG1** hoặc application log trên Fiori | Object/subobject, timestamp, message variables, business key |
| **IDoc** | **WE02/WE05**, partner configuration **WE20**, phân phối khi có ALE | IDoc/control record, segment, status, application error, partner/mapping |
| **tRFC/qRFC** | **SM58**, **SMQ1/SMQ2** hoặc monitor tương ứng | Queue/LUW, RFC destination, lỗi truyền, status và retry |
| **AIF** khi có cài đặt | Monitor lỗi của **SAP Application Interface Framework** | Key field, mapping/validation error, status và khả năng reprocess |
| **SAP Integration Suite / Cloud Integration** | Monitor Message Processing, iFlow trace/log được phép truy cập | Message ID, input/output payload, mapping, endpoint, receiver response |
| **S/4HANA business documents** | Fiori apps hoặc SAP GUI được cấp quyền (ME23N, MIGO, VA03, VL03N, VF03, FB03...) | Document flow, material/accounting docs, posting period, thay đổi |
| **Authorization/technical failure** | Kiểm tra quyền, HTTP/RFC response, trace/dump theo vai trò quản trị | Lỗi security/transport/code tách khỏi logic nghiệp vụ |

Chỉ tra các transaction thực sự có trong deployment và được cấp quyền. Không bật trace chi tiết hoặc sao chép payload chứa dữ liệu nhạy cảm không cần thiết; khi chia sẻ hồ sơ lỗi, che thông tin khách hàng, giá, mã định danh cá nhân theo chính sách doanh nghiệp.

### 8.3. Quy tắc xử lý lại an toàn

**Trước khi retry/reprocess** luôn xác định:

- **Nguồn:** business key, source document + item, event type, số lần gửi, timestamp.
- **Tích hợp:** message/correlation ID, idempotency key nếu thiết kế có, lỗi cuối, tình trạng queue.
- **Đích:** target document + item có tồn tại chưa, status có active/reversed/canceled không, có bút toán thực tế hay chưa.
- **Tính hợp lệ nghiệp vụ:** dữ liệu nguồn đã được phê duyệt để gửi lại; kịch bản cho phép update/upsert/reversal hay phải tạo chứng từ mới.
- **Kết quả mong muốn:** chỉ một chứng từ đích hợp lệ theo quy tắc xử lý, không tạo trùng số lượng, giá trị hoặc bút toán.

Nếu **đích đã có chứng từ hợp lệ** nhưng nguồn chưa nhận phản hồi, hãy khôi phục **trạng thái/mapping phản hồi** theo quy trình; không tự gửi lại như giao dịch mới. Nếu đích thất bại trước khi post, có thể sửa cấu hình/dữ liệu chủ/chứng từ rồi reprocess có kiểm soát.

## 9. Ma trận triệu chứng, bằng chứng và hành động

| Triệu chứng | Giả thuyết CONFIG | Giả thuyết MASTER_DATA | Giả thuyết TRANSACTION | Phép thử quyết định |
|---|---|---|---|---|
| GR báo không xác định G/L | Thiếu OBYC entry cho transaction/valuation key hợp lệ | Material valuation class hoặc accounting view thiếu/sai | Movement/PO item/plant tham chiếu sai | Lấy đúng key tại thời điểm GR, đối chiếu OBYC và material/account assignment |
| Billing không sang FI | VKOA/account determination sai; rule billing không đúng | BP company-code view, material/customer account assignment group thiếu | Billing block, billing chưa tạo/cancel/chưa release | Xem transfer-to-accounting log, rule đã chọn và status billing |
| Production order thiếu chi phí hoạt động | Costing/confirmation rule hoặc công thức không phù hợp | Work center, cost center, activity type/price thiếu | Chưa confirm, confirm ít giờ hoặc bị đảo | Xem operation confirmation, master liên quan, actual CO document |
| Delivery đã pick nhưng stock MM-IM chưa giảm | PGI integration/status trigger sai | Mapping warehouse/plant/SLoc hoặc product master có vấn đề | Chưa PGI; còn packing/loading hoặc delivery block | Đối chiếu delivery GI status với EWM event và material document |
| IDoc status 51 | Validation/mapping/partner configuration sai | Material/BP không tồn tại tại đích | Payload có ngày/lượng/reference không hợp lệ | Đọc message variables và failed segment, tra key tại target |
| Giao diện API trả HTTP 200 nhưng thiếu invoice | Mapping/async job không thực hiện nghiệp vụ | Chưa có BP/material tương ứng | Invoice bị hold/chưa post hoặc message chỉ xác nhận tiếp nhận | Tra transaction status, correlation ID và accounting document |
| Một plant lỗi, plant khác chạy | Tổ chức/valuation grouping/plant mapping khác | Material chưa được mở rộng cho plant lỗi | Chọn plant sai trên chứng từ | So cấu hình, material extension và chứng từ có cùng key khác |
| Số lượng đủ, giá trị FI khác | Price/cost determination và posting rule khác | Valuation price, price control hoặc master liên quan sai | Khác kỳ, đảo chứng từ, posting condition | Truy material/accounting document theo kỳ, currency, ledger |
| Dữ liệu QAS đúng, PRD lỗi | Transport/config/version thiếu | Master PRD chưa đồng bộ | Dữ liệu/chứng từ/period khác | So cả **config release**, **master snapshot** và **input transaction** |
| Bị từ chối do “period closed” | Lịch kiểm soát kỳ được thiết lập không đúng chính sách | Thường không phải master chính | Posting date ở kỳ đã đóng đúng quy trình | Kiểm tra kỳ công ty, chứng từ và lịch đóng kỳ |

**Đọc bảng như cách chọn phép thử**, không phải bảng kết luận tự động. Một hệ thống có thể có **master data khác nhau** giữa hai plant ngay cả khi customizing giống nhau; một chứng từ được tái tạo ở QAS có thể chạy vì khác **kỳ, bản giá, trạng thái khách hàng hoặc cơ chế tích hợp**.

## 10. Quy trình điều tra sự cố thực tế từ đầu đến cuối

### 10.1. Giai đoạn 1 — Thu thập đủ dấu vết trước khi chỉnh sửa

Tạo một hồ sơ sự cố gồm:

1. **Business intent**: mong đợi nghiệp vụ và chứng từ kết quả (ví dụ GR 20 EA, billing 15 triệu).
2. **Phạm vi**: hệ thống/client, plant, company code, sales organization, storage location, controlling area, fiscal period và tiền tệ.
3. **Source document**: số chứng từ/item, loại, trạng thái, vật tư/partner, account assignment, quantity, UoM, giá, ngày.
4. **Điểm thất bại**: bước cuối đã thành công B0–B6, exact error text/message class/number và thời điểm.
5. **Trace tích hợp nếu có**: IDoc/API/queue/correlation ID, payload source/target, mapping version, application log.
6. **Master snapshot và rule**: version/trạng thái bản ghi chủ; tổ hợp key sử dụng để xác định account/movement/status ở đúng thời điểm.
7. **Target document**: đã tồn tại hay chưa, có reversal/cancel/duplicate không; accounting document, material document, settlement document nếu phù hợp.
8. **Baseline so sánh**: một giao dịch hợp lệ có điều kiện tương tự và phần khác biệt được đánh dấu.

Chụp dữ liệu **trước khi chỉnh** vì sau khi đổi material master, customizing hoặc status, có thể không tái tạo được nguyên nhân của lần lỗi ban đầu.

### 10.2. Giai đoạn 2 — Thu hẹp theo phạm vi lỗi

| Phép quan sát | Điều có thể gợi ý | Bằng chứng cần bổ sung |
|---|---|---|
| Tất cả material class 3000 đều lỗi ở VN01 | Account determination/config theo tổ hợp này | Rule + key + entry cần có |
| Chỉ một material lỗi, cùng class và plant | Material view, trạng thái, UoM hoặc chứng từ đặc thù | So từng trường master/PO/GR |
| Chỉ một user lỗi, người khác post được cùng nghiệp vụ | Authorization hoặc thao tác khác nhau | Role, message, field values tại lúc post |
| Chỉ một batch interface lỗi | Payload nguồn, hàng đợi, mapping, dữ liệu riêng batch | Message payload và target app log |
| Chỉ lỗi cuối tháng | Period control, time boundary, hạch toán cuối kỳ | Posting date, fiscal period, calendar, cut-off |
| Chỉ hóa đơn customer mới lỗi | BP master, pricing/account assignment, sales area | Dữ liệu BP và account determination thực tế |

Không dùng **tần suất lỗi** thay bằng chứng. Kết quả thành công của một material cùng class chưa chứng minh cấu hình chung đúng cho một customer/account key khác.

### 10.3. Giai đoạn 3 — Xác nhận nguyên nhân trước sửa

Một kết luận nên có đủ **điều kiện tái hiện**, **giá trị gây lỗi**, **quy tắc áp dụng**, **thao tác chứng minh**, **nguồn sở hữu**. Ví dụ:

> “GR 101 cho PO 4500001001/item 10 của RM-100 tại valuation area VN01 đang sử dụng valuation class 3000; application log cho thấy không tìm được tài khoản tồn kho cho tổ hợp BSX/valuation grouping code đã xác định. Material accounting view hợp lệ và PO đúng loại. Tổ hợp OBYC cần theo thiết kế hiện không có entry. Lỗi được xác nhận là **CONFIG – MM–FI account determination**.”

Đây là **mẫu câu kết luận sau khi đã có chứng cứ**, không khẳng định các trạng thái này đã xảy ra ngoài hệ thống giả định. Một thông báo “No G/L account” đơn độc chưa đủ cho câu kết luận đó.

### 10.4. Giai đoạn 4 — Sửa đúng lớp và kiểm thử hồi quy

| Root cause xác nhận | Người phụ trách và hành động điển hình | Kiểm thử sau sửa |
|---|---|---|
| **CONFIG – Functional customizing** | SAP Functional/Finance owner sửa entry/rule trên môi trường quản lý cấu hình; kiểm tra transport/approval | Cùng tổ hợp key lỗi đã xử lý và các tổ hợp đối chứng không bị ảnh hưởng |
| **CONFIG – Interface mapping/routing** | Integration owner sửa mapping, destination, trigger hoặc partner setup theo change control | Payload source/target đúng; một chứng từ đích được tạo; callback/status hoàn tất |
| **MASTER_DATA** | Master data owner mở rộng/cập nhật bản ghi, bảo đảm hiệu lực và đồng bộ | Tạo/xử lý lại đúng chứng từ; xác nhận material/BP/master ở đích khớp |
| **TRANSACTION** | Nghiệp vụ PP/MM/SD/FI hoàn thiện/chỉnh/hủy/đảo chứng từ đúng quyền | Document flow liền mạch, lượng/giá trị và status đúng |
| **AUTHORIZATION/TECHNICAL** | Security/Basis/Integration owner xử lý role, endpoint, queue, hệ thống | Cùng quyền/điều kiện được kiểm tra; có bằng chứng không duplicate |
| **MIXED_CAUSE** | Phân công nhiều owner; giải quyết theo thứ tự nguyên nhân phụ thuộc | Retest sau từng sửa, lập dấu vết mỗi thay đổi |

**Kiểm thử hồi quy tối thiểu:** đúng luồng ban đầu, một trường hợp trước đó thành công sử dụng cùng rule, và trường hợp gần ranh giới quy tắc (ví dụ khác valuation class, sales org hoặc posting period) nếu thay đổi có thể tác động. Với sửa interface, phải thêm kiểm tra retry/idempotency và không tạo duplicate.

Không chỉnh hàng loạt material master, thêm G/L account mapping hoặc mở kỳ kế toán chỉ để vượt qua một thông báo lỗi khi chưa xác nhận bản thiết kế nghiệp vụ.

## 11. Mẫu biên bản phân loại và nghiệm thu

### 11.1. Phiếu phân tích nguyên nhân

| Trường | Ví dụ giả định |
|---|---|
| Incident ID | INC-SAP-20270118-022 |
| Process / boundary | MM PO → GR 101 → FI |
| Business expectation | GR 20 EA RM-100, 4.000.000 VND |
| System/client/org | S/4HANA-QAS / C001 / VN01 |
| Source document | PO 4500001001/item 10 |
| Last successful checkpoint | B1: PO hợp lệ; B2: account determination lỗi |
| Error evidence | Message ID, message text, screen/log, timestamp |
| Determination input | Movement 101; valuation class 3000; valuation grouping code + key BSX tương ứng |
| Rule evidence | OBYC entry cho tổ hợp được duyệt chưa có |
| Master evidence | Accounting view RM-100/VN01 hợp lệ |
| Transaction evidence | Tham chiếu PO và kỳ đúng |
| Root cause | **CONFIG – missing account determination entry** |
| Owner / approved change | MM–FI Functional; cập nhật cấu hình theo change request |
| Retest | GR 20 EA, material document + FI document; đúng giá trị 4.000.000 VND |
| Scope of regression | Class 3000 tại VN01; class đối chứng; valuation grouping liên quan |
| Close criteria | Không còn lỗi, chứng từ đúng, không ghi trùng, kiểm tra chênh lệch = 0 |

**Cấm kết luận “Fixed” chỉ vì message đã biến mất.** Nếu sau khi sửa account determination, chứng từ post thành công nhưng vào **G/L sai**, sự cố chưa được giải quyết về mặt nghiệp vụ.

### 11.2. Tiêu chí nghiệm thu đối chiếu liên phân hệ

- Có **tập chứng cứ nguồn–đích** với đúng document reference/item, tổ chức và thời điểm.
- Đã chỉ ra **checkpoint đầu tiên sai**, rule/master/transaction gây lỗi và nhóm root cause được xác nhận hoặc còn mở.
- Sửa đổi được thực hiện đúng **owner, phân quyền và quy trình thay đổi**; không có thao tác sửa dữ liệu không truy vết.
- **Số lượng, đơn vị, ngày, trạng thái và giá trị** đã được đối chiếu phù hợp giữa các phân hệ; mọi reversal, credit hoặc bút toán điều chỉnh được tính đúng.
- **Kế toán** được kiểm tra theo company code, G/L, posting period, ledger, currency và cost object khi có áp dụng.
- Không có **queue/message lỗi chưa giải thích** hoặc **duplicate** do retry; đã xác minh target object ở trạng thái cuối đúng.
- Kiểm thử hồi quy cho tổ hợp liên quan được ghi nhận; người phụ trách nghiệp vụ xác nhận kết quả.

### 11.3. Chỉ số quản trị chất lượng tích hợp

Với một bộ sự cố có cùng khoảng thời gian và định nghĩa rõ:

\[
\text{Tỷ lệ lỗi theo nhóm}=
\frac{\text{số sự cố root cause thuộc nhóm đã xác nhận}}
{\text{tổng số sự cố có root cause đã xác nhận}}
\times100\%.
\]

Phân biệt **confirmed** với **suspected/undetermined**, tránh tính sự cố nhiều nguyên nhân hai lần mà không đặt quy tắc. Theo dõi bổ sung **thời gian tìm root cause**, **tỷ lệ reprocess thành công không duplicate**, **số chứng từ sai hạch toán**, **số lỗi tái phát sau transport/master update**. Tỷ lệ lỗi kỹ thuật thấp nhưng số bút toán sai G/L cao không phải tích hợp đạt yêu cầu.

## 12. Bài luyện tập thực hành

Mỗi ca dưới đây **độc lập**; không cộng số tiền hoặc chứng từ giữa các ca. Người học hãy xác định: **(a)** bước lỗi, **(b)** nhóm root cause hoặc trạng thái cần bổ sung chứng cứ, **(c)** bằng chứng cần lấy, **(d)** hành động và kiểm tra lại.

### Ca A — OBYC hay material master?

Plant VN01, valuation class **3000** dùng G/L tồn kho theo thiết kế. Vật tư **RM-201** có accounting view tại VN01, class 3000. GR 101 cho PO nhập kho báo thiếu tài khoản BSX. Vật tư **RM-202** cũng class 3000 và cùng valuation grouping code, cùng nghiệp vụ, gặp lỗi tương tự. Vật tư **RM-203** class 3100 GR thành công. Log account determination chỉ ra tổ hợp **BSX + grouping code + class 3000** không có entry, trong khi class 3000 hợp lệ theo thiết kế. Cần phân loại và đề nghị sửa gì?

### Ca B — Same error, khác nguyên nhân

Tại cùng plant/valuation grouping code, OBYC đã có entry BSX cho class **3000** và material khác post thành công. Vật tư **RM-211** lại không có accounting view tại valuation area tương ứng. GR báo không xác định tài khoản. Root cause nào được ưu tiên? Có nên tạo thêm OBYC entry để thử không?

### Ca C — Billing không có doanh thu

Billing document cho khách **BP-C10**, material **FG-410**, số lượng **12 EA**, giá chưa thuế **400.000 VND/EA**, đã được tạo. Application log báo không có revenue account; trạng thái chưa transfer thành công sang FI. Phân tích determination cho thấy customer/material assignment groups đều hợp lệ, pricing account key đúng, nhưng thiếu entry VKOA cho tổ hợp chính xác. Hãy tính doanh thu dự kiến, phân loại lỗi và điều kiện retest.

### Ca D — Chi phí activity của lệnh sản xuất

Production order **PRD-9001** có operation máy sử dụng work center **WC-01**; actual confirmation đã ghi **6 giờ**. Activity rate dự kiến **180.000 VND/giờ**. Quy tắc costing/confirmation được kiểm thử thành công cho các work center khác, nhưng WC-01 thiếu gán **cost center/activity type** có hiệu lực. Cost report không thấy chi phí hoạt động. Chênh lệch kỳ vọng là bao nhiêu trong giả định đơn giá cố định? Phân loại nguyên nhân.

### Ca E — Picking và PGI

Outbound delivery dự kiến **50 EA**. EWM WT picking confirmed đủ 50 EA, hàng ở staging; delivery **chưa PGI**, không có material document GI và queue không báo lỗi. Người dùng yêu cầu sửa tích hợp vì MM-IM chưa giảm 50 EA. Có đủ bằng chứng kết luận lỗi interface không? Cần xử lý bước gì?

### Ca F — IDoc status 51, cần thêm chứng cứ

IDoc inbound báo **status 51** với thông báo “material not found in plant VN02”. Material đã tồn tại ở **hệ thống gửi** nhưng không biết tại S/4HANA đích có view VN02 hay không. Có thể kết luận mapping sai hay master data lỗi ngay chưa? Nêu các checkpoint kiểm tra.

### Ca G — Kỳ kế toán đóng

Người dùng tạo GR đúng PO và đúng material ngày **03/02/2027**, nhưng nhập posting date **31/01/2027**. Kỳ tháng 01 đã khóa theo lịch đóng sổ được duyệt; tháng 02 mở. Giao dịch bị chặn “posting period closed”. Đây là lỗi cấu hình hay thao tác giao dịch? Có nên mở lại tháng 01 cho chứng từ này?

### Ca H — Retry có thể tạo trùng

Một iFlow nhận outbound invoice từ hệ thống nguồn, báo timeout sau khi gửi. Ở S/4HANA, chứng từ invoice **đã tồn tại và đã post FI** với source reference tương ứng, nhưng hệ thống gửi chưa nhận phản hồi. Nhóm vận hành định bấm “Resend as new” để khôi phục trạng thái. Cần kiểm tra gì và hướng xử lý an toàn nào?

## 13. Đáp án tự đối chiếu

**A — CONFIG.** Đã có bằng chứng tài liệu chủ hợp lệ, lỗi cùng tổ hợp **BSX + grouping code + class 3000** và thiếu entry theo thiết kế. Functional MM–FI kiểm tra chart of accounts, account determination và thay đổi cấu hình theo quy trình; retest class 3000 và class 3100 đối chứng. Không đổi class của RM-201/RM-202 chỉ để né entry.

**B — MASTER_DATA.** RM-211 thiếu **accounting view** cho valuation area, trong khi OBYC đúng và material đối chứng chạy. Master data owner mở rộng/cập nhật material đúng chuẩn, xác minh class/price control rồi retest. Thêm OBYC entry không giải quyết nguyên nhân và có thể gây tài khoản sai.

**C — CONFIG.** Doanh thu chưa thuế = **12 × 400.000 = 4.800.000 VND**. Cập nhật entry VKOA đúng tổ hợp theo change control. Sau sửa, kiểm tra billing FI transfer thành công, revenue account đúng, giá trị 4,8 triệu theo giả định, AR và status billing, không tạo billing trùng. Nếu có thuế/chiết khấu thực tế phải đối chiếu riêng.

**D — MASTER_DATA.** Chi phí kỳ vọng = **6 × 180.000 = 1.080.000 VND** nếu đủ điều kiện xác nhận và giá hoạt động áp dụng. Work center **WC-01** thiếu liên kết cost center/activity type hiệu lực. Hoàn thiện master, xác nhận activity price/công thức tương ứng, kiểm tra cách xử lý confirmation đã ghi và CO document sau sửa; không nhập confirmation trùng để tạo chi phí.

**E — TRANSACTION / CHƯA HOÀN THÀNH BƯỚC PGI.** WT picking confirmed không đồng nghĩa MM-IM đã giảm; chưa có PGI và không có chứng cứ queue lỗi. Kiểm tra điều kiện packing/loading/delivery và thực hiện PGI theo quy trình khi hàng thực giao; đối chiếu material document và stock sau đó. Chỉ tìm lỗi interface nếu thực tế đã phát GI mà ERP chưa xử lý.

**F — UNDETERMINED, nghiêng về MASTER_DATA nếu material đích thiếu extension.** Status 51 chỉ báo lỗi ứng dụng. Đầu tiên kiểm tra material tại **đích/VN02** (plant view, hiệu lực, block), message segment và mapping product/plant. Nếu material đúng tại đích nhưng payload sai plant do mapping, chuyển hướng tới CONFIG/interface; nếu payload đúng VN02 mà master đích thiếu, là MASTER_DATA.

**G — TRANSACTION theo giả định kỳ đóng đúng chính sách.** Posting date 31/01 nằm trong kỳ đã khóa; người có quyền kiểm tra chứng từ/ngày nhận thực tế và nhập kỳ tháng 02 khi **đúng nguyên tắc kế toán**. Không tự mở lại tháng 01 chỉ để post giao dịch này. Nếu có yêu cầu backposting hợp lệ, cần quyết định riêng của FI với phê duyệt và kiểm soát kỳ.

**H — Không resend như giao dịch mới.** Kiểm tra **source reference, target invoice/document, FI accounting document, correlation/response ID và chính sách idempotency**. Vì target đã post, hướng xử lý là đồng bộ/khôi phục acknowledgement hoặc trạng thái nguồn theo cơ chế tích hợp được duyệt; xác minh không có duplicate và lượng/giá trị đúng. Chỉ reprocess nếu xác định lần đầu chưa tạo đích hoặc thiết kế có cơ chế upsert/chống trùng rõ ràng.

## 14. Những nguyên tắc không được bỏ qua

1. **Triệu chứng không phải root cause.** “Account not found” có thể do customizing hoặc master; “không thấy FI document” có thể do giao dịch chưa release, sai kỳ, queue, quyền lọc hoặc posting thực sự thất bại.
2. **Luôn so đúng checkpoint.** PO không phải GR; picking không phải PGI; billing draft không phải FI posting; confirmation không tự chứng minh GI/backflush đã thành công.
3. **Tách input của rule khỏi rule.** Valuation class, account assignment group, plant, sales area hay activity type phải được xác minh trước khi kết luận OBYC/VKOA/costing mapping thiếu.
4. **Phân biệt lỗi kỹ thuật với logic nghiệp vụ.** Message gửi thành công chưa bảo đảm đối tượng đã post; IDoc status 51 không xác định ngay một loại lỗi.
5. **Giữ chứng từ và số liệu truy vết được.** Business reference, item, posting date, period, currency, quantity/UoM, document flow và correlation ID quan trọng hơn một ảnh chụp thông báo lỗi.
6. **Sửa đúng nguồn gây lỗi và kiểm thử hồi quy.** Sửa cấu hình khi entry/rule được xác nhận sai; sửa master khi bản ghi thiếu/sai; sửa giao dịch khi status/reference/ngày/quantity không đúng. Không dùng chứng từ bù hoặc retry mù để che chênh lệch.
7. **Kết luận bằng kết quả nghiệp vụ.** Thành công nghĩa là **đúng số lượng, trạng thái, đối tượng, tài khoản, giá trị, thời điểm và không trùng**, không chỉ hết thông báo lỗi.

## 15. Tài liệu và chủ đề SAP nên đối chiếu khi triển khai

Các chủ đề liên quan trong **SAP Help Portal** và tài liệu cấu hình theo phiên bản cụ thể:

- **SAP S/4HANA Inventory Management / Automatic Account Determination**: transaction key, valuation class, account determination trong Goods Movement/GR.
- **SAP S/4HANA Sales and Distribution / Revenue Account Determination**: billing, pricing/account key, account assignment group, posting sang Financial Accounting.
- **SAP S/4HANA Production Planning và Product Cost Controlling**: confirmation, work center, activity allocation, goods issue/backflush và actual cost.
- **SAP Business Partner, Material Master và Organizational Structure**: dữ liệu mở rộng theo company code, plant, sales area và valuation area.
- **SAP Application Interface Framework, IDoc, RFC/qRFC và SAP Integration Suite**: application errors, message monitoring, mapping, correlation, status và xử lý lại.
- **SAP S/4HANA Finance / Universal Journal**: đối chiếu accounting documents, G/L line items, period, ledger, currency và account assignment.

**Thông điệp cuối cùng:** Trong tích hợp liên phân hệ, việc chọn đúng biện pháp khắc phục phụ thuộc vào **bằng chứng về quy tắc, dữ liệu đầu vào và trạng thái thực thi tại checkpoint đầu tiên thất bại**. Một lỗi cấu hình phải được chứng minh bằng quy tắc sai/thiếu; một lỗi master bằng thuộc tính bản ghi không đáp ứng; một lỗi thao tác bằng chứng từ hoặc trình tự xử lý chưa đúng. Khi chưa đủ bằng chứng, giữ trạng thái **UNDETERMINED** và tiếp tục truy vết thay vì đưa ra một kết luận thiếu căn cứ.
