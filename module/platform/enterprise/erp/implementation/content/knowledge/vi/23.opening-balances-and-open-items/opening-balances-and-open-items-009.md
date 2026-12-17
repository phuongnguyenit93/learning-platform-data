# Ngăn ghi nhận lặp giao dịch đã được phản ánh trong số dư đầu kỳ

> **Chương:** Dữ liệu chuyển kỳ  
> **Học phần:** ERP_IMPLEMENTATION — Lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt số dư đầu kỳ trên sổ cái (GL opening balance) với các khoản mở chi tiết (open items) ở AR, AP, kho, tài sản và ngân hàng.
2. Thiết kế cách nạp dữ liệu sao cho mỗi giá trị chỉ được phản ánh một lần trong sổ cái và sổ phụ.
3. Xác định tài khoản đối chiếu nào được tạo số dư từ open-item/subledger load và loại trừ số dư tổng tương ứng khỏi lần nạp GL.
4. Phát hiện lỗi ghép khóa dù tổng tiền và bảng cân đối thử vẫn cân.
5. Sử dụng source key, target key, idempotency, run log và reconciliation để kiểm soát lần chạy lại.
6. Ra quyết định go/no-go theo cửa sổ chuyển đổi, thời gian xác minh và thời gian quay lui.
7. Xử lý giao dịch ngoại tuyến phát sinh sau thời điểm chốt mà không đưa vào số dư đầu kỳ hoặc ghi nhận hai lần.

## 2. Vì sao dữ liệu có thể bị ghi nhận hai lần?

Khi chuyển ERP, nhóm dự án thường phải nạp cả **số dư đầu kỳ** và **chi tiết các khoản chưa tất toán**. Hai lớp dữ liệu có quan hệ với nhau:

- Bảng cân đối thử có thể chứa tổng phải thu, phải trả, tồn kho, tài sản và tiền.
- Danh sách open items chứa từng hóa đơn, khoản phải thu, khoản phải trả hoặc chứng từ còn mở.
- Dữ liệu subledger có thể tự tạo bút toán vào tài khoản đối chiếu của GL khi được nạp.

Nếu nhóm dự án nạp tổng số dư tài khoản đối chiếu vào GL rồi lại nạp open items theo cách tự động tạo cùng số dư, một giá trị sẽ được phản ánh hai lần. Ngược lại, nếu loại số dư GL nhưng open-item load không tạo bút toán vào tài khoản đối chiếu, sổ cái sẽ thiếu số dư.

Rủi ro thứ hai là **ghi nhận đúng tổng nhưng sai đối tượng**. Hai khoản phải thu có thể bị ghép nhầm khách hàng, trong khi tổng AR và bảng cân đối thử vẫn không đổi. Tổng cân không chứng minh khóa đối tượng, hạn thanh toán hoặc chứng từ đã đúng.

Nguyên tắc kiểm soát là: **mỗi khoản mục chỉ có một đường ghi nhận kế toán; mọi đường nạp phải được đối chiếu theo khóa, đối tượng, chứng từ, giá trị và tài khoản.**

## 3. Phân biệt số dư GL và khoản mở chi tiết

### 3.1. Số dư đầu kỳ (opening balance)

Số dư đầu kỳ là số dư tài khoản tại thời điểm chốt chuyển đổi. Nó thường được tổng hợp theo:

- Ledger và legal entity.
- Tài khoản GL và các segment như cost center, profit center, project.
- Currency và loại tiền.
- Kỳ kế toán và ngày ghi sổ.
- Chiều Nợ/Có và số dư đầu kỳ được duyệt.

Ví dụ, tài khoản kiểm soát AR có số dư Nợ 130 triệu tại thời điểm chốt.

### 3.2. Khoản mở (open item)

Open item là chứng từ hoặc khoản mục chưa hoàn tất tại thời điểm chuyển đổi, cần tiếp tục được xử lý trên ERP mới. Ví dụ:

- Hóa đơn khách hàng chưa thu tiền.
- Hóa đơn nhà cung cấp chưa thanh toán.
- PO còn số lượng chưa nhận hoặc invoice chưa đối chiếu.
- Số lượng tồn kho theo mặt hàng, kho, lô/serial.
- Tài sản đang sử dụng với nguyên giá và hao mòn lũy kế.
- Số dư tài khoản ngân hàng đã đối chiếu.

Open item cần giữ thông tin để tiếp tục thu tiền, thanh toán, giao/nhận, kiểm kê, khấu hao hoặc đối soát.

### 3.3. Subledger và tài khoản đối chiếu

Subledger là sổ chi tiết của một phân hệ như AR, AP, Inventory hoặc Fixed Assets. Tài khoản đối chiếu (reconciliation/control account) trên GL tổng hợp giá trị từ subledger.

Ví dụ:

- AR open items có tổng 130 triệu; khi nạp theo cơ chế posting, hệ thống ghi Nợ tài khoản kiểm soát AR 130 triệu.
- AP open items có tổng 70 triệu; hệ thống ghi Có tài khoản kiểm soát AP 70 triệu.
- Inventory opening quantity/value có thể tạo số dư tài khoản tồn kho.
- Fixed Asset records có thể tạo nguyên giá và hao mòn lũy kế trên GL.

**Không được mặc định mọi công cụ migration đều tự post vào GL.** Trước khi nạp phải xác nhận rõ chế độ posting của từng migration object, mapping tài khoản và tài liệu sản phẩm.

### 3.4. Quy tắc một nguồn ghi nhận cho mỗi tài khoản

Với từng tài khoản đối chiếu, chọn một trong hai cách:

1. **Nạp chi tiết tạo số dư:** open-item/subledger load tạo số dư GL. Khi đó loại số dư tổng tương ứng khỏi GL opening upload.
2. **Nạp GL tổng, chi tiết không tạo bút toán:** GL opening load tạo số dư; dữ liệu chi tiết được nạp ở chế độ không post hoặc qua cơ chế liên kết/clearing đã được thiết kế và đối soát.

Không trộn hai cách cho cùng một giá trị. Nếu sản phẩm yêu cầu tài khoản clearing hoặc offset account, phải thiết kế riêng, kiểm tra số dư cuối cùng và chứng minh clearing về đúng trạng thái.

## 4. Lập ma trận nguồn ghi nhận theo tài khoản

Trước khi chạy migration, lập ma trận cho từng tài khoản và loại dữ liệu.

| Nhóm | Chi tiết cần nạp | Có thể tạo GL? | Nếu chi tiết tạo GL thì xử lý số dư tổng |
|---|---|---|---|
| AR | Từng invoice/credit memo, khách hàng, hạn, currency | Có, tùy công cụ | Loại số dư tổng AR tương ứng khỏi GL upload |
| AP | Từng supplier invoice/credit memo, hạn, currency | Có, tùy công cụ | Loại số dư tổng AP tương ứng khỏi GL upload |
| Inventory | Item, kho, lot/serial, quantity, valuation | Có, tùy cơ chế | Không nạp thêm tổng inventory nếu đã được tạo |
| Fixed Assets | Asset, cost, accumulated depreciation, book, useful life | Có, tùy cấu hình | Không nạp trùng cost/accumulated depreciation; không post thêm net book value |
| Bank/Cash | Bank account, statement balance, open reconciling items | Có thể có | Không nạp lại cash GL nếu bank opening đã tạo cùng số dư |
| GL-only accounts | Equity, accrual, reserve hoặc tài khoản không có subledger migration | Thường có | Nạp số dư GL theo bảng cân đối thử đã duyệt |

Ma trận phải có cột bổ sung: migration object, posting mode, source account, target account, offset/clearing account, run ID, owner, test ID và kết quả reconciliation.

### 4.1. Ví dụ: AR và AP

Giả sử danh sách AR open items có hai hóa đơn 80 và 50, tổng 130. Nếu import hai hóa đơn tạo Nợ tài khoản kiểm soát AR 130, không nạp thêm dòng AR 130 từ trial balance. Tương tự, nếu AP invoice 70 tạo Có tài khoản kiểm soát AP 70, không nạp thêm dòng AP 70 từ GL.

### 4.2. Ví dụ: tồn kho

100 chiếc × 600.000 đồng/chiếc = 60 triệu. Nếu nạp số lượng và giá trị tồn qua đối tượng Inventory và công cụ tự tạo Nợ tài khoản tồn kho 60, không nạp thêm 60 triệu tổng hợp vào GL. Nếu Inventory load chỉ tạo quantity và không post giá trị, phải dùng cơ chế opening valuation/GL đã duyệt để bảo đảm sổ phụ và GL khớp.

### 4.3. Ví dụ: tài sản cố định

Nguyên giá 120 triệu, hao mòn lũy kế 30 triệu, giá trị còn lại 90 triệu. Bảng cân đối thử ghi Nợ nguyên giá 120 và Có hao mòn lũy kế 30. Giá trị còn lại 90 là số liệu net của sổ tài sản; **không ghi thêm Nợ 90 vào GL**.

Nếu asset load tạo bút toán nguyên giá và hao mòn, loại các dòng GL tổng tương ứng. Nếu GL opening được nạp riêng, asset register phải được nạp theo chế độ không post hoặc qua clearing được thiết kế, rồi đối chiếu nguyên giá 120, hao mòn 30 và giá trị còn lại 90.

## 5. Chốt thời điểm và phạm vi số dư nguồn

### 5.1. Cut-off là điểm phân định dữ liệu

Một migration chỉ có thể đối soát khi xác định rõ:

- Ngày và giờ chốt nguồn, bao gồm múi giờ.
- Pháp nhân, ledger, đơn vị, kho và currency trong scope.
- Giao dịch nào đã ghi sổ trước cut-off.
- Giao dịch nào phát sinh sau cut-off và được ghi vào danh sách offline.
- Job, batch, interface và user nào phải dừng.
- Snapshot, backup và bằng chứng khôi phục đã xác nhận.

Không trộn giao dịch phát sinh sau cut-off vào số dư đầu kỳ đã chốt. Giao dịch sau cut-off phải đi theo quy trình chuyển tiếp riêng và chỉ được ghi nhận một lần trên hệ thống được chọn.

### 5.2. Freeze và snapshot

Trước khi trích xuất:

1. Thông báo thời điểm freeze và phạm vi hệ thống.
2. Dừng hoặc kiểm soát job nền, batch, API và interface tạo giao dịch.
3. Xác nhận chứng từ đang xử lý và hàng đợi chưa hoàn tất.
4. Chụp trial balance, subledger, inventory, fixed assets và bank reconciliation tại cùng cut-off.
5. Lưu source extract, query/criteria, timestamp, record count và checksum nếu có.
6. Xác nhận bản backup/restore hoặc môi trường phục hồi sẵn sàng.

Nếu một phân hệ chưa thể dừng cùng lúc, phải có watermark và cách xử lý delta. Không dùng snapshot từ các thời điểm khác nhau mà không điều chỉnh các giao dịch phát sinh giữa những thời điểm đó.

### 5.3. Danh sách giao dịch ngoại tuyến

Giao dịch phát sinh trong cửa sổ freeze cần có offline register:

| Trường | Nội dung |
|---|---|
| Offline ID | Mã duy nhất, ví dụ OFF-09 |
| Source document/reference | Số đơn/chứng từ và nguồn phát sinh |
| Created at | Thời điểm phát sinh, timezone |
| Legal entity/owner | Pháp nhân và người chịu trách nhiệm |
| Amount/currency/quantity | Giá trị cần ghi nhận |
| Selected system | Hệ thống sẽ nhận giao dịch sau khi mở |
| Entry status | Pending, entered, reconciled |
| Target transaction ID | ID sau khi nhập |
| Verified by | Người kiểm tra không ghi trùng |

Offline register là cầu nối giữa thời điểm freeze và thời điểm mở lại. Nó không phải một phần của opening balance snapshot nếu phát sinh sau cut-off.

## 6. Thiết kế khóa nguồn, khóa đích và bảng ánh xạ

### 6.1. Không rút gọn khóa làm mất tính duy nhất

Khóa nguồn phải được giữ nguyên để có thể truy ngược tới hệ thống cũ. Không xóa tiền tố, hậu tố hoặc ký tự phân biệt chỉ vì muốn tạo mã ngắn hơn.

Ví dụ, hai khóa khách hàng:

- A-09
- B-09

Nếu bước chuẩn hóa bỏ tiền tố và chỉ giữ phần số 09, hai khách hàng khác nhau trở thành cùng một khóa. Khi đó, bảng mapping có thể ghép nhầm hóa đơn dù tổng AR vẫn đúng.

Khóa migration nên được xác định theo một tổ hợp đủ phân biệt, chẳng hạn:

~~~text
Source System
  + Source Legal Entity
  + Source Object Type
  + Full Source Business Key
  + Source Document ID
~~~

Khóa đích phải được xác minh từ master data đã nạp và phê duyệt. Không tự tạo target key chỉ bằng cách cắt chuỗi source key.

### 6.2. Bảng mapping cần lưu gì?

| Trường | Mục đích |
|---|---|
| Migration Object | AR, AP, Inventory, Fixed Asset, Bank… |
| Source System | Hệ thống nguồn |
| Source Legal Entity | Pháp nhân nguồn |
| Source Key (raw) | Khóa nguyên văn, không bị mất tiền tố |
| Normalized Search Key | Khóa phục vụ tìm kiếm, không thay raw key |
| Target Object | Loại đối tượng đích |
| Target Key | Khóa master/đối tượng đích đã xác nhận |
| Mapping Rule/Version | Quy tắc và phiên bản mapping |
| Effective/validity | Phạm vi thời gian nếu có |
| Status | Proposed, approved, rejected, verified |
| Approver/Evidence | Người duyệt và bằng chứng |

### 6.3. Kiểm tra mapping theo đối tượng

Với AR/AP, so khớp ít nhất:

- Source customer/supplier key và target BP/vendor/customer.
- Số chứng từ, loại chứng từ và pháp nhân.
- Ngày chứng từ, ngày đến hạn và currency.
- Số tiền gốc, số dư còn lại và trạng thái thanh toán.
- Tài khoản đối chiếu và điều khoản thanh toán.

Với Inventory, so item, plant/warehouse, storage location, batch/serial, UoM, quantity và valuation. Với Fixed Assets, so asset ID, nguyên giá, hao mòn, book, ngày đưa vào sử dụng và cost center. Với Bank, so tài khoản ngân hàng, currency và số dư đã đối chiếu.

## 7. Thứ tự nạp theo dependency

Nạp open items trước khi master data và các dependency của chúng sẵn sàng sẽ tạo lỗi tham chiếu hoặc ghép nhầm. Thứ tự logic tham khảo:

1. Chốt organization, legal entity, ledger, fiscal calendar và currency.
2. Nạp/đối chiếu business partner, supplier, customer, item, warehouse, asset và bank master.
3. Xác minh bảng mapping source-to-target, bao gồm full source key và target key.
4. Nạp cấu hình, account mapping, posting rule và trạng thái cần thiết.
5. Nạp open items AR/AP và dữ liệu chi tiết subledger theo cơ chế posting đã chọn.
6. Nạp quantity/value tồn kho, lot/serial và dữ liệu tài sản theo thứ tự dependency.
7. Nạp bank opening/reconciliation data và các đối tượng liên quan.
8. Nạp GL opening cho tài khoản còn lại, loại trừ mọi số dư đã được tạo từ subledger.
9. Đối soát theo đối tượng, chứng từ, tài khoản và tổng thể.
10. Lưu run log, evidence, defect và sign-off.

Đây là thứ tự nghiệp vụ tham khảo. Thứ tự kỹ thuật thật phải theo migration object, dependency và posting behavior của sản phẩm đích. Có thể cần nạp GL trước hoặc sau một số đối tượng, nhưng không được thay đổi nguyên tắc một giá trị chỉ được ghi nhận một lần.

### 7.1. Điều kiện trước mỗi batch

- Master/target key đã tồn tại và đúng scope.
- Mapping version được phê duyệt.
- Tài khoản, currency, UoM và ngày hiệu lực hợp lệ.
- Posting mode và offset/clearing đã được xác nhận.
- Source extract đã đóng băng và có record count.
- Batch ID/run ID duy nhất.
- Có phương án xử lý lỗi, retry và reset/reversal.

### 7.2. Khi dependency bị thiếu

Nếu BP-B chưa tồn tại hoặc thiếu trường bắt buộc, khoản AR-02 tham chiếu BP-B không được nạp như thể đã thành công. Ghi record bị từ chối với lỗi cụ thể, giữ nguyên source key, xử lý master BP-B, rồi nạp lại khoản mở theo dependency. Không đổi target key sang BP-A chỉ để vượt qua lỗi validation.

## 8. Đối soát nhiều lớp: tổng cân chưa đủ

### 8.1. Bốn lớp đối soát

1. **Control totals:** số lượng record và tổng giá trị theo object, pháp nhân, currency, kỳ và tài khoản.
2. **Key/identity reconciliation:** mỗi source key ghép đúng target key; không thiếu, trùng hoặc hoán đổi đối tượng.
3. **Document-level reconciliation:** số chứng từ, ngày, hạn thanh toán, trạng thái và số dư từng khoản.
4. **GL-to-subledger reconciliation:** tổng open items/stock/assets/bank khớp tài khoản đối chiếu trên GL sau khi loại trừ posting trùng.

### 8.2. Định nghĩa chênh lệch

Theo quy ước:

\[
\text{Variance}=\text{Target}-\text{Source}
\]

Chênh lệch phải được tính theo cùng chiều Nợ/Có, currency, đơn vị và phạm vi. Nếu quy ước chênh lệch khác, ghi rõ trong report; không thay đổi chiều tính giữa các lần chạy.

### 8.3. Đối soát khoản phải thu/phải trả

Với từng khoản mở, đối chiếu:

- Source item ID và target item/document ID.
- Customer/supplier source key và target BP.
- Invoice number, legal entity và currency.
- Document date, due date, payment status.
- Original amount, residual amount, credit/debit.
- GL reconciliation account.

Sau đó tổng hợp theo từng BP, pháp nhân, currency và tài khoản. Một tổng AR 130 đúng nhưng phân bổ BP-A/BP-B sai vẫn là lỗi nghiêm trọng.

### 8.4. Đối soát tồn kho và tài sản

Inventory cần so số lượng theo item/kho/vị trí/lô/serial và giá trị theo phương pháp định giá được duyệt. Không chỉ so tổng 60 triệu nếu mặt hàng hoặc kho bị gán nhầm.

Fixed Assets cần so nguyên giá, hao mòn lũy kế và giá trị còn lại theo asset ID/book/legal entity. Không cộng net book value lần nữa vào GL nếu nguyên giá và hao mòn đã được phản ánh.

### 8.5. Đối soát tiền và GL

Bank/cash cần so số dư theo tài khoản, currency và sao kê đã đối chiếu; kiểm tra cả các khoản đang chuyển hoặc chưa clear nếu có trong scope. GL cần so từng account/segment và tổng Nợ/Có, đồng thời đối chiếu subledger control accounts.

**Một bảng cân đối thử cân chỉ là điều kiện cần.** Nó không chứng minh khách hàng, nhà cung cấp, chứng từ, hạn thanh toán, kho hoặc tài sản đã được gán đúng.

## 9. Run log, idempotency và kiểm soát chạy lại

### 9.1. Một lần chạy phải có định danh

Mỗi batch cần có:

- Migration scenario/approach.
- Run ID và batch ID.
- Source extract ID, timestamp và checksum.
- Target system/client/environment.
- Migration object và mapping version.
- Số record dự kiến, đã xử lý, thành công, từ chối và lỗi.
- Tổng tiền/số lượng nguồn và đích.
- Người thực hiện, người kiểm tra, thời gian bắt đầu/kết thúc.
- Log lỗi, reconciliation report và quyết định.

### 9.2. Idempotency

Một lần chạy lại cùng đầu vào không được tạo thêm bản ghi nghiệp vụ trùng. Cần có migration key duy nhất, ví dụ:

~~~text
Migration Key =
  Source System
  + Source Object
  + Source Legal Entity
  + Full Source Key
  + Source Document ID
~~~

Khi chạy lại:

- Nếu record đã nạp đúng, đánh dấu already processed hoặc skip theo cơ chế được hỗ trợ.
- Nếu record đã nạp sai, không ghi thêm bản đúng lên trên; phải reset/reverse trong môi trường thử hoặc dùng thủ tục sửa hợp lệ.
- Nếu record bị từ chối vì dependency, sửa dependency và retry đúng record/key.
- Nếu source data đã thay đổi, tạo extract/run version mới và ghi rõ delta.

### 9.3. Không nạp chồng để che lỗi

Không xử lý sai mapping bằng cách nạp thêm một dòng đảo hoặc một dòng đúng mà không kiểm soát bản sai. Cần giữ log R1, đánh dấu record sai, xác định cách reset hoặc reversal hợp lệ, rồi mới chạy R2. Run log cũ không bị xóa; nó là bằng chứng của defect và quá trình sửa.

### 9.4. Hai phương án triển khai, hai bộ công cụ và nhật ký

Trong diễn tập, phân biệt:

- **Triển khai mới:** sử dụng công cụ migration phù hợp với dự án mới, đối tượng dữ liệu và quy trình nạp đã được thiết kế.
- **Chuyển đổi hệ thống:** sử dụng công cụ, quy trình và nhật ký riêng của phương án system conversion.

Hai phương án có công cụ và run log riêng. Không lấy log của phương án này làm bằng chứng cho phương án kia; không nạp lại bằng Migration Cockpit vào hệ thống đã được chuyển đổi. Trước khi thao tác phải xác nhận hệ thống đích đang ở trạng thái nào và công cụ nào được phép sử dụng.

## 10. Tình huống CD-09: bộ số dư tại thời điểm chốt

### 10.1. Phạm vi diễn tập

Công ty CT09 dùng VND. Thời điểm chốt nguồn là **20:00 ngày 30/09/2026, giờ Việt Nam**. Đích là môi trường thử có thể đặt lại. Các số dưới đây tính bằng triệu đồng, trừ khi ghi rõ đơn vị khác.

| Khóa nguồn | Khóa đích đúng | Loại | Giá trị | Dữ kiện kiểm tra |
|---|---|---|---:|---|
| AR-01 | BP-A | Phải thu | 80 | Khách A-09, hạn 25/09, đã quá hạn |
| AR-02 | BP-B | Phải thu | 50 | Khách B-09, hạn 12/10, chưa đến hạn |
| AP-01 | BP-C | Phải trả | 70 | Chưa thanh toán |
| ST-01 | PL1/K01/M01/L01 | Tồn kho | 60 | 100 chiếc × 600.000 đồng |
| FA-01 | TS-01 | Tài sản | 90 | Nguyên giá 120, hao mòn lũy kế 30 |
| BK-01 | NH-01 | Tiền gửi | 40 | Số dư đã đối chiếu sao kê |

### 10.2. Kiểm tra bảng cân đối thử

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

Do đó bảng cân đối thử cân: **Nợ 350 = Có 350**.

Giá trị còn lại của tài sản FA-01 là 120 − 30 = 90. Dòng 90 là net book value trong sổ tài sản; bảng cân đối thử đã phản ánh nguyên giá 120 và hao mòn 30. Không ghi thêm Nợ 90 vào GL.

### 10.3. Chọn cách nạp cho từng nhóm

Một phương án thiết kế minh họa:

| Nhóm | Nạp chi tiết | Xử lý GL opening |
|---|---|---|
| AR | Nạp AR-01 80 cho BP-A và AR-02 50 cho BP-B | Nếu open-item load post vào AR control 130 thì loại dòng tổng AR 130 khỏi GL upload |
| AP | Nạp AP-01 70 cho BP-C | Nếu AP item post vào AP control 70 thì loại dòng tổng AP 70 khỏi GL upload |
| Inventory | Nạp 100 chiếc theo đúng key đích, giá trị 60 | Nếu Inventory load tạo GL 60 thì loại số dư inventory tổng khỏi GL upload |
| Fixed Assets | Nạp asset TS-01 với cost 120, accumulated depreciation 30, NBV 90 | Không post thêm NBV 90; nếu asset load tạo cost/accumulated depreciation thì loại các dòng GL tổng tương ứng |
| Bank | Nạp số dư NH-01 là 40 và trạng thái đã đối chiếu | Nếu bank opening tạo cash/bank GL 40 thì không nạp thêm dòng tiền 40 |
| GL-only | Nạp vốn 250 và các tài khoản khác không do subledger tạo | Nạp theo trial balance đã duyệt |

Bảng này là thiết kế kiểm soát, không khẳng định công cụ nào tự post. Trước khi chạy phải xác minh posting mode thực tế của từng object trên môi trường đích.

### 10.4. Bảng đối chiếu chi tiết trước và sau

| Đối tượng | Nguồn mong đợi | Đích đúng | Kiểm tra bắt buộc |
|---|---|---|---|
| AR-01 | 80, khách A-09 | 80, BP-A | Invoice ID, due date 25/09, quá hạn |
| AR-02 | 50, khách B-09 | 50, BP-B | Invoice ID, due date 12/10, chưa đến hạn |
| AP-01 | 70, supplier nguồn | 70, BP-C | Chưa thanh toán, đúng supplier và hạn nếu có |
| ST-01 | 100 chiếc, 60 triệu | 100 chiếc, 60 triệu | Item/warehouse/location key chính xác |
| FA-01 | Cost 120, dep 30, NBV 90 | TS-01, cost 120, dep 30, NBV 90 | Không thêm 90 vào GL |
| BK-01 | 40 triệu đã đối chiếu | NH-01, 40 triệu | Tài khoản và sao kê khớp |

Không cộng dồn các dòng độc lập thành một số dư mới. Mỗi khóa nguồn có một kết quả đích và một trạng thái migration có thể truy vết.

## 11. Tái hiện lỗi R1: tổng AR đúng nhưng ghép nhầm khách hàng

### 11.1. Nguyên nhân

Ở lượt R1, bước chuẩn hóa sai đã rút hai mã khách A-09 và B-09 thành cùng khóa 09. Bảng mapping được sửa tay nhưng ghép nhầm:

- AR-01 được gán sang BP-B thay vì BP-A.
- AR-02 được gán sang BP-A thay vì BP-B.

Hai khoản phải thu vẫn tồn tại và tổng AR vẫn là 130. Vì vậy bảng cân đối thử vẫn cân. Nhưng identity, hạn thanh toán và tuổi nợ bị sai.

### 11.2. Đối chiếu theo đối tác

| Đối tác | Nguồn mong đợi | R1 thực tế | Chênh lệch đích − nguồn |
|---|---:|---:|---:|
| BP-A | 80 | 50 | −30 |
| BP-B | 50 | 80 | +30 |
| **Tổng** | **130** | **130** | **0** |

Tổng chênh lệch bằng 0 vì 30 triệu bị chuyển từ BP-A sang BP-B. Điều đó không làm lỗi trở nên chấp nhận được. Khoản 80 triệu quá hạn của khách A-09 đang bị gán cho BP-B; khoản 50 triệu chưa đến hạn của B-09 bị gán cho BP-A.

### 11.3. Tín hiệu phát hiện lỗi

Các phép kiểm tra sau phải bắt được R1:

- So source customer key nguyên văn A-09/B-09 với target BP.
- So invoice ID và target business partner.
- So due date và trạng thái quá hạn theo từng đối tác.
- So số dư theo từng BP thay vì chỉ tổng AR.
- Kiểm tra bảng mapping không có hai source key khác nhau cùng bị rút thành một normalized key không duy nhất.

### 11.4. Vì sao chỉ đối chiếu tổng là không đủ?

Nếu chỉ so:

- Số lượng open item: 2 = 2.
- Tổng AR: 130 = 130.
- Tổng GL: cân.

thì R1 có thể bị đánh dấu PASS sai. Phải có kiểm soát khóa và đối soát từng chứng từ/đối tác. Sai đối tượng có thể dẫn tới nhắc nợ sai khách hàng, báo cáo tuổi nợ sai, bù trừ sai và vi phạm bảo mật thông tin.

## 12. Xử lý R1 và chạy R2 đúng cách

### 12.1. Giữ bằng chứng R1

Khi phát hiện lỗi:

1. Dừng việc ký nghiệm thu R1.
2. Giữ nguyên run log, mapping version, source extract và reconciliation report.
3. Đánh dấu AR-01 và AR-02 là sai target mapping; ghi defect và nguyên nhân.
4. Sửa quy tắc chuẩn hóa để giữ full source key; sửa mapping AR-01 → BP-A, AR-02 → BP-B.
5. Xác định cách reset hoặc đảo hợp lệ trong môi trường thử có thể đặt lại.
6. Chạy kiểm tra trước khi R2 để chắc chắn không còn hai khoản sai đang được tính.

Không xóa log R1 và không nạp chồng hai khoản đúng lên hai khoản sai. Nếu môi trường có thể reset, dùng thủ tục reset đã được phê duyệt; nếu phải đảo, dùng cơ chế reversal hợp lệ và đối chiếu kết quả trước khi chạy lại.

### 12.2. Chạy R2

R2 dùng cùng bộ đầu vào đã xác định và mapping đã sửa. Kết quả bắt buộc:

| Source key | Target key | Amount | Due date | Status |
|---|---|---:|---|---|
| AR-01 | BP-A | 80 | 25/09/2026 | Quá hạn tại cut-off |
| AR-02 | BP-B | 50 | 12/10/2026 | Chưa đến hạn tại cut-off |

Chạy lại cùng đầu vào R2 phải giữ đúng một dòng cho từng khóa nguồn. Không tạo bản ghi trùng nếu batch bị gửi lại hoặc thao tác retry sau timeout.

### 12.3. Nhánh thử thiếu trường bắt buộc của BP-B

Trong nhánh thử riêng, bỏ một trường bắt buộc của BP-B để kiểm tra:

- BP-B bị từ chối hoặc giữ ở trạng thái chưa đủ điều kiện.
- AR-02 không được nạp như khoản mở thành công nếu target BP-B chưa hợp lệ.
- Run log ghi rõ object bị từ chối và lý do.
- Sau khi bổ sung trường và phê duyệt BP-B, chỉ retry AR-02 theo migration key.
- Kết quả cuối cùng có đúng một AR-02 gắn BP-B, không có khoản tạm gán sang BP-A.

Nhánh thử này phải tách biệt với lượt R2 đã xác minh; không làm hỏng bộ kết quả đúng.

### 12.4. Điều kiện đóng lỗi

Chỉ đóng defect R1 khi:

- Mapping full key đã được sửa và review.
- R1 được giữ trong lịch sử và được đánh dấu không đạt.
- R2 có đúng số lượng, khóa, đối tác, chứng từ, hạn và số tiền.
- Tổng AR theo BP khớp nguồn.
- GL control account khớp open items, không bị ghi nhận lặp.
- Chạy lại cùng input không tạo dòng thứ hai.
- Người kiểm tra độc lập ký xác nhận và lưu evidence.

## 13. Kiểm tra giao dịch phát sinh sau cut-off

### 13.1. Thu thử 20 triệu sau R2

Trong bản sao sau R2, thử thu 20 triệu cho AR-01:

- AR-01 ban đầu 80, thu 20, còn 60 tại BP-A.
- AR-02 vẫn 50 tại BP-B.
- Tổng AR còn 60 + 50 = 110.
- Tiền gửi NH-01 tăng từ 40 lên 60.

Đây là giao dịch thử sau cut-off, không thuộc số dư đầu kỳ 20:00. Nó giúp kiểm tra khả năng tiếp tục vận hành: thu tiền làm giảm AR và tăng tiền gửi cùng một giá trị.

Nếu ghi nhận vào GL, bút toán thử có dạng Nợ tiền gửi 20 / Có phải thu 20 theo mapping tài khoản thực tế đã duyệt. Sau giao dịch:

- Nợ: AR 110 + tồn kho 60 + nguyên giá 120 + tiền 60 = 350.
- Có: hao mòn 30 + AP 70 + vốn 250 = 350.

Tổng vẫn cân 350/350, nhưng phải phân biệt rõ đây là bản sao sau R2 có giao dịch thử, không phải ảnh chụp số dư nguồn lúc 20:00.

### 13.2. Đơn ngoại tuyến OFF-09

OFF-09 phát sinh lúc **21:55 ngày 30/09/2026**, sau thời điểm chốt 20:00. Vì vậy:

- Không cộng OFF-09 vào opening balance snapshot lúc 20:00.
- Ghi OFF-09 trong offline register với thời điểm, nguồn, owner và nội dung.
- Khi mở giao dịch, nhập OFF-09 đúng một lần trên hệ thống được chọn.
- Ghi target transaction ID và người xác minh.
- Đối chiếu offline register với hệ thống sau mở để chắc chắn không bỏ sót hoặc ghi trùng.

Nếu quyết định cuối cùng là quay lui về hệ cũ, ghi OFF-09 trên hệ cũ sau khi hệ thống đó được mở lại. Nếu quyết định go-live hệ mới, ghi trên hệ mới. Không nhập đồng thời cả hai nơi.

### 13.3. Kiểm tra sau khi mở hệ thống

- Đối chiếu danh sách OFF-09 với giao dịch thực tế.
- Xác nhận không có bản ghi cùng nguồn trên cả hai hệ thống.
- Kiểm tra tác vụ nền, interface và hàng đợi đã hoạt động đúng.
- Kiểm tra số dư sau các giao dịch mới tách biệt với số dư cut-off.
- Lưu người nhập, người kiểm tra, timestamp và target transaction ID.

## 14. Đồng hồ diễn tập và quyết định go/no-go

### 14.1. Lịch diễn tập CD-09

| Giờ Việt Nam | Mốc và bằng chứng |
|---|---|
| 20:00–20:30 | Khóa giao dịch, dừng tác vụ và giao diện, chụp số dư nguồn và xác nhận bản phục hồi |
| 20:30–21:40 | Chuẩn hóa khóa, nạp dữ liệu chủ, số dư và khoản mở theo thứ tự dependency của phương án thử |
| 21:40–22:10 | Đối chiếu R1 và phát hiện hai khóa khách hàng bị hoán đổi |
| 22:10 | Ước lượng sửa và chạy R2 mất 40 phút; kiểm chứng lại mất 20 phút |
| 00:00 ngày 01/10 | Hạn đưa hệ thống đã xác minh trở lại phục vụ |

### 14.2. Tính mốc quyết định quay lui

Quay lui cần:

- Khôi phục: 45 phút.
- Xác minh sau khôi phục: 15 phút.
- Dự phòng: 15 phút.
- **Tổng cửa sổ cần thiết = 45 + 15 + 15 = 75 phút.**

Hạn đưa hệ thống trở lại phục vụ là 00:00 ngày 01/10. Vì vậy mốc quyết định cuối để bắt đầu quay lui là:

\[
00{:}00 - 75\text{ phút} = 22{:}45
\]

Không được bắt đầu rollback muộn hơn 22:45 nếu vẫn phải giữ đủ 45 phút khôi phục, 15 phút xác minh và 15 phút dự phòng.

### 14.3. Quyết định tại R1

Tại 22:10, R1 đã phát hiện lỗi mapping. Ước lượng:

\[
22{:}10 + 40\text{ phút sửa/R2} + 20\text{ phút kiểm chứng}
= 23{:}10
\]

R2 chỉ được xác nhận lúc 23:10 theo ước lượng ban đầu, muộn hơn mốc quyết định quay lui 22:45. Trưởng vận hành báo không còn đủ cửa sổ dự phòng; chủ nghiệp vụ không ký số liệu R1. Ban chỉ đạo quyết định **hoãn và bắt đầu khôi phục trước hoặc tại 22:45**.

Không chờ đến 23:10 để xem R2 có thành công hay không. Nếu chờ, nhóm dự án đã đi qua thời điểm cần thiết để khôi phục và xác minh hệ thống trước 00:00.

### 14.4. Lần diễn tập độc lập tiếp theo

Ở lần diễn tập độc lập tiếp theo:

- R2 đúng khóa.
- Giao dịch thử hoàn tất trước 22:35.
- Số dư, phân quyền, kết nối, khả năng phục hồi và nhân sự trực đều được xác nhận.
- Chủ nghiệp vụ và các owner ký đúng phạm vi.
- Ban chỉ đạo mới xem xét quyết định cuối.

Mốc 22:35 tạo khoảng 10 phút trước hạn quyết định quay lui 22:45. Khoảng này là thời gian để đánh giá go/no-go, không phải lý do bỏ qua kiểm tra. Nếu còn điều kiện chưa xác nhận, vẫn phải hoãn.

## 15. Quy trình go/no-go và rollback

### 15.1. Cổng go/no-go

Chỉ phê duyệt go-live khi tất cả điều kiện trọng yếu đạt:

1. Số dư GL và subledger khớp theo tài khoản, đối tác, chứng từ và currency.
2. Không còn sai lệch khóa, số lượng hoặc tiền trên bất kỳ khoản mở nào trong phạm vi bài thử.
3. Không có khoản mở bị ghi hai lần hoặc bị bỏ sót.
4. Master data, mapping và phân quyền đã được xác nhận.
5. Kết nối, interface, batch và tác vụ nền sẵn sàng.
6. Khả năng phục hồi đã được xác nhận và còn đủ thời gian thực hiện.
7. Người trực nghiệp vụ/kỹ thuật và đầu mối quyết định có mặt.
8. Các trưởng bộ phận ký bằng chứng thuộc trách nhiệm của mình.

Không dùng riêng trạng thái “bảng cân đối thử cân” làm điều kiện go.

### 15.2. Khi nào phải no-go?

- Có sai lệch đối tác/chứng từ dù tổng tiền khớp.
- Có khoản mở bị nạp trùng hoặc thiếu.
- Mapping chưa được phê duyệt hoặc có khóa nguồn không duy nhất.
- Posting behavior chưa rõ dẫn tới nguy cơ trùng GL.
- Không hoàn tất đối soát trước mốc quyết định quay lui.
- Không còn đủ cửa sổ rollback, xác minh và dự phòng.
- Chủ nghiệp vụ không ký số liệu hoặc khả năng phục hồi chưa được chứng minh.

### 15.3. Quy trình rollback trong diễn tập

1. Ban chỉ đạo/incident authority ra quyết định no-go và ghi timestamp.
2. Dừng batch, interface và thao tác mới ở đích.
3. Khóa bằng chứng run log và trạng thái hiện tại.
4. Khôi phục theo runbook đã diễn tập; không tự chạy lại migration trên hệ thống đang chuyển đổi.
5. Xác minh hệ cũ hoặc môi trường được chọn đã phục hồi.
6. Kiểm tra số dư, open items, quyền, kết nối và tác vụ nền.
7. Ghi nhận giao dịch ngoại tuyến và xử lý OFF-09 đúng một lần trên hệ thống được mở.
8. Thông báo quyết định hoãn, nguyên nhân, owner và kế hoạch diễn tập tiếp theo.

Không xóa log R1 hoặc các dấu vết lỗi trong quá trình rollback. Chúng là bằng chứng cho defect, quyết định và hành động khắc phục.

## 16. Vai trò và chữ ký bàn giao

### 16.1. Trách nhiệm xác nhận

| Vai trò | Phần phải xác nhận |
|---|---|
| **Trưởng tài chính** | Đối chiếu công nợ, tài khoản đối chiếu, GL, bảng cân đối thử và cách xử lý số dư trùng |
| **Trưởng kho** | Số lượng, giá trị, item, kho/vị trí, lot/serial và trạng thái tồn |
| **Trưởng vận hành** | Thời gian diễn tập, tác vụ/interface, cửa sổ phục hồi và khả năng đưa hệ thống trở lại |
| **Data/Migration Lead** | Mapping, source/target keys, run log, số lượng và reconciliation |
| **IT/Technical Lead** | Công cụ migration đúng phương án, kết nối, quyền, backup/restore và kỹ thuật cutover |
| **Chủ nghiệp vụ** | Chấp nhận số liệu và quy trình có thể tiếp tục vận hành |
| **Ban chỉ đạo** | Quyết định go/no-go, hoãn hoặc rollback cuối cùng |

### 16.2. Ba loại hồ sơ không được gộp

- **Biên bản quyết định dự án:** ghi go/no-go, hoãn/rollback, thời điểm, lý do, người quyết định và điều kiện tiếp theo.
- **Nhật ký kỹ thuật:** ghi tool, run ID, batch, mapping version, log lỗi, số lượng, checksum và hành động.
- **Xác nhận nghiệp vụ:** ghi Finance, Warehouse, Operations và business owner đã đối chiếu nội dung nào, kết quả gì và ngoại lệ nào còn mở.

Một run log thành công không thay thế chữ ký nghiệp vụ. Một biên bản họp không thay thế log kỹ thuật. Cả ba loại hồ sơ cần liên kết cùng migration run ID và thời điểm.

### 16.3. Bằng chứng cần lưu

Lưu ít nhất:

- Mã lượt chạy, phương án migration và môi trường đích.
- Source snapshot, timestamp, query/scope và record count.
- Khóa sai và khóa đúng; mapping trước/sau.
- Báo cáo chênh lệch R1 và R2 theo đối tác/chứng từ/tài khoản.
- Run log, lỗi, reset/reversal và kết quả chạy lại.
- Bằng chứng xác minh bảng cân đối thử và tài khoản đối chiếu.
- Người thực hiện, người kiểm tra và người phê duyệt.
- Quyết định cuối và xác nhận khôi phục/go-live.
- Danh sách OFF-09, target transaction ID và đối soát sau mở.

## 17. Bộ kiểm thử cho CD-09

| Test ID | Kịch bản | Kết quả mong đợi |
|---|---|---|
| CD09-01 | Kiểm tra trial balance nguồn | Nợ 350 = Có 350 |
| CD09-02 | Nạp AR-01 và AR-02 với mapping đúng | 80 ở BP-A, 50 ở BP-B |
| CD09-03 | Chuẩn hóa A-09 và B-09 | Không làm mất tiền tố; hai source key vẫn phân biệt |
| CD09-04 | Tái hiện mapping R1 bị hoán đổi | Phát hiện BP-A −30, BP-B +30 dù tổng AR = 130 |
| CD09-05 | So hạn thanh toán | AR-01 quá hạn tại 30/09; AR-02 chưa đến hạn |
| CD09-06 | Nạp AP-01 | 70 ở BP-C, trạng thái chưa thanh toán |
| CD09-07 | Nạp ST-01 | 100 chiếc, giá trị 60, đúng PL1/K01/M01/L01 |
| CD09-08 | Nạp FA-01 | Cost 120, depreciation 30, NBV 90; không post thêm 90 |
| CD09-09 | Nạp BK-01 | NH-01 có 40, khớp sao kê |
| CD09-10 | Nạp open items tạo số dư control account | Không nạp thêm số dư tổng tương ứng trong GL |
| CD09-11 | Chạy lại cùng input sau reset/reversal hợp lệ | Mỗi source key chỉ có một dòng đúng |
| CD09-12 | Bỏ trường bắt buộc của BP-B trong nhánh riêng | BP-B và AR-02 bị từ chối/giữ lại; retry sau khi sửa đúng dependency |
| CD09-13 | Thu thử 20 cho AR-01 sau R2 | BP-A còn 60, BP-B còn 50, bank tăng 40 lên 60 |
| CD09-14 | Đưa OFF-09 vào hệ thống được chọn | Chỉ có một giao dịch, không nằm trong snapshot 20:00 |
| CD09-15 | Quyết định tại 22:10 theo ước lượng 23:10 | No-go/hoãn; bắt đầu khôi phục không muộn hơn 22:45 |
| CD09-16 | Diễn tập độc lập R2 xong trước 22:35 | Chỉ xem xét go khi đủ số dư, quyền, kết nối, phục hồi và nhân sự |

Mỗi test cần lưu input, precondition, source key, target key, expected/actual, run ID, timestamp, người thực hiện và evidence. Không chỉ đánh dấu PASS theo tổng số dư.

## 18. Bài tập thực hành

Sử dụng bộ dữ liệu CD-09 ở mục 10 và nhật ký diễn tập ở mục 14.

### Đề bài

1. Tính tổng Nợ và tổng Có của trial balance tại cut-off 20:00 ngày 30/09/2026.
2. Nếu AR open-item load tự tạo số dư AR control 130 và AP open-item load tự tạo số dư AP control 70, những dòng tổng nào phải loại khỏi GL opening upload?
3. Với FA-01, giải thích vì sao không được post thêm 90 triệu vào GL.
4. Tính chênh lệch R1 theo từng BP với quy ước đích trừ nguồn. Vì sao tổng AR bằng 130 không làm R1 đạt?
5. Khi BP-B thiếu trường bắt buộc, AR-02 phải được xử lý thế nào và cần nạp lại theo thứ tự nào?
6. Tính mốc quyết định cuối để bắt đầu rollback nếu cần 45 phút khôi phục, 15 phút xác minh và 15 phút dự phòng trước 00:00.
7. Tại 22:10, nếu sửa và chạy R2 mất 40 phút, kiểm chứng 20 phút, nên tiếp tục hay hoãn? Giải thích.
8. Sau R2, thu thử 20 triệu từ AR-01. Tính số dư còn lại của BP-A, BP-B và số dư NH-01.
9. OFF-09 phát sinh lúc 21:55 phải được xử lý thế nào để không bị bỏ sót hoặc ghi hai lần?
10. Nêu các chữ ký nghiệp vụ và hồ sơ kỹ thuật cần có trước khi ban chỉ đạo quyết định go-live.

### Gợi ý tự đối chiếu

1. Nợ = AR 130 + tồn kho 60 + nguyên giá 120 + tiền 40 = **350**. Có = hao mòn 30 + AP 70 + vốn 250 = **350**.
2. Loại tổng AR 130 và AP 70 khỏi GL upload nếu open-item loads đã tạo đúng các số dư control account đó. Các tài khoản khác được xử lý theo posting mode thực tế.
3. 90 là giá trị còn lại 120 − 30. Trial balance đã có Nợ nguyên giá 120 và Có hao mòn 30; post thêm 90 sẽ ghi nhận trùng giá trị tài sản.
4. BP-A: 50 − 80 = **−30**. BP-B: 80 − 50 = **+30**. Tổng chênh lệch 0 nhưng khách hàng và hạn thanh toán bị hoán đổi; đối soát phải theo BP/chứng từ.
5. Đánh dấu BP-B/AR-02 bị từ chối hoặc chờ dependency. Bổ sung và phê duyệt BP-B trước, sau đó retry AR-02 theo đúng migration key; không gán sang BP-A.
6. 45 + 15 + 15 = 75 phút; 00:00 trừ 75 phút là **22:45**.
7. R2 chỉ được xác minh lúc 23:10, sau mốc rollback 22:45. Theo diễn tập, phải no-go/hoãn và bắt đầu khôi phục trước hoặc tại 22:45, không chờ 23:10.
8. BP-A còn 80 − 20 = **60**; BP-B còn **50**; NH-01 tăng 40 + 20 = **60**. Giao dịch thử sau cut-off không thuộc snapshot 20:00.
9. Ghi OFF-09 vào offline register, không cộng vào snapshot 20:00; sau khi mở giao dịch, nhập đúng một lần trên hệ thống được chọn, lưu target transaction ID và đối soát hai hệ thống.
10. Trưởng tài chính ký công nợ/GL; trưởng kho ký số lượng/giá trị; trưởng vận hành xác nhận thời gian/khả năng phục hồi; migration/IT lưu mapping, run log và reconciliation; chủ nghiệp vụ chấp nhận số liệu; ban chỉ đạo ký quyết định cuối.

## 19. Sai lầm thường gặp khi nạp số dư và open items

| Sai lầm | Hệ quả | Cách phòng tránh |
|---|---|---|
| Nạp GL tổng rồi nạp open items có posting | AR/AP hoặc tồn kho bị ghi nhận hai lần | Ma trận posting mode theo từng tài khoản |
| Loại số dư GL dù open-item load không post | GL thiếu số dư | Xác minh công cụ tạo hay không tạo bút toán |
| Coi trial balance cân là đủ | Sai BP, chứng từ hoặc hạn thanh toán không bị phát hiện | Reconcile theo khóa, đối tác và chứng từ |
| Rút gọn source key | Nhiều khách hàng/nhà cung cấp bị gộp nhầm | Giữ raw key và dùng composite migration key |
| Nạp lại R1 mà không reset/reverse | Khoản sai và đúng cùng tồn tại | Giữ log R1, reset/reversal hợp lệ rồi chạy R2 |
| Retry không idempotent | Tạo open item hoặc GL posting trùng | Migration key duy nhất và kiểm soát already processed |
| Nạp open item trước master dependency | Sai target hoặc bị từ chối không rõ nguyên nhân | Nạp/duyệt master trước, xử lý dependency |
| Bỏ qua due date/status | Tuổi nợ và collection sai | Đối chiếu document date, due date và status |
| Ghi thêm net book value vào GL | Tài sản bị ghi trùng | Đối chiếu cost, accumulated depreciation và NBV |
| Gộp log hai phương án migration | Không truy vết được công cụ và lượt chạy | Mỗi phương án có tool/run log riêng |
| Dùng Migration Cockpit nạp lại hệ thống đã conversion | Có thể ghi lặp hoặc sai quy trình chuyển đổi | Dùng công cụ/log đúng phương án; không nạp lại trái quy trình |
| Chờ quá mốc rollback | Không đủ thời gian khôi phục và xác minh | Tính decision point trước cutover và tuân thủ mốc |
| Đưa giao dịch sau cut-off vào opening snapshot | Sai thời điểm và có nguy cơ ghi hai lần | Offline register và nhập một lần sau khi mở |

## 20. Checklist nghiệm thu chuyển số dư và khoản mở

- [ ] Cut-off có ngày, giờ, timezone, legal entity và scope rõ ràng.
- [ ] Source snapshot có timestamp, record count, trial balance và bằng chứng phục hồi.
- [ ] Đã xác định posting mode cho AR, AP, Inventory, Fixed Assets và Bank.
- [ ] Ma trận tài khoản nêu rõ số dư GL nào được tạo từ subledger và phải loại khỏi GL upload.
- [ ] Không ghi thêm net book value nếu GL đã có nguyên giá và hao mòn lũy kế.
- [ ] Raw source keys được giữ nguyên; mapping có target key và người phê duyệt.
- [ ] Master data/dependency sẵn sàng trước open-item load.
- [ ] Mỗi batch có run ID, mapping version, số lượng, tổng giá trị và log.
- [ ] Retry idempotent; không nạp chồng bản ghi sai.
- [ ] Đối soát control totals, key/identity, document-level và GL-to-subledger.
- [ ] Không còn sai lệch khóa, số lượng hoặc tiền trên bất kỳ khoản mở nào trong scope.
- [ ] R1/defect được giữ log; R2 chỉ chạy sau reset/reversal hợp lệ.
- [ ] Nhánh thiếu trường BP-B được kiểm thử từ chối và retry đúng dependency.
- [ ] Hai phương án migration dùng công cụ và nhật ký riêng.
- [ ] Không nạp lại bằng Migration Cockpit vào hệ thống đã được chuyển đổi.
- [ ] Mốc rollback, thời gian khôi phục, xác minh và dự phòng được tính trước.
- [ ] OFF-09 được ghi trong offline register và nhập đúng một lần sau khi mở.
- [ ] Finance, Warehouse, Operations và các owner ký phần trách nhiệm.
- [ ] Ban chỉ đạo ghi quyết định go/no-go, hoãn hoặc rollback.
- [ ] Sau mở hệ thống, đối soát offline register, tác vụ nền, interface và số dư mới.

**Điểm cốt lõi:** Ngăn ghi nhận lặp không chỉ là loại một dòng tổng khỏi file GL. Nhóm dự án phải biết từng open item có tự tạo bút toán hay không, giữ nguyên khóa nguồn, kiểm tra đúng đối tượng và chứng từ, kiểm soát chạy lại, rồi đối chiếu sổ phụ với GL. Khi lỗi R1 vẫn cân tổng, đối soát theo từng BP và chứng từ mới phát hiện được. Khi cửa sổ phục hồi có hạn, mốc quyết định phải được tính trước và tuân thủ; giao dịch sau cut-off như OFF-09 phải được theo dõi riêng và nhập đúng một lần.
