# Chọn chuyển lịch sử, số dư đầu kỳ hoặc giao dịch đang mở

## 1. Mục tiêu và bối cảnh quyết định phạm vi migration

Trong **ERP_IMPLEMENTATION**, di chuyển dữ liệu (*data migration*) là một quyết định về cách doanh nghiệp tiếp tục vận hành, kiểm soát và truy xuất thông tin sau khi chuyển sang ERP mới. Khi thay hệ thống, nhóm dự án thường phải chọn dữ liệu nào được chuyển đầy đủ, dữ liệu nào được tổng hợp thành số dư tại ngày cutover, dữ liệu nào còn dang dở cần tiếp tục xử lý và dữ liệu nào được lưu trong hệ thống cũ ở chế độ chỉ đọc.

Ba lựa chọn thường được nhắc tới là:

- **Chuyển lịch sử giao dịch (historical transaction migration):** chuyển các chứng từ và giao dịch đã phát sinh trong quá khứ để tra cứu, báo cáo, truy vết hoặc tiếp tục một số quy trình.
- **Chuyển số dư đầu kỳ (opening balance migration):** chuyển trạng thái tài chính, tồn kho, tài sản và các số dư khác tại một thời điểm cắt để ERP mới tiếp tục ghi nhận từ ngày bắt đầu.
- **Chuyển giao dịch đang mở (open transaction migration):** chuyển các chứng từ chưa hoàn tất hoặc còn nghĩa vụ xử lý, như hóa đơn chưa thu/chi, PO chưa nhận đủ, SO chưa giao đủ, hàng đang đi đường hoặc yêu cầu đang chờ duyệt.

Ba nhóm dữ liệu này phục vụ các mục đích khác nhau và có thể cùng cần thiết trong một dự án. Một doanh nghiệp có thể giữ toàn bộ lịch sử chi tiết trong hệ thống cũ để tra cứu, nạp số dư GL và tồn kho vào ERP mới, đồng thời chuyển các hóa đơn AR/AP chưa thanh toán và PO/SO còn mở để tiếp tục vận hành. Chọn một cách duy nhất cho toàn bộ ERP thường không phù hợp vì mỗi miền dữ liệu có yêu cầu khác nhau.

Sau bài học, người học có thể:

- Phân biệt lịch sử giao dịch, số dư đầu kỳ và giao dịch đang mở.
- Chọn phạm vi migration theo mục tiêu vận hành, báo cáo, kiểm toán, khối lượng và rủi ro.
- Xác định dữ liệu nào cần chuyển chi tiết, dữ liệu nào có thể tổng hợp và dữ liệu nào nên lưu trữ để tra cứu.
- Thiết kế cách kết hợp số dư GL với chi tiết subledger để tránh ghi nhận trùng.
- Xử lý hóa đơn, đơn hàng, hàng đang đi đường, tài sản và các giao dịch dở dang quanh ngày cutover.
- Lập mapping, kế hoạch nạp thử, đối soát, freeze và go/no-go.
- Xây dựng bằng chứng nghiệm thu và phương án tra cứu lịch sử sau khi hệ thống cũ ngừng vận hành.

## 2. Phân biệt ba nhóm dữ liệu

### 2.1. Lịch sử giao dịch

Lịch sử giao dịch là các sự kiện và chứng từ đã phát sinh trước ngày cutover. Tùy miền dữ liệu, chúng có thể bao gồm:

- PR/PO đã hoàn tất, phiếu nhập/xuất, hóa đơn, phiếu thu/chi.
- Bút toán GL, nhật ký, phân bổ và điều chỉnh.
- Đơn bán, giao hàng, trả hàng, credit note và lịch sử giá.
- Hồ sơ tài sản, giao dịch tăng/giảm, khấu hao theo kỳ.
- Lịch sử phê duyệt, thay đổi dữ liệu chủ và dấu vết tích hợp.
- Tài liệu đính kèm, hợp đồng, biên bản và chứng từ hỗ trợ.

Chuyển lịch sử chi tiết giúp người dùng tra cứu và phân tích trong ERP mới, nhưng làm tăng khối lượng dữ liệu, thời gian migration, yêu cầu mapping, kiểm thử và rủi ro làm sai trạng thái hoặc bút toán. Không phải mọi dữ liệu lịch sử đều cần được nạp vào hệ thống giao dịch mới; một số có thể được giữ trong kho dữ liệu hoặc kho lưu trữ chỉ đọc.

### 2.2. Số dư đầu kỳ

Số dư đầu kỳ là trạng thái được xác nhận tại ngày chuyển đổi. Đây là điểm xuất phát để ERP mới tiếp tục ghi nhận giao dịch sau cutover.

Ví dụ:

- Số dư tài khoản GL theo pháp nhân và kỳ.
- Số dư phải thu/phải trả theo khách hàng, nhà cung cấp và từng hóa đơn còn mở.
- Tồn kho theo mã hàng, kho, vị trí, lô/serial, trạng thái và giá trị.
- Tài sản cố định theo nguyên giá, hao mòn lũy kế, giá trị còn lại và thông tin khấu hao tiếp theo.
- Số dư ngân hàng, tiền mặt, khoản vay, trả trước và dồn tích.
- Số dư ngân sách hoặc commitment nếu quy trình kiểm soát yêu cầu.

Số dư đầu kỳ thường được tổng hợp hơn lịch sử giao dịch. Tuy nhiên, một số số dư phải có **chi tiết subledger** để doanh nghiệp tiếp tục thu tiền, thanh toán, đối chiếu, tính giá hoặc xử lý giao dịch. Chỉ nạp một số tổng vào GL có thể khiến người dùng không biết hóa đơn nào còn phải thu hoặc lô hàng nào đang tồn.

### 2.3. Giao dịch đang mở

Giao dịch đang mở là chứng từ đã được tạo hoặc phát sinh nhưng chưa hoàn tất tại thời điểm cutover. Ví dụ:

- Hóa đơn bán đã ghi nhận nhưng khách hàng chưa thanh toán.
- Hóa đơn mua đã nhận nhưng chưa thanh toán hoặc chưa đối chiếu đủ.
- PO đã duyệt nhưng chưa nhận đủ hàng.
- SO đã xác nhận nhưng chưa giao đủ hoặc chưa lập hóa đơn.
- Hàng đã xuất nhưng đang đi đường, chưa được bên nhận xác nhận.
- Phiếu nhận hàng đã tạo nhưng chưa nhận hóa đơn (GR/IR).
- Thanh toán đã khởi tạo nhưng chưa có xác nhận ngân hàng.
- PR/PO hoặc chứng từ đang chờ phê duyệt.
- Hợp đồng, dự án, lệnh sản xuất hoặc dịch vụ đang thực hiện qua ngày cutover.

Các giao dịch này thường cần được chuyển dưới dạng có thể tiếp tục xử lý. Chúng không đơn giản là lịch sử, vì vẫn có nghĩa vụ nghiệp vụ; cũng không chỉ là số dư, vì cần trạng thái, số lượng còn lại, người phụ trách và liên kết với chứng từ đối ứng.

### 2.4. Bảng so sánh nhanh

| Tiêu chí | Lịch sử giao dịch | Số dư đầu kỳ | Giao dịch đang mở |
| --- | --- | --- | --- |
| Mục tiêu chính | Tra cứu, truy vết, báo cáo và phân tích | Bắt đầu hạch toán/vận hành trên hệ thống mới | Tiếp tục hoàn tất nghĩa vụ đang dang dở |
| Phạm vi thời gian | Trước ngày cutover | Tại ngày cutover | Chưa hoàn tất tại ngày cutover |
| Mức chi tiết | Có thể đến từng chứng từ/dòng | Tổng hợp hoặc chi tiết subledger | Chi tiết đủ để xử lý tiếp |
| Trạng thái | Đã hoàn tất hoặc đã ghi nhận | Số dư được xác nhận | Còn mở/chưa hoàn tất |
| Nhu cầu người dùng | Tra cứu và phân tích | Ghi nhận giao dịch mới, báo cáo số dư | Duyệt, giao nhận, thu/chi, đối chiếu |
| Rủi ro chính | Thiếu lịch sử, sai mapping, quá tải | Lệch GL/subledger, ghi trùng | Mất liên kết, tạo trùng, bỏ sót nghĩa vụ |
| Cách lưu có thể chọn | ERP mới, archive, data warehouse | ERP mới theo cấu trúc đích | ERP mới hoặc xử lý hết trên hệ thống cũ theo phương án được duyệt |

## 3. Không có một lựa chọn chung cho mọi miền dữ liệu

Quyết định migration phải được thực hiện theo **miền dữ liệu, loại đối tượng và mục đích sử dụng**. Ví dụ, Finance có thể cần số dư GL và chi tiết hóa đơn mở; Procurement cần PO mở nhưng chỉ cần lịch sử PO cũ ở dạng archive; Warehouse cần tồn theo lô/vị trí tại ngày cutover và có thể chỉ cần lịch sử nhập/xuất trong kho dữ liệu.

Một ma trận lựa chọn cần trả lời:

1. Người dùng cần dữ liệu để làm gì sau go-live: giao dịch, đối chiếu, báo cáo hay chỉ tra cứu?
2. Dữ liệu có còn nghĩa vụ pháp lý, tài chính hoặc vận hành không?
3. Có cần tiếp tục xử lý từ trạng thái hiện tại hay chỉ xem kết quả cuối?
4. Hệ thống mới có hỗ trợ lưu và xử lý dữ liệu đó đúng cách không?
5. Có thể truy xuất an toàn từ hệ thống cũ hoặc kho lưu trữ không?
6. Dữ liệu có đủ chất lượng, mapping và bằng chứng để chuyển không?
7. Chuyển chi tiết có tạo rủi ro ghi nhận trùng với số dư đầu kỳ không?
8. Ai chịu trách nhiệm xác nhận số liệu và xử lý sai lệch?

### 3.1. Ma trận lựa chọn theo miền

| Miền | Lịch sử chi tiết | Số dư đầu kỳ | Giao dịch đang mở | Lựa chọn thường cần xem xét |
| --- | --- | --- | --- | --- |
| GL/Finance | Bút toán lịch sử để phân tích hoặc tra cứu | Trial balance theo tài khoản/pháp nhân/kỳ | Bút toán dở dang, accrual, close tasks | Số dư GL bắt buộc; lịch sử theo nhu cầu; xử lý các bút toán chưa hoàn tất |
| AR | Hóa đơn đã thu đủ và lịch sử thu tiền | Tổng phải thu theo subledger | Hóa đơn/credit note chưa thu hết, dispute | Chi tiết open item; lịch sử cũ archive hoặc migrate có chọn lọc |
| AP | Hóa đơn đã thanh toán, lịch sử đối chiếu | Tổng phải trả theo subledger | Hóa đơn chưa trả, thanh toán chờ, GR/IR | Chi tiết open item và nghĩa vụ liên quan |
| Inventory | Lịch sử nhập/xuất/điều chỉnh | Số lượng và giá trị tồn theo chiều quản lý | Hàng đang đi đường, transfer đang xử lý, kiểm kê mở | Opening stock chi tiết; giao dịch mở; lịch sử tùy yêu cầu truy vết |
| Procurement | PO đã đóng | Commitment/budget nếu cần | PO/PR đã duyệt nhưng chưa hoàn tất | Open PO chi tiết; lịch sử PO cũ archive hoặc migrate chọn lọc |
| Sales | SO đã hoàn tất, lịch sử giao dịch | Số dư liên quan nếu có | SO chưa giao/ghi hóa đơn đủ, return mở | Open SO chi tiết; lịch sử cũ theo yêu cầu khách hàng và báo cáo |
| Fixed Assets | Lịch sử tăng/giảm và khấu hao | Nguyên giá, hao mòn lũy kế, giá trị còn lại | Tài sản đang mua, xây dựng dở dang, bàn giao | Asset master và opening values; giao dịch mở; lịch sử cần truy vết |
| HR/Payroll | Lịch sử nhân sự/lương theo quyền và thời hạn lưu | Số dư nghỉ phép, accrual hoặc số liệu cần thiết | Bảng lương/điều chỉnh chưa chốt | Phạm vi theo chính sách nhân sự và bảo mật |
| Projects | Chi phí và milestone lịch sử | Budget/actual/commitment tại cutover | Hợp đồng, WBS, PO và công việc đang chạy | Chuyển cấu trúc đang hoạt động, commitment và số dư; archive lịch sử |
| Master data | Lịch sử thay đổi nếu cần audit | Bản ghi hiện hành và alias | Yêu cầu tạo/sửa đang chờ | Migrate bản ghi chuẩn, mapping ID và lịch sử thay đổi theo nhu cầu |

Bảng là định hướng thảo luận, không phải quy tắc bắt buộc. Một doanh nghiệp chịu kiểm toán, có yêu cầu báo cáo nhiều năm hoặc cần tra cứu toàn bộ lịch sử trên một giao diện có thể chọn chuyển nhiều lịch sử hơn. Một doanh nghiệp có kho lưu trữ cũ đáng tin cậy có thể giảm lịch sử giao dịch vào ERP mới nhưng vẫn bảo đảm tra cứu.

## 4. Các chiến lược migration thường gặp

### 4.1. Chuyển toàn bộ lịch sử (full historical migration)

Chuyển giao dịch chi tiết trong phạm vi lịch sử đã chọn sang ERP mới.

**Ưu điểm:**

- Người dùng tra cứu nhiều năm dữ liệu trên một hệ thống.
- Có thể hỗ trợ báo cáo xu hướng và truy vết trực tiếp nếu dữ liệu được chuyển đúng.
- Giảm phụ thuộc vào giao diện truy vấn hệ thống cũ.

**Hạn chế:**

- Khối lượng và thời gian chuyển lớn.
- Mapping dữ liệu cũ–mới phức tạp.
- Lịch sử có thể chứa mã, quy trình và cấu trúc không còn tồn tại.
- Có thể phải chuyển nhiều trạng thái, chứng từ liên kết, file đính kèm và dấu vết phê duyệt.
- Kiểm thử và đối soát tốn nhiều nguồn lực.

Chỉ chọn khi có nhu cầu rõ, hệ thống đích hỗ trợ và chất lượng dữ liệu đủ tốt. Không nên chuyển toàn bộ chỉ vì “có dữ liệu thì cứ chuyển”.

### 4.2. Chuyển số dư đầu kỳ (opening balance only)

Chuyển số dư tại ngày cutover, còn lịch sử chi tiết được lưu ở hệ thống cũ hoặc kho dữ liệu.

**Ưu điểm:**

- Giảm lượng dữ liệu phải nạp.
- Có thể đơn giản hóa cutover và giảm thời gian xử lý.
- Tập trung xác nhận trạng thái tài chính và vận hành tại ngày bắt đầu.

**Hạn chế:**

- Người dùng không xem được toàn bộ chứng từ lịch sử trong ERP mới.
- Số dư tổng có thể không đủ để tiếp tục xử lý subledger.
- Cần hệ thống archive và quy trình tra cứu rõ.
- Báo cáo so sánh nhiều kỳ cần lấy dữ liệu từ nguồn cũ hoặc data warehouse.

Đây không có nghĩa là chỉ nạp một trial balance tổng. Phải xác định chi tiết cần thiết để vận hành, ví dụ open AR/AP theo từng hóa đơn và tồn kho theo mã/kho/lô/vị trí.

### 4.3. Chuyển lịch sử chọn lọc (selective historical migration)

Chuyển một phần lịch sử theo thời gian, loại giao dịch hoặc mức độ trọng yếu.

Ví dụ:

- Chuyển 2 năm hóa đơn và giao dịch bán để tra cứu nhanh.
- Chuyển toàn bộ lịch sử tài sản còn đang khấu hao.
- Chuyển lịch sử PO của hợp đồng còn hiệu lực.
- Chỉ chuyển số dư và open items cho các năm cũ, lưu chứng từ hoàn tất trong archive.
- Chuyển toàn bộ lịch sử thay đổi quyền/phê duyệt cần phục vụ kiểm toán theo chính sách.

Cần định nghĩa ranh giới chọn lọc và bảo đảm báo cáo không bị đứt đoạn. Nếu chuyển lịch sử từ ngày 01/01/2025, phải xác định các giao dịch trước đó được truy xuất ở đâu, ai có quyền và cách liên kết chứng từ.

### 4.4. Kết hợp lịch sử + số dư + giao dịch mở

Đây là cách tiếp cận thường cần cân nhắc nhất vì mỗi loại dữ liệu đáp ứng một mục tiêu khác nhau:

- Lịch sử đã hoàn tất: chuyển chọn lọc hoặc lưu archive.
- Số dư tại ngày cutover: nạp vào ERP mới theo cấu trúc đích.
- Giao dịch còn mở: chuyển đủ chi tiết để tiếp tục quy trình.
- Dữ liệu chủ: nạp bản ghi hiện hành và mapping, giữ alias cần thiết.
- Bằng chứng phê duyệt và audit: chuyển hoặc lưu trữ theo yêu cầu kiểm soát.

Cần thiết kế riêng từng miền và có một ngày cắt dữ liệu thống nhất để không trộn giao dịch trước/sau cutover.

### 4.5. Giữ hệ thống cũ ở chế độ chỉ đọc (legacy read-only/archive)

Một phương án khác là không chuyển một phần lớn lịch sử vào ERP mới mà giữ hệ thống cũ ở chế độ tra cứu, hoặc trích xuất dữ liệu vào kho lưu trữ có kiểm soát.

Điều kiện cần có:

- Dữ liệu và tài liệu có thể tra cứu theo người dùng được phép.
- Có khả năng tìm theo số chứng từ, đối tác, ngày, pháp nhân và các khóa quan trọng.
- Có kế hoạch lưu trữ, backup, bảo mật và thời hạn giữ dữ liệu.
- Hệ thống cũ có thể vận hành hoặc có bản archive đủ khả năng đọc sau khi ngừng license/hạ tầng.
- Có người chịu trách nhiệm hỗ trợ yêu cầu tra cứu và kiểm toán.
- Liên kết giữa mã cũ và mã mới được bảo toàn.

Chế độ chỉ đọc cần được kiểm tra thực tế. Một bản backup database không đồng nghĩa người dùng có thể tra cứu được; phải có cách phục hồi/đọc và quy trình cấp quyền phù hợp.

## 5. Tiêu chí chọn phạm vi: nghiệp vụ, tài chính, kiểm toán và kỹ thuật

Không nên quyết định chỉ dựa trên dung lượng dữ liệu hoặc thời gian dự án. Cần cân bằng các yếu tố:

| Tiêu chí | Câu hỏi | Tác động đến lựa chọn |
| --- | --- | --- |
| Nhu cầu vận hành | Người dùng có cần tiếp tục xử lý chứng từ cũ không? | Cần chuyển open transactions |
| Nhu cầu tra cứu | Có cần tìm lịch sử trên ERP mới không? | Full/selective history hoặc archive |
| Báo cáo quản trị | Cần so sánh nhiều kỳ, nhiều đơn vị không? | Historical data hoặc data warehouse |
| Kiểm toán/tuân thủ | Chứng từ nào cần lưu, truy vết, bằng chứng phê duyệt? | Migrate/archive theo chính sách |
| Tính liên tục tài chính | Số dư nào phải đúng tại ngày cutover? | Opening balance và subledger reconciliation |
| Khối lượng dữ liệu | Dung lượng, số bản ghi, file đính kèm, tốc độ nạp? | Giới hạn phạm vi hoặc chia đợt |
| Chất lượng dữ liệu | Mã trùng, thiếu trường, sai trạng thái, mapping? | Làm sạch, selective migration hoặc giữ archive |
| Khả năng hệ thống đích | ERP mới có hỗ trợ trạng thái lịch sử và liên kết không? | Có thể loại một số lịch sử khỏi hệ thống giao dịch |
| Khả năng archive | Hệ thống cũ có truy cập được sau go-live? | Có thể giữ lịch sử ngoài ERP mới |
| Chi phí vòng đời | Chi phí nạp, lưu, vận hành, hỗ trợ và nâng cấp? | So sánh migrate với archive |
| Rủi ro cutover | Nạp nhiều dữ liệu có làm trễ go-live? | Chia wave, giảm phạm vi hoặc diễn tập thêm |
| Chủ sở hữu dữ liệu | Ai xác nhận dữ liệu và sai lệch? | Phạm vi chỉ được duyệt khi có owner |

### 5.1. Phân biệt yêu cầu “lưu giữ” với yêu cầu “chuyển vào ERP mới”

Một chứng từ phải được lưu theo chính sách không có nghĩa bắt buộc phải nạp lại vào ERP mới. Có thể lưu trong hệ thống archive hoặc kho tài liệu đáp ứng khả năng truy xuất, tính toàn vẹn và quyền truy cập. Ngược lại, nếu chứng từ còn cần tiếp tục thu tiền, thanh toán, nhận hàng hoặc xử lý khiếu nại, chỉ lưu archive là không đủ.

Cần có sự xác nhận của Finance, Legal/Compliance, Data Owner và bộ phận vận hành về thời hạn lưu, định dạng, quyền truy cập và khả năng xuất trình bằng chứng. Không tự suy luận thời hạn lưu trữ pháp lý áp dụng cho mọi quốc gia/ngành.

## 6. Quy tắc không ghi nhận trùng giữa lịch sử, số dư và giao dịch mở

Đây là một trong những rủi ro quan trọng nhất. Một giao dịch có thể xuất hiện dưới dạng chứng từ lịch sử, số dư đầu kỳ và open item. Nếu nạp cả ba mà không phân định, số liệu có thể bị nhân đôi.

### 6.1. Ví dụ AR

Tại ngày cutover, khách hàng CUST-01 còn nợ một hóa đơn INV-100 trị giá 30.000.000 VND.

Có thể thiết kế:

- Hóa đơn INV-100 là open AR item được chuyển chi tiết để tiếp tục thu tiền.
- Số dư GL tài khoản phải thu được tạo từ subledger/open item theo cơ chế posting hoặc migration đã chọn.
- Hóa đơn cũ đã thanh toán hoàn tất có thể ở archive hoặc lịch sử chọn lọc.

Không được vừa nạp INV-100 thành open item làm tăng AR, vừa tạo thêm một journal tổng 30 triệu vào tài khoản kiểm soát AR mà không có cơ chế tránh ghi trùng. Phải xác định hệ thống đích tạo bút toán kiểm soát từ subledger hay nhóm migration nạp riêng số dư GL.

### 6.2. Ví dụ AP

Nhà cung cấp NCC-08 có hai hóa đơn:

- INV-A: 20 triệu đã thanh toán trước cutover.
- INV-B: 15 triệu còn phải trả tại cutover.

Phương án có thể là:

- INV-A: lưu lịch sử/tra cứu, không đưa vào AP mở.
- INV-B: chuyển open AP item theo số hóa đơn, ngày chứng từ, ngày đến hạn, tiền tệ và số dư còn lại.
- GL AP control account: đối soát với tổng open AP sau migration.

Nếu chuyển cả hóa đơn INV-A vào trạng thái chưa thanh toán, doanh nghiệp sẽ trả trùng. Nếu chỉ nạp tổng AP 15 triệu mà không có chi tiết INV-B, kế toán có thể không biết phải thanh toán hóa đơn nào.

### 6.3. Ví dụ tồn kho

Tại cutover, kho có 500 chiếc hàng ITEM-01, trong đó 100 chiếc thuộc lô LOT-A và 400 chiếc LOT-B. ERP mới cần tồn đầu kỳ theo các chiều mà quy trình quản lý yêu cầu.

Nếu đã nạp 500 chiếc thành opening stock, không được tiếp tục nạp lại các phiếu nhập cũ đã tạo nên số lượng đó như giao dịch mới. Các giao dịch lịch sử có thể được lưu riêng để tra cứu, nhưng phải đánh dấu không ảnh hưởng tồn hiện hành. Giao dịch đang mở như hàng đã xuất nhưng chưa nhận cần được xử lý riêng theo trạng thái và quyền sở hữu.

### 6.4. Nguyên tắc tổng quát

- Một sự kiện kinh tế chỉ được ghi nhận một lần vào số dư/tài khoản hoặc tồn hiện hành.
- Lịch sử chỉ phục vụ tra cứu không được tác động lại số dư mở.
- Open item phải mang số còn lại, trạng thái và liên kết gốc, không mang toàn bộ giá trị đã hoàn tất.
- Opening balance phải có phạm vi và thời điểm xác định; không cộng thêm giao dịch trước ngày cutover đã nằm trong số dư.
- Các bút toán đối ứng/subledger phải được nạp theo một phương pháp thống nhất.
- Mọi loại dữ liệu phải có khóa nhận diện, source reference và quy tắc chống trùng.

## 7. Chọn cách migration cho từng miền tài chính

### 7.1. General Ledger (GL)

Với GL, cần quyết định có chuyển lịch sử bút toán chi tiết hay chỉ chuyển số dư đầu kỳ theo tài khoản, pháp nhân, kỳ, profit center, cost center và các chiều báo cáo.

**Số dư đầu kỳ** cần dựa trên trial balance đã khóa/đối soát tại ngày cutover. Nếu chuyển từ đầu kỳ năm tài chính, có thể cần số dư đầu năm và phát sinh lũy kế để báo cáo; nếu cutover giữa năm, cần xác định dữ liệu phát sinh từ đầu năm tới ngày cutover được đưa vào đâu để lập báo cáo năm.

Các điểm cần xác nhận:

- Chart of accounts cũ–mới và mapping tài khoản.
- Kỳ kế toán, ngày ghi sổ, tiền tệ chức năng và tiền tệ giao dịch.
- Số dư theo pháp nhân và các chiều quản trị.
- Tài khoản kiểm soát AR/AP và tồn kho có được tạo từ subledger hay không.
- Các bút toán dồn tích, phân bổ, ngoại tệ và đánh giá lại.
- Sổ phụ, sổ điều chỉnh và trạng thái khóa kỳ.
- Báo cáo so sánh và yêu cầu kiểm toán lịch sử.

Không chỉ đối chiếu tổng Nợ bằng tổng Có. Cần đối chiếu từng tài khoản, pháp nhân, chiều phân tích và các tài khoản kiểm soát với subledger tương ứng.

### 7.2. Accounts Receivable (AR)

AR cần chi tiết open item nếu doanh nghiệp tiếp tục thu nợ trong ERP mới.

Các trường cần chuyển cho từng khoản:

- Mã khách hàng mới và mã khách hàng cũ/alias.
- Số hóa đơn và số chứng từ gốc.
- Ngày hóa đơn, ngày hạch toán, ngày đến hạn.
- Tiền tệ, số tiền gốc, đã thu, còn lại.
- Credit note, khoản bù trừ, dispute hoặc hold.
- Điều khoản thanh toán và thông tin thu tiền cần thiết.
- Pháp nhân, tài khoản kiểm soát và chiều báo cáo.

Hóa đơn đã thu đủ có thể được lưu trong archive hoặc lịch sử chi tiết. Hóa đơn thu một phần cần chuyển số còn lại và lịch sử thanh toán đủ để giải thích. Không chuyển toàn bộ giá trị ban đầu thành dư nợ nếu một phần đã được thu.

### 7.3. Accounts Payable (AP)

AP cần bảo toàn hóa đơn còn phải trả, khoản thanh toán đang xử lý, khoản ứng trước và giao dịch đối chiếu chưa hoàn tất.

Đối với mỗi hóa đơn, cần xác định:

- Đã ghi nhận AP hay chỉ mới nhận chứng từ?
- Đã thanh toán một phần hay chưa?
- Có credit note/withholding/offset không?
- Có dispute hoặc payment block không?
- Có lệnh thanh toán đang chờ ngân hàng không?
- Có liên kết PO–GR–Invoice (three-way match) không?

Một hóa đơn đã được duyệt nhưng chưa ghi sổ không nhất thiết là open AP item. Có thể nó là chứng từ đang ở trạng thái workflow hoặc chứng từ chờ posting. Cần phân loại theo trạng thái thực tế để không nạp thành công nợ hai lần.

### 7.4. Ngân hàng và tiền mặt

Số dư tiền cần đối chiếu với sao kê và số dư ngân hàng tại ngày cutover. Các khoản chuyển tiền đang đi, séc chưa xuất trình, giao dịch ngân hàng chưa đối chiếu và lệnh thanh toán chờ cần có danh sách riêng.

Không coi một lệnh thanh toán chưa thấy trong ERP mới là chưa thực hiện. Cần xác minh trạng thái tại ngân hàng hoặc kênh thanh toán được phê duyệt trước khi tạo lại lệnh. Lịch sử sao kê có thể được chuyển vào kho báo cáo hoặc archive nếu ERP mới không cần toàn bộ dữ liệu cũ để vận hành.

## 8. Chọn cách migration cho tồn kho, tài sản và vận hành

### 8.1. Inventory

Tồn đầu kỳ cần đúng theo các chiều doanh nghiệp thực sự quản lý:

- Mã hàng và đơn vị tính.
- Pháp nhân, nhà máy, kho, vị trí.
- Lô, serial, hạn sử dụng nếu áp dụng.
- Trạng thái chất lượng, hàng giữ, hàng hỏng hoặc hàng ký gửi.
- Số lượng và giá trị.
- Owner/consignment status nếu có.
- Đơn vị tính cơ sở và hệ số quy đổi.

Cần quyết định nguồn số lượng và nguồn giá trị. WMS có thể là nguồn chuẩn về vị trí/số lượng vật lý; ERP/Inventory Accounting là nguồn chuẩn về giá trị kế toán. Hai nguồn cần đối soát trước khi nạp.

Hàng đang đi đường, hàng đã nhận nhưng chưa hóa đơn, hàng chuyển kho chưa hoàn tất và hàng ký gửi cần được phân loại riêng. Không đưa tất cả vào tồn kho khả dụng nếu chúng có trạng thái hoặc quyền sở hữu khác nhau.

### 8.2. Fixed Assets

Với tài sản đang sử dụng, opening asset record có thể cần:

- Mã tài sản và mã cũ.
- Nguyên giá và ngày đưa vào sử dụng.
- Hao mòn lũy kế tại ngày cutover.
- Giá trị còn lại.
- Phương pháp, thời gian và lịch khấu hao còn lại.
- Sổ tài sản, pháp nhân, cost center, vị trí và người quản lý.
- Tài sản đang xây dựng dở dang (CIP) và giao dịch tăng/giảm đang chờ.

Nếu chỉ nạp giá trị còn lại mà không nạp thông tin cần thiết để tính khấu hao tương lai, ERP mới có thể không tiếp tục đúng lịch. Lịch sử khấu hao chi tiết có thể được lưu archive nếu không cần nạp vào subledger, nhưng phải có cách truy xuất và đối chiếu.

### 8.3. Procurement và Sales

Đơn hàng đã đóng thường có thể chuyển chọn lọc để tra cứu. PO/SO đang mở cần chi tiết theo dòng:

- Số lượng ban đầu, đã nhận/đã giao, còn lại.
- Giá, chiết khấu, tiền tệ, thuế và điều khoản.
- Ngày giao/nhận, kho, địa điểm và lịch giao.
- Trạng thái phê duyệt, đóng từng phần và hủy.
- Liên kết PR/PO/GR/Invoice hoặc SO/Delivery/Invoice.
- Người phụ trách và đơn vị chịu ngân sách.

Không chuyển đơn đã hoàn tất thành đơn mở chỉ để người dùng nhìn thấy nó trong danh sách giao dịch. Nếu cần tra cứu, giữ trạng thái lịch sử hoặc archive.

### 8.4. Projects, contracts và production orders

Dự án hoặc hợp đồng đi qua ngày cutover có thể cần chuyển cả cấu trúc công việc, ngân sách, actual, commitment, milestone và các giao dịch liên quan. Lệnh sản xuất đang chạy cần kiểm tra nguyên vật liệu đã cấp, sản lượng dở dang, công đoạn, scrap, thời gian và giá trị WIP.

Cần xác định đâu là số dư đầu kỳ (ví dụ WIP đã xác nhận), đâu là giao dịch mở (lệnh sản xuất còn công đoạn), đâu là lịch sử (lệnh đã đóng). Nếu chỉ chuyển tổng WIP mà không có chi tiết đủ để tiếp tục lệnh đang chạy, Operations có thể không hoàn tất được quy trình.

## 9. Xác định ranh giới thời gian và ngày cutover

### 9.1. Chọn một thời điểm cắt rõ ràng

Kế hoạch cần xác định:

- Ngày/giờ ngừng tạo hoặc ghi giao dịch mới trên hệ thống cũ.
- Ngày/giờ trích xuất dữ liệu cuối.
- Thời điểm khóa/freeze thay đổi ở các nguồn.
- Ngày/giờ nạp số dư và giao dịch mở.
- Thời điểm kiểm tra, đối soát và phê duyệt.
- Ngày/giờ mở ERP mới cho giao dịch thật.
- Quy tắc cho giao dịch phát sinh ngoài hiện trường trong khoảng freeze.

Cần dùng một mốc thời gian nhất quán, có timezone và quy tắc ngày nghiệp vụ/ngày ghi sổ. Ví dụ giao hàng thực tế lúc 23:30 ngày cuối tháng nhưng WMS đồng bộ sang ERP lúc 00:15 ngày đầu tháng mới; ngày nghiệp vụ và ngày hệ thống nhận phải được phân biệt.

### 9.2. Quy tắc phân định trước/sau cutover

Một ma trận đơn giản:

| Thời điểm/trạng thái | Xử lý |
| --- | --- |
| Giao dịch đã ghi sổ trước cutover | Nằm trong lịch sử hoặc đã phản ánh trong số dư; không ghi lại như giao dịch mới |
| Số dư tại thời điểm cutover | Nạp theo opening balance đã đối soát |
| Giao dịch chưa hoàn tất trước cutover | Chuyển open transaction hoặc hoàn tất trên hệ thống cũ theo quyết định |
| Giao dịch phát sinh trong freeze | Ghi theo biểu mẫu/quy trình dự phòng, nhập một lần và đối soát |
| Giao dịch sau khi ERP mới mở | Ghi nhận trên ERP mới theo quy trình mới |
| Sự kiện cũ đồng bộ trễ sau cutover | Xử lý theo ngày nghiệp vụ, source reference và trạng thái; không tự tạo trùng |

### 9.3. Freeze không có nghĩa dừng mọi hoạt động

Trong một số hoạt động, doanh nghiệp không thể dừng hoàn toàn giao hàng hoặc nhận hàng. Khi đó cần quy trình ghi nhận tạm thời có kiểm soát: biểu mẫu đánh số, người lập/duyệt, thời điểm, chứng từ đính kèm và quy trình nhập bù. Phải xác định ai kiểm tra việc nhập bù và cách ngăn chứng từ được ghi hai lần.

## 10. Thiết kế ma trận lựa chọn cho từng loại dữ liệu

Có thể dùng ma trận sau để quyết định chiến lược:

| Câu hỏi | Chuyển lịch sử chi tiết | Chuyển số dư | Chuyển giao dịch mở | Archive |
| --- | --- | --- | --- | --- |
| Cần tiếp tục xử lý giao dịch? | Không đủ nếu chỉ có lịch sử đã đóng | Không đủ nếu thiếu trạng thái | Có | Không |
| Cần xem chứng từ quá khứ ngay trong ERP mới? | Có | Không | Chỉ các chứng từ còn mở | Có thể, nếu archive tích hợp tra cứu |
| Cần số liệu đúng tại ngày cutover? | Không thay thế số dư | Có | Cần thiết cho nghĩa vụ còn mở | Không |
| Cần thu/chi/đối chiếu hóa đơn còn mở? | Không nếu chỉ chuyển lịch sử đóng | Cần số dư nhưng có thể thiếu chi tiết | Có, theo open item | Không |
| Cần phân tích xu hướng nhiều năm? | Có thể | Chỉ số dư kỳ | Không đủ | Có thể qua data warehouse/archive |
| Cần giảm tải ERP mới? | Giảm hoặc chọn lọc | Có | Chỉ chuyển phần đang mở | Có |
| Cần lưu bằng chứng kiểm toán? | Có thể | Không đủ nếu thiếu chứng từ | Cần cho nghĩa vụ còn mở | Có nếu archive đáp ứng truy xuất |

### 10.1. Mẫu quyết định theo từng miền

Mỗi miền nên có một dòng quyết định:

| Trường | Nội dung cần ghi |
| --- | --- |
| Data domain | GL, AR, AP, Inventory, Procurement, Assets... |
| Cutover date/time | Mốc cắt |
| Historical scope | Khoảng thời gian/loại giao dịch cần chuyển |
| Opening balance scope | Số dư nào, theo chiều nào, nguồn nào |
| Open transaction scope | Trạng thái nào được chuyển và trường bắt buộc |
| Archive location | Hệ thống cũ, archive hoặc data warehouse |
| Source owner | Chủ dữ liệu nguồn |
| Target owner | Chủ dữ liệu đích |
| Mapping rule | Mã cũ–mới, tài khoản, đơn vị, pháp nhân |
| Reconciliation | Công thức, mức dung sai và bằng chứng |
| Acceptance | Người ký và tiêu chí đạt |
| Exception | Dữ liệu thiếu, sai lệch và cách xử lý |

## 11. Ví dụ xuyên suốt: doanh nghiệp phân phối chuyển ERP giữa kỳ

*Tình huống giả định để minh họa cách kết hợp ba nhóm dữ liệu.*

Một doanh nghiệp phân phối chuyển sang ERP mới vào ngày **01/07/2026**. Hệ thống cũ đang quản lý tài chính, mua hàng, bán hàng và kho. Doanh nghiệp quyết định:

- Giữ lịch sử giao dịch đã hoàn tất trong hệ thống cũ ở chế độ chỉ đọc và đưa dữ liệu tổng hợp cần thiết vào BI.
- Chuyển số dư GL, tồn kho, tài sản và các số dư cần thiết tại cuối ngày **30/06/2026**.
- Chuyển chi tiết các hóa đơn AR/AP còn mở, PO/SO chưa hoàn tất và hàng đang đi đường để tiếp tục xử lý.
- Không chuyển lại các hóa đơn đã thanh toán hoặc đơn hàng đã đóng thành giao dịch đang mở.

### 11.1. Dữ kiện tài chính minh họa

Tại thời điểm cutover:

- Hóa đơn khách hàng AR-100: 50 triệu VND, đã thu 20 triệu, còn 30 triệu.
- Hóa đơn nhà cung cấp AP-200: 40 triệu VND, đã thanh toán 10 triệu, còn 30 triệu.
- Hóa đơn AP-201: 15 triệu VND, đã thanh toán đủ.
- PO-300: 100 chiếc, đã nhận 60, còn 40 chiếc.
- SO-400: 80 chiếc, đã giao 50, còn 30 chiếc.
- Tồn kho ITEM-01: 500 chiếc, giá trị kế toán 75 triệu VND.
- Một khoản thanh toán 30 triệu cho NCC-08 đã gửi ngân hàng nhưng chưa nhận kết quả.

### 11.2. Quyết định migration

| Đối tượng | Nhóm | Cách xử lý |
| --- | --- | --- |
| AR-100 | Open AR | Chuyển chi tiết số còn lại 30 triệu, giữ số hóa đơn và ngày đến hạn |
| AP-200 | Open AP | Chuyển chi tiết số còn lại 30 triệu, giữ tham chiếu và payment status |
| AP-201 | Historical/closed | Không chuyển thành AP mở; lưu archive/tra cứu |
| PO-300 | Open PO | Chuyển dòng hàng, 60 đã nhận, 40 còn mở, giá và liên kết GR |
| SO-400 | Open SO | Chuyển 50 đã giao, 30 còn lại và lịch giao |
| ITEM-01 | Opening inventory | Nạp 500 chiếc và giá trị 75 triệu theo chiều kho/lô cần thiết |
| Thanh toán NCC-08 | Pending payment | Xác minh ngân hàng; chuyển trạng thái chờ hoặc kết quả đã xác nhận, không tạo lệnh trùng |
| Hóa đơn và giao dịch đã đóng | Historical | Lưu trong hệ thống cũ read-only và BI theo nhu cầu |

### 11.3. Kiểm tra chống ghi nhận trùng

- AR-100: nạp số còn lại 30 triệu vào open AR. Tổng AR control account phải khớp với tổng open AR sau migration.
- AP-200: nạp số còn lại 30 triệu vào open AP. AP-201 đã trả đủ không được nạp lại thành công nợ.
- PO-300: nạp 40 chiếc còn phải nhận; 60 chiếc đã nhận không được tạo thêm phiếu nhận mới.
- SO-400: nạp 30 chiếc còn phải giao; 50 chiếc đã giao không được xuất lại.
- ITEM-01: opening stock là 500 chiếc; không nạp lại các phiếu nhập lịch sử đã tạo nên số lượng này như giao dịch tăng tồn mới.
- Thanh toán NCC-08: xác minh trạng thái ngân hàng trước khi tạo lệnh mới; đối soát AP và sao kê sau khi có kết quả.

### 11.4. Phạm vi lịch sử cần tra cứu

Người dùng có thể cần xem hóa đơn AP-201 đã thanh toán để trả lời kiểm toán hoặc nhà cung cấp. Nếu dữ liệu không được migrate vào ERP mới, cần có cách tìm trong hệ thống cũ/archive theo mã NCC, số hóa đơn, ngày và số tiền. Cần xác định người có quyền tra cứu, thời gian đáp ứng và cách lưu bằng chứng xuất trình.

## 12. Thiết kế chi tiết cho số dư đầu kỳ và subledger

### 12.1. Số dư GL phải khớp với sổ phụ

Đối với các tài khoản kiểm soát:

- AR control account phải khớp tổng open AR theo pháp nhân/tiền tệ và chiều cần quản lý.
- AP control account phải khớp tổng open AP.
- Inventory control account phải khớp giá trị tồn kho theo phương pháp và phạm vi đã chốt.
- Fixed Asset GL phải khớp sổ tài sản theo nguyên giá/hao mòn/giá trị còn lại, theo cấu trúc sổ.
- Bank/cash GL phải khớp số dư tiền và các khoản điều chỉnh/đối chiếu được xác định.

Phải thống nhất cơ chế nạp: nạp subledger rồi để hệ thống tạo bút toán kiểm soát, hoặc nạp GL và subledger theo cơ chế migration được thiết kế để không ghi nhận hai lần. Không trộn hai phương pháp.

### 12.2. Chi tiết open item

Một open item nên có:

- Mã đối tác và pháp nhân.
- Số chứng từ gốc và ID cũ.
- Ngày chứng từ, ngày hạch toán và ngày đến hạn.
- Tiền tệ gốc, số tiền gốc, đã thanh toán/đã bù trừ và số còn lại.
- Tài khoản, điều khoản thanh toán, trạng thái dispute/block.
- Liên kết tới credit note, payment, PO/GR hoặc chứng từ liên quan.
- Ngày cutover và nguồn dữ liệu.
- Mapping mã cũ–mới.

Nếu một hóa đơn có nhiều khoản thanh toán một phần, cần quyết định có chuyển lịch sử thanh toán chi tiết hay chỉ số đã thanh toán và số dư còn lại. Dù chọn cách nào, phải có bằng chứng đối chiếu để người dùng giải thích số còn lại.

### 12.3. Đối chiếu tiền tệ

Với giao dịch đa tiền tệ, có thể cần giữ:

- Số dư theo tiền tệ giao dịch.
- Số dư quy đổi theo tiền tệ chức năng.
- Tỷ giá ghi nhận và tỷ giá tại cutover theo chính sách.
- Chênh lệch tỷ giá đã ghi nhận và chưa thực hiện.
- Quy tắc đánh giá lại sau go-live.

Không chỉ nạp một số quy đổi tổng nếu hệ thống mới cần tiếp tục thu/chi bằng tiền tệ gốc hoặc tính chênh lệch tỷ giá.

## 13. Mapping dữ liệu và giữ liên kết với hệ thống cũ

Migration không chỉ copy dữ liệu. Nó phải chuyển đổi mã và cấu trúc sang mô hình mới mà vẫn giữ khả năng truy ngược.

### 13.1. Mapping cần quản lý

| Loại mapping | Ví dụ |
| --- | --- |
| Customer/Supplier | CUST-OLD-01 → CUST-NEW-081 |
| Item | MAT-008 → ITEM-00008 |
| Chart of accounts | 131001 → 112010 |
| Cost center | CC-110 → CC-130 |
| Warehouse/location | WH-A01 → WH-01 / BIN-001 |
| UoM | BOX → CTN hoặc PCS theo mapping được duyệt |
| Currency/rate type | Mã tiền tệ và loại tỷ giá |
| Document reference | OLD-INV-100 → ERP-AR-OPEN-001 |
| User/employee | Mã người dùng cũ → identity mới |

Không được thay mã chỉ dựa trên tên gần giống. Mapping cần owner, quy tắc match, ngày hiệu lực, trạng thái, bằng chứng xác minh và cách xử lý trường hợp không khớp.

### 13.2. Giữ external reference

Với chứng từ đã chuyển, nên lưu mã chứng từ cũ hoặc external reference để người dùng truy vết giữa ERP mới và hệ thống cũ. Không nhất thiết giữ nguyên số chứng từ nếu ERP mới có quy tắc đánh số riêng, nhưng phải có bảng liên kết ổn định.

### 13.3. Lịch sử thay đổi và audit

Nếu cần chuyển lịch sử phê duyệt hoặc thay đổi dữ liệu, phải xác định dữ liệu nào có thể chuyển thành audit record, dữ liệu nào chỉ lưu archive. Không giả lập người duyệt hoặc timestamp nếu nguồn không có. Nếu chỉ chuyển trạng thái cuối cùng, phải ghi rõ lịch sử chi tiết nằm ở đâu.

## 14. Quy trình migration: từ profiling đến load cuối

### 14.1. Các bước chuẩn

1. **Inventory nguồn:** liệt kê hệ thống, bảng/đối tượng, miền dữ liệu, owner và khối lượng.
2. **Chốt chiến lược:** chọn lịch sử, số dư, open items và archive theo từng miền.
3. **Profile dữ liệu:** đo độ đầy đủ, trùng, sai định dạng, orphan reference và trạng thái không hợp lệ.
4. **Làm sạch:** sửa dữ liệu có owner xác nhận, không tự suy đoán giá trị.
5. **Mapping:** xác định mã cũ–mới, trường, đơn vị, tiền tệ và quy tắc chuyển đổi.
6. **Thiết kế load:** thứ tự nạp, dependency, batch, retry và kiểm soát lỗi.
7. **Mock migration:** chạy thử trên môi trường test, đo thời gian và báo cáo sai lệch.
8. **Đối soát:** kiểm tra count, tổng tiền, số lượng, trạng thái và quan hệ chứng từ.
9. **Business sign-off:** chủ dữ liệu xác nhận kết quả.
10. **Cutover/final load:** freeze nguồn, trích xuất delta cuối, nạp và đối soát.
11. **Reconciliation sau mở hệ thống:** kiểm tra giao dịch đầu tiên và các số dư trọng yếu.
12. **Archive/handover:** chuyển hệ thống cũ sang read-only hoặc archive theo kế hoạch.

### 14.2. Sơ đồ quy trình

```mermaid
flowchart TD
    A["Kiểm kê nguồn và chủ dữ liệu"] --> B["Chọn lịch sử / opening / open items / archive"]
    B --> C["Profile và làm sạch"]
    C --> D["Mapping và thiết kế load"]
    D --> E["Mock migration"]
    E --> F["Đối soát kỹ thuật và nghiệp vụ"]
    F --> G{"Owner ký xác nhận?"}
    G -->|Không| H["Sửa dữ liệu/quy tắc và chạy lại"]
    H --> E
    G -->|Có| I["Freeze và trích xuất delta cuối"]
    I --> J["Load số dư và giao dịch mở"]
    J --> K["Đối soát sau load"]
    K --> L{"Go/no-go đạt?"}
    L -->|Không| M["Khắc phục/rollback theo runbook"]
    L -->|Có| N["Mở ERP mới và theo dõi"]
    N --> O["Archive hệ thống cũ và bàn giao"]
```

### 14.3. Thứ tự nạp tham chiếu

Thứ tự thường phải xét dependency, ví dụ:

1. Pháp nhân, tổ chức, kỳ tài chính và chart of accounts.
2. Khách hàng, nhà cung cấp, hàng hóa, đơn vị tính và kho.
3. Tài khoản, role và mapping dữ liệu chủ.
4. Số dư GL và các subledger theo thứ tự đã thiết kế.
5. Tồn kho, tài sản và số dư chuyên ngành.
6. Open AR/AP, PO/SO, giao nhận và giao dịch liên quan.
7. Liên kết chứng từ, attachment, audit/history được chọn.
8. Kiểm tra, đối soát và mở giao dịch.

Đây chỉ là thứ tự tham chiếu. Hệ thống cụ thể có thể cần nạp subledger trước GL hoặc theo batch riêng. Cần kiểm thử dependency để tránh nạp chứng từ trước khi đối tác, tài khoản hoặc đơn vị tồn tại.

## 15. Mock migration và kiểm soát chất lượng

Một lần load thử phải gần với khối lượng và quy trình thực tế. Chạy thử một vài bản ghi mẫu không đủ chứng minh cutover có thể hoàn tất đúng cửa sổ.

### 15.1. Nội dung mock migration

- Dữ liệu đủ đại diện cho từng pháp nhân, miền, loại giao dịch và trường hợp ngoại lệ.
- Khối lượng đủ để đo tốc độ export, transform, load và reconciliation.
- Mapping phiên bản gần với mapping cuối.
- Có cả giao dịch một phần, nhiều tiền tệ, nhiều đơn vị, mã cũ và dữ liệu lỗi.
- Có log lỗi, retry, restart và khả năng chạy lại batch.
- Có báo cáo trước/sau và danh sách bản ghi bị loại.
- Có người dùng nghiệp vụ xác nhận kết quả.

### 15.2. Chỉ số chất lượng

| Chỉ số | Cách hiểu |
| --- | --- |
| Record count reconciliation | Số bản ghi nguồn, hợp lệ, nạp thành công, bị loại và còn lỗi |
| Value reconciliation | Tổng tiền theo tài khoản/đối tác/tiền tệ trước và sau |
| Quantity reconciliation | Số lượng theo mã hàng/kho/lô/vị trí |
| Referential integrity | Tỷ lệ tham chiếu hợp lệ tới master/parent document |
| Open item completeness | Tỷ lệ giao dịch mở có đủ trường để tiếp tục xử lý |
| Duplicate rate | Số bản ghi trùng theo khóa nghiệp vụ |
| Rejected record rate | Tỷ lệ bản ghi bị từ chối và nguyên nhân |
| Load duration | Thời gian từng bước và tổng thời gian |
| Delta capture accuracy | Khả năng lấy đủ thay đổi phát sinh sau lần trích xuất trước |
| Audit traceability | Tỷ lệ bản ghi có source reference và mapping truy vết |

Không đặt ngưỡng pass chung cho mọi miền. Ví dụ số dư GL trọng yếu có thể yêu cầu khớp tuyệt đối theo quy tắc kế toán; một số trường mô tả lịch sử có thể có dung sai hoặc tỷ lệ đầy đủ được phê duyệt. Mọi dung sai phải có owner, lý do và giới hạn rõ.

## 16. Đối soát theo từng loại dữ liệu

### 16.1. Đối soát GL

- Tổng Nợ/Có và số dư theo tài khoản/pháp nhân.
- Số dư theo kỳ và chiều báo cáo.
- Mapping tài khoản cũ–mới.
- Tài khoản kiểm soát với AR/AP/Inventory/Assets.
- Số dư ngoại tệ và chênh lệch quy đổi.
- Các bút toán dồn tích/điều chỉnh.

### 16.2. Đối soát AR/AP

- Số lượng open item.
- Tổng số dư theo khách hàng/nhà cung cấp, tiền tệ và ngày đến hạn.
- Số tiền gốc, đã thu/đã trả, còn lại.
- Credit note, payment, offset và dispute.
- Tổng subledger với tài khoản kiểm soát GL.
- Mã chứng từ gốc và liên kết với hệ thống cũ.

### 16.3. Đối soát tồn kho

- Số lượng theo item, kho, vị trí, lô/serial và trạng thái.
- Giá trị theo phương pháp định giá và tiền tệ.
- Hàng đang đi đường, hàng ký gửi và hàng bị giữ.
- Đơn vị tính, quy đổi và độ chính xác.
- Tổng giá trị inventory với GL control account.
- Phiếu chuyển kho/nhận/xuất còn mở.

### 16.4. Đối soát tài sản

- Số lượng tài sản và mã tài sản.
- Nguyên giá, hao mòn lũy kế, giá trị còn lại.
- Phương pháp, thời gian và lịch khấu hao tiếp theo.
- Tài sản đang xây dựng và giao dịch tăng/giảm mở.
- Tổng sổ tài sản với GL.
- Cost center, vị trí và người quản lý.

### 16.5. Đối soát giao dịch mở

Với mỗi chứng từ mở, so sánh:

- Số chứng từ, dòng, đối tác và pháp nhân.
- Giá trị/số lượng gốc, đã thực hiện, còn lại.
- Trạng thái phê duyệt và trạng thái nghiệp vụ.
- Các chứng từ liên kết đã phát sinh.
- Người phụ trách và ngày cần hoàn tất.
- Hệ thống nguồn và external reference.
- Có bị nạp trùng hay đã hoàn tất trên hệ thống cũ sau lần trích xuất không.

## 17. Archive lịch sử và khả năng tra cứu sau go-live

Nếu không chuyển toàn bộ lịch sử vào ERP mới, cần thiết kế cách truy cập thay thế trước khi tắt hệ thống cũ.

### 17.1. Yêu cầu archive

- Lưu dữ liệu/chứng từ ở định dạng có thể đọc lâu dài.
- Giữ khóa tìm kiếm: mã chứng từ, pháp nhân, đối tác, ngày, số tiền, mã hàng.
- Giữ liên kết tài liệu đính kèm và lịch sử phê duyệt nếu cần.
- Phân quyền theo vai trò và mục đích.
- Có log truy cập/xuất dữ liệu.
- Backup, kiểm tra phục hồi và quản lý tính toàn vẹn.
- Có quy trình trả lời yêu cầu kiểm toán/khách hàng/nhà cung cấp.
- Xác định owner và SLA tra cứu.

### 17.2. Phương án archive

Có thể cân nhắc:

- Hệ thống ERP cũ ở chế độ read-only.
- Kho dữ liệu hoặc data warehouse cho lịch sử phân tích.
- Kho tài liệu/record management cho chứng từ và file.
- Snapshot dữ liệu có schema/documentation để tra cứu.
- Công cụ báo cáo lịch sử được kiểm soát.

Một file export CSV hoặc backup database không tự động trở thành archive đầy đủ. Cần thử tìm một chứng từ thực tế, truy xuất file đính kèm, xác minh quyền và tái lập báo cáo cần thiết.

### 17.3. Liên kết ERP mới với lịch sử cũ

ERP mới có thể lưu trường external reference hoặc link tra cứu tới archive. Ví dụ trên open AR item, người dùng có thể xem mã hóa đơn cũ, nguồn dữ liệu và nơi truy cập bản gốc. Không nhúng đường dẫn không ổn định hoặc cấp quyền rộng tới kho archive.

## 18. Quản lý rủi ro và quyết định go/no-go

### 18.1. Rủi ro thường gặp

| Rủi ro | Hậu quả | Kiểm soát |
| --- | --- | --- |
| Chỉ chuyển GL, thiếu open AR/AP | Không biết hóa đơn nào cần thu/chi | Chuyển open item chi tiết và đối soát |
| Nạp opening stock rồi nạp lại phiếu nhập cũ | Tồn kho tăng gấp đôi | Phân ranh lịch sử và số dư |
| Chuyển hóa đơn đã trả thành open | Thanh toán trùng | Kiểm tra payment status và số còn lại |
| Bỏ sót giao dịch phát sinh trong freeze | Mất đơn hàng/chứng từ | Delta extraction và log giao dịch tạm |
| Không chuyển hàng đang đi đường | Sai tồn và quyền sở hữu | Danh sách in-transit và xác nhận hai bên |
| Mapping mã sai | Giao dịch gắn nhầm đối tác/tài khoản | Data owner sign-off và mapping test |
| Archive không truy cập được | Không đáp ứng tra cứu/kiểm toán | Test archive và phục hồi trước go-live |
| Không có owner cho sai lệch | Lỗi tồn đọng sau mở hệ thống | Reconciliation owner và SLA |
| Nạp cả subledger và GL trùng | Lệch sổ cái | Chốt phương pháp posting migration |
| Cutover quá lâu | Trễ go-live, gián đoạn vận hành | Mock migration và runbook đo thời gian |

### 18.2. Điều kiện go

- Chiến lược migration đã được Process Owner và Data Owner phê duyệt theo miền.
- Số dư GL và subledger đối soát đạt ngưỡng đã duyệt.
- Open items có đầy đủ trạng thái, số còn lại và owner.
- Tồn kho, tài sản và các số dư chuyên ngành đã được xác nhận.
- Không có bản ghi trùng hoặc lỗi trọng yếu chưa xử lý.
- Delta extraction và freeze đã được diễn tập.
- Archive lịch sử truy cập được nếu không migrate toàn bộ.
- Người dùng, đội vận hành và nhà cung cấp sẵn sàng.
- Có phương án rollback/contingency và người có thẩm quyền quyết định.

### 18.3. Điều kiện no-go

Cần hoãn hoặc giới hạn phạm vi nếu:

- Trial balance không cân hoặc không đối soát được với subledger.
- Open AR/AP hoặc tồn kho không có chi tiết đủ để tiếp tục xử lý.
- Có nguy cơ ghi trùng số dư và giao dịch lịch sử.
- Không xác định được giao dịch nào thuộc trước/sau cutover.
- Mapping trọng yếu chưa được chủ dữ liệu xác nhận.
- Giao dịch trong freeze không có cách ghi nhận và nhập bù.
- Archive được cam kết nhưng chưa chứng minh khả năng truy xuất.
- Thời gian load thực tế vượt cửa sổ cho phép mà chưa có phương án.

## 19. Bài tập thực hành

### Đề bài

Một doanh nghiệp phân phối dự kiến chuyển ERP vào **01/07/2026**. Dữ liệu tại cuối ngày **30/06/2026** có các tình huống sau:

1. Hóa đơn khách hàng AR-100: 50.000.000 VND, đã thu 20.000.000 VND, còn 30.000.000 VND.
2. Hóa đơn nhà cung cấp AP-200: 40.000.000 VND, đã thanh toán 10.000.000 VND, còn 30.000.000 VND.
3. Hóa đơn AP-201: 15.000.000 VND đã thanh toán đủ.
4. PO-300: 100 chiếc, giá 500.000 VND/chiếc; đã nhận 60 chiếc, còn 40 chiếc chưa nhận.
5. SO-400: 80 chiếc, đã giao 50 chiếc, còn 30 chiếc chưa giao.
6. Tồn kho ITEM-01: 500 chiếc, giá trị kế toán 75.000.000 VND.
7. Một khoản thanh toán 30.000.000 VND cho NCC-08 đã gửi ngân hàng nhưng chưa có xác nhận.
8. Hệ thống cũ có 4 năm lịch sử hóa đơn và phiếu nhập/xuất đã hoàn tất; người dùng cần tra cứu khi kiểm toán nhưng không cần tiếp tục xử lý các chứng từ này trong ERP mới.

**Yêu cầu:**

1. Phân loại từng mục thành lịch sử, số dư đầu kỳ hoặc giao dịch đang mở; giải thích mục nào có thể thuộc nhiều lớp nhưng phải tránh nạp trùng.
2. Đề xuất chiến lược cho lịch sử 4 năm: migrate toàn bộ, chọn lọc hay archive; nêu điều kiện để lựa chọn.
3. Xác định chi tiết cần chuyển cho AR-100, AP-200 và AP-201.
4. Thiết kế cách chuyển PO-300 và SO-400 sao cho số đã nhận/đã giao không phát sinh lần hai.
5. Xử lý khoản thanh toán đang chờ ngân hàng.
6. Nêu cách nạp tồn kho 500 chiếc và đối chiếu với GL.
7. Lập ít nhất sáu bước đối soát trước/sau cutover và năm điều kiện go/no-go.
8. Nêu cách người dùng truy xuất hóa đơn lịch sử nếu chúng không được migrate vào ERP mới.

<details>
<summary>Gợi ý tự đối chiếu</summary>

- AR-100: chuyển open AR với số còn lại 30 triệu; lưu số gốc 50 triệu và đã thu 20 triệu để giải thích.
- AP-200: chuyển open AP 30 triệu; giữ số hóa đơn và thông tin thanh toán một phần.
- AP-201: không nạp thành công nợ mở; lưu archive/historical record và bằng chứng đã thanh toán.
- PO-300: chuyển 40 chiếc còn phải nhận, đồng thời giữ tham chiếu 60 chiếc đã nhận; không tạo lại GR cho 60 chiếc.
- SO-400: chuyển 30 chiếc còn phải giao; 50 chiếc đã giao chỉ là lịch sử/đã thực hiện.
- Tồn kho: nạp 500 chiếc theo các chiều quản lý và giá trị 75 triệu; không nạp lại phiếu nhập cũ làm tăng tồn. Đối chiếu inventory subledger với GL.
- Thanh toán đang chờ: xác minh ngân hàng; nếu đã thực hiện thì ghi nhận kết quả và đối chiếu AP, nếu chưa thực hiện thì chuyển trạng thái chờ/lệnh hợp lệ; không tạo lệnh trùng.
- Lịch sử 4 năm: có thể giữ read-only/archive nếu tìm kiếm, quyền, tính toàn vẹn và thời gian lưu được đáp ứng; chỉ migrate chọn lọc vào ERP mới nếu có nhu cầu nghiệp vụ rõ.
- Đối soát: trial balance, AR/AP open items, inventory quantity/value, open PO/SO, payment status, delta records, archive search.
- Go/no-go: GL và subledger khớp; open items có đủ chi tiết; không có duplicate; mapping được ký; delta/freeze diễn tập đạt; archive truy xuất được; có owner và rollback plan.

</details>

## 20. Bộ hồ sơ bàn giao và checklist quyết định migration

### 20.1. Hồ sơ cần có

1. **Data inventory:** nguồn, miền, đối tượng, khối lượng và owner.
2. **Migration strategy matrix:** lịch sử, opening balance, open items và archive theo miền.
3. **Cutover boundary:** ngày/giờ, timezone, freeze, delta và quy tắc giao dịch phát sinh trong khoảng chuyển.
4. **Data mapping:** mã cũ–mới, tài khoản, đối tác, hàng hóa, UoM, kho và tổ chức.
5. **Open transaction register:** chứng từ mở, số còn lại, owner, trạng thái và cách xử lý.
6. **Opening balance register:** số dư theo tài khoản/chiều, nguồn và biên bản xác nhận.
7. **Historical archive plan:** nơi lưu, quyền, khóa tìm kiếm, backup và SLA tra cứu.
8. **Mock migration report:** count, value, quantity, lỗi, thời gian và kết quả xử lý.
9. **Reconciliation pack:** GL/subledger, tồn kho, tài sản, AR/AP, PO/SO và delta.
10. **Cutover runbook:** thứ tự load, checkpoint, go/no-go, contingency và rollback.
11. **Acceptance sign-off:** chữ ký Data Owner, Finance, Operations, IT và Process Owner.
12. **Support/handover:** owner sai lệch còn mở, SLA và quy trình tra cứu.

### 20.2. Checklist phê duyệt

- [ ] Đã phân biệt rõ lịch sử, số dư đầu kỳ và giao dịch đang mở.
- [ ] Chiến lược được quyết định theo từng miền dữ liệu, không áp dụng một lựa chọn cho toàn hệ thống.
- [ ] Mục tiêu tra cứu, báo cáo, vận hành và kiểm toán đã được xác định.
- [ ] Dữ liệu lịch sử không được nạp lại làm thay đổi số dư hiện hành.
- [ ] Số dư GL có phương pháp đối chiếu với subledger.
- [ ] Open AR/AP giữ đúng số còn lại, trạng thái và tham chiếu chứng từ.
- [ ] PO/SO, giao nhận, hàng đang đi đường và thanh toán chờ có phương án tiếp tục xử lý.
- [ ] Tồn kho và tài sản có đủ chi tiết để vận hành và đối chiếu.
- [ ] Mã cũ–mới, external reference và mapping được chủ dữ liệu phê duyệt.
- [ ] Có ngày/giờ cutover, freeze, delta extraction và quy tắc giao dịch đến trễ.
- [ ] Mock migration đã kiểm tra khối lượng, thời gian, lỗi và khả năng chạy lại.
- [ ] Không có ghi nhận trùng giữa opening balance, subledger, history và open transaction.
- [ ] Archive lịch sử đã được thử truy xuất, phân quyền và phục hồi.
- [ ] Có đối soát trước/sau và tiêu chí go/no-go.
- [ ] Có owner cho mọi sai lệch và kế hoạch hỗ trợ sau go-live.

**Điểm cần ghi nhớ:** chọn phạm vi migration là quyết định về cách doanh nghiệp vừa tiếp tục vận hành vừa giữ được khả năng tra cứu và kiểm soát. **Lịch sử** phục vụ truy vết, **số dư đầu kỳ** tạo điểm xuất phát cho hệ thống mới, còn **giao dịch đang mở** giúp hoàn tất nghĩa vụ chưa xong. Khi ba nhóm được phân định theo từng miền, có ngày cutover rõ, mapping ổn định và đối soát chống ghi trùng, dự án có thể chuyển ERP mà vẫn bảo toàn số liệu và tính liên tục của nghiệp vụ.

