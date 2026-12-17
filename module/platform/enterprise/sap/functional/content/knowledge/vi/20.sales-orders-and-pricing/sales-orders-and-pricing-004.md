# Pricing condition, access sequence và pricing procedure

## 1. Mục tiêu: giải thích được nguồn và phép tính của từng thành phần giá

Một sales order hiển thị giá không chứng minh giá đó đúng thỏa thuận. Giá có thể lấy từ record tổng quát thay vì record riêng khách hàng; discount có thể tìm thấy nhưng bị inactive; một condition thống kê có giá trị nhưng không được cộng vào số phải thu; một thay đổi pricing date có thể chọn kỳ giá khác.

Người làm SAP Functional cần trả lời bốn câu hỏi:

1. **Procedure nào được chọn và vì sao?**
2. **Mỗi condition lấy dữ liệu từ đâu?**
3. **Condition được tính trên base nào, theo quantity/unit/currency và thứ tự nào?**
4. **Condition nào thực sự tác động kết quả, condition nào chỉ hiển thị hoặc đã bị loại?**

Bài hướng dẫn đọc chuỗi **procedure determination → condition type → access sequence → condition table/record → phép tính và trạng thái condition → tổng giá**, đồng thời kiểm tra các ngoại lệ về ngày, đơn vị, scale, manual pricing và repricing.

Sau bài học, người học có thể:

- Phân biệt condition type, condition record, condition table và pricing element trong chứng từ.
- Giải thích access order, requirement và exclusive indicator.
- Xác định pricing procedure từ sales area và pricing indicators.
- Đọc step/counter, base, subtotal, mandatory, manual và statistical.
- Tính một ca giá độc lập rồi so expected với actual.
- Dùng pricing analysis để tìm lớp đầu tiên sai và chuẩn bị correction/retest.

Phạm vi là pricing trong SAP S/4HANA Sales. Không lấy pricing schema của Purchasing, pricing của Service hoặc Sales Cloud làm cấu hình thay thế cho sales order nếu chưa xác nhận sản phẩm và tuyến tích hợp. Các mã Z trong bài là đặc tả đào tạo, không phải yêu cầu tạo cấu hình trên production.

## 2. Năm đối tượng của condition technique

| Đối tượng | Vai trò | Ví dụ minh họa |
|---|---|---|
| Condition table | Định nghĩa tổ hợp khóa để tìm/duy trì record | Sales org + channel + customer + material |
| Condition record | Master data có rate, currency/unit, validity và scale nếu có | C100/M100: 1.200.000 VND trên 100 EA |
| Access sequence | Chiến lược tìm records theo thứ tự các accesses | Khách hàng/material trước, giá danh mục sau, giá material cuối |
| Condition type | Định nghĩa tính chất một thành phần giá | Base price, discount, freight, tax hoặc statistical cost |
| Pricing procedure | Sắp thứ tự và liên kết các thành phần/phép tính | Giá gốc → discount → subtotal → freight → tax |

Condition technique tổ chức master data và cách xác định dữ liệu đó. Pricing procedure xác định thứ tự condition types và subtotals để tạo kết quả giá. [SAP — Condition Technique and Pricing](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/7b24a64d9d0941bda1afa753263d9e39/d69fbe532789b44ce10000000a174cb4.html)

### 2.1. Condition type khác condition record

Condition type là định nghĩa, chẳng hạn “giảm giá phần trăm của khách hàng”. Condition record mới chứa giá trị như 10%, khóa khách hàng/nhóm và khoảng hiệu lực.

Tạo condition type mà không có record không tự tạo ra giá. Ngược lại, một record có tồn tại nhưng condition type không nằm trong procedure đang dùng hoặc không được tự động tìm thì chưa chắc tác động sales order.

Không dùng “condition” một cách mơ hồ trong ticket. Hãy ghi rõ:

```text
Condition type: ZD10
Condition record: recordID/khóa/validity/rate
Document condition: SO/item/step/counter/value/status
```

Document condition có thể được tìm tự động, nhập tay, copy từ preceding document hoặc tính bằng logic được hỗ trợ. Không phải mọi dòng hiện trong Conditions đều có một condition record được tìm ở access sequence.

### 2.2. Condition table không phải một bảng giá chung duy nhất

Hai records cùng amount nhưng khác khóa là hai master records khác nhau. Ví dụ:

- S100/D10/C100/M100.
- S100/D10/price list L1/VND/M100.
- S100/D10/M100.

Khóa quyết định phạm vi áp dụng. Nếu thiếu customer trong table tổng quát, nó không trở thành giá riêng customer chỉ vì được tạo trong lúc người dùng nghĩ đến khách đó.

Các số 901/902/903 được dùng trong bộ đào tạo như nhãn table. Không khẳng định chúng có sẵn hoặc được phép tạo cùng số tại mọi hệ thống.

### 2.3. Rate, base và value là ba thông tin khác nhau

| Thuật ngữ trong bài | Ví dụ |
|---|---|
| Rate/condition amount | 1.200.000 VND trên 100 EA hoặc 10% |
| Condition base | 120 EA cho giá theo lượng; 1.440.000 VND cho discount |
| Condition value | 1.440.000 VND giá gốc; −144.000 VND discount |

Không so một percentage rate 10 với amount 144.000 rồi nói hệ thống tính sai. Cũng không lấy giá trên 100 EA làm giá trên 1 EA.

## 3. Procedure determination: chọn bộ quy tắc trước khi tìm giá

### 3.1. Các đầu vào thông thường

```text
Sales organization
+ Distribution channel
+ Division
+ Customer pricing procedure
+ Document pricing procedure
→ Pricing procedure
```

Sales organization/channel/division hợp thành sales area. Customer pricing procedure lấy từ dữ liệu khách hàng theo sales area/context phù hợp; document pricing procedure liên quan loại chứng từ. Cần ghi actual value, không suy từ tên customer hoặc description order type.

SAP mô tả procedure determination theo sales area, customer pricing procedure và document pricing procedure. [SAP — Introducing the Condition Technique](https://learning.sap.com/courses/configuring-pricing-in-sap-s-4hana-sales/introducing-the-condition-technique_dce0f313-dee6-470e-8851-3f1773cb5d45)

### 3.2. Sai procedure là một lỗi khác thiếu record

Nếu procedure đã chọn sai, tìm hoặc tạo thêm record có thể chưa chữa được. Ví dụ:

- Procedure A không có freight condition mà nghiệp vụ cần.
- Procedure B có discount khác và base khác.
- Document pricing indicator bị thay cho một loại order đặc biệt.
- Customer master theo sales area khác với sales area của order.

Đi theo thứ tự: actual pricing context → determination assignment → procedure đang có trong chứng từ → các steps. Không bắt đầu bằng cách thêm một manual price cho mọi order bị thiếu giá.

### 3.3. Item category có liên quan nhưng không thay determination

Item pricing relevance ảnh hưởng việc pricing chạy cho item theo quy trình. Nhưng item category không phải một thành phần thay thế customer/document pricing indicators trong công thức determination thông thường.

Một free item có thể không thu tiền theo cấu hình; một item bị zero price do không pricing là tình huống khác missing record của một item phải có giá. Kiểm tra business intent và item category trước khi kết luận cứ 0 là lỗi.

### 3.4. Giá trong sales order chưa phải công nợ đã hạch toán

Pricing tạo giá trị thương mại của chứng từ. Sales order thông thường trong ca này chưa tự tạo AR. Billing, accounting release và FI postings là các bước tiếp theo cần kiểm chứng riêng.

Một condition có account key trong procedure chưa chứng minh tài khoản doanh thu cụ thể đã được xác định hoặc journal entry đã post. Account determination và billing/accounting controls còn có inputs riêng.

## 4. Access sequence: chiến lược tìm, không phải phép cộng tự động

### 4.1. Những thành phần của một access

| Thành phần | Câu hỏi kiểm chứng |
|---|---|
| Access number/order | Hệ thống tìm ở bước nào trước? |
| Condition table | Tổ hợp khóa nào được dùng? |
| Field source | Giá trị thực của customer/material/org/currency đến từ đâu? |
| Requirement | Access có đủ điều kiện để thực hiện không? |
| Exclusive | Tìm thành công ở bước này có dừng các bước sau trong sequence không? |
| Record validity/status | Có record hợp lệ cho ngày/context đang xét không? |

“Giá riêng trước, giá chung sau” là một chiến lược thường dùng nhưng cần được cấu hình. Tên sequence không tự làm hệ thống chọn giá nhỏ nhất hoặc ưu tiên record mới nhất theo ý người dùng.

### 4.2. Tìm thấy ở đâu và dừng khi nào

Trong bộ bài, các accesses giá đều có **exclusive = Có**. Vì vậy, khi tìm thấy record hợp lệ ở access10, các accesses20/30 không được dùng tiếp cho cùng lần tìm đó.

Không khẳng định mọi access sequence luôn dừng tại record đầu tiên trong mọi cấu hình. Exclusive, requirements và các cơ chế pricing khác phải được đọc thực tế. Cũng không coi exclusive trong một access là điều kiện loại trừ tất cả condition types của procedure.

Ví dụ:

```text
ZPR0 dùng access sequence ZP01:
10: customer/material — tìm thấy record hợp lệ, exclusive
20: price list/material — không dùng tiếp
30: material — không dùng tiếp

Procedure sau đó vẫn có thể xử lý ZD10, ZF00 và các types khác.
```

### 4.3. Không tìm thấy khác không thực hiện

| Kết quả trong analysis | Hướng điều tra |
|---|---|
| Access được thực hiện, không có record | Khóa, ngày, record validity/status và master data |
| Access không được thực hiện do requirement | Requirement/context và lý do business |
| Access không được thực hiện do field chưa có | Nguồn field, item/header context, mapping hoặc thời điểm |
| Đã tìm thấy ở bước exclusive trước | Đây có thể là kết quả đúng của search strategy |
| Type manual-only | Không đòi automatic access chạy |
| Record tìm thấy nhưng condition inactive | Xem exclusion/manual priority/logic khác, không gọi là thiếu record |

Một record được tạo cho đúng material nhưng sai sales org/channel không phải “hệ thống không đọc giá”. Tương tự, user nhìn customer C100 nhưng access dùng một partner role/context khác thì phải kiểm source field thực.

### 4.4. Validity dùng ngày giá phù hợp

Condition record cần hợp lệ theo pricing date/context được dùng. Không mặc định ngày tạo order, ngày yêu cầu giao, ngày billing và pricing date luôn bằng nhau.

Nếu record hết hiệu lực30/06, order tạo02/07 nhưng pricing date30/06 có thể cho kết quả khác order tạo30/06 nhưng pricing date02/07. Cần xem field và rule thực, không chỉ ngày trên tiêu đề tài liệu.

Hai records overlap không được giải quyết bằng suy đoán “record mới nhất luôn thắng”. Xem validity handling, release/deletion status, access và actual trace; sửa master theo quy trình nếu overlap không chủ ý.

### 4.5. Mã standard chỉ là ví dụ tham khảo

Tài liệu SAP có thể dùng PR00, PPR0 hoặc condition types khác theo scope/release. Không thay một mã bằng mã khác chỉ vì description đều là base price.

Trong bài dùng ZPR0, ZD10, ZF00 và ZCST để xác định rõ phép tính đào tạo. Mapping sang type thật phải dựa trên config/record thực tế, không dựa tên giống nhau.


## 5. Pricing procedure: thứ tự, cơ sở tính và trạng thái

### 5.1. Một dòng procedure cần đọc những gì?

| Trường/nhóm | Ý nghĩa thực hành |
|---|---|
| Step và counter | Định vị và sắp thứ tự pricing elements; cùng step có thể có nhiều counters |
| Condition type | Thành phần được phép tại bước đó |
| From/To reference | Cơ sở tham chiếu các bước theo thiết kế |
| Requirement | Điều kiện để bước được xử lý |
| Manual | Kiểm soát nhập tay và tự động tại procedure |
| Mandatory | Cách xử lý khi condition bắt buộc bị thiếu |
| Statistical | Giữ value phục vụ thông tin hoặc xử lý riêng, không cộng như net charge theo thiết kế đó |
| Subtotal | Gom hoặc lưu kết quả trung gian |
| Alternative base/value formula | Thay cách xác định base hoặc value khi được thiết kế |
| Account/accrual key nếu có | Liên kết xử lý accounting, chưa tự là posting |
| Print/display controls | Cách hiển thị hoặc in, khác tác động tính giá |

Một condition 10% có thể cho value khác nếu base là gross goods, goods net hoặc goods cộng freight. Không đổi một field mà bỏ qua condition type và formula/routine.

Tài liệu SAP phân biệt step/counter, type và bước tham chiếu làm base. Kiểm tra đúng semantics khi đọc configuration hoặc API. [SAP — Pricing Procedure Items](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/19d48293097f4a2589433856b034dfa5/5da92750cd2045afb3bd03004f157b75.html)

### 5.2. Subtotal không phải một khoản thu mới

```text
Gross goods 1.440.000
Discount −144.000
Subtotal goods net 1.296.000
Freight +120.000
Subtotal net before tax 1.416.000
```

Không cộng cả gross, discount và hai subtotals vào tổng. Subtotals là kết quả trung gian. Report xuất mọi pricing row phải phân loại dòng trước khi cộng.

### 5.3. Requirement, mandatory và completeness

Requirement quyết định bước/access có được thực hiện trong context không. Mandatory kiểm soát việc thiếu condition cần thiết. Incompletion, message và khả năng tiếp tục quy trình còn phụ thuộc cấu hình.

Không bỏ requirement chỉ để tìm được record. Nếu nó thể hiện quy tắc áp discount cho một nhóm giao dịch, bỏ nó có thể cho giá sai đối tượng.

Khi mandatory price thiếu, kiểm tra thông điệp và status thực. Không khẳng định mọi tenant cấm lưu order giống nhau. Không nhập zero price để làm thông báo biến mất nếu chưa có quyết định thương mại phù hợp.

### 5.4. Manual pricing cần truy vết

Manual condition có thể được cho phép, giới hạn hoặc ưu tiên theo configuration. Cần lý do, người sửa, quyền, limits/approval và đánh giá repricing.

Nếu procedure đặt manual-only, việc condition type có access sequence chưa đủ để automatic search chạy. Không tạo thêm record trước khi hiểu setting này.

Manual price có thể là ngoại lệ được duyệt, nhưng không phải cách mặc định sửa missing master data. Giữ nguồn và lịch sử thay đổi.

### 5.5. Statistical, inactive và excluded

| Thuộc tính/trạng thái | Cách đọc |
|---|---|
| Statistical | Có value cho mục đích riêng, không cộng như net charge theo thiết kế đang xét |
| Inactive | Không đóng góp theo logic hiện tại; cần reason |
| Excluded | Bị loại theo quy tắc cụ thể |
| Manual | Nguồn nhập/cách xử lý, chưa nói active hay statistical |
| Mandatory missing | Thiếu thành phần cần thiết, khác discount 0 hợp lệ |

Không xóa statistical cost để “tổng conditions bằng net”. Cũng không ép một record inactive thành active khi exclusion chính là quy tắc thương mại.

Statistical condition có thể liên quan xử lý khác tùy thiết kế; không khẳng định nó không có bất kỳ tác động nào. Kết luận phải gắn scope.

### 5.6. Exclusion khác exclusive

Exclusive quản lý việc dừng tìm trong access sequence sau một lần thành công. Condition exclusion chọn hoặc loại condition trong pricing, chẳng hạn không cộng hai discounts cùng mục đích. Không có record là một kết quả tìm kiếm khác.

SAP mô tả exclusion bằng requirements hoặc groups trong các trường hợp tương ứng. [SAP — Applying Special Pricing Functions](https://learning.sap.com/courses/configuring-pricing-in-sap-s-4hana-sales/applying-special-pricing-functions_d3aff5cb-a5ef-4bba-9385-6c0e2ed90e9b)

## 6. Bộ cấu hình đào tạo

### 6.1. Dữ kiện chung

Đây là đặc tả giả lập để tự giải, không phải SAP standard có sẵn:

- Sales area S100/D10/00.
- Type ZOR có document pricing procedure A.
- C100 có customer pricing procedure 1.
- Tổ hợp này chọn procedure ZP01.
- Material M100; item có pricing; quantity 120 EA.
- Pricing date 15/06/2026; currency VND.
- Sales unit và condition unit cùng EA; price unit 100 cho base price.
- Không có copy/reference, manual override, custom extension, group condition hoặc rounding difference.
- Requirements của procedure/access đều đạt trong ca chính.
- Thuế 10% chỉ là số giả định để minh họa base, không phải thuế suất pháp định.
- Freight là khoản thu khách riêng và thuộc tax base giả định.
- Statistical cost không phải actual COGS đã post.

Các mã table, access, record và condition là nhãn đào tạo. Map sang cấu hình thật bằng evidence; không tạo chúng nếu chưa được giao quyền.

### 6.2. Procedure determination

| Sales org | Channel | Division | Customer pricing procedure | Document pricing procedure | Kết quả |
|---|---|---|---|---|---|
| S100 | D10 | 00 | 1 | A | ZP01 |

C200 và C300 ở biến thể cũng có customer pricing procedure 1 và cùng sales area. Khác biệt giá ở các ca này do records/access, không phải procedure khác.

### 6.3. Types và nguồn dữ liệu

| Type | Ý nghĩa | Cách xác định trong bài |
|---|---|---|
| ZPR0 | Gross/base goods price | Access sequence ZPA1 |
| ZD10 | Discount khách hàng/nhóm | Access sequence ZDA1, rate theo record |
| ZF00 | Freight theo quantity | Record giả lập 1.000 VND/EA |
| ZTAX | Thuế minh họa | Rate 10%, base net trước thuế theo đặc tả |
| ZCST | Cost thống kê | Dữ kiện 8.000 VND/EA, statistical; không giả vờ là record giá bán |

ZPR0 mandatory, ZD10 optional. ZF00 và ZTAX được giả định xác định đúng; bài không triển khai tax determination hoặc freight engine thực.

### 6.4. Access sequence ZPA1 cho ZPR0

| Access | Table | Key fields | Requirement trong ca | Exclusive |
|---|---|---|---|---|
| 10 | 901 | Sales org + channel + customer + material | Đạt khi đủ fields | Có |
| 20 | 902 | Sales org + channel + price list + currency + material | Đạt khi đủ fields | Có |
| 30 | 903 | Sales org + channel + material | Đạt khi đủ fields | Có |

Currency là key của table 902 trong đặc tả. Không khẳng định mọi SAP table đều có currency như key. Kiểm tra schema và record thực.

### 6.5. Base price records

| Record | Table/key | Validity | Rate |
|---|---|---|---:|
| R-C100-H1 | 901: S100/D10/C100/M100 | 01/01–30/06/2026 | 1.200.000 VND/100 EA |
| R-C100-H2 | 901: S100/D10/C100/M100 | 01/07–31/12/2026 | 1.300.000 VND/100 EA |
| R-L1 | 902: S100/D10/L1/VND/M100 | Năm 2026 | 1.250.000 VND/100 EA |
| R-GEN | 903: S100/D10/M100 | Năm 2026 | 1.400.000 VND/100 EA |

C100 dùng price list L1. C200 không có record customer nhưng dùng L1. C300 không có record customer và không có price-list record tương ứng.

Không cộng R-C100 với R-L1. Đây là các nguồn thay thế của base price trong search strategy, không phải hai khoản thu.

### 6.6. Discount và các records khác

ZDA1 chỉ có một access trong đặc tả: table 904, khóa **sales org + channel + customer group**, exclusive Có. R-DG1 áp cho S100/D10/G1, hợp lệ cả năm 2026, rate 10%. R-FR của ZF00 áp đúng tuyến giả lập, hợp lệ cả năm, rate 1.000 VND/EA.

| Context | ZD10 |
|---|---|
| C100 thuộc group G1 | 10% gross goods |
| C200 thuộc group G1 | 10% gross goods |
| C300 thuộc group G2 | Không có record; optional |
| Ca chính | Freight 1.000/EA; cost statistical 8.000/EA; tax giả định 10% |

Customer group trong key discount khác customer pricing procedure dùng chọn procedure. Không thay hai fields cho nhau vì cùng có chữ “customer”.

### 6.7. Procedure ZP01

| Step | Thành phần | Base/cách tính | Tác động |
|---|---|---|---|
| 10 | ZPR0 | Quantity EA × rate/price unit | Cộng gross goods |
| 20 | ZD10 | 10% step 10 nếu có record | Giảm gross goods |
| 30 | Goods net subtotal | Step 10 + step 20 | Kết quả trung gian |
| 40 | ZF00 | Quantity EA × 1.000 | Cộng freight |
| 50 | Net trước thuế subtotal | Goods net + freight | Kết quả trung gian |
| 60 | ZTAX | 10% step 50 trong ca | Cộng tax giả định |
| 70 | ZCST | Quantity EA × 8.000 | Statistical, không cộng net/tổng thu khách |

Bases thật có thể được thể hiện bằng From/To, subtotal hoặc formula. Bảng mô tả nghĩa được thống nhất, không yêu cầu sao chép routine/field values khi chưa có spec.

## 7. Tính và truy vết ca chính

### 7.1. Tìm record

Tại 15/06/2026, access 10 đủ S100/D10/C100/M100, tìm R-C100-H1 hợp lệ. Exclusive Có nên không dùng accesses 20/30 cho ZPR0.

R-L1 và R-GEN vẫn tồn tại nhưng không phải giá ca này. Một record tổng quát cao hoặc thấp hơn không tự vượt priority đã thiết kế.

### 7.2. Tính từng bước

```text
Quantity = 120 EA
Price = 1.200.000 VND / 100 EA = 12.000 VND/EA

Gross goods = 120 × 12.000 = 1.440.000
Discount = −10% × 1.440.000 = −144.000
Goods net = 1.296.000

Freight = 120 × 1.000 = 120.000
Net trước thuế = 1.296.000 + 120.000 = 1.416.000

Tax minh họa = 10% × 1.416.000 = 141.600
Tổng sau tax trong scope = 1.557.600 VND

Statistical cost = 120 × 8.000 = 960.000 VND
Không cộng 960.000 vào net hoặc tổng thu khách.
```

### 7.3. Bảng expected

| Thành phần | Rate/base | Value VND | Ghi chú |
|---|---|---:|---|
| ZPR0 | 1.200.000/100 EA; 120 EA | 1.440.000 | R-C100-H1 |
| ZD10 | 10% × 1.440.000 | −144.000 | Active, group G1 |
| Goods net | Subtotal | 1.296.000 | Không cộng như charge |
| ZF00 | 1.000/EA × 120 | 120.000 | Active |
| Net trước thuế | Subtotal | 1.416.000 | Scope net của ca |
| ZTAX | Giả định 10% × 1.416.000 | 141.600 | Minh họa số học |
| Tổng sau tax | Tổng scope | 1.557.600 | Chưa phải AR posted |
| ZCST | Statistical 8.000/EA × 120 | 960.000 | Không cộng net |

Cost thống kê không tự là COGS thực tế hoặc margin đã ghi nhận. Phân tích profitability/FI cần accounting data và scope riêng.

### 7.4. Dấu và đơn vị hiển thị

UI/export có thể biểu diễn rate/value theo quy ước riêng. Discount có thể có rate 10% và value âm; đọc type/calc/sign thay vì tự đảo dấu thêm.

Giữ raw và normalized values. Một field rate có internal scaling không được dùng như số tiền hiển thị nếu chưa hiểu semantics API. Ca giả lập dùng rate đã được đọc đúng nghĩa.

### 7.5. Tổng đúng chưa đủ

Nếu quantity giảm thành 60 EA và rate tăng thành 24.000/EA, gross vẫn 1.440.000. Nhưng quantity, đơn giá, freight và logistics có thể sai.

Kiểm tra cùng bộ: identity, pricing context, quantity/UoM, currency/price unit, base/formula, active/statistical/exclusion và condition values. Không sửa giá để bù quantity hoặc cost sai.


## 8. Các biến thể để kiểm tra search strategy và phép tính

Mỗi biến thể độc lập, chỉ thay những dữ kiện được nêu. Không cộng dồn mọi tác động vào ca chính.

### 8.1. C200 dùng giá price list

C200 cùng sales area/procedure, group G1, price list L1; không có customer-specific record.

- Access 10 không tìm được record phù hợp.
- Access 20 tìm R-L1 và dừng theo exclusive.
- Rate là 1.250.000 VND/100 EA.

| Thành phần | Value VND |
|---|---:|
| Gross: 120 × 12.500 | 1.500.000 |
| Discount 10% | −150.000 |
| Goods net | 1.350.000 |
| Freight | 120.000 |
| Net trước thuế | 1.470.000 |
| Tax giả định | 147.000 |
| Tổng scope | 1.617.000 |

Giá khác C100 là đúng với records trong bài. Không tạo record riêng C200 chỉ để mọi khách cùng giá khi chưa có quyết định thương mại.

### 8.2. C300 tới giá material tổng quát

C300 không có record customer hoặc price-list phù hợp; group G2 không có ZD10 record.

| Thành phần | Value VND |
|---|---:|
| Gross: 120 × 14.000 | 1.680.000 |
| Discount optional | 0 |
| Goods net | 1.680.000 |
| Freight | 120.000 |
| Net trước thuế | 1.800.000 |
| Tax giả định | 180.000 |
| Tổng scope | 1.980.000 |

Record R-GEN được dùng ở access 30. Thiếu ZD10 trong context này không tự là lỗi vì optional và không có thỏa thuận discount được cung cấp.

Nếu C300 thực tế phải có discount, đó là dữ kiện thương mại/master còn thiếu cần xác minh. Không suy từ việc C100 có 10% rằng C300 cũng phải được hưởng.

### 8.3. C100 chuyển pricing date sang 10/07

Giữ quantity 120 EA và mọi điều kiện khác; pricing date đổi sang 10/07/2026. Access 10 tìm R-C100-H2.

```text
Gross = 120 × 1.300.000/100 = 1.560.000
Discount = −156.000
Goods net = 1.404.000
Freight = 120.000
Net trước thuế = 1.524.000
Tax giả định = 152.400
Tổng = 1.676.400 VND
```

Chênh tổng so ca tháng 06 là 118.800 VND. Đây không tự là lỗi integration hoặc repricing: phải so ngày giá và records được duyệt.

Kiểm thử các biên 30/06 và 01/07, không chỉ một ngày ở giữa kỳ. Nếu có overlap/gap không chủ ý, sửa master theo approval, không đổi pricing date để chọn số thấp hơn.

### 8.4. Record hết hiệu lực nhưng fallback còn có giá

Một customer-specific record hết hiệu lực không luôn làm toàn item giá 0. Với sequence của bài, hệ thống có thể tiếp tục tới price-list hoặc material record hợp lệ khi điều kiện tìm cho phép.

Vì vậy, “order vẫn có giá” chưa chứng minh customer contract price đang được áp dụng. Trace phải ghi **record nào được dùng**, không chỉ giá khác 0.

Nếu chính sách không cho fallback khi hết thỏa thuận, cần một thiết kế và kiểm soát rõ ràng. Không xóa mọi generic records để chữa một khách riêng mà chưa đánh giá ảnh hưởng.

### 8.5. Scale quantity: chọn một mức cho toàn quantity

Biến thể này thay base-price record của ca bằng scale, giữ discount 10%, freight 1.000/EA và tax minh họa. Quy tắc là **from-scale theo lượng từng item, áp một rate cho toàn quantity**:

| Quantity EA của item | Rate |
|---|---:|
| Từ 0 đến dưới 100 | 1.250.000 VND/100 EA |
| Từ 100 đến dưới 500 | 1.200.000 VND/100 EA |
| Từ 500 trở lên | 1.100.000 VND/100 EA |

| Quantity | Gross | Discount | Freight | Net trước thuế | Tax giả định | Tổng |
|---:|---:|---:|---:|---:|---:|---:|
| 80 EA | 1.000.000 | −100.000 | 80.000 | 980.000 | 98.000 | 1.078.000 |
| 120 EA | 1.440.000 | −144.000 | 120.000 | 1.416.000 | 141.600 | 1.557.600 |
| 500 EA | 5.500.000 | −550.000 | 500.000 | 5.450.000 | 545.000 | 5.995.000 |

Scale base phải là EA của item trong đặc tả, không phải price unit 100 hay tổng quantity nhiều vật tư. Nếu hai items có cùng material hoặc nhóm, chỉ được gộp để xét scale khi group-condition/scaling design thực sự quy định.

SAP phân biệt scale basis và hỗ trợ các kiểu scale tùy condition. Cần xem scale type, quantity/value basis và unit thay vì gọi chung “mua nhiều được giảm”. [SAP — Pricing Scales](https://help.sap.com/docs/SAP_ERP_SPV/967e1c2a6a8c4183b7e07d28e7574445/42f5b9537cceb44ce10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=6.18.24)

### 8.6. Scale một mức khác graduated/interval pricing

Một biến thể khác quy định 100 EA đầu có giá 12.500/EA, phần tiếp theo 12.000/EA. Với 120 EA:

```text
Gross theo khoảng = 100 × 12.500 + 20 × 12.000
                  = 1.490.000 VND
```

Kết quả khác 1.440.000 của from-scale áp 12.000 cho toàn 120 EA. Không thay đổi giữa hai kiểu mà chỉ giữ cùng bảng ngưỡng.

SAP có các condition/scales đặc thù cho graduated pricing; phạm vi, restrictions và configuration phải xem đúng release. [SAP — Using Special Condition Types](https://learning.sap.com/courses/configuring-pricing-in-sap-s-4hana-sales/using-special-condition-types_cc54a996-d2f1-419b-8694-f073e75d1c71)

### 8.7. Base discount và thứ tự

Ca độc lập: gross 1.440.000, discount 10% rồi discount 5%.

- Nếu cả hai cùng tính trên gross: tổng giảm 144.000 + 72.000 = 216.000.
- Nếu 5% tính sau discount 10%: giảm 144.000 + 64.800 = 208.800.
- Chênh hai cách là 7.200 VND trước các thành phần sau.

Không cộng 10% +5% thành15% nếu procedure tính tuần tự. Cũng không suy mặc định mọi discount sau đều dựa trên running net; From/To/base formula có thể chỉ về gross.

### 8.8. Exclusion giữa hai discounts

Biến thể có hai discounts cùng base gross 1.440.000:

- Customer discount ZD10: 10%, value −144.000.
- Promotion ZD20: 8%, value −115.200.
- Chính sách chỉ chọn một discount tốt hơn cho khách.

Kết quả được duyệt là giảm 144.000, không cộng cả hai thành 259.200. Pricing analysis có thể cho thấy cả records đã tìm nhưng một condition inactive/excluded theo rule.

Nếu policy thật cho cộng, kết quả khác và phải được chứng minh. Không gọi “best price” rồi để hệ thống tự đoán chính sách; cần exclusion configuration rõ ràng.

Access exclusive của ZPR0 không giải quyết việc cộng hai condition types discount này. Đó là hai lớp khác nhau.

### 8.9. Header condition và allocation

Ca độc lập có hai goods-net items 1.296.000 và 864.000, tổng 2.160.000. Một header discount cố định 200.000 được quy định phân theo tỷ trọng goods net:

- Item1 chiếm60% → giảm120.000.
- Item2 chiếm40% → giảm80.000.
- Tổng giảm vẫn200.000, không phải400.000.

Phải xác minh allocation base, eligible items và rounding trong hệ thống. Không copy toàn200.000 xuống mỗi item rồi cộng. Nếu một item statistical/free hoặc bị loại khỏi base, tỷ trọng có thể khác.

Không áp ví dụ allocation này như quy tắc bắt buộc mọi header condition. Một condition có calculation/base/group semantics khác cần phép tính khác.

## 9. Quantity, price unit, currency và rounding

### 9.1. Tách price UoM với price unit

Price UoM là EA, KG, BOX hoặc đơn vị vật lý khác. Price unit là mẫu số định lượng, chẳng hạn100 EA. Order unit có thể khác condition unit.

Ví dụ độc lập:

```text
Order 10 BOX
1 BOX = 12 EA, đã xác minh cho M100
Quantity giá = 120 EA
Rate = 1.200.000 VND/100 EA
Gross = 1.440.000 VND
```

Không thay mã BOX bằng EA mà giữ quantity10. Không dùng conversion của material khác chỉ vì đều đóng hộp.

### 9.2. Mất price unit 100

Nếu ca chính giữ rate1.200.000 nhưng diễn giải là /1 EA:

```text
Gross = 144.000.000
Discount 10% = −14.400.000
Goods net = 129.600.000
Freight = 120.000
Net trước thuế = 129.720.000
Tax giả định = 12.972.000
Tổng = 142.692.000 VND
```

Đây là lỗi denominator, không sửa bằng cách tăng discount để tổng về mức mong đợi. Kiểm source rate, price unit, UoM, mapping và actual document fields.

### 9.3. Currency không cùng cơ sở

Condition currency và document currency có thể khác theo thiết kế. Cần xem loại tỷ giá, ngày, nguồn, cách chuyển và rounding thực.

Không lấy tỷ giá Internet hiện tại để hợp thức hóa một giá trị đã được hệ thống xác định theo pricing date khác. Nếu thiếu dữ kiện, ghi chưa đủ cơ sở đối chiếu.

Tách:
- Rate trong condition currency.
- Condition value trong currency tính/hiển thị.
- Document total và currency.
- Reporting/local currency nếu dùng.

Không cộng USD và VND trong cùng subtotal chỉ vì export đặt cùng một cột amount.

### 9.4. Rounding phải được giải thích

Số tiền có thể lệch nhỏ vì làm tròn rate/value, chuyển unit, tax hoặc header allocation. Tolerance phải được xác định theo currency và quy tắc, không tự dùng “dưới1% thì bỏ”.

So từng bước và giữ đủ độ chính xác nguồn. Đừng làm tròn unit price quá sớm rồi kỳ vọng total luôn khớp với engine làm tròn ở condition value.

Sai customer/material/currency không được bỏ qua chỉ vì amount difference nhỏ.

## 10. Pricing analysis: chứng cứ của quá trình xác định

### 10.1. Bốn cấp cần đọc

```mermaid
flowchart TD
    A["Pricing procedure thực tế"] --> B["Condition type / step / counter"]
    B --> C["Accesses và input fields"]
    C --> D["Condition records tìm thấy"]
    D --> E["Base, scale, rate, unit/currency"]
    E --> F["Value + active/statistical/exclusion"]
    F --> G["Subtotals và net/tax scope"]
```

SAP pricing analysis trình bày các cấp procedure, type, accesses và records, kèm lý do access không chạy hoặc requirement không đạt. Đây là cách kiểm tra quá trình xác định, không chỉ nhìn Conditions total. [SAP — Pricing Analysis](https://help.sap.com/docs/SAP_ERP_SPV/04ed152d92884a6da49c778a13aecb21/c3f683533035ff4fe10000000a44176d-405.html?version=6.17.30)

### 10.2. Quy trình điều tra

1. Ghi document/item, type, sales area, customer và material.
2. Xem actual procedure và pricing date.
3. Đối chiếu customer/document pricing indicators.
4. Xem condition type có trong procedure và có được xử lý tự động không.
5. Mở analysis ở condition, đọc requirement và accesses.
6. Ghi input values thực của từng key field.
7. Ghi record ID, validity, rate, currency, UoM, price unit và scale.
8. Xem base/value/formula, manual origin và inactive/statistical reason.
9. Tính expected độc lập từ điều khoản/records đã duyệt.
10. So từng component trước khi so net/tax/total.

Không lấy output của cùng một mapping sai làm expected. Expected phải dựa trên dữ kiện thương mại và configuration được xác minh.

### 10.3. Condition không hiện trong analysis

Có thể do manual-only, requirement, context hoặc giới hạn cách analysis hiển thị. Không vội kết luận condition type không nằm trong procedure.

SAP có mô tả riêng về manual-only conditions không thực hiện accesses và có thể không xuất hiện trong pricing analysis ở ngữ cảnh Public Edition tương ứng. Dùng để định hướng điều tra, không tự bỏ manual setting trên production. [SAP — Condition Types Missing in Pricing Analysis](https://userapps.support.sap.com/sap/support/knowledge/en/3656192)

Một dòng manual/formula/copy có thể không có record theo cách tự động thông thường. Kiểm origin và logic thực thay vì tạo record giả để lấp trace.

### 10.4. Pricing analysis không thay toàn bộ hồ sơ

Analysis giải thích determination tại context quan sát. Cần thêm:
- Version và thời điểm record/configuration.
- Change history của document/manual values.
- Source/reference và copy control.
- Actual values/status trong billing nếu đã có.
- Field semantics và raw/normalized values nếu đọc qua API.
- Approval thương mại của ngoại lệ.

Một screenshot record tồn tại hôm nay chưa chứng minh record đã được áp khi order tạo tuần trước.

## 11. Repricing và copy sang billing

### 11.1. Thay master record không có nghĩa mọi chứng từ tự đổi

Order đã lưu giữ pricing result theo vòng đời của nó. Khi record đổi, cần xác định nghiệp vụ áp cho order mới, order mở hay chỉ kỳ sau; kiểm pricing type/update và copy semantics.

Không bấm “new pricing” chỉ để thử ở chứng từ thật có manual agreement. Có thể làm mất hoặc thay các thành phần mà người dùng đã duyệt.

### 11.2. Pricing type quyết định phạm vi cập nhật

Trong các standard settings được SAP mô tả cho billing:
- A copy pricing elements và cập nhật theo scale.
- B xác định giá lại.
- C giữ manual elements và xác định lại các thành phần còn lại.
- Các types khác có cách copy/fix/sign khác.

Không lựa chọn chỉ từ một chữ cái nhớ được; đọc đúng context/release và copy control item-level. [SAP — Pricing in Billing](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/25de5f7eadc94d688aa3ce34de0cd09b/e86fb6535fe6b74ce10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=2025.002)

### 11.3. So order và billing cùng cơ sở

Billing quantity có thể khác order quantity do giao một phần. Pricing date, taxes, scale và manual conditions có thể được xử lý theo pricing type. Vì vậy khác amount chưa tự là lỗi.

Cần so:
- Source/target document/item và quantities.
- Copy-control pricing type.
- Dates, currencies và units.
- Conditions nào copy, nào redetermine, nào fixed.
- Scale base và header allocation.
- Tax/result và accounting status.

Không nhân giá trị order120 EA vào billing chỉ60 EA rồi gọi thiếu tiền. Cũng không sửa order để bù billing sai nếu nguyên nhân ở copy control hoặc pricing date.

### 11.4. Trạng thái đã phát hành và đã hạch toán

Nếu đã có output tới khách, delivery, billing hoặc FI, correction cần đánh giá các chứng từ liên quan và approval. Thay đổi rate ở master không tự sửa một invoice đã post.

Trong bài, các phép tính là kiểm chứng expected. Hành động repricing, correction, cancellation hoặc credit billing phải do người có quyền và quy trình thích hợp thực hiện.


## 12. Chẩn đoán và correction theo đúng lớp

### 12.1. Ma trận triệu chứng

| Triệu chứng | Kiểm tra ưu tiên | Không nên làm ngay |
|---|---|---|
| Không có procedure hoặc sai bộ conditions | Sales area, customer/document pricing indicators, assignment | Tạo thêm record ở mọi type |
| ZPR0 có trong procedure nhưng không tìm giá | Manual/requirement/access/fields/date | Nhập giá 0 để hết lỗi |
| Giá generic thay giá riêng | Key customer, validity, access priority và exclusive | Xóa generic record của mọi khách |
| Record đã tìm nhưng value không dùng | Inactive/exclusion/manual priority/statistical | Ép active khi chưa rõ policy |
| Discount value khác dự tính | Base, rate, sign, scale và formula | Sửa rate để bù sai base |
| Gross gấp 100 | Price unit, UoM và field scaling | Dùng discount 99% để cân |
| Freight nhân số items | Header/item semantics và allocation | Chia đều tùy ý |
| Net đúng nhưng component sai | Quantity, rate, unit, duplicates/subtotals | Báo pass chỉ vì tổng |
| Order đúng nhưng billing khác | Quantity/date/copy control/pricing type | Reprice cả order không đánh giá |
| Manual price mất sau update | Pricing type và manual controls/history | Nhập lại mà không lưu lý do |
| Chỉ một khách/sales area sai | Master pricing fields và key values | Đổi procedure dùng chung |
| Chỉ lịch sử sai với config hiện tại | Version, creation/change dates và effective time | Áp current settings ngược về quá khứ |

Một amount delta chỉ là triệu chứng. Root cause cần evidence của layer đầu tiên khác expected: business terms, master, determination, access, calculation, manual change hoặc downstream copy.

### 12.2. Phân công phù hợp

| Vấn đề | Owner chính thường phù hợp | Hỗ trợ |
|---|---|---|
| Thỏa thuận giá/discount chưa rõ | Sales/pricing business owner | Commercial approver |
| Record sai rate/date/key/scale | Pricing master-data owner | SD functional |
| Procedure/determination sai | SD configuration owner | Business owner, FI khi liên quan |
| Access/field source/custom logic | SD functional/technical owner | Master data, integration |
| Currency/unit/conversion | Master data/SD | FI khi cần tỷ giá/currency |
| Header allocation/exclusion | SD pricing owner | Business approver |
| Billing repricing/accounting | SD billing owner | FI, logistics |
| Báo cáo cộng trùng | Reporting/data owner | SD xác nhận semantics |

Một owner cần chịu trách nhiệm điều phối. “Sales/IT/FI” chung trong một ô chưa đủ để biết ai chốt kết quả.

### 12.3. Correction cần giữ bản chất thương mại

Không sửa rate để bù quantity sai, sửa tax để bù discount hoặc đổi pricing date để chọn giá thấp hơn. Cần xác nhận expected behavior trước khi chỉnh đúng layer.

Trước khi thay shared configuration, đánh giá phạm vi khách hàng/material/document types đang dùng. Tạo hoặc sửa record theo approval, validity và release process thực. Thay access sequence có thể làm nhiều records cũ được ưu tiên khác, không chỉ ca đang điều tra.

Retest ít nhất:
- Ca bị lỗi.
- Một ca gần giống nhưng hợp lệ.
- Boundary date/quantity liên quan.
- Manual/copy/billing case nếu thay đổi ảnh hưởng.
- Totals và component identities.

Không ghi trực tiếp bảng dữ liệu hoặc bypass validation. Dùng chức năng/configuration được hỗ trợ và quyền thực tế.

## 13. Hồ sơ kiểm chứng

### 13.1. Những trường tối thiểu

| Nhóm | Nội dung |
|---|---|
| Identity | Reconciliation ID; sales document/item; customer; material |
| Context | System/client/release; sales area; type; customer/document pricing indicators |
| Time | Pricing date; creation/change time; extraction timestamp; record/config version |
| Quantity | Order quantity; sales UoM; condition UoM; conversion; price unit |
| Procedure | Actual procedure; step/counter/type; requirement/manual/mandatory/statistical |
| Access | Sequence; access number; table; field values; performed/not performed reason; exclusive |
| Record | ID; key; validity/status; rate; currency; scales |
| Calculation | Base; formula; normalized rate/value; subtotal/net/tax scope; rounding |
| History | Manual origin/user/reason; source/reference; pricing type/copy control |
| Result | Expected/observed; delta; active/inactive/exclusion; root-cause confidence |
| Action | Owner; việc tiếp theo; hạn; approval; evidence và retest |

Không cần phơi mọi field trong bảng gửi rộng. Có thể dùng summary và detail tables với khóa ổn định. Bằng chứng phải truy cập được và đủ để người khác tái lập phép so.

### 13.2. Mẫu một exception

| Trường | Ví dụ |
|---|---|
| Case | SO-TRAIN-P01/item 10 |
| Expected | C100, 15/06, access 10, R-C100-H1, 1.200.000/100 EA |
| Observed | Access 10 không chạy vì customer key field chưa được cấp giá trị trong context quan sát; access 20 lấy R-L1 |
| Tác động | Gross 1.500.000 thay 1.440.000; net/tax tính lại theo components |
| Evidence | Actual procedure, access fields/reason, record IDs, quantity và pricing date |
| Root cause | Đang xác minh field source/context; chưa kết luận record thiếu |
| Owner | SD functional, technical/integration hỗ trợ nếu field bị map sai |
| Hành động | Xác minh source field; correction đúng layer; retest access 10 và fallback |
| Đóng case | Đúng record/rate và toàn components; không làm sai C200/C300 |

Không sửa R-L1 thành giá C100 chỉ để total đúng. Điều đó sẽ đổi giá những khách hợp lệ dùng price list này và che lỗi field source.

### 13.3. Không nhân amount khi ghép dữ liệu

Một item có nhiều condition rows, nhiều scale rows và nhiều schedule lines. Raw join tất cả theo document/item có thể nhân gross hoặc net.

Giữ:
- Item table: một item theo khóa.
- Pricing rows: document/item/step/counter và identity bổ sung phù hợp nguồn.
- Record/scale detail: keyed riêng.
- Schedule/history: quan hệ một-nhiều riêng.

Tổng hợp ở cấp thích hợp trước khi join hoặc giữ report có hierarchy rõ ràng. Không lặp item net value trên mọi condition rồi cộng. Đếm records và kiểm control totals trước/sau biến đổi.

## 14. Ma trận kiểm thử và tiêu chí chấp nhận

### 14.1. Bộ kiểm thử

| Test | Thay đổi độc lập | Kỳ vọng |
|---|---|---|
| T01 | Ca chính C100 ngày 15/06, 120 EA | Record R-C100-H1; net 1.416.000; total 1.557.600 |
| T02 | C200 dùng L1 | Access 20; total 1.617.000 |
| T03 | C300 không có customer/list record | Access 30; không discount; total 1.980.000 |
| T04 | C100 pricing date 10/07 | R-C100-H2; total 1.676.400 |
| T05 | Record riêng hết hạn, generic còn | Trace fallback, không chỉ kiểm giá khác 0 |
| T06 | Price unit bị đổi 100 thành 1 | Phát hiện sai denominator trước phát hành |
| T07 | 10 BOX ×12 EA | Gross tương đương 120 EA |
| T08 | Quantity dưới/đúng/trên scale threshold | Đúng rate và scale semantics |
| T09 | Hai discounts cạnh tranh | Chỉ áp theo exclusion policy |
| T10 | Condition manual-only | Không đòi automatic access chạy |
| T11 | Statistical cost 960.000 | Không cộng vào total khách |
| T12 | Header fixed amount 200.000 | Allocation cộng lại đúng 200.000 |
| T13 | Requirement không đạt | Ghi reason; không tạo record để chữa sai context |
| T14 | Record tìm nhưng inactive | Giải thích exclusion/priority, không báo thiếu master |
| T15 | Billing quantity/date khác | So copy control và pricing type |
| T16 | Master đổi sau khi order lưu | Phân biệt current record và stored result |
| T17 | Two items có quantity khác nhau | Không gộp scale khi design không cho |
| T18 | Currency khác | Dùng đúng conversion/date và amount basis |
| T19 | Subtotal rows trong export | Không cộng trùng |
| T20 | Manual agreement và repricing | Giữ/thay theo pricing type và approval thực |

### 14.2. Các số kiểm soát của ca chính

| Chỉ tiêu | Expected |
|---|---:|
| Quantity | 120 EA |
| Rate chuẩn hóa | 12.000 VND/EA |
| Gross goods | 1.440.000 VND |
| Discount | −144.000 VND |
| Goods net | 1.296.000 VND |
| Freight | 120.000 VND |
| Net trước thuế | 1.416.000 VND |
| Tax số học giả định | 141.600 VND |
| Tổng scope | 1.557.600 VND |
| Statistical cost | 960.000 VND, không cộng total |

### 14.3. Điều kiện chấp nhận một lần kiểm chứng

1. Procedure/context/date được xác định đúng.
2. Identity và master fields dùng cho access đã được xác minh.
3. Trace giải thích record được dùng và vì sao nguồn thay thế không được dùng.
4. Quantity/UoM/currency/price unit cùng cơ sở.
5. Rate, base, scale và value khớp phép tính độc lập.
6. Statistical, inactive, manual và exclusion được phân loại.
7. Subtotals không bị cộng như charges; header allocation không nhân chi phí.
8. Repricing/copy behavior được kiểm tra khi có follow-on.
9. Exceptions còn mở có evidence, owner, việc tiếp theo và hạn.
10. Phạm vi chưa kiểm tra được nêu rõ.

Pass arithmetic chưa đủ pass determination. Cũng không báo toàn bộ order-to-cash đã đúng khi mới xem pricing của một order.

## 15. Bài tập thực hành

Dùng dữ liệu giả lập; không cần thay cấu hình hoặc chứng từ thật. Nếu thực hành trên hệ thống học, chỉ thao tác trong phạm vi được cấp.

### Bài 1 — Phân biệt đối tượng

Lập bảng phân biệt condition type, table, record, access sequence và procedure. Với mỗi đối tượng, nêu một dữ liệu nó chứa hoặc quyết định nó điều khiển.

### Bài 2 — Procedure determination

Nêu các inputs chọn ZP01. Customer group G1 có thay customer pricing procedure 1 trong determination được không? Vì sao?

### Bài 3 — Ca chính

Tính gross, discount, goods net, freight, net trước thuế, tax giả định và total. Vì sao ZCST 960.000 không cộng vào tổng khách?

### Bài 4 — Search priority

C100 có cả R-C100-H1, R-L1 và R-GEN hợp lệ. Record nào dùng ngày 15/06? Exclusive của access 10 có ngăn ZD10 chạy tiếp không?

### Bài 5 — Fallback

Tính kết quả C200 và C300 với 120 EA: access, rate và total. Vì sao C300 không có discount? Giá khác nhau có tự là lỗi không?

### Bài 6 — Ngày giá

C100 đổi pricing date thành 10/07. Tính total và chênh so ca chính. Creation date còn ở tháng 06 có đủ để ép giá H1 không?

### Bài 7 — Price unit

Giữ amount 1.200.000 nhưng price unit thành 1 EA. Tính gross và net trước thuế. Có nên thêm discount lớn để total quay về expected không?

### Bài 8 — Unit conversion

Order 10 BOX, conversion đã xác minh 1 BOX = 12 EA. Rate 1.200.000/100 EA. Tính gross. Nếu chưa rõ conversion, có lấy 12 vì material khác dùng 12 không?

### Bài 9 — Scale

Dùng scale mục 8.5, tính total cho 80 EA và 500 EA. Vì sao quantity 120 không phải “1,2 đơn vị scale” do price unit 100?

### Bài 10 — From-scale và interval

So gross 120 EA của from-scale áp toàn quantity với interval 100 EA đầu 12.500, 20 EA sau 12.000. Chênh bao nhiêu? Vì sao không coi chúng tương đương chỉ vì cùng tên scale?

### Bài 11 — Discount base

Gross 1.440.000, giảm 10% rồi 5%. Tính tổng giảm nếu cả hai trên gross và nếu 5% trên net sau 10%. Nêu chênh lệch.

### Bài 12 — Exclusion

ZD10 giảm 10%, ZD20 giảm 8%, cùng base gross. Chính sách chọn một discount tốt hơn. Tính expected discount. Cả hai records đã tìm có đồng nghĩa cộng cả hai không?

### Bài 13 — Header amount

Goods-net items 1.296.000 và 864.000; header discount 200.000 phân theo value. Tính allocation. Nếu report có 200.000 ở header và 120.000/80.000 ở items, có cộng thành 400.000 không?

### Bài 14 — Record có nhưng không áp

Record đúng key/date, analysis ghi requirement không đạt. Nêu cách điều tra và vì sao tạo thêm record giống hệt không chữa được.

### Bài 15 — Manual-only

Type có access sequence nhưng procedure đặt manual-only. Analysis không có automatic access. Có kết luận lỗi hệ thống không? Cần evidence gì trước khi đổi setting?

### Bài 16 — Tổng đúng, components sai

Expected 120 EA × 12.000; actual 60 EA × 24.000, cùng gross 1.440.000. Có pass không? Freight theo EA khác thế nào?

### Bài 17 — Join lỗi

Một item net 1.416.000 có 5 pricing rows và 2 schedule lines. Raw join tạo 10 rows, lặp item net mỗi dòng. Cộng net column ra số gì? Tổ chức dữ liệu thế nào cho đúng?

### Bài 18 — Order và billing

Order 120 EA dùng giá H1. Billing chỉ 60 EA, dùng pricing date H2 và copy control cho phép pricing lại. Amount khác order có tự là lỗi không? Nêu inputs cần so.

### Bài 19 — Manual price mất

Giá thỏa thuận nhập tay biến mất sau new pricing. Cần xem gì? Có nên nhập lại rồi đóng ticket mà không lưu pricing type/history không?

### Bài 20 — Hồ sơ đối chiếu

Lập report ca chính với procedure inputs, access/table/record, rate/unit/price unit, base/value/status và totals. Chọn ba exceptions độc lập, giao owner/action/evidence/retest. Nêu ít nhất ba giới hạn của dữ liệu giả lập.

## 16. Gợi ý đáp án

### Đáp án 1

Type định nghĩa thành phần và tính chất tính; table định nghĩa key; record chứa rate/validity/scale theo key; sequence định nghĩa accesses theo thứ tự; procedure định nghĩa steps, bases, requirements và subtotals.

Record khác pricing row được copy, nhập hoặc tính trong document.

### Đáp án 2

S100/D10/00, customer pricing procedure 1 và document pricing procedure A chọn ZP01. G1 là customer group của discount key, không thay pricing indicator. Hai fields có chức năng khác nhau.

### Đáp án 3

Gross 1.440.000; discount −144.000; goods net 1.296.000; freight 120.000; net 1.416.000; tax giả định 141.600; total 1.557.600 VND.

ZCST statistical, không thuộc khoản thu khách trong ca. Không coi nó là actual COGS đã post.

### Đáp án 4

Access 10 dùng R-C100-H1. Exclusive dừng tìm tiếp accesses 20/30 của ZPR0 trong ca; procedure vẫn xử lý ZD10 và các types khác. Exclusion giữa conditions là logic riêng.

### Đáp án 5

C200 dùng access 20, rate 1.250.000/100 EA: gross 1.500.000, discount 150.000, freight 120.000, net 1.470.000, tax 147.000, total 1.617.000.

C300 dùng access 30, rate 1.400.000/100 EA: không có discount record G2; net 1.800.000, tax 180.000, total 1.980.000.

Giá khác đúng dữ kiện. Không tự sửa bằng nhau.

### Đáp án 6

H2 cho gross 1.560.000, discount 156.000, goods net 1.404.000, freight 120.000, net 1.524.000, tax 152.400, total 1.676.400. Chênh total 118.800.

Creation date không thay pricing date. Cần xem actual date control và thỏa thuận được duyệt.

### Đáp án 7

Gross 144.000.000; discount 14.400.000; net trước thuế sau freight 129.720.000. Không thêm discount để bù. Sửa denominator, unit hoặc mapping ở layer đúng với evidence.

### Đáp án 8

Quantity giá 120 EA, gross 1.440.000. Không lấy conversion của material khác. Khi chưa rõ, giữ data issue và giao owner bổ sung; code BOX không tự chứng minh quy cách.

### Đáp án 9

80 EA có total 1.078.000; 500 EA có total 5.995.000. Scale base là quantity EA theo đặc tả. Price unit 100 là mẫu số của rate, không đổi scale quantity 120 thành 1,2.

### Đáp án 10

From-scale gross 120 EA = 1.440.000. Interval gross = 1.490.000, cao hơn 50.000.

Một kiểu áp một rate cho toàn quantity; kiểu kia tách lượng theo khoảng. Cần đúng scale type, basis và configuration.

### Đáp án 11

Cùng gross: 144.000 + 72.000 = 216.000. Tuần tự: 144.000 + 64.800 = 208.800. Chênh 7.200. Không cộng percentages khi bases khác.

### Đáp án 12

Chọn giảm 144.000. Hai records tìm thấy chưa chứng minh cả hai active. Xem exclusion policy/reason và actual values; exclusive access không thay exclusion giữa hai types.

### Đáp án 13

Tổng base 2.160.000, tỷ trọng 60%/40%, allocation 120.000/80.000. Header và item allocations là hai góc nhìn cùng 200.000, không cộng thành 400.000.

### Đáp án 14

Xem requirement, business context, source fields, item pricing relevance và config version. Record đúng key không vượt requirement. Tạo record trùng không phải correction phù hợp.

### Đáp án 15

Không tự là lỗi. Xem manual flag trong procedure, type configuration, actual origin, business policy, quyền và giới hạn analysis.

Chỉ thay setting qua change process được duyệt; không bỏ manual control để trace có record.

### Đáp án 16

Không pass vì quantity và rate khác. Freight expected 120.000, actual 60.000 nếu dùng quantity 60 EA. Gross bằng nhau không chứng minh pricing hoặc logistics đúng.

### Đáp án 17

Cộng 10 rows ra 14.160.000, sai gấp 10. Giữ item/pricing/schedule ở các cấp riêng, nối bằng khóa và tổng hợp đúng cấp.

Không chia 10 cho mọi document vì số rows mỗi item có thể khác nhau.

### Đáp án 18

Không tự là lỗi. So quantity, pricing date, records/rates, pricing type, manual conditions, scale, tax, currency/unit và copy control.

Expected tính theo billing context được duyệt, không copy order total.

### Đáp án 19

Xem pricing type/update action, manual controls/priority, agreement approval, source/reference và change history. Nhập lại mà không xác định nguyên nhân có thể lặp lỗi và mất trace.

Retest cả việc giữ manual và xác định automatic conditions.

### Đáp án 20

Report đúng có ZP01 theo inputs; access 10/R-C100-H1; 120 EA; 1.200.000/100 EA; discount 10%; net 1.416.000; total 1.557.600; statistical cost 960.000 riêng.

Exceptions độc lập hoặc phải nêu rõ tổ hợp. Owner gắn layer sai; retest giữ record lineage và kiểm components.

Giới hạn: chưa có config/record IDs thật; chưa xác minh role/release/rules; chưa có billing/FI/output; tax chỉ giả định; chưa bao phủ FX/rounding/custom logic. Số học đúng chưa thay kiểm chứng thực tế.

## 17. Tài liệu SAP tham khảo

| Nguồn | Nội dung hỗ trợ |
|---|---|
| [Condition Technique and Pricing](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/7b24a64d9d0941bda1afa753263d9e39/d69fbe532789b44ce10000000a174cb4.html) | Các đối tượng và quan hệ |
| [Introducing the Condition Technique](https://learning.sap.com/courses/configuring-pricing-in-sap-s-4hana-sales/introducing-the-condition-technique_dce0f313-dee6-470e-8851-3f1773cb5d45) | Procedure determination và pricing process |
| [Identifying Further Options for Pricing Control](https://learning.sap.com/courses/configuring-pricing-in-sap-s-4hana-sales/identifying-further-options-for-pricing-control_c9daec6a-cc34-4955-a39c-ebaef5c053c7) | Table, sequence, type, procedure và determination |
| [Pricing Procedure Items](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/19d48293097f4a2589433856b034dfa5/5da92750cd2045afb3bd03004f157b75.html) | Step/counter và cơ sở tham chiếu |
| [Applying Special Pricing Functions](https://learning.sap.com/courses/configuring-pricing-in-sap-s-4hana-sales/applying-special-pricing-functions_d3aff5cb-a5ef-4bba-9385-6c0e2ed90e9b) | Exclusion và group-condition context |
| [Pricing Scales](https://help.sap.com/docs/SAP_ERP_SPV/967e1c2a6a8c4183b7e07d28e7574445/42f5b9537cceb44ce10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=6.18.24) | Scale basis/type |
| [Using Special Condition Types](https://learning.sap.com/courses/configuring-pricing-in-sap-s-4hana-sales/using-special-condition-types_cc54a996-d2f1-419b-8694-f073e75d1c71) | Interval scales và special pricing |
| [Pricing Analysis](https://help.sap.com/docs/SAP_ERP_SPV/04ed152d92884a6da49c778a13aecb21/c3f683533035ff4fe10000000a44176d-405.html?version=6.17.30) | Procedure/type/access/record trace |
| [SD Pricing Overview](https://help.sap.com/docs/SUPPORT_CONTENT/sd/3362915291.html) | Công cụ và hướng phân tích trong SD |
| [Condition Types Missing in Pricing Analysis](https://userapps.support.sap.com/sap/support/knowledge/en/3656192) | Manual-only và giới hạn hiển thị trong scope mô tả |
| [Manage Prices — Sales](https://help.sap.com/docs/r/a376cd9ea00d476b96f18dea1247e6a5/latest/en-US/b2a4b6024aa54e30af5a523ff62f43bc.html) | Duy trì records và scales khi app được triển khai |
| [Pricing in Billing](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/25de5f7eadc94d688aa3ce34de0cd09b/e86fb6535fe6b74ce10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=2025.002) | Pricing types và copy control |

Các mã Z, prices, records, owners và tolerance là quy ước đào tạo. Trước vận hành, đối chiếu đúng release, scope, master data, configuration, field semantics và phê duyệt thương mại của tổ chức.
