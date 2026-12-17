# Điều kiện giá, phụ phí và chi phí giao hàng trong đơn mua

Một đơn mua có cùng gross price nhưng khác net price nếu discount hoặc surcharge khác nhau. Hai PO có cùng net goods value vẫn có thể có chi phí mua về khác nhau vì freight, insurance hoặc khoản ngoài kế hoạch. Ngược lại, một dòng freight được đánh statistical có thể không làm tăng net price hiển thị nhưng vẫn cần xử lý valuation/accrual theo cấu hình.

Kiểm chứng pricing cần đi từ **condition source → base/rate/quantity → condition value → subtotal → receipt/invoice posting**. Không chỉ so total của PO, cũng không cộng mọi condition line thành một tổng vì có dòng subtotal, dòng inactive, statistical hoặc khoản được theo dõi cho mục đích khác.

Bài tập trung SAP MM Purchasing và Logistics Invoice Verification. Case giả lập PRC-05 có hai item để tính giá hàng, planned delivery costs, partial GR và invoice theo từng bên được thanh toán. Dữ liệu là expected của bài học, không phải xác nhận đã chạy tenant hoặc phát sinh chứng từ thật.

## 1. Phạm vi và những giá trị phải phân biệt

### 1.1. Ba cách nhìn giá trong Purchasing

| Khái niệm | Cách đọc |
|---|---|
| Gross price | Giá trước các discount/surcharge liên quan |
| Net price | Giá sau các discount/surcharge được tính vào net theo schema |
| Effective price | Chỉ tiêu theo định nghĩa Purchasing có xét thêm các yếu tố như cash discount, delivery costs, miscellaneous provisions và thuế không được khấu trừ |
| Goods value | Giá trị hàng theo quantity và net goods price trong cơ sở đã chốt |
| Planned delivery costs | Khoản giao hàng được lập trên PO theo item và control tương ứng |
| Invoice gross amount | Tổng hóa đơn theo các dòng, thuế và điều kiện của hóa đơn |
| Valuation value | Giá trị vào inventory/expense/price difference theo receipt/invoice và accounting design |

SAP mô tả gross/net/effective price tại [Conditions and Price Determination](https://help.sap.com/docs/PRODUCT_ID/af9ef57f504840d2b81be8667206d485/cf7fb65334e6b54ce10000000a174cb4.html).

“Gross price” của Purchasing không tự nghĩa là invoice total gồm VAT. “Effective price” cũng không phải phép cộng tùy ý của mọi condition đang thấy trên màn hình. Đọc definition, subtotal và configuration của hệ thống trước so.

Bài dùng thêm thuật ngữ **chi phí mua về của case** để cộng hàng và delivery costs theo giả định. Nó không thay thế tên field Effective Price của mọi app.

### 1.2. Tách bốn phạm vi tổng

~~~text
Giá trị PO theo schema
Giá trị đã nhận/chấp nhận tại cutoff
Giá trị đã invoice theo từng invoicing party
Giá trị đã post vào inventory/expense/clearing theo ledger/currency
~~~

Chúng có thể khác nhau hợp lệ do partial delivery, partial invoice, accrual, price difference, thuế hoặc FX. Không dùng cash paid làm giá trị receipt, và không dùng giá trị PO như actual cost đã phát sinh.

### 1.3. Thông tin môi trường phải ghi

- Product, edition, release và app/API.
- Purchasing organization, supplier, plant và company context.
- Document type/item category/account assignment.
- Calculation schema, condition types và actual sources.
- Currency, order unit, order price unit và price unit.
- Pricing date/control và validity nguồn.
- Planned/unplanned delivery cost settings.
- Stock price control/valuation context hoặc cost object nhận.
- GR/IR basis, cutoff và quyền đọc/posting.

Tên condition như PB00 hoặc freight type delivered chỉ là ví dụ khi đúng nội dung chuẩn được cài. Bài dùng nhãn GROSS/DISC/SUR/FREIGHT để mô tả ý nghĩa, không tự tuyên bố đó là mã đã tồn tại.

## 2. Condition technique trong Purchasing

### 2.1. Các thành phần

| Thành phần | Vai trò |
|---|---|
| Condition type | Biểu diễn một loại giá, discount, surcharge, delivery cost hoặc yếu tố khác |
| Condition record | Master data chứa rate/amount, key, validity/scales theo cấu trúc hỗ trợ |
| Condition table/key | Tập trường xác định record được tìm |
| Access sequence | Thứ tự tìm records theo key và điều kiện |
| Calculation schema | Danh sách bước/counter, base/subtotal, controls và sequence |
| Schema determination | Chọn schema theo tổ chức/nhóm supplier và design liên quan |
| Document pricing elements | Các dòng thực sự được xác định/lưu trên PO |
| Analysis/trace | Giải thích nguồn được chọn, thiếu hoặc bị loại |

Không phải mọi condition đều có access sequence: có thể là manual hoặc được xác định qua logic khác được hỗ trợ. Không phải có record là chắc được dùng: schema, requirements, key/date, exclusion và manual controls còn tác động.

SAP trình bày các thành phần của condition technique trong Purchasing tại [Maintaining Purchasing Info Record](https://learning.sap.com/courses/implementing-sap-s-4hana-cloud-public-edition-sourcing-and-procurement/maintaining-purchasing-info-record_a3b03f6b-d796-43f2-88e5-cdaa282ac99d).

### 2.2. Type, record và document line không cùng một đối tượng

Một condition type discount 10% trong thiết kế không tự làm mọi PO giảm 10%. Record phải khớp key/validity hoặc người dùng phải được phép nhập theo flow. Document line còn có trạng thái active/inactive và base thật.

Ví dụ:

~~~text
Type: supplier discount theo phần trăm.
Record: supplier/material/purchasing context, valid 01/06–30/06.
PO item: quantity 100 KG, pricing date 15/06, base 10.000.000.
Result: condition value-1.000.000 nếu record/controls được chọn.
~~~

Type là quy tắc, record là dữ liệu, line là kết quả của một lần pricing. Khi sửa record sau này, PO cũ không mặc định được reprice mọi dòng ngay lập tức.

### 2.3. Schema quyết định thứ tự và base

Một phần trăm cần một reference base. Nếu surcharge 2% trên giá sau discount, không được lấy 2% gross rồi cộng vào.

Schema có thể có from/to reference steps, subtotals, manual/mandatory/statistical controls và account-related keys. SAP mô tả mô hình dữ liệu ở [Pricing Procedure Items](https://help.sap.com/docs/SAP_S4HANA_CLOUD/bb9f1469daf04bd894ab2167f8132a1a/be0b09cce0c844a49fc1112fa26b371f.html).

Không coi thứ tự hiển thị tùy layout là thứ tự tính. Đọc step/counter và base actual. Một subtotal là kết quả trung gian; không cộng nó như một charge mới.

### 2.4. Giá trị schema được chọn phải có chứng cứ

Khi giá khác kỳ vọng, kiểm:

1. Schema thực tế trên document.
2. Condition type có nằm trong schema không.
3. Key/access nào được thực hiện.
4. Record/version/date nào được tìm.
5. Base, rate, calculation type, currency/unit.
6. Trạng thái active/inactive/manual/statistical.
7. Subtotal nào nhận value.
8. Có freight/discount được copy/reference hay override không.

Không đổi rate ở PO để che schema sai rồi kết luận automatic pricing đã đúng. Nếu manual override được nghiệp vụ cho phép, ghi rõ và kiểm quyền/audit.

## 3. Tính condition value đúng đơn vị

### 3.1. Quantity-dependent price hoặc surcharge

~~~text
Condition value
  = condition quantity  ×  condition rate / pricing unit,
sau khi quantity và pricing unit được quy về cùng UoM.
~~~

100 KG với price 1.000.000 VND/10 KG tạo gross 10.000.000 VND. Không lấy 100 × 1.000.000 rồi quên price unit 10.

Order unit, base unit và order price unit có thể khác. Một PO 100 BOX, mỗiBOX 10 EA, giá trên 100 EA cần conversion đúng. Không dựa vào tên vật tư để suy mỗi hộp có bao nhiêu.

### 3.2. Percentage condition

~~~text
Value = eligible base  ×  percentage.
~~~

Base có thể là gross, net sau discount, một dải steps hoặc amount theo formula. Cần đọc base amount thay vì chỉ rate.

Discount 10% rồi discount 5% trên số sau discount đầu không bằng discount 15% trên gross:

~~~text
Gross 10.000.000.
Trừ 10%:9.000.000.
Trừ tiếp 5% của 9.000.000:8.550.000.
Tổngdiscount 1.450.000, tương đương 14, 5% gross.
~~~

Nếu cả hai cùng tính trên gross thì total discount 1.500.000. Hai kết quả thuộc hai schema bases khác nhau.

### 3.3. Fixed amount

Fixed amount có thể là số tiền một lần cho item/document theo controls, không mặc định “mỗi đơn vị” hoặc “mỗi lần giao”.

Một freight fixed 200.000 trên PO phải có quy tắc phân bổ:

- Có bao gồm mọi items hay chỉ eligible items?
- Header value được phân bổ hay được duplicate theo item controls?
- Dựa value, quantity, weight hay một routine?
- Khi partial GR, accrued bao nhiêu?
- Khi đổi quantity, fixed value giữ hay reprice?
- Invoice một lần hay nhiều lần theo hợp đồng?

Không nhân fixed 200.000 với 100 EA nếu đó là amount của item. Không giả định mỗi partial GR được nhận full 200.000.

### 3.4. Dấu và inactive

Discount có ý nghĩa giảm, surcharge có ý nghĩa tăng theo controls. Giữ raw sign và calculation type để tránh trừ hai lần.

Một line inactive hoặc excluded không được cộng như line active. Nguyên nhân inactive có thể liên quan manual selection, requirement, exclusion hoặc các rules khác. Không xóa dòng khỏi evidence vì nó không đóng góp total; nó giúp giải thích source bị loại.

Đừng chỉ dựa text “Discount” hoặc rate âm trong export. Readback condition value/subtotal phải phù hợp sign semantics của channel.

### 3.5. Statistical không có nghĩa mọi tác động đều bằng 0

Một statistical condition thường không thay đổi net value theo cách của một active non-statistical price condition, nhưng có thể được dùng cho accrual/account determination hoặc phân tích theo cấu hình.

Vì vậy:

~~~text
Không tác động net price
  không tự suy thành
Không có accounting/valuation relevance.
~~~

Đọc separate flags: statistical, accrual relevance, account determination relevance, category và posting keys/conditions liên quan. Nguồn Pricing Procedure Items được dẫn ở mục 2.3 có mô tả một số controls này.

Một line chỉ dùng để so sánh market price không tự được cộng vào landed cost. Ngược lại, planned delivery cost không bị bỏ qua chỉ vì không nằm trong net goods price.

## 4. Header condition, item condition và group condition

### 4.1. Header và item là phạm vi nhập/tác động

Item condition gắn với một item. Header condition được nhập ở header và được xử lý trên các items theo cấu hình. Một condition type có thể được hỗ trợ ở cả hai phạm vi.

Đọc actual item allocation sau pricing, không chỉ header amount. Nếu nhập header fee 200.000 mà hai items đều có 200.000, cần xác định type có phải duplicate condition theo thiết kế hay expected phải tổng 200.000.

Không tự nói mọi fixed header condition luôn chia tỷ lệ theo net value. Cần controls/routine và eligible base của type cụ thể.

### 4.2. Group condition không đồng nghĩa header fee

Group condition có thể cộng basis từ nhiều items để xác định scale hoặc calculation theo grouping được thiết kế. Một condition được nhập ở item vẫn có thể xét group basis.

SAP giải thích condition controls, group/header/item và calculation schema tại [Analyzing Price Determination Basics](https://learning.sap.com/courses/purchasing-in-sap-s-4hana/analyzing-price-determination-basics).

Khi scale áp cho nhóm, kiểm grouping keys và các items được tính. Không cộng quantity 100 KG với 50 EA như 150 cùng một đơn vị trừ khi có quy tắc/conversion hợp lệ cho scale base.

### 4.3. Phân bổ fee và rounding

Một fixed header amount chia theo ratio có thể tạo số lẻ. Cần:

- Tổng item allocations bằng header amount.
- Basis và eligible items đúng.
- Rounding residual được xử lý theo rule.
- Không có amount bị nhân hoặc mất.
- Khi thay/delete item, allocation được cập nhật đúng lúc.

Case PRC-05 chọn fee 200.000 chia 100.000 mỗi item theo gross-value basis bằng nhau. Đây là policy giả lập cần map vào chức năng hỗ trợ hoặc nhập item amounts rõ; không khẳng định mọi header freight tự chọn gross basis.

### 4.4. Price analysis phải nối được header và item

Mẫu cho một fee:

~~~text
Header/control source:
Total amount:
Eligible items:
Allocation basis:
Item 10 amount:
Item 20 amount:
Rounding residual:
Sum allocations:
Planned delivery/accounting classification:
~~~

Không cộng header amount 200.000 cộng thêm hai item allocations 100.000 + 100.000 thành 400.000. Đó là cùng khoản ở hai mức nhìn.

## 5. Validity, pricing date, scale và repricing

### 5.1. Ngày tạo PO không phải mọi ngày định giá

Giá nguồn có validity; PO dùng pricing date/control theo quy trình. Có thể có document date, delivery date, pricing date và invoice/posting date khác nhau.

Ghi actual date được dùng để tìm record và cách derive. Không suy một điều kiện valid từ 01/07 sẽ tự áp cho PO được tạo 30/06 nếu price determination vẫn dùng ngày 30/06.

Case baseline dùng pricing date 15/06/2027; mọi nguồn được giả định valid ngày đó. Nếu test boundary, giữ các yếu tố còn lại để thấy date effect.

### 5.2. Master conditions và document conditions

Trong mô hình Purchasing thông thường, condition master như info record/contract có validity/scales theo chức năng, còn PO giữ document pricing elements của lần xác định giá. Cần phân biệt sửa nguồn và sửa điều kiện trên PO.

SAP mô tả cách duy trì và khác biệt time-dependent/time-independent tại [Maintaining Conditions](https://help.sap.com/docs/PRODUCT_ID/af9ef57f504840d2b81be8667206d485/e47fb65334e6b54ce10000000a174cb4.html).

Các giải pháp đặc thù như commodity pricing có phạm vi riêng; không dùng một quy tắc giản lược “mọi contract luôn giống nhau” cho mọi feature. Bài baseline không có CPE/CPF.

### 5.3. Scale cần threshold, base và type

Scale có thể dựa quantity, value, weight hoặc dimension được hỗ trợ. Cần xác định:

- Đơn vị/basis scale.
- Tính theo item hay group.
- From/to scale hoặc graduated method có thật.
- Giá áp cho toàn quantity hay từng phần.
- Boundary đúng bằng threshold.
- Validity của record và price unit.

Ví dụ from-scale đơn giản của case mở rộng:

~~~text
Dưới 100 KG:100.000 VND/KG.
Từ 100 KG:95.000 VND/KG.
Từ 200 KG:92.000 VND/KG.
~~~

Ở 100 KG, toàn quantity lấy 95.000 nếu đó là base/from-scale policy đã được chọn. Không tính 99 KG × 100.000 rồi 1 KG × 95.000 như graduated pricing khi không có rule đó.

SAP có ví dụ validity/scales và nhu cầu khoảng đầu đủ bao phủ tại [Maintaining Time-Dependent Conditions](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/af9ef57f504840d2b81be8667206d485/ea7fb65334e6b54ce10000000a174cb4.html).

### 5.4. Repricing cần được thực hiện có chủ đích

Khi source record đổi hoặc quantity vượt scale, cần biết action nào cập nhật pricing và controls giữ manual conditions. Không giả định mở lại PO sẽ luôn tự lấy giá mới, cũng không giả định mọi price changes tự đẩy vào PO đã được duyệt.

Trước/sau repricing, giữ:

- Source và document condition versions.
- Quantity/dates trước/sau.
- Pricing action/type thực tế của tool.
- Manual lines được giữ/replace.
- Active/inactive và subtotal changes.
- Approval/output effects theo configuration.
- Follow-on documents đã có và giới hạn sửa.

Không reprice PO có receipts/invoices rồi kỳ vọng postings cũ tự điều chỉnh. Đó là quy trình correction khác, cần xác định tác động lịch sử.

## 6. Chi phí giao hàng: planned và unplanned

### 6.1. Planned delivery costs

Planned delivery costs được biết/lập trên PO trước theo flow, thường trên item conditions. Có thể là freight, insurance, duty hoặc khoản phù hợp. Calculation có thể fixed, quantity-based hoặc percentage.

Có thể có freight supplier khác supplier nhận PO. SAP mô tả tại [Planned Delivery Costs — Purchasing](https://help.sap.com/docs/SAP_S4HANA_ON-PREMI-SE/af9ef57f504840d2b81be8667206d485/9c80b65334e6b54ce10000000a174cb4.html).

Tên “freight” trên text chưa đủ để tạo planned delivery cost semantics. Type/category/accrual/account determination và supplier phải được thiết kế đúng. Một generic surcharge vào goods net và một planned freight clearing không tự tương đương.

### 6.2. Unplanned delivery costs

Unplanned costs được nhập ở invoice, không có provision tương ứng của chính khoản đó tại GR. Chúng có thể được phân bổ vào invoice items hoặc post separate G/L theo cấu hình.

SAP tóm tắt hai loại và integration tại [Delivery Costs — Planned and Unplanned](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0e602d466b99490187fcbb30d1dc897c/c370b6531de6b64ce10000000a174cb4.html?q=purchase+order+workflow).

Không chuyển một planned charge đã accrued sang unplanned field rồi để clearing cũ treo. Phải biết invoice đang clearing planned amount nào và extra amount là gì.

### 6.3. Không phân loại chỉ theo ngày invoice

Freight invoice đến sau goods invoice vẫn có thể là planned delivery cost nếu đã được lập và theo dõi trên PO. Ngược lại, phí xuất hiện trên cùng goods invoice có thể là unplanned nếu chưa được lập.

Cần nối condition/history và supplier/charge reference. Không gọi tất cả invoice riêng của carrier là unplanned.

### 6.4. Incoterms và thỏa thuận vận chuyển

Incoterms giúp thể hiện điều kiện giao hàng trong hợp đồng/quy trình, nhưng bản thân field này không tự quyết định mọi condition value hoặc tạo freight posting. Cần đọc pricing/configuration/integration, không suy một mã Incoterm sẽ luôn miễn phí vận chuyển.

Case không đưa tư vấn pháp lý về phân chia nghĩa vụ thương mại. Chỉ kiểm thỏa thuận giá/charge đã được cung cấp và phản ánh trong PO/posting.

## 7. Planned delivery costs từ GR đến invoice

### 7.1. Khi nhận hàng

Trong kịch bản planned delivery costs được hỗ trợ, GR có thể ghi phần chi phí dự kiến cho quantity nhận vào valuation/account assignment và clearing/provision phù hợp. Giá trị chuyển vào stock hay price difference phụ thuộc price control/valuation và cấu hình.

SAP trình bày nguyên lý tại [Planned Delivery Costs — Invoice Verification](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/af9ef57f504840d2b81be8667206d485/975eb6531de6b64ce10000000a174cb4.html?q=archive+catalog).

Không nói tất cả delivery costs luôn tăng inventory cùng một cách. Với direct consumption, receiver là account assignment object theo flow; với stock S/V hoặc valuation context khác, cần đọc posting thực tế.

Một clearing account của freight không đồng nghĩa supplier payable đã tồn tại. Công nợ nhà cung cấp được xác nhận theo invoice posting hoặc nghiệp vụ được triển khai.

### 7.2. Invoice hàng và invoice phí

Invoice có thể gồm goods items, planned delivery cost items hoặc một nhóm phí riêng theo supplier/invoicing party. Cần đối chiếu:

- PO/item/condition type hoặc charge reference.
- Quantity/value đủ điều kiện đã nhận.
- Freight supplier/invoicing party hợp lệ.
- Planned amount đã accrued, đã invoice, còn mở.
- Actual invoice amount và difference.
- Tax/currency theo flow.
- Clearing và payable đã post.
- Invoice blocked/parked/posted status.

Không lấy tổng goods PO gửi supplier để kết luận carrier được trả cùng số đó. Carrier amount cần căn cứ condition và invoice của đúng bên.

### 7.3. Partial GR không phải mỗi lần nhận toàn bộ charge

Với quantity-based freight, amount thường theo quantity được xử lý. Với fixed condition, cần kiểm controls phân bổ; không tự nói fixed fee được accrued toàn bộ ở GR đầu hoặc chia đều mọi lần.

Case PRC-05 quy định partial allocation tỷ lệ 60%/40% cho các planned charges và chia fixed fee qua hai receipts theo cùng tỷ lệ. Đây là expected kinh tế của case cần được map/kiểm theo configuration. Nếu hệ thống dùng rule khác, ghi difference và thiết kế lại expected, không ép chứng từ.

Cumulative check:

~~~text
Planned value toàn PO
  = accrued value của receipts hợp lệ
    + phần chưa nhận theo controls,
nếu không có thay đổi/reversal.

Accrued value
  = cleared by posted invoices
    + remaining clearing balance,
trong cùng charge/quantity/value scope.
~~~

Không cộng clearing balance và amount invoice như hai lần cost.

### 7.4. Planned khác actual invoice

Freight dự kiến 800.000, invoice thực 850.000 tạo extra 50.000 cần xử lý theo flow/tolerance/accounting. Có thể là difference trên planned charge hoặc một khoản thêm có bản chất riêng; không tự nhập cả 850.000 vào unplanned field rồi để 800.000 planned còn mở.

Invoice đúng amount nhưng sai carrier hoặc sai condition vẫn có thể sai reconciliation. Kiểm identity bên được trả và reference, không chỉ amount.

Bài baseline chọn invoice đúng planned để đối chiếu rõ. Các nhánh difference được giữ riêng và không dùng để sửa PO cũ mà không có quy trình.

## 8. Unplanned delivery costs và các cách phân bổ

### 8.1. Ba phương án cần phân biệt

Theo phạm vi triển khai, unplanned delivery costs có thể:

| Cách xử lý | Điều cần kiểm |
|---|---|
| Phân bổ vào goods invoice items | Eligible item values, history/current invoice và amount chia |
| Phân bổ gồm cả planned delivery cost items | Basis khác phương án chỉ goods, nguy cơ hiểu sai subtotal |
| Post separate G/L | Account/tax/account assignment theo configuration; không mặc định tăng stock/receiver như phân bổ vào items |

SAP mô tả các phương án và một số giới hạn tại [Unplanned Delivery Costs](https://help.sap.com/docs/SAP_ERP_SPV/98eed63ea3a544af84eb972dc68b0e84/c970b6531de6b64ce10000000a174cb4.html).

Không gọi việc chia khác mong muốn là “sai tỷ lệ” trước khi biết configuration chọn basis nào. Một enhancement/custom distribution cũng cần được ghi trong evidence.

### 8.2. Unplanned không tự chịu cap của PO

Không mặc định PO planned freight amount là mức chặn tự động mọi unplanned delivery costs. Cần kiểm tolerance, approval, invoice controls và monitoring thực tế.

Unplanned cost cần reason và người chịu trách nhiệm theo chính sách. Việc hệ thống cho post không tự chứng minh đã được duyệt thương mại hoặc đúng capitalization policy.

Không biến một limit approval thành bằng chứng invoice amount hợp lệ khi charge không có cơ sở. Các kiểm soát pricing, budget và authorization cần phối hợp.

### 8.3. Invoice sau khi hàng đã được invoiced

Nếu goods invoice đã hoàn tất mà có phí thêm, chọn invoice/subsequent debit procedure được hỗ trợ và references phù hợp. Không tạo goods quantity giả để post một khoản chỉ tăng amount.

Subsequent debit/credit có ý nghĩa khác invoice quantity thường. Ghi rõ quantity reference, amount và tác động trên history/valuation.

SAP có hướng dẫn phạm vi truyền thống tại [Entering Unplanned Delivery Costs](https://help.sap.com/docs/SAP_ERP/98eed63ea3a544af84eb972dc68b0e84/a071b6531de6b64ce10000000a174cb4.html?version=6.18.latest). Không áp từng bước giao diện đó cho mọi Cloud app/API nếu không có feature tương ứng.

### 8.4. History không luôn tách riêng mọi thành phần

Một số report/history có thể không tách unplanned distributed costs khỏi price variances theo cách người dùng mong đợi; separate G/L posting cũng có thể cần truy journal ngoài history view.

Để đối chiếu, giữ invoice header/detail, simulation/posting và mapping vào accounts/objects. Không kết luận không có unplanned charge chỉ vì một cột PO history không hiển thị nó.

Ngược lại, không gắn nhãn “unplanned freight” cho mọi invoice price difference; cần dữ kiện charge và source.

## 9. Tình huống giả lập PRC-05

### 9.1. Phạm vi

PRC-05 là case tự chứa do bài thiết kế, độc lập với dữ liệu sản xuất thật. Dùng VND, không tax/FX/cash discount/rebate/rounding difference trong baseline. Hai items mua stock; không có xuất kho sau receipt trong cửa sổ kiểm.

| Nội dung | Giả định |
|---|---|
| Company mô tả | C505 |
| Plant | P505 |
| Purchasing organization | O505 |
| Supplier hàng | SUP-G05 |
| Carrier/freight supplier | FWD-05 |
| Insurance supplier | INS-05 |
| PO/item labels | PO-PRC05, item 10 và 20 |
| Pricing date |15/06/2027 |
| Source validity | Có hiệu lực tại pricing date theo fixture |
| Stock valuation baseline | Flow V phù hợp, toàn chi phí case được ghi vào stock theo thiết kế, đủ stock coverage |
| Follow-on | GR hai đợt, goods invoice, freight/insurance invoices |
| Payment | Không thực hiện |
| Update nguồn giá | Chỉ test trên fixture, không sửa master dùng chung |

Các mã là mô tả, chưa phải company code/PO đã tạo. Cần map vào tổ chức, supplier và material giả hợp lệ. Baseline valuation là giả định đối chiếu, không là chỉ dẫn kế toán chung.

Nếu tenant dùng standard price hoặc ledger/valuation khác, giữ pricing arithmetic nhưng lập posting expected riêng. Không đổi price control của material thật để chạy lab.

### 9.2. Quantity và gross price

| Item | Material | Order quantity | Gross unit price | Gross value |
|---|---|---:|---:|---:|
|10 | MAT-A05 |100 KG |100.000 VND/KG |10.000.000 |
|20 | MAT-B05 |50 EA |200.000 VND/EA |10.000.000 |
|**Tổng** | |Không cộng KG với EA | |**20.000.000** |

Raw price tương đương:

~~~text
Item 10:1.000.000 VND/10 KG.
Item 20:2.000.000 VND/10 EA.
~~~

Không đổi gross unit price vì raw price value lớn 10 lần; price unit cũng là 10. Hai dòng có cùng gross value nhưng khác quantity/unit.

### 9.3. Discount và surcharge vào goods net

| Item | Discount | Base discount | Surcharge | Base surcharge |
|---|---:|---|---:|---|
|10 |10% |Gross item 10 |2% |Gross sau discount item 10 |
|20 |5% |Gross item 20 |2% |Gross sau discount item 20 |

Surcharge này là phần giá hàng được supplier invoiced, không phải planned delivery cost. Case gọi nó là phụ phí xử lý sản phẩm; không đồng nhất nó với handling freight ở mục sau.

Không có compound surcharge khác, không discount trên planned delivery costs. Condition labels trong bài không phải codes đã cấu hình.

### 9.4. Planned delivery costs

| Charge | Item 10 | Item 20 | Bên invoice | Chính sách |
|---|---:|---:|---|---|
| Freight theo quantity |3.000 VND/KG × 100 KG=300.000 |6.000 VND/EA × 50 EA=300.000 |FWD-05 |Không nằm trong goods net |
| Insurance |1% net goods item 10 |1% net goods item 20 |INS-05 |Base sau discount+surcharge |
| Fixed handling toàn PO |100.000 |100.000 |FWD-05 |Tổng 200.000, chia theo gross value bằng nhau |

Fixed handling là một khoản riêng được thỏa thuận, chưa nằm trong freight rate. Không cộng thêm header amount 200.000 sau hai item allocations 100.000.

Các charge đều planned, valid và eligible cho valuation/accrual theo cấu hình case. Không có miscellaneous provision với cơ chế invoice khác trong baseline.

### 9.5. Receipts và invoices

GR hai đợt:

| Đợt | Item 10 | Item 20 | Tỷ lệ so quantity PO |
|---|---:|---:|---:|
|GR-1 |60 KG |30 EA |60% mỗi item |
|GR-2 |40 KG |20 EA |40% mỗi item |
|**Tổng** |**100 KG** |**50 EA** |**100%** |

Mọi goods/charges baseline giữ nguyên unit price/rates; planned fixed handling được phân bổ 60/40 qua receipts theo expected của case. Không có reversal, overdelivery hoặc price change trong baseline.

Invoices sau receipts đầy đủ:

- SUP-G05 invoice toàn goods net.
- FWD-05 invoice freight và fixed handling theo planned conditions.
- INS-05 invoice insurance theo planned conditions.
- Amount đúng dự kiến, không tax/FX/difference.
- Không post payment nên payable còn theo invoices.

Nếu một channel không hỗ trợ một partner/charge feature, giữ BLOCKED và chọn phương án triển khai được phép. Không đổi invoicing party tùy ý để làm số khớp.

## 10. Tính giá hàng

### 10.1. Item 10

~~~text
Gross =100 KG × 100.000 =10.000.000.
Discount =10% × 10.000.000 =-1.000.000.
Base sau discount =9.000.000.
Surcharge =2% × 9.000.000 =180.000.
Goods net =9.180.000.
Net unit price =91.800 VND/KG.
~~~

Surcharge không phải 200.000 vì base không còn 10.000.000. Nếu actual surcharge 200.000, trace from/to/base chứ không chỉ rate 2%.

### 10.2. Item 20

~~~text
Gross =50 EA × 200.000 =10.000.000.
Discount =5% × 10.000.000 =-500.000.
Base sau discount =9.500.000.
Surcharge =2% × 9.500.000 =190.000.
Goods net =9.690.000.
Net unit price =193.800 VND/EA.
~~~

Không dùng discount 10% của item 10 cho cả header nếu policy case yêu cầu 5% riêng ở item 20.

### 10.3. Goods subtotal

| Dòng | Item 10 | Item 20 | Tổng |
|---|---:|---:|---:|
|Gross |10.000.000 |10.000.000 |20.000.000 |
|Discount |-1.000.000 |-500.000 |-1.500.000 |
|Surcharge |180.000 |190.000 |370.000 |
|**Goods net** |**9.180.000** |**9.690.000** |**18.870.000** |

Cân đối:20.000.000-1.500.000 + 370.000 = 18.870.000. Không cộng subtotal 9.000.000/9.500.000 lần nữa.

Gross total 20.000.000 không phải supplier goods invoice trong case. Supplier goods invoice theo net 18.870.000.

## 11. Tính planned delivery costs và chi phí mua về

### 11.1. Insurance và handling

~~~text
Insurance item 10 =1% × 9.180.000 =91.800.
Insurance item 20 =1% × 9.690.000 =96.900.
Insurance total =188.700.

Handling total 200.000:
  item 10 allocation 100.000.
  item 20 allocation 100.000.
~~~

Nếu schema tính insurance 1% gross thì tổng 200.000, khác baseline 11.300. Đó là khác base, không phải rounding.

### 11.2. Planned delivery total

| Charge | Item 10 | Item 20 | Tổng VND |
|---|---:|---:|---:|
|Freight |300.000 |300.000 |600.000 |
|Insurance |91.800 |96.900 |188.700 |
|Handling |100.000 |100.000 |200.000 |
|**Planned delivery costs** |**491.800** |**496.900** |**988.700** |

Planned freight+handling của FWD-05 là 800.000; insurance của INS-05 là 188.700. Không gộp cả 988.700 vào payable carrier nếu insurance được bên khác invoiced.

### 11.3. Tổng chi phí mua về của case

| Item | Goods net | Planned delivery | Tổng | Giá trên một đơn vị item |
|---|---:|---:|---:|---:|
|10 |9.180.000 |491.800 |9.671.800 |96.718 VND/KG |
|20 |9.690.000 |496.900 |10.186.900 |203.738 VND/EA |
|**Tổng** |**18.870.000** |**988.700** |**19.858.700** |Không cộng KG với EA |

Không cộng 96.718/KG và 203.738/EA để tạo một “unit price toàn PO”. Hai UoM khác nhau; tổng value 19.858.700 có nghĩa, tổng unit prices không có cùng cơ sở.

Trong baseline không tax/cash discount/khác khoản, phép mua về này có thể khớp chỉ tiêu effective tương ứng nếu schema definition phù hợp. Không dùng tên effective như lời khẳng định mọi app phải hiện cùng field total.

### 11.4. Ba phép kiểm độc lập

~~~text
Goods 20.000.000-discount 1.500.000+surcharge 370.000
  =18.870.000.

Freight 600.000+insurance 188.700+handling 200.000
  =988.700.

18.870.000 + 988.700
  =19.858.700.
~~~

Các phép kiểm là những cách cân đối cùng bộ dữ liệu, không phải các nhóm để cộng tất cả một lần nữa.

## 12. GR và clearing của case

### 12.1. Đợt 60%

| Nhóm | Item 10 | Item 20 | Tổng VND |
|---|---:|---:|---:|
|Goods net nhận |5.508.000 |5.814.000 |11.322.000 |
|Freight |180.000 |180.000 |360.000 |
|Insurance |55.080 |58.140 |113.220 |
|Handling |60.000 |60.000 |120.000 |
|**Tổng nhận/valuation case** |**5.803.080** |**6.112.140** |**11.915.220** |

Theo expected baseline:

~~~text
Goods GR-IR credit 11.322.000.
Freight/handling clearing credit 480.000.
Insurance clearing credit 113.220.
Inventory debit tổng 11.915.220.
~~~

Đây là sơ đồ value của giả định case; tài khoản số và cách chia journal cần đọc từ tenant. Không tự post một entry manual để thay chứng từ GR.

### 12.2. Đợt 40%

| Nhóm | Item 10 | Item 20 | Tổng VND |
|---|---:|---:|---:|
|Goods net nhận |3.672.000 |3.876.000 |7.548.000 |
|Freight |120.000 |120.000 |240.000 |
|Insurance |36.720 |38.760 |75.480 |
|Handling |40.000 |40.000 |80.000 |
|**Tổng nhận/valuation case** |**3.868.720** |**4.074.760** |**7.943.480** |

Cumulative:

~~~text
Inventory valuation 19.858.700.
Goods GR-IR18.870.000.
Freight/handling clearing 800.000.
Insurance clearing 188.700.
~~~

Chỉ áp các số này nếu receipt/valuation đã được post và không có invoice/reversal/khác transaction tại cutoff. Một PO condition amount không tự là clearing balance đã post.

### 12.3. Invoice baseline

| Invoicing party | Charge/giá trị | Debit clearing | Credit payable |
|---|---|---:|---:|
|SUP-G05 |Goods net |18.870.000 |18.870.000 |
|FWD-05 |Freight+handling planned |800.000 |800.000 |
|INS-05 |Insurance planned |188.700 |188.700 |
|**Tổng** | |**19.858.700** |**19.858.700** |

Vì baseline invoice đúng amount đã accrued, clearing được giải quyết về 0 trong phạm vi đã đủ receipts/invoices; không cộng thêm một lần inventory 19.858.700 khi post invoices.

Payable tổng 19.858.700 chưa được thanh toán. Clearing 0 không phải payable 0. Không có payment evidence nên không kết luận tiền đã ra.

### 12.4. Invoice carrier mới có một phần

Nhánh riêng: goods và insurance invoices đã post đủ; FWD-05 mới invoice 480.000 tương ứng đợt đầu theo fixture.

Expected:

~~~text
Freight/handling accrued 800.000.
Đã cleared 480.000.
Còn clearing 320.000.
Carrier payable đãpost 480.000.
~~~

Không xóa 320.000 bằng cách final-invoice flag khi charge thực sự chưa invoiced. Cần kiểm receipt/charge/invoice history và căn cứ đã hoàn tất hay còn tiếp.

Không lấy 320.000 cộng vào landed cost lần nữa; inventory đã nhận chi phí planned theo baseline receipts.

## 13. Thí nghiệm thay đổi và lỗi có chủ đích

Mỗi scenario dưới đây bắt đầu từ baseline hoặc cutoff được ghi rõ. Không cộng các nhánh test vào giá trị mua thực hiện của PO chuẩn.

### 13.1. Surcharge bị tính trên gross

Nếu surcharge 2% của cả hai items tính trên gross 10.000.000 thay vì base sau discount:

~~~text
Surcharge sai item 10:200.000, tăng 20.000.
Surcharge sai item 20:200.000, tăng 10.000.
Goods net sai:18.900.000, tăng 30.000.

Insurance 1% goods net cũng tăng 300.
Freight/handling giữ 800.000.
Chi phí mua về sai:19.889.000.
Chênh so baseline:30.300.
~~~

Rate 2% vẫn đúng về con số; lỗi nằm ở base. Nếu chỉ nhìn rate mà không nhìn condition base, ca có thể bị đánh PASS nhầm.

Sửa from/to/base/routine theo thiết kế, không giảm rate xuống tỷ lệ lẻ để ra lại 370.000 trên base sai.

### 13.2. Fixed fee bị nhân theo item

Baseline fixed handling toàn PO200.000 được chia 100.000 mỗi item. Giả sử cấu hình/payload làm mỗi item nhận full 200.000:

~~~text
Handling sai total 400.000.
Tăng 200.000 so baseline.
Chi phí mua về sai:20.058.700.
~~~

Có thể do duplicate condition control hoặc người dùng nhập cả header và item charges. Cần trace source/control, không tự xóa một line bất kỳ khỏi export.

Sau sửa, kiểm header/source amount 200.000, allocations 100.000 + 100.000 và cumulative receipt accrual đúng. Không chỉ totalPO đúng mà partialGR vẫn accrued full fee ở mỗi đợt.

### 13.3. Gross price item 10 tăng 105.000/KG

Giữ quantity 100 KG, discount 10%, surcharge 2% trên sau discount, insurance 1% goods net và freight/handling như baseline:

~~~text
Gross item 10:10.500.000.
Discount:-1.050.000.
Surcharge:189.000.
Goods net item 10:9.639.000.
Insurance item 10:96.390.
Freight+handling item 10:400.000.
Tổng item 10:10.135.390.

Item 20 giữ 10.186.900.
TổngPO theo chi phí case:20.322.290.
~~~

So baseline tăng 463.590, gồm goods 459.000 và insurance 4.590. Không gọi toàn chênh là giá cơ bản 500.000 vì discount/surcharge/base insurance cùng tác động.

Nếu actual thay gross bằng nguồn 105.000 nhưng discount record bị mất, expected khác. Bằng chứng phải cho thấy đủ condition lines, không chỉ gross source mới.

### 13.4. Scale boundary chỉ trên item 10

Nhánh scale độc lập chỉ kiểm giá hàng item 10, chưa cộng delivery costs. Dùng from-scale ở mục 5.3, discount 10% và surcharge 2% giữ nguyên:

| Quantity | Gross unit theo scale | Goods net unit | Goods net value |
|---|---:|---:|---:|
|99 KG |100.000/KG |91.800/KG |9.088.200 |
|100 KG |95.000/KG |87.210/KG |8.721.000 |

Tổng goods value ở 100 KG thấp hơn 99 KG vì chính sách scale áp giá mới cho toàn quantity tại threshold. Điều đó có thể đúng theo giả định, không phải lỗi số học. Không diễn giải thành graduated scale.

Kiểm đúng 99, 100 và 101 KG trên fixture nếu cần boundary đầy đủ. Khi đưa freight/insurance trở lại, phải tính theo quantity/base mới; không dùng delivery total 988.700 của baseline hai items cho nhánh đơn item này.

### 13.5. Unplanned cost 370.000 phân bổ vào goods items

Nhánh sau baseline receipts và invoices goods được thiết kế để xử lý khoản phát sinh mới 370.000. Giả định method/config đủ điều kiện phân bổ theo goods values đã cho và không gồm planned delivery costs trong basis:

~~~text
Goods values ratio:
9.180.000 :9.690.000 =18:19.

Unplanned allocation:
Item 10:370.000 × 18/37 =180.000.
Item 20:370.000 × 19/37 =190.000.
~~~

Theo giả định stock V, còn đủ stock coverage và policy cho tăng stock bằng khoản này:

| Item | Baseline value | Unplanned thêm | Value mới |
|---|---:|---:|---:|
|10 |9.671.800 |180.000 |9.851.800 |
|20 |10.186.900 |190.000 |10.376.900 |
|**Tổng** |**19.858.700** |**370.000** |**20.228.700** |

Unit values mới:98.518 VND/KG và 207.538 VND/EA. Không thêm quantity hàng vì đây là extra amount trong flow được chọn, không phải receipt mới.

Nếu configuration bao gồm planned delivery costs trong distribution basis, tỷ lệ có thể khác 18:19. Nếu history/current invoice basis khác, cũng cần expected mới. Bảng chỉ chứng minh phương án đã chốt của nhánh này.

### 13.6. Cùng unplanned 370.000 nhưng post separate G/L

Nhánh độc lập với cùng khoản phát sinh, configuration chọn separate G/L:

~~~text
Stock baseline giữ 19.858.700 theo giả định.
Separate delivery expense 370.000 vào account được xác định.
Tổng nghĩa vụ invoice tăng 370.000 theo flow.
~~~

Không ghi stock tăng như mục 13.5 nếu configuration thực post separate account. Hai cách có thể cùng tổng cash obligation cuối nhưng khác allocation/valuation/reporting.

Không tự đưa separate expense vào CC-A chỉ vì account assignment của một PO item nào đó. Receiver/tax/defaults cần kiểm theo setting actual.

### 13.7. Carrier invoice 850.000 thay planned 800.000

Đây là difference trên charge carrier đã planned trong nhánh phù hợp, không tự coi toàn 850.000 là unplanned.

Expected bridge:

~~~text
Planned carrier clearing 800.000.
Carrier invoice 850.000.
Extra 50.000 cần xử lý theo tolerance/account determination.
Insurance 188.700 và goods 18.870.000 không đổi.
Tổng invoice obligations:19.908.700.
~~~

Nếu thiết kế valuation baseline cho phép difference 50.000 tăng stock và đủ coverage, stock expected 19.908.700. Nếu amount vào price difference/expense hoặc invoice bị block, ghi expected đúng phương án đó.

Cần kiểm invoice simulation/posting và block status. Không đánh PASS vì total invoice cân mà không biết 50.000 đi đâu. Không post thêm planned clearing 800.000 lần nữa.

### 13.8. Thiếu freight supplier hoặc sai bên invoice

Một condition amount 300.000 có thể đúng nhưng gắn sai supplier. Ca cần xác minh freight supplier/partner theo charge và invoice party.

Nếu invoice của SUP-G05 bao gồm carrier charge đã được FWD-05 invoice riêng, phải phát hiện nguy cơ duplicate liability. So reference, charge basis và PO history, không chỉ so invoice numbers khác nhau.

Không đặt một quy tắc “supplier hàng luôn phải khác carrier”. Một supplier có thể invoice cả hàng và phí nếu hợp đồng/configuration cho phép. PRC-05 chỉ tách ba parties theo dữ kiện đã cho.

## 14. Tax, currency, rounding và các khoản không thuộc baseline

### 14.1. Tax phải có base và recoverability riêng

Baseline bỏ tax để tách pricing/delivery. Khi thêm tax, cần xác định tax procedure/code, base, recoverable/non-deductible treatment và invoice rules theo hệ thống.

Không mặc định một tỷ lệ VAT quốc gia hoặc một quy tắc pháp lý từ ví dụ. Không cộng toàn bộ recoverable input tax vào cost mua về chỉ vì nó có trên invoice. Thuế không được khấu trừ có thể có treatment khác theo accounting design.

Bài không đưa hướng dẫn thuế/pháp lý. Người thực hành phải dùng dữ liệu và tax treatment đã được đội tài chính xác nhận cho environment của mình.

### 14.2. Currency có nhiều lớp

Condition có thể có currency khác document currency; accounting có local/group currencies. Ghi rate type/date và quotation/conversion được dùng.

Không cộng 100 USD với 200.000 VND như cùng measure. Không lấy tỷ giá hiện tại của ngày kiểm để thay historical posted amount nếu mục tiêu đối chiếu actual invoice/GR.

Chênh FX giữa PO/GR/IR không tự là condition pricing sai. Tách source amount, document currency value và posted currency values trước phân loại.

### 14.3. Rounding và phần dư phân bổ

Nếu header fee chia ra số lẻ hoặc rate tạo nhiều decimals, xác định currency precision, rounding ở condition/item/document và nơi nhận residual.

Các kiểm bắt buộc:

- Sum allocations bằng amount được phân bổ trong precision đã chốt.
- Unit price  ×  quantity được so với value cùng rounding basis.
- Không bỏ một item residual khỏi report.
- Không đặt tolerance lớn để che sai price unit hoặc base.

PRC-05 baseline được thiết kế số nguyên VND. Không dùng rounding để giải thích chênh 11.300 insurance hoặc 200.000 fixed duplication.

### 14.4. Cash discount và rebate

Cash discount ở payment terms khác trade discount của PO. Nó không tự làm goods invoice base giảm theo cùng cách một pricing discount, và không chắc được hưởng nếu thanh toán không đủ điều kiện.

Rebate/subsequent settlement cũng có thể được xử lý ở kỳ/quy trình riêng. Không trừ một rebate dự kiến hai lần: một lần vào PO net và một lần khi settlement mà không có căn cứ.

Baseline không có hai yếu tố này. Khi mở rộng, ghi thời điểm nhận biết, accounting relevance và report measure trước cộng vào effective price hoặc savings.

## 15. Quy trình cấu hình và kiểm chứng pricing

### 15.1. Phiếu chính sách giá/charge

~~~text
Nhu cầu thương mại:
Supplier/material/organization keys:
Source contract/info record/general/manual:
Gross price và pricing unit:
Discount/surcharge calculation types:
Base và thứ tự:
Scale basis/type/group:
Pricing date và validity:
Manual override/repricing policy:
Header/item allocation:
Statistical/inactive/exclusion controls:
Planned delivery cost classification:
Freight/insurance invoice parties:
Accrual/account determination:
Unplanned distribution method:
Tax/currency assumptions:
GR/IR/history expectations:
Workflow/output/authorization:
~~~

Không bắt đầu bằng “copy freight type để cộng thêm tiền” mà chưa biết invoice clearing, supplier, capitalization và base. Một generic surcharge có thể làm net đúng số nhưng sai kế toán planned delivery.

### 15.2. Triển khai đúng phạm vi công cụ

Theo product/edition, sử dụng configuration environment và các object được hỗ trợ. Có thể cần condition table/access sequence/type, schema determination và schema steps, nhưng không phải mọi môi trường cho thay toàn bộ bằng GUI Customizing.

Không sao chép logic SD pricing procedure determination sang MM chỉ vì cả hai dùng condition technique. Các key tổ chức/partner và scope khác nhau.

Object dùng chung cần nơi sử dụng và regression scope. Sửa một surcharge base dùng chung có thể ảnh hưởng nhiều suppliers/materials, không chỉ PO test.

### 15.3. Chuỗi kiểm một PO

1. Chốt source và fixture, không dùng giá ngẫu nhiên.
2. Tạo PO với đúng quantity, unit, supplier và pricing date.
3. Đọc schema/analysis để biết nguồn conditions.
4. So từng base/rate/condition value và active status.
5. Đọc subtotals net/effective theo definition.
6. Kiểm planned charges, invoice parties và allocations.
7. Lưu/submit và đọc lại pricing elements.
8. Chạy partial receipt được phép trong môi trường thử, đọc valuation/clearing.
9. Kiểm invoices hàng/phí và differences/blocking.
10. Đối chiếu cumulative values, history và final accounts/objects.

PO saved không tự là end-to-end PASS. Simulation invoice không tự là actual posting. Payment không nằm trong baseline, nên không kết luận đã trả tiền từ status invoice posted.

### 15.4. Approval và output sau thay đổi

Thay gross price, quantity, freight hoặc conditions có thể ảnh hưởng approval restart/output theo cấu hình. Cần kiểm requirement của tổ chức, không tự nói mọi thay đổi đều reapprove hoặc không thay đổi nào cần.

Một statistical condition có thể không in ra supplier output theo controls; một net goods price có thể không gồm carrier invoice riêng. Đọc output thật để chắc người nhận hiểu số nào họ phải invoice.

Không gửi output supplier thật trong lab. Có thể tạo preview/test output theo phương thức được môi trường cho phép và ghi rõ trạng thái.

## 16. Bằng chứng dữ liệu và report grain

### 16.1. Những gì cần đọc ở pricing element

| Nhóm | Fields/ý nghĩa cần có |
|---|---|
| Identity | PO/item, pricing document/step/counter theo model |
| Semantics | Condition type/category/description |
| Calculation | Base, rate, calculation type, price unit/UoM |
| Currency | Condition/document currency và conversion liên quan |
| Source | Record/access/origin, manual indicator nếu có |
| Status | Active/inactive/statistical/accrual relevance |
| Value | Condition amount, subtotal và rounding |
| Delivery | Freight supplier/account relevance nếu được cung cấp |

SAP có mapping pricing elements PO trong [API CDS Views for Purchase Order](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/af9ef57f504840d2b81be8667206d485/1d6f6bea1c3b4f049742e15a81ff86a0.html?q=%22flexible+workflow%22). Dùng view/API released và quyền của release thực tế; không đọc/sửa bảng chỉ từ tên field trong tài liệu.

Field names và giá trị enum của channel cần contract riêng. Không suy rate 100 trong một raw API luôn nghĩa 100% hoặc 100 VND nếu representation/scaling khác.

### 16.2. Không cộng item value theo mỗi condition/history line

Một PO item có nhiều conditions, receipts và invoices. Join thẳng cả ba có thể nhân value.

Ví dụ goods net 9.180.000 của item 10 xuất hiện cùng 4 pricing lines và 2 receipts không có nghĩa cost 8 × 9.180.000. Cần measure/grain:

~~~text
PO item net value:PO/item.
Condition value:PO/item/pricing step/counter và context.
Receipt value:material document/item/valuation context.
Invoice value:invoice/item/charge/account context.
Clearing balance:posted lines theo account/PO/item/charge/ledger/currency.
~~~

Không dùng DISTINCT amount để chữa join: hai charge hợp lệ có thể cùng 100.000. Dùng key và aggregation đúng trước nối.

### 16.3. PO history và journal đều cần

PO history giúp nối goods/delivery invoices và receipts; journal/cost detail chứng minh tài khoản/receiver/value. Nếu history không hiển thị unplanned separate G/L, cần nguồn bổ sung phù hợp.

Không thấy charge ở một layout không chứng minh không có posting. Không có quyền đọc freight supplier amount cũng không có nghĩa amount 0.

Một snapshot trước invoice carrier và một snapshot sau invoice carrier có clearing balances khác hợp lệ. Ghi cutoff, posting period và extraction time.

### 16.4. Mẫu nhật ký một ca

~~~text
PRICING_TEST_ID:
CASE_BRANCH_ENVIRONMENT_RELEASE:
PO_ITEM_AND_CHANNEL:
SUPPLIER_AND_CHARGE_PARTIES:
QUANTITY_ORDER_PRICE_UNIT_CURRENCY:
PRICING_DATE_SOURCE_VALIDITY:
SCHEMA_CONDITION_SOURCE:
EXPECTED_BASE_RATE_VALUE:
ACTIVE_STATISTICAL_ACCRUAL_STATUS:
HEADER_ITEM_ALLOCATION:
NET_EFFECTIVE_DEFINITION:
GR_QUANTITY_VALUE_AND_CLEARING:
INVOICE_PARTY_REFERENCE_VALUE:
UNPLANNED_METHOD_OR_PRICE_DIFFERENCE:
POSTED_STOCK_EXPENSE_CLEARING_PAYABLE:
ACTUAL_RESULT: CHUA_THUC_HIEN
RESPONSE_LOG_AND_READBACK:
EVIDENCE_INDEX:
DEFECT_CHANGE_RETEST:
~~~

Không ghi expected vào actual như đã chạy. Evidence phải thuộc đúng run/actor và không chứa credentials/token.

## 17. Chẩn đoán và kiểm hồi quy

| Hiện tượng | Kiểm trước | Không sửa vội |
|---|---|---|
| Gross lệch 10 lần | Price unit, UoM và conversion | Chia total thủ công |
| Discount đúng rate nhưng sai value | Base/sequence và eligible conditions | Đổi rate để bù |
| Giá không lấy info record | Key/access/date/source/reference/manual control | Sửa PO price rồi báo automatic pricing đạt |
| Record có nhưng inactive | Requirement/exclusion/manual selection và trace | Xóa line khỏi evidence |
| Header fee bị nhân | Duplicate/group/header-item control và allocation | Bỏ một row report |
| Scale không đổi giá ở 100 KG | Basis/unit/type/date và pricing action | Tăng discount tùy ý |
| Net goods đúng nhưng landed thiếu | Planned charge classification/accrual/value scope | Gộp freight vào gross để che |
| Statistical freight không vào net | Net definition và accounting relevance | Kết luận không có cost |
| Carrier invoice không được propose | Charge party, GR/history và selection | Đổi supplier tùy ý |
| Clearing còn sau invoice | Partial amount, condition/reference/difference/reversal | Final-flag để xóa số |
| Invoice freight bị tính hai lần | Planned clearing và unplanned/manual extra | Chỉ nhìn total cân |
| Unplanned phân bổ khác expected | Configuration basis/history/current invoice/enhancement | Ép tỷ lệ bằng sửa goods price |
| Inventory không tăng toàn delivery cost | Price control/stock coverage/expense/price difference | Kết luận pricing sai |
| PO net khác invoice gross | Tax/charges/currency/cash terms | Coi hai fields cùng nghĩa |
| Report total tăng theo sốconditions | Grain và join cardinality | DISTINCT amount |
| Invoice posted nhưng chưa paid | Payable/payment evidence | Gọi clearing 0 là đã thanh toán |
| Source đổi nhưng PO giữ giá cũ | Repricing policy/action/manual controls | Giả định master tự đẩy vào mọi PO |

Root cause cần bằng chứng. Nếu chưa xác minh, ghi chưa xác định thay vì đổi đồng thời schema, record và invoice.

### 17.1. Hồi quy sau sửa

- Sửa price unit: quantity và normalized unit price đúng, goods value và charges phụ thuộc đúng.
- Sửa surcharge base: hai items đúng 9.180.000/9.690.000, insurance 188.700, total 19.858.700.
- Sửa header fee: tổng 200.000, allocations và partial accrual không duplicate.
- Sửa source/date: record mong muốn được chọn, boundary và manual controls vẫn đúng.
- Sửa planned charge partner: invoice đúng party/condition, không liability trùng.
- Sửa unplanned method: allocation/account đúng; planned clearing không bị bỏ quên.
- Sửa report: source postings giữ nguyên, keys và aggregates đúng.
- Sửa invoice difference: amount tới đúng account/stock, block status và clearing được đọc lại.

Không tạo receipt/invoice thật lặp để chụp thêm bằng chứng. Dùng copy/fixture và references rõ để kiểm side effects.

## 18. Ma trận kiểm thử PRC-05

| Mã | Nội dung | Kỳ vọng |
|---|---|---|
| PR-01 | Scope/source | Đúng schema, supplier, plant, dates, quantity và unit |
| PR-02 | Raw price unit |1.000.000/10 KG và 2.000.000/10 EA chuẩn hóa đúng |
| PR-03 | Item 10 |Gross 10.000.000, discount-1.000.000, surcharge 180.000 |
| PR-04 | Item 20 |Gross 10.000.000, discount-500.000, surcharge 190.000 |
| PR-05 | Goods net |18.870.000 |
| PR-06 | Insurance base |91.800 + 96.900 = 188.700 |
| PR-07 | Freight |600.000, đúng quantity units |
| PR-08 | Handling |200.000 tổng, 100.000 mỗi item |
| PR-09 | Planned total |988.700 |
| PR-10 | Chi phí case |19.858.700, không cộng unit prices KG/EA |
| PR-11 | GR60% |11.915.220 valuation theo giả định |
| PR-12 | GR40% |7.943.480, cumulative 19.858.700 |
| PR-13 | Clearing trước invoice |Goods 18.870.000, carrier 800.000, insurance 188.700 |
| PR-14 | Invoice parties |SUP-G05/FWD-05/INS-05 đúng khoản |
| PR-15 | Invoice baseline |Clearing 0, payable 19.858.700, chưa payment |
| PR-16 | Partial carrier invoice |Clearing 320.000 còn, không cộng lại cost |
| PR-17 | Wrong surcharge base |Phát hiện total 19.889.000 trái baseline |
| PR-18 | Duplicated handling |Phát hiện 20.058.700 trái baseline |
| PR-19 | Price 105.000 branch |20.322.290, giải thích các drivers |
| PR-20 | Scale 99/100 |Goods 9.088.200/8.721.000 theo from-scale |
| PR-21 | Unplanned distributed |370.000→180.000/190.000 theo basis nhánh |
| PR-22 | Unplanned separate G/L |Stock baseline giữ, expense 370.000 theo setting |
| PR-23 | Carrier difference |850.000 invoice, extra 50.000 xử lý đúng |
| PR-24 | Statistical/inactive |Không cộng tùy ý; relevance/readback có căn cứ |
| PR-25 | Repricing |Source/document versions và actual action được ghi |
| PR-26 | Header/item/report grain |Không nhân amount theo lines/history |
| PR-27 | Tax/FX extension |Chỉ kiểm khi có fixture/expected riêng |
| PR-28 | Evidence |Pricing lines, GR, invoices, journal/cutoff cùng scenario |

Các ca là kế hoạch expected. Chức năng không được triển khai hoặc thiếu fixture phải ghi BLOCKED/ngoài phạm vi có căn cứ, không đánh PASS bằng phép tính tay. Một calculation đúng không thay kiểm posted accounts.

## 19. Bài thực hành độc lập

### 19.1. Đề bài

Dùng PRC-05:

- Item 10:100 KG × 100.000, discount 10%, surcharge 2% trên sau discount.
- Item 20:50 EA × 200.000, discount 5%, surcharge 2% trên sau discount.
- Freight 300.000 mỗi item; insurance 1% goods net mỗi item.
- Fixed handling 200.000 toàn PO, chia 100.000 mỗi item.
- Charges planned; carrier FWD-05 invoice freight+handling, INS-05 invoice insurance, SUP-G05 invoice goods.
- GR60% rồi 40% mỗi item, charge allocation cùng tỷ lệ theo case.
- Không tax/FX/cash discount/difference trong baseline, không payment.
- Unplanned nhánh 370.000 phân bổ goods-only theo value; carrier difference 850.000 là nhánh khác.

Nhiệm vụ:

1. Phân biệt condition type, record, access sequence, schema và pricing element của PO.
2. Tính gross/discount/surcharge/goods net cho từng item; chỉ rõ base từng phần trăm.
3. Tính planned costs và giá trị mua về từng item, tổng PO.
4. Giải thích vì sao không cộng các unit prices khácUoM hoặc header fee cộng allocations.
5. Lập expected GR60/40 và clearing theo goods/carrier/insurance.
6. Lập invoice-party/payable bridge; giải thích clearing 0 khác payable 0.
7. Tính nhánh surcharge trên gross và fixed handling bị duplicate.
8. Tính nhánh item 10 gross 105.000; phân rã chênh goods/insurance.
9. Giải thích scale 99/100 và khác graduated scale.
10. Tính unplanned 370.000 goods-only; so với phương án separate G/L.
11. Thiết kế kiểm carrier invoice 850.000 thay 800.000, nêu bằng chứng extra 50.000 đi đâu.
12. Viết ca source record đổi nhưng PO chưa reprice; giữ manual lines và approval/output effects theo thiết kế.
13. Chọn ba dữ kiện còn thiếu trước khi thêm tax/FX.
14. Lập defect planned freight bị nhập lại unplanned; nêu kiểm clearing, payable và actual valuation.
15. Lập report grain không double count pricing/history/invoice lines.

Nếu chưa có tenant, để actual CHƯA THỰC HIỆN. Không gửi output supplier hoặc post payment thật trong bài lab.

### 19.2. Phần tự đối chiếu

**1. Các lớp.** Type định nghĩa loại yếu tố/cách tính; record là dữ liệu nguồn theo key/date; access sequence tìm records; schema xếp bước/base/controls; PO pricing elements là kết quả thực tế của document. Source có không đủ chứng minh đã được chọn.

**2. Goods.** Item 10 gross 10.000.000, discount-1.000.000, surcharge 180.000, net 9.180.000. Item 20 gross 10.000.000, discount-500.000, surcharge 190.000, net 9.690.000. Total 18.870.000. Surcharge không tính 2% gross.

**3. Delivery.** Freight 600.000, insurance 188.700, handling 200.000, total 988.700. Item 10 tổng 9.671.800, item 20 tổng 10.186.900, total 19.858.700. Unit 96.718/KG và 203.738/EA, không cộng hai unit prices khác dimension.

**4. Không cộng lặp.** Header 200.000 và allocations 100.000 + 100.000 là cùng khoản. Subtotal cũng không là cost bổ sung. Statistical/inactive cần semantics, không cộng mọi row.

**5. GR.**60% nhận 11.915.220, 40% nhận 7.943.480. Cumulative goods clearing 18.870.000, carrier 800.000, insurance 188.700 theo giả định. Chỉ có posted receipts mới có expected balances tương ứng.

**6. Invoices.** Goods 18.870.000, carrier 800.000, insurance 188.700; tổng payable 19.858.700. Clearing 0 vì invoice đúng planned, không phải vendor đã được trả. Không cộng invoice lại vào stock đã valued ở GR.

**7. Lỗi base/duplicate.** Surcharge gross làm goods tăng 30.000 và insurance tăng 300, total 19.889.000. Handling bị full 200.000 mỗi item làm tăng 200.000, total 20.058.700. Sửa base/control, không điều chỉnh rate tùy ý.

**8. Giá 105.000.** Item 10 goods 9.639.000, insurance 96.390, freight+handling 400.000, total 10.135.390. Cộng item 20 total 10.186.900 thành 20.322.290. Chênh 463.590 gồm goods 459.000 và insurance 4.590.

**9. Scale.**99 KG lấy 100.000/KG, goods net 9.088.200.100 KG lấy 95.000/KG cho toàn quantity, goods net 8.721.000. Đây là from-scale đã cho, không chia từng khoảng như graduated. Khi thêm delivery costs cần tính lại theo scope.

**10. Unplanned.** Goods ratio 18:19, 370.000 chia 180.000/190.000. Nếu distributed stock theo giả định, total 20.228.700; nếu separate G/L, stock 19.858.700 giữ và expense 370.000. Configuration/history basis phải khớp expected; không suy mọi system chia cùng tỷ lệ.

**11. Carrier extra.** Invoice 850.000 clears 800.000 và difference 50.000 theo flow/tolerance; tổng obligation 19.908.700. Cần simulation/posting/account/stock evidence, không nhập 850.000 unplanned để còn treo planned 800.000. Nếu blocked, ghi status thật.

**12. Repricing.** Giữ record version/date, document lines trước/sau, quantity/date và action. Kiểm manual lines được giữ hay đổi đúng policy, active/inactive và subtotals. Source đổi không tự cập nhật mọi posting lịch sử.

**13. Tax/FX.** Cần tax procedure/code/base/recoverability; currency/rate type/date/quotation; valuation/accounting scope và rounding. Không bịa VAT hoặc lấy current FX thay historical posted rate.

**14. Double freight defect.** Nối planned condition/accrual và invoice unplanned; kiểm carrier/reference/liability, clearing còn treo và cost tăng. Sửa theo quy trình invoice/correction, không chỉ ẩn unplanned line khỏi report.

**15. Report.** PO/item value ở một grain; conditions có step/counter; GR/invoice có document/item/context riêng. Aggregate từng lớp đúng trước join; không DISTINCT amount vì hai charges có thể cùng amount. So ledger/currency/cutoff nhất quán.

## 20. Tiêu chí nghiệm thu và bàn giao

### 20.1. Điều kiện đạt

- Schema và source conditions đúng key/date/process.
- Quantity, price unit/UoM/currency được chuẩn hóa đúng.
- Rate, sign, base và sequence giải thích được từng value.
- Header/item/group/scales không bị đồng nhất.
- Statistical/inactive/accrual controls được đọc đúng.
- Goods net khác delivery/valuation/invoice measures được phân biệt.
- Planned delivery costs gắn đúng parties và partial allocation.
- GR/accrual và invoice clearing được đọc từ documents thật.
- Unplanned method và extra differences có expected/account đúng.
- Không double count freight, header fees, subtotals hoặc invoice/receipt.
- Clearing và payable/payment state được tách.
- History/repricing/late changes có phiên bản và audit.
- Ca chưa chạy/BLOCKED hoặc extension thiếu fixture được ghi rõ.
- Không thực hiện output/payment thật ngoài nhiệm vụ.

### 20.2. Mẫu bàn giao

~~~text
PRICING_CASE: PRC-05
ENVIRONMENT_PRODUCT_EDITION_RELEASE:
APP_API_VERSION:
ORGANIZATION_SUPPLIER_PO_ITEMS:
PRICING_DATE_AND_SOURCE_RECORDS:
SCHEMA_STEPS_BASES_CONTROLS:
QUANTITY_UOM_PRICE_UNIT_CURRENCY:
GROSS_DISCOUNT_SURCHARGE_NET:
HEADER_ITEM_GROUP_SCALE_RESULTS:
PLANNED_DELIVERY_VALUES_PARTIES:
STATISTICAL_ACCRUAL_ACCOUNT_RELEVANCE:
GR_QUANTITIES_VALUATION_CLEARING:
GOODS_FREIGHT_INSURANCE_INVOICES:
UNPLANNED_METHOD_DIFFERENCE_TREATMENT:
STOCK_EXPENSE_CLEARING_PAYABLE_RECONCILIATION:
REPRICING_CHANGE_HISTORY:
REPORT_GRAIN_CUTOFF:
ACTUAL_RESULT: CHUA_THUC_HIEN
EVIDENCE_INDEX:
OPEN_DEFECTS_OWNER:
REVIEW_SIGNOFF:
~~~

Bàn giao cần cho người nhận tái lập được giá hàng, charge, valuation và clearing mà không cộng lặp cùng một khoản. Một net price đúng chỉ là một điểm kiểm trong toàn bộ chuỗi.
