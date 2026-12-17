# Kiểm tra khoản điều chỉnh khi hóa đơn bị tranh chấp nhưng khối lượng nghiệm thu giữ nguyên

## 1. Mục tiêu và phạm vi

Một hóa đơn bị tranh chấp không tự chứng minh dịch vụ chưa được thực hiện, khối lượng nghiệm thu sai hoặc toàn bộ khoản phải thu cần được xóa. Khi khách vẫn chấp nhận khối lượng nhưng hai bên thương lượng giá, người làm SAP Functional cần kiểm tra khoản điều chỉnh theo **giá trị**, giữ nguyên chứng cứ thực hiện và chỉ ghi nhận phần giảm đã được chấp thuận.

Bài thuộc chương **Billing và doanh thu** của SAP Functional. Trọng tâm là đối chiếu hợp đồng, nghiệm thu, invoice, thanh toán, quyết định giảm giá, credit memo, bút toán và khoản phải thu còn mở. Bài sử dụng ngữ cảnh **du-an-dich-vu**, tình huống **DV-07 · Dự án dịch vụ qua hai kỳ**.

Sau bài học, người học có thể:

- Phân biệt tranh chấp giá, điều chỉnh khối lượng, hủy nghiệm thu, thanh toán thiếu và xóa nợ.
- Giữ nguyên 8 giờ WBS-20 đã nghiệm thu khi kiểm tra CM-07 giảm 500.000 VND.
- Chọn luồng credit memo hoặc invoice correction phù hợp với phạm vi SAP được triển khai.
- Phân biệt yêu cầu giảm giá, phê duyệt, billing credit memo, posting và clearing.
- Đối chiếu tác động lên doanh thu, hóa đơn thuần, tiền, phải thu và margin.
- Giải thích cấu trúc open item khác nhau của partial payment và residual item mà vẫn giữ đúng nghĩa vụ ròng.
- Kiểm tra dữ liệu recognition khi hệ thống dùng EBRR, RAR hoặc sổ mô phỏng.
- Phát hiện điều chỉnh trùng, sai WBS, sai kỳ, sai dấu hoặc chưa được post.

DV-07 bằng VND, **bỏ qua thuế**. Quy tắc doanh thu theo khách nghiệm thu, chi phí theo tháng phát sinh và không vốn hóa là quy ước học tập, không phải chính sách chung bắt buộc của mọi doanh nghiệp. Bài không hướng dẫn quy định hóa đơn hoặc thuế của một quốc gia. Bút toán và các cấu trúc item minh họa phải được ánh xạ vào cấu hình, quyền và giải pháp thực tế trước khi vận hành.

## 2. Giữ riêng khối lượng, giá trị và khả năng thu tiền

### 2.1. Ba câu hỏi độc lập

| Câu hỏi | Bằng chứng cần đọc | Kết quả của nhánh DV-07 |
| --- | --- | --- |
| Dịch vụ được nghiệm thu bao nhiêu? | AC-07 cùng TS được duyệt | 8 giờ WBS-20 |
| Khách phải trả bao nhiêu sau thỏa thuận? | INV-20 và CM-07 đã ký | 7.500.000 VND thuần |
| Khách còn chưa trả bao nhiêu? | PAY-07, phân bổ và CM-07 | 1.500.000 VND |

Nếu đổi câu hỏi thứ nhất thành 7,5 giờ để làm 7,5 triệu, người xử lý đã biến giảm giá thành giảm nghiệm thu. Đề bài không có căn cứ cho thay đổi đó. Nếu xóa 1,5 triệu vì khách chưa trả, họ lại biến khoản còn mở thành giảm giá hoặc write-off không được nêu.

### 2.2. Các loại sự kiện cần gọi đúng

| Sự kiện | Bản chất | Không mặc định suy ra |
| --- | --- | --- |
| Khách nêu tranh chấp | Yêu cầu giải quyết khác biệt | Doanh thu hoặc AR đã giảm |
| Hai bên đồng ý giảm giá | Thay đổi giá trị được chấp thuận | Khối lượng dịch vụ giảm |
| Credit memo request | Đề nghị xử lý khoản credit | Đã post credit vào FI |
| Billing credit memo | Chứng từ điều chỉnh trong billing | Journal entry chắc chắn đã post hoặc đã clear |
| Thanh toán một phần | Một phần nghĩa vụ đã được thanh toán | Phần còn lại được miễn |
| Residual item | Cách biểu diễn nghĩa vụ còn lại sau clearing | Khoản chênh đã bị xóa |
| Write-off | Xử lý khoản không thu theo quyết định riêng | Chính là giảm giá thương mại |
| Hủy nghiệm thu | Thay đổi chứng cứ chấp nhận dịch vụ | Tự xảy ra khi có dispute |
| Cancellation invoice | Hủy chứng từ invoice theo luồng | Tự đảo giờ làm/cost/AC |

Trong DV-07, tranh chấp không tự đảo biên bản nghiệm thu. Chỉ khi hai bên ký giảm giá ngày 12/07 mới điều chỉnh revenue. Khoản chưa trả còn lại vẫn là phải thu.

### 2.3. Phân loại trước khi chọn ứng dụng

SAP phân biệt complaints theo giá trị với returns hoặc xử lý sai số lượng. Credit memo request có thể dùng khi giá tính quá cao; invoice correction request có thể sửa giá hoặc lượng tùy mục tiêu. [SAP Help — Complaints](https://help.sap.com/docs/SAP_S4HANA_CLOUD_PE/7b24a64d9d0941bda1afa753263d9e39/7465b65334e6b54ce10000000a174cb4.html)

Do đó, chọn luồng theo bản chất đã xác minh, không theo một nút quen dùng. Một credit 500.000 có thể đúng về tiền nhưng sai nghiệp vụ nếu routine làm giảm fulfillment quantity hoặc gán sang WBS khác.

## 3. Dữ kiện DV-07 cần cho bài

### 3.1. Hợp đồng và quy tắc

HD-07 của KH-07 bằng VND, bỏ qua thuế. PS-07 có WBS-10 tư vấn và WBS-20 triển khai. Chỉ giờ được duyệt và khách nghiệm thu mới được tính phí, đơn giá bán 1.000.000 VND/giờ. Chi phí nội bộ 400.000 VND cho mỗi giờ thực làm. Chi hộ được khách duyệt thu lại đúng giá.

Revenue phát sinh khi khách nghiệm thu. Hóa đơn được lập sau đó; chi phí theo tháng phát sinh, không vốn hóa. WBS-20 chỉ được nghiệm thu sau WBS-10. Tranh chấp không tự đảo nghiệm thu; chỉ giảm revenue khi có thỏa thuận ký.

BG-07 dự kiến 20 giờ. Hai giờ đề nghị thêm chưa được duyệt không có trong bảng giờ. Các thử nghiệm lịch, ngân sách, quyết toán và hồ sơ bảo hành SC-07 là các bản sao/ca độc lập, không cộng vào sổ PS-07 ở bài này.

### 3.2. Lịch chứng từ

| Ngày năm 2026 | Chứng từ | Nội dung |
| --- | --- | --- |
| 25/06 | TS-10 | 12 giờ WBS-10, duyệt đủ |
| 26/06 | TS-20 | 8 giờ WBS-20, 5 duyệt và 3 trả do thiếu biên bản |
| 28/06 | EX-07 | Chi hộ WBS-10 600.000 được thu lại; nội bộ WBS-20 400.000 tự chịu |
| 30/06 | AC-06 | Nghiệm thu 12 giờ WBS-10 và chi hộ 600.000, hoãn WBS-20 |
| 02/07 | INV-10 | Invoice 12.600.000 cho AC-06 |
| 04/07 | TS-20R | Duyệt bổ sung đúng 3 giờ cũ, không thêm giờ/cost |
| 05/07 | AC-07, INV-20 | Nghiệm thu và invoice 8 giờ WBS-20 |
| 08/07 | PAY-07 | Trả 18.600.000, hết INV-10 và 6.000.000 INV-20 |
| 12/07 | CM-07 | Hai bên duyệt giảm 500.000 cho INV-20 |

Tại ngày 05/07, WBS-20 đủ 8 giờ được duyệt và được AC-07 nghiệm thu sau WBS-10. Điều chỉnh ngày 12/07 là giảm giá trị sau nghiệm thu, không thay số giờ.

### 3.3. Các con số cần cố định trước điều chỉnh

~~~text
Revenue/invoice WBS-20 trước giảm = 8 × 1.000.000 = 8.000.000 VND
Payment dùng cho INV-20 = 6.000.000 VND
Chưa trả sau PAY-07 = 2.000.000 VND
Giảm được ký tại CM-07 = 500.000 VND
Nghĩa vụ còn lại sau CM-07 = 1.500.000 VND
Khối lượng nghiệm thu = 8 giờ, giữ nguyên
~~~

Không suy toàn bộ 2 triệu tranh chấp đã được chấp thuận giảm. Chỉ 0,5 triệu có căn cứ CM-07. Không suy 0,5 triệu đã được khách trả hoặc được hoàn tiền; nó là credit giảm nghĩa vụ theo dữ kiện.

## 4. Chứng cứ nào xác định khoản được điều chỉnh?

### 4.1. Bộ hồ sơ nguồn

| Chứng cứ | Vai trò kiểm tra | Điểm cần khớp |
| --- | --- | --- |
| HD-07 | Giá và điều kiện dịch vụ | KH-07, phạm vi, đơn giá và rule |
| TS-20/TS-20R | Giờ thực làm và duyệt | Cùng 8 giờ, không thêm giờ tháng 7 |
| AC-07 | Khối lượng đã được khách chấp nhận | 8 giờ WBS-20, ngày 05/07 |
| INV-20 | Giá trị đã lập invoice | 8.000.000, đúng phần AC-07 |
| PAY-07 | Khoản đã thanh toán | 6.000.000 phân bổ vào INV-20 |
| Hồ sơ dispute nếu có | Theo dõi yêu cầu, nguyên nhân và xử lý | Không đồng nhất claim với credit được duyệt |
| CM-07 | Căn cứ giảm đã ký | 500.000 cho INV-20, ngày 12/07 |
| Journal entry/AR | Kết quả ghi sổ và nghĩa vụ ròng | Đúng customer, WBS, tiền tệ, kỳ và tham chiếu |

Các mã trên là mã của tình huống. Nếu dùng SAP có số nội bộ khác, lưu mapping tới mã nguồn; không thay chúng bằng một ghi chú không truy xuất được.

### 4.2. Giữ nguyên lớp nghiệm thu

Kiểm tra trước và sau:

~~~text
AC-07:
    giờ nghiệm thu trước = 8
    giờ nghiệm thu sau = 8
    WBS = WBS-20
    ngày nghiệm thu = 05/07/2026
    không có chứng từ đảo nghiệm thu trong dữ kiện
~~~

Nếu hệ thống correction sinh các dòng technical quantity, phải phân biệt chúng với lượng hoàn thành thật. Một số dòng đại diện credit/debit không phải giờ đã làm thêm hoặc giờ bị xóa. Báo cáo fulfillment phải đọc theo cơ chế và tham chiếu đúng.

### 4.3. Giữ nguyên lớp chi phí

~~~text
Chi phí WBS-20
= 8 × 400.000 + 400.000
= 3.600.000 VND, thuộc tháng 6
~~~

CM-07 không tạo sự kiện trả lại lao động hoặc chi phí nội bộ. Không giảm cost 200.000 vì 0,5 giờ tương đương giảm giá, và không dời cost sang tháng 7 để khớp invoice.

### 4.4. Giảm giá không đồng nghĩa sửa đơn giá hợp đồng toàn bộ

Có thể giữ giá cơ sở 1.000.000/giờ và ghi khoản giảm riêng 500.000 cho INV-20. Không tự sửa master price hoặc mọi sales item của HD-07 xuống giá mới nếu thỏa thuận chỉ cho invoice này.

Nếu diễn giải bình quân sau giảm:

~~~text
Giá trị thuần bình quân = 7.500.000 / 8 = 937.500 VND/giờ
~~~

937.500 là chỉ tiêu phân tích của phần đã giảm, không tự là đơn giá hợp đồng mới cho dịch vụ tương lai. Hai cách trình bày “8 giờ × 1 triệu − 0,5 triệu” và “8 giờ với bình quân 937.500” có cùng total nhưng mục đích dữ liệu khác nhau.

## 5. Phân biệt các hướng xử lý trong SAP

### 5.1. Credit memo request cho điều chỉnh giá trị

SAP mô tả credit memo request là sales document đề nghị cấp credit cho khách, có thể bị billing block để kiểm tra; sau khi được chấp thuận, request là cơ sở tạo credit memo. [SAP Help — Credit Memo Requests](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/9565b65334e6b54ce10000000a174cb4.html)

Với DV-07, hướng này có thể biểu diễn khoản giảm 500.000 theo tham chiếu INV-20. Cần xác định cách pricing và item category của môi trường biểu diễn **credit theo giá trị**, không làm mất quan hệ tới 8 giờ đã nghiệm thu.

Không lấy 500.000/1.000.000 = 0,5 rồi nhập “trả 0,5 giờ dịch vụ” chỉ để ra đúng tiền. Nếu cách biểu diễn kỹ thuật của hệ thống cần một lượng quy ước cho item điều chỉnh, phải nêu rõ lượng đó là đơn vị chứng từ điều chỉnh, không phải lượng nghiệm thu giảm.

Ví dụ đặc tả có thể là: “Khoản giảm giá cố định 500.000 cho INV-20, WBS-20, giữ AC-07 đủ 8 giờ.” Đây là yêu cầu chức năng; cách nhập condition/item phải theo cấu hình và giao diện được hỗ trợ, không tự bịa một mã condition hoặc item category chuẩn.

### 5.2. Invoice correction request để so giá trị gốc với giá trị đúng

SAP mô tả invoice correction request có tham chiếu invoice, gồm cặp credit/debit item để so phần gốc với phần đã điều chỉnh. Hệ thống tính chênh lệch để tạo chứng từ credit/debit theo luồng. [SAP Help — Invoice Correction Request: Definition](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/a165b65334e6b54ce10000000a174cb4.html?q=Returns+and+CBAR+Process+)

Một mô hình số học cho DV-07:

| Phần so sánh | Khối lượng dịch vụ dùng để so | Giá trị |
| --- | ---: | ---: |
| Giá trị invoice gốc | 8 giờ | 8.000.000 VND |
| Giá trị được hai bên chấp thuận sau giảm | 8 giờ | 7.500.000 VND |
| Credit ròng cần tạo | Không giảm giờ nghiệm thu | 500.000 VND |

Hai phần đều dùng 8 giờ. Nếu triển khai bằng giá bình quân mới, 937.500/giờ là phép tính cho giá trị sửa của invoice này; không sửa cả hợp đồng tương lai ngoài phạm vi được ký.

SAP có ví dụ price difference giữ nguyên lượng của cặp correction, khác với quantity difference. Người học cần chọn đúng bản chất. [SAP Help — Examples of Invoice Correction Requests](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/aa65b65334e6b54ce10000000a174cb4.html)

Các dấu và cách hiển thị credit/debit trên ứng dụng phải đọc theo loại chứng từ thực tế. Đừng chỉ nhìn dấu cộng hoặc âm rồi suy chứng từ làm tăng/giảm nghĩa vụ. Phải kiểm tra tổng hiệu ứng và bút toán.

### 5.3. Hai hướng là phương án thay thế

| Hướng | Kết quả kinh tế mong đợi | Điều phải tránh |
| --- | --- | --- |
| Credit memo request giá trị | Credit 500.000, tham chiếu INV-20, giữ nghiệm thu 8 giờ | Credit thêm theo correction request cho cùng thỏa thuận |
| Invoice correction request | Chênh gốc 8 triệu và giá trị đúng 7,5 triệu = credit 0,5 triệu | Cộng cả giá trị gốc và giá trị sửa như hai invoice mới |
| Cancellation/rebilling nếu quy trình bắt buộc riêng | Phải đánh giá đầy đủ trước khi chọn | Mặc định hủy toàn invoice cho mọi giảm giá nhỏ |
| Write-off | Luồng khác, cần quyết định không thu và tài khoản riêng | Thay cho giảm giá CM-07 hoặc xóa 1,5 triệu còn mở |

Ca chính chỉ có **một** khoản giảm hiệu lực CM-07 500.000. Nếu thử cả hai cách trên, dùng hai bản sao kiểm thử độc lập. Không tạo hai credit cùng lúc rồi báo dự án được giảm 1 triệu.

### 5.4. Khác biệt giữa cancellation và credit một phần

Cancellation thường triệt tiêu invoice gốc theo quy trình; credit một phần điều chỉnh giá trị trong khi phần còn lại tiếp tục có hiệu lực. Với DV-07, dữ kiện là giảm 500.000 cho INV-20, không phải hủy toàn bộ 8 triệu hoặc đảo AC-07.

Nếu luật, quy trình hóa đơn hoặc hệ thống thực tế đòi một cách xử lý khác, chủ nghiệp vụ phải xác định luồng và chứng từ tương ứng. Kết quả cuối vẫn phải giữ câu chuyện đúng: 8 giờ được nghiệm thu, giá trị thuần 7,5 triệu và đã trả 6 triệu cho phần này. Bài không đưa ra yêu cầu hủy/phát hành theo một quy định quốc gia.

### 5.5. Dispute case quản lý hồ sơ, không tự thay quyết định giá

Nếu có SAP Dispute Management tích hợp FI-AR, case có thể gắn với underpayment và cập nhật hoạt động kế toán như payment hoặc credit clearing. Chức năng này giúp theo dõi xử lý giữa các vai trò. [SAP Help — Process Integration with Accounts Receivable Accounting](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/3cb1182b4a184bdd93f8d62e3f1f0741/d505d65378024308e10000000a174cb4.html)

Tuy nhiên, không mặc định một trạng thái “accepted” của case bằng thỏa thuận giảm toàn bộ 2 triệu. Cần biết case đang ghi yêu cầu gì, khoản được chấp thuận bao nhiêu và credit thực tế đã post thế nào. Trong DV-07, 500.000 là mức giảm được ký; 1.500.000 còn phải thu.

Nếu hệ thống không có Dispute Management, có thể dùng sổ theo dõi tranh chấp đào tạo gắn chứng cứ và invoice. Phải ghi đó là mô phỏng hồ sơ, không gọi nó là case SAP đã tạo.

## 6. Chuỗi kiểm soát từ yêu cầu đến giảm nghĩa vụ thật

### 6.1. Các mốc không đồng nghĩa

~~~mermaid
flowchart TD
    A["Khách nêu tranh chấp trên INV-20"] --> B["Đối chiếu HD-07, TS và AC-07"]
    B --> C["Xác nhận vẫn đủ 8 giờ nghiệm thu"]
    C --> D["Hai bên ký giảm 500.000 tại CM-07"]
    D --> E["Lập request/correction theo luồng được chọn"]
    E --> F["Phê duyệt, tạo billing credit memo"]
    F --> G["Post FI và cập nhật recognition nếu áp dụng"]
    G --> H["Liên kết và xử lý customer items"]
    H --> I["Đối chiếu AR ròng 1.500.000, giữ theo dõi thu tiền"]
~~~

CM-07 trong tình huống là chứng từ giảm giá được hai bên duyệt. Nếu SAP có request và billing number nội bộ khác, chúng là các đối tượng hiện thực hóa thỏa thuận này, không phải những khoản giảm kinh tế bổ sung.

### 6.2. Bảng điều kiện bàn giao

| Mốc | Điều kiện cần đạt | Bằng chứng |
| --- | --- | --- |
| Xác minh tranh chấp | Đúng invoice, lý do và phần bị yêu cầu giảm | Hồ sơ INV-20/PAY-07 và nội dung khách phản ánh |
| Giữ khối lượng | Không có sự kiện đảo AC | AC-07 trước/sau vẫn 8 giờ |
| Phê duyệt mức giảm | Hai bên chấp thuận đúng 500.000 | CM-07 ngày 12/07 |
| Request | Đúng nguồn, customer, WBS, giá trị và lý do | Request/correction cùng document flow |
| Credit billing | Đúng khoản giảm, không trùng | Billing credit memo tham chiếu CM-07/INV-20 |
| Accounting | Journal entry đã post, đúng tài khoản và ngày | Posting status và chứng từ kế toán |
| Recognition | Revenue giảm đúng phần, không giảm giờ | Kết quả/adjustment của giải pháp nếu có |
| AR | Payment và credit được tính đúng một lần | Customer items và cầu nối nghĩa vụ |
| Theo dõi tiếp | 1,5 triệu còn mở có chủ xử lý | Hồ sơ thu hồi/tranh chấp và báo cáo AR |

Ghi rõ mốc nào đã đạt, mốc nào đang chờ. Một request đã duyệt chưa đủ để báo “AR đã giảm 500.000” nếu credit billing hoặc accounting vẫn lỗi.

### 6.3. Không gỡ block thay cho phê duyệt

Billing block của request có thể dùng làm bước kiểm soát. Nếu request đang bị block, người có quyền gỡ cần có quyết định phù hợp. Không dùng quyền kỹ thuật để cấp credit vượt mức ký.

Kiểm tra block ở cả header và item khi luồng có hỗ trợ. Một item được giải phóng không chứng minh mọi item của request đã được phép xử lý.

### 6.4. Sau tạo credit memo phải đọc kết quả post

SAP phân biệt billing đã tạo với posting sang Financial Accounting; posting thành công có journal entry và posting status tương ứng. [SAP Help — Posting Billing Documents to Financial Accounting](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/b170b6535fe6b74ce10000000a174cb4.html)

Với ca đào tạo này, bút toán kinh tế giảm giá là:

~~~text
Nợ Giảm doanh thu WBS-20: 500.000 VND
    Có Phải thu KH-07:   500.000 VND
~~~

Số/tên tài khoản và cách ghi revenue deduction thực tế phụ thuộc thiết kế. Nếu có engine recognition và adjustment, phải đối chiếu kết quả ròng toàn chuỗi để đúng 500.000, không ghi thêm một bút toán mô phỏng vào cùng sổ thật.

### 6.5. Output không thay bằng chứng FI

Credit memo PDF hoặc email xác nhận nội dung gửi ra, không tự chứng minh khoản credit đã post hoặc đã được áp tới customer item. Theo dõi output và accounting riêng.

Nếu output lỗi sau khi credit đã post, xử lý gửi lại theo luồng được phép. Đừng tạo credit thứ hai cùng 500.000 để có bản PDF mới.

## 7. PAY-07: kiểm tra thanh toán thiếu trước khi kiểm tra credit

### 7.1. Phân bổ tiền không được thay đổi để làm hết nợ

PAY-07 18.600.000 được chỉ định:

| Đối tượng | Hóa đơn trước giảm | Tiền PAY-07 được phân bổ | Còn nghĩa vụ sau PAY-07 |
| --- | ---: | ---: | ---: |
| INV-10/WBS-10 | 12.600.000 | 12.600.000 | 0 |
| INV-20/WBS-20 | 8.000.000 | 6.000.000 | 2.000.000 |
| Tổng | 20.600.000 | 18.600.000 | 2.000.000 VND |

Không gán một phần 12,6 triệu đã trả INV-10 sang INV-20 chỉ để giảm số tranh chấp. Không đưa CM-07 vào payment như thể khách đã chuyển thêm 500.000 tiền mặt. Hai loại sự kiện làm giảm AR theo hai lý do khác nhau.

### 7.2. Partial payment và residual item

SAP mô tả partial payment và residual item có cùng hiệu ứng lên số dư customer nhưng cấu trúc line item khác nhau:

- Partial payment giữ invoice và payment như các open item.
- Residual item clear invoice/payment ban đầu và tạo khoản mở mới tham chiếu invoice cho phần chênh. [SAP Help — Partial Payments Versus Residual Items](https://help.sap.com/docs/SAP_S4HANA_CLOUD/918bca53037f408f91a2295d04ac16bc/279bad94d6414e05aab0cacf42eb3803.html?locale=en-US)

Do đó, không yêu cầu mọi môi trường phải hiển thị một dòng invoice mở 2 triệu ngay sau PAY-07. Có thể thấy invoice debit 8 triệu và payment credit 6 triệu vẫn mở; nghĩa vụ ròng là 2 triệu.

### 7.3. Phương án A: partial payment cho INV-20

Mô hình line item sau PAY-07, trước CM:

| Item liên quan INV-20 | Chiều nghĩa vụ | Giá trị |
| --- | --- | ---: |
| Invoice gốc | Debit customer | +8.000.000 |
| Partial payment | Credit customer | −6.000.000 |
| Nghĩa vụ ròng | Chưa thanh toán | 2.000.000 VND |

Sau credit memo 500.000 được post, nếu các item chưa được clear thêm:

| Item liên quan INV-20 | Giá trị có dấu quy ước |
| --- | ---: |
| Invoice | +8.000.000 |
| Partial payment | −6.000.000 |
| Credit memo | −500.000 |
| Ròng | 1.500.000 VND |

Invoice gốc có thể vẫn là một open item toàn 8 triệu cùng các credit mở. Không lấy riêng amount invoice để báo “còn nợ 8 triệu” khi đã có payment/credit liên quan. Cũng không cộng trị tuyệt đối 8 + 6 + 0,5 thành nghĩa vụ 14,5 triệu.

Khi thực hiện clearing tiếp theo, trạng thái từng item có thể thay đổi. Giữ tham chiếu và kết quả ròng, không tự ghi một credit mới để “làm số invoice nhỏ đi”.

### 7.4. Phương án B: residual item cho phần chưa thanh toán

Trong một bản sao khác, PAY-07 có thể được xử lý theo residual method cho INV-20:

- Invoice gốc 8 triệu và payment 6 triệu được clear theo cơ chế.
- Tạo residual item 2 triệu có tham chiếu INV-20.
- Customer vẫn còn nghĩa vụ 2 triệu trước CM.

Sau khi credit 0,5 triệu được post, có thể tồn tại residual debit 2 triệu cùng credit 0,5 triệu chưa clear, hoặc qua bước xử lý tiếp được phép hình thành khoản mở ròng 1,5 triệu. Phải kiểm tra kết quả thực tế của thao tác clearing, không mặc định credit tự động clear hết residual item.

**Một dòng invoice gốc đã cleared không đồng nghĩa đã thu đủ 8 triệu bằng tiền.** Residual 2 triệu đã giữ phần nghĩa vụ chưa trả. Muốn kết luận hết nợ, phải đọc cả item kế tiếp.

### 7.5. Hai phương án không được cộng

Partial và residual là hai cách thể hiện thay thế cho cùng phân bổ payment của bài. Không giữ invoice mở 8, payment mở −6 rồi lại thêm residual +2 trong cùng bảng đối chiếu nếu residual đó đã thay cho cặp cũ. Cần đọc trạng thái và quan hệ trước–sau.

| Phương án độc lập | Ròng sau PAY | Ròng sau CM |
| --- | ---: | ---: |
| Partial payment | 2.000.000 | 1.500.000 VND |
| Residual item | 2.000.000 | 1.500.000 VND |

Hai phương án khác dòng hiển thị nhưng cùng nghĩa vụ. Kết quả nghiệp vụ cần được giữ dù dùng app hoặc phương pháp clearing nào phù hợp.

### 7.6. Reason code không được âm thầm xóa chênh lệch

SAP nêu nếu reason code có Charge Off indicator thì payment difference có thể được ghi vào tài khoản riêng; khi mục tiêu giữ partial/residual, cần kiểm tra indicator theo cách xử lý được chọn. [SAP Help — Reason Codes](https://help.sap.com/docs/SAP_S4HANA_CLOUD/918bca53037f408f91a2295d04ac16bc/1bbe9ae6af1a431aa8584f6edd919918.html)

DV-07 yêu cầu khoản chưa trả vẫn là phải thu. Không dùng một reason code làm write-off 2 triệu tại PAY-07, rồi lại cấp credit 0,5 triệu ngày CM-07. Làm vậy có thể xóa hết nợ trước khi có thỏa thuận và tạo credit vượt nghĩa vụ.

Khi kiểm tra kết quả, đọc các dòng payment difference/charge-off, không chỉ màn hình balance. Một balance bằng 0 có thể là kết quả write-off ngoài dữ kiện, không phải đã thu đủ.

## 8. Tính khoản giảm và kết quả ròng

### 8.1. Ba lượng tiền không được đồng nhất

~~~text
Khoản chưa trả sau PAY-07 = 2.000.000 VND
Khoản được chấp thuận giảm = 500.000 VND
Khoản còn phải thu sau giảm = 1.500.000 VND
~~~

500.000 bằng 25% của 2 triệu đang chưa trả, nhưng bằng 6,25% giá trị invoice gốc 8 triệu. 1,5 triệu còn lại bằng 20% giá trị thuần 7,5 triệu sau giảm. Ghi mẫu số khi dùng tỷ lệ để tránh hiểu sai mức thỏa thuận.

Đề bài không nói khách rút toàn bộ tranh chấp hoặc case đã tự đóng sau giảm. Chỉ có nghĩa vụ còn lại 1,5 triệu vẫn phải theo dõi. Trạng thái hồ sơ dispute cần được cập nhật theo thực tế xử lý và quy trình, không suy từ số credit.

### 8.2. Cầu nối INV-20

| Khoản mục | Tác động vào giá trị thuần/AR | Giá trị |
| --- | --- | ---: |
| Invoice gốc | Tăng nghĩa vụ | +8.000.000 |
| Credit giảm giá CM-07 | Giảm nghĩa vụ/giá trị bán | −500.000 |
| Invoice thuần sau giảm | Tổng giá trị phải trả | 7.500.000 |
| Payment đã nhận cho INV-20 | Giảm nghĩa vụ chưa trả | −6.000.000 |
| Phải thu còn mở ròng | Phần chưa thanh toán | 1.500.000 VND |

Không trừ CM hai lần bằng cách lấy invoice thuần 7,5 rồi trừ payment 6 và credit 0,5 nữa. Nếu dùng invoice thuần, công thức chỉ là 7,5 − 6 = 1,5 triệu.

### 8.3. Tác động tháng 7 của WBS-20

~~~text
Doanh thu trước giảm = 8.000.000
CM-07 giảm = 500.000
Doanh thu thuần = 7.500.000 VND

Chi phí mới tháng 7 = 0
Lãi gộp tháng 7 riêng phần này = 7.500.000 VND
~~~

Chi phí toàn WBS-20 là 3,6 triệu đã ghi tháng 6. Vì thế, margin toàn WBS:

~~~text
Trước giảm: 8.000.000 − 3.600.000 = 4.400.000 VND
Sau giảm:   7.500.000 − 3.600.000 = 3.900.000 VND
Biến động margin do CM = −500.000 VND
~~~

Không giảm cost để giữ margin trước giảm. Khối lượng thực làm không đổi và chi phí tự chịu 400.000 vẫn có hiệu lực.

### 8.4. Ảnh hưởng tới PS-07

WBS-10 giữ nguyên revenue 12,6 và cost 5,4 triệu. WBS-20 sau giảm revenue 7,5 và cost 3,6 triệu:

| Chỉ tiêu toàn dự án | Trước CM | Sau CM |
| --- | ---: | ---: |
| Revenue lũy kế | 20,6 | 20,1 |
| Invoice thuần lũy kế | 20,6 | 20,1 |
| Cash đã nhận | 18,6 | 18,6 |
| Cost | 9 | 9 |
| Lãi gộp | 11,6 | 11,1 |
| AR ròng | 2 | 1,5 |
| Giờ nghiệm thu | 20 giờ | 20 giờ |

Đơn vị tiền là triệu VND. Không gọi 0,5 triệu giảm là payment; cash không đổi. Không gọi giảm giá trị là giảm một nửa giờ; giờ nghiệm thu không đổi.

### 8.5. Tỷ lệ thu tiền có thể đổi vì mẫu số đổi

Đối với riêng INV-20:

~~~text
Đã trả / invoice gốc = 6 / 8 = 75%
Đã trả / giá trị thuần sau CM = 6 / 7,5 = 80%
~~~

Không có thêm tiền giữa hai tỷ lệ. Chỉ mẫu số giảm 0,5 triệu. Báo cáo cần ghi rõ tỷ lệ theo gross invoice gốc hay giá trị thuần còn hiệu lực; không dùng thay đổi 75% → 80% để khẳng định thu thêm 5% tiền.

### 8.6. Bút toán và số dư cần kiểm tra

Trong mô hình kinh tế không thuế:

~~~text
05/07 — ghi nhận phần nghiệm thu WBS-20:
Nợ Khoản đã nghiệm thu chưa hóa đơn:8.000.000
    Có Doanh thu WBS-20:             8.000.000

05/07 — INV-20:
Nợ Phải thu KH-07:                   8.000.000
    Có Khoản chưa hóa đơn:           8.000.000

08/07 — phần PAY-07 áp cho INV-20:
Nợ Tiền nhận:                       6.000.000
    Có Phải thu KH-07:               6.000.000

12/07 — CM-07:
Nợ Giảm doanh thu WBS-20:              500.000
    Có Phải thu KH-07:                 500.000
~~~

Các dòng chỉ minh họa ảnh hưởng kinh tế của phần INV-20. Toàn PAY-07 là 18,6 triệu; 12,6 triệu còn lại áp INV-10. Không thêm một bút toán tiền 6 triệu vào PAY-07 18,6 triệu như hai khoản thu độc lập.

Nếu hệ thống dùng billing revenue và adjustment recognition, đối chiếu toàn chuỗi ròng thay vì yêu cầu những tài khoản minh họa này xuất hiện đúng nguyên dạng.

## 9. Theo dõi dispute và công nợ sau điều chỉnh

### 9.1. Phân biệt số yêu cầu, số được chấp thuận và số còn mở

Một hồ sơ tranh chấp nên giữ ít nhất:

~~~text
Giá trị invoice gốc:
Khoản đã thanh toán:
Khoản khách đang nêu tranh chấp:
Khoản doanh nghiệp/hai bên đã chấp thuận giảm:
Credit billing đã tạo:
Credit đã post:
Credit đã liên kết/clear:
AR ròng còn mở:
Phần tranh chấp còn cần xử lý:
Chủ xử lý và chứng cứ:
~~~

Không ghi đè lịch sử “khách từng giữ lại 2 triệu” thành “chỉ có 0,5 triệu” rồi mất nguồn giải thích. Cũng không ghi 2 triệu là khoản đã credit khi chỉ CM-07 cho phép 0,5.

Trong DV-07, bảng nghĩa vụ sau CM là 1,5 triệu. Việc case có còn mở, còn disputed amount bao nhiêu hoặc có phần phải tiếp tục đòi nợ phải theo luồng được thiết kế và diễn biến thực tế; đề bài không cho căn cứ tự xóa nghĩa vụ.

### 9.2. Đóng case không thay chứng từ giảm hoặc thu tiền

Một dispute case có thể được đóng vì đã giải quyết nghiệp vụ, vì tạo nhầm hoặc theo quy trình khác. Status case không tự là journal entry. Khi case liên kết FI-AR, các hoạt động clearing/credit có thể cập nhật hồ sơ theo cấu hình; vẫn cần đọc chứng từ thực.

Không dùng ví dụ auto-close của một kịch bản credit toàn invoice để áp cho ca giảm một phần 0,5 triệu trong khi còn AR 1,5 triệu. Phạm vi credit và điều kiện đóng case khác nhau.

### 9.3. Write-off là nhánh quyết định khác

SAP có chức năng write-off dispute trong phạm vi được cấu hình khi khoản đó được xác định không thu và không cấp credit memo theo luồng tương ứng. [SAP Help — Schedule Dispute Management Jobs](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/3cb1182b4a184bdd93f8d62e3f1f0741/f4d73d3d8b0c4320b34f55fa3f35a18a.html)

DV-07 không chọn nhánh này: 1,5 triệu vẫn là phải thu. Do đó, một job write-off tự xóa khoản này sẽ làm kết quả trái bài. Không kết luận có lỗi credit chỉ từ số nợ bằng 0; phải xem có payment, credit, write-off hoặc clearing khác ngoài dữ kiện không.

### 9.4. Không suy hoàn tiền

Sau CM, KH-07 mới trả 6 triệu cho phần có giá trị thuần 7,5 triệu; vẫn còn nợ 1,5 triệu. Không có khoản trả thừa cần hoàn trong dữ kiện.

Nếu một tình huống khác khách đã trả đủ invoice trước giảm, credit có thể tạo khoản Có cần xử lý theo quy trình riêng. Đừng đưa luồng refund đó vào PAY-07 hiện tại hoặc tự tạo một khoản hoàn 500.000.

## 10. Kiểm tra doanh thu khi có giải pháp recognition

### 10.1. Quy tắc của bài không thay đổi vì có dispute

DV-07 nhận revenue khi khách nghiệm thu. AC-06 tạo revenue WBS-10 tháng 6; AC-07 tạo revenue WBS-20 tháng 7. Tranh chấp sau PAY-07 không tự hủy hai biên bản.

CM-07 là sự kiện giá được hai bên duyệt ngày 12/07. Theo dữ kiện, giảm 500.000 revenue tháng 7 của WBS-20. Không điều chỉnh lại revenue 12,6 triệu của WBS-10 tháng 6 và không ghi âm 0,5 giờ fulfillment.

### 10.2. Nếu dùng sổ mô phỏng dịch vụ

Phương pháp được chọn để người học giải bài khi chưa có cấu hình SAP phù hợp:

1. Ghi cost actual của TS/EX vào tháng 6.
2. Ghi revenue theo AC có đủ điều kiện.
3. Ghi invoice và chuyển phần đã nhận revenue sang AR, tránh ghi hai lần.
4. Ghi PAY theo phân bổ.
5. Ghi CM theo giá trị đã ký, tham chiếu đúng INV-20/WBS-20.
6. Giữ trường quantity accepted không đổi.
7. Đọc AR và revenue ròng sau mọi sự kiện.
8. Giữ dấu vết đọc lại cùng khóa, không tạo thêm khoản giảm.

Đây là mô phỏng nghiệp vụ, không phải bằng chứng EBRR hoặc RAR đã được kích hoạt trên SAP. Nếu thực hành thật, cần ánh xạ từng bước vào chức năng thực có và lưu log/journal entry.

### 10.3. Nếu dùng Revenue Accounting and Reporting

SAP mô tả credit/debit memo có thể điều chỉnh giá hợp đồng của POB thông qua tích hợp và tham chiếu predecessor phù hợp. Nếu thiếu quan hệ tới sales order/contract item liên quan, kết quả RAI có thể khác kỳ vọng. [SAP Help — Integrating Credit/Debit Memos into Revenue Accounting](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/f63dd39a28bb4b90adbf9e608aff58ea/324d628a8043403ab3ba28137c4b6b48.html)

Đối với CM-07, cần kiểm tra:

| Lớp | Kết quả mong đợi theo dữ kiện |
| --- | --- |
| Predecessor | Đúng INV-20 và phần dịch vụ WBS-20 |
| Revenue object | Đúng contract/POB đã được thiết kế, không tạo đối tượng độc lập ngoài ý muốn |
| Loại dữ liệu | Điều chỉnh giá trị, không hủy lượng đã hoàn thành |
| Fulfillment | Vẫn biểu diễn đủ phần 8 giờ nghiệm thu theo mô hình |
| Price/revenue | Giảm đúng 500.000 theo phương pháp của ca |
| Kỳ | Tác động tháng 7 đúng quy ước |
| Posting | Bút toán/adjustment đã được post và truy ngược được |
| AR | Credit giảm nghĩa vụ đúng một lần |

Nếu phương pháp RAR thực tế phân bổ giá trị khác vì contract/POB có cấu trúc phức tạp hơn, phải giải thích và kiểm tra với thiết kế hợp đồng. Bài không tự tuyên bố mỗi WBS là một POB chuẩn hoặc mọi CM đều tự tác động đúng POB.

### 10.4. Nếu dùng Event-Based Revenue Recognition

EBRR có method/key, source và assignment rule theo scope. Kiểm tra credit memo/revenue deduction được đưa vào cơ sở tính thế nào và có cần revaluation/closing không.

SAP mô tả event-based postings có thể cần period-end update cho các thay đổi không sinh source document và để hoàn chỉnh kết quả theo phương pháp. Không suy chỉ từ tên “real-time” rằng mọi điều chỉnh tranh chấp đã xuất hiện trong report cuối kỳ. [SAP Help — Event-Based Revenue Recognition](https://help.sap.com/docs/SAP_S4HANA_CLOUD/89d896ca9cd64318b1667df5ec00e4b2/7fd9ad1108b94403a2871cf348d4b891.html?locale=en-US)

Bằng chứng cần gồm credit nguồn, dữ liệu recognition, journal entry/adjustment và kết quả sau các bước cần thiết. Không post thêm thủ công Nợ giảm revenue 500.000 vào cùng sổ khi engine đã tạo đúng phần giảm, vì sẽ làm giảm 1 triệu.

### 10.5. Ba cột để tránh đếm trùng

| Chỉ tiêu cần đối chiếu | Trước CM | Tác động CM | Sau CM |
| --- | ---: | ---: | ---: |
| Revenue WBS-20 lũy kế | 8.000.000 | −500.000 | 7.500.000 |
| Giá trị invoice thuần INV-20 | 8.000.000 | −500.000 | 7.500.000 |
| Cash áp INV-20 | 6.000.000 | 0 | 6.000.000 |
| AR ròng | 2.000.000 | −500.000 | 1.500.000 |
| Accepted hours | 8 giờ | 0 giờ | 8 giờ |
| Actual cost WBS-20 | 3.600.000 | 0 | 3.600.000 |

Dòng “sau CM” đã bao gồm giảm. Không lấy 7,5 rồi tiếp tục trừ 0,5 trong một báo cáo kế tiếp. Nếu report lấy billed revenue và recognition adjustment riêng, định nghĩa chỉ tiêu ròng trước khi cộng.

### 10.6. Kiểm soát nhận dữ liệu điều chỉnh

Một hệ thống có thể đã nhận credit billing nhưng chưa nhận điều chỉnh recognition, hoặc ngược lại. Hồ sơ phải giữ các mốc:

~~~text
Thỏa thuận được ký:
Request/correction được duyệt:
Credit billing được tạo:
Credit FI được post:
Revenue engine nhận và áp thay đổi:
Revenue journal entry/closing hoàn tất:
Customer item/clearing được liên kết:
Report đọc lại đúng kỳ/WBS:
~~~

Không để trạng thái “case closed” hoặc “billing created” thay toàn bộ chuỗi. Nếu một lớp còn lỗi, ghi rõ bước chưa hoàn tất và người xử lý.

## 11. Đối chiếu theo kỳ của DV-07

### 11.1. Giữ revenue tháng 6 theo AC-06

WBS-10:

~~~text
Revenue = 12 giờ × 1.000.000 + chi hộ 600.000 = 12.600.000 VND
Cost = 12 giờ × 400.000 + chi hộ 600.000 = 5.400.000 VND
Margin = 7.200.000 VND
~~~

Tháng 6, WBS-20 đã có cost 8 × 400.000 + 400.000 = 3.600.000 nhưng chưa có revenue do bị hoãn nghiệm thu. Tổng cost PS-07 tháng 6 là 9 triệu, revenue 12,6 và margin 3,6 triệu.

CM-07 thuộc INV-20 tháng 7, nên không dùng nó để giảm AC-06/REV-06 hoặc chi hộ 600.000 WBS-10.

### 11.2. INV-10 tháng 7 không nhận lại revenue

INV-10 12,6 triệu ngày 02/07 chuyển phần đã được AC-06 ghi nhận sang AR. Theo mô hình sổ dịch vụ, revenue mới ròng từ INV-10 bằng 0.

Nếu report tháng 7 nhận cả 12,6 từ INV-10 và 8 từ AC-07 rồi chỉ trừ CM 0,5, revenue tháng 7 thành 20,1 triệu, cao hơn đúng 12,6 triệu. Đây là lỗi tính trùng hoặc sai định nghĩa chỉ tiêu, không phải lỗi CM-07.

Giữ riêng hóa đơn thuần tháng 7 là 20,1 và revenue thuần tháng 7 là 7,5. Hai số khác nhau có cơ sở chứng từ.

### 11.3. Bảng kỳ tự chứa

Đơn vị triệu VND. Doanh thu và hóa đơn thuần đã trừ CM-07 một lần ở tháng 7.

| Kỳ | Doanh thu | Hóa đơn thuần | Thu tiền | Chi phí | Lãi gộp | Phải thu cuối kỳ | Đã nghiệm thu chưa lập hóa đơn |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Tháng 6 | 12,6 | 0 | 0 | 9 | 3,6 | 0 | 12,6 |
| Tháng 7 | 7,5 | 20,1 | 18,6 | 0 | 7,5 | 1,5 | 0 |
| Cả dự án | 20,1 | 20,1 | 18,6 | 9 | 11,1 | 1,5 | 0 |

Không cộng hai số dư cuối kỳ. Dòng cả dự án dùng số dư cuối tháng 7, không lấy khoản chưa invoice 12,6 tháng 6 cộng với 0 tháng 7 thành 12,6 cuối dự án.

### 11.4. Ba cầu nối độc lập

~~~text
Revenue tháng 7:
8 triệu từ AC-07 − 0,5 triệu CM-07 = 7,5 triệu

Invoice thuần tháng 7:
12,6 triệu INV-10 + 8 triệu INV-20 − 0,5 triệu CM-07 = 20,1 triệu

AR cuối tháng 7:
0 đầu kỳ + 20,1 triệu invoice thuần − 18,6 triệu cash applied
= 1,5 triệu
~~~

Dòng AR dùng invoice thuần nên không trừ CM thêm lần nữa. Dòng revenue không lấy cash làm căn cứ. Dòng cash không cộng credit giảm giá vào tiền thu.

### 11.5. Margin phải đọc theo cùng kỳ

WBS-20 margin cả đời công việc là 7,5 − 3,6 = 3,9 triệu. Tháng 7 margin của phần này là 7,5 vì không có cost mới trong tháng 7. Hai số đo thời gian khác nhau.

Không sửa cost tháng 6 hoặc thêm cost tháng 7 để hai margin bằng nhau. TS-20R không phát sinh actual mới. Nếu một báo cáo muốn hiển thị profitability toàn WBS, phải chọn đủ lịch sử WBS thay vì gọi báo cáo tháng 7 là lifetime.

### 11.6. Kiểm tra dữ liệu WBS-10 như một ranh giới

Trong phép thử tích hợp riêng của DV-07, hai khóa PS-07/WBS-10/năm 2026/REV-06/10 và INV-10/10 phải đầy đủ, INV-10 có revenue mới 0. CM-07 của WBS-20 không được đưa vào tập thử đó.

Nếu revenue WBS-10 tháng 6 ở đích bằng 0 do thiếu REV, credit của WBS-20 không sửa được lỗi thiếu dòng ấy. Không chuyển CM hoặc invoice sang WBS-10 để ép tổng báo cáo khớp.

## 12. Các lỗi có thể tạo số AR đúng nhưng sai bản chất

### 12.1. Giảm 2 triệu rồi tạo khoản phải thu mới 1,5 triệu

Cách làm này có thể cho balance cuối 1,5 nhưng lịch sử đã cấp credit 2 triệu, rồi thêm một debit khác không có căn cứ trong DV-07. Chủ quy trình không thể giải thích đúng khoản đã được ký.

Kết quả cần là credit 0,5 triệu gắn INV-20, không phải tổng nhiều khoản tự bù nhau. Kiểm tra từng chứng từ và lý do, không chỉ balance.

### 12.2. Dùng giảm lượng 0,5 giờ

8 giờ × 1 triệu − 0,5 giờ × 1 triệu cho giá trị 7,5 triệu, nhưng report giờ nghiệm thu có thể bị trình bày còn 7,5 giờ. Điều đó trái AC-07.

Nếu credit item mang lượng kỹ thuật theo cách biểu diễn của hệ thống, phải tách khỏi actual/accepted quantity và dùng cơ chế đúng cho price-only correction. Không lấy quantity correction làm giải pháp chỉ vì số tiền trùng.

### 12.3. Trừ 0,5 vào cost thay vì revenue

Nếu cost WBS-20 bị giảm từ 3,6 về 3,1, margin có thể bị giữ cao sai. Thỏa thuận giảm giá khách hàng không làm chi phí lao động và chi phí tự chịu biến mất.

Bằng chứng chi phí phải tiếp tục về TS-20 và EX-07, còn khoản giảm về CM-07. Hai luồng cần account assignment đúng nhưng không dùng chung lý do.

### 12.4. Xóa 1,5 triệu còn lại bằng reason code

Nếu reason code charge-off hoặc job write-off xóa 1,5 triệu, AR bằng 0 nhưng trái dữ kiện khoản còn lại vẫn phải thu. Đừng đánh dấu đã thu đủ; hãy truy payment differences và các dòng write-off.

Trong bài không có cơ sở đánh giá hoặc ghi nhận dự phòng tổn thất. Nếu triển khai thật cần quy trình đó, phải có dữ kiện và chính sách riêng, không âm thầm dùng nó để hoàn thành ca này.

### 12.5. Giảm trên FI nhưng không có tham chiếu billing/revenue

Một bút toán tay 500.000 có thể làm AR giảm nhưng Billing hoặc revenue engine vẫn giữ giá trị cũ. Sau đó credit memo thực được post có thể giảm thêm lần hai.

Nếu dùng mô phỏng, ghi phương pháp và toàn bộ cầu nối. Nếu dùng SAP tích hợp, chọn quy trình có tham chiếu và kết quả đầy đủ. Không đánh dấu CM-07 đã xử lý toàn chuỗi chỉ vì có một journal entry cùng amount.

### 12.6. Giảm nhầm INV-10 của cùng khách

KH-07 có nhiều chứng từ trong cùng dự án. Chọn đúng customer chưa đủ; CM-07 phải tham chiếu INV-20 và WBS-20.

Nếu giảm INV-10, tổng AR khách có thể vẫn 1,5 nhưng WBS-10 revenue/margin bị sai, WBS-20 chưa được điều chỉnh đúng, và clearing INV-10 đã trả hết có thể phát sinh trạng thái khác. Kiểm tra source item và document flow.

### 12.7. Credit chưa post nhưng báo số thuần như đã post

Có thể tồn tại hai chỉ tiêu:

- Giá trị thỏa thuận sau giảm: 7,5 triệu.
- Giá trị đã ghi sổ: còn 8 triệu nếu credit chưa post theo dữ kiện kiểm tra.

Đừng giấu chênh lệch. Báo rõ credit đã ký nhưng còn lỗi posting, số AR sổ và số AR kỳ vọng, cùng bước cần xử lý. Bảng kết quả DV-07 giả định CM được phản ánh đúng; trường hợp lỗi là biến thể kiểm thử chưa đạt.

## 13. Quy trình kiểm tra khoản điều chỉnh

### 13.1. Bước 1 — Chốt phạm vi và sự kiện

Ghi KH-07, HD-07, PS-07, WBS-20, AC-07 và INV-20. Chốt mục tiêu là giảm **giá trị** 500.000 theo CM-07, giữ 8 giờ nghiệm thu. Nêu rõ không có cancellation, thêm giờ, refund hoặc write-off trong dữ kiện chính.

Nếu khách còn tranh chấp khối lượng hoặc chất lượng chưa được giải quyết, không tự áp kết luận “giữ nghiệm thu” của DV-07 cho tình huống khác. Trong bài, điều này đã được quy định nên không cần suy thêm.

### 13.2. Bước 2 — Đối chiếu payment trước điều chỉnh

Đọc PAY-07 và cách áp 12,6 triệu/6 triệu. Xác định công nợ INV-20 trước CM là 2 triệu ròng. Xem partial/residual method, reference và reason code.

Nếu số dư trước giảm không bằng 2 triệu theo cùng thời điểm, phải giải thích trước khi áp CM: có payment/credit khác, chưa phân bổ, sai filter hoặc đã có write-off? Không thêm credit để bù một số dư chưa được hiểu rõ.

### 13.3. Bước 3 — Kiểm tra quyết định giảm

Đọc CM-07:

- Đúng hai bên và thẩm quyền.
- Đúng INV-20/phần WBS-20.
- Mức giảm 500.000 VND.
- Ngày ký 12/07/2026.
- Không thay đổi AC-07 8 giờ theo dữ kiện.
- Không mở rộng giảm sang chi hộ WBS-10 hoặc các dịch vụ tương lai.

Không suy mức được duyệt từ tổng tiền khách còn giữ lại. Một claim 2 triệu có thể chỉ được chấp thuận 0,5 triệu.

### 13.4. Bước 4 — Chọn một luồng chứng từ được hỗ trợ

Đánh giá credit memo request giá trị hoặc invoice correction theo cấu hình có sẵn. Giữ tham chiếu, pricing và account assignment. Nếu dùng request/correction test thay thế, tách bản sao để không tạo hai credit hiệu lực.

Không chỉ định số routine, condition type hoặc document type tùy biến khi chưa đọc cấu hình của môi trường được phép. Bài cung cấp tiêu chí kinh tế, không một cấu hình chuẩn duy nhất.

### 13.5. Bước 5 — Kiểm tra request và kết quả billing

Trước release billing:

| Tiêu chí | Kỳ vọng DV-07 |
| --- | --- |
| Customer/payer | KH-07 theo mapping hệ thống |
| Invoice nguồn | INV-20 và item đúng |
| WBS | WBS-20 |
| Reason | Giảm giá theo thỏa thuận, không giảm khối lượng |
| Amount | Credit ròng 500.000 VND |
| Currency | VND |
| Accepted quantity | Không giảm 8 giờ |
| Pricing | Không tự tính lại các thành phần ngoài phạm vi ký |
| Trạng thái | Đủ phê duyệt, block được xử lý đúng |
| Trùng lặp | Chưa có credit hiệu lực khác cho cùng CM-07 |

Nếu dùng invoice correction pair, kiểm tổng chênh 0,5 triệu thay vì lấy credit item toàn 8 triệu làm khoản giảm cuối. Giữ cả hai vế cho mục đích kiểm toán và tránh báo cáo cộng sai.

### 13.6. Bước 6 — Kiểm tra posting và recognition

Mở journal entry liên quan qua document flow hoặc tham chiếu. Đọc company code, số chứng từ/năm, posting date, currency, debit/credit, tài khoản và WBS/chiều phân tích.

Sau đó, nếu có revenue engine, đọc kết quả và các bút toán/closing liên quan. Mục tiêu revenue WBS-20 thuần 7,5 triệu, không có giảm quantity hoặc tác động nhầm WBS-10.

Một credit post thành công về FI chưa chứng minh tất cả lớp recognition đã cập nhật; một request đã tới revenue engine chưa chứng minh credit FI đã post. Ghi trạng thái riêng nếu dùng kiến trúc tách hệ thống.

### 13.7. Bước 7 — Kiểm tra customer items và hồ sơ dispute

Đối chiếu invoice, payment, credit và residual/clearing nếu có. Dùng cùng customer/company code/currency và cùng mốc chốt. Xác nhận AR ròng 1,5 triệu, giữ tham chiếu từng dòng.

Nếu case được cập nhật tự động, kiểm tra diễn giải của case. Không để một thao tác đóng case làm người đọc hiểu nhầm hết nghĩa vụ trong khi AR vẫn mở. Nếu case phải giữ mở hoặc chuyển bước thu hồi, ghi chủ xử lý tiếp.

### 13.8. Bước 8 — Chốt báo cáo và bằng chứng

Đối chiếu revenue, invoice thuần, cash, cost, margin, accepted hours và AR trước/sau. Kiểm tra CM chỉ được tính một lần, đúng kỳ tháng 7.

Mẫu kết luận:

~~~text
AC-07 giữ nguyên 8 giờ WBS-20.
INV-20 gốc 8.000.000; PAY-07 áp 6.000.000; trước giảm còn 2.000.000.
CM-07 được ký 12/07 giảm giá trị 500.000, không giảm khối lượng.
Credit/recognition đã được phản ánh theo phương pháp nêu trong hồ sơ.
Revenue và invoice thuần WBS-20 còn 7.500.000.
Cash vẫn 6.000.000, cost WBS-20 vẫn 3.600.000.
AR còn 1.500.000 và tiếp tục được theo dõi.
Margin toàn WBS-20 là 3.900.000.
~~~

Chỉ dùng câu “đã được phản ánh” khi có bằng chứng tương ứng. Nếu mới mô phỏng, ghi “kết quả mô phỏng” và tên phương pháp.

## 14. Bằng chứng và trách nhiệm liên phân hệ

### 14.1. Bảng chứng minh từng kết luận

| Kết luận | Bằng chứng không thể thay thế bằng tổng tiền |
| --- | --- |
| Khối lượng không đổi | AC-07 trước/sau 8 giờ, không có chứng từ đảo |
| Giảm được chấp thuận 0,5 triệu | CM-07 và phạm vi ký |
| Credit đúng invoice | Document flow/reference INV-20/item |
| Đúng WBS | Account assignment và nguồn dịch vụ WBS-20 |
| Đã post | Posting status cùng journal entry đúng |
| Không giảm cost | Các cost source và tổng 3,6 triệu giữ nguyên |
| AR còn 1,5 triệu | Invoice/payment/credit/residual và clearing ròng |
| Không ghi trùng | Khóa nguồn CM-07, tập credit hiệu lực và log xử lý lại |
| Không nhận lại INV-10 revenue | Chuỗi WBS-10 theo phương pháp recognition |
| Case không thay nghĩa vụ | Case status cùng accounting objects, không chỉ một nhãn “closed” |

### 14.2. Trường dữ liệu nên lưu

~~~text
contract_id: HD-07
customer_id: KH-07
project_id: PS-07
wbs_id: WBS-20
acceptance_reference: AC-07
accepted_hours_before: 8
accepted_hours_after: 8
invoice_reference: INV-20
original_invoice_amount: 8.000.000 VND
payment_reference: PAY-07
payment_applied: 6.000.000 VND
approved_adjustment_reference: CM-07
approved_adjustment_amount: 500.000 VND
adjustment_kind: giảm giá trị, không giảm nghiệm thu
effective_date: 12/07/2026 theo ca
billing_credit_and_fi_reference: khóa thực tế hoặc chưa có
recognition_method_and_result: giải pháp thực có hoặc mô phỏng
receivable_after_adjustment: 1.500.000 VND
processing_status_and_next_owner: ghi theo kết quả
~~~

Đây là cấu trúc hồ sơ khái niệm, không phải tên field chuẩn của SAP. Không tự ghi số journal entry giả chỉ để điền đủ mẫu.

### 14.3. Phân công vai trò

| Vai trò | Quyết định hoặc xác nhận |
| --- | --- |
| Chủ hợp đồng/kinh doanh | Phạm vi giảm giá và sự đồng ý hai bên |
| Quản lý dịch vụ/dự án | AC-07 giữ đủ 8 giờ, TS và cost không đổi |
| Billing/SD | Chọn luồng credit, tham chiếu, pricing và billing block |
| FI-AR | PAY-07, partial/residual, credit customer, clearing và AR còn mở |
| Revenue accountant/functional | Phương pháp giảm revenue, mapping đối tượng và kỳ |
| FI/CO | Tài khoản, account assignment, posting và margin |
| Tích hợp | Đủ khóa, đúng loại sự kiện, thứ tự và không trùng |
| Chủ dispute/thu hồi | Theo dõi phần chưa xử lý hoặc chưa trả sau điều chỉnh |

Khi chủ hợp đồng ký giảm 0,5 triệu, nhóm hệ thống hiện thực hóa quyết định đó. Họ không tự mở rộng lên 2 triệu để đóng case. Khi kế toán thấy còn AR, họ không tự giảm giờ nghiệm thu để làm revenue bằng cash.

### 14.4. Chọn mốc báo cáo thống nhất

Bài chốt theo giờ Việt Nam. Giữ ngày ký CM, billing date, posting date thực tế, timestamp tích hợp và thời điểm report. Nếu credit mới tới một hệ thống nhưng chưa tới đích, số của hai phía có thể khác tại thời điểm quan sát.

Báo cáo “sau CM” cần nói là sau phê duyệt hay sau posting. Trường hợp credit chỉ mới được duyệt mà chưa post phải có dòng chênh giữa kỳ vọng và sổ; không trình bày như đã hoàn tất.

## 15. Xử lý ngoại lệ mà không làm mất căn cứ

### 15.1. Credit lỗi account determination

Giữ credit đã tạo và log, kiểm tra dữ liệu nguồn/record/tài khoản theo chức năng. Sau sửa nguyên nhân, post lại đúng chứng từ nếu trạng thái cho phép. Không tạo credit thứ hai 500.000 để thử vì có thể bản đầu đã post hoặc sẽ post sau.

Nếu thao tác timeout, kiểm tra posting status và journal entry trước khi gửi lại. Mục tiêu là một khoản credit hiệu lực, không phải một số lần nhấn nút cố định.

### 15.2. Credit được tạo hai lần

Nếu có hai chứng từ đều tham chiếu CM-07, trước tiên xác định cái nào đã post, có cancellation/reversal nào và tổng effect hiện tại. Xử lý theo quy trình đảo/hủy được hỗ trợ, giữ lịch sử.

Không xóa một dòng trong report để làm số về 0,5 triệu trong khi customer account vẫn bị credit 1 triệu. Báo cáo và sổ phải có cầu nối tới chứng từ thực.

### 15.3. CM sai WBS nhưng tổng khách đúng

Chủ dữ liệu/account assignment xác minh nguồn, rồi xử lý theo chức năng phù hợp với trạng thái post và revenue engine. Không tự sửa biên bản AC-06 sang WBS-20 để khớp credit.

Bằng chứng hoàn tất cần revenue WBS-10 vẫn 12,6 và WBS-20 7,5 triệu, cost 5,4/3,6, AR khách 1,5. Tổng khách đúng là điều kiện cần, chưa đủ.

### 15.4. Credit đã post nhưng report recognition chưa giảm

Kiểm tra relevance/mapping tới revenue object, event type hoặc invoice RAI, processing log, job post và report filter. Nếu phần engine không được triển khai, ghi phương pháp mô phỏng/điều chỉnh được phê duyệt; không tự khẳng định cập nhật tự động.

Không gửi lại credit với một khóa mới chỉ để engine nhận. Điều đó có thể tạo thêm khoản giảm bên FI. Bù đúng dữ liệu thiếu theo cơ chế tích hợp và giữ business reference.

### 15.5. Phát hiện có thêm payment ngoài dữ kiện

Nếu hệ thống đào tạo thực tế có giao dịch khác, không dùng đáp án 1,5 như số phải ép đạt bằng mọi cách. Tách giao dịch ngoài ca hoặc dùng bản sao có điều kiện đúng rồi kiểm thử.

Dữ kiện DV-07 không cho payment khác. Bài không bịa thêm để làm AR hết nợ, cũng không xóa payment thật trong hệ thống chỉ để khớp bài tập.

### 15.6. Trạng thái kỹ thuật dự án thay đổi

Một project/WBS ở trạng thái hoàn tất kỹ thuật không thay bảng phải thu. Giữ AR 1,5 theo dõi độc lập, đúng yêu cầu của ngữ cảnh. Việc close project hoặc settlement trong bản sao ngân sách không phải credit hoặc payment của INV-20.

Không cộng actual 5,1 triệu trong biến thể ngân sách vào cost WBS-20 3,6 của ca chính. Đó là phép thử riêng với trạng thái ban đầu và mục tiêu khác.

## 16. Ma trận kiểm thử chức năng

Các ca sau là thiết kế kiểm thử, chưa phải báo cáo đã thực thi SAP. Dùng môi trường hoặc bản sao phù hợp. Hai hướng credit memo request và invoice correction phải được thử độc lập nếu cùng kiểm chứng một CM.

| Mã | Điều kiện và hành động | Kết quả phải chứng minh |
| --- | --- | --- |
| T01 | Đối chiếu TS-20/TS-20R/AC-07 | 8 giờ thực làm và nghiệm thu; TS-20R không thêm giờ/cost |
| T02 | PAY-07 áp đúng hai invoice | INV-10 hết 12,6; INV-20 trả 6, còn 2 triệu |
| T03 | Khách tranh chấp trước thỏa thuận giảm | Revenue WBS-20 vẫn 8 triệu; chưa tự cấp credit |
| T04 | CM-07 ký giảm 0,5 triệu | Phạm vi đúng INV-20/WBS-20, accepted hours giữ 8 |
| T05 | Credit memo request theo giá trị | Credit 500.000, không giảm fulfillment quantity |
| T06 | Invoice correction price-only | Hai vế 8 giờ, chênh 0,5 triệu, không tính tổng lượng 16 giờ |
| T07 | Request còn block/chưa duyệt | Không xử lý như credit đã có hiệu lực |
| T08 | Credit billing tạo nhưng FI lỗi | Báo trạng thái chưa hoàn tất, không tự báo AR sổ 1,5 nếu chưa có effect |
| T09 | Credit FI và recognition thành công | Revenue/invoice thuần 7,5; AR 1,5; cost 3,6 |
| T10 | Partial payment method | Đọc invoice/payment/credit ròng, không chỉ amount invoice gốc |
| T11 | Residual item method | Giữ tham chiếu phần còn mở 2 rồi 1,5 theo xử lý credit |
| T12 | Reason code có charge-off ngoài mục tiêu | Phát hiện nghĩa vụ bị xóa sai, không coi là thu đủ |
| T13 | Credit post hai lần hoặc retry bằng khóa mới | Phát hiện tổng giảm 1 triệu trái thỏa thuận |
| T14 | Credit sai INV-10 hoặc WBS-10 | Phát hiện sai nguồn dù tổng AR khách có thể khớp |
| T15 | Credit revenue engine chưa áp | Phân biệt FI, recognition và report; xử lý đúng ranh giới |
| T16 | Report trừ CM hai lần | Phát hiện revenue/AR giảm quá 0,5 triệu |
| T17 | Report đưa INV-10 revenue mới vào tháng 7 | Phát hiện trùng kỳ trước, giữ revenue tháng 7 đúng 7,5 |
| T18 | Report cộng số dư hai kỳ | Phân biệt phát sinh và balance, cuối dự án AR 1,5/unbilled 0 |
| T19 | Output credit lỗi sau posting | Không tạo credit mới; xử lý output riêng |
| T20 | Project/WBS kỹ thuật hoàn tất | AR 1,5 vẫn được theo dõi, không tự clear hoặc write-off |

### 16.1. Kiểm tra theo bảy đại lượng

| Đại lượng | Trước CM | Sau CM | Chênh đúng |
| --- | ---: | ---: | ---: |
| Accepted hours WBS-20 | 8 giờ | 8 giờ | 0 giờ |
| Actual cost WBS-20 | 3,6 triệu | 3,6 triệu | 0 |
| Revenue WBS-20 | 8 triệu | 7,5 triệu | −0,5 triệu |
| Invoice thuần INV-20 | 8 triệu | 7,5 triệu | −0,5 triệu |
| Cash áp INV-20 | 6 triệu | 6 triệu | 0 |
| AR ròng INV-20 | 2 triệu | 1,5 triệu | −0,5 triệu |
| Margin toàn WBS-20 | 4,4 triệu | 3,9 triệu | −0,5 triệu |

Bảng này phát hiện những cách “sửa đúng tổng” nhưng đổi sai khối lượng hoặc chi phí. Nếu một đại lượng khác thay đổi, phải có chứng từ ngoài dữ kiện hoặc lỗi cần giải thích.

### 16.2. Thứ tự thử có ích

Bắt đầu bằng một ca giảm giá hợp lệ giữ lượng; sau đó thử request chưa duyệt, credit chưa post và retry trùng. Tiếp tục kiểm tra sai reference/WBS, hai cách partial/residual và báo cáo kỳ.

Chỉ thêm hồi quy theo phạm vi thay đổi có căn cứ, chẳng hạn copy control dùng chung, pricing routine hoặc mapping revenue. Không khẳng định kiểm thử toàn bộ module chỉ từ một dataset.

### 16.3. Điều kiện hoàn tất kỹ thuật và nghiệp vụ

Một kết quả đạt cần có:

- Chứng cứ AC và thỏa thuận giảm rõ.
- Một khoản credit hiệu lực đúng 500.000.
- Tham chiếu invoice/item và WBS đúng.
- Posting/recognition hoàn tất theo phương pháp đã nêu.
- Customer items/clearing có cầu nối rõ.
- Không mất 8 giờ, không giảm cost, không nhận lại revenue INV-10.
- AR còn 1,5 triệu có chủ theo dõi.
- Báo cáo theo kỳ và WBS khớp dữ kiện.

Nếu chỉ có mô phỏng, ghi phạm vi “mô phỏng khớp DV-07”. Không gọi đó là cấu hình SAP đã được vận hành hoặc credit thật đã post.

## 17. Bài tập tự luyện

Làm phần đề trước khi đọc đáp án. Các phép thử thay thế không cộng vào sổ PS-07. Bài bỏ qua thuế đúng DV-07.

1. Phân biệt khoản bị tranh chấp, khoản được hai bên chấp thuận giảm và khoản chưa trả còn lại. Nêu ba số tương ứng của INV-20.

2. AC-07 nghiệm thu 8 giờ, invoice 8 triệu. Vì sao giảm 500.000 không cho phép tự đổi nghiệm thu thành 7,5 giờ?

3. Tính tổng giờ thực làm, giờ được duyệt và giờ nghiệm thu ở cuối tháng 6. Sau TS-20R/AC-07, vì sao tổng actual vẫn 20 chứ không phải 23?

4. Tính cost WBS-20 từ 8 giờ thực làm và EX-07. CM-07 có làm cost giảm không? Cost thuộc tháng nào?

5. Phân bổ PAY-07 18,6 triệu đúng dữ kiện. Tính nghĩa vụ của từng invoice sau payment và trước credit.

6. Trước ngày ký CM, khách đang giữ lại 2 triệu vì tranh chấp. Có được giảm revenue 2 triệu hoặc xóa AR chỉ từ lý do này không theo DV-07?

7. Sau CM-07 500.000, tính revenue/invoice thuần, cash đã nhận, AR còn lại và margin toàn WBS-20.

8. Một credit memo request đã được duyệt nhưng billing credit memo chưa post FI do lỗi tài khoản. Có thể báo “AR sổ đã còn 1,5 triệu” không nếu chưa có bút toán giảm nào khác? Cần ghi trạng thái thế nào?

9. Trong phương án invoice correction, hai vế đều dùng 8 giờ với giá trị 8 và 7,5 triệu. Credit ròng là bao nhiêu? Vì sao không cộng hai lượng thành 16 giờ hoặc coi một vế là 8 giờ dịch vụ trả lại?

10. Trong phương án credit theo giá trị cố định, vì sao không nên nhập “trả 0,5 giờ” chỉ để ra số tiền 500.000? Cần đặc tả điều gì?

11. Partial payment để invoice +8 triệu và payment −6 triệu cùng mở. Sau credit −0,5 triệu, nghĩa vụ ròng là bao nhiêu? Chỉ nhìn invoice amount 8 triệu có thể kết luận còn nợ 8 triệu không?

12. Với residual method, invoice gốc đã clear và còn residual 2 triệu trước CM. Vì sao “invoice gốc cleared” không chứng minh khách đã trả đủ 8 triệu? Sau credit cần kiểm tra gì?

13. Một reason code tự charge-off 2 triệu tại PAY-07 rồi CM lại giảm 0,5 triệu. Điều gì sai với mục tiêu ca? Cần xem dòng kế toán nào?

14. Tính mức giảm 0,5 triệu theo tỷ lệ invoice gốc 8 triệu và theo khoản chưa trả 2 triệu. Tính tỷ lệ đã trả trước/sau giảm với cùng cash 6 triệu. Vì sao tiền không tăng?

15. Tính revenue, invoice thuần, cash, cost, margin và AR của toàn dự án sau CM. Tách revenue/cost/margin của WBS-10 và WBS-20.

16. Vì sao revenue tháng 7 là 7,5 triệu nhưng invoice thuần tháng 7 là 20,1 triệu? INV-10 có revenue mới ròng bao nhiêu?

17. Một report lấy invoice thuần INV-20 7,5 rồi trừ payment 6 và CM 0,5, ra AR 1 triệu. Sai ở đâu? Nêu hai công thức đúng tương đương.

18. Credit gán nhầm INV-10/WBS-10 nhưng tổng AR khách vẫn còn 1,5 triệu. Có đạt không? Nêu những bằng chứng phải đọc thêm.

19. Một thao tác credit bị timeout, sau đó người dùng tạo credit mới cùng 500.000. Nêu bước phải kiểm tra trước khi retry và kết quả số học nếu cả hai credit cùng hiệu lực.

20. Bạn cần giải thích cho quản lý dự án vì sao hóa đơn đã được giảm nhưng vẫn phải theo dõi 1,5 triệu. Viết một kết luận có khối lượng, giá trị, payment, cost và trạng thái khoản còn mở; nêu phương pháp dùng nếu chỉ mô phỏng.

## 18. Đáp án và cách tự đối chiếu

1. Khoản chưa trả đang tranh chấp sau PAY là 2.000.000. Khoản được ký giảm tại CM là 500.000. Phải thu còn lại là 1.500.000 VND. Không đồng nhất claim với mức credit được duyệt.

2. AC-07 xác nhận đủ 8 giờ, không có sự kiện đảo nghiệm thu. 7,5 triệu là giá trị sau giảm, không phải giờ thực hiện. 0,5 triệu/1 triệu chỉ là tương đương số học, không chứng cứ giảm 0,5 giờ.

3. Cuối tháng 6: actual 20, duyệt 17, nghiệm thu 12 giờ. TS-20R duyệt ba giờ cũ, AC-07 nghiệm thu 8 giờ WBS-20, nên sau đó duyệt/nghiệm thu đủ 20 nhưng actual không tăng. Không có thêm giờ/cost.

4. Cost WBS-20 = 8 × 400.000 + 400.000 = 3.600.000 VND, ghi tháng 6. CM chỉ giảm giá bán, không xóa lao động hoặc chi phí tự chịu.

5. INV-10 nhận 12,6 triệu và hết. INV-20 nhận 6 triệu từ tổng 8 triệu, còn 2 triệu. Toàn PAY vẫn 18,6 triệu, không có khoản nhận khác.

6. Không theo quy tắc DV-07. Tranh chấp không tự đảo AC hoặc giảm revenue; chỉ CM được hai bên ký mới giảm 0,5. Phần còn lại tiếp tục phải thu.

7. Revenue/invoice thuần 7,5 triệu; cash 6 triệu; AR 1,5 triệu; cost 3,6 triệu; margin toàn WBS-20 3,9 triệu. Accepted hours vẫn 8.

8. Chưa thể báo đó là AR đã ghi sổ. Cần nói thỏa thuận và request đã đạt nhưng credit posting còn lỗi; AR kỳ vọng sau giảm 1,5 và AR sổ theo dữ kiện trước post còn 2 triệu. Sửa nguyên nhân rồi post lại đúng chứng từ, đọc bằng chứng.

9. Credit ròng 8 − 7,5 = 0,5 triệu. Cặp technical item so hai trạng thái giá trị của cùng phần dịch vụ; không phải hai lần thực hiện hoặc trả lại. Fulfillment vẫn 8 giờ.

10. Cách nhập đó có thể làm báo cáo và mapping hiểu là quantity reduction. Đặc tả khoản giảm giá trị 500.000 tham chiếu INV-20/WBS-20, AC giữ 8 giờ; cách pricing/item phải theo chức năng được cấu hình.

11. Ròng 8 − 6 − 0,5 = 1,5 triệu. Chỉ nhìn invoice gốc không đủ vì partial payment/credit cũng là item liên quan. Đọc cùng phạm vi, dấu và reference.

12. Residual 2 triệu giữ phần chưa thanh toán sau clearing invoice/payment gốc. Sau CM, kiểm residual và credit, bước clearing/replacement hợp lệ, reference tới INV-20 và tổng nghĩa vụ còn 1,5; không mặc định credit tự đóng hết.

13. Đã xóa 2 triệu trước khi chỉ có thỏa thuận giảm 0,5, trái yêu cầu khoản còn lại vẫn phải thu. Xem reason code, charge-off indicator và các dòng payment difference/write-off, không chỉ số balance hoặc case status.

14. Giảm/invoice gốc = 0,5/8 = 6,25%. Giảm/khoản chưa trả = 0,5/2 = 25%. Đã trả theo invoice gốc 6/8 = 75%; theo thuần sau CM 6/7,5 = 80%. Cash không tăng; mẫu số giảm.

15. PS-07 revenue/invoice thuần 20,1; cash 18,6; cost 9; margin 11,1; AR 1,5 triệu. WBS-10 revenue 12,6/cost 5,4/margin 7,2. WBS-20 revenue 7,5/cost 3,6/margin 3,9. Không cộng biến thể ngân sách hoặc SC-07.

16. Invoice tháng 7 có INV-10 12,6 triệu cho doanh thu đã ghi tháng 6. Revenue mới ròng INV-10 là 0. Revenue tháng 7 là AC-07 8 trừ CM 0,5 = 7,5; invoice thuần 12,6 + 8 − 0,5 = 20,1.

17. CM đã nằm trong 7,5 nhưng bị trừ thêm một lần. Dùng invoice gốc 8 − payment 6 − CM 0,5 = 1,5, hoặc invoice thuần 7,5 − payment 6 = 1,5 triệu.

18. Không đạt. Phải xem document flow invoice/item, account assignment, revenue object và credit/recognition. WBS-10 phải giữ revenue 12,6, còn giảm 0,5 thuộc WBS-20; tổng AR đúng chưa chứng minh mapping đúng.

19. Tra credit cũ, posting status, journal entry, cancellation và reference CM-07 để biết lần trước đã áp chưa. Nếu hai credit cùng hiệu lực, tổng giảm 1 triệu, revenue INV-20 thuần 7 triệu và AR còn 1 triệu, trái kỳ vọng giảm 0,5/AR 1,5. Xử lý trùng qua quy trình hợp lệ, không chỉ bỏ một dòng report.

20. Có thể ghi: “AC-07 vẫn đủ 8 giờ WBS-20. INV-20 8 triệu đã nhận 6 triệu; CM-07 ký giảm 0,5 triệu, nên giá trị thuần 7,5 và còn phải thu 1,5. Cost vẫn 3,6 triệu tháng 6, margin WBS là 3,9. Khoản còn mở tiếp tục được theo dõi; case/technical completion không thay payment. Nếu chỉ dùng sổ mô phỏng, kết quả là mô phỏng DV-07, chưa xác nhận credit SAP đã post.” Bổ sung khóa chứng từ thật nếu đã thực hành trên hệ thống.

## 19. Mẫu báo cáo ngắn về khoản điều chỉnh

~~~text
Phạm vi: HD-07/KH-07/PS-07/WBS-20, VND, bỏ qua thuế.
Nghiệm thu: AC-07 ngày 05/07/2026, 8 giờ, giữ nguyên.
Invoice: INV-20 gốc 8.000.000.
Payment: PAY-07 áp 6.000.000 cho INV-20; trước giảm còn 2.000.000.
Thỏa thuận: CM-07 ngày 12/07, giảm giá trị 500.000.
Luồng áp dụng: ghi credit memo hoặc invoice correction đã chọn; nêu mô phỏng nếu chưa triển khai.
Accounting/recognition: ghi status và tham chiếu đã xác minh, hoặc lỗi còn chờ.
Kết quả: revenue/invoice thuần 7.500.000, cash 6.000.000, AR 1.500.000.
Cost WBS-20: 3.600.000 tháng 6, không điều chỉnh.
Margin toàn WBS-20: 3.900.000.
Điểm tiếp theo: thu hồi/theo dõi 1.500.000 và trạng thái hồ sơ phù hợp.
~~~

Kết luận cần gắn giá trị với chứng cứ, phương pháp và trạng thái thực tế. Một số tiền đã được ký giảm, một billing credit memo đã lưu và một khoản credit đã post là các mốc riêng. Giữ các mốc này giúp giải thích phần đã giải quyết mà không làm mất khối lượng nghiệm thu hoặc khoản phải thu còn lại.

## 20. Tài liệu tham khảo

Nguồn được dùng để đối chiếu khái niệm và khả năng theo sản phẩm/release. Quy tắc và số liệu DV-07 lấy từ ngữ cảnh bài tập được cung cấp. Không áp cấu hình FI-CA, localization hoặc một case credit toàn phần cho nhánh FI-AR giảm giá một phần nếu chưa xác minh phạm vi.

1. [SAP Help — Complaints](https://help.sap.com/docs/SAP_S4HANA_CLOUD_PE/7b24a64d9d0941bda1afa753263d9e39/7465b65334e6b54ce10000000a174cb4.html).
2. [SAP Help — Credit Memo Requests](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/9565b65334e6b54ce10000000a174cb4.html).
3. [SAP Help — Invoice Correction Request: Definition](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/a165b65334e6b54ce10000000a174cb4.html?q=Returns+and+CBAR+Process+).
4. [SAP Help — Examples of Invoice Correction Requests](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/aa65b65334e6b54ce10000000a174cb4.html).
5. [SAP Help — Process Integration with Accounts Receivable Accounting](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/3cb1182b4a184bdd93f8d62e3f1f0741/d505d65378024308e10000000a174cb4.html).
6. [SAP Help — Posting Billing Documents to Financial Accounting](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/b170b6535fe6b74ce10000000a174cb4.html).
7. [SAP Help — Partial Payments Versus Residual Items](https://help.sap.com/docs/SAP_S4HANA_CLOUD/918bca53037f408f91a2295d04ac16bc/279bad94d6414e05aab0cacf42eb3803.html?locale=en-US).
8. [SAP Help — Reason Codes](https://help.sap.com/docs/SAP_S4HANA_CLOUD/918bca53037f408f91a2295d04ac16bc/1bbe9ae6af1a431aa8584f6edd919918.html).
9. [SAP Help — Schedule Dispute Management Jobs](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/3cb1182b4a184bdd93f8d62e3f1f0741/f4d73d3d8b0c4320b34f55fa3f35a18a.html).
10. [SAP Help — Integrating Credit/Debit Memos into Revenue Accounting](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/f63dd39a28bb4b90adbf9e608aff58ea/324d628a8043403ab3ba28137c4b6b48.html).
11. [SAP Help — Event-Based Revenue Recognition](https://help.sap.com/docs/SAP_S4HANA_CLOUD/89d896ca9cd64318b1667df5ec00e4b2/7fd9ad1108b94403a2871cf348d4b891.html?locale=en-US).
