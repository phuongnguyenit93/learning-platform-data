# Xác định ranh giới giữa ERP, bộ mô phỏng ngân hàng và nguồn sao kê kiểm thử

## 1. Mục tiêu: không nhầm lệnh thanh toán với tiền đã thực sự đi

Trong một quy trình thanh toán nhà cung cấp, ERP có thể tạo lệnh chi, kiểm tra hóa đơn, áp dụng phê duyệt và gửi tệp thanh toán ra ngân hàng. Bộ mô phỏng ngân hàng có thể nhận tệp, trả ACK, từ chối một lệnh, làm mất phản hồi hoặc mô phỏng giao dịch đã được thực hiện. Nguồn sao kê kiểm thử cung cấp các dòng ghi nợ/ghi có để đối chiếu với lệnh và công nợ trong ERP.

Ba thành phần có liên quan nhưng không có cùng trách nhiệm. Nếu ERP coi ACK nhận tệp là bằng chứng đã trả tiền, doanh nghiệp có thể đóng công nợ khi ngân hàng chưa ghi nợ. Nếu ERP gửi lại toàn bộ lô khi một phản hồi bị mất, khoản đã được ngân hàng thực hiện có thể bị trả lần hai. Nếu hệ thống coi một thông báo sao kê được gửi lại là một giao dịch ngân hàng mới, số dư tiền và công nợ sẽ bị ghi nhận trùng.

Bài học thuộc module **ERP_IMPLEMENTATION**, tập trung vào ranh giới dữ liệu, trạng thái, trách nhiệm và bằng chứng giữa:

1. **ERP:** hệ thống quản lý công nợ, nhà cung cấp, phê duyệt, lệnh thanh toán, hạch toán và đối soát.
2. **Bộ mô phỏng ngân hàng:** thành phần mô phỏng kênh gửi/nhận, phản hồi kỹ thuật, chấp nhận/từ chối và kết quả xử lý ngân hàng trong môi trường thử.
3. **Nguồn sao kê kiểm thử:** nguồn dòng giao dịch và số dư tài khoản dùng làm bằng chứng mô phỏng về tiền đã ghi nợ/ghi có.

Sau bài học, người học có thể:

- Xác định dữ liệu nào được tạo, kiểm tra và sở hữu ở từng thành phần.
- Phân biệt ACK nhận tệp, phản hồi xử lý lệnh và dòng sao kê xác nhận ghi nợ.
- Xử lý trường hợp timeout/mất phản hồi mà không gửi trùng khoản đã thực hiện.
- Xử lý lệnh bị từ chối, sửa dữ liệu người thụ hưởng và gửi lại có liên kết với lệnh gốc.
- Khử trùng thông báo sao kê nhưng vẫn giữ đúng số giao dịch thực tế.
- Đối chiếu theo lệnh, hóa đơn, nhà cung cấp, tài khoản ngân hàng, số tiền và tham chiếu.
- Bảo vệ dữ liệu thử, phân tách nhiệm vụ và lưu bằng chứng để nghiệm thu.

**Đầu ra cần có** là sơ đồ luồng dữ liệu, ma trận trách nhiệm, trạng thái lệnh, quy tắc idempotency, bảng đối chiếu thanh toán–sao kê–hóa đơn, kịch bản lỗi và bộ SIT/UAT.

> Các mã, số tiền và mốc thời gian dưới đây lấy từ tình huống học tập TM-08. Tệp và tài khoản ngân hàng chỉ là dữ liệu giả lập trong môi trường thử; không dùng để gửi tiền thật hoặc đưa thông tin tài khoản thật vào bộ kiểm thử.

## 2. Tình huống thực hành TM-08: lô thanh toán PAY-08

### 2.1. Bối cảnh và dữ kiện liên quan

Công ty TM01, kho K01, tháng 06/2026, giờ Việt Nam. Các khoản tiền trong tình huống tính bằng VND. Thuế, chiết khấu và chênh lệch tỷ giá của ca chính bằng 0. Tồn đầu, phải thu và phải trả đầu kỳ đều bằng 0.

Ngày 18/06, nhân viên lập lô **PAY-08** gồm hai lệnh:

| Lệnh | Người thụ hưởng | Hóa đơn | Số tiền | Mục đích |
|---|---|---|---:|---|
| P1 | NCC-08 | IV-81 + IV-82 | 10.000.000 VND | Thanh toán hai hóa đơn mua hàng |
| P2 | VC-01 | IN-08 | 1.000.000 VND | Thanh toán hóa đơn cước mua |
| **Tổng lô** | | | **11.000.000 VND** | |

P1 thanh toán hai hóa đơn của NCC-08: IV-81 là 6.000.000 và IV-82 là 4.000.000. P2 thanh toán IN-08 của VC-01 là 1.000.000.

NV-LAP lập lô; NV-DUYET kiểm tra tổng 11.000.000 VND và phê duyệt trước khi gửi. Mẫu dòng thanh toán có mã lô, mã lệnh, người thụ hưởng, hóa đơn, số tiền, tiền tệ và tham chiếu gốc. Dữ liệu thử không chứa thông tin tài khoản thật.

### 2.2. Trạng thái nhà cung cấp trước ngày thanh toán

NCC-08 có mã đăng ký mẫu DK08, tài khoản thử TK08 và quyền bán HH-08 cho M01 đến 30/06. Hồ sơ mới NCC-88 có cùng DK08 nhưng khai tài khoản khác, phải chuyển xác minh trước khi cấp mã.

Ngày 05/06, việc mua mới bị đình chỉ do có đề nghị đổi tài khoản. PO-08 cũ còn 40 chiếc; trưởng mua duyệt tiếp nhận nốt đơn cũ nhưng không mở quyền đặt mới. Kế toán khóa thanh toán độc lập cho đến khi kiểm soát viên xác minh qua đầu mối đã đăng ký vào ngày 16/06. Hồ sơ đổi ngân hàng bị bác; doanh nghiệp tiếp tục dùng tài khoản cũ đã xác minh.

Điều này tạo ra hai kiểm soát khác nhau:

- **Quyền mua hàng:** không được tạo PO mới trong thời gian đình chỉ.
- **Quyền thanh toán:** chỉ được mở sau khi xác minh tài khoản người thụ hưởng bởi người có thẩm quyền độc lập.

Việc PO cũ được phép nhận nốt hàng không tự động cho phép thanh toán. Và việc nhận được một ACK từ ngân hàng cũng không thay thế kiểm soát xác minh người thụ hưởng.

### 2.3. Dòng thời gian mô phỏng

| Giờ ngày 18/06 | Sự kiện | Điều cần hiểu |
|---|---|---|
| 09:00 | ACK-08 xác nhận đã nhận tệp PAY-08 | Cả P1 và P2 vẫn chờ kết quả xử lý |
| 09:03 | Mất phản hồi P1; P2 bị trả vì sai mã người thụ hưởng | P1 chưa rõ kết quả; P2 bị từ chối và chưa được thanh toán |
| 09:10 | Sao kê BK-81 ghi nợ 10.000.000 cho P1 | P1 đã được thực hiện; khớp hai hóa đơn NCC-08, chỉ một lần ghi nợ |
| 10:00 | Sửa mã VC-01, duyệt lô PAY-08R chỉ có P2R tham chiếu P2 | Giữ lịch sử từ chối P2, không tạo hóa đơn mới |
| 10:15 | Sao kê BK-82 ghi nợ 1.000.000 cho P2R; cùng thông báo được gửi lại | Chỉ có một giao dịch sao kê cho P2R; tổng chi hai lệnh là 11.000.000 |

## 3. Ranh giới trách nhiệm của ba thành phần

### 3.1. ERP là nơi quản lý nghĩa vụ phải trả và quyết định thanh toán

ERP chịu trách nhiệm:

- Lưu hồ sơ nhà cung cấp, người thụ hưởng và trạng thái xác minh tài khoản.
- Quản lý hóa đơn IV-81, IV-82, IN-08 và số dư AP.
- Xác định hóa đơn đủ điều kiện thanh toán, hạn thanh toán và khoản bị hold.
- Lập đề xuất/lệnh thanh toán, tổng hợp batch và kiểm tra tổng tiền.
- Áp dụng quy trình lập–duyệt độc lập, kiểm soát hạn mức và phân quyền.
- Tạo dữ liệu gửi ra kênh ngân hàng, lưu mã lệnh và tham chiếu gốc.
- Nhận phản hồi và sao kê, đối chiếu với hóa đơn và tài khoản.
- Chỉ ghi nhận/clearing công nợ theo trạng thái và quy trình kế toán được cấu hình.
- Lưu lịch sử, audit trail, trạng thái ngoại lệ và kết quả đối soát.

ERP không được tự suy ra rằng tiền đã đi chỉ vì đã tạo tệp, đã gửi tệp hoặc nhận ACK kỹ thuật.

### 3.2. Bộ mô phỏng ngân hàng mô phỏng kênh và hành vi xử lý

Bộ mô phỏng ngân hàng có thể chịu trách nhiệm:

- Nhận tệp/lệnh từ ERP qua giao diện thử.
- Kiểm tra cấu trúc thông điệp và trả ACK nhận tệp.
- Mô phỏng chấp nhận, từ chối, timeout hoặc mất phản hồi.
- Gán bank reference/transaction reference giả lập cho lệnh đã xử lý.
- Phát sự kiện trạng thái hoặc thông báo xử lý.
- Hỗ trợ tình huống gửi lại, xử lý trùng và các lỗi giao tiếp trong phạm vi bài thử.

Bộ mô phỏng không sở hữu hóa đơn AP, không phê duyệt chi tiêu nội bộ, không xác định tài khoản GL của doanh nghiệp và không tự quyết định hóa đơn nào được clearing. Nó chỉ xử lý yêu cầu thanh toán theo dữ liệu được gửi và mô phỏng hành vi của kênh ngân hàng.

### 3.3. Nguồn sao kê kiểm thử là bằng chứng về dòng tiền mô phỏng

Nguồn sao kê kiểm thử cung cấp các dòng như BK-81 và BK-82, gồm tài khoản, ngày, số tiền ghi nợ/ghi có, tham chiếu lệnh hoặc bank transaction reference. Đây là căn cứ để đối chiếu giao dịch mô phỏng đã xuất hiện trên tài khoản.

Nguồn sao kê có thể là fixture được chuẩn bị riêng hoặc feed được sinh từ bộ mô phỏng. Dù cách tạo khác nhau, cần tách biệt về mặt logic:

- Phản hồi ACK/status cho biết kênh đã nhận hoặc xử lý thông điệp.
- Dòng sao kê cho biết tài khoản mô phỏng đã có biến động tiền.
- ERP dùng dòng sao kê để đối chiếu và hoàn tất bước ghi nhận theo quy trình.

Không tạo dòng sao kê trong ERP chỉ vì ERP đã gửi lệnh thành công. Nếu simulator sinh sao kê, vẫn phải kiểm tra dòng sao kê riêng như một feed độc lập với ACK.

### 3.4. Ma trận nguồn dữ liệu có thẩm quyền

| Dữ liệu | Nguồn quản lý/chịu trách nhiệm chính | Thành phần tiêu thụ |
|---|---|---|
| Vendor, bank beneficiary, payment hold | ERP/master data và quy trình xác minh nội bộ | ERP, simulator chỉ nhận lệnh đã được phép gửi |
| Invoice/AP balance | ERP | ERP, payment file, reconciliation |
| Payment proposal và approval | ERP | Simulator nhận lệnh đã duyệt |
| File receipt ACK | Simulator/kênh thử | ERP |
| Trạng thái accepted/rejected/timeout mô phỏng | Simulator | ERP |
| Bank transaction reference giả lập | Simulator/statement feed theo thiết kế thử | ERP và đối soát |
| Bank statement line và account balance | Nguồn sao kê kiểm thử | ERP reconciliation |
| GL posting và AP clearing | ERP theo chính sách kế toán | Báo cáo tài chính/đối soát |
| Test evidence và kết luận pass/fail | Bộ kiểm thử/dự án, có owner xác nhận | QA, Finance, vận hành |

### 3.5. Những việc không được chuyển nhầm ranh giới

- Simulator không tự phê duyệt khoản chi thay NV-DUYET.
- ACK không phải bank statement và không phải bằng chứng ghi nợ.
- ERP không tự tạo giao dịch ngân hàng giả để khớp lệnh đã gửi.
- Sao kê không được dùng để tự động chọn hóa đơn chỉ dựa vào số tiền nếu thiếu tham chiếu.
- Người vận hành không được sửa file sao kê gốc để làm cho khớp ERP; sai lệch phải được ghi nhận và xử lý qua quy trình.

## 4. Luồng dữ liệu từ ERP đến simulator và sao kê

### 4.1. Luồng logic

~~~mermaid
flowchart TD
    A["ERP: hóa đơn AP và vendor đã xác minh"] --> B["Lập payment proposal"]
    B --> C["NV-LAP tạo batch PAY-08"]
    C --> D["NV-DUYET kiểm tra và phê duyệt"]
    D --> E["ERP gửi lệnh P1/P2"]
    E --> F["Bank simulator nhận tệp"]
    F --> G["ACK-08: xác nhận nhận tệp"]
    F --> H["Kết quả từng lệnh: executed / rejected / unknown"]
    H --> I["Test statement source: BK-81 / BK-82"]
    I --> J["ERP import và đối chiếu sao kê"]
    J --> K["Match payment với invoice/AP"]
    K --> L["GL, AP clearing và reconciliation status"]
    J --> M["Exception queue nếu thiếu/sai/trùng"]
~~~

Sơ đồ thể hiện các lớp trách nhiệm. Một simulator có thể tạo cả phản hồi lệnh và dữ liệu sao kê, nhưng hai đầu ra phải được lưu, kiểm tra và đối chiếu riêng.

### 4.2. Dữ liệu đi từ ERP

Payment instruction cần có tối thiểu:

- Batch ID và payment instruction ID.
- Original/reference ID nếu là lần gửi lại.
- Vendor/payee ID và mã người thụ hưởng đã xác minh.
- Bank account token/mã tài khoản thử, không phải số tài khoản thật.
- Invoice reference hoặc danh sách invoice.
- Amount, currency và payment date.
- Legal entity, payment method và bank account nguồn.
- Người lập, người duyệt, thời điểm duyệt.
- Correlation ID để nối log giữa các thành phần.

Không gửi dữ liệu thừa, bí mật hoặc thông tin cá nhân không cần thiết. Dữ liệu phải được xác thực trước khi đóng gói.

### 4.3. Dữ liệu simulator trả về

Simulator có thể trả:

- File/transport receipt ID.
- ACK code và timestamp.
- Per-payment status.
- Rejection code/reason.
- Bank transaction reference giả lập nếu giao dịch được thực hiện.
- Timeout hoặc trạng thái chưa xác định.
- Correlation ID và simulator run ID.

ACK cấp batch không được dùng để kết luận mọi payment line đều đã thành công. Trong PAY-08, cùng một ACK-08 cho biết đã nhận tệp nhưng P1 và P2 có kết quả khác nhau.

### 4.4. Dữ liệu sao kê kiểm thử

Mỗi dòng sao kê nên giữ:

- Statement source ID/batch ID và tài khoản.
- Statement date/value date.
- Bank transaction reference.
- Original payment reference nếu có.
- Debit/credit indicator.
- Amount và currency.
- Nội dung/mã người thụ hưởng theo feed thử.
- Dấu thời gian nhận feed và trạng thái import.
- File hash/checksum hoặc bằng chứng nguồn khi cần.

Không lấy thời điểm ERP nhận file làm ngày giao dịch ngân hàng. Trong bài TM-08, giờ nhận thông báo và thời điểm ghi nợ là hai loại mốc khác nhau; phải lưu riêng.

## 5. Lập và phê duyệt PAY-08 trong ERP

### 5.1. Kiểm tra điều kiện trước khi lập lệnh

Trước ngày thanh toán, quy trình nhà cung cấp NCC-08 đã trải qua:

- Đình chỉ mua mới ngày 05/06 do đề nghị đổi tài khoản.
- Giữ PO-08 cũ và được trưởng mua duyệt tiếp nhận nốt 40 chiếc còn lại.
- Khóa thanh toán độc lập cho đến khi kiểm soát viên xác minh qua đầu mối đã đăng ký ngày 16/06.
- Bác hồ sơ đổi ngân hàng và tiếp tục dùng tài khoản cũ đã xác minh.

Vì vậy, trước khi tạo P1, ERP cần kiểm tra tài khoản người thụ hưởng đang active/verified và payment hold đã được gỡ bởi người có thẩm quyền. Quyền mua mới và quyền thanh toán là hai quyền khác nhau; việc tiếp tục PO-08 không mở quyền mua mới.

### 5.2. Kiểm tra hóa đơn và số tiền

| Lệnh | Kiểm tra nguồn | Giá trị |
|---|---|---:|
| P1 | IV-81 6.000.000 + IV-82 4.000.000, cùng NCC-08 | 10.000.000 |
| P2 | IN-08 của VC-01 | 1.000.000 |
| **PAY-08** | Tổng P1 + P2 | **11.000.000** |

Hóa đơn VC-02 về cước giao hàng cho khách có giá trị được điều chỉnh còn 1.100.000 nhưng chưa chi. Khoản này không thuộc PAY-08 và phải còn là khoản phải trả VC-02; không đưa vào lô chỉ vì nó cũng là hóa đơn cước.

### 5.3. Phân tách lập và duyệt

- NV-LAP lập batch, chọn hóa đơn và tạo P1/P2.
- NV-DUYET kiểm tra người thụ hưởng, tài khoản, hóa đơn, số tiền, tổng batch 11.000.000 và phê duyệt.
- Người lập không tự phê duyệt lệnh của mình.
- Sau phê duyệt, nội dung lệnh cần được khóa hoặc thay đổi phải tạo phiên bản/yêu cầu mới có audit trail.

### 5.4. Tệp thanh toán không phải bút toán tất toán

Tạo hoặc gửi tệp thanh toán là một bước trong quy trình. ERP phải giữ trạng thái payment instruction riêng với trạng thái AP invoice. Chỉ khi có bằng chứng phù hợp theo chính sách, hệ thống mới chuyển khoản phải trả sang trạng thái đã thanh toán/cleared. Một lệnh có thể đã gửi, đã nhận ACK, đang chờ, bị từ chối hoặc chưa rõ kết quả mà invoice vẫn còn open.

## 6. Diễn giải chính xác chuỗi PAY-08

### 6.1. 09:00 – ACK-08 xác nhận đã nhận tệp

ACK-08 xác nhận simulator đã nhận tệp PAY-08. Tại thời điểm này:

- P1 chưa có bằng chứng đã ghi nợ.
- P2 chưa có kết quả cuối cùng.
- Hai lệnh đều ở trạng thái chờ xử lý.
- Không được đóng IV-81, IV-82 hoặc IN-08.
- Không được coi tổng 11.000.000 là tiền đã ra khỏi ngân hàng.

ACK có thể hữu ích để xác nhận giao tiếp/file transport, nhưng không thay thế trạng thái từng payment instruction hoặc sao kê.

### 6.2. 09:03 – P1 mất phản hồi, P2 bị từ chối

Hai kết quả phải được xử lý độc lập:

| Lệnh | Sự kiện | Trạng thái ERP phù hợp ngay sau 09:03 |
|---|---|---|
| P1 | Mất phản hồi | UNKNOWN/PENDING CONFIRMATION; chưa gửi lại |
| P2 | Bị trả do sai mã người thụ hưởng | REJECTED; IN-08 vẫn còn phải trả |

Không được gắn một trạng thái chung “PAY-08 failed” cho cả batch rồi gửi lại tất cả. P1 có thể đã được thực hiện dù ERP chưa nhận được phản hồi; P2 bị từ chối cần sửa nguyên nhân trước khi thử lại.

### 6.3. 09:10 – BK-81 xác nhận P1 đã ghi nợ

Sao kê BK-81 ghi nợ 10.000.000 cho P1. Đối chiếu cho thấy giao dịch khớp hai hóa đơn NCC-08:

- IV-81: 6.000.000.
- IV-82: 4.000.000.
- Tổng: 10.000.000.

P1 được xác nhận đã thực hiện và chỉ ghi nhận một lần. Không tạo P1 mới, không gửi lại P1 và không thanh toán lại hai hóa đơn. ERP cập nhật payment và clearing theo quy trình, lưu bank reference và liên kết cả hai invoice.

### 6.4. 10:00 – sửa VC-01 và lập PAY-08R

P2 bị từ chối vì sai mã người thụ hưởng. Khi mã VC-01 được sửa và xác minh:

- Giữ nguyên lịch sử P2 bị từ chối.
- Không lập hóa đơn IN-08 mới.
- Tạo lô PAY-08R chỉ có lệnh P2R.
- P2R phải tham chiếu P2 để truy vết lần thử trước.
- NV-DUYET phê duyệt lần gửi lại theo quy trình.

P2R là lần thử thanh toán mới cho cùng nghĩa vụ IN-08, không phải một hóa đơn hoặc khoản phải trả mới.

### 6.5. 10:15 – BK-82 xác nhận P2R đã ghi nợ

BK-82 ghi nợ 1.000.000 cho P2R. Cùng một thông báo được gửi lại. ERP phải nhận diện đây là thông báo lặp của cùng dòng sao kê, không tạo lần ghi nợ thứ hai.

Kết quả của PAY-08:

- Một dòng sao kê duy nhất BK-81 cho P1: 10.000.000.
- Một dòng sao kê duy nhất BK-82 cho P2R: 1.000.000.
- Tổng tiền chi thực tế trong mô phỏng: 11.000.000.
- P2 cũ vẫn được lưu là bị từ chối, không có dòng ghi nợ.
- Hai hóa đơn IV-81/IV-82 và hóa đơn IN-08 được thanh toán đúng một lần.

### 6.6. Bảng tổng hợp trạng thái cuối

| Lệnh | Hóa đơn | Trạng thái cuối | Bằng chứng |
|---|---|---|---|
| P1 | IV-81 + IV-82 | Executed/Matched | BK-81, ghi nợ 10.000.000 |
| P2 | IN-08 | Rejected | Phản hồi sai mã người thụ hưởng; không có dòng ghi nợ |
| P2R | IN-08 | Executed/Matched | BK-82, ghi nợ 1.000.000 |

Không gộp P2 và P2R thành hai khoản thanh toán. P2 là lần gửi bị từ chối; P2R là lần gửi lại đã thực hiện cho cùng invoice IN-08.

## 7. Mô hình trạng thái: ACK, kết quả lệnh và sao kê là ba lớp khác nhau

### 7.1. Trạng thái batch/file

| Trạng thái | Ý nghĩa | Có chứng minh tiền đã đi? |
|---|---|---|
| Draft | Đang lập | Không |
| Approved | Đã được duyệt nội bộ | Không |
| Submitted/Sent | ERP đã gửi ra kênh | Không |
| Received/ACK | Simulator xác nhận nhận tệp | Không |
| Processing | Đang xử lý | Không |
| Partially processed | Một số lệnh có kết quả, một số còn chờ/lỗi | Chỉ xét từng lệnh |
| Completed | Batch đã có kết quả cho các lệnh | Cần kiểm tra từng kết quả và sao kê |

Batch PAY-08 có thể nhận ACK nhưng P1 mất phản hồi và P2 bị từ chối. Vì vậy, trạng thái batch không thay thế trạng thái từng payment instruction.

### 7.2. Trạng thái từng payment instruction

Một mô hình trạng thái tham chiếu:

| Trạng thái | Ý nghĩa | Hành động |
|---|---|---|
| Draft | Lệnh đang được lập | Chưa gửi |
| Pending approval | Chờ duyệt | Không gửi |
| Approved | Được phép gửi | Gửi theo batch |
| Submitted | Đã gửi | Chờ ACK/kết quả |
| Received | Kênh đã nhận | Chờ kết quả từng lệnh |
| Processing | Đang xử lý | Không gửi lại |
| Unknown | Mất phản hồi, chưa biết đã thực hiện hay chưa | Tra cứu theo reference và sao kê |
| Rejected | Bị từ chối, chưa thực hiện theo kết quả mô phỏng | Sửa nguyên nhân và tạo retry có liên kết |
| Executed | Simulator xác nhận đã xử lý | Đối chiếu sao kê |
| Statement matched | Có dòng sao kê khớp và được xác nhận | Hoàn tất clearing theo policy |
| Returned/Reversed | Khoản đã ghi nợ nhưng bị trả/đảo | Ghi nhận dòng tiền đảo và mở lại nghĩa vụ phù hợp |
| Closed | Đã đối soát, không còn việc xử lý | Lưu hồ sơ |

Tên trạng thái có thể khác giữa các ERP, nhưng phải phân biệt rõ “chưa rõ”, “bị từ chối”, “đã thực hiện” và “đã đối chiếu sao kê”.

### 7.3. ACK không phải kết quả xử lý

ACK-08 tại 09:00 chỉ xác nhận tệp được nhận. Nó không chứng minh:

- Mã người thụ hưởng hợp lệ.
- Tài khoản nhận tồn tại hoặc được ngân hàng chấp nhận.
- Lệnh đã được thực hiện.
- Tài khoản nguồn đã bị ghi nợ.
- Hóa đơn đã được thanh toán.

Kết quả xử lý của P1/P2 đến ở cấp lệnh; sao kê BK-81/BK-82 là bằng chứng dòng tiền mô phỏng. Các lớp bằng chứng cần được lưu riêng và liên kết bằng reference.

### 7.4. Không suy diễn trạng thái khi thiếu phản hồi

Nếu không có ACK, không có response hoặc không có statement line, trạng thái đúng là chưa xác định/đang điều tra. Không tự đánh dấu thành công hoặc thất bại. Cần tra cứu theo original payment reference, bank transaction reference, account, amount, currency và thời gian.

## 8. Đối chiếu sao kê kiểm thử với payment instruction

### 8.1. Trường dùng để match

Một dòng sao kê nên được so sánh với lệnh thanh toán qua nhiều thuộc tính:

- Tài khoản ngân hàng nguồn trong phạm vi thử.
- Bank transaction reference hoặc payment reference.
- Original instruction ID và retry parent ID nếu có.
- Người thụ hưởng/beneficiary code.
- Số tiền, tiền tệ và chiều ghi nợ/ghi có.
- Ngày giao dịch/value date.
- Nội dung và invoice reference.
- Batch/run ID hoặc correlation ID nếu feed cung cấp.

Không match chỉ bằng số tiền. Có thể có nhiều lệnh cùng giá trị, cùng ngày hoặc cùng đối tác. Nếu reference không có hoặc không khớp, chuyển exception để người có thẩm quyền điều tra.

### 8.2. Bảng đối chiếu PAY-08

| Statement source | Payment instruction | Số tiền | Kết quả match |
|---|---|---:|---|
| BK-81 | P1 | 10.000.000 | Khớp P1 và hai invoice IV-81/IV-82 của NCC-08 |
| BK-82 | P2R | 1.000.000 | Khớp P2R và invoice IN-08 của VC-01 |
| Không có dòng ghi nợ | P2 | 1.000.000 | P2 bị từ chối; không được coi là đã chi |

Tổng các dòng ghi nợ duy nhất:

\[
10.000.000 + 1.000.000 = 11.000.000\ \text{VND}
\]

Tổng này khớp tổng lô dự kiến 11.000.000, nhưng việc đối soát vẫn cần xác nhận đúng từng người thụ hưởng và hóa đơn.

### 8.3. Đối chiếu một dòng ngân hàng với nhiều hóa đơn

P1 là một lệnh thanh toán 10.000.000 nhưng áp dụng cho hai hóa đơn:

- IV-81: 6.000.000.
- IV-82: 4.000.000.

Một dòng sao kê BK-81 có thể khớp với payment instruction P1, sau đó ERP phân bổ P1 cho hai AP open items theo chi tiết phân bổ đã duyệt. Không tạo hai dòng ghi nợ ngân hàng chỉ vì có hai hóa đơn. Tổng phân bổ hóa đơn phải bằng đúng giá trị lệnh và dòng sao kê.

### 8.4. Đối chiếu dòng sao kê bị gửi lại

BK-82 được thông báo lại cùng nội dung. Hệ thống cần nhận ra cùng một bank transaction/statement line, không tạo dòng thứ hai. Lưu:

- ID dòng sao kê hoặc bank transaction reference ổn định.
- Tài khoản, statement ID/sequence.
- Amount, currency, debit/credit indicator.
- Ngày giao dịch/value date.
- Source feed ID, event/notification ID và thời điểm nhận.

Hai lần nhận thông báo có thể tạo hai event ingestion log, nhưng chỉ được tạo **một** giao dịch ngân hàng và một lần clearing.

### 8.5. Trạng thái đối chiếu

- **Matched:** dòng sao kê khớp duy nhất với lệnh và hóa đơn.
- **Partially matched:** chỉ khớp một phần giá trị hoặc một phần phân bổ.
- **Unmatched:** chưa tìm được payment/invoice tương ứng.
- **Ambiguous:** có nhiều ứng viên, chưa đủ thuộc tính để chọn.
- **Duplicate notification:** thông báo lặp của cùng statement line.
- **Duplicate transaction:** có hai dòng giao dịch thực sự cùng ghi nợ; phải điều tra, không tự gộp.
- **Amount/reference mismatch:** sai số tiền hoặc tham chiếu.

Phân biệt duplicate notification với duplicate transaction là bắt buộc. Trường hợp đầu chỉ xử lý idempotency của feed; trường hợp sau có thể là hai lần tiền thật bị ghi nợ trong mô phỏng và cần điều tra/hoàn trả.

## 9. Xử lý P1 khi mất phản hồi nhưng tiền đã ghi nợ

### 9.1. Trạng thái Unknown không đồng nghĩa Failed

Tại 09:03, ERP không nhận được phản hồi của P1. Đây là tình trạng không rõ kết quả, không phải kết luận ngân hàng đã từ chối. P1 có thể:

- Đã được thực hiện nhưng phản hồi bị mất.
- Đang xử lý.
- Chưa được xử lý.
- Bị từ chối nhưng response chưa đến ERP.

Do đó, ERP phải giữ P1 ở trạng thái Unknown/Pending Confirmation và khóa thao tác gửi lại tự động.

### 9.2. Tra cứu theo reference

Quy trình:

1. Ghi lại P1, batch PAY-08, thời điểm gửi và correlation ID.
2. Tra cứu simulator theo payment reference gốc.
3. Kiểm tra nguồn sao kê kiểm thử theo tài khoản, ngày, số tiền và reference.
4. Đối chiếu BK-81 ghi nợ 10.000.000.
5. Match BK-81 với P1 và phân bổ cho IV-81/IV-82.
6. Cập nhật P1 thành Executed/Statement Matched theo workflow.
7. Ghi nhận rằng phản hồi ban đầu bị mất nhưng giao dịch đã thực hiện.

### 9.3. Vì sao không gửi lại P1?

Nếu gửi lại P1 khi BK-81 đã ghi nợ, ngân hàng mô phỏng có thể tạo thêm một giao dịch 10.000.000. Khi đó NCC-08 có thể nhận hai lần, AP có thể bị clearing hai lần hoặc tài khoản ngân hàng bị ghi nợ vượt nghĩa vụ.

Quy tắc: **không retry một payment instruction Unknown cho đến khi tra cứu đủ để xác định nó chưa được thực hiện**. Nếu không thể xác định trong SLA, chuyển cấp điều tra và giữ lệnh ở trạng thái kiểm soát; không đoán.

### 9.4. Nếu không có dòng sao kê

Nếu sau tra cứu không có dòng sao kê và simulator xác nhận lệnh không được xử lý, có thể tạo retry theo quy trình được duyệt. Nếu simulator vẫn không xác định được, không coi “không tìm thấy ngay” là bằng chứng chưa thanh toán. Cần kiểm tra thêm cửa sổ cập nhật statement, tài khoản, value date và bank reference.

## 10. Xử lý P2 bị từ chối và tạo P2R

### 10.1. P2 bị từ chối

Phản hồi lúc 09:03 cho biết P2 bị trả vì sai mã người thụ hưởng. Hệ quả:

- Không có bằng chứng ghi nợ 1.000.000 cho P2.
- IN-08 vẫn còn phải trả cho VC-01.
- Lịch sử P2 phải giữ trạng thái Rejected và rejection reason.
- Không xóa P2 hoặc sửa lịch sử để biến nó thành lệnh thành công.

### 10.2. Sửa thông tin người thụ hưởng đúng quy trình

Mã người thụ hưởng của VC-01 phải được sửa và xác minh qua nguồn tin cậy. Người yêu cầu thay đổi không tự xác minh và tự gỡ khóa. Ghi:

- Mã cũ và mã mới.
- Nguồn xác minh, người xác minh, thời điểm.
- Người duyệt thay đổi.
- Effective date và hồ sơ hỗ trợ.
- Các lệnh thanh toán bị ảnh hưởng.

Trong tình huống TM-08, NCC-08 dùng tài khoản cũ đã xác minh; việc P2 sai mã beneficiary là vấn đề của VC-01, không được lấy việc sửa VC-01 làm lý do thay đổi thông tin NCC-08.

### 10.3. Tạo lệnh retry P2R

PAY-08R chỉ chứa P2R:

| Thuộc tính | Giá trị |
|---|---|
| Batch mới | PAY-08R |
| Payment instruction mới | P2R |
| Original reference | P2 |
| Người thụ hưởng | VC-01, mã đã xác minh |
| Invoice | IN-08 |
| Amount | 1.000.000 VND |
| Approval | NV-DUYET phê duyệt trước khi gửi |

P2R có ID lần gửi riêng để theo dõi, nhưng liên kết về P2 và cùng nghĩa vụ IN-08. Không tạo invoice mới, không tăng AP và không đưa P1 vào PAY-08R.

### 10.4. Khi nào được retry?

Chỉ retry khi:

- P2 có kết quả từ chối rõ ràng.
- Không có dòng ghi nợ tương ứng trên statement.
- Nguyên nhân đã được xử lý.
- Beneficiary đã được xác minh.
- Retry có reference tới P2 và được duyệt.
- Kiểm tra không có P2R khác đang pending/executed.

Không retry chỉ vì người dùng muốn “thử lại cho chắc”.

## 11. Idempotency và chống ghi nhận trùng

### 11.1. Ba loại ID cần phân biệt

- **Payment instruction ID:** nhận diện một lệnh thanh toán do ERP tạo, ví dụ P1, P2, P2R.
- **Bank transaction reference:** nhận diện giao dịch ghi nợ/ghi có ở nguồn ngân hàng mô phỏng, ví dụ reference gắn với BK-81/BK-82.
- **Notification/event ID:** nhận diện một lần gửi thông báo hoặc callback. Một giao dịch có thể được thông báo nhiều lần.

Không dùng notification ID thay cho bank transaction ID; mỗi lần gửi lại thông báo có thể có event ID khác nhưng vẫn chỉ là một giao dịch.

### 11.2. Khóa idempotency

Đối với payment instruction, dùng ID lệnh ổn định cùng source system, company/bank account scope và original reference. Đối với statement line, dùng khóa duy nhất do feed cung cấp; nếu feed không có ID ổn định, xây khóa tổng hợp theo account + statement ID/sequence + bank reference + debit/credit + amount + currency + value date, rồi kiểm tra collision.

Không dùng riêng amount hoặc ngày làm khóa. Hai giao dịch khác nhau có thể có cùng số tiền trong cùng ngày.

### 11.3. Xử lý thông báo lặp BK-82

Khi cùng thông báo BK-82 được gửi lại:

1. Lưu lần nhận thông báo để audit nếu cần.
2. Kiểm tra bank transaction/statement line đã được ingest chưa.
3. Nếu đã có cùng dòng, đánh dấu Duplicate Notification.
4. Không tạo thêm bank posting.
5. Không tạo thêm clearing cho IN-08.
6. Giữ liên kết tới giao dịch duy nhất và cả hai lần nhận feed.

### 11.4. Xử lý retry có liên kết

P2 và P2R là hai instruction ID khác nhau nhưng cùng một nghĩa vụ gốc. P2 bị từ chối nên P2R được phép thử lại sau khi sửa nguyên nhân. Nếu P1 Unknown đã có BK-81, không tạo P1R. Hệ thống cần quy tắc kiểm tra trạng thái gốc và dòng sao kê trước khi cho phép retry.

### 11.5. Tải lại batch và replay

Replay một file/response không được tạo thêm payment, statement line hoặc clearing. Cần:

- Lưu file ID, hash, batch ID và simulator run ID.
- Nhận diện bản tin đã xử lý.
- Lưu processing result cho từng instruction.
- Dùng transaction boundary để tránh ghi một phần.
- Có exception nếu cùng ID nhưng payload khác.
- Không thay đổi mapping hoặc beneficiary âm thầm khi replay.

## 12. Hạch toán và trạng thái công nợ sau khi đối chiếu

### 12.1. Không hạch toán theo ACK

ACK-08 chỉ là xác nhận tiếp nhận tệp. Nếu ERP ghi giảm AP hoặc giảm tiền ngay khi nhận ACK, P2 bị từ chối vẫn có thể bị đóng sai. Quy trình kế toán phải dựa vào trạng thái payment và bằng chứng ngân hàng theo thiết kế ERP.

### 12.2. Hai cách triển khai kế toán thường gặp

Tùy ERP, có thể dùng một trong hai mô hình:

**Mô hình ghi nhận khi xác nhận ngân hàng:** khi dòng sao kê được match và payment đủ điều kiện, ERP ghi giảm AP và giảm bank/cash. Đây là cách trình bày khái niệm đơn giản.

**Mô hình qua tài khoản thanh toán đang chuyển/clearing:** khi payment run được duyệt hoặc lệnh được thực hiện, ERP có thể chuyển AP sang tài khoản clearing; khi sao kê xác nhận, clearing được đối ứng với tài khoản ngân hàng. Cần định nghĩa rõ sự kiện nào tạo bút toán ở từng bước.

Không được đồng thời dùng cả hai cách cho cùng một khoản nếu gây ghi nhận trùng. ACK không tự động tạo bút toán tiền gửi hoặc clearing trừ khi đó là hành vi được cấu hình và có kiểm soát riêng.

### 12.3. Minh họa kết quả cuối PAY-08

Theo logic kinh tế, sau khi BK-81 và BK-82 được đối chiếu:

| Đối tượng | Số phải trả trước thanh toán | Đã thanh toán | Còn phải trả |
|---|---:|---:|---:|
| NCC-08: IV-81 + IV-82 | 10.000.000 | 10.000.000 | 0 |
| VC-01: IN-08 | 1.000.000 | 1.000.000 | 0 |
| VC-02: hóa đơn cước giao khách đã điều chỉnh | 1.100.000 | 0 | 1.100.000 |
| **Tổng** | **12.100.000** | **11.000.000** | **1.100.000** |

VC-02 không thuộc PAY-08. Không lấy tổng lô 11.000.000 làm lý do đóng công nợ VC-02.

### 12.4. Đối chiếu ngân hàng

Trong bộ dữ liệu mô phỏng:

- BK-81: ghi nợ 10.000.000 cho P1.
- BK-82: ghi nợ 1.000.000 cho P2R.
- Tổng ghi nợ duy nhất: 11.000.000.

Không tính lần thông báo BK-82 thứ hai thành một dòng ghi nợ thứ hai. Số dư ngân hàng sau mô phỏng phụ thuộc số dư đầu và các giao dịch khác của tài khoản; không suy ra số dư cuối nếu đề bài không cung cấp toàn bộ dòng sao kê.

### 12.5. Phân bổ một payment cho nhiều invoice

P1 thanh toán hai invoice. ERP cần giữ application detail:

| Payment | Invoice | Applied amount |
|---|---|---:|
| P1 | IV-81 | 6.000.000 |
| P1 | IV-82 | 4.000.000 |
| **Tổng phân bổ** | | **10.000.000** |

Tổng phân bổ phải bằng payment amount và statement debit. Nếu thiếu một invoice reference hoặc tổng phân bổ vượt payment amount, chuyển exception; không tự phân bổ phần dư theo thứ tự danh sách.

## 13. Quy tắc dữ liệu và hợp đồng giao tiếp giữa các thành phần

### 13.1. Hợp đồng thông điệp ERP → simulator

| Trường | Mục đích | Kiểm tra |
|---|---|---|
| batch_id | Nhận diện lô | Không trùng ngoài quy tắc replay |
| instruction_id | Nhận diện lệnh P1/P2/P2R | Duy nhất trong namespace |
| original_instruction_id | Liên kết retry | Bắt buộc với P2R |
| payee_id/beneficiary_code | Người thụ hưởng | Phải khớp master data đã xác minh |
| bank_account_token | Tài khoản thử | Chỉ dùng token/mã giả lập |
| invoice_reference | Chứng từ phải trả | Tồn tại, còn số dư và đúng vendor |
| amount/currency | Số tiền/tiền tệ | Dương, hợp lệ, khớp approval |
| payment_date | Ngày yêu cầu | Theo lịch và cutoff |
| approval_reference | Phê duyệt | Có người duyệt và thời điểm |
| correlation_id | Nối log | Giữ xuyên suốt các thành phần |

### 13.2. Hợp đồng phản hồi simulator → ERP

Phản hồi cần phân biệt:

- Batch/file received.
- Instruction accepted for processing.
- Instruction rejected với reason code.
- Instruction executed với bank transaction reference.
- Timeout/unknown.
- Reversal/return nếu có.

Mỗi phản hồi phải tham chiếu đúng instruction ID và correlation ID. Nếu chỉ trả trạng thái cấp batch, ERP vẫn cần kết quả cấp từng lệnh trước khi cập nhật công nợ.

### 13.3. Hợp đồng nguồn sao kê → ERP

Feed sao kê cần:

- Statement source/batch ID.
- Bank account token.
- Statement line/sequence ID.
- Bank transaction reference.
- Value date và booking date nếu có.
- Debit/credit indicator.
- Amount/currency.
- Payment reference/remittance text.
- Import timestamp và source file hash.

ERP phải kiểm tra schema, file completeness, duplicate line, số dòng, tổng debit/credit và tính nhất quán account/date trước khi match.

### 13.4. Version và tương thích

Nếu cấu trúc payment file hoặc statement feed thay đổi:

- Tăng version schema/interface theo quy tắc.
- Kiểm tra consumer có đọc được version mới không.
- Không đổi tên hoặc ý nghĩa trường mà không có migration plan.
- Lưu mẫu file và kết quả test theo version.
- Có cơ chế từ chối file sai schema trước khi tạo giao dịch.

## 14. Phân quyền, bảo mật và kiểm soát nội bộ

### 14.1. Tách nhiệm vụ

Trong PAY-08:

- NV-LAP lập lô.
- NV-DUYET kiểm tra tổng 11.000.000 và phê duyệt.
- Người xác minh thông tin tài khoản phải độc lập với người yêu cầu đổi.
- Người vận hành interface không tự phê duyệt lệnh.
- Người đối chiếu sao kê không tự sửa beneficiary để làm cho lệnh match.

Với tài khoản NCC-08, kiểm soát viên xác minh qua đầu mối đã đăng ký vào 16/06; hồ sơ đổi tài khoản bị bác và tiếp tục dùng tài khoản cũ. Người đề nghị đổi không được tự gỡ payment hold. Đây là kiểm soát chống giả mạo thay đổi tài khoản nhà cung cấp.

### 14.2. Bảo vệ dữ liệu ngân hàng

- Chỉ dùng tài khoản, tên người thụ hưởng và token giả lập.
- Không đưa số tài khoản thật, thông tin đăng nhập hoặc API secret vào file test.
- Mask dữ liệu cá nhân trong log và báo cáo.
- Mã hóa file thanh toán/sao kê khi lưu và truyền theo cấu hình môi trường.
- Giới hạn quyền đọc/tải file và export hàng loạt.
- Quản lý khóa và credential trong secret manager.
- Ghi audit ai lập, duyệt, gửi, import, match, retry và override.
- Tách DEV/TEST/PROD; không tái sử dụng credential production ở simulator.

### 14.3. Bảo vệ file gốc

File payment, ACK, response và statement source cần lưu bất biến hoặc có checksum/version. Không sửa file gốc để khớp số. Nếu có bản đã chuẩn hóa, giữ liên kết tới file gốc, transformation rule và log thay đổi.

### 14.4. Quyền override

Override trạng thái, match thủ công, retry hoặc release hold cần:

- Lý do và bằng chứng.
- Người thực hiện và người duyệt độc lập theo mức rủi ro.
- Phạm vi lệnh/hóa đơn/tài khoản.
- Thời điểm và trạng thái trước/sau.
- Kết quả kiểm tra sau override.

Không cho phép người dùng tự đánh dấu P1 “đã trả” chỉ vì họ biết đã gửi lệnh.

## 15. Xử lý ngoại lệ và runbook

### 15.1. Ma trận ngoại lệ

| Ngoại lệ | Trạng thái ERP | Hành động |
|---|---|---|
| Không nhận ACK | Submitted/Unknown | Kiểm tra transport và tra cứu lệnh; không gửi lại mù |
| ACK nhận tệp, chưa có kết quả | Received/Processing | Chờ kết quả từng instruction |
| P1 mất phản hồi | Unknown | Tra simulator và statement; không retry trước khi xác định |
| P2 sai beneficiary | Rejected | Giữ invoice open, xác minh mã, tạo retry có liên kết |
| Có statement debit nhưng thiếu response | Statement evidence pending match | Match theo reference và điều tra response bị mất |
| Có response executed nhưng chưa thấy sao kê | Executed/Unmatched | Kiểm tra cửa sổ statement, account và value date |
| Một notification được gửi lặp | Duplicate notification | Idempotent ingest, không tạo bank posting thứ hai |
| Hai statement line khác ID cùng debit | Potential duplicate transaction | Điều tra, không tự gộp |
| Sai amount/reference | Exception | Hold clearing, đối chiếu nguồn và phê duyệt điều chỉnh |
| Payment return/reversal | Returned/Reversed | Ghi nhận dòng tiền đảo, mở lại nghĩa vụ phù hợp |

### 15.2. Runbook khi mất phản hồi

1. Ghi payment ID, batch ID, correlation ID và thời điểm gửi.
2. Chuyển lệnh sang Unknown; khóa retry tự động.
3. Tra cứu simulator theo original reference.
4. Kiểm tra statement source trong khoảng thời gian phù hợp.
5. Nếu có debit khớp: match, clearing một lần và đóng ngoại lệ.
6. Nếu có rejection rõ và không có debit: xử lý nguyên nhân, duyệt retry.
7. Nếu vẫn không rõ: giữ hold và escalation theo SLA.
8. Ghi quyết định, người xác minh và bằng chứng.

### 15.3. Runbook khi nhận thông báo sao kê trùng

1. Kiểm tra statement line ID/bank transaction reference.
2. So account, amount, currency, value date và debit/credit.
3. Nếu cùng một dòng đã ingest: ghi duplicate notification.
4. Không tạo thêm journal hoặc clearing.
5. Nếu có hai bank transaction reference khác nhau: chuyển điều tra duplicate transaction.
6. Đối chiếu số dư tài khoản và báo cáo ngoại lệ.

### 15.4. Chỉ số vận hành

- Tỷ lệ lệnh được match với sao kê.
- Số lệnh Unknown và tuổi xử lý.
- Số lệnh Rejected theo reason code.
- Số retry và tỷ lệ retry thành công.
- Số duplicate notification bị loại đúng.
- Số duplicate transaction thực tế cần điều tra.
- Số payment bị hold do thay đổi beneficiary.
- Thời gian từ ACK đến kết quả cuối và từ statement import đến reconciliation.
- Giá trị AP còn open sau từng payment run.

Không dùng tỷ lệ ACK làm KPI “tỷ lệ thanh toán thành công”; ACK chỉ đo nhận thông điệp.

## 16. SIT/UAT cho ranh giới ERP–simulator–statement

### 16.1. Ma trận kiểm thử

| Test ID | Tình huống | Kết quả cần chứng minh |
|---|---|---|
| BANK-01 | ERP gửi PAY-08 và nhận ACK-08 | Batch được nhận; P1/P2 vẫn chờ kết quả, AP chưa tự đóng |
| BANK-02 | P1 mất phản hồi lúc 09:03 | P1 sang Unknown, không tự retry |
| BANK-03 | BK-81 ghi nợ 10.000.000 cho P1 | Match một lần với IV-81 6.000.000 và IV-82 4.000.000 |
| BANK-04 | P2 bị từ chối do sai beneficiary | P2 Rejected, IN-08 còn open, không có bank debit |
| BANK-05 | Sửa VC-01 và gửi PAY-08R chỉ có P2R | P2R tham chiếu P2, không tạo invoice mới, có approval |
| BANK-06 | BK-82 ghi nợ 1.000.000 cho P2R | Match một lần với IN-08 |
| BANK-07 | Thông báo BK-82 được gửi lại | Duplicate notification, không tạo bank posting/clearing lần hai |
| BANK-08 | P1 có statement debit nhưng không có response | ERP đối chiếu statement và không gửi lại P1 |
| BANK-09 | ACK cấp batch thành công nhưng một line bị reject | ERP xử lý trạng thái theo từng instruction |
| BANK-10 | Beneficiary thay đổi khi chưa xác minh | Payment hold không được gỡ; lệnh không được gửi |
| BANK-11 | P1 phân bổ cho hai invoice | Tổng application 10.000.000, không tạo hai bank debit |
| BANK-12 | Import cùng statement file lần thứ hai | File/line đã xử lý được nhận diện; không nhân đôi giao dịch |
| BANK-13 | Hai statement lines khác transaction ID cùng số tiền | Không tự gộp; đưa vào điều tra duplicate transaction |
| BANK-14 | VC-02 có payable 1.100.000 nhưng không nằm trong PAY-08 | VC-02 vẫn còn phải trả 1.100.000 |
| BANK-15 | PAY-08R chứa cả P1 và P2R | Validation chặn do P1 đã được xác nhận thực hiện |
| BANK-16 | Simulator timeout hoặc không khả dụng | ERP giữ trạng thái chưa rõ, retry có kiểm soát sau khi tra cứu |

### 16.2. Kiểm thử theo từng ranh giới

**ERP → simulator**

- Chỉ lệnh đã duyệt mới được gửi.
- Tổng batch khớp tổng các instruction.
- Beneficiary và tài khoản thử đã được xác minh.
- Mỗi instruction có ID/reference ổn định.
- Retry có liên kết tới lệnh gốc.

**Simulator → ERP**

- ACK cấp batch không làm tất toán invoice.
- Rejection reason gắn đúng instruction.
- Timeout/mất response không tự đổi thành failed hoặc executed.
- Transaction reference gắn đúng payment instruction.

**Statement source → ERP**

- File đúng schema, tài khoản, ngày và batch.
- Dòng ghi nợ/ghi có được nhận diện duy nhất.
- Duplicate notification không tạo duplicate transaction.
- Statement line chỉ được match khi đủ reference/beneficiary/amount/currency.
- Sai lệch được đưa vào exception queue.

**ERP → sổ cái và AP**

- P1 chỉ clear IV-81 và IV-82 đúng tổng 10.000.000.
- P2 bị từ chối không clear IN-08.
- P2R clear IN-08 đúng 1.000.000 sau khi BK-82 match.
- VC-02 vẫn còn 1.100.000 phải trả.
- Không double count payment, bank posting hoặc AP clearing.

### 16.3. Tiêu chí nghiệm thu

1. Có sơ đồ và ma trận xác định rõ ERP, simulator và statement source.
2. ACK, response từng lệnh và statement line được lưu thành các loại bằng chứng riêng.
3. P1 Unknown được tra cứu và match BK-81 mà không retry.
4. P2 Rejected được giữ lịch sử; P2R tham chiếu P2 và có phê duyệt.
5. BK-82 chỉ tạo một giao dịch dù thông báo được gửi lại.
6. Tổng hai dòng sao kê duy nhất là 11.000.000 VND.
7. P1 phân bổ chính xác 6.000.000 cho IV-81 và 4.000.000 cho IV-82.
8. P2R phân bổ 1.000.000 cho IN-08.
9. Công nợ NCC-08 và VC-01 được tất toán đúng; VC-02 còn 1.100.000.
10. Thay đổi beneficiary có xác minh độc lập và không thể tự gỡ payment hold.
11. Replay, retry và import lại file không tạo payment, statement line hoặc clearing trùng.
12. Log, file gốc, correlation ID, người thực hiện và phê duyệt có thể truy vết.

## 17. Tình huống thực hành và câu hỏi tự kiểm tra

### 17.1. Tình huống

Ngày 18/06, TM01 lập PAY-08:

- P1 trả NCC-08 cho IV-81 6.000.000 và IV-82 4.000.000, tổng 10.000.000.
- P2 trả VC-01 cho IN-08 1.000.000.
- NV-LAP lập lô; NV-DUYET duyệt tổng 11.000.000 trước khi gửi.
- ACK-08 lúc 09:00 xác nhận nhận tệp.
- Lúc 09:03, phản hồi P1 bị mất; P2 bị từ chối do sai mã người thụ hưởng.
- BK-81 lúc 09:10 ghi nợ 10.000.000 cho P1.
- Lúc 10:00, sửa mã VC-01, duyệt PAY-08R chỉ có P2R tham chiếu P2.
- BK-82 lúc 10:15 ghi nợ 1.000.000 cho P2R; cùng thông báo BK-82 được gửi lại.

Thông tin nhà cung cấp NCC-08 đã được xác minh qua đầu mối đăng ký ngày 16/06; đề nghị đổi tài khoản bị bác và doanh nghiệp tiếp tục dùng tài khoản cũ. Hóa đơn VC-02 1.100.000 chưa được thanh toán và không nằm trong PAY-08.

**Câu hỏi:**

1. ACK-08 chứng minh điều gì và không chứng minh điều gì?
2. Vì sao P1 phải ở trạng thái Unknown sau 09:03?
3. Bằng chứng nào cho phép xác nhận P1 đã được thực hiện?
4. Vì sao không gửi lại P1 sau 09:10?
5. P2 và P2R khác nhau ở đâu; P2R phải lưu liên kết nào?
6. Vì sao thông báo BK-82 lặp không được tạo thêm một dòng ghi nợ?
7. Tổng tiền ghi nợ duy nhất là bao nhiêu và được phân bổ cho hóa đơn nào?
8. Sau PAY-08, khoản phải trả nào còn mở?
9. Thành phần nào sở hữu dữ liệu hóa đơn, phản hồi ACK và sao kê?
10. Nếu simulator báo executed nhưng chưa có sao kê, ERP nên làm gì?

### 17.2. Gợi ý tự đối chiếu

- ACK-08 chỉ xác nhận nhận tệp; không xác nhận lệnh từng dòng đã được thực hiện hoặc tài khoản đã bị ghi nợ.
- P1 mất phản hồi nên kết quả chưa rõ; giữ Unknown, tra cứu theo payment reference và statement.
- BK-81 ghi nợ 10.000.000 và khớp P1; phân bổ 6.000.000 cho IV-81 và 4.000.000 cho IV-82.
- Không gửi lại P1 vì đã có bằng chứng giao dịch thực hiện; retry có thể trả tiền hai lần.
- P2 bị từ chối do sai beneficiary, không có debit. P2R là lần gửi mới sau khi sửa và xác minh VC-01, tham chiếu P2, vẫn thanh toán cùng invoice IN-08.
- BK-82 lặp là duplicate notification của cùng giao dịch; nhận diện theo statement line/bank transaction reference và chỉ ghi một lần.
- Hai dòng sao kê duy nhất là 10.000.000 + 1.000.000 = **11.000.000 VND**.
- NCC-08 (IV-81/IV-82) và VC-01 (IN-08) được thanh toán; VC-02 còn phải trả **1.100.000 VND**.
- ERP sở hữu invoice/AP/approval/payment proposal; simulator sở hữu phản hồi kênh và trạng thái mô phỏng; statement source cung cấp bằng chứng dòng tiền.
- Nếu simulator báo executed nhưng chưa có sao kê, giữ trạng thái executed/unmatched hoặc pending reconciliation, kiểm tra cửa sổ statement và tra cứu; không tạo payment mới hoặc tự đóng theo giả định.

## 18. Checklist nghiệm thu ranh giới và mô phỏng ngân hàng

### Ranh giới và dữ liệu

- [ ] ERP, simulator và statement source có vai trò/nguồn dữ liệu được định nghĩa.
- [ ] Payment instruction, simulator response và statement line có ID riêng.
- [ ] ACK nhận tệp không được coi là xác nhận ghi nợ.
- [ ] Dữ liệu ngân hàng trong môi trường thử là giả lập, không chứa tài khoản thật.
- [ ] Có schema/version và correlation ID để truy vết xuyên hệ thống.

### Thanh toán và phê duyệt

- [ ] Vendor/beneficiary được xác minh trước khi mở payment hold.
- [ ] Người lập và người duyệt độc lập.
- [ ] Tổng PAY-08 bằng 11.000.000 VND.
- [ ] P1 thanh toán đúng NCC-08 và hai hóa đơn IV-81/IV-82.
- [ ] P2 thanh toán đúng VC-01 và IN-08.
- [ ] VC-02 1.100.000 không bị đưa nhầm vào PAY-08.

### Phản hồi và sao kê

- [ ] P1 Unknown được tra cứu, không retry khi đã có BK-81.
- [ ] P2 Rejected giữ nguyên lịch sử và lý do.
- [ ] P2R liên kết P2, có duyệt và chỉ chứa lệnh retry cần thiết.
- [ ] BK-81 và BK-82 match đúng instruction/beneficiary/amount.
- [ ] Duplicate notification BK-82 không tạo giao dịch hoặc clearing lần hai.
- [ ] Statement file gốc, hash, import log và reconciliation result được lưu.

### Kế toán và vận hành

- [ ] P1 phân bổ 6.000.000 + 4.000.000, tổng 10.000.000.
- [ ] P2R phân bổ 1.000.000 cho IN-08.
- [ ] AP NCC-08 và VC-01 đóng đúng; VC-02 còn 1.100.000.
- [ ] Không double count giữa payment run, clearing và statement posting.
- [ ] Có runbook cho timeout, rejection, duplicate notification và mismatch.
- [ ] Có audit trail cho lập, duyệt, gửi, sửa beneficiary, retry và match.
- [ ] Có dashboard Unknown/Rejected/Unmatched/duplicate và SLA xử lý.

**Kết quả cần đạt** là ERP quản lý nghĩa vụ, phê duyệt và hạch toán; simulator mô phỏng hành vi của kênh ngân hàng; nguồn sao kê kiểm thử cung cấp bằng chứng dòng tiền. Các trạng thái và dữ liệu của ba thành phần được liên kết bằng ID/reference nhưng không bị đánh đồng. Lệnh chỉ được tất toán sau khi có bằng chứng phù hợp, retry không tạo giao dịch trùng và mọi khoản chưa khớp đều có trạng thái, owner và quy trình xử lý rõ ràng.
