# Quyết định dừng chuyển đổi khi dự kiến sửa xong sau mốc quay lui dù tổng số dư vẫn khớp

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt quyết định GO/NO-GO với việc chỉ kiểm tra một số chỉ tiêu kỹ thuật hoặc tổng số dư.
2. Đánh giá dữ liệu chuyển đổi theo khóa nguồn, khóa đích, đối tác, chứng từ, hạn thanh toán và tài khoản.
3. Nhận diện trường hợp tổng AR hoặc trial balance vẫn khớp nhưng phân bổ công nợ theo khách hàng đã sai.
4. Tính thời điểm cuối phải bắt đầu rollback từ thời gian khôi phục, xác minh và khoảng dự phòng.
5. Ra quyết định dừng chuyển đổi khi thời gian sửa dự kiến vượt quá cửa sổ rollback còn lại.
6. Phân biệt lỗi dữ liệu có thể sửa trong cửa sổ an toàn với lỗi làm mất điều kiện nghiệm thu hoặc khả năng phục hồi.
7. Bảo toàn log của lượt R1, reset/đảo hợp lệ trong môi trường thử và chạy R2 bằng đúng công cụ, nhật ký của phương án.
8. Xác định điều kiện để một lần diễn tập độc lập R2 có thể được xem xét GO.
9. Quản lý giao dịch OFF-09 phát sinh sau cutoff để giao dịch được nhập đúng một lần trên hệ thống được chọn.
10. Phân công quyền ký xác nhận số dư, vận hành, phục hồi và quyết định cuối.
11. Lập biên bản GO/NO-GO/hoãn/rollback có căn cứ, người chịu trách nhiệm và thời điểm.
12. Thiết lập theo dõi sau khi mở lại để phát hiện giao dịch thiếu, trùng hoặc chưa rõ trạng thái.

Bài thuộc chương **Quyết định go-live** của **ERP_IMPLEMENTATION**. Module bao gồm lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống. Quyết định go-live phải dựa trên dữ liệu đúng, kiểm soát hiệu lực, khả năng vận hành và cửa sổ phục hồi. Một tổng số dư khớp chỉ chứng minh phép cộng tổng đang cân; nó không chứng minh từng khoản mở được gán đúng đối tác, đúng chứng từ hoặc đúng hạn thanh toán. Khi lỗi được phát hiện, ban chỉ đạo phải so sánh thời gian sửa và kiểm chứng với hạn cuối phải bắt đầu rollback. Nếu tiếp tục sửa khiến không còn đủ thời gian quay lui an toàn, quyết định đúng là dừng chuyển đổi trước khi mất cửa sổ phục hồi.

## 1. Quyết định go-live là một cổng kiểm soát tổng hợp

GO có nghĩa là cho phép chuyển sang vận hành trên hệ thống đích theo phạm vi đã phê duyệt. NO-GO có nghĩa là chưa cho phép mở giao dịch trên đích. NO-GO có thể dẫn tới hoãn để khắc phục, chạy lại một diễn tập độc lập hoặc rollback về hệ thống nguồn. Rollback là một phương án thực thi cụ thể sau quyết định; nó không đồng nghĩa với việc xóa dữ liệu hoặc bỏ qua giao dịch đã phát sinh.

Một quyết định đáng tin cậy cần đồng thời xem xét:

- **Dữ liệu:** số dư, open item, master key, quan hệ chứng từ và trạng thái đúng ở mức chi tiết.
- **Nghiệp vụ:** process owner có xác nhận người dùng có thể tiếp tục công việc và số liệu có thể được ký hay không.
- **Kiểm soát:** quyền, phê duyệt, SoD, audit trail và quy tắc khóa có hiệu lực.
- **Kỹ thuật:** ứng dụng, database, tích hợp, batch, backup và khả năng phục hồi.
- **Thời gian:** có đủ cửa sổ để hoàn tất sửa, kiểm chứng, rollback và mở lại đúng hạn hay không.
- **Con người:** các owner, người ký và đội trực có mặt để xử lý sự cố hay không.

Không được lấy một điều kiện đạt để bù cho điều kiện bắt buộc chưa đạt. Trial balance cân không bù được lỗi gán nhầm khách hàng; ứng dụng đăng nhập được không bù được payment chưa rõ trạng thái; R2 chạy thành công không tự động cho phép GO nếu quyền hoặc khả năng phục hồi chưa được xác nhận.

### 1.1. Bốn quyết định thường gặp

| Quyết định | Khi nào dùng | Hành động |
|---|---|---|
| GO | Tất cả cổng bắt buộc đạt, owner ký và còn đủ nguồn lực vận hành | Mở giao dịch theo kế hoạch |
| NO-GO / Hold | Có điều kiện bắt buộc chưa đạt hoặc thiếu bằng chứng | Giữ hệ thống ở trạng thái đóng, bổ sung thông tin hoặc xử lý lỗi |
| Defer / Reschedule | Không thể khắc phục và xác minh trong cửa sổ hiện tại nhưng có thể lập lịch diễn tập/chuyển đổi mới | Hoãn, giữ bằng chứng, lập kế hoạch mới |
| Rollback | Đã quyết định không tiếp tục cutover và phải quay về hệ thống đã chọn | Dừng ghi đích, khôi phục, xác minh và xử lý delta |

NO-GO không nhất thiết là rollback ngay lập tức. Tuy nhiên, quyết định NO-GO phải được đưa ra đủ sớm để rollback vẫn khả thi nếu đó là phương án cần thực hiện.

## 2. Tình huống CD-09 và dữ liệu tại thời điểm chốt

Tình huống thực hành dùng công ty CT09, đơn vị VND, giờ Việt Nam. Nguồn được chốt lúc **20:00 ngày 30/09/2026**. Đích là môi trường thử có thể đặt lại. Các số tiền dưới đây tính bằng triệu đồng, trừ khi ghi rõ khác.

Hai phương án chuyển đổi có công cụ và nhật ký riêng. Không nạp lại bằng Migration Cockpit vào hệ thống vừa chuyển đổi. Mỗi phương án phải dùng đúng công cụ, quy trình reset/đảo và run log đã được phê duyệt cho phương án đó.

### 2.1. Danh mục đối tượng nguồn và khóa đích đúng

| Khóa nguồn | Khóa đích đúng | Loại | Giá trị | Dữ kiện cần giữ |
|---|---|---|---:|---|
| AR-01 | BP-A | Phải thu | 80 | Khách A-09, hạn 25/09, đã quá hạn |
| AR-02 | BP-B | Phải thu | 50 | Khách B-09, hạn 12/10, chưa đến hạn |
| AP-01 | BP-C | Phải trả | 70 | Chưa thanh toán |
| ST-01 | PL1/K01/M01/L01 | Tồn kho | 60 | 100 chiếc × 600.000 đồng |
| FA-01 | TS-01 | Tài sản | 90 | Nguyên giá 120, hao mòn lũy kế 30 |
| BK-01 | NH-01 | Tiền gửi | 40 | Số dư đã đối chiếu sao kê |

### 2.2. Bảng cân đối thử tại cutoff

Bên Nợ:
- Phải thu: 130.
- Tồn kho: 60.
- Nguyên giá tài sản cố định: 120.
- Tiền gửi: 40.
- Tổng Nợ: 350.

Bên Có:
- Hao mòn lũy kế: 30.
- Phải trả: 70.
- Vốn: 250.
- Tổng Có: 350.

Tổng Nợ bằng tổng Có là 350.

Có hai điểm phải tránh ghi trùng:
1. Giá trị còn lại của FA-01 là 90, được tính từ nguyên giá 120 trừ hao mòn lũy kế 30. Bảng nguồn đã thể hiện nguyên giá và hao mòn trong sổ cái. Không ghi thêm 90 vào GL như một số dư tài sản mới.
2. Nếu nạp open item AR/AP đã tự tạo số dư tài khoản đối chiếu, không nạp thêm số dư tổng tương ứng vào GL lần thứ hai. Phải xác định rõ phương pháp chuyển số dư subledger và control account trước khi chạy.

Giá trị tồn kho 60 là giá trị tiền của 100 chiếc × 600.000 đồng, không phải số lượng 60 chiếc. Quantity là 100 chiếc; inventory value là 60 triệu đồng.

## 3. Lỗi R1: tổng AR vẫn đúng nhưng khách hàng bị hoán đổi

Ở lượt R1, bước chuẩn hóa sai đã rút hai mã khách A-09 và B-09 thành cùng khóa 09. Bảng ánh xạ được sửa tay nhưng ghép nhầm:
- AR-01 của khách A-09 sang BP-B.
- AR-02 của khách B-09 sang BP-A.

### 3.1. Đối chiếu theo khóa và đối tác

| Khoản | Nguồn đúng | R1 tại đích | Expected R2 | R1 variance (đích − nguồn) |
|---|---:|---:|---:|---:|
| BP-A / AR-01 | 80 | 50 | 80 | -30 |
| BP-B / AR-02 | 50 | 80 | 50 | +30 |
| Tổng AR | 130 | 130 | 130 | 0 |

R1 vẫn có hai khoản phải thu và tổng AR bằng 130. Trial balance cũng cân 350/350. Tuy nhiên, từng open item đã được gán sai khách hàng.

### 3.2. Tác động nghiệp vụ

AR-01 trị giá 80 thuộc A-09, đến hạn 25/09 và đã quá hạn. AR-02 trị giá 50 thuộc B-09, đến hạn 12/10 và chưa đến hạn. Sau khi hoán đổi:
- Khoản quá hạn 80 bị gắn nhầm sang BP-B.
- Khoản chưa đến hạn 50 bị gắn nhầm sang BP-A.
- Báo cáo aging theo khách hàng sai.
- Nhân viên thu hồi nợ có thể liên hệ nhầm khách.
- Credit exposure và quyết định bán chịu có thể sai.
- Xác nhận công nợ với từng khách hàng không khớp.
- Việc phân bổ khoản thu về sau có thể sai đối tượng.

Do đó, tổng AR đúng không chứng minh AR đúng. Phải đối chiếu tối thiểu theo khóa nguồn, khóa đích, customer/vendor, chứng từ, due date, currency, amount và trạng thái.

### 3.3. Điều kiện không được nới lỏng

Trong tình huống này, không cho phép lệch khóa, số lượng hoặc tiền trên bất kỳ khoản mở nào. Không được chấp nhận sai lệch -30/+30 như một ngoại lệ chỉ vì tổng variance bằng 0. Chủ nghiệp vụ không ký số liệu R1.

Một quy tắc nghiệm thu tốt phải xác định trước:
- Trường nào bắt buộc khớp tuyệt đối.
- Trường nào được phép có tolerance.
- Ai có quyền chấp nhận ngoại lệ.
- Bằng chứng nào chứng minh sai lệch đã được xử lý.
- Có cần chạy lại toàn bộ scenario hay chỉ phần bị ảnh hưởng.

Khóa đối tác và due date của open item là thuộc tính trọng yếu trong ca này; không được dùng tolerance tổng để bù sai lệch chi tiết.

## 4. Cửa sổ cutover và các mốc thời gian

### 4.1. Timeline của lượt chuyển đổi

| Thời gian | Công việc | Kết quả/bằng chứng |
|---|---|---|
| 20:00–20:30 | Khóa giao dịch, dừng tác vụ và giao diện, chụp số dư nguồn, xác nhận bản phục hồi | Freeze log, source snapshot, batch/interface stop, recovery confirmation |
| 20:30–21:40 | Chuẩn hóa khóa, nạp dữ liệu chủ, số dư và khoản mở theo thứ tự phụ thuộc | Run log, mapping version, reject report |
| 21:40–22:10 | Đối chiếu R1 và phát hiện hai khóa khách hàng bị hoán đổi | Reconciliation report, exception log |
| 22:10 | Ước lượng sửa và chạy R2 mất 40 phút, kiểm chứng lại mất 20 phút | Estimate, owner và quyết định tiếp tục/rollback |
| 22:45 | Hạn cuối bắt đầu rollback để giữ đủ cửa sổ phục hồi | Decision record, rollback start log |
| 00:00 ngày 01/10 | Hạn đưa hệ thống đã xác minh trở lại phục vụ | Service restoration evidence |

### 4.2. Tính thời gian rollback cần giữ

Theo phương án:
- Khôi phục: 45 phút.
- Xác minh sau khôi phục: 15 phút.
- Khoảng dự phòng: 15 phút.
- Tổng cửa sổ cần giữ: 75 phút.

\[
T_{\text{rollback window}}=45+15+15=75\text{ phút}
\]

Hạn đưa hệ thống đã xác minh trở lại phục vụ là 00:00 ngày 01/10.

\[
T_{\text{latest rollback start}}=00{:}00-75\text{ phút}=22{:}45
\]

Nếu bắt đầu lúc 22:45:
- 22:45–23:30: khôi phục 45 phút.
- 23:30–23:45: xác minh 15 phút.
- 23:45–00:00: giữ 15 phút dự phòng.

Khoảng dự phòng không phải thời gian có thể sử dụng để tiếp tục sửa lỗi. Nó bảo vệ kế hoạch trước biến động trong restore, validation và các bước bắt buộc.

### 4.3. So sánh với thời gian sửa R1

Tại checkpoint 22:10, ước lượng:
- Sửa và chạy R2: 40 phút.
- Kiểm chứng R2: 20 phút.
- Tổng thời gian: 60 phút.
- Thời điểm dự kiến hoàn tất: 23:10.

23:10 muộn hơn latest rollback start 22:45 là 25 phút. Nếu chờ đến 23:10 mới quyết định rollback, thời gian còn lại đến 00:00 chỉ là 50 phút, trong khi kế hoạch cần 75 phút.

\[
00{:}00-23{:}10=50\text{ phút}
\]

Thiếu 25 phút so với cửa sổ cần giữ. Khi đó dự án không còn đủ thời gian theo kế hoạch để khôi phục, xác minh và duy trì khoảng dự phòng trước hạn phục vụ.

## 5. Quyết định tại checkpoint 22:10

Đây là thời điểm phải đánh giá khả năng tiếp tục, không phải thời điểm đợi đến khi R2 hoàn thành mới xem xét rollback.

Các dữ kiện đã biết:
- R1 sai mapping khách hàng.
- Tổng AR và trial balance khớp nhưng chi tiết open item sai.
- Chủ nghiệp vụ không ký số liệu R1.
- Sửa và chạy R2 dự kiến kết thúc xác minh lúc 23:10.
- Latest rollback start là 22:45.
- Trưởng vận hành xác nhận nếu tiếp tục theo ước lượng thì không còn đủ cửa sổ dự phòng.

**Quyết định của CD-09:** ban chỉ đạo hoãn cutover và tổ chức rollback, bắt đầu khôi phục trước hoặc tại 22:45. Không chờ tới 23:10.

### 5.1. Vì sao không nên tiếp tục chỉ vì “còn 35 phút”?

Tại 22:10 còn 35 phút đến hạn bắt đầu rollback. R2 dự kiến cần 60 phút. Việc bắt đầu sửa ngay không làm cho kế hoạch trở nên an toàn vì:
- Kết quả sửa chưa được kiểm chứng.
- Nếu R2 lỗi, rollback sẽ bắt đầu sau latest start.
- Khoảng dự phòng 15 phút sẽ bị tiêu hao.
- Có thể không kịp xác minh nguồn và mở lại trước 00:00.
- Áp lực thời gian dễ dẫn đến bỏ qua đối soát theo đối tác hoặc ký khi chưa đủ bằng chứng.

Thời gian còn lại trước deadline không phải bằng chứng rằng có thể hoàn tất công việc. Phải so thời gian cần thiết với deadline và giữ nguyên buffer đã phê duyệt.

### 5.2. Quy tắc ra quyết định

Tại mỗi checkpoint, tính:

\[
T_{\text{finish estimate}}=
T_{\text{now}}+
T_{\text{fix}}+
T_{\text{retest}}+
T_{\text{business validation}}
\]

So sánh với:
- Deadline mở lại dịch vụ.
- Latest rollback start.
- Thời gian tối thiểu cần để dừng ghi, khôi phục và xác minh.
- Khoảng dự phòng được phê duyệt.

Nếu thời điểm hoàn tất ước lượng vượt latest rollback start, hoặc không thể chứng minh còn đủ thời gian cho cả hai nhánh tiếp tục và quay lui, phải chuyển sang NO-GO/rollback theo governance. Không tiếp tục chỉ dựa trên hy vọng rằng sửa lỗi sẽ thành công ngay lần đầu.

### 5.3. Ai có quyền quyết định?

- Trưởng tài chính xác nhận số dư, công nợ và GL.
- Trưởng kho xác nhận số lượng và giá trị tồn.
- Trưởng vận hành xác nhận thời gian, khả năng phục hồi và dịch vụ.
- Process owner xác nhận dữ liệu nghiệp vụ và khả năng tiếp tục công việc.
- Cutover manager điều phối checkpoint và tổng hợp bằng chứng.
- Ban chỉ đạo quyết định GO/NO-GO/hoãn/rollback theo governance.

Người sửa mapping không tự thay thế chữ ký của process owner. Người thực hiện restore không tự thay thế xác nhận của trưởng tài chính hoặc trưởng kho.

## 6. Cổng GO/NO-GO theo từng nhóm điều kiện

### 6.1. Data gate

| Kiểm tra | GO khi | NO-GO khi |
|---|---|---|
| Open item AR | Đúng BP, chứng từ, due date, amount | Khóa khách hàng bị hoán đổi hoặc sai hạn |
| Open item AP | Đúng vendor, chứng từ, due date, amount | Sai vendor hoặc ghi trùng |
| Inventory | Đúng item, kho, vị trí, lot, quantity và value | Lệch số lượng/vị trí/giá trị |
| Fixed asset | Gross, accumulated depreciation và NBV đúng | Ghi trùng NBV hoặc sai cấu phần |
| Bank | Số dư khớp sao kê và giao dịch có trạng thái rõ | Payment/receipt chưa rõ trạng thái |
| GL | Trial balance cân và control account khớp subledger | Chỉ cân tổng nhưng subledger sai |

### 6.2. Business gate

- Process owner xác nhận dữ liệu và quy trình trọng yếu.
- Chủ sở hữu công nợ ký theo từng đối tác.
- Trưởng kho ký số lượng và giá trị.
- Người dùng thực hiện được tác vụ ưu tiên.
- Ngoại lệ có disposition và owner.
- Giao dịch mới trong freeze có register và cách xử lý.
- Không có rủi ro chưa được chấp nhận đúng thẩm quyền.

Nếu process owner từ chối ký số liệu R1, đó là một điều kiện NO-GO rõ ràng. Không dùng chữ ký của đội kỹ thuật thay cho chữ ký nghiệp vụ.

### 6.3. Technical and recovery gate

- ERP và database hoạt động.
- Identity, role và SoD đúng.
- Interface/queue có trạng thái rõ.
- Batch/scheduler được kiểm soát.
- Backup/restore và rollback còn khả thi.
- Runbook và người trực sẵn sàng.
- Hệ thống không có giao dịch ghi đồng thời ngoài kiểm soát.
- Có thể phục hồi trước deadline nếu phải rollback.

### 6.4. Time gate

GO chỉ được cân nhắc nếu thời gian còn lại đủ cho:
- Sửa và retest.
- Đối soát nghiệp vụ.
- Lấy chữ ký owner.
- Thực hiện rollback nếu kết quả vẫn không đạt.
- Giữ khoảng dự phòng.

Nếu ước lượng sửa kết thúc sau latest rollback start, không còn đủ cơ sở để tiếp tục trong cửa sổ hiện tại. Phải dừng và chuyển sang phương án đã được phê duyệt.

## 7. Xử lý lượt R1 và chuẩn bị R2 đúng cách

### 7.1. Giữ nguyên lịch sử R1

Khi phát hiện hoán đổi:
1. Đánh dấu hai dòng sai và liên kết với AR-01/AR-02.
2. Lưu mapping version đã dùng.
3. Lưu file đầu vào, run ID, timestamp và reject/error log.
4. Ghi người sửa tay, thời điểm và kết quả.
5. Ghi variance BP-A -30 và BP-B +30.
6. Không ký số liệu R1.
7. Không sửa trực tiếp actual result hoặc xóa log để làm báo cáo khớp.

R1 là bằng chứng của lỗi đã xảy ra. Phải giữ được để giải thích vì sao quyết định NO-GO/rollback được đưa ra.

### 7.2. Reset hoặc đảo hợp lệ trong môi trường thử

Trước R2:
- Giữ run ID và evidence của R1.
- Đánh dấu dataset R1 là failed/invalid for acceptance.
- Dùng thủ tục reset được phê duyệt hoặc chứng từ đảo hợp lệ.
- Xác nhận các dòng AR-01 và AR-02 của R1 không còn tác động vào số dư hiện hành.
- Kiểm tra không có open item trùng.
- Sửa mapping bằng khóa đầy đủ và duy nhất.
- Ghi mapping version mới.
- Tạo run ID R2 mới.

Không xóa run log R1. Reset dữ liệu thử không đồng nghĩa xóa lịch sử kiểm thử.

### 7.3. Dùng đúng công cụ của phương án

Hai phương án có công cụ và nhật ký riêng:
- Không dùng Migration Cockpit để nạp lại dữ liệu vào hệ thống vừa chuyển đổi.
- Không nạp chồng hai khoản mở mới lên dữ liệu cũ.
- Nếu cần chạy lại trong môi trường thử, dùng đúng phương án reset/reversal đã chọn.
- Xác nhận baseline sạch trước khi chạy.
- Ghi run ID mới và tham chiếu R1.
- Đối chiếu số dòng, business key và số dư trước/sau.
- Không trộn log của hai phương án thành một kết quả duy nhất.

Mục tiêu là giải thích được dữ liệu nào thuộc lượt nào và chứng minh R2 không chứa duplicate từ R1.

## 8. Nhánh thử BP-B thiếu trường bắt buộc

Đây là nhánh thử riêng trong môi trường có thể reset, không thay thế dữ liệu R2 đúng.

### 8.1. Expected result

Khi bỏ trường bắt buộc của BP-B:
1. BP-B bị từ chối với mã lỗi/validation rõ ràng.
2. Không tạo BP-B hoạt động khi thiếu trường.
3. AR-02 phụ thuộc BP-B không được nạp như khoản mở hợp lệ.
4. AR-02 được giữ ở reject/quarantine/dependency pending theo thiết kế.
5. Không tự ánh xạ AR-02 sang BP-A hoặc BP tạm.
6. Sửa trường bắt buộc của BP-B bằng nguồn dữ liệu được xác minh.
7. Nạp BP-B thành công.
8. Nạp lại riêng AR-02 sau khi dependency sẵn sàng.
9. Xác minh đúng một AR-02 tại BP-B, giá trị 50 và due date 12/10.
10. Lưu reject report, lần sửa, run ID và kết quả tải lại.

### 8.2. Thứ tự tải lại

Thứ tự đúng:
- Xác minh và tạo BP-B.
- Kiểm tra BP-B hợp lệ và đúng khóa.
- Nạp AR-02 tham chiếu BP-B.
- Đối chiếu AR-02 theo đối tác, chứng từ, due date và giá trị.
- Xác minh GL/control account không bị ghi hai lần.

Không chạy lại cả batch nếu chỉ một đối tượng bị từ chối, trừ khi công cụ và quy trình đã định nghĩa batch restart an toàn. Nếu chạy lại cả batch, phải chứng minh các record đã thành công được nhận diện và không tạo duplicate.

## 9. Điều kiện của lần diễn tập độc lập tiếp theo

Trong lần diễn tập độc lập tiếp theo:
- R2 đúng khóa.
- Giao dịch thử hoàn tất trước 22:35.
- Đây là một run mới với dữ liệu và nhật ký riêng.
- Không dùng kết quả của R1 làm bằng chứng đạt.
- Không tự động coi R2 đúng khóa là điều kiện đủ để GO.

Chỉ được phê duyệt khi tất cả điều kiện sau được xác nhận:

| Cổng | Bằng chứng cần có |
|---|---|
| Số dư | AR/AP theo đối tác, tồn kho theo vị trí/lot, FA và bank khớp |
| Mapping | Mỗi source key sang đúng một target key |
| Control account | Không nạp trùng open item và GL |
| Phân quyền | Role, phạm vi tổ chức, SoD và quyền phê duyệt đúng |
| Kết nối | Interface, queue, endpoint và đối tác hoạt động |
| Khả năng phục hồi | Backup/restore, rollback window và runbook được xác nhận |
| Nhân sự | Trưởng tài chính, trưởng kho, trưởng vận hành và đội trực sẵn sàng |
| Nghiệp vụ | Process owner xác nhận dữ liệu và tác vụ trọng yếu |
| Giao dịch phát sinh | OFF-09 và các delta có disposition rõ |
| Ban chỉ đạo | Có đủ hồ sơ để ra quyết định GO |

22:35 là mốc kết thúc giao dịch thử của lần diễn tập độc lập trong tình huống. Mốc này không thay thế các cổng xác nhận số dư, quyền, kết nối, phục hồi và nhân sự.

## 10. Xử lý OFF-09 phát sinh trong thời gian freeze

OFF-09 phát sinh ngoại tuyến lúc **21:55 ngày 30/09/2026**, sau cutoff 20:00. Do đó OFF-09 không nằm trong snapshot nguồn lúc 20:00.

### 10.1. Thông tin phải ghi vào transaction register

| Trường | Giá trị/ý nghĩa |
|---|---|
| Offline/Business ID | OFF-09 |
| Created timestamp | 21:55 ngày 30/09/2026, giờ Việt Nam |
| Snapshot inclusion | Không |
| Origin | Ngoại tuyến |
| Current status | Pending selected-system decision |
| Selected system | Chưa xác định cho tới khi có quyết định |
| Target document ID | Ghi sau khi nhập |
| Disposition | Re-enter một lần sau khi mở |
| Owner/approver | Người phụ trách nghiệp vụ và người phê duyệt |
| Evidence | Biểu mẫu gốc, thời điểm, người tiếp nhận và chứng từ sau nhập |

### 10.2. Nếu quyết định GO

- Hệ thống đích là system of record.
- Kiểm tra OFF-09 chưa tồn tại ở đích.
- Kiểm tra trạng thái ở nguồn và hệ thống ngoài theo business key.
- Người có quyền nhập giao dịch trên đích một lần.
- Ghi document ID, user, timestamp và kết quả.
- Đối chiếu với sổ OFF-09.
- Không nhập OFF-09 lại vào nguồn đã ngừng ghi.

### 10.3. Nếu quyết định rollback

- Hệ thống nguồn được khôi phục và xác minh.
- Kiểm tra OFF-09 chưa tồn tại ở nguồn.
- Kiểm tra đích và hệ thống ngoài để phát hiện side effect.
- Người có quyền nhập OFF-09 vào nguồn một lần sau khi mở giao dịch.
- Ghi document ID, user, timestamp và kết quả.
- Nếu đích đã từng nhận OFF-09, xử lý bản ghi đích theo disposition được duyệt và giữ audit.
- Đối chiếu register với nguồn sau khi mở.

Không nhập đồng thời vào cả hai hệ thống. Không cộng OFF-09 vào ảnh chốt 20:00.

## 11. Đối soát số dư trước khi ký GO

### 11.1. Phải thu theo khách hàng

| Chỉ tiêu | Expected tại cutoff |
|---|---:|
| BP-A / AR-01 | 80 |
| BP-B / AR-02 | 50 |
| Tổng AR | 130 |

R1 có tổng 130 nhưng sai BP. R2 phải đúng từng dòng và due date.

Trong bản sao sau R2, thử thu 20 triệu cho AR-01:
- AR-01 ban đầu 80.
- Thu 20.
- Còn 60 tại BP-A.
- BP-B vẫn 50.
- Tổng AR còn 110 trong bản sao thử.
- Tiền gửi tăng từ 40 lên 60.

Giao dịch thu 20 triệu này chỉ thuộc bản sao thử sau R2. Loại nó khỏi biên bản số dư tại cutoff 20:00. Không dùng số dư sau giao dịch thử để thay thế snapshot nguồn.

### 11.2. Phải trả

- AP-01 → BP-C.
- Giá trị 70.
- Trạng thái chưa thanh toán.
- Không tạo hai open item.
- Không cộng thêm số dư GL control account nếu open item load đã tạo số dư đối chiếu.

### 11.3. Tồn kho

- ST-01 → PL1/K01/M01/L01.
- Số lượng 100 chiếc.
- Giá trị 60 triệu đồng.
- Đối chiếu theo item, kho, vị trí, lot và đơn vị.
- Không chỉ so tổng giá trị kho nếu mapping location hoặc item sai.

### 11.4. Tài sản cố định

- FA-01 → TS-01.
- Nguyên giá: 120.
- Hao mòn lũy kế: 30.
- Giá trị còn lại: 90.

Không ghi thêm 90 vào GL khi nguyên giá và hao mòn đã được thể hiện. Đối chiếu asset subledger với GL để tránh duplicate.

### 11.5. Tiền gửi

- BK-01 → NH-01.
- Số dư 40.
- Đã đối chiếu sao kê tại cutoff.
- Giao dịch thu 20 triệu trong bản sao thử làm số dư lên 60, nhưng không thay đổi snapshot cutoff.

### 11.6. Trial balance và subledger

GO cần chứng minh đồng thời:
- Trial balance cân.
- AR chi tiết đúng từng khách hàng và chứng từ.
- AP chi tiết đúng từng nhà cung cấp và chứng từ.
- Inventory subledger đúng item/location/lot.
- Fixed asset gross, accumulated depreciation và net book value đúng.
- Bank balance khớp statement.
- Control account khớp subledger.
- Không có số dư được ghi hai lần.

Trial balance là một kiểm tra cần thiết, không phải toàn bộ điều kiện nghiệm thu.

## 12. Ma trận quyết định GO/NO-GO/rollback

| Cổng quyết định | GO | NO-GO / Rollback |
|---|---|---|
| Data mapping | Từng khóa nguồn sang đúng khóa đích | Hoán đổi khóa, thiếu đối tượng hoặc sai quan hệ |
| Open item | Đúng đối tác, chứng từ, due date và amount | Tổng đúng nhưng chi tiết sai |
| Inventory | Đúng item/location/lot/quantity/value | Lệch lượng, vị trí hoặc giá trị |
| Fixed asset | Gross, accumulated depreciation và NBV đúng | Ghi trùng NBV hoặc sai cấu phần |
| GL | Trial balance cân và control accounts khớp subledger | Chỉ cân tổng, subledger sai |
| Access | Role/SoD và phạm vi tổ chức được kiểm tra | Sai quyền hoặc chưa có evidence |
| Integration | Interface/queue và đối tác được xác nhận | Message không rõ trạng thái hoặc duplicate |
| Recovery | Còn đủ cửa sổ rollback và điểm phục hồi hợp lệ | Không còn đủ thời gian hoặc restore chưa xác nhận |
| Staffing | Owner và đội trực sẵn sàng | Thiếu người ký/kiểm tra/vận hành |
| Business sign-off | Chủ nghiệp vụ ký đúng phạm vi | Owner từ chối ký hoặc ngoại lệ chưa được chấp nhận |

Không tính trung bình các cổng. Một điều kiện bắt buộc không đạt là đủ để NO-GO theo governance.

## 13. Quy trình tổ chức rollback sau quyết định NO-GO

### 13.1. Trước khi khôi phục

1. Ban chỉ đạo ghi quyết định NO-GO/rollback và thời điểm.
2. Cutover manager thông báo người dùng và các owner.
3. Trưởng vận hành chỉ huy dừng ghi trên đích.
4. Dừng batch, scheduler, interface và outbound connector có thể tạo side effect.
5. Chụp trạng thái cuối của đích, queue, file và transaction register.
6. Ghi giao dịch đã commit, đã gửi ra ngoài hoặc chưa rõ.
7. Xác nhận phương án khôi phục và điểm restore.
8. Kiểm tra nguồn có thể khôi phục trong cửa sổ thời gian.
9. Không cho phép người dùng ghi giao dịch khi đang restore.

### 13.2. Khôi phục và xác minh

1. Dùng runbook và công cụ thuộc phương án rollback đã phê duyệt.
2. Khôi phục hệ thống nguồn/điểm phục hồi đã xác định.
3. Ghi timestamp bắt đầu và kết thúc từng bước.
4. Kiểm tra database, ứng dụng, identity và kết nối.
5. Xác minh baseline nguồn tại cutoff.
6. Kiểm tra batch/interface không tự chạy lại ngoài kế hoạch.
7. Đối chiếu giao dịch delta và trạng thái hệ thống ngoài.
8. Chỉ mở quyền ghi khi trưởng vận hành và owner kỹ thuật xác nhận.

### 13.3. Mở giao dịch lại

Chỉ mở giao dịch khi:
- Hệ thống đã khôi phục và smoke test đạt.
- Số dư nguồn tại cutoff khớp.
- Giao dịch delta đã có disposition.
- OFF-09 được nhập đúng một lần nếu thuộc nhánh này.
- Batch/interface được bật theo thứ tự.
- User/role đúng.
- Process owner và trưởng vận hành xác nhận dịch vụ có thể hoạt động.
- Ban chỉ đạo hoặc người được ủy quyền phê duyệt mở.

## 14. Vai trò và trách nhiệm

| Vai trò | Trách nhiệm |
|---|---|
| Trưởng tài chính | Ký đối chiếu công nợ, sổ cái và số dư tài chính |
| Trưởng kho | Ký số lượng, vị trí và giá trị tồn |
| Trưởng vận hành | Xác nhận timeline, thời gian phục hồi, batch/interface và khả năng vận hành |
| Data/migration lead | Quản lý mapping, run log, reject và đối soát |
| Integration owner | Xác định trạng thái message, queue và hệ thống đối tác |
| Process owner | Xác nhận dữ liệu và quy trình nghiệp vụ |
| Cutover manager | Điều phối checkpoint, decision gate và transaction register |
| Ban chỉ đạo | Quyết định GO/NO-GO/hoãn/rollback |
| Key user | Xác minh giao dịch thực tế và ghi nhận evidence |
| Internal control/audit | Review tính đầy đủ và độc lập của bằng chứng theo governance |

Người sửa mapping không tự là người duy nhất xác nhận mapping đã đúng. Người thực hiện restore không tự thay thế xác nhận nghiệp vụ về số dư và khả năng tiếp tục hoạt động.

## 15. Bằng chứng và biên bản quyết định

Cần lưu riêng ba loại hồ sơ để không nhầm log kỹ thuật với quyết định nghiệp vụ.

### 15.1. Nhật ký kỹ thuật

- Run ID R1/R2.
- Công cụ và version.
- Timestamp bắt đầu/kết thúc.
- Mapping version.
- File/input reference.
- Reject/error log.
- Restore/reset/reversal log.
- Queue/interface status.
- Health check và technical validation.
- Người thực hiện.

### 15.2. Xác nhận nghiệp vụ

- Source snapshot tại cutoff.
- AR/AP theo đối tác và chứng từ.
- Due date/aging.
- Inventory theo item/location/lot.
- Fixed asset gross/accumulated depreciation/NBV.
- Bank balance và statement.
- GL/subledger reconciliation.
- OFF-09 disposition và document reference.
- Chữ ký trưởng tài chính, trưởng kho và trưởng vận hành.

### 15.3. Biên bản quyết định dự án

- Thời điểm decision gate.
- Kết quả R1/R2 và sai lệch.
- RTO/rollback window và latest rollback start.
- Ước lượng sửa, retest và kiểm chứng.
- Ý kiến trưởng vận hành.
- Tình trạng chữ ký chủ nghiệp vụ.
- Quyết định GO/NO-GO/hoãn/rollback.
- Người có thẩm quyền quyết định.
- Điều kiện của lần diễn tập tiếp theo.
- Hành động, owner và deadline.

Biên bản quyết định không thay thế log kỹ thuật. Log kỹ thuật cũng không thay thế xác nhận nghiệp vụ.

### 15.4. Mẫu decision record

~~~yaml
decision_id: CD09-GATE-2210
company: CT09
source_cutoff: 2026-09-30T20:00:00+07:00
checkpoint: 2026-09-30T22:10:00+07:00
migration_run: R1
issue:
  - AR-01 mapped to BP-B instead of BP-A
  - AR-02 mapped to BP-A instead of BP-B
reconciliation:
  total_ar_source: 130
  total_ar_target: 130
  bp_a_variance: -30
  bp_b_variance: 30
  trial_balance_debit: 350
  trial_balance_credit: 350
recovery_window_minutes: 75
latest_rollback_start: 2026-09-30T22:45:00+07:00
r2_estimated_validation: 2026-09-30T23:10:00+07:00
business_signoff: withheld
operations_assessment: rollback_window_would_be_lost
decision: NO_GO_DEFER_AND_ROLLBACK
offline_transaction: OFF-09
offline_created_at: 2026-09-30T21:55:00+07:00
offline_snapshot_included: false
approver: cutover_steering_committee
~~~

Đây là mẫu mô tả. Tên trường và cách lưu quyết định phải theo governance của dự án. Không dùng mẫu này để thay thế các chữ ký hoặc log nguồn.

## 16. Theo dõi sau khi mở lại hệ thống

Trong giai đoạn đầu sau reopen:
- Theo dõi OFF-09 và các delta khác trong transaction register.
- Đối chiếu register với chứng từ trên hệ thống được chọn.
- Kiểm tra batch và interface theo thứ tự.
- Giám sát message retry, dead-letter và duplicate.
- Kiểm tra số dư AR/AP, tồn kho, tiền và GL.
- Kiểm tra quyền và audit.
- Theo dõi giao dịch treo hoặc chưa rõ trạng thái.
- Xác nhận báo cáo và dashboard hiển thị đúng cutoff.
- Ghi incident và escalation nếu phát sinh chênh lệch.
- Chỉ đóng cutover khi owner xác nhận giao dịch tồn đọng đã được xử lý.

Không dừng theo dõi ngay sau khi màn hình login hoạt động. Cần giai đoạn hypercare với tần suất đối soát và người chịu trách nhiệm rõ ràng.

## 17. Bài tập thực hành: quyết định dừng hay tiếp tục

### Đề bài

CT09 dùng VND, giờ Việt Nam. Nguồn chốt lúc 20:00 ngày 30/09/2026. Các số tiền tính bằng triệu đồng.

| Khóa nguồn | Khóa đích đúng | Loại | Giá trị | Dữ kiện |
|---|---|---|---:|---|
| AR-01 | BP-A | Phải thu | 80 | A-09, hạn 25/09, quá hạn |
| AR-02 | BP-B | Phải thu | 50 | B-09, hạn 12/10, chưa đến hạn |
| AP-01 | BP-C | Phải trả | 70 | Chưa thanh toán |
| ST-01 | PL1/K01/M01/L01 | Tồn kho | 60 | 100 chiếc × 600.000 |
| FA-01 | TS-01 | Tài sản | 90 | Nguyên giá 120, hao mòn 30 |
| BK-01 | NH-01 | Tiền gửi | 40 | Đã đối chiếu sao kê |

Bảng cân đối thử có Nợ: AR 130, tồn kho 60, nguyên giá tài sản 120 và tiền 40. Có: hao mòn 30, AP 70 và vốn 250. Tổng hai bên là 350.

R1 hoán đổi AR-01 và AR-02 giữa BP-A và BP-B. Tổng AR vẫn 130 và trial balance vẫn cân. Chủ nghiệp vụ không ký R1.

Timeline:
- 20:00–20:30: freeze, dừng task/interface, chụp số dư nguồn.
- 20:30–21:40: chuẩn hóa khóa và nạp dữ liệu.
- 21:40–22:10: đối chiếu R1, phát hiện lỗi.
- 22:10: sửa và chạy R2 ước tính 40 phút, kiểm chứng 20 phút.
- Hạn phục vụ lại: 00:00 ngày 01/10.
- Rollback cần 45 phút restore, 15 phút verify và 15 phút buffer.
- Trưởng vận hành báo không còn đủ cửa sổ dự phòng nếu tiếp tục.
- Ban chỉ đạo phải quyết định hoãn và bắt đầu rollback trước hoặc tại 22:45.
- OFF-09 phát sinh ngoại tuyến lúc 21:55.
- Trong một lần diễn tập độc lập tiếp theo, R2 đúng khóa và giao dịch thử hoàn tất trước 22:35; vẫn cần xác nhận số dư, phân quyền, kết nối, khả năng phục hồi và nhân sự trực.

**Yêu cầu:**

1. Tính variance BP-A và BP-B tại R1.
2. Giải thích vì sao tổng AR và trial balance cân vẫn không đủ điều kiện GO.
3. Tính latest rollback start và thời gian còn lại nếu đợi R2 xác minh lúc 23:10.
4. Đề xuất quyết định tại checkpoint 22:10.
5. Nêu cách giữ R1 và chuẩn bị R2.
6. Xác định thứ tự xử lý nhánh BP-B thiếu trường bắt buộc và AR-02.
7. Lập disposition cho OFF-09 nếu GO hoặc rollback.
8. Tính số dư AR và tiền trong bản sao thử sau khi thu 20 triệu cho AR-01.
9. Nêu bằng chứng và chữ ký cần có trước khi mở giao dịch.
10. Phân biệt decision record với nhật ký kỹ thuật và xác nhận nghiệp vụ.

### Tự đối chiếu

**1. Variance R1**

- BP-A tại đích: 50 so với nguồn 80, variance -30.
- BP-B tại đích: 80 so với nguồn 50, variance +30.
- Tổng AR tại đích vẫn 130, variance tổng bằng 0.

**2. Vì sao không GO**

- Khóa khách hàng sai.
- Due date và trạng thái aging bị gắn nhầm.
- Báo cáo công nợ và quyết định thu hồi nợ có thể sai.
- Chủ nghiệp vụ không ký.
- Tổng trial balance không chứng minh từng open item đúng.

**3. Latest rollback start**

- Restore 45 + verify 15 + buffer 15 = 75 phút.
- 00:00 trừ 75 phút = 22:45.
- Nếu chờ 23:10, chỉ còn 50 phút tới 00:00.
- Thiếu 25 phút so với cửa sổ 75 phút.

**4. Quyết định tại 22:10**

NO-GO/hoãn và tổ chức rollback. Không chờ R2 dự kiến xác minh lúc 23:10 vì thời điểm đó đã qua latest rollback start.

**5. R1/R2**

- Giữ log và evidence R1.
- Đánh dấu dòng sai.
- Reset/đảo hợp lệ trong môi trường thử.
- Xác nhận baseline sạch và không có open item trùng.
- Sửa mapping, version hóa và tạo run ID R2.
- Kiểm tra từng source key và record count.
- Dùng đúng công cụ của phương án; không nạp chồng hoặc dùng Migration Cockpit để nạp lại vào hệ thống vừa chuyển đổi.

**6. BP-B thiếu trường**

- BP-B bị reject.
- AR-02 giữ reject/quarantine/dependency pending.
- Bổ sung và xác minh BP-B.
- Nạp BP-B trước.
- Nạp lại AR-02 sau khi BP-B hợp lệ.
- Xác minh một AR-02 tại BP-B, giá trị 50 và due date 12/10.

**7. OFF-09**

- Created timestamp: 21:55 ngày 30/09/2026.
- Snapshot inclusion: không.
- Nếu GO: kiểm tra chưa tồn tại ở đích, nhập đúng một lần vào đích.
- Nếu rollback: sau khi nguồn khôi phục và được mở, kiểm tra chưa tồn tại ở nguồn, nhập đúng một lần vào nguồn.
- Lưu document ID, người nhập, timestamp và trạng thái reconciled.
- Không nhập đồng thời vào cả hai hệ thống.

**8. Thu 20 triệu trong bản sao thử sau R2**

- BP-A/AR-01: 80 − 20 = 60.
- BP-B/AR-02: vẫn 50.
- Tổng AR: 110.
- Tiền gửi NH-01: 40 + 20 = 60.
- Đây là giao dịch thử sau R2, không thuộc snapshot cutoff 20:00.

**9. Bằng chứng và chữ ký**

- Trưởng tài chính: công nợ và GL.
- Trưởng kho: lượng và giá trị tồn.
- Trưởng vận hành: timeline, phục hồi và khả năng hoạt động.
- Process owner: xác nhận dữ liệu và quy trình.
- Ban chỉ đạo: quyết định cuối.
- Lưu run ID, timestamp, mapping sai/đúng, variance trước/sau, người thực hiện, người kiểm tra và decision record.

## 18. Checklist nghiệm thu quyết định go-live

1. **Cutoff:** thời điểm chốt nguồn và timezone đã thống nhất?
2. **Snapshot:** số dư và điểm phục hồi nguồn có bằng chứng?
3. **Data mapping:** từng khóa nguồn sang đúng khóa đích?
4. **Open item:** đối tác, chứng từ, due date và amount khớp?
5. **Inventory:** item/location/lot/quantity/value khớp?
6. **Fixed asset:** nguyên giá, hao mòn và NBV không bị ghi trùng?
7. **Control account:** không nạp trùng open item và GL?
8. **Business sign-off:** owner ký đúng phạm vi?
9. **Access:** role/SoD và phạm vi tổ chức được kiểm tra?
10. **Integration:** interface, queue và trạng thái đối tác rõ?
11. **Recovery:** rollback window còn đủ và runbook khả thi?
12. **Deadline:** latest rollback start được tính và theo dõi?
13. **Decision:** ban chỉ đạo quyết định trước khi mất cửa sổ rollback?
14. **R1 history:** lượt lỗi giữ nguyên log và evidence?
15. **R2:** run ID mới, mapping version mới và không duplicate?
16. **Dependency:** master BP được tải trước open item phụ thuộc?
17. **Tool control:** mỗi phương án dùng đúng công cụ và run log; không nạp lại bằng Migration Cockpit vào hệ thống vừa chuyển đổi?
18. **OFF-09:** không thuộc snapshot 20:00 và được nhập đúng một lần trên hệ thống được chọn?
19. **Evidence:** nhật ký kỹ thuật, xác nhận nghiệp vụ và decision record được lưu riêng?
20. **Hypercare:** transaction register, queue, batch, interface và số dư được theo dõi sau reopen?

## Ghi nhớ

Quyết định go-live không dựa riêng vào tổng số dư hoặc trạng thái kỹ thuật. Trong CD-09, R1 hoán đổi AR-01 và AR-02 khiến BP-A lệch -30 và BP-B lệch +30 dù tổng AR 130 và trial balance cân 350. Chủ nghiệp vụ không ký số liệu R1. Tại 22:10, R2 dự kiến chỉ được xác minh lúc 23:10, trong khi latest rollback start là 22:45 để giữ 75 phút cho restore, verify và buffer trước 00:00. Vì vậy phải NO-GO, hoãn và tổ chức rollback trước khi mất cửa sổ an toàn; không chờ tới 23:10. Lượt R1 phải được giữ log, reset/đảo hợp lệ và R2 chạy với mapping đúng bằng công cụ và nhật ký riêng. OFF-09 phát sinh 21:55 không thuộc snapshot 20:00 và chỉ được nhập một lần trên hệ thống được chọn sau khi mở. GO chỉ khi số dư chi tiết, quyền, kết nối, khả năng phục hồi, nhân sự và chữ ký nghiệp vụ đều được xác nhận.
