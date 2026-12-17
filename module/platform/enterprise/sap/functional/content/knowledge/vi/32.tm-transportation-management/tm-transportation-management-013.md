# Nghiệm thu hai chuyến khi nhà vận tải tính trùng phụ phí và gửi hóa đơn điều chỉnh

## 1. Mục tiêu và giới hạn của bài nghiệm thu

Bài này khép lại một luồng kiểm thử chức năng SAP TM: từ bằng chứng giao hai chuyến, tính lại từng khoản cước, xử lý hóa đơn vượt số phải trả, đến đối chiếu chứng từ MM và số dư FI/CO. Một tổng tiền đúng chưa đủ để kết luận luồng đã đạt. Người nghiệm thu phải giải thích được **đúng chuyến, đúng cơ sở tính, đúng phiên bản hóa đơn và đúng một lần ghi nhận nghĩa vụ**.

Sau bài học, người học có thể:

- Lập bảng đối chiếu delivery → freight order → chi tiết cước → hồ sơ quyết toán → hóa đơn nhà vận tải.
- Phát hiện phụ phí tính lặp dù khối lượng, đơn giá theo kg và hai khoản cước cố định đều đúng.
- Tiếp nhận hóa đơn điều chỉnh nhưng không để bản cũ và bản mới cùng tạo công nợ.
- Phân biệt sửa yêu cầu chưa hạch toán với điều chỉnh chứng từ đã hạch toán.
- Kiểm chứng chi phí cước bán, công nợ nhà vận tải và các khoản trung gian mà không cộng tiền nhiều lần qua từng phân hệ.
- Viết biên bản nghiệm thu có dữ liệu đầu vào, bằng chứng, kết quả thực tế và phần chưa kiểm thử.

Toàn bộ mã và số liệu thuộc tình huống giả lập **TM-08**, công ty TM01, kho K01, tháng 06/2026, giờ Việt Nam. Ca chính dùng VND; thuế, chiết khấu và chênh lệch tỷ giá bằng 0. Không áp dụng các con số này vào hồ sơ thuế, thanh toán hoặc hệ thống sản xuất thực.

Bài không giả định thêm một quy định nội bộ, ngưỡng dung sai hay điều khoản hợp đồng ngoài dữ kiện đã cho. Những quy tắc riêng phục vụ phép thử được ghi rõ là quy tắc nghiệm thu mẫu.

## 2. Nghiệm thu nghiệp vụ khác với nhìn một trạng thái thành công

Có ba câu hỏi độc lập:

| Lớp kiểm tra | Câu hỏi phải trả lời | Bằng chứng tối thiểu |
|---|---|---|
| Dịch vụ đã thực hiện | Hai chuyến nào đã giao, bao nhiêu kg, có trùng sự kiện không? | Delivery, FO, chứng từ giao nhận và lịch sự kiện |
| Giá trị được chấp nhận | Cơ sở tính nào làm phát sinh từng khoản tiền? | Điều kiện cước, lượng thực giao, bảng tính từng dòng, phê duyệt sai lệch |
| Nghĩa vụ kế toán | Công ty đang nợ ai, bao nhiêu, từ những chứng từ nào? | Chứng từ quyết toán, hồ sơ hóa đơn, dòng kế toán và sổ chi tiết nhà cung cấp |

Một FO hoàn thành không chứng minh hóa đơn đúng giá. Một hóa đơn được lưu không chứng minh đã hạch toán. Một hóa đơn bị chặn thanh toán cũng không nhất thiết chưa ghi công nợ: cần đọc đúng trạng thái và chứng từ kế toán liên quan.

Với SAP, freight settlement document (FSD) nối dữ liệu quyết toán cước với quy trình kiểm tra hóa đơn. Không đồng nhất FSD với hóa đơn nhà cung cấp hoặc với giao dịch trả tiền. Chức năng và thuật ngữ này được mô tả trong [SAP Help: Freight Settlement Document](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/e3dc5400c1cc41d1bc0ae0e7fd9aa5a2/2f90ba3c7a8540e59f5ca0959d82e994.html?locale=en-US&state=PRODUCTION&version=2025.002).

### 2.1. Ghi môi trường trước khi chạy thử

Hồ sơ cần nêu:

1. Phiên bản và hình thức triển khai SAP S/4HANA/TM.
2. TM nằm cùng hệ thống hay tích hợp sang hệ thống khác.
3. Luồng quyết toán thực tế được bật và phạm vi mua dịch vụ tương ứng.
4. Ca đang nhận hóa đơn nhà vận tải hay dùng tự lập hóa đơn ERS.
5. Người có quyền lập, kiểm tra và phê duyệt; đối tượng chi phí được phép nhận.
6. Chứng từ đầu kỳ, ngày chốt và bộ dữ liệu đã khôi phục cho lần chạy.

Bài chọn **ca nhận hóa đơn nhà vận tải**, không tự bật ERS và không giả định có SAP Business Network for Logistics. Nếu chỉ đọc tài liệu hoặc đối chiếu bảng tính mà chưa có hệ thống thử, ghi đúng phạm vi đó; không đánh dấu bước hạch toán hoặc tích hợp là đã chạy.

## 3. Bộ dữ liệu đủ để thực hiện ca TM-08

### 3.1. Hàng hóa và hai chuyến đã giao

HH-08 tính theo chiếc; mỗi chiếc nặng 1 kg. Tồn đầu bằng 0. TM01 mua 100 chiếc của NCC-08 với giá 100.000 đồng/chiếc:

- GR-81 ngày 04/06: nhận 60 chiếc lô L8, kiện HU-81, vị trí A01.
- GR-82 ngày 07/06: nhận 40 chiếc cùng lô, kiện HU-82, vị trí A02.
- SO-08 bán chịu 75 chiếc cho KH-08, giá 160.000 đồng/chiếc.
- DL-81 giao 50 chiếc từ A01; FO-81 chở chuyến này ngày 10/06.
- DL-82 giao 25 chiếc từ A02; FO-82 chở chuyến này ngày 11/06 sau khi khách chấp thuận dời lịch một ngày.
- Xe có tải tối đa 50 kg. Không có chuyến thứ ba trong ca chính.

Máy quét từng gửi lại cùng tác vụ lấy 25 chiếc của DL-82. Đây là thông điệp lặp, không phải một lần xuất bổ sung.

Sau hai lần giao, khách trả 5 chiếc từ DL-82 theo RT-08 ngày 12/06. Hàng đủ điều kiện bán được nhập vào kiện mới HU-RT08 tại A02, đồng thời CM-08 giảm phải thu 800.000 đồng. Gửi lại RT-08 phải giữ nguyên mã và không tạo nghiệp vụ mới.

**Không suy diễn cước chiều trả:** dữ kiện không có chuyến vận tải trả hàng, hợp đồng giảm cước hoặc lệnh hoàn cước. RT-08 làm thay đổi hàng và công nợ khách, không tự biến lượng thực giao của FO-82 từ 25 kg thành 20 kg.

### 3.2. Điều kiện cước nhà vận tải

VC-02 yêu cầu thanh toán cho hai chuyến theo biểu mẫu:

```text
Cước một chuyến
= 200.000 đồng/chuyến
+ 8.000 đồng/kg × khối lượng thực giao của chuyến
+ phụ phí 50.000 đồng/chuyến, chỉ một lần
```

Tiền trước phụ phí của FO-81 và FO-82 lần lượt là 600.000 và 400.000 đồng. Nhà vận tải gửi yêu cầu tổng 1.150.000 đồng vì lặp một phụ phí. Bài yêu cầu chỉ chấp nhận giá trị sau điều chỉnh, hạch toán riêng vào chi phí bán hàng và chưa chi tiền.

Bộ dữ liệu **không chỉ rõ phụ phí bị lặp nằm trên dòng của FO nào**, cũng chưa cho số hóa đơn, ngày hóa đơn hoặc số chứng từ SAP. Khi chạy thật trên môi trường thử, lấy những thông tin đó từ chứng từ được cấp. Không tự đặt vào biên bản như thể đã quan sát được. Có thể kết luận tổng bị tính thừa nhưng chưa quy lỗi cụ thể cho FO-81 hay FO-82 nếu chưa xem chi tiết.

“Hóa đơn điều chỉnh” trong bài là hồ sơ mà nhà vận tải gửi để sửa yêu cầu tính tiền. Trước khi nhập SAP, cần xác định nó là bản thay thế chưa hạch toán, chứng từ giảm bổ sung hay hồ sơ đảo và lập lại. Không dùng tên tệp hoặc chữ “điều chỉnh” để tự chọn loại nghiệp vụ kế toán.

### 3.3. Mốc thời gian liên quan

| Chuyến | Xuất kho thực tế | Hẹn đầu | Hẹn đã được duyệt gần nhất | Khách nhận | ERP nhận phiếu xuất |
|---|---|---|---|---|---|
| FO-81 / DL-81 | 10/06 08:00 | 10/06 10:00 | 10/06 10:00 | 10/06 09:50 | 10/06 08:05 |
| FO-82 / DL-82 | 11/06 08:30 | 10/06 11:00 | 11/06 11:00 | 11/06 11:20 | 12/06 07:30 |

Khách duyệt dời lịch FO-82 lúc 09:00 ngày 10/06. ERP nhận DL-82 trước khi lập AR-08 lúc 08:00 ngày 12/06; RT-08 đến lúc 10:00 cùng ngày.

Dùng những mốc này để kiểm chứng đúng chứng từ và tính đầy đủ của dữ liệu. Chúng không tự tạo quyền thu thêm một phụ phí. Không có dữ kiện về phạt giao trễ hoặc phí lưu xe trong ca chính.

### 3.4. Các số liệu kế toán cần giữ riêng

- AR-08 cho 75 chiếc có giá trị 12.000.000 đồng; CM-08 giảm 800.000 đồng do trả 5 chiếc.
- IN-08 của VC-01 là **cước mua** 1.000.000 đồng, phân bổ cho 100 chiếc; không phải hóa đơn VC-02.
- KH-08 trả 8.000.000 đồng theo RC-08.
- Theo nhánh ngân hàng giả lập PAY-08, NCC-08 đã được thanh toán 10.000.000 đồng và VC-01 đã được thanh toán 1.000.000 đồng; chỉ tính mỗi dòng sao kê duy nhất một lần.
- VC-02 chưa được thanh toán.

Việc tách VC-01 và VC-02 ngăn một lỗi rất dễ gặp: thấy cùng chữ “cước” rồi vốn hóa cả cước bán vào giá nhập HH-08.

## 4. Dựng bản đồ bằng chứng trước khi tính tiền

Bảng làm việc nên có một dòng kiểm soát cho mỗi chuyến, không chỉ một dòng tổng hóa đơn:

| Nhóm thông tin | Cột cần thu thập |
|---|---|
| Nhận diện | Công ty, carrier/invoicing party theo hồ sơ, FO, delivery, ngày thực hiện |
| Khối lượng | Lượng xuất, lượng đã giao được xác nhận, đơn vị nguồn và đơn vị tính cước |
| Giá | Tham chiếu biểu cước, thời gian hiệu lực, khoản cố định, mức/kg, phụ phí |
| Quyết toán | FSD hoặc đối tượng tương đương của luồng được bật; các dòng và quan hệ kế tiếp |
| Hóa đơn | Số tham chiếu bên ngoài, phiên bản, bản gốc bị sửa, dòng cước, trạng thái xử lý |
| Kế toán | Chứng từ, tài khoản chi phí/trung gian, đối tượng CO, công nợ và tình trạng thanh toán |

### 4.1. Hai chiều kiểm tra

**Đi xuôi:** từ DL-81/DL-82 tìm FO-81/FO-82, rồi tìm các dòng cước, quyết toán và hóa đơn liên quan.

**Đi ngược:** từ tổng yêu cầu của VC-02 truy về từng dòng phụ phí, rồi về chuyến và bằng chứng thực hiện.

Đi xuôi phát hiện một chuyến bị bỏ sót. Đi ngược phát hiện một dòng không có chuyến thực, một khoản phụ phí không có cơ sở hoặc một hóa đơn đã được đưa vào công nợ từ trước.

Đừng buộc mô hình thành “hai FO phải có đúng hai FSD, hai PO và hai hóa đơn”. Quyết toán có thể tách hoặc gộp theo cấu hình. Cần bảo toàn liên kết và tổng của hai dịch vụ, không áp đặt số lượng chứng từ kỹ thuật.

Trong luồng MM dịch vụ được SAP Learning minh họa, FSD được chuyển sang MM để tạo chứng từ mua dịch vụ và nghiệm thu; các chứng từ đó hỗ trợ ghi nhận dự tính và kiểm tra hóa đơn. Xem [Mapping Freight Settlement to Materials Management](https://learning.sap.com/courses/charges-and-settlement-in-sap-s-4hana-transportation-management/mapping-freight-settlement-to-materials-management). Hãy ghi số thực phát sinh trong hệ thống thử thay vì chép số lượng chứng từ của hình minh họa.

### 4.2. Không nhập nhằng “đủ bằng chứng” và “giá đã đúng”

Một bằng chứng giao nhận hợp lệ có thể xác nhận đã giao 25 kg, nhưng không xác nhận phụ phí được tính hai lần. Tương tự, biểu cước có thể đúng nhưng hóa đơn chọn nhầm chuyến.

Trước khi duyệt, cả ba phép nối sau đều phải truy được:

```text
Dòng khối lượng → chứng từ thực hiện của đúng FO
Dòng đơn giá/phụ phí → điều kiện được chấp thuận cho đúng chuyến
Dòng công nợ → hóa đơn có hiệu lực và chuỗi sửa đổi của nó
```

## 5. Thiết kế cách tính và kiểm soát phụ phí

### 5.1. Đơn vị tính phải khớp trước khi so tổng

Mỗi chiếc HH-08 tương đương 1 kg trong bộ dữ liệu này. Dùng mối quan hệ đó cho ca TM-08, không coi “chiếc = kg” là quy tắc chung.

Khoản cố định và phụ phí có cơ sở **chuyến**; thành phần biến đổi có cơ sở **kg thực giao**. Nếu mẫu bảng tính nhân cả phụ phí với kg, hoặc nhân phụ phí theo số dòng delivery, tổng có thể sai ngay cả khi mức 50.000 được nhập đúng.

Một mô hình kiểm soát mẫu:

```text
Một dịch vụ chuyến có hiệu lực
    → một khoản cố định theo chuyến
    → một khoản theo kg thực giao
    → một phụ phí có điều kiện, tối đa một lần trong ca này
```

“Chỉ một lần” là yêu cầu nghiệp vụ cần kiểm thử, không phải lời khẳng định SAP tự chặn mọi dòng trùng. Phải xem dữ liệu tính cước, cách tổng hợp, dòng nhập tay và các giao diện có cùng tạo khoản phụ phí hay không.

### 5.2. Khóa chống trùng phải thể hiện bản chất nghiệp vụ

Ở bảng kiểm thử, khóa theo dõi phụ phí có thể gồm:

```text
Công ty + nhà vận tải + định danh chuyến + loại phụ phí + cơ sở áp dụng
```

Đây là **khóa đối chiếu mẫu**, không phải tên khóa kỹ thuật mặc định trong SAP. Nếu hệ thống có nhiều chặng hay nhiều loại phụ phí thật, phải bổ sung phân biệt theo hợp đồng; không dùng quy tắc của ca hai chuyến để xóa các khoản hợp lệ khác.

Với dữ liệu này, hai phụ phí của hai FO là hợp lệ; một phụ phí lặp trên cùng cơ sở mới là khoản phải loại. Không “sửa” bằng cách xóa hết phụ phí hoặc gộp hai chuyến thành một.

### 5.3. Chặn dòng sai thay vì làm tổng trông đúng

Những cách sửa không được chấp nhận:

- Giữ phụ phí lặp nhưng giảm mức theo kg để tổng về số mong muốn.
- Nâng giá quyết toán nội bộ cho bằng hóa đơn rồi tuyên bố không còn sai lệch.
- Tạo chiết khấu không có trong tình huống để bù dòng thừa.
- Đổi lượng đã giao của FO-82 theo số hàng khách trả sau đó.
- Cộng một khoản âm không có tham chiếu, không nêu nó đang sửa dòng nào.

Cách sửa phải để người khác đọc lại và biết **sai ở đâu, sửa bằng hồ sơ nào, tại sao số cuối có căn cứ**.

## 6. Quy trình ca chính: phát hiện trước khi hạch toán hóa đơn sai

Ca chính của bài nghiệm thu chọn điểm bắt đầu rõ ràng: yêu cầu 1.150.000 đồng đã được nhận để kiểm tra nhưng **chưa hạch toán thành hóa đơn nhà cung cấp**. Nếu trạng thái thực tế khác, dừng và chuyển sang nhánh riêng ở phần 8, không áp dụng lẫn hai cách.

### Bước 1. Khóa phạm vi và chụp trạng thái đầu

Lưu danh sách FO, delivery, chứng từ quyết toán đang có, hóa đơn đã ghi nếu có và các dòng công nợ VC-02 thuộc ca này. Xác nhận không có hóa đơn đã ghi sổ cho cùng hai dịch vụ.

Nếu FSD/biên bản nghiệm thu dịch vụ đã ghi nhận cước dự tính, giữ bằng chứng đó. “Chưa hạch toán hóa đơn” không có nghĩa “chưa có chi phí hoặc khoản trung gian”.

### Bước 2. Xác nhận hai dịch vụ và khối lượng

Đối chiếu FO-81 với DL-81; FO-82 với DL-82. Kiểm tra thông điệp quét lặp không làm tăng lượng xuất hoặc tạo một chuyến nữa.

Giữ ba thời điểm riêng của DL-82: ngày xuất thực, giờ ERP nhận phiếu và giờ khách nhận. Không sử dụng giờ nhận dữ liệu để đổi ngày vận tải đã thực hiện.

### Bước 3. Tính lại cước độc lập

Lấy biểu cước đã được chấp thuận, không lấy tổng trên hóa đơn làm số đầu vào cho phép tính. Tính từng thành phần theo chuyến rồi cộng lại.

Lưu bảng tính và bản điều kiện dùng để tính. Nếu biểu cước trong hệ thống khác dữ kiện bài, báo sai lệch; không âm thầm sửa dữ kiện hoặc nhập một số tổng đè lên kết quả.

### Bước 4. Ghi nhận sai lệch theo dòng

Đặt yêu cầu sai vào trạng thái xử lý phù hợp, lưu bản nhận ban đầu và lý do không chấp nhận. Bảng sai lệch có:

- Số hồ sơ và dòng bị tranh chấp theo chứng từ thực.
- Khoản tiền yêu cầu, số tính lại và chênh lệch.
- Cơ sở chứng minh phụ phí chỉ phát sinh một lần mỗi chuyến.
- Người kiểm tra và người có quyền chấp thuận cách xử lý.
- Tình trạng chưa hạch toán/chưa thanh toán đã được xác minh.

Nếu chưa tìm được dòng lặp, ghi “đã xác định thừa ở cấp tổng; chờ chỉ rõ dòng”. Không tự kết luận chuyến cụ thể là nguồn lỗi.

### Bước 5. Tiếp nhận hồ sơ sửa từ VC-02

Hồ sơ mới phải có liên hệ với bản sai và mô tả khoản đã sửa. Kiểm tra cả dòng lẫn tổng. Chữ “đã điều chỉnh” trong tên tài liệu không thay thế phép tính.

Ở ca chưa hạch toán, chỉ có **một yêu cầu có hiệu lực để đi tiếp**. Bản đầu giữ trong lịch sử với trạng thái không còn dùng để tạo nghĩa vụ. Không tạo một khoản giảm kế toán chỉ để sửa một bản chưa hề ghi công nợ.

Trường hợp nhà vận tải giữ nguyên số bên ngoài nhưng gửi phiên bản sửa, cần lưu quan hệ phiên bản và bằng chứng thay thế. Đừng bỏ kiểm tra trùng vô điều kiện; cũng đừng cấm mọi sửa hợp lệ chỉ vì số bên ngoài trùng nhau.

### Bước 6. Đối chiếu quyết toán, MM và kiểm tra hóa đơn

Theo luồng thực tế đã bật, truy từ các dòng cước được chấp nhận sang hồ sơ quyết toán và chứng từ mua dịch vụ. Xem giá trị đã nghiệm thu, đã kiểm tra hóa đơn và còn mở theo từng tham chiếu.

SAP hỗ trợ kiểm tra hóa đơn carrier trong MM với tham chiếu vận tải, đồng thời phản hồi thông tin hóa đơn về FSD. Luồng cụ thể phụ thuộc triển khai và cấu hình; xem [Verifying Carrier Invoices and Self-Billing](https://learning.sap.com/courses/charges-and-settlement-in-sap-s-4hana-transportation-management/verifying-carrier-invoices-and-self-billing). Đối với bài này, lấy chứng từ và log thực tế làm bằng chứng, không suy thành công chỉ từ việc đã bấm gửi.

Nếu lỗi tích hợp xuất hiện, tra đối tượng đã tạo trước khi xử lý lại. Không lập thêm PO dịch vụ hoặc thêm hóa đơn bằng tay chỉ vì màn hình TM chưa cập nhật.

### Bước 7. Hạch toán một lần và đối chiếu sổ

Trong môi trường thử được phân quyền, chỉ chuyển hồ sơ đúng sang bước hạch toán theo quy trình đã duyệt. Sau đó kiểm tra cả chi phí, khoản trung gian và công nợ VC-02.

Mốc kết thúc ca chính là **đã chấp nhận dịch vụ và hóa đơn đúng, chưa thanh toán VC-02**. Không tạo lệnh ngân hàng, không ghi đã chi, không cố xóa số dư nhà vận tải để màn hình “sạch”.

## 7. Đọc FI/CO mà không ghi chi phí hai lần

### 7.1. Theo bản chất khoản tiền

| Khoản | Thuộc ai? | Thuộc luồng nào? | Cách kiểm tra trong ca |
|---|---|---|---|
| Cước mua IN-08 | VC-01 | Đưa hàng mua về kho | Giữ riêng phần phân bổ giá hàng |
| Cước giao hai chuyến | VC-02 | Bán và giao HH-08 cho KH-08 | Chi phí bán hàng theo giả định bài |
| CM-08 | KH-08 | Khách trả hàng | Giảm doanh thu/phải thu theo dữ liệu |
| Bản sửa hóa đơn carrier | VC-02 | Sửa yêu cầu cước sai | Không tạo nhận hàng hoặc trả hàng HH-08 |

Mã tài khoản G/L và đối tượng CO cụ thể do hệ thống thử cấp. Không tự chọn một số tài khoản Việt Nam hay một cost center rồi trình bày như thiết lập sẵn của TM01.

### 7.2. Sơ đồ kế toán giản lược của ca có ghi nhận dự tính

Nếu luồng thử đã ghi chi phí khi nghiệm thu dịch vụ, có thể dùng sơ đồ kiểm soát sau để đọc chứng từ:

```text
Nghiệm thu/ghi nhận dịch vụ:
    Nợ: chi phí cước bán
    Có: khoản trung gian ghi nhận dịch vụ

Nhận và kiểm tra hóa đơn khớp:
    Nợ: khoản trung gian tương ứng
    Có: phải trả VC-02
```

Đây là mô hình đối chiếu bản chất, không phải bộ bút toán cấu hình áp dụng cho mọi phiên bản. Đọc tài khoản, thời điểm và hướng Nợ/Có từ chứng từ thực.

Hai bước là sự chuyển đổi nghĩa vụ qua các tài khoản liên quan, **không phải hai lần mua cùng dịch vụ**. Cộng số ở FSD, SES và hóa đơn để báo “tổng chi phí” là sai vì có thể cộng cùng một giá trị ba lần.

Kết quả cần kiểm tra:

- Chi phí ròng của hai dịch vụ đúng bằng giá trị hợp lệ, không gấp đôi.
- Hóa đơn khớp làm rõ hoặc tất toán phần trung gian tương ứng theo luồng đã chọn.
- Công nợ VC-02 còn mở vì chưa trả tiền.
- Đối tượng CO đúng với chi phí cước bán; không cộng một lần ở FI và một lần nữa ở CO.
- Bản yêu cầu sai chưa hạch toán không tạo một dòng chi phí âm hoặc một công nợ bù trừ giả.

Một trạng thái “blocked for payment” không chứng minh bản sai chưa hạch toán. Nếu đã có chứng từ FI thì phải tính nó vào chuỗi đối chiếu, dù chưa thể thanh toán.

## 8. Nhánh độc lập khi phát hiện sau khi đã hạch toán

Phần này là **phép thử khác**, phải khôi phục hoặc sao chép dữ liệu trước khi chạy. Không cộng các chứng từ của nó vào kết quả ca chính.

### 8.1. Xác định điều đang sai

Phân biệt:

1. Giá quyết toán đúng nhưng hóa đơn carrier đã bị ghi thừa.
2. Giá quyết toán cũng bị sai và đã chuyển xuống MM/FI.
3. Chỉ bản hồ sơ thương mại sai, chưa có bất kỳ hóa đơn kế toán nào.
4. Hai hóa đơn cùng dịch vụ đã bị ghi trùng.

Mỗi trường hợp cần cách sửa khác nhau. Không dùng một thao tác “hủy FSD” cho tất cả; càng không tạo một hóa đơn mới đầy đủ trong khi bản cũ vẫn còn hiệu lực.

SAP có quy trình sửa cước và chiến lược xử lý FSD sau thay đổi; điều kiện sử dụng phụ thuộc loại chứng từ, trạng thái và cấu hình. Xem [Correcting Freight Charges](https://learning.sap.com/courses/charges-and-settlement-in-sap-s-4hana-transportation-management/correcting-freight-charges). Sửa hóa đơn bên ngoài không tự chứng minh cần thay đổi giá FO/FSD vốn đang đúng.

### 8.2. Hai mẫu đối chiếu giá trị, không phải lệnh thao tác

Nếu kế toán chọn một cách sửa được hệ thống thử hỗ trợ và đã duyệt, hồ sơ phải chứng minh một trong các mẫu ròng sau:

```text
Mẫu giảm đúng phần tính thừa:
    Hóa đơn đã ghi              1.150.000
    Khoản giảm hợp lệ              50.000
    Nghĩa vụ ròng               1.100.000

Mẫu đảo đầy đủ rồi lập lại:
    Hóa đơn đã ghi              1.150.000
    Đảo/giảm toàn bộ            -1.150.000
    Hóa đơn đúng mới            1.100.000
    Nghĩa vụ ròng               1.100.000
```

**Không thực hiện cả hai mẫu trên cùng một chuỗi.** Nếu đã giảm 50.000 rồi lại ghi thêm hóa đơn 1.100.000 không triệt tiêu đúng bản cũ, số dư sẽ không còn là nghĩa vụ đúng.

Đối với MM, subsequent debit/credit dùng để điều chỉnh giá trị của giao dịch đã được lập hóa đơn mà không đổi lượng đã lập hóa đơn; chọn được chức năng và đối tượng tham chiếu hay không phải kiểm tra trong môi trường thực. Nguồn đối chiếu: [SAP Help: Subsequent Debits/Credits](https://help.sap.com/docs/SAP_ERP_SPV/98eed63ea3a544af84eb972dc68b0e84/e170b6531de6b64ce10000000a174cb4.html). Tài liệu này là SAP ERP; không coi các bước màn hình của nó là cam kết cho mọi phiên bản S/4HANA.

Khi đề xuất đảo, kiểm tra điều kiện của chứng từ và chuỗi liên kết; không sửa trực tiếp nội dung một chứng từ đã ghi sổ. Cơ chế đảo hóa đơn MM và các điều kiện được trình bày trong [SAP Help: Reversals](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0e602d466b99490187fcbb30d1dc897c/4071b6531de6b64ce10000000a174cb4.html).

### 8.3. Điều kiện kết thúc nhánh sau hạch toán

Không chỉ nhìn phép trừ công nợ. Phải đọc cả:

- Giá trị dịch vụ hợp lệ còn hiệu lực.
- Giá trị hóa đơn/giảm/đảo ròng cho VC-02.
- Chi phí ròng và mọi khoản chênh lệch còn treo.
- Quan hệ giữa bản gốc, hồ sơ sửa, chứng từ điều chỉnh và thông tin trả về TM.
- Số lượng dịch vụ và lượng hàng: không bị đổi chỉ vì sửa phụ phí.
- Dấu vết duyệt và lý do, không xóa lịch sử để che bản sai.

Nếu khoản thừa đã được thanh toán, phát sinh thêm bài toán thu hồi hoặc bù trừ. **Ca TM-08 không có việc này**; không bịa một khoản hoàn tiền trong kết quả nghiệm thu.

## 9. Gửi lại hồ sơ và xử lý thông điệp trễ

### 9.1. Bốn loại “lặp” không được đánh đồng

| Tình huống | Ý nghĩa | Yêu cầu kiểm soát |
|---|---|---|
| Máy quét gửi lại thao tác DL-82 | Lặp xác nhận kho | Không trừ thêm 25 chiếc, không tạo chuyến mới |
| RT-08 gửi lại cùng mã | Lặp trả hàng | Không nhận thêm 5 chiếc hoặc giảm phải thu thêm |
| Carrier gửi lại đúng bản hóa đơn đã xử lý | Lặp yêu cầu thanh toán | Không tạo thêm nghĩa vụ |
| Carrier gửi bản sửa có liên hệ với bản sai | Phiên bản thương mại mới | Kiểm tra quan hệ thay thế/điều chỉnh, không tự coi là dịch vụ mới |

Một số kiểm tra trùng của SAP MM phụ thuộc dữ liệu tham chiếu và cấu hình. Phạm vi kiểm tra hóa đơn không bảo đảm bao phủ mọi credit hoặc giao diện. Vì vậy bài nghiệm thu phải thử riêng gửi lại bản sửa và khoản giảm, thay vì chỉ tin vào một cảnh báo hóa đơn. Xem [SAP Help: Check for Duplication of Invoice Entry](https://help.sap.com/docs/sap_erp/98eed63ea3a544af84eb972dc68b0e84/a971b6531de6b64ce10000000a174cb4.html).

### 9.2. Mẫu sổ theo dõi hồ sơ ngoài

```text
Định danh nghiệp vụ: TM01 / VC-02 / dịch vụ FO-81 + FO-82
Bản nhận ban đầu: số ngoài thực tế, phiên bản, số tiền, thời điểm nhận
Sai lệch: phụ phí lặp, dòng được xác minh, số tiền không chấp nhận
Hồ sơ sửa: loại sửa, tham chiếu bản đầu, số/phiên bản thực tế
Chứng từ có hiệu lực: đường dẫn hoặc số chứng từ trong hệ thống thử
Tình trạng bản đầu: chưa ghi / đã đảo / đã giảm theo nhánh được duyệt
Lần gửi lại: nhận diện lại cùng nghiệp vụ, không tạo nghĩa vụ mới
```

Sổ này không thay thế cơ chế tích hợp hoặc kiểm tra trùng của hệ thống. Nó giúp người nghiệm thu chứng minh đầu vào được xử lý nhất quán qua nhiều màn hình.

### 9.3. Chậm cập nhật không đồng nghĩa chưa hạch toán

Nếu TM chưa hiện thông tin hóa đơn nhưng MM/FI đã có chứng từ đúng, phải xem log và quan hệ nhận diện trước khi thử lại. Hai tín hiệu “màn hình chưa đổi” và “không có chứng từ được tạo” không tương đương.

Kết quả thử gửi lại phải kiểm tra **số dư và tập chứng từ**, không chỉ thông báo “đã nhận”. Tính lặp an toàn nghĩa là kết quả nghiệp vụ không đổi sau một yêu cầu trùng, dù lịch sử có thêm bản ghi tiếp nhận.

## 10. Bộ bài thực hành nghiệm thu

Dừng đọc trước phần tự đối chiếu nếu muốn tự giải. Các nhiệm vụ dưới đây dùng nguyên bộ dữ liệu phần 3; không cần truy cập file bài khác.

### Bài A. Dịch vụ và giá trị cước

1. Lập hai dòng cho FO-81 và FO-82: delivery, lượng thực giao, đơn vị, khoản cố định, khoản theo kg, phụ phí hợp lệ, tổng.
2. Tính tổng hai chuyến và chênh lệch với yêu cầu 1.150.000.
3. Chỉ ra dữ kiện nào đủ để kết luận có khoản thừa và dữ kiện nào còn thiếu để gắn dòng lỗi vào một FO cụ thể.
4. Giải thích vì sao RT-08 không tự làm giảm cước FO-82.
5. Đối chiếu mức tải tối đa, nhưng không dùng giới hạn tải thay cho lượng thực giao.

### Bài B. Hồ sơ điều chỉnh trước hạch toán

Bắt đầu từ yêu cầu sai chưa hạch toán; các dịch vụ đã hoàn tất. Mô tả cách:

1. Giữ bản sai làm lịch sử, xác nhận chưa có công nợ từ bản đó.
2. Nhận bản sửa, đối chiếu dòng cước và xác định bản có hiệu lực.
3. Truy chuỗi quyết toán/MM/hóa đơn mà hệ thống thử hỗ trợ.
4. Chứng minh một nghĩa vụ ròng, chi phí một lần, VC-02 chưa được trả.
5. Xử lý việc gửi lại bản sửa mà không sinh thêm hóa đơn.

Nếu chưa có hệ thống, nộp bảng tính và kịch bản; đánh dấu bước tích hợp, ghi sổ và thử gửi lại là chưa thực hiện.

### Bài C. Nhánh sau hạch toán độc lập

Trên bản sao khác, giả định đã ghi một hóa đơn 1.150.000 và chưa thanh toán. Đề xuất một phương án sửa được môi trường thử hỗ trợ; nêu điều kiện phải kiểm tra trước khi thao tác.

Lập bảng giá trị ròng và danh sách chứng từ cần đọc sau sửa. Phân biệt chứng từ giảm giá trị với nghiệp vụ trả hàng HH-08. Không tự chọn cả hai phương án sửa cho một lần chạy.

### Bài D. Đối chiếu kinh doanh và sổ cuối

Từ mua 100 chiếc, giao 75, nhận lại 5, cước mua 1.000.000, giá bán và số thu đã cho:

1. Tính tồn theo vị trí/kiện và tổng tồn cuối.
2. Tính doanh thu thuần, giá vốn thuần và lãi gộp.
3. Tính kết quả sau chi phí cước bán đúng.
4. Xác định công nợ KH-08, VC-02 và tác động của việc chưa trả VC-02 lên tiền.
5. Chỉ ra chỉ tiêu nào sẽ sai nếu phụ phí trùng vẫn được ghi chi phí.

### Bài E. Bằng chứng và kết luận

Lập hồ sơ có các cột:

| Ca thử | Dữ liệu đầu | Hành động trong phạm vi thử | Kết quả mong đợi | Kết quả thực tế | Bằng chứng | Kết luận |
|---|---|---|---|---|---|---|
| Điền từng ca | Nêu trạng thái ban đầu | Không ghi chung “test thành công” | Có số hoặc điều kiện rõ ràng | Chỉ ghi điều đã quan sát | Số chứng từ/log/ảnh theo môi trường | Đạt / không đạt / chưa chạy |

Mỗi ca âm phải khôi phục trạng thái đầu hoặc dùng bản sao riêng. Không để lần chạy thất bại của ca này làm đầu vào không xác định cho ca sau.

## 11. Phần tự đối chiếu

### 11.1. Hai chuyến và khoản cước thừa

| Thành phần | FO-81 | FO-82 | Tổng |
|---|---:|---:|---:|
| Lượng thực giao | 50 kg | 25 kg | 75 kg |
| Cố định | 200.000 | 200.000 | 400.000 |
| Theo kg | 400.000 | 200.000 | 600.000 |
| Trước phụ phí | 600.000 | 400.000 | 1.000.000 |
| Phụ phí hợp lệ | 50.000 | 50.000 | 100.000 |
| **Cước được chấp nhận** | **650.000** | **450.000** | **1.100.000** |

Số thừa bằng 1.150.000 − 1.100.000 = **50.000 đồng**. Hai chuyến chỉ cho hai phụ phí; bản yêu cầu sai đã bao gồm ba lần mức 50.000 trong tổng.

Giới hạn 50 kg được đáp ứng ở cả hai FO; FO-82 chở 25 kg chứ không phải 50 kg. Lấy mức tải xe làm lượng tính tiền sẽ làm sai thành phần theo kg.

Chưa đủ dữ liệu để xác định phụ phí thừa được gắn vào dòng nào trong bản nhận. Kết luận đúng phải giữ sự phân biệt giữa “biết số thừa” và “đã quan sát dòng gây thừa”.

### 11.2. Hàng và kiện vẫn giữ đúng sau sửa hóa đơn carrier

```text
Tổng tồn cuối = 100 nhận − 75 đã xuất + 5 khách trả = 30 chiếc
```

| Vị trí | Kiện | Tồn cuối |
|---|---|---:|
| A01 | HU-81 | 10 chiếc |
| A02 | HU-82 | 15 chiếc |
| A02 | HU-RT08 | 5 chiếc |
| **Tổng lô L8** | Ba kiện riêng | **30 chiếc** |

Sửa phụ phí không tạo biến động hàng. Nếu sau khi xử lý hóa đơn carrier tồn tăng lên 35 hoặc giảm xuống 5, cần kiểm tra đã chạy lặp RT-08 hoặc DL-82, không chữa bằng điều chỉnh kho không có căn cứ.

Tổng hàng vận tải đã giao là 75 chiếc/75 kg. Lượng bán thuần còn 70 chiếc sau trả hàng. Hai chỉ tiêu khác nhau và không dùng thay nhau khi tính cước hai chuyến đã hoàn tất.

### 11.3. Thời gian: ba phép đo riêng

- FO-81: 09:50 − 10:00 = **sớm 10 phút**.
- FO-82 theo lịch khách duyệt: 11/06 11:20 − 11/06 11:00 = **trễ 20 phút**.
- FO-82 theo lịch gốc: 11/06 11:20 − 10/06 11:00 = **trễ 24 giờ 20 phút**.
- Độ trễ phiếu DL-82 vào ERP: 12/06 07:30 − 11/06 08:30 = **23 giờ**.

Không cộng 23 giờ vào độ trễ giao hàng, không gán ngày khách nhận bằng ngày ERP nhận phiếu và không biến lịch dời thành phụ phí thứ ba.

### 11.4. Chi phí, kết quả kinh doanh và công nợ

Cước mua phân bổ 1.000.000 / 100 = 10.000 đồng mỗi chiếc. Giá vốn đơn vị theo giả định bài là 110.000 đồng.

| Chỉ tiêu | Phép tính | Kết quả |
|---|---|---:|
| Tồn cuối | 30 × 110.000 | 3.300.000 |
| Doanh thu thuần | 12.000.000 − 800.000 | 11.200.000 |
| Giá vốn thuần | (75 − 5) × 110.000 | 7.700.000 |
| Lãi gộp | 11.200.000 − 7.700.000 | 3.500.000 |
| Cước bán hợp lệ | Hai chuyến | 1.100.000 |
| Kết quả sau cước bán | 3.500.000 − 1.100.000 | 2.400.000 |
| Phải thu KH-08 | 11.200.000 − 8.000.000 | 3.200.000 |
| Phải trả VC-02 | Cước đúng, chưa chi | 1.100.000 |

Nếu giữ phụ phí lặp, chi phí bán sẽ thừa 50.000 và kết quả sau cước bị giảm sai còn 2.350.000. Việc sau đó trả tiền đúng chưa tự sửa chi phí nếu hồ sơ hóa đơn thừa vẫn còn trong sổ.

Trong ca chính, NCC-08 và VC-01 đã được thanh toán theo các dòng sao kê duy nhất của nhánh PAY-08. Tiền đầu kỳ 20.000.000, thu 8.000.000, chi 11.000.000, nên tiền cuối là 17.000.000. Không trừ tiếp cước VC-02 vì chưa thanh toán.

Đối chiếu sổ giản lược cuối tháng:

```text
Tài sản:
17.000.000 tiền + 3.200.000 phải thu + 3.300.000 tồn = 23.500.000

Nguồn vốn:
1.100.000 phải trả + 20.000.000 vốn đầu kỳ + 2.400.000 kết quả = 23.500.000
```

Đẳng thức cân chỉ là một kiểm tra tổng. Một bút toán chi phí sai kèm công nợ sai vẫn có thể làm bảng cân. Phải có cả đối chiếu từng khoản cước và từng hồ sơ hóa đơn.

## 12. Ma trận nghiệm thu và ca âm

Các số dưới đây là kết quả kỳ vọng, không phải tuyên bố đã chạy hệ thống.

| Mã ca mẫu | Điều kiện thử | Điều phải chứng minh |
|---|---|---|
| T01 | Hai FO đúng lượng, biểu cước đúng | Từng chuyến và tổng khớp bảng tự đối chiếu |
| T02 | Yêu cầu tổng 1.150.000 | Phát hiện 50.000 thừa, chưa chấp nhận bản sai |
| T03 | Chưa có chi tiết dòng sai | Không tự quy phụ phí lặp cho một FO cụ thể |
| T04 | Bản sửa hợp lệ trước hạch toán | Chỉ một yêu cầu có hiệu lực và một nghĩa vụ 1.100.000 |
| T05 | Gửi lại đúng bản sửa đã xử lý | Không tăng chi phí, công nợ hoặc số dịch vụ |
| T06 | Gửi lại tác vụ lấy DL-82 | Không trừ thêm 25 chiếc, không tăng kg tính cước |
| T07 | Gửi lại RT-08 | Không tạo kiện trả thứ hai hay giảm phải thu lần hai |
| T08 | Nhầm lượng FO-82 còn 20 do trả hàng | Phép đối chiếu bác cơ sở giảm kg không được duyệt |
| T09 | Lấy tải tối đa làm lượng FO-82 | Phát hiện 50 kg sai, giữ lượng thực giao 25 kg |
| T10 | TM chưa cập nhật nhưng MM/FI đã ghi | Tra chứng từ/log trước thử lại; không tạo nghĩa vụ trùng |
| T11 | Chi phí đã ghi ở nghiệm thu, hóa đơn khớp | Chi phí ròng không bị ghi thêm toàn bộ lần nữa |
| T12 | Nhánh bản sao: hóa đơn sai đã ghi | Sửa theo một phương án được duyệt; ròng 1.100.000 |
| T13 | Gửi lại hồ sơ giảm của T12 | Không giảm thêm 50.000 ở lần gửi lại |
| T14 | Nhầm VC-01 với VC-02 | Cước mua và cước bán, đối tác và tài khoản được tách |
| T15 | Nhầm giờ ERP thành giờ giao | Số đo giao trễ và độ trễ ghi nhận vẫn tách riêng |
| T16 | Chưa có bằng chứng ghi sổ hoặc tích hợp | Kết luận chưa kiểm thử phần đó, không ghi “đạt toàn bộ” |

Với ca T12, biểu mẫu phải nói rõ giá trị quyết toán ban đầu đã đúng hay cũng bị sai. Nếu giả định này khác nhau, các chứng từ cần sửa có thể khác nhau dù tổng ròng mục tiêu giống nhau.

Từ chối một khoản sai theo quy tắc bài không đồng nghĩa chức năng tiêu chuẩn chắc chắn tự chặn. Nếu hệ thống chỉ cảnh báo hoặc cho phép người có quyền tiếp tục, ghi đúng kết quả thực, đánh giá thiết kế kiểm soát và phân quyền, không bịa một lỗi tự động đã xảy ra.

## 13. Biên bản nghiệm thu ngắn nhưng kiểm tra lại được

Một biên bản tốt không chỉ có câu “đã nhận hóa đơn điều chỉnh, số tiền đúng”. Có thể dùng cấu trúc sau:

### Phạm vi

- Công ty, kỳ, phiên bản hệ thống và phương thức tích hợp.
- Hai FO và hai delivery thuộc ca.
- Nhánh trước hạch toán hay nhánh sửa sau hạch toán.
- Không thanh toán VC-02, không thử luật thuế và không phát sinh vận tải hàng trả.

### Bằng chứng chính

- Bản điều kiện cước, bảng lượng/giá từng chuyến.
- Chứng từ giao nhận và căn cứ dời lịch FO-82.
- Bản yêu cầu sai, dòng lặp đã xác minh, hồ sơ sửa và quan hệ giữa chúng.
- Chuỗi chứng từ quyết toán, MM, hóa đơn và FI/CO của lần chạy.
- Kết quả kiểm tra công nợ, chi phí, khoản trung gian và thử gửi lại.
- Mọi bước chưa có hệ thống hoặc chưa đủ quyền để thực hiện.

### Kết luận có điều kiện rõ ràng

Chỉ ghi **đạt ca chính** khi đã có bằng chứng tương ứng cho tất cả điểm bắt buộc:

1. Hai dịch vụ hợp lệ, không biến sự kiện lặp thành giao dịch mới.
2. Hai khoản phụ phí hợp lệ và khoản lặp được loại đúng cơ sở.
3. Hồ sơ sửa truy được tới bản đầu; bản đầu không tạo nghĩa vụ đồng thời.
4. Giá trị chi phí ròng và phải trả VC-02 đều đúng, VC-02 chưa thanh toán.
5. Hàng, doanh thu, giá vốn và công nợ khách không bị sửa theo hóa đơn carrier.
6. Thử gửi lại không làm tăng hoặc giảm nghĩa vụ thêm lần nữa.
7. Các lỗi chưa xử lý được ghi rõ, không che bằng việc chỉnh số tổng.

Nếu mới hoàn tất tính toán, kết luận phù hợp là: **“Bảng tính và kịch bản đối chiếu đã hoàn tất; chưa nghiệm thu tích hợp hoặc hạch toán SAP.”** Nếu hóa đơn đã ghi nhưng phản hồi TM còn lỗi, ghi chính xác phần đã thành công và phần còn chờ; không vừa tuyên bố hoàn tất vừa bỏ qua liên kết chưa khớp.

## 14. Những nhầm lẫn cần tránh khi trình bày kết quả

- **“Đã thanh toán cước”** trong khi chỉ mới xác nhận hóa đơn: sai phạm vi, vì VC-02 còn phải trả.
- **“Hóa đơn bị khóa nên không có chi phí”**: phải đọc chứng từ FI trước khi kết luận.
- **“Tổng đúng nên dòng nào cũng đúng”**: hai sai lệch có thể bù nhau.
- **“Tất cả số 50.000 đều trùng”**: hai chuyến cần hai phụ phí hợp lệ.
- **“Hóa đơn sửa là hóa đơn thứ hai”**: phải xét nó thay thế hay điều chỉnh nghĩa vụ nào.
- **“Phụ phí lặp là do FO-82 dời lịch”**: không có căn cứ trong dữ liệu.
- **“Tạo credit memo là trả lại 5 chiếc”**: nhầm điều chỉnh cước carrier với RT-08/CM-08 của khách.
- **“FSD + SES + hóa đơn là ba khoản chi phí”**: cộng lặp cùng dịch vụ qua các giai đoạn.
- **“Đọc tài liệu SAP nghĩa là đã test SAP”**: tài liệu hỗ trợ thiết kế, không phải bằng chứng thực thi.

Điểm cốt lõi của nghiệm thu là giữ được một lời giải xuyên suốt: **hai chuyến thực, một biểu cước có căn cứ, một lịch sử sửa hóa đơn truy được, một nghĩa vụ ròng đúng và không có tác động phụ lên hàng hay tiền.**

## 15. Tài liệu chính thức để đối chiếu theo phiên bản

Các liên kết giải thích khả năng sản phẩm; số tiền, mã chứng từ và kết quả bài tập là từ bộ dữ liệu TM-08 giả lập, không phải ví dụ do SAP công bố.

- [Freight Settlement Document, SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/e3dc5400c1cc41d1bc0ae0e7fd9aa5a2/2f90ba3c7a8540e59f5ca0959d82e994.html?locale=en-US&state=PRODUCTION&version=2025.002): vai trò FSD.
- [Mapping Freight Settlement to Materials Management, SAP Learning](https://learning.sap.com/courses/charges-and-settlement-in-sap-s-4hana-transportation-management/mapping-freight-settlement-to-materials-management): quan hệ quyết toán và MM.
- [Verifying Carrier Invoices and Self-Billing, SAP Learning](https://learning.sap.com/courses/charges-and-settlement-in-sap-s-4hana-transportation-management/verifying-carrier-invoices-and-self-billing): kiểm tra hóa đơn carrier và phân biệt ERS.
- [Correcting Freight Charges, SAP Learning](https://learning.sap.com/courses/charges-and-settlement-in-sap-s-4hana-transportation-management/correcting-freight-charges): điều chỉnh cước theo trạng thái và thiết kế được bật.
- [Subsequent Debits/Credits, SAP Help cho ERP](https://help.sap.com/docs/SAP_ERP_SPV/98eed63ea3a544af84eb972dc68b0e84/e170b6531de6b64ce10000000a174cb4.html): điều chỉnh giá trị sau hóa đơn.
- [Reversals, SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0e602d466b99490187fcbb30d1dc897c/4071b6531de6b64ce10000000a174cb4.html): cơ chế và điều kiện đảo hóa đơn.
- [Check for Duplication of Invoice Entry, SAP Help cho ERP](https://help.sap.com/docs/sap_erp/98eed63ea3a544af84eb972dc68b0e84/a971b6531de6b64ce10000000a174cb4.html): phạm vi kiểm tra trùng hóa đơn; cần thử bổ sung các hồ sơ điều chỉnh.
