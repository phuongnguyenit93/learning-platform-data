# Đối soát lại sau delta load và trước quyết định go-live

## 1. Mục tiêu và bối cảnh

Trong triển khai ERP, lần nạp dữ liệu ban đầu thường diễn ra trước cutover. Từ thời điểm trích xuất đến thời điểm chính thức ngừng hệ thống cũ, dữ liệu nguồn vẫn có thể phát sinh giao dịch hoặc thay đổi. **Delta load** là lần chuyển phần dữ liệu thay đổi kể từ snapshot hoặc watermark đã thống nhất. Sau delta load, đội dự án phải đối soát lại dữ liệu đích với trạng thái nguồn tại mốc cut-off, xác nhận các giao dịch mới và thay đổi đã được xử lý đúng, sau đó mới trình quyết định go-live.

Đối soát sau delta load không chỉ kiểm tra tổng số dòng hoặc tổng số tiền. Hai khoản phải thu có thể bị hoán đổi khách hàng nhưng tổng công nợ vẫn bằng nhau; một tài sản có thể bị ghi nhận hai lần trong khi trial balance vẫn cân; một giao dịch offline có thể bị nhập vào cả snapshot và hàng đợi sau cutover. Vì vậy, cần đối chiếu ở nhiều cấp: khóa định danh, đối tượng nghiệp vụ, chứng từ, số lượng, giá trị, ngày đến hạn, tài khoản, quan hệ tham chiếu, quyền, giao diện và khả năng phục hồi.

Bài học thuộc chương **Đối soát dữ liệu** của dịch vụ **ERP_IMPLEMENTATION**. Dịch vụ bao gồm lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống. Do đó, đối soát sau delta load phải kết nối nghiệp vụ, kế toán, kho, dữ liệu chủ, tích hợp, kiểm soát truy cập, quản trị cutover và quyết định của ban chỉ đạo.

Sau bài học, người học có thể:

- Phân biệt baseline load, delta load, snapshot, watermark và giao dịch phát sinh sau cut-off.
- Thiết kế đối soát theo khóa nguồn/đích, đối tượng, chứng từ, số lượng, giá trị và tài khoản.
- Phát hiện trường hợp tổng số dư vẫn cân nhưng khóa đối tượng hoặc thuộc tính nghiệp vụ bị ghép sai.
- Kiểm soát việc nạp lại, reset/reverse trong môi trường thử và tính idempotent của lần chạy lại.
- Xử lý trường bắt buộc thiếu, thứ tự nạp phụ thuộc và các giao dịch ngoại tuyến.
- Tính cửa sổ quyết định go-live và thời điểm phải bắt đầu rollback.
- Lập bằng chứng, phân công ký xác nhận và đưa ra go/no-go có căn cứ.

**Phạm vi:** bài tập trung vào đối soát sau delta load và trước quyết định go-live. Các số liệu trong tình huống CD-09 là dữ liệu diễn tập giả định, đơn vị triệu đồng, doanh nghiệp dùng VND và giờ Việt Nam. Phương pháp hạch toán, tolerance và điều kiện phê duyệt thực tế phải theo thiết kế migration, chart of accounts, chính sách kế toán và thẩm quyền của doanh nghiệp.

## 2. Các khái niệm cần thống nhất

| Khái niệm | Ý nghĩa | Bằng chứng cần lưu |
|---|---|---|
| **Baseline load** | Lần nạp dữ liệu nền từ snapshot nguồn đã chốt | Snapshot ID, thời điểm, batch ID, log và control totals |
| **Delta load** | Nạp phần thay đổi sau baseline đến cut-off/watermark | Delta range, watermark trước/sau, event ID và batch log |
| **Cut-off** | Mốc xác định giao dịch thuộc hệ thống/kỳ nào | Ngày giờ, múi giờ, quyết định freeze |
| **Snapshot** | Ảnh chụp dữ liệu tại một thời điểm xác định | Source extract, timestamp, số lượng và giá trị kiểm soát |
| **Watermark** | Điểm đánh dấu đến đâu dữ liệu đã được trích/nạp | Last ID, timestamp hoặc sequence theo interface |
| **Control total** | Tổng số lượng/giá trị dùng để kiểm soát tính đầy đủ | Count, debit/credit, quantity, amount theo phạm vi |
| **Crosswalk** | Bảng ánh xạ khóa nguồn sang khóa đích | Source key, target key, rule, version và approval |
| **Reconciliation** | So sánh độc lập giữa nguồn, đích và bằng chứng nghiệp vụ | Báo cáo chênh lệch, disposition và sign-off |
| **Go-live** | Quyết định mở hệ thống mới cho giao dịch thực tế | Go/no-go record, điều kiện và người phê duyệt |
| **Rollback** | Khôi phục trạng thái trước cutover theo kế hoạch | Recovery log, kiểm chứng và quyết định |
| **Post-cutover transaction** | Giao dịch phát sinh sau mốc snapshot/cut-off | Queue riêng, thời điểm, actor và chứng từ |

Phải phân biệt **delta load** với việc nạp lại toàn bộ dữ liệu. Delta chỉ bao gồm thay đổi thuộc khoảng thời gian và phạm vi đã định nghĩa. Nếu một bản ghi đã được nạp thành công trong baseline, không đưa lại như bản ghi mới chỉ vì chạy lại job hoặc file nguồn chứa toàn bộ dữ liệu.

Cũng phải phân biệt **reconciliation** với việc kiểm tra trial balance cân. Trial balance cân là một điều kiện cần của kế toán tổng hợp, nhưng không chứng minh các khoản mở được gắn đúng khách hàng/nhà cung cấp, đúng chứng từ hoặc đúng hạn thanh toán.

## 3. Mô hình đối soát sau baseline và delta load

### 3.1. Luồng tổng quát

~~~text
Legacy source / source applications
              |
              v
       Freeze + snapshot
              |
              v
    Baseline load to target
              |
              v
   Delta capture to cut-off
              |
              v
      Delta load to target
              |
              v
   Reconcile source vs target
              |
       +------+------+
       |             |
       v             v
    PASS          MISMATCH
       |             |
       v             v
 Validate access,  Classify error,
 interfaces,       preserve evidence,
 recovery, staff   correct mapping/data
       |             |
       v             v
 Go / No-go       Reset/reverse safely
                     |
                     v
                 Rerun + reconcile
~~~

### 3.2. Các lớp đối soát

1. **Định danh:** source key có map đúng target key không?
2. **Số lượng:** có thiếu, thừa, trùng hoặc bị loại ngoài dự kiến không?
3. **Giá trị:** số tiền, số lượng tồn, nguyên giá, hao mòn và số dư có đúng không?
4. **Nội dung nghiệp vụ:** đối tác, chứng từ, hạn thanh toán, loại giao dịch và trạng thái có đúng không?
5. **Kế toán:** subledger, tài khoản đối chiếu và GL có khớp không?
6. **Quan hệ:** dòng mở liên kết đúng business partner, tài khoản, site, kho và chứng từ không?
7. **Thời gian:** giao dịch có nằm đúng phía cut-off và kỳ kế toán không?
8. **Kỹ thuật:** event, interface, job, batch và log có hoàn tất không?
9. **Kiểm soát:** quyền, phân tách nhiệm vụ và phê duyệt có đúng không?
10. **Khả năng vận hành:** phục hồi, kết nối, nhân sự trực và quy trình xử lý ngoại lệ có sẵn sàng không?

Một lớp đạt không thay thế lớp khác. Ví dụ tổng AR đúng không chứng minh khách hàng đúng; API trả thành công không chứng minh chứng từ đã được post; dữ liệu nạp đủ không chứng minh người dùng có quyền đúng.

## 4. Chuẩn bị baseline, delta và mốc cut-off

### 4.1. Xác định khoảng dữ liệu

Mỗi đợt cần xác định:
- Source system và entity.
- Baseline snapshot ID và timestamp.
- Delta start/end hoặc watermark.
- Cut-off timestamp và múi giờ.
- Cách nhận diện create/update/delete.
- Cách xử lý event đến muộn.
- Các trạng thái được phép nạp.
- Quy tắc loại bản ghi test, cancelled hoặc duplicate.
- Người sở hữu nguồn và người phê duyệt extract.

Nếu dùng timestamp, cần xác định timezone và độ chính xác. Nếu dùng sequence/event ID, cần xác định cách xử lý event đến sai thứ tự hoặc bị retry. Không kết hợp watermark từ nhiều nguồn như thể chúng có cùng đồng hồ.

### 4.2. Chốt thời điểm và freeze

Tại cut-off cần:
- Khóa hoặc kiểm soát giao dịch nguồn theo kế hoạch.
- Dừng scheduled jobs và interface có thể thay đổi dữ liệu.
- Xác nhận queue đang chạy, pending và failed.
- Chụp snapshot cuối và lưu control totals.
- Xác nhận bản phục hồi/backup có thể dùng.
- Ghi lại các giao dịch được phép phát sinh trong cửa sổ chuyển đổi.
- Chỉ định người có quyền cho phép mở lại giao dịch.

Freeze không nhất thiết dừng hoạt động vật lý. Nếu kho hoặc đơn vị vận hành phải làm việc ngoại tuyến, giao dịch cần mã riêng, timestamp, actor và chứng từ; sau đó được nhập đúng một lần vào hệ thống được chọn.

### 4.3. Delta phải có quy tắc riêng cho từng loại thay đổi

| Loại thay đổi | Cách xử lý cần định nghĩa |
|---|---|
| New record | Nạp bản ghi mới sau khi kiểm tra khóa và dependency |
| Update | Cập nhật đúng target record, lưu before/after và ngày hiệu lực |
| Delete/cancel | Dùng trạng thái/đánh dấu phù hợp, không xóa lịch sử tùy tiện |
| Status change | Map trạng thái theo business meaning, không chỉ thay tên |
| Relationship change | Cập nhật quan hệ đúng đối tượng và kiểm tra tham chiếu |
| Late event | Phân loại theo thời điểm nghiệp vụ và cut-off |
| Duplicate/retry | Tra transaction ID/idempotency key trước khi tạo lại |
| Out-of-scope | Ghi disposition, lý do và approval |

### 4.4. Không trộn hai phương án công cụ và nhật ký

Nếu diễn tập hoặc triển khai có hai phương án migration, mỗi phương án phải có công cụ, batch ID và nhật ký riêng để phân biệt kết quả. Không nạp lại bằng Migration Cockpit vào chính hệ thống đã vừa được chuyển đổi. Việc sửa lỗi phải theo thủ tục reset, reverse hoặc phục hồi được thiết kế cho môi trường đó; không tạo một lần load chồng lên dữ liệu đã tồn tại rồi hy vọng hệ thống tự loại trùng.

## 5. Xác định control totals trước khi chạy

### 5.1. Control totals theo domain

| Domain | Control total tối thiểu | Đối soát chi tiết |
|---|---|---|
| AR | Tổng số khoản mở và tổng tiền theo currency | Customer, invoice, due date, overdue status, reconciliation account |
| AP | Tổng số khoản mở và tổng tiền theo currency | Supplier, invoice, due date, payment block, account |
| Inventory | Tổng quantity và value theo site/warehouse/UOM | Item, plant, storage location, batch/serial, stock status |
| Fixed assets | Gross cost, accumulated depreciation, net book value | Asset ID, class, acquisition date, useful life, depreciation area |
| Bank/cash | Số dư theo bank account/currency | Bank account, statement reference, value date |
| GL | Debit, credit và ending balance theo account/entity/currency | Account, period, ledger, posting status |
| Master data | Count theo trạng thái và domain | Unique ID, duplicate, required field, relationship |
| Integration | Message count và trạng thái | Event ID, source/target reference, retry/dead-letter |

### 5.2. Control totals không đủ để phát hiện sai khóa

Một tổng tiền đúng có thể che giấu:
- Hai khoản phải thu bị hoán đổi khách hàng.
- Hai invoice bị gắn sai supplier.
- Hàng tồn kho được gán nhầm warehouse nhưng tổng giá trị không đổi.
- Tài sản được gắn sai asset ID nhưng nguyên giá tổng vẫn khớp.
- Một giao dịch thiếu và một giao dịch trùng có cùng giá trị.

Do đó, phải đối chiếu theo **business key và thuộc tính nhận diện** bên cạnh tổng tiền. Với khoản mở, tối thiểu cần đối chiếu đối tác, số chứng từ, hạn thanh toán, currency, số tiền và tài khoản liên quan.

### 5.3. Quy ước dấu và sai lệch

Phải công bố công thức trước khi đọc báo cáo. Trong bài này:

\[
\text{Variance} = \text{Target} - \text{Source}
\]

- Variance âm: target thấp hơn source.
- Variance dương: target cao hơn source.
- Zero: khớp theo tiêu chí đang đo.

Không đổi quy ước giữa các sheet hoặc báo cáo. Nếu báo cáo hiển thị absolute variance, vẫn phải giữ cột signed variance để biết hướng lệch.

## 6. Thứ tự nạp và dependency

### 6.1. Nạp theo quan hệ phụ thuộc

Thứ tự tổng quát thường gồm:
1. Legal entity, company code và tổ chức.
2. Chart of accounts, currency, tax và reference data.
3. Business partner/customer/supplier và các quan hệ liên quan.
4. Material, warehouse, asset master và các danh mục phụ thuộc.
5. Các điều khoản, trạng thái, hierarchy và mapping.
6. Opening balances và open items theo thiết kế.
7. Giao dịch delta và các đối tượng tham chiếu.
8. Integration crosswalk, queue và trạng thái consumer.
9. Báo cáo kiểm soát và reconciliation.

Thứ tự thực tế phải theo dependency graph của giải pháp ERP. Không nạp một open item trước khi business partner, account và các reference bắt buộc tồn tại. Không để một bản ghi bị reject vì thiếu parent rồi nạp các bản ghi con như thể đã thành công.

### 6.2. Kiểm thử trường bắt buộc và thứ tự tải

Tạo một nhánh thử riêng để cố ý bỏ trường bắt buộc của BP-B. Kết quả mong đợi:
- Bản ghi BP-B bị từ chối tại bước validation phù hợp.
- Lỗi chỉ rõ field và lý do, có source key và batch reference.
- Không tạo một BP-B thiếu dữ liệu ở target.
- Không nạp open item AR-02 vào một business partner không hợp lệ.
- Các bản ghi không phụ thuộc vẫn có thể được xử lý theo thiết kế; bản ghi phụ thuộc phải chờ.
- Sau khi bổ sung dữ liệu, chạy lại đúng phần lỗi với idempotency và reconciliation.
- Nhật ký nhánh test được tách khỏi lần chạy chính.

Không tự điền trường bắt buộc bằng suy đoán để vượt qua lỗi. Việc reject đúng và có thể truy vết là kết quả kiểm thử đạt.

## 7. Đối soát khoản phải thu và phải trả theo từng chứng từ

### 7.1. Các trường cần so sánh

Với mỗi open item:
- Source key và target business partner.
- Company/legal entity.
- Customer/supplier ID.
- Document number và fiscal year.
- Document type và posting date.
- Due date và baseline date nếu có.
- Currency, original amount và open amount.
- Tax/discount/payment terms khi thuộc phạm vi.
- Reconciliation account.
- Payment block/collection status.
- Clearing status và clearing document.
- Aging/overdue classification.

### 7.2. Vì sao phải giữ hạn thanh toán?

Một khoản AR có thể đúng số tiền nhưng sai due date hoặc sai customer. Khi đó:
- Aging report sai.
- Collection worklist giao nhầm người.
- Dự báo dòng tiền sai.
- Dunning/reminder có thể gửi nhầm.
- Đối chiếu lịch sử với khách hàng bị lỗi.

Đối soát phải kiểm tra cả số tiền và thuộc tính quyết định hành động nghiệp vụ. Với AP, sai supplier hoặc due date có thể ảnh hưởng payment proposal, payment block và lịch thanh toán.

### 7.3. Đối chiếu subledger với GL

Nếu nạp từng open item tạo số dư tự động vào reconciliation account, không nạp thêm tổng số dư GL tương ứng lần nữa. Chọn một cơ chế ghi nhận rõ ràng:
- Open item migration tạo subledger và bút toán liên quan theo thiết kế; hoặc
- Opening balance được ghi theo cách khác và subledger được nạp bằng phương thức đã kiểm soát.

Không cộng cả hai cơ chế cho cùng một khoản. Sau load, đối chiếu tổng AR/AP subledger theo tài khoản, pháp nhân và currency với GL.

## 8. Đối soát tồn kho, tài sản và tiền

### 8.1. Inventory

Đối chiếu:
- Item/material ID.
- Plant/site, storage location/bin.
- Quantity, UOM và conversion.
- Stock type: unrestricted, quality, blocked, consignment nếu có.
- Batch/serial.
- Unit value và total value.
- Ownership/valuation area nếu áp dụng.

Tổng quantity có thể đúng nhưng hàng nằm sai kho, sai trạng thái quality hoặc sai lot. Vì vậy, đối soát phải xuống cấp đối tượng và vị trí cần thiết cho vận hành.

### 8.2. Fixed assets

Phân biệt:
- Gross acquisition cost.
- Accumulated depreciation.
- Net book value.
- Asset ID/class.
- Depreciation area/book.
- Acquisition date và useful life.
- Depreciation key/status.

Nếu bảng nguồn trình bày net book value để người đọc hiểu giá trị còn lại, không được cộng nó thêm lần nữa vào GL khi gross cost và accumulated depreciation đã được ghi. Đối soát asset subledger và GL theo cấu trúc tài khoản thực tế.

### 8.3. Bank/cash

Đối chiếu:
- Bank account ID.
- Currency.
- Statement/bank reference.
- Statement date/value date.
- Opening balance.
- Reconciliation status.
- Outstanding items nếu có.

Một số dư ngân hàng khớp số tổng nhưng gắn sai tài khoản vẫn là lỗi nghiêm trọng. Dùng sao kê hoặc bằng chứng đối chiếu đã được phê duyệt, không chỉ dựa trên số liệu extract.

## 9. Tình huống CD-09: dữ liệu và mốc kiểm soát

### 9.1. Phạm vi diễn tập

Công ty CT09 dùng VND, giờ Việt Nam. Nguồn được chốt lúc **20:00 ngày 30/09/2026**. Đích là môi trường thử có thể đặt lại. Các số tiền trong bảng tính bằng **triệu đồng**, trừ khi ghi rõ đơn vị khác.

| Khóa nguồn | Khóa đích đúng | Loại | Giá trị | Dữ kiện kiểm tra |
|---|---|---|---:|---|
| AR-01 | BP-A | Phải thu | 80 | Khách A-09, hạn 25/09, đã quá hạn |
| AR-02 | BP-B | Phải thu | 50 | Khách B-09, hạn 12/10, chưa đến hạn |
| AP-01 | BP-C | Phải trả | 70 | Chưa thanh toán |
| ST-01 | PL1/K01/M01/L01 | Tồn kho | 60 | 100 chiếc × 600.000 đồng |
| FA-01 | TS-01 | Tài sản | 90 | Nguyên giá 120, hao mòn lũy kế 30 |
| BK-01 | NH-01 | Tiền gửi | 40 | Số dư đã đối chiếu sao kê |

Khóa đích phải được giữ đúng như bảng. Không suy diễn ý nghĩa từng thành phần trong PL1/K01/M01/L01 nếu mapping specification chưa định nghĩa; dùng nguyên chuỗi làm khóa vị trí đích trong bài thử.

### 9.2. Kiểm tra trial balance

Bên Nợ:
- Phải thu: 80 + 50 = 130.
- Tồn kho: 60.
- Nguyên giá tài sản: 120.
- Tiền gửi: 40.
- **Tổng Nợ = 130 + 60 + 120 + 40 = 350.**

Bên Có:
- Hao mòn lũy kế: 30.
- Phải trả: 70.
- Vốn: 250.
- **Tổng Có = 30 + 70 + 250 = 350.**

Trial balance cân: **Nợ 350 = Có 350**.

Giá trị còn lại của tài sản là 120 − 30 = **90 triệu đồng**. Con số 90 trong dòng tài sản là giá trị còn lại để trình bày, không ghi thêm 90 vào sổ cái khi nguyên giá 120 và hao mòn 30 đã được phản ánh. Nếu open item hoặc subledger đã tự tạo số dư tài khoản đối chiếu, không nạp thêm số dư tổng tương ứng lần nữa.

### 9.3. Các control totals ban đầu

| Domain | Số lượng/giá trị kỳ vọng |
|---|---|
| AR | 2 khoản, tổng 130 |
| AP | 1 khoản, tổng 70 |
| Inventory | 100 chiếc, giá trị 60 |
| Fixed asset | Gross 120, accumulated depreciation 30, net 90 |
| Bank | Số dư 40 |
| GL | Debit 350, credit 350 |

Đây là tổng kiểm soát cấp cao. Còn phải đối chiếu từng khoản AR/AP với đối tác, chứng từ, hạn thanh toán và tài khoản.

## 10. Tái hiện lỗi R1: tổng đúng nhưng ghép sai khóa khách hàng

### 10.1. Mapping sai

Ở lượt R1, bước chuẩn hóa sai đã rút hai mã khách A-09 và B-09 thành cùng khóa 09. Bảng ánh xạ bị sửa tay và ghép nhầm:

| Source open item | Customer nguồn | Target BP thực tế ở R1 | Giá trị | Target đúng |
|---|---|---|---:|---|
| AR-01 | A-09 | BP-B | 80 | BP-A |
| AR-02 | B-09 | BP-A | 50 | BP-B |

R1 vẫn có hai khoản phải thu và tổng AR vẫn là 130. Trial balance cũng có thể vẫn cân vì tổng tiền không đổi. Tuy nhiên, từng khoản bị gắn sai business partner.

### 10.2. Sai lệch theo đối tác

Quy ước: Variance = Target − Source.

| Đối tác đích | Số đúng theo nguồn | R1 thực tế | Variance |
|---|---:|---:|---:|
| BP-A | 80 | 50 | **-30** |
| BP-B | 50 | 80 | **+30** |
| **Tổng** | **130** | **130** | **0** |

- BP-A âm 30: target thiếu 30 so với nguồn.
- BP-B dương 30: target thừa 30 so với nguồn.
- Tổng chênh lệch bằng 0 nhưng hai khoản đã bị hoán đổi.

Khoản AR-01 quá hạn từ ngày 25/09 bị gắn nhầm sang BP-B; AR-02 chưa đến hạn 12/10 bị gắn nhầm sang BP-A. Vì vậy, báo cáo aging và hoạt động thu hồi công nợ sẽ sai dù tổng AR đúng.

### 10.3. Kết luận đối soát R1

R1 **không đạt**. Không được chấp nhận với lý do trial balance cân hoặc tổng AR bằng 130. Điều kiện bắt buộc là:
- AR-01 phải gắn BP-A, đúng số tiền 80 và hạn 25/09.
- AR-02 phải gắn BP-B, đúng số tiền 50 và hạn 12/10.
- Không lệch khóa, số lượng hoặc tiền trên bất kỳ open item nào trong bài thử.
- Các thuộc tính đối tác, chứng từ, hạn thanh toán và tài khoản phải khớp.

## 11. Sửa lỗi, giữ nhật ký R1 và chạy R2 an toàn

### 11.1. Bảo toàn bằng chứng R1

Giữ nguyên:
- Run ID/batch ID R1.
- Snapshot nguồn và timestamp.
- Bảng mapping sai đã sử dụng.
- Hai dòng sai và target BP thực tế.
- Báo cáo variance theo đối tác.
- Người thực hiện, người kiểm tra và thời điểm phát hiện.
- Quyết định xử lý và tham chiếu ticket/incident.

Không sửa đè log R1 để làm cho báo cáo lịch sử trông như đã đúng. Đánh dấu hai dòng sai, lưu bằng chứng và liên kết đến mapping đã sửa.

### 11.2. Reset hoặc reverse trong môi trường thử

Trước R2:
1. Dừng job và xác nhận không còn batch R1 đang chạy.
2. Xác định chính xác các đối tượng do R1 tạo.
3. Dùng thủ tục reset hoặc đảo hợp lệ của môi trường thử.
4. Xác nhận dữ liệu R1 đã được xử lý theo đúng cách, không còn side effect chưa rõ.
5. Kiểm tra số dư/trạng thái nền trước khi chạy lại.
6. Giữ log reset/reverse liên kết với R1.
7. Xác nhận môi trường đã sẵn sàng cho R2.

Không nạp chồng hai khoản AR mới lên hai khoản R1. Không xóa trực tiếp dữ liệu đích hoặc sửa database để che kết quả sai. Phương pháp reset/reverse phải đúng công cụ và thiết kế của môi trường thử.

### 11.3. Sửa mapping và kiểm soát R2

Bảng ánh xạ đã sửa phải xác định:
- A-09 → BP-A.
- B-09 → BP-B.
- AR-01 → BP-A.
- AR-02 → BP-B.

Kiểm tra uniqueness trong đúng namespace; không rút cả hai mã về hậu tố 09 làm business key. Nếu cần normalized search key, nó chỉ dùng để tìm candidate và phải giữ mã gốc cùng namespace.

Chạy lại cùng đầu vào R2 phải tạo **đúng một dòng cho từng source key**. Đây là kiểm tra idempotency: chạy lại cùng batch/input không tạo thêm open item hoặc số dư. Log R2 phải ghi mapping version đã sửa, batch ID, target ID và kết quả validation.

### 11.4. Nhánh thử BP-B thiếu trường bắt buộc

Trong nhánh thử riêng:
- Bỏ một trường bắt buộc của BP-B.
- Kỳ vọng BP-B bị từ chối với lỗi cụ thể.
- Không tạo bản ghi thiếu field.
- Không nạp AR-02 phụ thuộc BP-B.
- Ghi nhận lỗi, source key, field, batch và trạng thái.
- Nạp các đối tượng không phụ thuộc theo thứ tự được thiết kế.
- Bổ sung field có căn cứ, sau đó chỉ chạy lại phần bị lỗi.
- Xác nhận không tạo trùng sau retry.

Nhánh thử này kiểm tra dependency và validation; không trộn kết quả với R2 chính thức. Không tự điền giá trị còn thiếu bằng suy đoán.

## 12. Đối soát sau R2 và giao dịch thử thu tiền

### 12.1. Kết quả R2 kỳ vọng

| Open item | Target BP | Giá trị | Due date | Trạng thái tại cut-off |
|---|---|---:|---|---|
| AR-01 | BP-A | 80 | 25/09/2026 | Quá hạn |
| AR-02 | BP-B | 50 | 12/10/2026 | Chưa đến hạn |
| AP-01 | BP-C | 70 | Theo dữ liệu nguồn | Chưa thanh toán |

Đối soát lại:
- BP-A = 80, không phải 50.
- BP-B = 50, không phải 80.
- Tổng AR = 130.
- AP BP-C = 70.
- ST-01 = 100 chiếc, 60 triệu, đúng vị trí đích.
- FA-01 = gross 120, accumulated depreciation 30, net 90.
- BK-01/NH-01 = 40.
- GL = Nợ 350, Có 350.

### 12.2. Thử thu 20 triệu từ AR-01 sau R2

Trong bản sao sau R2, thực hiện giao dịch thử thu **20 triệu đồng** cho AR-01:
- AR-01 ban đầu 80 tại BP-A.
- Thu 20, còn **60 tại BP-A**.
- AR-02 giữ nguyên **50 tại BP-B**.
- Tiền gửi tăng từ 40 lên **60**.

| Chỉ tiêu | Trước giao dịch thử | Sau thu 20 | Thay đổi |
|---|---:|---:|---:|
| AR tại BP-A (AR-01) | 80 | 60 | -20 |
| AR tại BP-B (AR-02) | 50 | 50 | 0 |
| Tổng AR | 130 | 110 | -20 |
| Tiền gửi NH-01 | 40 | 60 | +20 |

Giao dịch thử phải được gắn nhãn rõ là post-cutover/test transaction. **Không cộng giao dịch này vào biên bản số dư tại mốc chốt 20:00 ngày 30/09/2026.** Nếu cần kiểm tra opening balance, dùng snapshot cut-off trước giao dịch thử; nếu kiểm tra giao dịch sau mở hệ thống, dùng báo cáo movement riêng.

### 12.3. Đối chiếu cả đối tượng và bút toán

Kết quả thử thu tiền chỉ đạt khi:
- Receipt tham chiếu đúng AR-01.
- Customer BP-A đúng.
- Open amount giảm đúng 20.
- Bank NH-01 tăng đúng 20.
- Chứng từ thu và clearing reference tồn tại.
- AR-02 và BP-B không bị ảnh hưởng.
- Giao dịch có ngày/giờ sau cut-off và actor được phép.
- Không có lần ghi nhận thứ hai từ interface hoặc thao tác nhập lại.

## 13. Xử lý giao dịch ngoại tuyến OFF-09

OFF-09 phát sinh lúc **21:55**, sau snapshot 20:00 ngày 30/09/2026. Do đó:
- Không đưa OFF-09 vào ảnh chốt nguồn lúc 20:00.
- Lưu chứng từ, timestamp, người tạo và mã offline duy nhất.
- Xác định hệ thống nào được chọn để nhận giao dịch sau khi mở lại.
- Nhập OFF-09 đúng **một lần** trên hệ thống đã chọn.
- Kiểm tra duplicate theo offline ID và business reference.
- Ghi nhận ngày/giờ nghiệp vụ thực tế theo quy tắc, không sửa timestamp để ép vào snapshot.
- Đối soát sau mở lại để xác nhận transaction đã vào đúng hệ thống.
- Theo dõi đến khi hàng đợi, tác vụ nền và báo cáo liên quan ổn định.

Nếu có nhiều hệ thống từng có khả năng nhận giao dịch offline, phải khóa rõ hệ thống được chọn và xác nhận hệ thống còn lại không nhập lại. Không vừa nhập thủ công vừa để interface tự phát lại cùng giao dịch.

## 14. Timeline diễn tập CD-09

### 14.1. Đồng hồ và hoạt động

| Giờ Việt Nam | Mốc và bằng chứng |
|---|---|
| **20:00–20:30** | Khóa giao dịch, dừng tác vụ và giao diện, chụp số dư nguồn và xác nhận bản phục hồi |
| **20:30–21:40** | Chuẩn hóa khóa, nạp dữ liệu chủ, số dư và khoản mở theo thứ tự phụ thuộc của phương án thử |
| **21:40–22:10** | Đối chiếu R1, phát hiện hai khóa khách hàng bị hoán đổi |
| **22:10** | Ước lượng sửa và chạy R2: 40 phút; kiểm chứng lại: 20 phút |
| **22:45** | Mốc quyết định cuối để bắt đầu rollback nếu không thể đạt điều kiện go-live |
| **00:00 ngày 01/10** | Hạn đưa hệ thống đã xác minh trở lại phục vụ |

### 14.2. Tính cửa sổ rollback

Thời gian cần cho rollback:
- Khôi phục: 45 phút.
- Xác minh: 15 phút.
- Dự phòng: 15 phút.
- **Tổng: 75 phút.**

Hạn hệ thống phải trở lại phục vụ là 00:00 ngày 01/10. Vì vậy:

\[
00{:}00 - 75\text{ phút} = 22{:}45
\]

**22:45 là mốc bắt đầu rollback muộn nhất**, không phải thời điểm bắt đầu thảo luận xem có rollback hay không.

### 14.3. Vì sao không thể chờ R2 theo ước lượng ban đầu?

Phát hiện R1 kết thúc lúc 22:10. Nếu cần 40 phút sửa/chạy R2 và 20 phút kiểm chứng:
- R2 dự kiến hoàn tất lúc 22:50.
- Kiểm chứng hoàn tất lúc **23:10**.
- Từ 23:10 đến 00:00 chỉ còn 50 phút.
- Nhưng rollback cần 75 phút.

Vì vậy, tiếp tục theo ước lượng ban đầu làm mất cửa sổ rollback đầy đủ. Trong tình huống CD-09:
- Trưởng vận hành báo không còn đủ cửa sổ dự phòng.
- Chủ nghiệp vụ không ký số liệu R1.
- Ban chỉ đạo quyết định hoãn.
- Bắt đầu khôi phục trước hoặc tại 22:45.
- **Không chờ đến 23:10** mới quyết định.

Không được lấy áp lực deadline làm lý do bỏ qua sai lệch khóa hoặc ký xác nhận số liệu R1 chưa đạt.

## 15. Diễn tập độc lập tiếp theo và điều kiện go-live

Trong lần diễn tập độc lập tiếp theo:
- R2 có khóa đúng.
- Giao dịch thử hoàn tất trước **22:35**.
- Việc hoàn tất trước 22:35 là điều kiện thời gian trong kịch bản; vẫn phải xác nhận đủ các điều kiện nghiệp vụ và vận hành.

Chỉ phê duyệt go-live khi tất cả điều kiện trọng yếu được xác nhận:
1. Số dư và open items đúng theo đối tượng, chứng từ, hạn thanh toán và tài khoản.
2. Inventory, asset và bank balance khớp nguồn được phê duyệt.
3. Trial balance cân và subledger khớp GL.
4. Không có lệch khóa, số lượng hoặc tiền trên open items trong phạm vi bài thử.
5. Trường bắt buộc và dependency được kiểm tra; bản ghi thiếu bị reject đúng.
6. Không có duplicate sau retry hoặc rerun.
7. Phân quyền và SoD được xác minh theo actor thực tế.
8. Kết nối, interface, job nền và queue hoạt động.
9. Phương án phục hồi đã được xác nhận trong cửa sổ còn đủ thời gian.
10. Nhân sự trực, owner và escalation sẵn sàng.
11. OFF-09 và các giao dịch offline có hệ thống nhận duy nhất và kế hoạch đối soát.
12. Chủ nghiệp vụ, tài chính, kho và vận hành đã ký phần trách nhiệm của mình.

Go-live là quyết định có điều kiện, không phải kết quả mặc định của việc job chạy xong. Nếu một điều kiện critical không đạt hoặc chưa có người có thẩm quyền ký, trạng thái phải là no-go/defer theo governance của dự án.

## 16. Quy trình go/no-go và quyền quyết định

### 16.1. Trách nhiệm ký xác nhận

| Vai trò | Phạm vi xác nhận |
|---|---|
| Trưởng tài chính | Đối chiếu công nợ và sổ cái |
| Trưởng kho | Số lượng và giá trị tồn kho |
| Trưởng vận hành | Thời gian chuyển đổi và khả năng phục hồi |
| Data Migration Lead | Batch, mapping, log, exception và reconciliation evidence |
| Integration Owner | Interface, queue, watermark và trạng thái đồng bộ |
| Security/ERP Admin | Phân quyền, service account và SoD |
| Chủ nghiệp vụ | Dữ liệu và quy trình có thể vận hành |
| Ban chỉ đạo | Quyết định cuối cùng go/no-go/hoãn/rollback |

Không thay chữ ký nghiệp vụ bằng xác nhận kỹ thuật của đội migration. Người chịu trách nhiệm số liệu phải xác nhận dữ liệu thuộc phạm vi của họ.

### 16.2. Bằng chứng cho quyết định

Gói go/no-go nên bao gồm:
- Run ID, batch ID và snapshot ID.
- Thời điểm freeze, extract, delta load và reconcile.
- Mapping version và danh sách khóa nguồn/đích.
- Control totals trước/sau.
- Báo cáo variance theo domain và từng open item.
- Log R1, quyết định lỗi và log R2.
- Exception register và disposition.
- Kết quả kiểm thử quyền, interface và job nền.
- Kết quả thử phục hồi và thời gian thực tế.
- Danh sách người ký và quyết định.
- Kế hoạch theo dõi sau khi mở hệ thống.

### 16.3. Phân biệt ba loại hồ sơ

- **Biên bản quyết định dự án:** ghi nhận phương án, lý do, điều kiện, go/no-go và người có thẩm quyền.
- **Nhật ký kỹ thuật:** ghi run ID, batch, tool, log, lỗi, retry, reset/reverse và timestamp.
- **Xác nhận nghiệp vụ:** trưởng tài chính, trưởng kho, vận hành và chủ quy trình xác nhận số liệu/khả năng sử dụng.

Ba loại hồ sơ liên kết với nhau nhưng không thay thế nhau. Nhật ký kỹ thuật không tự tạo ra phê duyệt nghiệp vụ; biên bản quyết định không thay thế chi tiết log; chữ ký một domain không bao phủ domain khác.

## 17. Xử lý chênh lệch và nguyên tắc không thỏa hiệp

### 17.1. Phân loại sai lệch

| Loại | Ví dụ | Xử lý |
|---|---|---|
| Key mismatch | AR-01 sang BP-B | Chặn go-live, sửa crosswalk và chạy lại an toàn |
| Missing record | Thiếu AR-02 | Truy tìm source/delta, xác định dependency và nạp bổ sung |
| Duplicate | Một source key có hai target rows | Dừng, xác định batch tạo, reset/reverse hợp lệ và kiểm tra idempotency |
| Amount variance | Open amount khác source | Truy chứng từ, currency, rounding và posting |
| Attribute mismatch | Due date/customer/account sai | Sửa mapping hoặc transformation; kiểm tra aging/payment |
| Timing/cut-off | OFF-09 bị đưa vào snapshot 20:00 | Tách post-cutover transaction và sửa báo cáo cut-off |
| GL/subledger mismatch | Tổng AR khác control account | Kiểm tra đường tạo số dư, tránh nạp trùng |
| Permission issue | Người không có quyền có thể load/approve | Deny, sửa role và kiểm tra audit |
| Interface pending | Event đã gửi nhưng chưa được nhận/ghi | Tra status, retry có kiểm soát và reconcile |
| Recovery risk | Không đủ thời gian rollback | No-go/defer trước mốc quyết định |

### 17.2. Không dùng netting để che sai lệch

Hai sai lệch ngược dấu có thể triệt tiêu khi tổng hợp. Ví dụ BP-A -30 và BP-B +30 có tổng variance bằng 0. Không net các khoản này thành “không chênh lệch”. Báo cáo phải thể hiện:
- Signed variance theo từng đối tượng.
- Gross absolute variance.
- Tổng variance.
- Số lượng khóa sai.
- Số lượng bản ghi thiếu/trùng.
- Business impact.

### 17.3. Tolerance và lỗi zero-tolerance

Tolerance chỉ được áp dụng cho trường hợp đã định nghĩa, ví dụ rounding theo currency/precision hoặc chênh lệch định giá được phê duyệt. Không dùng tolerance để chấp nhận:
- Sai source/target key.
- Sai business partner hoặc pháp nhân.
- Duplicate open item.
- Sai lot/serial trọng yếu.
- Thiếu giao dịch hoặc trường bắt buộc.
- Giao dịch trái quyền.
- Mất audit hoặc không xác định được cut-off.

## 18. Runbook đối soát sau delta load

### 18.1. Trước khi chạy

- Xác nhận đúng môi trường, phương án và công cụ.
- Xác nhận snapshot, watermark, cut-off và timezone.
- Xác nhận source/target key namespace.
- Kiểm tra master/reference dependencies.
- Chốt control totals và tolerance.
- Xác nhận backup/recovery.
- Khóa các job hoặc interface không được phép chạy.
- Chỉ định người chạy, người kiểm tra và người phê duyệt.

### 18.2. Sau khi chạy delta

1. Lưu run/batch ID và tool log.
2. So sánh số record input, accepted, rejected, skipped và duplicate.
3. Đối chiếu crosswalk source key → target key.
4. Đối chiếu open item theo đối tác, chứng từ, hạn, currency và tài khoản.
5. Đối chiếu inventory theo item/site/location/lot/UOM.
6. Đối chiếu asset gross/accumulated depreciation/net.
7. Đối chiếu bank theo account và statement.
8. Đối chiếu subledger và GL.
9. Kiểm tra late event, offline transaction và queue.
10. Kiểm tra role, SoD, interface và background job.
11. Phân loại exception và xác định ảnh hưởng go-live.
12. Ký xác nhận theo domain.

### 18.3. Nếu phải sửa và chạy lại

- Giữ log lần chạy sai.
- Dừng job và xác định side effect.
- Không nạp chồng.
- Dùng reset/reverse/restore đã được thiết kế.
- Kiểm tra baseline của môi trường trước rerun.
- Sửa mapping/rule với version mới.
- Chạy lại trong batch có ID riêng.
- Kiểm tra idempotency và không duplicate.
- Đối soát lại toàn bộ phạm vi bị ảnh hưởng, không chỉ dòng vừa sửa.
- Lưu báo cáo before/after và approval.

## 19. KPI và giám sát sau khi mở hệ thống

| KPI | Cách đo | Mục tiêu/diễn giải |
|---|---|---|
| Key match rate | Số khóa nguồn map đúng / tổng khóa trong scope | 100% cho khóa trọng yếu trong phạm vi go-live |
| Open item exact match | Số khoản khớp đối tác/chứng từ/hạn/tiền / tổng khoản | Không chấp nhận sai khóa hoặc sai tiền trong bài thử |
| Count reconciliation | Target count so với source count theo disposition | Mọi chênh lệch phải có lý do |
| Value reconciliation | Target amount so với source amount | Sai lệch có phân loại và phê duyệt |
| Duplicate rate | Số source key có nhiều target rows | Không có duplicate chưa xử lý |
| Rejected record rate | Bản ghi bị từ chối / tổng đầu vào | Theo dõi theo nguyên nhân và severity |
| Delta latency | Thời gian từ event source đến target | Theo SLA interface |
| Interface backlog | Số event pending/retry/dead-letter | Có owner và thời hạn |
| Reconciliation issue aging | Tuổi chênh lệch chưa đóng | Không để issue critical tồn đọng |
| Recovery time | Thời gian phục hồi và xác minh | Không vượt cửa sổ cutover được duyệt |
| Access/SoD exception | Số vi phạm quyền hoặc xung đột | Mục tiêu không có unauthorized success |
| Post-go-live adjustment | Số/giá trị điều chỉnh liên quan migration | Theo dõi để đánh giá chất lượng chuyển đổi |

Không chỉ báo cáo một tỷ lệ tổng. Một key mismatch ở công nợ có thể quan trọng hơn hàng nghìn trường mô tả đúng/sai không ảnh hưởng giao dịch.

## 20. Bài tập thực hành CD-09

### 20.1. Đề bài

Dùng dữ kiện sau, đơn vị tiền là triệu đồng, giờ Việt Nam, công ty CT09 dùng VND. Snapshot nguồn được chốt lúc **20:00 ngày 30/09/2026**; đích là môi trường thử có thể đặt lại.

| Khóa nguồn | Khóa đích đúng | Loại | Giá trị | Dữ kiện |
|---|---|---|---:|---|
| AR-01 | BP-A | Phải thu | 80 | Khách A-09, hạn 25/09, quá hạn |
| AR-02 | BP-B | Phải thu | 50 | Khách B-09, hạn 12/10, chưa đến hạn |
| AP-01 | BP-C | Phải trả | 70 | Chưa thanh toán |
| ST-01 | PL1/K01/M01/L01 | Tồn kho | 60 | 100 chiếc × 600.000 đồng |
| FA-01 | TS-01 | Tài sản | 90 | Nguyên giá 120, hao mòn lũy kế 30 |
| BK-01 | NH-01 | Tiền gửi | 40 | Đã đối chiếu sao kê |

Trial balance nguồn:
- Nợ: phải thu 130, tồn kho 60, nguyên giá tài sản 120, tiền gửi 40.
- Có: hao mòn lũy kế 30, phải trả 70, vốn 250.
- Tổng Nợ và Có đều là 350.
- Giá trị còn lại của tài sản là 90; không ghi thêm 90 vào GL khi gross cost và accumulated depreciation đã được phản ánh.

Trong lượt R1, bước chuẩn hóa rút A-09 và B-09 về cùng khóa 09, sau đó mapping nhầm AR-01 sang BP-B và AR-02 sang BP-A. Tổng AR vẫn 130. Theo quy ước Target − Source, BP-A lệch -30, BP-B lệch +30.

Nhật ký R1 phải được giữ. Hai dòng sai được đánh dấu, mapping sửa và môi trường thử được reset hoặc reverse đúng cách trước R2. R2 phải tạo đúng một dòng cho từng source key. Trong nhánh thử riêng, bỏ trường bắt buộc của BP-B để kiểm tra reject và thứ tự tải. Sau R2, thử thu 20 từ AR-01: BP-A còn 60, BP-B còn 50, tiền gửi tăng từ 40 lên 60. Giao dịch thử không được cộng vào số dư tại cut-off 20:00.

Timeline:
- 20:00–20:30: khóa giao dịch, dừng tác vụ/interface, snapshot nguồn, xác nhận phục hồi.
- 20:30–21:40: chuẩn hóa khóa và nạp theo dependency.
- 21:40–22:10: đối soát R1, phát hiện hai khóa khách hàng hoán đổi.
- 22:10: ước lượng sửa và chạy R2 mất 40 phút, kiểm chứng mất 20 phút.
- 00:00 ngày 01/10: hạn đưa hệ thống đã xác minh trở lại phục vụ.
- Rollback: 45 phút khôi phục + 15 phút xác minh + 15 phút dự phòng.
- Mốc quyết định cuối: 22:45.
- Nếu tiếp tục ước lượng ban đầu, R2 chỉ xác nhận lúc 23:10. Trưởng vận hành báo không còn đủ cửa sổ dự phòng; chủ nghiệp vụ không ký R1; ban chỉ đạo quyết định hoãn và bắt đầu khôi phục trước hoặc tại 22:45.
- Lần diễn tập độc lập tiếp theo: R2 đúng khóa và giao dịch thử hoàn tất trước 22:35. Chỉ phê duyệt khi số dư, quyền, kết nối, phục hồi và nhân sự trực được xác nhận.
- OFF-09 phát sinh lúc 21:55 phải nhập đúng một lần trên hệ thống được chọn sau khi mở giao dịch; không cộng vào snapshot 20:00.

**Yêu cầu:**
1. Tính trial balance và giải thích cách xử lý giá trị tài sản 90.
2. Lập báo cáo variance R1 theo từng business partner.
3. Nêu vì sao tổng AR và trial balance cân vẫn không đủ điều kiện go-live.
4. Đề xuất thủ tục giữ log, reset/reverse và rerun R2.
5. Xác định expected result của nhánh BP-B thiếu trường bắt buộc.
6. Tính kết quả giao dịch thử thu 20 và phân biệt với opening balance.
7. Tính mốc rollback muộn nhất và quyết định trong timeline đầu.
8. Nêu cách xử lý OFF-09 và bộ bằng chứng cần ký.

### 20.2. Phần tự đối chiếu

**Trial balance:** Nợ = 130 + 60 + 120 + 40 = **350**. Có = 30 + 70 + 250 = **350**. Net book value = 120 − 30 = **90**; đây là giá trị còn lại, không phải khoản GL bổ sung.

**R1:** BP-A target 50 so với source 80 → variance **-30**. BP-B target 80 so với source 50 → variance **+30**. Tổng variance = 0 nhưng cả hai khóa khách hàng sai. AR-01 quá hạn bị gắn nhầm BP-B; AR-02 chưa đến hạn bị gắn nhầm BP-A. R1 không đạt.

**R2:** AR-01 → BP-A 80; AR-02 → BP-B 50. Chạy cùng đầu vào không được tạo dòng thứ hai. Nhánh thiếu trường bắt buộc phải reject BP-B và open item phụ thuộc, ghi lỗi cụ thể; không tự điền.

**Sau giao dịch thử:** BP-A còn 60; BP-B vẫn 50; tổng AR còn 110; NH-01 tăng từ 40 lên 60. Đây là movement sau cut-off, không phải opening balance tại 20:00.

**Rollback:** 45 + 15 + 15 = 75 phút. 00:00 trừ 75 phút = **22:45**. Nếu R2 xác nhận lúc 23:10 thì chỉ còn 50 phút, không đủ rollback. Do đó quyết định của tình huống đầu là hoãn và bắt đầu khôi phục trước hoặc tại 22:45, không chờ đến 23:10.

**OFF-09:** phát sinh 21:55 sau snapshot, giữ chứng từ và ID, nhập đúng một lần trên hệ thống được chọn sau khi mở giao dịch; theo dõi interface, queue và số dư sau mở lại. Không cộng OFF-09 vào snapshot 20:00.

## 21. Bàn giao và theo dõi sau quyết định

Trưởng tài chính ký đối chiếu công nợ và sổ cái; trưởng kho ký số lượng và giá trị; trưởng vận hành xác nhận thời gian và khả năng phục hồi; ban chỉ đạo ký quyết định cuối. Gói bàn giao phải lưu:
- Mã lượt chạy và batch.
- Thời điểm snapshot, delta, load, reconcile và quyết định.
- Khóa sai và khóa đúng.
- Báo cáo chênh lệch trước và sau.
- Người thực hiện, người kiểm tra và người phê duyệt.
- Nhật ký R1, reset/reverse và R2.
- Quyết định nhánh thử BP-B thiếu field.
- Kết quả thử thu 20 và nhãn giao dịch thử.
- OFF-09 và bằng chứng nhập đúng một lần.
- Tác vụ nền, giao diện, queue và số dư sau khi mở lại.

Sau go-live cần theo dõi:
- OFF-09 đã được xử lý và đối soát.
- Không còn job/interface cũ ghi vào sai hệ thống.
- Không còn event pending hoặc dead-letter chưa có owner.
- Số dư và open item sau khi mở giao dịch khớp movement.
- Không phát sinh duplicate do retry hoặc nhập tay.
- Các exception còn lại có severity, owner, due date và phương án xử lý.

## 22. Sai lầm thường gặp và cách phòng tránh

| Sai lầm | Hệ quả | Cách làm đúng |
|---|---|---|
| Chỉ so tổng số tiền | Sai đối tác hoặc sai chứng từ bị che | Đối chiếu theo source key, target key và thuộc tính nghiệp vụ |
| Chỉ kiểm tra trial balance cân | Không phát hiện hoán đổi open item | Kiểm tra subledger, đối tác, due date và account |
| Dùng hậu tố mã làm business key | Hai mã khác nhau bị gộp | Giữ namespace và định danh đầy đủ |
| Nạp chồng R2 lên R1 | Duplicate open item và double balance | Giữ log, reset/reverse hợp lệ rồi mới rerun |
| Sửa đè log R1 | Mất bằng chứng lỗi và quyết định | Giữ log bất biến, liên kết correction/R2 |
| Bỏ trường bắt buộc để tiếp tục load | Tạo master/open item không hợp lệ | Reject, ghi lỗi và giữ dependency |
| Nạp child trước master | Tham chiếu lỗi hoặc bản ghi mồ côi | Nạp theo dependency graph |
| Cộng net asset value ngoài gross/accumulated depreciation | Ghi tăng tài sản sai | Đối chiếu gross, accumulated depreciation và net riêng |
| Nạp open item rồi nạp lại tổng GL | Double count số dư đối chiếu | Chọn một cơ chế posting và reconcile subledger–GL |
| Đưa giao dịch sau cut-off vào opening snapshot | Sai số dư đầu kỳ | Tách post-cutover movement và snapshot |
| Retry event mà không tra trạng thái | Ghi nhận giao dịch hai lần | Idempotency key, transaction lookup và reconciliation |
| Chờ đến khi hết giờ mới rollback | Không còn thời gian phục hồi | Tính rollback window và đặt latest decision time |
| Để một người tự ký mọi domain | Thiếu trách nhiệm nghiệp vụ độc lập | Maker-checker và sign-off theo domain |
| Dùng log kỹ thuật thay chữ ký nghiệp vụ | Go-live thiếu phê duyệt | Tách technical log, business sign-off và steering decision |

## 23. Checklist nghiệm thu sau delta load và trước go-live

- [ ] Cut-off timestamp, timezone, freeze window và watermark được xác nhận.
- [ ] Baseline snapshot và delta range có ID, log và control totals.
- [ ] Công cụ và nhật ký của từng phương án migration được tách biệt.
- [ ] Không nạp lại bằng Migration Cockpit vào hệ thống vừa chuyển đổi.
- [ ] Dependency và thứ tự load master/open item được kiểm tra.
- [ ] Source key và target key khớp trên từng bản ghi trong scope.
- [ ] AR/AP khớp đối tác, chứng từ, due date, currency, open amount và account.
- [ ] Inventory khớp item, site, location, UOM, quantity, value và stock status.
- [ ] Fixed asset khớp gross cost, accumulated depreciation và net book value.
- [ ] Bank balance khớp account và statement reference.
- [ ] Subledger khớp GL; không nạp trùng tổng số dư đối chiếu.
- [ ] Trial balance cân và control totals theo domain đạt.
- [ ] Missing required field bị reject; bản ghi phụ thuộc không được nạp sai thứ tự.
- [ ] Rerun cùng input không tạo duplicate; idempotency được chứng minh.
- [ ] R1/error log được giữ; reset/reverse và R2 có batch ID riêng.
- [ ] Nhánh test và giao dịch thử được tách khỏi opening snapshot.
- [ ] OFF-09 được nhập đúng một lần sau khi mở giao dịch và được theo dõi.
- [ ] Phân quyền, SoD, service account và quyền vận hành được kiểm tra.
- [ ] Interface, job nền, queue, retry và dead-letter được kiểm tra.
- [ ] Rollback duration, verification và buffer được đo/diễn tập.
- [ ] Latest rollback decision time được tính và có người có quyền quyết định.
- [ ] Trưởng tài chính, trưởng kho, trưởng vận hành và ban chỉ đạo ký đúng phạm vi.
- [ ] Biên bản quyết định, nhật ký kỹ thuật và xác nhận nghiệp vụ được lưu riêng và liên kết.
- [ ] Kế hoạch theo dõi sau mở hệ thống có owner, KPI và escalation.

**Ghi nhớ:** Đối soát sau delta load phải chứng minh từng đối tượng đã đến đúng nơi, giữ đúng ý nghĩa và không bị ghi nhận trùng. Tổng tiền cân là chưa đủ nếu khách hàng, nhà cung cấp, chứng từ hoặc hạn thanh toán bị gắn sai. Khi phát hiện lỗi, giữ bằng chứng, reset/reverse đúng cách, chạy lại có kiểm soát và đối soát toàn bộ phạm vi ảnh hưởng. Go-live chỉ được phê duyệt khi số liệu, quyền, kết nối, khả năng phục hồi, nhân sự trực và chữ ký nghiệp vụ đều sẵn sàng trong cửa sổ thời gian thực tế.
