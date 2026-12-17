# Phân tích tác động của chứng từ ghi lùi ngày hoặc điều chỉnh giá

## 1. Một posting có thể thay đổi cách nhìn của hai kỳ

Báo cáo tồn kho cuối tháng đã xuất hôm qua có thể khác báo cáo cùng ngày chạy lại hôm nay. Điều đó có thể xảy ra khi một receipt được nhập muộn nhưng posting date thuộc kỳ trước. Giá trị hiện tại cũng có thể thay đổi mà quantity không đổi khi có price change, material debit/credit hoặc invoice adjustment.

Người làm SAP Functional cần xác định **ngày nào điều khiển kỳ, dữ liệu nào đã thay đổi, kỳ nào bị ảnh hưởng và chứng từ nào giải thích phần chênh**. Không thể trả lời chỉ bằng ngày chứng từ hoặc giá đang thấy trong material master.

SAP mô tả backposting là posting date ở kỳ trước trong khi entry date ở kỳ hiện tại sau period shift; các giá trị có thể được cập nhật cho cả hai kỳ. Nguồn: [SAP Help – Actual Costing: FAQ](https://help.sap.com/docs/SAP_S4HANA_CLOUD/c56f622a2edf491b9f1b596b55587009/7983787263a7480483f3ae8b88d438da.html).

### 1.1. Mục tiêu học tập

Sau bài, người học cần có thể:

- Phân biệt document date, posting date, entry date/time và reporting as-of.
- Xác định backdated posting trong cùng kỳ hay sang kỳ trước.
- Kiểm tra MM/FI periods và các điều kiện valuation/closing.
- Phân tích quantity/value theo từng kỳ.
- Tách price change khỏi material debit/credit và invoice price adjustment.
- Đọc ảnh hưởng của price control S/V, stock coverage và Material Ledger/Actual Costing.
- Đối chiếu chứng từ gốc, adjustment và reversal.
- Ghi kết luận đủ evidence mà không tự tạo posting để ép số báo cáo.

### 1.2. Phạm vi và nguồn

Bài dùng own valuated stock trong mô hình transaction valuation để minh họa. Nguồn gồm SAP S/4HANA/Private Edition và một số tài liệu SAP ERP giải thích cơ chế nền; khi áp dụng phải đối chiếu edition, release, valuation setup và tính năng hiện có.

Không áp nguyên mọi transaction GUI, account key hoặc thuật toán ví dụ sang Public Edition, Universal Parallel Accounting hay một landscape khác mà chưa xác nhận contract/chức năng.

Các dates, material, plant, lượng, tiền, chứng từ và kết quả trong ca là giả định học tập. Không có thay đổi posting period, price hoặc chứng từ trên SAP thật. Expected model không phải observed accounting result.

### 1.3. Bốn loại sự kiện cần phân biệt

| Sự kiện | Quantity có thể đổi? | Value có thể đổi? | Cần đọc chính |
|---|---|---|---|
| Goods movement nhập muộn/backdated | Có theo movement | Có theo valuation | Material document, hai kỳ và accounting |
| Unit price change/revaluation | Không tạo thêm quantity | Có | Price change và inventory valuation |
| Material debit/credit theo amount | Không đổi stock quantity | Phân bổ theo price control/coverage | Reference quantity và accounting |
| Invoice/subsequent adjustment | Không tạo GR/GI quantity mới chỉ vì value change | Có thể có | Invoice, GR/IR, stock/price difference |

“Điều chỉnh giá” trong lời nói có thể là một trong nhiều nghiệp vụ. Phải xác định đúng loại trước khi tính.

## 2. Bốn mốc thời gian

### 2.1. Document date

Document date mô tả ngày của chứng từ/nghiệp vụ nguồn theo cách nhập và quy trình, chẳng hạn ngày delivery note hoặc invoice.

Nó không tự xác định kỳ stock/FI posting. Đổi document date sang tháng trước không đồng nghĩa đã post stock vào tháng trước.

### 2.2. Posting date

Posting date được dùng để xác định kỳ ghi nhận theo fiscal/calendar setup liên quan. Cần kiểm actual posting period/fiscal year, không chỉ nhìn tháng dương lịch nếu fiscal year variant khác.

Ví dụ giả định:

~~~text
Document date: 30/09/2026
Posting date: 05/10/2026
Entry date/time: 05/10/2026 09:30

Đây chưa phải backposting vào tháng 09 chỉ vì document date là 30/09.
~~~

Nếu posting date là 30/09 và entry ngày05/10 sau period shift, đó là ca backposting kỳ trước theo mô hình phù hợp.

### 2.3. Entry date/time

Entry date/time cho biết thời điểm chứng từ được tạo/nhập trong hệ thống theo semantics của field và timezone. Nó giúp giải thích vì sao một báo cáo đã xuất trước đó chưa có posting này.

SAP cung cấp riêng các fields document date, posting date, creation date và creation time trong dữ liệu material document. Nguồn: [SAP Help – Search View – Material Document](https://help.sap.com/docs/SAP_S4HANA_CLOUD/c0c54048d35849128be8e872df5bea6d/5f16441b80ed40dfb57cbcc761c5fa8b.html?locale=en-US).

Không sắp xếp theo material document number rồi mặc định đó là thứ tự valuation chính xác. Cần thời điểm entry và các chứng từ valuation liên quan.

### 2.4. Reporting date và as-of

Hai thuộc tính cần ghi riêng:

~~~text
Reporting date: ngày/kỳ nghiệp vụ cần báo cáo
As-of: thời điểm dữ liệu được truy xuất/chốt
~~~

Một report cho ngày30/09 chạy lúc04/10 có thể chưa có receipt nhập05/10 nhưng posting30/09. Chạy lại sau05/10 có thể phản ánh receipt ấy.

Đây là khác biệt giữa:

- “Số liệu ngày30/09 theo dữ liệu hệ có tại04/10”.
- “Số liệu ngày30/09 sau khi đã nhận thêm posting muộn”.

Không gọi hai bản là cùng một snapshot chỉ vì cùng reporting date.

### 2.5. Timezone và ngày giáp kỳ

Khi site, user và hệ thống dùng timezones khác nhau, entry timestamp và ngày hiển thị cần được hiểu theo field/app. SAP có mô tả tình huống entry date khác document/posting dates trong time-zone-enabled procurement scenarios. Nguồn: [SAP Help – MM Scenario – Global Purchasing](https://help.sap.com/saphelp_aii710/helpdata/en/50/dc9e0a122211d3a54fdfb7b31fd578/content.htm?no_cache=true).

Không tự “sửa lệch một ngày” trong dữ liệu xuất mà chưa xác nhận timezone và ý nghĩa ngày. Với posting ở sát midnight/period end, lưu cả timestamp/timezone khi cần điều tra.

## 3. Khi nào một posting được coi là ghi lùi ngày?

### 3.1. Cùng kỳ và kỳ trước là hai nhánh khác nhau

| Tình huống | Ví dụ | Cách phân tích |
|---|---|---|
| Nhập hôm nay, posting ngày trước nhưng cùng kỳ | Entry20/10, posting15/10 | Timeline trong kỳ, valuation history và report as-of |
| Nhập kỳ hiện tại, posting kỳ trước | Entry05/10, posting30/09 | Hai kỳ, period controls và adjustment |
| Document date cũ, posting hiện tại | Document30/09, posting05/10 | Không tự chuyển sang kỳ09 |
| Correction/reversal post kỳ khác | Original09, reversal10 | Phân bổ effects theo posting dates của từng chứng từ |

Không gộp mọi ngày cũ thành một quy tắc valuation. Một goods movement ở kỳ trước và một price change ở kỳ trước còn có cơ chế khác nhau.

### 3.2. MM period và FI period cần được kiểm riêng

Cần xác nhận:

~~~text
MM current period:
MM previous-period posting allowed:
FI posting period/account types:
Fiscal year variant:
Valuation/ledger/currency scope:
Material Ledger/Actual Costing status:
Các restrictions theo nghiệp vụ:
User authorization và quy trình kỳ:
~~~

Một chức năng cho phép chọn ngày không chứng minh mọi period controls đã đạt.

Trong các tích hợp valuation-relevant, SAP nêu phải đáp ứng period conditions của cả MM và FI; ví dụ tài liệu freight settlement với Lean Services phân biệt các thiết lập hai phía. Nguồn: [SAP Help – Freight Settlement Integration Using Lean Services](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/e3dc5400c1cc41d1bc0ae0e7fd9aa5a2/02635f910ee64180889ce4cf48bf979e.html?locale=en-US&q=change+freight+settlement&state=PRODUCTION&version=2025.002).

Không mở kỳ chỉ để một report “khớp” mà chưa xác định nghiệp vụ và quy trình đóng kỳ. Cũng không tự đổi posting date để tránh error vì điều đó thay kỳ ghi nhận.

### 3.3. Đã đóng kỳ không chỉ là một cờ

Cần biết các bước đã thực hiện:

- Period shift của MM.
- FI period closing/opening.
- Material price release/change.
- Invoice/GRIR reconciliation.
- Actual Costing settlement/post closing nếu dùng.
- Production WIP/variance hoặc event-based postings.
- Data extraction và báo cáo đã chốt.

Một backposting có thể tác động tới các kết quả đã tính. Phải đánh giá dependencies trong scope, không giả định một material document là thay đổi duy nhất.

### 3.4. Kiểm lỗi theo đúng lớp

| Dấu hiệu | Điều tra |
|---|---|
| Ngày không được phép | MM/FI period, fiscal period và nghiệp vụ |
| Lỗi valuation/stock | Price control, coverage, quantity/value từng kỳ |
| Không điều chỉnh được price | Material/ML status, period và chức năng |
| Report cũ khác report mới | As-of, backpostings và measure |
| Current stock value thay đổi dù posting kỳ trước | Cross-period update/adjustment |
| GI/order costs khác dự đoán | Giá tại posting, adjustment/closing và account assignment |

Không coi mọi lỗi backposting là lỗi quyền hoặc chỉ sửa một period flag.

## 4. Backposting ảnh hưởng quantity và value thế nào?

### 4.1. Kỳ trước và kỳ hiện tại

SAP mô tả goods movement post về kỳ trước có thể thay quantity/value của cả previous period và current period. Với MAP, current price còn có thể thay dù previous-period MAP không đổi trong một ví dụ cùng giá receipt. Nguồn: [SAP Help – Posting Goods Movements to the Previous Period](https://help.sap.com/docs/SAP_S4HANA_CLOUD/af9ef57f504840d2b81be8667206d485/475fb6531de6b64ce10000000a174cb4.html).

Ví dụ quantity nền, chưa xét chênh giá:

~~~text
Previous closing trước posting muộn: 100 EA
Current stock trước posting muộn: 80 EA
Late GR về previous period: +20 EA

Previous closing sau cập nhật: 120 EA
Current stock sau cập nhật: 100 EA
~~~

Không cộng thêm20 lần nữa vào current receipt như một sự kiện vật lý riêng. Một posting được phản ánh qua các kỳ theo cơ chế hệ thống, không phải nhận hàng hai lần.

### 4.2. Cần tách balance và period movements

Nếu current beginning được điều chỉnh theo backposting, current ending thay đổi không nhất thiết do current-period GR mới.

Bảng phân tích nên có:

| Kỳ | Opening/closing trước | Posting mới trong kỳ | Backposting/adjustment liên quan | Opening/closing sau |
|---|---|---|---|---|

Không chỉ so total amount của các documents có posting date tháng10 với current inventory delta rồi kết luận “thiếu một movement”. Có thể có carry-forward/revaluation effects cần nối.

### 4.3. Standard price thay giữa hai kỳ

Khi post về kỳ trước cho material S, SAP mô tả dùng standard price của previous period; nếu current standard price đã đổi, hệ có thể tạo revaluation adjustment để giữ current valuation theo current price. Nguồn: [SAP Help – Posting to a Previous Period after a Price Change](https://help.sap.com/docs/SAP_ERP/c587d5cadece40a285ce9a6d4a2a4908/505fb6531de6b64ce10000000a174cb4.html?q=Deriving+the+Functional+Area).

Vì vậy không dùng current price nhân mọi historical quantity mà bỏ bút toán điều chỉnh và giá của kỳ trước.

Cũng không kỳ vọng chỉ một accounting document theo mọi nhánh. Phải mở các documents có liên kết và kỳ của chúng.

### 4.4. MAP và stock coverage

Với material V, late invoice/price variance vào previous period có thể gặp đủ stock coverage ở kỳ trước nhưng không đủ ở kỳ hiện tại. SAP mô tả cần adjustment cho current period trong tình huống ấy. Nguồn: [SAP Help – Stock Shortage in the Current Period](https://help.sap.com/docs/SAP_ERP/c587d5cadece40a285ce9a6d4a2a4908/535fb6531de6b64ce10000000a174cb4.html?q=Deriving+the+Functional+Area).

Không lấy toàn bộ amount invoice adjustment chia current quantity rồi khẳng định MAP mới nếu chưa biết phần vào stock và phần vào difference/revaluation account.

Theo dõi riêng:

~~~text
Reference/invoiced quantity
Previous-period stock coverage
Current-period stock coverage
Amount vào stock từng kỳ
Amount adjustment/difference
Price trước/sau và price unit
~~~

### 4.5. Chứng từ gốc và adjustment không phải duplicate

SAP nêu một số postings về previous period cần automatic correction, gồm standard-price cases và current shortage với MAP; trong những nhánh được mô tả có thể phát sinh thêm document. Nguồn: [SAP Help – Postings Made When Posting to a Previous Period](https://help.sap.com/docs/SAP_ERP_SPV/c587d5cadece40a285ce9a6d4a2a4908/4d5fb6531de6b64ce10000000a174cb4.html).

Khi thấy hai accounting documents:

- Xác định một document ghi nghiệp vụ gốc.
- Xác định document adjustment ở kỳ nào.
- Đối chiếu net inventory và offsetting accounts.
- Kiểm quantity có bị post hai lần thật không.

Không reverse adjustment chỉ vì “có hai số chứng từ cho một GR”.


## 5. Điều chỉnh giá: xác định đúng loại trước khi tính

### 5.1. Price change khác amount adjustment

| Nội dung yêu cầu | Hướng phân loại |
|---|---|
| Đặt unit valuation price mới | Price change/revaluation theo chức năng phù hợp |
| Debit/credit material một amount | Material debit/credit, có reference/base quantity |
| Supplier invoice có đơn giá khác PO | Invoice verification/price variance |
| Bổ sung/giảm value sau invoice | Subsequent debit/credit theo loại nghiệp vụ |
| Thay giá dự kiến cho kỳ tương lai | Planned/future price và release theo quy trình |
| Sai quantity receipt/issue | Correction goods movement, không phải chỉ điều chỉnh giá |

Không chọn chức năng chỉ vì các cách đều có thể làm một total value tăng/giảm.

Tài liệu SAP so sánh riêng Manage Material Valuations, Change Material Prices và Debiting/Crediting Materials với các phạm vi chức năng khác nhau. Nguồn: [SAP Help – Feature Comparison for Material Valuations and Price Changes](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/1703f29f66e94ab8a23e016f9f7f2b89.html?locale=en-US&q=CK13&state=PRODUCTION&version=2025.002).

### 5.2. Unit price change và inventory revaluation

Trong mô hình đơn giản:

~~~text
Quantity không đổi
Inventory value mới = Quantity được định giá × Price mới
Revaluation delta = Quantity × (Price mới − Price cũ)
~~~

SAP mô tả price change tạo stock account posting theo total quantity × price difference, với offsetting income/expense theo account determination. Nguồn: [SAP Help – Postings Made When Revaluation Is Carried Out](https://help.sap.com/docs/SAP_ERP_SPV/c587d5cadece40a285ce9a6d4a2a4908/385fb6531de6b64ce10000000a174cb4.html).

Công thức chỉ dùng sau khi đã xác nhận quantity scope, price unit, currency và restrictions. Không dùng nó thay logic cho negative stock, multiple valuation views hoặc closing revaluation.

Đổi price không tạo thêm physical quantity. Nếu quantity cũng thay đổi, tìm goods movements hoặc điều chỉnh khác thay vì gán tất cả cho price change.

### 5.3. Material debit/credit theo amount

MR22/ứng dụng tương ứng trong landscape hỗ trợ debit/credit material theo amount; phải xác định reference quantity và price control.

SAP mô tả:

- Material S: amount đi vào price difference account theo luồng.
- Material V: amount có thể vào stock hoặc price difference tùy reference quantity/stock coverage.
- Quantity stock không tăng/giảm chỉ vì amount adjustment.

Nguồn: [SAP Help – Debiting/Crediting Materials](https://help.sap.com/docs/SAP_S4HANA_CLOUD_PE/af9ef57f504840d2b81be8667206d485/76a2b9537cceb44ce10000000a174cb4-2100.html?version=2025.latest).

Vì vậy yêu cầu “tăng inventory value của material S 300.000” không được mặc định giải quyết bằng debit material amount 300.000. Cần xác định đúng loại yêu cầu và tác động chức năng.

### 5.4. Reference quantity không phải quantity receipt mới

Một adjustment có reference quantity 100 EA không đồng nghĩa nhận thêm100 EA. Reference có thể dùng để phân bổ amount.

Ví dụ phân tích:

~~~text
Stock quantity hiện tại = 60 EA
Reference quantity của adjustment = 100 EA
Không ghi closing quantity = 160 EA
~~~

Khi đọc history/report, giữ cột transaction category và quantity semantics. Không cộng các lượng reference/value-only vào movement quantity.

### 5.5. Invoice price difference không phải mọi lúc đều vào inventory

Với V, stock coverage và nghiệp vụ ảnh hưởng phần amount vào stock; với S, price differences được xử lý theo tài khoản chênh lệch trong transaction valuation. SAP mô tả hai price controls khác nhau ở cách xử lý variances. Nguồn: [SAP Help – Price Control](https://help.sap.com/docs/SAP_S4HANA_CLOUD_PE/af9ef57f504840d2b81be8667206d485/6a5eb6531de6b64ce10000000a174cb4.html).

Nếu invoice posting kỳ trước tạo adjustment kỳ hiện tại, phải xem cả hai. Đừng so invoice gross amount với stock debit mà bỏ tax, delivery costs, GR/IR hoặc differences.

Thay giá PO hiện tại cũng không đủ để tính lại lịch sử GR trên một bảng phân tích. Mở material/accounting documents và price/invoice follow-on để biết value thực tế đã post.

### 5.6. Price unit và currency

Một price120.000 VND/100 EA khác price120.000 VND/1 EA.

~~~text
Unit value theo base UoM
= Price / Price unit
~~~

Trong mọi phép tính, lưu:

- Price amount.
- Price unit.
- UoM và conversion.
- Currency/currency type.
- Valuation view/ledger nếu liên quan.
- Effective period và document reference.

Giá hiển thị đã làm tròn có thể không tái tạo đúng stock value nếu nhân ngược. Khi cần giải thích chênh nhỏ, dùng amount và precise valuation data theo nguồn được hỗ trợ.

## 6. Price change ghi về kỳ trước

### 6.1. Không chỉ thay posting date của một price change hiện tại

SAP mô tả cấu hình price change vào previous period có thể:

1. Chỉ có hiệu lực cho kỳ trước, với current-period movements đảo tác động kỳ trước theo cơ chế.
2. Có hiệu lực cho cả kỳ trước và kỳ hiện tại, với current adjustment tùy quantity/price hai kỳ.

Nguồn: [SAP Help – Post Price Change in Previous Period](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/205fb6531de6b64ce10000000a174cb4.html).

Do đó phải biết setting và intended scope trước khi dự đoán current price/value.

Không khẳng định “đổi giá tháng09 chắc chắn đổi luôn tháng10” hoặc “chỉ ảnh hưởng tháng09” nếu chưa xác nhận.

### 6.2. Mô hình so sánh hai phương án

| Câu hỏi | Chỉ kỳ trước | Kỳ trước và current |
|---|---|---|
| Previous price thay? | Theo new price được post | Theo new price được post |
| Current price thay? | Không suy thay như previous | Có theo cơ chế/settings |
| Có current accounting adjustments? | Có thể có để đảo effect kỳ trước | Có thể có để phản ánh current quantity/price |
| Cần đọc hai kỳ? | Có | Có |
| Quantity có thay do price change? | Không | Không |

Bảng là hướng điều tra theo cơ chế tài liệu, không phải journal template cho mọi edition.

### 6.3. Đọc lại sau thay đổi

Bộ readback:

~~~text
Previous quantity/price/value:
Current quantity/price/value:
Price change document:
Accounting documents từng kỳ:
Currency/valuation view:
Posting/entry timestamps:
Setting áp dụng:
Các transactions xảy ra giữa hai snapshots:
~~~

Nếu chỉ đọc current material price, có thể bỏ sót việc previous-period value đã đổi và current adjustment đã được tạo.

### 6.4. Không tự tái định giá mọi GI lịch sử

Price change của stock còn lại và revaluation of consumption là những cơ chế khác nhau. Nếu cần điều chỉnh giá trị consumption/order cost đã post, phải xác định chức năng/closing process và scope tương ứng.

Không tính:

~~~text
Mọi GI trước đây × New current price
= Expense lịch sử mới
~~~

rồi coi phần chênh là posting SAP còn thiếu.

Cần chứng từ thực tế hoặc output của quy trình revaluation/Actual Costing có áp dụng. Không tạo manual GI/reversal chỉ để ép expense bằng new price.

## 7. Material Ledger và Actual Costing

### 7.1. Phân biệt lớp valuation

Khi điều tra, lưu:

~~~text
Price control S/V:
Price determination setting:
Material Ledger/valuation currencies:
Actual Costing có sử dụng không:
Costing run/status:
Closing entry/revaluation đã post chưa:
Consumption revaluation có trong scope không:
Ledger/valuation view:
~~~

Material Ledger có dữ liệu không tự chứng minh Actual Costing run đã hoàn tất hoặc consumption đã được revaluate.

Cũng không lấy price control S để kết luận không thể có period-end actual-cost adjustments.

### 7.2. Transaction valuation khác periodic actual cost

Transaction valuation giúp giải thích giá trị khi GR/GI/invoice được post. Actual Costing/period-end processes có thể phân bổ price/exchange differences và tạo closing entries theo cấu hình.

SAP mô tả Post Closing có thể đưa allocated differences vào consumption/ending inventory; việc revaluate material inventories phụ thuộc lựa chọn và quy trình. Nguồn: [SAP Help – Postings for the Example of Price Determination](https://help.sap.com/docs/SAP_S4HANA_ONPREMISE/af9ef57f504840d2b81be8667206d485/59a677829c5d4d31bdfd3b075cc2b6f0.html).

Một số current-period documents có thể liên quan việc đảo closing valuation của kỳ trước, thay vì một receipt/issue mới. Phải đọc document category và period.

### 7.3. Chọn view phân tích đúng

SAP Support Content phân biệt price history cho transaction-based 2V và price determination structure cho actual-costing 3S; price history còn giúp nhìn entry date/time của documents. Nguồn: [SAP Help – How to Read CKM3](https://help.sap.com/docs/SUPPORT_CONTENT/ficontrolling/3361878627.html).

Không so các lines khác nghĩa giữa hai views rồi kết luận opening/closing mismatch.

Khi dùng CKM3/Material Price Analysis hoặc app tương ứng, ghi rõ view, period, currency và measure. Với Public Edition hoặc release khác, dùng chức năng/authorization hiện có, không yêu cầu direct table access như một bước mặc định.

### 7.4. Backposting có thể chạm production closing

Trong event-based production accounting, postings qua kỳ có thể tác động WIP/variance và các trạng thái order. SAP có rules riêng về periods và actual costing completion cho nhánh này. Nguồn: [SAP Help – Cross-Period Posting](https://help.sap.com/docs/SAP_S4HANA_CLOUD/4032610758dc437089f0c28320eec93f/8e7562698e93478fa1dc714b6f3d6648.html?ai=true).

Nếu movement liên quan production order, đừng giới hạn kết luận ở inventory. Cần nhóm PP/CO kiểm order status, WIP/variance/settlement và postprocessing trong scope.

Bài không đưa thủ tục mở/reopen kỳ hoặc chạy lại closing. Đầu ra điều tra cần nêu dependencies để đơn vị phụ trách đánh giá theo quy trình.


## 8. Ca chính: late GR sau khi standard price đã đổi

### 8.1. Dữ kiện BACK-S-93

Ca giả định độc lập:

| Thuộc tính | Giá trị |
|---|---|
| Company code / plant | C930 / P930 |
| Material | MAT-BACK-93 |
| Stock | Own valuated, cùng stock/valuation scope |
| UoM / price unit | EA / 1 EA |
| Currency | VND |
| Price control | S |
| Previous period | 09/2026 |
| Current period | 10/2026 trong mô hình |
| Previous standard price | 50.000 VND/EA |
| Current standard price từ01/10 | 55.000 VND/EA |
| Quantity cuối09 theo dữ liệu trước late GR | 100 EA |
| Current GI ngày02/10 | 20 EA, đã post ở55.000 |
| Late GR | 20 EA, PO price50.000 |
| Hàng nhận thực tế theo đề | 30/09 |
| Entry date late GR | 05/10 |
| Posting date late GR | 30/09 |

Giả định:

- MM/FI periods và các controls cho phép đúng nhánh backposting được mô tả.
- Không có tax, freight, FX, split valuation, negative stock hoặc document khác.
- Không có Actual Costing closing/revaluation of consumption trong khoảng phân tích.
- Standard price đổi đầu current period theo mô hình có price-change posting.
- Chưa có invoice/payment.
- Chưa có SAP observed data; mọi số dưới là expected.

Các tháng dùng để giải thích cơ chế, không mô tả kỳ thực tế của hệ đang vận hành.

### 8.2. Trạng thái trước late GR

Previous closing:

~~~text
Q09 trước = 100 EA
P09 = 50.000
V09 trước = 5.000.000 VND
~~~

Current opening sau standard price change:

~~~text
100 ×55.000 = 5.500.000 VND
Revaluation đầu current period:
100 ×(55.000 −50.000) = 500.000 VND
~~~

GI20 ngày02/10:

~~~text
GI value = 20 ×55.000 = 1.100.000
Q10 trước late GR = 100 −20 =80 EA
V10 trước late GR = 5.500.000 −1.100.000
                 =4.400.000 VND
~~~

Không lấy previous price50.000 để tính lại current GI đã post theo55.000 trong dữ kiện.

### 8.3. Posting late GR vào previous period

Receipt20 dùng previous standard price50.000 trong nhánh đang phân tích:

~~~text
Previous quantity delta = +20
Previous inventory delta = 20 ×50.000 =1.000.000

Q09 sau =120 EA
V09 sau =6.000.000 VND
~~~

Bút toán previous-period expected đơn giản:

~~~text
Dr Inventory       1.000.000
    Cr GR/IR                   1.000.000
~~~

PO price của ca bằng previous standard price nên không có chênh giá PO–standard ở phần previous GR này.

### 8.4. Current-period adjustment

Quantity20 được phản ánh vào current stock. Nếu chỉ chuyển thêm previous value1.000.000, current value tạm theo phép bridge sẽ là:

~~~text
4.400.000 +1.000.000 =5.400.000
~~~

Nhưng current standard price là55.000 và current quantity sau update là100. Expected current inventory cần là:

~~~text
100 ×55.000 =5.500.000
~~~

Phần adjustment:

~~~text
20 ×(55.000 −50.000) =100.000 VND
~~~

Current-period expected adjustment theo mô hình:

~~~text
Dr Inventory        100.000
    Cr Revaluation offset      100.000
~~~

Tên G/L/key thực tế phải đọc account determination và document. Không dùng tên khái niệm trên như tài khoản chuẩn của doanh nghiệp.

Cơ chế extra revaluation khi backposting sau standard-price change được SAP mô tả trong [Posting to a Previous Period after a Price Change](https://help.sap.com/docs/SAP_ERP/c587d5cadece40a285ce9a6d4a2a4908/505fb6531de6b64ce10000000a174cb4.html?q=Deriving+the+Functional+Area).

### 8.5. Bảng trước/sau hai kỳ

| Chỉ tiêu | Trước late GR | Sau late GR | Delta |
|---|---:|---:|---:|
| Previous closing quantity | 100 EA | 120 EA | +20 EA |
| Previous price | 50.000 | 50.000 | 0 |
| Previous closing value | 5.000.000 | 6.000.000 | +1.000.000 |
| Current quantity | 80 EA | 100 EA | +20 EA |
| Current standard price | 55.000 | 55.000 | 0 |
| Current inventory value | 4.400.000 | 5.500.000 | +1.100.000 |

Current delta1.100.000 gồm inherited effect1.000.000 từ previous posting và current adjustment100.000 theo mô hình. Không tạo thêm một current-period GR20 để giải thích delta.

### 8.6. Bridge kiểm tra current balance

Sau cập nhật:

~~~text
Previous closing corrected =120 EA ×50.000 =6.000.000
Revaluation để current price55.000:
120 ×5.000 =600.000

Current opening theo giá current =6.600.000
Trừ current GI20 ×55.000 =1.100.000
Current closing =5.500.000 VND
~~~

Trong600.000 revaluation, 500.000 đã thuộc price change ban đầu cho100 EA, còn100.000 là phần adjustment cho20 EA late receipt.

Đây là cách đối chiếu mô hình, không yêu cầu gộp các documents thành một journal mới. Cần giữ document gốc và phần adjustment riêng.

### 8.7. Hai báo cáo ngày30/09 có thể khác nhau

| Báo cáo | Reporting date | As-of | Quantity theo dữ kiện |
|---|---|---|---:|
| Report A | 30/09 | Trước05/10 late GR | 100 EA |
| Report B | 30/09 | Sau05/10 late GR | 120 EA |

Cần chú thích bản B phản ánh thêm posting muộn, không sửa file A rồi mất dấu snapshot ban đầu.

Nếu report yêu cầu “dữ liệu được biết tại thời điểm chốt”, phải có cơ chế lưu snapshot/audit phù hợp. Current system có thể đã phản ánh late posting và không tự tái tạo nguyên trạng report cũ bằng chỉ reporting date.

### 8.8. Evidence phải mở

| Kết luận | Evidence |
|---|---|
| Late GR thuộc previous period | Posting date/period và entry date/time |
| Reference đúng | PO/item/material/quantity/UoM |
| Previous price50.000 | Valuation/price history của kỳ09 |
| Current price55.000 | Price change/release và valuation kỳ10 |
| Previous value tăng1 triệu | Accounting document kỳ09 |
| Current adjustment100.000 | Adjustment/revaluation document kỳ10 |
| Current GI giữ1,1 triệu theo đề | Original GI/accounting lines |
| Report A/B khác vì late entry | Snapshot/as-of và document timeline |

Nếu không tìm thấy observed adjustment như expected, không post tay100.000 ngay. Kiểm price settings, valuation/ML branch, documents, currency và case assumptions trước.


## 9. Ca price change trong current period

### 9.1. Dữ kiện PRICE-S-94

Ca độc lập, không cộng với BACK-S-93:

~~~text
Material MAT-PRICE-94, own valuated stock
Price control S, VND, price unit1 EA
Opening:80 EA ×40.000 =3.200.000
GI trước price change:20 EA
Sau đó đổi standard price từ40.000 lên45.000
GI sau price change:10 EA
Không có receipt/invoice/closing postings khác
Mọi sự kiện trong cùng current period của mô hình
~~~

### 9.2. GI trước thay giá

~~~text
GI20 ×40.000 =800.000
Stock còn60 EA
Value còn2.400.000
~~~

Đây là historical transaction của ca. Không đổi amount trong bảng gốc thành900.000 chỉ vì current price sau đó là45.000.

### 9.3. Price change ở stock còn lại

~~~text
Quantity tại price change =60 EA
Price delta =5.000
Inventory revaluation =60 ×5.000 =300.000

Stock quantity vẫn60
Stock value mới =60 ×45.000 =2.700.000
~~~

Expected khái niệm:

~~~text
Dr Inventory 300.000
    Cr Revaluation offset 300.000
~~~

Không có GR60 mới hoặc quantity tăng do price change.

### 9.4. GI sau thay giá

~~~text
GI10 ×45.000 =450.000
Closing quantity =50 EA
Closing value =2.250.000 VND
~~~

Reconciliation:

~~~text
Opening3.200.000 +Revaluation300.000
−GI trước800.000 −GI sau450.000
=2.250.000
~~~

Nếu ai tính toàn bộ30 EA consumption ở45.000, sẽ ra1.350.000, khác net transaction consumption của ca là1.250.000. Chưa có revaluation of consumption trong dữ kiện để tạo phần100.000 ấy.

Nếu hệ dùng Actual Costing hoặc quy trình khác có chứng từ điều chỉnh consumption sau đó, phải bổ sung chúng theo observed evidence; không phủ nhận hoặc tự bịa posting.

## 10. Ca debit amount có reference quantity

### 10.1. Dữ kiện ADJ-V-95

Ca độc lập:

~~~text
Material MAT-ADJ-95
Price control V
Current stock60 EA
Current value2.400.000 VND
MAP40.000 VND/EA

Material debit amount +500.000 VND
Reference quantity100 EA
Không có quantity movement, ngoại lệ hoặc posting khác
Áp mô hình allocation theo reference/current stock coverage được nêu
~~~

Theo cơ chế material debit/credit được tài liệu SAP mô tả, phần vào stock trong mô hình:

~~~text
Stock-covered ratio =60 /100 =60%
Stock debit =500.000 ×60% =300.000
Price difference =500.000 −300.000 =200.000
~~~

Kết quả expected:

~~~text
Quantity vẫn60 EA
Inventory value =2.400.000 +300.000 =2.700.000
MAP =2.700.000 /60 =45.000 VND/EA
~~~

Nguồn cơ chế phân bổ: [SAP Help – Debiting/Crediting Materials](https://help.sap.com/docs/SAP_S4HANA_CLOUD_PE/af9ef57f504840d2b81be8667206d485/76a2b9537cceb44ce10000000a174cb4-2100.html?version=2025.latest).

### 10.2. Những phép tính sai

Không tính:

~~~text
Quantity mới =60 +100 =160 EA
~~~

vì100 là reference quantity, không phải receipt.

Không đưa toàn bộ500.000 vào stock rồi tính MAP48.333,33 khi ca áp allocation có coverage60/100.

Không gọi200.000 vào price difference là “tiền mất chưa post”. Nó là một phần của accounting allocation expected, cần đọc G/L evidence.

### 10.3. Nếu cùng amount nhưng material S

Một nhánh độc lập dùng S, stock60 EA ở standard40.000:

~~~text
Material debit +500.000 theo cơ chế S
Expected price difference posting theo luồng
Không coi đây là đổi standard price lên45.000
Quantity vẫn60
Không tự tăng inventory value300.000 như nhánh V
~~~

Muốn đổi unit standard price là yêu cầu khác, phải chọn price-change process phù hợp.

### 10.4. So sánh PRICE-S-94 và ADJ-V-95

Hai ca có thể cùng thấy inventory value tăng300.000 ở một bước nhưng không cùng bản chất:

| Thuộc tính | PRICE-S-94 | ADJ-V-95 |
|---|---|---|
| Input chính | New unit standard price | Debit amount và reference quantity |
| Price control | S | V |
| Quantity tại bước | 60 EA | 60 EA |
| Inventory increase trong mô hình | 300.000 | 300.000 |
| Price difference từ amount allocation | Không suy500.000 adjustment | 200.000 |
| Cách kiểm chứng | Price before/after và revaluation | Amount split/coverage và MAP |

Cùng delta stock value không chứng minh hai chức năng thay thế nhau.


## 11. Quy trình phân tích một sai lệch thực tế

### 11.1. Cố định câu hỏi và phạm vi

Trước khi mở history, xác định đang giải thích quantity hay value; kỳ trước, current hay cả hai; current stock hay historical report; transaction price hay actual cost; material valuation hay G/L/cost object.

Ghi system/edition/release, material/valuation area/type, company code, ledger/currency type, price unit/UoM và reporting date/as-of.

Không gộp value theo current price trong dashboard với historical accounting value mà chưa đọc measure.

### 11.2. Thu cả quantity events và value events

Danh sách có thể gồm:

- GR/GI/transfers/returns.
- Cancellation và replacement.
- Invoice/credit/subsequent adjustments.
- Price changes và material debit/credit.
- Revaluation/closing documents.
- Currency/valuation-view effects thuộc scope.

Nếu chỉ lấy movement type list, có thể bỏ sót value-only event. Nếu chỉ lấy FI balance, có thể mất source quantity/reference cần giải thích.

### 11.3. Lập hai timeline

| Timeline nghiệp vụ/kỳ | Timeline dữ liệu được biết |
|---|---|
| Document date | Entry date/time |
| Posting date | User/source interface |
| Fiscal year/period | As-of report trước/sau |
| Movement/valuation category | Document/adjustment links |
| Quantity/value tác động | Thời điểm dữ liệu được extract/cập nhật |

Một timeline cho biết sự kiện được phân bổ về kỳ nào; timeline kia cho biết lúc nào hệ nhận sự kiện và vì sao snapshot thay đổi.

Không dùng posting date làm bằng chứng hệ đã biết sự kiện ở thời điểm đó.

### 11.4. Đọc price history đúng chiều

SAP Support hướng dẫn phân tích MAP history theo entry date/time và lưu ý một số fields quantity/value/MAP trong dữ liệu CKMI1 thể hiện trạng thái **trước posting**. Nguồn: [SAP Help – How to See the History of the Moving Average Price](https://help.sap.com/docs/SUPPORT_CONTENT/erpscm/3362168392.html).

Cần phân biệt giá trước document, giá sau document, period opening, cumulative inventory và ending inventory. Không tự coi mọi price field cùng một nghĩa.

Khi dùng app/report được hỗ trợ, ưu tiên metadata/documentation và document drill-down. Không mặc định cần direct table access ở mọi edition.

### 11.5. Bridge quantity trước

Theo kỳ và scope:

> Closing quantity sau = Closing quantity trước + Net late quantity tác động kỳ đó + Quantity events khác trong khoảng so sánh.

Quantity reference của price/invoice adjustment không được cộng như receipt mới.

Nếu quantity đã sai, giải thích quantity trước khi dùng nó làm mẫu số tính MAP hoặc revaluation.

### 11.6. Bridge value sau

| Thành phần | Previous period | Current period |
|---|---:|---:|
| Value trước | Theo snapshot | Theo snapshot |
| Late transaction value | Theo posting/valuation | Carry-forward/effect theo cơ chế |
| Price-change/revaluation adjustment | Theo documents | Theo documents |
| Invoice/material amount adjustments | Theo allocation | Theo allocation |
| Closing/consumption revaluation | Nếu có | Nếu có |
| Value sau | Đối chiếu | Đối chiếu |

Không cộng một inherited effect và current adjustment thành hai receipt. Không trừ một reversal hai lần nếu đã loại original khỏi nhóm còn hiệu lực.

### 11.7. Kiểm balance theo cùng valuation basis

Cần thống nhất:

- Stock scope và ownership.
- Currency/currency type.
- Ledger/valuation view.
- Price basis và price unit.
- Period/reporting date.
- Transaction valuation hay actual-cost result.
- As-of và data availability.

Trong Stock – Multiple Materials, SAP phân biệt current-price value fields với historical-price calculation, và cảnh báo authorization có thể làm cột value hiển thị0. Nguồn: [SAP Help – Stock – Multiple Materials](https://help.sap.com/docs/sap_s4hana_cloud/aff0b3f5f46c42a2b2c0fabfc233bab2/f27e02758591469fa489705a1d212df4.html?locale=ru-ru).

Một dashboard value không bằng G/L có thể là khác measure hoặc scope; cần xác minh trước khi correction.

### 11.8. Đối chiếu kết luận với evidence

| Kết luận đề xuất | Evidence tối thiểu |
|---|---|
| Report đổi vì late posting | Posting/entry dates và report as-of |
| Current value đổi do previous GR | Hai-period balances và linked documents |
| Có automatic adjustment | Accounting document, period và amount |
| Price change chỉ áp previous | Setting cùng previous/current price/value readback |
| Amount split vì coverage | Reference quantity, stock quantity và allocation lines |
| Expense lịch sử được revaluate | Revaluation/closing document và cost assignment |
| Sai posting date | Nghiệp vụ nguồn, original data và policy kỳ |
| Chênh chỉ do rounding | Precise amount/price unit/currency và tolerance |

Không dùng một phép tính expected thay evidence của một action đã xảy ra.

## 12. Chọn correction mà không tạo thêm sai lệch

### 12.1. Sửa đúng nguyên nhân

| Nguyên nhân được chứng minh | Hướng xử lý cần đánh giá |
|---|---|
| Quantity/reference sai | Correction/cancellation goods movement theo trạng thái |
| Posting date sai | Lifecycle correction đúng document/period, giữ trace |
| Unit price cần đổi | Price-change process phù hợp |
| Amount adjustment cần phân bổ | Material debit/credit hoặc nghiệp vụ nguồn phù hợp |
| Supplier invoice sai | Invoice correction/credit/reversal đúng trạng thái |
| Chưa có closing/adjustment expected | Kiểm process/config/status trước khi post tay |
| Report khác basis/as-of | Sửa cách đối chiếu hoặc ghi chú report |
| FI và material valuation không đồng nhất | Điều tra tích hợp/reconciliation, không journal bù tùy ý |

Một manual FI journal làm G/L balance khớp chưa chứng minh material quantity/price/value đã được cập nhật đúng. Cần đọc lại cả hai lớp.

### 12.2. Đổi giá về giá cũ không xóa lịch sử

Ví dụ toán học độc lập:

| Sự kiện | Quantity liên quan | Value effect |
|---|---:|---:|
| Stock ban đầu | 100 EA | Theo price40.000 |
| Price tăng40.000 →50.000 | 100 EA | Revaluation +1.000.000 |
| GI20 theo50.000 | −20 EA | Inventory giảm1.000.000 |
| Price về40.000 khi còn80 EA | 80 EA | Revaluation −800.000 |

−800.000 không đảo lại toàn bộ +1.000.000 ban đầu, vì quantity và consumption đã thay đổi.

Không tạo thêm adjustment200.000 chỉ vì muốn hai price changes net0 mà chưa xác định mục đích/cost impact. Correction phải xét transactions xen giữa và quy trình được hỗ trợ.

### 12.3. Cancellation có reference và period riêng

Khi reverse một goods movement, lưu original number/year/item, reversal key, posting/entry dates và các accounting documents.

Nếu original thuộc kỳ09 nhưng reversal thuộc kỳ10, report từng kỳ sẽ phản ánh khác với reversal cũng vào09 theo điều kiện cho phép. Không lấy net toàn lịch sử bằng0 làm bằng chứng mỗi kỳ đã được xử lý như intended.

Price tại reversal/valuation rule cũng cần đọc theo reference và loại movement. Không mặc định reversal luôn bằng quantity × current price.

### 12.4. Không reset kỳ bằng thao tác kỹ thuật tùy ý

Khi period controls chặn action, đầu ra điều tra nên nêu action nghiệp vụ, period/status hiện tại, document/amount/quantity, tác động dự kiến hai kỳ và dependencies closing/production/reporting.

Không đổi date hoặc period controls chỉ để vượt lỗi. Mở/reopen/chạy lại closing là quyết định vận hành cần scope cụ thể, không phải bước mặc định của mọi phân tích backposting.

### 12.5. Retest và readback

Sau correction được thực hiện theo quy trình:

- Đọc lại previous/current quantity, price và value.
- Mở original, correction và adjustment links.
- Kiểm G/L/cost object/currency.
- Kiểm report tại cùng reporting date, ghi as-of mới.
- Kiểm closing/production follow-on trong scope.
- Ghi result và các nhánh chưa kiểm.

Không xóa snapshot trước để chỉ giữ bản khớp sau sửa.

## 13. Bộ kiểm chứng theo rủi ro nghiệp vụ

| Test | Điểm cần chứng minh |
|---|---|
| Entry hiện tại, posting cùng kỳ ngày trước | Đúng period, entry timeline và expected valuation |
| Entry current, posting previous | Hai kỳ quantity/value và conditions |
| Standard price khác hai kỳ | Current adjustment giữ valuation đúng |
| V có coverage khác hai kỳ | Allocation/adjustment theo scope |
| Price change current | Quantity giữ, value/price đổi đúng |
| Price change previous only | Previous/current results đúng setting |
| Price change previous+current | Cả hai kỳ readback đúng |
| Material debit S/V | Amount đi đúng stock/difference theo contract |
| Reference quantity lớn hơn stock | Không cộng quantity; allocation đúng |
| Period bị chặn | Từ chối đúng lý do, không side effect ngoài expected |
| Concurrent/intervening movement | Dùng actual quantity tại action và giữ trace |
| Reversal khác kỳ | Net từng kỳ và toàn scope được giải thích |
| ML/Actual Costing active | Đúng run/status/view/currency và closing effects |
| Report rerun sau late entry | Ghi rõ reporting date/as-of, không báo sai duplicate |

Các tests là để thiết kế kiểm chứng trong scope dự án; bài chưa chạy chúng trên hệ thực.

### 13.1. Phiếu kết quả

Ghi đủ các nhóm:

| Nhóm | Nội dung |
|---|---|
| Định danh | Test/requirement, system/edition/release |
| Valuation | Material/area/type, S/V, price determination, ledger/currency/price unit |
| Thời gian | Previous/current periods, reporting date/as-of |
| Before | Quantity/price/value hai kỳ |
| Action | Input, document/reference và expected effects |
| Observed | Documents, quantity/price/value hai kỳ, G/L/cost object |
| Dependencies | Closing/integration status |
| Result | PASS/FAIL/BLOCKED/NOT RUN và điểm thiếu bằng chứng |

Một test period error không PASS cho mục tiêu valuation nếu chưa đi tới nhánh valuation cần kiểm. Ghi BLOCKED cho mục tiêu ấy và tạo test riêng nếu đang kiểm đúng error condition.


## 14. Bài tự thực hành

Các bài dưới độc lập với BACK-S-93, PRICE-S-94 và ADJ-V-95. Không cộng số liệu giữa các ca.

### 14.1. Đề A — Late GR và hai standard prices

Ca giả định calendar periods:

| Thuộc tính | Dữ kiện |
|---|---|
| Previous/current | 07/2026 và08/2026 trong mô hình |
| Price control | S |
| Previous closing trước late posting | 80 EA |
| Previous standard price | 30.000 VND/EA |
| Current standard price từ đầu kỳ | 35.000 VND/EA |
| Current GI trước late GR | 10 EA ở35.000 |
| Late GR | 20 EA, PO price30.000, post về kỳ07 nhưng nhập ở08 |
| Ngoại lệ/closing | Không có trong scope; áp cơ chế standard-price adjustment của ca chính |
| UoM/price unit/currency | EA /1 EA /VND |

Yêu cầu:

1. Tính previous closing quantity/value trước và sau late GR.
2. Tính current quantity/value trước late GR.
3. Tính current quantity/value sau late GR.
4. Tính phần inherited previous value và current revaluation adjustment.
5. Nêu evidence để phân biệt adjustment với duplicate receipt.
6. Có được lấy current price35.000 tính lại value previous closing theo cơ sở standard tháng07 không?

### 14.2. Đề B — Price unit

Một material S có45 EA. Price cũ120.000 VND cho10 EA, price mới150.000 VND cho10 EA. Không có movement hay ngoại lệ khác.

Yêu cầu:

1. Giá quy đổi1 EA trước/sau.
2. Stock value trước/sau.
3. Revaluation delta.
4. Quantity sau price change.
5. Nếu dùng price amount150.000 như giá1 EA sẽ sai ở đâu?

### 14.3. Đề C — Amount adjustment và coverage

Một material V:

| Dữ kiện | Giá trị |
|---|---:|
| Current quantity | 40 EA |
| Current stock value | 800.000 VND |
| Material debit amount | 300.000 VND |
| Reference quantity | 100 EA |

Áp mô hình stock coverage allocation được mô tả; không có nghiệp vụ/ngoại lệ khác.

Yêu cầu:

1. Amount vào stock và price difference.
2. Quantity/value/MAP sau adjustment.
3. Tại sao quantity không thành140 EA?
4. Nếu material dùng S trong nhánh độc lập, có được coi action này tự đổi standard unit price không?

### 14.4. Đề D — Ngày nào quyết định kết luận?

Mỗi dòng độc lập:

| Ca | Dữ kiện |
|---|---|
| D1 | Document date31/07, posting05/08, entry05/08 |
| D2 | Document date31/07, posting31/07, entry05/08 sau period shift |
| D3 | Report31/07 chạy04/08 chưa có late document; chạy lại06/08 đã có document post31/07 nhập05/08 |
| D4 | Giá hiện tại thay đổi; không có dữ liệu GI price/history hoặc closing documents |
| D5 | Một price-history row được tài liệu xác định là before-posting value |

Yêu cầu:

- D1 có tự là backposting vào07 không?
- D2 cần phân tích những kỳ nào?
- D3 có đủ căn cứ gọi report mới “sai vì khác report cũ” không?
- D4 có được tính mọi expense lịch sử ở giá hiện tại không?
- D5 có được dùng field price ấy như after-posting price không?

### 14.5. Đề E — Muốn đảo price change

Stock100 EA, price từ20.000 tăng25.000. Sau đó issue30 EA ở25.000. Người dùng đổi giá về20.000 và mong price-change postings net0.

Yêu cầu:

1. Revaluation tăng ban đầu bao nhiêu?
2. Quantity còn tại lần đổi về?
3. Revaluation giảm theo mô hình bao nhiêu?
4. Vì sao hai amounts không net0?
5. Cần đánh giá gì trước khi post thêm amount bù?

Tự giải trước khi xem đáp án.

## 15. Kết quả tự đối chiếu

### 15.1. Đề A

Previous:

- Trước:80 ×30.000 =2.400.000 VND.
- Late GR value:20 ×30.000 =600.000.
- Sau:100 EA, value3.000.000.

Current trước late GR:

- Opening80 ×35.000 =2.800.000.
- GI10 ×35.000 =350.000.
- Còn70 EA, value2.450.000.

Current sau late GR:

- Quantity70 +20 =90 EA.
- Value90 ×35.000 =3.150.000.
- Current value delta700.000.
- Trong đó previous effect600.000 và adjustment20 ×5.000 =100.000.

Cần material document với posting/entry dates, previous/current price history, original GR accounting và current adjustment. Không tạo thêm current GR20 để giải thích current delta.

Current price35.000 không thay previous standard price30.000 của cơ sở đang dùng. Nếu report sử dụng current-price measure, phải gọi đúng measure và không nhầm với previous accounting valuation.

### 15.2. Đề B

| Chỉ tiêu | Kết quả |
|---|---:|
| Giá cũ1 EA | 12.000 |
| Giá mới1 EA | 15.000 |
| Stock value trước | 45 ×12.000 =540.000 |
| Stock value sau | 45 ×15.000 =675.000 |
| Revaluation delta | 135.000 VND |
| Quantity sau | 45 EA |

Price amount150.000 đang cho10 EA; dùng như giá1 EA làm amount sai hệ số10 trong ca này.

### 15.3. Đề C

- Coverage ratio40/100 =40%.
- Stock debit300.000 ×40% =120.000.
- Price difference180.000.
- Quantity vẫn40 EA.
- Stock value800.000 +120.000 =920.000.
- MAP920.000/40 =23.000 VND/EA.

Reference100 EA không phải receipt, nên không cộng vào stock quantity.

Nhánh S dùng material debit theo cơ chế tương ứng không được coi là unit standard-price change. Cần đọc price difference/accounting result, không áp MAP calculation của nhánh V.

### 15.4. Đề D

| Ca | Kết luận |
|---|---|
| D1 | Không tự là backposting vào07; posting date thuộc08 theo mô hình |
| D2 | Phân tích previous07 và current08 cùng period/valuation conditions |
| D3 | Chưa có căn cứ gọi sai; hai reports khác as-of và có late posting mới |
| D4 | Không; cần GI/accounting history và revaluation/closing evidence nếu có |
| D5 | Không; phải đọc đúng before/after semantics và document kế tiếp/current state theo report |

Cùng một ngày chứng từ không thay được posting period hoặc entry timeline.

### 15.5. Đề E

- Tăng ban đầu:100 ×(25.000 −20.000) =500.000.
- Quantity sau issue:70 EA.
- Đổi về:70 ×(20.000 −25.000) =−350.000.
- Hai price-change amounts net+150.000 vì30 EA đã được issue ở mức giá cao hơn trong mô hình.

Không tự post−150.000 để ép net0. Cần xác định mục đích correction, consumption/cost-object impact, reference, period và chức năng được hỗ trợ. Một stock price change ngược không xóa lịch sử của các transactions xen giữa.

## 16. Thuật ngữ và câu hỏi cuối cuộc điều tra

| Thuật ngữ | Nghĩa trong phạm vi bài |
|---|---|
| Document date | Ngày chứng từ nguồn/nghiệp vụ theo quy trình nhập |
| Posting date | Ngày phân bổ ghi nhận vào kỳ theo setup |
| Entry date/time | Thời điểm hệ nhận/tạo chứng từ theo field semantics |
| Reporting date | Ngày/kỳ dữ liệu cần xem |
| As-of | Thời điểm dữ liệu được lấy/chốt |
| Backposting | Posting về previous period sau period shift theo luồng áp dụng |
| Price change | Thay unit valuation price theo chức năng phù hợp |
| Revaluation | Điều chỉnh value theo giá/cơ sở valuation |
| Material debit/credit | Điều chỉnh amount cho material, có allocation theo contract |
| Reference quantity | Quantity tham chiếu, không tự là goods movement mới |
| Stock coverage | Lượng stock dùng để xác định khả năng phân bổ value trong luồng |
| Price control S/V | Standard price/moving average price |
| Price unit | Quantity mà price amount áp dụng |
| Material Ledger | Lớp dữ liệu/quy trình valuation cần đọc theo setup |
| Actual Costing | Quy trình tính/phân bổ actual costs theo scope và kỳ |
| Carry-forward/bridge | Cách nối balances giữa các snapshots/kỳ |
| Expected/Observed | Kết quả dự kiến/kết quả đã đọc từ evidence |

Trước khi kết luận, tự kiểm:

- Đã tách đủ document/posting/entry dates và as-of chưa?
- Đã phân tích đúng previous/current periods chưa?
- Quantity events và value-only events có bị cộng lẫn không?
- Price control, price unit, currency và valuation basis đã thống nhất chưa?
- Original, adjustment, closing và reversal documents có được nối đủ chưa?
- Phần chênh là observed thật hay chỉ là model expected?
- Bước xử lý có sửa đúng nguyên nhân và giữ traceability không?

Một kết luận hữu ích phải giải thích được vì sao quantity/value thay đổi ở kỳ nào, tại thời điểm nào hệ mới biết thay đổi ấy và chứng từ nào tạo ra tác động. Từ đó mới đánh giá được cần correction nghiệp vụ, xử lý valuation hay chỉ cần điều chỉnh cách đối chiếu báo cáo.
