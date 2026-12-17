# Phân biệt giá tiêu chuẩn, giá thực tế và vai trò cấu hình valuation

## 1. Một tên gọi “giá” có thể chỉ nhiều đối tượng khác nhau

Trong một cuộc đối chiếu, người mua hàng nói giá là 12.500 VND/EA trên hóa đơn. Người quản lý kho nhìn moving average price là 11.416,67 VND/EA. Kế toán giá thành dùng standard price 10.000 VND/EA cho posting trong kỳ. Người chạy Actual Costing tính periodic unit price 11.250 VND/EA khi khóa sổ.

Các số khác nhau chưa chứng minh hệ thống sai. Chúng có thể trả lời những câu hỏi khác nhau:

| Giá hoặc kết quả | Câu hỏi được trả lời |
|---|---|
| Giá PO hoặc hóa đơn | Một lần mua được thỏa thuận hoặc ghi nhận theo mức nào? |
| Standard price | Posting kho theo price control S đang dùng mức giá cố định nào? |
| Moving average price | Giá trị tồn kho hiện tại chia cho lượng tồn hiện tại là bao nhiêu trong cơ chế V? |
| Kết quả standard cost estimate | Với quantity structure và nguồn giá đã chọn, dự tính chi phí sản phẩm là bao nhiêu? |
| Actual cost của order | Những chi phí thực tế nào đã được ghi vào đối tượng sản xuất? |
| Periodic unit price | Giá bình quân kỳ do quy trình Actual Costing tính cho phạm vi vật tư/kỳ là bao nhiêu? |

Vì vậy, trước khi hỏi “tại sao giá không bằng nhau?”, phải xác định **giá nào, của đối tượng nào, tại thời điểm nào, theo currency và valuation context nào**.

Bài học này giúp người làm SAP Functional phân biệt các lớp kiểm soát, đọc được đường đi từ giao dịch đến giá trị kho và xác định đúng nơi cấu hình khi có sai lệch. Mục tiêu không phải làm mọi số giá bằng nhau, mà là giải thích được mỗi số và quan hệ giữa chúng.

## 2. Phạm vi và các giả định thực hành

Không có bộ tình huống thực hành riêng được giao. Các ví dụ dưới đây do bài học đặt ra, dùng vật tư giả lập, tiền VND, không thuế, không chênh lệch tỷ giá, không freight, không negative stock và không giao dịch ngoài bảng.

Mỗi nhánh được ghi rõ là độc lập. Không cộng giao dịch của nhánh S với nhánh V, không cộng nhánh thiếu stock coverage với nhánh đủ coverage, và không đưa giá trị của ví dụ costing vào ví dụ mua hàng như thể chúng cùng một material.

Những nhãn như RM-VAL, FG-VAL, VV-PLAN và VV-STD là mã logic minh họa. Chúng không phải mã cấu hình chuẩn SAP. Không tự áp account number, movement type hoặc strategy code từ ví dụ vào production.

Cách kiểm cụ thể phụ thuộc:

- SAP S/4HANA Public Edition, Private Edition hoặc on-premise và release.
- Valuation area, plant, company code, material và valuation type nếu có split valuation.
- Ledger, currency type và valuation view khi giải pháp sử dụng nhiều cách đánh giá.
- Price control và price determination của material.
- Actual Costing đã được kích hoạt hay chưa, và kết quả close đã chạy tới bước nào.
- Costing variant, valuation variant, strategy sequence và ngày dùng để tìm giá.
- Các settings account determination và revaluation liên quan.

Không thay đổi price control, price determination hoặc chạy release/close chỉ để xem hệ thống phản ứng. Trong môi trường thực hành, thực hiện trên dữ liệu thử và theo phạm vi được giao; trong dự án, đây là những change có tác động kế toán cần được thiết kế và triển khai đúng quy trình.

## 3. Bốn lớp valuation cần được tách riêng

### 3.1. Valuation context: đang định giá ở đâu?

Valuation area xác định phạm vi tổ chức để quản trị giá trị vật tư. Public Edition dùng plant làm valuation area theo tài liệu SAP. Với một môi trường khác, phải đọc organizational design thực tế, không chỉ dùng tên plant trong một screenshot.

Khi cùng mã material có nhiều plant hoặc valuation types, cần xác định đúng record giá. Không lấy price của plant nguồn để so với plant nhận mà bỏ qua transfer price, currency hoặc context khác.

### 3.2. Price control: posting kho trong kỳ dùng cơ chế nào?

Price control S dùng standard price. Price control V trong transaction-based valuation dùng moving average price. Price control chi phối cách xử lý chênh lệch của receipts/invoices theo quy trình và điều kiện stock coverage.

### 3.3. Valuation variant: costing tìm giá đầu vào ở đâu?

Valuation variant trong costing quy định strategy sequence cho materials, internal activities và những loại đầu vào liên quan. Nó không phải price control trong material master.

Một material có price control S vẫn có thể được cost estimate khác định giá bằng planned price hoặc purchasing price nếu chiến lược của cost estimate chọn nguồn đó. Ngược lại, một material V không bắt mọi simulation cost estimate phải dùng moving average price.

### 3.4. Actual Costing: cuối kỳ có tính giá bình quân kỳ không?

Actual Costing xử lý các chênh lệch của kỳ và xác định periodic unit price trong phạm vi được kích hoạt. Việc tính và việc posting revaluation cần được phân biệt. Material Ledger hiện diện không có nghĩa mọi material đã được Actual Costing tính và revalue thành công.

Sơ đồ khái niệm:

~~~mermaid
flowchart TD
  C[Material và valuation context] --> P[Price control cho posting trong kỳ]
  V[Costing variant và valuation variant] --> E[Cost estimate theo nguồn giá đã chọn]
  E --> U[Mark và release khi đủ điều kiện]
  U --> S[Standard price có hiệu lực]
  S --> P
  P --> M[Movements và chênh lệch trong kỳ]
  M --> A[Actual Costing nếu được kích hoạt]
  A --> R[Periodic unit price và revaluation theo phạm vi close]
~~~

Sơ đồ thể hiện quan hệ, không thay sequence kỹ thuật của từng deployment.

## 4. Standard price và standard cost estimate

### 4.1. Standard price là giá dùng cho valuation, không phải tên một báo cáo

Khi material dùng S, các posting kho liên quan được định giá theo standard price đang có hiệu lực, còn chênh lệch giá mua có thể được ghi vào price difference account theo quy trình. Goods receipt hoặc invoice thông thường không tự đổi standard price.

“Cố định” ở đây nghĩa không tự dao động theo từng giá mua. Standard price vẫn có thể được cập nhật bằng quy trình price update hoặc chức năng thay đổi giá được hỗ trợ và kiểm soát. Không nói rằng S price không bao giờ thay đổi.

SAP phân biệt S và V theo cách xử lý price variances: S giữ valuation theo standard, V điều chỉnh giá trị stock theo giao dịch trong những điều kiện áp dụng. [SAP – Posting Price Variances](https://help.sap.com/docs/SAP_S4HANA_CLOUD_PE/af9ef57f504840d2b81be8667206d485/5a70b6531de6b64ce10000000a174cb4.html)

### 4.2. Standard cost estimate là phép tính có nguồn dữ liệu

Một standard cost estimate thường sử dụng quantity structure và các giá được lựa chọn để tính chi phí cho lot size. Kết quả phụ thuộc BOM/routing hoặc nguồn tương ứng, quantities, activities, rates, overhead và dates.

Kết quả đó chưa tự là current standard price. Cần loại cost estimate phù hợp, kết quả hợp lệ và quy trình mark/release hoặc update tương ứng của giải pháp.

Cũng không suy rằng material có S thì chắc chắn standard price của nó được sinh từ một standard cost estimate đã kiểm. Nguồn giá hiện tại cần được truy qua lịch sử và chứng từ.

### 4.3. Vì sao standard price hữu ích cho phân tích?

Standard price tạo một baseline ổn định để so actual quantities và costs với kỳ vọng. Nếu mọi thay đổi giá mua đều được trộn ngay vào baseline, việc đọc variances có thể khác mục tiêu quản trị.

Tuy nhiên, baseline sai hoặc quá cũ vẫn tạo kết quả cần giải thích. S không bảo đảm dữ liệu đúng; nó chỉ xác định cơ chế valuation. Người kiểm cần biết ai phê duyệt baseline, từ cost estimate nào và từ kỳ nào.

## 5. Moving average price: giá bình quân tại trạng thái giao dịch

### 5.1. Công thức cơ bản

Trong trường hợp đơn giản, moving average price:

~~~text
MAP = Giá trị tồn kho hiện tại ÷ Lượng tồn kho hiện tại
~~~

Giao dịch receipt hoặc invoice có thể làm stock value và MAP thay đổi. Goods issue sử dụng valuation của thời điểm posting theo logic hệ thống. Trình tự giao dịch vì vậy có ý nghĩa.

Giá hiển thị có thể được làm tròn. Đối chiếu cần giữ quantity, total value, price unit và số làm tròn, không chỉ nhân giá hiển thị đã làm tròn với toàn bộ số lượng rồi kết luận sai. SAP có lưu ý việc giá MAP hiển thị được làm tròn trong khi hệ thống dùng giá chính xác để valuation. [SAP – Price Control](https://help.sap.com/docs/SAP_ERP/e4d7eb053c62465885b669e169116aa6/6a5eb6531de6b64ce10000000a174cb4.html?version=6.06.latest)

### 5.2. MAP không phải giá hóa đơn gần nhất

Nếu tồn cũ còn lại, một receipt mới thường được trộn với giá trị cũ. MAP do đó không phải đơn giá mua mới nhất. Một invoice bổ sung cũng có thể đến sau goods issue, làm thay đổi MAP của lượng còn lại mà không tự viết lại toàn bộ consumption đã post trước đó.

Không dùng MAP làm tên khác cho “giá thực tế cuối kỳ”. Nó là một trạng thái trong transaction-based valuation, còn periodic unit price là kết quả của một quy trình khác.

### 5.3. Stock coverage là điều kiện quan trọng

Đối với invoice difference của material V, phần stock còn đủ có thể nhận điều chỉnh vào inventory; phần không được stock coverage có thể đi price difference account theo logic chuẩn.

Do đó câu “V luôn đưa mọi chênh lệch vào kho” là sai. Cần biết lượng tồn lúc invoice, quantity của dòng invoice và các đặc điểm giao dịch. Những ví dụ ở mục 9 và 10 minh họa hai trường hợp đơn giản, không thay mọi trường hợp split valuation hoặc account-assigned procurement.

## 6. “Actual price” phải được gọi đủ tên

### 6.1. Giá mua thực tế

Giá trên invoice là giá của một lần mua. Nó có thể chưa gồm mọi yếu tố landed cost, hoặc có conditions/currency khác. Không dùng nó làm actual unit cost của toàn bộ inventory nếu còn tồn đầu kỳ hoặc receipts khác.

### 6.2. Actual order cost

Một production order có thể nhận material consumption, activity allocation, overhead và các postings khác. Actual order cost chia output chỉ là phép phân tích dưới các giả định cụ thể; nó chưa tự là periodic unit price trong Material Ledger.

Order có thể còn WIP, chưa settlement, có scrap, nhiều output hoặc costs chưa được ghi đủ. Không gán nhãn “actual cost/EA cuối cùng” khi phạm vi còn thiếu.

### 6.3. Periodic unit price

Periodic unit price là kết quả của material price determination trong Actual Costing. Nó có thể bao gồm beginning inventory, receipts và những chênh lệch đủ điều kiện được phân bổ qua các cấp.

SAP mô tả single-level price determination tính periodic unit price từ valuation và chênh lệch kỳ, đồng thời là điều kiện cho multilevel processing trong các kịch bản tương ứng. [SAP – Single-Level Material Price Determination](https://help.sap.com/docs/SAP_ERP/56f7319a9048445eb86221af73cab72b/54f1d353ca9f4408e10000000a174cb4.html?version=6.17.latest)

Không lấy một dòng “actual” trên report làm bằng chứng đã close hoặc revalue. Cần đọc scope, run status, errors, posting results và giá trị cuối.

## 7. Price control và price determination là hai chỉ báo khác nhau

### 7.1. Bảng phân biệt

| Control | Câu hỏi chính | Ví dụ |
|---|---|---|
| Price control | Trong kỳ dùng valuation theo S hay V? | S – standard; V – moving average trong transaction-based setting |
| Price determination | Dữ liệu vật tư tham gia cơ chế xác định giá nào? | 2 – transaction-based; 3 – single-/multilevel theo giải pháp |
| Actual Costing activation | Quy trình Actual Costing có được bật trong phạm vi không? | Thiết lập valuation area/scope liên quan |
| Closing run status | Kỳ đã được tính và post tới bước nào? | Calculated, errors, posting/revaluation evidence |

SAP nêu price determination 3 cùng price control S là tổ hợp cần dùng để Actual Costing xác định actual price trong kịch bản được mô tả. Giá trị 3 riêng lẻ không thay activation và quy trình close. [SAP – Change Price Determination](https://help.sap.com/docs/SAP_S4HANA_CLOUD/7f47a6d9441c46ac86c96fd27f6015f0/6cf1d353ca9f4408e10000000a174cb4.html)

### 7.2. Các tổ hợp thường cần đọc

| Tổ hợp | Cách hiểu cần kiểm |
|---|---|
| S/2 | Standard-price valuation với transaction-based price determination |
| V/2 | Moving-average valuation với transaction-based price determination |
| S/3 | Standard valuation trong kỳ, có điều kiện tham gia Actual Costing |
| V/3 như giá hiện tại trong kỳ | Không tự coi là tổ hợp vận hành đúng cho periodic actual costing; kiểm tài liệu và dữ liệu kỳ |

Một số màn hình lịch sử của kỳ đã close có thể hiển thị indicator/periodic price khác current period. Không lấy một ảnh historical period để kết luận current price control đã bị đổi sai. SAP FAQ giải thích sự khác nhau giữa current period S và thông tin kỳ trước sau closing thành công trong Actual Costing. [SAP – Actual Costing: FAQ](https://help.sap.com/docs/SAP_S4HANA_CLOUD/c56f622a2edf491b9f1b596b55587009/7983787263a7480483f3ae8b88d438da.html)

### 7.3. Material Ledger không đồng nghĩa Actual Costing hoàn tất

Trong SAP S/4HANA, Material Ledger là thành phần bắt buộc theo tài liệu SAP, còn Actual Costing là chức năng lựa chọn cần thiết lập riêng. Không thấy ML active rồi kết luận mọi vật tư có periodic unit price đã post. [SAP – Installation: Actual Costing/Material Ledger](https://help.sap.com/docs/SAP_S4HANA_ON-PREMI-SE/af9ef57f504840d2b81be8667206d485/97f1d353ca9f4408e10000000a174cb4.html)

Không đổi price determination hàng loạt để “bật actual”. Cần kế hoạch activation, dữ liệu khởi tạo, scope, kiểm tồn/chứng từ và các ràng buộc của release. Bài học này tập trung phân biệt và kiểm tra, không hướng dẫn migration bằng một thao tác ngắn.

## 8. Ví dụ A: cùng giao dịch, hai nhánh S và V

### 8.1. Dữ kiện dùng chung

Hai nhánh dùng hai bản sao độc lập của RM-VAL. Không có Actual Costing trong ví dụ A; chỉ so transaction-based valuation trong kỳ. Các số đều là VND, price unit 1 EA.

| Bước | Dữ kiện |
|---|---|
| Đầu kỳ | 100 EA, giá trị 1.000.000 |
| Giá đầu kỳ | 10.000/EA |
| GR | Nhận thêm 100 EA, giá PO 12.000/EA |
| Sau GR | Xuất dùng 80 EA trước khi hóa đơn đến |
| Invoice | 100 EA, 12.500/EA |
| Chênh invoice so với GR | 50.000 |
| Cuối nhánh | Không có giao dịch khác |

Nhánh S giữ standard price 10.000. Nhánh V dùng MAP. Invoice đến khi còn 120 EA, đủ coverage cho 100 EA invoiced trong tình huống đơn giản này.

Các bút toán dưới đây dùng tên tài khoản nghiệp vụ, không quy định số G/L hoặc transaction key của môi trường thực tế. Không có thuế và tỷ giá.

### 8.2. Nhánh S: GR

~~~text
Giá trị nhập kho theo S = 100 × 10.000 = 1.000.000
Giá trị GR/IR theo PO   = 100 × 12.000 = 1.200.000
Chênh giá tại GR        = 200.000

Nợ tồn kho              1.000.000
Nợ chênh lệch giá          200.000
Có GR/IR                1.200.000
~~~

Sau GR, lượng 200 EA và giá trị kho 2.000.000. Standard price vẫn 10.000. Chi phí mua cao hơn standard được giữ ở price difference trong phạm vi ví dụ.

### 8.3. Nhánh S: goods issue và invoice

Xuất 80 EA:

~~~text
Nợ chi phí/đối tượng nhận  800.000
Có tồn kho                800.000
~~~

Tồn còn 120 EA, giá trị 1.200.000.

Invoice 1.250.000 xóa GR/IR 1.200.000 và ghi thêm chênh lệch 50.000:

~~~text
Nợ GR/IR                1.200.000
Nợ chênh lệch giá           50.000
Có phải trả nhà cung cấp 1.250.000
~~~

Kết quả cuối nhánh S:

| Chỉ tiêu | Kết quả |
|---|---:|
| Lượng cuối | 120 EA |
| Tồn kho | 1.200.000 |
| Giá standard | 10.000/EA |
| Consumption đã ghi | 800.000 |
| Price differences | 250.000 |
| Vendor payable của invoice | 1.250.000 |

Không gọi 10.000 là giá mua thực tế. Nó là giá dùng cho valuation S của nhánh này.

### 8.4. Nhánh V: GR và MAP mới

~~~text
Nợ tồn kho              1.200.000
Có GR/IR                1.200.000

Giá trị sau GR = 1.000.000 + 1.200.000 = 2.200.000
Lượng sau GR   = 100 + 100 = 200 EA
MAP sau GR     = 2.200.000 ÷ 200 = 11.000/EA
~~~

MAP 11.000 không bằng PO price 12.000 vì còn 100 EA đầu kỳ theo giá trị 1.000.000.

### 8.5. Nhánh V: xuất trước invoice

~~~text
Giá trị xuất = 80 × 11.000 = 880.000

Nợ chi phí/đối tượng nhận  880.000
Có tồn kho                880.000
~~~

Tồn còn 120 EA, giá trị 1.320.000, MAP vẫn 11.000 trước invoice. Invoice bổ sung 50.000 đến sau, nên trong nhánh transaction-based này không tự viết lại goods issue đã post.

### 8.6. Nhánh V: invoice khi đủ coverage

Invoice quantity 100 EA và current stock 120 EA, giả sử mọi điều kiện khác cho stock coverage đều đạt. Chênh 50.000 được cộng vào tồn kho:

~~~text
Nợ GR/IR                1.200.000
Nợ tồn kho                 50.000
Có phải trả nhà cung cấp 1.250.000

Tồn kho cuối = 1.320.000 + 50.000 = 1.370.000
MAP cuối     = 1.370.000 ÷ 120
             = 11.416,666... VND/EA
~~~

Nếu màn hình làm tròn thành 11.416,67, không lấy sai số làm tròn nhỏ để tạo một điều chỉnh không có căn cứ. Đối chiếu authoritative total value và price unit.

### 8.7. So hai nhánh

| Chỉ tiêu | S | V |
|---|---:|---:|
| Tồn cuối | 120 EA | 120 EA |
| Giá trị kho cuối | 1.200.000 | 1.370.000 |
| Consumption đã ghi | 800.000 | 880.000 |
| Price differences | 250.000 | 0 trong điều kiện ví dụ |
| Tổng value cần giải thích | 2.250.000 | 2.250.000 |

~~~text
S: 1.200.000 + 800.000 + 250.000 = 2.250.000
V: 1.370.000 + 880.000           = 2.250.000

Nguồn giá trị = tồn đầu 1.000.000 + invoice 1.250.000
              = 2.250.000
~~~

Hai nhánh khác cách phân bố giữa inventory, consumption và price differences; không khác tổng nguồn giá trị của phạm vi.

Đây là lý do không so riêng tồn cuối mà bỏ price difference account rồi kết luận S làm “mất” 250.000. Cũng không gọi MAP là giá invoice cuối: 11.416,666... vẫn khác 12.500.

## 9. Ví dụ B: V khi invoice đến sau khi stock giảm mạnh

### 9.1. Một nhánh khác, không cộng với ví dụ A

Giữ tồn đầu 100 EA/1.000.000 và GR 100 EA/1.200.000. Sau GR, lượng 200 EA, value 2.200.000 và MAP 11.000.

Lần này xuất **150 EA** trước invoice:

~~~text
Consumption = 150 × 11.000 = 1.650.000
Tồn còn     = 50 EA
Value còn   = 550.000
~~~

Invoice vẫn là 100 EA × 12.500 = 1.250.000, chênh so GR là 50.000, tức 500/EA.

### 9.2. Coverage không đủ cho toàn invoice quantity

Trong phép minh họa đơn giản, chỉ 50 EA còn stock cho invoice quantity 100 EA:

~~~text
Phần điều chỉnh vào stock = 50 EA × 500 = 25.000
Phần đi chênh lệch giá    = 50 EA × 500 = 25.000
~~~

Bút toán giả lập:

~~~text
Nợ GR/IR                1.200.000
Nợ tồn kho                 25.000
Nợ chênh lệch giá           25.000
Có phải trả nhà cung cấp 1.250.000
~~~

Kết quả:

~~~text
Tồn kho cuối = 550.000 + 25.000 = 575.000
MAP cuối     = 575.000 ÷ 50 = 11.500/EA

1.650.000 consumption + 575.000 stock + 25.000 difference
= 2.250.000 VND
~~~

SAP mô tả price differences của material V có thể được ghi vào inventory hoặc price difference khi stock không đủ; việc kiểm cần dựa trên giao dịch và điều kiện thực tế. [SAP – Price Difference Postings: KBS and BSX](https://userapps.support.sap.com/sap/support/knowledge/en/2761621)

### 9.3. Điều không được suy ra

Không lấy công thức 50/100 của ví dụ áp cho mọi account-assigned PO, delivery cost hoặc special stock. Phải xác định đúng stock và invoice relationship của trường hợp thực tế.

Không kết luận “V sai vì vẫn có PRD”. Price difference có thể là kết quả đúng khi thiếu coverage. Cũng không tự bật negative stock hoặc đổi price control để ép chênh lệch vào kho.

Nếu thấy phần chênh đi vào tài khoản khác dự kiến, kiểm account assignment của PO và account determination trước. Nhãn “V” không đủ để quyết định mọi line item.

## 10. Ví dụ C: periodic unit price trong Actual Costing

### 10.1. Bản sao thứ ba với các giả định close

Ví dụ C dùng các quantities của ví dụ A, nhưng trên bản sao **S/3** đã được thiết lập Actual Costing phù hợp. Trong kỳ, standard price 10.000/EA tạo preliminary valuation.

Giả định:

- Tồn đầu 100 EA, preliminary và actual value cùng 1.000.000.
- Nhận 100 EA, total actual procurement value sau invoice 1.250.000.
- Xuất 80 EA, tồn cuối 120 EA.
- Preliminary value của tổng lượng sẵn có là 2.000.000.
- Differences đủ điều kiện phân bổ là 250.000.
- Không có multilevel difference, WIP, scrap, currency difference, returns hoặc phần không phân bổ.
- Phạm vi close đã chọn revalue ending inventory và consumption như mô tả bên dưới.

Đây là phép kiểm một cấp được đơn giản hóa, không phải công thức đủ cho mọi Actual Costing run.

### 10.2. Tính periodic unit price

~~~text
Cumulative quantity = 100 beginning + 100 receipts = 200 EA

Actual value trong phạm vi
= 1.000.000 beginning + 1.250.000 procurement
= 2.250.000

Periodic unit price = 2.250.000 ÷ 200
                    = 11.250 VND/EA
~~~

Mẫu tư duy là preliminary valuation cộng differences đủ điều kiện, chia cumulative quantity. Actual Costing thực tế có thể có thêm cấp sản xuất, consumption alternatives và fallback khi dữ liệu bất thường; phải đọc run result thay vì chỉ dùng bảng tính.

### 10.3. Phân bổ difference theo giả định ví dụ

~~~text
Difference/EA = 11.250 − 10.000 = 1.250

Phần inventory = 120 × 1.250 = 150.000
Phần consumption = 80 × 1.250 = 100.000
Tổng phân bổ = 250.000
~~~

Sau revaluation đã post thành công trong phạm vi giả định:

| Chỉ tiêu | Preliminary | Revaluation | Actual value |
|---|---:|---:|---:|
| Ending inventory 120 EA | 1.200.000 | 150.000 | 1.350.000 |
| Consumption 80 EA | 800.000 | 100.000 | 900.000 |
| Tổng | 2.000.000 | 250.000 | 2.250.000 |

Bút toán kinh tế rút gọn để hiểu luồng giá trị:

~~~text
Nợ tồn kho                         150.000
Nợ chi phí/consumption revaluation  100.000
Có tài khoản chênh lệch liên quan   250.000
~~~

Trong SAP thật, số chứng từ, accounts và account assignments phụ thuộc cấu hình. Không coi ba dòng trên là posting schema bắt buộc của mọi close.

### 10.4. Tính ra PUP chưa có nghĩa revaluation đã post

Có thể đã có giá tính nhưng posting close chưa hoàn tất hoặc một bước còn lỗi. Reviewer cần kiểm actual costing run, kết quả calculation, log, closing entry và journal.

Nếu consumption revaluation không nằm trong phạm vi hoặc dùng collective account assignment, không được khẳng định 100.000 đã ghi về từng đối tượng tiêu thụ gốc. SAP phân biệt revaluation theo original account assignment và collective account assignment, dựa trên cấu hình movement types và closing. [SAP – Revaluation of Consumption](https://help.sap.com/docs/r/7f47a6d9441c46ac86c96fd27f6015f0/2608.500/en-US/adf0d353ca9f4408e10000000a174cb4.html)

### 10.5. So MAP và PUP

Ví dụ A nhánh V cho MAP cuối 11.416,666..., trong khi ví dụ C cho PUP 11.250. Chênh không tự là lỗi:

- MAP cuối phản ánh inventory còn lại sau trình tự GR → GI → invoice.
- PUP của ví dụ C phân tích bình quân cumulative quantity của kỳ và phân bổ đủ differences theo giả định close.
- Consumption của nhánh V đã post 880.000; consumption actual sau close của C là 900.000.
- Ending inventory của V là 1.370.000; actual ending value của C là 1.350.000.
- Cả hai cùng giải thích tổng 2.250.000 trong từng nhánh.

Không đổi valuation variant của standard costing để ép MAP bằng PUP. Valuation variant không phải công cụ sửa sự khác nhau hợp lý giữa hai cơ chế.

### 10.6. PUP không tự là current standard price kỳ sau

Có thể có quy trình riêng để sử dụng một actual/periodic price cho mục đích kế hoạch hoặc update kỳ sau. Không tự suy rằng tính PUP 11.250 đã thay current standard 10.000 của mọi kỳ.

Kiểm current period, previous period, price field và history. Một ảnh màn hình không ghi kỳ có thể làm người đọc nhầm giá đã close với giá đang dùng cho current postings.

## 11. Các tổng kiểm soát không được bỏ qua

### 11.1. Lượng

~~~text
Beginning quantity + receipts − consumption = ending quantity
100 + 100 − 80 = 120 EA
~~~

Phép kiểm lượng phải khớp trước khi chia ra unit price. Nếu report một bên tính cả transfer hoặc reversal còn bên kia không tính, chênh unit price có thể xuất phát từ scope quantity.

### 11.2. Value

Theo nhánh A hoặc C, total value cần giải thích là 2.250.000. Tùy cơ chế, nó được thể hiện qua inventory, consumption và differences.

Một phép đối chiếu chỉ so invoice với ending inventory sẽ luôn thiếu phần đã xuất. Một phép so stock value với standard price × ending quantity cần biết đang đọc preliminary hay actual closing value.

### 11.3. Thời điểm và trạng thái

Ghi thời gian snapshot. Nếu invoice đến sau goods issue, hai ảnh trước và sau invoice không cùng trạng thái. Nếu Actual Costing run đang xử lý dở, report calculation và journal sau close có thể chưa đồng bộ về kết luận nghiệp vụ.

Không retry posting hoặc close theo suy đoán từ một timeout. Tra run/reference và status trước để tránh lặp tác động.

## 12. Valuation variant chọn nguồn giá cho cost estimate

### 12.1. Vai trò của strategy sequence

Trong Product Cost Planning, valuation variant quy định nguồn và thứ tự tìm giá cho các loại đầu vào. Nếu chiến lược thứ nhất tìm được giá hợp lệ theo logic của hệ thống, hệ thống dùng giá đó; không tự lấy giá thấp nhất hoặc giá mới nhất trong mọi nguồn.

Ví dụ một sequence logic:

~~~text
1. Planned price 1 hợp lệ
2. Giá purchasing info record theo sub-strategy
3. Standard price
4. Moving average price
~~~

Đây là sequence minh họa, không phải cấu hình chuẩn bắt buộc. Mỗi môi trường có thể dùng thứ tự khác theo mục đích. Cần đọc strategy code và mô tả của đúng release, không chỉ dựa vào số thứ tự do tài liệu lớp học đặt.

SAP mô tả cấu hình nhiều strategies theo thứ tự và việc lấy giá sẵn có đầu tiên trong sequence. Tài liệu Public Edition cũng nêu plant-specific valuation variant được ưu tiên so với plant-independent entry trong phạm vi chức năng đó. [SAP – Configuration of Valuation Variants](https://help.sap.com/docs/SAP_S4HANA_CLOUD/7f47a6d9441c46ac86c96fd27f6015f0/63652bacb5b2443688fee1ed26f1d38f.html)

### 12.2. Tại sao cần ghi nguồn đã chọn?

Hai cost estimates cùng tổng có thể đã dùng những nguồn khác nhau. Một giá cũ bằng đúng giá mới hiện tại có thể che sai strategy.

Bảng evidence nên có:

| Trường | Cần ghi |
|---|---|
| Material/plant | Đúng vật tư và phạm vi tổ chức |
| Costing variant | Variant thực sự dùng |
| Valuation variant | Giá trị được chọn tại runtime |
| Plant override | Có hoặc không, reference cụ thể |
| Valuation date | Ngày dùng tra giá |
| Strategy đã thành công | Tên/code thực của môi trường |
| Source record | Planned price, PIR hoặc material price reference |
| Price unit và unit | Ví dụ giá cho 1 EA hay 100 EA |
| Currency | Currency source và currency result |
| Amount | Quantity × giá sau conversions liên quan |

Chỉ có một screenshot của valuation variant chung chưa đủ nếu plant-specific entry đang ghi đè. Chỉ có giá trị amount chưa đủ để chứng minh đúng nguồn.

### 12.3. Fallback là thiết kế, không tự là thành công nghiệp vụ

Nếu planned price không tồn tại và hệ thống dùng standard price ở bước sau, cost estimate có thể chạy không lỗi. Nhưng yêu cầu doanh nghiệp có thể là phải dùng planned price đã phê duyệt cho đợt kế hoạch năm tới.

Cần phân biệt:

- Hệ thống tìm được một nguồn theo cấu hình.
- Nguồn đó đúng với yêu cầu kế hoạch.
- Master data đã được duy trì đúng.
- Giá trị kết quả hợp lý.

Không đổi sequence để bỏ lỗi “no price” trước khi xác định vì sao nguồn ưu tiên thiếu. Không thêm giá 0 như một cách điền dữ liệu. Cách một giá bằng 0 được coi là hợp lệ hay không phải được kiểm theo strategy, field và release.

## 13. Ví dụ D: hai valuation variants, cùng material FG-VAL

### 13.1. Dữ kiện costing độc lập

FG-VAL được cost cho lot size **100 EA**. Đây là ví dụ kế hoạch, không phải các receipts của RM-VAL trong các nhánh trước.

BOM và routing được chọn đúng ngày:

| Input | Quantity cho lot 100 EA |
|---|---:|
| RM-COST | 200 KG |
| Labor activity | 50 H |
| Machine activity | 20 H |

Các giá có sẵn của RM-COST trong đúng plant và ngày ví dụ:

| Nguồn | Giá |
|---|---:|
| Planned price 1 | 30.000 VND/KG |
| PIR theo source/sub-strategy đã chọn | 32.000 VND/KG |
| Current standard price | 28.000 VND/KG |
| MAP dùng được theo strategy của ví dụ | 29.000 VND/KG |

Plan activity rates đã được xác nhận:

- Labor: 80.000 VND/H.
- Machine: 150.000 VND/H.
- OH vật liệu: 10% chi phí RM-COST.
- OH sản xuất: 5% tổng labor và machine.
- Không S&A, scrap, external activity hoặc khoản khác.

Costing sheet và các bases nói trên là assumptions của ví dụ. Valuation variant có thể liên hệ tới overhead logic, nhưng không tự sinh những rates đó chỉ bằng việc chọn material price strategy.

### 13.2. VV-PLAN dùng planned price trước

Sequence của VV-PLAN bắt đầu bằng planned price 1. Giá 30.000 có sẵn và hợp lệ:

~~~text
RM-COST = 200 × 30.000 = 6.000.000
Labor   = 50 × 80.000  = 4.000.000
Machine = 20 × 150.000 = 3.000.000

OH vật liệu = 6.000.000 × 10% = 600.000
OH sản xuất = (4.000.000 + 3.000.000) × 5% = 350.000

COGM lot = 6.000.000 + 4.000.000 + 3.000.000 + 600.000 + 350.000
         = 13.950.000 VND

COGM/EA = 139.500 VND
~~~

Material master RM-COST có current standard 28.000 không làm cost estimate này bắt buộc dùng 28.000. Mục đích của variant là chọn planned price theo sequence đã giao.

### 13.3. VV-STD dùng standard price trước

Nếu một variant khác chọn current standard 28.000 trước:

~~~text
RM-COST = 200 × 28.000 = 5.600.000
OH vật liệu = 560.000

Labor, machine và OH sản xuất giữ nguyên trong ví dụ.

COGM lot = 5.600.000 + 4.000.000 + 3.000.000 + 560.000 + 350.000
         = 13.510.000 VND

COGM/EA = 135.100 VND
~~~

Chênh so VV-PLAN:

~~~text
Material difference = 6.000.000 − 5.600.000 = 400.000
Material OH difference = 600.000 − 560.000 = 40.000
Total difference = 440.000 VND/lot
                = 4.400 VND/EA
~~~

Không gán chênh 440.000 vào “actual variance”. Cả hai đang là cost estimates với nguồn giá khác nhau. Cần gọi đúng là chênh do valuation strategy trong phạm vi ví dụ.

### 13.4. Planned price thiếu, fallback sang PIR

Giả sử VV-PLAN có sequence planned → PIR → standard → MAP, nhưng planned price không còn hợp lệ tại valuation date. PIR 32.000 là nguồn đầu tiên hợp lệ tiếp theo.

~~~text
Material = 200 × 32.000 = 6.400.000
Material OH = 640.000
Labor = 4.000.000
Machine = 3.000.000
Production OH = 350.000

COGM lot = 14.390.000 VND
COGM/EA = 143.900 VND
~~~

So với intended planned-price result 13.950.000, chênh 440.000 cũng là 400.000 material và 40.000 material OH, nhưng hướng ngược lại.

Cost estimate chạy được không đủ kết luận intended source đã được dùng. Reviewer cần ghi rằng fallback đã xảy ra và xác định business acceptance của nguồn đó.

### 13.5. Không cộng các variants

13.950.000, 13.510.000 và 14.390.000 là ba cách định giá cùng quantity structure trong các nhánh khác nhau. Không cộng chúng thành tổng chi phí một lot.

Nếu dùng một variant cho standard planning và một variant cho simulation, giữ purpose, date và reference riêng. Tên “actual” trong một variant cũng không tự làm kết quả thành Material Ledger periodic actual price.

## 14. Valuation date và quantity structure date

### 14.1. Hai ngày chọn hai loại dữ liệu

Quantity structure date dùng chọn BOM, routing hoặc dữ liệu tương ứng có hiệu lực. Valuation date dùng tìm giá theo strategy. Costing validity là khoảng cost estimate có hiệu lực cho mục đích của nó.

Nếu BOM tháng sau tăng lượng RM-COST lên 220 KG nhưng valuation date vẫn đọc planned price tháng hiện tại, cost estimate có thể kết hợp quantities mới và prices cũ theo thiết kế. Chỉ nhìn costing date từ header mà không đọc các dates liên quan có thể bỏ sót điều này.

### 14.2. Phân tích thay đổi một biến

Giữ VV-PLAN 30.000/KG, chỉ đổi quantity từ 200 lên 220 KG:

~~~text
Material mới = 220 × 30.000 = 6.600.000
Material OH mới = 660.000
Phần activity giữ nguyên = 7.000.000
Production OH = 350.000

COGM mới = 14.610.000
Chênh do quantity và OH = 660.000
~~~

So với original 13.950.000, đây là quantity structure change và tác động overhead, không phải đổi source price.

Khi debug, giữ một biến thay đổi mỗi lần nếu môi trường test cho phép. Nếu đồng thời đổi BOM date, valuation date, activity price và currency, rất khó xác định phần chênh.

### 14.3. Tính liên quan tới fiscal period

Activity rate có thể được duy trì theo period, version hoặc plan category theo giải pháp. Một valuation date khác kỳ có thể làm chọn rate khác, ngay cả khi material price giữ nguyên.

Không dùng rate nhìn thấy trong một app khác period để kết luận valuation variant đọc sai. Ghi đúng cost center/activity, unit, year, period, version/plan category và source rate.

## 15. Valuation của internal activities, external activities và overhead

### 15.1. Internal activities

Rate dùng cho labor hoặc machine có thể là planned rate theo kỳ, bình quân năm, latest plan hoặc một actual rate strategy được hỗ trợ. Cần đọc đúng sequence và plan category/version của môi trường.

SAP mô tả nhiều strategies cho internal activities, bao gồm plan price cho kỳ, average và actual-price strategies; priority quyết định nguồn được chọn. [SAP – Valuation Strategies for Internal Activities](https://help.sap.com/docs/SAP_S4HANA_CLOUD/7f47a6d9441c46ac86c96fd27f6015f0/8a6a887589034374bb495ac8116288b6.html)

Một cost estimate dùng actual rate của kỳ trước vẫn là một phép costing theo variant; nó không tự trở thành actual close của sản phẩm kỳ hiện tại.

### 15.2. External activities và subcontracting

Đầu vào ngoài có thể có logic giá khác materials hoặc internal activities. Cần xác định purchasing conditions, info record, quantity, unit, source selection và các sub-strategies phù hợp.

Không lấy labor rate trong CCA để giải thích một công đoạn thuê ngoài. Không lấy gross quotation price so với net invoice mà bỏ conditions.

### 15.3. Overhead

Overhead cần base, rate, condition và logic posting hoặc credit theo thiết kế. Valuation variant có thể liên hệ costing sheet trong costing, nhưng “đổi valuation variant” không phải lời giải cho mọi overhead mismatch.

Trong ví dụ D, material price tăng 400.000 làm material OH tăng 40.000 vì base bằng 10% material. Nếu người đối chiếu chỉ so raw material, họ sẽ bỏ tác động gián tiếp.

### 15.4. Price unit và activity unit

Giá 3.000.000 cho 100 KG tương đương 30.000/KG. Rate 8.000 cho 0,1 H có thể tương đương 80.000/H nếu unit conversion được định nghĩa đúng. Không chỉ nhìn số price mà bỏ denominator.

Bảng evidence luôn cần source unit, base unit, conversion, price unit và currency. Một sai số đúng 10, 100 hoặc 1.000 lần thường cần kiểm units trước.

## 16. Valuation variant khác valuation class và account determination

### 16.1. Hai câu hỏi khác nhau

| Khái niệm | Câu hỏi |
|---|---|
| Valuation variant | Cost estimate tìm giá đầu vào ở đâu và theo thứ tự nào? |
| Valuation class | Vật tư thuộc nhóm nào phục vụ automatic account determination? |
| Transaction key/movement context | Loại posting yêu cầu account nào? |
| Valuation grouping/context | Các valuation areas được áp dụng rule account ra sao? |
| Price control | Giá trị posting kho được xử lý theo S hay V? |

Nếu amount đúng nhưng inventory account sai, không sửa valuation strategy trước. Nếu account đúng nhưng cost estimate dùng planned price không đúng kỳ, valuation class không phải nơi chọn giá.

SAP mô tả automatic account determination phụ thuộc chart of accounts, movement/transaction context, valuation area và material valuation class cùng các settings liên quan. [SAP Learning – Setting Up Account Determination](https://learning.sap.com/courses/configuring-supply-chain-business-scenarios-in-sap-s4hana-cloud-public-edition/setting-up-account-determination_c2813e02-88a0-422f-af4a-28bc70b3179b)

### 16.2. Phân loại sai lệch trước khi sửa

| Triệu chứng | Nơi kiểm đầu tiên |
|---|---|
| Inventory amount khác standard × quantity trong preliminary S posting | Price unit, valuation type, price field, posting context |
| Journal vào account ngoài expected | Account determination, valuation class, movement/account assignment |
| Cost estimate dùng 32.000 thay 30.000 | Strategy sequence, validity, plant override, source record |
| COGM total đúng nhưng component sai | Cost component assignment, account/origin, view |
| Actual close chưa revalue consumption | Run scope/status và revaluation configuration |
| MAP khác invoice gần nhất | Tồn cũ, trình tự posting, stock coverage |
| PUP khác MAP | Phạm vi và cơ chế giá, differences, run result |

Không đổi nhiều lớp cùng lúc khi chưa xác định nguyên nhân. Một cấu hình làm kết quả “nhìn giống” expected có thể che lỗi ở nguồn khác.

## 17. Từ cost estimate đến current standard price

### 17.1. Marking và releasing

Trong quy trình standard cost estimate, marking cập nhật future price theo chức năng được dùng. Releasing chuyển kết quả đủ điều kiện vào current standard price. Cost estimate phải hợp lệ và các conditions của kỳ phải đạt.

SAP mô tả rõ marking và releasing có tác động khác nhau; release có thể tạo price change document, còn marking không tạo price change document theo quy trình được tài liệu nêu. [SAP – Price Update](https://help.sap.com/docs/SAP_S4HANA_CLOUD/7f47a6d9441c46ac86c96fd27f6015f0/8696d7531a4d414de10000000a174cb4.html)

“Costing saved successfully” chưa có nghĩa material current price đã thay. “Marked” chưa có nghĩa các goods movements hiện tại đang dùng future price.

### 17.2. Ví dụ tác động tồn kho

Giả sử FG-VAL hiện S price 130.000/EA và tồn 50 EA. Kết quả VV-PLAN được chọn để release là 139.500/EA trong kỳ hợp lệ.

~~~text
Giá trị trước = 50 × 130.000 = 6.500.000
Giá trị sau   = 50 × 139.500 = 6.975.000
Chênh revaluation do đổi standard = 475.000 VND
~~~

Khi release thực sự được thực hiện theo quy trình, cần đọc price change document và các journal liên quan. Đừng coi đây là một thay đổi chỉ ảnh hưởng báo cáo kế hoạch.

Bút toán chính xác và account cần xác định theo cấu hình; ví dụ không đặt số G/L. Đây cũng không phải consumption actual variance của ví dụ C.

### 17.3. Trước release cần kiểm gì?

- Đúng material, plant/valuation area, period, ledger/valuation context khi áp dụng.
- Kết quả costing và log không có lỗi chặn.
- Đúng quantity structure, source price, activity rates và overhead.
- Unit cost, lot size, price unit và stock-relevant view.
- So với current price và tác động tới existing stock.
- Future price và marking status.
- Quyền, approval và thời điểm theo quy trình môi trường.
- Những giới hạn release của đúng solution/release.

Tài liệu SAP lưu ý kiểm future price trước release và các giới hạn theo accounting period. Không dùng xóa cost estimate như một cách “undo” revaluation đơn giản; deleting result không tự khôi phục stock value cũ. [SAP – Releasing Standard Cost Estimates](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/a096d7531a4d414de10000000a174cb4.html)

### 17.4. Khi current price không bằng cost estimate đang mở

Có thể:

- Chưa mark/release.
- Đang xem variant simulation.
- Đang xem khác date/plant/valuation context.
- Release một cost estimate khác.
- View gồm chi phí không stock relevant.
- Price unit hoặc currency khác.
- Có price change sau lần estimate.
- Report đang đọc previous period.

Trước khi sửa, truy document flow và status. Không chạy release lặp chỉ để ép price field bằng số đang thấy.

## 18. Parallel valuation, currencies và ledger context

Một vật tư có thể được đánh giá theo nhiều currency types hoặc valuation views tùy giải pháp. “Cùng material” chưa đủ để so unit prices nếu một report đọc legal valuation và report khác đọc group/profit center valuation.

Trong các triển khai có Universal Parallel Accounting, assignment ledger của costing và plan category phải được đọc theo cấu hình đúng release. Không đặt valuation variant bằng tên ledger rồi suy nó tự quyết định ledger. Tài liệu SAP Learning phân biệt costing type/ledger với valuation variant/plan category trong bối cảnh UPA được mô tả. [SAP Learning – Reviewing the Concept of the Valuation Variant](https://learning.sap.com/courses/configuring-core-product-cost-planning/reviewing-the-concept-of-the-valuation-variant_e5fdfe2a-c9cb-46af-8993-5e8b9ff78b2a)

Khi đối chiếu, ghi:

| Chiều | Ví dụ câu hỏi |
|---|---|
| Currency | Company code currency hay group currency? |
| Exchange rate | Dùng ngày và loại tỷ giá nào? |
| Valuation view | Legal, group hay profit center theo scope? |
| Ledger | Report/cost estimate thuộc ledger nào nếu giải pháp hỗ trợ? |
| Period | Current, previous, future hay cumulative? |
| Unit | Price cho 1, 100 hoặc 1.000 units? |
| Status | Preliminary, calculated, posted hay released? |

Không nhân một tỷ giá hiện tại vào một historical actual price rồi gọi chênh là lỗi valuation. Cần cùng currency basis và date logic.

Split valuation cũng thêm context. Một material/batch có thể resolve valuation type khác; phải biết price field đang ở cấp nào. Không gộp mọi batches thành một “giá đúng” nếu thiết kế đã phân biệt các loại đánh giá.

## 19. Quy trình điều tra khi hai báo cáo giá khác nhau

### 19.1. Định nghĩa hai số đang so

Trước khi đọc cấu hình, yêu cầu hai report cung cấp:

1. Material và valuation context.
2. Tên trường giá hoặc công thức.
3. Quantity và value dùng làm mẫu số/tử số.
4. Period/date và thời gian snapshot.
5. Currency, unit và price unit.
6. Preliminary/actual/released status.
7. Document hoặc run references.

Một dòng “actual price 11.250” không đủ nếu không biết đó là invoice, PUP hay order average. Một screenshot “price control V” của previous period cũng không đủ để kết luận current period đã thay đổi.

### 19.2. Reconcile quantity trước

Bắt đầu từ beginning stock, receipts, issues, transfers và reversals theo scope. Nếu quantities không khớp, unit price comparison không có cùng denominator.

Không lấy invoice quantity thay cho receipt quantity khi invoice có partial quantity. Không bỏ returns vì chúng có dấu âm. Nếu negative stock xuất hiện, cần phân tích riêng thay vì dùng các công thức đơn giản trong bài.

### 19.3. Reconcile value theo cơ chế

Với S, đọc stock valuation và price differences, không chỉ stock account. Với V, đọc current stock value và transaction order, đồng thời kiểm phần không coverage. Với Actual Costing, đọc preliminary values, differences, distributions, unallocated/not distributed items nếu có, và closing postings.

Nếu một phần difference chưa được phân bổ do lỗi hoặc giới hạn dữ liệu, không khẳng định actual price đã đại diện đầy đủ mọi chi phí thực tế.

### 19.4. Truy selected source trong costing

Nếu vấn đề ở cost estimate, giữ header và tìm input item cụ thể. So quantity, selected price, source field, date và source record. Sau đó mới đi tới valuation variant/plant override.

Giá 32.000 của PIR có thể hoàn toàn đúng theo sequence runtime nhưng sai yêu cầu planning muốn 30.000. Cách xử lý có thể là bổ sung planned price đúng ngày, hoặc thay strategy sau khi yêu cầu được chốt. Không mặc định đổi sequence là cách duy nhất.

### 19.5. Chỉ sửa lớp có nguyên nhân

| Nguyên nhân đã xác định | Hướng xử lý phù hợp |
|---|---|
| Planned price thiếu validity | Sửa master data giá theo approval và ngày |
| Plant override dùng sequence khác | Sửa đúng entry cấu hình nếu design yêu cầu |
| BOM quantity sai | Sửa quantity structure theo quy trình engineering/master |
| Activity rate đọc sai period | Kiểm date và rate strategy/version/category |
| Price unit sai | Sửa dữ liệu hoặc conversion tại nguồn phù hợp |
| Account determination sai | Xử lý valuation class/mapping transaction đúng phạm vi |
| Actual close còn lỗi | Sửa nguyên nhân close và xử lý lại theo run state |
| Hai báo cáo khác scope hợp lý | Ghi bridge và định nghĩa, không sửa dữ liệu |

Một thay đổi phải có expected result cụ thể. “Cho giá bằng nhau” không phải tiêu chí tốt khi hai giá có mục đích khác nhau.

## 20. Những nhầm lẫn thường gặp

### 20.1. “S không phản ánh actual nên sai”

S tạo baseline, còn chênh lệch vẫn có thể được ghi nhận ở price difference và được xử lý theo quy trình. Sai hay đúng phụ thuộc design và reconciliation, không chỉ vì stock price khác invoice.

Trong ví dụ A, S giải thích đủ 2.250.000 qua stock 1.200.000, consumption 800.000 và differences 250.000. Bỏ qua differences mới làm phân tích thiếu.

### 20.2. “V chính là actual cuối kỳ”

V là moving average trong transaction-based setting. Thời điểm receipt, issue và invoice ảnh hưởng stock còn lại. Nó không tự là PUP của Actual Costing.

Ví dụ A cho V 11.416,666..., ví dụ C cho PUP 11.250. Hai số cùng tổng nguồn value nhưng phân bổ khác theo cơ chế.

### 20.3. “Material Ledger active tức đã có Actual Costing”

Material Ledger và Actual Costing phải được phân biệt. Cần activation, material settings, transactions và close. Một flag không thay run result.

### 20.4. “Đặt price determination 3 là đủ”

Price determination 3 không thay các điều kiện kích hoạt và vận hành. Thay control có thể có constraints theo dữ liệu và kỳ. Không dùng nó như công tắc sửa một báo cáo actual.

### 20.5. “Valuation variant đổi thì stock price đổi ngay”

Valuation variant thay cách cost estimate tìm nguồn giá. Current stock valuation price chỉ đổi khi có quy trình update hoặc giao dịch phù hợp. Một simulation không tự tác động kho.

### 20.6. “Valuation class chọn planned price”

Valuation class tham gia account determination, không phải sequence nguồn giá material costing. Tên cùng có “valuation” không làm chúng cùng chức năng.

### 20.7. “Không lỗi là đúng nguồn”

Fallback có thể cho cost estimate thành công bằng standard hoặc PIR, trong khi planned price thiếu. Kiểm actual selected strategy và business purpose.

### 20.8. “PUP tính được là mọi consumption đã revalue”

Calculation và closing posting khác nhau. Consumption revaluation còn có scope và account assignment logic. Cần readback journal, không chỉ một trường price.

### 20.9. “Actual cost order/output luôn là actual inventory price”

Order có thể thiếu invoice, actual activity revaluation, overhead, settlement hoặc có WIP. Actual Costing còn tổng hợp material-level differences theo kỳ và nhiều cấp. Không dùng một phép chia thay quy trình.

### 20.10. “Hai giá khác vì hệ thống làm tròn sai”

Kiểm total values, quantities, price units và display precision trước. Nếu chênh hàng trăm nghìn do source 28.000 so 30.000, rounding không phải nguyên nhân. Nếu chỉ vài đồng sau nhân giá hiển thị, dùng giá trị chính xác và tolerance được xác định.

## 21. Kế hoạch kiểm thử theo từng lớp

### 21.1. Kiểm S/2

Dùng bản sao ví dụ A. Đọc standard price trước/sau GR và invoice, journal stock, GR/IR, price difference, consumption và ending quantity. Expected standard vẫn 10.000; differences 250.000.

Không đổi current price trong lúc test rồi so với baseline cũ. Nếu cần price-change scenario, tạo case riêng và ghi timestamp.

### 21.2. Kiểm V/2 đủ coverage

Dùng nhánh V ví dụ A. Expected MAP sau GR 11.000, consumption 880.000, stock sau invoice 1.370.000 và MAP cuối xấp xỉ 11.416,666....

Kiểm price hiển thị cùng price unit. Không ghi actual từ số tính trên giấy; phải đọc quantity/value và documents của môi trường test.

### 21.3. Kiểm V/2 thiếu coverage

Dùng bản sao ví dụ B. Expected stock adjustment 25.000, price difference 25.000, ending value 575.000 và MAP 11.500 dưới assumptions đã cho.

Giữ log và journal để chứng minh phần không coverage không bị bỏ. Nếu environment có rule khác do account assignment hoặc conditions, ghi đúng nguyên nhân và không ép actual theo mẫu bằng sửa tay.

### 21.4. Kiểm S/3 và Actual Costing

Trong môi trường đã được thiết kế cho case này, kiểm activation, price determination, price control và kỳ. Chạy quy trình close bằng chức năng được giao.

Expected của ví dụ C là PUP 11.250 và revaluation 150.000 stock/100.000 consumption khi scope revaluation đã chọn. Ghi calculation result, logs, postings và reconciliation. Nếu chỉ thử calculation, kết luận giới hạn ở calculation.

### 21.5. Kiểm strategy sequence

Với ví dụ D:

- Planned price hợp lệ: expected 13.950.000.
- Standard-first variant: expected 13.510.000.
- Planned thiếu và fallback PIR: expected 14.390.000.
- Plant-specific override: chứng minh entry đúng được dùng.
- Nguồn không tìm được: exception phải rõ, không giá 0 ngầm.
- Date/unit/currency: dùng case có khác biệt đủ để nhận ra source.

Không chỉ test khi mọi nguồn có cùng giá. Khi planned, PIR và standard đều 30.000, total không chứng minh strategy nào đã thắng.

### 21.6. Kiểm tác động update

Mark/release nếu nằm trong scope được phép. Giữ future/current price, status, price-change document và tác động existing stock. Tách test này khỏi simulation valuation.

Nếu chưa được giao update, báo kết quả cost estimate cùng impact analysis. Không cần tạo posting để làm tài liệu review có vẻ đầy đủ.

### 21.7. Ma trận tối thiểu

| Case | Expected trọng tâm |
|---|---|
| S/2 GR và invoice | Standard ổn định, differences được giải thích |
| V/2 đủ coverage | Stock và MAP thay đúng, consumption theo thời điểm |
| V/2 thiếu coverage | Có phần difference ngoài stock theo assumptions |
| S/3 calculation | PUP đúng scope, không suy posting |
| Close/revaluation | Documents và ending values khớp |
| Planned-first | Chọn planned 30.000, COGM 13.950.000 |
| Standard-first | Chọn 28.000, COGM 13.510.000 |
| Fallback PIR | Chọn 32.000, COGM 14.390.000 |
| Date/unit | Nguồn và conversions đúng |
| Price update | Future/current/status và impact được kiểm riêng |
| Account determination | Accounts đúng, không nhầm với strategy |
| Parallel context | Cùng ledger/currency/view khi reconcile |

## 22. Hồ sơ bằng chứng và kết luận

### 22.1. Evidence tối thiểu

| Nhóm bằng chứng | Nội dung |
|---|---|
| Context | System/release, material, plant/valuation area, company, valuation type |
| Material controls | Price control, price determination, price unit, currency, period |
| Master prices | Standard, MAP, planned prices, validity và source references |
| Transactions | GR, GI, invoice, reversals, amounts và dates |
| Accounting | Inventory, GR/IR, differences, consumption và payable |
| Costing | Variant, valuation variant, dates, lot size, selected strategy |
| Activity/overhead | Source rates, period/version/category, base và rate |
| Actual Costing | Activation/scope, run, status, errors, PUP và postings |
| Price update | Mark/release state, price-change reference nếu thực hiện |
| Reconciliation | Quantity bridge, value bridge, unit/currency và scope |
| Giới hạn | Chưa close, chưa post hoặc chưa kiểm downstream nào |

Không lưu screenshots thiếu header hoặc không biết time/period. Không điền expected vào cột actual. Nếu một source được chứng minh bằng document ID, giữ reference thay vì chỉ description.

### 22.2. Mẫu kết luận có giới hạn rõ

Sau khi có actual evidence, một kết luận có thể viết:

> Đã xác minh RM-VAL trong scope được ghi. Nhánh S/2 giữ standard 10.000, ending stock 1.200.000 và differences 250.000. Nhánh V/2 đủ coverage cho ending value 1.370.000 và consumption 880.000; các differences của invoice đã được giải thích theo stock coverage. Nhánh Actual Costing riêng tính PUP 11.250 và các revaluation postings đã được đối chiếu theo run. Costing FG-VAL dùng planned-first variant cho COGM 13.950.000; selected strategy và plant override đã được đọc lại. Phần price update được báo theo trạng thái thực hiện riêng.

Đây là mẫu kết luận theo expected của bài học, không phải báo cáo một hệ thống thật đã được thao tác khi đọc bài. Nếu chỉ có thiết kế, viết “expected”, không viết “đã xác minh”.

### 22.3. Đánh giá nguyên nhân và hành động

Một báo cáo sai lệch nên có:

- Hai số nào đang khác và định nghĩa của từng số.
- Cùng hay khác scope.
- Nguồn chênh theo quantity, price, date, currency hoặc allocation.
- Lớp nguyên nhân: master, configuration, transaction, close hay report.
- Cách xử lý và owner.
- Expected sau xử lý.
- Bằng chứng actual sau xử lý hoặc trạng thái còn chờ.

Nếu hai số khác hợp lý, hành động có thể là sửa định nghĩa report và thêm bridge. Không cần thay accounting data để báo cáo “bằng nhau”.

## 23. Bài tập thực hành

Tự giải trước khi xem mục 24. Mỗi nhánh độc lập, bỏ qua mọi khoản không được nêu.

### Bài 1 — Gọi đúng tên

Đánh dấu đúng hoặc sai và giải thích:

1. Giá invoice gần nhất luôn bằng MAP.
2. Standard cost estimate được lưu là current standard price ngay.
3. S/3 có thể dùng standard cho postings trong kỳ và tính PUP cuối kỳ nếu Actual Costing được thiết lập đúng.
4. Material Ledger active chứng minh mọi vật tư đã close actual.
5. Valuation variant chọn nguồn giá costing; valuation class liên quan account determination.
6. Actual order cost/output luôn bằng PUP.
7. Full value reconciliation phải xem cả inventory, consumption và differences khi có.
8. PUP calculation chứng minh consumption revaluation đã post.

### Bài 2 — Nhánh S

Dùng ví dụ A: đầu 100 EA/1.000.000, GR 100 EA giá PO 12.000, xuất 80 EA, invoice 12.500 cho 100 EA. Standard price 10.000.

Tính ending quantity/value, consumption và price differences. Viết bridge giải thích tổng giá trị 2.250.000.

### Bài 3 — Nhánh V đủ coverage

Dùng cùng dữ kiện ví dụ A với V/2. Tính MAP sau GR, consumption trước invoice, inventory sau invoice và MAP cuối. Vì sao MAP cuối không bằng 12.500?

### Bài 4 — Nhánh V thiếu coverage

Dùng ví dụ B, xuất 150 EA trước invoice. Tính phần invoice difference vào stock và price difference, ending value, MAP và value bridge.

Có được kết luận hệ thống V sai chỉ vì có price difference không?

### Bài 5 — Actual Costing đơn giản

Dùng ví dụ C: cumulative quantity 200 EA, actual value đủ điều kiện 2.250.000, standard 10.000, consumed 80, ending 120. Tính PUP, stock revaluation và consumption revaluation theo assumptions.

Nếu run mới calculated và chưa post closing entry, có được báo ending inventory đã revalue thành 1.350.000 không?

### Bài 6 — Nguồn valuation

Dùng ví dụ D. Tính COGM nếu:
- Planned 30.000 được chọn.
- Standard 28.000 được chọn.
- Planned thiếu, PIR 32.000 được chọn.

Giải thích phần chênh material và material overhead. Nếu system chạy không lỗi nhưng planned price thiếu, cần báo điều gì?

### Bài 7 — Dates và activities

Giữ planned 30.000, quantity material tăng 200 lên 220 KG. Tính COGM mới theo assumptions D. Nếu quantity giữ 200 nhưng labor rate tăng 80.000 lên 90.000/H, OH sản xuất vẫn 5% labor + machine, COGM mới là bao nhiêu?

Hai sai lệch này nên kiểm valuation class trước không?

### Bài 8 — Price update

FG-VAL S price hiện 130.000, tồn 50 EA, future cost estimate 139.500. Tính stock value delta nếu release đúng kỳ theo quy trình.

Phân biệt saved, marked, released. Có cần release chỉ để xem selected strategy không?

### Bài 9 — Điều tra báo cáo

Một report ghi actual 11.250, report khác ghi MAP 11.416,67. Liệt kê dữ kiện cần lấy trước khi kết luận. Nếu cùng các assumptions A/C, hai số khác có hợp lý không? Có nên đổi valuation variant để ép bằng nhau không?

## 24. Đáp án và cách tự kiểm

### Bài 1

| Câu | Đáp án | Giải thích |
|---|---|---|
| 1 | Sai | MAP còn phụ thuộc tồn cũ, receipts, issues và thời điểm invoice. |
| 2 | Sai | Saved result chưa phải current price; cần update theo quy trình. |
| 3 | Đúng | Đây là cách vận hành được mô tả khi đáp ứng các conditions của Actual Costing. |
| 4 | Sai | ML hiện diện không thay activation/scope/run của Actual Costing. |
| 5 | Đúng | Hai cấu hình trả lời hai câu hỏi khác nhau. |
| 6 | Sai | Order cost có thể thiếu phạm vi, WIP/settlement hoặc khác material-level close. |
| 7 | Đúng | Một phần value có thể ở differences thay vì inventory. |
| 8 | Sai | Calculation và posting/revaluation cần bằng chứng riêng. |

### Bài 2

~~~text
Ending quantity = 100 + 100 − 80 = 120 EA
Stock value = 120 × 10.000 = 1.200.000
Consumption = 80 × 10.000 = 800.000

GR difference = 100 × (12.000 − 10.000) = 200.000
Invoice difference = 100 × (12.500 − 12.000) = 50.000
Total differences = 250.000

Bridge = 1.200.000 stock + 800.000 consumption + 250.000 differences
       = 2.250.000
~~~

Standard không tự đổi theo GR/invoice trong nhánh. Tổng nguồn value là 1.000.000 beginning plus 1.250.000 invoice.

### Bài 3

~~~text
MAP sau GR = (1.000.000 + 1.200.000) ÷ 200 = 11.000
Consumption = 80 × 11.000 = 880.000
Stock trước invoice = 120 × 11.000 = 1.320.000
Stock sau invoice = 1.320.000 + 50.000 = 1.370.000
MAP cuối = 1.370.000 ÷ 120 = 11.416,666...
~~~

MAP cuối không bằng invoice 12.500 vì còn giá trị tồn đầu và trình tự posting. GI đã xảy ra trước invoice. Bridge 1.370.000 + 880.000 = 2.250.000.

### Bài 4

~~~text
Consumption = 150 × 11.000 = 1.650.000
Stock trước invoice = 50 × 11.000 = 550.000
Difference/EA = 500

Stock adjustment = 50 × 500 = 25.000
Price difference = 50 × 500 = 25.000
Ending value = 575.000
MAP = 575.000 ÷ 50 = 11.500

Bridge = 1.650.000 + 575.000 + 25.000 = 2.250.000
~~~

Không kết luận V sai vì có price difference. Thiếu stock coverage có thể tạo kết quả đó. Trong case thật phải đọc transaction/account assignment và conditions, không áp máy móc tỷ lệ của ví dụ.

### Bài 5

~~~text
PUP = 2.250.000 ÷ 200 = 11.250
Difference/EA = 1.250

Stock revaluation = 120 × 1.250 = 150.000
Consumption revaluation = 80 × 1.250 = 100.000

Stock actual = 1.200.000 + 150.000 = 1.350.000
Consumption actual = 800.000 + 100.000 = 900.000
~~~

Nếu chỉ calculated, chỉ được báo giá và revaluation amounts đã tính trong scope. Chưa được báo journal/ending inventory đã post revaluation. Cần closing entry và readback accounting evidence.

### Bài 6

| Nguồn material | Material | Material OH | COGM lot |
|---|---:|---:|---:|
| Planned 30.000 | 6.000.000 | 600.000 | 13.950.000 |
| Standard 28.000 | 5.600.000 | 560.000 | 13.510.000 |
| PIR 32.000 | 6.400.000 | 640.000 | 14.390.000 |

Labor 4.000.000, machine 3.000.000 và production OH 350.000 giữ nguyên. Chênh 2.000/KG × 200 KG là 400.000 material, cộng 40.000 material OH.

Nếu planned thiếu và fallback PIR, phải ghi selected source và đánh giá với yêu cầu planning. Technical success không chứng minh intended source đã đúng.

### Bài 7

Quantity 220 KG:

~~~text
Material = 220 × 30.000 = 6.600.000
Material OH = 660.000
COGM = 6.600.000 + 660.000 + 4.000.000 + 3.000.000 + 350.000
     = 14.610.000
~~~

Chỉ tăng labor rate, quantity material giữ 200:

~~~text
Labor mới = 50 × 90.000 = 4.500.000
Production OH mới = (4.500.000 + 3.000.000) × 5% = 375.000

COGM = 6.000.000 + 600.000 + 4.500.000 + 3.000.000 + 375.000
     = 14.475.000
~~~

Trường hợp đầu kiểm quantity structure; trường hợp sau kiểm activity rate strategy/source/date. Valuation class không phải nơi lựa chọn quantities hoặc activity rate.

### Bài 8

~~~text
Giá trị trước = 50 × 130.000 = 6.500.000
Giá trị sau = 50 × 139.500 = 6.975.000
Delta = 475.000 VND
~~~

Saved: kết quả costing được lưu. Marked: future price được cập nhật theo chức năng và conditions. Released: kết quả được đưa vào current standard theo quy trình, có thể tác động inventory và tạo documents.

Không release chỉ để xem selected strategy. Có thể kiểm cost estimate, itemization và source evidence trước price update.

### Bài 9

Cần lấy material, plant/valuation area, valuation type, price field definition, period/date, run/status, quantities/value, currency, price unit, ledger/valuation view và document references.

Với assumptions A/C, khác nhau hợp lý vì MAP là trạng thái sau trình tự giao dịch, PUP là bình quân kỳ trong nhánh Actual Costing. Không đổi valuation variant để ép hai số bằng nhau. Nếu report gọi cả hai là “actual” mà không định nghĩa, sửa nhãn và bổ sung bridge.

## 25. Những câu hỏi cần trả lời trước khi kết luận

Trước khi xác nhận một giá hoặc một cấu hình valuation, hãy trả lời:

- Đang nói standard price, MAP, invoice price, order actual cost hay PUP?
- Đang đọc current, future hay previous period?
- Context material/plant/valuation type/currency/ledger đã đồng nhất chưa?
- Price control và price determination được phân biệt chưa?
- Selected price source trong cost estimate đã có evidence chưa?
- Có plant override, date, unit hoặc currency conversion ảnh hưởng không?
- Quantity và value bridge đã bao phủ consumption cùng differences chưa?
- Actual calculation và accounting posting đã được kết luận riêng chưa?
- Price update đã được thực hiện hay mới có cost estimate?
- Sai lệch cần sửa dữ liệu, cấu hình, quy trình close hay chỉ cần giải thích khác scope?

Một phép đối chiếu tốt không buộc mọi số giá bằng nhau. Nó làm rõ vai trò của từng giá, chứng minh đường đi của quantity/value và chỉ sửa đúng lớp có nguyên nhân.
