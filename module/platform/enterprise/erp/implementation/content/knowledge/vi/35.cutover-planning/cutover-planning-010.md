# Xử lý giao dịch mới đã phát sinh nếu phải rollback

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao rollback cutover phải xử lý cả dữ liệu đã chuyển và giao dịch mới phát sinh sau thời điểm khóa nguồn.
2. Phân biệt thời điểm chốt dữ liệu nguồn, thời gian đóng băng, giao dịch ngoại tuyến, giao dịch đã ghi ở hệ thống đích và giao dịch còn trạng thái không xác định.
3. Xây dựng sổ đăng ký giao dịch phát sinh trong cửa sổ cutover để tránh mất, nhập trùng hoặc ghi nhận sai hệ thống.
4. Xác định khi nào giao dịch được giữ lại trong snapshot, cần nhập lại, cần đảo hợp lệ, cần tra cứu đối tác hoặc phải chờ xác minh.
5. Đối soát dữ liệu theo đối tác, chứng từ, hạn thanh toán, kho, tài sản và tài khoản thay vì chỉ so tổng số.
6. Xử lý lỗi hoán đổi khóa khách hàng dù tổng công nợ và bảng cân đối thử vẫn khớp.
7. Bảo toàn nhật ký lượt chạy, reset hoặc đảo hợp lệ trong môi trường thử, và ngăn nạp chồng dữ liệu khi chạy lại.
8. Tính hạn cuối phải ra quyết định rollback từ thời gian khôi phục, xác minh và khoảng dự phòng.
9. Xử lý giao dịch ngoại tuyến OFF-09 đúng một lần trên hệ thống được chọn sau khi mở lại.
10. Phân định trách nhiệm của tài chính, kho, vận hành, chủ nghiệp vụ và ban chỉ đạo trong quyết định hoãn, rollback và mở giao dịch.
11. Lập bằng chứng kỹ thuật, bằng chứng nghiệp vụ và biên bản quyết định riêng biệt.
12. Xây dựng điều kiện GO/NO-GO và kế hoạch giám sát sau khi hệ thống được mở lại.

Bài thuộc chương **Kế hoạch cutover** của **ERP_IMPLEMENTATION**. Module bao gồm lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống. Trong cutover, doanh nghiệp thường khóa giao dịch ở hệ thống cũ, chụp số dư, chuyển dữ liệu và xác minh hệ thống đích trước khi mở lại hoạt động. Trong khoảng thời gian đó vẫn có thể phát sinh đơn hàng, yêu cầu giao dịch hoặc sự kiện từ kho, ngân hàng và đối tác. Nếu dự án phải rollback, các giao dịch mới này không được biến mất cùng lần khôi phục snapshot, cũng không được nhập hai lần khi chọn lại hệ thống phục vụ. Mỗi giao dịch phải có một định danh, trạng thái xử lý, hệ thống có thẩm quyền và bằng chứng đối soát.

## 1. Rollback cutover là gì và cần bảo vệ điều gì?

Rollback cutover là việc dừng phương án chuyển đổi hiện tại và đưa doanh nghiệp trở lại trạng thái vận hành đã được chọn trong kế hoạch dự phòng, thường là hệ thống nguồn hoặc một trạng thái ổn định trước cutover. Quyết định có thể bao gồm khôi phục hệ thống, khôi phục dữ liệu, bật lại giao dịch và xử lý các giao dịch phát sinh trong thời gian gián đoạn.

Rollback không chỉ là khôi phục máy chủ hoặc database. Cần bảo vệ đồng thời:
- Tính đầy đủ của giao dịch đã phát sinh sau thời điểm chốt.
- Tính đúng của số dư và quan hệ chứng từ.
- Tính duy nhất của mỗi hiệu ứng nghiệp vụ.
- Trạng thái đã xảy ra ở hệ thống bên ngoài.
- Nhật ký và bằng chứng của lượt chuyển đổi.
- Khả năng tiếp tục vận hành trong thời hạn cho phép.

### 1.1. Ba trạng thái dữ liệu phải tách riêng

| Nhóm | Thời điểm phát sinh | Cách xử lý |
|---|---|---|
| Dữ liệu thuộc snapshot | Đã có tại thời điểm chốt nguồn | Khôi phục/đối chiếu đúng snapshot; không nhập lại như giao dịch mới |
| Giao dịch phát sinh sau cutoff | Phát sinh khi nguồn đã khóa hoặc trong cửa sổ cutover | Ghi vào transaction register; sau quyết định, nhập đúng một lần vào hệ thống được chọn |
| Giao dịch đã gửi ra ngoài hoặc trạng thái chưa rõ | Đã gửi sang ngân hàng, đối tác, WMS, hóa đơn điện tử hoặc đích khác | Tra cứu trạng thái bên ngoài và đối chiếu trước khi retry, đảo hoặc nhập lại |

Không gộp các nhóm này vào một file “delta” rồi nạp lại mà không phân loại. Một giao dịch có thể đã được ghi ở hệ thống đích, đã thực hiện ở đối tác nhưng chưa nhận phản hồi, hoặc mới chỉ được ghi vào sổ ngoại tuyến. Cách xử lý của từng trạng thái khác nhau.

### 1.2. Rollback kỹ thuật và đảo giao dịch nghiệp vụ

- **Rollback kỹ thuật:** khôi phục hệ thống hoặc dữ liệu về điểm phục hồi được phê duyệt.
- **Business reversal:** tạo chứng từ đảo, credit memo, hủy hoặc điều chỉnh theo quy trình nghiệp vụ.
- **Replay/re-entry:** ghi nhận một giao dịch chưa được xử lý trên hệ thống được chọn.
- **Reconciliation:** xác minh các hệ thống và sổ chi tiết cùng phản ánh một kết quả.

Không dùng khôi phục database để thay cho việc đảo một giao dịch đã xảy ra ở ngân hàng hoặc đối tác. Khôi phục database nội bộ không thể thu hồi một khoản tiền đã bị ngân hàng ghi nợ, một kiện hàng đã giao hoặc một hóa đơn đã phát hành ra ngoài.

## 2. Các mốc và thuật ngữ phải thống nhất

### 2.1. Cutoff và freeze

- **Cutoff time:** thời điểm chốt dữ liệu nguồn. Giao dịch đã được ghi nhận trước cutoff thuộc snapshot theo quy tắc đã duyệt.
- **Freeze window:** khoảng thời gian hạn chế hoặc dừng giao dịch để chụp số dư, chuyển dữ liệu và xác minh.
- **Offline transaction:** giao dịch phát sinh trong thời gian hệ thống không mở cho người dùng, được ghi vào biểu mẫu hoặc sổ kiểm soát ngoại tuyến.
- **Delta transaction:** giao dịch phát sinh sau cutoff cần được xử lý riêng so với dữ liệu snapshot.
- **Selected system:** hệ thống được ban chỉ đạo chọn để tiếp tục ghi nhận sau quyết định GO hoặc rollback.
- **Reopen time:** thời điểm hệ thống được phép nhận giao dịch trở lại.

Một giao dịch phát sinh sau cutoff không được thêm ngược vào snapshot 20:00. Nó được quản lý như delta/offline transaction và nhập sau khi đã xác định hệ thống được chọn.

### 2.2. System of record

Tại mỗi thời điểm phải xác định hệ thống nào là nguồn ghi nhận có thẩm quyền:
- Trước freeze: hệ thống nguồn.
- Trong freeze: sổ ngoại tuyến hoặc quy trình dự phòng đã phê duyệt.
- Sau GO: hệ thống đích.
- Sau rollback: hệ thống nguồn đã khôi phục và được xác minh.

Không cho phép cả nguồn và đích cùng nhận giao dịch ghi trong lúc chưa xác định trạng thái cutover. Nếu cả hai cùng nhận một đơn, khoản thu hoặc phiếu xuất, việc hợp nhất sau đó có thể tạo duplicate hoặc sai thứ tự.

### 2.3. Exactly-once business effect

Mạng và tích hợp có thể gửi lại một message nhiều lần. Mục tiêu kiểm soát là một giao dịch chỉ tạo **một hiệu ứng nghiệp vụ** trên hệ thống được chọn:
- Một đơn bán.
- Một phiếu xuất.
- Một khoản thu.
- Một bút toán thanh toán.
- Một lần giảm tồn.
- Một open item.

Dùng business key/reference ổn định, kiểm tra trước khi replay và đối soát sau khi nhập. Không chỉ dựa vào message ID vì lần gửi lại có thể có message ID mới nhưng cùng một giao dịch nghiệp vụ.

## 3. Bộ dữ liệu và mốc chốt của tình huống CD-09

Tình huống thực hành dùng công ty CT09, đơn vị VND, giờ Việt Nam. Nguồn được chốt lúc **20:00 ngày 30/09/2026**. Đích là môi trường thử có thể đặt lại. Các số tiền dưới đây tính bằng triệu đồng, trừ khi ghi rõ khác.

Hai phương án chuyển đổi có công cụ và nhật ký riêng. Không nạp lại bằng Migration Cockpit vào hệ thống vừa chuyển đổi. Mỗi phương án phải dùng đúng công cụ, quy trình reset/đảo và run log đã được phê duyệt cho phương án đó.

### 3.1. Danh mục đối tượng nguồn và khóa đích đúng

| Khóa nguồn | Khóa đích đúng | Loại | Giá trị | Dữ kiện |
|---|---|---|---:|---|
| AR-01 | BP-A | Phải thu | 80 | Khách A-09, hạn 25/09, đã quá hạn |
| AR-02 | BP-B | Phải thu | 50 | Khách B-09, hạn 12/10, chưa đến hạn |
| AP-01 | BP-C | Phải trả | 70 | Chưa thanh toán |
| ST-01 | PL1/K01/M01/L01 | Tồn kho | 60 | 100 chiếc × 600.000 đồng |
| FA-01 | TS-01 | Tài sản | 90 | Nguyên giá 120, hao mòn lũy kế 30 |
| BK-01 | NH-01 | Tiền gửi | 40 | Số dư đã đối chiếu sao kê |

### 3.2. Bảng cân đối thử tại cutoff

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

Lưu ý hai quy tắc tránh ghi trùng:
1. Giá trị tài sản FA-01 là giá trị còn lại 90, được tính từ nguyên giá 120 trừ hao mòn 30. Bảng nguồn đã thể hiện nguyên giá và hao mòn trong sổ cái. Không ghi thêm 90 vào GL như một số dư tài sản mới.
2. Nếu nạp open item AR/AP đã tự tạo số dư tài khoản đối chiếu, không nạp thêm số dư tổng tương ứng vào GL lần thứ hai. Phải xác định rõ phương pháp chuyển số dư subledger và control account trước khi chạy.

Giá trị tồn 60 là giá trị tiền của 100 chiếc × 600.000 đồng, không phải số lượng 60 chiếc. Trong bài này, quantity là 100 chiếc, inventory value là 60 triệu đồng.

## 4. Tổ chức cửa sổ cutover và đóng băng giao dịch

### 4.1. Timeline của CD-09

| Thời gian | Công việc | Kết quả/bằng chứng |
|---|---|---|
| 20:00–20:30 | Khóa giao dịch, dừng tác vụ và giao diện, chụp số dư nguồn, xác nhận bản phục hồi | Freeze log, source snapshot, batch/interface stop, recovery confirmation |
| 20:30–21:40 | Chuẩn hóa khóa, nạp dữ liệu chủ, số dư và khoản mở theo thứ tự phụ thuộc | Run log, mapping version, reject report |
| 21:40–22:10 | Đối chiếu lượt R1 và phát hiện hai khóa khách hàng bị hoán đổi | Reconciliation report và exception log |
| 22:10 | Ước lượng sửa và chạy R2 mất 40 phút; kiểm chứng lại mất 20 phút | Estimate, owner và quyết định tiếp tục/rollback |
| 22:45 | Hạn cuối bắt đầu rollback để giữ đủ cửa sổ phục hồi | Decision record và rollback start log |
| 00:00 ngày 01/10 | Hạn đưa hệ thống đã xác minh trở lại phục vụ | Service restoration evidence |

### 4.2. Việc phải hoàn tất trước khi freeze

- Chốt phạm vi module, pháp nhân, kho và đối tác.
- Xác nhận giao dịch nào phải hoàn tất trước cutoff.
- Xác định giao dịch đang dở và cách xử lý.
- Đồng bộ thời gian giữa nguồn, đích, middleware và đối tác.
- Dừng hoặc lên lịch các batch có thể làm thay đổi số dư.
- Xác định owner có quyền cho phép freeze.
- Chuẩn bị sổ ghi giao dịch ngoại tuyến và mã tham chiếu.
- Kiểm tra backup/restore và đường rollback.
- Ghi baseline số dư và trạng thái queue/interface.
- Thông báo người dùng, kho, bán hàng, tài chính và đối tác liên quan.

### 4.3. Việc phải kiểm soát trong freeze

- Không để người dùng tự ghi giao dịch trên nguồn sau cutoff.
- Không mở ghi trên đích trước khi có quyết định cho phép.
- Các giao dịch khẩn cấp phải được ghi vào sổ ngoại tuyến có mã duy nhất.
- Mọi message đến muộn phải được đưa vào hàng chờ kiểm tra.
- Không để batch tự chạy ngoài kế hoạch.
- Ghi rõ giao dịch nào đã gửi ra ngoài và trạng thái đối tác.
- Không sửa snapshot nguồn sau khi đã xác nhận.
- Nếu cần ngoại lệ, phải có owner và người phê duyệt.

## 5. Vì sao phải đối soát theo đối tượng, không chỉ tổng số?

### 5.1. Lỗi hoán đổi hai khách hàng trong lượt R1

Ở lượt R1, bước chuẩn hóa sai đã rút hai mã khách A-09 và B-09 thành cùng khóa 09. Bảng ánh xạ được sửa tay nhưng ghép nhầm:
- AR-01 của khách A-09 sang BP-B.
- AR-02 của khách B-09 sang BP-A.

Kết quả đích vẫn có hai khoản phải thu và tổng AR vẫn là 130. Bảng cân đối thử vẫn cân. Nhưng phân bổ theo đối tác sai.

| Khoản | Nguồn đúng | R1 tại đích | Sai lệch đích trừ nguồn |
|---|---:|---:|---:|
| BP-A / AR-01 | 80 | 50 | -30 |
| BP-B / AR-02 | 50 | 80 | +30 |
| Tổng AR | 130 | 130 | 0 |

### 5.2. Sai lệch không chỉ là số tiền

AR-01 thuộc khách A-09, hạn 25/09 và đã quá hạn. AR-02 thuộc khách B-09, hạn 12/10 và chưa đến hạn. Khi hoán đổi:
- Khoản quá hạn 80 bị gắn nhầm sang BP-B.
- Khoản chưa đến hạn 50 bị gắn nhầm sang BP-A.
- Báo cáo aging theo đối tác sai.
- Nhân viên thu hồi nợ có thể gọi nhầm khách.
- Dunning, credit exposure và quyết định bán chịu có thể sai.
- Đối chiếu xác nhận công nợ với khách hàng sẽ không khớp.

Vì vậy, tổng AR 130 khớp không phải bằng chứng dữ liệu đúng. Phải kiểm tra tối thiểu theo khóa nguồn, khóa đích, đối tác, chứng từ, hạn thanh toán và giá trị.

### 5.3. Đối soát đúng cho từng khoản

| Trường | AR-01 | AR-02 |
|---|---|---|
| Khóa nguồn | AR-01 | AR-02 |
| Đối tác nguồn | A-09 | B-09 |
| Khóa đích đúng | BP-A | BP-B |
| Giá trị | 80 | 50 |
| Due date | 25/09 | 12/10 |
| Trạng thái tại cutoff | Quá hạn | Chưa đến hạn |
| Điều kiện đạt | Đúng BP-A, 80, đúng due date | Đúng BP-B, 50, đúng due date |

Không cho phép lệch khóa, số lượng hoặc tiền trên bất kỳ khoản mở nào trong bài thử.

## 6. Quyết định xử lý lượt R1

### 6.1. Không ký nhận R1

Khi phát hiện hoán đổi:
- Đánh dấu hai dòng sai và liên kết với AR-01/AR-02.
- Giữ nguyên nhật ký R1.
- Lưu bảng mapping đã dùng, người sửa tay, thời điểm và kết quả tải.
- Ghi variance BP-A -30 và BP-B +30.
- Không ký số liệu R1.
- Không xóa dấu vết hoặc sửa trực tiếp kết quả đã chạy để làm cho báo cáo khớp.

Chủ nghiệp vụ không ký số liệu R1 vì khoản mở đã gắn sai khách hàng, dù tổng AR và bảng cân đối thử vẫn đúng.

### 6.2. Reset hoặc đảo hợp lệ trước R2

Trong môi trường thử có thể đặt lại:
1. Giữ run ID và evidence của R1.
2. Đánh dấu dataset R1 là failed/invalid for acceptance.
3. Dùng thủ tục reset được phê duyệt hoặc chứng từ đảo hợp lệ.
4. Xác nhận các dòng AR-01 và AR-02 của R1 không còn tác động vào số dư hiện hành.
5. Kiểm tra không có open item trùng.
6. Sửa mapping bằng khóa đầy đủ và duy nhất.
7. Ghi version mapping mới.
8. Tạo run ID R2 mới.

Không xóa run log R1. Reset dữ liệu thử không đồng nghĩa xóa lịch sử kiểm thử.

### 6.3. Không nạp chồng bằng công cụ khác

Mỗi phương án có công cụ và nhật ký riêng. Không dùng Migration Cockpit để nạp lại dữ liệu vào hệ thống đã chuyển đổi. Nếu cần chạy lại trong môi trường thử:
- Dùng đúng phương án reset/reversal đã chọn.
- Xác nhận baseline sạch.
- Chạy đúng công cụ thuộc phương án đó.
- Ghi run ID mới và tham chiếu run R1.
- Đối chiếu số dòng trước/sau.
- Không trộn log của hai phương án thành một kết quả duy nhất.

Mục tiêu là có thể giải thích dữ liệu nào thuộc lượt nào và chứng minh R2 không chứa dấu vết nghiệp vụ trùng từ R1.

## 7. Chạy R2 và kiểm tra tính duy nhất

### 7.1. Mapping đúng

R2 phải dùng:
- AR-01 → BP-A.
- AR-02 → BP-B.
- AP-01 → BP-C.
- ST-01 → PL1/K01/M01/L01.
- FA-01 → TS-01.
- BK-01 → NH-01.

### 7.2. Kết quả mong đợi R2

| Đối tượng | Expected result |
|---|---|
| BP-A | Một open item AR-01, giá trị 80, due date 25/09 |
| BP-B | Một open item AR-02, giá trị 50, due date 12/10 |
| BP-C | Một open item AP-01, giá trị 70 |
| PL1/K01/M01/L01 | 100 chiếc, giá trị 60 |
| TS-01 | Nguyên giá 120, hao mòn 30, giá trị còn lại 90 |
| NH-01 | Số dư 40 |
| Tổng AR | 130 |
| Tổng AP | 70 |
| Trial balance | Nợ 350, Có 350 |

Mỗi khóa nguồn chỉ có một dòng đích hợp lệ trong R2. Nếu cùng đầu vào được chạy lại ngoài chủ đích, hệ thống phải chặn duplicate hoặc tạo trạng thái kiểm soát để không ghi thêm một khoản mở.

### 7.3. Kiểm tra rerun

- Chạy lại cùng đầu vào không tạo thêm open item.
- AR-01 vẫn chỉ có một dòng ở BP-A.
- AR-02 vẫn chỉ có một dòng ở BP-B.
- Tổng AR vẫn 130 và chi tiết vẫn đúng.
- Due date không bị đổi hoặc mất.
- Số dư GL không tăng lần thứ hai.
- Mapping version và run ID được ghi.
- R1 vẫn truy xuất được như một lượt lỗi đã được xử lý.

Không kết luận idempotency chỉ từ việc tổng số không đổi. Cần kiểm tra record count và từng business key.

## 8. Nhánh thử thiếu trường bắt buộc của BP-B

Đây là nhánh thử riêng trong môi trường có thể reset, không thay thế dữ liệu R2 đúng.

### 8.1. Kịch bản

- Bỏ trường bắt buộc của BP-B trong dữ liệu master.
- Thực hiện tải đối tượng BP-B.
- AR-02 tham chiếu BP-B.
- Quan sát thứ tự xử lý và trạng thái các đối tượng phụ thuộc.

### 8.2. Expected result

1. BP-B bị từ chối với mã lỗi/validation rõ ràng.
2. Không tạo BP-B ở trạng thái hoạt động thiếu trường.
3. AR-02 không được nạp như một khoản mở hợp lệ khi BP-B chưa tồn tại hoặc chưa đạt điều kiện.
4. AR-02 được giữ ở trạng thái reject/quarantine/dependency pending theo thiết kế.
5. Không tự ánh xạ AR-02 sang BP-A hoặc một BP tạm để vượt validation.
6. Sửa trường bắt buộc của BP-B bằng nguồn dữ liệu được xác minh.
7. Nạp BP-B thành công.
8. Nạp lại riêng AR-02 sau khi dependency đã sẵn sàng.
9. Xác minh chỉ có một AR-02 tại BP-B với giá trị 50 và due date 12/10.
10. Lưu reject report, lần sửa, run ID và kết quả tải lại.

### 8.3. Thứ tự tải lại

Thứ tự đúng là master data phụ thuộc trước, khoản mở phụ thuộc sau:
- Xác minh và tạo BP-B.
- Kiểm tra BP-B có trạng thái hợp lệ và đúng khóa.
- Nạp AR-02 tham chiếu BP-B.
- Đối chiếu AR-02 theo đối tác, chứng từ, due date và giá trị.
- Xác minh GL/control account không bị ghi hai lần.

Không chạy lại cả batch nếu chỉ một đối tượng bị từ chối, trừ khi công cụ và quy trình đã định nghĩa batch restart an toàn. Nếu chạy lại cả batch, phải chứng minh các record đã thành công được nhận diện và không tạo duplicate.

## 9. Xử lý giao dịch mới phát sinh sau cutoff

### 9.1. Sổ đăng ký giao dịch phát sinh

Mọi giao dịch mới phát sinh trong freeze window phải có một dòng transaction register. Các trường tối thiểu:

| Trường | Ý nghĩa |
|---|---|
| Offline/Business ID | Mã duy nhất của giao dịch |
| Source reference | Mã từ đơn vị hoặc hệ thống phát sinh |
| Created timestamp | Thời điểm phát sinh và timezone |
| Business effective date | Ngày nghiệp vụ có hiệu lực |
| Process/type | Đơn bán, đơn mua, receipt, shipment, payment… |
| Customer/supplier/object | Đối tượng liên quan |
| Amount/quantity | Giá trị/số lượng nếu có |
| Origin channel | Ngoại tuyến, điện thoại, file, portal… |
| External side effect | Đã gửi/đã thực hiện ở đối tác chưa |
| Current status | Chưa nhập, đã nhập, đã gửi, chưa rõ, đã hủy… |
| Selected system | Nguồn hay đích sau quyết định |
| Target document ID | Mã chứng từ sau khi nhập |
| Disposition | Re-enter, replay, hold, reverse, reconcile, cancel |
| Owner/approver | Người chịu trách nhiệm và phê duyệt |
| Evidence | Form, log, xác nhận và đối soát |

Không tự tạo giá trị hoặc ngày chứng từ nếu chưa có dữ kiện. Giao dịch chưa đủ thông tin phải giữ ở trạng thái chờ bổ sung, không đoán để nhập.

### 9.2. Phân loại theo trạng thái

| Trạng thái tại thời điểm quyết định | Cách xử lý |
|---|---|
| Đã nằm trong snapshot cutoff | Không nhập lại như giao dịch mới |
| Chỉ có trong sổ ngoại tuyến | Nhập một lần vào hệ thống được chọn sau khi mở |
| Đã post trên đích nhưng rollback đích | Ghi nhận delta; xác định đã có side effect ngoài chưa; đảo hợp lệ hoặc nhập lại trên nguồn theo disposition |
| Đã gửi sang đối tác, chưa rõ kết quả | Tra cứu theo business key trước khi retry |
| Đối tác đã thực hiện | Không gửi lại; ghi nhận kết quả và đối chiếu với hệ thống được chọn |
| Đã post trên nguồn sau cutoff do ngoại lệ | Không mặc định đã thuộc snapshot; xác minh snapshot và xử lý delta |
| Đã hủy hợp lệ | Giữ audit và trạng thái hủy; không nhập lại giao dịch đã hủy |

### 9.3. Quy trình xử lý từng giao dịch

1. Ghi nhận mã giao dịch duy nhất và thời điểm.
2. Kiểm tra giao dịch có thuộc snapshot cutoff hay không.
3. Tra cứu cả nguồn, đích và đối tác theo business key.
4. Xác định đã tạo chứng từ, đã commit hoặc đã có side effect chưa.
5. Ban cutover chọn hệ thống tiếp tục ghi nhận.
6. Phê duyệt disposition cho giao dịch.
7. Nhập/replay/đảo đúng một lần theo quy trình.
8. Ghi target document ID hoặc reversal reference.
9. Đối chiếu số lượng, giá trị, trạng thái và quan hệ chứng từ.
10. Đánh dấu register đã hoàn tất và người kiểm tra xác nhận.

## 10. Giao dịch OFF-09 trong tình huống CD-09

OFF-09 phát sinh lúc **21:55 ngày 30/09/2026**, trong cửa sổ cutover. Đây là giao dịch ngoại tuyến và không nằm trong snapshot nguồn lúc 20:00.

### 10.1. Expected result

- Ghi OFF-09 vào transaction register với thời điểm 21:55.
- Giữ nguyên mã OFF-09 và thông tin nghiệp vụ gốc.
- Không cộng OFF-09 vào ảnh chốt số dư nguồn lúc 20:00.
- Không tự ghi đồng thời vào nguồn và đích.
- Chờ quyết định hệ thống được chọn.
- Sau khi mở giao dịch, nhập OFF-09 đúng một lần trên hệ thống được chọn.
- Lưu mã chứng từ đích/nguồn được tạo và liên kết về OFF-09.
- Kiểm tra register không còn trạng thái pending và không có chứng từ trùng ở hệ thống còn lại.

### 10.2. Nếu quyết định GO

- Hệ thống đích được xác minh và chọn làm system of record.
- Kiểm tra OFF-09 chưa được tạo trong đích.
- Người có quyền nhập giao dịch trên đích một lần.
- Ghi document ID, user, timestamp và kết quả.
- Đối chiếu với sổ OFF-09.
- Không nhập OFF-09 lại vào nguồn đã ngừng ghi.

### 10.3. Nếu quyết định rollback

- Hệ thống nguồn được khôi phục và xác minh.
- Kiểm tra OFF-09 chưa được tạo trên nguồn.
- Người có quyền nhập OFF-09 vào nguồn một lần sau khi mở giao dịch.
- Ghi document ID, user, timestamp và kết quả.
- Nếu đích đã từng nhận OFF-09, phải xử lý bản ghi đích theo disposition và giữ audit; không để hai hệ thống cùng coi đó là giao dịch đang hoạt động.
- Đối chiếu register với nguồn sau khi mở.

OFF-09 không được đưa ngược vào snapshot 20:00. Nó là giao dịch phát sinh sau cutoff và được xử lý sau quyết định trên hệ thống được chọn.

## 11. Tính hạn cuối phải bắt đầu rollback

### 11.1. Thời gian cần thiết

Theo CD-09:
- Khôi phục: 45 phút.
- Xác minh sau khôi phục: 15 phút.
- Khoảng dự phòng: 15 phút.
- Tổng cửa sổ cần giữ: 75 phút.

Hạn đưa hệ thống đã xác minh trở lại phục vụ là 00:00 ngày 01/10/2026.

\[
T_{\text{rollback latest start}}
=00{:}00-45-15-15
=22{:}45
\]

Nếu bắt đầu rollback lúc 22:45:
- 22:45–23:30: khôi phục 45 phút.
- 23:30–23:45: xác minh 15 phút.
- 23:45–00:00: giữ 15 phút dự phòng.

Không dùng toàn bộ khoảng dự phòng làm thời gian sửa lỗi. Khoảng này dành cho biến động thực tế trong restore/validation và các bước bắt buộc.

### 11.2. So sánh với phương án tiếp tục R2

Lúc 22:10, ước lượng:
- Sửa và chạy R2: 40 phút.
- Kiểm chứng: 20 phút.
- Kết quả dự kiến: 23:10.

23:10 muộn hơn hạn cuối bắt đầu rollback 22:45. Nếu tiếp tục đến 23:10 rồi mới quyết định rollback, thời gian còn lại đến 00:00 chỉ 50 phút, không đủ 75 phút theo kế hoạch.

Do đó, quyết định không thể chỉ dựa trên xác suất R2 chạy đúng. Phải tính cả khả năng rollback nếu R2 tiếp tục thất bại.

### 11.3. Quyết định của CD-09

- R1 có lỗi hoán đổi khóa khách hàng.
- Chủ nghiệp vụ không ký số liệu R1.
- Trưởng vận hành báo không còn đủ cửa sổ dự phòng nếu tiếp tục theo ước lượng 23:10.
- Ban chỉ đạo quyết định hoãn cutover.
- Bắt đầu rollback trước hoặc tại 22:45.
- Không chờ đến 23:10 mới quyết định.

Đây là quyết định NO-GO có căn cứ thời gian, chất lượng dữ liệu và quyền ký. Không được mở giao dịch chỉ vì tổng AR bằng 130 và bảng cân đối thử cân.

### 11.4. Diễn tập độc lập lần tiếp theo

Trong lần diễn tập độc lập tiếp theo:
- R2 đúng khóa.
- Thử giao dịch hoàn tất trước 22:35.
- Đây là một run mới với dữ liệu và nhật ký riêng.
- Chỉ phê duyệt khi tất cả điều kiện sau được xác nhận:
  - Số dư và khoản mở khớp theo đối tác/chứng từ.
  - Phân quyền và SoD đúng.
  - Kết nối và giao diện hoạt động.
  - Khả năng phục hồi/rollback được xác nhận.
  - Nhân sự trực và owner sẵn sàng.
- R2 đúng khóa là điều kiện cần, không tự động là điều kiện đủ để GO.

## 12. Quy trình rollback có kiểm soát

### 12.1. Trước khi khôi phục

1. Ban chỉ đạo ghi quyết định NO-GO/rollback và thời điểm.
2. Trưởng vận hành chỉ huy dừng ghi trên đích.
3. Dừng batch, scheduler, interface và outbound connector có thể tạo side effect.
4. Chụp trạng thái cuối của đích, queue, file và transaction register.
5. Ghi giao dịch nào đã commit, đã gửi ra ngoài hoặc chưa rõ.
6. Xác nhận phương án khôi phục và điểm restore.
7. Kiểm tra nguồn có thể khôi phục trong cửa sổ thời gian.
8. Thông báo người dùng không ghi giao dịch trong khi restore.

### 12.2. Khôi phục hệ thống đã chọn

1. Dùng runbook và công cụ thuộc phương án rollback đã phê duyệt.
2. Khôi phục hệ thống nguồn/điểm phục hồi đã xác định.
3. Ghi timestamp bắt đầu và kết thúc từng bước.
4. Kiểm tra database, ứng dụng, identity và kết nối.
5. Xác minh baseline nguồn tại cutoff.
6. Kiểm tra các batch/interface không tự chạy lại ngoài kế hoạch.
7. Chỉ mở quyền ghi khi trưởng vận hành và owner kỹ thuật xác nhận.

Không dùng một công cụ nạp dữ liệu của phương án khác để “bù” các record còn thiếu. Không nạp lại bằng Migration Cockpit vào hệ thống đã chuyển đổi. Nếu phải chạy lại phương án chuyển đổi trong môi trường thử, dùng công cụ và run log riêng, sau reset hoặc đảo hợp lệ.

### 12.3. Đối soát delta sau khôi phục

- So sổ OFF-09 với giao dịch đã nhập.
- So danh sách giao dịch phát sinh sau cutoff.
- So trạng thái payment, e-invoice, shipment và message bên ngoài.
- Tra cứu giao dịch không rõ trạng thái theo business key.
- Đánh dấu giao dịch đã thực hiện, chưa thực hiện, cần replay hoặc cần reversal.
- Xác minh không có giao dịch duplicate.
- Đối chiếu AR/AP, inventory, bank và GL sau khi delta được xử lý.
- Lưu người nhập, người kiểm tra và thời điểm.

### 12.4. Mở giao dịch lại

Chỉ mở giao dịch khi:
- Hệ thống đã khôi phục và smoke test đạt.
- Số dư nguồn tại cutoff khớp.
- Giao dịch delta đã có disposition.
- OFF-09 được nhập đúng một lần nếu thuộc nhánh này.
- Batch/interface được bật theo thứ tự.
- User/role đúng.
- Chủ nghiệp vụ và trưởng vận hành xác nhận dịch vụ có thể hoạt động.
- Ban chỉ đạo hoặc người được ủy quyền phê duyệt mở.

## 13. Đối soát tài chính và tài sản sau rollback/R2

### 13.1. Phải thu theo khách hàng

| Chỉ tiêu | Expected tại cutoff |
|---|---:|
| BP-A / AR-01 | 80 |
| BP-B / AR-02 | 50 |
| Tổng AR | 130 |

R1 có tổng 130 nhưng sai BP. R2 phải đúng từng dòng và hạn thanh toán. Trong bản sao sau R2, thử thu 20 triệu cho AR-01:
- AR-01 ban đầu 80.
- Thu 20.
- Còn 60 tại BP-A.
- BP-B vẫn 50.
- Tổng AR còn 110 trong bản sao thử.
- Tiền gửi tăng từ 40 lên 60.

Giao dịch thu 20 triệu này chỉ thuộc bản sao thử sau R2. Loại nó khỏi biên bản số dư tại cutoff 20:00. Không dùng số dư sau giao dịch thử để thay thế snapshot nguồn.

### 13.2. Phải trả

- AP-01 → BP-C.
- Giá trị 70.
- Trạng thái chưa thanh toán.
- Không tạo hai open item.
- Không cộng thêm số dư GL control account nếu open item load đã tạo số dư đối chiếu.

### 13.3. Tồn kho

- ST-01 → PL1/K01/M01/L01.
- Số lượng 100 chiếc.
- Giá trị 60 triệu đồng.
- Đối chiếu theo item, kho, vị trí, lot và đơn vị.
- Không chỉ so tổng giá trị kho nếu mapping location hoặc item sai.

### 13.4. Tài sản cố định

- FA-01 → TS-01.
- Nguyên giá: 120.
- Hao mòn lũy kế: 30.
- Giá trị còn lại: 90.

Không ghi thêm 90 vào GL khi nguyên giá và hao mòn đã được thể hiện. Đối chiếu asset subledger với GL để tránh duplicate.

### 13.5. Tiền gửi

- BK-01 → NH-01.
- Số dư 40.
- Đã đối chiếu sao kê tại cutoff.
- Giao dịch thu 20 triệu trong bản sao thử làm số dư lên 60, nhưng không thay đổi snapshot cutoff.

## 14. Bảng kiểm soát quyết định GO/NO-GO/ROLLBACK

| Cổng quyết định | Điều kiện GO | Điều kiện NO-GO/rollback |
|---|---|---|
| Data mapping | Từng khóa nguồn sang đúng khóa đích | Hoán đổi khóa, thiếu đối tượng hoặc sai quan hệ |
| Open item | Đúng đối tác, chứng từ, due date và amount | Chỉ tổng đúng nhưng chi tiết sai |
| Inventory | Đúng item/location/lot/quantity/value | Lệch lượng, vị trí hoặc giá trị |
| Fixed asset | Gross, accumulated depreciation và NBV đúng | Ghi trùng NBV hoặc sai cấu phần |
| GL | Trial balance cân và control accounts khớp subledger | Chỉ cân tổng, subledger sai |
| Access | Role/SoD và phạm vi tổ chức được kiểm tra | User sai quyền hoặc chưa có evidence |
| Integration | Interface/queue và đối tác được xác nhận | Message không rõ trạng thái hoặc duplicate |
| Recovery | Có đủ cửa sổ rollback và điểm phục hồi hợp lệ | Không còn đủ thời gian hoặc restore chưa xác nhận |
| Staffing | Owner và đội trực sẵn sàng | Thiếu người ký/kiểm tra/vận hành |
| Business sign-off | Chủ nghiệp vụ ký số liệu đúng | Owner từ chối ký hoặc ngoại lệ chưa được chấp nhận |

Không cho phép một chỉ số tổng hợp che điều kiện bắt buộc. Ví dụ trial balance cân không bù được sai BP-A/BP-B.

## 15. Vai trò và quyền quyết định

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

## 16. Hồ sơ cần lưu sau quyết định

Phải phân biệt ba loại hồ sơ:

### 16.1. Nhật ký kỹ thuật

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

### 16.2. Xác nhận nghiệp vụ

- Source snapshot tại cutoff.
- AR/AP theo đối tác và chứng từ.
- Due date/aging.
- Inventory theo item/location/lot.
- Fixed asset gross/accumulated depreciation/NBV.
- Bank balance và statement.
- GL/subledger reconciliation.
- OFF-09 disposition và document reference.
- Chữ ký của trưởng tài chính, trưởng kho và trưởng vận hành.

### 16.3. Biên bản quyết định dự án

- Thời điểm decision gate.
- Kết quả R1/R2 và sai lệch.
- RTO/rollback window và thời điểm cuối.
- Ý kiến của trưởng vận hành.
- Tình trạng chữ ký chủ nghiệp vụ.
- Quyết định GO/NO-GO/hoãn/rollback.
- Người có thẩm quyền quyết định.
- Điều kiện của lần diễn tập tiếp theo.
- Hành động, owner và deadline.

Biên bản quyết định không thay thế log kỹ thuật. Log kỹ thuật cũng không thay thế xác nhận nghiệp vụ.

## 17. Theo dõi sau khi mở lại hệ thống

Trong giai đoạn đầu sau reopen:
- Theo dõi giao dịch OFF-09 và các delta khác.
- Đối chiếu transaction register với chứng từ trên hệ thống được chọn.
- Kiểm tra batch và interface theo thứ tự.
- Giám sát message retry, dead-letter và duplicate.
- Kiểm tra số dư AR/AP, tồn kho, tiền và GL.
- Kiểm tra quyền và audit.
- Theo dõi các giao dịch bị treo hoặc chưa rõ trạng thái.
- Xác nhận báo cáo và dashboard hiển thị đúng cutoff.
- Ghi incident và escalation nếu phát sinh chênh lệch.
- Chỉ đóng cutover khi owner xác nhận các giao dịch tồn đọng đã được xử lý.

Không dừng theo dõi ngay sau khi màn hình login hoạt động. Cần một giai đoạn hypercare với tần suất đối soát và người chịu trách nhiệm rõ ràng.

## 18. Bài tập thực hành: quyết định rollback và xử lý OFF-09

### Đề bài

Công ty CT09 dùng VND, giờ Việt Nam. Nguồn chốt lúc 20:00 ngày 30/09/2026. Các số tính bằng triệu đồng.

| Khóa nguồn | Khóa đích đúng | Loại | Giá trị | Dữ kiện |
|---|---|---|---:|---|
| AR-01 | BP-A | Phải thu | 80 | A-09, hạn 25/09, quá hạn |
| AR-02 | BP-B | Phải thu | 50 | B-09, hạn 12/10, chưa đến hạn |
| AP-01 | BP-C | Phải trả | 70 | Chưa thanh toán |
| ST-01 | PL1/K01/M01/L01 | Tồn kho | 60 | 100 chiếc × 600.000 |
| FA-01 | TS-01 | Tài sản | 90 | Nguyên giá 120, hao mòn 30 |
| BK-01 | NH-01 | Tiền gửi | 40 | Đã đối chiếu sao kê |

Bảng cân đối thử: Nợ gồm AR 130, tồn kho 60, nguyên giá tài sản 120 và tiền 40. Có gồm hao mòn 30, AP 70 và vốn 250. Tổng hai bên 350.

Lượt R1 đã hoán đổi AR-01 và AR-02 giữa BP-A và BP-B. Tổng AR vẫn 130 và trial balance vẫn cân. Chủ nghiệp vụ không ký R1.

Timeline:
- 20:00–20:30: freeze, dừng task/interface, chụp số dư nguồn.
- 20:30–21:40: chuẩn hóa khóa, nạp dữ liệu.
- 21:40–22:10: đối chiếu R1 và phát hiện lỗi.
- 22:10: sửa và chạy R2 ước tính 40 phút; kiểm chứng 20 phút.
- Hạn phục vụ lại: 00:00 ngày 01/10.
- Rollback: restore 45 phút, verify 15 phút, buffer 15 phút.
- Trưởng vận hành báo không còn đủ cửa sổ dự phòng nếu tiếp tục; ban chỉ đạo quyết định hoãn và bắt đầu rollback trước hoặc tại 22:45.
- OFF-09 phát sinh ngoại tuyến lúc 21:55.
- Lần diễn tập độc lập sau đó, R2 đúng khóa và giao dịch hoàn tất trước 22:35; vẫn cần xác nhận số dư, quyền, kết nối, khả năng phục hồi và nhân sự trực.

**Yêu cầu:**

1. Tính chênh lệch AR-01/AR-02 tại R1 theo BP-A và BP-B.
2. Giải thích vì sao tổng AR và trial balance cân vẫn không đủ điều kiện GO.
3. Tính thời điểm cuối phải bắt đầu rollback và thời gian còn lại nếu đợi đến 23:10.
4. Nêu các bước giữ R1, reset/đảo hợp lệ và chuẩn bị R2.
5. Xác định thứ tự xử lý nhánh thiếu trường bắt buộc của BP-B và AR-02.
6. Lập transaction register tối thiểu cho OFF-09 và nêu cách xử lý khi GO hoặc rollback.
7. Tính số dư AR và tiền trong bản sao thử sau khi thu 20 triệu cho AR-01.
8. Nêu bằng chứng và chữ ký cần có trước khi mở giao dịch.
9. Phân biệt nhật ký kỹ thuật, xác nhận nghiệp vụ và biên bản quyết định.

### Tự đối chiếu

**1. Sai lệch R1**

- R1 đưa AR-01 80 sang BP-B và AR-02 50 sang BP-A.
- BP-A tại đích là 50 so với nguồn 80: variance -30.
- BP-B tại đích là 80 so với nguồn 50: variance +30.
- Tổng AR vẫn 130, variance tổng bằng 0.

**2. Vì sao không GO**

- Khóa khách hàng sai.
- Hạn thanh toán và trạng thái aging bị gắn nhầm.
- Báo cáo công nợ và quyết định thu hồi nợ sai.
- Chủ nghiệp vụ không ký.
- Tổng trial balance không chứng minh từng open item đúng.

**3. Hạn rollback**

- Restore 45 + verify 15 + buffer 15 = 75 phút.
- 00:00 trừ 75 phút = 22:45.
- R2 dự kiến hoàn tất xác minh lúc 23:10.
- Nếu đợi 23:10, chỉ còn 50 phút đến 00:00, thiếu 25 phút so với cửa sổ 75 phút.
- Vì vậy quyết định rollback phải bắt đầu trước hoặc tại 22:45.

**4. R1/R2**

- Giữ nguyên run log và evidence R1.
- Đánh dấu hai dòng sai.
- Reset hoặc đảo hợp lệ trong môi trường thử.
- Xác nhận baseline sạch, không có open item trùng.
- Sửa mapping và version.
- Tạo run ID R2.
- Kiểm tra từng khóa và record count.
- Không dùng Migration Cockpit để nạp lại vào hệ thống vừa chuyển đổi.

**5. BP-B bị thiếu trường**

- BP-B bị reject.
- AR-02 phụ thuộc BP-B phải được giữ reject/quarantine/dependency pending.
- Bổ sung trường bắt buộc và xác minh BP-B.
- Nạp BP-B trước.
- Nạp lại riêng AR-02 sau khi BP-B hợp lệ.
- Đối chiếu một AR-02 tại BP-B, giá trị 50, due date 12/10.

**6. OFF-09**

- Created timestamp: 21:55 ngày 30/09/2026, giờ Việt Nam.
- Source/reference: OFF-09.
- Origin: offline.
- Snapshot inclusion: không.
- Status ban đầu: pending selected-system decision.
- Nếu GO: kiểm tra chưa tồn tại ở đích rồi nhập đúng một lần vào đích.
- Nếu rollback: sau khi nguồn khôi phục và được mở, kiểm tra chưa tồn tại ở nguồn rồi nhập đúng một lần vào nguồn.
- Lưu document ID, người nhập, timestamp và trạng thái reconciled.
- Không nhập đồng thời vào cả hai hệ thống.

**7. Thu 20 triệu trong bản sao thử sau R2**

- BP-A/AR-01: 80 − 20 = 60.
- BP-B/AR-02: vẫn 50.
- Tổng AR: 110.
- Tiền gửi NH-01: 40 + 20 = 60.
- Đây là giao dịch thử sau R2, không thuộc snapshot cutoff 20:00.

**8. Bằng chứng và chữ ký**

- Trưởng tài chính: công nợ và GL.
- Trưởng kho: lượng và giá trị tồn.
- Trưởng vận hành: timeline, phục hồi và khả năng hoạt động.
- Ban chỉ đạo: quyết định cuối.
- Lưu run ID, thời điểm, mapping sai/đúng, variance trước/sau, người thực hiện, người kiểm tra và quyết định.

## 19. Checklist nghiệm thu kế hoạch rollback

1. **Cutoff:** thời điểm chốt nguồn và timezone đã được thống nhất?
2. **Freeze:** người dùng, batch và interface đã dừng đúng?
3. **Snapshot:** số dư và điểm phục hồi nguồn có bằng chứng?
4. **System of record:** từng giai đoạn xác định rõ hệ thống được phép ghi?
5. **Offline register:** giao dịch phát sinh có mã duy nhất và owner?
6. **Mapping:** đối soát theo khóa, đối tác, chứng từ, due date và amount?
7. **Control account:** tránh nạp trùng open item và GL?
8. **Fixed asset:** nguyên giá, hao mòn và giá trị còn lại không bị ghi trùng?
9. **R1 history:** lượt lỗi được giữ nguyên log và evidence?
10. **Reset/reversal:** có quy trình hợp lệ và baseline được xác nhận?
11. **Tool separation:** mỗi phương án dùng đúng công cụ và run log; không nạp lại bằng Migration Cockpit vào hệ thống đã chuyển đổi?
12. **Rerun:** R2 có run ID mới, một record cho mỗi source key và không duplicate?
13. **Dependency:** master BP được tải trước open item phụ thuộc?
14. **Deadline:** rollback latest start đã tính đủ restore, verify và buffer?
15. **Decision:** người có thẩm quyền quyết định trước khi mất cửa sổ rollback?
16. **External status:** payment/shipment/e-invoice/message chưa rõ đã được tra cứu trước retry?
17. **OFF-09:** không thuộc snapshot 20:00 và được nhập đúng một lần trên hệ thống được chọn?
18. **Reconciliation:** số dư sau rollback/GO được kiểm tra theo đối tác, chứng từ, kho, tài sản và tài khoản?
19. **Sign-off:** tài chính, kho, vận hành và ban chỉ đạo ký đúng phạm vi?
20. **Hypercare:** transaction register, queue, batch, interface và số dư được theo dõi sau reopen?

## Ghi nhớ

Rollback cutover phải khôi phục trạng thái hệ thống đã chọn và bảo toàn mọi giao dịch phát sinh sau cutoff. Tách dữ liệu snapshot khỏi delta/offline transaction; dùng một system of record tại mỗi thời điểm; kiểm tra trạng thái bên ngoài trước khi retry; đảm bảo mỗi giao dịch chỉ có một hiệu ứng nghiệp vụ. Trong CD-09, R1 hoán đổi AR-01 và AR-02 khiến BP-A lệch -30, BP-B lệch +30 dù tổng AR 130 và trial balance cân. R1 phải được giữ log, reset/đảo hợp lệ và chạy lại bằng R2 với mapping đúng. Hạn cuối bắt đầu rollback là 22:45 vì cần 75 phút trước 00:00; không chờ R2 dự kiến xác minh lúc 23:10. OFF-09 lúc 21:55 không thuộc snapshot 20:00 và chỉ được nhập một lần trên hệ thống được chọn sau khi mở. Chỉ GO khi số dư, quyền, kết nối, khả năng phục hồi, nhân sự và chữ ký nghiệp vụ đều đạt; lưu riêng nhật ký kỹ thuật, xác nhận nghiệp vụ và biên bản quyết định.
