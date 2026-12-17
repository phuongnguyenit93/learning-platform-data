# Kiểm tra hàng đã xuất chưa lập hóa đơn hoặc chứng từ chưa hoàn tất

## 1. Mục tiêu và phạm vi

Hàng đã xuất kho nhưng chưa thấy hóa đơn có thể là tồn đọng thực sự, một khoản chưa đến ngày billing, một item không cần billing, hoặc một invoice đã được tạo nhưng còn chờ FI. Nếu gộp tất cả vào một danh sách “chưa hoàn tất”, người xử lý dễ làm sai bước tiếp theo: tạo hóa đơn trùng, gỡ block khi chưa đủ điều kiện hoặc bỏ sót chứng từ chưa hạch toán.

Bài học thuộc SAP_FUNCTIONAL, tập trung vào đối chiếu dữ liệu chủ, delivery, chứng từ vật tư, billing và FI. Mục tiêu là xác định chính xác phần nào chưa xong, vì sao chưa xong và bằng chứng nào cần có để đóng.

Sau bài học, người học có thể:

- Xác định tập hàng đã PGI theo item và lịch sử đảo.
- Phân biệt chưa tạo billing, đã tạo nhưng chưa posted FI, chưa phát hành output và chưa thu tiền.
- Kiểm tra billing relevance, nguồn billing, ngày đến hạn, block, incompletion và POD nếu áp dụng.
- Dựng danh sách ngoại lệ từ cả delivery và billing, không phụ thuộc một worklist duy nhất.
- Đối chiếu lượng và giá trị mà không cộng trùng parent/subitem, invoice hủy hoặc nhiều quan hệ chứng từ.
- Giao việc theo nguyên nhân và đọc lại kết quả trước khi kết luận hoàn tất.

**Mọi mã, thời điểm và số tiền trong bài là giả định học tập độc lập. Chưa có giao dịch hoặc cấu hình nào được thực hiện trên SAP.** Các mã B10 chỉ là nhãn để giải bài; khi thực hành phải ghi số hệ thống cấp.

Phạm vi chính là bán hàng có outbound delivery, goods issue và billing SD chuyển FI-AR. Các luồng order-related billing, billing plan, free-of-charge và POD được nhắc để xác định phạm vi hoặc ngoại lệ. Intercompany, FI-CA, down payment, revenue recognition nâng cao, consignment hoặc luật hóa đơn địa phương cần thiết kế riêng; không áp phép tính đơn giản của ca chính cho mọi luồng.

Tên app, trạng thái và khả năng xem dữ liệu phụ thuộc edition, release, role và cấu hình. Bài dùng tài liệu SAP Help để minh họa hành vi ở phạm vi được nêu, không coi một tên transaction là có sẵn trong mọi hệ thống.

## 2. Phân biệt “chưa lập hóa đơn” với các trạng thái khác

### 2.1. Bốn câu hỏi không nên gộp

| Câu hỏi | Đối tượng cần kiểm tra | Bằng chứng phù hợp |
|---|---|---|
| Hàng đã được xuất trên hệ thống chưa? | Delivery item và goods movement | Material document, quantity, địa điểm, ngày và reversal |
| Đã có billing document có hiệu lực chưa? | Billing item và reference | Số billing, nguồn/item, lượng, amount và cancellation history |
| Billing đã chuyển FI chưa? | Billing status và journal entry | Chứng từ kế toán liên quan, account, amount, posting date |
| Khách đã nhận hóa đơn hoặc đã trả tiền chưa? | Output và AR | Output log, payment/refund/clearing tùy mục tiêu |

Một delivery đã có invoice nhưng invoice chưa posted không phải “chưa tạo invoice”. Một invoice đã posted nhưng email lỗi không phải “chưa hạch toán”. Một invoice đã gửi chưa có thanh toán không phải “billing chưa tạo”.

Giữ các trạng thái riêng giúp chọn đúng hành động. Nếu đã có invoice chưa FI, bước tiếp theo là xử lý chứng từ đó; tạo invoice mới có thể trùng nghĩa vụ.

### 2.2. Một mô hình trạng thái để kiểm tra

~~~text
Delivery/item được tạo
       ↓
Điều kiện kho / PGI
       ↓
PGI có chứng từ và lịch sử đảo được đối chiếu
       ↓
Xác định relevance, nguồn billing, ngày và điều kiện
       ↓
Chưa billing / một phần / đủ / nguồn mở lại sau hủy
       ↓
Billing được lưu, còn hiệu lực
       ↓
FI posted và journal entry đúng
       ↓
Output theo quy trình
       ↓
AR/payment/clearing theo phạm vi
~~~

Sơ đồ là khung hỏi, không khẳng định mọi quy trình có thứ tự hoàn toàn giống nhau. Ví dụ, order-related billing có thể dựa trên sales document; billing plan có ngày hoặc milestone riêng; item không liên quan billing không đi qua cùng bước.

SAP mô tả item category có thể xác định cơ sở delivery-related hoặc order-related billing. Với delivery-related, delivery là cơ sở và billing status được cập nhật ở delivery. Vì vậy, kiểm tra “hàng đã xuất” phải bắt đầu bằng relevance đúng của item. [SAP Help – Billing Relevance, phạm vi S/4HANA on-premise](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/ed84b70c199d4470ae2e5ccb93b2e45b/3e71b6535fe6b74ce10000000a174cb4.html)

### 2.3. Billing due list không phải toàn bộ hàng đã xuất

Billing due list là worklist theo điều kiện và tiêu chí chọn của công cụ. Một item không có trong danh sách có thể:

- Không thuộc nguồn billing mà người dùng đang chọn.
- Chưa đến ngày lựa chọn hoặc nằm ngoài filter.
- Bị block hoặc chưa đủ điều kiện.
- Đã được billed, đang ở chứng từ khác hoặc mở lại sau cancellation.
- Không relevant cho billing.
- Không nhìn thấy vì quyền, tổ chức hoặc giới hạn dữ liệu.
- Có vấn đề cập nhật/tích hợp cần điều tra.

Không kết luận “không có trong due list nên không có tồn đọng”. Cũng không kết luận “đã PGI nên phải xuất hiện ngay”.

Tài liệu Billing Document API nêu các SD document cần trạng thái thích hợp trước khi bill; ví dụ delivery cần PGI và sales order cần gỡ billing block trong phạm vi API đó. Khi sẵn sàng, chúng thường xuất hiện trong due list. Điều này hỗ trợ việc kiểm tra điều kiện thay vì chỉ kiểm tra một cột PGI. [SAP Help – Create from SD Document](https://help.sap.com/docs/SAP_S4HANA_CLOUD/03c04db2a7434731b7fe21dca77440da/6b2add771a454ac889eddd2b6fa4301c.html?locale=en-US&state=PRODUCTION&version=latest)

### 2.4. Chứng từ hoàn tất không đồng nghĩa mọi lớp đều xong

Một order có thể đóng phần còn mở bằng quyết định hợp lệ, nhưng không có nghĩa khách đã nhận toàn bộ lượng đặt ban đầu. Một pro forma có thể Completed mà không cần journal entry. Một billing đã FI không đồng nghĩa AR cleared.

Do đó, trước khi viết “hoàn tất”, ghi lớp hoàn tất: kho, billing creation, FI posting, output hay collection. Nếu thiếu dữ liệu, dùng “chưa xác minh” và nêu nguồn cần bổ sung.

## 3. Xác định phạm vi hàng đã xuất đúng cách

### 3.1. Chọn đơn vị kiểm tra là delivery item

Một dòng kiểm tra nên có tối thiểu system/client, delivery/item, order/item tham chiếu, material, quantity và đơn vị. Header giúp sàng lọc, nhưng item cho biết phần nào relevant, đã bill bao nhiêu và còn chặn gì.

Không suy trạng thái item 20 từ item 10. Một delivery có thể chứa dòng vật tư cần billing và dòng text không cần billing. Trạng thái Not relevant không phải Completed, nhưng cũng không phải lỗi chỉ vì thiếu invoice.

Với batch split, HU hoặc cấu trúc parent/subitem, xác định quy tắc tổng hợp trước. Parent 10 EA và hai subitem 6 EA, 4 EA không có nghĩa xuất 20 EA. Chọn cấp item được dùng làm cơ sở lượng/billing và giữ quan hệ để truy vết.

### 3.2. Chứng minh PGI, không dùng picking thay thế

“Đã xuất” trong bài nghĩa là PGI đã được ghi nhận và đối chiếu với material document, không chỉ hàng đã picking, packed hoặc ready for GI.

Kiểm tra:

1. Delivery/item đúng material, plant và storage location.
2. Material document có quan hệ đúng với delivery.
3. Quantity/UoM và posting date.
4. Reversal/correction liên quan.
5. Kết quả GI thuần tại cutoff.

Một ảnh nút Post GI được bấm chưa chứng minh giao dịch thành công. Nếu timeout hoặc phản hồi chậm, đọc trạng thái đích và material document trước khi thử lại.

### 3.3. Lượng GI gốc và GI thuần khác nhau

Trong ca đơn giản:

~~~text
GI thuần tại cutoff
  = Tổng lượng PGI gốc thuộc phạm vi
    – Tổng lượng đảo PGI liên quan đến cutoff
~~~

Giữ cả lịch sử PGI và đảo. Một delivery PGI 15 EA rồi đảo đủ 15 EA có GI thuần 0 tại thời điểm sau đảo. Không xóa sự kiện gốc, không cộng cả gốc và đảo thành 30 EA.

Returns của khách là luồng riêng. Không mặc định mọi goods receipt của returns là reversal PGI gốc. Nếu cần lượng hàng ròng sau trả hàng, tạo chỉ tiêu riêng và giải thích quan hệ.

### 3.4. Lọc đúng loại giao dịch

Tập “hàng đã xuất bán cho khách” cần kiểm soát document category/type và nghiệp vụ. Không trộn customer returns, stock transfer, free-of-charge, intercompany hoặc hàng không tạo nghĩa vụ billing thông thường vào cùng phép tính mà không phân loại.

Một quantity 0 hoặc giá trị 0 cần được giải thích theo thiết kế. Nó có thể hợp lệ, nhưng không phải lý do mặc định bỏ item khỏi kiểm tra. Kiểm tra relevance, điều kiện giá và chứng từ nguồn.

Trong outbound delivery item API, SAP công bố riêng goods movement status, billing status, billing relevance, incompletion và POD. Đây là các trục khác nhau cần đọc theo định nghĩa field, không gộp bằng một nhãn “done”. [SAP Help – Outbound Delivery Items](https://help.sap.com/docs/SAP_S4HANA_CLOUD/588780cab2774a7ab9fffca3a7f919fe/3719380e965045c1a7ec98002a33ae83.html?q=Advance+Shipping+Notification)

## 4. Dựng tập đối chiếu để không bỏ sót

### 4.1. Dùng ít nhất hai điểm xuất phát

Một cách kiểm tra hiệu quả là kết hợp:

- **Tập delivery/GI:** các item thuộc phạm vi có GI thuần và lịch sử liên quan.
- **Tập billing đã tạo:** các billing/item liên quan, kể cả chưa FI hoặc đã bị hủy.
- **Tập điều kiện billing:** relevance, ngày đến hạn, block, incompletion, POD và nguồn.

Từ tập GI tìm billing còn thiếu. Từ tập billing tìm chứng từ đã tạo nhưng chưa FI. Từ điều kiện nguồn giải thích vì sao một item chưa vào due list.

Nếu chỉ đọc due list, có thể bỏ sót invoice đã tạo đang lỗi FI. Nếu chỉ đọc billing, có thể bỏ sót delivery chưa tạo invoice. Nếu chỉ so order header với invoice header, có thể bỏ sót partial quantity hoặc invoice hội tụ nhiều nguồn.

### 4.2. Quy tắc phân nhóm không chồng lấn

Trong một ca delivery-related đơn giản, có thể phân loại theo thứ tự:

1. GI thuần 0 hoặc không thuộc tập: giữ lịch sử/loại khỏi lượng đang chờ billing theo căn cứ.
2. Không billing relevant: tách nhóm có căn cứ.
3. Relevant nhưng chưa có billing có hiệu lực: phân tiếp theo ngày và điều kiện.
4. Đã có billing có hiệu lực nhưng chưa FI.
5. Đã có billing và FI; nếu output/AR còn việc thì tách sang lớp tương ứng.

Một item partial billing có thể cần tách lượng thành nhiều phần, thay vì ép toàn item vào một nhóm. Ví dụ 35 EA đã GI, 20 EA đã billing/FI, còn 15 EA chưa billing.

Không đếm cả 35 EA trong nhóm “đã FI” và lại đếm 15 EA trong nhóm “chưa invoice” nếu báo cáo tổng đang yêu cầu các lượng loại trừ nhau. Header item có thể vẫn là một đối tượng, còn các phần quantity là các bucket khác nhau.

### 4.3. Quan hệ nhiều-nhiều và cách tránh nhân dòng

Một delivery có thể tạo nhiều billing document; một invoice có thể kết hợp nhiều delivery hoặc item. Nếu nối dữ liệu sai cấp, amount header có thể lặp cho mỗi item.

Quy tắc thực hành:

- Nối bằng item reference được hệ thống cung cấp.
- Chỉ cộng amount header một lần khi chỉ tiêu ở cấp header.
- Khi phân bổ FI amount về item, dùng phương pháp có căn cứ, không chia đều tùy ý.
- Kiểm soát số dòng trước/sau khi join và tìm khóa bị lặp.
- Giữ invoice cancellation và replacement theo quan hệ thực tế.
- Không dùng cùng payer hoặc cùng ngày làm khóa duy nhất.

Một invoice 10 triệu có hai delivery không có nghĩa mỗi delivery được bill 10 triệu. Phải lấy billing item hoặc cách phân bổ được phê duyệt.

### 4.4. Công thức chỉ áp dụng khi dữ kiện cho phép

Với ca đơn giản một đơn vị, billing theo lượng GI, không POD difference, không returns, không overbilling và cancellation được xử lý đúng:

~~~text
GI thuần relevant
  = Lượng có billing hiệu lực
    + Lượng chưa có billing hiệu lực

Lượng có billing hiệu lực
  = Lượng đã FI
    + Lượng có billing nhưng chưa FI
~~~

Đây là đẳng thức đối chiếu của ca, không phải công thức phổ quát cho mọi SAP billing. Billing plan, amount-based services, POD quantity hoặc quy trình khác có cơ sở khác. Không lấy quantity GI trừ quantity credit memo rồi gọi là lượng còn bill nếu credit chỉ giảm giá.

Khi số liệu làm lượng còn bill âm, mở ngoại lệ. Không dùng hàm max(0, …) để che overbilling hoặc lỗi mapping.

## 5. Chọn công cụ theo câu hỏi

### 5.1. Bản đồ công cụ

| Công cụ/điểm vào | Câu hỏi chính | Cần kiểm tra thêm |
|---|---|---|
| Delivery display/monitor | Delivery/item nào đã GI, relevant và status thế nào? | Material document, reversal và item |
| Create Billing Documents, F0798 | SD document nào đủ điều kiện trong due list đang chọn? | Filter, nguồn, ngày và kết quả tạo |
| Create Billing Documents – VF04 | Due list được xử lý ra sao, có lỗi gì? | Log chi tiết, simulation và billing thực tế |
| Schedule Billing Creation, F1519 | Job chọn gì, chạy khi nào và tạo được gì? | Parameter, timezone, log và kết quả từng nguồn |
| Manage Billing Documents | Billing nào đã tạo, chưa posted hoặc lỗi? | Journal entry, relevance, cancellation và output |
| Công cụ fulfillment issues | Đơn và hậu chứng từ đang vướng ở đâu? | Chi tiết nguồn, quyền và status gốc |
| FI/AR apps | Journal entry, customer line và clearing thế nào? | Tham chiếu, amount/currency và kỳ |

F0798 hỗ trợ tạo billing từ due list gồm nhiều loại SD document, có thể tạo temporary billing document và có thiết lập automatic posting. Do đó, cần phân biệt temporary/review với saved billing và FI posted. [SAP Help – Create Billing Documents](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/7dc3125477a98c24e10000000a4450e5.html?locale=en-US)

VF04 cho phép chọn due list, tạo billing riêng hoặc tập thể, simulation và xem log của lần chạy. Simulation cho biết kết quả dự kiến; không phải bằng chứng invoice đã được lưu. [SAP Help – Create Billing Documents – VF04](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/419c8257692eab76e10000000a441470.html?advAll=Returns+and+CBAR+Process+)

F1519 dùng để lập lịch billing creation; cần đọc các tham số lựa chọn, giờ/múi giờ, mặc định chứng từ và job log. Job có thể được đặt để chặn direct posting FI theo thiết lập được nêu. [SAP Help – Schedule Billing Creation](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/11742f55d673bc06e10000000a441470.html?q=manage+tax+rates+)

Không dùng tài liệu của SAP CRM, SAP Media hoặc một ngành riêng để suy ra mọi hành vi due list của SD S/4HANA. Trước khi áp nguồn, xác nhận product và scope.

### 5.2. Kiểm soát filter và ngày

Ghi lại ít nhất:

- Sales organization, shipping point, company code và customer/payer khi có.
- Loại nguồn: delivery-related, order-related hoặc nguồn khác.
- Billing type/document category.
- Trường ngày đang lọc và khoảng ngày.
- Status, canceled/not relevant và phần đã billing.
- Saved view, default user value, phân trang và quyền truy cập.
- Cutoff và thời điểm refresh/extract.

VF04 có thể lọc theo billing date range, billing type, reference SD document, customer và dữ liệu tổ chức. Vì vậy, không nên lấy “không thấy” làm kết luận trước khi kiểm tra bộ chọn. [SAP Help – Processing the Billing Due List](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/ed84b70c199d4470ae2e5ccb93b2e45b/0270b6535fe6b74ce10000000a174cb4.html)

Một job chỉ chọn billing date hôm qua có thể bỏ các chứng từ cũ bị block rồi mới được release hôm nay. Khi đánh giá lịch chạy, cần xem nó có bao phủ backlog quá khứ theo requirement hay không. Không mặc định một lịch chạy thành công hằng ngày tự quét hết lịch sử.

Ngày chọn due list không nhất thiết là ngày PGI. Hai danh sách đều ghi “tháng 12” có thể dùng hai trường ngày khác nhau và không thể so tổng trực tiếp.

### 5.3. Đọc log đến đối tượng nghiệp vụ

Khi log báo lỗi hoặc kết quả partial, ghi:

1. Job/run ID và thời gian.
2. Parameter/variant thực tế.
3. SD document/item đã được chọn.
4. Message/error cụ thể.
5. Billing number đã tạo nếu có.
6. Billing status và FI result đọc lại.
7. Các item bị bỏ qua hoặc chưa xử lý.

Một job kết thúc về mặt kỹ thuật có thể vẫn có item lỗi hoặc không chọn đúng tập cần xử lý. Không đóng backlog chỉ vì job status là Finished.

Ngược lại, nếu log thiếu phản hồi nhưng invoice đã được tạo ở đích, không chạy lại để tạo trùng. Đọc document flow/billing/item trước retry.

### 5.4. Công cụ phân tích fulfillment hỗ trợ tìm nguyên nhân

Sales Order Fulfillment – Analyze and Resolve Issues có thể giúp nhận diện billing block ở order hoặc incompletion liên quan delivery và chuyển sang chi tiết. Nó là điểm sàng lọc, sau đó vẫn phải đọc chứng từ và log nguồn. [SAP Help – Sales Order Fulfillment – Analyze and Resolve Issues](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/7b24a64d9d0941bda1afa753263d9e39/036d7e70b0814326b582d50f8f256799.html)

Sales Volume – Check Open Sales có các drill-down và điều hướng theo quyền. Chỉ số open sales phải được đọc theo định nghĩa measure của ứng dụng; không tự coi mọi amount “open” là hàng đã PGI chưa invoice. [SAP Help – Sales Volume – Check Open Sales](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/866b3c57af48130ee10000000a4450e5.html)

## 6. Nhóm nguyên nhân trước khi giao việc

### 6.1. Không relevant hoặc dùng nguồn billing khác

Một item giao không thu tiền có thể không relevant cho billing theo thiết kế. Một dịch vụ có thể order-related. Một billing plan có các ngày và block riêng.

Việc không có invoice từ delivery không tự là lỗi nếu luồng yêu cầu invoice từ order hoặc nguồn khác đã xử lý. Cần nối về đúng source item và tìm billing trên source đó.

Không đổi relevance để ép item vào due list khi chưa xác nhận requirement. Điều này có thể làm phát sinh nghĩa vụ thu tiền ngoài dự kiến.

### 6.2. Chưa đến ngày hoặc chưa đạt mốc

Hàng đã PGI có thể chưa đến mốc billing theo thiết kế đã duyệt. Ghi “chưa đến hạn” riêng khỏi “đến hạn chưa xử lý”.

Billing plan có thể đặt block cho từng ngày; block ở một ngày không nhất thiết chặn các ngày khác. Vì vậy, với plan phải kiểm tra từng billing plan date và status thay vì dùng một ngày PGI cho toàn item. [SAP Help – Billing Plan Functions](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/b46fb6535fe6b74ce10000000a174cb4.html?q=Change+Billing+documents)

Không lùi ngày hoặc gỡ milestone block chỉ để báo cáo tồn đọng bằng 0. Nếu ngày được đặt sai, ghi lỗi và giao người có quyền sửa theo quy trình.

### 6.3. Billing block cần quyết định nghiệp vụ

Block có thể nằm ở header hoặc item của source, tùy quy trình. Cần ghi reason, người chịu trách nhiệm, điều kiện release và phần bị ảnh hưởng.

SAP cho phép billing block ở sales document và từng item trong ứng dụng tương ứng. Do đó, header không có block chưa bảo đảm mọi item đều được phép billing. [SAP Help – Functional Details: Manage Sales Orders – Version 2](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/e7f14402cf5846b4b3d0d677c15414b1.html?locale=en-US)

Không gỡ block hàng loạt chỉ vì hàng đã GI. Xác nhận lý do, phê duyệt hoặc dữ liệu cần thiết đã được xử lý. Block có thể đang bảo vệ một kiểm soát hợp lệ.

### 6.4. Incompletion không giống block

Incompletion cho biết thiếu dữ liệu hoặc không thỏa quy tắc được cấu hình. Nó có thể ảnh hưởng những bước tiếp theo khác nhau; không phải mọi trường thiếu đều chặn billing, và không phải mọi billing block là thiếu dữ liệu.

SAP mô tả incompletion ở header, item, partner và text của delivery, đồng thời khả năng kiểm soát các subsequent function, gồm billing. Vì thế, mở incompletion log để xem đúng field và tác động. [SAP Help – Incomplete Deliveries](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/c7894a248ca14f74aca67f97528e5ad7/d61abf53d25ab64ce10000000a174cb4.html)

Ghi rõ “thiếu trường nào, ở đối tượng nào, ảnh hưởng bước nào”. Không ghi chung “data error”. Chủ dữ liệu có thể là Sales, master data, logistics hoặc FI tùy field.

### 6.5. POD hoặc quantity cần được xác nhận

Trong luồng có POD relevant, PGI chưa chắc đủ điều kiện billing. Có thể còn chờ xác nhận lượng nhận hoặc xử lý chênh lệch.

Tài liệu SAP ERP LE-SHP về manual POD nêu lưu chênh lệch khác với xác nhận; trong luồng đó, billing qua due list cần POD confirmation. Áp điều này khi triển khai thực tế có đúng phạm vi/cấu hình tương ứng, không áp cho mọi delivery. [SAP Help – Manually Confirming Proof of Delivery, phạm vi SAP ERP LE-SHP](https://help.sap.com/docs/SAP_ERP_SPV/072e1e902dfa4546970c7966a47c42da/ad1cbf53d25ab64ce10000000a174cb4.html)

Không xác nhận POD khi chưa đủ bằng chứng chỉ để mở billing. Nếu quantity POD khác quantity PGI, phải kiểm tra cơ sở billing thực tế và xử lý lượng/value riêng; không ép công thức PGI trừ billing cho mọi trường hợp.

### 6.6. Lỗi tạo billing và thiết lập copy/pricing

Nếu source đủ điều kiện nhưng creation lỗi, đọc log. Kiểm tra:

- Có copy control/requirement phù hợp cho cặp source–billing type không.
- Source item và item category có đúng không.
- Partner, pricing hoặc dữ liệu bắt buộc đã đủ chưa.
- Có khóa đồng thời, dữ liệu thay đổi hoặc job khác đang xử lý không.
- Có temporary/preliminary document đang trong quy trình liên quan không.
- Có cancellation/rebilling làm source state khác dự đoán không.

Không tự chọn billing type khác để vượt lỗi nếu chưa xác nhận đúng luồng. Một pro forma tạo được không thay invoice có liên quan FI.

### 6.7. Billing đã tạo nhưng chưa FI

Sau khi có billing number, chuyển sang kiểm tra billing status và journal entry. Nguyên nhân có thể là thiết lập chưa automatic post, posting block hoặc lỗi accounting interface, account determination, pricing, quyền.

Manage Billing Documents nêu riêng trạng thái To be posted và Incomplete, cùng các nguyên nhân không tạo journal entry. Vì vậy, không tìm lại cùng source trong due list rồi tạo invoice mới để giải quyết lỗi FI. [SAP Help – Manage Billing Documents](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/d2185b549a8c8e4ce10000000a4450e5.html?locale=en-US&q=Schedule+Sales+Document+Output)

Nếu account determination lỗi, đọc group của payer/material và analysis theo đúng billing. Nếu account đã tìm được nhưng FI chặn, kiểm tra G/L/company code, kỳ, assignment và validation tương ứng. Giao đúng SD/FI owner, không sửa record ngẫu nhiên.

### 6.8. Cancellation mở lại nguồn

Invoice từng được tạo không bảo đảm source đã được bill ở hiện trạng. Khi cancellation, nguồn billable có thể mở lại để lập đúng. Cần tính active/effective billing và xem replacement.

Trong phạm vi Manage Billing Documents – Version 2, SAP mô tả cancellation vô hiệu hóa billing và có thể tạo đối ứng FI; source mở lại cho billing. Trường hợp gốc chưa posted và trường hợp đã posted cần kiểm tra riêng. [SAP Help – Functional Details: Manage Billing Documents – Version 2](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/e097b4d95c9946d49f48bba5ddfd61b3.html)

Không đánh dấu “đã invoice” chỉ vì tìm được một số billing lịch sử đã canceled. Cũng không trừ quantity của credit memo giảm giá khỏi lượng invoice như thể đó là hủy billing quantity.

## 7. “Chứng từ chưa hoàn tất” sau khi đã FI

### 7.1. Output chưa gửi

Nếu invoice đã FI mà output lỗi, việc cần làm là kiểm tra output type, channel, recipient, form và log theo quy trình. Gửi lại hoặc xử lý output không phải tạo shipment/invoice mới.

Phân biệt PDF preview với output cuối cùng và trạng thái gửi. Đã có PDF không tự chứng minh khách đã nhận, còn output Completed không tự chứng minh khách đã thanh toán.

### 7.2. AR chưa clearing

Invoice posted tạo nghĩa vụ FI theo quy trình, nhưng payment và clearing thuộc lớp khác. Hàng đã bill đủ và FI hoàn tất vẫn có thể còn AR mở theo hạn. Không đưa tất cả AR chưa thu vào danh sách “hàng chưa hóa đơn”.

Nếu báo cáo yêu cầu toàn order-to-cash, giữ cột due date/payment/clearing riêng. Nếu chỉ kiểm tra billing backlog, đưa phần này vào follow-up phù hợp, tránh làm sai mẫu số backlog.

### 7.3. Phần kho, POD hoặc sai lệch vẫn còn

Một invoice posted không tự đóng mọi ngoại lệ giao hàng. Có thể còn tranh chấp quantity, carrier claim hoặc dữ liệu receiver chưa đầy đủ. Theo dõi chúng riêng với scope closure rõ.

Không dùng invoice để chứng minh khách nhận đủ hoặc quyền sở hữu đã chuyển tại một thời điểm. Các kết luận đó cần bằng chứng và thiết kế thương mại/kế toán tương ứng.

## 8. Tình huống chính: đối chiếu danh mục hàng đã xuất tại cuối kỳ

### 8.1. Dữ kiện và giả định

Ca B10-A độc lập, không liên quan dữ liệu các bài khác. Doanh nghiệp kiểm tra tại **31/12/2026 18:00, Asia/Saigon, UTC+7**. Mọi dữ liệu trong bảng đã khả dụng và được đối chiếu trước cutoff.

Giả định:

- Một company code, một sales organization và một phạm vi kho.
- Cùng một vật tư và đơn vị EA để được phép cộng quantity.
- Tồn đầu 500 EA; chỉ có các GI/reversal trong bảng, không có biến động khác.
- Các item relevant dùng delivery-related quantity billing, đơn giá 100.000 VND/EA.
- Không thuế, discount, phí, ngoại tệ, returns, credit/debit memo hoặc thay đổi giá.
- Item F là giao không thu tiền và không billing relevant theo thiết kế đã duyệt.
- Chỉ J dùng POD gate trong ca; các item khác không có POD gate.
- Partial billing của G được thiết kế cho phép và amount theo quantity thực bill.
- Các GI và cancellation nêu đã có chứng từ đúng; chưa có payment hoặc clearing.
- Quantity invoice bị hủy không được tính vào active billing.
- Giá trị hàng chưa billing được tính ước tính theo 100.000 VND/EA, không phải revenue posted hoặc bút toán accrual.

Các nhãn A–J là delivery item khác nhau. Không dùng số A–J làm số SAP.

| Item | Ngày PGI gốc | PGI gốc | Đảo PGI đến cutoff | GI thuần | Billing relevant | Ngày đến hạn billing của ca |
|---|---|---:|---:|---:|---|---|
| A | 29/12 | 50 | 0 | 50 | Có | 29/12 |
| B | 28/12 | 30 | 0 | 30 | Có | 28/12 |
| C | 27/12 | 20 | 0 | 20 | Có | 27/12 |
| D | 29/12 | 40 | 0 | 40 | Có | 29/12 |
| E | 30/12 | 25 | 0 | 25 | Có | 02/01/2027 |
| F | 28/12 | 10 | 0 | 10 | Không | Không áp dụng |
| G | 26/12 | 35 | 0 | 35 | Có | 26/12 |
| H | 28/12 | 15 | 15, đảo ngày 30/12 | 0 | Có theo loại item, nhưng GI thuần 0 | Không còn lượng đang chờ trong ca |
| I | 25/12 | 20 | 0 | 20 | Có | 25/12 |
| J | 30/12 | 10 | 0 | 10 | Có, POD gate | 30/12 |

“Ngày đến hạn” là dữ kiện đã được xác nhận của ca, không suy ra từ ngày PGI. Việc J đã đến ngày nhưng chưa đủ POD không có nghĩa sẵn sàng tạo billing.

### 8.2. Trạng thái billing và FI tại cutoff

| Item | Dữ kiện hiện trạng |
|---|---|
| A | Có invoice active 50 EA, 5.000.000 VND; đã FI đúng |
| B | Chưa có invoice; dữ liệu đủ, không block, đủ điều kiện và đã đến hạn |
| C | Chưa có invoice; billing block đang giữ để kiểm tra điều kiện thương mại |
| D | Có invoice active 40 EA, 4.000.000 VND; chưa FI do account determination lỗi |
| E | Chưa có invoice; dữ liệu đủ nhưng billing date 02/01 chưa đến |
| F | Không billing relevant; không có invoice là đúng thiết kế |
| G | Có invoice active và FI cho 20 EA, 2.000.000 VND; 15 EA còn lại chưa billing, đã đến hạn và đủ điều kiện |
| H | GI 15 EA đã đảo đầy đủ; chưa có invoice |
| I | Từng có invoice 20 EA, 2.000.000 VND đã FI; invoice đó đã bị full cancellation, FI đối ứng đã hoàn tất; chưa có replacement, source mở lại và đủ điều kiện |
| J | Chưa invoice; chờ xác nhận POD theo gate giả định; chưa đủ điều kiện tạo billing |

Trong ca, C chỉ có billing block, không incompletion. D chỉ có lỗi account determination đã xác định. J không được tự xác nhận POD nếu chưa đủ bằng chứng. Việc nêu nguyên nhân riêng giúp người học không cần tự bịa dữ kiện.

### 8.3. Đối chiếu quantity GI và tồn

~~~text
PGI gốc
  = 50 + 30 + 20 + 40 + 25 + 10 + 35 + 15 + 20 + 10
  = 255 EA

Đảo PGI = 15 EA

GI thuần = 255 – 15 = 240 EA

Tồn cuối trong ca = 500 – 240 = 260 EA

GI thuần không billing relevant = F: 10 EA

GI thuần relevant cho đối chiếu billing
  = 240 – 10
  = 230 EA
~~~

H giữ lịch sử PGI và reversal, nhưng không còn 15 EA GI thuần để gọi là hàng đang chờ billing. F vẫn là hàng xuất thực trong ca và làm giảm tồn, nhưng không phải 10 EA backlog invoice.

Không lấy 255 EA nhân 100.000 rồi gọi là doanh thu chưa lập hóa đơn: lượng gốc gồm phần đã đảo, phần không thu tiền và phần đã billing.

### 8.4. Tách lượng billing active và lượng đã FI

~~~text
Lượng active billing
  = A50 + D40 + G20
  = 110 EA

Lượng active billing đã FI
  = A50 + G20
  = 70 EA

Lượng có billing active nhưng chưa FI
  = D40
  = 40 EA

Lượng relevant chưa có billing active
  = 230 – 110
  = 120 EA
~~~

Invoice cũ của I đã bị hủy toàn bộ nên không nằm trong active billing. Vẫn giữ invoice và cancellation để chứng minh tác động thuần của cặp đó là 0 trong ca.

Nếu chỉ đếm “I từng có invoice” như 20 EA đã hoàn tất, lượng chưa billing sẽ bị báo thiếu 20 EA. Nếu đếm cả invoice D như chưa tạo, nhóm chưa billing lại bị báo thừa 40 EA.

### 8.5. Phân nhóm 120 EA chưa có billing active

| Nhóm | Item/phần lượng | Quantity | Giá trị ước tính theo ca |
|---|---|---:|---:|
| Đã đến hạn, đủ điều kiện, chờ tạo | B30 + G15 + I20 | 65 EA | 6.500.000 |
| Đã đến ngày nhưng đang có gate/block | C20 + J10 | 30 EA | 3.000.000 |
| Chưa đến ngày billing | E25 | 25 EA | 2.500.000 |
| Tổng chưa có billing active |  | 120 EA | 12.000.000 |

“Gate/block” ở đây gồm hai nguyên nhân khác nhau: C cần quyết định thương mại; J cần hoàn tất POD theo quy trình. Giữ chúng thành hai dòng owner riêng dù được gộp số để đối chiếu.

Tổng hàng relevant chưa có billing có thể được báo là 120 EA. Nếu dùng từ “backlog đã đến hạn”, phải công bố định nghĩa: trong ca gồm 95 EA đã đến ngày, tách 65 EA ready và 30 EA còn điều kiện. Không đưa E25 vào overdue chỉ vì đã PGI.

### 8.6. Đối chiếu value

~~~text
Giá trị tham chiếu GI relevant
  = 230 × 100.000
  = 23.000.000 VND

Active billing
  = 110 × 100.000
  = 11.000.000 VND

Trong đó:
  Đã FI = 70 × 100.000 = 7.000.000
  Chưa FI = 40 × 100.000 = 4.000.000

Chưa có active billing
  = 120 × 100.000
  = 12.000.000

Đối chiếu:
  23.000.000
  = 7.000.000 đã FI
    + 4.000.000 có billing chưa FI
    + 12.000.000 chưa có active billing
~~~

23.000.000 là giá trị tham chiếu của phạm vi ca, không phải doanh thu FI đã posted. 12.000.000 là ước tính lượng chưa billing theo giá cố định của bài, không phải một journal entry phải tự tạo.

Khoảng cách từ giá trị tham chiếu đến FI đã hoàn tất là 16.000.000, gồm 12.000.000 chưa billing và 4.000.000 đã có billing nhưng chưa FI. Hai nhóm cần hành động khác nhau, không được tạo invoice cho toàn 16 triệu.

### 8.7. Tuổi tồn đọng: công bố mốc tính

Ca dùng số ngày lịch theo ngày, không tính giờ làm việc:

~~~text
Tuổi từ PGI = Ngày cutoff 31/12 – Ngày PGI
Tuổi đến hạn = Ngày cutoff – Ngày đến hạn, chỉ áp phần đã đến ngày
~~~

| Item/phần | Tuổi từ PGI | Tuổi đến hạn trong ca | Kết luận |
|---|---:|---:|---|
| B30 | 3 ngày | 3 ngày | Ready backlog |
| C20 | 4 ngày | 4 ngày | Block, cần owner release đúng quy trình |
| G15 | 5 ngày | 5 ngày | Partial còn mở |
| I20 | 6 ngày | 6 ngày | Reopened sau cancellation |
| J10 | 1 ngày | 1 ngày | Chờ POD |
| E25 | 1 ngày | Chưa đến hạn | Theo dõi tương lai |

Đối với I, có thể cần thêm “tuổi từ khi mở lại” để đo hiệu suất xử lý rebilling. Không thay tuổi gốc bằng tuổi mở lại mà không nêu; hai chỉ tiêu trả lời hai câu hỏi khác nhau.

D đã có invoice nhưng chưa FI nên cần tuổi từ lúc tạo billing hoặc lúc đủ điều kiện release FI, không gọi đó là tuổi “chưa tạo invoice”.

### 8.8. Danh sách hành động

| Phần | Owner trong ca | Hành động cần làm | Evidence đóng |
|---|---|---|---|
| B30 | Billing clerk | Xử lý nguồn đủ điều kiện theo lịch | Invoice active đúng quantity/value, FI đọc lại |
| C20 | Sales/commercial approver | Kiểm tra điều kiện và quyết định block | Release có căn cứ hoặc quyết định tiếp tục giữ; sau đó billing nếu được phép |
| D40 | SD/FI | Sửa nguyên nhân account determination đúng phạm vi | Analysis đúng và journal entry của invoice hiện có |
| E25 | Billing planning | Giữ lịch 02/01 và giám sát đến hạn | Không coi là overdue; kiểm tra sau ngày hẹn |
| F10 | Chủ thiết kế và kiểm tra | Xác nhận không relevant | Căn cứ item/process; không tạo invoice |
| G15 | Billing clerk | Bill đúng phần còn lại | Invoice không trùng 20 EA đã bill, tổng 35 |
| H | Kho/kiểm chứng | Giữ PGI/reversal đúng quan hệ | GI thuần 0; không invoice cho phần đã đảo |
| I20 | Billing clerk/FI | Rebill sau khi kiểm tra cancellation và các điều chỉnh | Replacement đúng nguồn, FI đúng, không duplicate |
| J10 | Logistics/POD owner | Hoàn tất xác minh và POD theo quy trình | Gate đạt; sau đó billing/FI nếu đủ điều kiện |

Không gỡ C block thay owner, không xác nhận J POD chỉ để hết backlog và không tạo invoice mới cho D.

### 8.9. Đọc lại sau xử lý ngày 01/01

Giả định bổ sung độc lập cho bước follow-up:

- B30, G15 và I20 đã tạo billing đúng và posted.
- C20 được người có quyền giải quyết điều kiện, release và billing/FI hoàn tất.
- J10 có bằng chứng được xác minh, POD được xác nhận đúng, billing/FI hoàn tất.
- D40 sửa account determination và invoice hiện có được FI thành công.
- E25 vẫn chưa đến ngày 02/01.
- Không thay đổi GI, giá, relevance, cancellation hay payment.

Đến 01/01/2027 12:00:

~~~text
Billing mới cho phần chưa có
  = 30 + 15 + 20 + 20 + 10
  = 95 EA

Active billing hiện tại = 110 + 95 = 205 EA

Đã FI hiện tại
  = 70 đã có + 95 mới + D40 được release
  = 205 EA

Còn chưa billing = E25 EA

Giá trị đã FI theo ca = 205 × 100.000 = 20.500.000
Giá trị còn chưa đến hạn = 25 × 100.000 = 2.500.000

Đối chiếu = 20.500.000 + 2.500.000 = 23.000.000
~~~

Không viết lại snapshot 31/12 thành đã FI 20,5 triệu. Giữ snapshot cũ và ghi follow-up với thời điểm mới. Posting date thực tế của các chứng từ mới phải được đọc đúng, không tự backdate về cuối tháng để làm báo cáo đẹp.

### 8.10. Báo cáo ngắn cho người điều phối

Tại cutoff đầu:

> Danh mục có GI thuần 240 EA, trong đó 230 EA billing relevant và 10 EA không relevant. Có active billing 110 EA: 70 EA đã FI, 40 EA chờ sửa lỗi account determination. Còn 120 EA chưa active billing: 65 EA ready, 30 EA chờ block/POD, 25 EA chưa đến ngày. H có GI thuần 0 sau đảo; I20 đã mở lại sau cancellation và chưa replacement.

Sau follow-up:

> Đến 01/01 12:00, active billing và FI đã đối chiếu cho 205/230 EA relevant. Còn E25 EA, giá trị tham chiếu 2.500.000 VND, chưa đến ngày 02/01. Không có payment/clearing trong ca; phần AR không được coi đã hoàn tất.

## 9. Các tình huống độc lập cần đổi cơ sở đối chiếu

### 9.1. POD quantity khác GI quantity

Ca B10-B: GI 40 EA, khách nhận 38 EA có bằng chứng. Giả định thiết kế dùng POD relevant và billing theo quantity POD sau xác nhận. Lượng thiếu 2 EA đã ghi nhận, POD được xác nhận, invoice 38 EA đã posted. Chưa có điều chỉnh kho hoặc giá trị nào khác.

Nếu lấy 40 trừ 38 rồi gọi 2 EA là “bỏ sót invoice”, kết luận có thể sai. Cần tách:

- GI thực tế 40 EA theo chứng từ.
- Billing basis được xác nhận 38 EA theo thiết kế ca.
- Invoice/FI cho 38 EA.
- Sai lệch thiếu 2 EA và công việc xử lý tiếp.

2 EA thiếu không tự trở lại tồn kho và không tự trở thành lượng phải invoice thêm. Giao Logistics/FI xử lý nguyên nhân và quantity/value theo quy trình. Với ca này, không áp đẳng thức GI relevant = billing + backlog mà bỏ qua phần chênh lệch có căn cứ.

### 9.2. Một order chưa giao hết nhưng delivery đã bill đủ

Ca B10-C: order 70 EA; delivery đầu 45 EA đã PGI và được invoice/FI đầy đủ. Phần 25 EA còn lại chưa có delivery, chưa bị hủy và vẫn là nghĩa vụ giao.

Kết luận: không có backlog invoice trên 45 EA đã xuất trong ca, nhưng order còn nghĩa vụ giao 25 EA. Không đưa 25 EA vào “hàng đã xuất chưa invoice” vì chưa xuất; không đóng toàn order chỉ vì delivery đầu đủ billing.

Nếu phần 25 EA được hủy đúng thẩm quyền trong một biến thể riêng, ghi thực hiện 45 EA và hủy 25 EA. Không báo đã giao/bill 70 EA chỉ vì phần mở bằng 0.

### 9.3. Một nguồn có nhiều invoice

Ca B10-D: một delivery 60 EA đã GI, invoice thứ nhất 25 EA, thứ hai 20 EA; cả hai active và FI. Còn 15 EA chưa invoice, đủ điều kiện.

Cần cộng billing quantity theo đúng item reference: 25 + 20 = 45, còn 15. Việc có một invoice hoặc có billing status tổng quát chưa đủ để kết luận đủ 60.

Nếu một invoice chứa item khác không thuộc delivery này, không lấy tổng header để gán hết cho nguồn. Kiểm tra material, UoM và quan hệ item trước.

### 9.4. Một invoice hội tụ nhiều nguồn

Ca B10-E: delivery E1 20 EA và E2 30 EA cùng được invoice trong một billing document, amount 5.000.000 theo giá 100.000/EA. Các billing item truy được 20 và 30 EA.

Có một invoice không có nghĩa một delivery còn thiếu invoice. Ngược lại, khi join invoice header 5 triệu vào hai delivery rồi cộng, báo cáo có thể sai thành 10 triệu. Dùng item amount hoặc phương pháp phân bổ được xác nhận.

Nếu invoice bị split thành hai do trường header khác nhau, không mặc định lỗi. Kiểm tra split/convergence theo requirement; vấn đề cần giải quyết là nguồn có được cover đủ và đúng không, không phải số invoice càng ít càng tốt.

### 9.5. Order-related hoặc amount-based billing

Ca B10-F: một dịch vụ có sales order item theo billing plan; không có GI vật tư làm cơ sở lượng. Ngày billing plan đến hạn 30%, còn 70% chưa đến.

Báo cáo “hàng xuất chưa invoice” dựa GI không bao phủ được ca này. Nếu mục tiêu mở rộng sang toàn billing backlog, cần một tập source khác theo order/billing plan, amount và milestone. Không ép quantity EA hoặc ngày PGI vào dịch vụ.

Tách KPI của luồng này hoặc công bố cách quy đổi value. Không cộng 30% plan với 30 EA hàng hóa như cùng đơn vị.

### 9.6. Zero-value và free-of-charge cần căn cứ

Một item 0 VND có thể không cần invoice, hoặc có thể vẫn cần chứng từ theo thiết kế. Không tự loại chỉ bằng amount=0.

Kiểm tra item category, billing relevance, pricing và yêu cầu nghiệp vụ. Nếu được xác nhận không relevant, lưu căn cứ; nếu expected có billing với zero value, theo dõi bằng count/status chứ không bỏ vì value bằng 0.

Một báo cáo chỉ xếp ưu tiên theo value có thể bỏ quên nhiều chứng từ 0 VND đang ảnh hưởng chuỗi nghiệp vụ. Giữ thêm số item và tuổi.

### 9.7. Tích hợp chưa đồng bộ hoặc timeout

Ca B10-G: job gửi yêu cầu tạo invoice cho một source; nguồn báo timeout nhưng chưa biết đích đã tạo billing hay chưa.

Trước retry:

1. Giữ source/item, request/correlation ID, timestamp và job/run.
2. Kiểm tra trạng thái thông điệp và ý nghĩa ACK.
3. Tìm billing đích theo quan hệ được hệ thống cung cấp.
4. Kiểm tra temporary/saved/canceled và FI status.
5. Nếu đã tạo đúng, xử lý phản hồi/đồng bộ; không tạo lại.
6. Nếu chưa có và thực sự lỗi, dùng cơ chế retry chống trùng của triển khai.
7. Đọc lại source, billing và FI sau xử lý.

ACK tiếp nhận không tự chứng minh invoice saved hoặc FI posted. Chỉ có “yêu cầu đã gửi” cũng chưa đủ để giảm backlog.

### 9.8. Báo cáo hiện tại và lịch sử khác nhau

Ca B10-H: một invoice được tạo ngày 02/01 nhưng tham chiếu delivery PGI 30/12. Báo cáo hiện tại có invoice; snapshot chốt 31/12 trước khi tạo thì chưa có.

Giữ cả hai kết luận theo cutoff. Không dùng date field bị backdate để suy rằng billing đã tồn tại trong hệ thống tại cutoff nếu mục tiêu là “thông tin đã biết lúc đó”. Phải tách billing/posting date khỏi creation/availability time khi điều tra.

Tương tự, một PGI bị đảo sau cutoff có thể thuộc GI thuần hiện tại 0 nhưng snapshot cũ vẫn có PGI hợp lệ tại thời điểm đó. Giữ lịch sử và phiên bản, không âm thầm thay số cũ.

## 10. Quy trình thực hành theo từng lớp

### 10.1. Chuẩn bị và khóa định nghĩa

Chọn phạm vi nhỏ trước khi mở rộng:

- Một company code/sales organization/shipping point.
- Một nhóm process và các type/category được tính.
- Cutoff, timezone, currency và cơ sở tuổi.
- Đơn vị item, quantity, value và count.
- Định nghĩa active billing, posted FI và cách xử lý cancellation.
- Các scope loại trừ hoặc cần bảng riêng.
- Owner dữ liệu và người xử lý của từng lớp.

Nếu cần theo dõi cả hàng xuất, order-related services và billing plan, dựng ba nhánh source rồi hợp nhất ở lớp báo cáo với định nghĩa rõ. Không dùng một công thức lượng duy nhất cho tất cả.

### 10.2. Bước 1 — Lấy tập GI và đối chiếu nguồn

Lấy delivery item đúng phạm vi. Ghi quantity/UoM, material, order/item, GI status và material document liên quan. Kiểm tra đảo đến cutoff.

Đếm item và tổng quantity trong từng đơn vị. Nếu một vật tư có BOX/EA, quy đổi theo dữ liệu đúng của giao dịch trước khi cộng. Không cộng các đơn vị không tương đương.

Giữ các item GI thuần 0 thành danh sách lịch sử có căn cứ nếu cần giải thích, thay vì xóa không dấu vết.

### 10.3. Bước 2 — Xác định nguồn và lượng/value phải billing

Kiểm tra item category, relevance và source billing. Tách no-charge/nonrelevant theo quyết định; kiểm tra billing plan/POD hoặc quantity basis khác.

Nếu phải suy giá trị chưa invoice, ghi nguồn đơn giá và giả định: từ order, condition hiện hành hay giá cuối đã duyệt. Chưa tạo invoice thì value có thể chỉ là estimate; không nhãn thành posted revenue.

### 10.4. Bước 3 — Tìm billing hiện có và cancellation

Từ source item truy billing item, đọc lượng, amount, currency, category và status. Kiểm tra cancellation và replacement; giữ cả lịch sử để tính hiệu lực hiện tại.

Không chỉ dùng VF05 hoặc danh sách invoice có một số rồi dừng. Cần biết hóa đơn đó có cover đúng item/quantity và còn hiệu lực hay không.

Với nhiều source/many-to-many, kiểm tra join cardinality. Một kiểm tra kỹ thuật có ích là đối chiếu tổng billing từ báo cáo item với tổng chứng từ nguồn sau khi chọn đúng phạm vi; chênh lệch cần giải thích trước khi phát hành kết quả.

### 10.5. Bước 4 — Đọc điều kiện của phần chưa billing

Với phần relevant chưa có billing, xác định:

1. Đã đến ngày/mốc chưa?
2. Có billing block ở header/item/plan date không?
3. Có incompletion ảnh hưởng billing không?
4. Có POD gate hoặc quantity chưa xác nhận không?
5. Source type và copy/pricing có phù hợp không?
6. Source có trong due list khi dùng filter đúng không?
7. Log creation gần nhất báo gì?

Không gỡ tất cả block để chạy thử trong hệ thống nghiệp vụ. Chẩn đoán và giao owner trước, chỉ thao tác khi trong kịch bản/quyền được giao.

### 10.6. Bước 5 — Kiểm tra job hoặc phiên xử lý

Đọc selection parameter, timezone, planned/actual run, kết quả và log item. Nếu job chạy bằng user khác, kiểm tra phạm vi quyền của job và của người đang xem.

Danh sách đầu vào và danh sách kết quả cần được nối bằng source. Nếu 100 item được chọn và 98 được tạo, chỉ ghi “98 thành công, 2 cần điều tra” khi đã xác minh không có split/convergence làm count khác ý nghĩa.

Không dùng số invoice bằng số source làm tiêu chí phổ quát, vì một invoice có thể gộp nguồn hoặc một nguồn có thể có nhiều billing.

### 10.7. Bước 6 — Kiểm tra billing chưa FI

Lập danh sách riêng từ billing đã tạo, gồm To be posted, Incomplete hoặc Posting Error theo công cụ. Xác nhận accounting relevance trước khi yêu cầu journal entry.

Đọc message cụ thể và phân loại:

| Quan sát | Hướng kiểm tra |
|---|---|
| Auto posting không bật hoặc posting block chủ động | Quy trình review/release và người có quyền |
| Account determination lỗi | Group/key/record thực tế và FI account |
| Pricing incomplete | Condition/data thiếu và requirement |
| FI kỳ đóng | Posting date/kỳ và quyết định kế toán |
| Assignment/validation lỗi | FI/CO owner, nguồn dữ liệu đúng |
| Quyền/interface lỗi | User/service và trạng thái đích |

SAP cung cấp khả năng release/post billing trong Manage/Change Billing Documents và thông báo lý do nếu không chuyển FI được. Khi thành công, cần kiểm tra journal entry đã tạo và status. Không chỉ giữ ảnh nút Release được bấm. [SAP Help – Posting Billing Documents to Financial Accounting](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/b170b6535fe6b74ce10000000a174cb4.html)

### 10.8. Bước 7 — Đọc FI và output theo mục tiêu

Mở journal entry liên quan, kiểm tra company code/year/document key, payer, account, amount, currency, ngày và debit/credit. Nếu mục tiêu bao gồm output, mở output/log riêng.

Không yêu cầu journal entry cho một pro forma không accounting relevant chỉ để tất cả dòng có màu xanh. Không gọi invoice posted nhưng output lỗi là chưa tạo invoice.

Nếu mục tiêu có collection, đọc AR/clearing theo một nhánh riêng; không đưa khoản chưa thu vào quantity invoice còn thiếu.

### 10.9. Bước 8 — Giao việc có tiêu chí đóng

Mỗi dòng ngoại lệ cần: source/billing, phần quantity/value, nguyên nhân đã xác minh hoặc giả thuyết, evidence, owner, hạn và kết quả cần đọc lại.

Ví dụ:

> B10-D, invoice 40 EA/4.000.000 VND đã tồn tại, chưa FI do account determination. SD/FI kiểm tra group/key và record; đóng khi journal entry của invoice hiện có đúng account/amount. Không tạo invoice mới.

Nếu chưa xác định nguyên nhân, ghi “đang điều tra” và bước chẩn đoán tiếp theo. Không gán lỗi dữ liệu chủ chỉ vì đó là nguyên nhân hay gặp.

### 10.10. Bước 9 — Đối chiếu sau hành động

Sau release block, completion dữ liệu, tạo billing hoặc release FI:

1. Refresh source và đối chiếu phần lượng còn lại.
2. Đọc số billing saved thực sự.
3. Kiểm tra cancellation/duplicate.
4. Đọc FI result nếu relevant.
5. Kiểm tra output nếu thuộc scope.
6. Ghi thời điểm và bằng chứng đóng.
7. Tái tính tổng bucket, bảo đảm không mất hoặc nhân lượng/value.

Không đóng bằng ghi chú “đã nhờ xử lý”. Phải thấy kết quả đích hoặc quyết định hợp lệ tiếp tục chờ.

### 10.11. Bước 10 — Phát hành snapshot và giữ lịch sử

Báo cáo nên có:

- Phạm vi và cutoff.
- GI gốc, reversal và GI thuần.
- Nonrelevant và relevant theo cơ sở đúng.
- Active billing/FI/pending FI.
- Unbilled theo ready/gate/future.
- Value thực tế hoặc estimate được phân biệt.
- Ngoại lệ lớn nhất, tuổi và owner.
- Giới hạn nguồn/quyền và bản cập nhật sau cutoff.

Nếu phát hiện dữ liệu sai sau phát hành, lập bản điều chỉnh có lý do. Không âm thầm thay số snapshot khiến không ai tái hiện được quyết định cũ.

## 11. Chỉ số vận hành và ưu tiên xử lý

### 11.1. Đặt tên chỉ số đúng đối tượng

| Chỉ số đề xuất | Cần công bố | Điều không được suy ra |
|---|---|---|
| GI relevant chưa active billing | Process, cutoff, quantity basis và cancellation rule | Tất cả đều đến hạn hoặc là thất thoát doanh thu |
| Ready backlog | Đủ điều kiện nào, ngày/mốc nào đã đạt | Mọi item blocked đều ready |
| Gated backlog đã đến ngày | Block/POD/incompletion nào, owner và hạn | Được phép bỏ gate để billing ngay |
| Có billing chưa FI | Accounting relevance, status và amount basis | Cần tạo invoice mới |
| Output còn lỗi | Channel/type/log và invoice liên quan | FI chưa posted |
| Tỷ lệ billing coverage | Mẫu số source/quantity/value, thời điểm | Mọi process có thể dùng cùng quantity formula |
| Tuổi ngoại lệ | Mốc bắt đầu, ngày lịch hay giờ làm việc | Tuổi từ PGI luôn là tuổi quá hạn billing |
| Reopened sau hủy | Nguồn mở lại, lý do và replacement | Từng có invoice là đã hoàn tất |

Không gọi ước tính unbilled value là “doanh thu thất thoát” nếu chưa xác định entitlement, giá, chính sách revenue recognition và khả năng thu. Có thể dùng “giá trị tham chiếu cần theo dõi” với giả định rõ.

### 11.2. Count, quantity và value cần cùng tồn tại

Count giúp thấy nhiều chứng từ nhỏ bị treo. Quantity giúp kiểm tra cover theo item. Value giúp ưu tiên tài chính. Ba chỉ số có thể cho thứ tự khác nhau.

Ví dụ, một item 0 VND có thể không ảnh hưởng value nhưng đang chặn chuỗi chứng từ; một invoice 4 triệu chưa FI có value cao dù quantity chỉ vài đơn vị. Không chỉ xếp hạng bằng count hay value.

Khi cộng value, dùng cùng currency hoặc reporting currency có quy tắc. Không cộng EA giữa vật tư không tương đương để gọi là tỷ lệ cover nghiệp vụ; tổng quantity chỉ có ý nghĩa trong phạm vi phù hợp.

### 11.3. Dùng tuổi để giao việc, không che nguyên nhân

Một item đã PGI 10 ngày nhưng billing date còn 5 ngày mới đến không phải overdue theo ngày billing. Nó vẫn có thể cần theo dõi vì thời gian từ GI dài, nhưng phải đặt tên đúng.

Nên giữ các mốc:

~~~text
Ngày PGI
Ngày đến hạn/mốc đủ điều kiện theo quy trình
Ngày đủ điều kiện thực tế
Ngày tạo billing
Ngày FI posted
Ngày output hoàn tất
Ngày clearing nếu scope có
~~~

Từ đó có thể đo:

- PGI → billing creation.
- Đủ điều kiện → billing creation.
- Billing creation → FI.
- FI → output.
- Đến hạn thanh toán → clearing.

Không trộn các khoảng thành một “thời gian xử lý” không rõ bắt đầu/kết thúc.

### 11.4. Phân loại nguyên nhân chính và nguyên nhân phụ

Một source có thể vừa bị block vừa thiếu dữ liệu. Nếu báo cáo cần các nhóm không chồng lấn, quy định một nguyên nhân chính theo thứ tự ưu tiên, đồng thời giữ danh sách nguyên nhân phụ.

Ví dụ: primary là “chờ phê duyệt thương mại”, secondary là “thiếu trường thanh toán”. Khi phê duyệt xong, phải kiểm tra dữ liệu còn thiếu trước khi chuyển ready. Không tự đóng toàn item ngay khi một blocker biến mất.

### 11.5. Dòng quyết định trước một hành động

~~~text
Đã chứng minh GI thuần thuộc phạm vi?
  → Chưa: kiểm tra kho/material document.
  → Có: item có relevant và đúng nguồn billing?
      → Không: phân loại có căn cứ.
      → Có: đã có active billing cho phần đang xét?
          → Có: kiểm tra FI, output, AR theo scope.
          → Chưa: đã đến ngày và đủ điều kiện?
              → Chưa đến: theo dõi lịch.
              → Còn gate: xử lý nguyên nhân đúng owner.
              → Ready: xử lý creation, đọc log và kết quả đích.
~~~

Sơ đồ giúp tránh đi thẳng từ PGI sang tạo invoice mà bỏ qua chứng từ đã tồn tại hoặc điều kiện nghiệp vụ.

## 12. Bài tập độc lập

Mỗi bài dưới đây độc lập với ca chính và các bài khác. Chỉ dùng dữ kiện của bài đó; không cộng các quantity/value giữa bài.

### Bài 1 — Phân loại phần chưa hoàn tất

Tất cả là item delivery-related relevant, đã GI đúng và không có cancellation trừ khi nêu rõ.

| Item | Dữ kiện |
|---|---|
| T1 | 18 EA, chưa invoice, đến hạn hôm qua, không block, đủ dữ liệu |
| T2 | 12 EA, chưa invoice, billing date tuần sau |
| T3 | 25 EA, có invoice active 25 EA, chưa FI do lỗi account determination |
| T4 | 16 EA, invoice/FI hoàn tất, output email lỗi |
| T5 | 10 EA, có billing block thương mại còn hiệu lực |
| T6 | 8 EA đã GI rồi đảo đủ 8 EA, chưa invoice |

Yêu cầu:

1. Gán mỗi item vào đúng nhóm công việc.
2. Item nào cần tạo billing sau khi kiểm tra đủ điều kiện?
3. Item nào không được tạo invoice mới chỉ để giải quyết lỗi đang thấy?
4. Có thể cộng cả sáu quantity thành “hàng đã xuất chưa invoice” không?

### Bài 2 — Partial billing và lượng đối chiếu

Ca riêng có tồn đầu 200 EA, một vật tư và một đơn vị. Có PGI gốc 90 EA, trong đó 10 EA đã đảo đầy đủ; không có biến động khác. GI thuần chia:

- 5 EA không billing relevant.
- 50 EA có active billing, trong đó 35 EA đã FI, 15 EA chưa FI.
- Phần relevant còn lại chưa có billing active.
- Đơn giá cố định cho phần relevant là 120.000 VND/EA.
- Không thuế, discount, POD difference, returns hoặc memo.

Yêu cầu:

1. Tính GI thuần và tồn cuối.
2. Tính GI relevant.
3. Tính quantity chưa billing.
4. Tính value active billing, đã FI, pending FI và chưa billing.
5. Kiểm tra đẳng thức value relevant = posted FI + pending FI + unbilled.
6. Vì sao không tạo invoice cho cả pending FI và unbilled?

### Bài 3 — Cancellation mở lại nguồn

Delivery T3 có 24 EA đã GI. Invoice đầu tiên 24 EA đã posted nhưng bị full cancellation; FI đối ứng hoàn tất. Invoice thay thế mới có 15 EA và đã posted. Không có memo, quantity difference hoặc điều kiện khác; partial billing được phép.

Yêu cầu:

1. Active billed quantity là bao nhiêu?
2. Quantity còn chưa active billing là bao nhiêu?
3. Vì sao “đã tìm được invoice 24 EA trong lịch sử” chưa chứng minh hoàn tất?
4. Bằng chứng nào cần có trước khi billing phần còn lại?

### Bài 4 — Ngày billing và cutoff

Delivery T4 PGI 29/12/2026, lượng 30 EA. Billing date đã xác nhận là 03/01/2027. Không có block hoặc lỗi dữ liệu. Cutoff đầu 31/12/2026 18:00. Invoice thực sự được tạo và posted ngày 03/01.

Yêu cầu:

1. Ở cutoff đầu, nên phân loại là gì?
2. Nếu tính tuổi từ PGI theo ngày, là bao nhiêu ngày?
3. Có được gọi tuổi đó là quá hạn billing không?
4. Báo cáo hiện tại ngày 03/01 có invoice làm snapshot 31/12 tự thay đổi không?
5. Cần giữ những mốc thời gian nào?

### Bài 5 — POD và quantity basis

Ca T5 có PGI 50 EA; bằng chứng khách nhận 48 EA, thiếu 2 EA. Giả định POD gate và billing theo POD quantity, POD đã xác nhận đúng. Invoice active 48 EA đã FI. Chưa có returns, reversal hoặc adjustment khác.

Yêu cầu:

1. Có tự kết luận thiếu invoice 2 EA không?
2. Các lượng nào cần báo riêng?
3. Tồn có tự tăng 2 EA vì khách chỉ nhận 48 không?
4. Ngoại lệ còn mở thuộc nhóm công việc nào?

### Bài 6 — Job thành công nhưng kết quả chưa rõ

Job billing chọn một khoảng billing date trong một ngày. Nó kết thúc với status Finished. Một source cũ bị block tuần trước mới release hôm nay không thấy invoice. Đồng thời một yêu cầu nguồn khác bị timeout, người dùng muốn chạy lại ngay.

Yêu cầu:

1. Job Finished có chứng minh mọi backlog cũ đã được xử lý không?
2. Cần đọc tham số/log nào?
3. Với source mới release, cần kiểm tra gì về ngày và phạm vi chọn?
4. Với timeout, cần xác minh gì trước retry?
5. Nếu đích đã có invoice đúng nhưng chưa FI, bước tiếp theo thuộc nhóm nào?

## 13. Hướng dẫn tự đối chiếu

### Đáp án bài 1

| Item | Nhóm phù hợp | Hành động |
|---|---|---|
| T1 | Ready, đến hạn chưa billing | Xác nhận source/quantity chưa có invoice rồi xử lý creation |
| T2 | Chưa đến ngày | Theo dõi lịch, không coi overdue |
| T3 | Có billing chưa FI | Sửa nguyên nhân và release invoice hiện có |
| T4 | Billing/FI đạt, output lỗi | Xử lý output; không tạo invoice mới |
| T5 | Gate/block đang giữ | Chủ thương mại xử lý điều kiện, sau đó kiểm tra lại |
| T6 | GI thuần 0 | Giữ lịch sử gốc/đảo, không coi còn 8 EA đang chờ invoice |

Không cộng sáu quantity thành unbilled. T3 đã có invoice, T4 đã FI, T6 GI thuần 0 và T2 chưa đến ngày. T5 chưa billing nhưng còn gate, không ready như T1.

### Đáp án bài 2

~~~text
GI thuần = 90 – 10 = 80 EA
Tồn cuối = 200 – 80 = 120 EA

GI relevant = 80 – 5 = 75 EA

Active billing = 50 EA
Chưa billing = 75 – 50 = 25 EA

Value relevant = 75 × 120.000 = 9.000.000
Active billing = 50 × 120.000 = 6.000.000

Đã FI = 35 × 120.000 = 4.200.000
Pending FI = 15 × 120.000 = 1.800.000
Chưa billing = 25 × 120.000 = 3.000.000

Đối chiếu:
  9.000.000 = 4.200.000 + 1.800.000 + 3.000.000
~~~

Pending FI đã có billing active; tạo thêm invoice có thể trùng. Cần xử lý invoice hiện có. Unbilled là nhóm cần kiểm tra ngày/gate/source rồi mới creation.

### Đáp án bài 3

Active billing hiện tại là 15 EA; còn 24 − 15 = **9 EA** chưa active billing trong giả định của ca.

Invoice cũ 24 EA đã bị hủy và FI đối ứng hoàn tất, nên không còn cover 24 EA theo hiện trạng. Giữ nó trong lịch sử để giải thích source mở lại, không tính như active.

Trước khi bill 9 EA, kiểm tra source/item, quantity basis, status còn mở, invoice thay thế 15 EA, cancellation gốc, không có billing khác hoặc memo ảnh hưởng và các điều kiện đến hạn/gate. Sau đó đọc lại kết quả để tổng active bằng 24, không vượt.

### Đáp án bài 4

Tại 31/12, phân loại “đã GI, relevant, chưa đến ngày billing 03/01”. Tuổi từ ngày PGI là 2 ngày lịch theo quy tắc đề, nhưng chưa phải tuổi quá hạn billing.

Snapshot 31/12 không tự đổi vì invoice được tạo 03/01. Cần giữ PGI date, billing due date, billing creation/billing date, FI posting date, cutoff/extraction time và bản follow-up. Nếu phân tích báo cáo kỳ, đọc ngày/chính sách thực tế, không giả định invoice đã tồn tại từ 31/12.

### Đáp án bài 5

Không tự kết luận 2 EA thiếu invoice. Cơ sở billing được giả định là POD 48 EA và invoice/FI đã cover đủ 48.

Báo riêng GI 50 EA, receipt/POD 48 EA, invoice/FI 48 EA và shortage 2 EA. Lượng thiếu chưa tự trở về kho nên không tự tăng tồn. Ngoại lệ còn lại là xử lý logistics/trách nhiệm và quantity/value theo quy trình, không mặc định creation invoice thêm.

### Đáp án bài 6

Job Finished chỉ cho biết trạng thái job theo công cụ; cần đọc parameter, timezone, khoảng ngày, source type, tổ chức, quyền và item log. Nó không chứng minh bao phủ mọi backlog cũ.

Với source mới release, xác nhận billing date của source có thuộc khoảng chọn không và job có chiến lược quét lại phần quá khứ hay không. Kiểm tra source đủ điều kiện sau release.

Với timeout, giữ correlation/run ID, tìm invoice đích và trạng thái saved/canceled/FI, kiểm tra thông điệp trước retry. Nếu invoice đúng đã tồn tại nhưng chưa FI, chuyển sang nhóm pending FI, không tạo lại.

## 14. Mẫu hồ sơ và tiêu chí đóng

### 14.1. Mẫu sổ đối chiếu item

~~~text
SYSTEM / CLIENT / RELEASE:
CUTOFF / MÚI GIỜ / THỜI ĐIỂM TRÍCH XUẤT:
NGƯỜI KIỂM TRA:
PHẠM VI TỔ CHỨC / PROCESS / TYPE:
CURRENCY / UOM / QUY TẮC TỔNG HỢP:

ORDER / ITEM:
DELIVERY / ITEM / MATERIAL:
BILLING RELEVANCE / NGUỒN BILLING:
GI GỐC / MATERIAL DOCUMENT:
REVERSAL / QUAN HỆ / NGÀY:
GI THUẦN:

BILLING BASIS / QUANTITY HOẶC VALUE:
NGÀY ĐẾN HẠN / MỐC:
BLOCK / REASON / LEVEL:
INCOMPLETION / FIELD / TÁC ĐỘNG:
POD HOẶC GATE KHÁC:
QUYẾT ĐỊNH ĐỦ ĐIỀU KIỆN:

BILLING / ITEM / QUANTITY / NET-TAX-GROSS:
CANCELLATION / REPLACEMENT:
ACTIVE BILLING VÀ CÁCH XÁC ĐỊNH:
PHẦN CHƯA BILLING:
BILLING STATUS:
JOURNAL ENTRY / COMPANY CODE / FISCAL YEAR:
AMOUNT / ACCOUNT / POSTING DATE:
OUTPUT / LOG NẾU THUỘC SCOPE:
AR / CLEARING NẾU THUỘC SCOPE:

JOB / RUN / PARAMETER / MESSAGE:
NHÓM NGOẠI LỆ:
VALUE THỰC TẾ HAY ƯỚC TÍNH:
MỐC TUỔI / TUỔI:
OWNER / HẠN / HÀNH ĐỘNG:
EVIDENCE ĐỌC LẠI:
TIÊU CHÍ ĐÓNG / KẾT LUẬN:
~~~

Các tên trường là nội dung hồ sơ đề xuất, không yêu cầu tự tạo toàn bộ trong SAP. Tài liệu evidence có thể ở nhiều ứng dụng, nhưng phải truy được đến cùng đối tượng và thời điểm.

### 14.2. Ma trận evidence

| Kết luận muốn ghi | Evidence tối thiểu |
|---|---|
| Hàng đã GI thuần X | Chứng từ gốc, reversal và quantity/UoM đúng cutoff |
| Item không cần billing | Relevance/process và căn cứ đã xác nhận |
| Chưa đến hạn | Ngày/mốc billing đúng thiết kế, không chỉ PGI date |
| Ready để billing | Source đúng, ngày/gate/data đạt, chưa có active billing cho phần đó |
| Đã tạo invoice | Saved billing number/item/reference, không chỉ TMP/simulation |
| Đã FI | Journal entry thực tế đúng account/amount/currency |
| Đã hủy và mở lại nguồn | Cancellation, FI khi cần, source state và replacement |
| Chỉ còn output | FI đã đạt, output log xác định lỗi |
| Đã clearing | Clearing document/date và item liên quan |
| Hết backlog trong scope | Tổng nguồn đối chiếu đủ các bucket, không mất/trùng, các ngoại lệ đạt tiêu chí |

Nếu evidence chưa đủ, dùng “chưa xác minh” và ghi việc cần làm. Không dùng Not relevant thay cho dữ liệu thiếu; không dùng Completed thay cho journal entry khi accounting relevance chưa được xác định.

### 14.3. Báo cáo tổng hợp ngắn

Mẫu báo cáo nên có số liệu có thể đối chiếu:

> Tại cutoff [thời điểm/múi giờ], phạm vi có GI thuần [X] theo [đơn vị]. Sau khi loại/phân riêng [căn cứ], phần billing relevant là [Y]. Có active billing [A], trong đó FI [B] và pending FI [C]. Phần chưa active billing [D] được chia ready [E], gated [F] và future [G]. Value [thực tế/ước tính] dùng [currency/cơ sở]. Các ngoại lệ ưu tiên là [đối tượng, nguyên nhân, owner, hạn].

Không gộp các value khác currency hoặc các quantity khác đơn vị vào một tổng không có ý nghĩa. Nêu rõ phần chưa có quyền/nguồn để kiểm tra và phạm vi follow-up.

### 14.4. Đóng công việc bằng kết quả đích

“Đã xử lý” cần được thay bằng một kết quả cụ thể:

- Source đã được billing đúng phần còn lại, không duplicate.
- Invoice hiện có đã FI đúng, không tạo invoice thay thế không cần thiết.
- Block tiếp tục giữ theo quyết định có owner và ngày kiểm tra lại.
- Item được phân loại nonrelevant với căn cứ, không phải bị bỏ quên.
- Cancellation và replacement đã đối chiếu đủ lịch sử.
- Output/AR được chuyển đến nhóm theo dõi đúng scope.

Một danh sách đáng tin cậy không nhất thiết có số tồn đọng bằng 0. Nó phải cho biết phần nào thật sự còn việc, phần nào chờ đúng điều kiện và phần nào đã hoàn tất bằng chứng. Khi số liệu GI, billing và FI không khớp, giữ chênh lệch để điều tra thay vì sửa tổng hoặc tạo thêm chứng từ cho các cột bằng nhau.
