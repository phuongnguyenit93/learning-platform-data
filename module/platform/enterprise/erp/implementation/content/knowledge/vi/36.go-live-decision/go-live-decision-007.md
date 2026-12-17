# Điều kiện trì hoãn cùng tác động tới kế hoạch và dữ liệu

## 1. Mục tiêu và phạm vi

Trong dịch vụ **ERP_IMPLEMENTATION**, doanh nghiệp lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch, thiết kế quy trình đến tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban, nghiệm thu, chuyển đổi hệ thống và hỗ trợ vận hành. Quyết định go-live là điểm kiểm soát quan trọng: hệ thống chỉ được đưa vào phục vụ khi dữ liệu, quy trình, quyền, kết nối, khả năng phục hồi và nhân sự vận hành đã sẵn sàng.

Trì hoãn go-live không đơn thuần là dời lịch triển khai. Quyết định này ảnh hưởng tới lịch dự án, nguồn lực, giao dịch đang mở, dữ liệu phát sinh trong thời gian chờ, kế hoạch hỗ trợ và cam kết với các bên liên quan. Nếu không kiểm soát, một lần hoãn có thể tạo ra hai hệ thống cùng nhận giao dịch, dữ liệu nguồn thay đổi sau snapshot, hoặc các giao dịch ngoại tuyến bị nhập trùng khi mở lại.

Bài học hướng dẫn cách:
- Xác định điều kiện bắt buộc để tiếp tục, trì hoãn hoặc quay lui.
- Đặt mốc quyết định cuối cùng dựa trên thời gian khôi phục và thời hạn phục vụ.
- Đánh giá tác động của việc hoãn tới critical path, nguồn lực và phụ thuộc.
- Bảo toàn snapshot, số dư, open items và nhật ký di chuyển.
- Xử lý lỗi mapping dù tổng số dư hoặc trial balance vẫn cân.
- Tổ chức sửa dữ liệu, reset/reversal hợp lệ và chạy lại migration.
- Kiểm soát giao dịch phát sinh trong thời gian freeze và giao dịch ngoại tuyến.
- Lưu quyết định của dự án, nhật ký kỹ thuật và xác nhận nghiệp vụ riêng biệt.

## 2. Go-live, no-go, postpone và rollback

Các thuật ngữ cần được dùng nhất quán:

| Quyết định | Ý nghĩa | Hành động tiếp theo |
|---|---|---|
| **Go** | Cho phép chuyển sang vận hành theo kế hoạch. | Thực hiện cutover, mở giao dịch và theo dõi hypercare. |
| **No-go** | Không đáp ứng điều kiện để phát hành tại thời điểm quyết định. | Dừng bước chuyển tiếp; đánh giá tiếp tục xử lý hay quay lui. |
| **Postpone** | Hoãn cửa sổ go-live và lập lịch mới. | Bảo toàn dữ liệu, khôi phục trạng thái phục vụ đã chọn, cập nhật kế hoạch. |
| **Rollback** | Thực hiện quy trình kỹ thuật/nghiệp vụ để trở về trạng thái vận hành trước cutover. | Khôi phục, xác minh và mở lại hệ thống được chọn. |
| **Conditional go** | Chỉ cho phép tiếp tục khi các điều kiện giới hạn đã được phê duyệt và không vi phạm gate bắt buộc. | Theo dõi điều kiện, owner và thời hạn; không miễn các kiểm soát cốt lõi. |

No-go là quyết định quản trị; rollback là chuỗi hành động có kiểm soát. Có thể quyết định postpone và bắt đầu rollback để đưa hệ thống cũ trở lại phục vụ. Không nên dùng “tiếp tục thêm một chút” như một trạng thái không có mốc kết thúc.

## 3. Điều kiện cần trì hoãn go-live

Một hoặc nhiều điều kiện sau có thể buộc dự án hoãn:

- **Dữ liệu không toàn vẹn:** sai khóa đối tượng, sai đối tác, thiếu hoặc trùng open item, sai quantity/value, lệch số dư hoặc chưa đối soát.
- **Nghiệp vụ trọng yếu chưa đạt:** quy trình order-to-cash, procure-to-pay, record-to-report hoặc kho chưa hoàn thành UAT.
- **Phân quyền và kiểm soát chưa đạt:** SoD vi phạm, user sai phạm vi pháp nhân, quyền duyệt hoặc quyền thanh toán không đúng.
- **Tích hợp chưa ổn định:** message mất, duplicate, trạng thái Unknown chưa xử lý, queue không drain hoặc endpoint chưa xác nhận.
- **Khả năng phục hồi chưa chứng minh:** backup/restore, rollback hoặc RTO/RPO không đáp ứng.
- **Không còn đủ cửa sổ cutover:** thời gian còn lại nhỏ hơn thời gian rollback cộng xác minh và dự phòng.
- **Vận hành chưa sẵn sàng:** thiếu người trực, runbook, escalation, monitoring hoặc hỗ trợ từ đối tác.
- **Điều kiện pháp lý/kiểm soát chưa được phê duyệt:** nghĩa vụ thuế, hóa đơn, lưu trữ, bảo mật hoặc kiểm soát bắt buộc chưa đáp ứng.

Không dùng tỷ lệ test pass tổng để che một lỗi trọng yếu. Một sai lệch mapping làm khoản phải thu thuộc nhầm khách hàng vẫn là lý do no-go dù tổng AR và trial balance cân.

## 4. Phân loại gate và mức độ rủi ro

Trước cutover, lập danh sách gate và xác định loại nào không được miễn:

| Gate | Ví dụ điều kiện | Quyết định khi không đạt |
|---|---|---|
| Data integrity | Khóa, số dư, open item và tồn kho khớp theo đối tượng. | No-go nếu sai dữ liệu trọng yếu. |
| Financial control | Trial balance, AR/AP, cash và inventory reconciliation đạt. | No-go nếu chưa xác minh hoặc sai lệch chưa được chấp nhận hợp lệ. |
| Security/SoD | Quyền và người phê duyệt đúng. | No-go nếu có truy cập trái quyền hoặc xung đột kiểm soát trọng yếu. |
| Integration | Message, queue, duplicate và retry được kiểm soát. | No-go nếu có nguy cơ mất/trùng giao dịch. |
| Recovery | Có restore point, rollback được diễn tập và đủ thời gian. | No-go nếu không thể phục hồi trong cửa sổ cho phép. |
| Operations | Roster, runbook, monitoring và escalation sẵn sàng. | No-go nếu không có năng lực vận hành tối thiểu. |
| Schedule | Cutover và rollback còn nằm trong cửa sổ phục vụ. | No-go nếu mốc quyết định đã qua. |

Mỗi gate cần owner, bằng chứng, thời điểm xác nhận và người có quyền chấp nhận. Các ngưỡng như tolerance tài chính, RTO/RPO và mức lỗi cho phép phải được phê duyệt trước diễn tập; không tự đặt sau khi thấy kết quả.

## 5. Đặt mốc quyết định cuối cùng theo thời gian rollback

Không đợi tới khi hết cửa sổ phục vụ mới quyết định hoãn. Mốc quyết định cuối phải tính ngược từ thời điểm hệ thống cần hoạt động trở lại.

Công thức tham chiếu:

\[
T_{decision}=T_{service\ resume}-(T_{restore}+T_{validation}+T_{buffer})
\]

Trong đó:
- \(T_{service\ resume}\): thời điểm muộn nhất phải mở lại dịch vụ.
- \(T_{restore}\): thời gian khôi phục.
- \(T_{validation}\): thời gian xác minh sau khôi phục.
- \(T_{buffer}\): dự phòng cho sự cố và sai số ước lượng.

Nếu dự kiến còn công việc migration hoặc sửa lỗi sau mốc này, phải so thời gian hoàn tất và xác minh với mốc quyết định. Không chỉ so với giờ go-live trên lịch.

## 6. Tác động của trì hoãn tới kế hoạch dự án

Trì hoãn có thể ảnh hưởng nhiều hơn một ngày cutover:

- Critical path và các milestone phụ thuộc.
- Lịch consultant, key user, đối tác, ngân hàng và nhà cung cấp.
- Cửa sổ dừng hệ thống, đóng kỳ và thời điểm phát hành hóa đơn.
- Kế hoạch đào tạo, hỗ trợ và hypercare.
- Thời điểm chuyển giao trách nhiệm từ dự án sang vận hành.
- Chi phí kéo dài môi trường, license, nhân sự và dịch vụ đối tác.
- Các dự án hoặc release khác dùng chung tài nguyên.
- Kế hoạch kiểm kê, đối chiếu và báo cáo quản trị.

Sau quyết định postpone, Project Manager cần cập nhật critical path, lịch nguồn lực, phụ thuộc, RAID log, milestone, chi phí và kế hoạch truyền thông. Không chỉ sửa ngày go-live trong một bảng lịch. Mỗi công việc bị ảnh hưởng cần owner, ngày mới và điều kiện bắt đầu.

## 7. Tác động của trì hoãn tới dữ liệu

Khi go-live bị hoãn sau khi đã chốt nguồn hoặc bắt đầu tải dữ liệu, cần xác định dữ liệu đang ở trạng thái nào:

1. Dữ liệu nguồn vẫn là bản ghi chính thức.
2. Snapshot đã trích xuất và được đóng dấu thời gian.
3. Dữ liệu đã chuẩn hóa hoặc staging.
4. Dữ liệu đã tải vào môi trường đích.
5. Dữ liệu đã được đối soát và phê duyệt.
6. Giao dịch thử phát sinh sau snapshot.
7. Giao dịch ngoại tuyến hoặc giao dịch trong thời gian freeze.
8. Dữ liệu được tạo sau khi hệ thống cũ hoặc hệ thống mới mở lại.

Mỗi nhóm cần có quy tắc giữ, hủy, đảo, nạp lại hoặc nhập bù. Không trộn giao dịch phát sinh sau snapshot vào biên bản số dư tại thời điểm snapshot. Không nạp chồng dữ liệu lên đích đã có chứng từ nếu chưa reset hoặc đảo hợp lệ.

## 8. Chốt nguồn, freeze và snapshot

Khi bắt đầu cutover:
- Xác định thời điểm freeze và timezone.
- Dừng hoặc kiểm soát giao dịch người dùng.
- Dừng batch, interface, scheduler và tác vụ có thể thay đổi số dư.
- Chụp số dư nguồn, open items, inventory, fixed assets và bank.
- Ghi snapshot ID, thời gian, người thực hiện và phạm vi.
- Xác nhận backup/restore point có thể sử dụng.
- Lập danh sách giao dịch đang xử lý, pending và ngoại tuyến.
- Chỉ tiếp tục sau khi các owner xác nhận dữ liệu nguồn đã chốt.

Snapshot là ảnh chụp tại một thời điểm, không tự cập nhật khi nguồn phát sinh giao dịch mới. Nếu nguồn được mở lại, mọi phát sinh sau snapshot phải được theo dõi như delta hoặc được xử lý theo quyết định chuyển đổi mới.

## 9. Kiểm soát số dư đầu kỳ và tránh ghi nhận trùng

Khi chuyển số dư và open items, cần phân biệt:
- Số dư tài khoản GL.
- Chi tiết open item của AR/AP.
- Số lượng và giá trị tồn kho.
- Nguyên giá và hao mòn lũy kế tài sản.
- Số dư tiền theo tài khoản ngân hàng.
- Tài khoản đối chiếu/reconciliation account.

Nếu open item đã tự tạo số dư vào tài khoản đối chiếu, không nhập thêm số dư tổng tương ứng vào GL. Nếu tài sản có nguyên giá và hao mòn lũy kế, giá trị còn lại là kết quả ròng, không phải một khoản debit bổ sung. Phải ghi rõ phương pháp tải và tài khoản nào được tạo tự động.

Một trial balance cân không chứng minh chi tiết đúng. Cần đối chiếu cả tổng hợp và record-level.

## 10. Đối chiếu theo khóa nghiệp vụ, không chỉ tổng tiền

Các chiều cần đối chiếu tùy miền:

| Miền | Khóa/chiều tối thiểu |
|---|---|
| AR | Customer/Business Partner, invoice, due date, currency, amount, account. |
| AP | Vendor/Business Partner, invoice, due date, currency, amount, account. |
| Inventory | Item, plant, warehouse, location, lot, status, UOM, quantity, value. |
| Fixed assets | Asset ID, class, acquisition cost, accumulated depreciation, net book value. |
| Bank | Bank account, statement reference, value date, currency, balance. |
| GL | Company code, ledger, account, currency, period, debit/credit. |

Sai đối tác, sai due date hoặc sai account là lỗi ngay cả khi tổng amount không đổi. Với open item, khóa nguồn phải ánh xạ duy nhất tới khóa đích và giữ được quan hệ chứng từ.

## 11. Tình huống CD-09: dữ liệu chuyển đổi và mốc thời gian

Bộ thực hành **CD-09 · Diễn tập chuyển đổi và quyết định vận hành** dùng công ty CT09, VND, giờ Việt Nam. Nguồn được chốt lúc 20:00 ngày 30/09/2026. Đích là môi trường thử có thể reset. Các số tiền trong bảng dưới đây tính bằng triệu đồng.

| Khóa nguồn | Khóa đích đúng | Loại | Giá trị | Dữ kiện kiểm tra |
|---|---|---|---:|---|
| AR-01 | BP-A | Phải thu | 80 | Khách A-09, hạn 25/09, đã quá hạn |
| AR-02 | BP-B | Phải thu | 50 | Khách B-09, hạn 12/10, chưa đến hạn |
| AP-01 | BP-C | Phải trả | 70 | Chưa thanh toán |
| ST-01 | PL1/K01/M01/L01 | Tồn kho | 60 | 100 chiếc × 600.000 đồng |
| FA-01 | TS-01 | Tài sản | 90 | Nguyên giá 120, hao mòn lũy kế 30 |
| BK-01 | NH-01 | Tiền gửi | 40 | Số dư đã đối chiếu sao kê |

Dữ liệu này dùng để đánh giá chất lượng chuyển đổi và quyết định go-live. Môi trường thử phải có khả năng reset hoặc đảo giao dịch theo quy trình được duyệt.

## 12. Đối chiếu trial balance của CD-09

Bên Nợ:
- Phải thu: 80 + 50 = 130.
- Tồn kho: 60.
- Nguyên giá tài sản: 120.
- Tiền gửi: 40.
- **Tổng Nợ: 350 triệu đồng.**

Bên Có:
- Hao mòn lũy kế: 30.
- Phải trả: 70.
- Vốn: 250.
- **Tổng Có: 350 triệu đồng.**

Tài sản có giá trị còn lại 90 triệu đồng vì 120 nguyên giá trừ 30 hao mòn. Không ghi thêm 90 vào sổ cái ngoài nguyên giá và hao mòn đã nêu. Nếu chi tiết open item đã tạo số dư tài khoản đối chiếu thì không nhập thêm số dư tổng tương ứng.

Tiêu chí đúng:
- Trial balance cân 350/350.
- AR-01 vẫn là BP-A 80, due date 25/09 và overdue.
- AR-02 vẫn là BP-B 50, due date 12/10 và chưa đến hạn.
- AP-01 là BP-C 70.
- Tồn là 100 chiếc, giá trị 60 triệu, đúng PL1/K01/M01/L01.
- FA-01 là TS-01, nguyên giá 120, hao mòn 30, giá trị còn lại 90.
- BK-01/NH-01 có số dư 40 đã khớp sao kê.

## 13. Lỗi mapping R1: tổng vẫn cân nhưng dữ liệu sai

Ở lượt R1, bước chuẩn hóa rút hai mã khách A-09 và B-09 thành cùng khóa 09. Bảng ánh xạ sửa tay sau đó ghép nhầm:
- AR-01 trị giá 80 sang BP-B thay vì BP-A.
- AR-02 trị giá 50 sang BP-A thay vì BP-B.

Tổng phải thu vẫn là 130 và trial balance vẫn cân. Tuy nhiên, theo quy ước chênh lệch **đích trừ nguồn**:
- BP-A nhận 50 thay vì 80: chênh lệch -30 triệu.
- BP-B nhận 80 thay vì 50: chênh lệch +30 triệu.

Khoản quá hạn của khách A-09 bị gán cho BP-B. Đây là lỗi trọng yếu về định danh, tuổi nợ và trách nhiệm thu hồi. Không được chấp nhận chỉ vì có đủ hai dòng và tổng tiền không thay đổi.

Trong bài thử này, không cho phép lệch khóa, số lượng hoặc tiền trên bất kỳ khoản mở nào. Mọi khóa nguồn phải map đúng một khóa đích; due date, partner, account và amount phải khớp.

## 14. Xử lý lỗi R1 trước khi chạy lại

Khi phát hiện lỗi:
1. Giữ nguyên nhật ký và bằng chứng lượt R1.
2. Đánh dấu hai dòng sai và ghi rõ source key, target key sai/đúng, amount và tác động.
3. Sửa quy tắc chuẩn hóa để A-09 và B-09 không còn va chạm.
4. Sửa bảng mapping AR-01→BP-A và AR-02→BP-B.
5. Đánh giá các miền khác có dùng cùng quy tắc chuẩn hóa.
6. Reset môi trường hoặc thực hiện reversal hợp lệ theo quy trình thử đã duyệt.
7. Xác nhận các dòng sai đã được loại khỏi trạng thái đích trước khi tải lại.
8. Chạy R2 bằng cùng bộ đầu vào đã kiểm soát.
9. Đối chiếu lại tổng hợp và từng open item.
10. Lưu liên kết giữa R1, thay đổi mapping và R2.

Không tải thêm hai dòng đúng lên trên hai dòng sai. Cách đó có thể tạo bốn open item hoặc số dư trùng, khiến đối chiếu tổng thể không còn ý nghĩa. R1 phải được giữ làm bằng chứng lỗi; không xóa lịch sử để làm sạch báo cáo.

## 15. Điều kiện Pass cho lượt R2

Sau khi sửa và reset hợp lệ, R2 phải chứng minh:
- AR-01 được tải đúng một lần sang BP-A, 80 triệu, due date 25/09, overdue.
- AR-02 được tải đúng một lần sang BP-B, 50 triệu, due date 12/10, chưa đến hạn.
- Không có khóa đích trùng hoặc collision.
- Tổng AR là 130 triệu và từng partner khớp.
- AP-01, ST-01, FA-01 và BK-01 không bị thay đổi ngoài phạm vi.
- Trial balance vẫn cân 350/350.
- Không có số dư GL được nhập lặp do open item đã tạo reconciliation balance.
- Tất cả exception đã được xử lý hoặc có quyết định theo governance.

Chỉ ký R2 khi có đối chiếu theo partner, document, due date, account, currency và amount. Tổng tiền cân là điều kiện cần nhưng chưa đủ.

## 16. Nhánh thử độc lập: thiếu trường bắt buộc của BP-B

Tạo một nhánh thử riêng bằng cách bỏ trường bắt buộc của BP-B. Mục tiêu là xác nhận đối tượng không hợp lệ bị từ chối và có thể tải lại sau khi sửa.

Tiêu chí:
- BP-B bị reject với reason code rõ.
- Không tạo BP-B thiếu dữ liệu hoặc một đối tượng đích thay thế không được phê duyệt.
- AR-02 không bị gán nhầm sang BP-A hoặc một partner mặc định.
- Các đối tượng hợp lệ khác được xử lý theo quy tắc atomicity/partial acceptance đã thống nhất.
- Sau khi bổ sung trường, chạy lại đúng đối tượng bị từ chối theo run mới.
- Kết quả cuối chỉ có một AR-02 đúng BP-B, không tạo duplicate.

Đây là nhánh độc lập; reset dữ liệu giữa các lần chạy và không cộng kết quả nhánh này vào lượt R2 chính.

## 17. Giao dịch thử sau R2 và ảnh hưởng số dư

Trong bản sao sau R2, thực hiện thử thu 20 triệu cho AR-01:
- AR-01 tại BP-A giảm từ 80 xuống 60 triệu.
- AR-02 tại BP-B giữ 50 triệu.
- Tiền gửi tăng từ 40 lên 60 triệu.
- Tổng AR còn 110 triệu; tiền gửi 60 triệu.
- Giao dịch thử phải có ID, run ID và bằng chứng phân bổ.

Đây là giao dịch phát sinh sau snapshot. Loại giao dịch thử khỏi biên bản số dư tại 20:00 ngày 30/09/2026. Không sửa số dư snapshot gốc để phản ánh một giao dịch test xảy ra sau đó.

## 18. Tách phương án chuyển đổi, công cụ và nhật ký

Nếu diễn tập so sánh hai phương án hoặc hai công cụ migration:
- Dùng môi trường hoặc bộ dữ liệu reset riêng.
- Mỗi phương án có run ID, log, thời điểm và người thực hiện riêng.
- Ghi rõ công cụ, mapping version và cách xử lý lỗi.
- Không lấy dữ liệu đã nạp từ một phương án làm đầu vào không kiểm soát cho phương án còn lại.
- Không nạp lại bằng Migration Cockpit vào hệ thống vừa được chuyển đổi nếu điều đó có thể tạo thêm chứng từ hoặc số dư trùng.
- Khi cần thử lại, reset hoặc đảo theo thủ tục hợp lệ rồi chạy bằng phương án đã chọn.

Bản ghi quyết định cần nêu phương án nào được chọn, vì sao, các giới hạn đã biết và bằng chứng nghiệm thu. Nhật ký kỹ thuật của công cụ không thay thế quyết định dự án hoặc chữ ký nghiệp vụ.

## 19. Lập timeline cutover và phát hiện mốc không còn khả thi

Timeline CD-09:

| Thời gian | Hoạt động | Bằng chứng |
|---|---|---|
| 20:00–20:30 | Khóa giao dịch, dừng tác vụ/giao diện, chụp số dư nguồn và xác nhận restore point. | Freeze record, snapshot ID, backup/restore confirmation. |
| 20:30–21:40 | Chuẩn hóa khóa, nạp master data, số dư và open items theo thứ tự phụ thuộc. | Load log, mapping version, reject log. |
| 21:40–22:10 | Đối chiếu R1 và phát hiện hai khách hàng bị hoán đổi. | Reconciliation report, exception list. |
| 22:10 | Ước lượng sửa, chạy R2 và xác minh. | Estimate và owner confirmation. |
| 00:00 ngày 01/10 | Hạn đưa hệ thống đã xác minh trở lại phục vụ. | Service restoration deadline. |

Tại 22:10, ước lượng ban đầu:
- Sửa và chạy R2: 40 phút.
- Kiểm chứng lại: 20 phút.
- Kết quả dự kiến được xác nhận lúc 23:10.

Quay lui cần:
- Khôi phục: 45 phút.
- Xác minh: 15 phút.
- Dự phòng: 15 phút.
- Tổng thời gian cần: 75 phút.

Vì hạn mở lại là 00:00 ngày 01/10, mốc quyết định cuối là **22:45 ngày 30/09**. Nếu đợi tới 23:10 mới biết R2 đạt hay không, chỉ còn 50 phút, ngắn hơn 75 phút cần để quay lui. Dự án đã mất cửa sổ rollback an toàn.

## 20. Quyết định tại 22:45: phải hoãn và bắt đầu khôi phục

Tại 22:10, R1 có sai lệch khóa khách hàng; chủ nghiệp vụ không ký số liệu R1. Trưởng vận hành xác nhận không còn đủ cửa sổ dự phòng nếu tiếp tục theo ước lượng R2 đến 23:10.

Quyết định đúng trong ca này:
1. Không chấp nhận R1.
2. Không tiếp tục migration vượt qua mốc quyết định cuối.
3. Ban chỉ đạo ra quyết định no-go/postpone.
4. Bắt đầu khôi phục trước hoặc tại 22:45.
5. Dành đủ 45 phút khôi phục, 15 phút xác minh và 15 phút dự phòng.
6. Mở lại hệ thống được chọn sau khi xác nhận trạng thái phục vụ.
7. Lập kế hoạch xử lý dữ liệu và diễn tập lại cho cửa sổ mới.

Không chờ tới 23:10. Đây là quyết định theo giới hạn thời gian khôi phục, không phải đánh giá cảm tính về khả năng sửa mapping.

## 21. Trình tự rollback và xác minh sau khôi phục

Rollback phải có runbook và người phụ trách cho từng bước:

- Dừng các tác vụ migration và interface đang chạy.
- Ghi lại run ID, message pending, target document đã tạo và trạng thái Unknown.
- Xác định restore point được chọn.
- Khôi phục hệ thống theo trình tự đã diễn tập.
- Xác minh dịch vụ, quyền, kết nối và batch.
- Đối chiếu số dư nguồn hoặc trạng thái trước cutover.
- Xác nhận giao dịch không bị mất hoặc ghi nhận hai lần.
- Chỉ mở lại giao dịch khi Operations Owner và Business Owner xác nhận.
- Ghi thời điểm thực tế, sai lệch và sự cố so với kế hoạch.

Không xóa log R1 hoặc log rollback. Cần giữ cả bằng chứng lỗi, quyết định hoãn và bằng chứng hệ thống đã được khôi phục.

## 22. Kiểm soát giao dịch ngoại tuyến trong thời gian freeze

Trong thời gian hệ thống bị khóa hoặc đang khôi phục, có thể phát sinh giao dịch ngoại tuyến. CD-09 có đơn OFF-09 phát sinh lúc 21:55.

Quy tắc:
- Ghi OFF-09 vào sổ giao dịch ngoại tuyến với timestamp, người tạo, khách hàng, dòng hàng, số lượng, giá trị và trạng thái phê duyệt.
- Chỉ định hệ thống sẽ tiếp nhận giao dịch sau khi mở lại.
- Không nhập OFF-09 đồng thời vào cả hệ thống cũ và hệ thống mới.
- Sau khi mở lại, kiểm tra khóa đơn và khách hàng để tránh giao dịch đã được tạo ở nơi khác.
- Nhập OFF-09 đúng một lần vào hệ thống được chọn.
- Lưu ID ngoại tuyến, ID chứng từ đích và người xác nhận.
- Đối chiếu các giao dịch ngoại tuyến với sổ đăng ký trước khi đóng freeze.

OFF-09 phát sinh sau thời điểm snapshot 20:00 nên không được cộng vào ảnh chốt nguồn tại 20:00. Nếu hệ thống cũ được mở lại sau rollback, xử lý theo quyết định vận hành trên hệ thống cũ; nếu một cửa sổ cutover mới được phê duyệt, chuyển giao dịch theo quy tắc delta đã duyệt. Không giả định giao dịch ngoại tuyến thuộc về một hệ thống trước khi quyết định nền tảng phục vụ được ban hành.

## 23. Tác động lịch khi hoãn và cách lập lại kế hoạch

Sau khi hoãn:
- Giữ lại các milestone đã hoàn tất và trạng thái bằng chứng.
- Đánh dấu các bước bị hủy, đảo hoặc cần chạy lại.
- Xác định dữ liệu nào còn hiệu lực và dữ liệu nào phải snapshot lại.
- Cập nhật lịch freeze, backup, migration, reconciliation và sign-off.
- Xếp lại lịch key user, Finance, Warehouse, Operations, Security và đối tác.
- Đánh giá ảnh hưởng tới đóng kỳ, đơn hàng, hóa đơn, thanh toán và báo cáo.
- Cập nhật chi phí kéo dài, license, môi trường và hypercare.
- Đặt điều kiện entry mới và mốc quyết định rollback mới.

Không mặc định có thể dùng nguyên snapshot cũ nếu hệ thống nguồn đã tiếp tục hoạt động và phát sinh giao dịch. Phải xác định chiến lược delta hoặc chụp snapshot mới theo quyết định cutover.

## 24. Chuẩn bị cho lần diễn tập tiếp theo

Lần diễn tập độc lập tiếp theo trong CD-09 có R2 đúng khóa và giao dịch thử hoàn tất trước 22:35. Đây là bằng chứng tiến bộ về dữ liệu và tiến độ trong lần chạy đó, nhưng chưa tự động đồng nghĩa đã được phép go-live.

Trước khi phê duyệt cần xác nhận đồng thời:
- Số dư và open item đúng theo từng đối tượng.
- Phân quyền, SoD và user provisioning đạt.
- Kết nối, interface, batch và job hoạt động đúng.
- Backup, restore và rollback còn khả thi trong cửa sổ mới.
- Nhân sự trực, escalation và support roster sẵn sàng.
- Giao dịch ngoại tuyến được quản lý và nhập đúng một lần.
- Tất cả owner ký phần trách nhiệm của mình.
- Ban chỉ đạo ra quyết định cuối theo governance.

Kết quả trước 22:35 không được dùng thay cho các gate còn lại. Chỉ có thể đề xuất go khi toàn bộ điều kiện bắt buộc đạt và còn đủ thời gian dự phòng đã duyệt.

## 25. Phân công trách nhiệm khi trì hoãn

| Vai trò | Trách nhiệm |
|---|---|
| Cutover Manager | Điều phối timeline, checkpoint, freeze, no-go và rollback. |
| Project Manager | Cập nhật critical path, nguồn lực, chi phí và milestone. |
| Data Migration Lead | Dừng load, bảo toàn log, sửa mapping và tổ chức R2. |
| Data Owner | Xác nhận khóa, master data, completeness và record-level match. |
| Finance Controller | Ký AR/AP/GL, opening balance và đối chiếu tài chính. |
| Warehouse/Inventory Owner | Ký quantity, location, lot và inventory value. |
| Security/IAM Owner | Xác nhận quyền, SoD và audit. |
| Integration Lead | Kiểm tra queue, message pending, retry và kết nối. |
| Operations Lead | Xác nhận restore, service health, roster và thời điểm mở lại. |
| Business Process Owner | Chấp nhận kết quả nghiệp vụ hoặc từ chối sign-off. |
| Steering Committee/Change Authority | Quyết định postpone, phê duyệt cửa sổ mới và go/no-go cuối. |

Người thực hiện migration không tự ký độc lập toàn bộ kết quả dữ liệu của mình. Người chịu trách nhiệm kỹ thuật không thay thế chữ ký nghiệp vụ.

## 26. Bằng chứng phải lưu cho quyết định trì hoãn

Bộ hồ sơ tối thiểu:
- Cutover plan và version đang áp dụng.
- Timeline thực tế và timestamp của từng checkpoint.
- Snapshot ID, restore point và xác nhận backup.
- R1/R2 run ID, tool, mapping version và log.
- Danh sách source key, target key sai/đúng và delta.
- Reconciliation report trước/sau sửa.
- Danh sách exception, owner, severity và trạng thái.
- Estimate sửa/R2/validation và thời gian rollback.
- Quyết định no-go/postpone của ban chỉ đạo.
- Bằng chứng rollback, service health và mở lại.
- Danh sách giao dịch ngoại tuyến, gồm OFF-09.
- Chữ ký Finance, Warehouse, Operations và Business Owner.
- Kế hoạch mới, owner và deadline.

Phân biệt ba loại hồ sơ:
1. **Project decision record:** ai quyết định, lúc nào, dựa trên tiêu chí nào.
2. **Technical execution log:** công cụ, bước chạy, lỗi, thời gian và kết quả.
3. **Business confirmation:** owner xác nhận số liệu, quy trình và khả năng phục vụ.

## 27. Dashboard theo dõi readiness và quyết định

Dashboard go-live nên hiển thị:
- Trạng thái từng gate và owner.
- Tỷ lệ đối chiếu theo record và theo tổng hợp.
- Số open item sai khóa, sai partner, sai amount hoặc due date.
- Load/reject/pending/duplicate count.
- Queue depth và oldest message age.
- Thời gian hoàn tất từng bước cutover.
- Thời gian rollback còn lại so với deadline mở lại.
- Rủi ro critical/high và ngoại lệ.
- Trạng thái quyền, interface, backup/restore và monitoring.
- Nhân sự trực và escalation.
- Giao dịch ngoại tuyến chưa nhập hoặc chưa đối chiếu.

Không dùng một đèn xanh tổng thể nếu một gate bắt buộc còn đỏ. Dashboard phải làm nổi bật mốc quyết định cuối và thời gian còn lại cho rollback.

## 28. Các lỗi thường gặp khi quyết định trì hoãn

| Lỗi | Hệ quả | Cách kiểm soát |
|---|---|---|
| Chỉ nhìn trial balance | Sai partner/open item vẫn bị bỏ sót. | Đối chiếu record-level. |
| Đợi kết quả sửa lỗi tới sát giờ mở lại | Không còn thời gian rollback. | Tính ngược decision cutoff. |
| Nạp đè R2 lên R1 | Tạo duplicate hoặc số dư trùng. | Giữ log, reset/reversal hợp lệ trước rerun. |
| Xóa log lượt lỗi | Mất bằng chứng và không truy được nguyên nhân. | Giữ R1 và liên kết R2. |
| Dùng snapshot cũ dù nguồn đã thay đổi | Bỏ sót delta phát sinh. | Chốt delta hoặc snapshot mới. |
| Nhập giao dịch ngoại tuyến vào cả hai hệ thống | Tạo đơn hoặc công nợ trùng. | Chọn một hệ thống nhận và đối chiếu ID. |
| Coi kết quả R2 là đủ để go-live | Bỏ qua quyền, kết nối, phục hồi và nhân sự. | Kiểm tra tất cả gate. |
| Dời ngày nhưng không cập nhật nguồn lực | Key user/đối tác không sẵn sàng ở lịch mới. | Cập nhật critical path và roster. |

## 29. Mẫu biên bản quyết định go-live/postpone

~~~text
Decision ID:
Project / Legal Entity:
Cutover window:
Source freeze timestamp and timezone:
Target environment / release:

Decision: GO / NO-GO / POSTPONE / ROLLBACK
Decision timestamp:
Decision authority:

Gate status:
- Data integrity:
- Financial reconciliation:
- Security / SoD:
- Integration:
- Recovery / rollback:
- Operations readiness:
- Schedule / service resume:

Critical issue(s):
Evidence and run IDs:
Source snapshot / restore point:
R1/R2 mapping and reconciliation result:
Estimated remaining work:
Rollback duration:
Final decision cutoff:
Service resume deadline:

Business impact:
Schedule / resource impact:
Data treatment:
Offline transaction register:
Selected system after reopening:

Action / Owner / Due date:
Finance sign-off:
Warehouse sign-off:
Operations sign-off:
Business Owner sign-off:
Steering Committee decision:
Next review / rehearsal:
~~~

Biên bản phải lưu lý do và bằng chứng, không chỉ ghi một lựa chọn GO hoặc POSTPONE. Nếu có ngoại lệ, ghi rõ phạm vi, rủi ro, kiểm soát bù đắp và người chấp nhận.

## 30. Checklist điều kiện trì hoãn và tác động dữ liệu

- [ ] Gate bắt buộc và owner đã được xác định trước cutover.
- [ ] Mốc quyết định cuối được tính từ thời hạn mở lại trừ restore, validation và buffer.
- [ ] Freeze, dừng job/interface và snapshot có timestamp.
- [ ] Restore point đã được xác nhận.
- [ ] Mapping và khóa đối tượng được kiểm tra duy nhất.
- [ ] AR/AP được đối chiếu theo partner, document, due date, account và amount.
- [ ] Inventory được đối chiếu theo item, location, lot, status, quantity và value.
- [ ] Fixed asset phân biệt gross cost, accumulated depreciation và net book value.
- [ ] Trial balance cân và không nhập trùng reconciliation balance.
- [ ] R1 được giữ làm bằng chứng; R2 chỉ chạy sau reset/reversal hợp lệ.
- [ ] Nhánh reject và reload được thử độc lập.
- [ ] Giao dịch test sau snapshot bị loại khỏi snapshot gốc.
- [ ] Phương án migration có công cụ và log riêng.
- [ ] Giao dịch ngoại tuyến có register và chỉ nhập một lần sau khi mở lại.
- [ ] Rollback được bắt đầu trước hoặc tại decision cutoff.
- [ ] Project plan, nguồn lực, chi phí và lịch mới được cập nhật.
- [ ] Finance, Warehouse, Operations và Business Owner ký phần trách nhiệm.
- [ ] Steering Committee/Change Authority ghi quyết định và bằng chứng.
- [ ] Các gate về quyền, kết nối, phục hồi và nhân sự đạt trước khi đề xuất go-live lại.

**Kết luận:** trì hoãn go-live là quyết định bảo vệ tính toàn vẹn dữ liệu và khả năng vận hành khi các điều kiện bắt buộc chưa đạt hoặc thời gian còn lại không đủ để xử lý và quay lui an toàn. Với CD-09, R1 sai mapping AR-01/AR-02 dù tổng AR 130 triệu và trial balance 350/350 vẫn cân; khoản quá hạn đã thuộc nhầm khách hàng nên không thể ký nghiệm thu. R2 dự kiến xác nhận lúc 23:10, trong khi cần 75 phút để khôi phục và xác minh trước hạn mở lại 00:00; do đó mốc quyết định cuối là 22:45 và phải postpone, bắt đầu rollback đúng hạn. Lần diễn tập tiếp theo chỉ tạo cơ sở xem xét go-live khi số dư, phân quyền, kết nối, phục hồi và nhân sự trực đều được xác nhận. Snapshot 20:00, giao dịch thử sau R2 và đơn ngoại tuyến OFF-09 phải được quản lý riêng để không làm sai ảnh chốt hoặc tạo giao dịch trùng khi hệ thống mở lại.
