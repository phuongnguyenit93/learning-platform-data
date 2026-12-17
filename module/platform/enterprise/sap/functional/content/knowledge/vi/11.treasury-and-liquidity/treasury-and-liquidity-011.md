# Kiểm tra hai lần gửi lô thanh toán qua tham chiếu ngân hàng và xác nhận số dư từng khoản mở

## 1. Mục tiêu và phạm vi

Khi một lô thanh toán mất phản hồi ở một dòng và bị từ chối ở dòng khác, không thể xử lý cả lô bằng một kết luận “thành công” hoặc “thất bại”. Người làm SAP Functional phải nối được từng hóa đơn, lần thanh toán, thông điệp và biến động ngân hàng để quyết định phần nào cần tra cứu, phần nào được sửa và phần nào được gửi lại.

Sau bài học, người học cần:

- Phân biệt gửi tệp, ngân hàng nhận tệp, trạng thái lệnh và bằng chứng ghi nợ.
- Tra cứu lệnh mất phản hồi bằng tham chiếu gốc.
- Kiểm tra lần gửi sửa chỉ bao gồm khoản chưa được thực hiện.
- Đối chiếu một lệnh trả nhiều hóa đơn và số dư của từng khoản mở.
- Xác nhận thông báo ngân hàng gửi lại không tạo thêm bút toán.
- Đối chiếu AP, tài khoản trung gian và tiền; không chỉ dựa trạng thái lô.
- Giữ lịch sử từ chối, sửa và phê duyệt để tái hiện kết quả.

Bài dùng đúng nhánh mô phỏng ngân hàng PAY-08 của tình huống **TM-08 · Từ đơn mua đến khóa sổ công ty thương mại**. Chỉ dùng tệp giả lập trong môi trường thử, không có tài khoản ngân hàng thật và không thực hiện chuyển tiền thật.

Các kết quả trong bài là kỳ vọng học tập. Nếu chạy sandbox SAP, phải ghi sản phẩm, edition, release, cấu hình, chứng từ và thời điểm thực hiện. Phần chỉ đọc tài liệu phải được tách khỏi phần đã thực thi.

## 2. Dữ kiện TM-08 cần cho bài

### 2.1. Phạm vi chung

- Công ty TM01, tháng 06/2026, giờ Việt Nam.
- Chốt kỳ lúc 23:59 ngày 30/06/2026.
- Ca chính dùng VND; thuế, chiết khấu và chênh lệch tỷ giá bằng 0.
- Dữ liệu công nợ của ca bắt đầu từ 0.
- Người lập lô là NV-LAP; người kiểm tra/phê duyệt là NV-DUYET.

Chỉ sử dụng phần dữ kiện liên quan đến thanh toán và đối chiếu công nợ. Các biến thể về thuế, intercompany, vốn lưu động hoặc kho được tách riêng trong TM-08, không cộng vào PAY-08.

### 2.2. Các khoản phải trả

| Đối tác | Chứng từ học tập | Số tiền | Vai trò trong bài |
| --- | --- | ---: | --- |
| NCC-08 | IV-81, hóa đơn đúng 60 chiếc ngày 04/06 | 6.000.000 | Được P1 thanh toán |
| NCC-08 | IV-82, hóa đơn 40 chiếc ngày 07/06 | 4.000.000 | Được P1 thanh toán |
| VC-01 | IN-08, cước mua ngày 15/06 | 1.000.000 | P2 bị từ chối, sau đó P2R thanh toán |
| VC-02 | Hóa đơn cước bán sau điều chỉnh | 1.100.000 | Chưa chi, không thuộc PAY-08 |

Tổng nghĩa vụ được chọn cho PAY-08:

```text
6.000.000 + 4.000.000 + 1.000.000 = 11.000.000 VND
```

VC-02 đã đòi 1.150.000 do lặp một phụ phí, nhưng chỉ chấp nhận 1.100.000 sau điều chỉnh. Khoản 1.100.000 được hạch toán riêng vào chi phí bán hàng, chưa chi. Không đưa nó vào lô 11 triệu, không trả phần đòi thừa 50 nghìn.

Mã IV-81, IV-82 và IN-08 là mã bài học. Trong SAP, phải ghi company code, năm tài chính, số chứng từ và khoản mục thực tế; không coi mã học tập là toàn bộ khóa clearing.

### 2.3. Điều kiện hồ sơ thụ hưởng

Trước ngày thanh toán, kiểm soát viên đã xác minh qua đầu mối đăng ký vào 16/06. Đề nghị đổi ngân hàng của NCC-08 bị bác và tiếp tục dùng tài khoản cũ đã xác minh. Người đề nghị không được tự gỡ khóa.

Khi lập PAY-08 ngày 18/06, người kiểm tra phải đối chiếu dữ liệu thụ hưởng được phép dùng. Không lấy lô thanh toán làm lý do chấp nhận hồ sơ mới NCC-88 hoặc tài khoản thay thế chưa được xác minh.

Trong bài, P2 sai **mã thụ hưởng** của VC-01; không tự diễn giải thành việc phải sửa số tiền hóa đơn, tạo supplier mới hoặc thêm hóa đơn cước.

### 2.4. Nhật ký mô phỏng ngày 18/06

| Giờ Việt Nam | Sự kiện | Yêu cầu kiểm chứng |
| --- | --- | --- |
| Trước gửi | NV-LAP lập PAY-08: P1 cho NCC-08 trả IV-81 và IV-82 tổng 10.000.000; P2 cho VC-01 trả IN-08 1.000.000 | NV-DUYET kiểm tra tổng 11.000.000 và phê duyệt trước gửi |
| 09:00 | ACK-08 xác nhận đã nhận tệp | Cả hai dòng còn chờ kết quả |
| 09:03 | Mất phản hồi P1; P2 bị trả vì sai mã thụ hưởng | Tra cứu P1 theo mã gốc; không gửi lại cả lô; IN-08 còn mở |
| 09:10 | BK-81 ghi nợ 10.000.000 cho P1 | Khớp hai hóa đơn NCC-08, chỉ một lần ghi nợ |
| 10:00 | Sửa mã VC-01 và duyệt PAY-08R chỉ có P2R, tham chiếu P2 | Giữ lịch sử từ chối; không lập thêm hóa đơn |
| 10:15 | BK-82 ghi nợ 1.000.000 cho P2R; cùng thông báo được gửi lại | Hai dòng sao kê duy nhất, tổng chi 11.000.000 |

“Hai lần gửi” trong bài là **PAY-08** và **PAY-08R chỉ chứa P2R**. Không phải gửi toàn bộ PAY-08 hai lần. Thông báo BK-82 được gửi lại là tình huống lặp dữ liệu đầu vào, không phải lệnh thanh toán thứ ba hợp lệ.

## 3. Năm lớp trạng thái phải đọc riêng

| Lớp | Đối tượng | Câu hỏi |
| --- | --- | --- |
| Truyền tệp | Message/file/lô | Tệp đã được gửi và bên nhận đã tiếp nhận chưa? |
| Xử lý lệnh | P1, P2, P2R | Từng lệnh đang chờ, bị từ chối hay đã có kết quả nào? |
| Kế toán payment | Chứng từ thanh toán | AP đã được clear hoặc có bút toán trung gian chưa? |
| Ngân hàng | Bank transaction/statement item | Tài khoản doanh nghiệp thực sự đã bị ghi nợ khoản nào? |
| Công nợ và clearing | IV-81, IV-82, IN-08, open item G/L | Mỗi nghĩa vụ còn bao nhiêu; khoản nào đã được đối trừ đúng? |

ACK-08 ở lớp truyền tệp không tự trả lời trạng thái thanh toán từng lệnh. Một payment document ở SAP đã clear invoice cũng chưa tự chứng minh ngân hàng đã ghi nợ.

SAP mô tả Monitor Payments cho theo dõi cả batch và individual payment qua các giai đoạn, bao gồm tạo lô, phê duyệt, payment medium và trạng thái từ ngân hàng. Cần đọc đúng cấp trạng thái và cấu hình mapping thực tế. [SAP Help — Monitor Payments](https://help.sap.com/docs/s4hana-cloud-best-practices/accounts-payable-j60-pl/monitor-payments)

### 3.1. Mất phản hồi là chưa biết kết quả

Tại 09:03, không có bằng chứng để kết luận P1 thất bại. Có thể thông điệp trả lời bị chậm hoặc mất trong khi lệnh đã được thực hiện.

Kết luận đúng theo ca:

```text
P1: kết quả chưa xác định tại 09:03, cần tra cứu theo tham chiếu gốc.
P2: có bằng chứng bị từ chối vì sai mã thụ hưởng.
```

Hai lệnh không được nhận cùng hành động retry. Nếu gửi lại cả 11 triệu, P1 có nguy cơ được trả lần nữa.

### 3.2. “Bị trả” phải được hiểu theo bằng chứng

Trong PAY-08, P2 bị từ chối ở 09:03 và không có dòng ghi nợ thành công cho P2. IN-08 phải còn mở theo yêu cầu tình huống.

Trường hợp khác là ngân hàng đã ghi nợ rồi sau đó hoàn tiền trở lại. Khi đó có dòng tiền ra và dòng hoàn về cùng quy trình kế toán khác. Không tự tạo một khoản thu hoàn 1 triệu cho P2 trong ca chính vì không có dữ kiện đó.

SAP có quy trình riêng cho returned payment sau một quá trình payment và bank statement đã xảy ra. Phân biệt nó với rejection trước thực hiện để chọn đúng xử lý. [SAP Help — Overview on Processing Returned Payments](https://help.sap.com/docs/SAP_S4HANA_CLOUD/918bca53037f408f91a2295d04ac16bc/e4a674b11d0c4dc18fe6cca3a84d7acf.html)

### 3.3. Trạng thái cuối không được xóa lịch sử

Sau P2R thành công, vẫn cần nhìn thấy:

- P2 ban đầu thuộc PAY-08.
- Lý do từ chối là sai mã thụ hưởng.
- Dữ liệu đã được sửa bởi người có thẩm quyền.
- PAY-08R được duyệt riêng.
- P2R tham chiếu P2.
- BK-82 xác nhận P2R, không xác nhận P2 ban đầu.

Nếu chỉ sửa trạng thái P2 thành thành công mà không có quan hệ P2R, hồ sơ không còn giải thích được hai lần gửi.

## 4. Lập bản đồ tham chiếu từ hóa đơn tới ngân hàng

### 4.1. Không dùng một ID cho mọi cấp

Một chuỗi truy vết điển hình:

```text
Invoice/item
    ↓
Payment document / payment run
    ↓
Batch và payment instruction
    ↓
File/message gửi đi
    ↓
Thông điệp trạng thái / mã gốc được trả lại
    ↓
Bank transaction / statement item
    ↓
Journal entry và clearing
```

Một lệnh có thể trả nhiều invoice, một file có nhiều lệnh, một bank item có thể xác nhận tổng của một nhóm payment. Cần giữ quan hệ một-nhiều thay vì ép mọi ID thành quan hệ một-một.

| Nhãn TM-08 | Cấp | Quan hệ cần giữ |
| --- | --- | --- |
| PAY-08 | Lô gửi đầu | Chứa P1 và P2 |
| P1 | Lệnh trả NCC-08 | Phân bổ IV-81 6 triệu và IV-82 4 triệu |
| P2 | Lệnh trả VC-01 lần đầu | Trỏ IN-08 1 triệu, bị từ chối |
| ACK-08 | Thông điệp tiếp nhận | Chứng minh nhận tệp, chưa chứng minh chi tiền |
| BK-81 | Bằng chứng ghi nợ | 10 triệu của P1 |
| PAY-08R | Lô gửi sửa | Chỉ chứa P2R |
| P2R | Lệnh thay thế hợp lệ | IN-08 1 triệu, có tham chiếu P2 |
| BK-82 | Bằng chứng ghi nợ | 1 triệu của P2R; thông báo lặp không tạo nghĩa vụ mới |

Không đặt BK-81 là số clearing document SAP nếu chưa quan sát. Nó là nhãn bằng chứng ngân hàng của bài học; công cụ thực tế sẽ có ID và khóa riêng.

### 4.2. Các trường cần đối chiếu

| Từ nguồn | Tới đích | Cần kiểm tra |
| --- | --- | --- |
| Invoice | Payment | Đúng supplier, company code, khoản mục, amount/currency |
| Payment | Instruction | Đúng payee, amount, tham chiếu gốc |
| Instruction | Message gửi | Đúng lô và phiên bản đã duyệt |
| Message trả lời | Lệnh gốc | Đúng cấp file/payment và ID gốc |
| Bank statement | Payment | Đúng account, chiều chi, tiền tệ, amount và reference |
| Payment/statement | Clearing | Đúng invoice hoặc G/L open item cần clear |

Nếu dùng ISO 20022, phân biệt các trường message, payment information, instruction/end-to-end và bank reference theo định dạng/kênh thực tế. Không mặc định một chuỗi tự đặt trong memo đã được ngân hàng coi là khóa chống trùng.

SAP mô tả các interpretation algorithm tìm payment qua dữ liệu tham chiếu của sao kê; chẳng hạn nhánh DME reference có thể xem các định danh của payment file. Chọn cơ chế phù hợp với dữ liệu ngân hàng thực trả về và release đích. [SAP Help — Interpretation Algorithms](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/3cb1182b4a184bdd93f8d62e3f1f0741/4dc5efb40c381c36e10000000a42189b.html)

### 4.3. Mẫu dòng giả lập của bài

Dùng trường nghiệp vụ để kiểm tra, không coi đây là payment file hợp lệ của một ngân hàng:

```text
Lần gửi đầu:
Batch=PAY-08
Payment=P1
Payee=NCC-08
Invoices=IV-81:6000000;IV-82:4000000
Amount=10000000
Currency=VND
OriginalReference=P1

Batch=PAY-08
Payment=P2
Payee=VC-01
Invoice=IN-08
Amount=1000000
Currency=VND
OriginalReference=P2

Lần gửi sửa:
Batch=PAY-08R
Payment=P2R
Payee=VC-01
Invoice=IN-08
Amount=1000000
Currency=VND
OriginalReference=P2
```

Mã thụ hưởng của VC-01 sau sửa được kiểm tra trong dữ liệu thử và bằng chứng duyệt. Không điền thông tin tài khoản thật. Không tự quy định phải dùng chính trường OriginalReference trên làm một field chuẩn SAP; người thực hành cần mapping sang trường được giải pháp hỗ trợ.

## 5. Quyết định xử lý tại từng mốc

### 5.1. Trước gửi PAY-08

NV-DUYET cần đối chiếu:

1. P1 đúng NCC-08, IV-81 6 triệu và IV-82 4 triệu.
2. P2 đúng VC-01 và IN-08 1 triệu.
3. Tổng file/lô là 11 triệu VND.
4. Mỗi invoice chỉ được chọn theo một nghĩa vụ thanh toán hiện hành.
5. Dữ liệu NCC-08 dùng hồ sơ đã xác minh; không theo đề nghị đổi ngân hàng bị bác.
6. Có phân tách NV-LAP và NV-DUYET.
7. Nội dung được gửi đúng bản đã duyệt.

Việc số dòng bằng 2 chưa đủ. Một file có thể vẫn có 2 dòng nhưng ghi sai P1 thành 11 triệu hoặc chọn IN-08 hai lần trong phân bổ. Cần kiểm tra từng dòng và tổng.

### 5.2. 09:00 — ACK-08

Ghi nhận đã có ACK và lưu liên kết message gốc. Cả hai dòng vẫn chờ kết quả theo dữ kiện TM-08.

Không:

- Đánh dấu cả hai invoice NCC-08 và IN-08 đã được ngân hàng thanh toán chỉ vì ACK.
- Tạo bút toán ghi nợ BANK từ ACK.
- Lập lại lô vì chưa có statement ngay sau một phút.
- Gửi thêm một lần để “chắc ngân hàng nhận”.

Nếu SAP đã tạo payment document trước ACK, ghi trạng thái kỹ thuật riêng. Đừng ép nó phải còn mở chỉ vì ngân hàng chưa xác nhận; phải đọc chứng từ thực tế.

### 5.3. 09:03 — tách P1 và P2

**Với P1:**

- Tìm lệnh bằng mã gốc P1 và chuỗi tham chiếu liên quan.
- Đọc outbound log, phản hồi đã có và dữ liệu ngân hàng mô phỏng.
- Giữ tình trạng chưa xác định cho tới khi có bằng chứng.
- Không đưa P1 vào lô gửi sửa.

**Với P2:**

- Xác nhận phản hồi trỏ đúng P2, 1 triệu, VC-01.
- Giữ lý do sai mã thụ hưởng.
- Kiểm tra IN-08 còn mở theo yêu cầu.
- Nếu payment document đã từng clear IN-08, phải thực hiện đường xử lý rejection/reset/reversal phù hợp để mở lại; đọc kết quả thật.
- Chưa có BANK debit hợp lệ cho P2 trong ca.

SAP có quy trình xử lý rejected payment cho một số payment document từ automatic payment program; reversal có thể mở lại các invoice đã clear và có thể kèm payment block theo cấu hình. Không mặc định mọi rejection tự động mở lại AP hoặc mọi loại payment đều dùng cùng ứng dụng. [SAP Help — Process Rejected Payments](https://help.sap.com/docs/s4hana-cloud-best-practices/advanced-cash-operations-j78-ch/process-rejected-payments-optional)

### 5.4. 09:10 — BK-81 xác nhận P1

Kiểm tra đúng:

```text
BK-81 ↔ P1 ↔ NCC-08
10.000.000 = IV-81 6.000.000 + IV-82 4.000.000
```

Đây là bằng chứng một lần ghi nợ 10 triệu. Không tạo hai bank debit riêng 6 triệu và 4 triệu nếu sao kê chỉ có dòng tổng P1 10 triệu.

Ở sổ chi tiết AP, vẫn phải xác nhận từng invoice. Một invoice hết mở và invoice kia còn mở là chưa đạt yêu cầu, dù tổng debit BANK đúng 10 triệu.

Nếu payment đã clear AP ở bước trước, sao kê thường giải quyết khoản trung gian thanh toán trong mô hình đó. Không ghi Nợ AP lần nữa chỉ vì đang thấy hai invoice cần đối chiếu.

### 5.5. 10:00 — PAY-08R chỉ có P2R

Trước gửi sửa, có đủ các kiểm tra:

- P1 đã được xác nhận qua BK-81 và bị loại khỏi lần gửi lại.
- P2 đã có bằng chứng từ chối, không chỉ timeout.
- Mã thụ hưởng VC-01 đã được sửa đúng.
- IN-08 vẫn là hóa đơn gốc, 1 triệu.
- Không có một retry P2 khác đang chờ hoặc đã thực hiện.
- P2R liên kết P2; lịch sử P2 được giữ.
- NV-DUYET duyệt PAY-08R chỉ có 1 triệu trước gửi.

Không copy PAY-08 rồi chỉ thay tên file. Bản mới phải có danh sách instruction và tổng đủ để kiểm tra được.

### 5.6. 10:15 — BK-82 và bản thông báo lặp

Lần đầu BK-82:

```text
BK-82 ↔ P2R ↔ P2 ↔ IN-08
Amount=1.000.000 VND
```

Bản gửi lại cùng thông báo phải được nhận diện là cùng sự kiện ngân hàng. Có thể lưu thêm một lần tiếp nhận thông điệp để phục vụ log, nhưng không thêm biến động tiền hoặc payment nghĩa vụ mới.

Sau tiếp nhận bản lặp, kiểm tra lại:

- Số giao dịch ghi nợ duy nhất vẫn là 2 trong phạm vi PAY-08/PAY-08R.
- Tổng debit BANK vẫn 11 triệu.
- IN-08 không bị thanh toán hai lần.
- Không có debit supplier on-account 1 triệu phát sinh ngoài dự kiến.
- Không xuất hiện khoản trung gian dư do lần xử lý thứ hai.

## 6. Hai lần gửi khác hai lần trả cùng nghĩa vụ

### 6.1. Đếm đúng đối tượng

| Chỉ tiêu trong ca | Kết quả dự kiến |
| --- | ---: |
| Lô gửi hợp lệ | 2: PAY-08 và PAY-08R |
| Instruction/lần thử có nhãn riêng | 3: P1, P2, P2R |
| Nghĩa vụ thanh toán theo nhóm | 2: NCC-08 10 triệu; VC-01 1 triệu |
| Invoice được thanh toán thành công | 3: IV-81, IV-82, IN-08 |
| Giao dịch ghi nợ ngân hàng duy nhất | 2: BK-81 và BK-82 |
| Tổng chi thực tế của các payment này | 11.000.000 |
| Hóa đơn mới do retry | 0 |
| Khoản chi thêm do thông báo BK-82 lặp | 0 |

Không đòi “chỉ có hai journal entry trong toàn bộ SAP”. Quy trình có thể có payment, reversal, reset, bank posting và clearing riêng. Điều cần kiểm soát là không tăng nghĩa vụ hoặc tiền thực chi ngoài ca, không phải xóa mọi chứng từ kỹ thuật lịch sử.

### 6.2. Vì sao tổng danh nghĩa các lần gửi có thể là 12 triệu?

Nếu cộng nội dung instruction ở hai lần gửi:

```text
PAY-08:  11 triệu
PAY-08R:  1 triệu
Tổng danh nghĩa instruction đã gửi = 12 triệu
```

Nhưng P2 1 triệu bị từ chối, nên tổng này không phải số tiền ngân hàng đã chi:

```text
P1 thực hiện: 10 triệu
P2 thực hiện:  0
P2R thực hiện: 1 triệu
Tổng chi:     11 triệu
```

Hai báo cáo đo hai khái niệm khác nhau có thể cho 12 và 11 mà không mâu thuẫn. Phải ghi định nghĩa và phạm vi trước khi đối chiếu.

Tương tự, nhiều lần nhận thông điệp không đồng nghĩa nhiều bank transaction. Đếm row message log để tính cash outflow sẽ sai.

### 6.3. Không giả định SAP/ngân hàng bảo đảm chống trùng ở mọi lớp

Các lớp cần kiểm thử riêng:

- Tạo lại payment cho cùng invoice.
- Gửi lại outgoing message.
- Ngân hàng nhận instruction trùng.
- Nhận lại status report.
- Nhập lại bank statement header.
- Cùng transaction xuất hiện qua nhiều nguồn hoặc thông báo.
- Reprocess statement đã ghi một phần.
- Người dùng ghi tay bù sau khi hệ thống đã xử lý.

Một kiểm soát ở một lớp không thay tất cả lớp còn lại. Không viết “giữ cùng ID thì luôn an toàn” nếu chưa xác nhận quy tắc của kênh và ngân hàng.

SAP có chức năng resend outgoing message sau khi xem log và có điều kiện/quyền riêng cho một số trường hợp đã gửi. Sự tồn tại của nút Send Again không phải bằng chứng được phép gửi lại một payment đang chưa biết kết quả. [SAP Help — Resending Outgoing Bank Messages](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/e200555127f24878bed8d1481c9d5a0b/f82c6e23b3c94acc9a68170740faa83c.html)

Trong TM-08, quyết định đã được quy định: tra cứu P1, chỉ gửi sửa P2 sau khi có căn cứ và duyệt.

## 7. Mô hình bút toán để đọc kết quả

### 7.1. Bắt đầu từ chứng từ thực tế

Tình huống TM-08 quy định kết quả nghiệp vụ và số kiểm soát, không ấn định thời điểm mọi bút toán SAP được tạo. Bài dùng mô hình minh họa payment qua clearing account để giải thích. Chọn đúng nhánh cấu hình của sandbox và ghi nhận quan sát, không ép dữ liệu vào tên tài khoản giả định.

Ký hiệu:

| Nhãn | Chức năng |
| --- | --- |
| AP-NCC08 | Công nợ NCC-08 |
| AP-VC01 | Công nợ VC-01 |
| AP-VC02 | Công nợ VC-02 |
| BANK | G/L ngân hàng của dữ liệu thử |
| CL-OUT | Trung gian payment tiền ra theo thiết kế |

Số tài khoản thật và khoản mục phải được ghi từ sandbox.

### 7.2. P1 thanh toán hai hóa đơn

Trong mô hình payment đã được ghi trước khi sao kê:

```text
Payment P1:
Nợ AP-NCC08       10.000.000
    Có CL-OUT                10.000.000

Phân bổ/clearing:
IV-81              6.000.000
IV-82              4.000.000
Tổng              10.000.000
```

Khi BK-81 được xử lý:

```text
Nợ CL-OUT         10.000.000
    Có BANK                  10.000.000
```

Ở bước ngân hàng, đối tượng cần clear là khoản trung gian của P1 theo thiết kế. Không thêm Nợ AP-NCC08 10 triệu lần thứ hai.

Kiểm tra cả invoice clearing và G/L clearing. CL-OUT hết số dư ròng chưa đủ nếu open item vẫn chưa được đối trừ.

### 7.3. P2 bị từ chối trước khi có bank debit

Có hai trạng thái kỹ thuật cần xác định:

**Chưa có payment posting clear IN-08.** Giữ IN-08 mở 1 triệu; không tạo bút toán chỉ từ ACK hoặc rejection.

**Đã có payment posting clear IN-08.** Cần đường xử lý rejection phù hợp để reset/reverse phần đã ghi, đưa nghĩa vụ về trạng thái mở theo yêu cầu TM-08. Không tạo invoice mới.

Minh họa tổng quát nếu đã có posting:

```text
Payment P2 đã ghi:
Nợ AP-VC01         1.000.000
    Có CL-OUT                 1.000.000

Xử lý đảo theo chức năng hỗ trợ:
Nợ CL-OUT          1.000.000
    Có AP-VC01                1.000.000
```

Minh họa không phải hướng dẫn chỉ tạo journal entry ngược. Reset clearing, reversal reason, block và liên kết nguồn cần được xử lý bằng chức năng đúng cho payment type.

Sau xử lý rejection, IN-08 phải còn mở 1 triệu theo dữ kiện ca; không có bank debit P2 để giả định hoàn tiền về. Log P2 vẫn được giữ.

### 7.4. P2R thanh toán IN-08

Khi xử lý payment sửa hợp lệ trong mô hình:

```text
Payment P2R:
Nợ AP-VC01         1.000.000
    Có CL-OUT                 1.000.000
```

Khi BK-82 được xử lý lần đầu:

```text
Nợ CL-OUT          1.000.000
    Có BANK                   1.000.000
```

IN-08 được clear đúng theo P2R. Khi thông báo BK-82 lặp tới, không tạo thêm bút toán giống trên và không tạo thêm Nợ AP-VC01.

Nếu P2 cũ có payment/reversal, tổng net vào AP của nghĩa vụ sau toàn bộ lịch sử phải chỉ là một lần trả 1 triệu. Chứng từ gốc và chứng từ đảo không được đếm như hai lần thanh toán thành công.

### 7.5. Đường hạch toán khác

Nếu hệ thống dùng đường ghi trực tiếp BANK hoặc một thiết kế khác, đối chiếu bút toán của đường đó. Không cộng bút toán trực tiếp với toàn bộ chuỗi payment/clearing ở trên.

Các tiêu chí không đổi:

- Nghĩa vụ gốc chỉ được giải quyết một lần.
- BANK chỉ giảm 10 triệu và 1 triệu cho hai giao dịch hợp lệ.
- P2 bị từ chối không làm tăng chi thực tế.
- Mọi reversal/reset được giải thích.
- Trung gian không còn tồn ngoài dự kiến sau hoàn tất.
- Không phát sinh invoice hoặc khoản supplier on-account ngoài dữ kiện.

## 8. Xác nhận từng khoản mở, không chỉ tổng supplier

### 8.1. Vì sao số dư 0 chưa đủ?

Một supplier có thể có một invoice Có 1 triệu và một khoản payment Nợ 1 triệu còn mở. Số dư ròng bằng 0 nhưng invoice chưa được clear.

Ngược lại, invoice đã clear nhưng tiền ngân hàng chưa đi do payment còn chờ. Vì vậy, phải ghi cả:

- Invoice còn mở bao nhiêu.
- Payment/credit còn mở nào liên quan.
- Clearing document và ngày.
- Payment có bị đảo/reset không.
- Bank debit đã được xác nhận chưa.

SAP Manage Supplier Line Items hỗ trợ tìm các khoản mục và open invoice theo tiêu chí/key date. Đây là công cụ phù hợp để xem từng nghĩa vụ; dữ liệu G/L trung gian cần kiểm tra bằng công cụ G/L riêng. [SAP Help — Manage Supplier Line Items](https://help.sap.com/docs/SAP_S4HANA_CLOUD/26b51d1773a04bcea7d2cc029bca45b4/86248754a0cd9d62e10000000a445394.html)

### 8.2. Bảng nguồn trước xử lý payment

Đơn vị: VND. “Trước xử lý payment” là mốc nghiệp vụ trước khi các payment của PAY-08 có tác động kế toán; nếu sandbox đã tạo payment trước lúc xuất tệp, phải lấy đúng ảnh chụp trước đó.

| Đối tác | Khoản mục | Nghĩa vụ được chấp nhận | Chưa thanh toán của nghĩa vụ trước payment |
| --- | --- | ---: | ---: |
| NCC-08 | IV-81 | 6.000.000 | 6.000.000 |
| NCC-08 | IV-82 | 4.000.000 | 4.000.000 |
| VC-01 | IN-08 | 1.000.000 | 1.000.000 |
| VC-02 | Cước bán đã điều chỉnh | 1.100.000 | 1.100.000 |
| Tổng | | 12.100.000 | 12.100.000 |

PAY-08 chỉ chọn 11 triệu đầu tiên. Tổng AP của phạm vi cả bốn nghĩa vụ khác tổng batch, và sự khác biệt 1,1 triệu phải được giải thích bằng VC-02 chưa trả.

### 8.3. Tại 09:03

- P1 chưa xác định kết quả ngân hàng; không kết luận hai invoice NCC-08 đã được ngân hàng trả hoặc cần trả lại.
- Trạng thái kỹ thuật IV-81/IV-82 có thể đã clear qua payment trước đó; phải đọc chứng từ, không suy từ thiếu phản hồi.
- IN-08 còn mở 1 triệu theo yêu cầu ca; nếu payment cũ đã clear thì cần hoàn tất xử lý rejection để đạt trạng thái này.
- VC-02 vẫn không thuộc lô.

Không lập một bảng “mọi invoice vẫn mở” chỉ vì ngân hàng chưa trả lời. Cũng không lập bảng “mọi invoice hết mở” chỉ vì file đã được nhận.

### 8.4. Sau xử lý BK-81, trước P2R thành công

Kết quả cần xác nhận sau hoàn tất các bước liên quan P1:

| Đối tác | Khoản mục | Còn mở của nghĩa vụ | Bằng chứng |
| --- | --- | ---: | --- |
| NCC-08 | IV-81 | 0 | Payment/clearing P1 và phân bổ 6 triệu |
| NCC-08 | IV-82 | 0 | Payment/clearing P1 và phân bổ 4 triệu |
| VC-01 | IN-08 | 1.000.000 | P2 từ chối; chưa có P2R thành công |
| VC-02 | Cước bán đã điều chỉnh | 1.100.000 | Không được chọn thanh toán |

Bank debit duy nhất của lô lúc này là 10 triệu. Nếu payment P2R đã clear AP trước lúc ngân hàng xác nhận, ghi mốc kỹ thuật riêng; bảng trên là mốc trước tác động payment sửa thành công được xét trong bài, không ép đồng bộ mọi hệ thống theo phút.

### 8.5. Sau hoàn tất P2R và bản BK-82 lặp

| Đối tác | Khoản mục | Số tiền gốc | Thanh toán hợp lệ | Còn mở kỳ vọng |
| --- | --- | ---: | ---: | ---: |
| NCC-08 | IV-81 | 6.000.000 | 6.000.000 qua P1 | 0 |
| NCC-08 | IV-82 | 4.000.000 | 4.000.000 qua P1 | 0 |
| VC-01 | IN-08 | 1.000.000 | 1.000.000 qua P2R | 0 |
| VC-02 | Cước bán sau điều chỉnh | 1.100.000 | 0 | 1.100.000 |

Tổng còn mở của phạm vi các nghĩa vụ này:

```text
12.100.000 - 11.000.000 = 1.100.000
```

Số dư supplier phải đối chiếu:

```text
NCC-08 = 0
VC-01  = 0
VC-02  = 1.100.000 phải trả
```

Cần tìm cả khoản Nợ supplier còn mở ngoài dự kiến. Nếu VC-01 có debit on-account 1 triệu sau bản BK-82 lặp, ca chưa đạt dù IN-08 đã hết mở.

SAP Display Supplier Balances cho xem Nợ/Có/số dư theo company code, năm và supplier, rồi phân tích khoản mục. Dùng nó để kiểm tra tổng cùng với chi tiết, không thay thế chi tiết bằng số dư ròng. [SAP Help — Display Supplier Balances](https://help.sap.com/docs/SAP_S4HANA_CLOUD/031c345485b84c8c94265be9ef61d3a8/66d82d8377b943539ae67c81436b1b2d.html)

## 9. Kiểm tra chống lặp thông báo và sao kê

### 9.1. Bản gửi lại BK-82 phải có tác động kế toán bằng 0

Tập kiểm tra trước/sau bản lặp:

| Chỉ tiêu | Trước bản lặp, đã xử lý BK-82 | Sau bản lặp |
| --- | ---: | ---: |
| Giao dịch ngân hàng duy nhất trong phạm vi ca | 2 | 2 |
| Tổng tiền chi | 11.000.000 | 11.000.000 |
| IN-08 còn mở | 0 | 0 |
| Payment nghĩa vụ IN-08 hợp lệ | 1 lần | 1 lần |
| Debit supplier on-account ngoài dự kiến | 0 | 0 |
| Phát sinh BANK thêm do bản lặp | Không có | Không có |

Số message log có thể tăng vì hệ thống nhận thêm thông điệp. Ghi nhận receipt log khác với tạo business transaction hoặc journal entry mới.

Không bắt buộc kỹ thuật phải “bỏ qua không lưu gì”. Hành vi chấp nhận có thể là log duplicate, chặn tạo lại, hoặc cơ chế liên kết primary/secondary của giải pháp; phải chứng minh kết quả nghiệp vụ không đổi.

### 9.2. Kiểm tra trùng header khác trùng transaction

SAP KBA cho Public Edition phân biệt duplicate check của bank statement với kiểm tra line item; điều này không cho phép suy rằng mọi giao dịch lặp đều sẽ tự bị chặn ở mọi kênh. Kiểm tra cơ chế cụ thể của sandbox và kênh nhận. [SAP KBA 3794681 — Duplicate bank statements check](https://userapps.support.sap.com/sap/support/knowledge/en/3794681)

Trong ca TM-08, giữ nguyên dữ liệu thông báo BK-82 khi thử gửi lại. Không đổi statement number, ngày hoặc header để vượt lỗi trùng rồi gọi đó là cùng một phép thử.

Nhánh độc lập nếu cần thử cùng giao dịch qua header khác phải được mô tả riêng, có reset dữ liệu và tiêu chí riêng. Không tự thêm nhánh đó vào kết quả chính.

### 9.3. Đừng dùng riêng Completed làm bằng chứng

SAP mô tả secondary bank statement item có thể được đặt Completed dù không tạo posting cho chính item đó để tránh xử lý lại giao dịch liên quan. Vì vậy, khi thấy Completed, vẫn xem processing category và journal entry/primary item phù hợp. [SAP Help — Processing Category of Bank Statement Items](https://help.sap.com/docs/SAP_S4HANA_CLOUD/918bca53037f408f91a2295d04ac16bc/707fedfa45884082a10a0af342ef957b.html)

Kết quả cần báo cho BK-82 lặp là “không có thêm bank debit/payment”, kèm bằng chứng. Không yêu cầu mỗi bản thông báo Completed phải có một journal entry mới.

### 9.4. Nếu đã tạo trùng

Giữ bằng chứng trước sửa:

- Bản thông báo gốc và lặp.
- Statement/item và bank reference.
- Mọi journal entry đã tạo.
- Payment và supplier items bị ảnh hưởng.
- Clearing/reset/reversal liên quan.
- Số dư BANK và trung gian trước sửa.

Sau đó chọn cơ chế sửa theo nguồn và trạng thái của hệ thống. Không chỉ xóa log thông điệp, cũng không tạo một khoản thu giả để bù debit trùng. Nếu nguồn ngân hàng đúng và chỉ SAP ghi lặp, sửa phải giữ khả năng chứng minh giao dịch thật chỉ có một lần.

## 10. Công cụ SAP theo nhiệm vụ

Ghi sản phẩm, edition và release trước khi chọn app. Không mặc định mọi hệ thống có cùng app ID hoặc cùng quyền.

| Nhiệm vụ | Nhóm công cụ có thể dùng theo giải pháp | Bằng chứng cần lấy |
| --- | --- | --- |
| Xem batch/payment | Monitor Payments hoặc công cụ tương ứng | ID, trạng thái từng cấp, approver, liên kết payment |
| Xem inbound/outbound message | Manage Bank Messages/connector monitor theo phiên bản | Payload giả lập, related ID, processing steps và log |
| Xem invoice/AP | Manage Supplier Line Items | Open/cleared items và khóa |
| Xem supplier tổng | Display Supplier Balances | Nợ/Có/số dư cùng phạm vi |
| Nhập và xem sao kê | Manage Incoming Payment Files/Manage Bank Statements | Header/item, amount, bank reference, log |
| Hoàn tất item chưa xong | Reprocess Bank Statement Items | Chứng từ đã có và phần còn thiếu |
| Xem trung gian | Báo cáo G/L line item phù hợp | Payment open item, đối ứng bank, clearing |

SAP Manage Bank Messages là công cụ giám sát thông điệp của connector MBC trong nhánh được tài liệu mô tả, có chi tiết và log. Các phiên bản ứng dụng có thể thay đổi; dùng app khả dụng đúng release thay vì giả định một ID cũ áp dụng cho mọi hệ thống. [SAP Help — Manage Bank Messages](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/e200555127f24878bed8d1481c9d5a0b/70ef8f74353949cd84b499c4a9680d52.html)

SAP cũng tách nhập bank file, quản lý statement và reprocess item. Thông báo import thành công chỉ chứng minh một bước; cần kiểm tra các bút toán và khoản mục sau đó. [SAP Help — Bank Statement Processing](https://help.sap.com/docs/SAP_S4HANA_CLOUD/918bca53037f408f91a2295d04ac16bc/e042e6cb0bae4718ba0e025825f73e88.html)

Không sử dụng chức năng Send Again, reverse hay tạo payment thật trong bài đọc. Khi thực hành, chỉ thao tác trên dữ liệu giả lập được chuẩn bị và theo quyền đã giao.

## 11. Quy trình thực hành đầy đủ

### 11.1. Chuẩn bị

1. Ghi hệ thống/release và cấu hình payment, bank channel, statement processing.
2. Xác nhận IV-81 đúng 60 chiếc, IV-82 40 chiếc và IN-08 1 triệu đã được ghi đúng.
3. Ghi snapshot open items trước payment và khóa chứng từ thật.
4. Xác nhận VC-02 1,1 triệu không thuộc lô.
5. Xác nhận điều kiện hồ sơ NCC-08 sau kiểm soát 16/06.
6. Chuẩn bị PAY-08 và bộ phản hồi mô phỏng; không dùng tài khoản thật.
7. Ghi kỳ vọng từng mốc trước chạy.
8. Đảm bảo người lập và người duyệt được tách theo dữ kiện.

Không tự thêm nhu cầu thanh toán hoặc hóa đơn thay thế. Nếu sandbox có dữ liệu ngoài ca, lọc phạm vi và ghi rõ, không ép tổng toàn hệ thống phải bằng số của bài.

### 11.2. Lần gửi đầu

- Lập hai instruction P1, P2 và đối chiếu invoice.
- Duyệt tổng 11 triệu với đúng phiên bản.
- Ghi ID message/file, thời điểm và người gửi mô phỏng.
- Nạp ACK-08 lúc 09:00 theo lịch thử.
- Kiểm tra hai lệnh còn chờ kết quả, không sinh cash actual từ ACK.

### 11.3. Tách kết quả

- Nạp sự kiện 09:03.
- Tra cứu P1 theo mã gốc; không tạo P1R.
- Xác nhận rejection P2 và lý do.
- Kiểm tra IN-08 còn mở sau đường xử lý phù hợp.
- Nạp BK-81 09:10, đối chiếu payment P1.
- Xác nhận chỉ một bank debit 10 triệu và clearing đúng hai invoice.

### 11.4. Lần gửi sửa

- Sửa mã thụ hưởng VC-01 theo quyền.
- Chọn đúng IN-08 gốc, không tạo lại invoice.
- Lập PAY-08R chỉ có P2R 1 triệu.
- Ghi tham chiếu P2 và loại P1 khỏi danh sách.
- NV-DUYET kiểm tra và duyệt trước gửi.
- Nạp BK-82 10:15 và đối chiếu P2R.

### 11.5. Gửi lại cùng thông báo BK-82

- Ghi trạng thái trước bản lặp.
- Nạp lại đúng thông báo theo kênh thử.
- Đọc log chống lặp hoặc đường xử lý liên quan.
- Mở lại BANK, supplier items và G/L trung gian.
- So trước/sau; không có phát sinh kế toán bổ sung do bản lặp.
- Ghi kết quả quan sát riêng, không chỉ chép đáp án.

### 11.6. Chốt số kiểm soát

```text
Unique bank debits:
BK-81: 10.000.000
BK-82:  1.000.000
Total: 11.000.000

Open obligations after completion:
IV-81: 0
IV-82: 0
IN-08: 0
VC-02 accepted freight: 1.100.000
```

Số bank item duy nhất bằng 2 trong phạm vi mô phỏng. Không dùng số dòng tổng của statement hoặc tổng message trên hệ thống có dữ liệu khác để đánh giá ca.

## 12. Đối chiếu tiền với số kiểm soát TM-08

### 12.1. Tác động của PAY-08/PAY-08R

Tổng chi hợp lệ ngày 18/06 của mô phỏng:

```text
P1 10.000.000 + P2R 1.000.000 = 11.000.000
```

P2 bị từ chối đóng góp 0 vào cash outflow. Bản BK-82 gửi lại đóng góp 0 vào biến động mới.

Với tiền đầu kỳ 20 triệu và chưa có thu RC-08 trước ngày 20 trong các dòng tiền mẫu:

```text
Sau hai khoản chi mẫu ngày 18:
20.000.000 - 11.000.000 = 9.000.000
```

Đây là phép kiểm soát trên phạm vi giao dịch mẫu, không phải yêu cầu mọi tài khoản ngân hàng thật của TM01 đều có số dư 9 triệu.

### 12.2. Thu RC-08 và số cuối kỳ

Ngày 20/06, khách KH-08 trả 8 triệu tham chiếu AR-08. Dòng tiền mẫu:

```text
Thu:   8.000.000
Chi:  11.000.000
Thuần: -3.000.000

Tiền đầu kỳ 20.000.000
+ thuần       -3.000.000
= cuối kỳ     17.000.000
```

Nếu bản BK-82 lặp bị ghi thêm 1 triệu, số dư sai theo cùng phạm vi sẽ còn 16 triệu. Nếu P1 bị trả lại lần nữa 10 triệu, tiền sẽ thấp hơn đúng số đó, nhưng cần chứng từ thực tế trước khi kết luận có debit trùng.

Không sửa số dư cuối bằng một journal entry bù không nguồn gốc. Dùng sai lệch để lần về instruction, statement item và payment.

### 12.3. Đối chiếu AR để xác nhận không lẫn dòng thu/chi

Dữ liệu AR liên quan của TM-08:

```text
AR-08           12.000.000
CM-08             -800.000
RC-08           -8.000.000
Phải thu còn     3.200.000
```

RC-08 không dùng để giảm AP của NCC-08 hoặc VC-01. Dòng thu khách và dòng chi nhà cung cấp có tham chiếu, đối tượng và nghĩa vụ riêng.

Đưa AR vào bảng kiểm soát cuối giúp xác nhận 8 triệu thu được đưa đúng công nợ, không phải một dòng hoàn tiền P2 bị tự tạo. Phần thuế giả lập 10% là nhánh độc lập và không cộng vào phép tính này.

### 12.4. Những số không cần cộng vào PAY-08

- VC-02 1,1 triệu còn phải trả, chưa chi.
- Các ca tín dụng, bán chiếc cuối, kiểm kê và vận tải thử độc lập.
- IC-08 giữa hai pháp nhân.
- Bảng vốn lưu động toàn công ty, đơn vị triệu đồng.
- Thuế giả lập.
- Bản nháp IV-81 sai 61 chiếc.

Bài chỉ dùng hóa đơn IV-81 đúng 60 chiếc và các nghĩa vụ được chấp nhận. Không biến bản nháp sai thành một khoản payable để giải thích chênh thanh toán.

## 13. Các lỗi kết luận thường gặp

| Kết luận chưa đúng | Vì sao thiếu bằng chứng | Cách kiểm tra |
| --- | --- | --- |
| ACK nghĩa là hai nhà cung cấp đã nhận tiền | ACK chỉ xác nhận tiếp nhận tệp trong ca | Đọc trạng thái từng lệnh và statement |
| P1 timeout nghĩa là thất bại | Có thể mất phản hồi khi lệnh đã thực hiện | Tra cứu mã gốc, BK-81 |
| Cứ gửi lại toàn bộ để chắc chắn | Có thể trả P1 lần nữa | Retry đúng phần rejected, loại P1 |
| P2R cần invoice mới | Nghĩa vụ IN-08 không thay đổi | Liên kết invoice gốc và P2 |
| P2 bị từ chối thì AP tự mở ở mọi hệ thống | Có thể đã prepost và cần reset/reversal | Mở invoice/payment/log |
| BANK đúng 11 triệu nghĩa là mọi invoice đúng | Có thể clear sai khoản hoặc để on-account | Xem từng IV-81, IV-82, IN-08 |
| Supplier balance 0 nghĩa là không còn open item | Nợ/Có mở có thể bù ròng | Xem danh sách và clearing |
| BK-82 nhận hai lần nghĩa là chi hai lần | Có thể chỉ lặp thông điệp | Unique transaction và JE |
| Import thành công nghĩa là sao kê đã hạch toán xong | Có thể chỉ lưu, còn lỗi posting/clearing | Log, documents và open items |
| Hai journal entry là đủ | Quy trình có nhiều chứng từ kỹ thuật | Kiểm tra net effect và liên kết |
| Tổng file 12 triệu nghĩa là ngân hàng chi 12 triệu | Có instruction bị từ chối | Tách attempted amount với executed amount |
| Xóa P2 cũ để chỉ còn P2R | Mất lịch sử sửa và lý do | Giữ audit trail, quan hệ retry |

Nếu phát hiện trạng thái không khớp, đừng sửa status cho đẹp trước khi xem bút toán. SAP có remediations cho một số lỗi batch theo điều kiện/quyền, nhưng các chức năng đó không thay việc xác định payment nào đã được ngân hàng thực hiện. [SAP Help — Remediations](https://help.sap.com/docs/SAP_S4HANA_CLOUD/031c345485b84c8c94265be9ef61d3a8/71514e1fdea44abf92b230670a797ea3.html)

## 14. Đề tự kiểm tra và phần đối chiếu

### 14.1. Đề bài

Dùng đúng dữ liệu TM-08, không thêm giao dịch:

1. Tại 09:03, viết trạng thái nghiệp vụ riêng của P1 và P2; nêu bước tiếp theo cho từng lệnh.
2. Lập nội dung kiểm tra PAY-08R ở 10:00, gồm instruction, amount, invoice và tham chiếu.
3. Giải thích vì sao P1 một dòng 10 triệu có thể clear hai invoice 6 và 4 triệu mà chỉ có một bank debit.
4. Nêu bằng chứng IN-08 còn mở sau rejection P2.
5. Nếu invoice đã clear bởi payment trước khi ngân hàng trả lời, cần kiểm tra gì khi rejection?
6. Lập bảng open item cuối cho IV-81, IV-82, IN-08 và nghĩa vụ VC-02.
7. Tính số lô gửi, instruction attempts, invoice được trả và bank transaction duy nhất.
8. Tính tổng danh nghĩa hai lần gửi và tổng chi thực tế; giải thích sự khác nhau.
9. Nêu các chỉ tiêu phải giữ nguyên khi nhận lại BK-82.
10. Tính tiền cuối kỳ và phải thu KH-08 của ca chính.
11. Viết một kết luận đạt yêu cầu mà không tuyên bố đã chạy SAP nếu chỉ giải trên giấy.

### 14.2. Tự đối chiếu

**Câu 1.** P1 chưa biết kết quả, tra cứu bằng mã gốc và không resend; P2 có bằng chứng từ chối, xác minh lý do và đưa IN-08 về/giữ trạng thái mở theo đường xử lý.

**Câu 2.** PAY-08R chỉ có P2R, VC-01, IN-08, 1 triệu VND, tham chiếu P2; dữ liệu thụ hưởng sửa đúng, NV-DUYET duyệt. Không có P1 hoặc invoice mới.

**Câu 3.** Quan hệ payment/invoice là một-nhiều. Phân bổ P1 đúng 6 +4 =10 triệu. BANK giảm 10 triệu một lần; AP kiểm tra hai invoice riêng, không ghi thêm BANK 6 và 4 triệu ngoài dòng tổng.

**Câu 4.** Cần invoice key, số còn mở 1 triệu, payment P2 liên quan, trạng thái/reset/reversal nếu có và log rejection. Không chỉ dựa tên lô lỗi.

**Câu 5.** Kiểm tra loại payment, clearing gốc, chức năng rejection/reset/reversal được hỗ trợ, amount, ngày, block sau mở lại và kết quả IN-08. Không tạo journal entry ngược đơn lẻ thay toàn bộ quy trình nếu chưa đúng cơ chế.

**Câu 6.** IV-81=0; IV-82=0; IN-08=0; VC-02 còn 1,1 triệu. Đồng thời không có debit supplier on-account ngoài dự kiến hoặc khoản trung gian tồn do lặp.

**Câu 7.** Hai lô, ba instruction attempts P1/P2/P2R, ba invoice được trả, hai bank transaction duy nhất. Không áp số hai cho mọi loại record/chứng từ.

**Câu 8.** Tổng danh nghĩa instructions hai lần gửi là 12 triệu; tổng chi thực tế là 11 triệu vì P2 bị từ chối. Bản BK-82 lặp không phải lần gửi payment mới.

**Câu 9.** Tổng BANK chi vẫn 11 triệu, unique bank transaction vẫn 2, IN-08 vẫn hết mở đúng một lần, không thêm on-account hoặc trung gian. Log receipt có thể thêm bản ghi nhưng net kế toán không đổi.

**Câu 10.** Tiền 20 +8 −11 =17 triệu; AR 12 −0,8 −8 =3,2 triệu. VC-02 chưa chi. Không cộng thuế giả lập, IC-08 hoặc bảng vốn lưu động độc lập.

**Câu 11.** Có thể viết “Theo dữ kiện mô phỏng, kỳ vọng có hai khoản ghi nợ duy nhất tổng 11 triệu và công nợ từng khoản như bảng; chưa xác minh trên SAP”. Sau thực thi mới thay bằng quan sát có khóa và bằng chứng.

## 15. Hồ sơ bằng chứng và nghiệm thu

### 15.1. Mẫu hồ sơ

```text
Mã ca: TM-08 / PAY-08
Sản phẩm / edition / release:
Company code: TM01
Môi trường thử:
Thời điểm / múi giờ:

Invoice keys:
IV-81:
IV-82:
IN-08:
VC-02 accepted freight:

Gửi đầu:
Batch PAY-08:
P1 / payee / invoice allocation / amount:
P2 / payee / invoice / amount:
NV-LAP:
NV-DUYET:
File/message ID và version:
Thời điểm gửi:

Phản hồi:
ACK-08 liên kết:
P1 tại09:03:
P2 rejection reason:
IN-08 sau rejection:
BK-81 / reference / statement item / JE:

Gửi sửa:
Thay đổi dữ liệu VC-01:
P2 → P2R:
Batch PAY-08R:
Approval:
File/message ID:

BK-82:
Reference / statement item / JE:
Bản lặp nhận lúc:
Cơ chế xử lý lặp / log:
So trước-sau:

Công nợ và trung gian:
Invoice clearing document/date:
Payment reversal/reset nếu có:
Open items còn lại:
G/L clearing và số dư:
Supplier debit ngoài dự kiến:

Số kiểm soát:
Unique debits:
Total bank outflow:
NCC-08:
VC-01:
VC-02:
Tiền cuối kỳ phạm vi mẫu:
Phải thu KH-08:

Kỳ vọng:
Quan sát:
Chênh lệch:
Phần chưa xác minh:
Bước xử lý tiếp / người phụ trách:
```

### 15.2. Bảng nghiệm thu

| Hạng mục | Kết quả dự kiến | Kết quả quan sát |
| --- | --- | --- |
| PAY-08 | P1 10 triệu + P2 1 triệu; duyệt 11 triệu | Người học điền |
| ACK-08 | Không tự tạo actual/debit BANK | Người học điền |
| P1 mất phản hồi | Tra cứu mã gốc, không gửi lại P1 | Người học điền |
| BK-81 | Một debit 10 triệu, đúng IV-81/IV-82 | Người học điền |
| P2 từ chối | Lý do giữ lại; IN-08 còn mở | Người học điền |
| PAY-08R | Chỉ P2R 1 triệu, tham chiếu P2, có duyệt | Người học điền |
| BK-82 lần đầu | Một debit 1 triệu và đúng IN-08 | Người học điền |
| BK-82 lặp | Không tăng số tiền hoặc payment | Người học điền |
| Tổng debit duy nhất | 11 triệu, hai giao dịch | Người học điền |
| Open items cuối | NCC-08/VC-01=0; VC-02=1,1 triệu | Người học điền |
| Trung gian | Đúng các khoản, không tồn ngoài dự kiến | Người học điền |
| Tiền/AR cuối ca chính | 17 triệu /3,2 triệu | Người học điền |

Nếu chưa chạy, ghi “chưa thực hiện”. Nếu chỉ kiểm tra một phần, nêu phần đã có bằng chứng và phần còn thiếu.

Một kết luận hoàn chỉnh cần nối được cả hai lần gửi với đúng nghĩa vụ: PAY-08 tạo P1 và P2; P1 được xác nhận một lần bằng BK-81; P2 bị từ chối và được thay bằng P2R đã duyệt trong PAY-08R; BK-82 chỉ ghi nợ một lần dù thông báo lặp. Sau hoàn tất, ba invoice mục tiêu đều hết mở, VC-02 còn phải trả 1,1 triệu và tổng chi ngân hàng của mô phỏng là 11 triệu. Chỉ gọi là đã xác minh trên SAP khi từng kết luận có chứng từ, khóa và thời điểm quan sát.
