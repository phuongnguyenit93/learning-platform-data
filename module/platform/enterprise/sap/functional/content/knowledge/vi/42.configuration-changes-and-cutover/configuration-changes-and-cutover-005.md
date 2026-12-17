# Đối chiếu dữ liệu chuyển đổi giữa nguồn, tệp trung gian và SAP

## 1. Mục tiêu và bối cảnh chuyển đổi dữ liệu

Trong chương **Thay đổi và chuyển đổi**, bài toán cutover không dừng ở việc công cụ nạp dữ liệu báo **Success**. Một bản ghi từ hệ thống cũ có thể được đọc đúng, nhưng chuyển đổi sai đơn vị, gán nhầm mã vật tư, bỏ sót credit memo hoặc đưa tồn **blocked** thành **unrestricted**. Khi đó số dòng được nạp và thậm chí tổng giá trị vẫn có thể khớp, trong khi nghiệp vụ trên SAP sai.

Đối với **SAP_FUNCTIONAL**, mục tiêu là kiểm chứng dữ liệu chủ và dữ liệu giao dịch, đồng thời đối chiếu chứng từ, số lượng, giá trị và bút toán giữa tài chính, mua hàng, bán hàng, sản xuất và logistics. Bài này tập trung vào **phương pháp đối chiếu ba lớp**:

1. **Nguồn (source):** dữ liệu được phê duyệt trích từ hệ thống cũ hoặc hệ thống đang hoạt động.
2. **Tệp trung gian (staging / transformation):** bản dữ liệu đã chuẩn hóa, làm sạch, ánh xạ mã và chuẩn bị theo cấu trúc nạp.
3. **SAP đích (target):** đối tượng thực sự được tạo hoặc ghi sổ trong SAP, có mã nội bộ, trạng thái nghiệp vụ và chứng từ kế toán đi kèm.

Người học cần làm được các việc sau:

- Chốt **phạm vi, cut-off, khóa nghiệp vụ và phiên bản mapping** của một lần chuyển đổi.
- Chứng minh dữ liệu được **trích đủ, loại trừ có lý do, biến đổi có thể truy vết và nạp không trùng**.
- Đối chiếu **record count, distinct key, quantity, amount, currency, stock type, company code, posting period** theo từng đối tượng.
- Phân biệt lỗi **từ nguồn, từ mapping/staging, từ load interface và từ dữ liệu SAP đã post**.
- Xác nhận quan hệ giữa **master data, chứng từ gốc, chứng từ SAP và FI/CO** thay vì chỉ so số lượng dòng của tệp.
- Quyết định **PASS, FAIL, exception được chấp thuận hoặc stop/go cutover** bằng bằng chứng có thể kiểm toán.

**Phạm vi phiên bản:** SAP S/4HANA Migration Cockpit, API/BAPI/IDoc, công cụ ETL và một số phương pháp legacy có cơ chế khác nhau theo release, đối tượng migration, cloud/on-premise và quyền được cấp. Các tên công cụ trong bài là gợi ý kiểm chứng, không khẳng định mọi hệ thống đều có hoặc hỗ trợ cùng phương pháp. Mọi mã, giá và ví dụ bên dưới là **dữ liệu đào tạo giả lập**, không phải số liệu của doanh nghiệp cụ thể.

## 2. Mô hình ba lớp: dữ liệu đi đâu và thay đổi điều gì?

### 2.1. Sơ đồ luồng và điểm kiểm soát

~~~mermaid
flowchart TD
    A[Source system: approved snapshot] --> B[Extract manifest và raw file]
    B --> C[Staging: cleanse, map, convert, enrich]
    C --> D[Staging acceptance + reject log]
    D --> E[SAP migration interface / load execution]
    E --> F[Migration log và source-to-target crosswalk]
    F --> G[SAP business objects: master, items, stock]
    G --> H[Material / accounting documents khi có posting]
    B --> I[Reconcile source -> staging]
    D --> I
    D --> J[Reconcile staging -> SAP]
    G --> J
    H --> K[FI/MM/SD/PP/CO reconciliation]
    I --> L{Tất cả control gates đạt?}
    J --> L
    K --> L
    L -->|Có| M[Business sign-off và go-live]
    L -->|Không| N[Khoanh vùng, sửa đúng tầng, re-run có kiểm soát]
    N --> I
~~~

Trong luồng này, **load job thành công** mới chứng minh một thao tác giao diện đã kết thúc theo định nghĩa của công cụ. Nó **không tự chứng minh** rằng bản ghi SAP ở trạng thái *posted*, giá trị hạch toán đúng, khóa tham chiếu hợp lệ hay số dư khớp nguồn.

### 2.2. Phân biệt vai trò của ba lớp

| Lớp | Dữ liệu nên giữ | Điều được phép thay đổi | Điều cần chứng minh |
|---|---|---|---|
| **Nguồn** | Business key gốc, giá trị gốc, đơn vị/tiền tệ, timestamp, trạng thái, owner | Không chỉnh trực tiếp snapshot đã phê duyệt | Trích đúng tập dữ liệu theo chính sách cut-off và scope |
| **Raw extract** | Tệp bất biến kèm manifest, file hash/checksum, row count | Chỉ tạo phiên bản mới nếu cần trích lại | Có thể truy ngược chính xác tới source snapshot |
| **Staging** | Raw key, mapped SAP key, transformed value, row lineage, rule/mapping version, reject reason | Làm sạch/chuẩn hóa/ánh xạ theo quy tắc đã duyệt | Mọi thay đổi đều có logic và exception, không âm thầm mất bản ghi |
| **Load interface** | Batch ID, object type, execution, success/error/warning và correlation ID | Gửi dữ liệu vào SAP qua giao diện được hỗ trợ | Có đủ log để biết record nào đã tạo, bị từ chối hay cần xử lý |
| **SAP đích** | Master object, material/accounting document, posted/open/blocked state, target keys | Chỉ thay đổi qua nghiệp vụ được phép | Giá trị SAP đã ghi thực khớp canonical source/staging |

**Một nguồn có thể tạo nhiều dòng đích và ngược lại.** Ví dụ một hóa đơn cũ có header + nhiều item, hoặc một vật tư nguồn được tách thành các dòng theo batch/stock type. Vì vậy không đặt quy tắc *source rows = staging rows = SAP rows* cho mọi đối tượng; phải có **mapping cardinality** và phép đối chiếu tổng theo khóa nghiệp vụ sau chuẩn hóa.

## 3. Chốt phạm vi dữ liệu trước khi trích

### 3.1. Phân loại object chuyển đổi

| Nhóm | Ví dụ đối tượng | Khóa/phạm vi kiểm tra | Rủi ro chính |
|---|---|---|---|
| **Dữ liệu chủ** | Business partner/customer/vendor, material, G/L, cost center, asset master, BOM, routing | Legacy ID ↔ SAP ID, company code, plant, purchasing/sales organization, validity | Trùng mã, thiếu extension, sai thuộc tính hoặc sai quan hệ |
| **Tồn đầu kỳ** | Stock theo material/plant/sloc, batch, stock type, ownership, valuation type | Material + plant + sloc + batch + stock type + special stock + base UoM | Sai quantity, loại tồn, valuation và tài khoản |
| **Công nợ mở** | AP/AR invoices, credit memos, down payments, items chưa clearing | Company code + partner + legacy document/item + currency + due date + open status | Nạp thiếu credit memo, gộp sai open item, sai aging |
| **Số dư kế toán đầu kỳ** | G/L balances, open items và reconciliation/migration clearing | Company code + ledger + fiscal year/period + G/L + currency | Mất cân đối Nợ/Có, trùng subledger, sai opening trial balance |
| **Tài sản cố định** | Asset master, giá trị nguyên giá/khấu hao lũy kế và thông tin thời gian | Company code + asset/subnumber + depreciation area + key date | Lệch giá trị FI–AA, sai tuổi thọ hoặc depreciation area |
| **Nghiệp vụ mở** | Open PO/SO, deliveries, production orders, reservations, GR/IR | Document/item + organization + status + outstanding quantity | Nhập cả phần đã hoàn tất, tạo giao dịch lặp |
| **Dữ liệu phân tích/kế hoạch** | Budget, cost center planning, historical reference | Fiscal year/version + cost object + currency + period | Nhầm plan/actual, version, thời điểm cập nhật |

Chốt rõ object nào **không chuyển**, object nào **chỉ để tra cứu lịch sử**, object nào **phải mở để tiếp tục xử lý nghiệp vụ**. Chuyển đổi mọi chứng từ lịch sử sang trạng thái *open* là sai, cũng như nạp riêng open items rồi lại cộng số dư reconciliation account từ một nguồn khác mà không có quy tắc bù trừ.

### 3.2. Định nghĩa population và tiêu chí loại trừ

Trước khi tính control total, mỗi nhóm cần một **population contract**:

~~~text
Migration Wave: W-C100-OPENING
Source system + environment: LEGACY-ERP / approved snapshot
Target system + client: SAP-S4 / chosen client
Company code / controlling area / plant: C100 / K100 / P100
Business object: Owned opening stock, or AP open items, etc.
Source cut-off: T0 timestamp + timezone
Accounting cut-off: Last posting date / fiscal period
Currency / units: VND, EA or per-material base UoM
Inclusion: Active and in-scope records with documented business status
Exclusion: Closed, duplicate, archived, out-of-scope or separately migrated items
Mapping version: MAP-v03
Batch / attempt: BATCH-001 / ATT-01
Owners: Source, Mapping, SAP Functional, Finance/Warehouse
~~~

**Snapshot timestamp khác posting date.** Một FI document tạo sau giờ trích nhưng ghi lùi vào kỳ cũ có thể làm nguồn thay đổi theo lịch sử; vì thế phải thống nhất **business cut-off**, **technical extract timestamp**, cách lấy **delta** và xử lý **late postings**.

### 3.3. Quan hệ cấu hình với dữ liệu nạp

Data migration phải dựa trên cấu hình SAP đích đã sẵn sàng:

- Company code, plant, storage location, warehouse mapping, fiscal year variant.
- G/L, account determination, valuation class, price control, currencies và exchange-rate settings.
- Sales area, purchasing organization, payment terms, tax code, units of measure.
- Number ranges, partner roles, document types, posting periods và các quyền liên quan.

**Transport customizing không phải load business data.** Một transport thành công không chứng minh master data và opening balances đã có; ngược lại migration file đúng vẫn có thể không post được vì cấu hình hoặc kỳ tài chính ở hệ thống đích chưa chuẩn bị.

## 4. Thiết kế crosswalk và khóa đối chiếu

### 4.1. Vì sao cần giữ legacy key?

SAP có thể cấp mã mới cho business partner, vật tư, tài sản hoặc chứng từ. Nếu bỏ mã gốc trong staging và load log, người kiểm tra sẽ không biết dòng SAP nào tương ứng với chứng từ legacy nào.

Một bảng **crosswalk** tối thiểu:

| Source system | Legacy object | Legacy key | Target object | SAP key | Rule version | Status |
|---|---|---|---|---|---|---|
| LEGACY-ERP | Material | L-MAT-A | Material | RM-A | MAP-v03 | Verified |
| LEGACY-ERP | Material | L-MAT-B | Material | RM-B | MAP-v03 | Verified |
| LEGACY-ERP | Material | L-MAT-C | Material | RM-C | MAP-v03 | Verified |
| LEGACY-ERP | Vendor | L-V010 | Business Partner/Supplier | BP-0100 | MAP-v03 | Verified |

Mã trên chỉ là mã minh họa. Trong SAP S/4HANA, customer/vendor có quan hệ với **Business Partner/CVI** theo cấu hình; kiểm tra cả vai trò, company-code data, purchasing/sales extension khi cần, không cho rằng chỉ tồn tại BP general data là đủ để ghi AP/AR hay PO.

### 4.2. Khóa so sánh theo chiều nghiệp vụ

~~~text
Master:
  source_system + object_type + legacy_id
  -> target_business_key + organizational extension

Opening inventory:
  material + plant + sloc + batch (if relevant)
  + stock type + special stock / owner + valuation type (if relevant)
  + base UoM + cut-off

AP open item:
  company code + supplier + legacy invoice/credit memo reference
  + line/item + currency + due date + open-status

FI balances:
  company code + ledger + fiscal year/period + G/L account
  + profit center / segment when required + currency type
~~~

**Row number trong Excel không phải khóa nghiệp vụ.** Không dùng số dòng làm định danh duy nhất qua các lần sort, split hoặc append. Khi SAP tạo số chứng từ mới, lưu liên kết bằng **legacy reference + target document number + fiscal year + company code + batch ID**, và bảo đảm một key có thể được truy ra đúng target object hoặc một tập target object có cấu trúc.

### 4.3. Một–nhiều và nhiều–một

Ví dụ một dòng legacy ghi **10 BOX** nhưng SAP lưu **100 EA**: đây là **một dòng chuyển đổi đơn vị**, không phải mất 90 đơn vị. Một legacy customer có thể sinh BP general data và nhiều company code/sales area extensions; không kiểm tra bằng số dòng giữa hai bên.

Nếu một legacy supplier ID được map vào cùng một BP như supplier khác, yêu cầu **quy tắc merge đã duyệt**, kiểm tra tax ID/duplicate và các open items liên quan. Không tự hợp nhất chỉ vì tên trùng nhau.

## 5. Kiểm tra field mapping và quy tắc biến đổi

### 5.1. Mẫu bảng mapping bắt buộc

| Source field | Staging/target field | Quy tắc chuyển đổi | Kiểm chứng |
|---|---|---|---|
| LEGACY_MATERIAL | MATERIAL | Crosswalk L-MAT-A → RM-A | Mỗi source key có target key hợp lệ |
| LEGACY_SITE | PLANT/SLOC | Site mapping theo bảng phê duyệt | Không map cả P100 và P200 thành P100 nếu không có chủ đích |
| QTY, UOM | Quantity, base UoM | 5 BOX × 10 EA/BOX = 50 EA | UoM conversion theo material; không nhân sai factor |
| STOCK_STATUS | Stock type | AVAILABLE → unrestricted; HOLD → blocked theo policy | Giữ đúng trạng thái kinh doanh, không bỏ qua blocked |
| VALUE, CURRENCY | Stock or open-item value | Kiểm tra valuation/rate/date và decimals | Không cộng các currency khác nhau trước khi quy đổi |
| LEGACY_VENDOR | Business partner + supplier | Crosswalk và extension đúng company code | AP item trỏ đến supplier được phép |
| DOC_TYPE, SIGN | Invoice/credit memo, debit-credit | Credit memo giảm payable; sign phải theo quy tắc nguồn/đích | Không biến khoản giảm thành tăng |
| DUE_DATE | Baseline/due date | Calendar/format và payment terms đã duyệt | Đối chiếu aging bucket, không chỉ tổng công nợ |
| LEGACY_REF | Reference/trace key | Bảo toàn ID để truy xuôi/ngược | Phát hiện nạp trùng và hỗ trợ audit |

**Mapping version cần bất biến trong một batch được nghiệm thu.** Nếu thay rule từ MAP-v03 sang MAP-v04, bản staging phải có phiên bản mới, job và checksum mới. Không sửa file đã ký duyệt mà vẫn dùng cùng tên và batch ID cũ.

### 5.2. Rủi ro kiểu dữ liệu

1. **Số 0 đầu:** Material, BP hoặc legacy ID có thể chứa leading zeros. Nếu Excel tự chuyển thành số, ID **000123** có thể thành **123** và không khôi phục duy nhất.
2. **Decimal separator:** **1.234,56** và **1,234.56** biểu thị cùng số trong hai locale; parse sai có thể gấp nghìn lần.
3. **Negative sign / credit memo:** Có hệ thống nguồn biểu diễn credit bằng dấu âm, có nơi tách debit-credit indicator; cần định nghĩa chiều dấu bằng nghiệp vụ.
4. **Currency decimals:** Không mặc định tất cả currency có hai chữ số thập phân; dùng cấu hình SAP và convention file phù hợp.
5. **Date và timezone:** 01/02/2026 có thể là 1 tháng 2 hoặc 2 tháng 1; timestamp phải kèm timezone khi cần.
6. **UoM factor:** Một material 1 BOX = 10 EA, vật tư khác 1 BOX = 12 EA; không áp factor chung cho cả tệp.
7. **Text và encoding:** UTF-8, khoảng trắng, dấu tiếng Việt, ký tự đặc biệt và giới hạn độ dài SAP field cần được xác thực.
8. **Boolean/status:** Không biến HOLD, BLOCKED hoặc QUALITY thành AVAILABLE chỉ vì target dùng enum khác.
9. **Missing/null:** Giá trị rỗng có thể mang nghĩa không có, chưa xác định hoặc mặc định theo master; không tự thay bằng 0.
10. **Rounding và precision:** Giá trị nguồn đã làm tròn theo dòng có thể khác tổng nhân số lượng × giá; phải ghi quy tắc.

Một phép biến đổi hợp lệ phải có **dữ liệu trước, dữ liệu sau, quy tắc, người phê duyệt và kiểm thử**. Bất kỳ dữ liệu *discarded, defaulted, enriched, merged, split* nào đều cần dấu vết, không được “biến mất” im lặng.

## 6. Đối chiếu tầng nguồn → staging

### 6.1. Khóa snapshot và manifest

Với mỗi batch, lưu ít nhất:

~~~text
RUN_ID: C100-OPEN-202612-W1
SOURCE_SNAPSHOT_ID: SRC-T0-2026-12-31-23-59-UTC7
SOURCE_QUERY_VERSION: Q-V05
SOURCE_SCOPE: company code C100; included object groups
EXTRACT_FILE: opening-stock-v03.csv
FILE_HASH_ALGORITHM: SHA-256 (example)
FILE_HASH_VALUE: recorded securely in manifest
RAW_ROWS / DISTINCT_SOURCE_KEYS:
EXCLUDED_ROWS + exclusion reasons:
STAGING_FILE / TRANSFORM_VERSION:
STAGING_ACCEPTED_ROWS / REJECTED_ROWS:
LOAD_BATCH_ID / EXECUTION_ATTEMPT:
SAP_TARGET_ENV / CLIENT:
VALIDATOR / REVIEWER / APPROVAL_TIMESTAMP:
~~~

Hash của raw file giúp nhận biết **tệp có bị thay đổi byte** sau khi ký hay không. Hash giữa source raw và staging transformed **không cần giống nhau** vì nội dung đã biến đổi; ở đó phải đối chiếu bằng **business keys, quy tắc biến đổi, control totals và lineage**, không dùng phép so hash hai file khác định dạng như chứng cứ nghiệp vụ.

### 6.2. Công thức bao phủ population

Với đối tượng có quan hệ một–một:

~~~text
Source in-scope records
  = Staging accepted source keys
  + Staging rejected source keys
  + Approved excluded source keys
  - Duplicate key corrections if independently documented
~~~

Tốt hơn, kiểm theo **tập khóa** thay vì trừ cộng bằng số dòng:

~~~text
Eligible Source Keys
  = Keys represented by accepted staging records
  UNION Keys represented by rejected staging records

Missing Source Keys = Eligible Source Keys - Accounted-for Staging Keys
Unexpected Keys     = Accounted-for Staging Keys - Eligible Source Keys
~~~

Trong trường hợp split/merge, nhóm bằng **legacy business key/canonical entity**, lưu bảng phân rã và kiểm tổng amount/quantity tương ứng. Dùng số dòng thô làm kiểm tra hỗ trợ, **không dùng riêng nó làm tiêu chí nghiệm thu**.

### 6.3. Đối chiếu số lượng, giá trị và danh mục thuộc tính

| Phép so | Vì sao cần |
|---|---|
| **Row count và distinct source key** | Bắt bỏ sót, trùng extract, tách dòng ngoài dự kiến |
| **Sum amount theo currency/company code/object** | Bắt mất giá trị, chuyển sai tài khoản/tổ chức; không cộng USD với VND |
| **Quantity theo material + base UoM + stock type** | Bắt sai factor, trộn loại tồn, không cộng vô nghĩa các UoM khác |
| **Số lượng open invoices/credit memos** | Bảo toàn open-item identity, aging, reference và dấu |
| **Master validity/extension coverage** | Đảm bảo vật tư, BP, G/L, cost object tồn tại đúng tổ chức |
| **Null/default/reject counts** | Chứng minh trường bắt buộc không bị mất dữ liệu |
| **Record state/approval** | Không đưa closed/cancelled source document thành open target item |

### 6.4. Rejected records phải được xử lý như một loại dữ liệu

Ví dụ 1.000 keys nguồn, staging chấp nhận 980, loại trừ theo phạm vi đã duyệt 10 và từ chối 10 vì thiếu master mapping. **Không được tuyên bố đủ 1.000 bản ghi đã sẵn sàng nạp**. Phải phân biệt:

~~~text
Source keys inspected       = 1.000
Approved out-of-scope keys  =    10
In-scope eligible keys      =   990
Staging accepted keys       =   980
Staging rejected keys       =    10
Unexplained missing keys    =     0
Unresolved business rejects =    10
~~~

Số missing = 0 chứng minh **đã hạch toán trách nhiệm cho mọi key**, nhưng **chưa chứng minh migration đạt yêu cầu**: 10 keys bị reject vẫn là blocker nếu chúng bắt buộc phải được chuyển. Cần người sở hữu dữ liệu xác nhận sửa hoặc ngoại lệ, không đơn phương loại trừ.

## 7. Đối chiếu tầng staging → SAP

### 7.1. Phân biệt log công cụ và trạng thái nghiệp vụ

| Trạng thái | Có thể hiểu | Còn phải kiểm |
|---|---|---|
| Extracted | Đã lấy từ nguồn | Trong scope, unique keys, completeness |
| Staged/validated | Đã qua kiểm tra file/schema/mapping | Business constraints và phụ thuộc master |
| Submitted | Đã gửi vào API/loader | Response, correlation ID, commit/status |
| Technical success | Tool báo thao tác xử lý hoàn tất | SAP object có thật, đúng dữ liệu/trạng thái |
| Created/parked | Object được tạo nhưng chưa chắc đã post | Tình trạng phê duyệt, số dư/bút toán chưa chắc phát sinh |
| Posted | Chứng từ có hiệu lực hạch toán theo cơ chế nghiệp vụ | Material/accounting docs, kỳ/ledger/value, cancellation |
| Rejected/failed | Không được nạp hoặc ghi sổ | Message, source key, nguyên nhân, retry |
| Reversed/cancelled | Đã có nghiệp vụ đảo | Original–reversal mapping và ảnh hưởng kỳ |

**Ghi target key** là yêu cầu bắt buộc. Một dòng staging với legacy invoice **D-77** được hệ thống báo đã tạo nhưng không lưu **SAP document ID, company code, fiscal year và line reference** thì chưa có đủ bằng chứng để đối chiếu.

### 7.2. Những điểm cần đọc lại trong SAP

1. **Master data:** Target material/BP/cost center/asset đúng mã, status, validity, company-code/plant/organization extensions chưa?
2. **Số lượng và trạng thái:** Stock theo material/plant/sloc/batch/stock type/owner; quantity đã ghi hay chỉ nằm trong file?
3. **Giá trị:** Material valuation theo valuation area/type/price control, opening balances theo FI ledger/account/currency; có price difference hoặc migration clearing?
4. **Open items:** Vendor/customer line items, amount và currency, due date, assignment/reference, clearing state, special G/L nếu có.
5. **Chứng từ nghiệp vụ:** PO/SO/open delivery/order có outstanding quantity/status đúng, không copy giá trị *đã hoàn tất* thành lượng đang mở?
6. **Sổ cái:** Trial balance/debit-credit, account determination, reconciliation accounts, posting period và migration clearing.
7. **Tích hợp:** WM/EWM, FI/CO, tax, valuation, job/interface errors có còn pending không?

Sử dụng **ứng dụng hiển thị và báo cáo được hỗ trợ trong hệ thống thực tế**, không lấy giá trị từ log staging thay cho việc truy dữ liệu SAP đã được commit và đối chiếu.

### 7.3. Ký hiệu chênh lệch

Để thống nhất, định nghĩa:

~~~text
Delta Stage = Staging canonical value - Source canonical value
Delta SAP   = SAP target comparable value - Staging canonical value
Delta E2E   = SAP target comparable value - Source canonical value

Điều kiện chấp nhận giá trị trong ví dụ:
Delta Stage = 0 và Delta SAP = 0 theo từng approved control bucket
=> Delta E2E = 0
~~~

“Control bucket” là nhóm có **cùng tổ chức, object, currency, base UoM, stock type, period, owner và valuation** theo phạm vi phù hợp. **Tổng cộng bằng 0 chưa đủ** khi các nhóm bù trừ sai cho nhau.

## 8. Ví dụ xuyên suốt A: chuyển tồn kho đầu kỳ

### 8.1. Dữ liệu nguồn đã chốt

Giả định company code **C100**, plant **P100**, currency **VND**, tất cả hàng tồn là **own valuated stock**, không batch, không split valuation và không có giao dịch sau thời điểm chốt. Giá chuẩn được duy trì ở SAP sao cho **giá trị của movement mở kho được định giá** theo các mức dưới đây; bỏ qua thuế, ngoại tệ, phí và chênh lệch giá. Ví dụ chỉ kiểm một phần dữ liệu mở kho, không khẳng định SAP cho phép nhập tùy ý stock value khi posting.

| Legacy material | Plant/sloc | Stock type | Source quantity | Conversion | Canonical qty (EA) | Giá trị (VND) |
|---|---|---|---|---|---:|---:|
| L-MAT-A | P100/S001 | Unrestricted | 120 EA | 1 EA = 1 EA | **120** | **6.000.000** |
| L-MAT-B | P100/S001 | Unrestricted | 5 BOX | 1 BOX = 10 EA | **50** | **3.750.000** |
| L-MAT-C | P100/S002 | Blocked | 30 EA | 1 EA = 1 EA | **30** | **1.200.000** |
| **Tổng giá trị** | | | **3 source rows** | | **So lượng theo từng material** | **10.950.000** |

Giá chuẩn của các material tương ứng: **RM-A = 50.000 VND/EA**, **RM-B = 75.000 VND/EA**, **RM-C = 40.000 VND/EA**. Tổng **10.950.000 VND** là tổng giá trị thuộc cùng company code/currency/valuation scope giả định; không dùng phép cộng 120+50+30 EA như một chỉ tiêu tồn kho có ý nghĩa khi các material khác nhau.

### 8.2. Dữ liệu staging sau mapping

Mapping MAP-v03 cho L-MAT-A → **RM-A**, L-MAT-B → **RM-B**, L-MAT-C → **RM-C**:

| Source key | SAP material | Plant/sloc | Staging stock type | Qty (EA) | Value (VND) |
|---|---|---|---|---:|---:|
| L-MAT-A | RM-A | P100/S001 | Unrestricted | 120 | 6.000.000 |
| L-MAT-B | RM-B | P100/S001 | Unrestricted | 50 | 3.750.000 |
| L-MAT-C | RM-C | P100/S002 | **Blocked** | 30 | 1.200.000 |
| **Kiểm soát** | 3 distinct source keys | | | Theo material | **10.950.000** |

Kiểm **source → staging**:

~~~text
Raw source records        = 3
Accepted source keys      = 3
Rejected/excluded keys    = 0
RM-B quantity normalized  = 5 BOX × 10 EA/BOX = 50 EA
Source inventory value    = 6.000.000 + 3.750.000 + 1.200.000
                          = 10.950.000 VND
Staging inventory value   = 10.950.000 VND
Delta Stage value         = 0 VND
~~~

Kết quả tầng này **PASS theo canonical data và mapping giả định**, nhưng còn phải đối chiếu target SAP sau load.

### 8.3. Dữ liệu SAP sau load: tổng giá trị vẫn đúng, stock type sai

Giả sử loader báo cả ba record **Created/Posted**, nhưng quan sát trong SAP:

| Material | SAP sloc | SAP stock type | Qty (EA) | Value (VND) |
|---|---|---|---:|---:|
| RM-A | S001 | Unrestricted | 120 | 6.000.000 |
| RM-B | S001 | Unrestricted | 50 | 3.750.000 |
| RM-C | S002 | **Unrestricted** | 30 | 1.200.000 |
| **Tổng** | | | Theo material | **10.950.000** |

Tổng giá trị **bằng 10.950.000 VND**, cả ba distinct materials cũng đã có. Tuy vậy **RM-C sai stock type**: nguồn và staging yêu cầu **Blocked**, SAP lại **Unrestricted**.

Theo nhóm stock type:

| Nhóm | Source/Staging value | SAP value | Delta SAP = SAP − Staging |
|---|---:|---:|---:|
| Unrestricted | **9.750.000** | **10.950.000** | **+1.200.000** |
| Blocked | **1.200.000** | **0** | **−1.200.000** |
| **Tổng mọi loại** | **10.950.000** | **10.950.000** | **0** |

Và theo quantity của **RM-C**:

~~~text
RM-C Blocked:      SAP 0 - Staging 30 = -30 EA
RM-C Unrestricted: SAP 30 - Staging 0 = +30 EA
RM-C total quantity delta             =   0 EA
~~~

**Kết luận:** FAIL về **business state/stock type**, dù số dòng và tổng giá trị PASS. Có thể do mapping biến sai, loader không truyền/không hỗ trợ stock type mong muốn, hoặc chuỗi movement chưa hoàn tất. Cần truy **staging field, load payload, material document/movement type và actual SAP stock state** trước khi xác nhận nguyên nhân.

**Xử lý hợp lệ:** xác định stock type đích được hỗ trợ, bảo đảm quyền và phê duyệt kho/QM nếu cần, rồi thực hiện **nghiệp vụ chuyển trạng thái/đảo và ghi lại đúng** theo thiết kế. Không chỉnh bảng SAP trực tiếp hoặc tự tạo GR/GI trùng 30 EA. Sau sửa phải đọc lại stock type, quantity theo material/sloc, FI valuation khi có ảnh hưởng và tài liệu chứng từ.

## 9. Ví dụ B: chuyển công nợ phải trả mở

### 9.1. Population nguồn và staging

Đây là **tình huống độc lập với ví dụ tồn kho**. Company code **C100**, nhà cung cấp legacy **L-V010** map sang SAP supplier **BP-0100**. Open items USD tại cut-off:

| Legacy reference | Loại | Signed payable USD | Giá trị tương đương VND theo giả định | Trạng thái |
|---|---|---:|---:|---|
| **D-77** | Invoice | **+1.000 USD** | **+25.000.000 VND** | Open |
| **D-78** | Credit memo | **−200 USD** | **−5.000.000 VND** | Open |
| **Net AP payable** | 2 distinct open items | **+800 USD** | **+20.000.000 VND** | Chưa clearing |

Giả định hai khoản được định giá theo **25.000 VND/USD** trong phép tính học tập, không có FX adjustment, tax hoặc chênh lệch do currency decimals; **signed payable dương** nghĩa là tăng khoản phải trả, **âm** nghĩa là credit memo làm giảm phải trả. Thực tế SAP dùng debit/credit indicators và số tiền theo currency type; phải chuẩn hóa dấu trước khi cộng.

Staging phải bảo toàn **hai open-item keys, due dates, original references, currency, amounts và credit/debit status**. Một dòng net +800 USD không thể mặc nhiên thay thế hai open items nếu cần clearing, aging hoặc đối chiếu từng hóa đơn.

### 9.2. Target thiếu credit memo

Giả sử load log có 1 thành công, 1 bị reject vì thiếu supplier/company-code extension, và SAP chỉ có D-77:

~~~text
Source net payable  = +800 USD  / +20.000.000 VND
Staging net payable = +800 USD  / +20.000.000 VND
SAP posted payable  = +1.000 USD / +25.000.000 VND

Delta SAP (SAP - Staging)
                    = +200 USD / +5.000.000 VND
Expected open items = 2
SAP created items   = 1
Unresolved item     = D-78, credit memo -200 USD
~~~

**Không bù 5.000.000 VND bằng một journal tổng hợp** để cho G/L khớp nếu credit memo gốc vẫn thiếu: giao dịch chưa có open-item identity, due date, assignment và khả năng clearing đúng. Cần xử lý lỗi mapping/extension hoặc nguyên nhân rejection, kiểm soát **retry idempotent**, rồi đọc lại open-item report và bút toán SAP tương ứng.

Với AP migration, kiểm tra riêng:

- BP/supplier company code data, reconciliation account, payment terms, due-date baseline và currency.
- Open invoice vs credit memo, debit-credit sign, special G/L nếu có.
- Migration clearing/offset accounting và trial balance; **không giả định post trực tiếp vào reconciliation G/L** là cách nạp được phép.
- Ledger, foreign/local currency, tỷ giá chuyển đổi, posting date và fiscal period.
- Khả năng **clearing từng open item** sau go-live; tổng payable bằng nhau không chứng minh line-item structure đã đúng.

## 10. Kiểm tra tính toàn vẹn liên phân hệ sau chuyển đổi

### 10.1. Master trước, giao dịch sau

Một thứ tự phụ thuộc thường hợp lý:

~~~text
Organizational setup and relevant customizing
  -> G/L, cost objects, tax/valuation settings, units
  -> Business partners and material master + org extensions
  -> BOM/routing/production versions if needed
  -> Opening stock, fixed assets, AP/AR open items, G/L balances
  -> Open PO/SO, delivery/order objects where supported
  -> FI/CO/MM/SD/PP reconciliation
~~~

Thứ tự trên phải điều chỉnh theo **migration object dependencies** thực tế. Một số open PO có thể cần tồn tại trước dữ liệu giao dịch có tham chiếu; một số dữ liệu lịch sử không được migrate như business transaction. Không ép mọi dự án theo một trình tự duy nhất.

### 10.2. Các phép đối chiếu bắt buộc

| Quy trình | Control total tại SAP | Đối chiếu với nguồn |
|---|---|---|
| **FI G/L** | Trial balance theo company code/ledger/currency/period; Nợ/Có và migration clearing | Opening G/L balances, approved transformation và exclusions |
| **AP/AR** | Open items theo partner/currency/due date, reconciliation account | Legacy open item list; không cộng trùng vào G/L opening |
| **MM stock** | IM quantities theo plant/sloc/batch/stock type; material valuation và tài khoản tồn kho FI | Source inventory file và stock valuation assumptions |
| **AA** | Asset APC/accumulated depreciation/net book value theo depreciation area | Asset subledger/source asset register và FI reconciliation |
| **CO** | Opening plan/actual hoặc cost object balance theo thiết kế | Controlling area, cost object, version, cost element và period |
| **SD/MM open business** | Open PO/SO quantities, prices, delivery/billing/GR-IR status | Outstanding commitments/order items, không phải toàn bộ lịch sử |
| **PP/QM/WM-EWM** | Order status, quality stock, HU/bin/task nếu triển khai | Source open work orders, inspection states và warehouse balances |

**Không phải mọi stock có mặt vật lý đều là valuated stock của doanh nghiệp.** Vendor consignment, special stocks, quality/blocked hoặc hàng transit phải được phân loại theo quyền sở hữu và quy tắc định giá thật. FI G/L tổng có thể bao gồm nhiều vật tư/valuation areas; đối chiếu đúng phạm vi và đừng suy từ số G/L riêng về một material.

### 10.3. Tránh double counting

Ví dụ source có AP subledger **20.000.000 VND** và G/L payable control account cùng số **20.000.000 VND**. Nếu SAP load **AP open items** làm phát sinh reconciliation-account balance và đồng thời nạp **G/L opening balance 20 triệu** vào đúng tài khoản ấy, có nguy cơ **ghi hai lần**. Quy tắc nạp phải xác định rõ **số dư G/L đã loại trừ subledger-managed/reconciliation accounts như thế nào**, dùng migration clearing/balancing đúng cấu hình.

Điều tương tự áp dụng với tồn kho: nếu opening stock posting đã tạo FI inventory value, không tự nạp thêm toàn bộ giá trị tồn kho vào cùng G/L mà không xem đối ứng và quy tắc khai báo opening balances.

## 11. Cutover freeze, full load, delta và late postings

### 11.1. Những mốc bắt buộc ghi trong kế hoạch

| Mốc | Mục đích | Bằng chứng |
|---|---|---|
| **T−N: Dry run** | Thử mapping, load, timings, reconciliation và lỗi | Trial run IDs, KPI, defect log |
| **T−1: Master-data freeze** | Hạn chế thay đổi material/BP/cost object khi chuẩn bị cutover | Snapshot, approved change window |
| **T0: Transaction cut-off** | Chốt phạm vi giao dịch/hàng tồn/công nợ cần chuyển | Business sign-off, source totals, timestamps |
| **T0 extract** | Tạo raw files và manifests | File/version/hash, query parameters, row count |
| **T0→T1 delta** | Thu giao dịch hợp lệ phát sinh sau snapshot nếu nguồn chưa dừng hẳn | Change logs, CDC/last-modified logic, source keys |
| **Load window** | Nạp master, opening và open items theo phụ thuộc | Batch IDs, loader logs, target references |
| **Reconciliation gate** | Kiểm soát missing/extra/duplicate/value/status | Source/staging/SAP signed totals |
| **Go/no-go sign-off** | Kết luận dữ liệu đủ cho vận hành | Approvals, exceptions, contingency plan |
| **Hypercare** | Kiểm soát chứng từ đầu tiên, lỗi mapping và delta | Incident log, first-business-day controls |

**Không chỉ có một “ngày go-live”.** Cutover cần phân biệt transaction freeze, extraction as-of, posting date kỳ kế toán, time zone, integration stop/start và thời điểm người dùng bắt đầu làm việc trên SAP.

### 11.2. Full load và delta load

- **Full load** nạp toàn bộ tập đủ điều kiện theo snapshot; dùng để thiết lập baseline.
- **Delta load** nạp thay đổi phát sinh từ lần extract chốt tới thời điểm cuối được duyệt, cần xử lý **insert, update, reverse, cancel và delete** nếu nguồn/đối tượng hỗ trợ.
- **Overlap window** có thể cần để không bỏ sót timestamp ranh giới; vì vậy cần **dedup theo legacy business key + version/change sequence**, không chỉ theo tên file.
- **Backdated transaction** có thể có posting date trước T0 nhưng entry/change time sau T0. Chỉ lọc theo posting date có nguy cơ bỏ sót; phải xác minh phương pháp delta của nguồn.
- **Delta và full load có thể có cùng một chứng từ**. Bản ghi không được tạo hai lần trên SAP; cần cơ chế **idempotency/crosswalk** với post-state check.

### 11.3. Ví dụ kiểm tra delta theo timestamp

Tình huống độc lập với hai case ở trên:

~~~text
Source snapshot T0 at 10:00:
  120 in-scope documents / 2.400.000.000 VND
At 10:05:
  +5 new approved documents / +100.000.000 VND
Approved final cut-off T1 at 10:20:
  125 documents / 2.500.000.000 VND
Expected delta between T0 and T1:
    5 distinct documents / 100.000.000 VND
~~~

Nếu đã nạp đủ **120 documents T0**, chỉ tiếp nhận **5 distinct new keys** vào target khi không có update/reversal khác. **Nạp lại file T0 bằng thao tác append** có thể tạo duplicate; nếu retry sau lỗi, phải kiểm SAP target keys/posted statuses trước.

### 11.4. Khi phát hiện thay đổi sau cut-off

1. Thu source document ID, posting date, entry/change timestamp, business status và owner.
2. Xác định thuộc **population T0, delta được duyệt hay post-go-live transaction**.
3. Kiểm xem target SAP đã có đối tượng tương đương và chưa bị trùng/đảo không.
4. Nếu thuộc phạm vi cutover, bổ sung phiên bản file và mapping/log được phê duyệt.
5. Nếu thuộc vận hành mới trên SAP, không nhập lại như opening balance.
6. Đối chiếu lại từng affected bucket và báo cáo mới với Finance/functional owner.

Nếu doanh nghiệp đã khóa sổ, **không tự backdate hoặc mở posting period** chỉ để đưa delta qua hệ thống. Cần quyết định kế toán, audit trail và kiểm soát kỳ được phê duyệt.

## 12. Tái chạy, sửa lỗi và khả năng rollback

### 12.1. Không có một nút “undo cutover” cho mọi object

Một batch chưa commit có thể được sửa file rồi chạy lại theo công cụ. Một **material document hoặc accounting document đã posted** lại có ràng buộc hạch toán, reversals, posting period và dữ liệu downstream. Một master object có thể đã được dùng trong giao dịch. Do đó:

- **Retry technical failure:** dùng correlation ID, batch status, idempotency policy và kiểm tra target trước khi gửi lại.
- **Correct mapping before posting:** tạo file/version mới, khắc phục row reject và ghi trace.
- **Correct posted transaction:** sử dụng reversal/adjustment/business process được hỗ trợ, có phê duyệt FI/MM/CO và đối chiếu lại.
- **Rollback rehearsal:** cần runbook theo object, checkpoint/backup kỹ thuật khi áp dụng, xác nhận giới hạn; không hứa rằng mọi dữ liệu đã nạp có thể xóa đồng loạt.
- **Data correction:** không sửa trực tiếp bảng SAP hoặc overwrite số chứng từ; phải giữ audit trail và quan hệ legacy→SAP.

### 12.2. Nguyên tắc re-run không tạo trùng

~~~text
For each canonical source key:
  Check load-attempt history.
  Check target object and posted/reversed status.
  If target valid -> mark verified, do not create again.
  If rejected and no target -> correct cause and retry approved version.
  If created but wrong -> approved SAP correction/reversal path.
  If status unknown -> STOP and investigate before retry.
~~~

Đây là **pseudocode nghiệp vụ**; không phải script tự động đăng nhập SAP hay logic triển khai sẵn cho bất cứ object nào. Nạp lại khi không xác minh commit có thể tạo **hai open items, hai goods movements hoặc hai BP masters**.

### 12.3. Ngưỡng stop/go phải rõ trước cutover

Mẫu chính sách kiểm soát đề xuất (ngưỡng cuối cùng do business owner phê duyệt):

| Control | Tình huống đề xuất **STOP** | Tình huống có thể xin exception |
|---|---|---|
| Open AP/AR items | Missing/duplicated in-scope item, sign sai, balance không khớp | Chỉ khi item được business phê duyệt loại trừ hoặc xử lý riêng |
| Inventory | Quantity/stock type/owner sai, material/plant/sloc mapping không chứng minh được | Một nhóm nhỏ có plan correction hợp lệ, được ghi rõ tác động và phê duyệt |
| G/L balances | Nợ/Có mất cân đối, lệch reconciliation accounts, sai ledger/currency | Không tự miễn trừ; cần Finance quyết định rõ ràng |
| Master key | Một legacy key map nhiều target không có rule, target thiếu org extension | Có owner và cách xử lý trước khi giao dịch phụ thuộc chạy |
| Loading | Target posting status chưa xác định, retry có nguy cơ trùng | Không retry mù; xác minh commit/log trước |
| Security | Data exposure, technical access không kiểm soát | Tuân thủ quyết định Security, không lấy tiến độ làm lý do bỏ qua |

**Tolerance về chênh lệch giá trị** phải được duyệt trước và gắn với từng object/currency; **bằng 0 tổng** không cho phép bỏ qua lỗi cấu trúc hoặc rủi ro an ninh.

## 13. Phương pháp khoanh vùng discrepancy theo tầng

| Dấu hiệu | Tầng nghi vấn đầu tiên | Bằng chứng phân biệt |
|---|---|---|
| Source đã có key nhưng raw extract thiếu | Source query/extraction/scope | Query parameters, snapshot, source ID |
| Raw có key, staging thiếu không có reject | Transformation/pipeline | Row lineage, transform log, file version |
| Staging Qty = 5 thay vì 50 khi source 5 BOX | Conversion factor/UoM | Material-specific conversion, mapping rule, stage output |
| Source/stage 30 EA blocked, SAP 30 EA unrestricted | Loader mapping hoặc stock posting sequence | Load payload, material document, SAP stock type |
| SAP 3 records nhưng giá trị cao gấp đôi | Duplicate posting, valuation/currency/factor | Target references, document flow, price/valuation |
| Stage có 2 AP items, SAP chỉ 1 | Rejection, missing BP extension, posting issue | Load message by key, AP open-item report |
| Stage đúng nhưng SAP value có price difference | SAP valuation/account determination hoặc sai assumption | Material price control, FI/material documents |
| FI trial balance đúng tổng nhưng AR/AP sai | Double counting, reconciliation account or migration clearing | Open items and G/L balance by account |
| Loader success, chứng từ chỉ parked | Process/status control | SAP document status, approval, accounting document |
| Chạy lại batch tạo cùng invoice hai lần | Missing idempotency / source-reference control | Legacy reference mapping, target document IDs |
| Source total thay đổi giữa hai lần extract | Cut-off, delta, late posting | Entry/change timestamps, posting dates, snapshot IDs |

**Phương pháp cô lập một biến:** Giữ nguyên source snapshot rồi so raw với staging; nếu khớp, so staging với SAP; khi SAP khác, kiểm tra target document/status và định giá. Không sửa cả source, mapping, target và cutoff cùng lúc vì sẽ không biết lỗi được giải quyết bởi thay đổi nào.

## 14. Giao diện SAP và bằng chứng thực tế

### 14.1. Công cụ tiếp cận theo phiên bản

| Mục đích | Ví dụ công cụ | Lưu ý |
|---|---|---|
| Migration objects và run status | SAP S/4HANA Migration Cockpit; ứng dụng **Migrate Your Data** khi hỗ trợ | Có phương thức staging/direct transfer tùy release và object; lấy log thực tế |
| Migration theo API/interface | BAPI, IDoc, OData/API hoặc loader được dự án phê duyệt | Cần correlation key, acknowledgments, target verification |
| Bảo trì dữ liệu chủ | Ứng dụng Material/Business Partner/Asset/Cost Center phù hợp | Kiểm đủ organizational extensions |
| Xem tồn kho | Ví dụ **MMBE**, **MB52**, **MB5B**, material document apps | So quantity/status và cut-off, không chỉ current stock |
| Xem FI journal | Ví dụ **FB03** hoặc Manage Journal Entries | Phải kiểm ledger, company code, year, posting date và posting state |
| Xem AP/AR open items | Ví dụ **FBL1N/FBL5N** hoặc các ứng dụng line-item tương ứng | So original reference, due date, open/cleared/special G/L |
| Xem PO/SO | Ví dụ **ME23N**, **VA03** hoặc ứng dụng Fiori tương ứng | So open item quantities/status, not historical total |
| Xem tài sản/CO | Asset explorer/line items, cost center/order reporting phù hợp | So asset values by depreciation area, CO period/version |
| Theo dõi tải hệ thống | Job log, application log, interface/IDoc monitor được phép | Đối chiếu message ID với posted SAP object |

**Không mặc định LSMW hay bất kỳ t-code cũ nào được khuyến nghị trên mọi SAP S/4HANA.** Lựa chọn công cụ phải theo release và phương thức migration chính thức của dự án. Khi hệ thống Cloud giới hạn transaction, dùng ứng dụng/giao diện được hỗ trợ.

### 14.2. Evidence pack cho từng batch

~~~text
Migration batch / attempt / status:
Source system/client and approved snapshot:
Source inclusion/exclusion criteria:
Raw file name, size, checksum and hash algorithm:
Mapping/transformation version and approval:
Staging accepted, rejected, excluded and distinct keys:
Staging canonical totals by object/scope/currency/UoM:
Load execution ID, timestamp, technical logs and rejects:
Legacy-to-SAP object key crosswalk:
SAP committed object status and document numbers:
SAP quantities, open items, balances, currency and stock type:
FI/MM/CO reconciliation / account and valuation verification:
Signed deltas, errors and approved exceptions:
Retest after correction / signed source and target reports:
Functional, Finance/Warehouse and Security sign-offs as needed:
~~~

Giữ evidence theo **quyền hạn và chính sách lưu giữ dữ liệu**. Khi tệp chứa tên, địa chỉ, tài khoản ngân hàng, mã số thuế hoặc dữ liệu nhân sự, mã hóa/lưu trữ an toàn, hạn chế truy cập, dùng dữ liệu ẩn danh cho hướng dẫn và không đưa file migration thật vào kênh chat công khai.

## 15. Runbook đối chiếu đầu cuối cho ngày cutover

### 15.1. Trước khi nạp

1. **Xác nhận cutover scope:** object, company code, plant, source system, fiscal period, effective dates, statuses và exclusions.
2. **Chốt mapping:** crosswalk, field mapping, UoM/currency/stock-type conversions, owner, approved mapping version.
3. **Chuẩn bị SAP:** master dependencies, organization extensions, FI/MM posting periods, accounts, tax/valuation, roles.
4. **Chụp nguồn:** raw extract bất biến, checksum, distinct keys, totals theo object/currency/organization.
5. **Reconcile source→staging:** completeness theo keys, transformed quantities/amounts, rejects và approved exclusions.
6. **Gate trước load:** không còn critical unmapped keys, sai sign/currency hoặc dữ liệu thiếu trạng thái.

### 15.2. Trong khi nạp

1. Ghi **load batch/attempt và operator**, environment/client và thời gian.
2. Nạp theo dependencies được công cụ hỗ trợ; log từng object/error.
3. Phân loại **created, posted, rejected, parked, pending** theo source key.
4. Theo dõi retry và check target để tránh duplicate; không nạp lại nguyên batch mù.
5. Kiểm soát thay đổi dữ liệu nguồn trong freeze/delta window, lưu exception.

### 15.3. Sau khi nạp

1. Reconcile **staging→SAP** bằng keys và trạng thái thật, không chỉ success count.
2. So **quantity theo vật tư/UoM/stock type**, value theo currency/valuation, AP/AR theo open item và G/L theo ledger/account.
3. So **source→SAP** độc lập để phát hiện lỗi hai tầng bù trừ nhau.
4. Kiểm **double count** giữa FI opening balances với AP/AR, stock và AA.
5. Kiểm biến động **interface queue và pending postings** trước khi ký PASS.
6. Đối chiếu **control totals cuối cùng** với snapshot/cut-off T1 và delta được duyệt.
7. Ghi lỗi với root cause, remediation, new mapping/batch version và recheck.
8. Xin sign-off Finance, Warehouse/Logistics, Sales/Purchasing/CO và đội quản trị dữ liệu theo scope.
9. Quyết định go/no-go và lưu runbook, reconciliation sheets, manifests, logs theo quy định.

~~~mermaid
flowchart TD
    A[Approve population and freeze] --> B[Extract source snapshot]
    B --> C[Reconcile source -> staging]
    C --> D{Missing/reject/incorrect transform?}
    D -->|Có| E[Fix mapping/source with approved new version]
    E --> C
    D -->|Không| F[Load to SAP and record document mapping]
    F --> G[Reconcile staging -> SAP]
    G --> H[FI/MM/AA/CO/SD cross-module controls]
    H --> I{All critical gates PASS?}
    I -->|Không| J[STOP, investigate, safe retry or business reversal]
    J --> G
    I -->|Có| K[Reconcile final T1 cut-off and approved delta]
    K --> L[Business sign-off / go-live / hypercare]
~~~

## 16. Bộ ca kiểm thử chức năng

Mỗi ca phải ghi **source key, staging key, SAP key, expected/actual, evidence và kết quả PASS/FAIL**. Không post thử trên PROD để kiểm chứng; dùng dry run/QA hoặc dữ liệu đã được phê duyệt. Các ca dựa vào ví dụ A–B khi không nêu khác.

| Test ID | Đầu vào/tình huống | Kỳ vọng |
|---|---|---|
| **TC01** | Trích 3 dòng tồn kho của ví dụ A | Source manifest đúng 3 distinct keys, 10.950.000 VND theo phạm vi đã duyệt |
| **TC02** | 5 BOX RM-B, factor 1 BOX = 10 EA | Staging/SAP RM-B = 50 EA, 3.750.000 VND theo định giá giả định |
| **TC03** | Source RM-C blocked 30 EA, SAP unrestricted 30 | FAIL stock type dù total quantity và value toàn kho bằng nhau |
| **TC04** | Tệp staging thiếu L-MAT-B nhưng vẫn có tổng khác được bù | Detect missing business key trước khi PASS tổng |
| **TC05** | Material source có leading zeros trong legacy key | Crosswalk bảo toàn đúng ID, không merge nhầm vật tư |
| **TC06** | Dữ liệu source có số 1.234,56 theo locale khác | Parse numeric đúng, kiểm amount sau chuyển đổi |
| **TC07** | Hai material có BOX→EA factors khác nhau | Conversion theo material-specific UoM, không dùng factor chung |
| **TC08** | Một dòng HOLD map sai sang unrestricted | Detect stock-status mapping bằng control bucket và sample |
| **TC09** | Source có 1.000 keys, accepted 980, reject 10, exclude 10 | Population có 0 unexplained missing nhưng **10 unresolved rejected** vẫn cần xử lý |
| **TC10** | Hai legacy supplier IDs trùng tên | Không tự merge; yêu cầu matching/approval và kiểm open items |
| **TC11** | BP general data đã có nhưng thiếu company-code extension | AP item có thể reject; detect source→target dependency |
| **TC12** | AP có D-77 +1.000 USD và D-78 −200 USD | SAP phải có hai distinct open items, net 800 USD/20 triệu VND theo giả định |
| **TC13** | AP target thiếu D-78 | FAIL: SAP net 1.000 USD/25 triệu, delta +200 USD/+5 triệu |
| **TC14** | Credit memo có dấu bị đảo thành invoice | Detect signed amount and item type; không để tổng lệch được điều chỉnh bằng GL tay |
| **TC15** | Full load T0 120 docs rồi delta T1 +5 docs | Target final = 125 distinct keys, 2,5 tỷ nếu không có update khác |
| **TC16** | Retry batch T0 sau response timeout | Check posted target keys trước; không duplicate |
| **TC17** | Late posting có posting date trước T0, entry/change sau T0 | Delta strategy không bỏ sót backdated event |
| **TC18** | Load công cụ success nhưng SAP item parked | Không coi là FI posted/open balance đã hoàn tất |
| **TC19** | Opening stock đã tạo FI value, file G/L lại chứa cùng tồn kho | Detect double counting và migration clearing bất hợp lệ |
| **TC20** | AP open items và reconciliation G/L được nạp chồng | Đối chiếu AP subledger–G/L và reject duplicate economic value |
| **TC21** | SAP posted material khác valuation type/price control dự kiến | Trace actual valuation and FI document, không chỉ số lượng |
| **TC22** | Batch có 1 reject chưa xác định commit status | STOP retry, xác minh object/document và message/correlation ID |
| **TC23** | Currency USD/VND dùng rate ngày khác nhau | So từng currency type/translation date, không cộng thô các currency |
| **TC24** | FI period cũ đã đóng nhưng migration file đề nghị backpost | Thực hiện theo phê duyệt và period control, không tự mở kỳ |
| **TC25** | Một PO đang mở 40 EA nhưng source PO total 100 EA | SAP opening PO chỉ ghi đúng outstanding 40 EA nếu nghiệp vụ/đối tượng hỗ trợ |
| **TC26** | Phát hiện 1 material có quyền sở hữu consignment | Kiểm ownership và valuation, không tự ghi owned inventory value |
| **TC27** | Full load có record split thành nhiều target items | So canonical source key và tổng amount/quantity theo mapping, không đòi raw row counts bằng nhau |
| **TC28** | Một user nhận file AP có dữ liệu nhạy cảm ngoài quyền | Kiểm soát access/redaction/retention, dừng chia sẻ không được phép |
| **TC29** | Corrected batch được post và rechecked | Có mapping version mới, document references, old attempt status và final PASS |
| **TC30** | Business yêu cầu go-live trong khi stock type critical mismatch | Ghi STOP/approved exception theo policy, không ký PASS giả |

### 16.1. Mẫu bằng chứng test

~~~text
TEST_ID / OBJECT / CUTOVER_WAVE:
Legacy system/client / source snapshot:
Legacy business key / source row ID:
Source amount, currency, quantity/UoM, state:
Staging mapping version and canonical key:
Staging value and accepted/rejected status:
Load batch ID / attempt / execution logs:
SAP target system/client and business object/document:
SAP posted status, quantity, stock type, amount, ledger:
Delta Stage = Staging - Source:
Delta SAP = SAP - Staging:
Delta E2E = SAP - Source:
Business owner and approval:
Actual vs expected / root cause / retest result:
Evidence references, timestamps, reviewer:
~~~

## 17. Bài thực hành tự giải

Các tình huống dưới đây **độc lập**, không cộng dồn số dư/giá trị giữa các bài. Mỗi đề cung cấp đủ dữ kiện cho phép tính; nếu hệ thống thực tế có valuation, FX hoặc posting rules khác, phải giải thích và kiểm bằng chứng trước khi áp dụng.

### Đề A – Thiếu một phần tồn kho trong target

Nguồn tại plant P100 có:

| Material | Quantity nguồn | Giá chuẩn giả định |
|---|---:|---:|
| RM-X01 | 80 EA | 40.000 VND/EA |
| RM-X02 | 6 BOX; 1 BOX = 10 EA | 30.000 VND/EA |

Staging đã chuẩn hóa đúng. SAP đích có RM-X01 = **80 EA** và RM-X02 = **50 EA**; đúng vật tư, unrestricted stock, không thuế/FX/price variance. **Yêu cầu:** tính quantity và value thiếu theo material, tổng value nguồn, tổng value SAP và delta SAP − Source. Có thể dùng tổng EA của hai material như chỉ tiêu kho chính không?

### Đề B – Credit memo chưa vào SAP

Nguồn AP company code C100 có invoice **+1.200 USD** và credit memo **−300 USD**, cả hai còn mở; dùng duy nhất tỷ giá giả định **25.000 VND/USD**, không có các khoản khác. Staging có đủ hai items; SAP mới post invoice +1.200 USD.

**Yêu cầu:** tính net AP nguồn/staging, AP SAP và delta SAP − Staging theo USD/VND. Cách khắc phục có phải cứ post một journal −7.500.000 VND vào G/L là xong?

### Đề C – Tổng giá trị khớp nhưng trạng thái tồn khác

Một vật tư RM-X03 tồn **10 EA** theo giá chuẩn **100.000 VND/EA**, thuộc doanh nghiệp và có giá trị tồn, nguồn và staging đều ghi **blocked stock**. SAP đang có **10 EA unrestricted**, cùng sloc và trị giá.

**Yêu cầu:** tính delta số lượng và giá trị **theo từng stock type**, giải thích tại sao tổng 1.000.000 VND không đủ để ký PASS.

### Đề D – Full load và delta cuối cùng

Snapshot T0 có **120 chứng từ / 2.400.000.000 VND**. Từ T0 tới T1 phát sinh **5 chứng từ mới / 100.000.000 VND**, không có update/reversal/delete. SAP đã nạp T0 thành công và có crosswalk đủ 120 keys.

**Yêu cầu:** xác định target cuối phải có bao nhiêu distinct documents, tổng giá trị, delta cần load và hai biện pháp chống trùng khi retry.

### Đề E – Population đủ đếm nhưng chưa đạt load

Raw source có **400 eligible records**; staging accepted **392** và rejected **8** vì thiếu tổ chức của supplier master. Không có excluded hoặc missing keys không giải thích. Tool load báo thành công cho 392 accepted records, SAP đọc lại có đủ 392 posted. **Yêu cầu:** tính unexplained missing, unresolved reject, tỷ lệ accepted trên eligible và xác định có được tự ký PASS toàn bộ đối tượng hay không.

### Đáp án và tự đối chiếu

| Bài | Đáp án | Ý nghĩa kiểm soát |
|---|---|---|
| **A – nguồn** | RM-X01 = 80 × 40.000 = **3.200.000 VND**; RM-X02 = 60 × 30.000 = **1.800.000 VND**; tổng **5.000.000 VND** | So quantity theo material và base UoM |
| **A – SAP** | RM-X01 = 3.200.000; RM-X02 = 50 × 30.000 = **1.500.000 VND**; tổng **4.700.000 VND** | RM-X02 thiếu **10 EA / 300.000 VND**; delta = **−300.000 VND** |
| **A – quantity** | RM-X01 delta 0; RM-X02 delta −10 EA | Không dùng tổng EA của nhiều vật tư làm stock KPI chính |
| **B – nguồn/staging** | (+1.200 − 300) = **900 USD = 22.500.000 VND** | Phải bảo toàn 2 open-item keys |
| **B – SAP** | **1.200 USD = 30.000.000 VND** | Delta SAP − Staging = **+300 USD / +7.500.000 VND** |
| **B – xử lý** | Không tự post journal tổng hợp | Cần khắc phục/retry credit memo đúng open item, due date, BP và chứng từ |
| **C – blocked** | Source 10 EA / 1.000.000; SAP 0; delta **−10 EA / −1.000.000 VND** | FAIL về stock type |
| **C – unrestricted** | Source 0; SAP 10 EA / 1.000.000; delta **+10 EA / +1.000.000 VND** | Tổng delta 0 nhưng trạng thái vẫn sai |
| **D** | Target cuối **125 distinct documents / 2.500.000.000 VND**; delta mới = **5 / 100.000.000 VND** | Check target keys+status và dùng idempotent batch/crosswalk trước retry |
| **E** | Unexplained missing **0**; unresolved rejects **8**; accepted rate **392/400 = 98%** | **Chưa PASS toàn bộ** dù 392 posted: 8 records eligible vẫn cần giải quyết hoặc ngoại lệ duyệt |

Khi phát hiện lệch, ghi rõ **điều kiện và chiều tính delta**; các con số có tổng bằng 0 không thay thế kiểm tra **distinct keys, stock type, owner, currency, document type hoặc due date**.

## 18. Mẫu biên bản đối chiếu cuối và sign-off

~~~text
RECON_ID / Cutover wave:
Source owner / Finance owner / Functional owner / Technical owner:
Source snapshot T0 and approved final T1:
Source population criteria and approved exclusions:
Raw extract file version, hash, row/distinct key totals:
Mapping version and transformation sign-off:
Staging accepted / rejected / unresolved / duplicate:
SAP load batch/attempt and effective posted object counts:
Legacy-to-SAP crosswalk completeness:

Controls by object/organization/currency/unit:
  Source canonical total:
  Staging canonical total:
  SAP comparable total:
  Delta staging-source:
  Delta SAP-staging:
  Delta SAP-source:
  Quantity/amount/item state and org-level mismatches:

Subledger and FI/CO checks:
  Inventory quantity and FI valuation:
  AP/AR open item aging and reconciliation G/L:
  AA balances and G/L:
  CO cost object / planning version if applicable:
  Migration clearing account:
  Outstanding jobs, interfaces and pending postings:

Issue / exception list:
  Root cause, impact, owner, remediation, due date:
  Correction/version/attempt and SAP document reference:
  Reconciliation after correction:
  Stop/go decision and sign-off date/time:

Security and evidence:
  Access control and sensitive data handling:
  Evidence location / checksum / retention:
  Finance / Warehouse / Sales / Security approvals:
~~~

Biên bản phải đủ để kiểm toán viên hoặc SAP Functional khác **tái chạy phép so** bằng cùng source snapshot, mapping và target reports. Ghi cả **chứng từ đã đảo hoặc rejected**, không chỉ danh sách created. **Exception được ký duyệt** khác với **record chưa biết đi đâu**; cái sau là chênh lệch chưa kiểm soát.

## 19. Ghi nhớ cho SAP Functional

- **Ba lớp phải có đường truy vết liên tục:** legacy key và snapshot ở **nguồn**, canonical key/mapping version ở **staging**, business object/document và posting status ở **SAP**.
- **So hai lần độc lập**: source→staging chứng minh transformation; staging→SAP chứng minh load; source→SAP chứng minh kết quả nghiệp vụ cuối cùng.
- **Tổng dòng hoặc tổng tiền bằng nhau chưa đủ:** có thể mất một bản ghi được bù bởi bản khác, chuyển blocked thành unrestricted, đảo dấu credit memo hoặc gán sai company code.
- **Kiểm theo business key và control bucket:** object, organization, stock type, owner, currency, UoM, valuation, fiscal period, trạng thái chứng từ.
- **Migration success khác posted business success.** Luôn đọc lại SAP master, stock, AP/AR open items, FI trial balance và các chứng từ liên quan.
- **Cutover freeze không xóa nhu cầu delta.** Mọi late posting/update/reversal phải được phân loại, dedup và xử lý với bằng chứng, không nhập lặp snapshot.
- **Retry phải idempotent, correction phải được phê duyệt.** Không sửa bảng SAP trực tiếp hay tạo journal/goods movement giả để ép control total.
- Đích cuối của kiểm chứng **SAP_FUNCTIONAL** là **nguồn–staging–SAP khớp về khóa, số lượng, giá trị, trạng thái và bút toán giữa các phân hệ**, có sign-off và khả năng tái hiện kết quả.
