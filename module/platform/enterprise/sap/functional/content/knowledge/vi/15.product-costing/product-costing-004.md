# Tính chi phí vật tư, hoạt động và chi phí sản xuất chung

Giá thành không chỉ là một tổng tiền ở cuối cost estimate. Mỗi dòng phải giải thích được bằng lượng, đơn giá, đơn vị, ngày hiệu lực và quy tắc tính. Khi có bán thành phẩm, chi phí ở cấp dưới phải được chuyển lên đầy đủ nhưng không cộng lặp; khi có overhead, tỷ lệ đúng vẫn có thể cho kết quả sai nếu base không đúng.

Bài hướng dẫn tính và đối chiếu ba nhóm chính trong SAP Product Cost Planning: **vật tư, hoạt động nội bộ và chi phí sản xuất chung**. Tình huống giả lập CPC-04 có hai cấp sản xuất để người học kiểm từ BOM/routing đến itemization và cost component split.

Các phép tính là expected results của dữ liệu học tập, không phải xác nhận đã chạy SAP. Bài tập trung cost estimate kế hoạch với quantity structure; không tự suy kết quả đó là chi phí thực tế đã ghi sổ, giá bán hoặc giá tồn kho đã release.

## 1. Phạm vi và cơ sở so sánh

### 1.1. Ba nhóm và chuỗi tính

~~~text
BOM + quantity structure + procurement + lot size
    → lượng vật tư được định giá
    → lượng × giá trên đúng price unit
    → chi phí vật tư

Routing/recipe + work center + công thức + standard values
    → lượng activity theo đơn vị
    → lượng × rate đúng nguồn
    → chi phí hoạt động

Costing sheet + base + rate + điều kiện
    → overhead theo giá trị hoặc lượng

Các kết quả cấp dưới + phần phát sinh ở cấp hiện tại
    → rollup
    → total và cost component split
~~~

Costing variant/valuation variant điều phối nguồn dữ liệu và quy tắc. Bài không giả định một strategy giá, mã variant hay công thức delivered áp dụng cho mọi hệ thống.

### 1.2. Ghi rõ loại chi phí đang xét

| Khái niệm | Ý nghĩa trong bài |
|---|---|
| Material cost estimate | Phép tính chi phí cho material/plant theo tham số đã chọn |
| Planned material/activity cost | Chi phí từ lượng và giá/rate được phép trong phép tính kế hoạch |
| Applied overhead | Chi phí tính thêm theo costing sheet, base và điều kiện |
| Cost of goods manufactured — COGM | Nhóm chi phí sản xuất theo view/cấu hình đang xét |
| Actual cost trên cost object | Dữ liệu thực tế phát sinh/được phân bổ theo quy trình thực tế |
| Standard price | Giá định giá được cập nhật qua quy trình thích hợp, không tự đổi vì lưu estimate |
| Sales price | Giá bán theo quyết định thương mại, không bằng COGM mặc định |

Cùng một amount có thể được trình bày ở nhiều report nhưng phải giữ cùng scope. Không cộng planned và actual như hai khoản chi phí bổ sung của cùng sản lượng.

### 1.3. Hợp đồng đối chiếu một lần chạy

Trước tính, xác định:

- Product, edition, release và phương pháp costing.
- Material, plant, company/controlling context.
- Ledger, valuation view và currency nếu giải pháp áp dụng.
- Costing variant, costing version và valuation logic.
- Quantity structure date, valuation date và validity.
- Costing lot, output unit, BOM/routing base quantities.
- Giá/rate và source version/period.
- Transfer/reference có dùng kết quả cũ không.
- Costing sheet, overhead base/rate/key và cost component view.
- Quy tắc rounding và cách biểu diễn giá trên một hay nhiều đơn vị.

Không so 100 EA ở plant này với 1 EA ở plant khác rồi kết luận giá thành lệch. Không lấy số hiển thị tròn của report so với giá trị chi tiết nhiều chữ số mà bỏ qua cơ sở rounding.

## 2. Chi phí vật tư: lượng đúng trước, giá đúng sau

### 2.1. Xác định lượng được định giá

Trong mô hình đơn giản không scrap/fixed quantity:

~~~text
Lượng component cho costing lot
  = lượng component trong BOM
    × costing lot / BOM base quantity,
sau khi quy đổi về đơn vị tương thích.
~~~

Ví dụ BOM base 10 EA cần 20 KG nguyên liệu. Costing lot 100 EA cần 200 KG nếu không có điều chỉnh khác. “20 KG” không phải lượng cho mọi lot.

Trong SAP, lượng thực sự còn phụ thuộc cấu trúc được chọn, hiệu lực, relevance, scrap, rounding, fixed quantity, procurement và các quy tắc liên quan. Đọc itemization để thấy quantity được định giá, không chỉ đọc một dòng BOM dự kiến.

### 2.2. Kiểm component có nằm trong phép tính không

| Điểm kiểm | Câu hỏi |
|---|---|
| BOM/alternative/production version | Có đúng cấu trúc cần tính không? |
| Ngày hiệu lực | Component có hợp lệ tại quantity structure date không? |
| Costing relevance | Component có được đưa vào cost estimate theo cấu hình không? |
| UoM | Lượng BOM và giá dùng đơn vị nào? |
| Quantity rule | Tỷ lệ, fixed, scrap, rounding hoặc điều kiện nào? |
| Procurement | Mua ngoài, tự sản xuất, stock transfer, subcontracting hay loại khác? |
| Existing estimate | Có lấy giá trị/split từ kết quả đã có không? |
| Multiple use | Một nguyên liệu xuất hiện ở nhiều nhánh là hợp lệ hay duplicate join? |

Một component không có trong itemization có thể do cấu trúc/relevance, không phải giá bằng 0. Đừng tăng giá component khác để bù dòng bị thiếu.

### 2.3. Scrap không có một công thức chung cho mọi trường

Assembly scrap, component scrap và operation scrap có vai trò khác nhau. Chúng có thể ảnh hưởng lượng vật tư, operation hoặc cách tính kết hợp. Không dùng một tỷ lệ hao hụt duy nhất cộng lên mọi quantity.

SAP giới thiệu các loại scrap và việc product costing xét tiêu hao tăng thêm tại [Scrap Data](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/b305c453f57eb44ce10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=2025.002).

Khi đối chiếu, ghi field scrap, vị trí master/BOM/operation, công thức và quantity kết quả. Nếu expected quantity đã bao gồm hao hụt, không nhân thêm scrap lần nữa.

CPC-04 baseline không có scrap. Một scenario sau chỉ cung cấp quantity kết quả đã được chấp nhận để kiểm định giá; nó không giả định một field scrap SAP luôn tạo cùng công thức đó.

### 2.4. Fixed quantity và scaling

Một vật tư thử máy, mẫu kiểm tra hoặc khoản tiêu hao có thể không tăng tỷ lệ thuận sản lượng nếu cấu hình fixed/lot-based phù hợp. Cần biết quantity rule thật và cơ sở của lot.

Phân biệt “lượng cố định theo lot” với “fixed cost share trong rate”. Một quantity cố định có thể được định giá bằng rate có cả fixed và variable portions; hai khái niệm không đồng nghĩa.

Nếu lot tăng gấp đôi, không tự nhân đôi mọi component trước khi xem fixed quantity/rounding. Ngược lại, không giữ một component cố định chỉ vì tên của nó có chữ “setup”.

## 3. Định giá vật tư

### 3.1. Công thức có price unit

~~~text
Material cost
  = quantity đã quy đổi
    × price value / price unit,
với quantity và price unit ở cùng đơn vị.
~~~

Ví dụ 4.000.000 VND/100 KG tương đương 40.000 VND/KG. Lượng 200 KG có chi phí 8.000.000 VND.

Nếu giá 4.000.000 được nhập cho 100 KG mà người phân tích coi là giá mỗi KG, kết quả sai 100 lần. Trường currency và price unit là một phần của giá, không phải chi tiết trang trí.

### 3.2. Giá được chọn theo valuation logic

Nguồn có thể từ material master, purchasing hoặc kết quả costing được tái sử dụng tùy item/procurement/cấu hình. Giá planned, standard, moving average và giá mua không tự thay thế nhau.

SAP mô tả các nguồn và vai trò valuation variant trong [Valuation of Materials](https://help.sap.com/docs/SAP_ERP_SPV/92419cca24534eaebb91b731261d911a/caf14b5399b57425e10000000a44176d.html). Cần kiểm strategy/date và nguồn thật được dùng thay vì suy từ giá đang thấy trên một màn hình master.

Một chiến lược ưu tiên planned price không có nghĩa hệ thống lấy giá thấp nhất. Nếu nguồn ưu tiên hợp lệ, giá đó được dùng theo quy tắc. Fallback có thể làm phép tính chạy bằng giá cũ nhưng vẫn không đáp ứng mục tiêu kế hoạch.

### 3.3. Tách giá trị gốc, giá trị chuẩn hóa và source

Mẫu một dòng:

~~~text
Material:
Plant/valuation context:
Source record/strategy:
Valuation date:
Raw price value:
Currency:
Price unit:
Price UoM:
Normalized unit price:
Costed quantity:
Expected item cost:
Actual item cost:
~~~

Giữ raw price để điều tra. Nếu chỉ lưu normalized price 40.000, có thể không phát hiện việc master đang dùng sai UoM hoặc sai source.

Không sửa trực tiếp giá một item trong estimate để che nguồn valuation sai mà vẫn ghi là tự động đúng. Nếu có manual override được phép, phải đánh dấu và giải thích lý do.

### 3.4. Giá mua và các khoản kèm theo

Khi dùng purchasing price, cần kiểm condition/source/validity, đơn vị và các khoản freight/insurance theo chiến lược. Không mặc định mọi giá mua đã gồm hoặc chưa gồm các khoản đó.

SAP liệt kê các khu vực valuation lấy thông tin mua hàng tại [Master Data in Purchasing](https://help.sap.com/docs/SAP_ERP_SPV/92419cca24534eaebb91b731261d911a/d096d7531a4d414de10000000a174cb4-349.html).

Nếu freight đã nằm trong giá mua và cũng được cộng additive hoặc overhead, phải kiểm double count. Một tổng đúng ngân sách không chứng minh các nguồn không trùng.

Non-stock item, external processing và subcontracting có thể dùng nguồn/cách tính riêng. Không lấy công thức của một raw material stock item áp cho mọi dòng.

### 3.5. Mua ngoài và bán thành phẩm tự sản xuất

Ở cấp cha, một bán thành phẩm xuất hiện như material component, nhưng giá trị của nó có thể gồm vật tư, activity và overhead cấp dưới.

Cần phân biệt:

- Dùng một giá mua/material price cho component.
- Recost cấu trúc cấp dưới.
- Transfer existing cost estimate hoặc cost component split theo quy tắc.
- Reference/revaluation theo phương pháp được hỗ trợ.

Cùng tổng 153.020 VND/EA không có nghĩa cùng cơ cấu chi phí. Nếu một đường giữ split còn đường khác gom toàn bộ vào material cost, report phân tích khác nhau dù total bằng nhau.

## 4. Hoạt động nội bộ: từ operation đến lượng activity

### 4.1. Standard value không tự là activity quantity cuối

Một operation có thể có setup time, machine time, labor time, energy hoặc standard values khác. Work center/ resource và công thức xác định cách biến các giá trị đó thành quantity dùng cho costing.

Chuỗi cần kiểm:

~~~text
Operation/routing hoặc phase/recipe
  → work center/resource có hiệu lực
  → cost center và activity types
  → standard value key + standard values
  → costing formula và tham số
  → activity quantities
  → rate và cost.
~~~

SAP giải thích liên kết PP–CO qua work center và standard values trong [Work Centers and Resources](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/b1a5b953495bb44ce10000000a174cb4.html).

Không dùng duration lịch sản xuất làm tổng labor hours khi công thức costing không quy định như vậy. Một operation chạy 2 giờ có thể dùng nhiều người hoặc nhiều máy, nhưng phải có dữ liệu/công thức hỗ trợ; không tự nhân headcount.

### 4.2. Quy đổi phút và giờ

Ví dụ standard value là 12 MIN/EA, lot 100 EA:

~~~text
12 × 100 = 1.200 MIN.
1.200 / 60 = 20 H.
Nếu rate là 160.000 VND/H:
  cost = 20 × 160.000 = 3.200.000 VND.
~~~

Không lấy 1.200 nhân rate theo H. Không chia 60 thêm một lần nếu quantity trong itemization đã là H.

Routing base quantity có thể khác 1 EA. Nếu 120 MIN cho 10 EA, trước scaling phải dùng đúng base. Ghi unit cạnh mọi quantity.

### 4.3. Setup theo lot

Trong mô hình CPC-04, setup là quantity cố định của một costing lot theo giả định công thức. Khi lot tăng từ 100 lên 200, setup hours giữ nguyên trong thí nghiệm cô lập đó.

Trong triển khai thật, setup có thể phụ thuộc số lần, batch size, công thức hoặc lựa chọn routing. Không suy “mọi setup luôn cố định cho toàn bộ sản lượng” và không sửa standard value để ép unit cost giảm.

Một người phân tích cần thấy quantity setup, rate setup và cơ sở lot riêng. Total setup thấp có thể do ít giờ hoặc rate thấp; hai nguyên nhân cần bằng chứng khác nhau.

### 4.4. Control key, relevance và thay work center

Operation phải được đưa vào costing theo cấu hình. Thiếu cost có thể do control key/costing relevance, formula, standard values hoặc mapping activity, không chỉ do rate chưa có.

Khi thay work center, ý nghĩa standard values có thể đổi theo standard value key. SAP lưu ý cần kiểm lại giá trị sau thay work center trong [Standard Value Editing](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/000598f44016404fa82337e65a45264c/2a72bd534f22b44ce10000000a174cb4.html).

Không mặc định một con số “30” còn nghĩa 30 phút công như trước. Kiểm label, dimension, formula và activity type.

### 4.5. Efficiency và công thức không đơn giản

Efficiency key hoặc tham số work center có thể ảnh hưởng quantity tính. Không tự lấy standard time chia 100% ở mọi case.

Bài baseline giả định quantity formula tạo đúng số giờ đã cho, không có hiệu chỉnh efficiency. Nếu môi trường có hiệu chỉnh, đưa nó vào expected quantity trước khi định giá.

Cần dùng costing formula thực tế, không nhầm formula scheduling hoặc capacity. Chúng có thể cùng dùng standard values nhưng tạo đại lượng khác nhau.

## 5. Định giá activity

### 5.1. Rate cần đủ ngữ cảnh

~~~text
Activity cost
  = activity quantity
    × activity price value / activity price unit.
~~~

Một rate cần gắn với cost center, activity type, đơn vị, năm/kỳ, nguồn plan/actual và version/plan category/ledger nếu mô hình sử dụng. Không lấy một con số rate từ kỳ khác chỉ vì cùng activity type.

Valuation variant điều khiển nguồn rate, còn lượng đến từ chuỗi PP/công thức. SAP mô tả sự phối hợp tại [Valuation of Production Activities](https://help.sap.com/docs/SAP_ERP/92419cca24534eaebb91b731261d911a/0a95d7531a4d414de10000000a174cb4.html).

Costing version của material và planning version của activity rate là hai khái niệm khác nhau. Giá trị mã giống nhau không chứng minh đã nối đúng.

### 5.2. Fixed và variable trong rate

Nếu rate total 160.000/H gồm fixed 100.000/H và variable 60.000/H, quantity 20 H tạo:

~~~text
Fixed share = 20 × 100.000 = 2.000.000.
Variable share = 20 × 60.000 = 1.200.000.
Total activity cost = 3.200.000.
~~~

Đây là split của chi phí được phân bổ theo rate. Nó không có nghĩa tổng ngân sách fixed cost của cost center tăng thêm 2.000.000 vì sản xuất thêm lot, cũng không đủ để kết luận marginal cost.

Phân biệt fixed quantity setup với fixed share của rate: setup có thể có variable share; quantity tỷ lệ sản lượng cũng có thể được định giá bằng fixed rate share.

### 5.3. Tránh cộng lương hai lần

Activity rate LABOR có thể đã phản ánh chi phí nhân công theo kế hoạch của cost center. Không cộng thêm toàn bộ payroll của công nhân vào sản phẩm nếu cùng chi phí đó đã nằm trong rate và không có chính sách phân bổ khác.

Tương tự, machine rate có thể chứa khấu hao/điện hoặc một số overhead; khi thêm production overhead phải xác nhận đó là nội dung kinh tế khác hay được thiết kế hợp lệ.

Không tự nói mọi overhead trên activity là trùng. Cần đối chiếu nội dung rate và costing sheet theo thiết kế đã được nghiệp vụ xác nhận.

### 5.4. Dữ liệu thiếu không được coi là zero hợp lệ

Nếu operation có quantity nhưng thiếu rate, cần kiểm source, year/period, version, cost center/activity validity và strategy. Không đặt quantity bằng 0 để cost estimate lưu được.

Nếu quantity bằng 0 nhưng rate có, kiểm formula và standard values. Nếu activity cost đúng total nhưng fixed/variable sai, kiểm rate split và view.

Một số bằng 0 có thể hợp lệ theo case, nhưng phải có căn cứ. Không đồng nhất “không tìm thấy giá”, “không có activity” và “giá được phê duyệt bằng 0”.

## 6. Chi phí sản xuất chung: base, rate và điều kiện

### 6.1. Tỷ lệ chỉ có nghĩa khi biết base

~~~text
Percentage overhead = eligible base value × overhead rate.
Quantity overhead = eligible base quantity × rate / rate quantity unit.
~~~

Ví dụ 10% của activity cost 5.320.000 là 532.000, không phải 10% của toàn bộ cost estimate. Một rate 500 VND/EA trên 100 EA là 50.000 nếu đúng quantity unit và điều kiện.

CPC-04 baseline chỉ dùng overhead phần trăm. Quantity-based overhead là một phương pháp khác phải kiểm quantity/base unit riêng; không cộng cả hai khi policy chỉ có một.

### 6.2. Đọc costing sheet theo dòng

| Thành phần | Điều cần kiểm |
|---|---|
| Base row | Nhóm cost element/origin và loại chi phí đủ điều kiện |
| Overhead row | Rate, validity, dependency và base/totals row tham chiếu |
| Credit | Cost element/đối tượng ghi có theo trường hợp actual; cách trình bày trong estimate |
| Totals row | Subtotal để tính tiếp hoặc hiển thị, không phải cost bổ sung |
| Overhead key/group | Điều kiện áp dụng cho material/đối tượng nếu dùng |
| View | Cơ sở full/fixed/variable/COGM hay view được cấu hình |

SAP mô tả các dòng và thành phần tại [Costing Sheet](https://help.sap.com/docs/SAP_ERP/bd635fb8b3664454b7e632e57d55786f/b412d553088f4308e10000000a174cb4.html). Không mặc định mọi dòng đều là amount để cộng vào total; base/subtotal thường chỉ giải thích cơ sở.

Không từ một credit key trong cấu hình suy rằng chỉ lưu planned estimate đã post Nợ/Có thực tế. Actual allocation là một quy trình khác cần chứng từ riêng.

### 6.3. Điều kiện overhead theo material/plant

Overhead group/key có thể nối material với điều kiện áp dụng. Một rate tồn tại chưa đủ nếu dependency không khớp.

SAP mô tả liên kết overhead group–overhead key trong [Overhead Key](https://help.sap.com/docs/SAP_ERP/92419cca24534eaebb91b731261d911a/b1eb3a5382a77d77e10000000a441470-374.html?version=6.17.latest).

Nếu chỉ material này không có overhead, kiểm group/key, plant, validity và base trước khi tăng rate chung. Sửa một rate dùng chung có thể ảnh hưởng nhiều material không liên quan.

### 6.4. Phân biệt vật tư trực tiếp và base material overhead

Không phải mọi item category M ở cấp cha đều phải nằm trong cùng base overhead. Bán thành phẩm có thể đã mang overhead cấp dưới; việc áp thêm ở cấp cha tùy policy/base thật.

CPC-04 quy định material overhead cấp FG chỉ tính trên bao bì mua ngoài mới thêm tại FG. Cost của SFG được loại khỏi base mới đó. Đây là chính sách của case cần được map bằng cấu hình/base thích hợp, không phải quy tắc SAP tự động cho mọi BOM đa cấp.

Nếu doanh nghiệp chủ đích tính overhead trên SFG, cần expected khác và giải thích nội dung kinh tế. Không gọi mọi lần áp overhead lên SFG là lỗi chung.

### 6.5. COGM và chi phí quản lý/bán hàng

Bài tính chi phí sản xuất, không cộng administration/sales overhead. Nếu triển khai có các khoản đó, kiểm cost component view và policy capitalization.

SAP phân biệt các nhóm overhead và cách áp dụng tại [Applied Overhead](https://help.sap.com/docs/SAP_ERP/92419cca24534eaebb91b731261d911a/12b24453e415e447e10000000a441470.html?locale=en-US&state=PRODUCTION&version=6.17.latest).

Không lấy một full-cost view có chi phí bán hàng so với COGM view rồi gọi chênh lệch là lỗi calculation. Cùng total header cần được đọc trong đúng view và currency.

## 7. Rollup và cách đọc nhiều cấp

### 7.1. Tính từ cấp dưới lên

Với BOM đa cấp, phải tính đủ nguyên liệu và bán thành phẩm trước khi giải thích tổng thành phẩm. Quá trình explode xác định cấu trúc; quá trình costing/rollup đưa chi phí cấp dưới lên cấp trên theo thứ tự và quy tắc.

SAP mô tả nguyên tắc tại [Multilevel BOM](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/a894d7531a4d414de10000000a174cb4.html).

Một lượng SFG ở FG có thể mang nhiều loại chi phí bên trong. Không cộng đồng thời “100 SFG × giá SFG” và toàn bộ chi tiết RM/activity của chính 100 SFG vào total FG lần nữa.

### 7.2. Itemization và cost component split trả lời khác nhau

| Cách nhìn | Câu hỏi |
|---|---|
| Itemization | Dòng vật tư/activity/overhead nào và giá trị bao nhiêu? |
| Cost component split | Chi phí được phân loại nguồn gốc thành nhóm nào? |
| Upper/lower-level view | Chi phí ở cấp đang xem và component cấp dưới được tách thế nào? |
| Primary cost component split nếu có | Nội dung yếu tố gốc bên trong activity/process là gì? |
| Fixed/variable view | Share fixed/variable được giữ ra sao? |

Một SFG ở itemization cấp FG có thể là một material item, nhưng split tổng vẫn giữ phần activity và overhead của SFG. Không tự gom toàn bộ giá trị SFG vào raw material khi lập bảng aggregate.

SAP giải thích giữ nguồn gốc qua nhiều cấp tại [Cost Component Split for the Cost of Goods Manufactured](https://help.sap.com/docs/SAP_ERP_SPV/92419cca24534eaebb91b731261d911a/9aafd45398184308e10000000a174cb4-41.html).

### 7.3. Upper-level không đồng nghĩa mọi dòng mới xuất hiện trong BOM FG

Một material mới thêm trực tiếp ở FG, chẳng hạn hộp đóng gói mua ngoài, vẫn là material component thuộc phần lower-level của cách nhìn upper/lower tương ứng. Nó không trở thành internal production upper-level chỉ vì được mua cho công đoạn cuối.

Trong CPC-04 có hai phép cân đối:

~~~text
Giá SFG + tất cả khoản thêm để thành FG = giá FG.
Material components ở FG + activity/overhead cấp FG = giá FG.
~~~

Hai phép này đều đúng nhưng nhóm subtotal khác nhau. Không đổi nhãn “phần thêm tại FG” thành “upper-level SAP” khi subtotal đó gồm cả bao bì material.

Phải kiểm định nghĩa report/app và selected level. Một số layout có drill/aggregation khác; ghi rõ cách đọc thực tế thay vì so hai subtotal tên gần giống.

### 7.4. Primary cost split không phải khoản cộng thêm

Nếu primary split cho biết activity rate gồm lương, điện, khấu hao, đó là cách nhìn khác của cùng chi phí. Không cộng các primary cost components thêm vào activity total.

SAP mô tả vai trò và điều kiện dữ liệu tại [Primary Cost Component Split](https://help.sap.com/docs/SAP_ERP_SPV/92419cca24534eaebb91b731261d911a/a8a2d553088f4308e10000000a174cb4-42.html).

Không có primary split không đồng nghĩa không có activity cost. Muốn phân tích primary origin phải có dữ liệu/cấu hình tạo split phù hợp từ Cost Center Accounting hoặc nguồn liên quan.

## 8. Dữ liệu thực hành CPC-04

### 8.1. Bối cảnh

CPC-04 là case giả lập tự chứa, độc lập với mọi dữ liệu thực tế. Dùng VND, quantity phù hợp KG/EA/H. Không tính thuế, FX, freight, additive, scrap hoặc các khoản ngoài đề.

| Tham số | Giá trị |
|---|---|
| Company dùng để tổ chức bài | CT04 |
| Plant | P410 |
| Thành phẩm | FG-04 |
| Bán thành phẩm | SFG-04 |
| Baseline lot FG | 100 EA |
| Baseline lot SFG | 100 EA |
| Output SFG cần cho FG | 1 EA SFG cho 1 EA FG |
| Quantity structure date | 01/03/2027 |
| Valuation date | 01/03/2027 |
| Cost estimate validity | 01/03–31/03/2027 |
| View | COGM của case, full cost |
| Update | Chỉ phân tích/lưu, không marking/release giá |
| Transfer/reference baseline | Không dùng dữ liệu cũ thay cho baseline mới tính |

CT04/P410 và các material labels chưa phải mã đã được tạo ở tenant. Người thực hành map sang dữ liệu giả và organization hợp lệ của môi trường được cấp.

Case dùng một currency và một góc nhìn; nếu hệ thống có ledger/UPA thì phải ghi context được chọn. Không suy nhiều ledger đã được kiểm chỉ vì total giống nhau.

### 8.2. BOM và lượng

BOM SFG-04 theo 1 EA:

| Component | Lượng | Đơn vị |
|---|---:|---|
| RM-AL | 2 | KG |
| RM-BOLT | 4 | EA |

BOM FG-04 theo 1 EA:

| Component | Lượng | Đơn vị |
|---|---:|---|
| SFG-04 | 1 | EA |
| BOX-04 | 1 | EA |

Baseline không có hao hụt, rounding quantity, co-product hoặc by-product. Các component đều relevant trong phạm vi mô hình.

### 8.3. Giá mua/định giá

| Component | Giá chuẩn hóa của case | Biểu diễn tương đương được dùng để kiểm price unit |
|---|---:|---|
| RM-AL | 40.000 VND/KG | 4.000.000 VND/100 KG |
| RM-BOLT | 2.500 VND/EA | 250.000 VND/100 EA |
| BOX-04 | 5.000 VND/EA | 5.000 VND/1 EA |

Valuation logic phải lấy đúng các giá đã cho. Nếu tenant có nhiều giá, ghi strategy/field/record thực tế được map. Không tự gọi một con số là planned price 1 hoặc purchasing net price khi chưa cấu hình rõ.

SFG-04 được recost cho baseline và chuyển giá trị/split đúng vào FG. Không đồng thời lấy material price khác của SFG và cộng cost structure mới tính của nó.

### 8.4. Routing và activity quantity

SFG-04:

| Activity nghiệp vụ | Quy tắc quantity | Lot 100 |
|---|---|---:|
| SFG-MACHINE | 0,20 H/EA | 20 H |
| SFG-LABOR | 0,30 H/EA | 30 H |
| SFG-SETUP | 2 H/lot | 2 H |

FG-04:

| Activity nghiệp vụ | Quy tắc quantity | Lot 100 |
|---|---|---:|
| FG-MACHINE | 0,10 H/EA | 10 H |
| FG-LABOR | 0,25 H/EA | 25 H |
| FG-SETUP | 1 H/lot | 1 H |

Các nhãn trên mô tả nội dung activity, không tự là mã activity type thật. SETUP ở mỗi cấp dùng cùng rate với MACHINE của cấp đó trong case. Formula phải tạo đúng quantity; không chỉ lấy text “setup” làm bằng chứng.

Không có efficiency adjustment trong baseline. Standard values có thể được biểu diễn bằng MIN tương đương, nhưng quantity sau quy đổi phải khớp H.

### 8.5. Activity rate và split

| Rate | Fixed VND/H | Variable VND/H | Total VND/H |
|---|---:|---:|---:|
| MACHINE của SFG, gồm setup SFG | 100.000 | 60.000 | 160.000 |
| LABOR của SFG | 20.000 | 40.000 | 60.000 |
| MACHINE của FG, gồm setup FG | 60.000 | 40.000 | 100.000 |
| LABOR của FG | 30.000 | 40.000 | 70.000 |

Phải map cost center/activity type, năm/kỳ và nguồn rate hợp lệ. Case không cho mã cost center, planning version hay plan category; không tự bịa chúng thành dữ liệu đã có.

### 8.6. Overhead policy của case

| Cấp | Dòng overhead | Base | Rate |
|---|---|---|---:|
| SFG | Material OH | Chỉ RM-AL + RM-BOLT trực tiếp của SFG | 5% |
| SFG | Production OH | Activity MACHINE + LABOR + SETUP của SFG | 10% |
| FG | Material OH | Chỉ BOX-04 mới thêm ở FG | 5% |
| FG | Production OH | Chỉ activity MACHINE + LABOR + SETUP của FG | 10% |

Không tính overhead trên overhead. Giá trị SFG và các component đã rollup của SFG không thuộc base mới của FG trong case. Các base phải được map bằng cost element/origin/điều kiện phù hợp của hệ thống; nếu chưa thể thực hiện, ghi điều kiện thiết kế còn thiếu, không giả định hệ thống tự loại.

Để tính fixed/variable trong bài:

- Vật tư mua ngoài và material OH được giả định variable.
- Activity dùng split của rate table.
- Production OH 10% được tách theo fixed/variable shares của activity base.
- Không có share khác.

Đây là quy tắc mô hình của case, không phải lời khẳng định mọi costing sheet tự chia overhead như vậy. Khi triển khai phải đọc split thực tế và cấu hình hỗ trợ.

## 9. Tính bán thành phẩm SFG-04

### 9.1. Vật tư cho 100 EA

| Dòng | Quantity | Unit price | Chi phí VND |
|---|---:|---:|---:|
| RM-AL | 200 KG | 40.000/KG | 8.000.000 |
| RM-BOLT | 400 EA | 2.500/EA | 1.000.000 |
| **Direct material** | | | **9.000.000** |

Đối chiếu price unit:

~~~text
200 KG × 4.000.000 / 100 KG = 8.000.000.
400 EA × 250.000 / 100 EA = 1.000.000.
~~~

Không cộng biểu diễn chuẩn hóa và biểu diễn raw như hai khoản giá; chúng là hai cách kiểm cùng một dòng.

### 9.2. Activity cho 100 EA

| Dòng | Quantity H | Rate VND/H | Chi phí VND |
|---|---:|---:|---:|
| SFG-MACHINE | 20 | 160.000 | 3.200.000 |
| SFG-LABOR | 30 | 60.000 | 1.800.000 |
| SFG-SETUP | 2 | 160.000 | 320.000 |
| **Internal activity** | | | **5.320.000** |

Setup là 320.000 cho lot, tương đương 3.200/EA ở lot 100. Không nhân 2 H setup với 100 EA lần nữa.

### 9.3. Overhead và total

~~~text
Material OH = 5% × 9.000.000 = 450.000.
Production OH = 10% × 5.320.000 = 532.000.

Total SFG lot 100
  = 9.000.000 + 5.320.000 + 450.000 + 532.000
  = 15.302.000 VND.

Unit SFG = 15.302.000 / 100 = 153.020 VND/EA.
~~~

| Component nhóm | VND/lot 100 | VND/EA |
|---|---:|---:|
| Direct material | 9.000.000 | 90.000 |
| Internal activity | 5.320.000 | 53.200 |
| Material OH | 450.000 | 4.500 |
| Production OH | 532.000 | 5.320 |
| **Total** | **15.302.000** | **153.020** |

Các subtotal base không được cộng lại vào total lần thứ hai. Nếu report có base row 9.000.000 và raw material detail 9.000.000, đó không phải 18.000.000 vật tư.

### 9.4. Điểm nghiệm thu cấp SFG

Trước khi giải thích FG, cần có:

1. Đúng SFG/plant/dates/lot 100.
2. BOM quantity 200 KG và 400 EA.
3. Activity 20 H, 30 H, 2 H.
4. Đúng price units và rates.
5. Material OH base 9.000.000, rate 5%.
6. Production OH base 5.320.000, rate 10%.
7. Unit 153.020 và split đúng.
8. Không additive/transfer nguồn cũ ngoài baseline.

Nếu SFG sai mà FG đúng do bù trừ, vẫn không đạt. Không thay BOX hoặc rate FG để bù chênh cấp SFG.

## 10. Tính thành phẩm FG-04

### 10.1. Material items ở cấp FG

| Dòng | Quantity | Value/EA | Chi phí VND |
|---|---:|---:|---:|
| SFG-04 | 100 EA | 153.020 | 15.302.000 |
| BOX-04 | 100 EA | 5.000 | 500.000 |
| **Material items tại FG** | | | **15.802.000** |

15.302.000 của SFG đã gồm mọi chi phí cấp SFG trong phạm vi case. Không cộng thêm 9.000.000 RM và 5.320.000 activity của SFG lần nữa vào material items FG.

Đồng thời, không gọi toàn bộ 15.802.000 là “raw material origin” trong aggregate split: phần SFG chứa activity và overhead.

### 10.2. Activity mới tại FG

| Dòng | Quantity H | Rate VND/H | Chi phí VND |
|---|---:|---:|---:|
| FG-MACHINE | 10 | 100.000 | 1.000.000 |
| FG-LABOR | 25 | 70.000 | 1.750.000 |
| FG-SETUP | 1 | 100.000 | 100.000 |
| **Internal activity cấp FG** | | | **2.850.000** |

SFG-MACHINE và FG-MACHINE là các nguồn quantity/rate khác nhau trong case. Không áp 160.000 cho cả hai chỉ vì đều gọi machine.

### 10.3. Overhead mới tại FG

~~~text
Material OH base = BOX-04 = 500.000.
Material OH = 5% × 500.000 = 25.000.

Production OH base = activity cấp FG = 2.850.000.
Production OH = 10% × 2.850.000 = 285.000.
~~~

Không tính 5% trên 15.802.000 trong baseline. Chính sách case chỉ chọn BOX vào base mới; SFG đã có material overhead cấp dưới và bị loại theo quy tắc đã cho.

Production OH cấp FG cũng không tính lại trên activity đã nằm bên trong SFG. Policy khác cần expected khác; không đổi base sau khi nhìn kết quả để làm total khớp.

### 10.4. Total FG

~~~text
FG lot 100
 = material items 15.802.000
   + activity cấp FG 2.850.000
   + material OH 25.000
   + production OH 285.000
 = 18.962.000 VND.

FG unit = 18.962.000 / 100 = 189.620 VND/EA.
~~~

Cân đối theo phần đã có và phần thêm:

~~~text
SFG cost 15.302.000
 + BOX 500.000
 + activity FG 2.850.000
 + overhead FG 310.000
 = 18.962.000.
~~~

Phần thêm so với 100 SFG là 3.660.000, gồm bao bì, activity và overhead FG. Không gọi toàn bộ 3.660.000 là upper-level activity/overhead; 500.000 bao bì vẫn là material component.

### 10.5. Cân đối upper/lower-level theo phạm vi case

| Nhóm tại FG | Chi phí VND |
|---|---:|
| Lower-level material components: SFG + BOX | 15.802.000 |
| Upper-level activity FG | 2.850.000 |
| Upper-level overhead FG | 310.000 |
| **Tổng** | **18.962.000** |

Cách nhóm phải khớp định nghĩa report/app đang dùng. Khi drill vào SFG, tiếp tục thấy nguồn RM/activity/OH ở SFG; không mất cấu trúc chỉ vì ở FG nó là một material item.

### 10.6. Aggregate split theo nguồn gốc

| Component nhóm | Cấp SFG chuyển lên | Cấp FG mới thêm | Tổng VND/lot 100 | VND/EA FG |
|---|---:|---:|---:|---:|
| Vật tư mua ngoài gốc | 9.000.000 | 500.000 | 9.500.000 | 95.000 |
| Internal activity | 5.320.000 | 2.850.000 | 8.170.000 | 81.700 |
| Material OH | 450.000 | 25.000 | 475.000 | 4.750 |
| Production OH | 532.000 | 285.000 | 817.000 | 8.170 |
| **Total** | **15.302.000** | **3.660.000** | **18.962.000** | **189.620** |

Đây là cách nhìn khác của cùng total, không phải bảng chi phí để cộng thêm vào itemization FG.

SAP mô tả các cost component views và khả năng phân tích nguồn gốc nhiều cấp tại [Cost Components](https://help.sap.com/docs/sap_s4hana_cloud/7f47a6d9441c46ac86c96fd27f6015f0/82a6d7531a4d414de10000000a174cb4.html). ID component và assignment thực tế cần map theo configuration của môi trường, không coi bốn nhãn trong bài là delivered structure bắt buộc.

## 11. Kiểm fixed/variable của cùng total

### 11.1. Activity ở SFG

| Dòng | Fixed VND | Variable VND | Total VND |
|---|---:|---:|---:|
| MACHINE 20 H | 2.000.000 | 1.200.000 | 3.200.000 |
| LABOR 30 H | 600.000 | 1.200.000 | 1.800.000 |
| SETUP 2 H | 200.000 | 120.000 | 320.000 |
| **Activity SFG** | **2.800.000** | **2.520.000** | **5.320.000** |

Production OH theo split case: fixed 280.000, variable 252.000. Vật tư 9.000.000 và material OH 450.000 đều variable theo giả định.

~~~text
Fixed SFG = 2.800.000 + 280.000 = 3.080.000.
Variable SFG = 9.000.000 + 2.520.000 + 450.000 + 252.000
             = 12.222.000.
Total SFG = 15.302.000.
~~~

Setup quantity cố định theo lot nhưng có variable rate share 120.000. Đây là ví dụ vì sao không đồng nhất hai nghĩa của “fixed”.

### 11.2. Activity ở FG

| Dòng | Fixed VND | Variable VND | Total VND |
|---|---:|---:|---:|
| MACHINE 10 H | 600.000 | 400.000 | 1.000.000 |
| LABOR 25 H | 750.000 | 1.000.000 | 1.750.000 |
| SETUP 1 H | 60.000 | 40.000 | 100.000 |
| **Activity FG** | **1.410.000** | **1.440.000** | **2.850.000** |

Production OH FG theo split case: fixed 141.000, variable 144.000. BOX 500.000 và material OH 25.000 đều variable.

~~~text
Fixed mới FG = 1.410.000 + 141.000 = 1.551.000.
Variable mới FG = 500.000 + 1.440.000 + 25.000 + 144.000
                = 2.109.000.
Tổng phần thêm = 3.660.000.
~~~

### 11.3. Aggregate fixed/variable của FG

| Nhóm | Fixed VND/lot 100 | Variable VND/lot 100 | Total VND |
|---|---:|---:|---:|
| Vật tư gốc | 0 | 9.500.000 | 9.500.000 |
| Activity | 4.210.000 | 3.960.000 | 8.170.000 |
| Material OH | 0 | 475.000 | 475.000 |
| Production OH | 421.000 | 396.000 | 817.000 |
| **Total** | **4.631.000** | **14.331.000** | **18.962.000** |

Trên EA: fixed 46.310 + variable 143.310 = 189.620. Split phải khớp total và đúng quy tắc case.

Không lấy variable 143.310 làm “giá tồn kho đúng” mặc định. View dùng fixed/variable/full phần nào phụ thuộc cấu hình và policy. SAP giải thích cost component relevance và shares tại [Cost Component](https://help.sap.com/docs/SAP_ERP_SPV/92419cca24534eaebb91b731261d911a/b1a2d553088f4308e10000000a174cb4.html).

Không cộng fixed/variable split với full cost như ba khoản độc lập. Full=Fixed+Variable trong phạm vi đã chốt.

## 12. Thí nghiệm tác động từng yếu tố

Mỗi scenario bắt đầu từ baseline. Giữ nguyên các yếu tố không được nêu; không cộng dồn tất cả thay đổi vào một bảng mới.

### 12.1. Giá RM-AL tăng 40.000 →44.000/KG

Quantity 200 KG không đổi:

~~~text
RM-AL tăng = 200 × 4.000 = 800.000/lot.
Material OH SFG tăng = 5% × 800.000 = 40.000.
SFG tăng 840.000 → 16.142.000/lot, unit 161.420.
FG không áp OH mới lên SFG trong case.
FG tăng 840.000 → 19.802.000/lot, unit 198.020.
~~~

Chênh 8.400/EA không chỉ là 8.000 raw material; 400 là material OH. Cost component split cần phản ánh đúng hai nhóm.

### 12.2. Lượng RM-AL được định giá tăng 200 → 210 KG

Giá 40.000 giữ nguyên. Quantity 210 KG là đầu vào kết quả được cung cấp cho scenario; không khẳng định nó do một field scrap SAP cụ thể.

~~~text
RM-AL tăng = 10 KG × 40.000 =400.000/lot.
Material OH tăng 20.000.
SFG và FG cùng tăng 420.000/lot.
FG total 19.382.000, unit 193.820.
~~~

Không cộng thêm một tỷ lệ scrap lần nữa lên 210 KG. Khi cần kiểm cấu hình scrap, phải có expected quantity từ field/formula thực tế riêng.

### 12.3. Rate MACHINE SFG tăng 160.000 → 180.000/H

Trong case, setup SFG dùng cùng rate máy. Tổng quantity chịu thay đổi là 20 H + 2 H = 22 H.

~~~text
Activity tăng = 22 H × 20.000 =440.000/lot.
Production OH SFG tăng 44.000.
SFG và FG tăng 484.000/lot.
FG total 19.446.000, unit 194.460.
~~~

LABOR SFG, activity FG và các giá vật tư giữ nguyên. Không chỉ tính 20 H rồi bỏ quên setup 2 H dùng cùng rate.

### 12.4. Material OH FG bị áp sai lên cả SFG+BOX

Theo baseline, base đúng chỉ 500.000. Giả sử lỗi base lấy 15.802.000:

~~~text
OH sai = 5% × 15.802.000 =790.100.
OH đúng =25.000.
Chênh =765.100/lot =7.651/EA.

FG lỗi =18.962.000 +765.100 =19.727.100.
Unit lỗi =197.271.
~~~

Đây là FAIL theo policy case. Không kết luận mọi doanh nghiệp áp overhead trên SFG đều sai; lỗi ở đây là không đúng base đã được quy định.

Để sửa, kiểm cost element/origin/base/condition. Không giảm rate chung xuống một tỷ lệ lẻ để vẫn ra 25.000 trên base sai.

### 12.5. Lot 200 ở cả hai cấp

Giữ cùng routing/BOM/giá; SFG setup 2 H/lot, FG setup 1 H/lot. SFG được recost cho 200 EA, không transfer unit cost từ lot 100.

SFG:

~~~text
Material 18.000.000.
Activity = 40 H × 160.000 + 60 H × 60.000 + 2 H × 160.000
         =10.320.000.
Material OH 900.000.
Production OH 1.032.000.
Total 30.252.000, unit 151.260.
~~~

FG:

~~~text
SFG 200 EA: 30.252.000.
BOX 200 EA: 1.000.000.
Activity FG = 20 H × 100.000 + 50 H × 70.000 + 1 H × 100.000
           =5.600.000.
Material OH 50.000.
Production OH 560.000.
Total 37.462.000.
Unit 187.310.
~~~

Unit giảm 2.310 so 189.620: SFG setup dilution 1.760, FG setup dilution 550, đều đã gồm production OH tương ứng.

Expected chỉ đúng nếu lot 200 không làm chọn BOM/routing/price khác. Nếu lower-level lot vẫn 100, phải dùng scenario khác; không tự ép mọi cấp có cùng lot.

### 12.6. FG lot 200 nhưng tái sử dụng SFG unit 153.020 của lot 100

Đây là scenario khác với mục 12.5:

~~~text
SFG 200 EA × 153.020 =30.604.000.
BOX 1.000.000.
Activity FG 5.600.000.
Material OH 50.000.
Production OH 560.000.
FG total 37.814.000.
Unit 189.070.
~~~

Chênh 1.760/EA so 187.310 là hiệu ứng không nhận setup dilution của SFG. Trước khi gọi là lỗi, kiểm transfer policy và source estimate: nếu chủ đích reuse lot 100, số 189.070 có thể đúng cho scenario đó; nếu yêu cầu recost lot 200, nó không đạt.

Một thay đổi lot cấp FG không tự chứng minh tất cả cấp dưới được recost theo cùng lot. Đây là lý do cần giữ source estimate/quantity và cost split khi kiểm rollup.

## 13. Phân biệt phép tính kế hoạch và dữ liệu thực tế

### 13.1. Cùng công thức kinh tế, khác nguồn chứng cứ

| Nhóm | Cost estimate kế hoạch | Chi phí thực tế |
|---|---|---|
| Vật tư | Lượng costing và giá theo valuation logic | Lượng/giá trị thực tế trên chứng từ và valuation context |
| Activity | Lượng từ routing/formula, rate được chọn | Xác nhận/phân bổ activity, rate và revaluation thực tế nếu áp dụng |
| Overhead | Costing sheet trên base kế hoạch | Base/costing sheet của actual calculation theo quy trình |
| Rollup | Cấu trúc và split của cost estimate | Chuỗi actual cost/valuation theo phương pháp được triển khai |
| Bằng chứng | Header, itemization, split, log | Chứng từ, cost object, ledger/period và log xử lý |
| Update | Có thể chỉ lưu estimate | Có tác động posted/allocated theo bước thực tế |

Không lấy số tiền trên purchase invoice thay ngay cho giá trị tiêu hao sản xuất nếu hệ thống đã định giá goods issue bằng cơ sở khác. Muốn so actual material cost phải xác định dòng chi phí thực tế nào thuộc cost object và kỳ đang xét.

Không gọi một current cost estimate là “actual cost” chỉ vì nó dùng giá hiện tại hoặc một actual activity rate. Nó vẫn có thể dùng lượng kế hoạch và những nguồn kế hoạch khác.

### 13.2. Ví dụ phân tích chênh vật tư, không phải chạy variance category SAP

Xét riêng dòng RM-AL cho cùng 100 SFG output, không WIP/khác phạm vi trong ví dụ phân tích:

~~~text
Plan: 200 KG × 40.000 =8.000.000.
Dữ liệu phân tích actual được cung cấp: 210 KG,
giá trị tiêu hao 8.820.000, tương đương 42.000/KG.
Chênh actual-plan = 820.000.
~~~

Một cách phân rã có quy ước rõ:

~~~text
Quantity effect = (210 - 200) × 40.000 =400.000.
Price effect = 210 × (42.000 - 40.000) =420.000.
Total effect = 820.000.
~~~

Đây là analytical bridge dùng actual quantity cho price effect, không phải khẳng định SAP sẽ tự gán đúng hai category trên cho mọi phương pháp variance calculation. Nếu dùng một phương pháp phân rã khác, cần ghi cách phân bổ interaction và giữ tổng khớp.

Không kết luận nguyên nhân kinh doanh chỉ từ quantity effect: có thể là scrap, sai BOM, lỗi nhập, issue vượt định mức hoặc sản lượng/phiên bản khác. Cần chứng từ và dữ kiện vận hành để xác minh.

### 13.3. Ví dụ activity theo từng dòng

Chỉ xét SFG-MACHINE, tách khỏi SETUP:

~~~text
Plan: 20 H × 160.000 =3.200.000.
Dữ liệu actual phân tích: 22 H × 180.000 =3.960.000.
Chênh 760.000.

Quantity effect = (22 - 20) × 160.000 =320.000.
Rate effect = 22 × (180.000 - 160.000) =440.000.
Tổng 760.000.
~~~

Nếu actual 22 H đã bao gồm setup nhưng plan 20 H không bao gồm, phép so không cùng scope và không được dùng như trên. Trong ví dụ này 22 H chỉ là dòng MACHINE, không có SETUP.

Rate thực tế có thể được xác định/revalue vào kỳ kết thúc theo cấu hình. SAP có các bước/job revaluation riêng trong các scope phù hợp; không tự coi xác nhận operation đã dùng final actual rate. Một ví dụ quy trình được mô tả trong [Optional: Run Actual Cost Revaluation on Order](https://help.sap.com/doc/91fb1913a5343c4d0c16464eeb60ef4c/2608/en-US/3F0_S4CLD2608_BPD_EN_IN.pdf#page=30). Dùng đúng product/scope, không sao chép job từ tài liệu khác vào mọi triển khai.

### 13.4. Không tính actual overhead bằng cách đổi chữ plan thành actual

Muốn giải thích actual overhead, cần biết actual base sau các bước liên quan, rate/condition, ngày/kỳ, cost object và cách posted allocation. Nếu base còn thay đổi bởi revaluation hoặc phân bổ khác, trình tự xử lý ảnh hưởng kết quả.

CPC-04 không tạo actual production orders hoặc actual overhead postings. Các số kế hoạch không được dùng làm actual result. Nếu mở rộng thực hành, lập dataset và expected riêng trước khi chạy.

Một credit hoặc cost element được định nghĩa trong costing sheet không thay cho chứng từ actual. Đối chiếu nguồn, đối tượng nhận/ghi có và value thực tế khi nhiệm vụ yêu cầu actual allocation.

## 14. Quy trình chạy và đọc cost estimate

### 14.1. Chuẩn bị dữ liệu và quyền đọc

Trước chạy:

- Có material/plant và các views cần thiết.
- BOM/routing/production version hợp lệ theo phương pháp của hệ thống.
- Work center, cost center/activity mappings và formulas đúng.
- Giá vật tư, activity rates đúng period/date.
- Overhead sheet, base, rate, group/key và cost elements được map.
- Cost component structure/view đã xác định.
- Actor được phép chạy/lưu/đọc kết quả trong phạm vi.
- Không có transfer/reference/additive ngoài baseline.
- Môi trường giả và không cập nhật giá trong lab.

Nếu một object bắt buộc chưa có, đánh dấu thiếu tiền điều kiện. Không tạo thông tin ngân hàng, tax hoặc master thực ngoài nhu cầu case để “làm đầy” dữ liệu.

Tên app/transaction thay đổi theo edition/release. Chọn công cụ material cost estimate hoặc costing run của môi trường, ghi tên thực tế; bài không ép một đường menu chung.

### 14.2. Chạy baseline cấp SFG rồi FG

| Bước | Công việc | Readback cần có |
|---|---|---|
| 1 | Ghi input material/plant/variant/version/dates/lot | Header đúng baseline |
| 2 | Tính SFG | Quantity, price, activity, overhead và unit 153.020 |
| 3 | Phân tích/log rồi lưu theo quy trình | Estimate ID, status, messages và split |
| 4 | Tính FG, dùng đúng SFG baseline | SFG source, quantity 100 EA và value 15.302.000 |
| 5 | Đọc activity/overhead FG | Quantity/rate đúng, baseBOX 500.000 |
| 6 | Đọc total và aggregate split | 18.962.000/lot, 189.620/EA và bốn nhóm |
| 7 | Kiểm fixed/variable theo case | 4.631.000 + 14.331.000 = 18.962.000 |
| 8 | Lưu bằng chứng và ngoại lệ | Không ghi PASS khi còn chênh chưa giải thích |

Nếu luồng costing run tự cost các cấp theo thứ tự, vẫn phải đọc kết quả SFG và FG. Không nhất thiết chạy thủ công hai công cụ khác nhau; thứ tự ở bảng mô tả logic kiểm.

### 14.3. Đọc log trước khi nhìn total cuối

Phân loại message:

- Thiếu quantity structure.
- Không có giá hoặc không đạt strategy ưu tiên.
- Không có rate theo period/version.
- UoM/conversion không hợp lệ.
- Dữ liệu master/status/relevance.
- Transfer/reference hoặc dependency chưa sẵn sàng.
- Overhead/cost component assignment.
- Authorization hoặc lỗi kỹ thuật.

Không bỏ warning chỉ vì cost estimate có total. Warning có thể cho biết fallback hoặc dữ liệu không đúng policy. Cũng không tự nâng mọi warning thành lỗi nếu thiết kế cho phép và đã được kiểm; kết luận dựa vào mục tiêu nghiệp vụ.

Không thay message setting để làm batch xanh mà bỏ qua nguyên nhân thiếu giá/rate. Một run “processed” không tự là tất cả material đã được nghiệm thu.

### 14.4. Đối chiếu ở đúng lớp

~~~text
1. Header và đơn vị:
   cùng material/plant/date/lot/view/currency?
2. Quantity:
   lượng BOM và activity đúng chưa?
3. Source price/rate:
   nguồn thực tế, price unit và validity đúng chưa?
4. Value:
   quantity×unit price khớp từng dòng?
5. Overhead:
   base/rate/condition đúng?
6. Rollup:
   không bỏ cấp dưới, không cộng hai lần?
7. Split:
   total, component, upper/lower và fixed/variable cùng khớp?
8. Process:
   estimate được lưu đúng ID, không update giá ngoài lab?
~~~

Không nhảy thẳng từ bước1 đến total. Sai lượng và sai giá có thể bù nhau; thiếu base và tăng rate có thể làm cùng amount nhưng khác chính sách.

### 14.5. Rounding và price unit của kết quả

Nếu hệ thống lưu nhiều chữ số nhưng hiển thị ít chữ số, giữ giá trị chi tiết cần thiết để cân đối. Tổng unit đã làm tròn nhân lot có thể khác total một lượng nhỏ theo quy tắc rounding.

Mọi tolerance phải được chốt theo currency/precision và field, không đặt tùy ý để bỏ qua sai một component. CPC-04 được thiết kế cho phép tính chính xác tới VND với số đã cho.

Không dùng rounding để giải thích chênh hàng trăm nghìn khi rate/unit sai. Phân loại nguyên nhân theo driver trước.

## 15. Bảng chẩn đoán và sửa đúng nguồn

| Kết quả quan sát | Điểm cần kiểm | Cách xử lý phù hợp |
|---|---|---|
| RM-AL 8.000.000 thành 800.000.000 | Price unit 100 KG bị coi là 1 KG | Sửa hiểu/maintain unit đúng, không chia total báo cáo |
| Quantity RM thiếu hoặc thừa | BOM/date/base/scrap/fixed/relevance | Đọc cấu trúc thực sự, sửa đúng master/quy tắc |
| Material price đúng nhưng value sai | UoM/quantity/currency/price unit | Chuẩn hóa cơ sở so rồi tính từng dòng |
| SFG activity không có | Formula/control key/relevance/rate | Xác định thiếu quantity hay thiếu rate |
| Machine cost SFG bằng rate FG | Work center/activity/center mapping | Trỏ đúng nguồn, không tăng giờ để bù |
| Setup bị nhân với 100 EA | Formula/lot dependence | Sửa quantity rule, giữ rate đúng |
| Overhead không xuất hiện | Sheet/key/group/condition/base/date | Tìm điều kiện thiếu; không nhập additive thay |
| Material OH FG 790.100 | Base gồm SFG trái policy | Sửa base/assignment, không giảm rate lẻ |
| Production OH bị tính lặp activity SFG tại FG | Scope base hoặc rollup sai | Chỉ base cấp FG theo case, giữ OH cấp SFG chuyển lên |
| Total FG cộng cả SFG và chi tiết cấp SFG | Double count trong báo cáo/phân tích | Chọn một cách tổng hợp nhất quán |
| Total đúng nhưng split gom SFG vào raw | Mapping/cost component transfer/view | Giữ nguồn gốc đúng, không chỉ kiểm total |
| Giá RM đổi mà FG không đổi | Transfer/reference/source estimate | Kiểm dữ liệu reuse và mục tiêu recost |
| Fixed/variable lệch nhưng total đúng | Rate split, overhead split, selected view | So share từng activity/base |
| Full cost khác COGM | Component view/capitalization scope | So cùng view, không gộp chi phí bán hàng vào case |
| Kết quả mới khác lần trước | Master/config/source version đã đổi | Ghi phiên bản và xác định thay đổi hợp lệ |
| Chỉ lưu estimate nhưng bị báo đã release | Nhầm bước xử lý | Đọc trạng thái price update, không suy từ saved |
| Dữ liệu có nhưng user không thấy | Permission/filter/layout | Kiểm bằng actor đúng, không tự coi amount 0 |

Không sửa trên lớp báo cáo nếu nguồn master/config mới là nguyên nhân. Ngược lại, master đúng mà report double count thì sửa query/aggregation, không đổi quantity BOM để khớp report sai.

### 15.1. Mẫu defect

~~~text
DEFECT_ID:
SCENARIO_RUN_ESTIMATE:
PRODUCT_EDITION_RELEASE:
MATERIAL_PLANT_DATES_LOT_VIEW_CURRENCY:
OBJECT_LAYER: QUANTITY / PRICE / ACTIVITY / OVERHEAD / ROLLUP / SPLIT / PROCESS
EXPECTED:
ACTUAL:
SOURCE_RECORD_OR_CONFIGURATION:
ITEMIZATION_AND_LOG_EVIDENCE:
COST_COMPONENT_EVIDENCE:
CAUSE_VERIFIED_OR_NOT:
APPROVED_CORRECTION:
RETEST_SINGLE_LINE:
RETEST_LEVEL_TOTAL:
RETEST_PARENT_ROLLUP:
RETEST_SPLIT:
OPEN_IMPACT_OWNER:
~~~

Không điền cause là “SAP tính sai” khi mới biết total khác. Cần trace driver và bước xử lý. Nếu chưa xác minh, ghi chưa xác định, giữ evidence cho đúng run.

### 15.2. Hồi quy sau sửa

- Sửa giá RM: kiểm dòng RM, materialOH, SFG total và FG rollup.
- Sửa rate máy SFG: kiểm machine và setup cùng dùng rate, production OH và FG.
- Sửa base OH FG: kiểm BOX đủ điều kiện, SFG bị loại theo policy, split và total.
- Sửa formula lot: kiểmlot 100 vàlot 200, quantity tỷ lệ/fixed, cấu trúc được chọn.
- Sửa cost component mapping: total phải giữ nếu chỉ đổi phân loại, split phải đúng.
- Sửa transfer: chứng minh source estimate mới/cũ được chọn đúng và không double count.

Mỗi bản sửa phải giữ các dòng không thuộc thay đổi. Không rerun toàn bộ nhiều lần rồi chỉ lưu kết quả cuối khi không còn biết thay đổi nào làm chênh lệch biến mất.

## 16. Ma trận kiểm thử CPC-04

| Mã | Nội dung | Expected/kết luận cần có |
|---|---|---|
| CP-01 | Header và phạm vi | Đúng FG/SFG, P410, tháng 03/2027, lot 100, VND, view đã chốt |
| CP-02 | RM quantity SFG | 200 KG RM-AL, 400 EA RM-BOLT |
| CP-03 | Material price unit | 4.000.000/100 KG và 250.000/100 EA được định giá đúng |
| CP-04 | SFG activity quantities | 20 H, 30 H, 2 H và nguồn công thức |
| CP-05 | SFG activity rates | 160.000/H, 60.000/H, setup dùng rate máy |
| CP-06 | SFG material OH | 450.000 trên base 9.000.000 |
| CP-07 | SFG production OH | 532.000 trên base 5.320.000 |
| CP-08 | SFG total/split | 15.302.000/lot, 153.020/EA, split bốn nhóm |
| CP-09 | FG material items | 100 SFG trị giá 15.302.000 và 100 BOX trị giá 500.000 |
| CP-10 | FG activity | 10 H/25 H/1 H, tổng 2.850.000 |
| CP-11 | FG overhead base | BOX 500.000, activity FG 2.850.000; không tính lặp SFG |
| CP-12 | FG total | 18.962.000/lot, 189.620/EA |
| CP-13 | Aggregate split | 9.500.000/8.170.000/475.000/817.000 |
| CP-14 | Upper/lower view | Lower 15.802.000 + upper 3.160.000 theo định nghĩa đã chốt |
| CP-15 | Fixed/variable | 4.631.000 + 14.331.000 = 18.962.000 |
| CP-16 | Giá AL 44.000 | FG 19.802.000, unit 198.020 |
| CP-17 | Quantity AL 210 KG | FG 19.382.000, unit 193.820 |
| CP-18 | Rate máy SFG 180.000 | FG 19.446.000, unit 194.460 |
| CP-19 | Base OH sai có chủ đích | Phát hiện FG 19.727.100, unit 197.271 trái policy |
| CP-20 | Lot 200 cả hai cấp recost | FG 37.462.000, unit 187.310 |
| CP-21 | FG 200 reuse SFG lot 100 | FG 37.814.000, unit 189.070; giải thích source |
| CP-22 | Thiếu price/rate | Phát hiện nguồn thiếu, không coi 0 là hợp lệ vô căn cứ |
| CP-23 | UoM MIN/H | Quy đổi đúng, không lệch 60 lần |
| CP-24 | Rollup khi chạy lại | Đúng estimate/source mới, không gộp nhiều scenario |
| CP-25 | Save/update | Không mark/release trong lab; không báo nhầm đã update giá |
| CP-26 | Bằng chứng | Header, log, itemization, split, source và actual cùng run |

Các số là kỳ vọng, không phải kết quả thực thi. CP-19 tái hiện lỗi trên bản sao chỉ đạt về khả năng phát hiện lỗi khi bằng chứng cho thấy policy bị vi phạm; dữ liệu chuẩn vẫn phải sửa về base BOX. Không dùng số lỗi làm expected của baseline.

Thiếu rate hoặc price có thể gây message khác nhau theo setting. Kết luận quan trọng là không chấp nhận chi phí thiếu nguồn theo policy; không bịa một mã message bắt buộc.

## 17. Bài thực hành độc lập

### 17.1. Đề bài

Dùng CPC-04, không thao tác dữ liệu thật:

- FG 100 EA cần 100 SFG và 100 BOX.
- SFG 100 EA cần 200 KG RM-AL, 400 EA RM-BOLT.
- Giá RM-AL 40.000/KG, RM-BOLT 2.500/EA, BOX 5.000/EA.
- SFG: machine 20 H × 160.000, labor 30 H × 60.000, setup 2 H × 160.000.
- FG: machine 10 H × 100.000, labor 25 H × 70.000, setup 1 H × 100.000.
- SFG material OH 5% trên RM, production OH 10% trên activity SFG.
- FG material OH 5% chỉ trên BOX, production OH 10% chỉ trên activity FG.
- Không overhead trên overhead, không scrap/additive/FX.
- Baseline recost cả hai cấp theo lot 100, không price update.
- Fixed/variable rates dùng bảng mục 8.5; vật tư và material OH variable; production OH theo split activity.
- Các scenario độc lập, không cộng dồn.

Nhiệm vụ:

1. Lập bảng quantity và price unit cho từng vật tư; chỉ ra lỗi nếu 4.000.000/100 KG bị coi là price/KG.
2. Tính activity từng dòng, subtotal và overhead của SFG; đưa ra unit cost và split.
3. Tính FG bằng material items cấp FG, activity và overhead mới.
4. Lập aggregate cost components không làm mất activity/OH của SFG.
5. Giải thích khác nhau giữa “phần thêm để từ SFG thành FG” và upper-level report khi BOX là material component.
6. Tính fixed/variable tổng FG và nêu vì sao fixed setup quantity không đồng nghĩa fixed cost share.
7. Tính FG khi RM-AL 44.000/KG; chỉ ra phần material và OH tăng.
8. Tính FG khi quantity RM-AL 210 KG và nêu điều gì chưa thể suy về scrap field.
9. Tính FG khi SFG machine/setup 180.000/H; giải thích vì sao phải xét 22 H.
10. Tính lỗi khi FG material OH lấy 5% cả SFG+BOX; đề xuất cách sửa đúng base.
11. So lot 200 recost cả hai cấp với FG 200 reuse SFG lot 100.
12. Phân rã chênh RM-AL plan 200 KG × 40.000 so với dữ liệu phân tích actual 210 KG × 42.000 theo quy ước mục 13.
13. Viết biên bản kiểm thử có expected, actual chưa chạy, source, log, itemization, split và trạng thái price update.
14. Chọn hai lỗi quantity/price có thể bù nhau ra đúng total; nêu bằng chứng để không đánh PASS nhầm.

Nếu có tenant giả được cấp, điền kết quả thực tế và liên kết chứng cứ. Nếu chỉ lập kế hoạch, để CHƯA THỰC HIỆN; không sao chép expected vào actual.

### 17.2. Phần tự đối chiếu

**1. Vật tư.** SFG có RM-AL 200 KG, RM-BOLT 400 EA; FG có 100 SFG/100 BOX. RM-AL 8.000.000, RM-BOLT 1.000.000, BOX 500.000. Giá 4.000.000/100 KG là 40.000/KG; không lấy 200 × 4.000.000. Giữ raw price/UoM để truy nguồn.

**2. SFG.** Activity 3.200.000 + 1.800.000 + 320.000 = 5.320.000. Material 9.000.000, material OH 450.000, production OH 532.000. Total 15.302.000, unit 153.020. Setup 2 H cho lot, không nhân 100 lần.

**3. FG.** Material items 15.802.000, activity 2.850.000, material OH 25.000, production OH 285.000. Total 18.962.000, unit 189.620. Base material OH chỉ BOX theo đề, không toàn bộ SFG.

**4. Aggregate.** Vật tư gốc 9.500.000, activity 8.170.000, material OH 475.000, production OH 817.000. Tổng 18.962.000. Đây là cách nhìn khác của cùng chi phí, không cộng thêm vào itemization. SFG không bị gom toàn bộ vào raw material origin.

**5. Hai subtotal.** Phần thêm từ SFG 15.302.000 lên FG 18.962.000 là 3.660.000, có BOX 500.000. Trong upper/lower của case, BOX là material component: lower 15.802.000, upper activity/OH 3.160.000. Không đổi nhãn 3.660.000 thành upper level mà bỏ qua 500.000.

**6. Fixed/variable.** Activity fixed 4.210.000, variable 3.960.000. Production OH fixed 421.000, variable 396.000. Vật tư 9.500.000 và material OH 475.000 variable. Total fixed 4.631.000, variable 14.331.000. Trên EA: 46.310 + 143.310 = 189.620. Setup SFG 2 H có fixed 200.000 và variable 120.000 theo rate; quantity fixed không xóa variable share.

**7. Giá RM-AL.** Tăng 800.000 material và 40.000 material OH ở SFG; FG tăng 840.000/lot, unit 198.020. Base FG không tính thêm trên SFG theo policy nên không có 5% tăng thêm tại FG.

**8. Quantity 210 KG.** Tăng 400.000 material và 20.000 material OH; FG 19.382.000, unit 193.820. Quantity đã được cho; chưa chứng minh field/formula scrap nào tạo nó. Không nhân thêm 5% lần nữa.

**9. Rate máy SFG.** 20 H machine + 2 H setup = 22 H. Tăng rate 20.000 tạo 440.000 activity và 44.000 production OH; FG 19.446.000, unit 194.460. Labor và FG rates giữ nguyên.

**10. Base OH sai.** 5% × 15.802.000 = 790.100 thay 25.000, tăng 765.100. FG 19.727.100, unit 197.271. Sửa eligible base để chỉ BOX, không bẻ rate chung thành một tỷ lệ lẻ bù base.

**11. Lot 200.** Recost SFG 200 cho unit 151.260, FG 187.310. Nếu FG 200 dùng SFG unit 153.020 từ lot 100, FG 189.070. Chênh 1.760/EA là setup dilution của SFG chưa được nhận. Không kết luận sai hệ thống trước khi kiểm transfer/source policy.

**12. Analytical bridge.** Plan 8.000.000, dữ liệu actual phân tích 8.820.000, chênh 820.000. Quantity effect 400.000, price effect 420.000 theo actual quantity cho price effect. Không khẳng định đó là variance categories SAP tự động trong mọi phương pháp; cần đúng scope 100 SFG và không trộn invoice với consumption valuation.

**13. Nhật ký.** Có material/plant/date/lot/view/variant/source estimate nếu có; quantity/price/rate/OH base; header/log/itemization/split. Actual chưa chạy phải ghi rõ. Không báo đã update standard price từ chỉ estimate saved.

**14. Lỗi bù trừ.** Ví dụ giả định quantity cao hơn nhưng unit price thấp hơn có thể cho cùng cost; hoặc thiếu activity nhưng overhead bị tăng sai base có thể cho cùng total. Kiểm riêng quantity/source price, rate và cost components để không đạt PASS nhầm. Không cần tạo lỗi thật trên môi trường chung để nêu ví dụ.

## 18. Tiêu chí nghiệm thu và mẫu bàn giao

### 18.1. Điều kiện đạt trong phạm vi bài

- Cùng material/plant/ngày/lot/currency/view giữa expected và actual.
- Quantity vật tư và activity có nguồn rõ, đúng đơn vị và công thức.
- Price/rate đúng source, validity, period/version và price unit.
- Không xem dữ liệu thiếu là zero hợp lệ.
- Overhead có base/rate/condition đúng policy, không tính lặp ngoài chủ đích.
- SFG được rollup đúng, không mất nguồn gốc hoặc cộng hai lần.
- Total, split, upper/lower và fixed/variable khớp định nghĩa.
- Scenario độc lập có expected và source riêng.
- Thay đổi lot không bị suy thành mọi cấp tự recost khi chưa chứng minh.
- Planned estimate được tách khỏi actual postings và price update.
- Mọi ca chưa chạy/BLOCKED có lý do, không được gộp vào PASS.

Không dùng một tolerance rộng để bỏ qua sai BOM/rate/base. Nếu có chênh do rounding, ghi field/precision và bằng chứng phù hợp.

### 18.2. Mẫu bàn giao phép tính

~~~text
COSTING_CASE: CPC-04
ENVIRONMENT_PRODUCT_EDITION_RELEASE:
MATERIAL_PLANT_AND_ORGANIZATION:
LEDGER_VIEW_CURRENCY:
RUN_ESTIMATE_VARIANT_VERSION:
DATES_AND_LOTS_BY_LEVEL:
QUANTITY_STRUCTURE_SOURCE:
MATERIAL_QUANTITY_PRICE_UNIT_SOURCE:
ACTIVITY_FORMULA_QUANTITY_RATE_SOURCE:
OVERHEAD_SHEET_BASE_RATE_CONDITIONS:
LOWER_LEVEL_TRANSFER_OR_RECOST:
ITEMIZATION_TOTALS:
COST_COMPONENT_SPLIT:
UPPER_LOWER_LEVEL_RECONCILIATION:
FIXED_VARIABLE_RECONCILIATION:
SCENARIO_COMPARISONS:
LOG_WARNINGS_AND_POLICY_DECISIONS:
ACTUAL_RESULT: CHUA_THUC_HIEN
EVIDENCE_INDEX:
OPEN_DEFECTS_OWNER:
PRICE_UPDATE_STATE:
REVIEW_AND_SIGNOFF_BY_SCOPE:
~~~

Bàn giao cần giúp người nhận đi từ một total về từng driver và nguồn dữ liệu. Khi mỗi quantity, price, rate, base và rollup đều được giải thích, kết quả mới có thể dùng để đánh giá cấu hình và quy trình nghiệp vụ.
