# Giao dịch đa tiền tệ hoặc liên đơn vị theo phạm vi áp dụng

## 1. Mục tiêu của kiểm thử liên phòng ban

Một giao dịch ERP hiếm khi kết thúc trong một phân hệ. Đơn bán có thể đi qua bán hàng, kho, vận tải, công nợ và kế toán tổng hợp; giao dịch mua bán nội bộ có thể liên quan hai pháp nhân, giao nhận, hàng đang đi đường, phải thu/phải trả nội bộ và đóng kỳ. Nếu mỗi đội chỉ kiểm thử phần mềm của mình, lỗi tại ranh giới giữa các phòng ban có thể không được phát hiện.

**Kiểm thử liên phòng ban (cross-functional testing)** xác minh một luồng nghiệp vụ xuyên suốt qua nhiều vai trò, phân hệ, pháp nhân hoặc hệ thống. Kiểm thử phải chứng minh dữ liệu, trạng thái, thời điểm, quyền phê duyệt và bút toán được chuyển đúng giữa các bên; đồng thời xác nhận các tổng kiểm soát khớp ở từng điểm bàn giao.

Với giao dịch đa tiền tệ hoặc liên đơn vị, phạm vi kiểm thử thường phức tạp hơn vì có thể tồn tại nhiều đồng tiền, nhiều sổ, nhiều pháp nhân, thời điểm ghi nhận khác nhau và các quy tắc đối soát riêng. Người kiểm thử phải phân biệt giao dịch thương mại với giao dịch kế toán, ngày giao hàng với ngày ghi sổ, pháp nhân bán với pháp nhân mua và số dư chi tiết với số dư hợp nhất.

Trong phạm vi **ERP_IMPLEMENTATION** — lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống — kiểm thử liên phòng ban là bằng chứng cho thấy thiết kế quy trình và cấu hình ERP vận hành được xuyên suốt, không chỉ pass từng màn hình riêng lẻ.

### Kết quả học tập

Sau bài này, người học có thể:

1. Xác định phạm vi, vai trò và điểm bàn giao của một giao dịch liên phòng ban hoặc liên pháp nhân.
2. Lập kịch bản kiểm thử từ sự kiện nguồn đến chứng từ, số dư và báo cáo đích.
3. Kiểm tra tính nhất quán giữa hai pháp nhân về mã giao dịch, số lượng, giá trị và thời điểm.
4. Xử lý giao dịch đang chuyển tại cutoff và đối chiếu chênh lệch hai phía.
5. Kiểm tra bút toán tạm, hàng đang đi đường và tránh ghi nhận phải trả hai lần.
6. Mở rộng bộ kiểm thử cho đa tiền tệ khi phạm vi triển khai có yêu cầu.
7. Thu thập bằng chứng, phân loại lỗi và đưa ra kết luận nghiệm thu có thể truy vết.

## 2. Cross-functional testing khác gì kiểm thử phân hệ?

Kiểm thử phân hệ thường tập trung vào chức năng của một ứng dụng hoặc một nhóm người dùng. Kiểm thử liên phòng ban theo dõi toàn bộ chuỗi nghiệp vụ và kiểm tra kết quả ở các bên liên quan.

| Loại kiểm thử | Trọng tâm | Ví dụ |
|---|---|---|
| Unit/configuration test | Một quy tắc hoặc cấu hình nhỏ | Điều kiện ghi nhận phải thu nội bộ |
| Module test | Một phân hệ | Tạo phiếu xuất kho trong kho của TM01 |
| Integration test | Trao đổi giữa hai hệ thống | WMS gửi xác nhận xuất hàng về ERP |
| Cross-functional test | Quy trình qua nhiều vai trò/phân hệ | Bán nội bộ, giao hàng, hàng đang đi đường, AP/AR và GL |
| End-to-end test | Kết quả đầu-cuối theo mục tiêu nghiệp vụ | Từ lệnh bán nội bộ tới đối soát hai pháp nhân |
| UAT | Người dùng nghiệp vụ xác nhận phù hợp | Kế toán hai pháp nhân ký đối soát IC-08 |

Một kịch bản cross-functional có thể bao gồm nhiều test tích hợp và module test. Điểm khác biệt là kết quả cuối phải được kiểm tra ở toàn bộ chuỗi và theo góc nhìn của các đơn vị tham gia.

### 2.1. Khi nào cần kiểm thử liên phòng ban?

- Quy trình đi qua nhiều phòng ban hoặc nhiều pháp nhân.
- Dữ liệu được chuyển giữa ERP và hệ thống vệ tinh.
- Hai đơn vị ghi nhận cùng một giao dịch ở hai phía.
- Cutoff hoặc ngày ghi nhận của hai bên khác nhau.
- Giao dịch tạo nhiều bút toán hoặc ảnh hưởng nhiều sổ.
- Có phê duyệt, khóa nghiệp vụ hoặc phân tách nhiệm vụ.
- Có hàng đang đi đường, công nợ nội bộ, phí phân bổ hoặc chênh lệch cần đối soát.
- Một thao tác lặp có thể tạo tác động tài chính hoặc tồn kho lần thứ hai.

## 3. Xác định phạm vi và ranh giới kiểm thử

Trước khi tạo test case, cần mô tả rõ giao dịch nào được kiểm tra, đơn vị nào tham gia và kết quả nào được xem là đúng.

### 3.1. Thành phần phạm vi

| Thành phần | Câu hỏi cần chốt |
|---|---|
| Business objective | Giao dịch phục vụ mục đích gì? |
| Legal entities | Pháp nhân nào bán, pháp nhân nào mua? |
| Organizational units | Company code, plant, kho, đơn vị kinh doanh nào tham gia? |
| Products/services | Mã hàng hoặc dịch vụ nào được sử dụng? |
| Currency | Đồng tiền giao dịch, đồng tiền pháp nhân và đồng tiền tập đoàn? |
| Ownership transfer | Thời điểm nào quyền kiểm soát hoặc trách nhiệm chuyển giao? |
| Documents | Order, delivery, goods receipt, invoice, AP/AR, journal nào được tạo? |
| Timing | Ngày sự kiện, ngày chứng từ, posting date và cutoff? |
| Approvals | Ai tạo, ai xác minh, ai phê duyệt và ai post? |
| Reconciliation | Khóa đối chiếu và tổng kiểm soát nào cần khớp? |
| Evidence | Báo cáo, log, chứng từ và sign-off nào chứng minh kết quả? |

### 3.2. Chọn một khóa giao dịch xuyên suốt

Một giao dịch liên đơn vị cần một khóa tham chiếu xuyên suốt để nối chứng từ của bên bán và bên mua. Ví dụ, mã IC-08 được dùng để liên kết:
- Chứng từ bán nội bộ của pháp nhân gửi.
- Lệnh giao và phiếu xuất.
- Mã chuyến hoặc chứng từ bàn giao cho nhà vận tải nếu có.
- Chứng từ hàng đang đi đường của pháp nhân nhận.
- Hóa đơn nội bộ và khoản phải thu/phải trả.
- Bút toán điều chỉnh cutoff.
- Kết quả đối soát và báo cáo hợp nhất.

Không dùng riêng số tiền hoặc ngày chứng từ làm khóa. Nhiều giao dịch có thể cùng giá trị và cùng ngày.

### 3.3. Phân biệt dữ liệu giao dịch và dữ liệu tham chiếu

Dữ liệu giao dịch gồm số lượng, giá, ngày giao, chứng từ và trạng thái. Dữ liệu tham chiếu gồm pháp nhân, mã hàng, đơn vị tính, đối tác nội bộ, tài khoản và quy tắc định khoản. Test phải xác minh cả hai: giao dịch có thể đúng số lượng nhưng sai pháp nhân hoặc mã đối tác.

## 4. Thiết kế kiểm thử cho giao dịch liên pháp nhân

Một giao dịch liên pháp nhân có ít nhất hai góc nhìn:
- Pháp nhân bán ghi nhận việc giao hàng và khoản phải thu nội bộ theo chính sách.
- Pháp nhân mua ghi nhận hàng nhận hoặc hàng đang đi đường và khoản phải trả nội bộ theo chính sách.
- Hai bên phải đối chiếu được cùng một giao dịch, cùng số lượng, giá trị, đồng tiền và trạng thái.
- Tập đoàn phải xử lý giao dịch nội bộ theo quy tắc hợp nhất đã cấu hình.

### 4.1. Ownership và trách nhiệm

| Vai trò | Trách nhiệm trong kiểm thử |
|---|---|
| Đơn vị bán | Tạo giao dịch, giao hàng, xác nhận ngày chuyển giao và AR nội bộ |
| Đơn vị mua | Xác nhận nhận hàng, hàng đang đi đường, AP nội bộ |
| Kho/vận tải | Xác nhận số lượng, lô/kiện, thời điểm bàn giao và chứng từ vận chuyển |
| Kế toán hai bên | Xác nhận posting date, tài khoản, số dư và đối chiếu |
| Kế toán hợp nhất | Xác nhận giao dịch nội bộ và quy tắc loại trừ khi hợp nhất |
| Master data owner | Xác nhận mã pháp nhân, mã hàng và trading partner |
| Test lead | Điều phối luồng, dữ liệu, bằng chứng và defect |
| Security/control owner | Xác nhận quyền tạo, duyệt, post và điều chỉnh |

### 4.2. Ma trận giao dịch hai phía

| Thuộc tính | Phía bán | Phía mua | Điều kiện đối chiếu |
|---|---|---|---|
| Transaction reference | IC-08 | IC-08 | Cùng khóa |
| Trading partner | Pháp nhân mua | Pháp nhân bán | Đối tác đối ứng |
| Item | HH-IC | HH-IC | Cùng mã hàng theo thiết kế |
| Quantity | 10 chiếc xuất | 10 chiếc đang chuyển/nhận | Khớp số lượng |
| Unit price | 200.000 VND | 200.000 VND | Khớp đơn giá |
| Total value | 2.000.000 VND | 2.000.000 VND | Khớp giá trị |
| Handover date | 30/06/2026 | 30/06/2026 | Cùng mốc chuyển giao |
| Posting date | 30/06/2026 | Điều chỉnh cuối kỳ 30/06/2026 | Cùng kỳ theo cutoff |
| Physical receipt | Đã bàn giao vận tải | Nhận tại kho sau đó | Theo dõi hàng đang đi đường |

Bảng này mô tả kỳ vọng cho kịch bản IC-08. Ngày ghi nhận và tài khoản cụ thể phải theo chính sách kế toán và cấu hình đã phê duyệt.

### 4.3. Nếu phạm vi có đa tiền tệ

Kịch bản thực hành được giao dùng VND cho cả hai pháp nhân, vì vậy không có tỷ giá hoặc chênh lệch quy đổi để tính. Không tự thêm tỷ giá vào ca IC-08. Với dự án có đa tiền tệ, bổ sung các kiểm tra sau:

- Transaction currency, functional/local currency và group/reporting currency.
- Exchange rate type, rate date, source và version của bảng tỷ giá.
- Ngày dùng để quy đổi: document date, posting date, invoice date hoặc settlement date theo chính sách.
- Precision, rounding ở từng dòng và tổng chứng từ.
- Realized FX khi thanh toán và unrealized FX khi đánh giá lại số dư.
- Tài khoản chênh lệch tỷ giá và quy tắc phân bổ theo pháp nhân.
- Đối chiếu số tiền gốc, số tiền quy đổi và tỷ giá đã áp dụng ở hai phía.
- Xử lý tỷ giá thiếu, hết hiệu lực hoặc không phù hợp currency pair.

Không so số tiền ở hai đồng tiền khác nhau trước khi thống nhất currency và rate date. Nếu hai bên dùng tỷ giá hoặc ngày tỷ giá khác nhau theo thiết kế, test phải xác nhận chênh lệch được giải thích và hạch toán đúng.

## 5. Dữ liệu thực hành IC-08

### 5.1. Phạm vi được cung cấp

Công ty thương mại TM01, kho K01, tháng 06/2026, giờ Việt Nam. Ca giao dịch liên đơn vị sử dụng VND. Đây là nhánh độc lập về giao dịch nội bộ, không cộng số liệu với đơn hàng bán ngoài KH-08 hoặc mã hàng HH-08.

| Trường | Dữ kiện |
|---|---|
| Transaction ID | IC-08 |
| Bên bán | TM01 |
| Bên mua | TM02 |
| Mã hàng | HH-IC |
| Số lượng | 10 chiếc |
| Đơn giá | 200.000 VND/chiếc |
| Giá trị | 2.000.000 VND |
| Thời điểm chuyển quyền kiểm soát | Bên giao bàn giao cho nhà vận tải ngày 30/06/2026 |
| Ghi nhận phía bán | Phải thu nội bộ 2.000.000 ngày 30/06 |
| Lịch nguồn phía mua | Hàng và phải trả được ghi nhận ngày 01/07 |
| Điều chỉnh cuối tháng 6 | Kế toán TM02 phê duyệt hàng đang đi đường và phải trả nội bộ 2.000.000 |
| Đối soát sau điều chỉnh | Chênh lệch hai bên bằng 0 |
| Xử lý ngày 01/07 | Chuyển hàng đang đi đường sang tồn kho |
| Kiểm soát ghi nhận | Nếu quy trình nhận tự tạo AP, hoàn nhập bút toán tạm trước khi ghi nhận chính thức |
| Phạm vi riêng | Theo dõi IC-08 tách biệt với KH-08 và HH-08 |

Giá trị được tính từ 10 chiếc nhân 200.000 đồng/chiếc, bằng 2.000.000 đồng. Ca này không có thuế, chiết khấu hoặc chênh lệch tỷ giá trong dữ kiện được cung cấp.

### 5.2. Timeline kiểm thử

| Mốc | Sự kiện | Kết quả cần xác minh |
|---|---|---|
| 30/06/2026 | TM01 bàn giao 10 chiếc HH-IC cho nhà vận tải | Thời điểm chuyển quyền kiểm soát được ghi nhận |
| 30/06/2026 | TM01 ghi nhận phải thu nội bộ 2.000.000 | AR nội bộ thuộc kỳ tháng 6 |
| Trước khi khóa kỳ tháng 6 | TM02 chưa ghi nhận hàng/AP theo lịch nguồn | Phát hiện lệch thời điểm giữa hai bên |
| Trước khi khóa kỳ tháng 6 | Kế toán TM02 phê duyệt điều chỉnh hàng đang đi đường và AP 2.000.000 | Hai bên đối soát cùng kỳ, variance 0 |
| 01/07/2026 | Hàng thực tế được nhận và xử lý theo quy trình | Chuyển hàng đang đi đường sang tồn kho |
| 01/07/2026 | Quy trình nhận có thể tự tạo AP | Hoàn nhập/clear bút toán tạm trước khi ghi nhận chính thức để không double count |

### 5.3. Điều kiện đầu vào

Trước khi chạy test:
- Pháp nhân TM01 và TM02 được cấu hình đúng và có quan hệ giao dịch nội bộ.
- Mã HH-IC được mở cho đúng phạm vi tổ chức và đơn vị tính chiếc.
- Trading partner và mapping tài khoản nội bộ được xác nhận.
- Hai bên dùng cùng transaction reference IC-08.
- Quy tắc chuyển quyền kiểm soát khi bàn giao cho nhà vận tải được phê duyệt.
- Quy tắc ghi nhận hàng đang đi đường và AP cuối kỳ được controller hai bên xác nhận.
- Người tạo, người phê duyệt và người post có quyền đúng vai trò.
- Dữ liệu test được đặt lại sau mỗi lần chạy để tránh số dư của lần trước ảnh hưởng.

## 6. Luồng nghiệp vụ đầu-cuối IC-08

### Bước 1 — Khởi tạo giao dịch nội bộ

Bên bán TM01 tạo giao dịch bán 10 chiếc HH-IC cho TM02. Kiểm tra pháp nhân bán/mua, trading partner, mã hàng, đơn vị tính, số lượng, đơn giá, tổng giá trị và mã tham chiếu IC-08.

### Bước 2 — Xuất hàng và bàn giao vận tải

Kho bên bán xác nhận xuất 10 chiếc. Nhà vận tải nhận hàng ngày 30/06/2026. Lưu bằng chứng bàn giao và thời điểm chuyển quyền kiểm soát theo điều kiện của bài thực hành.

### Bước 3 — Ghi nhận phía bán

TM01 ghi nhận phải thu nội bộ 2.000.000 ngày 30/06. Test phải xác minh khoản phải thu gắn đúng trading partner TM02 và reference IC-08. Các tài khoản doanh thu, giá vốn và tồn kho đi theo cấu hình intercompany đã duyệt; không suy đoán tài khoản cụ thể nếu blueprint chưa quy định.

### Bước 4 — Xác định hàng đang đi đường phía mua

Tại cutoff 30/06, TM02 chưa nhận hàng vật lý nhưng quyền kiểm soát đã chuyển theo điều kiện giao. Phải phát hiện chênh lệch giữa AR phía bán và dữ liệu ghi nhận phía mua. Không kết luận thiếu hàng chỉ vì chưa có goods receipt vật lý.

### Bước 5 — Điều chỉnh cuối kỳ tại TM02

Kế toán TM02 kiểm tra bằng chứng bàn giao, mã IC-08, số lượng và giá trị; sau đó phê duyệt bút toán hàng đang đi đường và phải trả nội bộ 2.000.000 trong tháng 6. Điều chỉnh phải được ghi nhận đúng kỳ, có người phê duyệt và liên kết chứng từ gốc.

### Bước 6 — Đối soát hai phía

Đối chiếu:
- Transaction reference IC-08.
- TM01 AR nội bộ và TM02 AP nội bộ.
- Trading partner hai phía.
- Mã HH-IC và 10 chiếc.
- Giá trị 2.000.000 VND.
- Ngày chuyển giao 30/06.
- Posting period và trạng thái phê duyệt.
- Hàng đang đi đường ở TM02.

Kết quả đối soát sau điều chỉnh phải có variance bằng 0 theo dữ kiện bài tập.

### Bước 7 — Nhận hàng ngày 01/07

Khi hàng được nhận vật lý, TM02 thực hiện quy trình nhận và chuyển hàng đang đi đường sang tồn kho. Kiểm tra quantity, mã hàng, đơn vị tính và liên kết với IC-08.

### Bước 8 — Ngăn ghi nhận AP hai lần

Nếu goods receipt hoặc quy trình nhận tự tạo khoản phải trả, phải hoàn nhập hoặc clear bút toán tạm đã ghi ở cuối tháng 6 trước khi ghi nhận chính thức. Kết quả cuối phải chỉ có một khoản phải trả nội bộ 2.000.000, không phải hai khoản.

### Bước 9 — Đóng giao dịch

Hai pháp nhân ký đối soát, owner tài chính xác nhận số dư, kho xác nhận hàng nhận, và controller xác nhận cutoff/điều chỉnh. Lưu test evidence và trạng thái IC-08 riêng.

## 7. Điểm kiểm soát tại từng phòng ban

| Phòng ban | Dữ liệu kiểm tra | Bằng chứng cần có | Lỗi cần phát hiện |
|---|---|---|---|
| Bán hàng nội bộ | TM01, TM02, HH-IC, quantity, price | Order/contract/reference | Sai trading partner hoặc mã hàng |
| Kho bên bán | 10 chiếc xuất, ngày 30/06 | Delivery/issue record | Xuất thiếu hoặc xuất lặp |
| Vận tải | Bàn giao nhà vận tải 30/06 | Handover evidence | Ngày bàn giao sai hoặc thiếu chứng từ |
| Kế toán TM01 | AR nội bộ 2.000.000 | AR document, posting date | Sai pháp nhân hoặc kỳ |
| Kho/kế toán TM02 | Goods in transit 10 chiếc | Transit record/adjustment | Không ghi nhận hàng đang đi đường |
| Kế toán TM02 | AP nội bộ 2.000.000 | Approved journal/AP evidence | Thiếu AP hoặc ghi trùng |
| Nhận hàng TM02 | 10 chiếc nhận ngày 01/07 | Goods receipt | Sai số lượng hoặc sai tham chiếu |
| Kế toán GL | Tài khoản và kỳ | Journal/GL report | Sai tài khoản, sai kỳ hoặc double count |
| Hợp nhất | Trading partner và số dư nội bộ | IC reconciliation | Không khớp hai phía hoặc loại trừ sai |
| Controller | Cutoff và sign-off | Close checklist | Điều chỉnh không được duyệt |

## 8. Kiểm soát cutoff và hàng đang đi đường

Cutoff là một điểm kiểm soát nghiệp vụ, không chỉ là thời gian chạy báo cáo. Với IC-08, ngày chuyển quyền kiểm soát là 30/06 trong khi hàng vật lý được nhận sau đó. Vì vậy, hai bên có thể có thời điểm chứng từ khác nhau nhưng phải phản ánh đúng cùng một sự kiện kinh tế theo chính sách.

### 8.1. Kiểm tra mốc thời gian

- Ngày bàn giao nhà vận tải: 30/06/2026.
- Ngày ghi nhận AR của TM01: 30/06/2026.
- Ngày điều chỉnh hàng đang đi đường và AP của TM02: trước khi khóa sổ tháng 6.
- Ngày nhận vật lý và chuyển sang tồn kho: 01/07/2026.

Không dùng ngày hàng vào kho 01/07 để thay thế ngày chuyển quyền kiểm soát 30/06 nếu điều kiện giao hàng của test quy định khác.

### 8.2. Kiểm tra hàng đang đi đường

Tại cutoff, TM02 cần có hồ sơ chứng minh:
- Mã giao dịch IC-08.
- Bên giao TM01 và bên nhận TM02.
- HH-IC, số lượng 10 chiếc.
- Giá trị 2.000.000 VND.
- Ngày và bằng chứng bàn giao.
- Trạng thái chưa nhận vật lý.
- Bút toán tạm và người phê duyệt.

### 8.3. Không nhầm thời điểm với lỗi tích hợp

Nếu dữ liệu phía mua được ghi nhận ngày 01/07 theo lịch nguồn, chênh lệch với AR ngày 30/06 là một ngoại lệ cutoff cần điều chỉnh. Không tự sửa timestamp nguồn để làm hai bên giống nhau. Giữ ngày sự kiện thực tế, ngày ghi nhận hệ thống và posting date; xử lý bằng chứng và bút toán đúng quy trình.

## 9. Bút toán tạm và kiểm soát double count

Bút toán cụ thể phụ thuộc cấu hình kế toán, nhưng nguyên tắc là giá trị của IC-08 chỉ được ghi nhận một lần trong từng lớp tài sản/công nợ tương ứng.

### 9.1. Mô hình khái niệm cuối tháng 6

Tại TM02, bút toán điều chỉnh hàng đang đi đường có thể được mô tả khái niệm:

| Bên Nợ | Bên Có | Giá trị |
|---|---|---:|
| Hàng đang đi đường | Phải trả nội bộ | 2.000.000 |

Đây là minh họa theo dữ kiện bài tập. Tài khoản thực tế và thời điểm ghi nhận phải theo chart of accounts, accounting policy và cấu hình đã duyệt.

### 9.2. Khi nhận hàng ngày 01/07

Nếu quy trình nhận chỉ chuyển phân loại tài sản, có thể chuyển giá trị từ hàng đang đi đường sang tồn kho theo thiết kế. Nếu quy trình goods receipt/invoice receipt tự tạo bút toán inventory và AP, phải xử lý bút toán tạm trước hoặc đồng thời theo cơ chế clear/reversal đã kiểm thử.

Điều kiện bắt buộc:
- Không giữ hai khoản AP 2.000.000 cho cùng IC-08.
- Không ghi nhận hai lần giá trị hàng 2.000.000.
- Không xóa chứng từ tạm khỏi audit trail.
- Bút toán hoàn nhập/clear phải tham chiếu điều chỉnh cuối tháng 6.
- Chứng từ nhận hàng chính thức phải tham chiếu IC-08.
- Số dư sau xử lý phải khớp đúng một lần với giá trị giao dịch.

### 9.3. Cách kiểm tra double count

Lọc theo:
- IC-08 và các chứng từ tham chiếu.
- Trading partner.
- AP open item.
- Goods-in-transit balance.
- Inventory value.
- GR/IR hoặc tài khoản clearing nếu có.
- Posting date và reversal reference.

Nếu có hai dòng AP cùng 2.000.000 cho cùng giao dịch, test phải fail. Nếu số dư AP tổng hợp đúng do một khoản khác bù trừ, kiểm tra theo transaction key vẫn phải phát hiện.

## 10. Đối soát liên đơn vị và hợp nhất

Đối soát phải được thực hiện ở cả cấp giao dịch và cấp tổng hợp.

### 10.1. Đối soát chi tiết

| Tiêu chí | TM01 | TM02 | Kết quả |
|---|---|---|---|
| Reference | IC-08 | IC-08 | Khớp |
| Trading partner | TM02 | TM01 | Đối ứng |
| Item | HH-IC | HH-IC | Khớp |
| Quantity | 10 chiếc xuất | 10 chiếc đang đi đường/nhận | Khớp |
| Value | 2.000.000 | 2.000.000 | Khớp |
| Currency | VND | VND | Khớp |
| Handover date | 30/06 | 30/06 | Khớp |
| Closing status | AR posted | GIT/AP adjusted | Đối soát được |
| Variance | | | 0 |

### 10.2. Đối soát cấp tổng

Tổng AR nội bộ của TM01 cho IC-08 phải khớp tổng AP nội bộ của TM02 theo cùng currency và phạm vi. Nếu có nhiều giao dịch, tổng hợp theo trading partner, kỳ, currency và loại giao dịch; vẫn phải drill-down về từng reference.

Không dùng tổng toàn tập đoàn để bù trừ một giao dịch thiếu ở pháp nhân này với một giao dịch thừa ở pháp nhân khác.

### 10.3. Loại trừ khi hợp nhất

Giao dịch nội bộ có thể cần được loại trừ khi lập báo cáo hợp nhất theo chính sách và thiết kế tập đoàn. Kiểm thử cần xác minh:
- Trading partner được gán đúng ở cả hai phía.
- AR/AP nội bộ được nhận diện.
- Doanh thu/chi phí nội bộ và lãi chưa thực hiện được xử lý theo policy nếu có.
- Hàng đang đi đường và tồn kho được phân loại đúng.
- Bút toán loại trừ tham chiếu đúng kỳ và đúng cặp pháp nhân.
- Báo cáo pháp nhân riêng không bị xóa ảnh hưởng bởi bút toán hợp nhất.

Dữ kiện IC-08 chỉ yêu cầu đối soát số dư và hàng đang đi đường; không cung cấp chính sách hoặc số liệu về lãi nội bộ chưa thực hiện. Không tự tạo thêm số để kiểm tra phần đó.

## 11. Nếu có đa tiền tệ: ma trận kiểm thử bổ sung

Khi dự án có giao dịch bằng ngoại tệ, thêm các trường vào test data và expected result:

| Thuộc tính | Kiểm tra |
|---|---|
| Transaction currency | Đồng tiền trên hợp đồng/hóa đơn |
| Local/functional currency | Đồng tiền sổ pháp nhân |
| Group currency | Đồng tiền báo cáo tập đoàn nếu áp dụng |
| Exchange rate type | Loại tỷ giá được phê duyệt |
| Rate date | Ngày tỷ giá đúng policy |
| Rate source/version | Nguồn và phiên bản tỷ giá |
| Rounding | Quy tắc làm tròn dòng và tổng |
| Settlement rate | Tỷ giá tại ngày thanh toán |
| Realized FX | Chênh lệch tỷ giá đã thực hiện |
| Unrealized FX | Đánh giá lại số dư cuối kỳ |
| FX account | Tài khoản lãi/lỗ tỷ giá |
| Intercompany matching | So sánh theo currency gốc và currency quy đổi |

Bộ kiểm thử phải có ít nhất các tình huống tỷ giá hợp lệ, tỷ giá thiếu, tỷ giá hết hiệu lực, khác ngày tỷ giá, rounding và thanh toán ở tỷ giá khác ngày ghi nhận. Dùng số liệu test riêng đã được chủ tài chính phê duyệt; không gán tỷ giá giả vào IC-08 vì ca được giao chỉ có VND.

## 12. Chiến lược kiểm thử và môi trường

### 12.1. Chuẩn bị môi trường

- Dùng môi trường SIT/UAT được phê duyệt.
- Đồng bộ cấu hình pháp nhân, trading partner và tài khoản.
- Xác nhận lịch và timezone.
- Đảm bảo integration/interface có thể theo dõi.
- Bật log và audit ở mức đủ để truy vết.
- Chuẩn bị dữ liệu sạch và cách reset giữa các lần chạy.
- Cô lập giao dịch test khỏi dữ liệu production.

### 12.2. Test data setup

Mỗi bộ dữ liệu cần:
- Test ID và mục tiêu.
- Pháp nhân, plant, kho và currency.
- Master data đã xác minh.
- Chứng từ đầu vào và trạng thái ban đầu.
- Số lượng, đơn giá, tổng giá trị.
- Ngày sự kiện, posting date và cutoff.
- Người dùng theo vai trò.
- Kết quả kỳ vọng và bằng chứng cần thu.
- Cleanup/reset plan.

### 12.3. Kiểm tra dữ liệu tham chiếu

Trước khi chạy giao dịch, kiểm tra:
- Trading partner TM01 ↔ TM02.
- Mã HH-IC và UoM chiếc.
- Quan hệ giữa pháp nhân, plant và kho.
- Tài khoản AR/AP nội bộ và hàng đang đi đường.
- Quy tắc posting period và cutoff.
- Quyền tạo, duyệt, post và reverse.
- Mapping giữa chứng từ hai phía.

## 13. Bộ test SIT cho IC-08

| Test ID | Nhóm | Kịch bản | Kết quả mong đợi |
|---|---|---|---|
| CFT-IC-01 | Master | TM01/TM02 và trading partner hợp lệ | Hai pháp nhân nhận diện đúng nhau |
| CFT-IC-02 | Master | Thiếu mapping trading partner | Giao dịch bị chặn hoặc vào exception |
| CFT-IC-03 | Sales | Tạo IC-08 với 10 HH-IC × 200.000 | Tổng 2.000.000 VND |
| CFT-IC-04 | Warehouse | Xuất 10 chiếc tại bên bán | Một lần giảm tồn, đúng mã giao dịch |
| CFT-IC-05 | Logistics | Bàn giao nhà vận tải 30/06 | Lưu đúng mốc chuyển giao |
| CFT-IC-06 | Seller finance | Ghi AR nội bộ tại TM01 ngày 30/06 | AR 2.000.000, đúng TM02 và IC-08 |
| CFT-IC-07 | Buyer finance | Chưa có goods receipt vật lý tại cutoff | Nhận diện hàng đang đi đường |
| CFT-IC-08 | Period close | TM02 lập điều chỉnh GIT/AP 2.000.000 | Điều chỉnh được duyệt trong tháng 6 |
| CFT-IC-09 | Reconciliation | Đối chiếu AR/AP hai phía | Variance bằng 0 |
| CFT-IC-10 | Receiving | Nhận 10 chiếc ngày 01/07 | Chuyển GIT sang inventory đúng |
| CFT-IC-11 | AP control | GR tự tạo AP sau điều chỉnh tạm | Hoàn nhập/clear tạm, chỉ còn một AP 2.000.000 |
| CFT-IC-12 | Duplicate | Gửi lại cùng receipt event | Không tạo receipt, inventory hoặc AP lần hai |
| CFT-IC-13 | Cutoff | Ghi nhận bên mua sang tháng 7 nhưng quyền chuyển 30/06 | Phát hiện và xử lý đúng ngoại lệ kỳ |
| CFT-IC-14 | GL | Sai tài khoản GIT hoặc AP | Test fail, có defect và không ký |
| CFT-IC-15 | Security | Người tạo tự phê duyệt điều chỉnh | Bị chặn theo SoD |
| CFT-IC-16 | Consolidation | Trading partner sai một phía | Báo cáo IC mismatch, không loại trừ nhầm |
| CFT-IC-17 | Reversal | Đảo bút toán điều chỉnh | Có reference, không làm mất lịch sử |
| CFT-IC-18 | Currency | Chạy giao dịch cùng VND | Không phát sinh FX ngoài dữ kiện |

## 14. Kiểm thử âm tính và tình huống biên

Một luồng chỉ được nghiệm thu khi các lỗi quan trọng được phát hiện đúng, không chỉ khi happy path chạy thành công.

| Test ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| CFT-NEG-01 | Trading partner của TM02 bị map sang pháp nhân khác | Chặn hoặc phát hiện mismatch |
| CFT-NEG-02 | Số lượng bên bán 10 nhưng bên mua chỉ ghi 9 | Variance 1 chiếc, không sign-off |
| CFT-NEG-03 | Giá trị hai bên khác nhau | Reconciliation fail |
| CFT-NEG-04 | Ngày bàn giao sai sau cutoff | Đưa vào exception, không tự sửa ngày |
| CFT-NEG-05 | Điều chỉnh GIT/AP không có approval | Không cho post hoặc không cho close |
| CFT-NEG-06 | Goods receipt tạo AP trong khi AP tạm chưa clear | Phát hiện nguy cơ double count |
| CFT-NEG-07 | Cùng IC-08 được import hai lần | Chỉ một giao dịch có hiệu lực |
| CFT-NEG-08 | Người dùng không có quyền post | Authorization bị từ chối và audit |
| CFT-NEG-09 | Kỳ tháng 6 đã khóa | Không backdate ngoài workflow mở kỳ |
| CFT-NEG-10 | Hàng nhận sai mã HH-IC | Không tự đóng hàng đang đi đường |
| CFT-NEG-11 | Bút toán đảo không tham chiếu điều chỉnh gốc | Defect/audit exception |
| CFT-NEG-12 | Chỉ một phía được đánh dấu đã đối soát | Trạng thái liên đơn vị vẫn pending |
| CFT-NEG-13 | Cùng giá trị nhưng khác transaction reference | Không tự match theo số tiền |
| CFT-NEG-14 | Đổi currency một phía không có rate | Reject/exception, không tự dùng tỷ giá mặc định |

## 15. Kiểm thử UAT theo vai trò nghiệp vụ

SIT xác nhận kỹ thuật và cấu hình; UAT cần chứng minh người dùng có thể thực hiện, kiểm tra và ký quy trình.

### 15.1. Kế toán pháp nhân bán TM01

Người dùng xác nhận:
- IC-08 thuộc giao dịch bán cho TM02.
- Ngày chuyển quyền kiểm soát là 30/06.
- Phải thu nội bộ 2.000.000 được ghi đúng kỳ.
- Trading partner và chứng từ nguồn có thể truy vết.
- Số lượng xuất là 10 chiếc HH-IC.

### 15.2. Kho và kế toán pháp nhân mua TM02

Người dùng xác nhận:
- Chưa nhận vật lý tại cutoff nhưng có bằng chứng hàng đang đi đường.
- Điều chỉnh GIT/AP 2.000.000 có đúng thẩm quyền.
- Hàng nhận 01/07 được liên kết với IC-08.
- Không còn AP hoặc tồn kho bị ghi hai lần sau khi nhận.

### 15.3. Controller và kế toán hợp nhất

Người dùng xác nhận:
- AR TM01 khớp AP TM02 theo IC-08.
- Variance sau điều chỉnh bằng 0.
- Posting period và cutoff đúng.
- Bút toán tạm và reversal/clear có audit trail.
- Giao dịch nội bộ được nhận diện đúng khi lập báo cáo hợp nhất.

### 15.4. Điều kiện UAT pass

- Tất cả test critical pass.
- Không còn defect severity critical/high chưa có quyết định xử lý.
- Hai pháp nhân ký đối soát.
- Controller chấp nhận bút toán và cutoff.
- Kho xác nhận quantity và receipt.
- Không có duplicate AP/inventory.
- Bằng chứng được lưu và có người review độc lập.

## 16. Quản lý defect và chênh lệch kiểm thử

Mỗi defect cần gắn với test case, transaction reference và bằng chứng.

| Trường | Nội dung |
|---|---|
| Defect ID | Mã lỗi |
| Test ID | Kịch bản phát hiện |
| Transaction ID | IC-08 hoặc khóa liên quan |
| Entity/system | Pháp nhân và hệ thống bị ảnh hưởng |
| Expected result | Kết quả mong đợi |
| Actual result | Kết quả thực tế |
| Variance | Chênh số lượng, tiền, trạng thái hoặc ngày |
| Severity | Critical/High/Medium/Low |
| Root cause | Mapping, config, data, process, integration, authorization |
| Owner | Nhóm chịu trách nhiệm |
| Fix/version | Bản sửa hoặc thay đổi cấu hình |
| Retest evidence | Kết quả chạy lại |
| Closure approval | Người xác nhận đóng |

Không đóng defect chỉ vì tổng hai pháp nhân bằng nhau. Phải xác minh khóa IC-08, trading partner, số lượng, giá trị và bút toán cụ thể.

## 17. Bằng chứng và audit trail

Bộ bằng chứng tối thiểu cho IC-08:
- Master data và trading partner hai pháp nhân.
- Order hoặc chứng từ bán nội bộ.
- Phiếu xuất kho 10 chiếc.
- Bằng chứng bàn giao cho nhà vận tải ngày 30/06.
- Chứng từ AR nội bộ của TM01.
- Báo cáo hàng đang đi đường và bút toán GIT/AP của TM02.
- Phê duyệt điều chỉnh cuối kỳ.
- Báo cáo đối soát chi tiết và tổng hợp với variance 0.
- Goods receipt ngày 01/07.
- Chứng từ chuyển GIT sang inventory.
- Reversal/clear của bút toán tạm nếu quy trình nhận tự tạo AP.
- Báo cáo AP cuối cùng chỉ có một khoản 2.000.000.
- Log tích hợp, batch ID, user ID, timestamp và test run ID.
- UAT sign-off của hai pháp nhân và controller.

Không dùng ảnh chụp màn hình đơn lẻ làm bằng chứng duy nhất nếu có thể lưu báo cáo hoặc chứng từ có ID. Bằng chứng phải thể hiện môi trường, thời điểm, dữ liệu đầu vào, kết quả và người thực hiện.

## 18. Quản lý test cycle và reset dữ liệu

Mỗi lần chạy test cần có run ID riêng. Trước khi chạy lại:
1. Xác định chứng từ đã tạo và bút toán đã post.
2. Kiểm tra có thể reset dữ liệu trong môi trường test hay phải reverse.
3. Lưu kết quả và defect của lần chạy trước.
4. Thực hiện cleanup/reset theo quyền được phê duyệt.
5. Xác nhận số dư và tồn đầu vào trở về trạng thái test đã định.
6. Chạy lại cùng dữ kiện và giữ liên kết run cũ/run mới.

Không xóa lịch sử chứng từ để làm cho test case pass. Reversal phải có tham chiếu, lý do và audit.

## 19. Báo cáo kết quả kiểm thử liên phòng ban

Báo cáo test cycle nên tách:
- Test cases planned, executed, passed, failed, blocked.
- Pass rate theo quy trình và theo pháp nhân.
- Defect theo severity, owner và aging.
- Reconciliation variance theo transaction reference.
- Các bút toán tạm, reversal và số dư còn treo.
- Test evidence còn thiếu.
- Rủi ro cutoff, quyền truy cập và dependency.
- Quyết định go/no-go và người phê duyệt.

Không chỉ báo cáo tỷ lệ pass tổng. Một test critical về double-count AP bị fail không thể được bù bởi nhiều test giao diện đơn giản đã pass.

## 20. Tiêu chí nghiệm thu và go/no-go

### Go

Chỉ đề xuất Go khi:
- Quy trình liên đơn vị chạy đầu-cuối.
- Master data, trading partner và mapping đúng.
- Số lượng, giá trị và currency khớp.
- Cutoff và posting period được xử lý đúng.
- AR/AP hai bên đối soát.
- Hàng đang đi đường được xử lý và chuyển tồn đúng.
- Không còn duplicate AP hoặc inventory.
- Phân quyền và SoD đạt.
- Critical/high defect đã đóng hoặc có quyết định ngoại lệ đúng thẩm quyền.
- Hai pháp nhân và controller ký UAT.
- Runbook, support owner và monitoring sẵn sàng.

### No-go hoặc defer

Hoãn nếu:
- Không xác minh được thời điểm chuyển quyền kiểm soát.
- Trading partner hoặc mã giao dịch sai.
- Số lượng/giá trị hai bên còn lệch.
- Điều chỉnh cuối kỳ chưa được phê duyệt.
- Có nguy cơ ghi nhận AP hoặc tồn kho hai lần.
- Kỳ đã khóa nhưng chưa có phê duyệt điều chỉnh.
- Thiếu bằng chứng bàn giao hoặc sign-off của một pháp nhân.
- Có defect critical/high chưa có phương án kiểm soát được duyệt.

## 21. Tình huống thực hành IC-08: câu hỏi và tự đối chiếu

### Đề bài

Dùng đúng dữ kiện IC-08 ở mục 5. TM01 bán 10 chiếc HH-IC cho TM02, đơn giá 200.000 VND/chiếc, tổng 2.000.000 VND. Quyền kiểm soát chuyển khi bàn giao cho nhà vận tải ngày 30/06/2026. TM01 ghi nhận phải thu nội bộ ngày 30/06; lịch nguồn TM02 chỉ ghi nhận hàng và phải trả ngày 01/07. Trước khi khóa kỳ tháng 6, kế toán TM02 phê duyệt điều chỉnh hàng đang đi đường và phải trả nội bộ 2.000.000. Hai bên đối soát variance 0. Ngày 01/07, hàng đang đi đường được chuyển sang tồn kho; nếu quy trình nhận tự tạo AP, bút toán tạm phải được hoàn nhập/clear trước khi ghi nhận chính thức.

**Câu hỏi:**

1. Vì sao phải kiểm thử cả TM01 và TM02 thay vì chỉ kiểm thử giao dịch bán của TM01?
2. Tại sao ngày bàn giao 30/06 có ý nghĩa với cutoff dù hàng đến kho sau đó?
3. Tại sao TM02 cần ghi nhận hàng đang đi đường tại cuối tháng 6?
4. Những trường dữ liệu nào phải khớp trước khi đối soát AR/AP?
5. Bằng chứng nào đủ để phê duyệt điều chỉnh GIT/AP?
6. Làm sao kiểm tra bút toán nhận hàng ngày 01/07 không tạo AP hai lần?
7. Nếu một bên dùng sai trading partner nhưng tổng giá trị vẫn là 2.000.000, test nào phát hiện?
8. Những vai trò nào cần ký nghiệm thu?

<details>
<summary>Gợi ý đáp án tự đối chiếu</summary>

1. Vì giao dịch tạo tác động ở cả pháp nhân bán và pháp nhân mua. Chỉ kiểm thử TM01 không chứng minh TM02 đã ghi nhận hàng đang đi đường, AP và cutoff đúng.
2. Dữ kiện quy định quyền kiểm soát chuyển khi bàn giao cho nhà vận tải ngày 30/06. Vì vậy, ngày sự kiện này quyết định kỳ ghi nhận theo policy, dù hàng vật lý đến sau.
3. Tại cutoff, hàng chưa vào kho nhưng đã chuyển quyền kiểm soát. Ghi nhận hàng đang đi đường giúp phản ánh đúng tài sản và khoản phải trả của TM02 tại cuối tháng.
4. IC-08, TM01/TM02, trading partner, HH-IC, 10 chiếc, đơn giá 200.000, tổng 2.000.000 VND, ngày bàn giao 30/06 và posting period.
5. Chứng từ bán/giao hàng, bằng chứng bàn giao nhà vận tải, reference IC-08, xác nhận số lượng/giá trị, báo cáo chưa nhận vật lý và phê duyệt của kế toán có thẩm quyền tại TM02.
6. Kiểm tra AP open item, GIT balance, GR/IR hoặc tài khoản clearing và chứng từ goods receipt. Nếu GR tự tạo AP, phải thấy reversal/clear bút toán tạm và chỉ còn một AP 2.000.000.
7. Reconciliation theo transaction reference và trading partner; không chỉ so tổng toàn cục. Test CFT-IC-16 và CFT-NEG-01 phải phát hiện.
8. Kế toán hai pháp nhân, kho/owner nhận hàng, controller và người chịu trách nhiệm kiểm thử/kiểm soát theo RACI dự án.

</details>

## 22. Checklist nghiệm thu kiểm thử liên phòng ban

1. **Phạm vi rõ:** transaction, pháp nhân, tổ chức, kỳ và hệ thống tham gia.
2. **Master data đạt:** trading partner, mã hàng, UoM và tài khoản đúng.
3. **Khóa giao dịch thống nhất:** cùng reference xuyên suốt hai pháp nhân.
4. **Luồng nghiệp vụ hoàn chỉnh:** bán, xuất, bàn giao, ghi nhận, nhận và đối soát.
5. **Số lượng khớp:** 10 chiếc HH-IC theo dữ kiện IC-08.
6. **Giá trị khớp:** 2.000.000 VND, không có FX giả định.
7. **Cutoff đúng:** ngày chuyển quyền kiểm soát 30/06 được phản ánh theo policy.
8. **Hàng đang đi đường:** có bằng chứng và bút toán được duyệt.
9. **AR/AP khớp:** hai phía cùng reference, trading partner, currency và value.
10. **Nhận hàng đúng:** 01/07 chuyển GIT sang inventory.
11. **Không double count:** chỉ một khoản AP và một lần ghi nhận giá trị hàng.
12. **Quyền và SoD đạt:** người tạo, người duyệt và người post được phân tách.
13. **Negative tests đạt:** sai partner, sai quantity, duplicate và kỳ khóa được phát hiện.
14. **Reconciliation có bằng chứng:** chi tiết và tổng hợp, variance bằng 0.
15. **Defect được xử lý:** critical/high đóng hoặc có ngoại lệ được phê duyệt.
16. **Audit trail đầy đủ:** chứng từ, log, timestamp, test run và người thực hiện.
17. **UAT sign-off:** hai pháp nhân, kho, controller và owner liên quan ký xác nhận.
18. **Sẵn sàng vận hành:** runbook, monitoring, support owner và escalation.

Kiểm thử liên phòng ban thành công khi cùng một giao dịch được các đơn vị nhìn nhận nhất quán về định danh, đối tượng, số lượng, giá trị, thời điểm và trạng thái. Với IC-08, điểm quyết định là bàn giao ngày 30/06, ghi nhận hàng đang đi đường và AP tại TM02, đối soát với AR TM01, rồi chuyển sang tồn kho ngày 01/07 mà không tạo công nợ hoặc giá trị hàng hai lần. Khi các kiểm soát này có bằng chứng và được các owner ký xác nhận, đội dự án mới có cơ sở nghiệm thu luồng liên đơn vị.
