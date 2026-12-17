# Điều kiện giá, chiết khấu, thanh toán và giới hạn giao dịch

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Thiết kế điều kiện xác định giá bán theo pháp nhân, khách hàng, mặt hàng, đơn vị tính, tiền tệ, kênh bán và thời hạn hiệu lực.
2. Xác định thứ tự áp dụng giá hợp đồng, bảng giá, chiết khấu số lượng, khuyến mại và các khoản phụ thu; tránh cộng dồn hoặc áp dụng sai đối tượng.
3. Cấu hình điều khoản thanh toán, ngày đến hạn, đặt cọc, trả góp, chiết khấu thanh toán sớm và điều kiện giải phóng đơn hàng.
4. Phân biệt giới hạn giá trị một giao dịch, hạn mức tín dụng khách hàng, giới hạn chiết khấu và giới hạn số lượng/tồn kho.
5. Thiết lập quy trình phê duyệt, giữ đơn, cảnh báo, ngoại lệ và nhật ký thay đổi có thể kiểm toán.
6. Xây dựng bộ kiểm thử ở các ngưỡng biên để chứng minh quy tắc hoạt động đúng trên đơn hàng, hóa đơn, công nợ và thanh toán.

Bài thuộc chương **Cấu hình nghiệp vụ** của module **ERP_IMPLEMENTATION**. Khi triển khai ERP, cấu hình nghiệp vụ chuyển quy trình đã được phê duyệt thành quy tắc vận hành có thể thực thi trong hệ thống. Điều kiện giá, chiết khấu, thanh toán và giới hạn giao dịch tác động trực tiếp đến doanh thu, biên lợi nhuận, công nợ, dòng tiền, quyền phê duyệt và khả năng kiểm soát rủi ro. Một quy tắc đặt sai phạm vi hoặc sai thứ tự có thể khiến nhiều đơn hàng tính sai giá, vượt hạn mức hoặc tự động phát hành chứng từ ngoài ý muốn.

## 1. Bốn nhóm điều kiện cần cấu hình

| Nhóm | Câu hỏi nghiệp vụ cần trả lời | Đầu ra cấu hình |
|---|---|---|
| **Điều kiện giá** | Khách hàng nào mua mặt hàng nào, ở pháp nhân/kênh nào, bằng đơn vị và tiền tệ nào, trong thời gian nào, với mức giá nào? | Bảng giá, giá hợp đồng, ngày hiệu lực, đơn vị tính, tiền tệ, thứ tự ưu tiên |
| **Chiết khấu** | Ai đủ điều kiện, mức giảm tính trên cơ sở nào, có cộng dồn không và ai được duyệt? | Chiết khấu theo số lượng/khách hàng/chương trình, giới hạn tổng, thẩm quyền |
| **Thanh toán** | Khách phải trả trước hay sau, theo mốc nào, được hưởng ưu đãi thanh toán sớm không? | Điều khoản thanh toán, lịch đến hạn, đặt cọc, phương thức và điều kiện giải phóng |
| **Giới hạn giao dịch** | Giao dịch nào cần cảnh báo, giữ lại hoặc phê duyệt thêm? | Ngưỡng giá trị, hạn mức tín dụng, giới hạn chiết khấu/số lượng và quy tắc hold |

Các nhóm này có liên quan nhưng không thay thế nhau. Một đơn hàng có thể có **giá đúng**, **chiết khấu hợp lệ**, nhưng vẫn bị **giữ** vì khách hàng vượt hạn mức tín dụng. Ngược lại, khách còn hạn mức nhưng nhân viên giảm giá vượt quyền thì đơn vẫn cần phê duyệt.

### 1.1. Phân biệt quy tắc và dữ liệu

- **Quy tắc** mô tả điều kiện: ví dụ “khách nhóm đại lý được hưởng giá hợp đồng từ ngày 01 đến 30/06”.
- **Dữ liệu** cung cấp giá trị để áp dụng: mã khách, nhóm khách, SKU, đơn vị tính, ngày giao dịch, tiền tệ, giá hợp đồng và hạn mức.
- **Quyền** quyết định ai được tạo, thay đổi, phê duyệt hoặc bỏ qua một điều kiện.
- **Bằng chứng** cho biết hệ thống đã tính và xử lý ra sao: phiên bản bảng giá, dòng đơn hàng, lý do giữ, người duyệt, thời điểm và log.

Nếu kết quả sai, phải kiểm tra cả bốn lớp. Không vội sửa công thức khi nguyên nhân là khách hàng bị gán nhầm nhóm hoặc đơn hàng thuộc sai pháp nhân.

## 2. Thiết kế điều kiện giá

### 2.1. Xác định phạm vi của một dòng giá

Một dòng giá không nên chỉ có mã hàng và đơn giá. Tối thiểu cần xem xét:

| Thuộc tính | Ví dụ | Câu hỏi kiểm soát |
|---|---|---|
| Pháp nhân bán | TM01 | Giá này có được dùng bởi công ty con khác không? |
| Kênh bán | Đại lý, bán trực tiếp, thương mại điện tử | Kênh nào được áp dụng? |
| Khách hàng/nhóm khách | KH-DAILY-01 | Giá riêng có ưu tiên hơn giá nhóm không? |
| Mặt hàng/nhóm hàng | HH-08 | Giá áp dụng cho SKU nào, biến thể nào? |
| Đơn vị tính | Chiếc, hộp, thùng | Có hệ số quy đổi và quy tắc làm tròn không? |
| Số lượng tối thiểu | Từ 10 chiếc | Tính theo dòng hàng, đơn hàng hay tổng nhiều dòng? |
| Tiền tệ | VND, USD | Tỷ giá lấy từ đâu và tại thời điểm nào? |
| Ngày hiệu lực | 01–30/06/2026 | Tính theo ngày đặt, ngày giao hay ngày hóa đơn? |
| Điều kiện giao hàng | Kho K01, khu vực miền Nam | Phí vận chuyển có nằm trong giá không? |
| Trạng thái | Nháp, đã duyệt, hiệu lực, hết hạn | Ai được kích hoạt và sửa? |

**Phải định nghĩa ngày dùng để xác định giá.** Ví dụ, giá được chốt theo ngày xác nhận đơn hàng thì việc giao hàng vào tháng sau không tự làm thay đổi giá. Nếu hợp đồng quy định giá theo ngày giao hoặc ngày lập hóa đơn, phải cấu hình đúng sự kiện đó và kiểm thử đơn hàng đi qua ranh giới kỳ.

### 2.2. Thứ tự chọn giá

ERP có thể có nhiều nguồn giá cùng phù hợp: giá hợp đồng, giá riêng khách hàng, bảng giá nhóm, bảng giá chuẩn hoặc giá mặc định. Cần định nghĩa một thứ tự xác định, không để kết quả phụ thuộc vào thứ tự dòng dữ liệu được nạp.

Ví dụ thứ tự ưu tiên:

1. Kiểm tra pháp nhân, kênh, tiền tệ, đơn vị tính và thời hạn của giao dịch.
2. Nếu có **giá hợp đồng riêng còn hiệu lực**, dùng giá hợp đồng đã duyệt.
3. Nếu không có, dùng **giá riêng khách hàng**.
4. Nếu không có, dùng **bảng giá nhóm khách hàng/kênh bán**.
5. Nếu không có, dùng **bảng giá chuẩn của pháp nhân**.
6. Nếu không có giá hợp lệ, chặn xác nhận đơn hoặc chuyển yêu cầu báo giá; không tự lấy giá từ pháp nhân khác.

Đây là một chính sách minh họa. Doanh nghiệp phải chọn và ghi rõ thứ tự thực tế, đặc biệt khi có hợp đồng khung, giá dự án, giá xuất khẩu hoặc giá theo khu vực. Nếu hai dòng cùng độ ưu tiên và cùng hiệu lực, hệ thống phải phát hiện xung đột hoặc áp dụng quy tắc tie-break đã được duyệt.

### 2.3. Giá theo đơn vị tính và quy đổi

Giả sử giá chuẩn là **120.000 đồng/chiếc**, quy đổi **1 hộp = 6 chiếc**. Giá theo hộp có thể là:

120.000 × 6 = **720.000 đồng/hộp**.

Nếu bảng giá hộp được khai báo riêng ở mức 700.000 đồng/hộp, ERP phải biết đó là giá thương mại độc lập hay giá quy đổi từ giá chiếc. Không tự động vừa áp giá hộp riêng vừa nhân thêm hệ số 6. Cần kiểm tra:

- Đơn vị cơ sở và đơn vị bán.
- Hệ số quy đổi có hiệu lực từ ngày nào.
- Giá đã bao gồm hay chưa bao gồm thuế/phụ phí.
- Làm tròn theo dòng, theo đơn vị hay theo tổng đơn.
- Hàng trả lại và hóa đơn điều chỉnh dùng cùng cơ sở quy đổi.

### 2.4. Tiền tệ và tỷ giá

Với đơn hàng ngoại tệ, phải xác định:

- Bảng giá được lưu theo tiền tệ nào.
- Tiền tệ của hợp đồng, đơn hàng, hóa đơn và khoản thanh toán.
- Nguồn tỷ giá, loại tỷ giá và thời điểm khóa tỷ giá.
- Quy tắc làm tròn và xử lý chênh lệch tỷ giá.
- Pháp nhân nào được phép giao dịch ngoại tệ theo chính sách đã duyệt.

Không dùng tỷ giá hiện tại để tính lại một đơn đã xác nhận nếu hợp đồng đã khóa tỷ giá tại ngày chốt. Khi cần thay đổi, phải tạo sự kiện/phiên bản mới có lý do và thẩm quyền.

### 2.5. Ngày hiệu lực, chồng lấn và khóa giá

Một bảng giá cần có ngày bắt đầu, ngày kết thúc, trạng thái phê duyệt và người sở hữu. Kiểm tra các tình huống:

- Giá mới bắt đầu đúng ngày giá cũ kết thúc.
- Hai giá cùng ưu tiên bị chồng lấn.
- Đơn nháp được tạo trước ngày hiệu lực nhưng xác nhận sau ngày đó.
- Đơn đã xác nhận nhưng giao hàng hoặc lập hóa đơn ở kỳ tiếp theo.
- Giá bị thu hồi sau khi đã có đơn xác nhận.

Nên phân biệt **giá dự kiến trên báo giá**, **giá tại thời điểm xác nhận đơn** và **giá được khóa trên chứng từ**. Khi đơn đã xác nhận, hệ thống lưu nguồn giá, phiên bản điều kiện, ngày áp dụng và người/tiến trình tính giá. Không âm thầm tính lại đơn cũ khi bảng giá thay đổi.

## 3. Cấu hình chiết khấu có kiểm soát

### 3.1. Các kiểu chiết khấu

| Kiểu | Cơ sở tính | Ví dụ |
|---|---|---|
| Theo dòng hàng | Giá trị của một dòng | Giảm 3% cho SKU HH-08 |
| Theo số lượng | Bậc số lượng của một SKU/nhóm | Mua từ 10 chiếc giảm 5% |
| Theo khách hàng | Hạng/nhóm hoặc thỏa thuận riêng | Đại lý cấp A được giảm theo hợp đồng |
| Theo chương trình | Điều kiện chiến dịch, thời gian, kênh | Mã khuyến mại hợp lệ trong tháng |
| Theo tổng đơn | Tổng giá trị hoặc tổng số lượng đơn | Đơn từ 20 triệu được giảm một mức |
| Chiết khấu thanh toán | Thanh toán trong thời hạn quy định | Giảm thanh toán nếu trả trong 10 ngày |

Chiết khấu thương mại làm giảm giá bán theo chính sách bán hàng. Chiết khấu thanh toán gắn với thời điểm và điều kiện thanh toán. Hai loại này cần được phân biệt trong cấu hình, hạch toán, chứng từ và báo cáo.

### 3.2. Thứ tự áp dụng và khả năng cộng dồn

Ví dụ doanh nghiệp quy định:

1. Lấy giá hợp đồng hoặc giá bảng giá đã chọn.
2. Áp dụng chiết khấu số lượng.
3. Chỉ áp dụng khuyến mại nếu chương trình cho phép cộng dồn với giá hợp đồng và chiết khấu số lượng.
4. Kiểm tra trần chiết khấu tổng.
5. Tính thuế theo phân loại và quy định áp dụng tại thời điểm giao dịch.

Nếu khuyến mại không được cộng dồn, hệ thống phải bỏ qua hoặc báo xung đột theo đúng chính sách; không tự cộng cả hai chỉ vì hai điều kiện cùng đúng.

**Không cộng phần trăm một cách máy móc.** Giả sử giá hợp đồng là 480.000 đồng/chiếc, chiết khấu số lượng 5% áp dụng trên giá hợp đồng:

480.000 × (1 − 5%) = **456.000 đồng/chiếc**.

Giảm 5% trên giá hợp đồng cho ra 456.000 đồng. Nếu một chương trình giảm thêm 2% được phép cộng dồn tuần tự, giá sau chương trình là:

456.000 × (1 − 2%) = **446.880 đồng/chiếc**.

Mức giảm gộp so với giá hợp đồng là **6,9%**, không phải 7%, vì hai mức được áp dụng nối tiếp. Nếu chính sách quy định cả hai phần trăm cùng tính trên giá gốc, phép tính sẽ khác; phải mô tả rõ cơ sở.

### 3.3. Ví dụ tính giá cho đơn hàng

Giả định:

- Giá bảng chuẩn: **500.000 đồng/chiếc**.
- Giá hợp đồng đã duyệt cho KH-08: **480.000 đồng/chiếc**.
- Đơn đặt **10 chiếc**, được giảm số lượng **5%** trên giá hợp đồng.
- Khuyến mại **2%** không được cộng dồn với giá hợp đồng trong giai đoạn này.
- Thuế suất **10% chỉ là giả định số học của bài tập**, không phải hướng dẫn áp thuế cho một mặt hàng cụ thể.

Tính:

| Bước | Phép tính | Kết quả |
|---|---|---:|
| Giá trước chiết khấu | 10 × 480.000 | **4.800.000 đồng** |
| Chiết khấu số lượng | 4.800.000 × 5% | **240.000 đồng** |
| Tiền hàng sau chiết khấu | 4.800.000 − 240.000 | **4.560.000 đồng** |
| Khuyến mại 2% | Không cộng dồn theo chính sách | **0 đồng** |
| VAT giả định 10% | 4.560.000 × 10% | **456.000 đồng** |
| Tổng thanh toán giả định | 4.560.000 + 456.000 | **5.016.000 đồng** |

Nếu hệ thống tự áp thêm khuyến mại 2%, giá trị trước thuế sẽ giảm sai **91.200 đồng** so với chính sách (4.560.000 × 2%). Đây là ca kiểm thử xung đột điều kiện.

### 3.4. Trần chiết khấu và thẩm quyền

Một ví dụ về ma trận phê duyệt (do doanh nghiệp tự phê duyệt, không phải ngưỡng pháp luật):

| Tổng mức giảm so với giá chuẩn | Thẩm quyền |
|---|---|
| Đến **3%** | Trưởng nhóm bán hàng |
| Trên **3% đến 6%** | Trưởng phòng kinh doanh |
| Trên **6% đến 10%** | Giám đốc kinh doanh |
| Trên **10% đến 12%** | Giám đốc tài chính hoặc người được ủy quyền |
| Trên **12%** | Mặc định chặn; chỉ xử lý theo ngoại lệ được cấp có thẩm quyền phê duyệt |

Hệ thống cần tính mức giảm tổng hợp theo **cơ sở đã thống nhất**, không chỉ kiểm tra từng mã chiết khấu riêng lẻ. Nếu hai chương trình mỗi chương trình giảm 5% nhưng cộng dồn thành mức vượt quyền, đơn phải chuyển duyệt hoặc bị chặn. Người tạo đơn không được tự phê duyệt phần vượt giới hạn.

### 3.5. Các điều kiện phải khóa chặt

- Thời gian hiệu lực của chương trình.
- Nhóm khách hàng, mặt hàng, kênh và pháp nhân đủ điều kiện.
- Số lượng/tổng tiền tối thiểu và tối đa.
- Có được dùng cùng giá hợp đồng, voucher, điểm thưởng hoặc chiết khấu khác không.
- Trần tổng chiết khấu và cách tính.
- Có áp dụng cho hàng trả lại, hàng khuyến mại hoặc hóa đơn điều chỉnh không.
- Ai được tạo, duyệt, sửa và hủy chương trình.
- Lý do và bằng chứng bắt buộc khi cấp ngoại lệ.

## 4. Điều khoản thanh toán

### 4.1. Phân biệt phương thức, điều khoản và trạng thái

- **Phương thức thanh toán:** tiền mặt, chuyển khoản, thẻ, cổng thanh toán hoặc bù trừ.
- **Điều khoản thanh toán:** trả trước, trả ngay, net 15/net 30, đặt cọc và các mốc trả góp.
- **Trạng thái thanh toán:** chưa đến hạn, đến hạn, quá hạn, đã thanh toán một phần, đã thanh toán đủ hoặc đang tranh chấp.
- **Điều kiện giải phóng:** quy tắc cho phép giao hàng, phát hành chứng từ hoặc tiếp tục xử lý đơn.

Không coi việc chọn “chuyển khoản” là đã xác định thời hạn thanh toán. Điều khoản phải quy định rõ mốc bắt đầu tính ngày: ngày hóa đơn, ngày giao hàng, ngày nghiệm thu hay ngày nhận đủ hồ sơ.

### 4.2. Một số điều khoản mẫu

| Điều khoản | Mô tả | Điểm cần cấu hình |
|---|---|---|
| **PREPAID** | Thanh toán 100% trước giao | Xác nhận tiền đã vào tài khoản/được đối soát, không chỉ có ảnh ủy nhiệm chi |
| **COD** | Thu tiền khi giao | Ai thu, cách đối soát tiền và xử lý giao thất bại |
| **NET15** | Thanh toán trong 15 ngày từ mốc được quy định | Mốc bắt đầu, ngày lịch hay ngày làm việc, ngày nghỉ |
| **NET30** | Thanh toán trong 30 ngày từ mốc được quy định | Ngày đến hạn và cách tính theo hợp đồng |
| **30/70** | Đặt cọc 30%, 70% còn lại tại mốc giao/nghiệm thu | Điều kiện xác nhận từng đợt và phân bổ khoản thu |
| **2/10, NET30** | Có thể được hưởng chiết khấu thanh toán 2% nếu trả trong 10 ngày; phần còn lại đến hạn 30 ngày | Cơ sở tính, điều kiện hưởng, hạch toán và xử lý thuế theo chính sách được duyệt |

Đây là các điều khoản minh họa. Hợp đồng và quy định kế toán/thuế của doanh nghiệp quyết định nội dung cuối cùng.

### 4.3. Tính ngày đến hạn

Giả sử hóa đơn được lập ngày **05/06/2026**, điều khoản NET30 tính từ ngày hóa đơn:

- Ngày bắt đầu tính: 05/06/2026 theo quy tắc đã cấu hình.
- Ngày đến hạn mục tiêu: **05/07/2026**.
- Nếu hợp đồng quy định ngày làm việc, cần áp dụng lịch ngày nghỉ đã được duyệt; không tự cộng 30 ngày làm việc thay cho 30 ngày lịch.

Với điều khoản 2/10, NET30, mốc hưởng ưu đãi và ngày đến hạn cần được lưu riêng. Việc khách trả trước ngày thứ 10 không tự động có nghĩa được giảm nếu hóa đơn đang tranh chấp, thanh toán thiếu hoặc hợp đồng có điều kiện khác. Cơ sở tính và xử lý thuế/kế toán phải được finance duyệt trước khi đưa vào tự động hóa.

### 4.4. Đặt cọc và trả góp

Ví dụ đơn hàng **100.000.000 đồng** theo điều khoản 30/40/30:

| Mốc | Tỷ lệ | Số tiền | Điều kiện |
|---|---:|---:|---|
| Xác nhận đơn | 30% | **30.000.000 đồng** | Đã nhận và đối soát tiền đặt cọc |
| Giao hàng/biên bản giao nhận | 40% | **40.000.000 đồng** | Chứng từ giao hàng được xác nhận |
| Nghiệm thu | 30% | **30.000.000 đồng** | Có biên bản nghiệm thu hợp lệ |

Tổng tỷ lệ phải bằng **100%**; tổng giá trị các đợt phải bằng giá trị cơ sở của hợp đồng theo cách tính đã duyệt. Nếu giá trị hợp đồng thay đổi, hệ thống phải tính lại các đợt theo phiên bản mới và lưu lịch sử; không sửa ngầm khoản đã thu hoặc đã phân bổ.

### 4.5. Phân bổ khoản thu và đối soát

Khi một khoản thu thanh toán nhiều hóa đơn hoặc một hóa đơn được thanh toán nhiều lần, cần xác định:

- Tham chiếu hóa đơn/công nợ nào.
- Số tiền được phân bổ, phần chưa phân bổ và tiền thừa.
- Thứ tự ưu tiên phân bổ (theo hóa đơn được chỉ định, theo ngày đến hạn hoặc theo quy tắc đã duyệt).
- Xử lý phí ngân hàng, chênh lệch tỷ giá, hoàn tiền và giao dịch bị trả lại.
- Quy tắc chống ghi nhận trùng khi ngân hàng hoặc cổng thanh toán gửi lại thông báo.

Không coi thông báo “đã gửi tiền” là bằng chứng đã thu. Trạng thái nhận tiền phải dựa trên xác nhận/đối soát từ nguồn có thẩm quyền theo quy trình của doanh nghiệp.

## 5. Giới hạn giao dịch và hạn mức tín dụng

### 5.1. Bốn loại giới hạn không nên gộp làm một

| Loại giới hạn | Ví dụ | Mục tiêu |
|---|---|---|
| **Giới hạn giá trị giao dịch** | Đơn bán trên 20 triệu cần giám đốc duyệt | Kiểm soát thẩm quyền theo giá trị từng giao dịch |
| **Hạn mức tín dụng khách hàng** | Tổng dư nợ và cam kết không vượt 6 triệu | Kiểm soát khả năng thu hồi và rủi ro tín dụng |
| **Giới hạn chiết khấu** | Tổng giảm giá tối đa 12% | Bảo vệ biên lợi nhuận và quyền phê duyệt |
| **Giới hạn số lượng/khả dụng** | Không bán vượt tồn khả dụng hoặc giới hạn theo hợp đồng | Kiểm soát nguồn hàng và cam kết giao |

Một đơn có thể đồng thời vi phạm nhiều giới hạn. Hệ thống nên ghi riêng từng lý do giữ để người xử lý hiểu chính xác điều kiện nào chưa đạt.

### 5.2. Ma trận ngưỡng giá trị giao dịch

Ví dụ chính sách nội bộ cho đơn bán:

| Giá trị đơn trước VAT | Quyền duyệt |
|---|---|
| Đến **5.000.000 đồng** | Trưởng nhóm |
| Trên **5.000.000 đến 20.000.000 đồng** | Trưởng phòng |
| Trên **20.000.000 đến 50.000.000 đồng** | Giám đốc đơn vị |
| Trên **50.000.000 đồng** | Cấp phê duyệt tập đoàn |

Đơn vị phải quyết định giá trị dùng để xét ngưỡng là trước VAT hay sau VAT, có gồm phí vận chuyển hay không, và tính theo từng đơn hay tổng đơn cùng khách trong một khoảng thời gian. Nếu không định nghĩa, người dùng có thể chia một giao dịch thành nhiều đơn để né ngưỡng.

### 5.3. Hạn mức tín dụng khách hàng

Một cách tính minh họa:

**Dư nợ tín dụng = AR chưa thu + giao đã giao chưa lập hóa đơn + đơn đã cam kết chưa giao + khoản khác theo chính sách − tiền nhận đủ điều kiện chưa phân bổ − khoản giảm trừ hợp lệ.**

Phải định nghĩa các nhóm trạng thái để **không tính trùng**: khi đơn chuyển từ “đã xác nhận chưa giao” sang “đã giao chưa lập hóa đơn”, giá trị phải chuyển nhóm, không cộng cả hai.

Ví dụ:

| Thành phần | Số tiền |
|---|---:|
| Hạn mức KH-08 | **6.000.000 đồng** |
| AR chưa thu | **2.000.000 đồng** |
| Đã giao, chưa lập hóa đơn | **800.000 đồng** |
| Đơn đã xác nhận, chưa giao | **1.500.000 đồng** |
| Khoản khác được tính vào exposure | **200.000 đồng** |
| Tiền đã nhận, đủ điều kiện nhưng chưa phân bổ | **500.000 đồng** |
| Dư nợ tín dụng hiện tại | 2.000.000 + 800.000 + 1.500.000 + 200.000 − 500.000 = **4.000.000 đồng** |
| Hạn mức còn khả dụng | 6.000.000 − 4.000.000 = **2.000.000 đồng** |

Nếu đơn mới cần ghi nhận thêm **2.400.000 đồng** vào exposure, tổng sau đơn là **6.400.000 đồng**, vượt hạn mức **400.000 đồng**. Hệ thống phải giữ đơn hoặc yêu cầu phê duyệt ngoại lệ theo chính sách; không tự nâng hạn mức hoặc tự bỏ qua kiểm tra.

### 5.4. Điều kiện giữ và giải phóng đơn

Nên định nghĩa rõ trạng thái:

- **Draft:** có thể sửa; chưa cam kết hàng hoặc tín dụng.
- **Priced:** giá và chiết khấu đã được tính theo phiên bản điều kiện.
- **Credit checked:** đã kiểm tra hạn mức tại thời điểm xác nhận.
- **Pending approval:** chờ người có thẩm quyền xử lý ngưỡng/ngoại lệ.
- **On hold:** bị giữ do quá hạn, vượt hạn mức, giá/chiết khấu hoặc thiếu dữ liệu.
- **Confirmed/released:** được phép tiếp tục theo quy trình.
- **Rejected/cancelled:** bị từ chối hoặc hủy; phải giải phóng giữ chỗ/hạn mức theo quy tắc.

Điều kiện giải phóng có thể yêu cầu thanh toán một phần, phê duyệt hạn mức tạm thời, cập nhật tài liệu tín dụng hoặc sửa đơn. Người phê duyệt phải khác người tạo trong các trường hợp chính sách SoD yêu cầu.

### 5.5. Cảnh báo, giữ đơn và ngoại lệ

| Tình huống | Hành động gợi ý |
|---|---|
| Sắp chạm hạn mức | Cảnh báo trước khi xác nhận |
| Vượt hạn mức nhưng có bảo lãnh/đặt cọc hợp lệ | Giữ đơn, chờ người có thẩm quyền xác minh chứng từ |
| Có hóa đơn quá hạn trên ngưỡng ngày | Hold theo chính sách; hiển thị hóa đơn và số ngày quá hạn |
| Vượt ngưỡng giá trị đơn | Chuyển đúng cấp duyệt |
| Chiết khấu vượt quyền người tạo | Yêu cầu cấp duyệt cao hơn; lưu mức giảm và cơ sở tính |
| Hạn mức tạm thời hết hiệu lực | Tự động quay về hạn mức gốc; không kéo dài âm thầm |
| Người dùng sửa giá sau khi duyệt | Hủy hiệu lực phê duyệt cũ và chạy kiểm tra lại |

Ngoại lệ phải có lý do, người đề nghị, người duyệt, phạm vi, giá trị, thời hạn và bằng chứng. Không tạo một quyền “bỏ qua tất cả” cho quản trị hệ thống.

## 6. Chuyển quy tắc thành cấu hình ERP

### 6.1. Bảng quyết định điều kiện

Trước khi cấu hình, chuyển chính sách thành decision table:

| Điều kiện | Đầu vào | Quy tắc | Đầu ra |
|---|---|---|---|
| Chọn bảng giá | Pháp nhân, kênh, khách, SKU, ngày, tiền tệ | Hợp đồng → giá khách → giá nhóm → giá chuẩn | Giá cơ sở và nguồn giá |
| Chiết khấu số lượng | SKU, số lượng, bậc giá | Đạt ngưỡng mới áp dụng; không cộng chương trình bị loại trừ | Mức giảm và giá sau giảm |
| Trần chiết khấu | Tổng mức giảm so với giá chuẩn | So với quyền người tạo và cấp duyệt | Pass, pending approval hoặc blocked |
| Điều khoản thanh toán | Khách, hợp đồng, mức rủi ro | Chọn điều khoản đã được duyệt | Lịch đến hạn/đặt cọc |
| Hạn mức tín dụng | Exposure, hạn mức, khoản quá hạn | Tính exposure không trùng trạng thái | Release, warning hoặc hold |
| Giới hạn đơn | Tổng giá trị và pháp nhân | Áp ma trận thẩm quyền | Cấp duyệt và trạng thái |

### 6.2. Trình tự xử lý đơn hàng đề xuất

1. Xác định pháp nhân bán, kênh, khách hàng, tiền tệ và ngày áp dụng.
2. Kiểm tra master data, điều khoản hợp đồng và trạng thái khách hàng.
3. Chọn giá cơ sở theo thứ tự ưu tiên.
4. Quy đổi đơn vị tính và xác định số lượng tính giá.
5. Áp dụng chiết khấu theo điều kiện, kiểm tra cộng dồn và trần.
6. Tính phí, thuế và tổng tiền theo cấu hình đã duyệt.
7. Xác định điều khoản thanh toán và lịch đến hạn.
8. Tính exposure/hạn mức tín dụng và giới hạn giao dịch.
9. Xác định cấp duyệt; nếu vượt ngưỡng thì giữ đơn.
10. Khi được duyệt, khóa phiên bản giá/điều kiện và xác nhận đơn.
11. Khi giao, lập hóa đơn và thu tiền, đối chiếu lại điều kiện có liên quan theo quy trình.

### 6.3. Giả mã kiểm tra trước khi xác nhận

    evaluateOrder(order):
        price = resolvePrice(
            legalEntity, channel, customer, product,
            unit, currency, pricingDate
        )
        if price is missing or ambiguous:
            return HOLD("PRICE_NOT_RESOLVED")
        discounts = calculateEligibleDiscounts(order, price)
        if discounts violate stackingRules:
            return HOLD("DISCOUNT_CONFLICT")
        total = calculateNetAndTax(order, price, discounts)
        if totalDiscountRate exceeds creatorAuthority:
            return PENDING_APPROVAL("DISCOUNT_AUTHORITY")
        paymentPlan = resolvePaymentTerms(customer, contract)
        exposure = calculateCreditExposure(customer)
        if exposure + order.creditExposure > customer.creditLimit:
            return HOLD("CREDIT_LIMIT_EXCEEDED")
        if order.amount exceeds transactionApprovalThreshold:
            return PENDING_APPROVAL("TRANSACTION_LIMIT")
        return READY_TO_CONFIRM(priceVersion, paymentPlan, total)

Đây là giả mã mô tả logic, không phải cú pháp của một sản phẩm ERP cụ thể. Khi triển khai, phải xác định cách hệ thống xử lý đồng thời: hai đơn cùng khách được xác nhận gần như cùng lúc không được cùng đọc một hạn mức còn trống rồi cùng vượt hạn mức.

### 6.4. Quản lý phiên bản và audit trail

Mỗi thay đổi giá, chiết khấu, điều khoản hoặc hạn mức cần lưu:

- Giá trị cũ và mới.
- Ngày hiệu lực và ngày hết hiệu lực.
- Pháp nhân, khách hàng, mặt hàng/kênh bị ảnh hưởng.
- Người tạo, người duyệt và thời điểm.
- Lý do và tài liệu tham chiếu.
- Đơn hàng nào đã dùng phiên bản cũ.

Không sửa trực tiếp điều kiện đang dùng mà không có lịch sử. Nếu một chính sách mới áp dụng từ ngày mai, đơn đã xác nhận hôm nay phải được xử lý theo quy tắc đã khóa, trừ khi có quy trình thay đổi hợp đồng/đơn được phê duyệt.

## 7. Bộ kiểm thử điều kiện giá, thanh toán và giới hạn

Mỗi ca cần có dữ liệu đầu vào, vai trò, ngày áp dụng, kết quả kỳ vọng và bằng chứng. Kiểm tra cả giá trị ngay dưới, đúng bằng và ngay trên ngưỡng.

| Test ID | Ca kiểm thử | Kết quả mong đợi |
|---|---|---|
| **PC-01** | Có giá hợp đồng và giá chuẩn cùng hiệu lực | Dùng đúng giá theo thứ tự ưu tiên đã duyệt |
| **PC-02** | Giá hợp đồng hết hạn trước ngày xác nhận đơn | Không áp dụng giá hết hạn; dùng nguồn giá kế tiếp hoặc hold |
| **PC-03** | Hai dòng giá cùng ưu tiên và chồng lấn | Phát hiện xung đột, không chọn ngẫu nhiên |
| **PC-04** | Đơn vị bán là hộp, có hệ số quy đổi | Tính đúng số lượng và giá, không nhân hệ số hai lần |
| **PC-05** | Đơn ngoại tệ đã khóa tỷ giá | Không tự lấy tỷ giá hiện tại khi lập hóa đơn |
| **PC-06** | Số lượng 9 chiếc và 10 chiếc ở ngưỡng giảm từ 10 | 9 chiếc không đạt; 10 chiếc được giảm đúng |
| **PC-07** | Giá hợp đồng và khuyến mại không được cộng dồn | Chỉ áp dụng điều kiện hợp lệ theo chính sách |
| **PC-08** | Tổng chiết khấu bằng đúng ngưỡng duyệt | Chọn đúng cấp theo toán tử biên đã quy định |
| **PC-09** | Tổng chiết khấu vượt trần | Hold/blocked; không xác nhận tự động |
| **PC-10** | Điều khoản NET30 và ngày nghỉ | Ngày đến hạn đúng theo lịch và mốc bắt đầu |
| **PC-11** | Đặt cọc 30/40/30 | Tổng tỷ lệ 100%, các mốc và khoản thu đối chiếu |
| **PC-12** | Thanh toán một phần cho nhiều hóa đơn | Phân bổ đúng và còn số dư chính xác |
| **PC-13** | Exposure đúng bằng hạn mức | Hệ thống xử lý theo quy tắc bằng ngưỡng đã duyệt |
| **PC-14** | Exposure vượt hạn mức 1 đồng | Cảnh báo/hold theo chính sách |
| **PC-15** | Có khoản thu chưa phân bổ | Chỉ trừ exposure khi khoản thu đủ điều kiện |
| **PC-16** | Đơn chuyển từ chưa giao sang đã giao | Không tính trùng hai nhóm exposure |
| **PC-17** | Hai đơn đồng thời dùng chung hạn mức | Khóa/đồng bộ kiểm tra để không vượt hạn mức do race condition |
| **PC-18** | Người tạo tự duyệt ngoại lệ | Bị chặn nếu chính sách yêu cầu tách nhiệm vụ |
| **PC-19** | Sửa giá sau khi đã duyệt | Phê duyệt cũ hết hiệu lực, chạy lại kiểm tra |
| **PC-20** | Gửi lại yêu cầu xác nhận đơn | Không tạo cam kết/hạn mức trùng |

### 7.1. Kiểm thử ở ranh giới

Với mọi ngưỡng X, cần tối thiểu ba ca:

- X − đơn vị nhỏ nhất có thể nhập.
- Đúng X.
- X + đơn vị nhỏ nhất có thể nhập.

Ví dụ, nếu mức giảm cần trưởng phòng duyệt khi **trên 3%**, phải xác nhận 3,00% có nằm ở cấp trước hay không và 3,01% có chuyển cấp không. Tương tự với giá trị đơn 5.000.000 đồng, hạn mức tín dụng và số lượng tối thiểu. Không chỉ test một trường hợp “rất lớn” và một trường hợp “rất nhỏ”.

### 7.2. Bằng chứng nghiệm thu

Mỗi ca nên lưu:

- RUN ID, môi trường, phiên bản ERP và phiên bản cấu hình.
- Pháp nhân, người dùng/role, khách hàng, SKU và ngày áp dụng.
- Giá cơ sở, nguồn giá, chiết khấu từng bước, cơ sở tính và tổng tiền.
- Điều khoản thanh toán, ngày đến hạn và exposure trước/sau.
- Trạng thái đơn, lý do hold hoặc người duyệt.
- Ảnh/chứng từ, log và kết quả đối soát liên quan.

Không chỉ lưu ảnh màn hình cuối. Cần có dữ liệu chứng minh **tại sao** giá được chọn, vì sao mức giảm được phép và vì sao đơn được giải phóng.

## 8. Phân quyền và trách nhiệm nghiệp vụ

| Vai trò | Trách nhiệm |
|---|---|
| **Process owner bán hàng** | Phê duyệt chính sách giá, chiết khấu, điều kiện bán và ngoại lệ nghiệp vụ. |
| **Finance/credit control** | Phê duyệt hạn mức, điều khoản tín dụng, khoản quá hạn và rủi ro công nợ. |
| **Pricing administrator** | Tạo/cập nhật bảng giá theo phê duyệt; không tự phê duyệt giá do mình tạo nếu SoD yêu cầu tách biệt. |
| **Sales user** | Tạo báo giá/đơn, xem lý do cảnh báo và gửi yêu cầu duyệt; không tự bỏ giới hạn. |
| **Sales manager/director** | Duyệt chiết khấu hoặc giá trong phạm vi được ủy quyền. |
| **Kế toán công nợ** | Đối chiếu hóa đơn, khoản thu, phân bổ và ngày đến hạn. |
| **IT/ERP administrator** | Cấu hình kỹ thuật, kiểm soát quyền hệ thống, audit và xử lý lỗi; không thay quyết định nghiệp vụ. |
| **PM/đối tác triển khai** | Chuyển chính sách đã duyệt thành cấu hình, tài liệu và test case; báo gap nếu sản phẩm không đáp ứng. |

**Tách nhiệm vụ (SoD)** cần được kiểm tra trên cả dữ liệu lẫn quyền: người tạo bảng giá không tự phê duyệt thay đổi quan trọng; người tạo đơn không tự nâng hạn mức; quản trị kỹ thuật không tự sửa giá hợp đồng để bỏ qua quy trình.

## 9. Quản lý thay đổi và xử lý ngoại lệ

Một thay đổi chính sách giá hoặc hạn mức có thể ảnh hưởng hàng loạt đơn và báo cáo. Quy trình thay đổi nên gồm:

1. Ghi yêu cầu, lý do, phạm vi pháp nhân/khách/mặt hàng và ngày hiệu lực.
2. Đánh giá tác động đến đơn đã tạo, báo giá đã gửi, hợp đồng, công nợ, thuế, doanh thu và báo cáo.
3. Đề xuất cấu hình và phương án chuyển đổi, bao gồm cách xử lý đơn đang mở.
4. Phê duyệt đúng thẩm quyền; nếu vượt hợp đồng/ngân sách thì thực hiện change control.
5. Cấu hình trong môi trường thử, chạy test biên và regression.
6. Chuyển sang production theo kế hoạch, lưu phiên bản và người triển khai.
7. Theo dõi các đơn đầu tiên sau thay đổi và đối soát với chính sách.

### 9.1. Mẫu change record

| Trường | Ví dụ |
|---|---|
| Mã thay đổi | CFG-PRICE-008 |
| Nội dung | Thay giá hợp đồng HH-08 cho KH-08 từ 480.000 lên 470.000 đồng/chiếc |
| Phạm vi | Pháp nhân TM01, kênh đại lý, hiệu lực từ 01/07/2026 |
| Lý do | Gia hạn hợp đồng đã được phê duyệt |
| Đơn bị ảnh hưởng | Báo giá nháp, đơn chưa xác nhận, đơn đã xác nhận |
| Tác động | Biên lợi nhuận, chiết khấu, hạn mức tín dụng, hóa đơn và báo cáo |
| Người đề nghị/duyệt | Sales owner / Finance / cấp duyệt theo ma trận |
| Kiểm thử | Giá trước/sau ngày hiệu lực, đơn mở, chiết khấu và tổng tiền |
| Kế hoạch áp dụng | Phiên bản cấu hình, thời điểm triển khai, kiểm tra sau phát hành |

Không hồi tố giá cho đơn đã xác nhận nếu không có quyết định sửa hợp đồng hoặc đơn. Cần tách các trường hợp báo giá chưa gửi, báo giá đã gửi còn hiệu lực, đơn đã xác nhận và hóa đơn đã phát hành.

## 10. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách tránh |
|---|---|---|
| Chỉ khai báo giá theo SKU | Áp sai pháp nhân, khách, kênh hoặc thời gian | Xác định đầy đủ khóa điều kiện và phạm vi |
| Hai bảng giá cùng ưu tiên chồng lấn | Kết quả phụ thuộc thứ tự tải hoặc khó giải thích | Kiểm tra xung đột, có thứ tự ưu tiên và ngày hiệu lực |
| Cộng phần trăm chiết khấu đơn giản | Giá cuối sai so với cơ sở tính | Định nghĩa tuần tự hay cùng cơ sở và test phép tính |
| Cho mọi chương trình cộng dồn | Giảm vượt chính sách, mất biên lợi nhuận | Có cờ cộng dồn, nhóm loại trừ và trần tổng |
| Dùng chiết khấu thanh toán như chiết khấu thương mại | Sai giá, thuế, công nợ và hạch toán | Tách loại chiết khấu và điều kiện ghi nhận |
| Không khóa giá khi xác nhận đơn | Đơn cũ đổi giá khi bảng giá cập nhật | Lưu snapshot/phiên bản điều kiện trên chứng từ |
| Hạn mức chỉ kiểm tra AR đã lập hóa đơn | Có thể nhận thêm đơn vượt rủi ro cam kết | Định nghĩa exposure gồm các nhóm cam kết, không tính trùng |
| Tự động trừ khoản thu chưa xác minh | Cho phép bán vượt hạn mức giả tạo | Chỉ tính khoản thu đủ điều kiện và có đối soát |
| Ngưỡng không test giá trị bằng ngưỡng | Lỗi toán tử lớn hơn/nhỏ hơn | Test X−, X và X+ |
| Người tạo tự duyệt ngoại lệ | Mất kiểm soát và dấu vết | RBAC, SoD, audit trail và phê duyệt độc lập |

## 11. Bài tập thực hành và tự đối chiếu

### Bài 1 — Chọn giá và tính chiết khấu

Giá chuẩn HH-08 là **500.000 đồng/chiếc**. KH-08 có giá hợp đồng **480.000 đồng/chiếc** còn hiệu lực. Đơn mua **10 chiếc**, chiết khấu số lượng 5% áp dụng trên giá hợp đồng. Khuyến mại 2% không được cộng dồn với giá hợp đồng. Thuế suất 10% chỉ dùng làm giả định số học.

**Yêu cầu:** Tính tiền hàng trước thuế, VAT và tổng thanh toán. Giải thích vì sao không áp thêm 2%.

**Tự đối chiếu:** Tiền hàng trước chiết khấu 4.800.000; chiết khấu 240.000; tiền hàng sau giảm 4.560.000; VAT giả định 456.000; tổng 5.016.000 đồng. Khuyến mại 2% bị loại trừ theo chính sách, không phải điều kiện đủ để cộng dồn.

### Bài 2 — Hạn mức tín dụng

KH-08 có hạn mức **6.000.000 đồng**. AR chưa thu 2.000.000; giao chưa hóa đơn 800.000; đơn xác nhận chưa giao 1.500.000; khoản exposure khác 200.000; tiền nhận đủ điều kiện chưa phân bổ 500.000.

**Yêu cầu:** Tính exposure, hạn mức còn lại và kết quả khi xác nhận đơn mới có exposure 2.400.000 đồng.

**Tự đối chiếu:** Exposure hiện tại **4.000.000 đồng**; hạn mức còn **2.000.000 đồng**. Sau đơn mới là **6.400.000 đồng**, vượt **400.000 đồng**. Đơn cần hold hoặc xin ngoại lệ theo chính sách; không tự tăng hạn mức.

### Bài 3 — Điều khoản thanh toán

Hóa đơn lập ngày **05/06/2026**, điều khoản NET30 tính từ ngày hóa đơn. Một khách hàng đề nghị thanh toán vào ngày 10/06 để được hưởng chiết khấu 2/10, NET30.

**Yêu cầu:** Xác định ngày đến hạn và các điều kiện cần kiểm tra trước khi ghi nhận chiết khấu thanh toán.

**Tự đối chiếu:** Ngày đến hạn mục tiêu **05/07/2026** nếu áp dụng 30 ngày lịch từ ngày hóa đơn. Cần xác minh tiền đã thực nhận trong thời hạn, cơ sở tính chiết khấu, hóa đơn có tranh chấp/điều kiện loại trừ không, hợp đồng có thỏa thuận và finance đã duyệt cách hạch toán/thuế hay chưa.

### Bài 4 — Ngưỡng phê duyệt

Ma trận nội bộ quy định đơn đến 5.000.000 đồng do trưởng nhóm duyệt; trên 5.000.000 đến 20.000.000 đồng do trưởng phòng duyệt. Ba đơn có giá trị lần lượt **5.000.000**, **5.000.001** và **20.000.000 đồng**.

**Yêu cầu:** Xác định cấp duyệt cho từng đơn và vì sao cần kiểm tra giá trị đúng bằng ngưỡng.

**Tự đối chiếu:** Đơn 5.000.000 do trưởng nhóm duyệt; 5.000.001 và 20.000.000 do trưởng phòng duyệt. Ca đúng bằng ngưỡng giúp phát hiện cấu hình sai toán tử lớn hơn/nhỏ hơn hoặc làm tròn.

### Bài 5 — Đơn đã duyệt nhưng giá thay đổi

Một bảng giá mới có hiệu lực ngày 01/07. Báo giá được lập 28/06, đơn được xác nhận 30/06 và giao hàng 03/07. Hợp đồng quy định giá khóa khi xác nhận đơn.

**Yêu cầu:** Nên dùng giá nào? Cần lưu thông tin gì để giải thích cho kế toán và khách hàng?

**Tự đối chiếu:** Dùng giá đã khóa theo phiên bản hiệu lực tại thời điểm xác nhận **30/06**, trừ khi hợp đồng/đơn có quyết định thay đổi được duyệt. Lưu nguồn giá, phiên bản, ngày áp dụng, người xác nhận, snapshot dòng đơn và lịch sử bảng giá mới có hiệu lực từ 01/07.

## Ghi nhớ

Điều kiện giá, chiết khấu, thanh toán và giới hạn giao dịch phải được thiết kế như **một chuỗi quy tắc có thứ tự và có thẩm quyền**. Xác định rõ phạm vi pháp nhân/khách/mặt hàng/kênh/đơn vị/tiền tệ/ngày hiệu lực; quy định nguồn giá và cách khóa giá; nêu cơ sở và khả năng cộng dồn chiết khấu; tách chiết khấu thương mại khỏi ưu đãi thanh toán; tính exposure không trùng và kiểm tra riêng giới hạn giao dịch. Mọi ngoại lệ cần lý do, người duyệt, thời hạn và audit trail. Chỉ đưa cấu hình vào vận hành sau khi test các ngưỡng biên, đối chiếu giá–thuế–công nợ và xác nhận đúng quyền.
