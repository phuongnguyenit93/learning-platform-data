# Kiểm thử mua tài sản qua MM và đối chiếu kết quả tại FI-AA

## 1. Mục tiêu bài thực hành và ranh giới hệ thống

Trong **SAP Functional**, mua máy móc, thiết bị hoặc tài sản cố định qua **MM Purchasing** không dừng lại ở việc tạo purchase order (PO) và nhận hóa đơn nhà cung cấp. Chứng từ phải dẫn đến đúng **tài sản trong FI-AA (Asset Accounting)**, đúng **nguyên giá ghi nhận – acquisition and production cost (APC)**, đúng **tài khoản G/L**, đúng thuế và công nợ; đồng thời giá trị phải được quản lý theo **depreciation area** và phương pháp khấu hao được cấu hình.

Bài thuộc chương **Thực hành cấu hình**, kết hợp các kỹ năng cấu hình và kiểm chứng mua hàng, tài chính, kiểm soát chi phí, logistics và đối chiếu chứng từ liên phân hệ. Mục tiêu không phải thao tác thuộc lòng một transaction mà là **chứng minh từng bước MM tạo đúng tác động FI-AA**, phát hiện sự khác nhau giữa **ghi nhận số lượng vật lý**, **ghi tăng giá trị tài sản**, **ghi nhận nghĩa vụ phải trả** và **bắt đầu khấu hao**.

Sau bài thực hành, người học có thể:

1. Xác minh điều kiện tiên quyết của **asset master**, **asset class**, **account determination**, **depreciation area**, **PO account assignment category A** và company code/plant.
2. Lập bộ thử nghiệm **GR có định giá (valuated goods receipt)** và **GR không định giá (non-valuated goods receipt)**, biết tại bước nào dự kiến ghi tăng giá trị FI-AA.
3. Truy **PO → material document/GR → supplier invoice → accounting document → asset line items → FI G/L → depreciation**, bao gồm cả reversal/credit memo.
4. Đối chiếu **APC, VAT đầu vào, GR/IR, supplier payable**, ngày ghi sổ và đối tượng asset number/subnumber.
5. Đọc đúng sai lệch do giá hóa đơn, GR/IR, cấu hình asset/account determination, kỳ ghi sổ, tài khoản kỹ thuật hoặc phương pháp khấu hao.
6. Lập bằng chứng kiểm thử UAT và quyết định **PASS/FAIL/BLOCKED** có thể kiểm toán.

**Phạm vi:** Mua **tài sản cố định hữu hình từ bên ngoài** thông qua PO MM gán trực tiếp tới asset FI-AA. Bài có thêm lưu ý về asset under construction (AuC), nhiều asset, service PO và chi phí phát sinh sau ghi tăng để người học không suy diễn một bút toán cho mọi loại tài sản. Số liệu là **tình huống giả lập**; không đại diện ngưỡng vốn hóa, mức VAT hoặc chính sách khấu hao hiện hành của bất kỳ quốc gia nào.

**Điều kiện phiên bản:** SAP ERP/ECC và SAP S/4HANA, nhất là **New Asset Accounting/Universal Journal** và các kỳ triển khai S/4HANA khác nhau, có cấu trúc dòng kế toán, tài khoản kỹ thuật clearing, depreciation area và ứng dụng Fiori không hoàn toàn giống nhau. Các tên transaction truyền thống như **AS01, ME21N, MIGO, MIRO, AW01N** dùng để định hướng tìm nghiệp vụ ở hệ thống có hỗ trợ; cần đối chiếu release, quyền và Fiori app tương đương trước khi thực hiện. Không tự giả định cùng một movement type hoặc cùng cách hạch toán chi tiết trên mọi landscape.

## 2. Luồng tích hợp cần kiểm chứng

~~~mermaid
flowchart TD
    A["FI-AA: Asset class, asset master và depreciation areas"] --> B["MM: PO account assignment A tới asset/subnumber"]
    M["Dữ liệu tổ chức, tax, vendor, pricing, GR/IR"] --> B
    B --> C{"PO item: GR có định giá?"}
    C -->|"Có"| D["Goods receipt: phát sinh giá trị acquisition theo thiết kế"]
    C -->|"Không"| E["Goods receipt: xác nhận lượng, thường không tạo giá trị asset"]
    D --> F["Supplier invoice: clearing GR/IR, tax, AP, difference"]
    E --> G["Supplier invoice: phát sinh acquisition theo thiết kế, tax, AP"]
    F --> H["FI-AA: asset postings / APC / depreciation area"]
    G --> H
    H --> I["FI: APC account, technical clearing nếu dùng, tax, GR/IR, AP"]
    I --> J["Period-end: depreciation calculation/posting"]
    J --> K["Đối chiếu FI-AA, FI G/L và báo cáo tài sản"]
~~~

**Đọc sơ đồ:** PO thể hiện **cam kết mua**, chưa đồng nghĩa một khoản APC đã post. Khi **valuated GR** được bật và luồng tích hợp hỗ trợ, giá trị asset thường phát sinh tại GR; invoice sau đó clear GR/IR và xử lý thuế/chênh giá. Khi **non-valuated GR**, việc xác nhận vật lý thường chưa tạo hạch toán tài sản, mà **invoice** là điểm ghi tăng APC. Chi tiết tại từng bước phụ thuộc **account assignment**, flags GR-based IV, giá định giá, cấu hình FI-AA/MM và ledger; luôn kiểm tra chứng từ thực tế.

### 2.1. Phân biệt các đối tượng và mốc thời gian

| Đối tượng hoặc mốc | Trả lời câu hỏi | Không được nhầm với |
| --- | --- | --- |
| **Purchase order/item** | Đặt mua thứ gì, giá bao nhiêu, nhận tại đâu, gán asset nào? | Bút toán ghi tăng tài sản đã hoàn tất |
| **Account assignment A** | Khoản mua được gán cho một **asset number/subnumber** nào? | Asset class hoặc tài khoản G/L |
| **Goods receipt** | Đã xác nhận nhận hàng/vật tư ở bước MM nào, định giá hay không? | Ngày bắt đầu khấu hao mặc nhiên |
| **Invoice verification** | Nhà cung cấp tính tiền, thuế và khoản phải trả bao nhiêu? | Đã trả tiền hoặc đã ghi tăng tài sản đúng mọi kỳ |
| **FI-AA asset posting** | Tài sản ghi nhận phát sinh acquisition/adjustment/retirement nào? | Chỉ nhìn số dư tài khoản G/L tổng hợp |
| **Posting date/fiscal period** | Giao dịch ghi vào sổ kế toán kỳ nào? | Document date hoặc ngày hàng về kho |
| **Asset value date/capitalization date** | Ngày giá trị liên quan FI-AA theo cấu hình là gì? | Luôn bằng ngày PO hoặc invoice |
| **Depreciation start date** | Khấu hao bắt đầu theo key, period control và area khi nào? | Tự động bằng ngày GR trong mọi hệ thống |
| **GR/IR balance** | Chênh giữa nhận hàng có định giá và hóa đơn đã được clear ra sao? | Số dư nguyên giá trong FI-AA |

### 2.2. Bốn nhóm số phải cân độc lập

1. **Số lượng:** ordered quantity, received net quantity, invoiced quantity và reversed/returned quantity.
2. **Giá trị hàng/tài sản:** PO net value, GR valuation, invoice net amount, APC postings và các chênh lệch được phép ghi tăng/giảm.
3. **Thuế và công nợ:** VAT được khấu trừ/không được khấu trừ, invoice gross, vendor open item, payment và GR/IR.
4. **FI-AA và sổ cái:** APC theo asset/depreciation area, accumulated depreciation, net book value (NBV), account balance theo ledger/area/currency.

Một cặp chứng từ MM đã khớp số lượng **không chứng minh nguyên giá FI-AA đúng**. Ngược lại, **APC đúng** vẫn có thể đi cùng vendor invoice bị ghi trùng hoặc GR/IR chưa clear. Vì thế phải giữ các phép đối chiếu thành **từng lớp**.

## 3. Chuẩn bị môi trường lab và dữ liệu chủ

### 3.1. Bộ dữ liệu thực hành chính

Giả sử doanh nghiệp có thông tin sau, chỉ dùng trong bài này:

| Thành phần | Giá trị minh họa | Vai trò |
| --- | --- | --- |
| Company code | **C100** | Sổ công ty mua tài sản |
| Plant mua hàng | **P100** | Thuộc C100 trong dữ liệu tổ chức của bài |
| Local currency | **VND** | Đơn vị đối chiếu kế toán |
| Supplier | **V-DEMO-01** | Nhà cung cấp đã có dữ liệu company code/purchasing organization hợp lệ |
| Asset class | **Z-MACH** | Nhóm máy móc theo cấu hình giả định |
| Asset number/subnumber | **AS-3001/0** | Đối tượng ghi tăng FI-AA đã tạo, chưa có APC đầu kỳ |
| Asset description | Máy đóng gói mẫu | Nhận diện vật lý |
| Depreciation area | **01** (khu vực sổ sách minh họa) | Truy giá trị APC, khấu hao và NBV; chỉ dùng nếu area 01 được cấu hình là area phù hợp |
| Useful life | **60 tháng** | Ví dụ phương pháp khấu hao đường thẳng |
| Cost center | **CC-PLANT** | Đối tượng chi phí khấu hao được duyệt nếu có |
| PO document/item | **PO-450001/10** | 1 EA, mua một máy |
| Net PO price | **120.000.000 VND** | Giá tài sản chưa thuế |
| VAT giả định | **10%, được khấu trừ toàn bộ** | Thuế không tính vào APC trong ca chính |
| Gross invoice | **132.000.000 VND** | Công nợ nhà cung cấp |
| Opening APC, accumulated depreciation | **0 VND** | Không có số dư lịch sử trên asset |

Các mã **C100/P100/AS-3001/0/PO-450001** là mã dùng cho bài thực hành, không phải giá trị SAP mặc định. Nếu môi trường có quy tắc tự cấp số, hãy ghi số **thực tế sinh ra** vào test evidence nhưng giữ nguyên logic kiểm tra. Không tạo tài sản hoặc bút toán thật trên môi trường production chỉ để hoàn thành lab.

### 3.2. Điều kiện trước khi test

| Nhóm | Điều kiện cần PASS | Nếu FAIL |
| --- | --- | --- |
| **Organizational assignment** | Plant P100 gắn đúng company code C100, purchasing org và valuation relevant setup hợp lệ | Không kết luận lỗi FI-AA khi PO đang sai tổ chức |
| **Asset master** | Asset AS-3001/0 thuộc C100, asset class phù hợp, không bị khóa post, có các thuộc tính và status cần thiết | Khắc phục master/authorization trước khi tạo PO |
| **Asset class / account determination** | Asset class được gán account determination và G/L APC/depreciation đúng với cấu hình FI-AA | GR/invoice có thể không tạo được bút toán AA hợp lệ |
| **Depreciation areas** | Area book/legal được khai báo phù hợp ledger, depreciation key, useful life và date controls | Báo cáo APC/khấu hao có thể khác kỳ vọng |
| **PO account assignment** | Category **A – Asset**, asset number/subnumber hợp lệ; item có flags GR/IR theo kịch bản | Bút toán có thể chạy vào inventory/expense thay vì asset |
| **MM/FI integration** | Account determination GR/IR/technical clearing nếu có; posting transaction types, account assignment và period controls | FI và FI-AA không khớp hoặc bị từ chối |
| **Vendor/tax** | Supplier hợp lệ, reconciliation account phù hợp, tax code đã được kiểm chứng | AP/tax sai dù APC đúng |
| **Quyền và môi trường** | Người thử có quyền tạo PO, GR, invoice và đọc FI-AA/FI; kỳ test mở; transport đã duyệt | Không dùng quyền quản trị để vượt lỗi |

**FI-AA account determination:** Trong nhiều hệ thống, tài khoản tài sản G/L được xác định từ **asset class → account determination key → các G/L APC, accumulated depreciation, depreciation expense và các tài khoản cần thiết**, có thể khảo sát bằng công cụ cấu hình như **AO90** ở môi trường hỗ trợ. **MM OBYC**, account assignment và **GR/IR** lại là nhánh tích hợp mua hàng. Không sửa một cặp BSX/GBB tùy tiện để giải quyết tất cả lỗi acquisition FI-AA; cần xác định nơi **tài khoản asset** thực sự được xác định trong luồng này.

### 3.3. Các khóa đối chiếu bắt buộc lưu

~~~text
Company code, fiscal year, ledger/depreciation area
Asset number + subnumber
PO number + item + account assignment
Material document + item + movement + posting date
Supplier invoice document + item + fiscal year + reference PO/GR
FI accounting document + G/L + debit/credit + currency + posting period
FI-AA asset transaction + transaction type + asset value date
GR/IR reference + vendor open item + tax code
Depreciation posting run + period + depreciation area + cost center
~~~

Không ghép dữ liệu chỉ bằng **số tiền bằng nhau**. Một PO có thể chia nhiều item, một item có nhiều lần GR/invoice, nhiều tài sản nhận phân bổ, và một acquisition có nhiều dòng theo depreciation areas/ledger. Khi truy bảng dữ liệu hoặc báo cáo, phải biết **grain là document header, document item, asset transaction hay G/L journal line** để không nhân đôi tiền.

## 4. Thiết kế hai nhánh thử nghiệm GR

| Điều kiện | **Lab V – Valuated GR** | **Lab N – Non-valuated GR** |
| --- | --- | --- |
| Mục đích | Kiểm chứng asset acquisition tại bước nhận hàng có giá trị | Kiểm chứng asset acquisition tại bước hóa đơn |
| PO account assignment | **A**, asset number/subnumber hợp lệ | **A**, asset number/subnumber hợp lệ |
| GR | Có, ghi lượng và **giá trị theo thiết kế** | Có, ghi lượng nhưng **không định giá** |
| Giá trị FI-AA dự kiến sau GR | Có thể xuất hiện APC/acquisition tương ứng GR | **Không** phát sinh APC chỉ từ non-valuated GR trong mô hình bài |
| Invoice | Clear GR/IR, tax, AP, xử lý chênh nếu có | Ghi tăng APC qua invoice, tax và AP theo cấu hình |
| GR/IR | Có thể phát sinh và được clear theo item khi invoice | Không mặc định có GR/IR giá trị do GR không định giá |
| Điểm xác minh quan trọng | Không ghi tăng **lần thứ hai** toàn bộ APC khi invoice giá bằng GR | Không ghi tăng asset quá sớm chỉ vì đã xác nhận GR |
| Ngoại lệ cần kiểm | Direct invoice, returns, nhiều GR, price difference, taxes | Invoice before GR nếu policy cho phép, direct invoice, invoice block |

**Hai nhánh là hai ca kiểm thử tách biệt:** không đổi cờ valued/non-valuated trên một PO đã phát sinh chứng từ rồi xem đó là một luồng mới. Tạo **PO/asset test riêng** hoặc reset dữ liệu kiểm thử theo quy trình hợp lệ, không lấy chứng từ cũ của nhánh V làm đầu vào nhánh N.

## 5. Lab V — Mua tài sản với goods receipt có định giá

### 5.1. V1 — Kiểm tra asset master trước khi tạo PO

Trên màn hình quản lý tài sản (ví dụ **AS03** hoặc Fiori app tương ứng), tra **AS-3001/0** tại company code **C100**:

- Asset class **Z-MACH**, mô tả máy đóng gói, organizational assignment và **depreciation area 01** phù hợp.
- G/L account determination có thể dẫn tới đúng tài khoản **APC tài sản**, tài khoản khấu hao lũy kế và chi phí khấu hao theo thiết kế.
- Useful life **60 tháng**, depreciation key hợp lệ, period control và **cost center CC-PLANT** nếu doanh nghiệp dùng cho hạch toán chi phí khấu hao.
- **Opening APC = 0**, accumulated depreciation = 0, chưa có acquisition đang chờ, không có asset posting block.
- Quy tắc tax/capitalization, account assignment và **ledger group** đã được kiểm tra.

**Bằng chứng:** asset number/subnumber, company code, class, depreciation parameters, ảnh/snapshot các vùng kiểm tra và thời điểm lấy dữ liệu. Người thử nghiệm không được sửa phương pháp khấu hao trên asset thật để làm số ví dụ khớp.

### 5.2. V2 — Tạo purchase order

Tạo PO trong quy trình Purchasing (ví dụ **ME21N** nếu được hỗ trợ):

| Trường PO | Giá trị test | Ý nghĩa |
| --- | --- | --- |
| Supplier | V-DEMO-01 | Đối tượng phải trả |
| Company code / plant | C100 / P100 | Đúng đơn vị mua |
| PO/item | PO-450001/10 | Khóa nguồn |
| Item description | Máy đóng gói mẫu | Theo yêu cầu mua tài sản |
| Quantity / UoM | **1 EA** | Nhận một thiết bị |
| Net price | **120.000.000 VND/EA** | Giá mua chưa thuế |
| Account assignment category | **A – Asset** | Điều hướng mua trực tiếp cho FI-AA |
| Asset/subnumber | **AS-3001/0** | Tài sản nhận acquisition |
| Goods receipt | **Có** | Nhận thiết bị qua MM |
| GR valuation | **Valuated**, nếu cấu hình cho phép và đúng quy trình | Ghi giá trị tại GR |
| Invoice receipt | **Có** | Tiếp nhận supplier invoice |
| Tax code | Mã được phê duyệt tương ứng giả định VAT 10% | Kiểm tra tại invoice |

Kiểm tra account assignment detail trên **PO item**, không chỉ header. Việc tài sản được viết trong free-text item description **không thay thế** account assignment A. PO có giá **120 triệu VND** chưa tự chứng minh đã tạo APC. Lưu approval/release status, change log và người duyệt.

### 5.3. V3 — Post goods receipt

Xác nhận giao thiết bị thật theo nghiệp vụ, post **GR** tham chiếu đúng PO/item, ví dụ trong **MIGO** nếu luồng hỗ trợ. Với ví dụ nhập hàng thông dụng có thể dùng **movement type 101**, nhưng phải xác nhận loại movement và flags của PO. Kiểm tra:

1. Received quantity **1 EA**, không có GR dư lượng hoặc đảo chứng từ.
2. Posting date nằm trong kỳ thử được mở; phân biệt document date và posting date.
3. Material document/GR reference trỏ đúng **PO-450001/10**.
4. Asset master **AS-3001/0** xuất hiện trong accounting/account assignment reference hoặc asset posting line phù hợp.
5. **GR valuation 120.000.000 VND** và journal đi đúng đối ứng theo thiết kế; nếu hệ thống sử dụng technical clearing, đối chiếu cả dòng trung gian chứ không ép raw journal giống bảng giản lược.

### 5.4. V4 — Đối chiếu ngay sau GR, trước invoice

Với **mô hình minh họa** có ghi tăng tại valued GR, hiệu ứng kế toán tổng quát ở local currency:

| Sự kiện GR | Nợ VND | Có VND | Vai trò |
| --- | ---: | ---: | --- |
| Ghi tăng APC tài sản **AS-3001/0** | **120.000.000** | – | Tăng giá trị tài sản |
| Ghi nhận GR/IR clearing | – | **120.000.000** | Nghĩa vụ nhận hàng chờ hóa đơn |
| **Tổng theo hiệu ứng nghiệp vụ** | **120.000.000** | **120.000.000** | Cân |

Đây là **hiệu ứng ròng theo nghiệp vụ**, không phải cam kết rằng mọi bản SAP sinh đúng hai dòng accounting document như vậy. **S/4HANA New Asset Accounting** có thể dùng **technical clearing account for integrated asset acquisitions**, các dòng operation và valuation/ledger-specific postings để nối hạch toán FI với asset subledger. Khi đối chiếu raw journal, phải làm rõ technical clearing được ghi đối ứng và đã cân theo đúng phạm vi, thay vì coi sự xuất hiện của tài khoản kỹ thuật là lỗi.

Trước khi nhập hóa đơn, kiểm tra:

- **FI-AA APC tại area 01:** có thể hiện **120.000.000 VND** theo giả định valued GR; xem transaction type, asset value date và trạng thái post.
- **FI G/L APC:** tăng tương ứng trên tài khoản xác định cho **area/ledger phù hợp**.
- **GR/IR:** tồn số dư liên quan item **Có 120.000.000 VND** đang chờ invoice theo ví dụ.
- **Vendor AP:** **chưa** tự phát sinh khoản công nợ nhà cung cấp từ riêng GR này, trừ luồng đặc thù được thiết kế.
- **Input VAT:** chưa tự coi là đã post đủ **12.000.000 VND** từ GR nếu tax thuộc invoice.
- **Depreciation:** không mặc định đã có chi phí khấu hao chỉ vì asset đã nhận; kiểm tra kỳ và bước posting khấu hao riêng.

### 5.5. V5 — Post supplier invoice (invoice verification)

Nhập hóa đơn cùng PO/GR trong **MIRO** hoặc ứng dụng supplier invoice phù hợp:

- Net invoice **120.000.000 VND**.
- Input VAT giả định **10% = 12.000.000 VND**, được khấu trừ toàn bộ.
- Gross vendor payable = **132.000.000 VND**.
- Đúng supplier, company code C100, PO/item, GR reference khi áp dụng **GR-based invoice verification**, document date, posting date, currency và tax code.
- Không có invoice price/quantity difference, credit memo, delivery cost hoặc prior invoice.

Hiệu ứng invoice trong ví dụ:

| Sự kiện invoice | Nợ VND | Có VND | Diễn giải |
| --- | ---: | ---: | --- |
| Clear GR/IR | **120.000.000** | – | Giảm clearing của item đã GR |
| Thuế đầu vào được khấu trừ | **12.000.000** | – | Theo tax code hợp lệ |
| Vendor reconciliation/AP | – | **132.000.000** | Công nợ phải trả |
| **Tổng** | **132.000.000** | **132.000.000** | Cân |

Ở nhánh V, **không ghi thêm một lần acquisition 120.000.000 VND** chỉ vì invoice đã được post, nếu giá invoice trùng GR và các điều kiện khác đúng. Kiểm tra **APC sau invoice vẫn bằng 120 triệu**, trừ khi hệ thống tạo điều chỉnh hợp lệ do giá, thuế, phụ phí hoặc đặc tính định giá khác.

### 5.6. V6 — Biên bản đối chiếu nhánh V

| Chỉ tiêu | Sau PO | Sau valued GR | Sau invoice cùng giá |
| --- | ---: | ---: | ---: |
| Received quantity ròng | 0 EA | **1 EA** | **1 EA** |
| Invoiced quantity | 0 EA | 0 EA | **1 EA** |
| FI-AA APC phát sinh trong ca | **0** | **120.000.000** | **120.000.000** |
| GR/IR liên quan item, số dư Có | 0 | **120.000.000** | **0** |
| Input VAT được post | 0 | 0 | **12.000.000** |
| Vendor payable chưa thanh toán | 0 | 0 | **132.000.000** |
| Khấu hao đã post, nếu chưa chạy kỳ | 0 | 0 | **0** |

Các dòng trong bảng là **kỳ vọng từ giả định của lab**, không là số tiêu chuẩn bắt buộc trong mọi tenant SAP. **PASS** khi mỗi giá trị và chứng từ nguồn/FI-AA có thể truy ra theo đúng nhánh này, không có hạch toán asset trùng tại invoice và không có technical clearing chưa cân do lỗi. Nếu kỳ vọng khác thực tế, kiểm tra cấu hình trước khi kết luận FAIL.

## 6. Lab N — Mua tài sản với goods receipt không định giá

### 6.1. Dữ liệu ca độc lập

Sử dụng **asset AS-3002/0** mới, company code C100, asset class Z-MACH và depreciation policy tương đương nhưng chưa có nguyên giá; PO **PO-450002/10**, **1 EA × 60.000.000 VND**, có GR **non-valuated** đúng thiết kế. Thuế giả định **10% được khấu trừ**, invoice net 60 triệu và gross **66 triệu VND**. Không sử dụng lại asset/PO của Lab V để tránh cộng dồn hai ca.

### 6.2. N1 — Tạo PO và nhận hàng không định giá

PO phải có **account assignment A → AS-3002/0** và cờ GR **non-valuated**. Post GR 1 EA, ghi rõ material document và ngày nhận. Trong mô hình lab này:

- **Received quantity = 1 EA**, PO history thể hiện hàng đã nhận.
- **FI-AA APC = 0 VND** ngay sau GR, vì GR không được định giá.
- **Không dùng GR không định giá để tạo doanh thu hoặc chi phí khấu hao**.
- Không suy rằng **GR/IR đã phát sinh Có 60 triệu VND** chỉ vì có material document; phải xem hạch toán thực tế.

Nếu thấy asset ghi tăng ở bước này, kiểm tra PO flags, loại GR, luồng tích hợp và các tài liệu/postings khác trước khi nói non-valuated GR đã “lỗi”.

### 6.3. N2 — Nhập invoice và đối chiếu acquisition

Khi post invoice **60.000.000 VND net + 6.000.000 VND input VAT**, hệ thống trong **mô hình mua tài sản trực tiếp này** ghi tăng acquisition qua invoice. Hiệu ứng tổng quát:

| Dòng nghiệp vụ invoice | Nợ VND | Có VND |
| --- | ---: | ---: |
| Ghi tăng APC AS-3002/0 | **60.000.000** | – |
| Thuế đầu vào khấu trừ | **6.000.000** | – |
| Vendor payable | – | **66.000.000** |
| **Tổng** | **66.000.000** | **66.000.000** |

Cấu trúc thực tế có thể có **technical clearing** ở phiên bản New Asset Accounting, hoặc cách xử lý khác tùy configuration. Không ép ghi Nợ **GR/IR 60 triệu** nếu nhánh non-valuated không tạo GR/IR có giá trị. Kiểm tra FI-AA transaction type, asset value date và FI G/L APC; **asset acquisition tại invoice**, không phải tại PO hay non-valuated GR.

### 6.4. N3 — So sánh với nhánh V

| Thời điểm | Lab V (AS-3001) | Lab N (AS-3002) |
| --- | --- | --- |
| Sau PO | Chưa tăng APC | Chưa tăng APC |
| Sau GR | **Tăng APC 120 triệu** | **APC vẫn 0** |
| Sau invoice | APC vẫn 120 triệu khi không có chênh | **Tăng APC thành 60 triệu** |
| VAT đầu vào giả định | 12 triệu khi invoice | 6 triệu khi invoice |
| GR/IR sau invoice khớp đủ | 0 | Không mặc định có GR/IR trị giá 60 triệu |
| Vendor payable | 132 triệu | 66 triệu |

Nếu báo cáo tổng FI-AA cho công ty C100 chứa cả hai asset sau khi chạy **cả hai lab**, tổng APC tăng là **180.000.000 VND**; tuy nhiên đây là **hai ca độc lập**. Khi chấm từng bài kiểm thử, **không cộng** 120 và 60 triệu vào cùng một asset hoặc cùng một PO để diễn giải sự khác nhau giữa GR có/không định giá.

## 7. Đối chiếu FI-AA, FI G/L và các depreciation areas

### 7.1. Đọc đúng tài sản và transaction

Sử dụng công cụ xem master/line items như **AS03**, **AW01N (Asset Explorer)** hoặc các Fiori apps tương ứng. Với từng asset, ghi:

| Dữ liệu FI-AA | Câu hỏi kiểm chứng |
| --- | --- |
| Asset number/subnumber, company code | Có đúng asset được gán ở PO item? |
| Asset class/account determination | APC được dẫn vào nhóm G/L tài sản phù hợp? |
| Transaction type | Đây là acquisition, adjustment, transfer, retirement hay reversal? |
| Asset value date và posting period | Ngày giá trị tài sản và kỳ FI có được xác định đúng? |
| Depreciation area / ledger | Số APC, depreciation và NBV đang xét thuộc khu vực định giá nào? |
| APC đầu kỳ, biến động, cuối kỳ | Có double posting hoặc thiếu acquisition không? |
| Planned versus posted depreciation | Chi phí đã được ghi sổ hay chỉ được tính kế hoạch? |
| Accumulated depreciation và NBV | Có khớp chính sách depreciation key/period control? |

**Không cộng giá trị của nhiều depreciation areas** thành tổng nguyên giá pháp nhân. Mỗi area có thể trình bày **một valuation view** của cùng một asset (ví dụ book, tax, group) và dùng phương pháp/ledger/currency khác nhau. Cần so đúng **area/ledger/currency** với tài khoản FI tương ứng, không nhân đôi APC vì có hai areas.

### 7.2. FI-AA khác tài khoản G/L APC thế nào?

- **FI-AA subledger:** theo asset number/subnumber, transaction type, depreciation area, value date, capitalization/adjustment và depreciation.
- **FI Universal Journal hoặc sổ FI tương ứng:** theo company code, G/L, ledger, fiscal period, currency, debit/credit và các reference.
- **MM purchasing/invoice:** theo PO/item, material document, supplier invoice, GR/IR và tax.

Một G/L APC của asset class có thể tổng hợp **nhiều tài sản**; không đối chiếu số dư G/L 211xxx của toàn công ty với riêng AS-3001 rồi kết luận chênh. Thực hiện **asset-level → account determination → G/L account/ledger** và so trong **cùng phạm vi**, đồng thời tách khoản tăng kỳ, chuyển nội bộ, thanh lý, điều chỉnh và số dư đầu kỳ.

### 7.3. Tài khoản kỹ thuật trong New Asset Accounting

Trong một số mô hình **SAP S/4HANA New Asset Accounting**, mua tài sản qua MM là **integrated acquisition**, có thể dùng **technical clearing account** để phối hợp phần **operational posting** và phần **asset valuation posting**. Các postings có thể tạo thêm dòng hoặc documents ở ledger/accounting principle liên quan. Vì vậy:

1. Đọc **bút toán thô**, không chỉ hai dòng net-effect đã minh họa.
2. Phân loại **operational vs valuation postings** theo reference, ledger/group và cơ chế phiên bản đang dùng.
3. Kiểm tra **technical clearing** cân đúng phạm vi và có bút toán đối ứng; không xem nó là supplier payable hoặc GR/IR.
4. Đối chiếu **tổng APC FI-AA** với **G/L APC** theo ledger/area/currency, loại ảnh hưởng số dư khác và chênh lệch hợp lệ.

Nếu technical clearing tồn số dư bất thường, không post một manual G/L tùy tiện để làm tròn; phải truy transaction nguồn, failed postings, area/ledger, account determination và lỗi tích hợp trước.

### 7.4. Khấu hao không phải giá trị invoice

Giả sử AS-3001 có APC **120 triệu**, không có salvage value theo mô hình giả lập, useful life **60 tháng**, phương pháp đường thẳng. **Mức khấu hao tháng lý thuyết cho một tháng đủ điều kiện = 120.000.000 / 60 = 2.000.000 VND**. Tại thời điểm **ngay sau invoice**, không tự kết luận đã có accumulated depreciation **2 triệu**; nó phụ thuộc:

- **Depreciation key, base method, period control, asset value/capitalization/start date**.
- Có **tháng đủ điều kiện khấu hao** theo luật/kế toán của area đang xét hay không.
- Job **depreciation calculation/posting** đã chạy trong kỳ tương ứng chưa.
- Useful life, depreciation terms, capitalization status, change history và rounding.

Trong một bài test phụ **giả định** asset bắt đầu khấu hao trọn một tháng và job đã post đủ **2.000.000 VND**:

| Thành phần tại area book giả định | Giá trị VND |
| --- | ---: |
| APC | **120.000.000** |
| Accumulated depreciation sau một tháng đủ điều kiện | **2.000.000** |
| Net book value (NBV) | **118.000.000** |
| Depreciation expense trong kỳ | **2.000.000** |

Chi phí khấu hao thường được ghi vào **depreciation expense G/L** và có thể mang **cost center CC-PLANT**; đối ứng là **accumulated depreciation G/L** theo cấu hình. Không coi khoản **2 triệu** là khoản trừ vào vendor payable hoặc GR/IR. Nếu khấu hao theo kỳ thực tế khác phép chia đều, xác định rule và lịch của area trước khi ghi FAIL.

## 8. Các biến thể bắt buộc kiểm thử trước khi nghiệm thu

### 8.1. Giá hóa đơn khác giá khi GR

Giả sử **Lab V** vẫn GR có định giá **120.000.000 VND**, nhưng invoice sau đó có giá chưa thuế **123.000.000 VND**, VAT giả định được khấu trừ **10% = 12.300.000 VND**, gross payable **135.300.000 VND**.

~~~text
GR/IR đã ghi Có tại GR:      120.000.000 VND
Net invoice:                 123.000.000 VND
Chênh net invoice - GR:        3.000.000 VND
Input VAT tại invoice:        12.300.000 VND
Vendor payable:             135.300.000 VND
~~~

**Không mặc định** khoản **3 triệu** luôn vào nguyên giá tài sản hoặc luôn vào tài khoản **price difference**. Điều đó phụ thuộc loại asset acquisition, cách xử lý **invoice price difference**, cấu hình MM/FI-AA, tình trạng capitalization/asset, chi phí đủ điều kiện và kiến trúc hạch toán. Kiểm thử phải xác định một trong các kết quả hợp lệ:

- Có **acquisition adjustment** tại asset: FI-AA APC tăng từ **120 → 123 triệu VND** nếu đúng cấu hình và chính sách; đối chiếu transaction type và G/L.
- Có khoản chênh ghi vào một **G/L/đối tượng khác** đúng thiết kế: FI-AA APC có thể giữ **120 triệu**, nhưng FI phải giải trình 3 triệu ở nơi xử lý chênh.
- Chứng từ bị **block/reject** vì tolerance hoặc nguyên nhân nghiệp vụ: không coi đây là posting thành công; phải xử lý theo quy trình rồi mới so giá trị.

Trong mọi nhánh, **invoice net + VAT = gross 135,3 triệu** và cần xác minh **GR/IR đã clear đúng giá trị hợp lệ**. Không tự post một journal nợ asset 3 triệu để “sửa” hệ thống khi chưa phân loại được cơ chế chênh.

### 8.2. Goods receipt một phần và invoice một phần

Thử nghiệm riêng với PO **2 EA × 60 triệu VND/EA** gán cho asset/nhóm asset theo chính sách phù hợp; nhận trước **1 EA**, sau đó nhận EA còn lại:

| Bước | Số lượng đã GR ròng | Giá trị GR lũy kế ở nhánh có định giá |
| --- | ---: | ---: |
| PO đã tạo | 0 EA | 0 VND |
| GR lần 1 | 1 EA | **60.000.000 VND** |
| GR lần 2 | 2 EA | **120.000.000 VND** |

Nếu cả hai thiết bị được vốn hóa vào **hai assets riêng**, phải thiết kế **PO account assignment/multiple account assignment, split theo tỷ lệ/số lượng hoặc tách items** tương thích và xác minh từng asset. Không tự áp dụng toàn bộ **120 triệu** vào một asset nếu thiết kế yêu cầu phân bổ **60/60 triệu**. Với **GR-based invoice verification**, invoice phải trỏ đúng các lần GR liên quan; invoice chỉ một phần có thể để lại **GR/IR open balance** hợp lệ.

### 8.3. Đảo GR, hủy invoice và credit memo

Test các thao tác phù hợp với trạng thái:

1. **Reversal GR** khi chưa có invoice: nếu GR đã làm tăng APC, reversal hợp lệ thường cần **đảo lại đúng acquisition** và GR/IR liên quan; số lượng và giá trị ròng phải về 0 nếu toàn bộ GR bị đảo.
2. **Invoice cancellation/reversal**: kiểm tra supplier liability, tax, GR/IR và asset adjustment nếu invoice là điểm ghi tăng hoặc có chênh; không chỉ xóa AP mà quên FI-AA.
3. **Credit memo sau invoice**: xác định khoản giảm giá có ảnh hưởng **APC** hay account khác theo thiết kế; phải truy document reference, date, tax code và asset transaction.
4. **Return/credit sau đã có depreciation**: xác định điều chỉnh nguyên giá và khấu hao theo quy tắc FI-AA; không đảo thủ công toàn bộ depreciation lịch sử trừ khi đúng nghiệp vụ và được phê duyệt.

Hệ thống có thể ngăn đảo GR đã được invoiced hoặc đòi xử lý chứng từ phụ thuộc trước; thứ tự thực tế phải theo ứng dụng và cấu hình. **Không xóa chứng từ nguồn** để tạo lại luồng có vẻ sạch; sử dụng các bước reversal/correction có lưu dấu vết.

### 8.4. Thuế không được khấu trừ, chi phí vận chuyển và lắp đặt

Trong ca chính, VAT **12 triệu** được giả định **khấu trừ toàn bộ**, nên không thuộc APC. Nếu có **VAT không được khấu trừ**, thuế có thể được xử lý như một phần cost/asset theo tax code, account assignment, chính sách và quy định áp dụng. Vì vậy:

- So **tax base**, tax amount, deductible percentage và GL tax/cost/asset.
- Nếu chi phí **vận chuyển, lắp đặt, chạy thử** đủ điều kiện vốn hóa, có thể phát sinh **additional acquisition cost** qua PO/invoice hoặc asset posting phù hợp; phải kiểm tra nguyên giá và đối tượng asset.
- Nếu khoản phí **không đủ điều kiện vốn hóa**, xử lý expense theo policy, không ghi tăng asset chỉ vì cùng supplier.
- Việc đổi tax code sau khi invoice đã post **không tự điều chỉnh lại FI-AA**; cần quá trình correction có kiểm soát.

Để tránh kết luận sai, luôn so APC với **định nghĩa chi phí được vốn hóa đã phê duyệt**, không đơn giản bằng gross amount trên invoice.

### 8.5. Asset under construction (AuC) và nghiệm thu tài sản

Nếu máy móc cần lắp đặt nhiều tháng trước khi sẵn sàng sử dụng, doanh nghiệp có thể dùng **asset under construction** hoặc **investment measure** theo thiết kế. PO có thể thu thập chi phí lên AuC/order/WBS thay vì trực tiếp lên final fixed asset. Việc **settlement/transfer và capitalization** sang tài sản cuối cùng có các điều kiện và ngày giá trị riêng. Không ép lab mua **final asset trực tiếp** cho mọi dự án đầu tư; đặc biệt không mặc định asset đang lắp đặt phải khấu hao ngay theo cùng phương pháp với máy đã đưa vào sử dụng.

### 8.6. Asset là hàng hóa hay dịch vụ?

PO mua **thiết bị hữu hình** có thể có GR, nhưng **dịch vụ lắp đặt hoặc phần mềm** có thể đi qua service entry/invoice khác, không dùng material GR 101 giống hàng vật lý. Với từng item, phải phân biệt:

- **Stock material:** thường vào inventory khi GR, khác với PO account-assigned asset.
- **Account-assigned asset:** nhận vào asset trực tiếp nếu chính sách/cấu hình phù hợp.
- **Service hoặc external processing:** có thể dùng service entry sheet hoặc invoice theo hợp đồng.
- **AuC/order/WBS:** nhận chi phí trước rồi mới settlement/transfer đến final asset.

Chỉ một **dòng mô tả “equipment”** trên PO không chứng minh đúng bản chất asset accounting; quyết định ở **account assignment, master, valuation/capitalization policy và actual postings**.

## 9. Kiểm tra cấu hình khi kết quả không như dự kiến

### 9.1. Xác định đúng lớp lỗi

~~~mermaid
flowchart TD
    A["Sai lệch mua asset qua MM"] --> B{"PO item có account assignment A và asset hợp lệ?"}
    B -->|"Không"| C["Kiểm PO category, asset master, company code, status"]
    B -->|"Có"| D{"GR là valued hay non-valuated?"}
    D -->|"Valued"| E["Kiểm GR value, acquisition FI-AA, GR/IR, technical clearing"]
    D -->|"Non-valuated"| F["Kiểm quantity GR, không kỳ vọng APC từ GR"]
    E --> G{"Invoice đã post đúng và khớp PO/GR?"}
    F --> G
    G -->|"Chưa"| H["Kiểm invoice block, tax, price, quantity, posting date"]
    G -->|"Có"| I{"APC/GL có đúng giá trị, area và ledger?"}
    I -->|"Không"| J["AA account determination, posting rules, price difference, area mapping"]
    I -->|"Có"| K{"Depreciation đã post đúng kỳ?"}
    K -->|"Không"| L["Asset date, depreciation key, useful life, period control, run log"]
    K -->|"Có"| M["PASS theo bằng chứng và reconciliations"]
~~~

### 9.2. Bảng nguyên nhân theo triệu chứng

| Triệu chứng | Nguồn kiểm chứng ưu tiên | Hướng điều tra |
| --- | --- | --- |
| PO không cho chọn category A | PO item category, field selection, account assignment customizing, organization | Kiểm cấu hình Purchasing và policy, không thay thành category K để vượt lỗi |
| PO yêu cầu asset number nhưng không chọn được | Asset master status, company code, asset class, valid combination, authorization | Xác minh asset tồn tại/hợp lệ, không gán asset thuộc công ty khác |
| GR có định giá nhưng FI-AA không ghi tăng | PO flags, GR document/status, account assignment và accounting interface | Xem actual FI/AA postings và errors trước khi sửa |
| GR không định giá nhưng FI-AA tăng giá trị bất ngờ | Posting khác cùng asset, cấu hình PO, invoice/direct acquisition | Tách chứng từ nguồn thực sự phát sinh acquisition |
| Asset APC ghi tăng hai lần | GR và invoice cùng được tính như hai acquisition, duplicate interface hoặc report join | Truy transaction type và reversal; không cộng gross transactions đã đảo |
| G/L APC sai | Asset class/account determination, AO90 nếu áp dụng, FI mapping và ledger | Kiểm FI-AA posting với G/L theo area, không chỉ MM OBYC |
| GR/IR còn dư dù invoice đủ | GR/invoice quantity, amount, currency, price difference, assignment và reversal | Reconcile từng PO item/GR reference, xác định khoản chưa clear |
| Technical clearing còn dư | FI-AA integrated posting, failure, ledger/area và technical account config | Đọc đầy đủ operation/valuation postings, không bù tay |
| VAT đúng nhưng asset APC quá lớn | Non-deductible tax, freight capitalization hoặc ghi trùng tax | Kiểm tax code/cost components và điều kiện vốn hóa |
| APC đúng nhưng NBV khác kỳ vọng | Planned vs posted depreciation, useful life, method, capitalization date | So area, year/period và depreciation postings |
| G/L balance và FI-AA tổng lệch | Scope asset class/G/L khác, ledger, currency, period, adjustment/retirement | Chạy reconciliation cùng phạm vi và tìm asset line items |
| Invoice khác giá GR nhưng không tạo APC adjustment | Cấu hình xử lý price difference, valuation, invoice block và capitalization rules | Xem difference G/L, FI-AA adjustment hoặc log reject |
| Mua AuC nhưng asset cuối chưa có nguyên giá | Chưa settlement/transfer hoặc project chưa nghiệm thu | Kiểm investment measure/AuC và trạng thái capitalization |
| GR/invoice đúng nhưng thiếu công nợ phải trả | Invoice chưa post, special posting, vendor reconciliation hoặc payment đã clear | Truy FI vendor open item và clearing document |
| Depreciation expense không có cost center | Asset organizational master, CO assignment, G/L/cost element và derivation | Xác định nguồn cost center và validity theo ngày |
| Asset nằm sai company code | PO/company/plant ↔ asset mismatch, master hoặc mapping sai | Dừng luồng và sửa theo phê duyệt; không ép post liên company |

### 9.3. Ranh giới các cấu hình không được đánh đồng

| Lớp | Quy tắc chính | Chủ thể thường phụ trách |
| --- | --- | --- |
| **MM Purchasing** | Account assignment category, item/account assignment, goods receipt, invoice verification, release strategy | MM Functional và procurement |
| **MM valuation / GR/IR** | GR có/không định giá, GR/IR, movement transaction/event keys và account mapping | MM/FI integration |
| **FI-AA** | Asset class, account determination, transaction types, depreciation areas, capitalization, depreciation | FI-AA Functional và asset accountant |
| **FI-GL/AP/Tax** | G/L master, vendor reconciliation, tax determination, posting period, currencies | FI GL/AP và tax |
| **CO** | Cost center của depreciation, internal order/WBS/AuC nếu có | CO/PS và project owner |
| **Authorization / controls** | Quyền tạo/sửa asset/PO, post GR/invoice, khóa kỳ, audit | Security/GRC và kiểm soát nội bộ |

**Không đồng nhất:** account assignment category **A** trên PO **không phải** asset class **Z-MACH**, và **không phải** G/L APC. Một asset master có thể gán tới nhiều account determination rules theo class/area/configuration, còn một PO chỉ ra **asset cụ thể** cần ghi tăng. Kiểm thử phải thấy cả **đối tượng asset** và **tài khoản kế toán**.

## 10. Quy trình đối chiếu và lập bằng chứng sau mỗi bước

### 10.1. Trình tự xác minh “nguồn → FI-AA → FI”

1. **PO header/item:** Truy supplier, company code, plant, material/service description, quantity, net price, account assignment **A**, asset number/subnumber, flags GR/invoice và trạng thái duyệt. Ghi lại PO item là **nguồn có giá trị cam kết**, chưa phải acquisition.
2. **GR/material document:** Truy received quantity, posting date, movement/reversal, PO history và trạng thái valuated/non-valuated. Với valued GR, truy accounting document và asset posting; với non-valuated GR, giải thích lý do chưa có acquisition.
3. **Invoice verification:** Truy supplier invoice number/year, invoice reference PO/GR, net value, tax code/base/amount, gross, posting date, currency, payment block và invoice status. Không nhầm invoice được tạo nhưng chưa post với FI/AP đã ghi sổ.
4. **FI-AA:** Truy asset line item tại đúng asset/subnumber, transaction type, value date, APC/accumulated depreciation/NBV theo depreciation area.
5. **FI-GL/AP:** Truy accounting document/item, APC account, vendor reconciliation, GR/IR, tax, price difference và technical clearing nếu có; phân biệt **operational journal lines** với các dòng valuation/ledger-specific.
6. **Depreciation:** Truy planned/posted depreciation, depreciation key, useful life, period control và job log. Nếu chưa tới kỳ hoặc chưa chạy job, ghi “not yet posted” thay vì gắn FAIL.
7. **Đóng đối chiếu:** So actual với expected **theo từng thời điểm và currency**; ghi sai lệch số, nguồn gốc, người chịu trách nhiệm, cách sửa và trạng thái retest.

### 10.2. Mẫu bảng reconciliation một asset

| Trường | Giá trị Lab V sau invoice | Cần xác minh |
| --- | --- | --- |
| Company code | C100 | FI-AA, PO, vendor invoice đều cùng company code |
| Asset | AS-3001/0 | Không gán nhầm số hoặc subnumber |
| PO/item | PO-450001/10 | Truy PO history và account assignment |
| GR quantity, net | 1 EA; 120.000.000 VND | Không có reverse và không nhân đôi dòng |
| Invoice quantity, net | 1 EA; 120.000.000 VND | Cùng PO/GR item hợp lệ |
| Input VAT | 12.000.000 VND | Tax code và G/L thuế đúng |
| Vendor payable | 132.000.000 VND Có | Supplier reconciliation G/L và open item đúng |
| GR/IR sau invoice | 0 VND | Đã clear đủ theo item |
| Asset APC tại area book | 120.000.000 VND | Đã ghi acquisition một lần, đúng type/area |
| FI APC G/L change | 120.000.000 VND Nợ ròng | So cùng ledger, account, period, currency |
| Accumulated depreciation trước job | 0 VND trong giả định | Không kết luận khấu hao đã post |
| Technical clearing | Cân theo thiết kế | Không nhìn một dòng clearing rồi đoán lỗi |
| Evidence references | Mã chứng từ thực tế | Có thể mở lại từng nguồn và raw journal |

### 10.3. Phép tính và nguyên tắc tổng hợp

~~~text
Net received quantity = valid GR quantity - valid GR reversals/returns
Net invoiced quantity = valid invoice quantity - credit/reversal quantity
Net acquisition / APC change
  = tổng FI-AA acquisition postings hợp lệ
  - reversal/retirement/transfer-out liên quan
  + acquisition adjustments theo chính sách

APC closing = APC opening + APC additions/adjustments - decreases/transfers
NBV = APC (và các valuation components liên quan theo area)
      - accumulated depreciation/impairment theo area
Vendor open amount = invoices/credit postings - payments/clearing liên quan
GR/IR residual = valued GR/IR postings net of invoice clearing/adjustments
~~~

**Không coi công thức mô phỏng là công thức tính khấu hao tiêu chuẩn của mọi SAP depreciation key.** FI-AA có nhiều transaction types và depreciation areas, chính sách impairment/retirement, các adjustment giá trị; cần sử dụng sign và thuật ngữ của báo cáo tương ứng. Nếu report asset có nhiều dòng acquisition và reversal, phải tính **giá trị ròng** chứ không cộng tất cả dòng phát sinh dương.

### 10.4. Ma trận pass/fail theo checkpoint

| Checkpoint | PASS khi | FAIL / BLOCKED khi |
| --- | --- | --- |
| Cấu hình và asset master | Có đủ master/config để chạy đúng kịch bản | Thiếu asset class/area, asset khóa, lệch company code → BLOCKED |
| PO | Category A, asset và net price đúng; PO released | Asset ở text nhưng assignment sai → FAIL |
| Valuated GR | GR post hợp lệ và APC phát sinh đúng số/asset khi cấu hình yêu cầu | GR đã post nhưng APC sai hoặc trùng → FAIL |
| Non-valuated GR | Lượng đã nhận, chưa có APC từ riêng GR | Có acquisition ngoài dự kiến chưa giải thích → FAIL |
| Supplier invoice | AP, VAT, GR/IR/asset adjustment khớp nguồn | Invoice chưa post nhưng test ghi PASS → FAIL |
| FI-AA ↔ FI G/L | Cùng area/ledger/currency/period, số ròng giải thích được | So khác area/currency hoặc technical clearing chưa xác định → chưa đạt |
| Depreciation | Phương pháp, start date, kỳ và posted amount được chứng minh | Chưa chạy job nhưng kết luận 0 = đúng/sai vô điều kiện → chưa đạt |

## 11. Bài thực hành độc lập

### 11.1. Đề bài

Trong môi trường test, company code **C200** mua máy **AS-9001/0** qua PO **PO-TEST-009/10**, account assignment **A**, nhận **1 EA** với **valuated GR**. Giá trên PO/giá trị GR được ghi nhận là **96.000.000 VND**, không có số dư APC trước đó. Hóa đơn được post sau GR với giá **100.000.000 VND chưa thuế**, input VAT **10% giả định, được khấu trừ toàn bộ**. Giả sử một quy tắc FI-AA/MM được phê duyệt trong bài đã thiết lập **toàn bộ chênh giá net invoice so với GR là acquisition adjustment vào chính asset**; không có freight, foreign currency, payment, invoice block, reversal, material ledger khác hoặc rounding ngoài điều đã nêu.

Giả định thêm depreciation area book của tài sản dùng **straight-line 50 tháng**, không có giá trị thu hồi, một kỳ **đủ điều kiện khấu hao trọn tháng** theo period control và job depreciation đã post thành công sau khi nguyên giá được điều chỉnh thành giá trị cuối của ca.

**Yêu cầu:**

1. Tính APC tăng tại **GR**, phần adjustment APC từ **invoice** và APC sau invoice.
2. Tính input VAT, vendor payable và số dư GR/IR dự kiến khi toàn bộ item đã được invoice/clear hợp lệ.
3. Tạo một sơ đồ bút toán **theo hiệu ứng nghiệp vụ** và giải thích vì sao raw journal có thể có thêm technical clearing.
4. Tính accumulated depreciation sau **một tháng đủ điều kiện**, NBV và xác định **ngày** nào bắt buộc phải kiểm trước khi xác nhận depreciation amount.
5. Nếu asset master có cost center của một công ty khác, cần xử lý vấn đề thuộc lớp nào? Có nên mở G/L kế toán để vượt lỗi?

### 11.2. Đáp án tự đối chiếu

| Chỉ tiêu | Phép tính | Kết quả |
| --- | --- | ---: |
| APC sau valued GR | Giá trị GR | **96.000.000 VND** |
| Chênh net invoice − GR | 100.000.000 − 96.000.000 | **4.000.000 VND** |
| Acquisition adjustment giả định tại invoice | Phần chênh đủ điều kiện vốn hóa | **4.000.000 VND** |
| **APC sau invoice** | 96.000.000 + 4.000.000 | **100.000.000 VND** |
| Input VAT | 100.000.000 × 10% | **10.000.000 VND** |
| Gross vendor payable | 100.000.000 + 10.000.000 | **110.000.000 VND** |
| GR/IR sau clear đầy đủ item | 96.000.000 Có tại GR và 96.000.000 Nợ tại invoice | **0 VND** |
| Depreciation một tháng đủ điều kiện | 100.000.000 / 50 | **2.000.000 VND** |
| NBV sau một tháng, không có khoản khác | 100.000.000 − 2.000.000 | **98.000.000 VND** |

Bút toán **theo hiệu ứng ròng**:

| Thời điểm | Nợ VND | Có VND |
| --- | ---: | ---: |
| **GR:** Ghi tăng APC asset | 96.000.000 | – |
| **GR:** Có GR/IR | – | 96.000.000 |
| **Invoice:** Clear GR/IR | 96.000.000 | – |
| **Invoice:** Ghi acquisition adjustment asset | 4.000.000 | – |
| **Invoice:** VAT được khấu trừ | 10.000.000 | – |
| **Invoice:** Vendor payable | – | 110.000.000 |

Tổng nhóm **GR** cân **96 triệu mỗi bên**, tổng nhóm **invoice** cân **110 triệu mỗi bên**. Nếu New Asset Accounting dùng technical clearing, chứng từ thực tế có thể gồm thêm các dòng **trung gian** và ledger-specific postings; vẫn phải giải thích được hiệu ứng ròng và số dư tài khoản kỹ thuật.

Để xác nhận khấu hao **2 triệu**, kiểm tra **asset value date, capitalization date, depreciation start date/period control, depreciation key, area, posting period và depreciation job**. Nếu chỉ thấy **planned depreciation** 2 triệu nhưng chưa post, **accumulated depreciation trên FI có thể chưa tăng**; không ghi NBV đã post **98 triệu** khi chưa có bằng chứng thực tế.

**Cost center thuộc công ty khác** là vấn đề **master data/organizational assignment và CO derivation**, không phải lý do đổi bừa G/L APC hay gỡ account control. Xác minh controlling area, cost center validity và chính sách cross-company; sửa asset assignment theo quy trình được duyệt, retest depreciation/cost allocation khi cần.

### 11.3. Lỗi tính thường gặp trong bài

- Lấy **gross invoice 110 triệu** làm APC mặc dù VAT giả định khấu trừ: sai **10 triệu**.
- Cộng **96 triệu GR + 100 triệu invoice = 196 triệu APC**: đếm trùng acquisition; invoice chỉ điều chỉnh **4 triệu** trong giả định.
- Quên GR/IR cần clear **96 triệu**, cho rằng toàn bộ invoice **100 triệu** luôn đi Nợ GR/IR: sai đối ứng nghiệp vụ chênh giá trong kịch bản.
- Xem **2 triệu planned depreciation** như đã post trước depreciation run: sai thời điểm.
- Lấy số của nhiều depreciation areas cộng lại: có thể nhân đôi cùng tài sản.

## 12. Bộ ca kiểm thử UAT cho MM → FI-AA

Sử dụng **mỗi ca một bộ chứng từ/asset test được kiểm soát**, không post chồng các ca độc lập lên AS-3001/0 trừ khi ca chủ đích là điều chỉnh tiếp theo. Chuẩn bị actual account determination và depreciation policies của tenant làm **expected configuration**. Mỗi ca cần xác minh **MM source, FI accounting document và FI-AA**; nếu có các posting khác/ledger khác, ghi rõ vì sao.

| Mã UAT | Kịch bản | Kết quả cần kiểm chứng |
| --- | --- | --- |
| **ASSET-01** | Asset master đúng class, company C100, area và 60 tháng | PO có thể gán đúng asset; master và depreciation terms hợp lệ |
| **ASSET-02** | PO item category **A**, net 120 triệu, đúng AS-3001/0 | PO chứa asset assignment; chưa có APC chỉ từ PO |
| **ASSET-03** | Valuated GR 1 EA, 120 triệu | FI-AA ghi acquisition đúng asset và FI G/L; GR/IR chờ invoice theo thiết kế |
| **ASSET-04** | Invoice 120 triệu + 12 triệu tax sau valued GR | APC vẫn 120 triệu; GR/IR clear, AP 132 triệu, tax đúng |
| **ASSET-05** | Non-valuated GR 1 EA của asset riêng | GR ghi quantity; chưa có APC từ riêng GR trong kịch bản |
| **ASSET-06** | Invoice 60 triệu + 6 triệu tax sau non-valuated GR | FI-AA tăng APC 60 triệu tại invoice, AP 66 triệu; không ghi tăng tại GR |
| **ASSET-07** | PO item có account assignment sai category so với asset | Validation/quy trình chặn hoặc phân loại sai lệch; không gắn test PASS nếu FI-AA không nhận đúng asset |
| **ASSET-08** | Asset number không tồn tại hoặc khác company code | PO/posting bị kiểm soát; lỗi master/organization xác định được |
| **ASSET-09** | Asset class thiếu mapping G/L APC hoặc account determination sai | Không tự post sang G/L tùy tiện; error/log và nguyên nhân được truy |
| **ASSET-10** | Two-step partial GR trên PO 2 EA | Số nhận ròng 1 rồi 2 EA; acquisition/GR-IR theo đúng phần valued |
| **ASSET-11** | Partial invoice chỉ một GR/PO quantity | AP, tax và GR/IR residual phản ánh phần đã invoice; không clear phần chưa invoiced |
| **ASSET-12** | Invoice net 123 triệu sau GR valued 120 triệu | Chênh 3 triệu xử lý theo đúng cấu hình, tax 12,3 triệu và AP 135,3 triệu |
| **ASSET-13** | Invoice giá thấp hơn GR hoặc credit memo giảm giá | APC adjustment hoặc G/L difference đúng rule, dấu Nợ/Có và reference đúng |
| **ASSET-14** | Reverse toàn bộ valued GR trước invoice, khi được phép | Quantity, GR/IR và FI-AA acquisition ròng đảo về mức trước GR |
| **ASSET-15** | Cancel invoice đã post, theo quy trình cho phép | Vendor AP, tax, GR/IR và asset adjustment được đảo đúng; không xóa dấu vết |
| **ASSET-16** | Thuế đầu vào được khấu trừ theo kịch bản | Tax G/L riêng, không cộng sai VAT vào APC |
| **ASSET-17** | Tax code có phần non-deductible theo thiết kế | Phần vốn hóa/expense và phần tax được khấu trừ đúng quy tắc |
| **ASSET-18** | Phí vận chuyển/lắp đặt đủ điều kiện vốn hóa | Additional acquisition cost vào đúng asset/area, không lẫn giá invoice gốc |
| **ASSET-19** | Khoản phí không đủ điều kiện vốn hóa | Ghi expense/cost object phù hợp, không tăng nguyên giá asset không có căn cứ |
| **ASSET-20** | Mua qua AuC/order/WBS | Chi phí vào đối tượng trung gian; final asset chỉ ghi nhận khi settlement/capitalization hợp lệ |
| **ASSET-21** | Asset có nhiều depreciation areas và ledger mappings | APC và depreciation khớp theo từng area/ledger/currency; không cộng areas |
| **ASSET-22** | Kiểm thử depreciation đủ 1 tháng theo straight line đã duyệt | APC 120 triệu; sau một tháng đủ điều kiện depreciation 2 triệu, NBV 118 triệu |
| **ASSET-23** | Depreciation job chưa chạy | Planned depreciation phân biệt với posted; không gán chi phí đã hạch toán khi chưa post |
| **ASSET-24** | Asset date/period control hoặc useful life khác | Expected depreciation được tính lại theo config thực, không cố ép 2 triệu |
| **ASSET-25** | Technical clearing xuất hiện trong S/4HANA integrated acquisition | Journal đầy đủ được giải thích; clearing cân theo đúng phạm vi |
| **ASSET-26** | PO/GR/invoice trỏ hai asset khác nhau hoặc sai subnumber | Kiểm tra source reference, không cộng tiền nhầm asset; xử lý dữ liệu theo phê duyệt |
| **ASSET-27** | Nhà cung cấp phát hành invoice trùng hoặc interface retry | Kiểm soát duplicate/reference; không tạo thêm APC/AP sai |
| **ASSET-28** | Period posting bị đóng hoặc người dùng thiếu quyền post | Hệ thống chặn đúng; không lạm dụng quyền admin/mở kỳ để giả pass |
| **ASSET-29** | Asset master đổi depreciation key sau acquisition | Biến động depreciation theo change date/rules có chứng cứ; không viết lại kỳ đã post tùy tiện |
| **ASSET-30** | Cùng G/L APC chứa nhiều assets, đối chiếu GL với FI-AA | So tổng đúng scope/ledger và asset class, không so một asset với tổng toàn G/L |

**Tiêu chí nghiệm thu cho từng UAT:** Có actual outcome, expected outcome, bằng chứng nguồn, bút toán và người đánh giá. Trường hợp negative test phải chứng minh **hệ thống chặn sai**, còn positive test phải chứng minh **bút toán đúng** và số liệu FI-AA/GL khớp. Nếu hạ tầng/cấu hình cần thiết chưa tồn tại, dùng **BLOCKED**, không ghi PASS chỉ vì UI không hiển thị lỗi.

## 13. Template biên bản kiểm thử và phân công xử lý

### 13.1. Test record có thể tái hiện

~~~text
TEST_ID: ASSET-04
TEST_ENV: <sandbox/client/release đã duyệt>
SCENARIO: Valuated GR 120m; invoice net 120m, VAT 12m
ORGANIZATION: C100 / P100 / VND
ASSET: AS-3001 / subnumber 0 / area 01
PO: PO-450001 / item 10 / account assignment A
GR: <material document + year + item + posting date>
INVOICE: <supplier invoice + year + item + tax code>
FI_POSTINGS: <accounting doc(s) + ledger + G/L + amounts>
FI_AA: <asset transaction(s) + type + value date + APC>
EXPECTED: APC 120m, GR/IR 0, input tax 12m, AP 132m
ACTUAL: <ghi số thực và các tài khoản sử dụng>
STATUS: PASS / FAIL / BLOCKED
EVIDENCE: <các reference có thể mở lại>
CAUSE / ACTION / OWNER: <nếu sai>
RETESTED_BY / DATE / APPROVED_BY: <ghi người và thời điểm>
~~~

**Bằng chứng ưu tiên:** số chứng từ và trạng thái có thể truy trực tiếp, accounting document lines, asset line items đúng area, GR/IR clearing và report khấu hao. Ảnh màn hình là bổ sung, không thay thế **khóa chứng từ và số liệu post thực tế**.

### 13.2. Gợi ý RACI kiểm soát

| Hoạt động | Chủ thể chịu trách nhiệm nghiệp vụ | Đối tác kiểm tra |
| --- | --- | --- |
| Xác nhận tài sản đủ điều kiện vốn hóa | Asset accountant / Finance policy owner | Procurement và chủ sở hữu tài sản |
| Tạo asset master, class, depreciation terms | FI-AA / Asset master steward | FI-GL/CO, kiểm soát nội bộ |
| Tạo và duyệt PO account assignment A | MM Purchasing / Procurement | FI-AA và bộ phận yêu cầu |
| Post GR và xác nhận số lượng | Logistics / Goods receiver | MM Functional |
| Invoice verification, VAT, GR/IR | AP accountant | MM, FI Tax và FI-GL |
| Đối chiếu FI-AA với G/L theo area/ledger | FI-AA và FI-GL | Nhóm kiểm thử liên phân hệ |
| Depreciation job và kỳ khóa | FI-AA period-end owner | CO và Finance Controller |
| Thay đổi customizing / transport | Functional owners + Change Control | Security/GRC và QA |
| Duyệt nghiệm thu UAT | Business process owner | QA lead / Key users |

Trách nhiệm cụ thể cần tuân theo tổ chức dự án. Người post GR không mặc nhiên có quyền sửa asset class hoặc tự phê duyệt chuyển chi phí lắp đặt thành nguyên giá; **phân tách nhiệm vụ (SoD)** là một phần của kiểm thử.

### 13.3. Bộ regression khi sửa cấu hình dùng chung

Khi thay đổi **account determination FI-AA**, test thêm các asset classes khác dùng chung key, company codes, depreciation areas/ledgers và các transaction types acquisition/retirement/transfer. Khi thay đổi **MM account assignment/GR valuation**, test cả stock PO, account-assigned PO không phải asset, service PO, partial receipt và invoice variation. Khi thay đổi **tax code**, test deductible/non-deductible và invoice reversals. Khi thay đổi **depreciation key/period control**, xác minh ảnh hưởng các assets hiện hữu, các kỳ đã đóng và prospective/retrospective handling theo chính sách.

Không được phát hành transport production chỉ vì **ASSET-04 PASS** nhưng các luồng liên quan chưa kiểm thử, đặc biệt khi cấu hình mới có khả năng ảnh hưởng toàn bộ asset class hoặc company code.

## 14. Checklist hoàn tất lab MM–FI-AA

- [ ] Môi trường, company code, plant, kỳ, currency, permissions và chính sách vốn hóa đã xác nhận.
- [ ] Asset master đúng **class, number/subnumber, company code, cost center, depreciation areas, key, useful life** và trạng thái.
- [ ] PO item đúng **account assignment A**, đúng asset, số lượng, net price, vendor, thuế và GR/IR settings.
- [ ] Có **hai nhánh test riêng**: valued GR và non-valuated GR; không dùng lẫn một bộ chứng từ.
- [ ] Valued GR tạo acquisition ở **đúng thời điểm** và **đúng giá trị** theo thiết kế; non-valuated GR không bị coi là asset acquisition trong nhánh mẫu.
- [ ] FI-AA và FI G/L đối chiếu theo **cùng area/ledger/currency/kỳ**, không cộng trùng areas hoặc technical clearing.
- [ ] Supplier invoice được post hợp lệ, **VAT/AP/GR-IR** đúng, không ghi tăng APC thêm lần hai khi invoice bằng GR ở nhánh V.
- [ ] Khi giá hóa đơn khác GR, có bằng chứng cho **asset adjustment / price difference / posting block** theo cấu hình được duyệt.
- [ ] GR/IR ròng tính theo **PO item/GR references**, partial invoice/reversal và amount/currency thực tế.
- [ ] Thuế được khấu trừ và không được khấu trừ được phân loại theo **tax code**, không dùng invoice gross làm nguyên giá tùy tiện.
- [ ] Phí lắp đặt/vận chuyển, AuC, nhiều assets hoặc service PO được xử lý riêng khi thuộc phạm vi.
- [ ] Kiểm tra **asset value/capitalization/start date**, posted depreciation, accumulated depreciation và NBV; không nhầm planned với posted.
- [ ] Negative UAT và test đảo chứng từ chứng minh **không có duplicate acquisition hoặc AP**, audit trail còn đủ.
- [ ] Nếu dùng New Asset Accounting, đã đối chiếu **technical clearing** theo đúng ledger và posting group.
- [ ] Log/document IDs, expected/actual, PASS/FAIL/BLOCKED, người duyệt và regression được lưu đầy đủ.

**Nguyên tắc cốt lõi:** Trong mua tài sản qua MM, **PO account assignment A** xác định **tài sản nhận chi phí**, **GR có/không định giá** giúp xác định thời điểm ghi nhận acquisition theo thiết kế, **supplier invoice** xác nhận nghĩa vụ thanh toán và thuế, còn **FI-AA** giữ nguyên giá, lịch sử giá trị và khấu hao theo từng area. Một bài lab chỉ đạt khi chứng minh được chuỗi **PO → GR → invoice → FI-AA asset posting → FI G/L → depreciation**, xử lý được giá chênh, reverse và clearing, đồng thời **không ghi tăng tài sản hai lần** hoặc dùng nhầm AP/tax/technical clearing làm nguyên giá.




