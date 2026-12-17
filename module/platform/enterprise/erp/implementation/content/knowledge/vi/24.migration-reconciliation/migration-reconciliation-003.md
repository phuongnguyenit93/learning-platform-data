# Đối chiếu số dư nguồn với đích trước hoặc sau chuyển đổi

## 1. Mục tiêu và bối cảnh đối soát migration

Trong **ERP_IMPLEMENTATION**, đối soát dữ liệu là bước chứng minh rằng thông tin được chuyển từ hệ thống nguồn sang ERP đích vẫn đúng về số lượng, giá trị, danh tính đối tượng, trạng thái và quan hệ nghiệp vụ. Một lệnh nạp thành công hoặc một bảng cân đối thử vẫn cân không đủ để kết luận migration chính xác. Dữ liệu có thể được gắn nhầm khách hàng, sai tài khoản, sai kho hoặc sai hạn thanh toán trong khi tổng tiền toàn hệ thống không đổi.

Đối soát cần được thực hiện **trước khi chuyển** để xác nhận baseline nguồn, trong quá trình chạy thử để phát hiện lỗi mapping/transform, sau khi nạp để xác nhận đích và sau khi mở hệ thống để kiểm tra giao dịch phát sinh. Mỗi thời điểm có mục tiêu và bằng chứng riêng.

Bài học này tập trung vào việc đối chiếu số dư nguồn với đích trước hoặc sau chuyển đổi, gồm:

- Chốt số liệu nguồn tại một thời điểm và định nghĩa phạm vi đối soát.
- So sánh theo khóa nghiệp vụ, đối tượng, tài khoản, tiền tệ, số lượng và trạng thái.
- Phân tích chênh lệch thay vì chỉ so tổng toàn hệ thống.
- Phát hiện trường hợp tổng số vẫn khớp nhưng dữ liệu bị gán nhầm.
- Xử lý lỗi mapping, reset/reversal hợp lệ và chạy lại migration không tạo bản ghi trùng.
- Kiểm tra bản ghi bị từ chối và thứ tự nạp đối tượng cha–con.
- Đối soát số dư GL với subledger và tránh nạp trùng số dư tổng.
- Đặt mốc quyết định go/no-go dựa trên thời gian còn lại để khôi phục.
- Lưu riêng nhật ký kỹ thuật, báo cáo đối soát, xác nhận nghiệp vụ và quyết định của ban chỉ đạo.

Sau bài học, người học có thể thiết kế một gói đối soát đủ để Finance, Warehouse, Operations và IT cùng xác nhận dữ liệu đích trước khi mở giao dịch.

## 2. Đối soát là gì và phải chứng minh điều gì?

Đối soát (*reconciliation*) là việc so sánh hai tập dữ liệu hoặc hai trạng thái của cùng một đối tượng theo quy tắc xác định, tìm sai lệch và giải thích/khắc phục chúng bằng bằng chứng.

Trong migration ERP, cần chứng minh ít nhất năm khía cạnh:

1. **Completeness – đầy đủ:** mọi bản ghi thuộc phạm vi đều được nạp, cách ly hoặc loại trừ theo quyết định có ghi nhận.
2. **Accuracy – chính xác:** giá trị, số lượng, trạng thái, ngày và thuộc tính được chuyển đúng.
3. **Identity – đúng danh tính:** mỗi bản ghi nguồn được liên kết tới đúng đối tượng đích.
4. **Referential integrity – toàn vẹn tham chiếu:** giao dịch gắn đúng khách hàng, nhà cung cấp, tài khoản, hàng hóa, kho, pháp nhân và chứng từ liên quan.
5. **Financial/operational consistency – nhất quán:** tổng số dư và các chi tiết subledger/operational khớp với nhau, không ghi nhận thiếu hoặc trùng.

Một hệ thống có thể đạt tổng Nợ bằng tổng Có nhưng vẫn sai danh tính khách hàng. Một kho có tổng số lượng đúng nhưng hàng bị chuyển nhầm vị trí hoặc lô. Một open item có số tiền đúng nhưng hạn thanh toán sai có thể khiến thu hồi công nợ bị lệch. Vì vậy, đối soát phải có nhiều cấp độ, từ tổng quan tới từng khóa nghiệp vụ.

## 3. Phân biệt các mốc đối soát

Không nên gom tất cả kiểm tra vào một báo cáo “trước/sau” chung. Mỗi mốc trả lời một câu hỏi khác nhau.

| Mốc | Mục tiêu | Bằng chứng điển hình |
| --- | --- | --- |
| **Source baseline** | Chốt trạng thái nguồn tại thời điểm cắt | Snapshot, trial balance, open item register, stock listing |
| **Pre-load validation** | Kiểm tra dữ liệu đã extract, chuẩn hóa và mapping trước khi nạp | Profiling, mapping validation, rejected-record report |
| **Post-load reconciliation** | Xác nhận dữ liệu đích sau mỗi batch | Load log, target extract, source-to-target comparison |
| **Cutover reconciliation** | Xác nhận số dư và giao dịch mở tại mốc chuyển đổi | Signed reconciliation pack, exception register |
| **Post-go-live reconciliation** | Kiểm tra giao dịch đầu tiên và delta sau khi mở hệ thống | Operational report, interface log, bank/warehouse reconciliation |

~~~~mermaid
flowchart TD
    A["Chốt source baseline"] --> B["Extract, profile và mapping"]
    B --> C["Validate và nạp theo dependency"]
    C --> D["Đối soát target theo tổng và từng khóa"]
    D --> E{"Đạt và còn đủ cửa sổ?"}
    E -->|Không| F["Giữ log, sửa/reset hoặc khôi phục theo runbook"]
    F --> B
    E -->|Có| G["Business sign-off và quyết định go"]
    G --> H["Mở hệ thống, theo dõi delta"]
    H --> I["Đối soát giao dịch phát sinh sau cutover"]
~~~~

### 3.1. Source baseline phải có thời điểm rõ

Mỗi số liệu nguồn cần gắn với:

- Ngày, giờ và múi giờ.
- Pháp nhân, sổ, kỳ, kho hoặc phạm vi nghiệp vụ.
- Trạng thái giao dịch được đưa vào.
- Nguồn trích xuất và người chịu trách nhiệm.
- Phương pháp lấy số liệu (báo cáo chuẩn, snapshot, query được kiểm soát).
- Batch ID hoặc mã lần chạy.
- Người kiểm tra và thời điểm ký.

Nếu nguồn tiếp tục phát sinh giao dịch trong lúc trích xuất, cần xác định cơ chế freeze hoặc delta extraction. Không thể so sánh một báo cáo nguồn lúc 20:00 với dữ liệu đích bao gồm thêm giao dịch lúc 21:00 mà không phân định phần delta.

### 3.2. Ngày nghiệp vụ và thời điểm hệ thống nhận

Một sự kiện có thể phát sinh trước cutover nhưng được đồng bộ sau cutover. Ví dụ phiếu kho ghi nhận lúc 19:55 nhưng message chỉ đến ERP lúc 20:10. Phải phân biệt ngày nghiệp vụ, thời điểm nguồn ghi, thời điểm đích nhận và thời điểm posting. Không tự coi mọi bản ghi nhận sau giờ cắt là giao dịch kỳ mới.

## 4. Chốt phạm vi và quy tắc so sánh

Trước khi so sánh, hai bên phải thống nhất **đang so cái gì**. Một báo cáo nguồn và một báo cáo đích có thể khác nhau do bộ lọc, thời điểm, trạng thái hoặc cách tổng hợp, không nhất thiết do migration.

### 4.1. Các chiều phạm vi

- Pháp nhân/company code và sổ kế toán.
- Kỳ tài chính, ngày hạch toán và ngày nghiệp vụ.
- Tài khoản GL và chiều phân tích (cost center, profit center, project).
- Khách hàng, nhà cung cấp, hóa đơn và tiền tệ.
- Mã hàng, kho, vị trí, lô/serial và trạng thái tồn.
- Tài sản, sổ tài sản và ngày khấu hao.
- Loại chứng từ, trạng thái mở/đóng và ngày đến hạn.
- Batch, source system, migration run và target tenant.

### 4.2. Định nghĩa phép so sánh

Mỗi phép đối soát cần ghi:

- Khóa ghép (*matching key*).
- Giá trị nguồn và giá trị đích.
- Chiều dấu chênh lệch.
- Đơn vị tiền/số lượng và độ chính xác.
- Dung sai cho phép, nếu có.
- Quy tắc xử lý bản ghi thiếu ở một bên.
- Cách xử lý nhiều bản ghi nguồn ghép vào một bản ghi đích.
- Owner chịu trách nhiệm giải thích.

Trong bài này, khi nói chênh lệch theo đối tượng sẽ dùng quy ước:

~~~~text
Variance = Destination value - Source expected value
~~~~

Vì vậy, số âm nghĩa là đích thấp hơn nguồn theo chiều đang so; số dương nghĩa là đích cao hơn nguồn. Không được đổi quy ước dấu giữa các báo cáo.

## 5. Các cấp độ đối soát

### 5.1. Cấp tổng quan

Kiểm tra tổng Nợ/Có, tổng số dư theo sổ, tổng tồn kho, tổng AR/AP hoặc tổng số lượng. Đây là lớp đầu tiên để phát hiện sai lệch lớn.

### 5.2. Cấp tài khoản và miền dữ liệu

So sánh theo GL account, pháp nhân, tiền tệ, kho, nhóm hàng, khách hàng, nhà cung cấp hoặc sổ tài sản. Lớp này xác định chênh lệch nằm ở miền nào.

### 5.3. Cấp đối tượng và chứng từ

So sánh từng invoice, PO, asset, item/batch, payment hoặc document reference. Đây là cấp cần thiết để xác nhận danh tính, hạn thanh toán, trạng thái và số còn lại.

### 5.4. Cấp thuộc tính

Kiểm tra các trường có thể không làm thay đổi tổng tiền nhưng ảnh hưởng vận hành:

- Customer/vendor ID.
- Invoice number và due date.
- Currency và exchange rate.
- UoM, quantity và conversion factor.
- Plant, warehouse, bin, lot/serial.
- Asset number, useful life và depreciation key.
- Posting date, document date và status.
- Approval history và owner.

Không dùng kết quả cấp tổng quan thay cho kiểm tra chi tiết ở các đối tượng trọng yếu.

## 6. Thiết kế khóa ghép và quy tắc matching

### 6.1. Khóa nguồn và khóa đích

Migration thường đổi mã hoặc cấu trúc. Vì vậy, không phải lúc nào cũng so trực tiếp source ID với target ID. Cần bảng mapping được phê duyệt, giữ cả khóa nguồn và khóa đích.

Một matching key có thể gồm:

- Source system + source document ID.
- Target document ID.
- Business partner mapping.
- Company/legal entity.
- Document type + fiscal year + document number.
- Item + warehouse + batch/serial.
- Currency + due date + amount.
- Migration run ID và source row ID.

Không nên ghép chỉ bằng tên đối tác hoặc số tiền. Hai hóa đơn có thể cùng số tiền; một khách hàng có thể có nhiều mã; một chứng từ có thể được tách thành nhiều dòng ở hệ thống đích.

### 6.2. Ưu tiên khóa ghép

Có thể dùng thứ tự:

1. Khóa nguồn duy nhất được lưu làm external reference ở đích.
2. Mapping source ID–target ID đã được Data Owner duyệt.
3. Bộ khóa nghiệp vụ kết hợp (pháp nhân, loại chứng từ, số chứng từ, năm tài chính).
4. Các thuộc tính bổ trợ như đối tác, ngày, tiền tệ, số tiền và hạn thanh toán.
5. Đưa vào exception nếu không đủ căn cứ.

Tên gần giống hoặc số tiền trùng không phải bằng chứng đủ để tự động ghép.

### 6.3. Một-một, nhiều-một và một-nhiều

- **1:1:** một bản ghi nguồn tương ứng một bản ghi đích; so sánh từng khóa và thuộc tính.
- **N:1:** nhiều bản ghi nguồn được hợp nhất; phải so sánh theo nhóm mapping và giữ danh sách source ID.
- **1:N:** một bản ghi nguồn được tách; cần quy tắc phân bổ và kiểm tra tổng các bản ghi đích bằng bản ghi nguồn.
- **No match:** không tìm thấy bản ghi tương ứng; điều tra thiếu, loại trừ, mapping hoặc thứ tự load.

Với 1:N, kiểm tra tổng giá trị không đủ nếu chia sai đối tượng. Với N:1, kiểm tra count không đủ nếu hai nguồn cùng bị nạp hai lần vào một target.

## 7. Control totals và công thức đối soát

### 7.1. Tổng kiểm soát

Một control total có thể là:

- Số lượng bản ghi.
- Tổng tiền theo tiền tệ.
- Tổng Nợ/Có.
- Tổng số dư theo tài khoản.
- Tổng số lượng tồn theo item/kho/lô.
- Tổng giá trị tài sản.
- Tổng số open item và tổng số còn lại.
- Tổng giao dịch theo trạng thái.

Mỗi control total phải có cùng phạm vi, cùng thời điểm và cùng đơn vị đo giữa nguồn và đích.

### 7.2. Công thức cơ bản

~~~~text
Record count variance = Target count - Expected target count

Amount variance = Target amount - Source amount after approved mapping

Quantity variance = Target quantity - Source quantity after approved UoM conversion

Open balance = Original amount - Settled/cleared amount

Debit-credit difference = Total debits - Total credits
~~~~

Khi mapping nhiều-một hoặc một-nhiều, expected target count cần được tính theo quy tắc mapping; không mặc định phải bằng số bản ghi nguồn.

### 7.3. Dung sai

Dung sai phải được xác định trước khi chạy đối soát, theo loại dữ liệu:

- Số dư GL trọng yếu và open item: thường yêu cầu khớp chính xác theo đơn vị tiền tệ và quy tắc làm tròn đã duyệt.
- Tồn kho: cần khớp số lượng theo UoM và chiều quản lý; không bù chênh lệch giữa các kho hoặc lô.
- Tỷ giá/định giá: dung sai chỉ được áp dụng theo chính sách kế toán và độ chính xác đã xác định.
- Trường mô tả phụ: có thể có tiêu chí đầy đủ thay vì khớp tuyệt đối.

Không tự đặt dung sai để biến chênh lệch chưa giải thích thành pass. Nếu có dung sai, phải ghi căn cứ, owner và cách xử lý phần vượt ngưỡng.

## 8. Vì sao tổng vẫn khớp nhưng migration vẫn sai?

Một tổng đúng có thể che giấu lỗi mapping. Đây là lý do cần đối soát theo danh tính và chứng từ.

Ví dụ, hai khách hàng có số dư 80 và 50 triệu. Nếu migration hoán đổi hai mã đích, tổng AR vẫn là 130 triệu nhưng từng khách hàng sai. Tương tự:

- Tồn kho tổng 1.000 chiếc đúng nhưng 300 chiếc bị chuyển nhầm kho.
- Tổng AP đúng nhưng hóa đơn bị gán nhầm nhà cung cấp.
- Tổng tài sản ròng đúng nhưng asset number và cost center bị hoán đổi.
- Tổng tiền gửi đúng nhưng số dư bị gán nhầm tài khoản ngân hàng.
- Trial balance cân nhưng một khoản công nợ quá hạn được chuyển sang khách hàng khác.

Đối soát phải trả lời không chỉ “tổng có khớp không?” mà còn “đúng đối tượng nào, đúng chứng từ nào, đúng trạng thái nào và đúng ngày nào?”.

## 9. Đối soát GL với subledger và tránh nạp trùng

Đây là một điểm kiểm soát đặc biệt quan trọng khi chuyển số dư đầu kỳ.

### 9.1. Hai cách nạp cần phân biệt

**Cách A – subledger tạo số dư tài khoản kiểm soát:**

- Nạp open AR/AP theo từng đối tác/hóa đơn.
- ERP đích tạo bút toán hoặc số dư tài khoản kiểm soát theo cơ chế migration đã thiết kế.
- Không nạp thêm một số dư GL tổng tương ứng lần nữa.

**Cách B – GL opening balance được nạp riêng:**

- Nạp số dư tài khoản kiểm soát theo cơ chế GL đã được phê duyệt.
- Nạp chi tiết open item theo chế độ không tạo thêm posting hoặc dùng tài khoản/clearing design đã kiểm thử.
- Đối chiếu tổng open item với GL control account.

Không trộn hai cách nếu không có cơ chế offset/clearing được thiết kế. Nếu open item đã tạo số dư tài khoản đối chiếu, nạp thêm số dư tổng tương ứng sẽ ghi nhận trùng.

### 9.2. Đối chiếu các tài khoản kiểm soát

- AR control account với tổng open AR theo khách hàng, tiền tệ và pháp nhân.
- AP control account với tổng open AP theo nhà cung cấp, tiền tệ và pháp nhân.
- Inventory control account với inventory subledger theo phương pháp định giá.
- Fixed Asset GL với sổ tài sản theo nguyên giá và hao mòn lũy kế.
- Bank/cash GL với số dư đã đối chiếu sao kê và các khoản đang chuyển.

Không chỉ so số tổng; cần kiểm tra theo tài khoản, pháp nhân, tiền tệ và chiều phân tích được quản lý.

### 9.3. Giá trị tài sản ròng và cấu trúc GL

Sổ tài sản có thể hiển thị giá trị còn lại, trong khi GL lưu nguyên giá ở bên Nợ và hao mòn lũy kế ở bên Có. Ví dụ tài sản có nguyên giá 120, hao mòn lũy kế 30, giá trị còn lại 90. Giá trị 90 trong danh sách tài sản là giá trị ròng; không được cộng thêm 90 vào GL nếu GL đã có nguyên giá 120 và hao mòn 30.

## 10. Phân tích chênh lệch theo nguyên nhân

Không nên chỉ ghi “variance = 30” rồi đóng báo cáo. Mỗi chênh lệch cần phân loại và có owner.

| Nhóm nguyên nhân | Ví dụ | Hướng xử lý |
| --- | --- | --- |
| Mapping sai | Hai customer ID bị hoán đổi | Sửa mapping có phê duyệt, reset/reverse hợp lệ và chạy lại |
| Bản ghi thiếu | Một invoice không được nạp | Kiểm tra extract, validation và reject log |
| Bản ghi trùng | Batch chạy lại tạo hai open item | Dừng batch, xác định bản hợp lệ và xử lý duplicate có audit |
| Sai phép tính | UoM, tỷ giá hoặc rounding khác | Sửa rule và tính lại theo version |
| Sai thời điểm | Giao dịch sau snapshot xuất hiện ở đích | Phân loại delta, không trộn vào opening balance |
| Sai trạng thái | Hóa đơn đã trả nhưng vẫn open | Xác minh payment/clearing và điều chỉnh trạng thái |
| Sai quan hệ | PO đúng tiền nhưng sai vendor | Sửa tham chiếu và kiểm tra chứng từ liên quan |
| Sai load order | Child nạp trước parent | Nạp parent, sau đó retry child theo dependency |
| Khác phạm vi | Báo cáo nguồn có pháp nhân khác | Chuẩn hóa filter và chạy lại comparison |
| Chênh lệch hợp lệ | Làm tròn được policy cho phép | Lưu căn cứ và phê duyệt theo dung sai |

### 10.1. Phân loại mức độ

- **Critical:** sai danh tính đối tác, tài khoản, số tiền, số lượng, quyền sở hữu, thuế hoặc open item; chặn go-live cho phạm vi bị ảnh hưởng.
- **Major:** ảnh hưởng quy trình/báo cáo quan trọng, cần owner quyết định trước cutover.
- **Minor:** trường mô tả phụ hoặc sai lệch được policy cho phép; vẫn cần ghi nhận và theo dõi.
- **Informational:** khác biệt đã biết, có căn cứ và không ảnh hưởng mục tiêu đã duyệt.

Một sai lệch nhỏ về số tiền vẫn có thể là Critical nếu nó làm sai khách hàng, tài khoản hoặc chứng từ phải thu. Mức độ không chỉ dựa trên số tiền.

## 11. Quản lý migration run, log và chạy lại an toàn

### 11.1. Mỗi lần chạy phải có định danh

Lưu tối thiểu:

- Migration run ID và batch ID.
- Source snapshot/extract ID.
- Target tenant/environment.
- Mapping version và transformation rule version.
- Thời điểm bắt đầu/kết thúc.
- Tổng số record đọc, accepted, rejected, skipped và retried.
- Error/reject code.
- Người thực hiện, người kiểm tra và phê duyệt.
- Báo cáo đối soát gắn với đúng run ID.

Không ghép log của R1 và R2 thành một kết quả tổng không thể phân biệt.

### 11.2. Rerun phải idempotent

Chạy lại cùng một input không được tạo thêm một bản ghi target cho cùng source key. Cần kiểm soát bằng source ID, business key, run ID và cơ chế upsert/duplicate handling được phê duyệt.

Trước khi chạy lại sau một lỗi dữ liệu:

1. Giữ log và kết quả lần chạy lỗi.
2. Xác định chính xác bản ghi sai và phạm vi ảnh hưởng.
3. Sửa mapping/rule ở phiên bản mới.
4. Dùng thủ tục reset hoặc reversal hợp lệ trong môi trường thử.
5. Xác nhận trạng thái target trước khi nạp lại.
6. Chạy lại với cùng input và version mapping đã sửa.
7. Kiểm tra mỗi source key chỉ có một target record hợp lệ.
8. Đối soát lại cả tổng và chi tiết.

Không xóa thủ công dữ liệu đích hoặc nạp chồng chỉ để làm cho số tổng trông đúng. Với hệ thống đã chuyển đổi, phải dùng công cụ và quy trình phục hồi/điều chỉnh được phê duyệt; không tùy tiện chạy lại công cụ migration lên hệ thống đang phục vụ.

### 11.3. Nhật ký không thay thế báo cáo đối soát

- **Load log:** công cụ đã đọc/nạp/từ chối bản ghi nào.
- **Reconciliation report:** dữ liệu nguồn và đích khớp/lệch ở đâu.
- **Exception register:** sai lệch nào đang mở, ai xử lý.
- **Business sign-off:** chủ dữ liệu xác nhận kết quả nghiệp vụ.
- **Decision record:** ai quyết định go/no-go, hoãn hoặc khôi phục.

Các loại bằng chứng này có liên hệ nhưng không thay thế lẫn nhau.

## 12. Đối soát theo từng miền dữ liệu

### 12.1. AR và AP

Kiểm tra theo đối tác và từng chứng từ:

- Customer/vendor ID và mapping.
- Số hóa đơn, ngày hóa đơn, ngày đến hạn.
- Tiền tệ và số tiền gốc.
- Đã thu/đã trả, số còn lại.
- Credit note, offset, dispute và payment block.
- Tài khoản kiểm soát và pháp nhân.

Một tổng AR đúng không đủ nếu khoản quá hạn thuộc nhầm khách hàng. Một tổng AP đúng không đủ nếu hóa đơn chưa thanh toán bị gán nhầm nhà cung cấp.

### 12.2. Inventory

Kiểm tra theo item, plant, warehouse, bin, batch/serial, trạng thái và UoM:

- Số lượng theo đơn vị gốc và đơn vị cơ sở.
- Giá trị tồn theo phương pháp định giá.
- Hàng ký gửi, hàng giữ chất lượng, hàng hỏng.
- Hàng đang đi đường và transfer mở.
- Tồn khả dụng so với tồn vật lý.
- Tổng giá trị inventory so với GL.

Không bù thiếu ở kho A bằng thừa ở kho B nếu hai kho không thể thay thế cho nhau.

### 12.3. Fixed Assets

Đối chiếu theo asset number và sổ:

- Nguyên giá.
- Hao mòn lũy kế.
- Giá trị còn lại.
- Ngày đưa vào sử dụng.
- Thời gian/phương pháp khấu hao còn lại.
- Cost center, location và owner.
- Tài sản đang xây dựng và giao dịch mở.

Nếu số dư GL dùng nguyên giá và hao mòn riêng, so với sổ tài sản theo từng thành phần; không chỉ so giá trị ròng.

### 12.4. Bank và cash

Đối chiếu số dư với sao kê tại cùng thời điểm, cộng/trừ các khoản đang chuyển hoặc chưa đối chiếu theo quy tắc. Lệnh thanh toán đã gửi ngân hàng nhưng chưa có kết quả cần được kiểm tra trạng thái để tránh phát hành lần hai. Lịch sử giao dịch ngân hàng có thể nằm trong archive, nhưng số dư và open reconciliation items cần đủ chi tiết để tiếp tục.

### 12.5. Master data và quyền

Kiểm tra count và mapping của business partner, item, UoM, cost center, warehouse, GL account, user và role. Xác nhận đối tượng cha đã tồn tại trước khi nạp giao dịch con. Kiểm tra quyền truy cập theo pháp nhân/kho/đơn vị; một số dư đúng nhưng người dùng sai quyền vẫn là lỗi cutover.

## 13. Kiểm tra bản ghi bị từ chối và thứ tự tải

Một bản ghi bị từ chối không nên bị bỏ qua khỏi đối soát. Nó phải có lý do, owner và phương án xử lý.

### 13.1. Parent–child dependency

Ví dụ invoice/open item tham chiếu business partner. Nếu business partner bị từ chối vì thiếu trường bắt buộc, open item con không thể được nạp hợp lệ. Cần:

1. Ghi nhận parent bị reject và mã lỗi.
2. Không nạp child như thể tham chiếu đã tồn tại.
3. Giữ child trong quarantine/dependency wait.
4. Sửa parent theo xác nhận Data Owner.
5. Nạp lại parent và xác nhận target ID.
6. Nạp child sau khi parent hợp lệ.
7. Đối soát lại số dư và số lượng bản ghi.

Nếu công cụ cho phép nạp child nhưng ghi orphan, vẫn phải giữ child ở trạng thái lỗi; không coi batch hoàn tất.

### 13.2. Thứ tự tải là một phần của kết quả

Báo cáo cần chỉ rõ:

- Parent nào đã nạp.
- Parent nào bị từ chối.
- Child nào đang chờ dependency.
- Batch nào được retry sau khi parent sửa.
- Target key cuối cùng và source reference.
- Tổng số bản ghi còn cách ly.

## 14. Đối soát sau cutover và quản lý delta

### 14.1. Opening snapshot khác với giao dịch sau giờ cắt

Số dư chốt tại 20:00 là ảnh chụp của nguồn ở thời điểm đó. Giao dịch phát sinh sau mốc này phải được quản lý như delta hoặc giao dịch trong freeze, không cộng ngược vào snapshot.

Một register delta nên có:

- Transaction ID và source system.
- Ngày/giờ nghiệp vụ và ngày/giờ ghi nhận.
- Người lập/duyệt.
- Chứng từ hỗ trợ.
- Hệ thống được chọn để ghi nhận.
- Trạng thái đã nhập/chưa nhập.
- Target reference và người đối soát.

### 14.2. Giao dịch ngoại tuyến

Khi hoạt động không thể dừng, có thể phát sinh đơn hoặc chứng từ ngoại tuyến. Cần đánh số, ghi nhận người lập và thời điểm, sau đó nhập **đúng một lần** vào hệ thống được chỉ định khi mở lại giao dịch. Trước khi nhập, kiểm tra xem giao dịch đã được ghi nhận ở hệ thống nào để tránh tạo trùng. Không cộng giao dịch phát sinh sau snapshot vào số dư tại giờ chốt.

### 14.3. Kiểm tra sau mở hệ thống

- Giao dịch đầu tiên theo từng miền được ghi nhận đúng.
- Các interface và tác vụ nền chạy đúng.
- Không có bản ghi delta bị bỏ sót hoặc nhập trùng.
- Số dư sau giao dịch đầu tiên biến động đúng với chứng từ.
- Các khoản open item tiếp tục được thu/chi/đối chiếu.
- Quyền và người trực hỗ trợ sẵn sàng.
- Sai lệch phát sinh được gắn incident/owner và xử lý trong SLA.

## 15. Đặt timebox cho đối soát và quyết định go/no-go

Đối soát cutover diễn ra trong một cửa sổ thời gian có giới hạn. Không thể tiếp tục thử vô thời hạn rồi mới nghĩ tới khôi phục.

### 15.1. Tính ngược từ hạn mở hệ thống

Xác định:

- Deadline phải đưa hệ thống trở lại phục vụ.
- Thời gian khôi phục.
- Thời gian xác minh sau khôi phục.
- Dự phòng tối thiểu.
- Mốc quyết định cuối cùng.

Công thức:

~~~~text
Latest rollback start
= Service restoration deadline
- Recovery duration
- Post-restore verification
- Safety buffer
~~~~

Nếu tổng thời gian cần thiết là 75 phút và deadline là 00:00, mốc bắt đầu khôi phục muộn nhất là 22:45. Đây là **mốc quyết định**, không phải thời điểm bắt đầu cân nhắc lần đầu.

### 15.2. Cửa sổ phải có checkpoint

Mỗi checkpoint cần có:

- Thời gian kế hoạch/thực tế.
- Người chịu trách nhiệm.
- Đầu ra phải có.
- Tiêu chí pass/fail.
- Thời gian còn lại tới deadline.
- Quyết định tiếp tục, dừng, hoãn hoặc khôi phục.

Nếu một bước trễ làm mất thời gian xác minh hoặc dự phòng, phải cập nhật dự báo và quyết định ngay. Không dùng “đã làm gần xong” làm căn cứ bỏ qua kiểm tra.

### 15.3. Điều kiện go/no-go

**Go** chỉ khi:
- Số dư GL và subledger đạt tiêu chí đã duyệt.
- Open item khớp theo đối tác, chứng từ, hạn thanh toán và tài khoản.
- Số lượng/giá trị tồn kho và tài sản được xác nhận.
- Mapping và tham chiếu trọng yếu đúng.
- Không còn lỗi Critical chưa xử lý.
- Quyền, kết nối, interface và tác vụ nền đạt.
- Có thể phục hồi trong cửa sổ cho phép.
- Nhân sự trực và owner nghiệp vụ sẵn sàng ký.

**No-go** nếu:
- Sai danh tính hoặc số tiền của open item.
- Số dư GL/subledger không giải thích được.
- Có bản ghi trùng hoặc bị thiếu trọng yếu.
- Không có đủ thời gian xác minh và dự phòng phục hồi.
- Chủ nghiệp vụ không ký số liệu.
- Quyền, kết nối hoặc khả năng phục hồi chưa được xác nhận.

## 16. Kế hoạch rollback và khôi phục

Rollback là phương án đưa hệ thống về trạng thái có thể phục vụ theo kế hoạch dự phòng. Nó cần được diễn tập, có owner và checkpoint.

### 16.1. Phân biệt reset, reversal và restore

- **Reset test target:** đặt lại môi trường thử có thể reset để chạy lại bài test; chỉ dùng khi môi trường và dữ liệu cho phép.
- **Reversal hợp lệ:** đảo các tác động đã ghi theo chức năng nghiệp vụ/kế toán được hỗ trợ, giữ audit trail.
- **Restore backup/snapshot:** khôi phục hệ thống từ bản phục hồi đã xác minh.
- **Roll-forward correction:** sửa lỗi bằng bản nạp/điều chỉnh mới nếu rollback không phù hợp.

Không dùng reset test target như một phương án rollback cho production. Không xóa dữ liệu trực tiếp để che một lần nạp sai. Với hệ thống đã chuyển đổi, chỉ dùng công cụ phục hồi được phê duyệt và quy trình quản trị thay đổi.

### 16.2. Trình tự khôi phục tham chiếu

1. Ban chỉ đạo hoặc người có thẩm quyền ra quyết định hoãn/rollback.
2. Dừng các tác vụ nạp và giao diện theo runbook.
3. Bảo toàn log, snapshot, mapping version và trạng thái hiện tại.
4. Khôi phục hệ thống hoặc thực hiện reversal theo phương án đã diễn tập.
5. Xác minh khả năng đăng nhập, kết nối và dữ liệu sau khôi phục.
6. Đối chiếu các số dư và giao dịch trọng yếu.
7. Xác định các giao dịch phát sinh trong thời gian freeze/offline.
8. Mở lại hệ thống được chọn và nhập delta đúng một lần.
9. Ghi quyết định, người thực hiện, người kiểm tra và thời điểm.
10. Lập kế hoạch diễn tập lại sau khi sửa nguyên nhân.

## 17. Vai trò, bằng chứng và sign-off

### 17.1. Trách nhiệm theo miền

| Vai trò | Trách nhiệm đối soát |
| --- | --- |
| Trưởng tài chính/Controller | Trial balance, GL, AR/AP, tài khoản kiểm soát và số dư tiền |
| Trưởng kho | Số lượng, giá trị, lô/vị trí, hàng đang đi đường |
| Asset Owner/Finance | Nguyên giá, hao mòn, giá trị còn lại và lịch khấu hao |
| Data Owner | Mapping, master data, source/target identity và exception |
| IT/Migration Lead | Batch, load log, lỗi kỹ thuật, retry và khả năng phục hồi |
| Operations Lead | Thời gian cutover, tác vụ, interface và nhân sự trực |
| Process Owner | Xác nhận quy trình tiếp tục được và các ngoại lệ |
| Ban chỉ đạo | Quyết định go/no-go, hoãn hoặc rollback |

Người thực hiện load không nên là người duy nhất tự xác nhận kết quả nghiệp vụ. Cần phân tách thao tác kỹ thuật, đối soát và sign-off theo chính sách.

### 17.2. Bằng chứng cần lưu

- Source snapshot và báo cáo baseline.
- Mapping version và danh sách source/target key.
- Load run ID, batch log và reject report.
- Báo cáo variance trước/sau, có quy ước dấu.
- Chi tiết open item theo đối tác, chứng từ và due date.
- Trial balance, GL/subledger reconciliation.
- Báo cáo tồn kho và tài sản.
- Danh sách exception, owner, quyết định và trạng thái.
- Kết quả quyền, kết nối, interface và tác vụ nền.
- Kết quả restore/recovery rehearsal.
- Business sign-off theo miền.
- Decision record của ban chỉ đạo.
- Danh sách delta/offline transaction sau snapshot.

### 17.3. Ba loại hồ sơ không được trộn

1. **Nhật ký kỹ thuật:** công cụ làm gì, khi nào, với kết quả nào.
2. **Xác nhận nghiệp vụ:** số dư và trạng thái có đúng để vận hành hay không.
3. **Quyết định dự án:** tiếp tục, hoãn, rollback hoặc chấp nhận ngoại lệ.

Một log báo “load completed” không phải chữ ký của Finance. Một biên bản ban chỉ đạo hoãn go-live không thay thế báo cáo variance chi tiết.

### 17.4. Kịch bản SIT/UAT tham chiếu

| Test ID | Kịch bản | Kết quả mong đợi |
| --- | --- | --- |
| REC-01 | Chốt snapshot nguồn tại 20:00 ngày 30/09/2026 | Có baseline, phạm vi, timezone và người xác nhận; giao dịch sau mốc được quản lý như delta |
| REC-02 | Nạp R1 với AR-01 và AR-02 bị hoán đổi target key | Tổng AR vẫn 130 nhưng BP-A lệch -30 và BP-B lệch +30; test fail Critical |
| REC-03 | Sửa mapping, reset/reverse hợp lệ và chạy cùng input R2 | Mỗi source key có đúng một target record và đúng BP; R1 vẫn còn trong log |
| REC-04 | Bỏ trường bắt buộc của BP-B trong nhánh thử riêng | BP-B bị reject; AR-02 được giữ chờ dependency, không tạo orphan |
| REC-05 | Nạp lại BP-B sau khi bổ sung trường bắt buộc rồi nạp AR-02 | Parent được xác nhận trước child; AR-02 được nạp đúng một lần và tổng AR đối soát đạt |
| REC-06 | Nạp open item đồng thời nạp số dư GL tổng | Cơ chế posting không tạo số dư AR/AP trùng; GL control khớp subledger |
| REC-07 | Đối chiếu FA-01 với GL | Asset subledger thể hiện net 90; GL giữ gross 120 và accumulated depreciation 30, không cộng thêm 90 |
| REC-08 | Thu thử 20 triệu cho AR-01 trong bản sao sau R2 | AR-01 còn 60, AR-02 còn 50, tổng AR 110, tiền gửi 60; giao dịch thử không vào snapshot 20:00 |
| REC-09 | Nhập OFF-09 sau khi mở giao dịch | OFF-09 được nhập đúng một lần, có target reference và không cộng vào opening snapshot |
| REC-10 | R2 dự kiến xác minh lúc 23:10, deadline 00:00, recovery cần 75 phút | No-go tại mốc 22:45; bắt đầu khôi phục đúng runbook, không chờ kết quả R2 |

## 18. Diễn tập CD-09: phát hiện lỗi hoán đổi khách hàng và quyết định trong cửa sổ cutover

### 18.1. Phạm vi và số liệu nguồn

Công ty **CT09** dùng VND, giờ Việt Nam. Chốt nguồn lúc **20:00 ngày 30/09/2026**. Đích là môi trường thử có thể đặt lại. Các số trong bảng dưới tính bằng **triệu đồng**, trừ số lượng và đơn giá được ghi riêng.

| Khóa nguồn | Khóa đích đúng | Loại | Giá trị | Dữ kiện kiểm tra |
| --- | --- | --- | ---: | --- |
| AR-01 | BP-A | Phải thu | 80 | Khách A-09, hạn 25/09, đã quá hạn |
| AR-02 | BP-B | Phải thu | 50 | Khách B-09, hạn 12/10, chưa đến hạn |
| AP-01 | BP-C | Phải trả | 70 | Chưa thanh toán |
| ST-01 | PL1/K01/M01/L01 | Tồn kho | 60 | 100 chiếc × 600.000 đồng |
| FA-01 | TS-01 | Tài sản | 90 | Nguyên giá 120, hao mòn lũy kế 30 |
| BK-01 | NH-01 | Tiền gửi | 40 | Số dư đã đối chiếu sao kê |

Bảng cân đối thử nguồn:

| Tài khoản/nhóm | Bên Nợ | Bên Có |
| --- | ---: | ---: |
| Phải thu | 130 | — |
| Tồn kho | 60 | — |
| Tài sản cố định – nguyên giá | 120 | — |
| Tiền gửi | 40 | — |
| Hao mòn lũy kế | — | 30 |
| Phải trả | — | 70 |
| Vốn | — | 250 |
| **Tổng** | **350** | **350** |

Giá trị tài sản ròng là 90 (nguyên giá 120 trừ hao mòn 30). Dòng FA-01 trong danh sách đối tượng thể hiện giá trị còn lại 90; **không ghi thêm 90 vào sổ cái** ngoài nguyên giá và hao mòn đã nêu. Nếu nạp open item tạo số dư tài khoản đối chiếu thì không nạp thêm số dư tổng tương ứng.

### 18.2. Lỗi R1: tổng AR đúng nhưng mapping sai

Ở lượt R1, bước chuẩn hóa đã rút hai mã khách A-09 và B-09 thành cùng khóa 09. Bảng mapping bị sửa tay nhưng ghép nhầm:

- AR-01 (80 triệu, khách A-09, quá hạn) được đưa sang BP-B thay vì BP-A.
- AR-02 (50 triệu, khách B-09, chưa đến hạn) được đưa sang BP-A thay vì BP-B.

| Đối tượng đích | Số dư kỳ vọng theo mapping đúng | Số dư R1 thực tế | Variance (đích − kỳ vọng) |
| --- | ---: | ---: | ---: |
| BP-A | 80 | 50 | -30 |
| BP-B | 50 | 80 | +30 |
| **Tổng AR** | **130** | **130** | **0** |

Tổng AR vẫn là 130 và có thể tổng GL vẫn cân, nhưng hai khoản phải thu bị gán nhầm khách. Khoản quá hạn của A-09 nằm dưới BP-B; khoản chưa đến hạn của B-09 nằm dưới BP-A. Đây là lỗi Critical vì sai danh tính và tuổi nợ, dù tổng tiền không chênh.

Không cho phép sai khóa, số lượng hoặc tiền trên bất kỳ open item nào trong bài thử. Vì vậy R1 không đủ điều kiện ký.

### 18.3. Giữ bằng chứng R1 và chuẩn bị R2

Quy trình xử lý:

1. Giữ nguyên nhật ký và báo cáo R1; không ghi đè để xóa dấu vết.
2. Đánh dấu hai dòng AR sai và lưu source key, target key thực tế, target key đúng.
3. Sửa mapping trong phiên bản mới và có người kiểm tra.
4. Dùng thủ tục reset hoặc reversal hợp lệ trong môi trường thử trước khi chạy R2.
5. Xác nhận trạng thái target đã sạch theo đúng run; không nạp chồng hai khoản mới lên hai khoản sai.
6. Chạy lại cùng đầu vào R2.
7. Xác nhận mỗi source key chỉ tạo đúng một dòng target và liên kết đúng BP-A/BP-B.
8. Đối chiếu theo đối tác, chứng từ, hạn thanh toán và tài khoản trước khi ký.

Cùng một input chạy lại R2 phải cho đúng một dòng cho từng source key. Nếu còn hai dòng cho AR-01 hoặc AR-02, kiểm soát idempotency/reset chưa đạt.

### 18.4. Nhánh thử riêng: BP-B thiếu trường bắt buộc

Trong một nhánh thử riêng, cố ý bỏ trường bắt buộc của BP-B để kiểm tra đối tượng bị từ chối và thứ tự tải:

- BP-B bị validation từ chối; ghi reject reason và batch ID.
- AR-02 phụ thuộc BP-B nên không được nạp như open item hợp lệ.
- AR-02 phải được giữ trong quarantine/dependency wait, không tạo orphan.
- Bổ sung trường bắt buộc theo xác nhận Data Owner, nạp lại BP-B.
- Xác nhận BP-B tồn tại đúng target key rồi mới nạp AR-02.
- Đối soát lại BP-B, AR-02, tổng AR và GL control account.

Đây là nhánh thử lỗi riêng, không cộng dồn với R1/R2 của cùng một lần chạy.

### 18.5. Kiểm tra thu tiền sau R2 trong bản sao thử

Trong bản sao sau R2, thử thu **20 triệu** cho AR-01:

- AR-01 tại BP-A giảm từ 80 xuống còn 60.
- AR-02 tại BP-B vẫn còn 50.
- Tổng AR còn 110.
- Tiền gửi tăng từ 40 lên 60.

Đây là giao dịch thử sau khi migration, dùng để kiểm tra khả năng tiếp tục vận hành và liên kết subledger–GL. **Loại giao dịch thử này khỏi biên bản số dư tại thời điểm chốt 20:00 ngày 30/09/2026.** Không cộng nó vào opening balance của lần chuyển đổi.

### 18.6. Đồng hồ diễn tập và quyết định

| Giờ Việt Nam | Mốc | Bằng chứng/đầu ra |
| --- | --- | --- |
| 20:00–20:30 | Khóa giao dịch, dừng tác vụ và interface, chụp số dư nguồn, xác nhận bản phục hồi | Snapshot, freeze log, restore check |
| 20:30–21:40 | Chuẩn hóa khóa, nạp master, số dư và khoản mở theo thứ tự phụ thuộc | Batch log, mapping version, load report |
| 21:40–22:10 | Đối chiếu R1 và phát hiện hai khóa khách hàng bị hoán đổi | Variance report, issue/exception |
| 22:10 | Ước lượng sửa và chạy R2 mất 40 phút; kiểm chứng lại mất 20 phút | Dự báo hoàn tất xác minh lúc 23:10 |
| 22:45 | Mốc quyết định cuối | Go/no-go hoặc bắt đầu khôi phục |
| 00:00 ngày 01/10 | Hạn đưa hệ thống đã xác minh trở lại phục vụ | Service restoration deadline |

Thời gian khôi phục cần 45 phút, xác minh sau khôi phục 15 phút và dự phòng 15 phút, tổng cộng 75 phút. Vì vậy:

~~~~text
00:00 - 45 phút - 15 phút - 15 phút = 22:45
~~~~

Nếu tiếp tục theo ước lượng ban đầu, R2 chỉ được xác nhận lúc 23:10. Khi đó không còn đủ cửa sổ dự phòng và không thể bảo đảm khôi phục trước 00:00. Trưởng vận hành báo không còn buffer; chủ nghiệp vụ không ký số liệu R1; ban chỉ đạo quyết định **hoãn** và bắt đầu khôi phục trước hoặc tại 22:45. Không chờ đến 23:10 mới quyết định.

### 18.7. Điều kiện của lần diễn tập độc lập tiếp theo

Trong lần diễn tập độc lập tiếp theo:

- R2 phải đúng khóa.
- Giao dịch thử sau migration phải hoàn tất trước 22:35.
- Số dư được xác minh.
- Phân quyền đúng.
- Kết nối và interface hoạt động.
- Khả năng phục hồi đã được xác nhận.
- Nhân sự trực và owner nghiệp vụ sẵn sàng.

Chỉ phê duyệt khi tất cả điều kiện đều đạt. Đơn ngoại tuyến **OFF-09** phát sinh lúc **21:55** phải được nhập đúng một lần trên hệ thống được chọn sau khi mở giao dịch. OFF-09 không thuộc snapshot 20:00; phải có register theo dõi riêng và đối soát sau khi nhập.

Hai phương án kiểm thử di chuyển đối tượng và đối chiếu khi chuyển đổi hệ thống có công cụ, log riêng. Chọn đúng quy trình cho môi trường và mục tiêu đang thực hiện; không nạp lại bằng Migration Cockpit vào hệ thống đã chuyển đổi. Giữ log R1/R2, log công cụ chuyển đổi và biên bản quyết định ở các bộ hồ sơ tương ứng, không trộn thành một lần chạy.

### 18.8. Hồ sơ bàn giao của CD-09

- Trưởng tài chính ký đối chiếu công nợ và sổ cái.
- Trưởng kho ký số lượng và giá trị tồn.
- Trưởng vận hành xác nhận thời gian và khả năng phục hồi.
- Ban chỉ đạo ký quyết định cuối.
- Lưu mã lượt chạy, thời điểm, khóa sai/đúng, báo cáo chênh lệch trước/sau, người thực hiện và người kiểm tra.
- Theo dõi OFF-09, tác vụ nền, interface và số dư sau khi mở lại.
- Phân biệt biên bản quyết định dự án với nhật ký kỹ thuật và xác nhận nghiệp vụ.

## 19. Bộ hồ sơ và checklist nghiệm thu

### 19.1. Bộ hồ sơ đối soát

1. Source baseline theo thời điểm, pháp nhân, kỳ và phạm vi.
2. Mapping source–target có version và owner.
3. Control totals và công thức variance.
4. Load log, reject log, batch/run ID.
5. Báo cáo đối soát tổng quan, theo miền và theo đối tượng.
6. Open item reconciliation theo đối tác, chứng từ và due date.
7. GL/subledger reconciliation.
8. Inventory/asset reconciliation.
9. Exception register và bằng chứng xử lý.
10. Kết quả kiểm tra quyền, kết nối, interface và tác vụ nền.
11. Restore/recovery rehearsal và timebox decision.
12. Business sign-off và decision record của ban chỉ đạo.
13. Delta/offline transaction register sau snapshot.

### 19.2. Checklist trước khi ký

- [ ] Source snapshot có ngày, giờ, timezone, phạm vi và người xác nhận.
- [ ] Quy ước variance (đích trừ nguồn) được dùng thống nhất.
- [ ] Matching key và mapping source–target đã được Data Owner phê duyệt.
- [ ] Đối soát cả tổng, tài khoản, đối tác, chứng từ và thuộc tính trọng yếu.
- [ ] Open AR/AP khớp theo đối tác, chứng từ, hạn thanh toán và số còn lại.
- [ ] GL control account khớp subledger; không nạp trùng số dư tổng.
- [ ] Tồn kho khớp theo item, kho, vị trí, lô/serial, UoM và giá trị.
- [ ] Tài sản khớp nguyên giá, hao mòn lũy kế và giá trị còn lại.
- [ ] Parent bị reject không để child thành orphan; thứ tự tải đã kiểm thử.
- [ ] Rerun/reset/reversal có log và không tạo duplicate.
- [ ] Mọi sai lệch Critical đã được xử lý; ngoại lệ còn lại có owner và phê duyệt.
- [ ] Thời gian còn lại đủ cho xác minh và khôi phục theo runbook.
- [ ] Phân quyền, kết nối, interface, tác vụ nền và nhân sự trực được xác nhận.
- [ ] Giao dịch delta/offline được theo dõi riêng và nhập đúng một lần.
- [ ] Finance, Warehouse, Operations, IT và ban chỉ đạo ký đúng phần trách nhiệm.

**Điểm cần ghi nhớ:** đối soát migration phải chứng minh **đúng tổng, đúng tài khoản, đúng đối tượng, đúng chứng từ và đúng thời điểm**. Một tổng AR vẫn khớp có thể che việc hai khách hàng bị hoán đổi; một trial balance cân có thể che việc nạp trùng subledger; một lần chạy thành công có thể vẫn thiếu parent hoặc open item. Khi có baseline rõ, matching key được duyệt, log tách theo run, kiểm tra chi tiết và mốc rollback được tính ngược từ deadline, dự án có thể ra quyết định go/no-go dựa trên bằng chứng thay vì cảm giác.

