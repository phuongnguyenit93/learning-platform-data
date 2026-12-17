# Ánh xạ sao kê với quy tắc hạch toán hoặc clearing theo giải pháp sử dụng

## 1. Mục tiêu và phạm vi

Một dòng sao kê cho biết tiền đã tăng hoặc giảm tại ngân hàng. Để biến thông tin đó thành kết quả kế toán đúng, người triển khai SAP Functional phải giải thích được ba việc: dòng này thuộc loại nghiệp vụ nào, phải ghi vào tài khoản nào và phải đối trừ với khoản mục nào đã có trong hệ thống.

Sau bài học, người học cần có khả năng:

- Tách ánh xạ định dạng tệp khỏi ánh xạ nghiệp vụ và xác định open item.
- Lập đặc tả từ mã giao dịch ngân hàng đến posting rule hoặc processing rule phù hợp với hệ thống đang dùng.
- Dự đoán bút toán của khoản thu, khoản chi đã có payment, phí ngân hàng và khoản chưa đủ thông tin.
- Kiểm chứng riêng số dư ngân hàng, tài khoản trung gian và tình trạng công nợ.
- Điều tra dòng chưa hoàn thành, dòng ghi on-account hoặc dòng có nguy cơ bị xử lý lặp mà không tạo thêm một lần biến động ngân hàng.

Bài thuộc phạm vi SAP Functional: cấu hình và kiểm chứng quy trình, đối chiếu dữ liệu chủ, chứng từ và bút toán giữa Bank Accounting, G/L, AR và AP. Các ví dụ đều là dữ liệu giả định dùng cho học tập. Mã công ty, tên tài khoản, mã quy tắc và tham chiếu trong bài không phải nội dung cấu hình chuẩn do SAP cung cấp.

Trước khi áp dụng, ghi rõ sản phẩm và release: SAP ERP hay SAP S/4HANA; Public Edition, Private Edition hay on-premise; kênh nhận sao kê và chức năng đã triển khai. Tên trường, quyền truy cập, ứng dụng và đường xử lý cần được kiểm tra trên hệ thống đích. Đừng suy rằng mọi hệ thống đều có cùng màn hình cấu hình hoặc cùng cơ chế tự động hóa.

## 2. Sáu lớp cần phân biệt

Hãy xem một dòng sao kê đi qua chuỗi sau:

```text
Dữ liệu ngân hàng
    ↓ đọc đúng trường, số tiền, dấu, ngày, tham chiếu
Dòng sao kê nội bộ
    ↓ nhận dạng loại giao dịch và phạm vi áp dụng
Quy tắc xử lý nghiệp vụ
    ↓ xác định tài khoản và đối tượng cần hạch toán
Ứng viên open item
    ↓ kiểm tra đủ căn cứ để chọn và xử lý chênh lệch
Chứng từ hạch toán / chứng từ clearing
    ↓ đối chiếu số dư, khoản mục và nhật ký xử lý
Bằng chứng hoàn thành hoặc danh sách ngoại lệ
```

| Lớp | Câu hỏi cần trả lời | Ví dụ kết quả |
| --- | --- | --- |
| Đọc và ánh xạ định dạng | Trường nào là số tiền, đồng tiền, chiều thu/chi, mã giao dịch và tham chiếu? | Đọc đúng khoản thu 18.000.000 VND, không mất chuỗi `INV-A08` |
| Phân loại nghiệp vụ | Đây là thu khách, chi thanh toán, phí, lãi hay loại khác? | Mã ngoài `CR-CUST` được nhận dạng là khoản thu khách trong ca học |
| Định tuyến quy tắc | Cơ chế nào chịu trách nhiệm xử lý dòng này? | Posting rule cấu hình hoặc processing rule theo giải pháp đã chọn |
| Xác định tài khoản | Tài khoản ngân hàng, trung gian, chi phí hoặc subledger nào được dùng? | `BANK`, `CL-IN`, customer A |
| Tìm khoản mục | Đã xác định đúng hóa đơn/payment/open item chưa? | Hóa đơn `INV-A08` của customer A |
| Ghi sổ và clearing | Đã tạo bút toán nào, đối trừ khoản nào, còn phần nào chưa xong? | Ngân hàng tăng; hóa đơn A được clear; khoản thu chưa rõ vẫn chờ xử lý |

SAP cung cấp ứng dụng Map Format Data for Incoming Files from Banks để xác định cách đọc, chuyển đổi dữ liệu ngân hàng và đưa vào cấu trúc nội bộ. Đây là lớp ánh xạ dữ liệu đầu vào; không nên coi một format mapping là toàn bộ thiết kế tài khoản và clearing. [SAP Help — Map Format Data for Incoming Files from Banks](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/379303491ae241878f7477c87008dfcf/77561a6a52e44483a8327d68a7ac0ceb.html)

Ví dụ, tệp đã được nhập thành công nhưng mã ngoài của phí chưa có đường xử lý phù hợp: lỗi nằm sau bước đọc tệp. Ngược lại, một quy tắc phí có tài khoản đúng vẫn không cứu được trường hợp dấu tiền hoặc dấu thập phân bị đọc sai ngay từ đầu.

## 3. Chọn đúng cơ chế theo giải pháp sử dụng

### 3.1. Nhánh posting rule của Electronic Bank Statement

Trong nhánh cấu hình EBS, người phân tích cần lần theo loại giao dịch, external transaction, quy tắc hạch toán, account symbol và cách xác định tài khoản cụ thể. Interpretation algorithm tham gia khi cần đọc thông tin sao kê để tìm khoản mục.

Posting rule mô tả cách ghi Nợ/Có và có thực hiện clearing hay không. Cấu trúc có thể bao gồm posting area, account symbol, posting type và posting key. SAP hiện khuyến nghị processing rule như giải pháp kế tiếp, nhưng tài liệu vẫn mô tả nhánh posting rule; hệ thống đang vận hành cần được kiểm tra theo thiết kế thực tế. [SAP Help — Posting Rules](https://help.sap.com/docs/PRODUCT_ID/3cb1182b4a184bdd93f8d62e3f1f0741/1b16bc98571c435792da966b4e3692b5.html)

Không lấy tên mã làm bằng chứng về hành vi. Một posting rule được đặt tên “Thu khách” vẫn có thể được cấu hình chỉ ghi vào G/L, hoặc có cơ chế on-account khi chưa tìm được hóa đơn. Hãy đọc cấu hình và chứng từ kết quả.

Ở on-premise, SAP liệt kê các nhóm cấu hình như global settings, parameter sets, processing instructions và payment clearing groups trong vùng Electronic Bank Statement của IMG. Dùng đường cấu hình phù hợp với release thay vì mặc định một transaction code áp dụng ở mọi edition. [SAP Help — Configuration for Bank Statement Processing, on-premise](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/3cb1182b4a184bdd93f8d62e3f1f0741/828a6a386d0342319c64d22e24c62518.html)

### 3.2. Nhánh processing rule

Manage Processing Rules – For Bank Statements, app F3555, cho phép quản lý điều kiện và hành động cho nghiệp vụ G/L, AP/AR; có các khả năng chia sẻ, tự động hóa và chuyển quy tắc giữa hệ thống. Quyền tự động hóa và chia sẻ được kiểm soát theo company code. Một quy tắc đã chia sẻ chưa tự chứng minh rằng nó đang chạy tự động. [SAP Help — Manage Processing Rules – For Bank Statements](https://help.sap.com/docs/r/918bca53037f408f91a2295d04ac16bc/LATEST/en-US/d6fe6526b26f46e59d9d1dd0f7427fe3.html)

Trong nhánh này, đặc tả nghiệp vụ vẫn phải xác định rõ:

- Điều kiện nào làm dòng đủ tiêu chuẩn áp dụng quy tắc?
- Hành động nhằm ghi G/L, ghi AP/AR, tìm open item để clear hay để người xử lý tiếp?
- Nếu không tìm được đích, cho phép ghi on-account ở đâu hay giữ ngoại lệ?
- Khi nào quy tắc được gọi thủ công và khi nào được tự động áp dụng?
- Dòng đã được người khác chỉnh hoặc xử lý một phần sẽ được bảo vệ, tiếp tục hay chọn lại theo cơ chế nào?

SAP mô tả riêng các configuration activity cho Public Edition, trong đó có global settings và format mapping. Vì vậy, không nên viết hướng dẫn cho Public Edition bằng cách giả định mọi thao tác đều đi qua cùng màn hình IMG của on-premise. [SAP Help — Configuration for Bank Statement Processing, Public Edition](https://help.sap.com/docs/SAP_S4HANA_CLOUD/918bca53037f408f91a2295d04ac16bc/828a6a386d0342319c64d22e24c62518.html)

### 3.3. Phiếu xác định đường xử lý

Trước khi sửa bất kỳ quy tắc nào, hoàn thành phiếu sau bằng dữ liệu quan sát trên sandbox:

| Thông tin | Nội dung cần ghi |
| --- | --- |
| Sản phẩm và release | Giá trị đang dùng, không ghi chung “SAP” |
| Company code / house bank / bank account | Định danh chính xác của ca thử |
| Kênh nhập | Tệp điện tử, API, kết nối ngân hàng hay nhập thủ công |
| Định dạng và mapping | Tên, phiên bản, trạng thái có hiệu lực |
| Cơ chế nghiệp vụ | Posting rule, processing rule hoặc đường phối hợp được triển khai |
| Quy tắc áp dụng | ID và điều kiện thực tế, không chỉ mô tả |
| Phương án hạch toán | Một bước, hai bước hoặc đường xử lý khác đã được xác nhận |
| Đối tượng clearing | Hóa đơn AR/AP, payment, khoản mục G/L hay không có clearing |
| Xử lý thất bại | Không ghi, ghi trung gian, on-account hoặc chuyển xử lý thủ công |
| Bằng chứng | Log, chứng từ, open item và thời điểm kiểm tra |

Nếu có nhiều cơ chế cùng hiện diện, không tự đặt một thứ tự ưu tiên phổ quát. Dùng cấu hình, tài liệu đúng release và log của dòng thử để xác nhận cơ chế nào thực sự đã thực thi. Hai quy tắc có mô tả giống nhau không phải bằng chứng chúng có cùng phạm vi hay cùng thứ tự chạy.

## 4. Kiểm tra dữ liệu trước khi ánh xạ nghiệp vụ

Một hợp đồng dữ liệu cho sao kê cần nêu ít nhất các nhóm sau:

| Nhóm dữ liệu | Kiểm tra đầu vào | Rủi ro nếu bỏ qua |
| --- | --- | --- |
| Ngân hàng và tài khoản | Đúng account, company code, đồng tiền; không ghép nhầm tài khoản khác | Ghi đúng kiểu nghiệp vụ nhưng sai sổ ngân hàng |
| Nhận diện sao kê | Số sao kê, ngày, nguồn/kênh, thông tin trang nếu có | Nhập lặp hoặc thiếu một phần sao kê |
| Số tiền và chiều | Số tiền, đơn vị, dấu, credit/debit theo quy ước của định dạng | Thu thành chi; sai mức tiền |
| Ngày | Ngày sao kê, booking date, value date và posting date dự kiến | Sai kỳ, sai đối chiếu ngày |
| Mã nghiệp vụ | External transaction và các chi tiết liên quan của định dạng | Dùng nhầm đường thu, chi, phí |
| Tham chiếu | Bank reference, payment reference, end-to-end reference, note to payee theo dữ liệu thực có | Không tìm được payment hoặc chọn nhầm hóa đơn |
| Chi tiết bổ sung | Đối tác, tài khoản đối tác, nội dung phí, payment advice nếu có | Không đủ căn cứ phân loại/clearing |

Không phải định dạng nào cũng cung cấp mọi trường. Đặc tả phải nêu trường bắt buộc của thiết kế và phản ứng khi thiếu, thay vì đặt tên một trường rồi giả định ngân hàng luôn gửi.

SAP phân biệt cách diễn giải dữ liệu đầu vào với việc đưa giá trị sang cấu trúc đầu ra; Input Specification kiểm soát cách đọc trường, còn Output Specification xác định trường đích và có thể điều chỉnh giá trị. Khi số tiền hoặc tham chiếu bị sai, cần xác định sai ở bước đọc hay bước chuyển sang cấu trúc nội bộ. [SAP Help — Input Specification](https://help.sap.com/docs/SAP_S4HANA_CLOUD/c564dcc579c745e5b08a6d54188e6aad/1d13fe3838cf42e3bfa2499e018b7f5d.html), [SAP Help — Output Specification](https://help.sap.com/docs/SAP_S4HANA_CLOUD/c564dcc579c745e5b08a6d54188e6aad/a34ca1428ff44659b349d16b64625d92.html)

Ví dụ kiểm thử do bài học đặt ra:

- Giá trị gốc `18,000,000` chỉ được hiểu đúng khi quy ước của tệp đã được xác nhận. Không dùng cách hiển thị số của máy người thử làm quy ước ngầm.
- Chuỗi `INV-A08` phải được giữ đủ phần chữ và dấu nối nếu thiết kế dùng chính chuỗi đó để nhận dạng.
- Một số 0 ở đầu tham chiếu có thể là thành phần có ý nghĩa. Không tự chuyển toàn bộ tham chiếu thành kiểu số.
- Hai ngày booking date và value date khác nhau không tự chứng minh tệp sai. Cần đối chiếu mục đích của từng trường và quy tắc ngày hạch toán.

Lưu dữ liệu gốc cùng dấu vết chuyển đổi. Khi dùng enrichment hoặc sửa nội dung để thử matching, ghi rõ giá trị gốc, giá trị sau xử lý và lý do. Nếu chỉ giữ bản đã sửa, người điều tra sau đó khó biết ngân hàng đã gửi gì.

## 5. Từ external transaction đến tài khoản và hành động

### 5.1. Một ma trận ánh xạ có thể kiểm chứng

Bảng dưới là thiết kế minh họa, chưa phải dữ liệu nhập trực tiếp vào SAP. Các mã ngoài `CR-CUST`, `DR-PAY`, `DR-FEE`, `CR-UNKN` do bài học đặt ra.

| Phạm vi | Mã và chiều | Ý nghĩa đã xác minh | Đích nghiệp vụ | Điều kiện hoàn thành |
| --- | --- | --- | --- | --- |
| BK08 / tài khoản thử VND | `CR-CUST`, tiền vào | Khách thanh toán hóa đơn | BANK → trung gian thu → AR đúng khách | Đúng hóa đơn được clear; kiểm tra trung gian riêng |
| BK08 / tài khoản thử VND | `DR-PAY`, tiền ra | Ngân hàng thực hiện payment đã ghi trước | Trung gian chi → BANK | Clear khoản G/L của payment, không ghi trả AP lần nữa |
| BK08 / tài khoản thử VND | `DR-FEE`, tiền ra | Phí dịch vụ đã xác minh | BANK đối ứng chi phí phí ngân hàng | Đúng tài khoản và đối tượng chi phí nếu thiết kế yêu cầu |
| BK08 / tài khoản thử VND | `CR-UNKN`, tiền vào | Chưa đủ thông tin người trả | BANK đối ứng tài khoản chờ xác minh theo thiết kế hai bước | Còn ngoại lệ có người phụ trách; chưa coi là đã clear AR |

Đừng phân loại mọi dòng có chữ “TRANSFER” thành thu khách. Cùng từ này có thể xuất hiện ở chuyển nội bộ, chi nhà cung cấp hoặc hoàn tiền. Cần điều kiện đủ hẹp và dữ liệu nghiệp vụ chứng minh.

### 5.2. Account symbol và G/L cụ thể

Nếu dùng nhánh posting rule, account symbol là một mức trừu tượng cần được lần tới tài khoản thực tế. Với cùng ý nghĩa “ngân hàng chính”, tài khoản được xác định có thể khác giữa các tài khoản ngân hàng hoặc phạm vi cấu hình.

Trong ca thử, lập bảng riêng:

| Ký hiệu trong bài | Chức năng | Giá trị SAP phải xác nhận |
| --- | --- | --- |
| `BANK` | G/L ngân hàng chính | Số tài khoản thực và quan hệ với bank account thử |
| `CL-IN` | Trung gian thu | G/L thực; có quản lý open item không; cách clearing |
| `CL-OUT` | Trung gian chi đã dùng trong payment | G/L thực và khoản mục của payment cần đối trừ |
| `CL-UNKNOWN` | Tiền vào chưa xác định được đích | G/L thực, quyền dùng, trách nhiệm theo dõi |
| `BANK-FEE` | Chi phí phí ngân hàng | G/L thực, đối tượng CO và dữ liệu bổ sung theo thiết kế |

Các ký hiệu ở đây chỉ phục vụ giảng giải. Nếu hệ thống dùng cấu trúc tài khoản khác, hãy diễn đạt lại cùng luồng kinh tế bằng tài khoản thực tế. Không tạo thêm tài khoản chỉ để tên trên màn hình giống ví dụ.

Ba điểm cần kiểm chứng sau xác định tài khoản:

1. Tài khoản có phù hợp với company code, đồng tiền và kỳ đang thử không?
2. Những trường bắt buộc của bút toán đã được cung cấp hợp lệ chưa?
3. Nếu yêu cầu clearing G/L, tài khoản và khoản mục có thỏa điều kiện của thiết kế không?

Một lỗi “thiếu cost center” của khoản phí không đồng nghĩa format mapping sai. Một lỗi “không tìm được open item” không tự đồng nghĩa G/L đối ứng sai. Phải tách lớp để sửa đúng chỗ.

### 5.3. Đặc tả điều kiện processing rule

Một đặc tả tốt cần mô tả giá trị, toán tử, cách kết hợp và ca không được áp dụng. Ví dụ do bài học đề xuất:

```text
Quy tắc thử: BK08_FEE_VND
Phạm vi: company BK08, đúng house bank/account thử
Chiều: tiền ra
Mã ngoài: DR-FEE
Đồng tiền: VND
Ý nghĩa: phí ngân hàng đã được xác minh
Hành động dự kiến: ghi chi phí BANK-FEE theo thiết kế
Ngoại lệ: mã/dấu/đồng tiền khác, phí hoàn lại hoặc thông tin mâu thuẫn
Kiểm tra bắt buộc: không áp dụng cho dòng DR-PAY dù memo có chữ FEE
```

Đây là đặc tả nghiệp vụ; người cấu hình phải chuyển sang tập trường và phép kết hợp được hỗ trợ trên hệ thống đích. Không sao chép giả mã như một biểu thức SAP đã hợp lệ.

SAP nêu rằng điều kiện của processing rule không dùng fuzzy search. Vì vậy, khác chữ, hậu tố hay mẫu chuỗi có thể làm kết quả áp dụng khác mong đợi. Các hành động như G/L Posting, AP/AR Posting và Clear in Sequence cũng có mục đích khác nhau; Reprocess Items giữ dòng để xử lý tiếp. [SAP Help — How to Create Processing Rules](https://help.sap.com/docs/SAP_S4HANA_CLOUD/918bca53037f408f91a2295d04ac16bc/4865ed7d26304aa1b011db7a52131bea.html)

Tự thiết kế cặp kiểm thử:

| Dữ liệu thử | Kỳ vọng của đặc tả BK08_FEE_VND |
| --- | --- |
| Đúng account, VND, tiền ra, `DR-FEE` | Được xem xét áp dụng |
| Cùng memo nhưng tài khoản ngân hàng khác | Không đi theo quy tắc của account thử |
| Đúng account nhưng tiền vào hoàn phí | Không dùng nguyên bút toán chi phí tiền ra |
| `DR-PAY` có nội dung “PAYMENT INCLUDING FEE” | Không chỉ dựa chữ FEE để ghi toàn bộ tiền chi thành phí |
| Mã ngoài trống | Ngoại lệ cần kiểm tra, không tự đoán là phí |
| Hai quy tắc đều khớp | Xác minh kết quả thực thi và giải quyết chồng lấn trước tự động hóa |

## 6. Hạch toán, on-account và clearing là các kết quả khác nhau

### 6.1. Ba câu hỏi riêng

Sau xử lý một dòng thu khách, kiểm tra lần lượt:

1. Tiền vào đã được phản ánh trên G/L ngân hàng chưa?
2. Khoản tiền đã được ghi vào đúng customer hoặc đúng tài khoản chờ xử lý chưa?
3. Hóa đơn cụ thể đã được clear chưa?

Có thể câu trả lời lần lượt là “có, có, chưa”. Ví dụ, một khoản đã được ghi Có customer dưới dạng on-account nhưng chưa đối trừ hóa đơn. Cũng có thể là “có, đang ở G/L trung gian, chưa xác định customer”.

| Tình trạng kinh tế | Ngân hàng đã cập nhật? | Công nợ hóa đơn đã giải quyết? | Việc tiếp theo |
| --- | --- | --- | --- |
| Chưa tạo được bút toán nào | Chưa | Chưa | Sửa nguyên nhân tại lớp tương ứng |
| Đã ghi BANK đối ứng G/L trung gian | Có | Chưa nhất thiết | Xác định đích và hoàn tất phần còn lại |
| Đã ghi on-account customer | Có theo đường hạch toán áp dụng | Chưa nhất thiết | Gán và clear đúng hóa đơn |
| Đã clear đúng invoice | Có theo chứng từ liên quan | Có cho invoice đó | Kiểm tra thêm trung gian, chênh lệch và tính đầy đủ |

“On-account” phải được mô tả kèm tài khoản. Tiền nằm trên G/L chờ xác minh và một khoản Có chưa clear trên customer là hai vị trí kế toán khác nhau, dù cả hai đều chưa giải quyết trọn vẹn hóa đơn.

### 6.2. Một bước và hai bước

Trong mô hình một bước được SAP mô tả, một dòng được ghi bằng một journal entry; nếu không tìm được tài khoản hoặc open item cần thiết thì có thể không tạo được bút toán. Mô hình hai bước đưa tiền qua tài khoản trung gian trước, giúp cập nhật ngân hàng trong khi còn phải hoàn tất xác định và xử lý đích. Posting area 1/2 biểu thị các bước; không nên suy “area 1 luôn chỉ có G/L” cho mọi mô hình. [SAP Help — One-Step and Two-Step Postings](https://help.sap.com/docs/SAP_S4HANA_CLOUD/918bca53037f408f91a2295d04ac16bc/2012f85498b64da3a85a9e98c1339454.html?q=manage+processing+rules)

Thiết kế hai bước tạo ra một nghĩa vụ kiểm soát mới: theo dõi khoản chờ giữa các bước. Việc số dư BANK khớp sao kê chỉ chứng minh một phần. Nếu tiền chưa đến đúng customer hoặc chưa clear invoice, người phụ trách vẫn phải tiếp tục xử lý.

Với nhánh two-step posting rule, SAP lưu ý chính posting rule không tự clearing tài khoản ngân hàng trung gian. Vì thế, trong bài này mọi kết luận “trung gian đã hết số dư” đều phải tách khỏi kết luận “các open item trung gian đã được đối trừ”. [SAP Help — Posting Rules, lưu ý về interim bank clearing account](https://help.sap.com/docs/PRODUCT_ID/3cb1182b4a184bdd93f8d62e3f1f0741/1b16bc98571c435792da966b4e3692b5.html)

Ví dụ hai dòng Nợ/Có 18 triệu trên CL-IN có thể đưa số dư ròng về 0. Nếu tài khoản có quản lý open item, cần kiểm tra cả hai khoản mục đã được clear bằng cơ chế thích hợp chưa. Không đánh dấu hoàn tất chỉ vì cộng đại số bằng 0.

### 6.3. Tìm khách không đồng nghĩa tìm hóa đơn

Interpretation algorithm dùng dữ liệu sao kê để nhận dạng open item. SAP cũng nêu điều kiện của việc tìm theo assignment: phải xác định được tài khoản cần clearing. Do đó, cần kiểm tra cả phạm vi tài khoản và khóa tìm kiếm. [SAP Help — Interpretation Algorithms](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/3cb1182b4a184bdd93f8d62e3f1f0741/4dc5efb40c381c36e10000000a42189b.html)

Chuỗi kiểm tra nghiệp vụ đề xuất:

```text
Đúng công ty và tài khoản ngân hàng?
    → Đúng loại nghiệp vụ và chiều tiền?
    → Đã xác định đúng customer/supplier/G/L đích?
    → Tham chiếu chỉ đúng khoản mục trong phạm vi đó?
    → Số tiền, đồng tiền và tình trạng mở phù hợp?
    → Chênh lệch được giải thích và xử lý theo thiết kế?
    → Mới thực hiện / chấp nhận clearing.
```

Không dùng riêng số tiền để quyết định. Hai khách cùng nợ 18 triệu hoặc một khách có hai hóa đơn 18 triệu đều có thể tạo nhiều ứng viên. Số chứng từ cũng cần đặt trong khóa nhận diện đầy đủ, gồm company code, năm tài chính và khoản mục khi thích hợp; không coi một đoạn số ngắn là duy nhất trên toàn hệ thống.

### 6.4. Fallback cần được thử bằng kết quả kế toán

Nếu không tìm thấy hóa đơn, cần thử chính sách fallback bằng ca thật trong sandbox: dừng xử lý, giữ ở trung gian hay ghi on-account tại subledger. Đọc cả hành động và processing instruction, không chỉ nhãn của một tùy chọn.

Tài liệu SAP lưu ý một số instruction xử lý payment advice có thể ghi on-account khi đã tìm được advice nhưng không tìm được open item tương ứng. Không suy từ một tùy chọn fallback rằng mọi nhánh đều sẽ dừng trước on-account. [SAP Help — How to Create Processing Rules, payment advice và fallback](https://help.sap.com/docs/SAP_S4HANA_CLOUD/918bca53037f408f91a2295d04ac16bc/4865ed7d26304aa1b011db7a52131bea.html)

Trong nghiệm thu, ghi rõ “không tìm được customer”, “tìm được customer nhưng không tìm được invoice” và “tìm được advice nhưng một dòng advice không khớp” là ba ca khác nhau. Một kết quả thử không đại diện cho cả ba.

## 7. Tình huống thực hành chính: một sao kê, bốn dòng

### 7.1. Dữ kiện và giả định

Ca BK08 là tình huống giả định, chưa có thao tác SAP thực tế. Ngày sao kê giả định là 15/12/2026. Tất cả số tiền dưới đây bằng VND.

- Company code: `BK08`.
- House bank và account: dùng một tài khoản thử VND do người học xác nhận trong sandbox.
- Số dư đầu sao kê và số dư đầu G/L BANK cùng bằng 50.000.000.
- Không có ngoại tệ, thuế, chiết khấu thanh toán hay chênh lệch tỷ giá trong ca.
- Phí ngân hàng chỉ có ở dòng 03, không tự phân bổ thêm phí sang dòng khác.
- Dùng mô hình hai bước cho khoản thu cần xác định subledger; phí và khoản chi theo đường riêng được nêu.
- Các ký hiệu tài khoản mang ý nghĩa ở bảng mục 5.2, không phải số G/L chuẩn.
- Khi nói “clear” phải kiểm tra chứng từ và khoản mục thực tế; các mã `INV`/`PAY` dưới đây là tham chiếu học tập, không được coi là toàn bộ khóa chứng từ SAP.

Trạng thái trước sao kê:

| Đối tượng | Dữ kiện |
| --- | --- |
| Customer A | Hóa đơn `INV-A08` đang mở, 18.000.000 |
| Customer B | Hóa đơn `INV-B08` đang mở, 4.000.000 |
| Supplier S | Hai hóa đơn 5.000.000 và 7.000.000 đã được thanh toán bằng payment `PAY-S08` ngày trước |
| Payment PAY-S08 | Đã ghi Nợ AP 12.000.000 / Có CL-OUT 12.000.000 và clear hai hóa đơn supplier |
| CL-OUT | Còn khoản Có 12.000.000 của payment, chờ xác nhận tiền ra ngân hàng |
| CL-IN, CL-UNKNOWN | Không có số dư hoặc khoản mục khác thuộc ca này |

Sao kê:

| Dòng | Chiều | Số tiền | Mã ngoài giả định | Tham chiếu / thông tin có ở thời điểm nhập |
| --- | --- | ---: | --- | --- |
| 01 | Thu | 18.000.000 | `CR-CUST` | `INV-A08`, đủ bằng chứng xác định customer A |
| 02 | Chi | 12.000.000 | `DR-PAY` | `PAY-S08`, khớp payment đã ghi trước |
| 03 | Chi | 100.000 | `DR-FEE` | Phí dịch vụ tài khoản thử, đã xác minh |
| 04 | Thu | 4.000.000 | `CR-UNKN` | Chưa đủ thông tin xác định người trả hoặc hóa đơn |

Dù trong sổ có hóa đơn B đúng 4 triệu, ở thời điểm nhập dòng 04 chưa có bằng chứng rằng B đã trả. Dữ kiện “cùng số tiền” không cho phép người học tự ghép.

Sau đó mới nhận được bằng chứng độc lập, hợp lệ cho biết dòng 04 là thanh toán của customer B cho `INV-B08`. Đây là sự kiện bổ sung ở bước xử lý ngoại lệ, không phải dữ kiện được biết sẵn lúc nhập sao kê.

### 7.2. Yêu cầu tự làm trước khi xem đáp án

1. Lập ánh xạ cho từng dòng: phạm vi, mã ngoài, chiều, tài khoản/hành động, dữ liệu tìm khoản mục và cách xử lý nếu không khớp.
2. Viết các bút toán dự kiến ở giai đoạn nhập sao kê.
3. Tính số dư cuối BANK và số tiền còn chờ ở các tài khoản trung gian.
4. Xác định khoản mục nào được clear: invoice AR, invoice AP hay open item G/L của payment.
5. Nêu bằng chứng cần xem trước khi xử lý lại dòng 04.
6. Sau khi nhận đủ bằng chứng về B, viết bút toán hoàn tất và chứng minh BANK không đổi lần nữa.
7. Giải thích vì sao BANK khớp sao kê chưa đủ để kết luận mọi việc đã hoàn tất.

Không đánh dấu “đã chạy SAP” khi mới tính trên giấy. Nếu có sandbox, ghi phần dự kiến trước, rồi điền kết quả quan sát vào một cột riêng.

## 8. Tự đối chiếu tình huống chính

### 8.1. Dòng 01: thu khách A 18 triệu

Bước ngân hàng dự kiến:

```text
Nợ BANK         18.000.000
    Có CL-IN                18.000.000
```

Sau khi xác định đúng customer và invoice, bước subledger dự kiến:

```text
Nợ CL-IN        18.000.000
    Có AR-A                 18.000.000
```

Khoản Có AR-A được dùng để clear hóa đơn A theo thiết kế. Cần kiểm tra cả:

- Hóa đơn gốc 18 triệu và khoản thanh toán được liên kết bởi clearing đúng.
- Không xuất hiện một khoản Có AR-A còn mở ngoài dự kiến.
- Hai bước cùng thuộc đúng dòng sao kê.
- CL-IN có số dư ròng của ca bằng 0; nếu có quản lý open item, kiểm tra thêm clearing trung gian theo cơ chế đã triển khai.

Nếu chỉ tìm đúng customer A nhưng không tìm đúng invoice, kết quả có thể khác. Người thử phải đọc log và các khoản mục mở, không tự gán nhãn “invoice đã trả” từ việc customer có một chứng từ Có.

### 8.2. Dòng 02: tiền ra của payment đã ghi trước

Trước sao kê, payment đã làm:

```text
Nợ AP-S         12.000.000
    Có CL-OUT               12.000.000
```

Hai hóa đơn AP đã được clear tại bước đó. Khi ngân hàng xác nhận chi, bút toán dự kiến của ca là:

```text
Nợ CL-OUT       12.000.000
    Có BANK                 12.000.000
```

Đối tượng cần đối trừ là khoản G/L trung gian của `PAY-S08`. Xác định đúng payment và khoản Có CL-OUT 12 triệu rồi kiểm tra clearing của nó theo thiết kế.

Nếu ở bước sao kê lại ghi Nợ AP-S 12 triệu, có nguy cơ tạo thêm một khoản thanh toán supplier hoặc một khoản Nợ AP không cần thiết. Sổ ngân hàng vẫn có thể giảm đúng 12 triệu, nhưng đường công nợ đã sai. Đây là lý do phải đọc lịch sử chứng từ trước khi chọn hành động AP/AR.

Bằng chứng tối thiểu gồm payment gốc, hai hóa đơn đã được payment clear, khoản CL-OUT còn mở trước sao kê và chứng từ xác nhận ngân hàng sau sao kê. Không chỉ xem tên supplier trên memo.

### 8.3. Dòng 03: phí ngân hàng 100 nghìn

Trong giả định phí đã đủ căn cứ ghi nhận và không có thuế của ca:

```text
Nợ BANK-FEE        100.000
    Có BANK                    100.000
```

Đối tượng CO hoặc thông tin bổ sung được cung cấp theo thiết kế tài khoản thực tế. Phải xác nhận chúng trên sandbox; bài không mặc định một cost center chung cho mọi công ty.

Không cộng phí lần nữa vào dòng chi 12 triệu hoặc khoản thu 18 triệu. Sao kê đã trình bày phí thành một dòng độc lập. Nếu dữ liệu thật là tiền thu ròng sau phí thì cần một thiết kế khác, được thử riêng ở mục 11.

### 8.4. Dòng 04: tiền vào chưa rõ

Với thiết kế hai bước đã chọn và dữ liệu ngân hàng hợp lệ, bước cập nhật ngân hàng dự kiến:

```text
Nợ BANK          4.000.000
    Có CL-UNKNOWN            4.000.000
```

Chưa có bút toán vào AR-B trong giai đoạn này. Khoản Có CL-UNKNOWN có người chịu trách nhiệm xác minh, lý do chờ và dấu vết liên kết dòng sao kê.

Không ghi Có một customer tùy ý, không ghi doanh thu và không đưa sang chi phí để làm hết ngoại lệ. Các cách đó thay đổi ý nghĩa kinh tế của dòng tiền mà chưa có bằng chứng.

Đây là lựa chọn thiết kế cho ca học. Nếu hệ thống dùng cơ chế giữ nguyên chưa hạch toán khi thiếu đích, cần ghi rõ kết quả khác và điều chỉnh đối chiếu BANK tương ứng. Không giả định mọi đường xử lý đều tự tạo CL-UNKNOWN.

### 8.5. Đối chiếu trước khi giải quyết khoản chưa rõ

Tính số dư cuối sao kê:

```text
50.000.000
+ 18.000.000
- 12.000.000
-    100.000
+  4.000.000
= 59.900.000 VND
```

| Chỉ tiêu trong phạm vi ca | Kết quả dự kiến trước khi xác minh B |
| --- | ---: |
| BANK cuối kỳ | Nợ 59.900.000 |
| CL-IN, số dư ròng của ca | 0 |
| CL-OUT, số dư ròng của ca | 0 |
| CL-UNKNOWN | Có 4.000.000 |
| Hóa đơn AR-A còn mở | 0 nếu clearing thành công |
| Hóa đơn AR-B còn mở | 4.000.000 |
| Hai hóa đơn supplier S | Vẫn đã clear bởi payment gốc |
| Chi phí BANK-FEE phát sinh | Nợ 100.000 |

Bảng thể hiện số dư/kết quả dự kiến của ca, không thay báo cáo open item. Với CL-IN và CL-OUT, số dư 0 chưa đủ kết luận mọi khoản mục đã được clear. Cần ghi riêng số lượng và giá trị open item còn lại.

Tại thời điểm này, BANK đã khớp 59,9 triệu nhưng dòng 04 chưa hoàn tất phân bổ. Báo cáo đúng là “đã phản ánh tiền vào, còn 4 triệu chờ xác minh”, không phải “mọi khoản thu đã clear”.

### 8.6. Hoàn tất dòng 04 sau khi có bằng chứng

Trước khi ghi tiếp, kiểm tra chứng từ ngân hàng 4 triệu đã tồn tại, chưa bị đảo và chưa được hoàn tất bằng một lần xử lý khác. Sau khi xác minh đúng B và đúng invoice:

```text
Nợ CL-UNKNOWN    4.000.000
    Có AR-B                  4.000.000
```

Clear invoice B với khoản thanh toán theo đường xử lý được thiết kế. Kiểm tra clearing trung gian riêng nếu cần.

Kết quả dự kiến:

- BANK vẫn 59.900.000.
- CL-UNKNOWN có số dư ròng của ca bằng 0.
- Hóa đơn AR-B không còn mở nếu clearing thành công.
- Không có chứng từ Nợ BANK 4 triệu thứ hai.

Giải quyết đối tượng nhận tiền là bước hoàn tất phân bổ; tiền đã vào ngân hàng từ trước. Nếu thao tác reprocess tạo thêm một lần tăng BANK, phải dừng điều tra kết quả và đường xử lý thay vì chấp nhận chỉ vì invoice B đã hết mở.

### 8.7. Nhánh so sánh độc lập: nếu một bước không ghi được dòng 04

Chỉ xét nhánh giả định sau: dòng 01–03 đều hoàn tất, dòng 04 không tạo bất kỳ bút toán nào do chưa tìm được đích trong mô hình một bước.

```text
BANK theo các bút toán đã ghi:
50.000.000 + 18.000.000 - 12.000.000 - 100.000
= 55.900.000

Sao kê cuối kỳ = 59.900.000
Phần chưa phản ánh vào BANK = 4.000.000
```

Đây là nhánh so sánh, không cộng chung với bút toán hai bước ở mục 8.4. Nếu sau đó xử lý dòng 04 bằng một bước, phải kiểm tra rằng trước đó chưa có bút toán BANK cho chính dòng tiền này.

## 9. Quy trình thực hiện trong sandbox

### 9.1. Chuẩn bị trước chạy

1. Xác nhận đúng công ty, tài khoản thử, định dạng và kênh nhập.
2. Ghi số dư đầu BANK; xác nhận AR-A, AR-B, payment S và open item CL-OUT.
3. Chụp hoặc xuất dữ liệu cần thiết để so sánh trước/sau; che dữ liệu nhạy cảm nếu có.
4. Ghi quy tắc dự kiến cho từng dòng, tài khoản thực và cơ chế clearing.
5. Ghi cách tạo dữ liệu thử để không lẫn với sao kê hoặc payment ngoài ca.
6. Xác nhận kỳ hạch toán và quyền thao tác phù hợp.

Nếu không có khả năng tạo hoặc thay đổi quy tắc, vẫn có thể thực hiện phần phân tích read-only: lần từ dòng sao kê đã có tới cấu hình được phép xem, chứng từ và open item. Không mô tả phân tích này như một lần kiểm thử tự động hóa.

### 9.2. Chọn ứng dụng theo công việc

SAP phân biệt các ứng dụng cho nhập tệp, quản lý sao kê, reprocess và quản lý quy tắc. Manage Incoming Payment Files hỗ trợ nhập tệp điện tử và xem lỗi nhập; Reprocess Bank Statement Items dùng cho khoản chưa được clearing tự động. Chọn ứng dụng theo nhiệm vụ và quyền của hệ thống đang dùng. [SAP Help — Bank Statement Processing](https://help.sap.com/docs/SAP_S4HANA_CLOUD/918bca53037f408f91a2295d04ac16bc/e042e6cb0bae4718ba0e025825f73e88.html)

Không dùng thông báo “upload thành công” để thay kết quả hạch toán. Sau nhập cần kiểm tra số dòng, tổng thu/chi và dữ liệu từng dòng trước khi kết luận quy tắc đúng.

### 9.3. Lần theo một dòng từ đầu đến cuối

Với mỗi dòng:

1. So sánh dữ liệu gốc với dữ liệu nội bộ: account, tiền, chiều, ngày, external transaction, tham chiếu.
2. Ghi ID quy tắc thực tế và lý do nó phù hợp.
3. Mở log để xác định đã qua bước nào, lỗi ở đâu và có chứng từ nào được tạo.
4. Mở từng chứng từ, kiểm tra Nợ/Có, tài khoản và đối tượng.
5. Mở invoice/payment/open item được nhắm đến, kiểm tra tình trạng clearing.
6. Kiểm tra tài khoản trung gian và các khoản còn mở.
7. Đối chiếu kết quả với kỳ vọng đã ghi trước chạy.

Nếu log cho thấy một bước đã ghi, lần reprocess tiếp theo phải được đánh giá như xử lý phần còn lại. Không nhập lại nguyên sao kê hoặc ghi thủ công toàn bộ luồng để “thử thêm” khi chưa kiểm tra những gì đã tồn tại.

### 9.4. Bảng bằng chứng

| Dòng | Kết quả dự kiến | Kết quả quan sát trên SAP | Bằng chứng cần ghi |
| --- | --- | --- | --- |
| 01 | BANK +18 triệu; clear invoice A; trung gian được theo dõi riêng | Người học tự điền | Statement/item ID, rule ID, JE, invoice/clearing |
| 02 | BANK -12 triệu; clear CL-OUT của payment gốc | Người học tự điền | Payment gốc, JE ngân hàng, G/L clearing |
| 03 | BANK -100 nghìn; phí +100 nghìn | Người học tự điền | JE, G/L phí, đối tượng bổ sung |
| 04 trước xác minh | BANK +4 triệu; CL-UNKNOWN Có 4 triệu; AR-B còn mở | Người học tự điền | JE bước ngân hàng, log, người xử lý ngoại lệ |
| 04 sau xác minh | AR-B clear; CL-UNKNOWN hết số dư của ca; BANK giữ nguyên | Người học tự điền | JE hoàn tất, clearing, đối chiếu không ghi BANK lặp |

Không điền cột quan sát bằng cách chép cột dự kiến. Nếu chưa chạy, ghi “chưa thực hiện”. Nếu trạng thái hiển thị khác tên gọi trong bài, ghi nguyên văn trạng thái thực và giải thích bằng chứng kế toán phía sau.

## 10. Ngoại lệ và cách khoanh vùng

| Triệu chứng | Kiểm tra trước | Hướng xử lý nghiệp vụ |
| --- | --- | --- |
| Không tạo được sao kê | Kênh nhập, định dạng, account, log đọc tệp | Sửa dữ liệu/mapping đầu vào trong phạm vi cho phép |
| Có sao kê nhưng không có quy tắc phù hợp | Mã ngoài, chiều tiền, phạm vi bank account và điều kiện | Hoàn thiện mapping nghiệp vụ; chưa ép vào quy tắc gần giống |
| Chọn nhầm quy tắc | Dữ liệu sau mapping, điều kiện quá rộng, chồng lấn | Thu hẹp đặc tả và thử ca phủ định |
| Đã ghi BANK nhưng chưa có AR/AP | Bước ngân hàng, tài khoản trung gian, lỗi bước tiếp | Hoàn tất phần thiếu bằng đường reprocess phù hợp |
| Có khoản Có customer nhưng invoice vẫn mở | On-account, tham chiếu, candidate open items | Xác định đúng hóa đơn và thực hiện clearing |
| Không tìm được payment chi | Payment reference, khoản CL-OUT, trạng thái payment | Đối chiếu payment gốc, không tự tạo trả supplier mới |
| Chênh lệch tiền | Dấu, đơn vị, phí, chiết khấu, tỷ giá, chọn nhầm item | Phân loại nguyên nhân trước khi áp tolerance/reason code |
| Trung gian có số dư 0 nhưng nhiều item mở | Các dòng Nợ/Có, assignment, cơ chế G/L clearing | Kiểm tra và hoàn tất clearing theo thiết kế |
| BANK lệch sao kê | Dòng chưa ghi, trùng ghi, sai account, sai ngày/phạm vi | Lập cầu nối từng khoản chênh, không chỉ sửa tổng |

Nếu sửa memo khi reprocess, giữ bằng chứng nội dung gốc. SAP mô tả trường hợp memo chuyển sang phiên bản Revised và có khả năng phục hồi nội dung gốc trong ứng dụng tương ứng. Kiểm tra chức năng thực có trên release đang dùng. [SAP Help — Reprocess Bank Statement Items](https://help.sap.com/docs/s4hana-cloud-best-practices/accounts-receivable-j59-no/reprocess-bank-statement-items?locale=en-US&state=PRODUCTION&version=2608)

### 10.1. Đừng dùng trạng thái làm bằng chứng duy nhất

Một trạng thái “Completed” phải được đọc cùng processing category và chứng từ. SAP mô tả secondary item có thể mang trạng thái Completed vì nó không được xử lý, nhằm tránh ghi trùng giao dịch đã có primary item. Như vậy, không phải mỗi dòng Completed đều đã tự tạo một journal entry hoặc clear một invoice. [SAP Help — Processing Category of Bank Statement Items](https://help.sap.com/docs/SAP_S4HANA_CLOUD/918bca53037f408f91a2295d04ac16bc/707fedfa45884082a10a0af342ef957b.html)

Trong ca BK08, một kết luận hoàn thành cần nêu rõ dòng nào đã ghi, dòng nào đã clear và dòng nào được nhận diện là không cần ghi. Nếu là secondary item, chỉ ra primary item liên quan thay vì yêu cầu phải có thêm bút toán cho nó.

### 10.2. Kiểm soát trùng ở nhiều mức

Phân biệt:

- Cùng một tệp được gửi lại.
- Cùng một header sao kê được nhập lại.
- Cùng một giao dịch xuất hiện ở nhiều sao kê, nhiều kênh hoặc nhiều trang.
- Intraday và end-of-day cùng phản ánh một giao dịch.
- Người dùng vừa reprocess vừa ghi tay cho cùng khoản tiền.

KBA của SAP cho Public Edition phân biệt kiểm tra trùng sao kê ở mức header với kiểm tra line item; không thể suy rằng nhập được một header mới thì mọi giao dịch bên trong đều mới. Phạm vi kiểm tra còn cần được xác nhận theo kênh nhập thực tế. [SAP KBA 3794681 — Duplicate bank statements check](https://userapps.support.sap.com/sap/support/knowledge/en/3794681)

Biện pháp thử do bài học đề xuất: đối chiếu reference giao dịch, account, số tiền, chiều, ngày, nguồn và chứng từ đã có. Các trường này là dữ liệu điều tra, không phải công thức khẳng định mọi hệ thống SAP dùng cùng một khóa chống trùng.

Không thay số sao kê/ngày/trang chỉ để vượt thông báo trùng. Trước hết xác định giao dịch đã được ghi chưa, còn thiếu phần nào và đường sửa hợp lệ.

### 10.3. Khi quy tắc đã ghi sai

Trước khi chạy tiếp, lập danh sách chứng từ và dòng sao kê bị ảnh hưởng. Dừng tự động hóa quy tắc lỗi trong phạm vi quản trị được giao, rồi xử lý chứng từ sai bằng cơ chế đảo/reset clearing phù hợp với nguồn phát sinh và trạng thái hiện có.

SAP có hướng dẫn deactivation cho automated processing rule. Việc ngừng quy tắc tương lai và việc sửa các chứng từ đã ghi là hai công việc phải được theo dõi riêng. [SAP Help — How to Deactivate Automated Processing Rules](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/a8aaa72cb39a48528b39b61623c15baa/cb39c45304e445728e31688be1680fd7.html)

Không viết một bút toán bù không có liên kết rồi coi là đã khắc phục toàn bộ. Cần kiểm tra cả invoice bị clear nhầm, khoản on-account còn mở, tài khoản trung gian, log sao kê và khả năng dòng bị xử lý lại.

## 11. Bài tập mở rộng độc lập

Các ca dưới đây độc lập với ca BK08. Không cộng số tiền của chúng vào sao kê 59,9 triệu.

### 11.1. Đề bài

**Ca A — cùng số tiền, khác khách.** Hai customer C và D đều có hóa đơn đang mở 9 triệu. Sao kê có khoản thu 9 triệu, memo chỉ ghi “PAYMENT”. Chưa có tham chiếu hoặc bằng chứng xác định người trả. Có được tự chọn invoice cũ nhất không? Cần thêm dữ liệu gì?

**Ca B — một khoản trả nhiều hóa đơn.** Customer E có hai hóa đơn 6 triệu và 8 triệu. Ngân hàng báo thu 14 triệu, payment advice hợp lệ xác định đúng hai hóa đơn đó. Hãy nêu đối tượng kiểm chứng, số tiền clearing và cách phát hiện một dòng advice đã trỏ sai.

**Ca C — thu ròng sau phí.** Hóa đơn customer F là 18 triệu. Ngân hàng chỉ ghi một khoản thu ròng 17,9 triệu. Có chứng từ đủ căn cứ cho biết 100 nghìn còn lại là phí được doanh nghiệp chịu. Viết bút toán kinh tế dự kiến và phân biệt với trường hợp khách trả thiếu chưa rõ nguyên nhân.

**Ca D — reprocess sau bước ngân hàng.** Khoản thu 4 triệu đã ghi Nợ BANK/Có trung gian. Người dùng định nhập lại tệp rồi hạch toán customer để hoàn tất. Chỉ ra rủi ro và chuỗi kiểm tra trước thao tác.

**Ca E — trung gian bằng 0.** Báo cáo số dư CL-IN là 0, nhưng có hai khoản mở Nợ/Có 18 triệu. Có thể kết luận clearing trung gian xong chưa? Cần bằng chứng nào?

**Ca F — thử rule phí.** Một rule dùng duy nhất điều kiện memo chứa “CHARGE”. Ngân hàng gửi cả phí dịch vụ, hoàn phí và tiền khách trả cho một hóa đơn có mô tả “SERVICE CHARGE”. Hãy đề xuất điều kiện phân loại và ít nhất ba ca không được tự hạch toán như phí tiền ra.

### 11.2. Gợi ý tự đối chiếu

**Ca A.** Chưa đủ căn cứ để chọn khách hoặc hóa đơn. Cần dữ liệu xác định người trả và nghĩa vụ được thanh toán: tài khoản đối tác đã xác minh, remittance/payment reference, xác nhận khách hoặc chứng từ hỗ trợ phù hợp. Nếu thiết kế giữ chờ, ghi nhận ngoại lệ ở đúng vị trí kế toán đã được quy định. FIFO chỉ phù hợp khi đó là chính sách được chấp thuận cho đúng phạm vi, không phải phương án chữa thiếu danh tính.

**Ca B.** Kiểm tra đúng customer, company code, đồng tiền, khóa hai hóa đơn, trạng thái còn mở và tổng 6 + 8 = 14 triệu. Ngân hàng chỉ tăng 14 triệu một lần. Clearing phải gắn đúng hai nghĩa vụ. Nếu advice tìm nhầm một invoice cùng số nhưng khác công ty hoặc sai số tiền, phải giải quyết sai khác trước khi chấp nhận.

SAP mô tả payment advice để giải thích một khoản chuyển tiền thanh toán nhiều open item. Cần nhận dạng đúng advice, khớp các dòng advice với open item rồi mới hoàn tất clearing; đây là các bước riêng để kiểm chứng. [SAP Help — Overview on Automatic Payment Advice Processing](https://help.sap.com/docs/SAP_S4HANA-ON-PREMISE/3cb1182b4a184bdd93f8d62e3f1f0741/577f55d53e544fc0ae362aed52c5af39.html?locale=en-US)

**Ca C.** Với giả định doanh nghiệp chịu phí và đủ điều kiện ghi nhận, bút toán kinh tế tổng hợp dự kiến:

```text
Nợ BANK         17.900.000
Nợ BANK-FEE        100.000
    Có AR-F                 18.000.000
```

Cách tạo chứng từ có thể đi qua trung gian tùy thiết kế. Điều cần chứng minh là tiền thực tăng 17,9 triệu, phí 100 nghìn có căn cứ, invoice 18 triệu được xử lý đúng và không ghi thêm một lần phí nếu đã được phản ánh.

Nếu chưa xác minh được 100 nghìn là phí, chưa được tự ghi BANK-FEE. Có thể là khách trả thiếu, khấu trừ, tranh chấp hoặc khoản khác. Khi chọn partial payment, residual item hay tolerance/reason code, phải mô tả kết quả mong muốn trên công nợ và xác nhận bằng khoản mục sau xử lý. Không tăng tolerance chỉ để mọi dòng trở thành hoàn thành.

**Ca D.** Kiểm tra statement/item, journal entry bước ngân hàng, tình trạng đảo, tác vụ đang chạy, các lần xử lý và open item trung gian. Sau đó dùng đường xử lý phần chưa hoàn thành. Nếu nhập lại và ghi toàn bộ, BANK có thể tăng thêm 4 triệu trong khi chỉ nhận một lần tiền.

**Ca E.** Chưa thể kết luận. Số dư 0 chỉ là tổng Nợ/Có. Cần bằng chứng open item đã được liên kết/cleared theo cơ chế của tài khoản, hoặc xác nhận thiết kế không yêu cầu open-item clearing ở tài khoản đó. Không dùng riêng số dư để bỏ qua tồn đọng.

**Ca F.** Thêm phạm vi company/account, chiều tiền, external transaction và thông tin có giá trị phân biệt trong định dạng. Ca phủ định cần có hoàn phí tiền vào, thu khách có từ “CHARGE”, khoản chi payment có mô tả tương tự và mã trống. Bất kỳ dòng nào không đủ căn cứ phải giữ để kiểm tra thay vì ghi chi phí theo từ khóa.

## 12. Nghiệm thu quy tắc và đưa vào vận hành

### 12.1. Bộ kiểm thử tối thiểu theo rủi ro

Không chỉ chạy một dòng khớp hoàn hảo. Với mỗi quy tắc dự kiến tự động hóa, chọn các ca có thể làm sai tiền hoặc sai công nợ:

| Nhóm ca | Điều cần chứng minh |
| --- | --- |
| Khớp đủ dữ kiện | Đúng account, đúng đối tượng, đúng khoản mục, đúng số tiền |
| Sai chiều | Không dùng nguyên quy tắc thu cho chi hoặc ngược lại |
| Sai phạm vi | Quy tắc không lan sang bank account/company khác |
| Thiếu tham chiếu | Phản ứng đúng thiết kế, không chọn tùy ý |
| Nhiều ứng viên | Không chấp nhận một clearing không đủ căn cứ |
| Payment đã ghi trước | Sao kê giải quyết trung gian, không trả AP lần nữa |
| Đã ghi bước đầu | Reprocess không nhân đôi BANK |
| Phí hoặc chênh lệch | Được phân loại có căn cứ và phản ánh đủ |
| Dòng/tệp đã xử lý | Xác nhận kiểm soát trùng theo kênh và dữ liệu thực |
| Dữ liệu tham chiếu khác cấu trúc | Giữ và tìm đúng chuỗi theo thiết kế; không tự giả định chuẩn hóa |
| Người dùng chỉnh thủ công | Quy tắc không làm mất quyết định đã xác minh ngoài mong muốn |

Các ca này là yêu cầu kiểm thử của thiết kế bài học, không phải lời khẳng định hệ thống sẽ tự xử lý đúng tất cả. Ghi rõ kết quả quan sát, nguyên nhân khác kỳ vọng và quyết định xử lý.

### 12.2. Quản trị thay đổi

Khi chuyển quy tắc giữa môi trường, kiểm tra các ID, tài khoản, phạm vi company/bank và trạng thái tự động hóa ở đích. SAP hỗ trợ tải xuống/tải lên processing rule dưới dạng XML theo quy trình được mô tả. Đừng coi sự tồn tại của tệp chuyển là bằng chứng quy tắc đã sẵn sàng chạy trên mọi dữ liệu của môi trường đích. [SAP Help — How to Download and Upload Processing Rules](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/3cb1182b4a184bdd93f8d62e3f1f0741/4debf9faf1574c35a3a0cc85127833e4.html)

Tài liệu SAP cũng cảnh báo có thể tạo quy tắc trùng khi tải lên cùng quy tắc hoặc cùng điều kiện/hành động nhiều lần trong chức năng được mô tả. Vì vậy, kiểm kê quy tắc tại đích sau chuyển, không chỉ kiểm tra thông báo upload. [SAP Help — Uploading and Downloading Processing Rules](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/f296651f454c4284ade361292c633d69/5283bda79c2247d09d9f9ab01d4ad589-1735.html)

Mỗi quy tắc vận hành nên có người sở hữu, phạm vi đã thử, ngày hiệu lực, bằng chứng kiểm thử và đường xử lý ngoại lệ. Khi ngân hàng đổi định dạng hoặc memo, cần kiểm tra lại các điều kiện bị ảnh hưởng trước khi tiếp tục mở rộng tự động hóa.

### 12.3. Tiêu chí kết thúc một đợt sao kê

Một đợt xử lý có thể được xác nhận khi người phụ trách giải thích được:

- Tổng thu/chi và số dư cuối sao kê đã đối chiếu với BANK trong cùng account, đồng tiền và phạm vi ngày.
- Mỗi dòng có kết quả rõ: đã ghi và clear, đã ghi nhưng còn chờ, chưa ghi, hoặc không cần ghi theo cơ chế nhận diện được xác nhận.
- Những invoice và payment đã clear có đúng nghĩa vụ, không chỉ đúng số tiền.
- Tài khoản trung gian được kiểm tra cả số dư và open item theo thiết kế.
- Khoản on-account hoặc chưa rõ được gắn người xử lý, lý do và thời hạn theo quy trình nội bộ.
- Không có biến động BANK hoặc AP/AR bị nhân đôi do nhập lại, reprocess hay ghi tay.
- Thay đổi quy tắc và sửa chứng từ sai đều có bằng chứng, liên kết và kết quả đối chiếu sau xử lý.

Với ca BK08, mốc trước xác minh B là BANK 59,9 triệu và 4 triệu còn chờ phân bổ. Mốc sau xác minh B là BANK vẫn 59,9 triệu, invoice B được clear và khoản trung gian được giải quyết theo thiết kế. Hai mốc cùng có thể khớp số dư ngân hàng, nhưng chỉ mốc sau mới có đủ bằng chứng xử lý khoản thu của B.
