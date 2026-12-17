# Lập lịch cuối kỳ theo phụ thuộc giữa FI, CO, MM, SD và PP

## 1. Mục tiêu học tập và phạm vi khóa sổ

Trong **đối chiếu và khóa sổ SAP**, một lịch cuối kỳ không thể chỉ gồm các dòng “MM hoàn tất thứ Hai, CO thứ Ba, FI thứ Tư”. Mỗi phân hệ đều có những nghiệp vụ còn mở, những mốc ghi sổ khác nhau và những dữ liệu đầu vào mà phân hệ khác cần sử dụng. Nếu khóa kỳ sớm, chứng từ hợp lệ có thể không được ghi nhận; nếu chạy phân bổ và kết chuyển trước khi nguồn chi phí hoàn tất, số liệu FI/CO có thể phải tính lại; nếu billing thiếu ở cuối tháng, công nợ và doanh thu không khớp với thực tế đã giao.

Bài thuộc chương **Đối chiếu và khóa sổ**, module **SAP_FUNCTIONAL**: cấu hình và kiểm chứng quy trình nghiệp vụ tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics; đối chiếu dữ liệu chủ, chứng từ và bút toán giữa các phân hệ nhằm xác định sai lệch. Chủ đề tập trung vào **lập lịch theo quan hệ phụ thuộc** giữa **FI (Financial Accounting), CO (Controlling), MM (Materials Management), SD (Sales and Distribution) và PP (Production Planning/Execution)**, có xét QM/kho khi ảnh hưởng tới số lượng, giá trị và trạng thái chứng từ.

Sau bài học, người học có thể:

1. Phân loại một công việc close thành **tiền điều kiện bắt buộc, phụ thuộc mềm, công việc song song** hay **nhánh tùy cấu hình**.
2. Lập lịch từ **cut-off nghiệp vụ → làm sạch chứng từ → đối chiếu nguồn → xử lý chi phí → kiểm G/L → phê duyệt báo cáo** với chủ trách nhiệm và bằng chứng đầu ra.
3. Giải thích vì sao **MM/SD/PP** cung cấp dữ liệu cho **FI/CO**, nhưng không tồn tại một thứ tự cứng áp dụng cho mọi công ty hay mọi phiên bản SAP.
4. Phân biệt trạng thái **đã xử lý tác nghiệp**, **đã ghi sổ**, **đã đối chiếu**, **đã kết chuyển/quyết toán** và **đã khóa kỳ**.
5. Phát hiện tác động lan truyền của hóa đơn đến muộn, goods movement sau cut-off, production order chưa settlement, interface backlog và kỳ FI/MM mở không đồng bộ.

**Điểm chốt:** kế hoạch được coi là đạt khi các phụ thuộc được mô tả rõ, số liệu nguồn có thể truy vết tới bút toán, ngoại lệ có owner và người phê duyệt biết **đang khóa cái gì, ở pháp nhân/kỳ nào, với rủi ro tồn đọng nào**.

## 2. Các thuật ngữ cần thống nhất trước khi lập lịch

| Thuật ngữ | Ý nghĩa thực hành | Điều không được suy luận |
| --- | --- | --- |
| **Period-end close / month-end close** | Tập hoạt động xác nhận số liệu kỳ, phân bổ/kết chuyển, đối chiếu và phê duyệt báo cáo | Không phải một giao dịch SAP duy nhất |
| **Cut-off** | Mốc giờ/ngày xác định giao dịch nào thuộc kỳ; phân biệt event time, posting date và ngày chứng từ | Không phải mọi chứng từ được tạo sau cut-off đều thuộc kỳ sau |
| **Posting period** | Kỳ được phép ghi sổ theo quy tắc FI/MM/CO và đối tượng áp dụng | Mở FI không có nghĩa MM cũng cho post mọi goods movement |
| **Soft close** | Mốc dữ liệu dự kiến ổn định nhưng còn các ngoại lệ được kiểm soát | Không đồng nghĩa khóa kỹ thuật các kỳ |
| **Hard close / final sign-off** | Hoàn thành kiểm soát và phê duyệt; các quyền sửa kỳ cũ được siết theo chính sách | Không đảm bảo kỳ cũ không bao giờ được mở lại theo quy trình đặc biệt |
| **Dependency / predecessor** | Công việc A cần hoàn tất điều kiện cụ thể trước công việc B | Không có nghĩa toàn bộ phân hệ A phải hoàn tất mới được bắt đầu mọi bước của B |
| **Reconciliation** | Đối chiếu số liệu giữa nguồn và sổ/phân hệ, giải thích mọi khác biệt trọng yếu | Số tổng bằng nhau không chứng minh từng dòng đúng |
| **Settlement / allocation** | Kết chuyển/phân bổ chi phí từ cost object đến nơi nhận theo rule | Không giống clearing của AR/AP hoặc GR/IR |
| **Material Ledger actual costing** | Quy trình tính giá thực tế cuối kỳ nếu nghiệp vụ/config kích hoạt | Không tự mặc định mọi hệ thống S/4HANA đều chạy actual costing |

**Phải định nghĩa một lịch theo đơn vị thời gian rõ ràng**: ngày lịch hay ngày làm việc, timezone của đơn vị vận hành, giờ đóng sổ local, fiscal calendar và kỳ đặc biệt. Mốc **T** bên dưới là *ngày kết thúc kỳ đang khóa*, còn **T+1** là *ngày làm việc đầu tiên sau T* trong lịch mẫu; không tự lấy ngày dương lịch cộng một khi vướng cuối tuần hoặc nghỉ lễ.

## 3. Hiểu phụ thuộc trước khi xếp ngày

### 3.1. Bốn kiểu quan hệ phụ thuộc

1. **Bắt buộc (hard dependency):** đầu ra của bước trước là điều kiện để tính hoặc ký duyệt bước sau. Ví dụ: cần các goods movements có hiệu lực và dữ liệu order costs đã đầy đủ trước khi chốt variance/settlement sản xuất.
2. **Mềm (soft dependency):** có thể bắt đầu bước sau trên snapshot tạm thời nhưng phải **chạy lại hoặc xác nhận delta** khi dữ liệu nguồn thay đổi. Ví dụ: FI có thể kiểm tra GR/IR hàng ngày dù invoice verification chưa đóng.
3. **Song song:** các nhóm xử lý độc lập hoặc có thể cùng chạy, rồi đồng bộ ở một **gate**. Ví dụ: MM kiểm tra GR/IR, SD kiểm tra unbilled deliveries và PP kiểm open production orders song song.
4. **Theo điều kiện:** chỉ áp dụng nếu tính năng/quy trình được dùng. Ví dụ **actual costing trong Material Ledger**, intercompany reconciliation, revenue accounting, project settlement, batch management, EWM queues hoặc manufacturing WIP theo cấu hình.

Trong thực tế, quy trình không phải “FI đợi CO đợi PP đợi MM” một chiều. **FI-AP** có thể cần xử lý supplier invoice để **CO** đủ actual costs; **CO allocations** có thể là đầu vào cho chi phí production order; **PP settlement** lại tạo bút toán trở về **FI/CO**. Phải tách **FI làm sạch đầu vào** khỏi **FI hoàn tất sau kết chuyển**, tránh tạo lịch phụ thuộc vòng tròn.

### 3.2. Sơ đồ phụ thuộc điển hình

```mermaid
flowchart TB
    A["T: cut-off theo quy trình<br/>định nghĩa kỳ, timezone, posting date"] --> B["MM: GR/GI, stock, IV/GR-IR<br/>kiểm chứng từ và lượng"]
    A --> C["SD: PGI, billing due,<br/>billing sang FI-AR"]
    A --> D["PP: GI/GR lệnh sản xuất,<br/>confirmations, open orders"]
    A --> E["FI: AP/AR/GL đầu vào,<br/>bank, accruals, journal validation"]
    B --> G["Gate dữ liệu vận hành<br/>đối chiếu delta và exceptions"]
    C --> G
    D --> G
    E --> H["CO: actual costs, allocations,<br/>cost center / activity rates"]
    G --> H
    H --> I["PP/CO: WIP, variance,<br/>settlement theo trạng thái lệnh"]
    I --> J{"Có Material Ledger<br/>actual costing?"}
    B --> J
    J -->|Có| K["ML actual costing và<br/>post closing được phê duyệt"]
    J -->|Không| L["FI: đối chiếu G/L, subledger,<br/>inventory, GR/IR, revenue/COGS"]
    K --> L
    C --> L
    E --> L
    L --> M["Review controller, xử lý ngoại lệ<br/>tái đối chiếu và sign-off"]
    M --> N["Đóng kỳ, khóa quyền phù hợp<br/>lưu evidence / báo cáo"]
```

Sơ đồ là **một thiết kế tham khảo**. Việc quyết định đúng thứ tự giữa CO allocations, production settlement và actual costing phụ thuộc production costing scenario, actual activity price calculation, order status và phiên bản hệ thống. **Không vận hành nguyên sơ đồ như script bắt buộc** khi chưa xác minh configuration, nguồn actual cost và chứng từ sau mỗi bước.

### 3.3. “Gate” là gì và vì sao quan trọng?

Một **gate** là điểm xác nhận đầu vào đã **đủ điều kiện** để công việc tiếp theo cho số liệu đáng tin. Mỗi gate cần có:

- **Phạm vi:** company code, plant, fiscal year/period, currency, ledger và các đối tượng chi phí;
- **Bằng chứng:** tên báo cáo/snapshot, document references, kết quả kiểm tổng và dòng;
- **Ngưỡng:** số chênh bằng 0 hoặc dung sai được phê duyệt, thời gian xử lý, trường hợp được phép treo;
- **Owner và approver:** ai làm, ai phê duyệt; không lấy “đã chạy job” thay cho xác nhận;
- **Kết quả rõ:** PASS, PASS_WITH_APPROVED_EXCEPTIONS hoặc FAIL/BLOCKED.

Ví dụ **Gate MM** có thể yêu cầu toàn bộ GR/GI đến cut-off đã post hoặc được ghi trong exception log, GR/IR aged items có phân loại và lượng inventory theo MM đã đối chiếu với tài khoản tồn kho có cùng phạm vi. Nếu chưa pass, **CO/FI có thể làm việc trên số tạm**, nhưng chưa ký khóa sổ cuối kỳ.

## 4. Bản đồ đầu vào, đầu ra và trách nhiệm theo phân hệ

| Phân hệ | Các công việc trước gate | Đầu ra làm điều kiện cho phân hệ khác | Dấu hiệu chưa đủ điều kiện close |
| --- | --- | --- | --- |
| **MM – Purchasing/Inventory** | Post/reverse GR/GI đúng kỳ, rà soát inventory, supplier invoice matching, open GR/IR, stock in transit, price differences | Material documents, invoice verification, inventory/GR-IR balances và đối tượng định giá | GR/IR unexplained, late movements, stock type sai, GR đã có nhưng hóa đơn chưa xử lý |
| **SD – Order-to-Cash** | Xác minh PGI, chưa billing, invoice/cancellation/credit memo, accounting transfer, sales cut-off | Billing documents đã transfer FI, doanh thu/thuế/AR và giá vốn từ PGI | Outbound đã PGI nhưng chưa billing, billing lỗi accounting, reversal chưa ghi nhận |
| **PP – Manufacturing** | Order confirmations, GI 261, GR 101, goods movements/backflush lỗi, order status, WIP/unfinished goods | Actual quantities, actual costs, dữ liệu order settlement và variance | Open order chưa xử lý, error backflush, GR chưa post, order status chưa phù hợp |
| **CO – Management Accounting** | Actual primary/secondary costs, cost-center allocations, activity rates nếu dùng, order/project WIP/variance, settlement | Giá thành và allocations/settlement post về đối tượng nhận; cost object balances được giải thích | Actual costs chưa đủ, settlement error, chưa reconcile cost centers/orders |
| **FI – Financial Accounting** | AP/AR, bank, tax, accruals, depreciation, FX valuation, period checks, reconciliation accounts | Bút toán đã post, trial balance, subledger–G/L và báo cáo cuối kỳ | FI docs lỗi/treo, journal không hợp lệ, open items hoặc G/L chênh chưa được giải thích |
| **Kho/QM/tích hợp** | Warehouse postings, QM usage decision/stock posting, EWM queues và chứng từ chờ | Trạng thái hàng và material documents nhất quán ERP–kho | EWM GI thành công nhưng ERP chưa post, QI stock chưa xử lý, interface bị chặn |

**Ranh giới quan trọng:** PO, SO hoặc production order được tạo không đồng nghĩa kế toán đã ghi chi phí, doanh thu hay công nợ. Phải xác định **sự kiện hạch toán thực tế**. Có nghiệp vụ movement không định giá, stock đặc biệt hoặc cấu hình khác; không dùng một mẫu bút toán cho mọi transaction.

## 5. Lịch mẫu cuối kỳ theo predecessor và milestone

Giả định một tổ chức đang khóa **kỳ P của company code C100**, có plant 1100, FI và CO hoạt động trong SAP, MM/SD/PP tạo actual postings, có thể có Material Ledger actual costing. Lịch dưới đây tính bằng **ngày làm việc**, minh họa quy trình sau T và **không đại diện cho thời hạn bắt buộc của SAP**.

| Mã | Thời điểm mục tiêu | Công việc / người chủ trì | Tiền điều kiện quan trọng | Gate hoặc chứng cứ đầu ra |
| --- | --- | --- | --- | --- |
| P00 | **T−5 đến T−2** | Controller công bố lịch, cut-off và danh sách open items | Lịch tài chính, posting periods, plant/system scope xác nhận | Danh sách tasks, owners, escalation, fiscal period |
| P01 | **T−2 đến T** | MM/SD/PP/Kho xử lý giao dịch thiếu, batch/interface pending | PO/SO/production order và warehouse status | Các chứng từ trước cut-off có owner; backlog đo được |
| P02 | **T, giờ chốt** | FI controller công bố transaction cut-off và snapshot | Phê duyệt chính sách ngày ghi sổ và time zone | Mốc T, danh sách luồng được phép late post |
| P03 | **T+1** | MM kiểm GR/GI, tồn kho, GR/IR, invoice variances | P02; các movements của kỳ đã được phát hiện | MM gate sơ bộ; danh sách hàng chưa invoice/GR |
| P04 | **T+1** | SD kiểm PGI, billing due, credit memo và transfer FI | P02; delivery/billing references đầy đủ | SD gate sơ bộ; unbilled/lỗi posting |
| P05 | **T+1** | PP chốt confirmations, GI/GR, open production orders | P02; backflush errors và stock postings đã kiểm | PP actual costs/quantities sẵn sàng |
| P06 | **T+1 đến T+2** | FI-AP/AR/GL làm sạch postings, bank, accruals và tax input | P02, P03/P04 delta cần đồng bộ | FI đầu vào; unmatched postings và pending được phân loại |
| P07 | **T+2** | CO actual allocations/activity rates theo thiết kế | P05, P06 đủ actual costs; P03 khi tác động material | CO preliminary reconciliation và allocations |
| P08 | **T+3** | PP/CO xử lý WIP, variance, order settlement | P05, P07 và điều kiện status của orders | Settlement logs, order balances và postings liên quan |
| P09 | **T+3 đến T+4, nếu dùng** | Material Ledger actual costing / post closing | P03, P08, price differences và period settings | Actual cost/ML run logs và postings, nếu được cấu hình |
| P10 | **T+4** | FI tổng đối chiếu MM–FI, SD–FI, CO–FI; FX/valuation và báo cáo theo thứ tự thực tế | P03–P09 thuộc phạm vi đã đủ gate | Stock/G-L, GR/IR, AR/AP, COGS/revenue, order balances |
| P11 | **T+5** | FI controller review exceptions, phê duyệt và khóa theo chính sách | P10, các exception có quyết định | Sign-off, audit trail, period closure evidence |

**Có thể chạy đồng thời** P03, P04, P05 và nhiều phần của P06. Thời gian **T+3/T+4** được chọn để thấy quan hệ phụ thuộc, không được suy rằng mọi ML run đều phải chờ chính xác một ngày hay mọi FI revaluation đều luôn chạy sau ML. Tổ chức phải tự xác định thứ tự theo chứng từ và giá trị bị ảnh hưởng.

Để điều hành được, bảng lịch thực tế cần thêm **ngày giờ bắt đầu/kết thúc, estimated duration, predecessor IDs, job/transaction, người dự phòng, SLA, RAG status, số lượng exception mở và link chứng cứ**. Khi một task trên đường găng trễ, phải cập nhật các task phụ thuộc thay vì giữ nguyên ngày sign-off nhưng bỏ qua gate.

## 6. Chi tiết các chuỗi phụ thuộc nghiệp vụ

### 6.1. MM: từ chứng từ hàng đến định giá và GR/IR

**Vì sao MM thường ở gần đầu đường găng?** Goods movement và invoice verification là đầu vào cho giá trị tồn kho, các tài khoản trung gian GR/IR, accounts payable và có thể là chi phí lệnh sản xuất. Một GR post sau cut-off hoặc backdate sẽ làm biến động vật tư và bút toán kỳ đang khóa.

Checklist MM cuối kỳ:

1. Đối chiếu **purchase order history** với các GR 101, reversals/returns và supplier invoices; phân biệt **GR có định giá**, non-valuated GR và special stock.
2. Kiểm tra goods issues/receipts sau T có posting date thuộc P; xử lý theo chính sách late posting đã phê duyệt.
3. Kiểm **GR/IR** theo PO/item và aging: GR chưa invoice, invoice trước GR (nếu quy trình cho phép), giá/số lượng lệch; đừng xóa các số dư chưa giải thích.
4. Đối chiếu stock ở **plant/SLoc/batch/stock type** với material documents, hàng in transit và loại stock liên quan; phân biệt **stock quantity** với **inventory value**.
5. Kiểm price control, valuation class, invoice price differences và **Material Ledger** nếu là một phần của kiến trúc giá thành.
6. Cung cấp MM gate bằng chứng từ và balance cho FI/CO/PP, không chỉ một email “MM đã xong”.

Một **PO đã tạo** thông thường chưa phát sinh AP. Với một **valuated GR** thường gặp, ghi nhận **Nợ tồn kho / Có GR/IR** theo giá trị và account determination; ở **supplier invoice**, có thể **Nợ GR/IR / Nợ VAT đầu vào / Có AP** trong mô hình minh họa. Bút toán thực tế phụ thuộc loại vật tư, account assignment, giá, thuế, tiền tệ, xử lý invoice difference và cấu hình.

**Kiểm soát chuyển giao:** MM gate phải đi kèm thống kê **late GR/GI**, unresolved invoice blocks và GR/IR open amounts. Nếu một chênh lệch được chấp thuận để lại kỳ sau, ghi lý do, số tiền và ảnh hưởng tới FI thay vì âm thầm xóa nó khỏi báo cáo.

### 6.2. SD: PGI, billing và doanh thu/công nợ

Trước khi FI đối chiếu **revenue, customer AR và COGS**, SD nên hoàn tất:

- Xem **deliveries đã PGI** nhưng chưa billing và invoices được tạo nhưng chưa chuyển sang accounting; xác định billing due list/blocked documents.
- Kiểm delivery/Pgi quantities, returns, cancellation, credit/debit memo; có **reference item** và không nhân đôi khi join chứng từ 1-n.
- Xác minh pricing/tax/currency, billing document status và accounting documents; **invoice tồn tại không đảm bảo FI-AR đã post**.
- Đối chiếu hàng giao tại thời điểm T với chính sách ghi nhận doanh thu; không tự ghi revenue chỉ vì PGI khi doanh nghiệp dùng điều kiện ghi nhận khác.
- Phân loại unbilled, goods-in-transit, down payments hoặc intercompany documents theo quy trình có liên quan.

Ví dụ **PGI thành phẩm** thường làm giảm tồn và ghi **COGS**, còn **billing** thường sinh **AR, revenue, output tax** khi được ghi nhận vào FI. **Cut-off SD** vì vậy có thể cần **hai báo cáo khác nhau**: (a) số đã PGI thuộc kỳ, (b) số đã billing/post FI thuộc kỳ. Việc chênh ngày giữa chúng có thể là nghiệp vụ hợp lệ nhưng cần được phê duyệt/chứng minh chính sách doanh thu hoặc accrual phù hợp.

**SD gate:** danh sách deliveries đã PGI chưa billed, billing lỗi chuyển FI, open credit memos và các trường hợp period crossing có lý do và owner. Nếu còn các khoản trọng yếu, FI chưa được coi là final về doanh thu/COGS.

### 6.3. PP: gián đoạn từ confirmations đến giá thành cuối kỳ

Production order có thể trải qua **release → goods issue linh kiện (261) → xác nhận activity/yield/scrap → GR thành phẩm (101) → WIP/variance → settlement**, tùy manufacturing scenario và cách quản lý actual cost.

Trước khi **WIP hoặc variance**:

1. Xác minh lệnh còn mở/đã hoàn tất kỹ thuật, trạng thái liên quan (ví dụ **REL, DLV, TECO** tùy quy trình), quantity completed và các lệnh đang dở dang.
2. Xử lý lỗi GI/GR/backflush, goods movements chưa post, missing confirmations, scrap và deviations theo source evidence.
3. Kiểm BOM, routing/recipe, actual material costs, activity confirmations, cost centers/activity types và dữ liệu giá thành.
4. Xác định cơ chế nhận diện **WIP vs variance** phù hợp với order status/costing settings; **không coi mọi residual cost đều là variance**.
5. Chuẩn bị order settlement rule, receiver và kỳ; chạy settlement/kiểm logs sau khi đủ actual cost.

Việc **CO actual activity price** hoặc allocation cập nhật giá thực tế có thể ảnh hưởng trực tiếp PP order costs. Vì vậy scheduling cần có predecessor cho **CO actual-cost inputs** trước bước calculation cuối cùng của **WIP/variance/settlement** khi triển khai dùng những giá đó.

**PP gate:** báo cáo các lệnh đang dở dang, lệnh đã DLV/TECO, lỗi confirmation/GI/GR, WIP/variance và un-settled order balances sau tính, kèm owner; nếu có production orders kéo qua kỳ, chúng không nhất thiết phải TECO chỉ để đóng kỳ.

### 6.4. CO: actual allocations, WIP/variance và settlement

**CO** không phải một bước tổng hợp thuần sau FI; CO sử dụng actual postings từ FI/MM/PP rồi có thể tạo **secondary costs và postings trở lại FI/CO** (đặc biệt trên S/4HANA Universal Journal). Cần tách:

- **Actual cost collection:** các chi phí primary từ supplier invoice, payroll/GL và material consumption đã post đủ.
- **Allocations/distribution/assessment/activity pricing:** các quy tắc phân bổ và giá activity giữa cost centers/orders; kiểm sender balance, receiver và logic phân bổ.
- **Order costing:** tính WIP/variance cho đối tượng sản xuất phù hợp dựa trên actual costs và order status.
- **Settlement:** xử lý WIP/variance/cost object theo rule; có thể sinh postings ảnh hưởng FI/CO và dữ liệu cần cho giá thành cuối kỳ.
- **CO reconciliation:** cost centers, internal orders, production orders/project objects và kết quả đối chiếu FI/CO có cùng kỳ/pháp nhân.

Một công việc **settlement đã chạy** chưa đồng nghĩa **tất cả objects đã settle**: phải đọc logs, objects bị error, những receiver bị khóa, currency differences và kết quả settlement thật. Nếu lệnh nhận thêm goods issue hoặc activity confirmation **sau settlement**, cần đánh giá chạy lại các phép tính liên quan trước khi ký chốt.

**Các giao dịch thường gặp** theo hệ thống/cấu hình: **KKAO** cho WIP, **KKS1/KKS2** cho variance và **CO88/KO88** cho settlement (chức năng cụ thể phụ thuộc loại order và release). Có thể dùng ứng dụng Fiori hoặc job framework thay thế; không coi những transaction codes là lịch trình bắt buộc.

### 6.5. Material Ledger actual costing là nhánh tùy điều kiện

Trong SAP S/4HANA, **Material Ledger** là thành phần quan trọng của quản lý định giá vật tư, nhưng **actual costing cuối kỳ** chỉ có ý nghĩa khi chức năng/quy trình này được kích hoạt và vận hành. Nếu triển khai actual costing:

- Xác nhận phạm vi valuation area, material, period và currencies cần tính; kiểm giá, price differences, GR/GI và dữ liệu settlement của production orders.
- Xác định predecessor từ MM và PP/CO settlement; nếu nguồn chưa đủ, chạy actual costing có thể phải chạy lại hoặc xử lý sai lệch.
- Kiểm các bước tính và post closing theo quy trình đã cấu hình; đối chiếu kết quả giá thành, inventory/consumption revaluation và accounting postings.
- Khi FI chốt tồn kho và giá vốn, phải biết **actual costing đã hoàn tất hay còn pending** và số nào đã được post.

Giao dịch **CKMLCP** là ví dụ thường gặp trong những hệ thống sử dụng actual costing; ứng dụng và trình tự cụ thể thay đổi theo release và kiến trúc. Không tự kích hoạt CKMLCP chỉ vì nhìn thấy dữ liệu Material Ledger.

### 6.6. FI: đầu vào song song và tổng đối chiếu sau kết chuyển

FI có **hai lớp việc** khác nhau:

**Lớp FI đầu vào (có thể bắt đầu sớm):** xử lý AP/AR invoice posting, bank/cash, tax, các accruals cần thiết, depreciation, foreign currency items và manual journals theo yêu cầu. Phải kiểm kỳ được phép post và những docs có nguồn từ MM/SD/CO.

**Lớp FI tổng kết (sau các predecessor liên quan):**

- Đối chiếu inventory balances với MM/Material Ledger theo valuation scope, plant/company code, ledger và currency.
- Đối chiếu **GR/IR, vendor/customer subledger → G/L**, invoice/billing statuses và open items/clearing.
- Đối chiếu **CO settlements, WIP, variances**, giá vốn, doanh thu và account assignments với G/L.
- Kiểm tax, provisions/accruals, FX valuation, depreciation và các bút toán điều chỉnh theo lịch; tùy bản chất, một số bước có thể chạy trước hoặc sau các job khác nhưng phải **reconcile delta**.
- Chuẩn bị trial balance, management/financial statements và review by company code, ledger, fiscal period; xử lý các posting errors, parked docs và reconciliation exceptions.
- Sau sign-off mới hạn chế quyền post vào kỳ cũ/khóa theo quy định tổ chức; không dùng khóa kỳ để che sai lệch chưa xử lý.

**Tcode tham khảo** tùy ECC/S/4HANA: **FBL1N/FBL5N** (vendor/customer line items), **FAGLL03** hoặc công cụ G/L tương ứng, **MB5S** (GR/IR analysis trong môi trường có hỗ trợ), **MB5L** hoặc stock/G/L reconciliation apps và các công cụ báo cáo S/4. Cần xác minh dữ liệu và phạm vi của transaction đang sử dụng, đặc biệt với Universal Journal và các lớp compatibility.

## 7. Cửa sổ posting period: FI, MM, CO không thay thế nhau

**Posting period** là một trong những điểm dễ làm lịch thất bại nếu các nhóm hiểu khác nhau. Quy tắc tổng quát:

- **MM:** các movement vật tư chịu kiểm soát kỳ vật tư; thay đổi sang kỳ mới có thể qua hoạt động period closing/period shifting được phân quyền (trong một số hệ thống giao dịch như **MMPV**, kiểm thông tin kỳ bằng công cụ tương ứng). Chính sách cho phép backposting sang kỳ trước có điều kiện và không giống mở FI.
- **FI:** mở/khóa kỳ ghi sổ dựa posting period variant, company code và account type/đối tượng theo thiết lập (ví dụ customizing qua **OB52** hoặc công cụ có chức năng tương đương). Không dùng OB52 như một bước “đóng toàn hệ thống”.
- **CO:** các phân bổ, kết chuyển và order settlements cần kỳ và quyền post phù hợp, có thể sinh bút toán trong FI. Một kỳ FI bị khóa trước khi CO settlement hoàn tất có thể làm job thất bại hoặc phải chờ quyền mở lại.
- **SD:** billing chuyển FI phải dùng posting dates/kỳ hợp lệ; delivery PGI còn chịu dữ liệu MM/IM. Khóa FI quá sớm không sửa được việc deliveries chưa billed.
- **PP:** order confirmations/GI/GR có thể làm biến động MM và costs; nếu production postings đến sau một lần tính WIP/variance, những phép tính đó có thể phải chạy lại.

**Phối hợp lịch mở kỳ** cần phân biệt “cho phép post kỳ P để xử lý ngoại lệ được duyệt” với “cho phép mọi người post tự do”. Một thiết kế thường dùng **grace window** và phân quyền hẹp cho late postings, ghi log người duyệt và danh sách chứng từ ảnh hưởng, sau đó rerun các job downstream và reconciliation.

Không đổi posting date chỉ để vượt lỗi period lock; ngày hạch toán phải tuân theo chính sách cut-off, chứng từ thực tế và quy định tài chính. Đầu vào tới muộn có thể cần **accrual hợp lệ**, chứng từ ở kỳ mới hoặc correction theo phê duyệt; đây là quyết định nghiệp vụ/kế toán, không phải mẹo thao tác.

## 8. Cách quản lý ngoại lệ làm thay đổi đường găng

### 8.1. Ma trận ngoại lệ và tác động phụ thuộc

| Ngoại lệ | Tác động tiềm tàng | Gate bị ảnh hưởng | Bước xác minh ưu tiên |
| --- | --- | --- | --- |
| **GR thuộc kỳ P chưa post** | Tồn kho, GR/IR, WIP/consumption nếu liên quan | MM → CO/ML → FI | Material document, PO history, posting date, stock |
| **Supplier invoice đến muộn** | AP, GR/IR, price difference/actual cost | FI-AP + MM → CO/ML/FI | PO/GR/IR, FI posting, invoice status |
| **Delivery PGI nhưng chưa billing** | COGS đã có nhưng revenue/AR cần phân tích | SD → FI | Delivery/PGI vs billing due, revenue policy |
| **Billing có nhưng chưa chuyển accounting** | Revenue, tax, AR ở FI có thể chưa post | SD → FI | Billing accounting status, lỗi transfer, FI doc |
| **PP backflush failed** | Thiếu goods issue, order cost và stock sai | PP/MM → CO → FI/ML | Error movement, order postings, materials |
| **CO allocation thiếu nguồn chi phí** | Cost center/order costs, WIP/variance và settlement | FI input → CO → FI final | FI actual postings, allocation run logs |
| **Settlement error do receiver hoặc status** | Object balances chưa khép, variance/WIP chưa post | CO/PP → ML/FI | Settlement rule, order status, period, error log |
| **EWM queue chưa xử lý** | Warehouse stock và IM lệch, có thể GI/GR chưa về ERP | Warehouse/MM → FI | Queue reference, ERP material document |
| **FX valuation/accrual chưa post** | FI reporting sai giá trị/kỳ | FI final | Posting run log, docs, adjustment policy |
| **Sửa chứng từ kỳ P sau snapshot** | Delta làm vô hiệu reconciliations đã ký | Tất cả downstream liên quan | Changed doc, reversal/repost, recompute scope |

### 8.2. Quy trình điều hành ngoại lệ

1. **Ghi ngoại lệ bằng khóa gốc:** system/client, company code, period, material/plant, source doc/item, target accounting doc nếu có, amount/quantity và currency.
2. **Phân loại mức độ:** chặn hard gate hay chỉ ảnh hưởng nhỏ được phê duyệt; xác định chủ trách nhiệm xử lý và người chấp thuận.
3. **Phân tích nguyên nhân tại nguồn:** posting sai, integration queue, dữ liệu master, valuation, tax, document status, period hoặc tham chiếu.
4. **Quyết định cách xử lý:** post/đảo/correct theo quy trình được ủy quyền; không ghi chứng từ ảo, không tự khóa/mở kỳ trái quy định.
5. **Đánh dấu downstream invalidation:** nếu một invoice hoặc GI làm thay đổi actual costs, xem liệu phải chạy lại allocation, WIP/variance, settlement, ML actual costing hoặc G/L reconciliation.
6. **Chạy lại có bằng chứng:** logs, số chứng từ, before/after amount, new snapshot, reviewer sign-off.
7. **Chốt rủi ro tồn đọng:** mọi exception chưa xử lý phải có ước lượng ảnh hưởng (nếu định lượng được), kỳ dự kiến giải quyết và approver.

**Không được dùng “số cuối kỳ trông cân” làm tiêu chí đóng ngoại lệ** nếu có thể tồn tại lỗi bù trừ. Đối chiếu cả cấp tổng và cấp chứng từ/item.

## 9. Ví dụ đối chiếu định lượng trước khi ký khóa sổ

### 9.1. Dữ kiện ba luồng độc lập

Một công ty chốt kỳ **P**, đơn vị tiền **VND**, không xét chênh lệch tỷ giá và không gộp các tình huống sau thành cùng một giao dịch:

**Luồng A – mua hàng (MM/FI-AP):**

- PO nguyên liệu **50 kg**, giá trước VAT **200.000 VND/kg**.
- Đã **GR và hạch toán đủ 50 kg**, tổng giá trị GR có định giá giả định **10.000.000 VND**.
- Supplier invoice mới được post cho **40 kg** đúng giá, giá trị trước VAT **8.000.000 VND**.
- Giả định không có chênh lệch giá, GR-based IV, không có reversal; thuế được theo dõi riêng và **không đưa vào phép đối chiếu GR/IR dưới đây**.

**Luồng B – giao bán (SD/FI-AR):**

- Đã **PGI 80 sản phẩm** của một delivery, giá vốn giả định **300.000 VND/sản phẩm**.
- Chỉ **billing và FI-post 70 sản phẩm** theo delivery, giá bán chưa VAT **500.000 VND/sản phẩm**; phần 10 còn lại đến cut-off chưa có billing.
- Quy trình giả định là **delivery-related billing** và không có advance/milestone billing; VAT không đưa vào phép đối chiếu doanh thu.

**Luồng C – production order (PP/CO):**

- Một order có **giá trị material GI hợp lệ 8.000.000 VND** và **activity costs 2.000.000 VND**, tổng actual debit minh họa **10.000.000 VND**.
- Đã có **GR thành phẩm ghi credit/order value 9.000.000 VND** trong dữ liệu đơn giản; không có posting khác.
- Chưa xác nhận status của order và quy tắc tính WIP/variance/settlement.

### 9.2. Phép tính và điểm dừng hợp lý

| Luồng | Phép tính | Kết luận kiểm soát |
| --- | --- | --- |
| **A – GR/IR** | GR **10.000.000** − IR trước thuế **8.000.000** = **2.000.000 VND** | GR/IR open amount giả định còn **2.000.000** theo chiều GR chưa invoice; kiểm PO/item và aging trước FI sign-off |
| **B – PGI/COGS** | 80 × 300.000 = **24.000.000 VND** | COGS theo PGI giả định; kiểm FI posting giá vốn và kỳ |
| **B – doanh thu đã billed** | 70 × 500.000 = **35.000.000 VND** | Doanh thu net theo invoice đã post; AR còn phụ thuộc VAT/payment/clearing |
| **B – giao chưa billing** | (80 − 70) × 500.000 = **5.000.000 VND** | Unbilled delivery net value giả định; **chưa mặc định là revenue accrual**, phải xem chính sách kế toán |
| **C – PP/CO** | Actual debit 10.000.000 − credit GR 9.000.000 = **1.000.000 VND** | Residual order balance theo số minh họa; **chưa được gắn nhãn WIP hay variance** nếu chưa kiểm status và costing rule |

**Luồng A:** số GR/IR không khớp zero là sự kiện có thể được giải thích hợp lệ (invoice của 10 kg còn thiếu). Gate không nhất thiết yêu cầu tất cả GR/IR bằng zero; cần **giải thích theo PO/item, aging và chính sách chấp nhận**. Đừng tạo invoice ảo 10 kg.

**Luồng B:** revenue/AR và COGS nằm ở **hai thời điểm hạch toán khác nhau**. Gate SD phải nhận diện 10 sản phẩm chưa billing, kiểm nguyên nhân và chính sách doanh thu kỳ P. Không tạo billing trùng hoặc PGI khống để làm số “khớp”; không tự lấy 5.000.000 VND làm bút toán accrual khi chưa có điều kiện ghi nhận phù hợp.

**Luồng C:** chênh lệch số học 1.000.000 VND có thể thể hiện order balance trước period-end processing, nhưng nếu order đang dở dang, xử lý WIP có thể khác khi order đã hoàn tất giao hàng/TECO và tính variance. Kiểm costs, status, settlement rule và logs trước khi chạy downstream actual costing hay FI final reconciliation.

### 9.3. Bài học về thứ tự công việc

Trong lịch mẫu, **MM gate** có thể PASS_WITH_APPROVED_EXCEPTIONS với GR/IR 2.000.000 VND nếu có giải trình và người phê duyệt; **SD gate** cần giải thích unbilled value 5.000.000 VND; **PP/CO gate** không được tự sign-off variance 1.000.000 VND nếu thiếu dữ liệu status.

Nếu **luồng C** có thêm 1.000.000 VND chi phí activity được ghi sau khi settlement đã chạy, công ty phải xem có cần chạy lại **CO allocations/WIP/variance/settlement** và **ML actual costing** nếu dùng hay không, sau đó đối chiếu lại FI. Đây là ví dụ một **đầu vào muộn làm vô hiệu đầu ra downstream** dù các job trước đã chạy “thành công”.

## 10. Thiết kế bảng điều hành close: từ lịch tĩnh đến kiểm soát thực tế

### 10.1. Mẫu dữ liệu cho một task

Để đưa vào tracker, mỗi task cần những trường tối thiểu:

| Trường | Mục đích | Ví dụ |
| --- | --- | --- |
| **Task ID và tên** | Nhận dạng duy nhất | P08 – Production settlement |
| **Pháp nhân/kỳ/plant/ledger** | Định danh phạm vi chính xác | C100, P, plant 1100, leading ledger |
| **Owner / reviewer / backup** | Trách nhiệm thực hiện và phê duyệt | PP-CO / FI controller / deputy |
| **Predecessor và dependency type** | Xác định đường găng và có thể chạy song song hay không | P05 + P07 (hard) |
| **Planned start/end; actual start/end** | Đo trễ và lập lịch lại | T+3 09:00–15:00 local |
| **SAP job/report/transaction** | Dấu vết thao tác thực tế | Settlement job, document/report IDs |
| **Input gate và acceptance rule** | Điều kiện được phép chạy và pass | Actual costs stable, no blocking errors |
| **Output artifacts** | Tài liệu kiểm chứng | Run log, posting docs, order balance |
| **Exception count/amount + severity** | Trọng yếu, tiến độ xử lý | 3 open; 1 blocking |
| **Sign-off/time và rerun marker** | Kiểm toán và delta control | Reviewed at T+3; rerun if late postings |

Một **job kết thúc kỹ thuật** chưa đủ chuyển task sang DONE nếu số items lỗi chưa được xử lý, bút toán không xuất hiện ở kỳ đích hoặc điều kiện đối chiếu không đạt.

### 10.2. Quy tắc trạng thái task

Đề xuất nhất quán các trạng thái: **NOT_STARTED → RUNNING → AWAITING_EVIDENCE → PASS / PASS_WITH_APPROVED_EXCEPTIONS / BLOCKED → SIGNED_OFF**. Một task đã SIGNED_OFF có thể quay về trạng thái **REVALIDATION_REQUIRED** khi xuất hiện late posting tác động tới kết quả; không xóa lịch sử sign-off trước.

**Cảnh báo đường găng** cần tính từ predecessor và thời gian còn lại của bước kế tiếp; nếu P08 chưa PASS thì task ML actual costing P09 (nếu cần PP settlement) không được tự đóng green. Mốc P11 sign-off chỉ nên giữ khi task bắt buộc hoàn tất hoặc có phê duyệt ngoại lệ rõ, chứ không dựa vào màu trên dashboard.

### 10.3. Vai trò RACI ở các điểm giao

| Điểm giao | Responsible (thực hiện) | Accountable (chịu trách nhiệm cuối) | Consulted / Informed |
| --- | --- | --- | --- |
| MM stock/GR-IR → FI | MM inventory và AP analyst | MM lead + FI close owner theo phân công | Purchasing, warehouse, controller |
| SD delivery/billing → FI | SD billing + AR analyst | SD lead và FI-AR controller | Sales operations, tax |
| PP order costs → CO | PP execution + CO cost analyst | Plant controller/CO lead | MM, costing, manufacturing |
| CO settlement → ML/FI | CO costing team | Costing controller | MM valuation, FI lead |
| ERP/EWM queue → MM/FI | Warehouse integration support | Integration operations lead | MM, finance close manager |
| Final report/sign-off | FI closing team | Financial controller/CFO delegate | Audit, business owners |

Vai trò trong bảng là **ví dụ phân bổ trách nhiệm**; điều lệ công ty có thể khác. Trong vận hành thật, **mỗi task cần một accountable rõ ràng**, không gộp nhiều người thành tình trạng không ai có quyền chốt.

## 11. Bài tập lập lịch và xác định đường găng

### 11.1. Đề bài giả định

Công ty đang khóa kỳ P. Đơn vị thời gian là **ngày làm việc** và mọi công việc chỉ được coi hoàn tất nếu bằng chứng đã đạt yêu cầu. Bảng sau đưa ra **số ngày xử lý tối thiểu**, bắt đầu từ **T+1**; không có giới hạn tài nguyên, các việc độc lập có thể chạy đồng thời. Coi mỗi công việc bắt đầu ở ngày làm việc tiếp theo sau khi predecessor hoàn tất nếu chưa thể cùng ngày; trong bài này, để tính đơn giản, hãy sử dụng **độ dài đường đi bằng tổng durations**, không cần lịch giờ.

| Task | Công việc | Duration (ngày làm việc) | Hard predecessors |
| --- | --- | ---: | --- |
| **A** | MM validate GR/GI, GR/IR | 2 | Không |
| **B** | SD validate PGI, billing | 1 | Không |
| **C** | PP validate GI/GR/confirmation | 2 | Không |
| **D** | FI clean actual input postings | 2 | Không |
| **E** | CO allocation / activity costs | 1 | A, C, D |
| **F** | PP WIP/variance/settlement | 1 | C, E |
| **G** | ML actual costing (giả định **đang áp dụng**) | 2 | A, F |
| **H** | FI final reconciliation & review | 1 | B, D, G |

Yêu cầu:

1. Vẽ hoặc liệt kê các chuỗi phụ thuộc đi tới **H**.
2. Tính **thời gian ngắn nhất** để hoàn thành H kể từ lúc bắt đầu, giả định không có trễ, không có vòng lặp và các workstreams độc lập chạy song song.
3. Nếu B (SD) kéo dài từ **1 lên 4 ngày**, deadline H thay đổi không?
4. Nếu C (PP) kéo dài từ **2 lên 4 ngày** do missing confirmations, deadline H thay đổi bao nhiêu?
5. Nếu trong công ty khác không chạy ML actual costing, phải điều chỉnh **predecessor H** ra sao để vẫn giữ đúng kiểm soát chi phí và FI?

### 11.2. Đáp án tự đối chiếu

Tính thời điểm hoàn tất sớm nhất bằng **finish(task) = duration + max(finish(các predecessors))**; các tasks không có predecessor bắt đầu tại thời điểm 0:

| Task | Earliest finish (ngày làm việc tính từ 0) | Giải thích |
| --- | ---: | --- |
| A | 2 | Bắt đầu ngay |
| B | 1 | Bắt đầu ngay |
| C | 2 | Bắt đầu ngay |
| D | 2 | Bắt đầu ngay |
| E | 3 | max(A2, C2, D2) + 1 |
| F | 4 | max(C2, E3) + 1 |
| G | 6 | max(A2, F4) + 2 |
| H | **7** | max(B1, D2, G6) + 1 |

1. Có nhiều đường vào E và F, nhưng các **đường găng đồng độ dài** gồm **A→E→F→G→H**, **C→E→F→G→H** và **D→E→F→G→H**, mỗi đường **7 ngày** (2+1+1+2+1). H còn nhận trực tiếp B và D; chúng không chi phối thời điểm hoàn tất ban đầu.
2. Tổng thời gian sớm nhất đến H là **7 ngày làm việc** theo mô hình và durations của đề.
3. Nếu B = 4 ngày, H vẫn đợi G hoàn tất ngày 6 nên **không đổi**, vẫn **7 ngày**.
4. Nếu C = 4 ngày, E kết thúc tại max(A2, C4, D2)+1 = **5**, F = **6**, G = **8**, H = **9**. Deadline tăng **2 ngày**.
5. Nếu không có G, thay điều kiện cuối để **H phụ thuộc tối thiểu B, D, F** và các gate MM/định giá liên quan (có thể thêm A trực tiếp nếu cần báo cáo riêng); không được bỏ PP/CO settlement khỏi quy trình chỉ vì không chạy ML. Với bảng durations giữ nguyên, H có thể kết thúc ở **ngày 5** sau F ngày 4, nếu không còn predecessor khác.

**Điểm luyện tư duy:** dự báo trễ theo **dependency path**, không cộng thời lượng mọi nhóm lại với nhau. Một bước nhanh nhưng là predecessor của nhiều việc vẫn có thể làm lệch ngày hoàn tất; ngược lại tăng thời lượng một task còn slack chưa chắc dời close date.

## 12. Checklist trước khi phê duyệt lịch khóa sổ

- **Phạm vi:** đã xác nhận company code, plant, controlling area, fiscal year/period, ledger, currencies, special periods và timezone chưa?
- **Cut-off:** đã công bố mốc GR/GI, PGI/billing, FI invoices, production confirmations, late postings và grace window có phê duyệt chưa?
- **Predecessors:** công việc nào phụ thuộc MM stock/GR-IR, SD revenue/AR, PP actual costs, CO allocation/settlement và ML actual costing nếu dùng?
- **Song song và đường găng:** đã cho phép các bước độc lập chạy đồng thời, tính slack/critical path và có backup owner chưa?
- **Bằng chứng:** mỗi task có report/job log, document references, trial balance/reconciliation delta, PASS/FAIL và reviewer sign-off?
- **Posting periods:** quy tắc FI/MM/CO có cho phép hoàn thành đúng thứ tự không; quyền late posting có kiểm soát chứ không mở rộng vô hạn?
- **Ngoại lệ:** các open GR/IR, unbilled deliveries, PP un-settled orders, failed interface jobs có lượng/giá trị, owner, severity, deadline và cách xử lý?
- **Tái chạy:** nếu nguồn thay đổi sau gate, có đánh dấu các job/đối chiếu downstream cần chạy lại và lưu evidence mới?
- **Phê duyệt:** đã xác định người được ký báo cáo, thời điểm khóa kỹ thuật, quy trình mở lại và lưu trữ audit trail chưa?

**Tiêu chí đạt bài học:** người học phải lập được một **lịch close với predecessor rõ ràng**, diễn giải vì sao từng gate **FI, CO, MM, SD và PP** cần chờ hay có thể song song, tìm ra đường găng, và chứng minh bằng **chứng từ nguồn, bút toán, báo cáo đối chiếu và dấu vết phê duyệt** rằng việc khóa sổ không bỏ sót sai lệch trọng yếu.

