# Nghiệm thu công ty thương mại có hàng trả lại và giao dịch nội bộ lệch kỳ trên cùng bộ chứng từ

## 1. Mục tiêu và ranh giới nghiệm thu

Một báo cáo tổng hợp cân bằng chưa đủ chứng minh chu trình thương mại đã đúng. Tồn có thể đúng tổng nhưng sai kiện; phải thu có thể đúng số cuối nhưng giảm hai lần một phiếu trả; công nợ nội bộ có thể khớp sau khi người kiểm thử đổi bộ lọc sang tháng sau mà chưa sửa sai lệch khóa sổ.

Bài thực hành này dùng bộ dữ liệu giả lập **TM-08** để nghiệm thu liên kết mua hàng, kho, bán hàng, vận tải và kế toán trong phạm vi SAP Functional. Nhánh **IC-08** dùng cùng hồ sơ nghiệm thu để kiểm tra giao dịch giữa hai pháp nhân bị ghi nhận khác kỳ. Hai nhánh có dấu vết chứng từ riêng, không được gộp số kiểm soát một cách tùy tiện.

Sau bài học, người học cần:

- Truy từ chứng từ nguồn đến số lượng, giá trị hàng tồn và bút toán liên quan.
- Chứng minh hàng trả lại chỉ làm tăng tồn và giảm phải thu một lần.
- Phân biệt cước mua làm tăng giá nhập với cước giao khách là chi phí bán hàng.
- Đối chiếu hóa đơn, thanh toán và sao kê mà không ghi trùng chi phí.
- Giải thích, sửa có phê duyệt và kiểm tra lại chênh lệch nội bộ tại đúng ngày khóa sổ.
- Lập kết luận nghiệm thu dựa trên bằng chứng ở từng lớp, không chỉ dựa vào một trạng thái hoàn thành.

Đây là hướng dẫn xây dựng và kiểm tra kịch bản trên môi trường thử. Các mã TM01, K01, PO-08, HU-81, IC-08 là định danh nghiệp vụ giả lập, không phải mã đối tượng hoặc số chứng từ SAP mặc định. Bài viết không khẳng định đã chạy các thao tác trên một hệ thống SAP thực tế.

## 2. Chuẩn hóa hệ thống thử trước khi nạp chứng từ

### 2.1. Bản đồ cấu hình phải được ghi nhận

Chọn đúng hệ thống, phiên bản và cách triển khai, rồi hoàn thành bảng sau trước khi kiểm thử. Không lấy một đường dẫn cấu hình hoặc tên ứng dụng của phiên bản khác làm bằng chứng cho môi trường đang nghiệm thu.

| Thành phần | Nội dung phải xác nhận | Lý do |
|---|---|---|
| Pháp nhân và company code | Ánh xạ TM01, TM02; lịch tài chính; kỳ tháng 06/2026 | Tránh cộng nhầm số của hai sổ |
| Kho và tổ chức logistics | Ánh xạ K01, A01, A02; batch L8; cơ chế quản lý HU | Phải truy được từng vị trí và kiện |
| Phạm vi kho | IM, Stock Room Management hay EWM; hình thức tích hợp nếu dùng EWM | Không mặc định mọi hệ thống có cùng luồng chứng từ |
| Mua và bán | Tổ chức mua M01, khu vực bán; quan hệ với company code | Giữ đúng phạm vi khóa mua và chứng từ bán |
| Định giá HH-08 | Price control, đơn vị tính, quy tắc ghi nhận hàng trả | Giải thích được số giá trị bên cạnh số lượng |
| Cước mua | Cách ghi IN-08 và cách phân bổ cuối kỳ được phê duyệt | Không áp toàn bộ cước vào hàng còn lại |
| Thu và chi | Tài khoản đối tác, tài khoản tiền và tài khoản trung gian | Tách thanh toán, ghi sổ và đối chiếu ngân hàng |
| Nội bộ | Định danh đối tác giao dịch, ánh xạ TM01 ↔ TM02 | Matching đúng hai bên |
| Kỳ và giờ | Ngày hạch toán, ngày chứng từ, thời điểm phát sinh và nhận tin | Bảo vệ cutoff tại 30/06 |
| Quyền | Người lập, xác minh, phê duyệt, đối chiếu | Không cho người đề nghị tự duyệt ngoại lệ |

Nếu dùng ICMR hoặc Group Reporting, ghi rõ đã kích hoạt và cấu hình phần nào. Nếu chưa có, bảng đối chiếu hai sổ vẫn là bằng chứng nghiệp vụ; không gọi bảng tính đó là kết quả chạy ICMR.

### 2.2. Những điều không được mặc định

- Không mặc định HH-08 dùng giá bình quân di động hoặc giá tiêu chuẩn.
- Không mặc định một hóa đơn cước đến muộn tự phân bổ đúng cho cả phần đã bán.
- Không mặc định hàng trả vào kho đã đồng nghĩa với khả dụng để bán hoặc đã có credit memo.
- Không mặc định trạng thái thông điệp thành công đồng nghĩa với bút toán đã ghi.
- Không mặc định việc đối chiếu công nợ nội bộ sẽ tự sửa ngày hạch toán hai bên.

SAP có các cách xử lý chi phí giao nhận khác nhau tùy cấu hình và kiểm soát giá. Chẳng hạn, chi phí ngoài kế hoạch có thể được phân bổ vào dòng hóa đơn hoặc ghi tài khoản riêng; việc tác động đến tồn còn phụ thuộc price control và độ bao phủ tồn. Vì vậy, số cuối kỳ trong bài là **yêu cầu định giá của dữ liệu thử**, cần một cầu nối hạch toán hợp lệ trên hệ thống được chọn, không phải lời khẳng định rằng chỉ ghi IN-08 là SAP tự cho đúng toàn bộ kết quả. [SAP Learning: Entering Delivery Costs](https://learning.sap.com/courses/invoice-verification-in-sap-s-4hana/entering-delivery-costs-1)

## 3. Dữ liệu cần dùng

### 3.1. Phạm vi ca chính TM-08

- Công ty TM01, kho K01, tháng 06/2026, giờ Việt Nam.
- Thời điểm khóa sổ: **23:59 ngày 30/06/2026**.
- Đơn vị tiền VND; ca chính bỏ qua thuế, chiết khấu và chênh lệch tỷ giá.
- Hàng HH-08 tính theo chiếc; tồn đầu, phải thu và phải trả của ca chính bằng 0.
- Giá mua 100.000 đồng/chiếc, giá bán 160.000 đồng/chiếc.
- Hàng trả lại đủ điều kiện bán sau kiểm tra theo quy trình thử.
- Cước mua phân bổ theo lượng cho toàn bộ lô, kể cả hàng đã bán.
- Tiền đầu kỳ 20.000.000 đồng dùng cho bảng cân đối giản lược.

Nhật ký nguồn:

| Ngày | Mã tham chiếu | Dữ kiện |
|---|---|---|
| 01/06 | PR-08 | Nhu cầu mua 100 chiếc đã được duyệt |
| 02/06 | PO-08 | Đặt NCC-08 100 chiếc, tổng 10.000.000 |
| 04/06 | GR-81, IV-81 | Nhập 60 chiếc L8 vào HU-81 tại A01; hóa đơn 6.000.000 chưa trả |
| 05/06 | HOLD-08 | Khóa mua mới do đề nghị đổi tài khoản; PO-08 còn mở 40 |
| 07/06 | GR-82, IV-82 | Được duyệt tiếp tục đơn cũ; nhập 40 chiếc vào HU-82 tại A02; hóa đơn 4.000.000 |
| 09/06 | SO-08 | Bán chịu 75 chiếc cho KH-08, tổng tiền hàng 12.000.000 |
| 10/06 | DL-81, FO-81 | Giao 50 chiếc từ A01 |
| 11/06 | DL-82, FO-82 | Giao 25 chiếc từ A02 |
| 12/06, 07:30 | DL-82 về ERP | Phiếu xuất thực tế 11/06 mới tới ERP; phải về trước RT-08 |
| 12/06, 08:00 | AR-08 | Một hóa đơn 12.000.000 cho hai lần giao |
| 12/06, 10:00 | RT-08, CM-08 | Nhận trả 5 chiếc từ DL-82 vào HU-RT08 tại A02; giảm phải thu 800.000 |
| 15/06 | IN-08 | Cước mua của VC-01: 1.000.000 cho toàn bộ 100 chiếc |
| 18/06 | PAY-08 | Thanh toán thử NCC-08 và VC-01 theo chuỗi kết quả bên dưới |
| 20/06 | RC-08 | Thu KH-08 8.000.000, tham chiếu AR-08 |

Cước giao khách của VC-02 được xác định theo:

```text
Cước mỗi chuyến = 200.000 + 8.000 × kg thực giao + 50.000 phụ phí
FO-81 chở 50 kg
FO-82 chở 25 kg
VC-02 đòi tổng 1.150.000 do tính lặp một phụ phí
Chỉ chấp nhận hóa đơn đã điều chỉnh về đúng số được duyệt
Khoản cước giao khách chưa thanh toán cuối kỳ
```

Mỗi chiếc nặng 1 kg; xe chở tối đa 50 kg. Không lấy hàng trả sau giao để sửa ngược số kg thực giao của FO-82 nếu không có sự kiện vận tải và thỏa thuận tính cước khác. Ca này không cung cấp một chuyến thu hồi riêng để tự tính thêm.

### 3.2. Kiểm soát đối tác và thanh toán liên quan

NCC-08 có hồ sơ thử DK08, tài khoản TK08 và quyền bán HH-08 cho M01 đến 30/06. Hồ sơ NCC-88 có cùng DK08 nhưng tài khoản khác phải chuyển xác minh, không tự tạo đối tác mới để né kiểm soát.

HOLD-08 chặn mua mới nhưng được phê duyệt cho nhận nốt PO-08. Khóa thanh toán độc lập được giữ đến khi kiểm soát viên xác minh ngày 16/06. Đề nghị đổi ngân hàng bị bác; chỉ dùng tài khoản cũ đã xác minh. Tách người yêu cầu, người xác minh và người duyệt.

PAY-08 là tệp mô phỏng, không dùng tài khoản thật:

| Mốc | Dữ kiện |
|---|---|
| Lập và duyệt | P1 trả NCC-08 10.000.000 cho IV-81/IV-82; P2 trả VC-01 1.000.000 cho IN-08 |
| 09:00 ngày 18/06 | ACK-08 chỉ xác nhận đã nhận tệp |
| 09:03 | Mất phản hồi P1; P2 bị trả vì sai mã thụ hưởng |
| 09:10 | BK-81 ghi nợ P1 10.000.000 |
| 10:00 | Duyệt PAY-08R chỉ chứa P2R, tham chiếu P2 |
| 10:15 | BK-82 ghi nợ P2R 1.000.000; cùng thông báo được gửi lại |

Trạng thái ACK, kết quả từng lệnh, chứng từ thanh toán và dòng sao kê là bốn bằng chứng khác nhau. Trong hệ thống thử có thể có tài khoản ngân hàng trung gian; không áp đặt rằng thời điểm giảm open item phải trùng thời điểm nhận sao kê. Kết quả cuối cùng phải đối chiếu được cả công nợ và tiền, đồng thời thể hiện P2 bị từ chối đã được xử lý đúng.

### 3.3. Nhánh nội bộ IC-08

Nhánh này dùng **HH-IC**, không dùng HH-08 và không gắn vào công nợ KH-08:

- TM01 bán cho TM02 10 chiếc, giá 200.000 đồng/chiếc.
- Theo điều kiện riêng của bài thử, quyền kiểm soát chuyển khi bàn giao cho nhà vận tải ngày 30/06.
- TM01 ghi phải thu nội bộ 2.000.000 trong ngày 30/06.
- Lịch nguồn TM02 chỉ ghi nhận hàng và phải trả ngày 01/07.
- Trước khóa sổ tháng 6, kế toán TM02 phê duyệt bổ sung hàng đang chuyển và phải trả nội bộ, cùng 2.000.000.
- Ngày 01/07 chuyển hàng đang đi đường sang tồn tại kho. Nếu luồng nhận tự sinh phải trả thì phải hoàn nhập bút toán tạm trước khi ghi chính thức; không giữ hai khoản nợ.

Giá 200.000 là giá giao dịch nội bộ được đề cung cấp, không phải giá vốn HH-IC của TM01. Không có dữ kiện để tính lãi chưa thực hiện, giá vốn bên bán hoặc bảng cân đối đầy đủ của nhánh IC-08.

## 4. Tổ chức hồ sơ bằng chứng chung

“Cùng bộ chứng từ” nghĩa là có một hồ sơ nghiệm thu liên kết xuyên quy trình, không phải biến mọi số liệu thành một chứng từ gộp hay một khoản phải thu chung.

Dùng mã tham chiếu nghiệp vụ để ánh xạ vào số chứng từ thật do hệ thống thử sinh ra:

| Nhóm | Chuỗi cần truy | Bằng chứng tối thiểu |
|---|---|---|
| Mua | PR-08 → PO-08 → GR-81/82 → IV-81/82 | Dòng đơn, lượng nhận, lịch sử hóa đơn, bút toán và open item |
| Bán | SO-08 → DL-81/82 → AR-08 | Lượng xuất thực, tham chiếu billing, khoản phải thu |
| Trả | DL-82 → RT-08 → kiểm tra → nhập/định giá → CM-08 | Batch, HU trả riêng, quyết định khả dụng, credit memo |
| Cước mua | PO-08/lô L8 → IN-08 → cầu nối định giá | Cơ sở phân bổ 100 chiếc và phần vào tồn/giá vốn |
| Cước bán | Delivery → FO-81/82 → nghiệm thu dịch vụ → hóa đơn VC-02 | Tải thực giao, biểu cước, phụ phí và bút toán ròng |
| Chi tiền | IV-81/82/IN-08 → PAY-08/PAY-08R → BK-81/82 | Mã lệnh gốc, phê duyệt, kết quả và đối chiếu |
| Thu tiền | AR-08/CM-08 → RC-08 | Khoản thu đã ghi và số dư còn phải thu |
| Nội bộ | IC-08 phía TM01 ↔ IC-08 phía TM02 | Partner, kỳ, tiền tệ, số tiền và bút toán điều chỉnh |

Với kho EWM, giữ thêm mapping giữa chứng từ ERP và đối tượng kho tại đúng cấp dòng. Một delivery có thể liên hệ nhiều thao tác kho; không giả định một thông điệp, một HU, một task và một bút toán luôn có quan hệ một-một.

Bản ghi bằng chứng nên chứa ít nhất:

```text
Mã kiểm thử / mã tình huống / pháp nhân / kỳ / tiền tệ
Mã nguồn / dòng nguồn / số chứng từ hệ thống / chứng từ đảo nếu có
Ngày nghiệp vụ / ngày chứng từ / ngày hạch toán / giờ hệ thống nhận
Hàng / batch / vị trí / HU / loại tồn / lượng / đơn vị
Tài khoản hoặc đối tượng kế toán / Nợ / Có / đối tác nội bộ
Người thực hiện / người duyệt / trạng thái / liên kết bằng chứng
```

Đây là mẫu trường của hồ sơ kiểm thử, không phải tên bảng hoặc API bắt buộc của SAP. Khi chụp báo cáo, phải lưu bộ lọc và thời điểm xuất để người khác tái lập được số liệu.

## 5. Trình tự thực hành và điểm dừng

Phần này là **đề thực hiện**. Ghi kết quả quan sát của hệ thống thử trước khi xem phần tự đối chiếu ở mục 6.

### G1 — Chốt dữ liệu nền và quyền xử lý ngoại lệ

1. Xác nhận số đầu của HH-08, KH-08 và ba nhà cung cấp liên quan.
2. Lưu phiên bản, cấu hình định giá và cách xử lý cước mua đã chọn.
3. Kiểm tra phạm vi HOLD-08: chặn đơn mới, không xóa 40 chiếc còn mở của PO-08.
4. Lưu duyệt nhận tiếp đơn cũ và duyệt xử lý khóa thanh toán; không cho người đề nghị tự gỡ.
5. Gắn nhãn ca chính TM-08 và nhánh IC-08 trong hồ sơ, tránh lọc nhầm về cùng hàng hoặc đối tác.

**Điểm dừng:** thiếu phê duyệt hoặc chưa biết cách định giá thì chưa được kết luận quy trình cuối kỳ đạt, dù vẫn có thể khảo sát ở chế độ đọc.

### G2 — Nghiệm thu nhận đủ hàng và ghi hóa đơn đúng

1. Nạp hoặc thực hiện GR-81/IV-81 và GR-82/IV-82 trên môi trường thử.
2. Truy từ PO-08 đến từng lần nhận, số lượng còn mở và từng hóa đơn.
3. Đối chiếu batch L8, HU-81 tại A01 và HU-82 tại A02.
4. Kiểm tra có hay không chứng từ đảo, bản nháp hoặc hóa đơn bị chặn trước khi cộng tổng.
5. Xác nhận khoản nợ chưa thanh toán đúng nhà cung cấp.

Không dùng cờ “đơn hoàn tất” thay cho lịch sử nhận và hóa đơn. Nếu chỉ có báo cáo tổng lượng 100 mà không biết hai HU ở đâu, lớp nghiệm thu kho chưa đạt.

### G3 — Nghiệm thu giao hàng, billing và hàng trả

1. Thực hiện DL-81 và DL-82 đúng hai ngày giao; liên kết chuyến vận tải tương ứng.
2. Gửi lại đúng tác vụ quét lấy 25 chiếc của DL-82 trong nhánh kiểm thử chống lặp.
3. Khi phiếu DL-82 tới ERP vào 12/06, dùng ngày xuất thực 11/06 theo quy tắc hạch toán được cấu hình, giữ khóa tham chiếu nguồn. Không tạo chuyến mới chỉ vì tin đến muộn.
4. Lập AR-08 lúc 08:00 ngày 12/06 cho hai delivery, không lập hai hóa đơn bổ sung cho cùng lượng.
5. Nhận RT-08 lúc 10:00, tham chiếu dòng hàng của DL-82; kiểm tra đủ điều kiện bán rồi giữ trong HU-RT08 riêng.
6. Xác định và lập CM-08 cho lượng trả được chấp nhận.
7. Gửi lại RT-08 với cùng mã nguồn. So sánh lượng tồn, số HU, chứng từ giá trị và credit memo trước/sau.

Trên SAP, quá trình trả hàng có các bước logistics, kiểm tra và bồi hoàn; đường đi cụ thể phụ thuộc giải pháp returns đang dùng. Credit memo không thay thế bằng chứng nhận hàng và quyết định xử lý chất lượng. Chỉ đánh dấu khả dụng khi trạng thái logistics của hệ thống thử thực sự cho phép. [SAP Help: Customer Returns Processing](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/7b24a64d9d0941bda1afa753263d9e39/ef17554b70b946e588cf4fb378fa4622.html)

### G4 — Nghiệm thu hai loại cước

1. Với IN-08, lập bảng phân bổ trên toàn bộ lô 100 chiếc và tách phần còn trong tồn khỏi phần bán ròng.
2. Giữ dấu vết định giá cả hàng đã xuất và hàng trả, không chỉ đổi đơn giá tồn cuối.
3. Nếu môi trường chỉ ghi một phần vào tồn hoặc đưa chênh lệch vào tài khoản khác, chỉ rõ cầu nối cuối kỳ được duyệt để đạt chính sách dữ liệu thử. Không tự ghi thêm bút toán thủ công ngoài quy trình được chọn.
4. Tính lại cước FO-81/FO-82 từ kg thực giao và biểu cước.
5. So bản đòi tiền 1.150.000 với bản điều chỉnh, xác định dòng phụ phí lặp.
6. Truy chi phí dịch vụ tới hóa đơn và công nợ VC-02. Nếu chi phí đã ghi lúc nghiệm thu, hóa đơn khớp phải xử lý đối ứng/clearing thích hợp, không cộng chi phí lần nữa.

Không cộng cước bán của VC-02 vào giá HH-08. Không dùng cước mua VC-01 để xóa chênh lệch hóa đơn của VC-02.

### G5 — Nghiệm thu thu, chi và open item

1. Dùng chuỗi mô phỏng PAY-08; phân biệt việc nhận tệp với kết quả thanh toán từng dòng.
2. Tra cứu P1 theo mã gốc khi mất phản hồi. Không gửi lại cả lô để “chắc chắn”.
3. Với P2 bị từ chối, giữ lịch sử và công nợ phải xử lý; chỉ gửi P2R trong lô duyệt lại.
4. Đối chiếu BK-81 và BK-82 với khoản thanh toán và hóa đơn tương ứng.
5. Gửi lại cùng BK-82 và kiểm tra không có ghi nợ ngân hàng thứ hai.
6. Ghi RC-08 tham chiếu AR-08; xác nhận phần phải thu còn lại sau CM-08 và khoản thu.
7. Đối chiếu số cuối của NCC-08, VC-01 và VC-02 riêng từng đối tác, không lấy tổng bằng 0 che công nợ sai người.

Một khoản thanh toán có thể đi qua tài khoản trung gian trong khi sao kê chưa về. Hồ sơ phải giải thích được thời điểm đó, thay vì thêm một khoản chi mới để “làm khớp tiền”.

### G6 — Nghiệm thu giao dịch nội bộ đúng cutoff

1. Mở phạm vi IC-08, hàng HH-IC, hai pháp nhân TM01/TM02.
2. Lưu bằng chứng điều kiện chuyển quyền và bàn giao ngày 30/06.
3. Tại mốc 23:59 ngày 30/06, lấy open item nội bộ TM01 và dữ liệu cùng kỳ TM02. Chuẩn hóa tiền tệ, partner và dấu Nợ/Có.
4. Ghi nhận chênh lệch trước điều chỉnh, không đổi ngày báo cáo sang 01/07 để làm biến mất lỗi cutoff.
5. Lưu phê duyệt bút toán hàng đang chuyển/phải trả của TM02, rồi kiểm tra đúng ngày hạch toán và đối tác.
6. Chạy lại đối chiếu trong cùng phạm vi và lưu bằng chứng chênh lệch sau xử lý.
7. Sang 01/07, truy nhận hàng, hoàn nhập bút toán tạm nếu cần và kiểm tra chỉ còn một khoản phải trả.
8. Đảm bảo các bước không làm tăng tồn HH-08 hoặc giảm phải thu KH-08.

ICMR giúp matching và đối chiếu dữ liệu tài chính giữa các công ty. Cấu hình nguồn, quy tắc so khớp và báo cáo phải phù hợp môi trường; một kết quả match không tự chứng minh việc ghi nhận hàng đúng kỳ. [SAP Help: Intercompany Matching and Reconciliation](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/4ebf1502064b406c964b0911adfb3f01/a8172f85383947bd8538bf778e771874.html?version=2025.002)

### G7 — Lập biên bản kết luận

Tập hợp báo cáo số lượng, định giá, open item, dòng tiền và đối chiếu nội bộ. Với mỗi chênh lệch, ghi rõ nguồn phát sinh, người chịu trách nhiệm, biện pháp xử lý và kết quả kiểm tra lại.

Nếu một lớp chưa có bằng chứng, đánh dấu “chưa đủ bằng chứng” hoặc “không đạt” phù hợp. Không đổi thành “đạt” chỉ vì người dùng đã hoàn thành thao tác màn hình.

## 6. Tự đối chiếu kết quả

Chỉ dùng phần này sau khi đã ghi kết quả quan sát. Các phép tính là đáp án của dữ liệu giả lập, không phải chứng nhận một lần chạy SAP.

### 6.1. Cân bằng lượng và kiện

```text
Tồn cuối = tồn đầu + nhận mua - giao khách + nhận trả
         = 0 + 60 + 40 - 50 - 25 + 5
         = 30 chiếc

Giao gộp = 75 chiếc
Trả      = 5 chiếc
Bán ròng = 70 chiếc
```

Chi tiết kho:

| Vị trí | HU | Phép tính | Tồn cuối |
|---|---|---|---:|
| A01 | HU-81 | 60 nhận - 50 giao | 10 |
| A02 | HU-82 | 40 nhận - 25 giao | 15 |
| A02 | HU-RT08 | 5 nhận trả | 5 |
| **Tổng L8** | **Ba HU riêng** | | **30** |

A02 tổng 20 không có nghĩa được nhập 5 hàng trả vào HU-82. Nếu báo cáo HU-82 là 20 và không có HU-RT08, tổng kho vẫn đúng nhưng dấu vết trả hàng sai.

Sau xử lý lặp, vẫn phải có một lần tác động cho 25 chiếc lấy hàng và một lần nhận trả 5 chiếc. Nếu tồn thành 35 hoặc có thêm HU trả, chặn nghiệm thu và lần theo khóa nguồn, không ghi bút toán giảm kho để che lỗi lặp.

### 6.2. Tồn kho và giá vốn sau cước mua

```text
Giá mua cả lô                = 100 × 100.000 = 10.000.000
Cước mua                    = 1.000.000
Phần cước trên mỗi chiếc    = 1.000.000 / 100 = 10.000
Giá đủ cước theo ca thử      = 110.000 / chiếc

Tồn cuối                    = 30 × 110.000 = 3.300.000
Giá vốn bán ròng             = 70 × 110.000 = 7.700.000
Tổng cần giải thích          = 3.300.000 + 7.700.000
                            = 11.000.000
```

Cầu nối trước/sau phân bổ:

| Khoản | Giá mua chưa cước | Cước mua phân bổ | Tổng |
|---|---:|---:|---:|
| 30 chiếc tồn | 3.000.000 | 300.000 | 3.300.000 |
| 70 chiếc bán ròng | 7.000.000 | 700.000 | 7.700.000 |
| **Toàn bộ lô** | **10.000.000** | **1.000.000** | **11.000.000** |

Nếu theo dấu 75 chiếc đã giao rồi 5 chiếc trả, phần cước của lượng giao là 750.000 và phần giảm giá vốn do nhận trả là 50.000, ròng 700.000. Không vừa dùng 70 chiếc ròng vừa trừ thêm 50.000 lần nữa.

Phân bổ đủ 1.000.000 vào 30 chiếc tồn cuối sẽ làm sai cả tồn và giá vốn, dù tổng tài sản/chi phí được cộng ra có vẻ vẫn “đủ tiền”. Bằng chứng phải thể hiện chính sách phân bổ của ca thử qua hệ thống hoặc cầu nối được phê duyệt.

### 6.3. Doanh thu và phải thu

```text
AR-08                        = 75 × 160.000 = 12.000.000
CM-08                        =  5 × 160.000 =    800.000
Doanh thu thuần               = 11.200.000
Phải thu trước RC-08          = 11.200.000
Thu theo RC-08                =  8.000.000
Phải thu KH-08 còn lại        =  3.200.000
```

Credit memo 800.000 giảm doanh thu/phải thu; không ghi thêm một khoản hoàn tiền vì khách chưa trả đủ AR-08 và đề không có sự kiện hoàn tiền.

Việc khoản thu được xử lý dưới dạng partial payment hay residual item phải được ghi rõ theo môi trường thử. Hai cách có thể trình bày open item khác nhau; tổng công nợ ròng của KH-08 vẫn phải là 3.200.000 và truy được khoản thu 8.000.000.

### 6.4. Cước bán và kết quả kỳ

| Khoản | FO-81 | FO-82 | Tổng |
|---|---:|---:|---:|
| Phần cố định | 200.000 | 200.000 | 400.000 |
| Theo kg | 400.000 | 200.000 | 600.000 |
| Phụ phí một lần/chuyến | 50.000 | 50.000 | 100.000 |
| **Cước được chấp nhận** | **650.000** | **450.000** | **1.100.000** |

Chênh lệch cần bác là 1.150.000 - 1.100.000 = **50.000**.

```text
Doanh thu thuần               11.200.000
Trừ giá vốn                   7.700.000
Lãi gộp                       3.500.000
Trừ cước giao khách            1.100.000
Kết quả giản lược              2.400.000
```

Đây chỉ là kết quả của các giao dịch được đề cung cấp; không suy thành lợi nhuận đầy đủ của một doanh nghiệp có thuế, lương hay chi phí khác.

Nếu hóa đơn sai chưa được ghi, giữ bằng chứng từ chối rồi ghi bản đúng. Nếu đã ghi, dùng quy trình đảo/điều chỉnh được phê duyệt và giữ liên kết lịch sử. Điều kiện cuối là chi phí và công nợ ròng VC-02 bằng 1.100.000, không phải chỉ nhìn số trên tệp hóa đơn điều chỉnh.

### 6.5. Phải trả và tiền

| Đối tác | Nghĩa vụ ca chính | Đã chi đối chiếu được | Còn phải trả |
|---|---:|---:|---:|
| NCC-08 | 10.000.000 | 10.000.000 qua P1/BK-81 | 0 |
| VC-01 | 1.000.000 | 1.000.000 qua P2R/BK-82 | 0 |
| VC-02 | 1.100.000 | 0 | 1.100.000 |

P2 bị từ chối không phải là khoản chi thành công thứ ba. Gửi lại BK-82 không tạo thêm lần chi. Tổng chi ngân hàng duy nhất là **11.000.000**, từ đúng hai dòng sao kê.

```text
Tiền đầu                      20.000.000
Cộng thu khách                 8.000.000
Trừ trả NCC-08                10.000.000
Trừ trả VC-01                  1.000.000
Tiền cuối                     17.000.000

Dòng tiền thuần = 8.000.000 - 11.000.000 = -3.000.000
```

Cước VC-02 ảnh hưởng kết quả và phải trả nhưng chưa làm giảm tiền. Đây là một nguyên nhân rõ ràng khiến lãi và dòng tiền không bằng nhau.

### 6.6. Bảng cân đối giản lược ca chính

| Tài sản | Giá trị | Nguồn vốn | Giá trị |
|---|---:|---|---:|
| Tiền | 17.000.000 | Phải trả VC-02 | 1.100.000 |
| Phải thu KH-08 | 3.200.000 | Vốn đầu kỳ | 20.000.000 |
| Tồn HH-08 | 3.300.000 | Kết quả kỳ này | 2.400.000 |
| **Tổng** | **23.500.000** | **Tổng** | **23.500.000** |

Bảng này không chứa nhánh IC-08. Nó kiểm tra ca thương mại bên ngoài theo phạm vi đề, không phải báo cáo tài chính hợp nhất.

### 6.7. Đối chiếu IC-08 tại 30/06

Quy ước so sánh: số phải thu và số phải trả được đưa về độ lớn dương trong bảng đối chiếu. Dấu Nợ/Có vẫn giữ nguyên ở chứng từ kế toán.

| Thời điểm tháng 6 | TM01: phải thu TM02 | TM02: phải trả TM01 | Chênh lệch đối chiếu |
|---|---:|---:|---:|
| Trước bút toán bổ sung | 2.000.000 | 0 | 2.000.000 |
| Sau bút toán bổ sung đã duyệt | 2.000.000 | 2.000.000 | 0 |

Bút toán bổ sung minh họa tại TM02, ngày hạch toán 30/06:

```text
Nợ  Hàng đang chuyển nội bộ        2.000.000
Có  Phải trả nội bộ TM01           2.000.000
Tham chiếu IC-08, đối tác TM01, hàng HH-IC
```

Tên tài khoản là nhãn nghiệp vụ, không phải số tài khoản mặc định. Chọn loại bút toán và ánh xạ tài khoản phù hợp cấu hình kế toán được duyệt. Phải bảo đảm khoản phải trả được phản ánh đúng lớp dữ liệu đưa vào đối chiếu, không chỉ thêm một dòng vào bảng ngoài hệ thống.

Mốc 01/07 có hai cách triển khai phải kiểm tra, không thực hiện đồng thời:

1. Nếu luồng nhận chỉ chuyển hàng đang đi đường sang hàng tại kho, bút toán đó không được sinh thêm khoản phải trả đã có.
2. Nếu luồng nhận chuẩn tự tạo phải trả, hoàn nhập bút toán tạm theo quy trình đã duyệt trước khi ghi chính thức. Đối chiếu các tài khoản trung gian và open item để chỉ còn một nghĩa vụ 2.000.000.

Cả hai cách phải giữ lịch sử từ ngày khóa sổ sang ngày nhận, không xóa bút toán tháng 6 để làm như chưa có điều chỉnh.

Khớp công nợ nội bộ chưa phải loại trừ hợp nhất. Không thể suy ra bút toán loại trừ lợi nhuận hàng tồn khi chưa có giá vốn HH-IC của TM01 và các dữ liệu hợp nhất cần thiết. SAP phân biệt local close, đối chiếu và các xử lý group close; hồ sơ cần nêu rõ đang nghiệm thu lớp nào. [SAP Help: Group Financial Close](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/4ebf1502064b406c964b0911adfb3f01/4bd4e6f16fde424cac273a8ffd4ce3e6.html?locale=en-us)

## 7. Ma trận kiểm thử ngoại lệ

Mỗi hàng dưới đây là một phép thử trên bản sao có thể đặt lại dữ liệu. Không cộng biến thể vào kết quả cuối của ca chính.

| Mã | Tác động thử | Điều cần kiểm tra | Bằng chứng đạt |
|---|---|---|---|
| N01 | Gửi lại tác vụ lấy 25 chiếc DL-82 | Không trừ lượng lần hai | Tổng xuất vẫn 75; không có tác động kho trùng |
| N02 | Gửi lại RT-08 cùng mã | Không nhập/giảm nợ hai lần | Tồn 30, một HU-RT08, CM-08 tác động một lần |
| N03 | DL-82 đến ERP muộn | Phân biệt phát sinh với nhận tin | Xuất thực 11/06, nhận tin 12/06; không thêm FO |
| N04 | Nhận trả nhưng chưa có kết quả đủ điều kiện bán | Không tự coi là hàng khả dụng | Trạng thái tồn và phê duyệt phù hợp, chưa nghiệm thu khả dụng |
| N05 | Đưa toàn bộ cước mua vào tồn cuối | Phát hiện sai phân bổ | Cầu nối yêu cầu 300.000 tồn/700.000 giá vốn |
| N06 | Hóa đơn cước bán 1.150.000 | Bác phụ phí lặp | Có xử lý chênh 50.000; ròng đúng 1.100.000 |
| N07 | Hóa đơn khớp sau nghiệm thu dịch vụ | Không ghi chi phí hai lần | Chi phí ròng và AP khớp cùng nghĩa vụ |
| N08 | P1 mất phản hồi | Không gửi lại cả lô | Tra cứu P1 gốc; chỉ một BK-81 |
| N09 | P2 bị trả rồi gửi P2R | Giữ lịch sử và đúng phạm vi gửi bù | Không lặp P1, không tạo hóa đơn mới |
| N10 | Gửi lại BK-82 | Không ghi nợ tiền hai lần | Hai dòng sao kê duy nhất tổng 11.000.000 |
| N11 | TM02 chưa ghi IC-08 trong tháng 6 | Phát hiện đúng kỳ | Chênh trước điều chỉnh 2.000.000 |
| N12 | Đổi báo cáo đối chiếu sang 01/07 | Không dùng sai bộ lọc để ký tháng 6 | Bị từ chối làm bằng chứng khóa sổ 30/06 |
| N13 | Nhận HH-IC tự tạo AP sau bút toán tạm | Ngăn ghi nợ hai lần | Sau nhận chỉ một AP 2.000.000 |
| N14 | Gắn IC-08 vào KH-08 hoặc HH-08 | Phát hiện sai đối tượng | Báo cáo tách partner và vật tư; sửa có dấu vết |
| N15 | Tạo NCC-88 để né HOLD-08 | Không vượt quy trình xác minh | Hồ sơ trùng DK08 được chuyển kiểm soát, không mua mới trái phép |

Một kiểm thử âm đạt có thể là chứng từ bị chặn trước khi ghi hoặc lỗi được phát hiện, xử lý và kiểm tra lại theo đúng thiết kế. Không nhất thiết mọi loại lặp đều có cùng thông báo lỗi; yêu cầu bất biến là **một sự kiện hợp lệ chỉ gây một tác động nghiệp vụ**.

## 8. Cách truy nguyên khi số cuối không khớp

### 8.1. Tổng tồn đúng nhưng kiện sai

Bắt đầu từ RT-08 và dòng DL-82. Kiểm tra loại tồn, vị trí, HU nhận trả và mapping ERP–kho. Nếu 5 chiếc trả bị gộp vào HU-82, không dùng ảnh chụp tổng A02 để bỏ qua lỗi truy xuất.

### 8.2. Tồn giá trị cao, lãi gộp cao

So lượng tồn trước rồi kiểm tra phân bổ IN-08. Trường hợp đưa cước vào toàn bộ tồn còn lại làm giảm giá vốn, từ đó lãi gộp cao giả. Phải xem cả phần đã bán và tác động hàng trả, không sửa riêng tài khoản doanh thu.

### 8.3. Tiền đúng nhưng công nợ nhà cung cấp sai

Truy từ BK-81/BK-82 tới đối tác, chứng từ thanh toán và open item. Có thể tiền đã chi một lần nhưng clearing nhầm đối tác hoặc nhầm hóa đơn. Tổng AP bằng 0 ở một báo cáo gộp không chứng minh từng nhà cung cấp đúng.

### 8.4. Công nợ nội bộ khớp nhưng hàng đang chuyển thiếu

Kiểm tra lớp dữ liệu và nguồn bút toán bổ sung TM02. Nếu chỉ ghi đối ứng vào tài khoản không thích hợp hoặc chỉ thêm dòng ngoài báo cáo, đối chiếu công nợ có thể đẹp nhưng bản chất tài sản chưa đúng. Cần đồng thời giải thích được 10 chiếc đang chuyển, giá trị 2.000.000 và ngày chuyển quyền theo giả định thử.

### 8.5. IC-08 đúng tháng 6 nhưng tháng 7 có hai khoản nợ

Truy cặp bút toán tạm/hoàn nhập và chứng từ nhận chính thức. Không xử lý bằng cách loại một dòng khỏi báo cáo tháng 7. Sửa ở đúng nguồn được phép rồi chạy lại đối chiếu số dư và lịch sử.

## 9. Tiêu chí ký nghiệm thu

Chỉ kết luận đạt toàn kịch bản khi các tiêu chí sau đều có bằng chứng:

- [ ] Đã ghi rõ hệ thống, phiên bản, cấu hình định giá, phạm vi kho và thời điểm khóa sổ.
- [ ] PO-08 truy được hai lần nhận và hai hóa đơn, không lặp hoặc mất 40 chiếc.
- [ ] Kho cuối có đúng 30 chiếc L8 trong HU-81/HU-82/HU-RT08 với lượng 10/15/5.
- [ ] AR-08 bao phủ đúng 75 chiếc; RT-08/CM-08 chỉ tác động một lần cho 5 chiếc.
- [ ] Doanh thu thuần 11.200.000 và AR KH-08 còn 3.200.000.
- [ ] Tồn 3.300.000, giá vốn 7.700.000 có cầu nối cước mua rõ ràng.
- [ ] Cước bán ròng 1.100.000, phụ phí sai 50.000 đã xử lý, chưa chi VC-02.
- [ ] NCC-08/VC-01 đã đối chiếu về 0; hai khoản chi duy nhất tổng 11.000.000.
- [ ] Tiền cuối 17.000.000 và bảng cân đối giản lược ca chính cân 23.500.000.
- [ ] IC-08 tách khỏi HH-08/KH-08; tại 30/06 chênh 2.000.000 được xử lý về 0 có phê duyệt.
- [ ] Tại 01/07 có bằng chứng không ghi trùng AP 2.000.000.
- [ ] Các kiểm thử gửi lặp, tin đến muộn và đổi kỳ báo cáo đã được xử lý đúng.
- [ ] Các phần chưa triển khai, chưa chạy hoặc thiếu dữ liệu được nêu minh bạch, không đổi thành kết quả đạt.

Mẫu kết luận ngắn:

> Phạm vi TM-08 được đối chiếu tại 23:59 ngày 30/06/2026 theo phiên bản và cấu hình đính kèm. Các số lượng, giá trị, công nợ và tiền khớp các chỉ tiêu đã duyệt; RT-08 và các thông báo lặp không tạo tác động kép. Nhánh IC-08 được đối chiếu riêng giữa TM01/TM02; điều chỉnh cutoff và xử lý nhận ngày 01/07 có đầy đủ liên kết. Những tiêu chí chưa có bằng chứng được liệt kê trong danh sách ngoại lệ, không được suy diễn là đạt.

Chỉ dùng mẫu sau khi thực tế có đủ bằng chứng; không sao chép thành xác nhận hoàn tất cho một bài tập chỉ đọc.

## 10. Bài tập củng cố

Không xem lại bảng đáp án trước khi trả lời:

1. Vì sao tồn 30 chiếc nhưng HU-82 là 20 vẫn có thể bị đánh không đạt?
2. Nếu RT-08 bị xử lý hai lần, những chỉ tiêu nào có thể sai cùng lúc?
3. Một báo cáo cho giá vốn 7.000.000 sau khi IN-08 đã ghi cho biết cần kiểm tra lớp nào?
4. Tại sao cước 1.100.000 của VC-02 không được đưa vào giá 110.000 của HH-08?
5. Vì sao ACK-08 không đủ làm bằng chứng chi 11.000.000?
6. Khi TM02 có AP 2.000.000 vào ngày 01/07, có được ký nghiệm thu khóa sổ 30/06 chỉ bằng báo cáo tháng 7 không?
7. Khi IC-08 match về 0, còn thiếu dữ liệu gì để tính loại trừ lãi chưa thực hiện?
8. Nếu dùng partial payment thay residual item cho RC-08, bằng chứng nào cần thay và bất biến nào không đổi?

Tự đối chiếu ngắn:

1. Hàng trả phải ở HU-RT08 riêng; đúng tổng chưa đủ chứng minh đúng truy xuất.
2. Tồn, HU, giá vốn, doanh thu và phải thu đều có thể bị tác động trùng; phải truy đầy đủ cả logistics lẫn kế toán.
3. Cầu nối cước mua và phần cước 700.000 thuộc lượng bán ròng, cùng cấu hình định giá đã chọn.
4. Đây là cước bán tách khỏi chi phí mua theo giả định TM-08.
5. ACK chỉ xác nhận nhận tệp; cần kết quả từng dòng và đối chiếu sao kê/chứng từ thanh toán.
6. Không; phải kiểm tra đúng cutoff và bút toán bổ sung ngày 30/06.
7. Thiếu giá vốn HH-IC phía TM01 và các dữ liệu/quy tắc hợp nhất liên quan.
8. Cách trình bày open item thay đổi; phải thu ròng 3.200.000 và dấu vết khoản thu 8.000.000 không đổi.

## 11. Tài liệu đối chiếu chính thức

- [SAP Help — Customer Returns Processing](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/7b24a64d9d0941bda1afa753263d9e39/ef17554b70b946e588cf4fb378fa4622.html): đối chiếu các bước nhận, kiểm tra và bồi hoàn trong quy trình trả hàng.
- [SAP Learning — Entering Delivery Costs](https://learning.sap.com/courses/invoice-verification-in-sap-s-4hana/entering-delivery-costs-1): phân biệt cách ghi chi phí giao nhận và ảnh hưởng của cấu hình/price control.
- [SAP Help — Intercompany Matching and Reconciliation](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/4ebf1502064b406c964b0911adfb3f01/a8172f85383947bd8538bf778e771874.html?version=2025.002): phạm vi matching và đối chiếu nội bộ.
- [SAP Help — Group Financial Close](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/4ebf1502064b406c964b0911adfb3f01/4bd4e6f16fde424cac273a8ffd4ce3e6.html?locale=en-us): đặt đối chiếu trong luồng khóa sổ tập đoàn.

Dùng tài liệu tương ứng với phiên bản thật của hệ thống thử. Các số kiểm soát, mã và điều kiện chuyển quyền trong bài lấy từ dữ liệu giả lập TM-08/IC-08, không phải ví dụ triển khai mặc định hoặc hướng dẫn thuế thực tế.
