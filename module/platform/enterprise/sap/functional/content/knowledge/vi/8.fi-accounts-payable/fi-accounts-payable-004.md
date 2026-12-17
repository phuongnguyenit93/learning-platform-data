# Kiểm chứng ghi nhận hóa đơn, credit memo và điều chỉnh công nợ

Trong Công nợ phải trả, thông báo “đã tạo chứng từ” chưa đủ để kết luận nghiệp vụ đã đúng. Một hóa đơn có thể đã được ghi sổ nhưng đang bị chặn thanh toán; một credit memo đã giảm số dư phải trả nhưng chưa được clearing với hóa đơn gốc; một bút toán có tổng Nợ bằng tổng Có nhưng vẫn hạch toán sai nhà cung cấp hoặc sai đối tượng chi phí.

Bài học này thuộc phạm vi SAP Functional: cấu hình và kiểm chứng quy trình nghiệp vụ, đối chiếu dữ liệu chủ, chứng từ và bút toán giữa FI, MM và các đối tượng chi phí liên quan. Trọng tâm là cách xác định kết quả mong đợi, lần theo chứng từ và giải thích sai lệch. Các tài khoản, mã công ty, nhà cung cấp và số tiền dưới đây đều là dữ liệu học tập giả định; chúng không phải cấu hình mẫu bắt buộc cho một doanh nghiệp.

Sau bài học, người học cần thực hiện được bốn việc:

- Chọn đúng cách xử lý giữa invoice, credit memo, subsequent debit/credit, reversal và thay đổi thuộc tính thanh toán.
- Đối chiếu chứng từ nguồn với bút toán và dòng công nợ theo cùng mã công ty, tiền tệ và thời điểm.
- Giải thích vì sao giảm công nợ không đồng nghĩa hóa đơn gốc đã được clearing.
- Lập bằng chứng kiểm thử đủ để phân biệt lỗi dữ liệu, lỗi cấu hình, lỗi thao tác và khác biệt cách xem báo cáo.

## 1. Xác định điều cần chứng minh

Một lần kiểm chứng nên trả lời bốn câu hỏi theo thứ tự.

| Lớp kiểm chứng | Câu hỏi | Bằng chứng cần giữ |
|---|---|---|
| Bản chất nghiệp vụ | Doanh nghiệp đang nhận thêm nghĩa vụ trả tiền, được giảm giá, trả hàng hay hủy ghi nhận sai? | Hóa đơn, credit note, thỏa thuận điều chỉnh, phê duyệt, chứng từ mua hàng liên quan |
| Chứng từ ứng dụng | Chứng từ thuộc FI trực tiếp hay Invoice Verification của MM? Đang ở trạng thái nào? | Loại giao dịch, số chứng từ nguồn, trạng thái lưu/ghi sổ/đảo, liên kết chứng từ |
| Kế toán | Tài khoản, đối tượng chịu phí, thuế và nhà cung cấp có đúng không? | Journal entry, dòng Nợ/Có, tiền tệ, fiscal year, mã công ty |
| Công nợ | Khoản nào còn mở, khoản nào đã được clearing, khoản nào đang bị chặn? | Supplier line items, ngày clearing, chứng từ clearing, bộ lọc ngày chốt |

Không được thay câu hỏi “nghiệp vụ có đúng không?” bằng câu hỏi “màn hình có báo lỗi không?”. Ví dụ, hệ thống có thể chấp nhận hóa đơn của một nhà cung cấp hợp lệ nhưng người nhập lại chọn nhầm nhà cung cấp có tên gần giống. Đây là sai lệch nghiệp vụ dù dữ liệu đủ điều kiện kỹ thuật để ghi sổ.

Cũng không so sánh hai kết quả khi chưa thống nhất phạm vi. Số dư của một nhà cung cấp trong một mã công ty khác với số dư toàn bộ nhà cung cấp; số dư tại ngày 31/12 khác với danh sách khoản đang mở hôm nay. Khi có nhiều loại tiền, phải ghi rõ đang so sánh document currency hay company code currency.

## 2. Chọn đúng nghiệp vụ trước khi nhập số tiền

Từ “điều chỉnh công nợ” bao quát nhiều trường hợp. Không có một cách hạch toán chung phù hợp cho tất cả.

| Tình huống thực tế | Hướng xử lý cần xem xét | Điểm phải kiểm chứng |
|---|---|---|
| Nhà cung cấp phát hành hóa đơn hợp lệ cho dịch vụ đã nhận | Invoice theo quy trình FI hoặc mua hàng đã xác định | Tăng nghĩa vụ phải trả; tài khoản và đối tượng chi phí đúng |
| Nhà cung cấp chấp thuận giảm một phần tiền đã lập hóa đơn | Credit memo hoặc subsequent credit theo bản chất và nguồn chứng từ | Giảm phải trả đúng số tiền, đúng thuế và đúng luồng nguồn |
| PO đã được lập hóa đơn, sau đó phát sinh giảm giá thuần túy | Subsequent credit trong MM nếu phù hợp quy trình | Điều chỉnh giá trị; không làm giảm lượng đã lập hóa đơn |
| PO đã được lập hóa đơn, nhà cung cấp thu bổ sung tiền | Subsequent debit trong MM nếu phù hợp quy trình | Tăng giá trị và phải trả; kiểm tra cơ sở khoản bổ sung |
| Hóa đơn được ghi nhầm công ty, nhà cung cấp hoặc giao dịch không có thật | Quy trình reversal và ghi lại, tùy nguồn và trạng thái | Hủy đúng chứng từ nguồn, giữ được dấu vết và liên kết |
| Chỉ sai cost center trên chi phí, nhà cung cấp và số phải trả đều đúng | Quy trình sửa hoặc phân bổ lại chi phí được phê duyệt | Sửa phân bổ chi phí; không tự tạo khoản giảm phải trả |
| Cần đổi payment block hoặc thuộc tính thanh toán được phép sửa | Chức năng thay đổi chứng từ/dòng công nợ phù hợp | Không nhầm thay đổi thuộc tính với thay đổi số tiền đã ghi sổ |
| Cần đối trừ hóa đơn và credit memo đã tồn tại | Clearing theo quy trình công nợ | Chọn đúng các open item; kiểm tra số dư và clearing document |
| Thanh toán thiếu hoặc thừa so với khoản phải trả | Xử lý chênh lệch thanh toán theo cấu hình và phê duyệt | Phân biệt số dư tiếp tục theo dõi với khoản được ghi vào tài khoản chênh lệch |

Trong các ứng dụng phù hợp, SAP hỗ trợ các lựa chọn invoice, credit memo, subsequent credit và subsequent debit. Tên lựa chọn trên màn hình cần được đối chiếu với bản chất nghiệp vụ; không chỉ đổi dấu số tiền của một invoice để thay thế việc chọn đúng loại giao dịch. [SAP Help – Create Supplier Invoice](https://help.sap.com/docs/SAP_S4HANA_CLOUD/ce12687340f040afb02c3a9d01039a4c/01060a2e758f4e8a9d4a7cf07b0ce323.html)

### Quy ước đọc Nợ/Có

Trong ví dụ kế toán thông thường của bài:

- Invoice ghi Có nhà cung cấp, làm tăng nghĩa vụ phải trả.
- Credit memo ghi Nợ nhà cung cấp, làm giảm nghĩa vụ phải trả.
- Số dư Có thuần thể hiện doanh nghiệp còn phải trả trong phạm vi ví dụ.

Đây là cách giải thích bút toán. Cách nhập số dương/âm trên từng ứng dụng, file import hoặc API có thể khác nhau theo loại giao dịch và quy ước của giao diện. Trước khi ghi sổ phải đọc kết quả simulation hoặc preview; không áp dụng quy tắc “credit memo thì mọi ô đều nhập âm”.

## 3. Bộ dữ liệu học tập xuyên suốt

Ca A dưới đây được dùng để kiểm chứng một hóa đơn dịch vụ FI không tham chiếu PO và một credit memo giảm giá liên quan. Các ca MM và bài tập phía sau là tình huống độc lập.

| Thuộc tính | Dữ liệu giả định của ca A |
|---|---|
| Mã công ty | V100 |
| Nhà cung cấp | SUP-SVC-01 |
| Tiền tệ chứng từ và tiền tệ công ty | VND |
| Dịch vụ | Dịch vụ bảo trì đã được nghiệm thu |
| Số tham chiếu trên hóa đơn nhà cung cấp | INV-SVC-1215 |
| Ngày hóa đơn/ngày ghi sổ dự kiến | 15/12/2026 |
| Giá trị dịch vụ chưa thuế | 5.000.000 VND |
| Thuế đầu vào minh họa | 10%, tương ứng 500.000 VND |
| Tổng phải trả | 5.500.000 VND |
| Tài khoản chi phí | CP-DICHVU, ký hiệu học tập |
| Tài khoản thuế đầu vào | THUE-DAUVAO, ký hiệu học tập |
| Tài khoản đối chiếu phải trả | PT-NCC, xác định qua nhà cung cấp/cấu hình phù hợp |
| Cost center | CC-BAOTRI |
| Điều khoản giả định | Trả toàn bộ sau 30 ngày, không chiết khấu |
| Baseline date giả định | 15/12/2026 |
| Phạm vi số dư ban đầu | Không có khoản khác của nhà cung cấp trong ca này |

Thuế suất 10% chỉ là dữ liệu tính toán của bài học. Việc được khấu trừ thuế, mã thuế thực tế, cách xác định thuế và chứng từ hợp lệ phải theo cấu hình, chính sách và quy định áp dụng cho doanh nghiệp. Bài không đưa ra kết luận pháp lý về thuế.

Để phép đối chiếu rõ ràng, ca A giả định không có ngoại tệ, chiết khấu, phí ngân hàng, withholding tax hay khoản thanh toán trước. Nếu hệ thống thực hành có các yếu tố này, phải ghi nhận chúng thành giả định bổ sung và lập lại kỳ vọng tương ứng; không ép bút toán thực tế về ba dòng của ví dụ.

## 4. Chuẩn bị bằng chứng trước khi ghi sổ

### 4.1. Kiểm tra đúng nhà cung cấp và phạm vi tổ chức

Không xác định nhà cung cấp chỉ bằng tên hiển thị. Đối chiếu mã Business Partner/nhà cung cấp, thông tin nhận diện trên chứng từ, mã công ty và trạng thái dữ liệu chủ. Nếu nghiệp vụ đi qua mua hàng, cần kiểm tra thêm phạm vi purchasing organization và dữ liệu mua hàng liên quan.

Trong SAP S/4HANA, dữ liệu nhà cung cấp cho kế toán và cho mua hàng gắn với các vai trò khác nhau: FLVN00 phục vụ phạm vi kế toán, FLVN01 phục vụ phạm vi mua hàng. Có dữ liệu ở một vai trò không đủ để suy ra mọi nghiệp vụ ở vai trò kia đã sẵn sàng. [SAP Learning – Maintaining Business Partner Master Data](https://learning.sap.com/courses/implementing-sap-s-4hana-cloud-public-edition-sourcing-and-procurement/maintaining-business-partner-master-data_b4f2836d-945e-4ee9-a1b4-312f32d42c6f)

Đối với ca A, phiếu kiểm tra tối thiểu nên ghi:

1. SUP-SVC-01 được dùng trong mã công ty V100.
2. Tài khoản đối chiếu và các trường bắt buộc của quy trình đã được thiết lập phù hợp.
3. Không có lý do nghiệp vụ ngăn ghi nhận hóa đơn.
4. Phương thức/điều khoản thanh toán được kiểm tra riêng với tài liệu mua hàng hoặc thỏa thuận dịch vụ.
5. Người học có quyền chạy chức năng trong môi trường thực hành.

Không thay đổi tài khoản đối chiếu hoặc gỡ block chỉ để một lần thử có thể đi tiếp. Nếu phát hiện sai dữ liệu chủ, ghi lại sai lệch, xác định người chịu trách nhiệm và xử lý theo quy trình quản trị dữ liệu.

### 4.2. Tách các trường ngày và tham chiếu

| Trường | Ý nghĩa cần đối chiếu | Sai lệch thường gặp |
|---|---|---|
| Invoice/document date | Ngày trên chứng từ nguồn | Dùng ngày nhập liệu thay cho ngày hóa đơn |
| Posting date | Ngày xác định kỳ ghi nhận kế toán | Tự đổi sang kỳ khác để vượt thông báo đóng kỳ |
| Baseline date | Cơ sở tính thời hạn thanh toán theo quy tắc áp dụng | Cho rằng luôn bằng posting date |
| Supplier reference | Số hóa đơn/credit note do nhà cung cấp phát hành | Bỏ trống, nhập khác chuẩn hoặc dùng số chứng từ SAP |
| Invoice Reference của credit memo | Liên kết có ý nghĩa xử lý điều khoản/ngày đến hạn trong chức năng được hỗ trợ | Chỉ gõ số hóa đơn vào ô text nhưng tưởng đã thiết lập liên kết |
| Clearing date | Ngày khoản công nợ được clearing | Đọc nhầm thành ngày hóa đơn hoặc ngày ghi sổ |

Tham chiếu nhà cung cấp hỗ trợ tìm kiếm, nhận diện và kiểm soát trùng. Nó không mặc nhiên có cùng ý nghĩa với trường Invoice Reference trong phần thanh toán của credit memo. Khi kiểm chứng, chụp hoặc ghi rõ tên trường và giá trị, tránh bằng chứng chỉ có một chuỗi ký tự không rõ được nhập vào đâu.

### 4.3. Kiểm tra tiền, thuế và đối tượng chịu phí

Tự tính trước: 5.000.000 + 500.000 = 5.500.000 VND. Sau đó kiểm tra cách ứng dụng hiểu số tiền: tổng đã gồm thuế hay số tiền chưa thuế, thuế được tính tự động hay nhập theo cách quy trình cho phép, và các dòng có cùng phạm vi tiền tệ hay không.

Đối với chi phí, cần kiểm tra đồng thời tài khoản G/L và đối tượng chịu phí. Chọn đúng CP-DICHVU nhưng sai cost center vẫn làm báo cáo chi phí lệch. Ngược lại, chọn đúng CC-BAOTRI nhưng dùng sai tài khoản cũng không đạt yêu cầu.

Đối với hóa đơn theo PO, kiểm tra chứng từ mua hàng và lịch sử có liên quan trước khi quyết định tự nhập dòng G/L. Cần hiểu khoản đang được đối chiếu là hàng hóa, dịch vụ, chi phí giao hàng hay khoản điều chỉnh giá; chúng có thể dẫn đến các bút toán khác nhau.

## 5. Thực hiện kiểm chứng hóa đơn theo đúng nguồn

### 5.1. Hóa đơn FI không tham chiếu PO

Trình tự học tập cho ca A:

1. Chọn luồng nhập hóa đơn FI không PO được doanh nghiệp cho phép.
2. Nhập mã công ty, nhà cung cấp, ngày, tiền tệ và số tham chiếu theo bộ dữ liệu.
3. Nhập tài khoản chi phí, số tiền, mã thuế và CC-BAOTRI theo thiết kế thực hành.
4. Kiểm tra điều khoản, baseline date và kết quả ngày đến hạn.
5. Xem trước bút toán, kiểm tra cân bằng và giải thích từng dòng.
6. Chỉ ghi sổ trong môi trường thực hành đã được phép.
7. Lưu số chứng từ kế toán cùng mã công ty và fiscal year thực tế.
8. Mở lại chứng từ từ số đã lưu, đối chiếu với kỳ vọng thay vì chỉ nhìn thông báo thành công.

Không có dữ liệu thực tế về một lần chạy SAP trong bài này. Các bảng “kỳ vọng” bên dưới là tiêu chí kiểm thử, không phải kết quả đã quan sát trên hệ thống.

### 5.2. Hóa đơn trong luồng MM

Nếu hóa đơn thuộc Invoice Verification, cần dùng nguồn mua hàng phù hợp để đối chiếu PO, lịch sử nhận hàng/nhận dịch vụ và lượng/giá trị được lập hóa đơn. Không chuyển sang luồng FI trực tiếp chỉ vì muốn tránh thông báo chênh lệch của luồng mua hàng.

Create Supplier Invoice – Advanced có chức năng simulation và phân biệt việc hold, park với post. Một invoice có thể được ghi sổ nhưng bị chặn thanh toán do vượt dung sai. Vì vậy phải đọc riêng trạng thái ghi sổ và lý do payment block. [SAP Help – Create Supplier Invoice – Advanced](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0e602d466b99490187fcbb30d1dc897c/f9467657a11a0522e10000000a44147b.html?version=LATEST)

Với bằng chứng MM, nên giữ cả số logistics invoice và liên kết accounting document phát sinh. Không mặc định hai số phải giống nhau. Nếu chỉ có ảnh màn hình của một chứng từ mà không xác định được nguồn và liên kết, người kiểm tra sau sẽ khó giải thích các thay đổi ở PO history và FI.

## 6. Kỳ vọng kế toán của ca A khi ghi nhận invoice

Bút toán học tập dự kiến:

| Dòng | Đối tượng/tài khoản | Nợ (VND) | Có (VND) | Ý nghĩa |
|---|---|---:|---:|---|
| 1 | CP-DICHVU; CC-BAOTRI | 5.000.000 | 0 | Ghi nhận chi phí dịch vụ |
| 2 | THUE-DAUVAO | 500.000 | 0 | Ghi nhận thuế đầu vào theo giả định |
| 3 | SUP-SVC-01 qua PT-NCC | 0 | 5.500.000 | Ghi nhận phải trả nhà cung cấp |
| **Tổng** | | **5.500.000** | **5.500.000** | Cân bằng |

Một kết quả đạt cần đồng thời có:

- Chứng từ thực sự ở trạng thái posted, không chỉ được giữ hoặc lưu nháp.
- Mã công ty V100, ngày ghi sổ và kỳ đúng với đề bài.
- Dòng nhà cung cấp là SUP-SVC-01, giá trị 5.500.000 VND bên Có.
- Dòng chi phí và thuế khớp số tiền, cost center và mã thuế mong đợi.
- Dòng công nợ tồn tại trong phạm vi báo cáo tương ứng và chưa được clearing nếu chưa có thao tác clearing.
- Trạng thái payment block được giải thích, dù kết quả là có block hay không.

Cân bằng Nợ/Có chỉ là một tiêu chí. Nếu 5.000.000 VND được ghi vào tài khoản tài sản thay vì chi phí dịch vụ, chứng từ vẫn có thể cân bằng nhưng không đạt thiết kế nghiệp vụ của ca A.

### Ghi nhận kết quả thực tế theo từng tiêu chí

| Tiêu chí | Kỳ vọng ca A | Kết quả thực tế cần điền |
|---|---|---|
| Số chứng từ | Có số chứng từ được ghi sổ | Chưa thực hiện |
| Mã công ty/tiền tệ | V100/VND | Chưa thực hiện |
| Chi phí | Nợ 5.000.000, CC-BAOTRI | Chưa thực hiện |
| Thuế | Nợ 500.000 | Chưa thực hiện |
| Nhà cung cấp | Có 5.500.000 | Chưa thực hiện |
| Trạng thái công nợ | Open trước clearing | Chưa thực hiện |
| Payment block | Được kiểm tra và giải thích theo ca | Chưa thực hiện |

Các ô “Chưa thực hiện” cần được thay bằng quan sát có bằng chứng trong lần thực hành. Không sao chép cột kỳ vọng sang cột thực tế khi chưa mở lại chứng từ.

## 7. Kiểm chứng credit memo giảm một phần công nợ

Ngày 20/12/2026, giả định nhà cung cấp phát hành credit note CM-SVC-1220 để giảm giá dịch vụ của ca A:

- Giá trị giảm chưa thuế: 1.000.000 VND.
- Thuế giảm tương ứng theo giả định: 100.000 VND.
- Tổng giảm phải trả: 1.100.000 VND.
- Không có trả hàng, thanh toán hoặc nghiệp vụ khác trong ca tại thời điểm này.

Trước khi tạo credit memo, đối chiếu văn bản chấp thuận giảm giá, nhà cung cấp, hóa đơn liên quan và phạm vi giảm. Nếu hóa đơn ban đầu đúng khi ghi nhận và sau đó phát sinh giảm giá hợp lệ, cần giữ dấu vết của cả invoice và credit memo; không mặc định đảo toàn bộ invoice.

### 7.1. Bút toán dự kiến của credit memo FI

| Dòng | Đối tượng/tài khoản | Nợ (VND) | Có (VND) |
|---|---|---:|---:|
| 1 | SUP-SVC-01 qua PT-NCC | 1.100.000 | 0 |
| 2 | CP-DICHVU; CC-BAOTRI | 0 | 1.000.000 |
| 3 | THUE-DAUVAO | 0 | 100.000 |
| **Tổng** | | **1.100.000** | **1.100.000** |

Bút toán này thuộc ca dịch vụ FI đơn giản đã nêu. Không dùng nó làm mẫu cố định cho mọi credit memo theo PO, mọi loại thuế hoặc mọi phương pháp định giá hàng tồn kho.

Sau cả hai chứng từ, giá trị thuần theo ca A là:

| Thành phần | Invoice | Credit memo giảm | Còn lại |
|---|---:|---:|---:|
| Chi phí dịch vụ | 5.000.000 | 1.000.000 | 4.000.000 |
| Thuế đầu vào | 500.000 | 100.000 | 400.000 |
| Phải trả | 5.500.000 | 1.100.000 | 4.400.000 |

Phép tính kiểm soát: 4.000.000 + 400.000 = 4.400.000 VND. Kết quả thuần đúng chỉ chứng minh phần số tiền của ví dụ; vẫn phải kiểm tra đúng nhà cung cấp, mã công ty, kỳ, thuế và cost center.

### 7.2. Hai chứng từ còn mở vẫn có thể cho số dư đúng

Trước khi có thao tác clearing phù hợp, danh sách công nợ có thể thể hiện:

| Khoản mục | Giá trị theo chiều công nợ | Trạng thái đang kiểm tra |
|---|---:|---|
| Invoice INV-SVC-1215 | Tăng phải trả 5.500.000 | Open |
| Credit memo CM-SVC-1220 | Giảm phải trả 1.100.000 | Open |
| **Số dư Có thuần** | **4.400.000** | Không suy ra hai dòng đã được clearing |

Nếu cộng trị tuyệt đối của hai dòng sẽ có 6.600.000 VND; đó không phải số tiền còn phải trả thuần. Nếu chỉ lọc invoice và bỏ credit memo, báo cáo cũng có thể làm người đọc tưởng phải trả đủ 5.500.000 VND.

Để kết luận một khoản đã được clearing, phải đọc thông tin clearing thực tế. Một số trường tham chiếu giúp liên hệ chứng từ không thay thế bằng chứng clearing. Khi thực hành clearing, kiểm tra các khoản được chọn, số chênh lệch còn lại, ngày clearing và chứng từ tạo ra.

Giả định về sau doanh nghiệp thanh toán 4.400.000 VND và quy trình clearing chọn đúng invoice cùng credit memo, không phát sinh chênh lệch, phí hay chiết khấu: số dư còn phải trả của riêng ca A sẽ bằng 0. Đây chỉ là kỳ vọng đối chiếu; bài học không thực hiện lệnh thanh toán hoặc phát hành tệp ngân hàng.

## 8. Ngày đến hạn của credit memo cần kiểm chứng riêng

Không suy ra ngày đến hạn của credit memo chỉ từ việc nó có cùng nhà cung cấp với invoice. Cần xác định credit memo có tham chiếu hóa đơn trong đúng trường chức năng hay không, dữ liệu được kế thừa là gì và kết quả cuối cùng đang hiển thị ra sao.

Đối với Create Supplier Invoice và Create Supplier Invoice – Advanced trong SAP S/4HANA Cloud Public Edition, SAP mô tả: khi điền Invoice Reference ở phần Payment, credit memo nhận payment terms, baseline date và net due date của invoice; khi không có tham chiếu, mặc định net due date bằng baseline date. KBA cũng mô tả chỉ báo V cho cách tính theo payment terms trong ngữ cảnh được hỗ trợ. Không xem V là giá trị phải nhập cho mọi credit memo. [SAP KBA 3539470 – Credit Memo Net Due Date](https://userapps.support.sap.com/sap/support/knowledge/en/3539470)

### Đối chiếu ngày trong ca A

Giả định quy tắc của hóa đơn là cộng 30 ngày lịch từ baseline 15/12/2026, không có quy tắc bổ sung: ngày đến hạn kỳ vọng là 14/01/2027.

| Tình huống kiểm thử độc lập về ngày | Kỳ vọng cần xác nhận |
|---|---|
| Credit memo có Invoice Reference hợp lệ đến invoice của ca A trong ứng dụng nêu trên | Đối chiếu với payment terms, baseline 15/12/2026 và ngày đến hạn 14/01/2027 của invoice |
| Credit memo không có Invoice Reference, baseline nhập 20/12/2026, dùng xử lý mặc định nêu trong KBA | Ngày đến hạn bằng baseline 20/12/2026 |
| Người dùng chỉ điền INV-SVC-1215 vào ô text | Không đủ bằng chứng để kết luận cơ chế Invoice Reference đã được áp dụng |
| Có thay đổi payment terms hoặc baseline trong quá trình nhập | Đọc lại kết quả ngày đến hạn thực tế trước khi ghi sổ |

Bốn dòng trên là các biến thể kiểm thử để hiểu quy tắc; không tạo cả bốn credit memo trên cùng hóa đơn và cộng dồn số tiền. Nếu bản SAP hoặc ứng dụng thực hành khác phạm vi KBA, xác nhận lại tài liệu và thiết kế đang áp dụng.

Một lỗi ngày đến hạn có thể không làm lệch tổng phải trả nhưng vẫn làm lệch aging, đề xuất thanh toán hoặc cách lựa chọn khoản đến hạn. Vì vậy bài kiểm thử chỉ so số dư 4.400.000 VND sẽ bỏ sót nhóm sai lệch này.

## 9. Phân biệt credit memo về lượng với subsequent credit về giá trị

Ca B là ví dụ MM độc lập với ca A:

- Một PO có 100 EA đã được lập hóa đơn, giá chưa thuế 20.000 VND/EA.
- Giá trị invoice ban đầu là 2.000.000 VND chưa thuế.
- Nhà cung cấp đồng ý giảm 2.000 VND/EA cho cả 100 EA đã lập hóa đơn.
- Không có thay đổi số lượng hàng thực tế.
- Phần kiểm chứng này chỉ xét giá trị chưa thuế; dữ liệu thuế phải được thiết kế riêng nếu thực hành ghi sổ.

Giá trị giảm kỳ vọng là 100 × 2.000 = 200.000 VND. Sau điều chỉnh, giá trị thuần đã lập hóa đơn của phạm vi ví dụ là 1.800.000 VND.

### 9.1. Khi dùng subsequent credit

Subsequent debit/credit áp dụng cho PO item đã có invoice. Giao dịch này cập nhật giá trị nhưng không thay đổi lượng đã lập hóa đơn. Màn hình vẫn có thể có trường quantity để xác định phạm vi điều chỉnh; không được hiểu là “subsequent credit tuyệt đối không có số lượng đầu vào”. [SAP Help – Subsequent Debits / Subsequent Credits](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0e602d466b99490187fcbb30d1dc897c/e170b6531de6b64ce10000000a174cb4.html?version=LATEST)

Trong ca B, bộ tiêu chí cần ghi nhận là:

| Đối tượng kiểm tra | Trước điều chỉnh | Sau subsequent credit kỳ vọng |
|---|---:|---:|
| Lượng đã lập hóa đơn của phạm vi ca | 100 EA | 100 EA |
| Giá trị trước thuế thuần | 2.000.000 VND | 1.800.000 VND |
| Mức giảm phải trả trước thuế | Chưa có | 200.000 VND |
| Hàng tồn thực tế do riêng giao dịch này | Không có dịch chuyển theo đề bài | Không phát sinh trả hàng từ giả định giảm giá |
| PO history | Có invoice gốc | Có thêm dấu vết subsequent credit phù hợp |

Đối tượng kế toán đối ứng trong MM không nhất thiết là CP-DICHVU của ca A. SAP mô tả bút toán phụ thuộc tình trạng nhận hàng, price control và account assignment; subsequent debit/credit được thể hiện riêng trong PO history và không tham chiếu một logistics invoice cụ thể như một thao tác đảo invoice đó. [SAP Learning – Entering Subsequent Debits/Credits](https://learning.sap.com/courses/invoice-verification-in-sap-s-4hana/entering-subsequent-debits-credits)

### 9.2. Khi có giảm lượng hoặc trả hàng

Nếu nhà cung cấp chấp nhận giảm vì 10 EA đã bị lập hóa đơn thừa hoặc có hàng trả lại, phải đối chiếu lượng, PO history và chứng từ logistics có liên quan trước khi chọn credit memo. Không đổi tình huống trả hàng thành subsequent credit chỉ để giữ lượng hóa đơn không thay đổi.

Cũng không suy ra rằng việc ghi một credit memo tự động tạo mọi chứng từ vận động hàng hóa cần thiết. Hãy kiểm tra riêng:

1. Hàng có thực sự được trả hoặc điều chỉnh lượng hay không.
2. Chứng từ logistics nào đã được tạo và ở thời điểm nào.
3. Credit memo đang phản ánh giảm lượng, giảm giá hay cả hai.
4. Lượng và giá trị sau cùng có khớp giữa chứng từ mua hàng, logistics và công nợ không.

Việc chọn credit memo trong giao dịch nhập supplier invoice có thể phục vụ trường hợp như lượng đã lập hóa đơn quá cao hoặc hàng trả lại; lựa chọn phải bám nguồn nghiệp vụ. [SAP Help – Entering a Supplier Invoice](https://help.sap.com/docs/sap_s4hana_cloud/0e602d466b99490187fcbb30d1dc897c/83d119f21d55487aa237972f22643d02.html?q=text+adopted+in+the+target+document)

## 10. Điều chỉnh thuộc tính, sửa chi phí và reversal là ba việc khác nhau

### 10.1. Thay đổi thuộc tính thanh toán

Nếu số tiền và nhà cung cấp đã đúng nhưng cần sửa payment block, baseline hoặc thuộc tính được cho phép, trước tiên kiểm tra chức năng thay đổi và quyền đang áp dụng. Ghi rõ giá trị trước/sau, lý do và ảnh hưởng tới ngày đến hạn hoặc lựa chọn thanh toán.

Không giả định thay đổi điều khoản trong dữ liệu chủ sẽ viết lại các hóa đơn đã tồn tại. Cần kiểm tra trực tiếp thuộc tính trên chứng từ đích và cơ chế thay đổi được hỗ trợ. Một hồ sơ kiểm chứng đạt phải thể hiện kết quả trên chính dòng công nợ cần xử lý.

### 10.2. Sửa phân bổ chi phí khi công nợ đúng

Ca C độc lập: một hóa đơn dịch vụ có tổng phải trả đúng nhưng chi phí được gán vào CC-HANHCHINH thay vì CC-BAOTRI.

Đây là sai lệch phân bổ chi phí. Nếu tạo thêm credit memo để “trừ lại” hóa đơn mà không có căn cứ giảm tiền từ nhà cung cấp, số dư nhà cung cấp sẽ bị thay đổi sai. Cần chọn quy trình điều chỉnh chi phí được thiết kế cho hệ thống, kiểm tra khả năng thay đổi/chuyển phân bổ và yêu cầu phê duyệt liên quan.

Kết quả mong đợi của ca C gồm hai điều kiện đồng thời: chi phí cuối cùng nằm ở đúng đối tượng và số phải trả nhà cung cấp vẫn giữ nguyên. Không tự ghi bút toán trực tiếp vào tài khoản đối chiếu phải trả để che phần lệch.

### 10.3. Hủy một chứng từ sai phải theo nguồn

Reversal phù hợp khi cần hủy ghi nhận sai theo quy trình, còn credit memo phản ánh một nghiệp vụ giảm công nợ có căn cứ. Khi xử lý reversal phải xác định chứng từ được tạo trực tiếp từ FI hay sinh từ ứng dụng khác.

Manage Journal Entries không cho đảo tùy ý mọi journal entry có chứng từ nguồn ngoài FI. SAP giải thích việc nút Reverse không khả dụng có thể xuất phát từ loại nguồn chứng từ; không nên xử lý bằng cách tự tạo một journal entry bù ở FI mà bỏ qua nguồn. [SAP KBA 2886994 – Reverse button greyed out](https://userapps.support.sap.com/sap/support/knowledge/en/2886994)

Đối với invoice đã được clearing, cần xem cả hóa đơn lẫn clearing/payment liên quan. Không dùng một khẳng định chung “mọi invoice đã clearing đều không thể reversal” hoặc “reversal luôn tự mở lại tất cả khoản gốc”.

Trong SAP S/4HANA Cloud Public Edition, SAP nêu trường hợp MM invoice reversal và FI clearing tách biệt: đảo invoice đã clearing có thể để nguyên clearing cũ và tạo thêm open item. Phải kiểm tra quy trình reset/reverse thích hợp và kết quả công nợ sau xử lý. [SAP KBA 3810049 – Invoice reversal allowed for cleared documents](https://userapps.support.sap.com/sap/support/knowledge/en/3810049)

Một hồ sơ reversal cần có số chứng từ gốc, nguồn, trạng thái clearing, lý do đảo, ngày ghi sổ reversal, kỳ được phép và liên kết đến chứng từ đảo. Nếu kỳ gốc đã đóng, không tự đổi ngày để làm phép thử thành công; xác định cách xử lý kỳ theo thiết kế doanh nghiệp.

## 11. Đối chiếu công nợ với G/L và trạng thái tại ngày chốt

### 11.1. Chọn đúng báo cáo cho từng câu hỏi

Manage Supplier Line Items phục vụ xem và quản lý các dòng công nợ nhà cung cấp theo phạm vi lọc, gồm các thông tin như khoản mở và thuộc tính thanh toán. Không dùng riêng góc nhìn vận hành công nợ để thay thế việc đọc đầy đủ bút toán G/L. [SAP Help – Manage Supplier Line Items](https://help.sap.com/docs/SAP_S4HANA_CLOUD/26b51d1773a04bcea7d2cc029bca45b4/86248754a0cd9d62e10000000a445394.html?locale=en-US)

Trong ca A, nên kiểm chứng theo ba hướng:

- Từ invoice/credit memo mở journal entry để kiểm tra chi phí, thuế và dòng nhà cung cấp.
- Từ nhà cung cấp tìm lại hai dòng theo mã công ty, năm và số chứng từ.
- Từ báo cáo G/L phù hợp xác nhận ảnh hưởng của các bút toán vào tài khoản đối chiếu, với cùng phạm vi tiền tệ và thời gian.

Ở hệ thống có nhiều nghiệp vụ, tổng PT-NCC có thể bao gồm nhiều nhà cung cấp. Không so tổng tài khoản với riêng SUP-SVC-01 rồi kết luận chênh lệch. Phải thu hẹp phạm vi hoặc lập bảng cầu nối giải thích phần còn lại.

### 11.2. Ngày chốt khác ngày hiện tại

Giả định một invoice được clearing ngày 10/01/2027. Khi xem Open on Key Date là 31/12/2026, nó có thể vẫn nằm trong kết quả khoản mở tại ngày chốt dù thông tin clearing hiện tại đã có số chứng từ. SAP mô tả đây là hành vi theo key date, không tự động là lỗi báo cáo. [SAP KBA 3169351 – Cleared Items Are Displayed As Open](https://userapps.support.sap.com/sap/support/knowledge/en/3169351)

Khi hai người gửi kết quả khác nhau, đối chiếu trước:

| Thuộc tính so sánh | Điều cần thống nhất |
|---|---|
| Phạm vi tổ chức | Cùng mã công ty và nhà cung cấp |
| Trạng thái lọc | Open, cleared hay all items |
| Thời điểm | Cùng key date và khoảng ngày ghi sổ |
| Tiền tệ | Cùng loại tiền và cách biểu diễn |
| Phạm vi nghiệp vụ | Có/không gồm credit memo và các khoản liên quan khác |
| Dữ liệu clearing | Ngày và số chứng từ clearing thực tế |

Sau khi thống nhất, mới kiểm tra thiếu chứng từ, sai dấu hoặc sai tài khoản. Đây là cách tránh sửa cấu hình cho một khác biệt chỉ do bộ lọc.

## 12. Kiểm chứng hóa đơn trùng phải theo luồng nhập

Kiểm soát trùng là lớp bảo vệ bổ sung, không phải bằng chứng thay cho đối chiếu chứng từ nguồn. Hai invoice có số tham chiếu bị nhập khác nhau có thể cùng phản ánh một nghĩa vụ; một invoice và một credit memo hợp lệ lại có thể dùng thông tin liên quan giống nhau.

Đối với luồng MM được KBA mô tả, cần kiểm tra chỉ báo Check Double Invoice của nhà cung cấp, các trường được cấu hình kiểm tra và mức thông báo. Không áp dụng một công thức trường so khớp duy nhất cho mọi nguồn nhập. [SAP KBA 2646346 – Duplicate Invoices in F3041/MIRO](https://userapps.support.sap.com/sap/support/knowledge/en/2646346)

Đối với Create Incoming Invoices của FI, SAP mô tả logic khác với logistics invoice; sự có mặt của Reference ảnh hưởng các trường được so khớp. Vì vậy đổi số tiền chưa chắc loại bỏ cảnh báo trùng, và thiết lập message cho MM không được suy ra là có cùng hiệu lực với FI. [SAP KBA 3463526 – Duplicate invoice check in FB60](https://userapps.support.sap.com/sap/support/knowledge/en/3463526)

Trong Create Supplier Invoice của Public Edition được KBA 3773667 mô tả, kiểm tra trùng so sánh các chứng từ cùng loại, không so invoice với credit memo như một cặp trùng. Không có cảnh báo trong cặp khác loại không đủ để kết luận chức năng hỏng. [SAP KBA 3773667 – Invoice versus credit memo duplicate check](https://userapps.support.sap.com/sap/support/knowledge/en/3773667)

Một phép thử kiểm soát trùng cần ghi rõ:

1. Ứng dụng và loại giao dịch được dùng.
2. Chứng từ gốc tồn tại ở trạng thái nào.
3. Các thuộc tính giữ nguyên và thuộc tính cố ý thay đổi.
4. Cấu hình/dữ liệu chủ có liên quan được người có quyền xác nhận.
5. Thông báo thực tế là warning hay error, và quy trình xử lý yêu cầu gì.

Chỉ chạy phép thử trong môi trường và dữ liệu được cho phép. Nếu mục tiêu là xác nhận cảnh báo, dừng trước khi tạo bản ghi trùng không cần thiết; không cố ghi sổ thêm nhiều lần để “chắc chắn”.

## 13. Chẩn đoán sai lệch bằng chứng cụ thể

| Biểu hiện | Kiểm tra trước | Cách giải thích hoặc xử lý tiếp |
|---|---|---|
| Đã lưu nhưng không thấy công nợ | Trạng thái draft/hold/park/post và số chứng từ thực tế | Xác định bước nào đã hoàn thành; không dùng số bản nháp làm bằng chứng posted |
| Có công nợ nhưng thanh toán không chọn | Payment block, ngày đến hạn, phạm vi đề xuất và thuộc tính thanh toán | Ghi lý do cụ thể; không tự gỡ block trước khi biết nguyên nhân |
| Invoice cân bằng nhưng báo cáo chi phí sai | G/L, cost center và kỳ ghi sổ | Cân bằng không chứng minh phân loại chi phí đúng |
| Credit memo làm phải trả tăng | Loại giao dịch, chiều dòng nhà cung cấp và quy ước số tiền | Đọc bút toán; phân biệt sai chọn loại với chỉ sai cách hiển thị dấu |
| Số dư giảm nhưng invoice còn open | Dòng credit memo, clearing status và clearing document | Net balance và trạng thái từng dòng là hai tiêu chí khác nhau |
| Credit memo có ngày đến hạn lạ | Invoice Reference đúng trường, baseline và quy tắc của ứng dụng | So với xử lý có/không có reference; không sửa text để thay liên kết |
| Sửa dữ liệu chủ nhưng invoice cũ không đổi | Giá trị trên chứng từ và chức năng thay đổi được hỗ trợ | Không mặc định dữ liệu chủ mới áp ngược lên chứng từ đã ghi sổ |
| Giá trị MM giảm nhưng lượng invoice không giảm | Loại subsequent credit và mục tiêu nghiệp vụ | Có thể đúng với điều chỉnh giá; kiểm tra đề bài có thực sự yêu cầu giảm lượng không |
| Reversal tạo thêm open item | Nguồn invoice và clearing trước/sau | Đối chiếu chuỗi nguồn–FI–clearing, xử lý đúng quy trình |
| Chứng từ có clearing number nhưng vẫn trong open list | Open on Key Date so với clearing date | Có thể đúng với trạng thái tại ngày quá khứ |
| Không có cảnh báo trùng | Luồng FI/MM, loại chứng từ, dữ liệu chủ và tiêu chí so khớp | Không suy ra “không có trùng” chỉ từ việc thiếu cảnh báo |

Nếu có chênh lệch thanh toán, không tự gán mọi khoản vào một tài khoản chi phí. Reason code có thể dẫn tới cách xử lý khác nhau như residual item hoặc hạch toán chênh lệch tùy cấu hình. Cần đọc kết quả và chính sách áp dụng trước khi kết luận khoản chênh đã được xóa. [SAP Help – Reason Code](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/651d8af3ea974ad1a4d74449122c620e/cbe9d353ca9f4408e10000000a174cb4.html)

Khi báo lỗi cho nhóm cấu hình, gửi một mô tả có thể tái hiện: nghiệp vụ dự định, đầu vào, nguồn chứng từ, kỳ vọng, thực tế, thông báo đầy đủ và phạm vi bộ lọc. Câu “SAP tính sai công nợ” chưa đủ để phân công xử lý.

## 14. Mẫu thực hành kiểm chứng và lưu bằng chứng

Thực hành trong hệ thống đào tạo hoặc môi trường thử nghiệm được cấp quyền. Nếu chưa có hệ thống, có thể làm bài đối chiếu trên dữ liệu giả định; khi đó kết quả chỉ là phân tích kỳ vọng, không ghi “SAP đã xử lý thành công”.

### 14.1. Trình tự cho ca A

| Bước | Việc cần làm | Kết quả kỳ vọng | Bằng chứng cần thu |
|---|---|---|---|
| 1 | Xác nhận dữ liệu chủ và nguồn hóa đơn | Đúng SUP-SVC-01, V100, VND | Giá trị nhận diện và phạm vi tổ chức |
| 2 | Nhập invoice, xem trước bút toán | Nợ chi phí 5.000.000; Nợ thuế 500.000; Có nhà cung cấp 5.500.000 | Preview/simulation và các trường quan trọng |
| 3 | Ghi sổ nếu được phép, mở lại chứng từ | Dữ liệu đã lưu khớp kỳ vọng | Số chứng từ, mã công ty, năm và journal entry |
| 4 | Xem supplier line item | Invoice open, không tự suy ra đã thanh toán | Bộ lọc, trạng thái, số tiền, ngày đến hạn |
| 5 | Tạo credit memo theo ca giảm giá | Nợ nhà cung cấp 1.100.000; Có chi phí 1.000.000; Có thuế 100.000 | Credit note, loại giao dịch, bút toán |
| 6 | Kiểm tra reference và ngày đến hạn | Đúng cơ chế có tham chiếu đã chọn | Giá trị Invoice Reference, baseline, due date |
| 7 | Đối chiếu cả hai dòng công nợ | Có thuần 4.400.000; trạng thái từng dòng được đọc riêng | Invoice và credit memo cùng phạm vi báo cáo |
| 8 | Đối chiếu chi phí và thuế thuần | Chi phí 4.000.000; thuế 400.000 | Dòng kế toán liên quan |
| 9 | Ghi nhận sai lệch nếu có | Có đủ dữ liệu để tái hiện | Kỳ vọng, thực tế và bước phát sinh |

Không bắt buộc thực hiện thanh toán để chứng minh ca ghi nhận invoice/credit memo. Nếu muốn mở rộng tới clearing trong hệ thống đào tạo, cần có một ca riêng quy định rõ khoản nào được chọn, số tiền, ngày và cách xử lý chênh lệch.

### 14.2. Biểu mẫu kết quả

Có thể dùng biểu mẫu sau cho mỗi phép thử:

> **Mã ca:**  
> **Nguồn nghiệp vụ và ứng dụng:**  
> **Môi trường/phiên bản đã xác nhận:**  
> **Nhà cung cấp, mã công ty, tiền tệ:**  
> **Chứng từ nguồn và trạng thái trước thử:**  
> **Kỳ vọng về tài khoản, số tiền và công nợ:**  
> **Số chứng từ thực tế, fiscal year, ngày ghi sổ:**  
> **Kết quả thực tế:**  
> **Bộ lọc báo cáo và key date:**  
> **Sai lệch, thông báo và bằng chứng:**  
> **Kết luận từng tiêu chí: đạt/chưa đạt/chưa thực hiện.**

Trong kết luận, tách rõ “bút toán đúng”, “số dư đúng”, “ngày đến hạn đúng” và “clearing đúng”. Một tiêu chí đạt không tự làm các tiêu chí còn lại đạt.

## 15. Bài tập tự kiểm chứng

Các bài 2–5 độc lập với ca A và không cộng dồn vào số dư 4.400.000 VND của ca A. Hãy tự làm trước khi đọc phần đối chiếu.

### Bài 1 — Phân tích credit memo của ca A

Invoice 5.500.000 VND đã được ghi sổ. Credit memo 1.100.000 VND cũng đã được ghi sổ. Chưa có thanh toán hoặc clearing.

1. Số phải trả thuần là bao nhiêu?
2. Có thể kết luận invoice gốc đã được clearing không?
3. Hai giá trị chi phí và thuế thuần theo giả định ca A là bao nhiêu?
4. Cần kiểm tra thêm gì ngoài ba số tiền thuần này?

### Bài 2 — Chọn điều chỉnh giá hay giảm lượng

Một PO có 80 EA đã được lập hóa đơn với giá 50.000 VND/EA, chưa xét thuế. Nhà cung cấp giảm giá 5.000 VND/EA cho toàn bộ 80 EA; hàng thực nhận không thay đổi.

1. Giá trị điều chỉnh là bao nhiêu?
2. Hướng giao dịch nào phù hợp để xem xét trong MM?
3. Lượng đã lập hóa đơn kỳ vọng sau điều chỉnh là bao nhiêu?
4. Vì sao chưa đủ dữ liệu để khẳng định tài khoản đối ứng phải là chi phí dịch vụ?

### Bài 3 — Phân biệt sai chi phí với giảm công nợ

Một hóa đơn có tổng phải trả đúng 8.800.000 VND và nhà cung cấp đúng. Phần chi phí được gán nhầm cost center. Không có credit note hoặc thỏa thuận giảm tiền.

1. Có nên tạo credit memo chỉ để chuyển cost center không?
2. Điều kiện về công nợ nào phải được giữ khi thực hiện quy trình sửa phân bổ?
3. Cần bằng chứng gì để kết luận việc sửa đạt yêu cầu?

### Bài 4 — Đọc khoản mở tại ngày chốt

Invoice được ghi sổ ngày 18/12/2026 và clearing ngày 12/01/2027. Người kiểm tra lọc Open on Key Date bằng 31/12/2026, thấy invoice cùng số clearing hiện tại.

1. Có đủ cơ sở kết luận báo cáo sai không?
2. Cần giải thích trạng thái khoản mục theo thời điểm nào?
3. Cần giữ những bộ lọc/ngày nào để người khác tái hiện?

### Bài 5 — Chưa có cảnh báo trùng

Trong luồng Create Supplier Invoice được KBA 3773667 mô tả, một credit memo có cùng company code, supplier, reference và invoice date với một invoice. Hệ thống không cảnh báo trùng.

1. Hiện tượng này có nhất thiết là lỗi kiểm soát trùng không?
2. Điều gì vẫn phải được kiểm tra để chứng minh credit memo hợp lệ?
3. Nếu muốn kiểm thử kiểm soát trùng, vì sao phải ghi cả loại giao dịch và ứng dụng?

## 16. Gợi ý đối chiếu bài tập

### Bài 1

Phải trả thuần: 5.500.000 − 1.100.000 = **4.400.000 VND**. Chi phí thuần là **4.000.000 VND**, thuế đầu vào thuần là **400.000 VND** theo giả định thuế của ca.

Chưa thể kết luận invoice đã được clearing; cả invoice và credit memo có thể còn open. Cần xem clearing status, clearing date và clearing document. Ngoài số tiền còn phải kiểm tra đúng nhà cung cấp, mã công ty, kỳ, tiền tệ, tài khoản, cost center, reference, ngày đến hạn và payment block.

### Bài 2

Giá trị giảm: 80 × 5.000 = **400.000 VND**. Giá trị thuần trước thuế sau điều chỉnh: 4.000.000 − 400.000 = **3.600.000 VND**.

Đây là tình huống giảm giá cho lượng đã được lập hóa đơn, nên xem xét **subsequent credit** theo quy trình MM. Lượng đã lập hóa đơn vẫn là **80 EA**. Không thể khẳng định tài khoản đối ứng chỉ từ số tiền: phải biết trạng thái nhận hàng, dữ liệu vật tư, price control, stock coverage, account assignment và cấu hình liên quan.

### Bài 3

Không có cơ sở tạo credit memo chỉ vì gán sai cost center. Mục tiêu là chuyển chi phí tới đúng đối tượng theo chức năng và quy trình được phê duyệt, đồng thời giữ nguyên nghĩa vụ phải trả **8.800.000 VND** của tình huống.

Bằng chứng cần có phân bổ trước/sau, chứng từ điều chỉnh hoặc thay đổi được phép, lý do và phê duyệt liên quan, cùng đối chiếu nhà cung cấp xác nhận không phát sinh khoản tăng/giảm phải trả ngoài thiết kế.

### Bài 4

Chưa đủ cơ sở kết luận sai. Tại **31/12/2026**, invoice còn mở; clearing xảy ra sau đó vào **12/01/2027**. Thông tin clearing hiện tại không làm mất ý nghĩa của việc xem open item tại ngày quá khứ.

Giữ mã công ty, nhà cung cấp, trạng thái Open Items, Open on Key Date 31/12/2026, ngày ghi sổ 18/12/2026, ngày clearing 12/01/2027 và số chứng từ liên quan.

### Bài 5

Không nhất thiết là lỗi: trong phạm vi luồng được nêu, invoice và credit memo không được kiểm tra trùng như hai chứng từ cùng loại. Tuy nhiên, vẫn phải xác nhận credit note có thật, đúng nhà cung cấp, đúng số tiền, đúng nghiệp vụ và không có credit memo khác đã ghi cho cùng khoản giảm.

Loại giao dịch và ứng dụng xác định logic kiểm tra đang được thử. Thiếu chúng, một kết quả đúng của luồng MM có thể bị diễn giải bằng kỳ vọng của FI hoặc ngược lại.

Khi thực hành, chỉ ghi kết luận hoàn thành nghiệp vụ sau khi đã đối chiếu cả chứng từ nguồn, bút toán, số dư và trạng thái khoản mục trong đúng phạm vi. Nếu chưa chạy trên hệ thống, giữ kết luận ở mức “đã xác định kỳ vọng” và để trống kết quả thực tế.
