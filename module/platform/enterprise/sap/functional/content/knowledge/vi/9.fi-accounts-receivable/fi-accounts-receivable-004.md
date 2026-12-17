# Phân biệt partial payment với residual item theo cách xử lý công nợ

Khách hàng trả ít hơn số phải thu không tự quyết định hệ thống phải dùng partial payment hay residual item. Hai cách có thể làm số dư tài khoản khách hàng giảm đúng cùng một số tiền, nhưng tạo trạng thái khoản mục khác nhau. Nếu chỉ kiểm tra tổng dư nợ, người học sẽ bỏ sót invoice nào còn mở, khoản nào đã clearing và phần còn lại phải được theo dõi ở đâu.

Trong module SAP_FUNCTIONAL, bài này tập trung vào kiểm chứng quy trình Công nợ phải thu: nối khoản thu với hóa đơn, đọc bút toán, đối chiếu open item và xác định tác động tới theo dõi nợ. Các dữ liệu minh họa là **giả định phục vụ học tập**, không phải kết quả đã chạy trên hệ thống SAP hoặc chính sách bắt buộc cho một doanh nghiệp.

Sau bài học, người học cần:

- Phân biệt partial payment, residual item, payment on account và xóa chênh lệch.
- Giải thích vì sao cùng dư nợ thuần nhưng danh sách open item khác nhau.
- Đối chiếu Invoice Reference, clearing và khoản còn lại.
- Kiểm tra reason code, baseline và ngày đến hạn trước khi kết luận đúng.
- Xác định khoản nào cần chọn khi nhận phần tiền còn thiếu.

## 1. Điểm khác biệt quyết định nằm ở clearing

Theo SAP, partial payment giữ cả invoice gốc và khoản thu là các open item; residual item clearing invoice/khoản thu và tạo một open item mới cho phần chênh lệch. Hai cách có thể cho cùng số dư khách hàng nhưng khác cấu trúc khoản mục. [SAP Help – Partial Payments Versus Residual Items](https://help.sap.com/docs/SAP_S4HANA_CLOUD/918bca53037f408f91a2295d04ac16bc/279bad94d6414e05aab0cacf42eb3803.html?locale=en-US)

| Tiêu chí cốt lõi | Partial payment | Residual item |
|---|---|---|
| Invoice gốc sau xử lý | Vẫn open | Đã được clearing |
| Khoản thu đã nhận | Tạo khoản Có còn open để đối chiếu | Được dùng trong xử lý clearing |
| Phần còn thiếu | Nhìn qua số dư thuần của các khoản mở liên quan | Có một khoản Nợ mới cho phần còn lại |
| Đối tượng theo dõi tiếp | Invoice gốc cùng khoản thu mở liên quan | Residual item và liên kết tới invoice gốc |
| “Cleared” của invoice gốc có nghĩa đã thu đủ tiền mặt? | Không áp dụng nếu invoice chưa clearing | Không; phải xem khoản còn lại được tạo |

Không diễn giải residual item thành “khách đã trả đủ invoice” theo nghĩa dòng tiền. Nó thể hiện hệ thống đã khép khoản gốc và chuyển số còn phải thu sang khoản mới, với dấu vết phù hợp.

Ngược lại, một invoice còn open trong nhánh partial không có nghĩa doanh nghiệp chưa nhận đồng nào. Phải nhìn cả khoản thu đối ứng và tính đúng số dư.

## 2. Bộ dữ liệu giả định để so hai phương pháp

Dùng hai bản dữ liệu độc lập có cùng nội dung kinh tế. Sau khi thực hành nhánh A, đặt lại dữ liệu hoặc dùng một phạm vi thử tách biệt trước khi làm nhánh B. Không ghi cả hai phương pháp cho cùng một khoản thu rồi cộng kết quả.

| Thuộc tính | Dữ liệu học tập |
|---|---|
| Mã công ty | AR01 |
| Khách hàng | CUS-P04 |
| Tiền tệ chứng từ và công ty | VND |
| Mã nghiệp vụ hóa đơn | INV-P04 |
| Ngày hóa đơn và ghi sổ ban đầu | 15/06/2026 |
| Tổng phải thu | 10.000.000 VND |
| Baseline của invoice | 15/06/2026 |
| Điều khoản giả định | Thanh toán toàn bộ sau 30 ngày lịch, không chiết khấu |
| Ngày đến hạn theo giả định | 15/07/2026 |
| Khoản thu lần đầu | REC-P04, nhận ngày 25/07/2026 |
| Số tiền thực nhận | 7.000.000 VND |
| Phần vẫn phải thu | 3.000.000 VND |
| Khoản thu còn lại để mở rộng thực hành | REC-P04-2, nhận 3.000.000 ngày 05/08/2026 |

Giả định không có phí ngân hàng, chiết khấu, thuế phải xử lý lúc thu tiền, withholding tax hoặc ngoại tệ trong ví dụ. Mục tiêu là cô lập khác biệt về công nợ. Không suy ra cách xử lý thuế hay phí thực tế từ bộ dữ liệu đã lược bỏ các yếu tố này.

Các mã INV-P04 và REC-P04 là nhãn nghiệp vụ. Sau khi chạy sandbox, phải ghi lại số chứng từ SAP thực tế cùng company code, fiscal year và dòng khách hàng. Không giả định nhãn bài tập là số được SAP tự cấp.

### 2.1. Số kiểm soát chung cho cả hai nhánh

Trước nhận tiền: phải thu 10.000.000 VND.

Sau nhận 7.000.000: **10.000.000 − 7.000.000 = 3.000.000 VND**.

Sau nhận thêm 3.000.000 và xử lý đúng: **10.000.000 − 7.000.000 − 3.000.000 = 0 VND**.

Trong cả hai nhánh, dòng tiền lần đầu phải là 7.000.000, không phải 10.000.000. Giá trị clearing của invoice và số tiền ngân hàng thực nhận đo những việc khác nhau.

## 3. Đọc chứng từ gốc và quy ước Nợ/Có

Trong ví dụ thông thường của tài khoản khách hàng:

- Ghi Nợ khách hàng làm tăng phải thu.
- Ghi Có khách hàng làm giảm phải thu.
- Khoản thu tiền ghi Nợ ngân hàng hoặc tài khoản trung gian thu tiền theo thiết kế.
- “Số dư còn phải thu” phải tính theo chiều Nợ/Có, không cộng trị tuyệt đối mọi dòng.

Bút toán hóa đơn giản lược ban đầu:

| Dòng | Tài khoản/đối tượng học tập | Nợ (VND) | Có (VND) |
|---|---|---:|---:|
| 1 | CUS-P04 qua tài khoản đối chiếu phải thu | 10.000.000 | 0 |
| 2 | Doanh thu minh họa | 0 | 10.000.000 |

Bảng bỏ qua thuế và phân tách dòng để tập trung vào công nợ. Trong hệ thống thực tế, invoice có thể được tạo từ FI hoặc SD, có nhiều dòng và tài khoản liên quan. Khi xử lý khoản thu, không ghi lại doanh thu chỉ để tạo residual item.

Trước mỗi nhánh, kiểm tra invoice đúng khách hàng AR01/CUS-P04, số tiền 10.000.000, đang open và chưa có khoản thu khác. Một số dư 3.000.000 không đủ để chứng minh đang xử lý đúng invoice nếu khách hàng có nhiều giao dịch.

## 4. Nhánh A — nhận 7.000.000 dưới dạng partial payment

### 4.1. Bản chất xử lý

Partial payment ghi nhận tiền đã nhận nhưng chưa clearing invoice gốc. Khoản Có mới được theo dõi cùng khoản Nợ gốc. SAP Learning mô tả kết quả của cách này là hai open item khi một invoice được trả thiếu trong tình huống đơn giản. [SAP Learning – Posting Manual Incoming Payments](https://learning.sap.com/courses/customer-payments-in-receivables-management/posting-manual-incoming-payments_f94d8e0d-e36c-4efe-8779-bdf601c13106)

Bút toán khoản thu giản lược dự kiến:

| Dòng | Tài khoản/đối tượng | Nợ (VND) | Có (VND) |
|---|---|---:|---:|
| 1 | Ngân hàng/tài khoản trung gian thu tiền | 7.000.000 | 0 |
| 2 | CUS-P04 — khoản thu partial | 0 | 7.000.000 |

Không tạo thêm dòng chi phí 3.000.000 để cân bằng. Hai dòng trên đã cân bằng và phần 3.000.000 tiếp tục là số dư phải thu của các khoản mở.

### 4.2. Danh sách công nợ kỳ vọng

| Khoản mục | Nợ | Có | Trạng thái sau partial |
|---|---:|---:|---|
| INV-P04 | 10.000.000 | 0 | Open |
| REC-P04 | 0 | 7.000.000 | Open |
| **Dư Nợ thuần** | | | **3.000.000** |

Giá trị gốc hiển thị của INV-P04 không bị sửa thành 3.000.000 chỉ vì đã nhận partial payment. Khoản thu 7.000.000 cũng không biến thành một credit memo giảm doanh thu. Nó là chứng từ thu tiền cần được phân biệt theo loại nguồn và bút toán.

Kết luận đúng có ba phần: đã nhận 7.000.000; invoice gốc còn open; sau khi xét khoản thu liên quan thì còn phải thu 3.000.000.

### 4.3. Tham chiếu invoice không phải clearing

Trong các luồng được SAP mô tả, tùy chọn Use Invoice Ref. trong Edit Options for Journal Entries hỗ trợ liên kết partial payment với open item gốc. Có liên kết này không làm hai khoản tự trở thành cleared. [SAP KBA 3399348 – Partial payment and residual payment](https://userapps.support.sap.com/sap/support/knowledge/en/3399348)

Khi kiểm tra, cần đọc đúng trường Invoice Reference hoặc liên kết chức năng tương ứng. Chỉ gõ “INV-P04” vào line item text không đủ để chứng minh đã thiết lập liên kết xử lý. Text hỗ trợ người đọc, còn tham chiếu có cấu trúc cần được xác minh riêng.

Nếu partial payment không có liên kết mong muốn, số dư khách hàng vẫn có thể bằng 3.000.000. Sai lệch nằm ở khả năng gắn khoản thu với invoice và quy trình theo dõi, không nhất thiết ở tổng tài khoản.

### 4.4. Cách trình bày cho người thu hồi nợ

Thông tin nên thể hiện:

> Hóa đơn INV-P04: 10.000.000 VND. Đã nhận REC-P04: 7.000.000 VND. Hai khoản còn mở theo phương pháp partial payment; số cần tiếp tục thu là 3.000.000 VND trong phạm vi này.

Không gửi một mô tả chỉ ghi “invoice open 10.000.000” mà bỏ khoản tiền đã nhận. Cũng không sửa hóa đơn gốc để màn hình chỉ còn 3.000.000 nếu nghiệp vụ thực sự cần giữ cấu trúc partial.

## 5. Nhánh B — xử lý phần thiếu thành residual item

Đặt lại dữ liệu hoặc dùng bản thử độc lập. Invoice ban đầu vẫn là 10.000.000 và khoản tiền nhận duy nhất lần đầu vẫn là 7.000.000.

### 5.1. Bản chất xử lý

Residual item clearing khoản gốc và tạo khoản mở mới cho phần thiếu. Khoản mới phải giữ được tham chiếu tới invoice theo cơ chế của luồng dùng. SAP mô tả residual được xử lý riêng ở lần thu tiếp theo. [SAP KBA 3399348 – Partial payment and residual payment](https://userapps.support.sap.com/sap/support/knowledge/en/3399348)

Phần còn thiếu của nhánh là **3.000.000 VND**, không phải 7.000.000. Phải phân biệt số tiền nhận với số tiền residual khi nhập và xem trước kết quả.

### 5.2. Minh họa ảnh hưởng kế toán

Một cách thể hiện giản lược của chứng từ thu/clearing là:

| Dòng | Đối tượng | Nợ (VND) | Có (VND) | Vai trò |
|---|---|---:|---:|---|
| 1 | Ngân hàng/tài khoản trung gian thu tiền | 7.000.000 | 0 | Tiền thực nhận |
| 2 | CUS-P04 — residual mới | 3.000.000 | 0 | Phần phải thu còn lại |
| 3 | CUS-P04 — dòng đối ứng clearing khoản gốc | 0 | 10.000.000 | Đối trừ invoice gốc |
| **Tổng** | | **10.000.000** | **10.000.000** | Cân bằng |

Đây là minh họa giúp giải thích chiều công nợ, không phải khẳng định mọi ứng dụng/luồng SAP đều trình bày đúng một chứng từ ba dòng như vậy. Nếu khoản thu đã được ghi trước rồi mới clearing, cấu trúc và số chứng từ có thể khác; kết quả kinh tế và trạng thái khoản mục vẫn phải được kiểm tra.

Invoice Nợ 10.000.000 được đối trừ với phần Có xử lý khoản gốc. Residual Nợ 3.000.000 còn mở. Ngân hàng chỉ tăng 7.000.000; doanh thu không tăng thêm 3.000.000 vì tạo khoản residual.

### 5.3. Danh sách công nợ kỳ vọng

| Đối tượng | Giá trị liên quan | Trạng thái sau xử lý |
|---|---:|---|
| INV-P04 | 10.000.000 | Cleared |
| Khoản thu/phần xử lý clearing | Theo chứng từ thực tế | Đã tham gia clearing, không để lại thêm khoản Có 7.000.000 làm giảm dư lần nữa |
| Residual từ INV-P04 | Nợ 3.000.000 | Open |
| **Dư Nợ thuần** | **3.000.000** | Theo dõi trên residual |

Nếu vừa có residual Nợ 3.000.000 vừa còn một khoản thu Có 7.000.000 ngoài thiết kế, cần kiểm tra ngay. Cách cộng đó có thể làm số dư bị giảm hai lần hoặc cho thấy việc clearing chưa đúng.

Một kiểm chứng đạt phải thấy cả hai mặt: invoice gốc đã clearing **và** residual mới tồn tại đúng 3.000.000. Chỉ thấy invoice cleared rồi kết luận “khách không còn nợ” là thiếu bằng chứng.

### 5.4. Residual không phải hóa đơn bán hàng mới

Khoản residual là đối tượng tiếp tục theo dõi phần còn phải thu, không tự tạo thêm hàng giao hoặc doanh thu. Hồ sơ cần nối residual về INV-P04 để giải thích nguồn gốc 3.000.000.

Khi trao đổi với khách hàng, mô tả số hóa đơn gốc, khoản đã nhận và phần còn lại. Không gửi thông tin làm khách tưởng được lập thêm một hóa đơn bán hàng 3.000.000 ngoài nghĩa vụ ban đầu.

## 6. So sánh hai kết quả trên cùng bộ số liệu

| Nội dung kiểm tra sau lần thu đầu | Nhánh A: partial payment | Nhánh B: residual item |
|---|---|---|
| Tiền thực nhận | 7.000.000 | 7.000.000 |
| Phải thu thuần còn lại | 3.000.000 | 3.000.000 |
| Invoice gốc INV-P04 | Open 10.000.000 | Cleared |
| Khoản mở để tiếp tục theo dõi | Invoice Nợ 10.000.000 cùng khoản thu Có 7.000.000 | Residual Nợ 3.000.000 |
| Số open item của phạm vi đơn giản này | Hai | Một |
| Cần xem invoice gốc khi nhận tiền cuối? | Có, cùng khoản thu partial liên quan | Cần theo dõi residual và truy về invoice khi giải thích |
| Có làm phát sinh doanh thu mới? | Không trong ví dụ | Không trong ví dụ |
| Có đủ cơ sở kết luận chỉ từ số dư 3.000.000? | Không | Không |

Số open item trong bảng chỉ đúng với ví dụ một invoice, một lần thu và không có dòng công nợ khác. Nếu hóa đơn có trả góp, nhiều lần thanh toán, nhiều khoản phân bổ hoặc quy trình đặc biệt, không dùng con số hai/một làm quy luật đếm áp dụng cho mọi trường hợp.

### 6.1. Ba câu hỏi tránh nhầm

**Đã thu bao nhiêu?** Đọc tiền nhận và bút toán ngân hàng: 7.000.000.

**Khách còn phải trả bao nhiêu?** Đọc số dư công nợ đúng phạm vi: 3.000.000.

**Khoản nào cần theo dõi tiếp?** Đọc open item và liên kết: ở A là tập invoice/khoản thu; ở B là residual.

Ba câu hỏi có liên hệ nhưng không thay thế cho nhau. Nhân viên thu hồi nợ có thể cần phần thứ ba dù kế toán tổng hợp đã xác nhận số dư đúng.

### 6.2. Đừng dùng tổng trị tuyệt đối

Trong nhánh A, cộng trị tuyệt đối 10.000.000 + 7.000.000 = 17.000.000 không phải phải thu. Phải tính Nợ trừ Có trong phạm vi này để được 3.000.000.

Trong nhánh B, cộng cả giá trị invoice đã cleared và residual 3.000.000 cũng không cho số phải thu hiện tại. Cần phân biệt báo cáo lịch sử phát sinh với báo cáo open item.

## 7. Invoice Reference, baseline và ngày đến hạn

### 7.1. Liên kết phải được kiểm tra ở đúng trường

Dấu vết tốt giúp người kiểm tra trả lời: 7.000.000 này thu cho invoice nào, hoặc 3.000.000 residual này xuất phát từ khoản nào?

Tối thiểu lưu company code, customer, fiscal year, journal entry/item của invoice, số khoản thu, số residual nếu có và Invoice Reference thực tế. Có thể thêm text dễ đọc, nhưng không dùng text làm bằng chứng duy nhất của liên kết.

Nếu khoản thu chỉ có tên khách hàng, chưa chắc đã đủ để chọn invoice. Một khách hàng có thể có nhiều invoice cùng số tiền hoặc chuyển khoản chung cho nhiều kỳ. Khi chưa xác định được đối tượng, không gán tùy tiện để tạo kết quả số dư “đẹp”.

### 7.2. Partial payment không mặc nhiên nhận ngày của invoice

Trong Post Incoming Payments của Public Edition được KBA 3080455 mô tả, partial payment không sao chép payment terms/baseline từ invoice gốc; baseline của khoản thu được xác định riêng. KBA cũng mô tả residual payment kế thừa các dữ liệu này trong ngữ cảnh đó. [SAP KBA 3080455 – The baseline date of partial incoming payments](https://userapps.support.sap.com/sap/support/knowledge/en/3080455)

Vì vậy trong nhánh A cần đọc riêng:

- Baseline và due date của invoice gốc.
- Baseline/thuộc tính ngày của khoản thu.
- Invoice Reference nối khoản thu với invoice.
- Cách báo cáo đang đưa khoản Nợ và khoản Có vào nhóm tuổi nợ.

Ngày nhận 25/07 không tự kéo dài hạn trả của invoice gốc từ 15/07 sang một ngày mới. Không dùng ngày của credit item để kết luận khoản phải thu đã được gia hạn.

### 7.3. Residual mới không đồng nghĩa có thời hạn mới

Trong bộ dữ liệu, nếu residual được xác nhận kế thừa điều khoản và baseline của invoice theo luồng nêu trên, kỳ vọng là:

| Thuộc tính | Invoice gốc | Residual kỳ vọng trong ca kế thừa |
|---|---|---|
| Baseline | 15/06/2026 | 15/06/2026 |
| Điều khoản | 30 ngày lịch, không chiết khấu | Cùng điều khoản đã xác nhận |
| Ngày đến hạn | 15/07/2026 | 15/07/2026 |
| Tại ngày nhận 25/07 | Quá hạn 10 ngày | Phần còn phải thu vẫn quá hạn 10 ngày |

Đây là kỳ vọng có điều kiện theo dữ liệu và cơ chế kế thừa đã xác nhận. Khi hệ thống khác có quy tắc riêng cho residual, cần đọc cấu hình và kết quả thực tế. SAP cũng mô tả các lựa chọn điều khoản residual từ invoice hoặc từ thiết lập định trước trong quy trình FI truyền thống. [SAP Help – Differences Exceeding Tolerance Limits](https://help.sap.com/docs/SAP_ERP_SPV/72b431fb78a649da9c8b46951e64fb88/c8e9d353ca9f4408e10000000a174cb4.html?version=6.06.33)

Không tự đổi baseline sang 25/07 rồi cho thêm 30 ngày, tạo due date 24/08 chỉ để báo cáo hết quá hạn. Nếu doanh nghiệp thực sự thỏa thuận gia hạn, đó là thay đổi cần căn cứ và xử lý theo quy trình; không phải hệ quả mặc định của việc chọn residual.

### 7.4. Không kết luận dunning hoặc tín dụng chỉ từ tên phương pháp

Partial và residual đều có thể liên quan khoản thiếu đang được tranh chấp hoặc chưa tranh chấp. Nếu dùng chức năng dispute phù hợp, có thể theo dõi tranh chấp cho cả hai cách; không có quy tắc “partial là không tranh chấp, residual là tranh chấp”. [SAP Help – Partial Payments Versus Residual Items](https://help.sap.com/docs/SAP_S4HANA_CLOUD/918bca53037f408f91a2295d04ac16bc/279bad94d6414e05aab0cacf42eb3803.html?locale=en-US)

Tác động thực tế tới thư nhắc nợ hoặc kiểm soát tín dụng phải được thử theo cấu hình, ngày, block, reason code và liên kết đang áp dụng. Không mặc định residual luôn làm mới tuổi nợ hoặc luôn bị loại khỏi hạn mức tín dụng.

## 8. Reason code và tolerance có thể làm thay đổi kết quả

### 8.1. Lý do chênh lệch phải rõ

Khách trả 7.000.000 thay vì 10.000.000 có thể vì chuyển thiếu, chưa đến lịch trả phần tiếp, tranh chấp chất lượng hoặc tự trừ một khoản. Số chênh 3.000.000 giống nhau không chứng minh cùng cách xử lý.

Đối với nhánh residual, chuẩn bị reason code/lý do được quy trình cho phép và kiểm tra yêu cầu nhập của ứng dụng. Đối với partial, có thể ghi lý do để phục vụ theo dõi. Không chọn mã chỉ vì nó giúp vượt thông báo bắt buộc.

SAP mô tả reason code có thể điều khiển tạo residual hoặc charge off; khi có Charge Off, chênh lệch được đưa sang tài khoản G/L riêng thay vì giữ đúng khoản phải thu theo mục tiêu ví dụ. [SAP Help – Reason Codes](https://help.sap.com/docs/SAP_S4HANA_CLOUD/918bca53037f408f91a2295d04ac16bc/1bbe9ae6af1a431aa8584f6edd919918.html)

### 8.2. Ví dụ chẩn đoán chọn nhầm charge off

Giả định mục tiêu là còn phải thu 3.000.000, nhưng kết quả simulation lại có:

| Đối tượng | Kết quả giả lập bị sai mục tiêu |
|---|---:|
| Tiền nhận | 7.000.000 |
| Phần chênh đưa vào một tài khoản G/L xử lý chênh lệch | 3.000.000 |
| Phải thu còn lại của invoice trong phạm vi | 0 |

Không kết luận đây là residual đúng chỉ vì invoice đã cleared. Cần kiểm tra reason code, Charge Off, tolerance và tài khoản chênh lệch. Nếu mục tiêu vẫn tiếp tục đòi 3.000.000 thì kết quả này không đạt.

Ví dụ chỉ phục vụ đọc simulation. Không thực hiện xóa nợ thật để thử cách hệ thống cân bằng.

### 8.3. Tolerance là điều kiện kiểm soát, không phải quyết định thay người dùng

Tolerance có thể ảnh hưởng cách hệ thống xử lý chênh lệch thanh toán. Cần kiểm tra giới hạn áp dụng cho người dùng/khách hàng và điều kiện cấu hình, không mặc định mọi khoản nhỏ đều được phép bỏ qua. [SAP Help – General Payment Settings](https://help.sap.com/docs/SAP_S4HANA_CLOUD/031c345485b84c8c94265be9ef61d3a8/6594db89b4bd4c6abef5ce3e50e7b5cb.html?locale=en-US&version=LATEST)

Bộ dữ liệu học tập này yêu cầu giữ 3.000.000 là công nợ còn phải thu ở cả hai nhánh. Nếu hệ thống tự đưa chênh sang G/L, ghi nhận đó là khác biệt cần giải thích trước khi tiếp tục; không sửa kỳ vọng thành 0 để hợp thức hóa kết quả.

### 8.4. Credit memo là một nghiệp vụ khác

Một credit memo hợp lệ có thể làm giảm phải thu vì doanh nghiệp chấp thuận giảm giá hoặc nhận hàng trả lại. Việc khách chỉ chuyển 7.000.000 không tự tạo căn cứ phát hành credit memo 3.000.000.

Trước khi chọn phương pháp xử lý, hỏi về bản chất khoản thiếu: doanh nghiệp tiếp tục có quyền thu 3.000.000, đang tranh chấp khoản này hay đã có quyết định giảm công nợ? Partial/residual trong ví dụ đều tiếp tục giữ 3.000.000 là khoản cần theo dõi.

## 9. Khi nào xem xét mỗi cách?

Không có lựa chọn mặc định tốt hơn cho mọi công ty. Chọn theo cách tổ chức công nợ được phê duyệt và kết quả cần giữ.

| Nhu cầu nghiệp vụ | Hướng cần xem xét | Điều phải kiểm chứng |
|---|---|---|
| Giữ invoice gốc mở và theo dõi riêng các lần thu | Partial payment | Tất cả khoản thu được liên kết, không đòi lại số đã nhận |
| Khép invoice gốc và theo dõi phần thiếu bằng khoản mở mới | Residual item | Khoản mới đúng số tiền, tham chiếu, điều khoản và lý do |
| Có tiền khách chuyển nhưng chưa biết invoice nào | Payment on account trong quy trình phù hợp | Không giả vờ đã đối trừ đúng invoice; tiếp tục phân bổ |
| Chênh lệch được chấp thuận xóa theo chính sách | Quy trình difference/charge off được phép | Đúng phê duyệt, tài khoản và không còn ghi là khoản đang thu |
| Có chứng từ giảm giá/điều chỉnh doanh thu hợp lệ | Credit memo theo nguồn | Đúng bản chất, không thay bằng receipt giả |
| Khách trả đủ nhưng bị phí ngân hàng | Phân tích ngân hàng/phí và cách hạch toán được thiết kế | Không coi toàn bộ phần thiếu trên sao kê là khách chưa trả |

SAP Learning phân biệt payment on account với partial có liên hệ invoice, và trình bày các cách dùng reason code cho chênh lệch. Đó là lý do cần xác định đã biết invoice đích hay chưa trước khi chọn cách phân bổ. [SAP Learning – Posting Manual Incoming Payments](https://learning.sap.com/courses/customer-payments-in-receivables-management/posting-manual-incoming-payments_f94d8e0d-e36c-4efe-8779-bdf601c13106)

Không dùng residual chỉ để giảm số dòng hiển thị nếu chính sách cần giữ invoice gốc mở. Cũng không giữ partial vô thời hạn mà thiếu liên kết và đối chiếu các khoản thu. Cách được chọn phải giúp người tiếp theo tiếp tục theo dõi đúng nghĩa vụ.

## 10. Quy trình thực hành trước và sau ghi sổ

### 10.1. Chuẩn bị

1. Xác nhận dữ liệu thử độc lập cho nhánh A hoặc B.
2. Kiểm tra INV-P04 đang open 10.000.000, đúng CUS-P04/AR01/VND.
3. Xác nhận chứng từ thu 7.000.000 ngày 25/07, không có khoản thu trùng.
4. Xác định ứng dụng, quyền và mô hình tài khoản ngân hàng/trung gian.
5. Kiểm tra reason code, tùy chọn Invoice Reference và điều kiện tolerance.
6. Ghi kỳ vọng về số tiền, open item và ngày trước khi thao tác.

### 10.2. Nhập và xem trước

Các ứng dụng như Post Incoming Payments, Clear Incoming Payments và Reprocess Bank Statement Items có thể hỗ trợ partial/residual trong phạm vi được SAP mô tả. Tên trường và cách mở chi tiết cần được đối chiếu với giao diện thực tế. [SAP KBA 3399348 – Partial payment and residual payment](https://userapps.support.sap.com/sap/support/knowledge/en/3399348)

Không sao chép quy ước nhập dấu hoặc vị trí nút từ một ứng dụng khác. Khi nhập, phân biệt:

- Số tiền ngân hàng thực nhận: 7.000.000.
- Số invoice gốc: 10.000.000.
- Phần còn lại nếu chọn residual: 3.000.000.
- Giá trị phân bổ/clearing mà giao diện đang yêu cầu.

Đọc simulation để xác nhận ngân hàng không bị ghi tăng 10.000.000, không có expense/write-off ngoài mục tiêu và phần công nợ đúng phương pháp đã chọn.

### 10.3. Mở lại sau khi post

Lưu số chứng từ SAP, company code, năm và số dòng liên quan. Mở lại từ số đã tạo, không chỉ dựa vào thông báo “posted”.

Sau đó đối chiếu:

| Tiêu chí | Partial kỳ vọng | Residual kỳ vọng |
|---|---|---|
| Ngân hàng/trung gian | Nợ 7.000.000 | Nợ 7.000.000 |
| Dư phải thu | 3.000.000 | 3.000.000 |
| Invoice gốc | Open | Cleared |
| Đối tượng mở mới | Khoản Có thu tiền 7.000.000 | Khoản Nợ residual 3.000.000 |
| Invoice Reference | Kiểm tra liên kết được thiết kế | Kiểm tra khoản residual nối đúng invoice |
| Khoản G/L chênh lệch | Không có trong ca | Không có trong ca |
| Ngày và điều khoản | Đọc riêng invoice/khoản thu | Xác nhận dữ liệu residual theo quy tắc áp dụng |

Cả hai nhánh phải được lưu kết quả thực tế riêng. Chưa chạy thì để “Chưa thực hiện”, không điền kỳ vọng thành kết quả đã quan sát.

## 11. Khi khách thanh toán tiếp 3.000.000

Giả định nhận REC-P04-2 3.000.000 ngày 05/08/2026, không có phí hoặc khoản giảm khác. Thực hành riêng trên từng nhánh, không thu cùng khoản tiền hai lần.

### 11.1. Tiếp tục nhánh partial

Trước lần thu cuối có invoice Nợ 10.000.000 và khoản thu Có 7.000.000 còn open. Khi nhận thêm 3.000.000, phải đối chiếu cả tập khoản liên quan để clearing:

| Khoản tham gia | Nợ (VND) | Có (VND) |
|---|---:|---:|
| INV-P04 | 10.000.000 | 0 |
| REC-P04 lần đầu | 0 | 7.000.000 |
| Khoản thu lần cuối | 0 | 3.000.000 |
| **Tổng** | **10.000.000** | **10.000.000** |

Sau khi xử lý clearing đúng, các khoản được chọn phải có thông tin clearing phù hợp và số dư của phạm vi bằng 0. Chỉ nhận đủ tiền mà chưa thực hiện clearing có thể vẫn để lại khoản mở đối ứng; không kết luận trạng thái chỉ từ phép tính tổng.

Nếu chỉ chọn invoice 10.000.000 và lần thu cuối 3.000.000 mà bỏ khoản partial 7.000.000, giao diện có thể thể hiện chênh lệch không đúng mục tiêu. Đọc danh sách trước khi ghi sổ, không tạo residual mới 7.000.000 để “làm hết thông báo” trong khi khoản thu cũ vẫn tồn tại.

### 11.2. Tiếp tục nhánh residual

Trước lần thu cuối, invoice gốc đã cleared; khoản cần xử lý là residual Nợ 3.000.000.

| Khoản tham gia | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Residual từ INV-P04 | 3.000.000 | 0 |
| Khoản thu lần cuối | 0 | 3.000.000 |
| **Tổng** | **3.000.000** | **3.000.000** |

Sau xử lý đúng, residual được clearing và số dư về 0. Invoice gốc giữ lịch sử clearing lần trước; không mở lại invoice gốc chỉ để nhận khoản tiền cuối.

### 11.3. Dòng tiền và doanh thu sau hoàn tất

| Chỉ tiêu của mỗi nhánh | Kỳ vọng |
|---|---:|
| Tiền thu lần đầu | 7.000.000 |
| Tiền thu lần cuối | 3.000.000 |
| Tổng tiền thu | 10.000.000 |
| Phải thu còn lại sau xử lý đúng | 0 |
| Doanh thu phát sinh thêm vì xử lý partial/residual | 0 trong ví dụ |

Không cộng hai nhánh để thành tổng thu 20.000.000. Chúng là hai cách xử lý cùng một tình huống kinh tế trên hai bản dữ liệu độc lập.

## 12. Đọc báo cáo công nợ, lịch sử và tuổi nợ đúng phạm vi

### 12.1. Chọn góc nhìn phù hợp

Manage Customer Line Items (F0711) phục vụ góc nhìn vận hành công nợ, như tìm khoản mở, khoản chưa phân bổ và các thuộc tính thanh toán. Nó không thay thế việc đọc thông tin G/L chi tiết. [SAP Help – Manage Customer Line Items](https://help.sap.com/docs/SAP_S4HANA_CLOUD/918bca53037f408f91a2295d04ac16bc/37e57e54279c2457e10000000a44176d.html)

Để giải thích kết quả, cần hai hướng đọc:

- Từ customer line items xem khoản nào open/cleared, số tiền và liên kết.
- Từ journal entry xem ngân hàng, khách hàng và mọi dòng chênh lệch phát sinh.

Nếu cần kiểm tra doanh thu, SAP khuyến nghị đi tới journal entry thay vì suy ra từ các cột tổng hợp công nợ. [SAP Help – Manage Customer Line Items: FAQ](https://help.sap.com/docs/SAP_S4HANA_CLOUD/918bca53037f408f91a2295d04ac16bc/3b675ddaf93a47f395e64dfbcd2b03b3.html)

Không so tổng tài khoản đối chiếu chứa nhiều khách hàng với riêng CUS-P04 rồi kết luận chênh lệch. Thu hẹp đúng phạm vi hoặc lập bảng giải thích các khách hàng còn lại.

### 12.2. Ngày chốt ảnh hưởng kết quả khoản mở

| Mốc xem của ca | Nhánh partial | Nhánh residual |
|---|---|---|
| 24/07, trước khoản thu đầu | Invoice 10.000.000 còn phải thu | Invoice 10.000.000 còn phải thu |
| 26/07, sau xử lý khoản thu đầu | Invoice 10.000.000 và khoản Có 7.000.000 còn mở | Residual Nợ 3.000.000 còn mở |
| Sau 05/08 và clearing đúng | Không còn khoản mở của phạm vi | Không còn khoản mở của phạm vi |

Khi xem Open on Key Date ở ngày trước clearing, một khoản có thể được liệt kê open dù dữ liệu hiện tại đã có clearing number. Phải so ngày chốt với clearing date, không chỉ đọc trạng thái hôm nay. [SAP KBA 3169351 – Cleared Items Are Displayed As Open](https://userapps.support.sap.com/sap/support/knowledge/en/3169351)

Để tái hiện báo cáo, giữ customer, company code, currency, trạng thái lọc, key date và khoảng ngày ghi sổ. Khi có ngoại tệ, ghi rõ đang đọc loại tiền nào.

### 12.3. Tuổi nợ cần nhìn khoản còn phải thu và ngày đúng

Tại 25/07 trong ca giả định, invoice đến hạn 15/07 nên quá hạn 10 ngày. Nhánh partial vẫn cần giải thích phần đã nhận 7.000.000 cùng phần còn thu 3.000.000. Nhánh residual cần kiểm tra due date của khoản mới theo cấu hình đã xác nhận.

Không kết luận tuổi nợ được cải thiện chỉ vì residual có posting date mới. Nếu báo cáo cho kết quả khác, kiểm tra đang dùng posting date, baseline hay due date và cách xử lý credit item. Một cách nhóm báo cáo không thay đổi ngày khách đã thực trả.

## 13. Những giới hạn phải kiểm tra trước khi mở rộng ví dụ

Bộ dữ liệu không có chiết khấu, ngoại tệ hoặc thuế chuyển theo thanh toán để người học tập trung vào open item. Khi xuất hiện các yếu tố đó, cần lập kỳ vọng mới trước khi ghi sổ.

### 13.1. Chiết khấu thanh toán

Trong Post Incoming Payments của Public Edition được SAP KBA 3474316 mô tả, partial payment kèm cash discount không được hỗ trợ trong trường hợp nêu; residual là hướng được tài liệu đề cập. Không áp dụng một thao tác chiết khấu cho mọi loại payment chỉ vì cùng là nhận thiếu tiền. [SAP KBA 3474316 – Cash discount not supported with partial payment](https://userapps.support.sap.com/sap/support/knowledge/en/3474316)

Nếu khách trả 7.000.000 và tự nhận 3.000.000 là chiết khấu, phải xác minh thỏa thuận, hạn chiết khấu và quyền xử lý. Không biến toàn bộ phần thiếu thành discount để invoice cleared.

### 13.2. Ngoại tệ

Sự khác biệt về clearing còn có thể ảnh hưởng thời điểm phát sinh chênh lệch tỷ giá thực hiện. SAP mô tả partial payment chưa clearing khoản gốc nên không tạo realized exchange difference ở bước đó; residual clearing khoản gốc có cách ghi nhận khác. [SAP KBA 3687934 – Realized Exchange Differences Not Posted for Partial Payments](https://userapps.support.sap.com/sap/support/knowledge/en/3687934)

Vì vậy “cùng dư nợ ngoại tệ còn lại” chưa đủ để kết luận tác động tiền công ty và lãi/lỗ tỷ giá giống nhau. Khi kiểm thử ngoại tệ, cần thêm tỷ giá invoice, tỷ giá payment, tiền tệ công ty và bút toán chênh lệch vào hồ sơ.

### 13.3. Deferred tax và quy trình đặc biệt

Trong phạm vi Public Edition được KBA 3664070 mô tả, residual item không được hỗ trợ cho invoice có deferred tax theo tình huống lỗi FF804; tài liệu hướng dẫn dùng partial payment. Không gộp luồng này vào ví dụ không có yếu tố thuế. [SAP KBA 3664070 – Residual Payment and Deferred Tax](https://userapps.support.sap.com/sap/support/knowledge/en/3664070)

Down payment request và quy trình trả góp cũng là đối tượng riêng. Không lấy số open item của invoice thông thường trong bài để kết luận trạng thái yêu cầu tạm ứng hoặc mọi special G/L item.

### 13.4. Nhập liệu bắt buộc và tự động hóa

Nếu ứng dụng yêu cầu reason/text khi xử lý chênh lệch, đọc thông báo đầy đủ và kiểm tra quy tắc trường. SAP có KBA riêng cho lỗi yêu cầu text hoặc reason trong các ứng dụng payment có difference. [SAP KBA 3378787 – Text Field Error when Processing Residual Payments](https://userapps.support.sap.com/sap/support/knowledge/en/3378787)

Đối với quy tắc bank statement hoặc lockbox, không mặc định tên phương pháp người dùng hiểu sẽ được tự động chọn đúng. Cần chạy ca đủ tiền/thiếu tiền, kiểm tra processing rule, tolerance và kết quả open item. Luồng thủ công trong bài không chứng minh quy tắc tự động đã được cấu hình.

## 14. Chẩn đoán sai lệch thường gặp

| Biểu hiện | Kiểm tra | Hướng giải thích |
|---|---|---|
| Dư nợ 3.000.000 nhưng invoice còn open 10.000.000 | Khoản thu Có 7.000.000 và phương pháp đã chọn | Có thể đúng với partial |
| Invoice cleared nhưng khách vẫn nợ 3.000.000 | Residual mới, liên kết và số tiền | Có thể đúng với residual |
| Không còn phải thu dù mục tiêu giữ 3.000.000 | Reason code, Charge Off, tolerance, G/L chênh lệch | Có thể đã xử lý thành xóa chênh lệch |
| Ngân hàng tăng 10.000.000 dù chỉ nhận 7.000.000 | Số tiền payment và mô phỏng bút toán | Nhầm số clearing với số tiền thu |
| Residual là 7.000.000 thay vì 3.000.000 | Trường nhập đang yêu cầu amount paid hay remaining amount | Nhầm tiền nhận với phần còn thiếu |
| Có residual 3.000.000 nhưng thêm khoản Có 7.000.000 vẫn mở ngoài thiết kế | Toàn bộ chứng từ và clearing | Có thể đã giảm công nợ hai lần hoặc chọn sai tập khoản |
| Ngày đến hạn residual bị đẩy xa | Baseline, payment terms, cấu hình và thay đổi thủ công | Không mặc định đó là gia hạn hợp lệ |
| Dòng thu có text nhưng không có liên kết mong muốn | Invoice Reference và tùy chọn xử lý | Text không thay thế tham chiếu có cấu trúc |
| Thu đủ 10.000.000 nhưng còn nhiều open item | Clearing status và tập khoản đã chọn | Đủ tiền chưa chứng minh đã clearing |
| Báo cáo quá khứ khác danh sách hiện tại | Key date, posting date và clearing date | Có thể khác do thời điểm |
| Phần tiền cuối làm chênh lệch bất thường | Đã chọn khoản partial cũ hoặc residual đúng chưa | Chọn nhầm đối tượng theo dõi tiếp |
| Muốn giảm công nợ vì khách nói sẽ không trả | Hồ sơ tranh chấp/giảm giá/xóa nợ được duyệt | Không tự biến cam kết của khách thành nghiệp vụ đã chấp thuận |

Khi chuyển sai lệch cho nhóm cấu hình, gửi đầu vào, phương pháp mong đợi, số chứng từ, phạm vi báo cáo, log và kết quả bút toán. Câu “số dư đúng nhưng SAP xử lý lạ” chưa giúp xác định phần nào sai.

## 15. Kịch bản kiểm thử và bằng chứng cần lưu

| Mã thử | Nội dung | Kỳ vọng | Kết quả thực tế |
|---|---|---|---|
| PP-01 | Partial nhận 7.000.000 cho invoice 10.000.000 | Invoice Nợ 10.000.000 và khoản thu Có 7.000.000 còn open; dư Nợ 3.000.000 | Chưa thực hiện |
| PP-02 | Kiểm tra liên kết partial | Invoice Reference/thiết lập liên kết đúng thiết kế; không nhầm với clearing | Chưa thực hiện |
| RI-01 | Residual từ cùng bộ dữ liệu độc lập | Invoice gốc cleared; residual Nợ 3.000.000 open | Chưa thực hiện |
| RI-02 | Kiểm tra lý do và Charge Off | Không phát sinh tài khoản xóa chênh lệch ngoài mục tiêu | Chưa thực hiện |
| DT-01 | Kiểm tra baseline/due date | Đọc riêng từng khoản; không tự gia hạn vì residual mới | Chưa thực hiện |
| CL-01 | Nhận 3.000.000 cuối trên nhánh partial | Đối chiếu tập invoice 10.000.000, khoản thu 7.000.000 và khoản thu 3.000.000; clearing đúng | Chưa thực hiện |
| CL-02 | Nhận 3.000.000 cuối trên nhánh residual | Clearing đúng residual 3.000.000; không mở lại invoice gốc để ghi nhận lần nữa | Chưa thực hiện |
| RP-01 | Xem theo ngày chốt trước/sau thanh toán | Giải thích được khác biệt trạng thái theo thời điểm | Chưa thực hiện |

Hồ sơ mỗi phép thử nên có phiên bản SAP, ứng dụng, customer/company code/currency, trạng thái trước thử, tùy chọn phương pháp, dữ liệu nhập, simulation, số chứng từ sau post và bộ lọc báo cáo. Bằng chứng thiếu trạng thái trước thử sẽ khó phân biệt tác động của lần này với dữ liệu đã có.

Nếu chỉ có thể đọc tài liệu và làm tính toán, kết luận là “đã xác định kỳ vọng”. Không đánh dấu cột thực tế là đạt. Nếu có hệ thống thử, chỉ ghi sổ trong phạm vi được cấp và giữ riêng các nhánh để không nhận cùng tiền hai lần.

## 16. Bài tập tự kiểm chứng

Các bài dưới đây độc lập. Bài 1 dùng bộ số mới để luyện nguyên tắc; các bài còn lại nêu rõ khi dùng lại dữ liệu INV-P04.

### Bài 1 — Cùng dư nợ, khác khoản mở

Một invoice giả định 12.000.000 VND được trả 9.000.000. Không có chiết khấu, phí, thuế lúc thanh toán hoặc ngoại tệ.

1. Phải thu thuần còn lại bao nhiêu?
2. Nếu partial, những khoản nào còn mở và giá trị Nợ/Có?
3. Nếu residual, invoice gốc ở trạng thái nào và khoản mới bao nhiêu?
4. Có được cộng hai phương pháp để kết luận đã thu 18.000.000 không?

### Bài 2 — Chỉ có ảnh số dư

Một người gửi ảnh tài khoản CUS-P04 còn dư Nợ 3.000.000 rồi nói “đã chứng minh dùng residual đúng”.

1. Ảnh đó đã đủ phân biệt phương pháp chưa?
2. Cần bổ sung bằng chứng gì?
3. Nếu invoice gốc còn open 10.000.000 cùng khoản Có 7.000.000, nên giải thích thế nào?

### Bài 3 — Nhận phần còn lại

Trên nhánh partial của INV-P04, đã có invoice Nợ 10.000.000 và partial receipt Có 7.000.000 còn open. Khách chuyển tiếp 3.000.000.

1. Tập khoản cần đối chiếu để hoàn tất gồm gì?
2. Vì sao chỉ chọn invoice với lần thu 3.000.000 là chưa đầy đủ?
3. Sau xử lý đúng, tổng tiền thu và số dư là bao nhiêu?

### Bài 4 — Invoice cleared nhưng residual không xuất hiện

Sau nhận 7.000.000 cho INV-P04, invoice đã cleared, số dư công nợ bằng 0 và có một dòng 3.000.000 vào tài khoản G/L chênh lệch.

1. Kết quả có đạt mục tiêu giữ phần thiếu phải thu không?
2. Kiểm tra cấu hình/dữ liệu nào?
3. Có thể kết luận “cleared nên khách đã trả đủ” không?

### Bài 5 — Residual có posting date mới

Invoice đến hạn 15/07. Residual được tạo ngày 25/07. Trong ca đã xác nhận residual kế thừa baseline 15/06 và điều khoản 30 ngày.

1. Ngày đến hạn kỳ vọng của residual là ngày nào?
2. Tại 25/07, phần còn lại quá hạn bao nhiêu ngày?
3. Người dùng có nên đổi baseline sang 25/07 chỉ vì muốn báo cáo không còn quá hạn không?

## 17. Gợi ý đối chiếu bài tập

### Bài 1

Dư nợ thuần là **3.000.000 VND**.

Partial: invoice Nợ **12.000.000** và khoản thu Có **9.000.000** cùng open. Residual: invoice gốc cleared, phần còn lại là khoản Nợ mới **3.000.000** cần theo dõi.

Hai phương pháp là hai nhánh thử độc lập. Không cộng để thành 18.000.000; mỗi nhánh chỉ nhận 9.000.000 trong tình huống của bài.

### Bài 2

Chưa đủ. Cần trạng thái invoice, danh sách open/cleared item, payment/clearing document, residual nếu có, Invoice Reference và bút toán liên quan.

Nếu invoice open 10.000.000 cùng khoản thu Có 7.000.000, kết quả phù hợp cấu trúc **partial payment** của ví dụ, với dư phải thu 3.000.000. Không thể gọi là residual chỉ vì số dư bằng 3.000.000.

### Bài 3

Tập cần đối chiếu là invoice Nợ **10.000.000**, khoản thu Có **7.000.000** và khoản thu cuối Có **3.000.000**. Bỏ khoản thu đầu sẽ làm mất phần tiền đã nhận trong tập clearing và tạo ra chênh lệch không đúng mục tiêu.

Sau xử lý đúng, tổng thu là **10.000.000 VND**, số dư phải thu **0**, và các khoản liên quan có trạng thái clearing phù hợp.

### Bài 4

Không đạt mục tiêu của ca còn phải thu 3.000.000. Kiểm tra reason code/Charge Off, tolerance và account determination cho chênh lệch, đồng thời xác nhận có thao tác khác ngoài thiết kế không.

Invoice cleared không chứng minh đã nhận đủ 10.000.000 tiền mặt. Trong dữ kiện này chỉ nhận 7.000.000 và chênh lệch đã đi vào G/L, thay vì còn là công nợ residual như mục tiêu.

### Bài 5

Ngày đến hạn kỳ vọng vẫn là **15/07/2026** theo điều kiện kế thừa đã xác nhận. Tại **25/07/2026**, phần còn lại quá hạn **10 ngày**.

Không tự đổi baseline chỉ để thay cách báo cáo tuổi nợ. Gia hạn cần căn cứ và quy trình phù hợp; posting date mới của residual không tự là quyết định gia hạn.

Khi thực hành, kết luận cần nêu cả số tiền đã nhận, số dư còn lại và đối tượng công nợ phải theo dõi tiếp. Ba thông tin này giúp phân biệt đúng partial payment với residual item ngay cả khi số dư tài khoản giống nhau.
