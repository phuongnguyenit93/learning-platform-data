# Kiểm chứng thu tiền, clearing và phân bổ tiền cho hóa đơn

## Mục tiêu và phạm vi

Một khoản tiền đã vào ngân hàng không tự chứng minh hóa đơn đã được clearing đúng. Ngược lại, một hóa đơn có trạng thái cleared không luôn chứng minh khách đã trả đủ bằng tiền: nó có thể được xử lý cùng credit memo, residual item hoặc nghiệp vụ đối ứng khác.

Mục tiêu của bài là kiểm chứng ba việc riêng:

1. **Thu tiền:** khoản nào đã được ghi nhận, có bằng chứng ngân hàng/chứng từ nào?
2. **Phân bổ:** tiền được gắn với customer, company code và hóa đơn nào?
3. **Clearing:** những open items nào đã được xử lý, còn khoản mục nào mở?

Bài thuộc phạm vi SAP Functional FI-AR, có đối chiếu nguồn SD khi cần xác định invoice hoặc payer. Người học đọc dữ liệu chủ, chứng từ và các quan hệ clearing để giải thích sai lệch; không cần lập trình hoặc truy vấn trực tiếp bảng dữ liệu.

Sau bài học, người học có thể:

- Phân biệt posting with clearing và account clearing sau khi đã nhận tiền.
- Đọc payment on account, partial payment và residual item.
- Chứng minh một khoản thu gộp đã được phân bổ đúng cho nhiều invoice.
- Phân biệt customer clearing với bank clearing.
- Kiểm tra clearing document/date, invoice reference, amount và trạng thái tại key date.
- Giải thích khoản còn mở, chênh lệch và việc cần xác minh tiếp mà không ghi thu tiền lần hai.

Ví dụ dùng mã giả lập và VND. Trừ khi nêu riêng, không có thuế, ngoại tệ, phí, chiết khấu, down payment, write-off, số dư đầu kỳ hoặc reversal. Các giả định chỉ làm rõ cơ chế, không thay thế chính sách xử lý chênh lệch hoặc thuế của doanh nghiệp.

Tên ứng dụng theo SAP S/4HANA; ECC, on-premise, Private Edition và Public Edition có thể khác giao diện và chức năng. Mọi bước post/reset nêu trong bài là mô tả quy trình học tập hoặc xử lý theo quyền; bài không yêu cầu thao tác trên dữ liệu thật.

## 1. Tách bằng chứng thu tiền, phân bổ và clearing

| Lớp kiểm chứng | Bằng chứng điển hình | Chưa đủ để suy ra |
|---|---|---|
| Tiền/nguồn ngân hàng | Bank statement item, mã giao dịch, ngày giá trị, amount và currency | Hóa đơn nào đã được phân bổ trong SAP |
| Hạch toán khoản thu | FI payment document posted, tài khoản tiền/bank clearing và customer/G/L đối ứng | Invoice cụ thể đã được clearing |
| Phân bổ dự kiến | Payment advice, remittance, reference và danh sách item được chọn | Kết quả Post đã thành công |
| Customer clearing | Clearing document/date, danh sách items và residual/difference nếu có | Bank clearing đã hoàn tất hoặc không còn nghĩa vụ khác |
| Bank clearing | Các dòng bank subaccount được đối chiếu với sao kê/chứng từ liên quan | Mọi invoice của customer đã hết công nợ |

“Khách đã chuyển” trong email là thông tin để xác minh. Một payment advice cũng là cơ sở phân bổ, không phải tự thân bằng chứng tất cả các bút toán và clearing đã hoàn tất.

SAP phân biệt việc post incoming payment đồng thời clearing với việc ghi on account/G/L khi chưa ghép được invoice, rồi xử lý account clearing sau đó. [SAP Help — Clearing Process, SAP S/4HANA on-premise](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/3cb1182b4a184bdd93f8d62e3f1f0741/a21af993466648b994144cdd15ab1a39.html).

Cách báo cáo nên cụ thể: “đã ghi nhận thu 20 triệu on account; chưa phân bổ invoice”, hoặc “đã clearing I1 và I2 bằng payment P1; bước ngân hàng được xác nhận tới...”. Không dùng một nhãn “đã thu xong” thay cho cả ba lớp.

## 2. Các đối tượng và khóa cần giữ

| Đối tượng | Thông tin cần ghi |
|---|---|
| Customer/BP | Customer account thực tế, BP liên quan nếu cần, company code; payer trong nguồn SD |
| FI invoice | Company code + document number + fiscal year + customer item |
| Billing document SD | Billing number và quan hệ tới FI invoice; không dùng thay số FI |
| Incoming payment FI | Company code + document number + fiscal year; amount/currency, posting date |
| Clearing | Clearing document và năm tương ứng, clearing date, những items tham gia |
| Bank statement | Bank account/statement/item hoặc mã giao dịch được hỗ trợ, amount/currency, value date |
| Payment advice/remittance | Mã advice/reference, customer, danh sách invoice và số tiền dự kiến phân bổ |
| Residual item | Khóa khoản mục mới, amount, reason và invoice reference |
| Reversal/reset | Chứng từ hoặc thông tin quan hệ tới bước gốc và ngày xử lý |

Một số document đơn lẻ không phải khóa đầy đủ. Invoice cuối năm trước có thể được clearing bằng payment năm sau; cần mở payment bằng năm của chính nó, không sao chép fiscal year của invoice.

Ví dụ độc lập:

```text
Invoice: V100 / 1800007100 / 2025
Payment: V100 / 1400007200 / 2026
Clearing date: 05/01/2026
```

Khi xem số tiền, giữ cùng document currency hoặc currency type được chọn. Không cộng VND company-code currency với một currency type khác; cũng không cộng subledger và reconciliation-account view như hai khoản phải thu riêng.

Nếu invoice có nguồn SD, xác nhận customer/payer thực tế trên FI. Tên người chuyển tiền, sold-to party và customer account ghi nhận khoản phải thu có thể cần đối chiếu thêm, không mặc định luôn là một mã.

## 3. Các mô hình xử lý cần phân biệt

### 3.1. Posting with clearing

Khi đã nhận diện được khoản thu và đúng open items, hệ thống có thể post payment và clearing trong cùng nghiệp vụ.

Trong ca đơn giản thu đủ invoice:

| Vai trò | Nợ | Có |
|---|---:|---:|
| Tiền/ngân hàng hoặc bank clearing theo nhánh | Số thu | 0 |
| Customer | 0 | Số thu |

Invoice Nợ customer được xử lý với payment Có customer. Cần xem kết quả actual và clearing data; màn hình simulation hoặc danh sách đề xuất chưa phải kết quả đã lưu.

Post Incoming Payments của SAP hỗ trợ post và clearing một khoản thu trong một bước, tìm open items bằng invoice/journal entry/payment reference, simulate và xử lý on account khi chưa clearing được. Chức năng và giới hạn cụ thể phụ thuộc ứng dụng/release. [SAP Help — Post Incoming Payments, SAP S/4HANA on-premise](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/3cb1182b4a184bdd93f8d62e3f1f0741/fc628a542f2b0165e10000000a44538d.html).

Không coi việc hệ thống đề xuất được invoice là xác nhận nghiệp vụ. Người kiểm tra vẫn phải so customer, reference, amount, currency và căn cứ phân bổ.

### 3.2. Payment on account rồi account clearing

Nếu biết tiền thuộc customer nào nhưng chưa biết trả invoice nào, có thể ghi on account theo quy trình được cho phép. Payment Có customer đã làm thay đổi số dư, nhưng invoice và payment có thể vẫn là các open items chưa được ghép.

Sau khi có căn cứ, dùng account clearing cho các khoản đã post. Đây không phải một lần thu tiền mới. Nếu ghi lại Nợ ngân hàng/Có customer cùng số tiền chỉ để invoice chuyển sang cleared, có thể làm trùng tiền thu.

SAP mô tả Clear Incoming Payments dùng để xác minh khoản thu chưa ghép, đối chiếu với invoice/credit memo thích hợp rồi clearing thủ công. [SAP Help — Clear Incoming Payments, Public Edition 2608](https://help.sap.com/docs/SAP_S4HANA_CLOUD/918bca53037f408f91a2295d04ac16bc/340f87546ccd9c62e10000000a445394.html?q=Manage+Bank+Statements+).

### 3.3. Clearing không nhất thiết tạo chi/thu tiền mới

Invoice 5 triệu Nợ customer và credit memo 5 triệu Có customer có thể được clearing mà không có incoming payment mới. Chứng từ clearing ghi nhận việc xử lý các open items; nó không mặc định là một bank receipt.

Tương tự, sau khi payment on account đã được hạch toán, clearing invoice với payment đó không làm tăng ngân hàng thêm một lần.

SAP Learning minh họa manual clearing với invoice, payment và credit memo, sau đó các item mang clearing journal entry và clearing date. [SAP Learning — Clearing Customer Open Items](https://learning.sap.com/courses/closing-activities-in-receivables-management/clearing-customer-open-items_b35d0c32-a2ea-49af-9967-355ab0374de5).

### 3.4. Tổng net bằng 0 chưa chứng minh đã clearing

Ví dụ customer có:

```text
Invoice I1: Nợ 12 triệu, open
Invoice I2: Nợ  8 triệu, open
Payment P:  Có 20 triệu, open

Số dư thuần customer: 0
```

Nếu chưa có quan hệ clearing, vẫn có ba open items. Báo cáo net bằng 0 chưa chứng minh invoice đã được xử lý để tránh dunning hoặc đối chiếu chi tiết.

SAP mô tả account clearing chọn các open items cân và ghi nhận clearing document/date trên các item được xử lý. Cần dùng thông tin đó để chứng minh trạng thái, không chỉ cộng số dư. [SAP Learning — Performing Open Item Clearing](https://learning.sap.com/courses/basics-of-customizing-for-financial-accounting-gl-ap-ar-in-sap-s-4hana/performing-open-item-clearing).

## 4. Dữ liệu cần chuẩn bị để kiểm chứng phân bổ

### 4.1. Nhận diện đúng khoản thu

| Nhóm | Đối chiếu |
|---|---|
| Company code/tài khoản nhận | Tiền vào tài khoản của phạm vi nào; FI được ghi ở đâu? |
| Customer/payer | Đối tác thực tế và account được hạch toán có phù hợp? |
| Amount/currency | Số tiền chuyển, số ngân hàng ghi nhận, số trên FI có cùng cơ sở không? |
| Ngày | Document date, posting date, value date, clearing date và key date |
| Reference | Invoice number, billing number, customer reference, payment reference |
| Chứng từ ngân hàng | Có transaction/statement/item và quan hệ tới posting không? |
| Lần nhập trước | Đã có payment, bank posting hoặc on-account item của cùng khoản chưa? |

Không chỉ ghép bằng “cùng số tiền”. Hai invoice cùng 10 triệu trong cùng customer vẫn cần reference hoặc căn cứ phân bổ. Hai khoản chuyển 20 triệu khác ngày cũng không tự thành cùng một sự kiện.

### 4.2. Nhận diện đúng open items

Lấy danh sách invoice, credit memo, partial payment, residual item và on-account credits liên quan. Ghi từng khóa FI/item, amount có dấu, due date nếu đang đánh giá tuổi nợ và trạng thái tại mốc.

Nếu có special G/L hoặc down payment, đọc đúng loại item và quy trình riêng; không chọn noted request thay actual payment để giảm invoice. Ca chính của bài chỉ dùng normal items.

Một invoice có thể được trả qua nhiều lần; một payment có thể dùng cho nhiều invoice. Phải giữ bảng phân bổ thay vì ép thành quan hệ một–một.

### 4.3. Bảng phân bổ dự kiến phải có căn cứ

| Payment | Invoice/credit được xử lý | Amount áp dụng | Căn cứ | Kết quả cần kiểm tra |
|---|---|---:|---|---|
| P1 | I1 | ... | Reference/remittance đã xác minh | Đúng item, clearing hoặc nhánh phần còn lại |
| P1 | I2 | ... | Như trên | Không chọn nhầm invoice cùng amount |
| P1 | Credit/đối ứng nếu có | ... | Credit phù hợp được chấp nhận | Đúng dấu và không dùng hai lần |
| P1 | Phần chưa phân bổ | ... | Chưa đủ dữ liệu | Giữ rõ theo quy trình, chưa coi invoice đã cleared |

“Căn cứ” ở đây là thông tin đã được cung cấp/xác nhận qua kênh của tổ chức. Bài không yêu cầu gửi email hoặc liên hệ khách hàng. Khi thiếu căn cứ, người học chỉ cần ghi rõ thông tin cần làm rõ và tiếp tục kiểm tra những gì độc lập với nó.

## 5. Ca chính: nhận 20 triệu, ghi on account rồi phân bổ hai invoice

### 5.1. Dữ kiện giả lập

Company code V100, customer C100 có hai invoice đã post:

| Invoice | FI document | Amount | Trạng thái ban đầu |
|---|---|---:|---|
| I1 | V100/1800003101/2026 | Nợ customer 12.000.000 | Open |
| I2 | V100/1800003102/2026 | Nợ customer 8.000.000 | Open |

Ngày 10/12, có khoản thu 20.000.000 VND được xác nhận bằng chứng từ ngân hàng của ca. Ban đầu chưa có đủ chi tiết phân bổ, nhưng đã xác nhận đúng customer C100. Kế toán post payment P1 on account ngày 10/12.

Ngày 12/12, căn cứ phân bổ được xác nhận: 12 triệu cho I1 và 8 triệu cho I2. Account clearing C1 được thực hiện cho đúng ba open items.

Giả định thêm:

- Không có invoice khác hoặc số dư đầu kỳ trong ca.
- Không phí, chiết khấu, thuế, ngoại tệ hoặc chênh lệch.
- Dùng nhánh ghi trực tiếp vào tài khoản ngân hàng trong bút toán thu giản lược.
- Bằng chứng sao kê được dùng để xác nhận khoản thu, không tạo thêm một posting ngân hàng thứ hai trong ca.
- Không có reversal, returned payment hoặc reset clearing sau đó.
- Tất cả posting/clearing được nêu đều đã thành công.

### 5.2. Trước nhận tiền

Bút toán invoice được tóm tắt theo vai trò:

| Sự kiện | Nợ (VND) | Có (VND) |
|---|---:|---:|
| I1: customer | 12.000.000 | 0 |
| I1: doanh thu | 0 | 12.000.000 |
| I2: customer | 8.000.000 | 0 |
| I2: doanh thu | 0 | 8.000.000 |

Customer còn Nợ 20 triệu. Hai invoice đang mở.

### 5.3. Ghi nhận P1 on account

P1 có khóa V100/1400003103/2026:

| Dòng payment P1 | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Ngân hàng | 20.000.000 | 0 |
| Customer C100 | 0 | 20.000.000 |

Không ghi Có doanh thu thêm 20 triệu. Doanh thu đã được ghi ở invoice; khoản thu xử lý phải thu.

Ngay sau P1:

| Item | Amount có dấu | Trạng thái |
|---|---:|---|
| I1 | +12.000.000 | Open |
| I2 | +8.000.000 | Open |
| P1 on account | −20.000.000 | Open |
| Tổng | 0 | Chưa đủ bằng chứng clearing |

Ở bảng này Nợ dương, Có âm. Tổng 0 chỉ nói số dư thuần của tập. Không đồng nhất nó với trạng thái ba items.

Kết luận tại cuối ngày 10/12:

> Đã hạch toán thu 20 triệu đúng customer C100 bằng P1; hiện là on-account credit chưa phân bổ I1/I2. Số dư customer thuần bằng 0 nhưng các khoản mục của ca vẫn mở.

### 5.4. Phân bổ và clearing ngày 12/12

Từ căn cứ đã xác nhận:

| Item chọn cho C1 | Nợ | Có |
|---|---:|---:|
| I1 | 12.000.000 | 0 |
| I2 | 8.000.000 | 0 |
| P1 đã post | 0 | 20.000.000 |
| Tổng tập clearing | 20.000.000 | 20.000.000 |

C1 có khóa V100/1500003104/2026. Sau xử lý, I1, I2 và P1 được ghi nhận clearing document/date tương ứng theo dữ kiện.

| Chỉ tiêu | Trước C1 | Sau C1 |
|---|---|---|
| Ngân hàng đã tăng từ ca | 20.000.000 | Vẫn 20.000.000 |
| Doanh thu từ invoice | 20.000.000 | Vẫn 20.000.000 |
| Customer thuần | 0 | 0 |
| Open items I1/I2/P1 | Còn mở | Đã cleared theo quan hệ C1 |
| Tiền mới thu chỉ do account clearing C1 | Không áp dụng | 0 |

C1 không tạo thêm một lần Nợ ngân hàng 20 triệu. Nếu ai đó nhập lại P1 để làm invoice biến mất khỏi open list, cần dừng và kiểm tra vì có nguy cơ trùng khoản thu.

### 5.5. Kiểm tra ngược từ invoice

Mở I1 và I2:

1. Xác nhận đúng customer/company code, amount và trạng thái hiện tại.
2. Đọc clearing document C1 và ngày 12/12.
3. Mở danh sách items của C1, xác nhận có P1 cùng đúng I1/I2.
4. Mở P1, đối chiếu dòng ngân hàng và bằng chứng khoản thu.
5. Xác nhận không có reset/reversal/returned payment trong phạm vi.

Đừng chỉ ghi “cleared 12/12”. Cần chỉ ra clearing với payment nào và có đối ứng khác không.

### 5.6. Kiểm tra từ payment

Mở P1 → dữ liệu clearing C1 → thấy I1/I2 → mở từng invoice FI. Nếu cần giải thích nguồn SD, từ FI invoice mở billing/source documents liên quan.

Số tiền 20 triệu đúng tổng 12 + 8, nhưng bằng chứng phân bổ vẫn là căn cứ và quan hệ item đã kiểm tra. Tổng bằng nhau chưa đủ nếu có những invoice khác có thể cộng ra cùng số.

Nếu một nhánh độc lập có invoice Z 20 triệu cùng customer, chọn Z thay I1/I2 cũng có thể cân số học. Khi đó allocation sai dù bút toán cân và customer net có vẻ đúng. Hãy phân biệt “cân” với “đúng hóa đơn theo căn cứ”.

## 6. Thu chưa đủ: so partial payment và residual item

Hai ca dưới đây độc lập với ca 20 triệu. Mỗi ca có invoice 10.000.000 VND, khách trả 6.000.000, không phí, chiết khấu, write-off hoặc chênh lệch khác.

### 6.1. Ca P — Partial payment

Bút toán thu:

| Vai trò | Nợ | Có |
|---|---:|---:|
| Ngân hàng/tiền theo nhánh | 6.000.000 | 0 |
| Customer — partial payment | 0 | 6.000.000 |

Sau post:

| Item | Amount | Trạng thái |
|---|---:|---|
| Invoice gốc | Nợ 10.000.000 | Open |
| Partial payment có tham chiếu invoice | Có 6.000.000 | Open |
| Công nợ thuần | Nợ 4.000.000 | Còn phải xử lý |

Invoice gốc vẫn mang amount 10 triệu; không bị chỉnh xuống 4 triệu. Nếu chỉ mở invoice và thấy open, không được kết luận khách chưa trả gì.

SAP mô tả partial payment giữ invoice gốc mở, tạo payment credit item có invoice reference; payment on account khác ở việc không tham chiếu invoice cụ thể. [SAP Learning — Posting Manual Incoming Payments](https://learning.sap.com/courses/customer-payments-in-receivables-management/posting-manual-incoming-payments_f94d8e0d-e36c-4efe-8779-bdf601c13106).

Cần kiểm tra reference thực tế của partial payment, số tiền và các lần thu trước/sau. Đừng chỉ cộng tất cả credit cùng customer rồi phân bổ tùy ý.

### 6.2. Ca R — Residual item

Nếu xử lý bằng residual item theo quy trình, invoice gốc được clearing và khoản còn lại 4 triệu được giữ thành open item mới có quan hệ tới invoice gốc.

Một cách biểu diễn tác động trong ca giản lược:

| Vai trò trong xử lý residual | Nợ | Có |
|---|---:|---:|
| Ngân hàng/tiền | 6.000.000 | 0 |
| Customer — residual mới | 4.000.000 | 0 |
| Customer — đối ứng xử lý invoice gốc | 0 | 10.000.000 |

Bảng giải thích vai trò và amount; cấu trúc document/item trên màn hình phụ thuộc chức năng. Sau xử lý:

| Đối tượng | Trạng thái và amount cần theo dõi |
|---|---|
| Invoice gốc 10 triệu | Cleared theo nhánh residual |
| Payment 6 triệu | Được xử lý theo quan hệ của ca |
| Residual item | Nợ 4 triệu, open, có reference tới nguồn |
| Customer thuần | Nợ 4 triệu |

Không báo “invoice gốc cleared nên đã thu đủ 10 triệu”. Tiền actual là 6 triệu, nghĩa vụ còn lại đang nằm ở residual item.

SAP Public Edition nêu partial và residual có cùng ảnh hưởng lên balance nhưng khác line items; residual tạo open item mới và cần đọc reason/reference, còn invoice gốc và payment được clearing. [SAP Help — Partial Payments Versus Residual Items](https://help.sap.com/docs/SAP_S4HANA_CLOUD/918bca53037f408f91a2295d04ac16bc/279bad94d6414e05aab0cacf42eb3803.html?locale=en-US).

### 6.3. Cùng net 4 triệu nhưng cách lần theo khác

| Tiêu chí | Partial payment | Residual item |
|---|---|---|
| Invoice gốc | Còn mở | Đã cleared theo nhánh |
| Open items trọng tâm | Invoice 10 và payment credit 6 | Residual debit 4 |
| Amount invoice gốc | Vẫn 10 | Vẫn là chứng từ gốc 10, không phải invoice bị đổi thành 4 |
| Tiền thu | 6 | 6 |
| Cần kiểm tra | Payment reference và các khoản mở liên quan | Residual reference, reason, terms và trạng thái khoản mới |

Ảnh hưởng tới dunning, tuổi nợ, payment terms của khoản mới hoặc dispute có thể khác theo thiết lập. Không chọn một nhánh chỉ vì muốn danh sách invoice “gọn” hơn.

### 6.4. Reason code và tolerance không phải phép hợp thức hóa sai phân bổ

Nếu khách trả thiếu do tranh chấp giá, cash discount hoặc phí, phải xác định đúng lý do. Reason code mô tả và có thể điều khiển cách xử lý chênh lệch; một số thiết lập có thể charge off chứ không giữ residual trên customer.

SAP mô tả tolerance của người dùng/customer và cách xử lý khác biệt, gồm partial, residual hoặc difference posting. Kiểm tra cấu hình và account movements, không mặc định phần thiếu luôn được đưa sang tài khoản chi phí. [SAP Learning — Managing Payment Differences](https://learning.sap.com/courses/customizing-core-settings-in-financial-accounting-in-sap-s4hana/managing-payment-differences).

Ví dụ độc lập có cash discount được chấp nhận: invoice 10 triệu, tiền thu 9,8 triệu và discount hợp lệ 0,2 triệu. Bộ đối ứng có thể gồm Nợ tiền 9,8 + Nợ discount 0,2/Có customer 10. Invoice được cleared nhưng tiền thu không phải 10 triệu. Cần chứng minh discount phù hợp terms/tolerance; không tự chọn discount để làm balance bằng 0.

## 7. Phân biệt customer clearing với bank clearing

### 7.1. Nhánh ngân hàng hai bước

Ca chính ở phần 5 ghi trực tiếp ngân hàng. Với nhánh dùng bank subaccount, có thể có hai lớp posting. Ví dụ độc lập thu 20 triệu, không phí, đã xác nhận theo quy trình ngân hàng:

| Lớp trong nhánh giản lược | Nợ | Có |
|---|---|---|
| Ghi nhận tiền từ sao kê | Ngân hàng chính 20 triệu | Incoming bank clearing 20 triệu |
| Xử lý customer/clearing invoice | Incoming bank clearing 20 triệu | Customer 20 triệu |

Khi cả hai lớp đã hoàn tất, incoming bank clearing thuần 0, ngân hàng chính tăng 20 và phải thu được xử lý theo invoice được chọn.

SAP mô tả incoming payment files có thể tạo hai bước: bank account với bank subaccount, rồi bank subaccount với customer account; các lỗi hoặc khoản chưa ghép cần post-processing. [SAP Learning — Processing Automatic Payments, Receivables Management](https://learning.sap.com/courses/customer-payments-in-receivables-management/processing-automatic-payments_c1f55720-ca93-4b92-9b71-ccf74bfb53ba).

Không áp thứ tự hoặc số tài khoản trong bảng như cấu hình duy nhất. Mở từng document để biết bước nào đã post, thay vì nhìn một nhãn “processed” rồi coi cả ngân hàng và customer đều xong.

### 7.2. Tiền đã ghi ngân hàng nhưng customer invoice còn mở

Nếu mới có lớp ngân hàng, phần customer chưa được xác định/clearing, tình trạng có thể là ngân hàng đã ghi tiền trong phạm vi sao kê nhưng invoice vẫn open và bank clearing còn số dư chờ xử lý.

Việc cần làm là tìm bank statement item, posting documents và phần chưa match. Không nhập lại một payment trực tiếp vào ngân hàng nếu tiền đã được post ở bước trước.

Tài liệu SAP về automatic bank statement processing phân biệt import, tìm matching open items và posting/clearing; các item chưa xử lý cần reprocess. [SAP Help — Overview on Automatic Bank Statement Processing](https://help.sap.com/docs/SAP_S4HANA_CLOUD/918bca53037f408f91a2295d04ac16bc/9929e3049c88402a8d56e437a3967e38.html).

### 7.3. Customer invoice cleared nhưng cần kiểm tra bước ngân hàng

Một payment posting qua tài khoản trung gian có thể đã làm customer invoice cleared, trong khi tài khoản trung gian còn chờ đối chiếu. Khi đó phải nói rõ phạm vi đã xác minh tới đâu.

Nếu sau đó có returned/reversed payment hoặc reset, trạng thái có thể thay đổi. Không dùng ảnh chụp trước đó như kết luận bất biến.

### 7.4. Tự động match vẫn cần có thể giải thích

Processing rules hoặc công cụ hỗ trợ matching có thể đề xuất, post hoặc đưa khoản vào trạng thái cần xử lý tùy cấu hình. Kiểm tra rule/log, document được tạo và invoice được chọn.

SAP mô tả processing rule có các hành vi khác nhau, kể cả post on account hoặc để Not Completed khi không tìm được items. Không suy “đã có rule” thành “đã clearing đúng invoice”. [SAP Help — How to Create Processing Rules](https://help.sap.com/docs/SAP_S4HANA_CLOUD/918bca53037f408f91a2295d04ac16bc/4865ed7d26304aa1b011db7a52131bea.html).

Bài không yêu cầu sửa rule. Nếu phát hiện phân bổ lặp sai theo một mẫu, thu thập evidence và phối hợp người phụ trách để tái hiện, chỉnh và kiểm thử trong phạm vi được phép.

## 8. Quy trình kiểm chứng từ hóa đơn và từ khoản thu

### Bước 1 — Ghi phạm vi câu hỏi

Xác định hệ thống/tenant, company code, customer/payer, tiền tệ và mốc cần trả lời. Câu hỏi có thể là “ngân hàng đã nhận chưa”, “FI đã ghi thu chưa” hoặc “invoice nào đã được clearing”. Không coi ba câu đó tương đương.

Nếu customer có nhiều tài khoản hoặc người chuyển tiền khác payer, cần căn cứ xác định đúng account. Không chuyển tiền sang một customer khác chỉ vì account đó có invoice bằng đúng số thu.

### Bước 2 — Xác nhận invoice actual và nguồn

Mở FI invoice/customer item, ghi đủ khóa, amount/currency và trạng thái. Nếu bắt đầu từ billing SD, lần theo accounting document; một billing number không thay thế FI document number.

Kiểm tra invoice còn mở, đã reversal hoặc đã có credit/residual/partial liên quan chưa. Một invoice chưa post actual không được đưa vào phép tính open receivable như invoice đã ghi sổ.

### Bước 3 — Xác nhận khoản thu đã được hạch toán một lần

Từ bank statement, payment document hoặc reference được cung cấp, mở FI actual. Đọc ngày post, customer hoặc G/L đang ghi đối ứng, amount/currency và bank/bank clearing.

Tra cứu lần nhập trước trước khi đề xuất tạo mới. Cùng giao dịch ngân hàng có thể đã có một bank posting nhưng chưa có customer allocation. Nếu post thêm vào bank để “giúp clearing”, có thể ghi thu trùng.

### Bước 4 — Lấy đầy đủ các open items liên quan

Trong Manage Customer Line Items hoặc chức năng tương ứng, chọn đúng company code/customer và mốc. Xem normal items; thêm special G/L khi thực sự thuộc phạm vi. Dùng All Items khi cần kiểm tra cả khoản đã cleared, thay vì chỉ nhìn danh sách open hiện tại.

Ứng dụng Manage Customer Line Items hỗ trợ xem và quản lý customer line items, tùy biến trường hiển thị và truy cập các dữ liệu liên quan. Giá trị của báo cáo phụ thuộc bộ lọc và các cột được chọn. [SAP Help — Manage Customer Line Items, Public Edition 2602](https://help.sap.com/docs/SAP_S4HANA_CLOUD/ee9ee0ca4c3942068ea584d2f929b5b1/37e57e54279c2457e10000000a44176d.html?locale=en-US&state=PRODUCTION&version=2602.00).

Các cột hữu ích gồm FI document/year/item, posting date, amount/currency, invoice reference, clearing document/date, payment/dunning-related information khi cần và item type.

### Bước 5 — Đối chiếu dự kiến phân bổ với căn cứ

Lập bảng invoice/credit/payment được chọn, amount có dấu và phần còn lại. Nếu có nhiều invoice cùng số tiền hoặc không có reference rõ, tổng cân chưa đủ để chọn.

Trong ca đơn giản, phép kiểm tra có thể viết:

```text
Invoice Nợ được chọn
− credit memo/credit đối ứng được dùng
− khoản thu đã post được dùng
− khoản thu mới được xác nhận
− điều chỉnh được chấp nhận theo quy trình
= số còn phải xử lý
```

Chỉ đưa một khoản thu vào cột “đã post” hoặc “mới”, không đưa vào cả hai. Các điều chỉnh cần có đúng bản chất và tài khoản, không chỉ là số để làm phần còn lại bằng 0.

### Bước 6 — Kiểm tra lựa chọn trước Post hoặc kết quả nếu đã post

Nếu đang làm bài thực hành được phép nhập, kiểm tra Items to Be Cleared, số tiền phân bổ, difference và nhánh partial/residual/on-account. Simulate để đọc account movements, rồi chỉ thực hiện Post theo quyền của môi trường.

Nếu đang kiểm tra chứng từ hiện hữu, không nhập lại: mở kết quả actual và đối chiếu những item đã được chọn.

Zero balance trên màn hình là điều kiện số học hữu ích, chưa xác nhận đúng invoice. Một tập chọn nhầm invoice vẫn có thể cân.

### Bước 7 — Đọc lại clearing data trên từng item

Sau xử lý, kiểm tra:

- Invoice nào đã cleared và invoice nào còn open.
- Payment được dùng một lần hay còn phần on account.
- Clearing document/date của các item trong cùng nhóm có phù hợp.
- Residual item mới hoặc difference posting có đúng amount/reference/reason.
- Có reset, reversal hoặc sự kiện ngân hàng tiếp theo làm thay đổi kết quả không.

Đừng chỉ lưu success message. Cần bằng chứng có thể mở lại bằng khóa FI và item.

### Bước 8 — Kiểm tra cách hiển thị invoice reference

Một số tùy chọn có thể trình bày partial payment hoặc credit memo cùng invoice thay vì hiện riêng trong open item processing. SAP mô tả tùy chọn Use Invoice Ref. trong Edit Options for Journal Entries ảnh hưởng cách các invoice-based items được hiển thị/chọn. [SAP Help — Edit Options for Journal Entries](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0fa84c9d9c634132b7c4abb9ffdd8f06/5a06325798d8682be10000000a441470.html).

Vì vậy số dòng nhìn thấy trên màn hình không luôn bằng số chứng từ actual. Khi cần, mở chi tiết item và related documents; không dùng một dòng gộp để kết luận đã mất partial payment.

### Bước 9 — Xác nhận bước ngân hàng riêng

Nếu dùng bank clearing, mở các dòng trung gian và chứng từ sao kê liên quan. Nếu dùng direct bank posting như ca chính, bảo đảm bằng chứng ngân hàng được nối đúng với payment và không có lần post thứ hai của cùng khoản.

Với EBS/lockbox, xem posting status, documents và log của từng item. Tài liệu SAP J59 mô tả reprocess các bank statement items chưa được clearing tự động, với việc chọn đúng invoice và kiểm tra balance trước Post. [SAP Help — Reprocess Bank Statement Items, J59 Public Edition](https://help.sap.com/docs/s4hana-cloud-best-practices/accounts-receivable-j59-no/reprocess-bank-statement-items?locale=en-US&state=PRODUCTION&version=2608).

Upload file thành công hoặc dòng xuất hiện trong worklist không tự chứng minh mọi lớp posting đã hoàn tất.

### Bước 10 — Kết luận riêng amount, allocation và status

Mẫu:

```text
Customer/company code và mốc chốt:
Khoản thu: amount/currency, payment FI, bằng chứng ngân hàng:
Phân bổ: invoice/credit/payment items và amount:
Clearing: document/date và items đã cleared:
Còn mở: invoice/residual/on-account/special G/L nếu có:
Bank clearing: đã xử lý/chưa xác minh:
Giới hạn hoặc chênh lệch cần làm rõ:
```

Đầu ra tốt có thể chỉ ra “tiền đã thu đủ nhưng chưa clearing đúng” hoặc “invoice gốc đã cleared nhưng residual còn 4 triệu”, thay vì một kết luận chung không giải thích được.

## 9. Các điểm vào và giới hạn nền tảng

| Mục tiêu | SAP Fiori theo phạm vi được cấp | SAP GUI ở hệ thống hỗ trợ |
|---|---|---|
| Xem customer open/cleared items | Manage Customer Line Items | FBL5N |
| Xem FI và quan hệ nguồn | Manage/Display Journal Entries | FB03 |
| Post khoản thu mới và clearing nếu phù hợp | Post Incoming Payments | F-28 |
| Clearing các khoản đã tồn tại | Clear Incoming Payments – Manual Clearing | F-32 hoặc chức năng account clearing phù hợp |
| Xem/xử lý sao kê | Manage Bank Statements, Reprocess Bank Statement Items | Chức năng bank statement của hệ thống |
| Kiểm tra reset/đảo | Reset Cleared Items và journal/source documents | Chức năng reset/reversal được cấp quyền |

SAP Best Practices J59 phân biệt incoming payment, manual clearing, bank statement reprocessing và reset/reverse thành những bước riêng. Các tên/ID trong từng country scope phải được đối chiếu với release triển khai. [SAP Help — Accounts Receivable J59: Overview Table, Public Edition 2608](https://help.sap.com/docs/s4hana-cloud-best-practices/accounts-receivable-j59-mx/overview-table?locale=en-US&state=PRODUCTION&version=2608).

Không dùng Post Incoming Payments để ghi thu mới nếu vấn đề chỉ là phân bổ lại payment đã có. Chọn nghiệp vụ theo trạng thái nguồn và chứng từ thực tế, không theo tile đang dễ tìm nhất.

## 10. Những tình huống cần đọc thêm trước khi báo lỗi

### 10.1. Open tại key date dù đã có clearing document

Invoice post ngày 28/11, clearing ngày 05/12. Khi báo cáo “Open on Key Date = 30/11”, invoice có thể vẫn nằm trong tập open ở mốc đó dù cột clearing document đã hiển thị giá trị cập nhật sau này.

SAP xác nhận đây là hành vi theo key date của Manage Customer/Supplier Line Items. [SAP Support — KBA 3169351](https://userapps.support.sap.com/sap/support/knowledge/en/3169351).

Ghi cả key date và clearing date. Không thu lại tiền hoặc reset clearing chỉ vì report lịch sử vẫn hiển thị invoice.

### 10.2. Dunning không phù hợp dù customer net bằng 0

Có thể invoice chưa được clearing với on-account credit, partial payment chưa được phản ánh theo cách mong đợi hoặc đang xem sai mốc. Kiểm tra invoice reference, open item structure và quy trình dunning liên quan.

Số dư 0 không tự ghép invoice với payment. Cần giải quyết quan hệ items theo căn cứ, không chỉ chỉnh dunning text để bỏ qua vấn đề phân bổ.

### 10.3. Thu thừa

Nếu invoice 10 triệu và khoản thu 12 triệu, không tự ghi doanh thu thêm 2 triệu hoặc tự giảm invoice khác không có căn cứ. Phải giữ rõ phần chưa phân bổ/credit còn lại hoặc xử lý theo nhánh được chấp nhận.

Phần dư có thể liên quan invoice khác, ứng trước, nhầm chuyển tiền hoặc yêu cầu hoàn. Bài chỉ yêu cầu nhận diện phần dư và chứng từ, không tự quyết định bản chất khi chưa có dữ kiện.

### 10.4. Phí, chiết khấu, withholding tax và ngoại tệ

Số ngân hàng ghi tăng có thể khác số invoice được xử lý vì phí, chiết khấu, tax withholding hoặc tỷ giá. Cần tách tiền actual, amount được áp dụng cho AR và dòng chênh lệch.

Không viết “thiếu 100.000 là phí” chỉ vì có chênh 100.000. Mở nguồn và account movements, xác nhận lý do và kiểm soát tương ứng.

Tài liệu SAP ERP về Payment Differences mô tả cách xử lý trong/ngoài tolerance, gồm cash discount/difference posting hoặc partial/residual. Không áp một cách xử lý chung cho mọi khoản thiếu. [SAP Help — Payment Differences, SAP ERP](https://help.sap.com/docs/SAP_ERP_SPV/17ec785ed2294431b933daf9a926af80/c2e9d353ca9f4408e10000000a174cb4.html).

### 10.5. Chọn nhầm invoice: reset khác với đảo tiền

Nếu tiền thật đã nhận nhưng clearing nhầm invoice, vấn đề có thể là quan hệ phân bổ. Nếu chính payment posting sai hoặc không có tiền tương ứng, có thể cần cả reset và reversal theo quy trình.

SAP mô tả reset clearing làm các item mở lại để phân bổ đúng; reset and reverse còn tạo reversing entry. Không coi hai lựa chọn là tương đương. [SAP Help — Clearing Process](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/3cb1182b4a184bdd93f8d62e3f1f0741/a21af993466648b994144cdd15ab1a39.html).

Trước khi thực hiện, kiểm tra toàn bộ tập items của clearing vì một clearing có thể chứa nhiều invoice. Không reset chỉ một quan sát mà chưa biết các invoice khác bị ảnh hưởng.

SAP có ví dụ khách khiếu nại dunning vì payment bị phân bổ nhầm, rồi dùng Reset Cleared Items để mở lại các items liên quan. Đây là mô tả cơ chế; thao tác thực tế cần đúng quyền và quy trình. [SAP Help — How to Reset Cleared Items, Public Edition](https://help.sap.com/docs/SAP_S4HANA_CLOUD/918bca53037f408f91a2295d04ac16bc/a84c719bc5a74b3fa3ecbe1cc47157da.html?locale=en-).

### 10.6. Sai ở bước sao kê

Nếu lỗi thuộc posting của bank statement item, cần xem document/log và cách xử lý của nguồn sao kê. Không mặc định đảo một FI document bất kỳ là đã xử lý hết source status.

SAP mô tả chức năng reverse posting từ bank/lockbox reprocessing, trong đó cần kiểm tra journal entry nào đã được đảo và log kết quả. Bài này dừng ở nhận diện nguồn và bằng chứng, không thực hiện reversal. [SAP Help — How to Reverse Postings, SAP S/4HANA on-premise](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/3cb1182b4a184bdd93f8d62e3f1f0741/3ff6a66d6a144e6681749731178646d7.html).

## 11. Bảng chẩn đoán nhanh

| Quan sát | Kiểm tra ưu tiên |
|---|---|
| Có sao kê nhưng invoice còn open | Customer posting đã có chưa, có on-account/partial/residual không? |
| Có payment FI nhưng không tìm thấy khi clearing | Đúng customer/company code/year/item type và mốc chưa; payment đã clearing ở đâu khác chưa? |
| Customer net 0 nhưng còn invoice open | Các credit/payment có được ghép bằng clearing data chưa? |
| Invoice gốc cleared nhưng vẫn có nợ | Có residual item, debit mới hoặc returned/reset không? |
| Hai invoice có cùng amount | Dùng reference/remittance và item keys, không chọn theo amount đơn lẻ |
| Balance trên màn hình 0 nhưng phân bổ nghi sai | Mở danh sách selected items và căn cứ, không dừng ở số học |
| Payment credit không hiện riêng | Kiểm tra tùy chọn invoice reference/grouping và mở chi tiết |
| Clearing amount khác tiền thu | Kiểm tra credit, discount, phí, tax, tỷ giá và difference postings |
| Report open dù có clearing number | So key date với clearing date |
| Ngân hàng bị ghi tăng hai lần | Đối chiếu cùng transaction với manual payment và bank statement postings |
| Automatic matching sai lặp lại | Thu thập rule/log, account identification, reference và document được tạo |
| Không mở được chứng từ | Kiểm tra đủ khóa, môi trường và quyền trước khi kết luận mất dữ liệu |

Không post thêm tiền, chọn reason code hoặc write-off chỉ để làm hết số dư khi nguyên nhân chưa được xác định.

## 12. Bài tập độc lập

### 12.1. Dữ kiện

Ca này độc lập với mọi ví dụ phía trên. Company code V200, customer C200, VND. Không số dư đầu kỳ, thuế, phí, discount, ngoại tệ, down payment, residual hoặc reversal.

Các invoice và credit memo đều đã post:

| Mã | FI document | Dòng customer | Trạng thái trước phân bổ |
|---|---|---:|---|
| I-A | V200/1800004101/2026 | Nợ 9.000.000 | Open |
| I-B | V200/1800004102/2026 | Nợ 6.000.000 | Open |
| I-C | V200/1800004103/2026 | Nợ 5.000.000 | Open |
| CM-B | V200/1600004104/2026 | Có 1.000.000 | Open |

CM-B là credit memo giảm invoice I-B, có căn cứ và nguồn phù hợp. Các invoice đối ứng doanh thu; CM-B ghi giảm doanh thu trong ca giản lược.

Ngày 10/12, khoản tiền 14.000.000 đã được xác nhận bằng bằng chứng ngân hàng và post on account:

```text
Payment P1: V200/1400004105/2026, posted
Nợ ngân hàng 14.000.000
Có customer C200 14.000.000
P1 còn open, chưa phân bổ invoice.
```

Nhánh của bài ghi trực tiếp ngân hàng, không có một posting sao kê thứ hai.

Ngày 12/12, căn cứ đã xác nhận: tiền dùng cho I-A và I-B, đồng thời dùng CM-B phù hợp. Clearing K1 V200/1500004106/2026 được thực hiện đúng cho I-A, I-B, CM-B và P1. I-C không thuộc phân bổ. Sau đó không có sự kiện khác.

Yêu cầu:

1. Trước K1, customer có số dư thuần bao nhiêu? Những item nào vẫn open?
2. Vì sao 14 triệu phù hợp với I-A/I-B và CM-B, dù hai invoice cộng 15 triệu?
3. Sau K1, invoice nào phải còn open? Tính customer net, ngân hàng và doanh thu thuần của ca.
4. K1 có làm ngân hàng tăng thêm 14 triệu không?
5. Cần bằng chứng nào để nói đã clearing đúng thay vì chỉ “net còn 5 triệu”?
6. Nếu report chạy ngày 13/12 với Open on Key Date = 11/12, có thể thấy I-A/I-B trong tập open không? Vì sao?
7. Nếu người kiểm tra chọn nhầm I-C vì đang muốn làm hết open items, có phù hợp căn cứ đã cho không?
8. Một người chỉ mở I-B, thấy cleared rồi nói “đã thu tiền cho I-B đủ 6 triệu”. Câu đó cần sửa thế nào?
9. Có đủ căn cứ để tạo thêm một payment 14 triệu không?

Tình huống phụ độc lập: invoice 8 triệu, khách trả 3 triệu. So hai nhánh partial và residual về số dư còn lại, open items và số tiền actual.

### 12.2. Phần tự đối chiếu

**Câu 1.** Trước K1, net = 9 + 6 + 5 − 1 − 14 = Nợ 5 triệu. Theo dữ kiện, I-A, I-B, I-C, CM-B và P1 đều còn open. Net 5 triệu không cho biết item nào đã được xử lý.

**Câu 2.** 9 + 6 − 1 = 14 triệu. CM-B giảm nghĩa vụ của nhóm được chọn, nên không thiếu 1 triệu tiền thu trong ca. Không dùng CM-B cho một invoice khác khi căn cứ đã gắn nó với I-B.

**Câu 3.** Sau K1, I-A/I-B/CM-B/P1 đã cleared theo dữ kiện. I-C còn open Nợ 5 triệu.

| Vai trò | Kết quả phần phát sinh |
|---|---:|
| Customer thuần | Nợ 5.000.000 |
| Ngân hàng | Nợ 14.000.000 |
| Doanh thu thuần | Có 19.000.000 |

Doanh thu 9 + 6 + 5 − 1 = 19 triệu; tiền 14 + phải thu còn 5 = 19 triệu. Đây là kiểm tra số học theo giả định, không thay bằng chứng clearing.

**Câu 4.** Không. P1 đã ghi thu 14 triệu. K1 là account clearing của các khoản đã tồn tại trong ca, không có tiền mới.

**Câu 5.** Mở clearing K1, danh sách items đúng I-A/I-B/CM-B/P1 và clearing document/date của từng item; đối chiếu P1 với chứng từ ngân hàng và căn cứ phân bổ. Xác nhận I-C không bị chọn và không có residual/difference ngoài dữ kiện.

**Câu 6.** Có thể. Ngày 11/12 trước clearing 12/12; các khoản còn open ở mốc lịch sử đó. Cột clearing có thể đã hiển thị giá trị sau này, cần đọc cả key date lẫn clearing date.

**Câu 7.** Không phù hợp. Mục tiêu là phân bổ đúng theo căn cứ, không phải làm mọi open items biến mất. I-C vẫn là khoản phải thu riêng chưa được payment này xử lý.

**Câu 8.** Nên nói I-B 6 triệu đã được xử lý trong tập clearing có cả payment và credit memo 1 triệu cùng I-A. Không thể từ trạng thái I-B cleared riêng lẻ khẳng định toàn bộ 6 triệu được thu bằng tiền; tổng nhóm thu tiền là 14 triệu và credit memo là 1 triệu.

**Câu 9.** Không. P1 đã posted và đã được clearing đúng. Tạo thêm cùng payment có thể ghi trùng tiền và credit customer. Muốn phân tích tiếp, mở chứng từ hiện hữu.

**Tình huống phụ.** Cả hai nhánh có phải thu thuần 5 triệu và tiền actual 3 triệu. Partial giữ invoice Nợ 8 và payment Có 3 mở; residual xử lý invoice gốc/payment và tạo khoản Nợ 5 mới còn mở. Truy theo đúng item/reference, không kết luận bằng trạng thái invoice gốc riêng lẻ.

### 12.3. Tự viết kết luận

Viết tối đa bốn câu cho ca chính của bài tập, gồm amount thu, allocation, clearing và phần còn mở.

Gợi ý:

> Tại sau ngày 12/12, P1 V200/1400004105/2026 ghi thu 14 triệu và được K1 V200/1500004106/2026 dùng để xử lý I-A 9 triệu, I-B 6 triệu cùng CM-B 1 triệu. Các item trong nhóm có clearing date 12/12; K1 không tạo thêm thu tiền. I-C còn open 5 triệu, customer net Nợ 5 triệu. Dữ kiện xác nhận khoản thu ngân hàng theo nhánh trực tiếp, không có posting sao kê bổ sung hoặc reversal.

## 13. Danh sách kiểm tra trước khi chốt

- Đã phân biệt tiền ngân hàng, payment FI, allocation và clearing.
- Đã dùng đủ customer/company code/document/year/item.
- Đã đối chiếu amount/currency và các ngày liên quan.
- Đã xác nhận khoản thu không bị post hai lần.
- Đã chọn đúng invoice/credit/payment theo căn cứ.
- Đã giải thích difference và nhánh partial/residual/on account.
- Đã đọc clearing document/date và khoản còn mở sau xử lý.
- Đã so key date với clearing date khi xem báo cáo lịch sử.
- Đã tách customer clearing khỏi bank clearing.
- Đã ghi rõ phần chưa xác minh và tác động của reset/reversal nếu có.

Kiểm chứng thu tiền hoàn chỉnh cần trả lời: **đã ghi nhận bao nhiêu, vào account nào, cho những hóa đơn nào, clearing bằng chứng từ nào và còn gì chưa được xử lý**. Khi giữ các câu hỏi đó riêng nhưng nối bằng khóa chứng từ, số dư và trạng thái công nợ sẽ có thể giải thích lại được.
