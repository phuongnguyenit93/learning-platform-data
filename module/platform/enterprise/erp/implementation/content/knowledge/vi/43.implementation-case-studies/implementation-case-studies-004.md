# Thiết kế migration số dư, tồn kho và chứng từ mở có đối soát

> **Chương:** Tình huống tổng hợp  
> **Học phần:** ERP_IMPLEMENTATION — Lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống.

## 1. Mục tiêu của case study

Case study này mô phỏng một lần chuyển dữ liệu mở đầu ERP cho công ty CT09. Người học phải thiết kế cách nạp và đối soát:

- Số dư kế toán tổng hợp.
- Khoản phải thu và phải trả còn mở.
- Tồn kho theo vật tư và vị trí.
- Tài sản cố định với nguyên giá, hao mòn và giá trị còn lại.
- Số dư tiền gửi đã đối chiếu ngân hàng.

Sau khi hoàn thành, người học có thể:

1. Thiết kế migration scope, source snapshot, mapping và load sequence.
2. Phân biệt opening balance với open item để tránh ghi nhận trùng.
3. Kiểm tra đúng khóa nghiệp vụ, số lượng và giá trị, thay vì chỉ kiểm tra tổng.
4. Phát hiện mapping collision làm hoán đổi đối tác dù tổng AR và trial balance vẫn cân.
5. Tổ chức R1, giữ bằng chứng, reset/reversal hợp lệ và chạy R2 có kiểm soát.
6. Thiết kế nhánh kiểm thử âm khi master BP-B thiếu trường bắt buộc.
7. Tính cửa sổ rollback và đưa ra quyết định cutover đúng thời điểm.
8. Xử lý giao dịch ngoại tuyến phát sinh trong cửa sổ chuyển đổi.
9. Lập bằng chứng và sign-off giữa Finance, Warehouse, Operations và Steering Committee.

## 2. Bối cảnh CT09 và giả định của bài

Công ty CT09 dùng VND. Thời điểm chốt dữ liệu nguồn là **20:00 ngày 30/09/2026**, theo giờ Việt Nam. Hệ thống đích trong bài là môi trường thử có thể đặt lại. Các số tiền dưới đây tính bằng triệu đồng.

Hai phương án chuyển đổi có công cụ và nhật ký riêng. Nếu cần làm lại một lượt trên môi trường đã chuyển đổi, phải dùng thủ tục reset/reversal/correction được hỗ trợ và có phê duyệt; **không nạp lại bằng Migration Cockpit vào hệ thống vừa chuyển đổi** để ghi chồng dữ liệu. Giữ riêng run ID, log và bằng chứng của từng phương án.

Snapshot 20:00 là baseline. Mọi giao dịch phát sinh sau thời điểm này phải được nhận diện như delta/offline transaction, không tự cộng ngược vào snapshot.

## 3. Dữ liệu nguồn phải chuyển

| Khóa nguồn | Khóa đích đúng | Loại dữ liệu | Giá trị (triệu VND) | Thuộc tính cần bảo toàn |
|---|---|---|---:|---|
| AR-01 | BP-A | Phải thu | 80 | Khách A-09; hạn 25/09; đã quá hạn |
| AR-02 | BP-B | Phải thu | 50 | Khách B-09; hạn 12/10; chưa đến hạn |
| AP-01 | BP-C | Phải trả | 70 | Chưa thanh toán |
| ST-01 | PL1/K01/M01/L01 | Tồn kho | 60 | 100 chiếc × 600.000 đồng |
| FA-01 | TS-01 | Tài sản cố định | 90 | Nguyên giá 120; hao mòn lũy kế 30 |
| BK-01 | NH-01 | Tiền gửi | 40 | Số dư đã đối chiếu sao kê |

Không chỉ kiểm tra giá trị. Với AR/AP, phải giữ đúng partner, chứng từ, hạn thanh toán, currency, trạng thái và tài khoản. Với inventory, phải giữ item, plant, storage location, stock status, quantity và value. Với fixed asset, phải phân biệt gross cost, accumulated depreciation và net book value.

## 4. Trial balance nguồn và cách hiểu tài sản

Bảng cân đối thử tại snapshot:

| Bên Nợ | Triệu VND | Bên Có | Triệu VND |
|---|---:|---|---:|
| Phải thu | 130 | Hao mòn lũy kế | 30 |
| Tồn kho | 60 | Phải trả | 70 |
| Nguyên giá tài sản | 120 | Vốn | 250 |
| Tiền gửi | 40 | | |
| **Tổng Nợ** | **350** | **Tổng Có** | **350** |

FA-01 có nguyên giá 120 và hao mòn lũy kế 30, nên giá trị còn lại (net book value) là:

\[
120-30=90\text{ triệu VND}
\]

Dòng giá trị 90 trong bảng dữ liệu nguồn là giá trị còn lại của tài sản. Khi sổ cái đã ghi nguyên giá 120 và hao mòn 30, không cộng thêm 90 vào trial balance. Asset subledger phải lưu đủ gross cost, accumulated depreciation và NBV để đối chiếu với GL.

Tương tự, nếu import chi tiết open item AR/AP đã tự tạo số dư tài khoản đối chiếu, không import thêm số dư tổng tương ứng lần nữa. Đây là kiểm soát quan trọng để tránh double count.

## 5. Migration scope và nguyên tắc thiết kế

### 5.1. Xác định đối tượng

Chia migration thành các nhóm đối tượng có quan hệ phụ thuộc:

- Master data: business partner, customer/supplier role, material, asset, bank account, GL account và các danh mục tham chiếu.
- Opening balances: số dư GL theo company/ledger/currency/account và các chiều bắt buộc.
- Open items: AR/AP còn mở theo từng chứng từ và đối tác.
- Inventory opening: số lượng và giá trị theo vật tư/vị trí/trạng thái.
- Fixed asset opening: nguyên giá, hao mòn, NBV, ngày hiệu lực và thuộc tính khấu hao.
- Bank opening: số dư đã đối chiếu và các khoản outstanding nếu có.
- Control/configuration: currency, UoM, valuation, account determination, fiscal period và mapping.

### 5.2. Nguyên tắc source of truth

Mỗi nhóm dữ liệu cần một nguồn chuẩn và owner:

| Dữ liệu | Nguồn chuẩn/owner cần xác nhận |
|---|---|
| GL balance/trial balance | Finance Controller/GL Owner |
| AR open item | AR Owner, invoice gốc và customer record |
| AP open item | AP Owner, supplier invoice và payment status |
| Inventory | Warehouse/Inventory Control và Finance/Costing |
| Fixed asset | Asset Accountant/Finance và asset register |
| Bank | Treasury/Bank Reconciliation và sao kê |
| Master/mapping | Data Owner và Functional Owner |

Không dùng file trích xuất tiện lợi nhất làm nguồn chuẩn nếu chưa được owner xác nhận.

### 5.3. Thiết kế theo khả năng đối soát

Mỗi đối tượng phải có:

- Source key duy nhất.
- Target key hoặc quy tắc sinh key.
- Mapping version.
- Số lượng bản ghi và control total.
- Validation rule.
- Dependency và load sequence.
- Error/reject handling.
- Target document/reference.
- Cách đối chiếu và tiêu chí pass/fail.

Nếu không thể truy từ target record về source record, sẽ khó chứng minh dữ liệu được chuyển đúng hoặc xử lý một lần.

## 6. Kiến trúc migration và các điểm kiểm soát

Một luồng migration có thể tổ chức như sau:

~~~text
Source Systems / Approved Extract
              |
              v
Snapshot + File Version + Control Totals
              |
              v
Profiling / Cleansing / Source Validation
              |
              v
Mapping + Transformation + Key Collision Check
              |
              v
Staging / Reject / Quarantine
              |
              v
Approved Load Sequence
              |
              v
Target ERP Documents / Balances / Stock / Assets
              |
              v
Record-Level + Subledger + GL Reconciliation
              |
              v
Business Sign-off / Decision Log
~~~

Tại mỗi chặng, lưu số lượng đầu vào, số lượng thành công, bị từ chối, bỏ qua và chưa xác định. Không chỉ lưu file cuối cùng đã nạp.

## 7. Profiling và làm sạch dữ liệu nguồn

### 7.1. Kiểm tra chất lượng

Với mỗi nhóm dữ liệu, kiểm tra:

- Trường bắt buộc bị thiếu.
- Khóa trùng hoặc khóa sau chuẩn hóa bị trùng.
- Giá trị ngoài danh mục.
- Sai currency hoặc đơn vị tính.
- Ngày không hợp lệ hoặc sai kỳ.
- Sai trạng thái open/closed/blocked.
- Giá trị âm/dương bất thường.
- Quan hệ tham chiếu tới master không tồn tại.
- Record không thuộc pháp nhân hoặc phạm vi chuyển đổi.

### 7.2. Không làm mất định danh nguồn

Giữ nguyên source key và source system trong staging/lineage. Không chỉ giữ mã đích sau khi transform. Cần biết AR-01 đã trở thành document/partner nào ở target, và có thể tra ngược bằng reference.

### 7.3. Chuẩn hóa có kiểm soát

Chuẩn hóa khoảng trắng, ký tự, chữ hoa/thường hoặc định dạng có thể hữu ích, nhưng phải kiểm tra collision trước khi dùng kết quả làm khóa. Không rút bỏ ký tự phân biệt của mã nghiệp vụ nếu chưa có quy tắc được Data Owner phê duyệt.

## 8. Thiết kế khóa và mapping

### 8.1. Mapping phải giữ tính duy nhất

Với AR-01 và AR-02, mapping đúng là:

| Source customer | Source open item | Target partner | Amount | Due date |
|---|---|---|---:|---|
| A-09 | AR-01 | BP-A | 80 | 25/09/2026 |
| B-09 | AR-02 | BP-B | 50 | 12/10/2026 |

Không dùng một khóa rút gọn 09 làm định danh thay thế cho cả A-09 và B-09. Khóa kỹ thuật cần giữ đủ namespace, ví dụ source system + legal entity + source customer ID; quy tắc cụ thể phải được chốt trong mapping specification.

### 8.2. Các kiểm tra mapping

- Source key không bị trùng trong cùng phạm vi.
- Target key tồn tại và đúng loại đối tượng.
- Quan hệ source-target đúng cardinality.
- Không có hai source customer khác nhau bị gộp ngoài chủ đích.
- Mỗi mapping có owner, version, effective date và approval.
- Các record sau transform vẫn giữ source lineage.
- Kiểm tra mẫu và toàn bộ tập khóa trước khi load.

### 8.3. Mapping collision là lỗi chặn

Nếu hai mã nguồn khác nhau bị chuẩn hóa thành cùng một key, dừng bước load liên quan. Không tự chọn một target partner hoặc dùng tổng tiền để quyết định. Collision phải được sửa và kiểm tra lại trên toàn bộ tập dữ liệu bị ảnh hưởng.

## 9. Thiết kế đối tượng và thứ tự nạp

### 9.1. Thứ tự theo dependency

Một thứ tự tham khảo cho CT09:

1. Cấu hình nền: company/legal entity, ledger, fiscal calendar, currency, UoM, valuation và account determination.
2. Danh mục GL account, dimension và reconciliation account.
3. Business partner/customer/supplier và các trường bắt buộc.
4. Material, plant, storage location, stock type và valuation attributes.
5. Asset master, asset class, depreciation key và cost center.
6. Bank account/house bank và các tham chiếu cần thiết.
7. Kiểm tra mapping, duplicate key, required field và dependency.
8. Nạp opening inventory, fixed asset, AR/AP open items và bank opening theo phương án đã thiết kế.
9. Nạp phần GL opening balance còn lại, không bao gồm phần đã được các subledger/object migration tạo ra.
10. Đối soát từng lớp và tổng trial balance.

Thứ tự thực tế phải theo công cụ, kiến trúc và dependency của hệ thống đích. Không chạy bước phụ thuộc khi master/config chưa đạt validation.

### 9.2. Master data trước transaction/open item

AR-01 cần BP-A tồn tại và hợp lệ; AR-02 cần BP-B; AP-01 cần BP-C. Nếu master chưa có hoặc thiếu trường bắt buộc, khoản mở phụ thuộc phải bị chặn/reject theo quy tắc, có lý do và được theo dõi. Không gán tạm sang partner khác để hoàn tất batch.

### 9.3. Kiểm soát quan hệ phụ thuộc

Với mỗi đối tượng, lập dependency matrix:

| Đối tượng nạp | Phụ thuộc tối thiểu |
|---|---|
| AR open item | Customer/BP, company, currency, payment term, GL reconciliation account |
| AP open item | Supplier/BP, company, currency, payment term, payment block và GL account |
| Inventory opening | Material, plant, storage location, UoM, stock type, valuation |
| Fixed asset | Asset master/class, depreciation key, cost center, GL accounts |
| Bank opening | Bank account, currency, cash GL, statement reference |
| GL opening | Chart of accounts, ledger, company, currency, dimensions và posting period |

## 10. Opening balance và open item: hai cách ghi nhận khác nhau

### 10.1. Opening balance

Opening balance là số dư tổng hợp tại thời điểm chuyển đổi, thường được đối chiếu theo company, ledger, account, currency và các dimension cần thiết.

### 10.2. Open item

Open item là từng chứng từ chưa tất toán, còn mang thông tin partner, document reference, due date, currency, payment/clearing status và các thuộc tính phục vụ quy trình tiếp theo.

### 10.3. Nguyên tắc tránh ghi nhận hai lần

Với AR/AP, chọn và ghi rõ một trong các cách:

- Nạp từng open item để hệ thống đích tạo số dư tài khoản đối chiếu; khi đó loại phần AR/AP control balance tương ứng khỏi lô GL tổng hợp.
- Nạp GL control balance theo phương án riêng chỉ khi thiết kế subledger không tự tạo số dư; phải có cách liên kết và đối soát chi tiết, được Finance phê duyệt.

Không vừa nạp chi tiết AR/AP tạo control balance, vừa nạp lại 130 triệu AR và 70 triệu AP trong GL opening như các số dư bổ sung.

Nguyên tắc tương tự áp dụng cho inventory, fixed assets và bank: nếu object migration tạo bút toán/số dư GL, phải loại phần tổng tương ứng khỏi GL load riêng. Trial balance 350/350 là control tổng cuối cùng sau khi mỗi số dư chỉ được ghi nhận một lần.

### 10.4. Phân biệt số dư tổng với khả năng vận hành

Nạp tổng AR 130 triệu không đủ để chạy aging, collection và customer statement. Nạp tổng inventory 60 triệu không đủ để biết 100 chiếc đang ở vị trí nào. Nạp net book value 90 mà không có gross cost/accumulated depreciation sẽ làm thiếu thông tin phục vụ khấu hao và asset reporting.

## 11. Thiết kế migration AR và AP

### 11.1. AR-01 và AR-02

| Source item | Customer | Target BP | Amount | Due date | Status at snapshot |
|---|---|---|---:|---|---|
| AR-01 | A-09 | BP-A | 80 | 25/09/2026 | Overdue |
| AR-02 | B-09 | BP-B | 50 | 12/10/2026 | Not due |

Các trường cần chuyển ngoài amount:

- Document/source reference.
- Company/legal entity và reconciliation account.
- Document date, posting date, baseline date và due date.
- Currency, tax và payment term.
- Payment block, dispute/collection status.
- Clearing/partial payment nếu có.
- Source key và migration run ID.

### 11.2. AP-01

AP-01 có giá trị 70 triệu, gắn BP-C và chưa thanh toán. Cần giữ supplier invoice reference, due date/payment term, currency, payment block, withholding tax nếu có và trạng thái open. Không suy ra ngày đến hạn khi dữ kiện chưa được cung cấp; trường này phải lấy từ nguồn chuẩn trước khi load.

### 11.3. AR/AP reconciliation

Đối soát theo từng item:

- Số lượng source item và target item.
- Source key ↔ target document ↔ partner.
- Amount/currency.
- Due date/payment status.
- Reconciliation account.
- Duplicate/missing/rejected.

Sau đó đối chiếu tổng AR 130 và AP 70 với GL control account. Đối với CT09, BP-A phải có 80 và BP-B phải có 50; BP-C có AP 70. Không chấp nhận chỉ vì tổng phải thu 130 và tổng phải trả 70 khớp.

## 12. Thiết kế migration tồn kho ST-01

ST-01 có 100 chiếc, giá trị 60 triệu, tương đương 600.000 đồng/chiếc. Vị trí đích đúng là PL1/K01/M01/L01.

### 12.1. Các thuộc tính phải chuyển

- Material/item ID và target material.
- Plant: PL1.
- Storage location/bin: K01/M01/L01 theo cấu trúc được định nghĩa.
- Base UoM và conversion.
- Quantity: 100.
- Unit value và total value.
- Stock type/status.
- Batch/serial/ownership nếu áp dụng.
- Valuation area/class và price control.
- Source reference và migration run ID.

### 12.2. Kiểm tra số lượng và giá trị

\[
100\text{ chiếc}\times600.000\text{ VND}=60.000.000\text{ VND}
\]

Kiểm tra riêng:

- Quantity theo item/location/status = 100.
- Unit value theo phương án định giá = 600.000 đồng.
- Total value = 60 triệu đồng.
- Inventory subledger khớp GL inventory account.

Không bù một location thừa với location thiếu để kết luận tổng quantity đúng. Không bù một vật tư thiếu với vật tư khác thừa để kết luận tổng value đúng.

### 12.3. Kiểm soát tồn kho trùng

Nếu inventory opening load tạo posting vào GL inventory account, không nạp lại 60 triệu vào GL opening riêng. Nếu công cụ nạp chỉ tạo quantity mà không tạo value/posting, cần xác định phương án định giá và bút toán mở được Finance phê duyệt.

## 13. Thiết kế migration tài sản FA-01

FA-01 chuyển sang TS-01 với:

| Thành phần | Triệu VND |
|---|---:|
| Gross acquisition cost | 120 |
| Accumulated depreciation | 30 |
| Net book value | 90 |

### 13.1. Thuộc tính cần có

- Asset ID/class và target asset.
- Acquisition/capitalization date.
- Gross cost và accumulated depreciation.
- Net book value được tính/đối chiếu.
- Useful life, depreciation key và start date.
- Cost center, location và legal entity.
- Depreciation area/ledger nếu áp dụng.
- Source reference và migration run ID.

### 13.2. Kiểm tra

- Gross cost target = 120.
- Accumulated depreciation target = 30.
- NBV target = 90.
- Asset subledger khớp các tài khoản asset cost và accumulated depreciation.
- Không có posting bổ sung 90 làm tăng nguyên giá hoặc ghi trùng NBV.

### 13.3. Không chỉ nạp một số net

Nếu chỉ đưa 90 vào asset register, hệ thống có thể thiếu cơ sở tính khấu hao, lịch sử nguyên giá và báo cáo hao mòn. Phải nạp đúng cấu trúc được thiết kế cho hệ thống đích và xác nhận với Asset Accountant/Finance.

## 14. Thiết kế migration tiền gửi BK-01

BK-01 có số dư 40 triệu tại NH-01 và đã đối chiếu sao kê.

### 14.1. Thuộc tính cần chuyển

- Target bank account/house bank.
- Company và currency.
- Opening book balance.
- Statement reference/date và trạng thái đối chiếu.
- Outstanding items nếu có, với từng reference.
- GL cash account và clearing account.
- Source reference, snapshot time và migration run ID.

### 14.2. Kiểm tra

- Số dư sổ sách tại snapshot = 40 triệu.
- Số dư đã đối chiếu khớp sao kê theo bằng chứng nguồn.
- Không đưa giao dịch sau 20:00 vào opening snapshot.
- Outstanding transfer/check không bị nhập vừa trong opening balance vừa như statement item.
- Bank subledger/cash management khớp GL.

Không tạo journal để ép số dư bằng sao kê khi chưa xác định khoản chênh lệch.

## 15. Thiết kế migration run và lineage

### 15.1. Run control

Mỗi lần nạp cần có:

- Migration run ID và phương án/công cụ thực hiện.
- Snapshot timestamp và timezone.
- Source extract/file version/hash.
- Mapping và transformation version.
- Target tenant/environment.
- Object và record range.
- Người thực hiện, người kiểm tra và approver.
- Start/end time.
- Input, success, reject, skipped và unknown count.
- Amount/quantity control totals.
- Target document references.
- Reconciliation report và decision.

Không dùng lại run ID cho lượt thử khác. Không gộp log R1 và R2 thành một báo cáo thành công duy nhất.

### 15.2. Staging và reject handling

Trước khi ghi vào ERP:

1. Kiểm tra required field.
2. Kiểm tra source/target key và collision.
3. Kiểm tra master dependency.
4. Kiểm tra currency, date, UoM và status.
5. Kiểm tra amount/quantity và control totals.
6. Tách record lỗi vào reject/quarantine với reason code.
7. Chỉ release record đạt validation.

Reject phải truy ngược được tới source row. Không loại record khỏi file rồi chỉ lưu tổng số lỗi.

### 15.3. Xử lý partial success

Phân loại rõ:

- Success: đã tạo target record/document.
- Rejected: bị từ chối và chưa tạo kết quả hợp lệ.
- Pending: đang chờ xử lý.
- Unknown: chưa xác định đã commit hay chưa.
- Skipped: được loại theo rule có ghi nhận.

Không retry record Success. Với Unknown, tra cứu target trước. Với Rejected, sửa nguyên nhân rồi chỉ nạp lại record đủ điều kiện.

### 15.4. Bảo vệ tính idempotent

Giữ source key/business key ổn định cho cùng một ý định giao dịch. Trước retry/reprocess, tra cứu target theo source reference, partner, document key và run lineage. Nếu ứng dụng có idempotency key, dùng đúng theo contract; không tự tạo key mới để né duplicate.

## 16. Validation trước khi load

### 16.1. Validation cấp record

- Required field đầy đủ.
- Source key duy nhất.
- Target key hợp lệ.
- Master object đã tồn tại.
- Currency và UoM hợp lệ.
- Ngày và kỳ đúng.
- Amount/quantity trong giới hạn hợp lý.
- Status phù hợp với migration scope.

### 16.2. Validation cấp đối tượng

- Mỗi customer/supplier mapping đúng một target BP.
- Mỗi open item có đúng một partner và một document reference.
- Inventory record có đúng material, plant, location và stock type.
- Asset record có gross/accumulated depreciation/NBV nhất quán.
- Bank record có đúng account và currency.

### 16.3. Validation cấp tổng

| Nhóm | Control total nguồn |
|---|---:|
| AR | 130 triệu |
| AP | 70 triệu |
| Inventory | 100 chiếc / 60 triệu |
| Fixed asset | Gross 120 / Accumulated depreciation 30 / NBV 90 |
| Bank | 40 triệu |
| Trial balance | Nợ 350 / Có 350 triệu |

Control total tổng không thay thế validation record-level và key-level.

### 16.4. Go/no-go trước load

Chỉ bắt đầu load khi:

- Snapshot và nguồn chuẩn đã được owner ký.
- Mapping/version được duyệt.
- Collision/duplicate check pass.
- Master dependency sẵn sàng.
- Target environment và configuration đúng.
- Load order và recovery method rõ.
- Người thực hiện/checker/approver sẵn sàng.
- Có control totals và reconciliation criteria.

## 17. Runbook thực hiện migration

### 17.1. Pha A — Freeze và chụp nguồn

- Xác nhận cửa sổ cutover.
- Khóa giao dịch nguồn theo phạm vi.
- Dừng scheduler, batch và interface có thể tạo thay đổi.
- Ghi nhận giao dịch đang chạy/pending.
- Chụp snapshot lúc 20:00 ngày 30/09/2026.
- Lưu file version/hash, số lượng, số tiền và quantity.
- Xác nhận backup/restore point.

### 17.2. Pha B — Chuẩn hóa và chuẩn bị đích

- Chuẩn hóa dữ liệu có kiểm soát.
- Kiểm tra collision A-09/B-09 và các khóa tương tự.
- Nạp/kiểm tra master data và cấu hình.
- Kiểm tra GL accounts, reconciliation accounts, currency, UoM và valuation.
- Kiểm tra target tenant và quyền thực hiện.
- Phê duyệt mapping và load plan.

### 17.3. Pha C — Nạp theo dependency

- Nạp master BP/material/asset/bank theo dependency.
- Nạp inventory, fixed asset và open items theo phương án được duyệt.
- Nạp bank opening.
- Nạp GL balance còn lại, loại trừ phần đã sinh từ subledger/object migration.
- Lưu run ID, document ID, reject list và control totals.

### 17.4. Pha D — Đối soát và xử lý lỗi

- So sánh từng source key với target key.
- Đối chiếu AR/AP theo partner, document, due date và account.
- Đối chiếu stock theo item/location/quantity/value.
- Đối chiếu asset gross/depreciation/NBV.
- Đối chiếu bank với sao kê.
- Đối chiếu subledger với GL và trial balance.
- Dừng sign-off nếu có sai khóa, sai số lượng hoặc sai tiền.

### 17.5. Pha E — Chốt và ký

- Xác nhận không có duplicate/missing/unknown record trọng yếu.
- Xác nhận reject đã được xử lý hoặc có quyết định rõ.
- Lấy Finance, Warehouse và Operations sign-off.
- Steering Committee/authorized authority quyết định GO/HOLD/NO-GO.
- Lưu decision log, run logs và reconciliation evidence.

## 18. Thiết kế reconciliation nhiều lớp

### 18.1. Công thức cơ bản

\[
\text{Variance}=\text{Target}-\text{Source}
\]

\[
\text{Count Variance}=\text{Target Record Count}-\text{Source Record Count}
\]

\[
\text{Quantity Variance}=\text{Target Quantity}-\text{Source Quantity}
\]

Mỗi phép so sánh phải cùng snapshot, currency, UoM, scope và trạng thái nghiệp vụ. Không so số liệu tại hai thời điểm khác nhau mà không bridge delta.

### 18.2. Sáu lớp đối soát

1. **File/run level:** input count, hash, success/reject/pending/unknown.
2. **Record level:** từng source key có target record đúng một lần.
3. **Object level:** partner, material, asset, bank account và thuộc tính.
4. **Subledger level:** AR/AP/inventory/fixed asset.
5. **GL level:** account, company, ledger, currency và dimensions.
6. **Business/report level:** aging, stock availability, asset register, bank reconciliation và báo cáo quản trị.

Một lớp đạt không có nghĩa các lớp còn lại đạt.

### 18.3. Tiêu chí pass

- Không có sai lệch khóa nghiệp vụ.
- Không có sai lệch số lượng hoặc tiền trên khoản mở trong phạm vi bài.
- Không có record duplicate hoặc missing.
- Không có unknown transaction chưa được phân loại.
- Subledger khớp GL.
- Tổng trial balance Nợ/Có bằng 350/350 triệu.
- Từng đối tượng có owner ký xác nhận.

## 19. Đối soát chi tiết CT09

### 19.1. AR

| Source item | Target BP đúng | Source amount | Target amount cần đạt | Due/status |
|---|---|---:|---:|---|
| AR-01 | BP-A | 80 | 80 | 25/09; overdue |
| AR-02 | BP-B | 50 | 50 | 12/10; not due |
| **Tổng** | | **130** | **130** | |

Đối chiếu source key, partner, document, amount, due date và account. BP-A phải có 80; BP-B phải có 50. Một hoán đổi 30 triệu giữa hai partner vẫn giữ tổng 130 nhưng phải fail.

### 19.2. AP

| Source item | Target BP | Amount | Status |
|---|---|---:|---|
| AP-01 | BP-C | 70 | Unpaid/open |

Kiểm tra supplier invoice reference, partner, amount, currency, due/payment attributes theo source và trạng thái chưa thanh toán. Không tự tạo due date khi dữ liệu nguồn chưa cung cấp.

### 19.3. Inventory

| Source item | Target location | Quantity | Total value |
|---|---|---:|---:|
| ST-01 | PL1/K01/M01/L01 | 100 chiếc | 60 triệu |

Kiểm tra location, item, stock status, UoM, quantity và value riêng. Giá trị 60 triệu tương ứng 100 chiếc × 600.000 đồng.

### 19.4. Fixed asset

| Asset | Gross cost | Accumulated depreciation | NBV |
|---|---:|---:|---:|
| FA-01 / TS-01 | 120 | 30 | 90 |

Kiểm tra asset register và GL cost/depreciation accounts. Không ghi thêm 90 triệu vào GL khi gross và accumulated depreciation đã được ghi.

### 19.5. Bank

| Source | Target | Balance |
|---|---|---:|
| BK-01 | NH-01 | 40 triệu |

Đối chiếu statement reference, ngày snapshot và cash GL. Outstanding item nếu có phải được liệt kê riêng; không đưa vào cả opening balance và statement transaction.

### 19.6. Trial balance tổng

Sau khi các object/subledger migration được ghi nhận đúng một lần, đối chiếu:

- Debit: AR 130 + Inventory 60 + Asset gross 120 + Bank 40 = 350.
- Credit: Accumulated depreciation 30 + AP 70 + Equity 250 = 350.

Kết quả 350/350 là kiểm tra cuối cấp tổng. Nếu partner-level, item-level hoặc asset detail sai thì vẫn không được ký.

## 20. R1: tái hiện lỗi hoán đổi mapping khách hàng

### 20.1. Lỗi

Trong lượt R1, bước chuẩn hóa rút hai mã khách A-09 và B-09 thành cùng khóa 09. Bảng mapping được sửa tay nhưng ghép nhầm:

- AR-01 (80 triệu, A-09, quá hạn) sang BP-B.
- AR-02 (50 triệu, B-09, chưa đến hạn) sang BP-A.

### 20.2. Kết quả R1

| Đối tác | Nguồn đúng | R1 thực tế | Variance (đích − nguồn) |
|---|---:|---:|---:|
| BP-A | 80 | 50 | **−30** |
| BP-B | 50 | 80 | **+30** |
| **Tổng** | **130** | **130** | **0** |

R1 vẫn có hai khoản phải thu, tổng AR 130 triệu và trial balance cân. Tuy nhiên khoản quá hạn của A-09 bị gắn nhầm BP-B. Đây là sai lệch khóa nghiệp vụ nghiêm trọng; không được bù trừ hai variance trái dấu hoặc chấp nhận chỉ vì tổng đúng.

### 20.3. Phân tích nguyên nhân

- Bước chuẩn hóa đã loại bỏ phần phân biệt giữa A-09 và B-09.
- Mapping thủ công không kiểm tra uniqueness sau transform.
- Đối soát chỉ nhìn tổng AR/GL sẽ không phát hiện partner swap.
- Kiểm soát thiếu chiều partner/document/due date.

Nguyên nhân cần được xác minh bằng mapping version, source/target record và log R1. Không kết luận chỉ dựa vào triệu chứng.

### 20.4. Containment và bằng chứng

1. Giữ nguyên R1 log và run ID.
2. Đánh dấu hai dòng sai; ghi source key, target key sai/đúng và variance.
3. Dừng sign-off và không mở giao dịch thật dựa trên R1.
4. Lưu reconciliation theo partner/document/due date/account.
5. Sửa mapping và bổ sung collision check.
6. Dùng reset/reversal hợp lệ trong môi trường thử trước R2.
7. Xác nhận target sạch và không còn hai khoản R1.

Không xóa R1 hoặc sửa log sau khi đã phát hiện lỗi.

## 21. R2: sửa mapping và chạy lại có kiểm soát

### 21.1. Điều kiện trước R2

- Giữ nguyên source snapshot, file/hash và đầu vào của R1.
- Sửa mapping để A-09 → BP-A và B-09 → BP-B.
- Chạy collision/uniqueness check trên toàn bộ tập customer key sau transform.
- Xác nhận BP-A và BP-B tồn tại, đúng loại và đủ trường bắt buộc.
- Xác nhận target test đã được reset/reverse hợp lệ, không còn hai open item R1.
- Tạo run ID mới cho R2; không dùng lại run ID R1.
- Người sửa mapping và người kiểm tra phải được phân tách theo kiểm soát dự án.

### 21.2. Kết quả phải đạt

| Source item | Source customer | Target BP | Amount | Due/status |
|---|---|---|---:|---|
| AR-01 | A-09 | BP-A | 80 | 25/09/2026; overdue |
| AR-02 | B-09 | BP-B | 50 | 12/10/2026; not due |

R2 phải có đúng một target record cho mỗi source key. Đối chiếu theo partner, document, due date và account; không chỉ kiểm tra tổng AR 130.

### 21.3. Kiểm tra khả năng tái lập

Chạy lại cùng đầu vào sau khi mapping đã sửa phải cho cùng kết quả đúng và không tạo thêm dòng thứ hai. Lưu:

- Source extract/version/hash.
- Mapping version trước và sau sửa.
- R1/R2 run ID.
- Reset/reversal reference.
- Target document IDs.
- Record-level reconciliation.
- Người thực hiện, checker và timestamp.

Không nạp chồng dữ liệu R1 lên target. Nếu target đã được chuyển đổi chính thức, sử dụng correction/reversal được hỗ trợ và phê duyệt; không chạy lại Migration Cockpit để ghi lại toàn bộ dữ liệu.

## 22. Nhánh kiểm thử âm: BP-B thiếu trường bắt buộc

### 22.1. Mục tiêu

Tạo một nhánh thử riêng bằng cách cố ý bỏ trường bắt buộc của BP-B. Mục tiêu là xác nhận validation và thứ tự dependency hoạt động đúng, không phải đưa dữ liệu thiếu vào target.

### 22.2. Kết quả mong đợi

- BP-B bị từ chối với reason chỉ rõ trường bắt buộc bị thiếu.
- AR-02 phụ thuộc BP-B không được gán sang BP-A hoặc partner khác.
- Nếu master BP-B chưa hợp lệ, AR-02 phải được giữ/reject theo dependency rule.
- AR-01/BP-A vẫn được xử lý độc lập nếu dependency của nó đạt.
- Reject log lưu source key, object, run ID và reason.
- Không có target open item hợp lệ giả cho AR-02.

### 22.3. Thứ tự tải lại

1. Bổ sung trường bắt buộc của BP-B từ nguồn chuẩn và được Data Owner xác nhận.
2. Validate lại BP-B và tạo version/run evidence cho nhánh sửa.
3. Nạp hoặc cập nhật master BP-B theo thủ tục được hỗ trợ.
4. Xác minh BP-B đã tồn tại và hợp lệ trên target.
5. Chỉ sau đó mới reprocess AR-02/BP-B.
6. Đối chiếu partner, document, amount, due date và account.
7. Đóng reject khi có target record đúng và không duplicate.

Không replay toàn bộ batch R2 để xử lý một master record bị thiếu trường. Không trộn nhánh negative test với kết quả R2 chuẩn; dùng run ID và log riêng.

## 23. Kiểm tra thu tiền 20 triệu trên bản sao sau R2

Trong một bản sao sau R2, thực hiện giao dịch thử thu 20 triệu cho AR-01:

| Đối tượng | Trước giao dịch thử | Sau giao dịch thử |
|---|---:|---:|
| AR-01 / BP-A | 80 | **60** |
| AR-02 / BP-B | 50 | **50** |
| Tiền gửi NH-01 | 40 | **60** |

Kiểm tra:

- AR-01 giảm từ 80 xuống 60 triệu.
- AR-02/BP-B vẫn còn 50 triệu.
- Tiền gửi tăng từ 40 lên 60 triệu.
- Khoản quá hạn vẫn thuộc BP-A.
- Có reference liên kết giao dịch thu, chứng từ AR và tiền gửi.
- Không có interface hoặc queue gửi lại cùng giao dịch.

Đây là giao dịch kiểm tra sau R2 trên bản sao riêng. Phải loại giao dịch thử khỏi biên bản số dư tại thời điểm snapshot 20:00 ngày 30/09/2026. Không cộng giao dịch thử ngược vào opening balance ban đầu.

## 24. Đồng hồ cutover và thời điểm rollback cuối

### 24.1. Timeline diễn tập

| Giờ Việt Nam | Hoạt động | Bằng chứng |
|---|---|---|
| 20:00–20:30 | Khóa giao dịch, dừng tác vụ/giao diện, chụp số dư nguồn và xác nhận bản phục hồi | Freeze confirmation, snapshot, job/interface status, restore point |
| 20:30–21:40 | Chuẩn hóa khóa, nạp master data, số dư và khoản mở theo dependency | Run ID, mapping version, load/reject log |
| 21:40–22:10 | Đối chiếu R1, phát hiện hai khóa khách hàng bị hoán đổi | Reconciliation report, BP-A/B variance, defect/decision log |
| 22:10 | Ước lượng sửa và chạy R2 mất 40 phút; kiểm chứng thêm 20 phút | Estimate, resource confirmation, revised timeline |
| 00:00 ngày 01/10 | Hạn đưa hệ thống đã xác minh trở lại phục vụ | Go/no-go decision, service readiness |

### 24.2. Tính latest rollback start

Khôi phục cần:

- Restore: 45 phút.
- Verification: 15 phút.
- Safety buffer: 15 phút.
- Tổng: **75 phút**.

Hạn mở lại hệ thống là 00:00 ngày 01/10:

\[
\text{Latest Rollback Start}=00{:}00-75\text{ phút}=22{:}45
\]

Nếu tiếp tục theo ước lượng lúc 22:10, R2 cần 40 phút và kiểm chứng 20 phút, chỉ có thể xác nhận lúc **23:10**. Khi đó đã qua mốc 22:45, không còn đủ 75 phút cho restore, verification và buffer trước 00:00.

### 24.3. Quyết định tại 22:10

Tại 22:10:

- R1 có lỗi hoán đổi hai khách hàng.
- Chủ nghiệp vụ không ký số liệu R1.
- Trưởng vận hành xác nhận không còn đủ cửa sổ dự phòng nếu tiếp tục theo ước lượng R2 23:10.
- Ban chỉ đạo quyết định **hoãn (NO-GO/POSTPONE)**.
- Bắt đầu khôi phục trước hoặc tại 22:45; không chờ tới 23:10 mới quyết định.

Đây không phải risk acceptance cho dữ liệu sai. Đây là quyết định dừng lượt R1 để bảo toàn khả năng phục hồi và tổ chức một lần diễn tập độc lập.

## 25. Lần diễn tập độc lập tiếp theo

Trong lần diễn tập độc lập tiếp theo, R2 đúng khóa và giao dịch thử hoàn tất trước **22:35**. Đây là lượt riêng, cần run ID, config/mapping version và nhật ký riêng; không gộp với lượt R1 đã bị hoãn.

Chỉ được xem xét phê duyệt khi đồng thời xác nhận:

1. AR/AP/open items đúng partner, document, due date, amount và account.
2. Trial balance đúng 350/350 triệu và không double count.
3. Inventory đúng 100 chiếc, đúng PL1/K01/M01/L01 và giá trị 60 triệu.
4. Fixed asset đúng gross 120, accumulated depreciation 30 và NBV 90.
5. Bank balance 40 triệu khớp sao kê tại snapshot.
6. Production access và service account đúng scope.
7. Endpoint/connectivity/authentication sẵn sàng.
8. Interface, queue, scheduler và retry/idempotency được kiểm tra.
9. Recovery/rollback window còn đáp ứng kế hoạch.
10. Finance, Warehouse, Operations và process owner ký phần thuộc trách nhiệm.
11. Nhân sự trực và escalation contact sẵn sàng.

R2 đúng khóa trước 22:35 là điều kiện cần, chưa tự động là quyết định GO. Nếu quyền, kết nối, recovery hoặc nhân sự chưa sẵn sàng thì vẫn giữ Hold.

## 26. Giao dịch ngoại tuyến OFF-09

OFF-09 phát sinh lúc **21:55** trong cửa sổ cutover, sau snapshot 20:00.

### 26.1. Cách ghi nhận

- Ghi OFF-09 vào offline transaction register.
- Lưu thời điểm 21:55, người tạo, chứng từ/reference, giá trị và trạng thái.
- Không cộng OFF-09 vào snapshot nguồn lúc 20:00.
- Khi chọn hệ thống tiếp tục phục vụ, chỉ định đúng một system of record.
- Trước khi nhập, tra cứu reference để xác nhận chưa được ghi nhận trên hệ thống được chọn.
- Nhập đúng một lần sau khi hệ thống mở lại.
- Lưu target document ID, người nhập, thời điểm và kết quả đối chiếu.
- Kiểm tra interface/queue không gửi lại giao dịch lần thứ hai.

### 26.2. Chọn nơi nhập

- Nếu rollback và hệ thống cũ tiếp tục phục vụ, nhập OFF-09 trên hệ thống cũ sau khi mở lại.
- Nếu go-live ERP mới được phê duyệt, nhập OFF-09 trên ERP mới sau khi mở lại.

Không nhập cùng giao dịch vào cả hai hệ thống. Không coi việc ghi OFF-09 vào offline register là bằng chứng giao dịch đã được post.

## 27. Phân công và sign-off

### 27.1. Trách nhiệm theo domain

| Vai trò | Trách nhiệm | Bằng chứng ký |
|---|---|---|
| Data Migration Lead | Mapping, transformation, load run và lineage | Mapping version, run log, reject report |
| Data Owner | Xác nhận source key, master và thuộc tính dữ liệu | Data quality/mapping approval |
| Trưởng tài chính | Đối chiếu AR/AP, GL và trial balance | AR/AP reconciliation, TB và GL report |
| Trưởng kho | Xác nhận quantity, location và value | Inventory reconciliation/stock report |
| Asset Accountant/Finance | Xác nhận gross cost, depreciation và NBV | Asset register và GL reconciliation |
| Treasury/Bank Owner | Xác nhận bank opening | Bank reconciliation và statement reference |
| Trưởng vận hành | Xác nhận timeline, restore, verification và staffing | Recovery estimate, roster và readiness |
| Integration/IT Owner | Xác nhận interface, endpoint, queue và access | Technical readiness và integration log |
| Process Owner | Xác nhận quy trình và khoản mở trong phạm vi | Business acceptance |
| Steering Committee/Authorized Authority | Quyết định cuối GO/HOLD/NO-GO | Decision record |

### 27.2. Nguyên tắc ký

- Trưởng tài chính ký đối chiếu công nợ và sổ cái.
- Trưởng kho ký lượng và giá trị tồn.
- Trưởng vận hành xác nhận thời gian cùng khả năng phục hồi.
- Owner chuyên môn ký phần dữ liệu/quy trình thuộc trách nhiệm.
- Ban chỉ đạo ký quyết định cuối.

Không yêu cầu một chữ ký thay thế tất cả xác nhận chuyên môn. Người thực hiện migration không tự thay thế người kiểm tra độc lập.

### 27.3. Điều kiện không ký

Không ký khi:

- Có sai khóa, số lượng hoặc tiền trên khoản mở.
- Có record duplicate, missing hoặc unknown chưa được giải quyết.
- BP-A/B bị hoán đổi hoặc partner-level reconciliation không đạt.
- Trial balance chỉ cân do ghi trùng số dư tổng.
- Inventory đúng tổng value nhưng sai item/location/quantity.
- Asset NBV bị ghi thêm ngoài gross/depreciation.
- Bank opening chưa có bằng chứng đối chiếu.
- Access, connectivity, recovery hoặc staffing chưa sẵn sàng.

## 28. Hồ sơ và audit trail của migration

### 28.1. Bằng chứng bắt buộc

- Source snapshot, timestamp và timezone.
- File name/version/hash hoặc source extract reference.
- Source/target key mapping và version.
- Transformation rule và collision report.
- Migration run ID, tool/method và target environment.
- Input/success/reject/skipped/pending/unknown counts.
- Control totals theo currency, quantity, partner và object.
- Target document IDs và source references.
- R1/R2 logs và reset/reversal evidence.
- Reconciliation report trước/sau.
- Người thực hiện, checker, approver và timestamp.
- Business sign-off và Steering decision.

### 28.2. Phân biệt ba loại bằng chứng

1. **Technical log:** chứng minh công cụ, mapping, job, interface và thao tác đã chạy như thế nào.
2. **Business reconciliation:** chứng minh partner, chứng từ, số lượng, giá trị và số dư đúng.
3. **Project decision record:** chứng minh ai quyết định GO/HOLD/NO-GO, dựa trên evidence nào và lúc nào.

Một log migration xanh không thay thế chữ ký Finance/Warehouse. Một bảng trial balance cân không thay thế open-item reconciliation.

### 28.3. Không sửa/xóa lịch sử

Giữ R1 kể cả khi R2 đã đúng. Mọi sửa mapping, reset, reversal hoặc reprocess phải có reference. Không ghi đè file đầu vào hoặc thay log cũ bằng báo cáo tổng hợp mới.

## 29. Mẫu Migration Reconciliation Record

~~~text
MIGRATION RECONCILIATION RECORD

Project / Company:
Snapshot date/time/timezone:
Source system:
Target system / Tenant:
Migration method:
Run ID:
Source file/version/hash:
Mapping version:

OBJECT
Object type:
Source key range:
Target key range:
Source count:
Target count:
Success / Rejected / Skipped / Pending / Unknown:
Source amount / quantity:
Target amount / quantity:
Variance:

KEY-LEVEL CHECK
Source key:
Source business object:
Target key:
Target document ID:
Partner / Item / Asset / Bank:
Due date / Status / Location:
Expected result:
Actual result:

CONTROL TOTALS
AR:
AP:
Inventory quantity/value:
Fixed asset gross/depreciation/NBV:
Bank:
Trial balance debit/credit:

EXCEPTIONS
Reject/duplicate/unknown IDs:
Root cause:
Correction/reversal reference:
R1/R2 or reprocess run ID:

SIGN-OFF
Prepared by:
Checked by:
Finance:
Warehouse:
Operations:
Data Owner:
Decision authority:
Date/time:
~~~

## 30. Mẫu Mapping Exception và Run Decision

### 30.1. Mapping exception

| Trường | Nội dung |
|---|---|
| Exception ID | Mã duy nhất |
| Source key | Khóa nguồn |
| Normalized key | Khóa sau chuẩn hóa |
| Target key expected | Khóa đích đúng |
| Target key actual | Khóa đích thực tế |
| Collision/duplicate | Có/không và phạm vi |
| Impact | Object, amount, quantity và process |
| Root cause | Nguyên nhân đã xác minh |
| Corrective action | Sửa mapping/record |
| Retest | Kết quả chạy lại |
| Owner/checker | Người sửa và người kiểm tra |
| Approval/status | Phê duyệt và trạng thái |

### 30.2. Migration run decision

~~~text
MIGRATION RUN DECISION
Run ID:
Snapshot:
Mapping/config version:
Load object:
Source/target count:
Control totals:
Reject/unknown/duplicate:
Record-level reconciliation:
Subledger-to-GL reconciliation:
Critical variance:

Decision:
[CONTINUE / HOLD / RESET-REVERSE / REPROCESS / NO-GO]

Reason:
Recovery/next action:
Owner:
Checker:
Approver:
Timestamp:
Evidence references:
~~~

## 31. Ma trận kiểm thử case study

| Test ID | Kịch bản | Kết quả mong đợi |
|---|---|---|
| MIG-01 | Snapshot lấy khác thời điểm hoặc timezone | Chặn so sánh; thống nhất cut-off |
| MIG-02 | Source key bị trùng | Reject trước load |
| MIG-03 | A-09 và B-09 cùng chuẩn hóa thành 09 | Collision detected; không load mapping lỗi |
| MIG-04 | AR-01 map sang BP-B | Partner-level reconciliation fail |
| MIG-05 | Tổng AR đúng 130 nhưng BP-A/B sai | Không sign-off |
| MIG-06 | AR-02 due date/status bị đổi | Record-level check fail |
| MIG-07 | AP-01 chưa thanh toán nhưng target closed | AP reconciliation fail |
| MIG-08 | BP-B thiếu trường bắt buộc | BP-B bị reject; dependent AR-02 không map sang partner khác |
| MIG-09 | Reprocess AR-02 trước khi BP-B hợp lệ | Dependency gate chặn |
| MIG-10 | Nạp lại BP-B sau khi bổ sung trường | Master pass, sau đó mới reprocess AR-02 |
| MIG-11 | Open item tạo control balance và GL tổng được nạp lại | Double count detected |
| MIG-12 | ST-01 quantity 100 nhưng location sai | Location-level reconciliation fail |
| MIG-13 | ST-01 quantity đúng nhưng value không phải 60 triệu | Inventory value check fail |
| MIG-14 | FA-01 chỉ có NBV 90, thiếu gross/depreciation | Asset migration incomplete |
| MIG-15 | FA-01 gross 120/depreciation 30 và cộng thêm NBV 90 | Double count detected |
| MIG-16 | BK-01 có 40 nhưng statement evidence thiếu | Bank sign-off pending |
| MIG-17 | Trial balance Nợ/Có không phải 350/350 | Chặn sign-off |
| MIG-18 | Trial balance 350/350 nhưng open item sai partner | Chặn sign-off |
| MIG-19 | R1 target còn record cũ trước R2 | Reset/reversal chưa đạt; không load chồng |
| MIG-20 | R2 tạo hai target record cho một source key | Idempotency/duplicate check fail |
| MIG-21 | R2 đúng AR-01 80/BP-A và AR-02 50/BP-B | Partner/document/due date reconciliation pass |
| MIG-22 | Thu thử 20 triệu sau R2 | BP-A 60, BP-B 50, bank 60 trên bản sao |
| MIG-23 | Giao dịch thu thử cộng vào snapshot 20:00 | Snapshot reconciliation fail |
| MIG-24 | R2 ước tính verify 23:10 nhưng latest rollback start 22:45 | NO-GO/postpone |
| MIG-25 | Đợi tới 23:10 mới quyết định rollback | Recovery window breach |
| MIG-26 | R2 independent rehearsal hoàn tất trước 22:35 | Tiếp tục đánh giá các readiness gate còn lại |
| MIG-27 | OFF-09 được cộng vào snapshot 20:00 | Snapshot/delta control fail |
| MIG-28 | OFF-09 nhập trên cả hệ thống cũ và mới | Duplicate detected; chỉ một system of record |
| MIG-29 | OFF-09 nhập sau reopen nhưng không có document reference | Chưa đóng offline register |
| MIG-30 | Finance/Warehouse/Operations chưa ký nhưng Steering được yêu cầu GO | Hold; thiếu domain sign-off |
| MIG-31 | Migration tool log pass nhưng business reconciliation fail | Không sign-off |
| MIG-32 | R1 log bị ghi đè sau R2 | Audit trail fail |

## 32. Bài tập thực hành

### Đề bài

Sử dụng toàn bộ dữ liệu CT09:

1. Lập migration scope cho AR, AP, inventory, fixed asset, bank và GL.
2. Tính tổng Nợ/Có và giải thích cách xử lý FA-01.
3. Đề xuất load sequence có dependency và chỉ ra các master cần sẵn sàng.
4. Thiết kế mapping AR-01/AR-02 và nêu kiểm tra để ngăn collision.
5. Giải thích vì sao không nạp riêng AR 130/AP 70 vào GL nếu open item migration đã tạo control balance.
6. Tính variance R1 của BP-A và BP-B; giải thích vì sao R1 phải fail dù tổng AR đúng.
7. Mô tả cách giữ log, reset/reversal và chạy R2 không nạp chồng.
8. Thiết kế nhánh thử BP-B thiếu trường bắt buộc và thứ tự tải lại BP-B/AR-02.
9. Tính số dư sau giao dịch thu thử 20 triệu và xác định vì sao không đưa vào snapshot.
10. Tính latest rollback start; đưa ra quyết định tại 22:10 khi R2 dự kiến verify lúc 23:10.
11. Nêu điều kiện của lần diễn tập độc lập hoàn tất trước 22:35.
12. Xử lý OFF-09 phát sinh lúc 21:55.
13. Xác định người ký từng phần và bộ evidence cần lưu.

### Gợi ý tự đối chiếu

1. Scope gồm master dependencies, GL, AR/AP open items, stock, asset và bank opening.
2. Nợ = 130 + 60 + 120 + 40 = **350 triệu**. Có = 30 + 70 + 250 = **350 triệu**. FA-01: gross 120 − accumulated depreciation 30 = NBV 90; không cộng thêm 90 vào GL.
3. Cấu hình/GL/master BP/material/asset/bank trước các object phụ thuộc; sau đó nạp open items/stock/assets/bank và phần GL còn lại theo thiết kế đã phê duyệt.
4. AR-01 → A-09 → BP-A = 80, due 25/09, overdue. AR-02 → B-09 → BP-B = 50, due 12/10, not due. Kiểm tra uniqueness sau transform và giữ source lineage.
5. Open item load đã sinh control account balance thì nạp thêm tổng GL sẽ ghi trùng. Tổng 350/350 chỉ đạt khi từng số dư được ghi nhận đúng một lần.
6. BP-A: 50 − 80 = **−30 triệu**. BP-B: 80 − 50 = **+30 triệu**. Sai partner và tuổi nợ nên R1 fail dù tổng 130.
7. Giữ R1, đánh dấu hai dòng sai, sửa mapping, reset/reversal hợp lệ trong môi trường thử, xác nhận target sạch và chạy R2 với run ID riêng. Không chạy Migration Cockpit để nạp chồng lên hệ thống đã chuyển đổi.
8. BP-B thiếu trường thì BP-B bị reject; AR-02 phụ thuộc phải giữ/reject, không đổi partner. Sửa master BP-B, validate/nạp BP-B, xác nhận target rồi mới reprocess AR-02.
9. AR-01/BP-A = **60 triệu**; AR-02/BP-B = **50 triệu**; bank = **60 triệu**. Đây là giao dịch thử sau snapshot trên bản sao.
10. Restore 45 + verification 15 + buffer 15 = **75 phút**. 00:00 − 75 phút = **22:45**. Tại 22:10 quyết định NO-GO/postpone; không chờ 23:10.
11. R2 đúng khóa và giao dịch thử hoàn tất trước 22:35; đồng thời số dư, quyền, kết nối, recovery và nhân sự trực phải được xác nhận.
12. Ghi OFF-09 vào offline register, không cộng snapshot 20:00; chọn một system of record, tra chưa ghi, nhập đúng một lần sau reopen và lưu document ID.
13. Finance ký AR/AP/GL; Warehouse ký lượng/giá trị; Operations xác nhận thời gian/khả năng phục hồi; Steering ký quyết định cuối. Lưu snapshot, mapping, run ID, key variance, logs, reconciliation, actor/checker và decision record.

## 33. Checklist nghiệm thu migration CT09

- [ ] Snapshot nguồn 20:00 ngày 30/09/2026 và timezone được xác nhận.
- [ ] Source file/version/hash và run ID được lưu.
- [ ] Mapping A-09 → BP-A và B-09 → BP-B đúng, không collision.
- [ ] AR-01 80 triệu, due 25/09, overdue thuộc BP-A.
- [ ] AR-02 50 triệu, due 12/10, not due thuộc BP-B.
- [ ] AP-01 70 triệu thuộc BP-C, trạng thái chưa thanh toán.
- [ ] ST-01 100 chiếc, đúng PL1/K01/M01/L01, value 60 triệu.
- [ ] FA-01 gross 120, depreciation 30, NBV 90, không double count.
- [ ] BK-01 40 triệu khớp sao kê.
- [ ] Trial balance Nợ/Có 350/350.
- [ ] Open item/subledger không bị nạp trùng với GL control balance.
- [ ] Record-level, object-level, subledger-level và GL reconciliation đạt.
- [ ] Reject/unknown/duplicate được phân loại và có owner.
- [ ] R1 log được giữ nguyên; sai lệch BP-A/B được ghi nhận.
- [ ] Target R1 được reset/reverse hợp lệ trước R2 trong môi trường thử.
- [ ] R2 có đúng một dòng cho mỗi source key.
- [ ] Nhánh BP-B thiếu trường bắt buộc có run ID riêng và thứ tự reload đúng.
- [ ] Giao dịch thu thử 20 triệu được loại khỏi snapshot 20:00.
- [ ] Rollback latest start 22:45 được dùng trong decision.
- [ ] Diễn tập độc lập hoàn tất trước 22:35 và đủ readiness gates.
- [ ] OFF-09 không nằm trong snapshot và được nhập đúng một lần sau reopen.
- [ ] Finance, Warehouse và Operations ký phần chuyên môn.
- [ ] Steering/authorized authority ký quyết định cuối.
- [ ] Run logs, mapping, reconciliation, approvals và decision record được lưu.

**Điểm cốt lõi:** Migration chỉ đạt khi dữ liệu đúng ở cấp khóa và đối tượng, subledger khớp GL, tổng trial balance cân và toàn bộ giao dịch có thể truy vết. R1 cho thấy tổng AR 130 triệu và trial balance 350/350 vẫn có thể che lỗi hoán đổi BP-A/B. Giữ log, sửa mapping, reset/reversal hợp lệ và chạy R2 có kiểm soát. Nếu R2 không thể được xác minh trước mốc rollback 22:45, quyết định đúng là hoãn. Giao dịch OFF-09 phải được nhập đúng một lần vào hệ thống được chọn sau khi mở lại, tách khỏi snapshot 20:00.
