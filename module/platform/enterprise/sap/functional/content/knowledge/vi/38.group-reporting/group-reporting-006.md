# Đối chiếu bảng cân đối của từng đơn vị trước khi chuyển đổi tiền tệ

## 1. Mục tiêu và bối cảnh Group Reporting

Khi tập đoàn có các đơn vị lập sổ bằng **VND, USD, EUR** hoặc các đồng tiền khác, việc hợp nhất không bắt đầu bằng thao tác đổi toàn bộ số dư sang đồng tiền tập đoàn. Trước hết phải chứng minh rằng **số liệu của từng đơn vị hợp nhất đã đầy đủ, đúng kỳ, đúng tài khoản báo cáo, đúng chiều Nợ/Có và cân đối trong đồng tiền địa phương**. Nếu một tài khoản chi phí bị bỏ khi chuyển từ FI sang Group Reporting, việc chạy currency translation không khôi phục được chứng từ đã thiếu; nó chỉ tạo ra một tập số liệu sai bằng đồng tiền mới.

Bài thuộc chương **Báo cáo tập đoàn**, module **SAP_FUNCTIONAL**. Phạm vi của module là cấu hình và kiểm chứng quy trình SAP về tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics, đồng thời đối chiếu dữ liệu chủ, chứng từ và bút toán giữa các phân hệ nhằm xác định sai lệch. Trong bài này, trọng tâm là **cổng kiểm soát giữa bảng cân đối/thử cân đối FI của từng đơn vị và bước currency translation trong SAP S/4HANA Group Reporting**.

Sau khi học, người học cần có khả năng:

1. Phân biệt **trial balance FI**, **bảng cân đối kế toán của đơn vị**, **số liệu hợp nhất ở cấp consolidation unit** và **báo cáo tập đoàn sau chuyển đổi tiền tệ**.
2. Xác định các chiều dữ liệu phải thống nhất: **consolidation version, fiscal year/period, consolidation unit, company code/ledger, local currency, FS item, subitem/flow, partner unit và posting level**.
3. Kiểm tra dữ liệu FI trước khi release/import vào Group Reporting; đối chiếu dữ liệu đã nạp vào **ACDOCU** và các dòng Financial Statement (FS) item trước khi chạy chuyển đổi tiền tệ.
4. Chứng minh **Nợ = Có**, đồng thời kiểm phương trình **Tài sản = Nợ phải trả + Vốn chủ sở hữu** có xét **kết quả kinh doanh trong kỳ** đúng theo cách trình bày và quy tắc cuối năm của đơn vị.
5. Phân loại nguyên nhân chênh lệch: chứng từ FI đến muộn, mất tài khoản khi mapping, sai dấu/sai currency, sai kỳ, sai subitem, thiếu dữ liệu đầu kỳ, sai đối tượng hợp nhất hoặc báo cáo bỏ một nhóm FS item.
6. Thiết kế **validation gate** và bằng chứng phê duyệt trước currency translation, tránh sử dụng chênh lệch tỷ giá hoặc bút toán hợp nhất để che lỗi dữ liệu nguồn.

> **Nguyên tắc quan trọng:** cân đối số học là **điều kiện cần, chưa đủ**. Một bảng cân đối có thể vẫn cân tổng Nợ/Có dù tài sản và công nợ bị ghi cùng sai một lượng, hoặc các khoản bị phân loại nhầm giữa các FS item.

## 2. Phân biệt đối tượng FI với đối tượng Group Reporting

### 2.1. Hệ thống và cấp báo cáo

| Đối tượng | Ý nghĩa thực hành | Điều cần xác minh |
| --- | --- | --- |
| **Company code** | Đơn vị kế toán nguồn của SAP FI | Công ty, fiscal year variant, ledger, đồng tiền và phạm vi giao dịch |
| **Consolidation unit** | Đơn vị được đưa vào phạm vi hợp nhất và thu thập dữ liệu báo cáo | Mã unit, hiệu lực, đồng tiền địa phương của unit, company assignment và ownership scope |
| **Consolidation group** | Phạm vi nhóm đơn vị để lập báo cáo tập đoàn | Đơn vị thuộc nhóm nào và trong kỳ nào; không lấy group làm khóa thay thế unit |
| **Consolidation version** | Bộ quy tắc/phiên bản xử lý dữ liệu hợp nhất, tùy giải pháp | Version, period, tasks, quy tắc currency translation và consolidation |
| **G/L account (FI)** | Tài khoản ghi sổ nguồn | Số dư và biến động trong ledger, company code, fiscal period, currency type |
| **FS item (Group Reporting)** | Chỉ tiêu báo cáo tập đoàn dùng để chuẩn hóa G/L của nhiều đơn vị | Mapping G/L → FS item, account type, cách tính dấu và rollup |
| **Subitem / movement type** | Chi tiết biến động theo một FS item, chẳng hạn số đầu kỳ, tăng, giảm, tái phân loại | Subitem category, breakdown category và consistency rule |
| **Partner consolidation unit** | Đối tác nội bộ tập đoàn phục vụ đối chiếu và loại trừ giao dịch liên công ty | Mapping BP/trading partner ↔ partner unit, dữ liệu số phát sinh |
| **Posting level** | Phân lớp dữ liệu theo nguồn và loại bút toán hợp nhất | Không nhập lẫn dữ liệu đơn vị với điều chỉnh hợp nhất hoặc loại trừ |
| **ACDOCU** | Nguồn dữ liệu journal/reporting của SAP Group Reporting trong các triển khai S/4HANA phù hợp | Unit, version, year/period, FS item, posting level, local/group currency và dimension liên quan |

**Không mặc định mọi consolidation unit luôn tương ứng chính xác một company code.** Trường hợp trực tiếp một-một thường thuận tiện, nhưng tổ chức có thể dùng cách thu thập khác, dữ liệu flexible upload hoặc nhiều đơn vị nguồn. Mọi phép đối chiếu phải dựa trên **mapping đã được phê duyệt** giữa nguồn và unit, có hiệu lực cho kỳ đang kiểm.

**Không đồng nhất “đồng tiền của company code” với mọi currency field trong Group Reporting.** FI có thể lưu nhiều currency types; Group Reporting có khái niệm **local currency của consolidation unit** và **group currency**. Khi hai mã tiền trùng nhau thì việc so sánh thuận lợi, nhưng vẫn phải chọn đúng **currency amount field và phạm vi** trước khi kết luận số dư khớp.

### 2.2. Các lớp dữ liệu khác nhau

- **Sổ FI nguồn:** bút toán đã post theo company code, ledger, fiscal year/period và currency. Trong S/4HANA, **ACDOCA** là thành phần quan trọng của Universal Journal; các báo cáo FI/G/L sử dụng dữ liệu và lớp nghiệp vụ được hệ thống hỗ trợ.
- **Dữ liệu chuyển sang Group Reporting:** dữ liệu unit được **release từ Universal Journal** hoặc **thu thập bằng các phương án nhập dữ liệu khác** như flexible upload, theo phạm vi triển khai. Các bước validation/standardization có thể được thực hiện trong **Data Monitor**.
- **Dữ liệu Group Reporting:** các FS items, breakdowns, partner units và posting levels phục vụ bảng báo cáo và bước currency translation, trước khi chạy những bước loại trừ/hợp nhất tiếp theo.
- **Số liệu sau translation:** số đã quy đổi sang group currency theo quy tắc của tập đoàn, có thể kèm các khoản chênh lệch chuyển đổi được xử lý đúng thiết kế. Đây **không phải nguồn để sửa các lỗi cân đối của local currency**.

Một số đơn vị ngoài hệ thống SAP ERP có thể nhập dữ liệu vào Group Reporting mà không có ACDOCA của chính đơn vị đó trong hệ thống hợp nhất; khi ấy **file nguồn được phê duyệt và báo cáo trial balance đã ký** là cơ sở đối chiếu, không yêu cầu tìm một G/L document SAP không tồn tại.

## 3. Những phép cân đối phải được hiểu đúng

### 3.1. Trial balance: tổng Nợ bằng tổng Có

Ở cùng **company code/ledger/kỳ/currency**, bảng thử cân đối được kiểm theo:

**Tổng số dư Nợ − Tổng số dư Có = 0.**

Hoặc khi lưu theo số có dấu quy ước **Nợ dương, Có âm**:

```text
Σ(số dư G/L có dấu, cùng ledger / kỳ / currency type) = 0
```

Không trộn **transaction currency** của nhiều chứng từ vào một phép SUM duy nhất; cần dùng **đồng tiền nguồn nhất quán** và báo cáo được thiết kế để thể hiện dữ liệu đó. Cũng không cộng cả **periodic movements** và **year-to-date balances** như thể là các dòng độc lập.

Khi có bút toán cuối kỳ chưa post, parked hoặc interface pending, một bảng FI đang cân về mặt kỹ thuật vẫn có thể **chưa hoàn chỉnh về kinh tế**. Vì vậy còn cần kiểm cutoff, chứng từ chưa hạch toán và các bút toán kết kỳ.

### 3.2. Balance sheet: phải xét đúng kết quả kinh doanh

Với một báo cáo tại thời điểm cuối kỳ, nguyên tắc kế toán:

**Tài sản = Nợ phải trả + Vốn chủ sở hữu**.

Trong ví dụ khi **lợi nhuận của năm hiện tại còn nằm trên tài khoản doanh thu/chi phí**, phép kiểm trình bày bảng cân đối là:

**Tài sản − Nợ phải trả − Vốn đã ghi nhận trên các chỉ tiêu vốn − Lợi nhuận hiện tại chưa kết chuyển = 0.**

Tại hệ thống có **bút toán kết chuyển P&L sang vốn/retained earnings** hoặc có cơ chế tính chỉ tiêu *current-year net income* tự động, phải xem lợi nhuận được **trình bày ở đâu**. **Không cộng lợi nhuận hai lần** nếu số đó đã nằm trong vốn chủ sở hữu; cũng **không bỏ lợi nhuận** rồi báo lệch bằng đúng phần chênh giữa doanh thu và chi phí.

Trong SAP Group Reporting, cách xác định và trình bày chỉ tiêu kết quả năm phụ thuộc thiết kế FS item/financial statement hierarchy, quy tắc carryforward và cấu hình xử lý net income. Không được tự áp một FS item kết quả kinh doanh cố định cho mọi hệ thống.

### 3.3. Đối chiếu hai hệ thống: nguồn FI với dữ liệu Group Reporting

Sau khi số liệu FI đã hoàn tất và thu thập lên Group Reporting, đối với **từng đơn vị/cùng local currency** phải so:

**Chênh lệch FS item = Số từ G/L nguồn đã chuẩn hóa theo mapping − Số Group Reporting đã release/import tương ứng.**

Ví dụ tài khoản tiền mặt 2.000 triệu VND có thể được ánh xạ vào **FS item tiền và tương đương tiền**; nếu report Group Reporting hiển thị 1.950 triệu thì chênh 50 triệu cần truy đến **G/L source, mapping, scope, missing journal hoặc filter/posting level**. Có thể vẫn cân đối hai phía do một bút toán khác bị thiếu/nhân trùng; do đó phải so **từng FS item** và các khoản trọng yếu, không chỉ kiểm tổng.

### 3.4. Những điều phép cân đối không chứng minh

| Kiểm tra | Có thể kết luận | Không thể tự kết luận |
| --- | --- | --- |
| FI tổng Nợ = Có | Bút toán trong phạm vi trích xuất cân về mặt số học | Không thiếu chứng từ, không sai phân loại |
| Group Reporting tổng Nợ = Có | Tập dữ liệu được chọn cân theo quy ước dấu | Đã map đúng từng tài khoản và partner |
| Tài sản = Nợ + Vốn + lãi hiện tại | Bảng được trình bày cân khi tính đúng lãi/lỗ | Giá trị từng khoản phản ánh đúng thực tế |
| FI = Group Reporting theo FS item | Dữ liệu thu thập, trong phạm vi so sánh, khớp nguồn | Đã đối chiếu đủ intercompany và policy adjustments |
| Group currency balance bằng 0 sau dịch | Quy tắc translation/CTA có thể làm báo cáo tập đoàn cân | Local TB vốn đã đúng trước khi dịch |

## 4. Chuỗi xử lý có kiểm soát trước currency translation

```mermaid
flowchart TD
    A["FI trial balance theo company code,<br/>ledger, kỳ, local currency"] --> B{"FI nguồn đầy đủ<br/>và Nợ = Có?"}
    B -->|Không| X["Xử lý chứng từ/cutoff nguồn<br/>và chạy lại báo cáo FI"]
    X --> A
    B -->|Có| C["Release FI data hoặc import<br/>nguồn ngoài theo quy trình"]
    C --> D["Group Reporting unit data<br/>FS items, subitems, partner, posting level"]
    D --> E{"Đối chiếu FI → Group Reporting<br/>theo unit và FS item"}
    E -->|Sai| Y["Kiểm mapping, nguồn, task,<br/>các dòng bị thiếu/trùng"]
    Y --> C
    E -->|Đúng| F{"Local balance sheet<br/>kèm current-year result có cân?"}
    F -->|Không| Z["Kiểm net income/carryforward,<br/>FS hierarchy, dấu, breakdowns"]
    Z --> D
    F -->|Có| G["Validation gate<br/>exception được duyệt + evidence"]
    G --> H["Currency translation<br/>theo version và rules"]
    H --> I["Đối chiếu group currency,<br/>translation differences / CTA"]
```

Đây là **mô hình học tập cho luồng Group Reporting** chứ không phải tên các nút chạy giống hệt trong mọi bản S/4HANA. **Data Monitor** thường tổ chức các bước như dữ liệu đầu vào, release, kiểm tra, reclassification và currency translation tùy cấu hình; tên task, thứ tự cho phép chạy và phạm vi validation phải xác nhận ở phiên bản sử dụng.

**Chốt ranh giới:** trước bước translation phải có **bằng chứng local currency cân và khớp nguồn**, không lấy kết quả ở group currency làm bằng chứng thay thế. Sau translation còn phải kiểm tra chênh lệch tỷ giá và các bước hợp nhất/loại trừ sau đó; chúng là các kiểm soát khác.

## 5. Thiết kế phạm vi kiểm và bộ khóa dữ liệu

### 5.1. Bộ khóa cần chốt

Một phiếu đối chiếu đơn vị phải ghi rõ:

```text
Source system / client / ledger / company code
+ consolidation version / consolidation unit
+ fiscal year / period / reporting date
+ consolidation unit local currency / currency amount field
+ FS item (từ G/L mapping)
+ subitem / movement (nếu có)
+ partner consolidation unit (nếu có)
+ posting level / data source
+ document reference / source record key
```

**Tối thiểu mỗi báo cáo phải phân biệt unit, version, period và local currency.** Những chiều khác được đưa vào ở mức granular cần thiết để điều tra. Ví dụ một khoản IC receivable không được tự cộng gộp với số của khách ngoài tập đoàn chỉ vì cùng FS item phải thu.

Cần xác định **số đầu kỳ, biến động trong kỳ và số lũy kế** đã được chuẩn hóa như thế nào. Không so số dư cuối kỳ ở FI với movement đơn kỳ ở Group Reporting hoặc cộng cả carryforward và YTD nếu hai đại lượng đã bao hàm nhau.

### 5.2. Ma trận các chiều quan trọng

| Chiều | Tình huống gây lệch | Cách kiểm |
| --- | --- | --- |
| **Consolidation unit** | Company code A bị release vào unit B | Assignment/selection của unit và company code, hiệu lực dữ liệu |
| **Ledger / accounting principle** | FI TB lấy ledger 0L, dữ liệu group lấy nguồn ledger khác | Ledger source và adjustments tương ứng |
| **Fiscal year/period** | FI snapshot đã có bút toán cuối kỳ, Group Reporting dùng bản trước | Posting date, closing timestamp, re-release |
| **Local currency** | Trích FI theo transaction currency, Group theo unit currency | Currency type, exchange handling, amount field |
| **FS item mapping** | Một G/L không map, hoặc map nhầm từ liability sang asset | Bảng G/L → FS item; G/L balances chưa gán |
| **Sign / debit-credit** | Dùng ngược dấu ở report tùy hệ thống | Kiểm quy tắc dấu và tổng cân theo cùng convention |
| **Subitem / flow** | Opening balance và movement gộp/trình bày sai | Subitem assignments, roll-forward, opening/closing totals |
| **Partner unit** | Intercompany receivable thiếu partner | Partner determination và logic báo cáo IC |
| **Posting level** | Đối chiếu local unit data nhưng đã cộng adjustment/elimination | Chỉ chọn các posting levels thuộc nguồn yêu cầu |
| **Document status** | FI parked/pending hoặc Group load chưa hoàn tất | Accounting document, task log, error records |
| **Data package/correction** | Tải file bổ sung và release nguồn tạo duplicate | Batch ID, idempotency và lịch sử xóa/đảo có kiểm soát |

### 5.3. Định nghĩa số dư dùng để đối chiếu

Với một FS item đã quy đổi từ G/L, phép so sánh phải cùng:

- **đồng tiền và đơn vị tiền**: VND khác triệu VND; kiểm scale, số lẻ và rounding;
- **nguyên tắc dấu**: debit/credit hoặc positive liabilities tùy trình bày;
- **phạm vi thời gian**: opening, movement, closing balance, YTD hoặc period delta;
- **phân đoạn dữ liệu**: unit + partner + subitem + posting level phù hợp;
- **nguồn dữ liệu**: release từ FI hay data upload bên ngoài, tránh chồng hai nguồn.

Nếu số báo cáo không khớp, **đừng sửa currency translation method trước**. Translation chỉ vận dụng lên số liệu đã thu thập; lỗi G/L–FS item hoặc kỳ phải được xử lý ở lớp tương ứng.

## 6. Quy trình đối chiếu từng đơn vị: 8 bước có bằng chứng

### Bước 1 — Chốt unit, kỳ, phương án thu thập và đồng tiền

Xác nhận **consolidation version, consolidation unit, fiscal year/period**, local/group currency, company code/ledger nguồn hoặc file external, các posting levels dự định kiểm. Lưu bảng mapping và snapshot timestamp. Xác nhận đơn vị **đã thuộc consolidation scope** và dữ liệu đúng kỳ, không suy từ đơn vị có cùng tên pháp lý ở năm trước.

**Bằng chứng:** master unit/assignment có hiệu lực, close calendar, thông tin dữ liệu nguồn và đồng tiền.

### Bước 2 — Khóa phạm vi FI đã hoàn tất

Đối với nguồn SAP FI, kiểm TB theo company code/ledger/currency, **posting period**, bút toán cuối kỳ, kỳ đặc biệt, parked entries, reversals và các sự kiện từ MM/SD/PP chưa chuyển hạch toán. Không chốt trial balance trước khi các đầu vào trọng yếu của kỳ được đối chiếu hoặc có ngoại lệ chấp thuận.

**Bằng chứng:** trial balance G/L, snapshot G/L line items và danh sách pending/late FI postings. Có thể sử dụng các ứng dụng Fiori báo cáo số dư G/L hoặc các giao dịch tương ứng được cấp quyền; tên app phụ thuộc release.

### Bước 3 — Xác minh Nợ/Có và cân đối nguồn

Cộng Nợ/Có trên **cùng đồng tiền ledger**; kiểm tổng delta = 0. Đọc bảng cân đối FI theo **Tài sản = Nợ + Vốn**, xét net income và quy tắc chuyển lợi nhuận. Kiểm thêm các tài khoản clearing và suspense có số dư không bình thường, G/L không được phân nhóm, các balance không hợp lệ.

**Bằng chứng:** hai kết quả (trial balance zero; balance sheet zero) với cùng kỳ/đơn vị cùng định nghĩa current-year result. Nếu FI không cân hoặc dữ liệu thiếu, dừng ở nguồn thay vì release một bảng đang sai.

### Bước 4 — Release/import dữ liệu vào Group Reporting

Thực hiện **Data Monitor** theo quy trình đã duyệt: release tài chính hoặc nạp/thu thập dữ liệu unit, xem số thành công/thất bại, các mục chưa map, warning và trạng thái task. Trường hợp báo cáo SAP liên kết FI trực tiếp, kiểm kết quả source-to-target; trường hợp nhập ngoài, đối chiếu file template và tổng đã ký.

**Bằng chứng:** số lượng source records, batch/task run, log, group reporting data ở local currency; nguồn đối ứng đủ để drill down. Không kết luận “load complete” chỉ từ dòng trạng thái kỹ thuật xanh.

### Bước 5 — Đối chiếu theo G/L → FS item

Dùng mapping đã phê duyệt để tổng hợp TB nguồn vào các FS items. Phân tích chênh lệch theo **FS item, unit, period, currency, posting level**, rồi đào xuống **G/L, source document, subitem và partner** khi cần. Kiểm không có tài khoản unmapped, ánh xạ sai dấu hoặc dữ liệu duplicate do release nhiều lần.

**Bằng chứng:** bảng mapping và reconciled FS item list có hai cột FI normalized, Group Reporting actual, cột difference và chú giải.

### Bước 6 — Kiểm bảng cân đối Group Reporting tại local currency

Xem **asset/liability/equity FS items**, P&L year-to-date, **current-year net result**, opening/closing balances và carryforward. Xác nhận khi nhóm báo cáo dùng current-year net income để cân BS thì không bỏ phần này; khi đã kết chuyển vào equity thì không cộng lại.

Kiểm thêm phân nhóm liabilities/current vs non-current, tình trạng equity âm hoặc khoản treo không có nguyên nhân, và **breakdown category** của các FS items cần có partner/subitem.

**Bằng chứng:** report cân đối ở local currency theo unit; chênh lệch bằng 0 theo chính sách hoặc có danh sách ngoại lệ được phê duyệt. Một tài sản được map sai sang tài sản khác có thể không phá cân đối, nên **đối chiếu FI→FS item vẫn bắt buộc**.

### Bước 7 — Rà soát intercompany và biến động đầu kỳ

Với các FS items intercompany, kiểm đối tác, đơn vị giao dịch, loại khoản mục, kỳ và tiền tệ; xác định chứng từ unmatched hoặc partner missing. Đối chiếu opening balances và carryforward của BS items, kể cả các FS item net income/retained earnings khi applicable; đối chiếu định nghĩa subitem/flow nếu báo cáo yêu cầu roll-forward.

**Không đòi hỏi hai công ty khác đồng tiền phải có cùng số lượng số học bằng đồng tiền địa phương.** IC reconciliation cần điều kiện so sánh đúng **transaction currency hoặc currency conversion, cut-off, và tập chứng từ**, ngoài việc xác nhận partner mapping. Việc **loại trừ IC** là giai đoạn hợp nhất riêng, không phải sửa FI bằng cách hạch toán đối ứng khống.

### Bước 8 — Validation gate và cho phép currency translation

Sau khi các kiểm tra PASS hoặc được phê duyệt ngoại lệ theo policy, người phụ trách unit ký **tập bằng chứng đã đóng băng**, ghi local currency, kỳ, version, status, thời điểm và hash/snapshot hoặc report run reference. Khi đó mới cho task **Currency Translation** chạy theo phương pháp/rate đúng config. Nếu FI hoặc release có dữ liệu mới sau sign-off, đánh dấu **REVALIDATION_REQUIRED**, chạy lại đối chiếu và các task phụ thuộc.

**Bằng chứng:** workflow sign-off, validation log, FX translation task log riêng và audit trail cho những lần rerun.

## 7. Ví dụ số học: trial balance nguồn đã cân nhưng Group Reporting thiếu chi phí

### 7.1. Dữ kiện giả định độc lập

Consolidation unit **VN01**, nguồn company code **V100**, đồng tiền local **VND** và tập đoàn báo cáo bằng **USD**. Kỳ **P12**, tất cả giá trị dưới đây tính bằng **triệu VND**; bỏ qua thuế, bút toán chưa post và chênh lệch tỷ giá. Trong ví dụ FI đã phản ánh đầy đủ bút toán kỳ P12; lợi nhuận hiện tại **chưa được chuyển vào retained earnings** ở tầng trình bày dùng để so sánh.

Trial balance nguồn FI:

| Tài khoản / nhóm chỉ tiêu | Dư Nợ (triệu VND) | Dư Có (triệu VND) | FS item dự định |
| --- | ---: | ---: | --- |
| Tiền mặt và tiền gửi | 2.000 | 0 | Cash |
| Phải thu thương mại | 3.000 | 0 | Trade receivables |
| Hàng tồn kho | 5.000 | 0 | Inventory |
| Chi phí trong kỳ | 900 | 0 | P&L expenses |
| Phải trả nhà cung cấp | 0 | 3.000 | Trade payables |
| Vay và nợ thuê tài chính (giả định gộp) | 0 | 3.500 | Borrowings |
| Vốn góp | 0 | 2.500 | Share capital |
| Lợi nhuận giữ lại đầu kỳ | 0 | 700 | Retained earnings |
| Doanh thu trong kỳ | 0 | 1.200 | P&L revenue |
| **Tổng** | **10.900** | **10.900** | |

**Nguồn FI cân: 10.900 − 10.900 = 0 triệu VND.**

Kết quả kinh doanh hiện tại **1.200 − 900 = 300 triệu VND**. Phương trình trình bày bảng cân đối trong ví dụ:

```text
Tài sản                              2.000 + 3.000 + 5.000 = 10.000
Nợ phải trả                          3.000 + 3.500         =  6.500
Vốn đã có trên FS items vốn          2.500 + 700           =  3.200
Lợi nhuận kỳ hiện tại               1.200 - 900           =    300
Chênh lệch BS local                 10.000 - 6.500 - 3.200 - 300 = 0
```

**Đây là dữ liệu trước chuyển đổi tỷ giá**. Không dùng USD hoặc tỷ giá đóng kỳ để tính các phương trình này.

### 7.2. Sai lệch khi release/import: thiếu FS item chi phí

Giả sử một bản release vào Group Reporting ghi nhận đầy đủ các dòng **trừ G/L chi phí 900 triệu VND** do quy tắc mapping chưa đầy đủ. Số trong Group Reporting, theo nguồn tương ứng và local currency:

| Đầu ra kiểm | Nguồn FI đúng | Group Reporting hiện có | Chênh cần điều tra |
| --- | ---: | ---: | ---: |
| Assets | 10.000 | 10.000 | 0 |
| Liabilities | 6.500 | 6.500 | 0 |
| Share capital + retained earnings trước lợi nhuận hiện tại | 3.200 | 3.200 | 0 |
| P&L revenue | 1.200 | 1.200 | 0 |
| **P&L expenses** | **900** | **0** | **900 thiếu** |
| **Current-year profit** | **300** | **1.200** | **900 ghi tăng giả** |

Vì phần chi phí không được thu thập, **Group Reporting theo quy ước Nợ dương/Có âm** có tổng Nợ còn **10.000** nhưng Có vẫn **10.900**, chênh **−900 triệu VND**.

Bảng cân đối trình bày bằng kết quả kinh doanh sai sẽ báo:

**10.000 − 6.500 − 3.200 − 1.200 = −900 triệu VND.**

Đây là **lỗi dữ liệu trước translation**, không phải foreign currency translation difference. Hướng điều tra là **G/L source 900 → mapping FS item chi phí → release/import job/log → dữ liệu ACDOCU**. Sau khi sửa mapping và **reprocess/release đúng quy trình**, báo cáo local phải trở lại P&L expense **900**, net profit **300**, BS difference **0**. Không điều chỉnh giá trị tỷ giá hoặc ghi bút toán vốn 900 chỉ để làm hết chênh.

### 7.3. Sai lệch trình bày: có P&L nhưng báo cáo bỏ current-year result

Một trường hợp **khác**: tất cả dữ liệu Group Reporting đã khớp FI, tổng Nợ/Có và net income đều đúng, nhưng báo cáo chỉ cộng **capital 2.500 + retained earnings 700** vào equity mà **không bao gồm current-year result 300**, trong khi lợi nhuận này chưa được đưa vào equity theo quy tắc ví dụ.

Báo cáo sai hiển thị: **Assets 10.000 − Liabilities 6.500 − Equity 3.200 = 300 triệu VND**. Chênh **300** không chứng minh rằng một journal 300 bị thiếu ở FI. Cần kiểm **FS hierarchy, net income item, cấu hình tính/chuyển lợi nhuận và carryforward**, rồi so lại cách trình bày, tránh tạo thêm một journal 300 khi P&L vốn đã có.

**Bài học:** một báo cáo BS lệch có thể đến từ **dữ liệu chưa được thu thập** hoặc **logic tổng hợp/chỉ tiêu kết quả kinh doanh**. Phải kiểm hai phương trình **trial balance** và **balance sheet including current-year result**, kèm đối chiếu FI→FS item, trước khi sửa.

## 8. Dữ liệu đầu kỳ, biến động và quan hệ giữa các kỳ

Một đơn vị có thể cân Trial Balance kỳ hiện tại nhưng bị lỗi ở **carryforward** hoặc **roll-forward balance sheet**, khiến dữ liệu Group Reporting không nhất quán giữa đầu và cuối năm.

### 8.1. Phép kiểm roll-forward

Với một FS item theo số dư được quản lý theo subitem/flow:

**Số cuối kỳ = Số đầu kỳ + các biến động tăng/giảm hợp lệ + các reclassification/adjustments liên quan**, sau khi thống nhất quy ước dấu.

Ví dụ **inventory** đầu kỳ **500 triệu VND**, phát sinh tăng thuần **120 triệu**, giảm xuất bán **80 triệu**, và điều chỉnh giảm đã duyệt **10 triệu** ⇒ cuối kỳ **530 triệu VND**. Nếu Group Reporting hiển thị **540**, phải kiểm thiếu adjustment **10**, sai posting period hoặc mapping subitem; không suy ngay rằng tổng FI cũng lệch.

Trong Group Reporting có thể có nhiều **subitem categories** để thu thập opening balance, movements, acquisitions, disposals hoặc changes khác tùy FS item. Không tự thiết lập mã subitem mặc định từ ví dụ; lấy cấu hình thực tế.

### 8.2. Những trường hợp đặc biệt cuối năm

- **Retained earnings / net income carryforward:** trước và sau năm tài chính có thể phát sinh kết chuyển thu nhập sang vốn theo cơ chế hệ thống; tránh nhân đôi current-year result ở đầu năm tiếp theo.
- **Opening balance adjustments:** thay đổi opening theo điều chỉnh đã duyệt hoặc thay đổi scope có thể phải được trình bày riêng; không sửa âm thầm opening của đơn vị.
- **Acquisition/disposal hoặc thay đổi phạm vi hợp nhất:** dữ liệu unit có thể đúng nhưng cần xác định effective dates/đơn vị nào được đưa vào consolidated scope.
- **Chuyển năm và posting lại:** bút toán điều chỉnh kỳ P hoặc special periods sau lần release trước yêu cầu re-release/revalidation, không giữ snapshot cũ.
- **Historical adjustments:** một số equity items có cách chuyển đổi tiền tệ lịch sử khác kỳ hiện tại; không trộn vấn đề translation vào kiểm cân đối local trước khi dữ liệu đầy đủ.

## 9. Intercompany và partner data: kiểm sớm nhưng không loại trừ vội

Khi từng unit đã cân local, tập đoàn vẫn có thể gặp IC mismatch. Nên kiểm **partner consolidation unit**, intercompany receivables/payables, loan balances, revenue/cost nội bộ và các khoản có liên quan trước khi chuyển đổi/tập hợp, nhưng phải phân biệt ba mục tiêu:

1. **Kiểm một đơn vị có dữ liệu nội bộ hợp lệ:** số FI đã vào FS item đúng? Có partner key và IC designation? Không thiếu line do mapping?
2. **Đối chiếu hai đơn vị:** A ghi receivable với B, B ghi payable với A; sự chênh lệch có thể do timing, tỷ giá, thuế, hàng đang đi đường hoặc chứng từ chưa nhận.
3. **Loại trừ khi hợp nhất:** bút toán elimination thuộc bước/group task được cấu hình; không được tự post bút toán FI để ép hai đơn vị cân nếu chưa có nghiệp vụ thực tế.

Ví dụ unit VN01 ghi **phải thu nội bộ 120 triệu VND** với đối tác SG01, còn SG01 ghi phải trả theo **SGD**. Không thể lấy **120 − số SGD** để ra mismatch. Phải xác minh **transaction currency, số chứng từ, ngày ghi nhận, exchange rate hợp lệ, partner unit** rồi mới đưa hai bên về thước đo có thể so sánh. Trước currency translation, việc **thiếu partner assignment** là một vấn đề dữ liệu rõ ràng dù từng unit vẫn có bảng cân đối số học bằng 0.

Ngoài ra, số dư IC có thể bù chéo giữa nhiều đối tác khi chỉ xem tổng FS item. Báo cáo đối chiếu cần giữ chiều **partner unit** và, khi có thể, số chứng từ/giao dịch gốc. Các sai lệch IC phải có chủ sở hữu và kế hoạch xử lý trước bước elimination; việc có thể tiến hành currency translation trong tình huống ngoại lệ phụ thuộc chính sách close, không suy tự động rằng mọi IC mismatch đều phải chặn translation.

## 10. Phân loại ngoại lệ và cách điều tra

| Dấu hiệu | Tầng rủi ro | Kiểm trước | Cách xử lý nguyên tắc |
| --- | --- | --- | --- |
| FI TB không cân Nợ/Có theo báo cáo nguồn | FI extraction/report scope hoặc dữ liệu nguồn | Ledger, currency type, period, dòng bị loại, report definition | Xác minh báo cáo và nguồn FI; không release dữ liệu sai |
| FI cân nhưng Group Reporting thiếu một FS item | Mapping/thu thập | G/L–FS mapping, error logs, release batch | Sửa mapping và nạp/release lại có kiểm soát |
| FI và Group Reporting đều cân tổng nhưng FS item AR lệch | Phân loại/missing offset | Mapping từng G/L, partner, subitem, reclass | Sửa nguồn hoặc mapping; không chỉ cộng tổng |
| Bảng cân đối local lệch đúng net income | Cách trình bày P&L vào equity | FS hierarchy, current-year result, carryforward | Chỉnh/report đúng cấu hình, tránh ghi lợi nhuận lần hai |
| Chênh bằng số journal post sau Data Monitor | Snapshot/cut-off | FI doc timestamp, task run ID, posting period | Re-release và rerun validations liên quan |
| Chênh do số liệu local và group currency bị trộn | Currency dimension | Currency key, amount field, unit currency | Chuẩn hóa về cùng local currency trước khi so |
| Chênh toàn bộ dấu của một nhóm | Sign convention | Debit/credit signs, account type, report calculation | Chuẩn hóa dấu đúng, không đảo journal thực tế tùy tiện |
| Dữ liệu xuất hiện 2 lần | Duplicate release/import/merge | Run IDs, source doc key, posting level | Xử lý duplicate theo cơ chế kỹ thuật được phê duyệt |
| Chỉ số đầu kỳ hoặc equity roll-forward sai | Opening/carryforward/subitem | Beginning balance, ending balance, movement & net income treatment | Sửa carryforward/movement theo quy trình, revalidate |
| Partner unit trống hoặc sai | IC master/mapping | Business partner, trading partner, unit assignment | Sửa mapping và dữ liệu có dấu vết |
| Chênh chỉ xuất hiện sau translation | FX method/rate/CTA | Source local pass status, rate type, historical/closing rules | Điều tra lớp translation; không làm thay đổi FI local để triệt FX |
| Chênh sau scope change | Consolidation master/version/group | Unit scope, ownership effective date, source mapping | Cập nhật phạm vi được duyệt và chạy lại tasks liên quan |

**Không sửa số dư ở ACDOCU hoặc post manual adjustment để che một FS item thiếu** khi nguyên nhân là mapping hoặc release. Nếu cần **adjustment hợp lệ ở tầng Group Reporting**, phải xác định đúng loại điều chỉnh, posting level, chứng từ gốc, người duyệt, giải trình và ảnh hưởng đến báo cáo; sự điều chỉnh đó không được thay thế việc sửa lỗi data collection.

### 10.1. Quy trình xử lý sai lệch theo bằng chứng

1. **Cố định phạm vi** version–unit–fiscal period–local currency và tập posting levels; lưu snapshot hai phía trước khi sửa.
2. **Tìm chênh tại FS item** và xác định có xuất hiện tại tài khoản G/L nguồn không; kiểm signed amount.
3. **Truy chiều dữ liệu**: G/L → mapping FS item → release/import job → group journal/report line; ghi document reference và lỗi.
4. **Kiểm sự kiện đến muộn**: FI posting sau snapshot, closing adjustment, reversal, correction và rerun task; phân biệt lỗi timing với lỗi mapping.
5. **Sửa đúng tầng**: FI business journal nếu giao dịch thật sai; mapping nếu FS item sai; report/hierarchy nếu trình bày sai; task/reprocess nếu dữ liệu chưa thu thập.
6. **Đối chiếu lại cả phương trình và chi tiết**; kiểm chẳng hạn Asset, Liability, Equity, P&L result, từng FS item chênh và IC key.
7. **Lưu bằng chứng trước/sau** cùng người duyệt, kỳ, amount, reference và yêu cầu rerun downstream currency translation nếu đã chạy trên dữ liệu cũ.

## 11. Gate phê duyệt trước Currency Translation

### 11.1. Mẫu bảng kiểm soát một consolidation unit

| Control ID | Điều kiện pass | Nguồn bằng chứng | Owner |
| --- | --- | --- | --- |
| U01 – Scope | Version/unit/period/ledger/company source khớp assignment hợp lệ | Unit master, mapping và scope report | Group Reporting master-data owner |
| U02 – Currency | Cùng local currency và amount field, scale, sign convention | FI TB header và Group Reporting report | FI + consolidation specialist |
| U03 – FI completeness | FI TB cân; late postings/parked/errors được phân loại | FI trial balance, close checklist | Local FI controller |
| U04 – Data collection | Release/import thành công, không unmapped hoặc duplicate trọng yếu | Data Monitor task logs, load/release reconciliation | Group Reporting operator |
| U05 – FS mapping | Source normalized vs Group Reporting cùng FS item/partner/subitem khớp | Mapping matrix và variance report | Group Reporting functional + FI |
| U06 – Local balance sheet | Assets = Liabilities + Equity; current-year net result xử lý đúng, không đếm đôi | BS và P&L local-currency report | Local/group financial controller |
| U07 – Opening/movements | Opening + flows + adjustments = closing; không thiếu carryforward trọng yếu | Movement/subitem report | Group consolidation analyst |
| U08 – IC data quality | Partner assignment đầy đủ; mismatch IC đã ghi ngoại lệ đúng quy trình | IC reconciliation/exception list | Intercompany team |
| U09 – Sign-off | Các blocking issues được đóng, exception hợp lệ có approved owner | Validation log và close sign-off | Group reporting close owner |

Một đơn vị chỉ được **PASS** khi đạt các điều kiện bắt buộc; nếu có exception được phê duyệt thì đánh dấu **PASS_WITH_APPROVED_EXCEPTIONS** với số tiền, tác động và người duyệt. **Không** ghi “cân đối đã xong” chỉ vì task currency translation có thể được chạy về mặt kỹ thuật.

### 11.2. Thứ tự thực hành trong SAP

Theo hệ thống và phiên bản, người dùng có thể làm việc với **Data Monitor**, các ứng dụng **Group Data Analysis / hiển thị dữ liệu Group Reporting**, **validation tasks**, app cấu hình FS items và **Consolidation Monitor**. Cách dùng tên app cụ thể, quyền và task dependencies có thể khác nhau; vì vậy cần lưu **tên task, version, unit, period, log/result ID** thực tế.

Lịch tối thiểu nên phân biệt:

- **T+0**: Local FI close/cut-off; xuất TB và đối chiếu sơ bộ nguồn.
- **T+1**: Release/import group data, FS item mapping reconciliation.
- **T+2**: Local BS/P&L validation, opening/flow và IC partner checks; xử lý ngoại lệ.
- **T+3**: Reviewer sign-off, currency translation và kiểm soát FX/CTA tiếp theo.

Đây chỉ là **lịch minh họa theo ngày làm việc**, không phải số ngày SAP quy định. Các đơn vị có thể hoàn thành song song; nhóm Group Reporting chỉ chạy translation cho các units đáp ứng gate. Nếu bất kỳ unit nào có posting nguồn sau thời điểm ký, thực hiện **delta check/re-release**, đồng thời xác định translation và các task hợp nhất nào cần rerun.

## 12. Bài tập tự đối chiếu

### 12.1. Đề bài

Một đơn vị **VN02**, local currency **VND**, đang chốt kỳ P. Tất cả số dưới đây dùng đơn vị **triệu VND**. Báo cáo FI nguồn, với cách trình bày current-year result tách khỏi equity trước kết chuyển, có số dư:

| Nhóm G/L | Debit | Credit |
| --- | ---: | ---: |
| Cash | 1.200 | 0 |
| Trade receivables | 1.800 | 0 |
| Inventory | 3.000 | 0 |
| Current-year expenses | 700 | 0 |
| Trade payables | 0 | 2.000 |
| Loans | 0 | 1.500 |
| Share capital | 0 | 2.000 |
| Prior retained earnings | 0 | 300 |
| Current-year revenue | 0 | 900 |

Tập dữ liệu Group Reporting được release sang **cùng local currency, đúng unit/version/kỳ** nhưng **bỏ mất 700 triệu chi phí** do FS item mapping. Không có giao dịch khác. Đơn vị sẽ chuyển đổi sang USD sau khi pass validations.

Câu hỏi:

1. Tổng Nợ và Có của FI bằng bao nhiêu? Nguồn FI có cân không?
2. Tính Assets, Liabilities, equity trước net income, current-year net income và chênh lệch BS của FI.
3. Tính tổng Nợ/Có có dấu và chênh lệch BS khi dữ liệu Group Reporting **thiếu 700 chi phí**.
4. Cần kiểm **ba tầng dữ liệu/chứng cứ** nào để xác định lỗi trước khi chuyển đổi tiền tệ?
5. Nếu ai đó yêu cầu “hạch toán một khoản CTA 700 triệu VND để cân trước khi dịch USD”, có phù hợp không? Vì sao?
6. Khi mapping đã sửa và group local BS cân, cần xác nhận thêm điều gì trước khi quyết định chạy currency translation?

### 12.2. Đáp án tự đối chiếu

1. FI Debit = **1.200 + 1.800 + 3.000 + 700 = 6.700**. FI Credit = **2.000 + 1.500 + 2.000 + 300 + 900 = 6.700** triệu VND. **FI cân**.
2. Assets **6.000**; Liabilities **3.500**; vốn trước kết quả năm **2.300**; net income **900 − 700 = 200**. Chênh BS = **6.000 − 3.500 − 2.300 − 200 = 0**.
3. Group Reporting thiếu expenses nên tổng debit còn **6.000**, credit vẫn **6.700**, chênh Nợ − Có = **−700**. Lợi nhuận sai là **900**; chênh BS = **6.000 − 3.500 − 2.300 − 900 = −700** triệu VND.
4. Kiểm **(a) trial balance và G/L chi phí nguồn 700**, **(b) G/L→FS item mapping cùng sign/period**, **(c) Data Monitor release/import log, ACDOCU/FS item lines của VN02**. Sửa theo nguồn sai và đối chiếu lại.
5. **Không.** CTA/translation differences thuộc xử lý chuyển đổi đồng tiền, không phải bút toán che mất 700 triệu VND ở local reporting. Tập dữ liệu chưa đủ điều kiện chuyển đổi.
6. Phải xác nhận **version/unit/period, local currency, nguồn hoàn tất, FS item reconciliation, current-year profit/roll-forward, partner IC nếu liên quan, validation log, ngoại lệ và reviewer sign-off**. Nếu dữ liệu thay đổi sau đó, cần revalidate.

## 13. Checklist tổng kết và tiêu chí nghiệm thu

Trước khi chấp thuận chuyển đổi số liệu **một đơn vị** sang đồng tiền tập đoàn, hãy trả lời:

- **Đúng đơn vị:** consolidation unit, company code/nguồn ngoài, version, year/period, group scope có hiệu lực chưa?
- **Đúng tiền:** local currency của unit, amount field, currency scale/decimal, sign convention và transaction/local/group currency đã được phân biệt chưa?
- **Đúng FI:** trial balance nguồn cân, mọi closing entries và reversals hợp lệ được cập nhật; không còn chứng từ/queue nguồn quan trọng bị bỏ?
- **Đúng mapping:** mọi G/L liên quan có FS item thích hợp, không unmapped/duplicate; breakdown subitem, partner và posting level được định nghĩa?
- **Đúng cân đối:** assets/liabilities/equity/current-year result được tính thống nhất, không bỏ lãi/lỗ hay cộng đôi; FI normalized khớp dữ liệu Group Reporting theo FS item?
- **Đúng giữa các kỳ:** opening balances, flows và carryforward đã đối chiếu; không tự nhân đôi retained earnings/net income?
- **Đúng IC:** intercompany partner được ghi nhận, ngoại lệ được phân loại; không nhầm so sánh các số local currency khác nhau?
- **Đúng cổng nghiệm thu:** Data Monitor/validation logs, số dư chênh, owner, mức độ trọng yếu, quyết định và bằng chứng sign-off đã lưu?
- **Đúng bước sau:** chỉ sau local-currency gate mới chạy currency translation, rồi kiểm group-currency amounts và chênh lệch chuyển đổi/CTA theo cấu hình, không coi CTA là cách sửa local FI.

**Tiêu chí đạt bài học:** người học có thể lấy một **trial balance của từng consolidation unit**, đối chiếu đầy đủ tới **FS items và Group Reporting local-currency data**, lý giải mọi khác biệt Nợ/Có hoặc bảng cân đối có xét kết quả năm, và **chứng minh bằng evidence** rằng số liệu đủ điều kiện cho bước currency translation.

