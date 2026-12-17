# Thiết lập dung sai giá, số lượng và các điều kiện kiểm tra hóa đơn

## 1. Dung sai cần phản ánh chính sách xử lý chênh lệch

Một invoice cao hơn PO1% có thể chỉ chênh vài nghìn đồng hoặc hàng triệu đồng. Invoice quantity cao hơn lượng đã nhận1 EA cũng có ý nghĩa khác nhau giữa một vật tư giá thấp và một thiết bị giá trị lớn.

SAP Logistics Invoice Verification dùng tolerance checks để nhận diện chênh lệch theo loại nghiệp vụ và scope cấu hình. Mục tiêu của SAP Functional là chuyển chính sách thành settings có thể kiểm chứng, không chỉ nhập một tỷ lệ rồi xem invoice có post được hay không.

SAP mô tả dung sai theo company code và tolerance key; các nhóm gồm quantity, price, order-price quantity và date variances. Nguồn: [SAP Learning – Posting Invoices with Variances](https://learning.sap.com/courses/exploring-foundations-of-logistics-invoice-verification-in-sap-s-4hana-cloud-private-edition/posting-invoices-with-variances).

### 1.1. Mục tiêu học tập

Sau bài, người học cần có thể:

- Phân biệt variance, tolerance, message, posting status và payment block.
- Định nghĩa basis cho price/quantity checks.
- Thiết kế upper/lower absolute/percentage limits và check flags.
- Chọn đúng PP, DQ, DW, BD và các checks liên quan.
- Không nhầm BD balance handling với item price tolerance.
- Kiểm chứng boundary, combined reasons và invoice release.
- Đọc điều kiện PO/GR, duplicate check, tax/period/accounting trước khi kết luận.
- Ghi cấu hình và observed evidence đủ để review.

### 1.2. Phạm vi

Bài tập trung PO-based Logistics Invoice Verification trong SAP S/4HANA và các cơ chế nền được tài liệu SAP mô tả. GR-based IV, service/limit items, subsequent adjustments và integration được nêu như các nhánh cần xác nhận riêng.

Tên configuration activity, app, transaction, keys và message behavior phụ thuộc edition/release. Ví dụ GUI dùng OMR6 không phải hướng dẫn truy cập bắt buộc cho Public Edition.

Các company code, ngưỡng tiền, tỷ lệ, PO, quantity, giá và invoice trong ca là giả định học tập. Chúng không phải mức SAP khuyến nghị cho production. Không có cấu hình hoặc posting trên hệ thật trong bài.

## 2. Phân biệt bốn kết quả thường bị gọi chung là “invoice lỗi”

### 2.1. Chênh lệch không luôn làm dừng posting

| Kết quả | Ý nghĩa cần kiểm |
|---|---|
| Within tolerance | Check đó không tạo block theo scope; vẫn có checks khác |
| Message/warning | Cần đọc severity và loại check, chưa suy status cuối |
| Posted + blocked for payment | Invoice đã ghi sổ nhưng chặn thanh toán |
| Không thể post | Có error/precondition/balance control chưa đạt |
| Parked/held | Chưa phải posted invoice; cần tiếp tục đúng document |
| Released for payment | Block liên quan đã được xử lý; chưa chứng minh paid |

Trong các item variance checks được SAP mô tả, vượt upper tolerance có thể cho post rồi payment-block invoice; vượt lower tolerance có thể chỉ tạo message mà không payment block. Không áp cách phản ứng đó cho mọi key như BD/VP. Nguồn: [SAP Learning – Entering Invoices with Variances](https://learning.sap.com/courses/invoice-verification-in-sap-s-4hana/entering-invoices-with-variances-1).

### 2.2. Một item có thể làm cả invoice bị payment block

Payment được thực hiện cho invoice payable, nên một item có blocking reason có thể làm toàn invoice bị block. Không kết luận item khác được trả độc lập chỉ vì nó không có variance.

SAP mô tả blocking indicator ở supplier line của accounting document và việc release invoice trong quy trình LIV. Nguồn: [SAP Help – Invoice Release](https://help.sap.com/docs/SUPPORT_CONTENT/spmm/3362167830.html).

Bộ evidence cần đọc:

- Invoice header/status.
- Item-level blocking reasons.
- Accounting document/payment block.
- Các manual/workflow blocks khác.
- Release result sau xử lý.

### 2.3. Posted không đồng nghĩa paid

Invoice có thể đã tạo liability và vẫn blocked. Sau release, invoice còn cần đi qua payment process với điều kiện thanh toán/các controls FI.

Không tạo invoice mới để thay một posted blocked invoice đang chờ giải quyết. Cũng không tính parked invoice vào net posted IR quantity.

### 2.4. Dung sai không sửa sự kiện nghiệp vụ

Nếu invoice quantity81 nhưng net GR80, tolerance có thể chấp nhận một chênh lệch nhỏ theo policy. Nó không tạo thêm GR1 EA hoặc chứng minh đã nhận81.

Nếu invoice price cao hơn PO nhưng được chấp nhận trong tolerance, actual invoice value vẫn theo nghiệp vụ đã nhập; không tự biến về PO price.

Dung sai là quyết định xử lý chênh lệch, không phải phép tự động sửa quantity, giá hợp đồng hoặc bằng chứng nhận hàng.

## 3. Chuyển yêu cầu thành thiết kế có thể cấu hình

### 3.1. Những câu hỏi cần chốt

| Nội dung | Câu hỏi |
|---|---|
| Scope | Company code nào, business process/item category nào? |
| Giá | Net goods price hay gross/tax/delivery costs? |
| Quantity | PO-based hay GR-based, net GR/IR hiện tại là gì? |
| Đơn vị | Order UoM, order price unit và conversion? |
| Limits | Upper/lower, amount/percentage, check bật hay tắt? |
| Currency | Basis currency và conversion được hệ dùng? |
| Kết quả | Chỉ message, payment block hay hard error theo check? |
| Ngoại lệ | Estimated price, no-GR, services, limit items, credits? |
| Release | Ai xử lý, evidence nào làm reason không còn valid? |
| Kênh | Online app, EDI, API, background process? |

Không dùng yêu cầu “cho lệch2%” mà thiếu basis và absolute cap.

### 3.2. Upper và lower khác nhau

Upper thường liên quan invoice cao hơn basis; lower liên quan thấp hơn basis, nhưng công thức/direction phải đọc theo key.

Ví dụ price:

- Invoice unit price cao hơn PO → positive price variance.
- Invoice unit price thấp hơn PO → negative price variance.
- Một invoice có giá thấp hơn không tự loại mọi risk: quantity có thể quá cao hoặc reference sai.

Không mirror settings upper/lower một cách máy móc nếu policy xử lý hai chiều khác nhau.

### 3.3. Amount và percentage bảo vệ hai chiều

Ví dụ thiết kế upper:

- Percentage cap giúp kiểm invoice nhỏ nhưng tỷ lệ tăng lớn.
- Absolute cap giúp kiểm invoice lớn dù tỷ lệ tăng nhỏ.

SAP mô tả khi cả absolute và percentage limits được checked, vượt một limit liên quan có thể tạo phản ứng theo check; không cần đợi vượt đồng thời cả hai. Nguồn: [SAP Help – Setting Tolerances](https://help.sap.com/docs/SAP_S4HANA_CLOUD/af9ef57f504840d2b81be8667206d485/8770b6531de6b64ce10000000a174cb4.html).

Không diễn giải “100.000 và2%” thành phải vượt100.000 **và** vượt2% mới block trong mô hình này.

### 3.4. Check limit, zero và Do not check

Ba trạng thái cần phân biệt:

| Setting | Ý nghĩa cần hiểu |
|---|---|
| Check limit với giá trị dương | So với ngưỡng được duy trì |
| Check limit với0 | Zero tolerance cho chiều/key tương ứng trong phạm vi hỗ trợ |
| Do not check | Không thực hiện limit check đó |

SAP nêu setting upper zero cùng Check limit để chặn mọi variance theo chiều kiểm được mô tả; Do not check không có nghĩa zero tolerance. Nguồn: [SAP Help – Setting Tolerances](https://help.sap.com/docs/SAP_S4HANA_CLOUD/af9ef57f504840d2b81be8667206d485/8770b6531de6b64ce10000000a174cb4.html).

Không suy một row/key chưa duy trì luôn giống Do not check. DW có hành vi mặc định cần được kiểm riêng.

### 3.5. Tolerance LIV khác tolerance FI clearing

Dung sai item invoice verification khác:

- User authorization/tolerance groups.
- Supplier-specific total-difference handling.
- FI clearing/payment differences.
- Purchasing over/underdelivery tolerances.
- Budget availability tolerance.
- Workflow approval thresholds.

Cùng gọi “tolerance” không nghĩa dùng cùng table, basis hoặc phản ứng.

Một PO cho overdelivery không tự cấu hình invoice quantity tolerance. Một FI small difference allowance khi clearing cũng không tự thay BD/PP trong LIV.

## 4. Chuẩn bị và duy trì cấu hình

### 4.1. Inventory cấu hình hiện có

Trước khi thay, lưu:

- System/edition/release và landscape.
- Company code và currency context.
- Tolerance keys/check flags/limits hiện tại.
- Item amount check activation/scope nếu dùng.
- Supplier-specific tolerance assignment.
- Message attributes liên quan.
- Duplicate-check settings.
- PO controls và workflow/payment block mechanisms.
- Interfaces/background settings có thể khác online flow.

Không chỉ chụp một dòng PP rồi coi đã đủ cấu hình invoice verification.

### 4.2. Điểm cấu hình theo môi trường

Trong SAP S/4HANA/Private hoặc ERP, đường dẫn thường được tài liệu nêu là Materials Management → Logistics Invoice Verification → Invoice Block → Set Tolerance Limits, transaction OMR6. Nguồn: [SAP Learning – Entering Invoices with Variances](https://learning.sap.com/courses/invoice-verification-in-sap-s-4hana/entering-invoices-with-variances-1).

Với Public Edition, dùng configuration environment và activity có trong release; tài liệu học SAP nêu Set Tolerance Limits, SSCUI101947 trong phạm vi được mô tả. Nguồn: [SAP Learning – Using Business AI for Sourcing and Procurement](https://learning.sap.com/courses/leveraging-artificial-intelligence-in-sourcing-and-procurement/using-business-ai-for-sourcing-and-procurement_da908832-d9bd-4965-925a-cf82215ee86d).

Activity ID là điểm tra cứu; cần xác nhận availability và scope thực tế, không dùng tên một app để suy mọi release có cùng UI.

### 4.3. Mẫu cấu hình review

| Company code | Key | Lower abs/check | Lower %/check | Upper abs/check | Upper %/check | Basis/result |
|---|---|---|---|---|---|---|
| Theo scope | PP/DQ… | Giá trị/trạng thái | Giá trị/trạng thái | Giá trị/trạng thái | Giá trị/trạng thái | Theo key |

Không phải key nào cũng có đủ bốn limits. Chỉ điền options thực sự được hỗ trợ.

Ghi rõ “không áp dụng”, “Do not check” và “Check0” thay vì để ô trống khó phân biệt.

### 4.4. Thứ tự thiết lập và kiểm chứng

1. Chốt policy và acceptance criteria.
2. Xác định key/basis phù hợp.
3. Duy trì limits/check flags đúng company code trong môi trường được giao.
4. Kiểm activation/dependencies/message behavior.
5. Lưu cấu hình và version/transport theo landscape.
6. Readback settings.
7. Chạy cases dưới/bằng/trên ngưỡng.
8. Mở invoice/FI/blocking reasons để xác nhận observed.
9. Kiểm release/correction và regression các nhánh liên quan.

Không tăng tolerance chỉ để một invoice đang bị chặn đi qua mà chưa chứng minh policy cần thay.

### 4.5. Kết quả mong đợi phải theo từng check

Không ghi một expected duy nhất là “post thành công”. Mỗi test cần:

- Giá trị variance và basis.
- Limits nào được checked.
- Limit nào bị vượt.
- Message/severity expected.
- Posted/parked/error expected.
- Payment block/reasons expected.
- Accounting/reference updates expected.
- Release behavior khi nguyên nhân được giải quyết.


## 5. Dung sai giá PP

### 5.1. Xác định basis

Trong standard case không estimated price, không tax/delivery costs và cùng UoM/currency:

> Expected item amount = Invoice quantity × PO net unit price đã chuẩn hóa.

> Price variance amount = Invoice item net amount − Expected item amount.

> Price variance % = Variance amount / Expected item amount ×100, khi basis khác0.

Price variance so invoice price với net order price; quantity variance là phép kiểm riêng. Nguồn: [SAP Help – Variance in an Invoice Item](https://help.sap.com/docs/SAP_ERP/98eed63ea3a544af84eb972dc68b0e84/7b70b6531de6b64ce10000000a174cb4.html).

Không dùng PO ordered total làm mẫu số cho price variance của một invoice item chỉ invoiced một phần quantity.

Nếu có price unit, order price quantity, conditions, delivery costs hoặc subsequent debit/credit, xác nhận basis theo document/key documentation; không áp công thức giản lược ngoài scope.

### 5.2. Cấu hình minh họa PP

Company code giả định L120, cùng VND:

| Limit | Setting |
|---|---|
| Upper absolute | Check100.000 VND |
| Upper percentage | Check2% |
| Lower absolute | Check50.000 VND |
| Lower percentage | Check1% |

Các tests dưới độc lập, reset cùng baseline; không post lần lượt lên một PO khiến history thay đổi.

Giả định mọi checks khác đạt, balance0 và không manual/workflow/quality block.

### 5.3. Một limit vượt đã có ý nghĩa

| Test | Invoice quantity | PO price | Invoice price | Variance amount | Variance % | Expected riêng PP |
|---|---:|---:|---:|---:|---:|---|
| P1 | 20 EA | 100.000 | 102.000 | +40.000 | +2% | Bằng% limit, chưa vượt |
| P2 | 20 EA | 100.000 | 102.001 | +40.020 | +2,001% | Vượt% dù amount dưới100.000 |
| P3 | 100 EA | 100.000 | 101.500 | +150.000 | +1,5% | Vượt amount dù% dưới2 |
| P4 | 10 EA | 100.000 | 103.000 | +30.000 | +3% | Vượt% |
| P5 | 20 EA | 100.000 | 100.000 | 0 | 0% | Không price variance |

Theo cơ chế upper PP của ca, P2/P3/P4 có price blocking reason khi post nếu các điều kiện cho posting được đáp ứng. P1/P5 không có PP block, nhưng vẫn phải kiểm reasons khác.

Ví dụ P3 cho thấy2% không đủ làm policy kiểm invoice lớn nếu không có amount cap.

### 5.4. Lower limit không phải upper limit âm

Ví dụ độc lập:

| Test | Quantity | PO price | Invoice price | Variance | Expected riêng PP |
|---|---:|---:|---:|---:|---|
| PL1 | 50 | 100.000 | 99.000 | −50.000, −1% | Đúng bằng hai lower limits |
| PL2 | 50 | 100.000 | 98.999 | −50.050, −1,001% | Vượt lower limit |
| PL3 | 20 | 100.000 | 98.500 | −30.000, −1,5% | Vượt lower% dù amount nhỏ |

Trong standard item-variance behavior được mô tả, lower breach tạo message nhưng không tự tạo payment block như upper. Nếu cần hard-stop hoặc quy trình khác, phải khảo sát message/configuration và requirement, không suy bằng cách đổi dấu.

Không bỏ kiểm invoice thấp hơn chỉ vì doanh nghiệp “được lợi”. Có thể sai UoM, thiếu items hoặc supplier sẽ gửi subsequent debit sau đó.

### 5.5. Estimated price dùng nhánh riêng

Nếu PO price được đánh dấu estimated, tolerance PS có thể là check thích hợp theo scope SAP. Cần đưa flag này vào data set.

Không set estimated price chỉ để tránh PP block. Phải biết Purchasing có thật sự dùng estimated-price process và ai chịu trách nhiệm xác nhận giá cuối.

## 6. Dung sai số lượng DQ và trường hợp chưa có GR

### 6.1. Xác định quantity còn được kỳ vọng invoice

Standard PO item có GR expected và đã có GR:

> Expected quantity trước invoice hiện tại = Net delivered quantity − Net quantity đã invoiced trước đó theo scope.

Net delivered cần tính receipt, return/reversal đúng reference. Net invoiced cần đọc invoice/cancellation/credit theo loại nghiệp vụ.

Không dùng ordered quantity thay expected received quantity khi quy trình đang đối chiếu phần đã nhận. Ngược lại, item không GR expected cần basis theo controls của nó.

### 6.2. DQ dùng quantity gap và price basis

Trong ca giản lược:

> Excess quantity = Current invoice quantity − Expected quantity.

> Quantity-variance amount = Excess quantity × PO net unit price đã chuẩn hóa.

Nếu percentage check áp dụng và expected quantity dương:

> Quantity variance % = Excess quantity / Expected quantity ×100.

DQ amount check vì vậy không chỉ là “được dư mấy EA” cố định. Cùng amount cap, item giá cao cho phép ít quantity variance hơn. SAP mô tả quantity variance dựa trên open invoicing quantity và giá trị chênh lệch; percentage check tách khỏi order price. Nguồn: [SAP Learning – Entering Invoices with Variances](https://learning.sap.com/courses/invoice-verification-in-sap-s-4hana/entering-invoices-with-variances-1).

Nếu expected0/âm, special item hoặc complex history, không chia tùy ý để tạo phần trăm. Đọc actual check logic của key/release và chứng từ gốc.

### 6.3. Cấu hình và dữ liệu minh họa DQ

Company code L120:

| Limit | Setting |
|---|---|
| Upper absolute | Check200.000 VND |
| Upper percentage | Check5% |
| Lower absolute/% | Do not check trong ca để chấp nhận partial invoicing |

Baseline độc lập:

- PO stock item200 EA ×100.000 VND.
- GR expected, đã net GR80 EA.
- Net posted IR trước test50 EA.
- PO-based IV, không GR-based IV trong ca này.
- Expected quantity30 EA.
- Không parked/held/return/cancellation ngoài dữ kiện.
- Invoice price bằng PO price để cô lập DQ.

### 6.4. Các kết quả expected

| Current invoice qty | Excess | Variance amount | Variance % | Expected riêng DQ |
|---:|---:|---:|---:|---|
| 30 | 0 | 0 | 0% | Không DQ block |
| 31 | 1 | 100.000 | 3,333…% | Trong hai upper limits |
| 32 | 2 | 200.000 | 6,666…% | Vượt% |
| 33 | 3 | 300.000 | 10% | Vượt cả hai |
| 20 | −10 | −1.000.000 | −33,333…% | Lower checks tắt trong ca, không DQ block theo chiều ấy |

Test31 trong tolerance không tạo thêm GR1. Sau posting, net IR có thể81 trong khi GR80; chênh quantity/GRIR còn cần được theo dõi theo nghiệp vụ.

Test20 là invoice từng phần, không có nghĩa supplier được miễn gửi invoice cho10 còn lại. Final invoice/completion decisions là vấn đề khác.

### 6.5. DQ absolute cap và percentage cap cần cô lập

Một test khác có expected100 EA, price100.000 và current invoice103:

- Excess3 EA.
- Amount300.000 >200.000.
- Percentage3% ≤5%.

Expected DQ block do absolute limit.

Để kiểm đúng bằng5%, có thể dùng data set expected20 EA, invoice21 EA: excess1, percentage5%, amount100.000. Theo ca limits, chưa vượt upper. Chọn test data không cần quantity phân số nếu material không phù hợp.

### 6.6. DW: GR quantity bằng0

Nếu GR được định nghĩa nhưng chưa post receipt, DW kiểm quantity variance theo nhánh no-GR; basis amount có thể dùng net order price và current/cumulative invoiced quantities. SAP cũng nêu missing DW maintenance không tự tương đương Do not check và có thể dẫn tới block trong nhánh này. Nguồn: [SAP Help – Tolerance](https://help.sap.com/docs/SUPPORT_CONTENT/spmm/3362167829.html).

Ví dụ test riêng:

- PO-based IV, GR expected.
- Chưa có GR.
- Chưa invoiced trước.
- Current invoice10 EA ×100.000.
- DW upper absolute Check0.

Expected: invoice có no-GR quantity-block behavior theo DW nếu các controls khác cho phép post. Không dùng DQ test có GR80 để đại diện nhánh DW.

Không chuyển DW sang Do not check chỉ để nhận invoice trước hàng nếu policy không cho phép. Nếu doanh nghiệp có IR-before-GR hợp lệ, thiết kế rõ controls và reconciliation.

### 6.7. GR-based IV là điều kiện trước, không được tolerance thay thế

Với GR-based IV, invoice được gắn với từng receipt/delivery và receipt phải tồn tại trước invoice theo luồng SAP được mô tả. Nguồn: [SAP Help – Goods-Receipt-Based Invoice Verification](https://help.sap.com/docs/SAP_ERP/7de135920d6b44298b1d498e57882cf6/a97eb65334e6b54ce10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=6.18.latest).

Do đó không suy DW Do not check sẽ tạo receipt reference còn thiếu hoặc hợp thức mọi invoice không GR.

Khi có nhiều deliveries, đối chiếu assignment từng receipt. Tổng PO quantity khớp chưa chứng minh mỗi GR được invoiced đúng.

## 7. BD, VP và các checks cần tách riêng

### 7.1. BD xử lý balance nhỏ, không thay PP/DQ

BD liên quan difference giữa debit/credit balance của invoice, không phải allowance chung cho mọi giá sai.

SAP mô tả small difference trong giới hạn có thể tạo một posting line vào expense/revenue account để balance0 khi simulate/post. Nguồn: [SAP Help – Posting Small Differences](https://help.sap.com/docs/SAP_ERP/98eed63ea3a544af84eb972dc68b0e84/3370b6531de6b64ce10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=6.18.latest).

Ví dụ riêng, không vendor-specific tolerance:

| Nội dung | Amount VND |
|---|---:|
| Net item total | 1.000.000 |
| Header amount theo supplier invoice | 1.000.500 |
| Balance cần xử lý | 500 |
| BD upper checked | 1.000 |

Expected có small-difference line500 theo account determination, balance về0; không tự thay unit price của item thành một price khác.

Phải mở simulation/accounting lines để xác nhận line được tạo và direction đúng.

### 7.2. Vượt BD không giống posted+blocked

Trong standard logic SAP được dẫn, vượt BD limit có thể khiến không post được, khác phần lớn upper item-variance blocks. VP cũng là ngoại lệ về cách phản ứng, không được gán chung như PP/DQ. Nguồn: [SAP Help – Tolerance](https://help.sap.com/docs/SUPPORT_CONTENT/spmm/3362167829.html).

Với BD1.000 trong data set sạch:

- Difference999: trong limit.
- Difference1.000: đúng bằng limit.
- Difference1.001: vượt limit, cần xử lý trước khi post theo behavior expected.

Không ghi “invoice sẽ post nhưng blocked vì BD” nếu cơ chế thực tế không cho post.

### 7.3. Supplier-specific total differences là lớp khác

Supplier-specific tolerance groups có thể ảnh hưởng total-based acceptance hoặc invoice reduction. Khi test BD, phải biết supplier có assignment/logic ấy không.

Bài không mặc định mọi difference đều đi BD. Nếu observed khác model, kiểm vendor/supplier-specific handling trước khi đổi BD.

### 7.4. VP theo dõi thay đổi moving average price

VP kiểm biến động MAP do stock posting từ invoice theo điều kiện áp dụng. Nó không phải phép so invoice price với PO price của PP.

Ví dụ riêng:

- Old MAP100.000.
- New MAP theo valuation result130.000.
- MAP variance30%.
- VP upper checked20%.

Cần expected message/severity theo configuration của VP; không tự suy có PP-style payment block chỉ vì vượt20%.

Để cô lập VP, các item checks khác phải được thiết kế/ghi nhận trong test. Nếu cùng invoice cũng vượt PP, cần đọc hai kết quả riêng thay vì gán mọi block cho VP.

### 7.5. Không nhầm tolerance với accounting allocation

Một invoice price variance được phép hoặc bị block vẫn có accounting impact khi đã post. S/V và stock coverage quyết định price difference vào stock hay difference account.

SAP mô tả material S dùng price difference account; material V có thể phân bổ giữa stock và price difference khi coverage thiếu. Nguồn: [SAP Help – Posting Price Variances](https://help.sap.com/docs/SAP_S4HANA_CLOUD_PE/af9ef57f504840d2b81be8667206d485/5a70b6531de6b64ce10000000a174cb4.html).

Không tăng tolerance để sửa sai cost valuation. Tolerance decision và account posting là hai lớp cần kiểm chứng.

## 8. Các điều kiện kiểm tra bổ sung

### 8.1. Order price quantity BR/BW

Order unit và order price unit có thể khác nhau, như đặt theo BOX nhưng định giá theo KG. Nếu quan hệ giữa hai quantities ở invoice khác PO/GR basis, có thể có order-price quantity variance.

BR/BW phân biệt nhánh IR trước hoặc sau GR theo logic của key. Nguồn: [SAP Learning – Posting Invoices with Variances](https://learning.sap.com/courses/exploring-foundations-of-logistics-invoice-verification-in-sap-s-4hana-cloud-private-edition/posting-invoices-with-variances).

Test cần lưu quantity cả hai units và conversion. PP price nhìn giống nhau không loại được variance ở ratio này.

### 8.2. ST là value × days trong nhánh schedule variance

Schedule check không chỉ là “cho phép sớm bao nhiêu ngày” cố định. SAP mô tả basis là invoice item value nhân số ngày invoice entry sớm hơn planned delivery date trong standard check; scheduling agreement có điều kiện khác vì không có một delivery date duy nhất. Nguồn: [SAP Help – Variance in an Invoice Item](https://help.sap.com/docs/SAP_ERP/98eed63ea3a544af84eb972dc68b0e84/7b70b6531de6b64ce10000000a174cb4.html).

Vì vậy cùng3 ngày nhưng item value khác có thể cho result khác.

Không thay invoice entry date bằng posting date/document date trong spreadsheet nếu check đang dùng field khác. Xác nhận field semantics của release.

### 8.3. Item amount, delivery costs và limit items

Các nhóm cần khảo sát riêng:

| Nhóm | Điều kiện bổ sung |
|---|---|
| AN/AP item amount | Activation/scope item amount check |
| KW delivery cost condition | Planned cost basis và quantity/value |
| LA/LD limit/blanket PO | Value limit, validity interval và cumulative invoicing |
| Estimated price PS | PO estimated-price flag |
| Quality block | Inspection/acceptance conditions theo setup |
| Manual/stochastic/workflow block | Reason và lifecycle riêng |

Không tăng PP để xử lý một invoice bị item amount hoặc quality block. Trước hết xác định actual blocking reason.

### 8.4. Duplicate invoice check không phải tolerance giá

Kiểm tra trùng là lớp riêng. Cần supplier/business partner setting và criteria/configuration của kênh nhập.

Một tài liệu Public Edition mô tả Check Double Invoice trong supplier data và activity cấu hình criteria company code/reference/invoice date trong scope được dẫn. Nguồn: [SAP Help – Configuring Duplicate Invoice Verification](https://help.sap.com/docs/SAP_S4HANA_CLOUD/bb525a45b55f4a1c9bb32c254affeeec/c874994366d94528a23eabb26982bb0c.html?locale=pt-br).

Không suy absence của duplicate message chứng minh invoice chưa tồn tại. Cần tìm posted/parked/held documents và reference; dữ liệu khác một field có thể làm criteria không match.

### 8.5. Tax, currency, period và account assignment

Một invoice có thể trong PP/DQ nhưng vẫn không post được do:

- Tax code/base/amount hoặc required fields.
- Posting period.
- Currency/exchange-rate conditions.
- Supplier/company code/reference không hợp lệ.
- G/L/account assignment.
- Authorization.
- Workflow/document status.

Những errors ấy không được chữa bằng nới tolerance giá hoặc quantity.

### 8.6. Online, EDI và background có thể khác lifecycle

Không dùng một MIRO/Fiori manual test để kết luận mọi inbound process giống nhau. SAP có mô tả EDI processing options có thể post, park hoặc reduce invoice theo configuration và variances. Nguồn: [SAP Help – Processing EDI Invoices](https://help.sap.com/docs/SAP_ERP_SPV/98eed63ea3a544af84eb972dc68b0e84/366fb6531de6b64ce10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=6.17.28).

Kiểm từng kênh có trong requirement, với cùng data semantics và expected lifecycle riêng.


## 9. Ca kết hợp: PP và DQ trên cùng invoice

### 9.1. Dữ kiện và giới hạn của mô hình

Ca sau độc lập với từng boundary test ở các phần trước. Không lấy lịch sử phát sinh của test trước làm dữ liệu đầu vào.

Giả định:

- Company code L120; mọi giá trị tiền đều là VND.
- PO-based invoice verification, GR expected, không bật GR-based IV.
- Hai item vật tư thông thường, cùng supplier và company code.
- Order unit và invoice unit đều EA, giá theo1 EA; không có conversion.
- Không tax, delivery costs, discount, FX hoặc rounding difference.
- Không estimated price, service/limit item, return, credit memo hoặc subsequent debit.
- Không có manual, quality, stochastic hay workflow block bổ sung.
- Các errors ngoài scope đã được loại trừ.
- Đây là mô hình tính expected, chưa phải kết quả chạy SAP.

Dùng cấu hình minh họa:

| Key | Lower absolute | Lower percentage | Upper absolute | Upper percentage |
|---|---|---|---|---|
| PP | Check50.000 | Check1% | Check100.000 | Check2% |
| DQ | Do not check | Do not check | Check200.000 | Check5% |
| BD | Không xét ở ca balance0 | Không áp dụng | Check1.000 | Không áp dụng |

Một check bằng ngưỡng chưa phải vượt ngưỡng trong mô hình bài. Nếu hệ thực dùng độ chính xác/rounding khác, người chạy phải lấy actual comparison basis trước khi xác nhận boundary.

### 9.2. Dữ liệu invoice

| Dữ liệu | Item10 | Item20 |
|---|---:|---:|
| PO net unit price | 100.000 | 100.000 |
| Net GR trước invoice hiện tại | 20 EA | 80 EA |
| Prior net posted IR quantity | 0 EA | 50 EA |
| Quantity kỳ vọng invoice tiếp theo | 20 EA | 30 EA |
| Current invoice quantity | 20 EA | 32 EA |
| Current invoice unit price | 103.000 | 100.000 |
| Current invoice item amount | 2.060.000 | 3.200.000 |

Header amount =2.060.000 +3.200.000 =5.260.000.

Tổng các item cũng bằng5.260.000. Invoice balance của mô hình bằng0, nên không dùng BD để giải thích chênh lệch PP hoặc DQ.

### 9.3. Tính PP theo quantity của invoice hiện tại

Item10:

~~~text
Expected price amount = 20 × 100.000 = 2.000.000
Actual item amount    = 20 × 103.000 = 2.060.000
Price variance        = 2.060.000 − 2.000.000 = +60.000
Price variance %      = 60.000 / 2.000.000 × 100 = 3%
~~~

Đối chiếu:

- +60.000 nhỏ hơn upper absolute100.000.
- 3% lớn hơn upper percentage2%.
- Kết luận PP: vượt upper percentage; không cần vượt absolute đồng thời.

Item20:

~~~text
Expected price amount = 32 × 100.000 = 3.200.000
Actual item amount    = 32 × 100.000 = 3.200.000
Price variance        = 0
~~~

Không dùng quantity kỳ vọng30 EA để tính PP của item20. Nếu lấy3.200.000 trừ30×100.000 rồi gọi200.000 là price variance, ta đã trộn quantity gap vào price check.

### 9.4. Tính DQ theo lịch sử GR/IR

Item10:

~~~text
Expected invoice quantity = 20 − 0 = 20 EA
Excess invoice quantity   = 20 − 20 = 0 EA
~~~

Item20:

~~~text
Expected invoice quantity = 80 − 50 = 30 EA
Excess invoice quantity   = 32 − 30 = 2 EA
DQ amount                 = 2 × 100.000 = 200.000
DQ percentage             = 2 / 30 × 100 ≈ 6,667%
~~~

Đối chiếu item20:

- DQ amount bằng upper absolute200.000.
- DQ percentage vượt upper percentage5%.
- Kết luận DQ: vượt phần trăm, dù absolute chỉ bằng ngưỡng.

Không dùng2/32 hoặc2/80 làm DQ percentage trong mô hình đã nêu. Hai mẫu số đó trả lời các câu hỏi khác.

### 9.5. Expected theo từng lớp

| Lớp | Expected của ca |
|---|---|
| Item10 PP | Có price blocking reason theo upper percentage |
| Item10 DQ | Không có quantity variance |
| Item20 PP | Không có price variance |
| Item20 DQ | Có quantity blocking reason theo upper percentage |
| Header balance | 0; không có small difference cần BD xử lý |
| Posting | Có thể post nếu message control và mọi điều kiện khác cho phép |
| Payment | Toàn invoice bị block do các reason còn valid |
| Observed | NOT RUN – chưa chạy trên SAP |

Đây là expected cho cấu hình và assumptions của ca, không phải lời khẳng định mọi SAP landscape sẽ cho cùng message/severity.

Để kiểm chứng, phải tìm được reason ở đúng item cùng payment block ở cấp invoice/FI. Chỉ thấy nút Post thực hiện được chưa đủ chứng minh PP/DQ đã đúng.

### 9.6. Đối chiếu accounting ở mức minh họa

Giả định thêm vật tư standard price S, PO price bằng standard price, các tài khoản đã xác định và không có tình huống đặc biệt. Mô hình invoice posting:

| Dòng minh họa | Nợ | Có |
|---|---:|---:|
| GR/IR cho quantity được invoiced | 5.200.000 | — |
| Price difference của item10 | 60.000 | — |
| Supplier liability | — | 5.260.000 |
| Tổng | 5.260.000 | 5.260.000 |

Giá trị5.200.000 =20×100.000 +32×100.000.

SAP mô tả price difference có thể đi vào difference account với standard price; moving average price có thể phân bổ khác tùy stock coverage. Vì vậy bảng trên chỉ dùng cho assumptions S của ca. Nguồn: [SAP Help – Posting Price Variances](https://help.sap.com/docs/SAP_S4HANA_CLOUD_PE/af9ef57f504840d2b81be8667206d485/5a70b6531de6b64ce10000000a174cb4.html).

Riêng item20, prior GR80 EA tạo credit GR/IR8.000.000; prior IR50 EA tạo debit5.000.000. Trước invoice hiện tại, phần chưa được invoiced là credit3.000.000. Current IR32 EA tạo debit3.200.000, nên còn debit200.000 theo mô hình đơn giản.

Quantity gap vẫn tồn tại dù invoice được post. SAP dùng GR/IR để phản ánh chênh lệch quantity giữa goods receipt và invoice receipt. Nguồn: [SAP Help – Posting Quantity Variances](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/af9ef57f504840d2b81be8667206d485/4b70b6531de6b64ce10000000a174cb4.html).

Không coi payment block là cơ chế đảo hoặc trì hoãn mọi accounting entry. Cần đối chiếu invoice document và accounting document thực tế.

### 9.7. Một thay đổi không giải quyết mọi reason

Giả sử thực tế sau đó nhận đúng thêm2 EA cho item20 và có chứng từ nhận hàng hợp lệ.

Sau GR bổ sung:

~~~text
Net GR item20         = 82 EA
Cumulative posted IR  = prior 50 + current 32 = 82 EA
Quantity gap          = 0 EA
~~~

Điều này cung cấp cơ sở để quantity reason được đánh giá lại; không làm giá invoice103.000 của item10 biến thành100.000.

Khi recheck/release theo lifecycle phù hợp:

| Reason | Sau GR hợp lệ2 EA |
|---|---|
| Item20 quantity reason | Có thể không còn valid, cần recheck |
| Item10 price reason | Vẫn cần xử lý riêng |
| Invoice payment block | Chưa thể kết luận được gỡ toàn bộ |
| Supplier liability | Không tạo invoice mới để “chuyển” sang trạng thái khác |

Bài không yêu cầu tạo GR chỉ để đạt số liệu. Nếu hàng chưa thực nhận, ghi nhận thiếu hàng và xử lý với procurement/supplier theo sự kiện thực.

## 10. Giải quyết variance và release có kiểm soát

### 10.1. Reason không còn valid chưa đồng nghĩa invoice đã được release

Một invoice đã block có thể vẫn giữ trạng thái block sau khi sự kiện nghiệp vụ làm reason không còn valid. SAP nêu vẫn cần thực hiện release trước khi thanh toán. Nguồn: [SAP Help – Validity of a Block](https://help.sap.com/docs/SAP_ERP/98eed63ea3a544af84eb972dc68b0e84/8a70b6531de6b64ce10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=6.18.latest).

Tách ba mốc evidence:

1. Sự kiện sửa nguyên nhân: ví dụ GR thực tế bổ sung.
2. Kết quả recheck: reason nào còn valid.
3. Kết quả release/payment block của invoice.

Không dùng một ảnh GR mới để thay cho ảnh kết quả release.

### 10.2. Chọn cách xử lý theo bản chất chênh lệch

| Phát hiện | Việc cần làm rõ | Hướng xử lý có căn cứ |
|---|---|---|
| Supplier invoice sai giá | Giá thỏa thuận, PO condition, hóa đơn gốc | Yêu cầu chứng từ sửa/credit thích hợp |
| PO price chưa phản ánh thỏa thuận hợp lệ | Buyer approval và effective conditions | Cập nhật theo quy trình được phép rồi recheck |
| Thiếu GR vì hàng chưa đến | Receiving evidence, delivery status | Chờ nhận thực tế hoặc yêu cầu điều chỉnh invoice |
| GR đã thực hiện nhưng reference sai | Material document/PO history | Sửa chứng từ đúng lifecycle |
| UoM/price unit không khớp | Conversion và dữ liệu hợp đồng | Sửa dữ liệu/chứng từ thích hợp |
| Chênh lệch thật được chấp thuận | Decision owner và justification | Dùng cơ chế release/exception được phân quyền |
| Sai policy cấu hình | Scope tác động và yêu cầu nghiệp vụ | Thực hiện change cấu hình có kiểm thử |

SAP Learning nêu một số điều kiện làm reason không còn valid, như nhận thêm hàng/credit cho quantity hoặc điều chỉnh PO price/subsequent credit cho price. Đây là cơ chế cần đối chiếu theo ca và lifecycle chứng từ, không phải chỉ dẫn sửa PO để làm mọi invoice đi qua. Nguồn: [SAP Learning – Releasing Blocked Invoices](https://learning.sap.com/courses/exploring-foundations-of-logistics-invoice-verification-in-sap-s-4hana-cloud-private-edition/releasing-blocked-invoices-2).

Nếu invoice đã posted, không chỉnh trực tiếp như một parked document. Chọn correction, cancellation/reposting, credit hoặc release theo tình huống và quyền thực tế. Không khởi tạo bản invoice thứ hai trong lúc bản gốc vẫn có hiệu lực.

### 10.3. Automatic release phải kiểm tất cả reason trong scope

Trong cơ chế SAP mô tả, automatic release xóa blocking reasons không còn áp dụng; khi không còn reason liên quan, invoice có thể được release. Manual header payment block cần xử lý riêng, ngay cả khi item reasons đã hết. Nguồn: [SAP Help – Releasing Invoices Automatically](https://help.sap.com/docs/SAP_S4HANA_ON-PREMI-SE/af9ef57f504840d2b81be8667206d485/7371b6531de6b64ce10000000a174cb4.html).

Với ca phần9, kế hoạch kiểm:

1. Lưu invoice number/year, item reasons và FI block trước xử lý.
2. Thực hiện đúng sự kiện có căn cứ cho item20.
3. Chạy recheck/release trong môi trường test theo quyền.
4. Ghi item20 reason đã hết hay vẫn còn và lý do.
5. Kiểm item10 price reason.
6. Kiểm manual/header/workflow conditions.
7. Đọc lại invoice status và supplier line.
8. Chỉ ghi “released” khi có evidence cuối cùng.

Nếu chỉ quantity reason mất mà price reason còn, expected là chưa đạt mục tiêu release toàn invoice.

### 10.4. Không xử lý bằng cách chỉ xóa FI payment flag

Trong quy trình blocked LIV invoice, chỉ thay payment block ở FI không thay thế đúng việc xử lý record/reasons của invoice verification. Nguồn: [SAP Help – Invoice Release](https://help.sap.com/docs/SUPPORT_CONTENT/spmm/3362167830.html).

Evidence sau xử lý phải nhất quán giữa MM invoice, item reasons và FI. Nếu một màn hình cho thấy “unblocked” nhưng màn hình khác còn reason hoặc release record, cần điều tra lifecycle và lịch sử thay đổi.

### 10.5. Release khác payment execution

Sau release, vẫn kiểm:

- Payment terms, baseline date và due date.
- Payment method/bank data theo quy trình.
- Các payment block/approval khác.
- Open item có được chọn vào payment proposal không.
- Payment document/clearing thực tế nếu scope bài test có thanh toán.

Ở bài này, acceptance của tolerance dừng ở trạng thái được xác minh; không ghi “đã trả supplier” khi chỉ mới gỡ block.


## 11. Ma trận kiểm chứng cấu hình

### 11.1. Mỗi dòng test cần baseline độc lập

Để kiểm boundary của một key, giữ ổn định các yếu tố khác. Mỗi invoice posted có thể thay đổi lịch sử và quantity kỳ vọng của lần sau.

Không chạy lần lượt các test quantity31,32,33 trên cùng PO history rồi so với cùng expected30. Sau lần posted đầu, prior IR đã đổi. Dùng test data độc lập hoặc khôi phục baseline bằng quy trình chứng từ hợp lệ, có ghi evidence.

Tương tự, không dùng invoice đã được invoice reduction để kiểm lại như invoice nguyên bản; amount, quantity hoặc follow-on documents có thể khác.

Mỗi test ghi rõ:

~~~text
Test ID:
Baseline ID:
System / edition / release:
Company code:
Input channel:
Configuration version:
PO / item / supplier:
Current invoice quantity and amount:
Net GR and prior net posted IR at test time:
UoM / price unit / conversion:
Tax / costs / currency assumptions:
Expected by check:
Expected posting and payment status:
Observed: NOT RUN
Evidence references:
Decision: NOT ASSESSED
~~~

“NOT RUN” phải được giữ cho đến khi thực sự chạy test và có evidence. Bài này không tạo số chứng từ hoặc ảnh màn hình giả.

### 11.2. Ma trận tối thiểu cho cấu hình minh họa L120

Các dòng sau là thiết kế kiểm thử. Kết quả chỉ nói về check được cô lập; mọi điều kiện khác phải đáp ứng assumptions.

| ID | Mục tiêu | Input/baseline chính | Expected của check | Observed |
|---|---|---|---|---|
| T01 | PP không lệch | q20, PO100.000, invoice100.000 | Variance0, không PP block | NOT RUN |
| T02 | PP bằng upper% | q20, invoice102.000 | +40.000/2%; không vượt | NOT RUN |
| T03 | PP vượt% nhưng dưới abs | q20, invoice102.001 | +40.020/2,001%; vượt% | NOT RUN |
| T04 | PP vượt abs nhưng dưới% | q100, invoice101.500 | +150.000/1,5%; vượt abs | NOT RUN |
| T05 | PP bằng upper abs | q100, invoice101.000 | +100.000/1%; không vượt | NOT RUN |
| T06 | PP bằng lower limits | q50, invoice99.000 | −50.000/−1%; không vượt lower | NOT RUN |
| T07 | PP vượt lower | q50, invoice98.999 | Lower message theo scope; không suy upper PP block | NOT RUN |
| T08 | DQ trong limits | Expected30, IR31, PO100.000 | 100.000/3,333%; không vượt | NOT RUN |
| T09 | DQ bằng abs/vượt% | Expected30, IR32, PO100.000 | 200.000/6,667%; vượt% | NOT RUN |
| T10 | DQ bằng% | Expected20, IR21, PO100.000 | 100.000/5%; không vượt | NOT RUN |
| T11 | DQ vượt abs/dưới% | Expected100, IR103, PO100.000 | 300.000/3%; vượt abs | NOT RUN |
| T12 | Partial invoice | Expected30, IR20; lower unchecked | Không lower DQ check trong ca | NOT RUN |
| T13 | DW không GR | PO-based; GR expected; GR0; IR10; DW upper Check0 | Nhận diện no-GR branch và DW result | NOT RUN |
| T14 | BD dưới/bằng ngưỡng | Balance999 hoặc1.000; BD1.000 | Small difference handling theo assumptions | NOT RUN |
| T15 | BD trên ngưỡng | Balance1.001; BD1.000 | Không kỳ vọng post+payment block như PP | NOT RUN |
| T16 | PP + DQ đồng thời | Ca phần9 | Hai reason, invoice-wide block nếu posted | NOT RUN |
| T17 | Quantity reason hết | Ca phần9 sau GR thực tế2 EA | Recheck Q; P vẫn cần xử lý | NOT RUN |
| T18 | Không còn item variance, còn manual header block | Baseline riêng | Không kết luận automatic release toàn invoice | NOT RUN |

Không dùng rounding hiển thị3,33% thay cho giá trị so sánh thực khi test sát ngưỡng. Với T03, chênh lệch số tiền và phần trăm đều được giữ đủ độ chính xác trong worksheet.

### 11.3. Các test thay đổi check flags

Những test sau cần cấu hình test riêng, không đổi ngưỡng một cách không ghi nhận giữa các bước.

| ID | Setting được cô lập | Dữ kiện | Điều cần chứng minh |
|---|---|---|---|
| F01 | PP upper absolute Check0; upper% Do not check | q1, PO100.000, invoice100.001 | +1 vẫn là positive variance so với zero |
| F02 | PP upper absolute Do not check; upper% Check2% | q100, invoice101.500 | Không dùng cap100.000 của baseline cũ; chỉ đối chiếu limit đang active |
| F03 | PP upper absolute Check100.000; upper% Do not check | q10, invoice103.000 | Tỷ lệ3% không tự tạo percentage breach khi check đã tắt |
| F04 | DW explicit Do not check | Ca no-GR riêng | Phân biệt explicit unchecked với key không được duy trì |
| F05 | Company code khác | Cùng input, settings được đọc riêng | Result phải theo scope cấu hình thực của company code đó |

F02 và F03 không chứng minh chính sách tắt một check là phù hợp production. Chúng chỉ giúp xác nhận flag được hiểu đúng.

Với F04, vẫn kiểm DQ/PP/preconditions và mọi message khác. “Không bị DW block” không bằng “chắc chắn post và pay được”.

### 11.4. Test reference và dữ liệu chủ

Tối thiểu bổ sung theo scope thực tế:

- PO-based IV so với GR-based IV, có và chưa có reference hợp lệ.
- Giá theo1 EA so với giá theo100 EA, conversion được xác nhận.
- Order unit khác order price unit.
- Có prior invoice, return hoặc reversal cần tính net history.
- Supplier cùng reference/amount/date để kiểm duplicate controls.
- Estimated-price item so với firm-price item.
- Planned delivery cost so với goods amount.
- Tax/currency/period conditions khác baseline.
- Material S so với V khi cần kiểm accounting.
- Kênh online so với EDI/interface/background đang dùng.

Không thêm tất cả các nhánh vào một invoice đầu tiên. Kiểm riêng từng nhánh để biết nguyên nhân, sau đó mới kiểm integration.

### 11.5. Tiêu chí PASS, FAIL và INCONCLUSIVE

| Kết luận | Điều kiện |
|---|---|
| PASS | Input, settings, calculation, reason, status và evidence khớp expected |
| FAIL | Có sai khác đã xác định giữa expected hợp lệ và observed |
| INCONCLUSIVE | Thiếu settings/history/basis hoặc bị một control khác che kết quả |
| NOT RUN | Chưa thực hiện test |
| BLOCKED TEST | Không thể chạy vì môi trường, authorization hoặc dữ liệu chưa sẵn sàng |

Ví dụ T03 gặp posting-period error trước khi quan sát được PP result thì chưa đủ để kết luận PP hoạt động sai. Sửa điều kiện của test theo quyền rồi chạy lại; không sửa expected để hợp thức hóa kết quả chưa kiểm được.

Một negative test có expected “không post được vì BD” chỉ PASS khi chứng minh đúng balance check và message, thay vì thất bại bởi tax code không hợp lệ.

## 12. Triển khai cấu hình và ghi nhận evidence

### 12.1. Hồ sơ thay đổi cần review được

Một đề xuất cấu hình nên trình bày:

| Trường | Nội dung cần ghi |
|---|---|
| Business policy | Vì sao chấp nhận/chặn loại variance này |
| Company code/process | Scope áp dụng rõ ràng |
| Key và basis | PP/DQ/DW/BD… với input source |
| Before | Cả values và check flags |
| After | Cả values và check flags |
| Expected consequence | Message, posting, payment block, release |
| Dependencies | Item activation, supplier controls, message setup, workflow |
| Test coverage | Boundary, isolated key, combined reason, release, channel |
| Owner | Người chốt policy và người thực hiện theo quyền |
| Deployment reference | Change/transport/configuration record của landscape |
| Fallback | Cách phục hồi settings và xử lý dữ liệu phát sinh |

Không gộp “upper absolute không áp dụng” với “upper absolute Do not check”. Hai cách ghi có ý nghĩa khác khi reviewer đọc lại.

### 12.2. Thứ tự thực hiện trong môi trường được phép

1. Chụp/ghi baseline cấu hình trước thay đổi.
2. Gắn từng dòng đề xuất với requirement và acceptance test.
3. Duy trì settings tại company code đúng scope.
4. Lưu theo cơ chế cấu hình của landscape.
5. Rời màn hình rồi mở lại để readback giá trị đã lưu.
6. Kiểm settings/dependencies ở môi trường test thực tế.
7. Chạy matrix bằng baseline đã xác nhận.
8. Lưu input, calculation, message, document status và reasons.
9. Xử lý mọi FAIL/INCONCLUSIVE liên quan trước kết luận.
10. Sau deployment, đọc lại settings tại đích và kiểm scope được giao.

Các bước này là quy trình thực hành cho Functional consultant, không phải evidence đã thực hiện trong bài.

Nếu rollback cấu hình, không mặc định các invoice đã posted/blocked tự trở về trạng thái trước thay đổi. Phải lập danh sách chứng từ bị ảnh hưởng và kiểm lifecycle riêng.

### 12.3. Evidence theo bốn lớp

**Lớp cấu hình**

Company code, key, giới hạn, check flags, activation, message attributes và version. Ảnh cần chứa đủ scope để tránh nhầm company code.

**Lớp nghiệp vụ**

PO item, net price/price unit, UoM, GR-based indicator, receipt/invoice history và relevant dates. Với net history, ghi chứng từ reversal/return/credit liên quan thay vì chỉ cộng các dòng dương.

**Lớp kết quả kiểm tra**

Actual invoice quantity/value, basis, variance, message number/text/severity, item reason và posting outcome.

**Lớp accounting/release**

MM invoice number/year, FI document, supplier payment block, relevant GR/IR lines, release log và trạng thái sau xử lý.

Một evidence reference nên liên kết được các lớp của cùng test. Không dùng FI document của invoice khác làm minh chứng invoice đang kiểm.

### 12.4. Mẫu biên bản kết quả

~~~text
Test ID: T09
Baseline: DQ-BASE-30, độc lập
Input: expected invoice quantity30 EA, current invoice32 EA
PO price basis: 100.000 VND/EA
Calculated DQ: +2 EA; 200.000 VND; 6,666...%
Settings: DQ upper abs Check200.000; upper% Check5%
Expected: upper% exceeded; quantity reason nếu posting allowed
Expected absolute comparison: equal, không phải exceeded
Expected invoice lifecycle: posted+blocked nếu các controls khác đạt
Observed message: NOT RUN
Observed MM/FI documents: NOT RUN
Observed reasons/payment block: NOT RUN
Evidence: chưa có
Decision: NOT ASSESSED
~~~

Không điền số message hoặc payment block key theo trí nhớ nếu chưa lấy từ hệ đang dùng.

### 12.5. Trình tự chẩn đoán khi observed khác expected

1. **Đúng invoice và company code chưa?** Đối chiếu số/năm/item, tránh đọc invoice đã sửa hoặc đảo.
2. **Đúng settings được lưu ở đích chưa?** Readback values, flags và version, không chỉ nhìn đề xuất.
3. **Đúng check đang tác động chưa?** Tách PP, DQ, DW, BD, manual, quality và workflow.
4. **Đúng basis chưa?** Kiểm net price, price unit, UoM, net GR và prior posted IR.
5. **Đúng thời điểm history chưa?** Ghi trước/sau current posting; không trừ current IR hai lần.
6. **Có điều kiện đặc biệt chưa cô lập không?** Tax, costs, credits, estimated price, limit item, currency.
7. **Message severity/channel có khác không?** So môi trường và input route thực tế.
8. **Status nào đang được quan sát?** Parked, posted, payment blocked, released và paid là các mốc khác.
9. **Có đủ evidence để sửa expected không?** Chỉ điều chỉnh khi mô hình ban đầu thiếu một điều kiện được chứng minh.

Không bắt đầu chẩn đoán bằng tăng ngưỡng. Nếu sai UoM hoặc sai reference, tăng tolerance chỉ che sai lệch.

## 13. Bài tập thực hành độc lập

Các ca dưới đây là dữ liệu giả định mới. Không cộng quantity/value giữa các câu. Tất cả đều chưa được chạy SAP. Hãy giải trước khi đọc phần tự đối chiếu.

### 13.1. Bộ A – Upper PP với hai giới hạn

Giả định mỗi dòng là một invoice độc lập:

- Company code học tập L220.
- PO net price80.000 VND/EA.
- UoM thống nhất, price theo1 EA.
- Không tax/cost/FX/rounding, quantity phù hợp receipt nên không có DQ.
- PP upper absolute Check50.000, upper percentage Check2%.
- Các lower checks không liên quan vì dữ liệu đều là giá tăng.
- Không có block/error khác.

| Câu | Invoice quantity | Invoice unit price |
|---|---:|---:|
| A1 | 25 EA | 81.600 |
| A2 | 25 EA | 82.000 |
| A3 | 100 EA | 80.600 |

Yêu cầu:

1. Tính expected amount, actual amount, variance và percentage.
2. Chỉ ra limit nào bằng/vượt ngưỡng.
3. Nêu expected PP result và điều kiện cần trước khi nói invoice posted+blocked.
4. Giải thích vì sao A2 không được kết luận “chỉ bằng50.000 nên chắc không block”.

### 13.2. Bộ B – DQ theo net GR/IR

Mỗi dòng dùng baseline độc lập:

- PO-based IV, GR expected, không bật GR-based IV.
- PO quantity200 EA; price50.000 VND/EA.
- Net GR120 EA.
- Prior net posted invoice quantity80 EA.
- DQ upper absolute Check100.000, upper percentage Check5%.
- Lower DQ Do not check.
- Current invoice price bằng PO price; không PP variance.
- Không tax/cost/currency/other blocks.

| Câu | Current invoice quantity |
|---|---:|
| B1 | 42 EA |
| B2 | 43 EA |
| B3 | 35 EA |

Yêu cầu:

1. Xác định expected current invoice quantity.
2. Tính excess, amount và percentage cho B1/B2.
3. Kết luận từng limit.
4. Với B3, nêu vì sao không dùng lower DQ block trong giả định.
5. Nếu B1 được posted rồi mới chạy B2 trên cùng history, còn được dùng expected40 không?

### 13.3. Bộ C – Lower PP

Dữ kiện cho mỗi ca độc lập:

- PO80.000 VND/EA, invoice quantity25 EA.
- PP lower absolute Check25.000, lower percentage Check1%.
- Upper limits không bị tác động.
- Không có quantity/manual/workflow/other blocks.

| Câu | Invoice unit price |
|---|---:|
| C1 | 79.200 |
| C2 | 79.000 |

Tính lower variance và so từng limit. Phân biệt lower message với upper payment-block reaction của PP trong scope bài. Không kết luận invoice “paid được ngay” từ việc không có PP payment block.

### 13.4. Bộ D – BD và vòng đời invoice

Mỗi ca độc lập:

- Item amount1.000.000 VND.
- Không tax/cost/FX; không supplier-specific total tolerance.
- BD upper Check500 VND.
- Không PP/DQ/other errors.

D1: Header1.000.500.  
D2: Header1.000.501.

Yêu cầu:

1. Tính invoice balance theo độ lớn.
2. Xác định case trong/bằng và vượt BD.
3. Mô tả expected khác biệt giữa automatic small difference handling và không post được vì vượt BD.
4. Nêu vì sao D2 không phải một ví dụ mặc định “invoice posted rồi block do PP”.

### 13.5. Bộ E – Còn reason nào sau nhận hàng?

Một invoice có:

- Item10 price blocking reason.
- Item20 quantity blocking reason.
- Manual header payment block do bộ phận có thẩm quyền đặt.
- Invoice đã posted, supplier chưa được thanh toán.

Sau đó có GR hợp lệ khiến quantity reason không còn valid. Price discrepancy chưa được giải quyết.

Yêu cầu:

1. Chỉ ra các reason/controls còn cần xử lý.
2. Có thể ghi toàn invoice “released” chưa?
3. Cần evidence nào để đánh giá automatic release?
4. Có nên nhập lại invoice mới với cùng supplier reference để “bỏ block” không?

### 13.6. Bộ F – Chọn đúng nhánh và evidence

Giải thích ngắn cho từng tình huống:

- F1: GR-based IV bật, chưa có GR; người dùng đề xuất nới DW.
- F2: PP không lệch, header cân bằng, nhưng invoice bị quality block.
- F3: Invoice unit là BOX, PO price theo KG, người kiểm chỉ so hai số đơn giá.
- F4: Supplier reference đã từng dùng, nhưng không có duplicate warning.
- F5: Đã sửa GR và thấy quantity gap0, chưa có log release.
- F6: Test manual đạt, EDI invoice cùng số liệu lại parked.
- F7: Config worksheet ghi PP2%, nhưng không lưu thông tin Check/Do not check.
- F8: Một test không post được vì period closed; tester đánh dấu PP upper test PASS.

Với mỗi tình huống, nêu một bước xác minh tiếp theo. Không đưa ra kết luận vượt quá evidence đã cho.

## 14. Tự đối chiếu

### 14.1. Đáp án bộ A

| Câu | Expected amount | Actual amount | Variance | Percentage | So upper limits |
|---|---:|---:|---:|---:|---|
| A1 | 2.000.000 | 2.040.000 | +40.000 | 2% | Abs dưới50.000; % bằng2%; không vượt |
| A2 | 2.000.000 | 2.050.000 | +50.000 | 2,5% | Abs bằng50.000; % vượt2% |
| A3 | 8.000.000 | 8.060.000 | +60.000 | 0,75% | Abs vượt50.000; % dưới2% |

A1 không có upper PP breach trong assumptions.

A2 có upper percentage breach. A3 có upper absolute breach. Nếu channel/message settings và các điều kiện posting khác cho phép, expected là posted invoice có price block; không biến expected thành observed khi chưa chạy.

A2 không cần vượt absolute đồng thời. Việc chỉ nhìn amount50.000 đã bỏ qua percentage limit đang checked.

### 14.2. Đáp án bộ B

Expected invoice quantity trước current invoice:

~~~text
120 − 80 = 40 EA
~~~

| Câu | Excess quantity | DQ amount | DQ percentage | Kết luận |
|---|---:|---:|---:|---|
| B1 | 2 EA | 100.000 | 5% | Bằng cả hai upper limits; không vượt |
| B2 | 3 EA | 150.000 | 7,5% | Vượt cả upper amount và percentage |
| B3 | −5 EA | Không có positive excess | Không dùng để suy upper breach | Partial invoice; lower unchecked |

B3 không làm phần còn lại của PO hoặc kỳ vọng invoice tự đóng. Việc đánh dấu final invoice hay xử lý residual là một quyết định khác cần kiểm riêng.

Nếu B1 thực sự posted trên cùng baseline, prior invoiced quantity thành80+42=122 EA, trong khi net GR vẫn120. Không được tiếp tục dùng expected40. B2 phải dùng baseline mới được xác minh; đó cũng không còn là test độc lập đã thiết kế.

Không tính “invoice quantity42−PO remaining120” trong ca này. PO remaining quantity và received-but-not-yet-invoiced quantity là hai basis khác nhau.

### 14.3. Đáp án bộ C

Expected price amount cho mỗi ca =25×80.000 =2.000.000.

| Câu | Actual amount | Signed variance | Percentage | Lower comparison |
|---|---:|---:|---:|---|
| C1 | 1.980.000 | −20.000 | −1% | Abs20.000 dưới25.000; % bằng1% |
| C2 | 1.975.000 | −25.000 | −1,25% | Abs bằng25.000; % vượt1% |

C1 chưa vượt lower limits.

C2 vượt lower percentage. Theo phạm vi PP lower behavior của bài, expected là message theo check, không tự áp upper PP payment block. Các payment/approval controls khác vẫn phải đọc riêng.

Không nói C2 “không có variance” chỉ vì invoice thấp hơn PO. Có negative price variance và một lower threshold bị vượt.

### 14.4. Đáp án bộ D

| Câu | Header − item total | Đối chiếu BD500 | Expected theo assumptions |
|---|---:|---|---|
| D1 | 500 | Bằng ngưỡng | Có thể xử lý automatic small difference |
| D2 | 501 | Vượt ngưỡng | Không kỳ vọng post qua BD balance check |

Với D1, mô hình dòng bổ sung là expense500 để cân bằng debit1.000.500 với supplier credit1.000.500, nếu sign và setup đúng như ca. Phải xem simulation/actual account để xác nhận.

D2 là balance difference vượt BD; không có dữ kiện nói item price khác PO. Gọi D2 là PP block đã chọn sai key và sai lifecycle.

Không sửa header cho khớp rồi vẫn giữ nguyên số invoice thật mà không có căn cứ. Dữ liệu nhập phải phản ánh chứng từ và cách xử lý chênh lệch được phép.

### 14.5. Đáp án bộ E

Sau GR hợp lệ, quantity reason có cơ sở để được recheck. Price reason vẫn chưa được giải quyết. Manual header block còn cần xử lý theo thẩm quyền.

Không thể ghi toàn invoice released. Cần invoice/item reason readback, recheck/release log, manual-block processing evidence và trạng thái supplier line sau xử lý.

Không tạo invoice mới để bỏ block. Bản invoice posted gốc vẫn là chứng từ phải theo dõi, xử lý và đối chiếu. Một invoice mới có thể làm tăng liability hoặc phát sinh duplicate risk.

### 14.6. Đáp án bộ F

| Ca | Bước xác minh tiếp theo |
|---|---|
| F1 | Kiểm GR-based indicator và receipt reference; DW không tạo GR bắt buộc |
| F2 | Đọc quality/inspection reason và điều kiện release; không nới PP |
| F3 | Chuẩn hóa UoM, order price unit và quantity ratio trước so giá |
| F4 | Tìm chứng từ và đọc supplier/criteria/channel setup; không coi im lặng là bằng chứng không trùng |
| F5 | Đọc recheck/release result và invoice/FI block; gap0 chưa chứng minh đã release |
| F6 | Đọc EDI processing options, message và status lifecycle của kênh |
| F7 | Readback flags và limits; con số2% chưa đủ mô tả cấu hình |
| F8 | Ghi INCONCLUSIVE/BLOCKED TEST cho PP; period error không chứng minh PP result |

Mỗi câu cần giữ ranh giới giữa điều đã biết và điều cần kiểm. Không thay dữ kiện chưa có bằng một behavior được nhớ từ release hoặc landscape khác.

## 15. Điểm cần giữ khi làm SAP Functional

Một cấu hình tolerance chỉ review được khi người đọc biết scope, basis, check flags, limits và phản ứng expected của từng key.

Với price, luôn chuẩn hóa net price/price unit trước tính. Với quantity, đọc net GR/IR history tại đúng thời điểm. Với small balance, dùng BD thay vì gọi chung là price variance. Với no-GR, phân biệt DW và điều kiện GR-based IV.

Khi xem kết quả, tách calculation, message, posting, invoice-wide payment block, release và payment. Sự kiện sửa nguyên nhân cần được nối với kết quả recheck/release bằng evidence.

Tiêu chí hoàn thành của một bài kiểm chứng là giải thích được vì sao hệ phản ứng như vậy với settings và dữ liệu cụ thể. “Post được” chỉ là một phần của kết quả.
