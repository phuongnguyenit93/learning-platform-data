# Thực hành hoãn vận hành khi số bản ghi khớp nhưng công nợ chi tiết lệch ngưỡng đã duyệt

## 1. Mục tiêu và bối cảnh

Quyết định go-live là quyết định chấp nhận đưa quy trình và dữ liệu của hệ thống đích vào vận hành thực tế. Quyết định này phải dựa trên bằng chứng về tính đúng đắn dữ liệu, khả năng vận hành, quyền truy cập, kết nối, khả năng phục hồi và mức sẵn sàng của các bộ phận. Một số liệu tổng hợp cân bằng hoặc một báo cáo cho thấy số lượng bản ghi khớp không đủ để chứng minh các đối tượng chi tiết đã được chuyển đổi đúng.

Bài học này tập trung vào tình huống **số bản ghi công nợ khớp nhưng ánh xạ chi tiết sai đối tác và vượt ngưỡng sai lệch đã duyệt**. Người học phải xác định vì sao không được ký nghiệm thu, tính thời điểm cuối để hoãn/rollback, phân biệt quyết định của chủ nghiệp vụ với quyết định kỹ thuật và lập điều kiện để diễn tập lại.

Trong tình huống CD-09 của CT09, hai khoản phải thu vẫn còn đủ hai dòng và tổng vẫn là 130 triệu đồng. Tuy nhiên, AR-01 của khách A-09 bị đưa sang BP-B, còn AR-02 của khách B-09 bị đưa sang BP-A. Tổng phải thu và bảng cân đối thử vẫn cân, nhưng số dư từng khách hàng, tuổi nợ và hạn thanh toán bị sai. Ngưỡng chấp nhận cho từng khoản mở trong bài tập là **không có sai lệch khóa, đối tác, số lượng hoặc tiền**. Đây là ngưỡng bằng không ở cấp đối tượng; không được bù sai lệch giữa hai khách hàng bằng tổng delta bằng không.

Sau bài học, người học có thể:

- Phân biệt đối chiếu số lượng bản ghi, tổng giá trị và đối chiếu chi tiết theo đối tượng.
- Áp dụng ngưỡng sai lệch đã phê duyệt và xác định điều kiện fail/no-go.
- Phân tích rủi ro khi tổng AR hoặc GL cân nhưng mapping khách hàng sai.
- Tính ngược rollback window từ deadline mở hệ thống, thời gian khôi phục, xác minh và dự phòng.
- Quyết định hoãn go-live đúng thời điểm khi R2 không thể được xác minh trong cửa sổ an toàn.
- Phân định trách nhiệm của Finance, Warehouse, Operations, Migration Lead và Steering Committee.
- Bảo toàn bằng chứng R1, sửa mapping và chuẩn bị một lần diễn tập R2 độc lập.
- Xử lý giao dịch ngoại tuyến phát sinh sau cutoff mà không nhập trùng.
- Xác định điều kiện và bằng chứng cần có trước khi phê duyệt go-live.

## 2. Phân biệt ba lớp đối chiếu

Một báo cáo migration thường có nhiều chỉ tiêu. Không được dùng một chỉ tiêu thay thế cho tất cả.

| Lớp đối chiếu | Câu hỏi | Ví dụ kết quả | Có đủ để go-live? |
| --- | --- | --- | --- |
| Số lượng bản ghi | Có đủ số dòng nguồn/đích không? | 2 khoản AR nguồn, 2 khoản AR đích | Không |
| Tổng giá trị | Tổng tiền nguồn và đích có bằng nhau không? | AR tổng 130 triệu ở cả hai bên | Không |
| Chi tiết theo đối tượng | Mỗi khoản có đúng khóa, đối tác, chứng từ, hạn, tài khoản và tiền không? | AR-01 phải thuộc BP-A; AR-02 phải thuộc BP-B | Là điều kiện bắt buộc |

Số lượng bản ghi khớp chỉ cho biết số dòng đã được tạo. Tổng giá trị khớp chỉ cho biết tổng số học không đổi. Hai phép kiểm tra này không chứng minh dòng được gắn với đúng đối tác hoặc đúng chứng từ.

### 2.1. Vì sao sai lệch bù trừ nguy hiểm

Nếu một khoản 80 triệu bị chuyển nhầm từ BP-A sang BP-B và khoản 50 triệu bị chuyển ngược lại, tổng AR vẫn là 130 triệu. Delta -30 của BP-A được bù bằng delta +30 của BP-B. Tổng delta bằng 0 nhưng cả hai hồ sơ khách hàng đều sai. Điều này có thể làm sai:

- Tuổi nợ và phân loại quá hạn.
- Nhắc nợ, hạn mức tín dụng và quyết định giao hàng.
- Đối chiếu xác nhận công nợ với khách hàng.
- Phân tích thu hồi nợ và trách nhiệm của bộ phận kinh doanh.
- Báo cáo theo đối tác và bằng chứng kiểm toán.

Vì vậy, phép đối chiếu phải kiểm tra từng khóa nguồn và khóa đích, không chỉ tổng số.

## 3. Ngưỡng sai lệch và quy tắc chấp nhận

Ngưỡng chấp nhận phải được xác định trước khi chạy migration và được phê duyệt bởi Process Owner/Finance. Không được tự tạo dung sai sau khi thấy kết quả không đạt.

### 3.1. Ngưỡng áp dụng trong CD-09

PRACTICE_CONTEXT quy định không cho phép lệch khóa, số lượng hoặc tiền trên bất kỳ khoản mở nào trong bài thử. Do đó:

- Mỗi source key phải ánh xạ tới đúng target key.
- Mỗi khoản phải thuộc đúng đối tác và pháp nhân.
- Số tiền, tiền tệ, chứng từ, hạn thanh toán và trạng thái phải khớp.
- Không được thiếu hoặc tạo trùng khoản mở.
- Không được dùng sai lệch của đối tượng này để bù cho đối tượng khác.
- Không có mức dung sai tiền dương được phép cho sai mapping trong bài tập này.

Ngưỡng bằng không áp dụng ở cấp từng khoản mở. Nếu một khoản bị gán sai đối tác, kết quả không đạt dù tổng AR và GL vẫn cân.

### 3.2. Phân biệt tolerance và materiality

Một số dự án có thể phê duyệt dung sai làm tròn hoặc sai lệch kỹ thuật cho một số thuộc tính. Nếu có, phải ghi rõ:

- Thuộc tính nào được phép có dung sai.
- Đơn vị, cách tính và mức tối đa.
- Phạm vi đối tượng áp dụng.
- Người phê duyệt và phiên bản policy.
- Cách xử lý khi vượt ngưỡng.

Dung sai làm tròn không thể áp dụng để hợp thức hóa sai khóa khách hàng, sai pháp nhân hoặc sai chứng từ. Mức trọng yếu tổng thể cũng không thay thế kiểm tra chi tiết nếu chính sách yêu cầu đúng tuyệt đối từng khoản mở.

### 3.3. Không thay đổi ngưỡng sau khi có kết quả

Nếu kết quả migration vượt ngưỡng đã duyệt, nhóm dự án phải xử lý sai lệch hoặc trình cấp có thẩm quyền xem xét thay đổi tiêu chí trước khi chạy lại. Không được hạ ngưỡng chỉ để đạt go-live, và không được gọi một sai lệch chưa được phê duyệt là “chấp nhận được”.

## 4. Bối cảnh và dữ liệu chốt CT09

Bài thực hành dùng dữ liệu mô phỏng của công ty CT09:

- Tiền tệ: VND.
- Giờ: giờ Việt Nam.
- Mốc chốt nguồn: 20:00 ngày 30/09/2026.
- Hệ thống đích: môi trường thử có thể đặt lại.
- Các giá trị trong bảng: triệu đồng.

| Khóa nguồn | Khóa đích đúng | Loại | Giá trị | Dữ kiện kiểm tra |
| --- | --- | --- | ---: | --- |
| AR-01 | BP-A | Phải thu | 80 | Khách A-09, hạn 25/09, đã quá hạn |
| AR-02 | BP-B | Phải thu | 50 | Khách B-09, hạn 12/10, chưa đến hạn |
| AP-01 | BP-C | Phải trả | 70 | Chưa thanh toán |
| ST-01 | PL1/K01/M01/L01 | Tồn kho | 60 | 100 chiếc × 600.000 đồng |
| FA-01 | TS-01 | Tài sản | 90 | Nguyên giá 120, hao mòn lũy kế 30 |
| BK-01 | NH-01 | Tiền gửi | 40 | Số dư đã đối chiếu sao kê |

### 4.1. Bảng cân đối thử nguồn

**Bên Nợ:**

- Phải thu: 130.
- Tồn kho: 60.
- Nguyên giá tài sản: 120.
- Tiền gửi: 40.
- **Tổng Nợ: 350.**

**Bên Có:**

- Hao mòn lũy kế: 30.
- Phải trả: 70.
- Vốn: 250.
- **Tổng Có: 350.**

Nợ 350 = Có 350 triệu đồng.

Giá trị ròng của tài sản FA-01 là 90 triệu (120 nguyên giá trừ 30 hao mòn). Không cộng thêm 90 vào sổ cái ngoài nguyên giá và hao mòn. Nếu các khoản mở AR/AP đã tạo số dư tài khoản đối chiếu, không nạp thêm tổng số dư GL tương ứng lần nữa.

### 4.2. Dữ liệu không được gộp lẫn

- AR-01 và AR-02 là hai khoản mở riêng, thuộc hai khách hàng khác nhau.
- ST-01 có 100 chiếc tại đúng PL1/K01/M01/L01.
- FA-01 cần giữ riêng nguyên giá, hao mòn và giá trị ròng.
- BK-01 đã được đối chiếu sao kê.
- AP-01 chưa thanh toán và phải giữ trạng thái mở.

Một bảng tổng hợp chỉ có tổng AR/AP, tổng tồn kho và tổng GL không đủ để ký dữ liệu mở đầu.

## 5. R1: số bản ghi khớp nhưng công nợ chi tiết sai

Ở lượt R1, bước chuẩn hóa rút hai mã khách A-09 và B-09 thành cùng khóa 09. Bảng mapping sau đó bị ghép nhầm:

- AR-01 (80 triệu, khách A-09) được ánh xạ sang BP-B.
- AR-02 (50 triệu, khách B-09) được ánh xạ sang BP-A.

Kết quả R1:

| Đối tác | Số dư nguồn đúng | Số dư R1 tại đích | Delta đích - nguồn |
| --- | ---: | ---: | ---: |
| BP-A | 80 | 50 | -30 |
| BP-B | 50 | 80 | +30 |
| **Tổng** | **130** | **130** | **0** |

### 5.1. Vì sao báo cáo count pass nhưng go-live fail

- Số khoản phải thu nguồn: 2.
- Số khoản phải thu R1: 2.
- Tổng AR nguồn: 130 triệu.
- Tổng AR R1: 130 triệu.
- Tổng delta: 0.
- BP-A lệch -30 triệu.
- BP-B lệch +30 triệu.
- Khoản quá hạn ngày 25/09 của A-09 bị gán sang BP-B.

R1 không đạt ngưỡng bằng không ở cấp từng khoản mở. Đây là sai lệch mapping trọng yếu, không phải sai số làm tròn. Không được ký số liệu R1 làm số dư mở đầu.

### 5.2. Tác động nghiệp vụ

Nếu go-live trên R1:

- BP-A bị giảm công nợ 30 triệu, có thể bị đánh giá thấp dư nợ.
- BP-B bị tăng công nợ 30 triệu, có thể bị nhắc nợ sai.
- Khoản quá hạn của A-09 xuất hiện trên hồ sơ B-09.
- Đối chiếu xác nhận công nợ với khách hàng có thể thất bại.
- Bộ phận Sales/Collections có thể liên hệ sai khách hàng.
- Báo cáo aging và hạn mức tín dụng bị sai dù tổng AR không đổi.

Vì vậy, việc “đủ hai dòng” và “tổng tiền khớp” không làm giảm mức độ nghiêm trọng của sai lệch.

## 6. Quy trình kiểm tra trước khi đưa ra quyết định

Khi nhận báo cáo R1, nhóm go-live cần thực hiện các bước sau:

1. Xác định mốc chốt, công ty, tiền tệ, môi trường và run ID.
2. Đối chiếu số lượng dòng nguồn/đích.
3. Đối chiếu tổng giá trị AR và GL.
4. Đối chiếu từng khoản theo source key, target key, partner, chứng từ, hạn, tài khoản và tiền.
5. Tính delta theo từng đối tác theo quy ước đích trừ nguồn.
6. So sánh từng delta với ngưỡng đã phê duyệt.
7. Xác định ảnh hưởng đến aging, payment terms, credit exposure và báo cáo.
8. Ghi rõ pass/fail theo từng tiêu chí, không gộp thành một trạng thái tổng thiếu giải thích.
9. Yêu cầu chủ nghiệp vụ ký hoặc từ chối ký phần dữ liệu thuộc trách nhiệm.
10. Chuyển kết quả và rủi ro tới Cutover Manager/Steering Committee.

### 6.1. Bằng chứng cần có

- Source snapshot tại 20:00.
- Extract AR-01/AR-02 và mapping source-to-target.
- Target open item list sau R1.
- Báo cáo count và total reconciliation.
- Báo cáo delta theo BP-A/BP-B.
- Aging report và due date.
- Trial balance và tài khoản đối chiếu.
- Mapping version, run ID và log chuẩn hóa khóa.
- Tên người thực hiện, người kiểm tra và thời điểm.

Không dùng screenshot tổng số dư làm bằng chứng duy nhất.

## 7. Ma trận quyết định go-live

Một ma trận quyết định giúp tránh để áp lực thời gian hoặc một chỉ số tốt che lấp lỗi trọng yếu.

| Điều kiện | Kết quả | Hành động |
| --- | --- | --- |
| Count khớp, detail khớp, ngưỡng đạt | PASS | Chuyển sang các gate còn lại |
| Count khớp, tổng khớp nhưng sai khóa/đối tác | FAIL | Không ký; giữ bằng chứng; sửa và đối chiếu lại |
| Tổng GL cân nhưng subledger lệch | FAIL | Không mở phạm vi nghiệp vụ bị ảnh hưởng |
| Có dữ liệu chưa rõ trạng thái | UNKNOWN | Tra cứu và xác minh; không coi là pass |
| R2 chưa thể xác minh trước rollback cutoff | NO-GO theo cửa sổ hiện tại | Hoãn và bắt đầu rollback đúng hạn |
| Dữ liệu đạt nhưng quyền/kết nối/backup/nhân sự chưa sẵn sàng | NO-GO | Khắc phục điều kiện còn thiếu |
| Tất cả gate đạt và có chữ ký đúng thẩm quyền | GO có điều kiện theo governance | Mở hệ thống theo lệnh cutover |

### 7.1. Trạng thái không được nhập nhằng

- **PASS:** có bằng chứng đáp ứng tiêu chí.
- **FAIL:** có bằng chứng không đáp ứng tiêu chí.
- **UNKNOWN:** chưa đủ bằng chứng để kết luận.
- **WAIVED/ACCEPTED EXCEPTION:** chỉ dùng khi có quy trình ngoại lệ được phê duyệt, người có thẩm quyền, lý do, phạm vi và biện pháp kiểm soát. Không dùng nhãn này để tự bỏ qua yêu cầu zero tolerance của CD-09.

Nếu chủ nghiệp vụ không ký dữ liệu, nhóm dự án không được tự chuyển trạng thái thành PASS bằng cách viện dẫn tổng số dư.

## 8. Điều kiện go/no-go theo từng nhóm

### 8.1. Data readiness

- Số lượng bản ghi khớp.
- Từng khóa nguồn ánh xạ đúng khóa đích.
- Không có khoản mở sai đối tác.
- Số tiền, tiền tệ, số lượng và trạng thái khớp.
- AR/AP khớp chứng từ, hạn và tài khoản.
- Tồn kho khớp vị trí, UoM, số lượng và giá trị.
- Tài sản khớp nguyên giá, hao mòn và giá trị ròng.
- Tiền gửi khớp sao kê.
- GL và subledger đối chiếu theo thiết kế.
- Không có duplicate hoặc khoản mồ côi.

### 8.2. Process readiness

- Process Owner xác nhận luồng nghiệp vụ.
- Các ngoại lệ có owner và cách xử lý.
- Quy trình đóng/mở kỳ và giao dịch ngoại tuyến rõ ràng.
- Không có bước phụ thuộc dữ liệu R1 sai.
- Tác vụ nền và interface có lịch mở lại.

### 8.3. Access and security readiness

- User và service account đúng role/scope.
- Maker-checker và SoD được xác nhận.
- Tài khoản vận hành và tài khoản khẩn cấp có kiểm soát.
- Không còn quyền thử nghiệm hoặc quyền tạm ngoài chính sách.
- Có người chịu trách nhiệm xử lý sự cố truy cập.

### 8.4. Technical and recovery readiness

- Ứng dụng, database và kết nối hoạt động.
- Interface, queue, scheduler và batch ở trạng thái được kiểm soát.
- Backup/restore point đã xác nhận.
- Thời gian khôi phục đã được diễn tập.
- Monitoring, alert và hỗ trợ trực sẵn sàng.
- Cửa sổ rollback vẫn còn đủ cho restore, verify và buffer.

### 8.5. People and support readiness

- Finance ký công nợ và GL.
- Warehouse ký số lượng và giá trị tồn.
- Operations xác nhận thời gian và khả năng phục hồi.
- Key User/Super User và đội hỗ trợ có lịch trực.
- Có người thay thế cho vai trò trọng yếu.
- Steering Committee có đủ bằng chứng để quyết định.

## 9. Tính ngược thời điểm quyết định cuối

Quyết định hoãn/rollback phải được đưa ra khi còn đủ thời gian để phục hồi, xác minh và dự phòng trước deadline mở lại.

### 9.1. Dữ kiện CD-09

- Hạn đưa hệ thống đã xác minh trở lại phục vụ: **00:00 ngày 01/10/2026**.
- Thời gian khôi phục: **45 phút**.
- Thời gian xác minh sau khôi phục: **15 phút**.
- Dự phòng: **15 phút**.

Tổng thời gian phải bảo vệ:

`45 + 15 + 15 = 75 phút`

Tính ngược:

`00:00 ngày 01/10 - 75 phút = 22:45 ngày 30/09`

**22:45 là mốc quyết định rollback cuối cùng** để giữ đủ 45 phút khôi phục, 15 phút xác minh và 15 phút dự phòng.

### 9.2. Vì sao không chờ R2 tới 23:10

Tại 22:10, nhóm ước lượng:

- Sửa mapping và chạy R2: 40 phút.
- Kiểm chứng R2: 20 phút.
- Kết quả chỉ được xác nhận lúc 23:10.

Nếu chờ tới 23:10 mới quyết định rollback, chỉ còn 50 phút đến 00:00. Riêng khôi phục và xác minh cần 60 phút; chưa tính dự phòng 15 phút. Như vậy, chờ R2 sẽ làm mất khả năng bảo đảm deadline vận hành.

### 9.3. Quy tắc thời gian

- Không đợi tới 23:10 trong lượt diễn tập có timeline này.
- Không coi 22:45 là lúc bắt đầu cân nhắc; đó là hạn cuối bắt đầu rollback.
- Nếu R2 không thể được xác minh trước cutoff, phải chọn hoãn/rollback.
- Nếu chủ nghiệp vụ không ký R1 và vận hành xác nhận không còn buffer, không được tiếp tục trên giả định R2 chắc chắn sẽ đạt.
- Ghi timestamp quyết định và thời điểm bắt đầu từng bước khôi phục.

## 10. Quyết định trong lượt diễn tập CD-09

Diễn biến cần được hiểu theo thứ tự:

| Giờ Việt Nam | Diễn biến | Ý nghĩa đối với go-live |
| --- | --- | --- |
| 20:00–20:30 | Khóa giao dịch, dừng tác vụ/interface, chụp số dư nguồn và xác nhận bản phục hồi | Thiết lập baseline và restore point |
| 20:30–21:40 | Chuẩn hóa khóa, nạp master data, số dư và khoản mở theo dependency | Thực hiện migration |
| 21:40–22:10 | Đối chiếu R1, phát hiện hai khóa khách hàng bị hoán đổi | R1 fail ngưỡng chi tiết |
| 22:10 | Ước lượng R2 cần 40 phút và xác minh 20 phút, dự kiến 23:10 | Không đủ thời gian để vừa chờ R2 vừa bảo đảm rollback |
| Trước/tại 22:45 | Trưởng vận hành báo không còn cửa sổ dự phòng; chủ nghiệp vụ không ký R1; ban chỉ đạo quyết định hoãn và bắt đầu khôi phục | Bảo toàn khả năng phục hồi trước deadline |
| 00:00 ngày 01/10 | Hạn đưa hệ thống đã xác minh trở lại phục vụ | Không mở trên dữ liệu chưa được chấp nhận |

### 10.1. Kết luận quyết định

Quyết định đúng của lượt này là **NO-GO, hoãn vận hành và bắt đầu rollback trước hoặc tại 22:45**. Lý do không chỉ là R1 sai. Còn hai điều kiện đồng thời:

- Chủ nghiệp vụ không ký dữ liệu R1.
- Không còn đủ cửa sổ dự phòng nếu tiếp tục chờ R2 tới 23:10.

Không chờ tới 23:10 để xem R2 có sửa được hay không. Quyết định bảo vệ thời hạn phục hồi và tính đúng đắn dữ liệu quan trọng hơn việc cố giữ lịch go-live.

## 11. Ai có quyền quyết định và ai xác nhận dữ liệu

| Vai trò | Trách nhiệm | Không được tự quyết |
| --- | --- | --- |
| Trưởng tài chính | Ký AR/AP, GL, aging và khoản mở | Không tự xác nhận tồn kho |
| Trưởng kho | Ký số lượng, vị trí và giá trị tồn | Không tự ký công nợ |
| Trưởng vận hành | Xác nhận cửa sổ, khả năng khôi phục và nguồn lực | Không tự chấp nhận sai số liệu nghiệp vụ |
| Data/Migration Lead | Cung cấp log, mapping, run ID và reconciliation | Không tự ký thay Process Owner |
| Cutover Manager | Tổng hợp trạng thái và điều phối mốc | Không tự mở hệ thống khi thiếu phê duyệt |
| Process Owner | Xác nhận quy trình và dữ liệu thuộc phạm vi nghiệp vụ | Không bỏ qua kiểm soát bắt buộc nếu không có quyền ngoại lệ |
| Ban chỉ đạo | Quyết định go/no-go/hoãn/rollback theo governance | Không thay thế bằng chứng chi tiết của các trưởng bộ phận |

Trưởng tài chính ký đối chiếu công nợ và sổ cái; trưởng kho ký lượng và giá trị; trưởng vận hành xác nhận thời gian cùng khả năng phục hồi; ban chỉ đạo ký quyết định cuối. Các xác nhận này phải được lưu riêng và có thể truy vết.

## 12. Bảo toàn R1 và chuẩn bị R2

Khi quyết định hoãn/rollback, cần giữ nguyên bằng chứng để lần diễn tập sau không lặp lại sai sót.

1. Giữ snapshot nguồn tại 20:00.
2. Giữ file extract, file chuẩn hóa và mapping version R1.
3. Giữ log và run ID R1; không ghi đè hoặc xóa.
4. Đánh dấu AR-01 và AR-02 là hai dòng sai.
5. Lưu bảng delta BP-A -30 và BP-B +30.
6. Xác định R1 đã tạo tác động nào ở đích.
7. Dùng thủ tục reset hoặc reversal được hỗ trợ trong môi trường thử.
8. Xác nhận đích đã sạch/đã đảo trước khi nạp lại.
9. Sửa quy tắc chuẩn hóa và mapping, có kiểm tra độc lập.
10. Tạo run ID mới cho R2.
11. Chạy lại cùng đầu vào và đối chiếu từ đầu.
12. Xác nhận một dòng đúng cho mỗi source key, không nạp chồng.

Không dùng Migration Cockpit để nạp lại vào hệ thống vừa được chuyển đổi bằng phương án khác. Hai phương án migration có công cụ và nhật ký riêng; phải giữ riêng file, cấu hình, run ID và log của từng phương án.

## 13. Điều kiện dữ liệu cho R2

R2 chỉ đạt khi giữ đúng mapping:

- AR-01 → BP-A, 80 triệu, khách A-09, hạn 25/09, quá hạn.
- AR-02 → BP-B, 50 triệu, khách B-09, hạn 12/10, chưa đến hạn.
- AP-01 → BP-C, 70 triệu.
- ST-01 → PL1/K01/M01/L01, 100 chiếc, 60 triệu.
- FA-01 → TS-01, nguyên giá 120, hao mòn 30, giá trị ròng 90.
- BK-01 → NH-01, 40 triệu.

### 13.1. Checklist dữ liệu R2

- Mỗi source key có đúng một target record.
- Đối tác/pháp nhân đúng.
- Không lệch khóa, số lượng hoặc tiền trên bất kỳ khoản mở nào.
- Hạn thanh toán và trạng thái quá hạn giữ đúng.
- Tồn kho đúng material, plant, storage location, UoM, số lượng và giá trị.
- Tài sản đúng nguyên giá, hao mòn và giá trị ròng.
- Tiền gửi khớp sao kê.
- GL và subledger đối chiếu theo thiết kế.
- Không tạo duplicate hoặc orphan record.
- Có log và reconciliation riêng của R2.
- Finance và các Process Owner kiểm tra độc lập trước khi ký.

### 13.2. Nhánh BP-B thiếu trường bắt buộc

Thử nghiệm BP-B thiếu trường bắt buộc là một nhánh riêng:

- Tạo dataset test riêng, không sửa bộ R2 chính.
- Bỏ trường bắt buộc của BP-B.
- Xác nhận BP-B bị reject với reason code.
- AR-02 phụ thuộc BP-B phải bị giữ hoặc từ chối theo dependency; không tạo khoản phải thu mồ côi.
- Sửa dữ liệu trong bộ test riêng và tải lại theo thứ tự phụ thuộc.
- Xác nhận chỉ có một BP-B và một AR-02 hợp lệ.

Không cộng nhánh lỗi này vào tổng số liệu R2 chính và không dùng kết quả của nó để kết luận R2 chính đã tải thiếu.

## 14. Giao dịch thử sau R2 và ảnh hưởng tới snapshot

Trong bản sao sau R2, thử thu 20 triệu cho AR-01 để kiểm tra liên kết công nợ và tiền gửi:

| Chỉ tiêu | Trước giao dịch thử | Sau thu 20 triệu |
| --- | ---: | ---: |
| AR-01 tại BP-A | 80 | 60 |
| AR-02 tại BP-B | 50 | 50 |
| Tổng AR | 130 | 110 |
| Tiền gửi NH-01 | 40 | 60 |

Kết quả cần xác nhận:

- BP-A còn 60 triệu.
- BP-B còn 50 triệu.
- Tiền gửi tăng từ 40 lên 60 triệu.
- Khoản thu liên kết đúng AR-01/BP-A.
- Sổ cái phản ánh giảm phải thu và tăng tiền tương ứng.

Đây là giao dịch thử trên bản sao sau R2. Phải loại nó khỏi biên bản số dư lúc chốt 20:00 ngày 30/09/2026. Không sửa ngược snapshot nguồn để đưa giao dịch sau cutoff vào baseline.

## 15. Giao dịch ngoại tuyến OFF-09

OFF-09 phát sinh lúc 21:55, sau mốc chốt 20:00. Giao dịch này phải được quản lý riêng:

- Lưu mã đơn, thời điểm, người tạo, nội dung và bằng chứng ngoại tuyến.
- Không cộng OFF-09 vào snapshot nguồn 20:00.
- Khi hệ thống được mở lại, xác định hệ thống được chọn để nhận giao dịch.
- Kiểm tra tham chiếu OFF-09 trước khi nhập để tránh duplicate.
- Nhập đúng một lần trên hệ thống được chọn.
- Đối chiếu kết quả sau nhập với bản ghi offline.
- Ghi người nhập, người kiểm tra, thời điểm và trạng thái.
- Nếu chưa rõ giao dịch đã được nhập hay chưa, tra cứu trước; không retry mù.

Không nhập OFF-09 ở cả hệ thống nguồn và đích. Nếu quyết định rollback về nguồn thì nhập tại nguồn sau khi mở lại; nếu một lần diễn tập độc lập được phê duyệt go-live trên đích thì nhập tại đích.

## 16. Diễn tập độc lập tiếp theo

Trong lần diễn tập tiếp theo, R2 đúng khóa và giao dịch thử hoàn tất trước 22:35. Đây là một lần diễn tập độc lập, không phải tiếp tục lượt R1 đã rollback.

Chỉ đề xuất go-live khi tất cả điều kiện sau được xác nhận:

- Số dư và khoản mở đúng, không lệch khóa/số lượng/tiền.
- Finance ký đối chiếu công nợ và GL.
- Warehouse ký số lượng và giá trị.
- Quyền và phân quyền đúng phạm vi.
- Kết nối, interface và các dependency hoạt động.
- Backup/restore và khả năng phục hồi được xác nhận.
- Nhân sự trực, Super User và đầu mối hỗ trợ sẵn sàng.
- Queue, scheduler và tác vụ nền có kế hoạch mở lại.
- OFF-09 được quản lý và nhập đúng một lần sau khi mở giao dịch.
- Ban chỉ đạo có đủ bằng chứng và chữ ký cần thiết.

Hoàn tất R2 trước 22:35 chỉ giải quyết yếu tố thời gian. Nó không tự động chứng minh dữ liệu, quyền, kết nối, phục hồi hoặc nhân sự đã đạt.

## 17. Hồ sơ quyết định go-live/hoãn vận hành

Hồ sơ nên có ba phần tách biệt:

### 17.1. Biên bản quyết định

- Ngày giờ và môi trường.
- Quyết định GO, NO-GO, POSTPONE hoặc ROLLBACK.
- Phạm vi quy trình/pháp nhân bị ảnh hưởng.
- Tiêu chí đạt/chưa đạt.
- Rủi ro và lý do quyết định.
- Người tham gia, người có thẩm quyền và chữ ký.
- Thời điểm quyết định và thời điểm bắt đầu hành động.

### 17.2. Bằng chứng kỹ thuật

- Snapshot và restore point.
- Run ID, file, mapping version và log R1/R2.
- Báo cáo count, total và detail reconciliation.
- Bảng delta theo đối tác.
- Trạng thái application/database/interface/queue.
- Thời gian restore và kết quả xác minh.
- Trạng thái OFF-09 và tác vụ nền.

### 17.3. Xác nhận nghiệp vụ

- Trưởng tài chính: công nợ, GL, aging và khoản mở.
- Trưởng kho: số lượng, vị trí và giá trị.
- Trưởng vận hành: thời gian và khả năng phục hồi.
- Process Owner: quy trình và ngoại lệ.
- Ban chỉ đạo: quyết định cuối.

Một báo cáo kỹ thuật không thay thế chữ ký nghiệp vụ. Một biên bản ban chỉ đạo không thay thế reconciliation chi tiết.

## 18. Bộ test go-live decision tham chiếu

| Test ID | Kịch bản | Kết quả mong đợi |
| --- | --- | --- |
| GLD-01 | Đếm số khoản AR nguồn và đích | Hai bên có 2 khoản; ghi nhận count pass |
| GLD-02 | So tổng AR nguồn và R1 | Cả hai là 130 triệu; không kết luận go-live chỉ từ tổng |
| GLD-03 | Đối chiếu BP-A sau R1 | Delta -30 triệu; fail ngưỡng bằng không |
| GLD-04 | Đối chiếu BP-B sau R1 | Delta +30 triệu; fail ngưỡng bằng không |
| GLD-05 | Kiểm tra GL R1 | Nợ/Có 350/350 nhưng vẫn fail do subledger sai |
| GLD-06 | Chủ nghiệp vụ từ chối ký R1 | Chuyển trạng thái NO-GO; lưu lý do |
| GLD-07 | Tính rollback window | 45+15+15=75 phút; cutoff 22:45 |
| GLD-08 | Chờ R2 đến 23:10 | Cảnh báo không còn đủ cửa sổ rollback trước 00:00 |
| GLD-09 | Bắt đầu rollback trước/tại 22:45 | Giữ đủ thời gian restore, verify và buffer |
| GLD-10 | Chạy R2 sau reset/reversal | Không nạp chồng; một dòng đúng cho mỗi source key |
| GLD-11 | BP-B thiếu trường bắt buộc trong nhánh riêng | BP-B bị reject; AR-02 không mồ côi |
| GLD-12 | Thu 20 triệu cho AR-01 trên bản sao R2 | BP-A còn 60, BP-B 50, NH-01 tăng lên 60 |
| GLD-13 | Xử lý OFF-09 | Không thuộc snapshot 20:00; nhập một lần sau khi mở lại |
| GLD-14 | Diễn tập độc lập R2 hoàn tất trước 22:35 | Chỉ qua gate thời gian; các gate khác vẫn phải đạt |
| GLD-15 | Kiểm tra quyền, kết nối, phục hồi và nhân sự | Tất cả được xác nhận trước khi trình GO |

## 19. Bài tập thực hành CD-09

### Đề bài

CT09 dùng VND và chốt dữ liệu nguồn lúc 20:00 ngày 30/09/2026. Bộ dữ liệu công nợ gồm:

| Khóa nguồn | Khóa đích đúng | Đối tác | Số tiền (triệu VND) | Hạn thanh toán |
| --- | --- | --- | ---: | --- |
| AR-01 | BP-A | A-09 | 80 | 25/09, quá hạn |
| AR-02 | BP-B | B-09 | 50 | 12/10, chưa đến hạn |

Ở R1, chuẩn hóa sai làm hai khóa khách hàng cùng thành 09 và mapping bị hoán đổi: AR-01 sang BP-B, AR-02 sang BP-A. Số lượng vẫn là hai khoản; tổng AR vẫn 130 triệu; GL vẫn cân Nợ/Có 350 triệu. Tuy nhiên, BP-A delta -30 và BP-B delta +30 theo quy ước đích trừ nguồn. Ngưỡng cho từng khoản mở là không có sai lệch khóa, đối tác, số lượng hoặc tiền.

Tại 22:10, nhóm ước lượng sửa mapping và chạy R2 mất 40 phút, xác minh 20 phút, hoàn tất 23:10. Hạn mở lại hệ thống là 00:00. Rollback cần 45 phút khôi phục, 15 phút xác minh và 15 phút dự phòng. Trưởng vận hành xác nhận không còn cửa sổ dự phòng nếu chờ tới 23:10; chủ nghiệp vụ không ký R1. OFF-09 phát sinh lúc 21:55.

**Yêu cầu:**

1. Giải thích vì sao count và tổng AR khớp nhưng vẫn phải NO-GO.
2. Tính delta theo BP-A và BP-B, nêu ngưỡng áp dụng.
3. Liệt kê bằng chứng cần có trước khi chủ nghiệp vụ ký.
4. Tính mốc quyết định rollback cuối và giải thích vì sao không chờ 23:10.
5. Phân biệt trách nhiệm của Finance, Warehouse, Operations và Steering Committee.
6. Nêu cách bảo toàn R1, reset/reversal và chuẩn bị R2.
7. Nêu điều kiện để R2 được chấp nhận.
8. Xử lý nhánh BP-B thiếu trường bắt buộc và giao dịch thu 20 triệu trên bản sao sau R2.
9. Xử lý OFF-09 để không vào snapshot 20:00 và không bị nhập trùng.
10. Lập danh sách chữ ký và bằng chứng cho lần diễn tập độc lập tiếp theo.

<details>
<summary>Gợi ý tự đối chiếu</summary>

- Count: 2 khoản nguồn và 2 khoản R1.
- Tổng AR: 130 triệu ở cả nguồn và R1.
- BP-A: 50 - 80 = -30 triệu; BP-B: 80 - 50 = +30 triệu.
- Ngưỡng từng khoản: không lệch khóa, đối tác, số lượng hoặc tiền; R1 fail.
- GL Nợ/Có 350/350 không thay thế đối chiếu subledger theo đối tác.
- Rollback window: 45 + 15 + 15 = 75 phút; 00:00 trừ 75 phút là 22:45.
- Chờ tới 23:10 chỉ còn 50 phút, không đủ 60 phút khôi phục/xác minh và 15 phút dự phòng.
- Quyết định lượt này: NO-GO, hoãn và bắt đầu rollback trước hoặc tại 22:45.
- R2 phải chạy sau reset/reversal hợp lệ, với mapping đúng và một dòng cho mỗi source key.
- Thu 20 triệu trên bản sao: BP-A còn 60, BP-B 50, NH-01 tăng từ 40 lên 60; không đưa giao dịch thử vào snapshot 20:00.
- OFF-09 phát sinh sau cutoff, nhập đúng một lần trên hệ thống được chọn sau khi mở lại.
- Lần diễn tập độc lập cần xác nhận số dư, quyền, kết nối, khả năng phục hồi, nhân sự trực và chữ ký nghiệp vụ.

</details>

## 20. Checklist go-live decision

- [ ] Ngưỡng sai lệch được phê duyệt trước khi migration.
- [ ] Count, total và detail reconciliation được báo cáo riêng.
- [ ] Từng khoản mở khớp khóa nguồn/đích, đối tác, chứng từ, hạn, tài khoản và tiền.
- [ ] Không dùng tổng delta bằng 0 để bù sai lệch giữa các đối tượng.
- [ ] R1 fail được ghi nhận và giữ nguyên log/bằng chứng.
- [ ] Chủ nghiệp vụ có quyền ký hoặc từ chối ký phần dữ liệu của mình.
- [ ] Rollback window được tính từ deadline, restore, verify và buffer.
- [ ] Mốc quyết định cuối được ghi rõ và có người theo dõi.
- [ ] Không chờ quá rollback cutoff để đợi kết quả migration.
- [ ] Reset/reversal được thực hiện trước khi chạy R2.
- [ ] R2 có run ID riêng và đối chiếu lại từ đầu.
- [ ] Nhánh BP-B thiếu trường bắt buộc được kiểm tra độc lập.
- [ ] Giao dịch thử sau R2 được loại khỏi snapshot nguồn.
- [ ] OFF-09 được theo dõi và nhập đúng một lần trên hệ thống được chọn.
- [ ] Finance, Warehouse, Operations và Process Owner ký đúng phạm vi.
- [ ] Quyền, kết nối, backup/restore và nhân sự trực được xác nhận.
- [ ] Ban chỉ đạo ghi quyết định GO/NO-GO/POSTPONE/ROLLBACK.
- [ ] Hồ sơ kỹ thuật, quyết định dự án và xác nhận nghiệp vụ được lưu riêng.

**Điểm cần ghi nhớ:** số bản ghi khớp và tổng giá trị cân chỉ là hai lớp kiểm tra ban đầu. Quyết định go-live phải dựa trên đối chiếu chi tiết theo từng khoản mở và ngưỡng đã được phê duyệt. Trong CD-09, R1 sai mapping dù tổng AR 130 triệu và GL 350/350 vẫn cân; chủ nghiệp vụ không ký, R2 không thể xác minh trước khi cửa sổ rollback đóng, nên phải hoãn và bắt đầu khôi phục trước hoặc tại 22:45. Chỉ diễn tập độc lập tiếp theo mới được trình GO khi dữ liệu, quyền, kết nối, khả năng phục hồi và nhân sự trực đều có bằng chứng.

