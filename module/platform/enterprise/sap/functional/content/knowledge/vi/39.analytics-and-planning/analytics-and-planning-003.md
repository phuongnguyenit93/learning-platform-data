# Thiết kế model SAC với dimension, measure, hierarchy và granularity để tránh nhân đôi số liệu

## 1. Bối cảnh, phạm vi và mục tiêu

Trong chương **Phân tích và kế hoạch** của **SAP_FUNCTIONAL**, báo cáo SAP Analytics Cloud (**SAC**) thường ghép dữ liệu tài chính (**FI/CO**), mua hàng (**MM**), bán hàng (**SD**), sản xuất (**PP**) và logistics. Một dashboard có thể hiển thị doanh thu, lượng bán, hàng tồn cuối kỳ và kế hoạch theo tháng. Vấn đề không chỉ là chọn biểu đồ đúng: nếu model dùng **khóa không duy nhất**, **quan hệ một-nhiều sai chiều**, **sai cấp hạt dữ liệu (grain/granularity)** hoặc **cộng tổng một chỉ tiêu không có tính cộng dồn**, con số sẽ tăng bất thường dù màn hình không báo lỗi.

Năng lực SAP Functional trong tình huống này là **cấu hình và kiểm chứng quy trình nghiệp vụ**, đồng thời **đối chiếu dữ liệu chủ, chứng từ và bút toán giữa các phân hệ** để truy nguyên sai lệch. Người thiết kế model cần đi từ **ý nghĩa KPI → chứng từ nguồn → hạt dữ liệu → dimension → measure → hierarchy → quy tắc tổng hợp và đối chiếu**, chứ không bắt đầu bằng việc kéo các trường dữ liệu lên chart.

Sau bài học, người học có thể:

1. Phân biệt rõ **dimension**, **attribute**, **measure**, **hierarchy**, **fact**, **model** và **grain** trong SAC.
2. Định nghĩa **khóa duy nhất của fact**, lựa chọn cấp ngày/tháng, chứng từ/item, tổ chức, tiền tệ, phiên bản kế hoạch và loại số liệu.
3. Chọn phép tổng hợp **SUM, COUNT DISTINCT, weighted average, end-of-period balance** phù hợp với từng KPI.
4. Nhận ra quan hệ **one-to-many**, **many-to-many**, lịch sử dữ liệu chủ, hierarchy không phù hợp hoặc phép nối nhiều fact gây **fan-out**.
5. Thiết kế model kế hoạch có **Version, Date, organizational dimensions**, tính đúng **Actual–Plan** và kiểm soát nhập/allocate dữ liệu.
6. Thử nghiệm model ở nhiều mức drill-down và chứng minh tổng SAC **khớp nguồn SAP** cùng phạm vi.

> **Phạm vi và lưu ý phiên bản:** Bài dùng khái niệm mô hình dữ liệu SAC có thể áp dụng cho nhiều kiểu model. Các khả năng cụ thể của **acquired/import model**, **live model** qua SAP BW/S/4HANA/Datasphere, **model có nhiều measures**, **account-based model**, **planning-enabled model**, hierarchy, calculation và data access control thay đổi theo nguồn, loại model, release và quyền truy cập. Không mặc định SAC thực hiện được phép sửa nguồn, tạo mọi kiểu hierarchy hay nhập kế hoạch trên mọi live connection. Các số liệu minh họa dưới đây là giả định, không phải dữ liệu của công ty.

## 2. Sáu khái niệm quyết định một model không nhân đôi

| Khái niệm | Câu hỏi thiết kế | Ví dụ SAP |
|---|---|---|
| **Fact** (dữ kiện phát sinh) | Một dòng đại diện **sự kiện kinh tế hoặc snapshot nào**? | Dòng hóa đơn SD, dòng bút toán FI, dòng movement MM, kế hoạch theo tháng |
| **Grain** (cấp hạt) | **Khóa nào làm một dòng fact duy nhất**? | Billing document + item; company code + fiscal year + accounting document + line item |
| **Dimension** (chiều phân tích) | Theo **ai, cái gì, ở đâu, khi nào, phiên bản nào**? | Material, customer, plant, profit center, date, version |
| **Attribute** (thuộc tính) | Thông tin mô tả hoặc phân loại một member dimension? | Tên material, material group, địa bàn của customer, unit |
| **Measure** (chỉ tiêu) | Giá trị **đo đếm** và phép tổng hợp nào có nghĩa nghiệp vụ? | Net sales VND, quantity EA, inventory balance, unit price |
| **Hierarchy** (cây tổng hợp) | Các member cha–con tổng hợp theo **cấu trúc quản trị** nào? | Company → profit center; product group → product; fiscal year → quarter → month |

Điều quan trọng nhất: **một measure không tự có ý nghĩa đúng nếu thiếu grain, unit/currency và aggregation rule**. Tên trường “Amount” không đủ để biết có được cộng tổng theo ngày, khách hàng hoặc tài khoản hay không.

### 2.1. Grain là một cam kết, không phải tùy chọn hiển thị

Ví dụ **billing item**: mỗi dòng đã hạch toán hợp lệ của hóa đơn bán hàng có một khóa **billing document + item** trong ngữ cảnh hệ thống/client. Grain này giữ được lượng, giá trị và tham chiếu đơn hàng ở cấp item. Nếu đưa thêm **warehouse task** vào từng dòng, một item bán hàng có thể xuất hiện hai hoặc ba lần vì có nhiều lần picking; đó **không còn grain một dòng/billing item**.

Ngược lại, báo cáo kế hoạch theo tháng thường có grain **Version + Month + Product + Plant + Currency/Unit**. Một dòng kế hoạch **120 EA trong tháng 03** không thể đem so trực tiếp với một dòng giao dịch thực tế đơn lẻ **12 EA ngày 05/03** nếu chưa tổng hợp actual lên tháng, hoặc chưa tách kế hoạch xuống ngày bằng quy tắc phân bổ được phê duyệt.

### 2.2. Một công thức ngắn để nhớ

\[
\boxed{\text{Fact key} + \text{Meaning of measure} + \text{Aggregation rule} = \text{Grain contract}}
\]

Trong model thực tế cần bổ sung **đơn vị, currency, timezone, posting period, ledger, trạng thái**. Ví dụ hai dòng cùng document và item nhưng khác **ledger** không được xem là cùng một dòng FI khi mô hình cố ý so nhiều ledger; ngược lại nếu KPI chỉ dùng một ledger, phải **lọc cố định ledger** trước khi tổng hợp.

## 3. Thiết kế từ use case: chốt KPI trước khi chọn nguồn

Đặt câu hỏi về người dùng, quyết định kinh doanh và phạm vi dữ liệu trước khi tạo dimension/measure. Một KPI có thể có nhiều định nghĩa hợp lệ: **doanh thu theo billing date** khác **doanh thu đã post FI theo posting period**; **hàng tồn MM-IM** khác **available stock trong EWM**; **sản lượng xác nhận PP** khác **thành phẩm nhập kho GR**.

| KPI | Nguồn và grain ưu tiên cần xác minh | Dimension cần thiết | Quy tắc tổng hợp |
|---|---|---|---|
| Doanh thu hóa đơn (chưa thuế) | Billing document item hoặc fact kế toán FI đã chuẩn hóa, **không tự gộp cả hai** | Billing period, sales org, customer, material, currency | Tổng net value cùng trạng thái/kỳ; xử lý credit memo và canceled document đúng dấu |
| Sản lượng bán | Billing item, outbound delivery item hoặc GI tùy định nghĩa | Material, base UoM, plant, date | Tổng sau quy đổi cùng UoM và loại chuyển động |
| Giá bán bình quân | Từ **doanh thu/lượng** trên cùng nhóm item | Product, customer, month | \(\sum\text{revenue}/\sum\text{quantity}\), **không SUM unit price** |
| Số hóa đơn | Billing document header hoặc distinct billing ID từ fact item | Customer, sales org, month | Đếm billing document duy nhất theo scope; item count là KPI khác |
| Chi phí sản xuất | CO/FI line item gắn cost object, theo controlling scenario | Order, plant, cost element, period, ledger | Sum signed actual postings sau lọc điều chỉnh và phân loại |
| Tồn kho cuối tháng | **Snapshot cuối tháng** hoặc tính từ opening + movement | Material, plant, SLoc, stock type, month, UoM | Cộng được theo vật tư/bin phù hợp, **không cộng dồn qua tháng** |
| Công nợ còn mở | Open-item **as-of date** hoặc snapshot tại ngày báo cáo | BP, company code, currency, account, date | Sum outstanding cùng một ngày; không cộng snapshots nhiều ngày |
| Forecast demand | Planning fact tại Month–Product–Plant–Version | Version, time, product, plant | Sum lượng trong cùng version, UoM và cấp tổ chức không trùng |
| Chênh lệch Actual–Plan | Hai facts đã **align grain và definition** | Month, product, plant, scenario/version | Actual trừ Plan, không cộng hai kịch bản như cùng một sự kiện |

**Decision record cần ghi lại:** Owner KPI, định nghĩa, transaction boundary, dữ liệu đã post hay mới planned, độ trễ làm tươi, currency/UoM, loại date, grain, aggregation, scope filter, tài liệu nguồn, tolerance đối chiếu và các loại ngoại lệ.

## 4. Thiết kế fact grain và khóa duy nhất

### 4.1. Lựa chọn grain theo bản chất dòng dữ liệu

| Loại fact | Grain có thể chọn | Chú ý |
|---|---|---|
| **SD billing** | System/client + billing document + item; có thể thêm semantic line type nếu nguồn sinh thêm dòng | Item đã hủy/credit memo cần xử lý dấu và trạng thái |
| **FI actual** | System/client + company code + fiscal year + accounting document + line item + **ledger** khi cần | Không cộng nhiều ledger/currency amount thành một measure |
| **MM material movement** | System/client + material document + year + item | Movement reversal, stock type, plant/SLoc, batch và quantity sign |
| **PP confirmation** | Order + operation + confirmation identifier/counter | Xác nhận một operation có thể nhiều lần; không gộp chỉ bằng order |
| **EWM warehouse task** | Warehouse + WT identifier/item theo kiến trúc | Một item delivery có thể nhiều WT qua nhiều bước; không dùng tổng WT qty như delivered qty |
| **Stock snapshot** | Snapshot date + plant + SLoc/bin + material + stock type + batch/HU/owner nếu áp dụng | Cộng trong cùng snapshot, không cộng qua thời gian |
| **Planning** | Version + time period + product + org + account/measure semantics + currency/UoM | Không bỏ version hay measure type khi có nhiều kịch bản |

**Khóa ở bảng trên là mẫu phân tích**, không phải cam kết khóa vật lý của mọi bảng CDS, OData, SAP BW hoặc SAP Datasphere. Phải kiểm tra **metadata của view/data source thực tế**, đặc biệt khi có semantic key, key date, analytic aggregation hoặc representation theo nhiều currency type.

### 4.2. Quy trình định nghĩa grain

1. Viết câu: “**Mỗi dòng đại diện cho ...**”. Ví dụ: mỗi dòng **một billing document item đã qua điều kiện chọn**.
2. Liệt kê trường tạo **khóa duy nhất** ở cấp đó: system, client, document, year/period nếu ID được tái sử dụng, item, ledger hoặc version nếu có.
3. Xác định **measure nào gắn trực tiếp với fact**: net billing amount, billed quantity. Header amount không phải là measure có thể cộng lặp ở item.
4. Xác định dimensions tham chiếu **many-to-one** từ fact sang dimension: một product key dẫn tới **một product member hợp lệ tại key date**.
5. Chốt thời gian: **billing date, posting date, document date, fiscal period** khác nhau; chọn theo KPI và giữ trường phụ để truy nguồn.
6. Xác định currency, UoM, sign convention, reversal/cancellation logic và bút toán liên phân hệ không được trộn.
7. Ghi các quan hệ one-to-many còn lại ở dạng **fact khác, bridge hoặc bảng tổng hợp**, không lén join vào fact hiện tại.

### 4.3. Kiểm tra tính duy nhất

Tại bất kỳ bước chuẩn bị dữ liệu nào có SQL (ví dụ upstream view hoặc data mart), ý tưởng kiểm tra:

```sql
-- Mã minh họa: thay tên cột/bảng bằng nguồn thực tế.
SELECT source_system, billing_document, billing_item,
       COUNT(*) AS rows_per_business_key
FROM billing_item_fact
WHERE record_status = 'VALID'
GROUP BY source_system, billing_document, billing_item
HAVING COUNT(*) > 1;
```

Nếu query trả dòng, không vội xóa “duplicate”. Có thể đang thiếu **client**, **logical source**, **version** hoặc một thành phần khóa quan trọng khác; cũng có thể nguồn đã trả **hai records hợp lệ ở cấp nhỏ hơn dự kiến**. Cần quyết định **grain thật sự** trước khi aggregate. Dùng DISTINCT toàn bộ dòng hoặc SUM(DISTINCT amount) không phải thuốc chữa nhân đôi vì **hai item hợp lệ có thể cùng một số tiền**.

## 5. Dimension: khóa định danh, thuộc tính và quan hệ

### 5.1. Dimension phải có khóa ổn định

Một dimension vật tư có thể chứa:

| Trường | Vai trò | Kiểm soát |
|---|---|---|
| **Product_ID** | Member key | Duy nhất trong phạm vi nguồn và mô hình đã chọn |
| Product_Name | Description | Có thể nhiều ngôn ngữ; không dùng tên làm key |
| Base_UoM | Attribute | Dùng cho convert quantity, không suy từ mô tả |
| Product_Group | Attribute/hierarchy assignment | Kiểm tra một member thuộc cấu trúc nào, ở ngày nào |
| Division | Attribute | Có thể trống hoặc đổi theo thời gian |
| Valid_From / Valid_To nếu nguồn có lịch sử | Effective date của assignment | Tránh hai bản dimension cùng hiệu lực cho một key |

**Tên hiển thị không phải khóa:** hai material có thể cùng mô tả nhưng khác ID; một material có description tiếng Việt và tiếng Anh. Nếu join fact bằng **Product_Name**, rất dễ tạo fan-out hoặc gán nhầm. Với master data dùng **dữ liệu theo thời gian** (*slowly changing dimension, SCD*), phải xác định **key date** và ngăn **khoảng hiệu lực chồng lấn**. Trường hợp SAC sử dụng dimension hiện hành không có lịch sử, nhãn nhóm sản phẩm có thể khác thời điểm phát sinh; báo cáo cần công bố đây là hierarchy **current view**, không giả định tự động khôi phục lịch sử.

### 5.2. Một thực thể, nhiều vai trò

Cùng một **Business Partner** có thể xuất hiện dưới vai trò **Sold-To**, **Ship-To**, **Bill-To**, **Payer**. Nếu KPI là “doanh thu theo người mua hàng”, phải biết sử dụng vai trò nào; join sai customer role có thể thay đổi tổng theo khách hàng dù tổng toàn công ty còn khớp.

Trong FI, **company code** và **controlling area**, **profit center** và **cost center**, **plant** và **storage location** là những trục có quan hệ nghiệp vụ nhưng không được xem là cùng một dimension. Một profit center có thể được gán từ dữ liệu chủ hoặc trên bút toán; phân tích theo **profit center đã hạch toán** có thể khác lấy assignment **hiện hành** của material.

### 5.3. Cardinality phải kiểm chứng

| Quan hệ | Có thể an toàn khi nào? | Rủi ro |
|---|---|---|
| Fact item → product dimension **N:1** | Product key tại key date xác định tối đa một member | Product bị nhân do nhiều bản ngôn ngữ/hiệu lực |
| Fact item → customer dimension **N:1** | Một customer đúng vai trò và phạm vi | Nhiều sales area records nếu join chỉ bằng BP ID |
| Billing item → warehouse tasks **1:N** | Hai fact riêng, bridge hoặc xử lý logic được thiết kế | Revenue nhân theo số WT |
| Billing item → billing header **N:1** | Header key duy nhất; header attribute chỉ để mô tả | Header amount bị cộng một lần cho mỗi item |
| Fact A ↔ Fact B **N:M** qua product/month | Các fact aggregate về grain thống nhất hoặc phân tích tách riêng | Hai tập sự kiện nhân chéo số dòng |

Không chỉ dựa vào khai báo cardinality của mô hình. Kiểm tra **dữ liệu thực** sau filter theo kỳ, nguồn, ngôn ngữ, trạng thái; một join được khai báo N:1 vẫn nhân dòng nếu lookup thực tế có hai bản ghi khớp.

## 6. Hierarchy: cho phép drill-down nhưng không được nhân giá trị

### 6.1. Cây tổng hợp nghiệp vụ

Một hierarchy sản phẩm đơn giản:

```mermaid
flowchart TD
    A["ALL_PRODUCTS"] --> B["FG: Thành phẩm"]
    A --> C["RM: Nguyên liệu"]
    B --> D["FG-100"]
    B --> E["FG-200"]
    C --> F["RM-100"]
```

Nếu **FG-100 = 12.000.000 VND** và **FG-200 = 8.000.000 VND** trong cùng scope thì nút FG phải là **20.000.000 VND**. Giá trị **20 triệu của nút cha** là **kết quả tổng hợp các leaf**, không phải một bản ghi fact mới có thể cộng thêm vào các leaf.

| Nút | Loại | Measure doanh thu |
|---|---|---:|
| FG-100 | Leaf | 12.000.000 VND |
| FG-200 | Leaf | 8.000.000 VND |
| **FG** | Parent | **20.000.000 VND (calculated roll-up)** |

Nếu import một tệp chứa **cả ba dòng** và coi dòng FG là dữ liệu chi tiết như hai dòng sản phẩm, tổng ALL_PRODUCTS thành **40.000.000 VND**. Đây là lỗi trộn **parent subtotal với leaf fact**. Phải tách bản ghi tổng hợp khỏi dòng giao dịch, hoặc chỉ dùng parent làm member được tổng hợp từ con.

### 6.2. Parent–child, level-based và phân cấp theo thời gian

SAC và nguồn phân tích có thể hỗ trợ các cách phân cấp như **parent–child** (mỗi member chỉ tới parent), **level-based** (Group → Subgroup → Product) hoặc **hierarchy do nguồn live cung cấp**. Tính năng cụ thể tùy kiểu model và connection.

Đối với mỗi hierarchy, kiểm tra:

1. **Member key rõ ràng** và parent key hợp lệ, không có vòng lặp hoặc node mồ côi.
2. **Một leaf đóng góp đúng một lần** cho mỗi nút tổng hợp khi thiết kế mong đợi cây; nếu có quan hệ nhiều cha, xác định logic báo cáo/bridge và tỷ lệ phân bổ, không giả định SUM tự đúng.
3. **Effective dates/phiên bản hierarchy** nếu tổ chức hoặc danh mục sản phẩm đổi theo kỳ. Tổng theo cơ cấu hiện tại khác tổng theo cơ cấu lịch sử.
4. **Parent không có raw amounts** đồng thời với con, trừ khi được thiết kế là tài khoản riêng có dữ liệu hợp lệ và không bị tính trùng.
5. **Unassigned/Not in Hierarchy**: dữ liệu chưa gán cấp cha phải được hiển thị hoặc ghi ngoại lệ, không biến mất lặng lẽ khỏi tổng.

Ví dụ product FG-100 đổi từ nhóm **Domestic** sang **Export** trong tháng 04. Báo cáo theo **hierarchy hiện hành** có thể phân loại cả doanh thu tháng 03 vào Export nếu chỉ dùng current master; muốn xem **as-was** phải có gán nhóm theo ngày hiệu lực ở nguồn/mô hình. Đây là vấn đề tính đúng **theo lịch sử**, không chỉ vấn đề tổng tiền.

### 6.3. Hierarchy kế toán có quy tắc dấu khác hierarchy hàng hóa

Financial Statement hierarchy có thể dùng **tài khoản có dấu Nợ/Có khác nhau**, công thức, đảo dấu báo cáo hoặc loại trừ các node khác. Không áp SUM(abs(amount)) để tạo tổng tài sản, nợ và lợi nhuận; phải dựa vào **mapping financial statement version**, account sign convention, ledger, accounting principle và bản chất tài khoản. **Nguyên tắc tránh cộng trùng** vẫn giữ nguyên: dòng tổng account node là kết quả theo quy tắc hierarchy, không phải một FI document cộng thêm vào account con.

## 7. Measure và aggregation: cái gì cộng được, cái gì không?

### 7.1. Phân loại theo phép tổng hợp

| Loại measure | Ví dụ | Quy tắc đúng | Sai lầm thường gặp |
|---|---|---|---|
| **Additive** | Net billed amount theo billing item, quantity EA sau chuẩn hóa | SUM cùng currency/UoM và sign | Cộng lại item khi join WT/condition records |
| **Semi-additive** | Tồn cuối ngày, số dư ngân hàng, AR outstanding snapshot | SUM giữa product/account trong cùng thời điểm; **last valid date** hoặc balance logic theo thời gian | Cộng tháng 01 + tháng 02 thành tồn hai tháng |
| **Non-additive** | Unit price, tỷ lệ lợi nhuận, % hoàn thành, tỷ giá | Công thức từ tử/mẫu, weighted average hoặc rule xác định | SUM/AVG đơn giản trên các mức có trọng số khác |
| **Distinct count** | Số hóa đơn, số đơn hàng, số khách hàng duy nhất | COUNT DISTINCT trên đúng business ID và scope | COUNT rows sau join hoặc sum distinct counts giữa nhóm có giao nhau |
| **Derived measure** | Gross margin, variance Actual–Plan | Tính sau khi align basis và grain | Trừ doanh thu billing với chi phí posting khác kỳ/đối tượng |
| **Allocation** | Ngân sách phân bổ từ nhóm xuống sản phẩm | Phân bổ theo driver/tỷ lệ tổng 100% với kiểm soát khóa | Giữ đồng thời lượng cha và con như fact độc lập |

**AVG đơn giá** có thể đúng khi mọi dòng đại diện cùng một đơn vị và trọng số bằng nhau; nhưng với các billing line có lượng khác nhau, **weighted average** phù hợp hơn. Đối với **tồn kho**, dùng giá trị cuối kỳ theo mốc báo cáo; với **doanh số** dùng doanh số trong kỳ, không lấy giá trị tích lũy tháng 02 cộng giá trị tích lũy tháng 03 rồi gọi đó là tổng quý.

### 7.2. Mẫu công thức an toàn

**Giá bán đơn vị bình quân:**

\[
\text{Average unit price}
=\frac{\sum_i\text{Net revenue}_i}{\sum_i\text{Base quantity}_i},
\quad\sum_i\text{Base quantity}_i\ne0.
\]

**Biên lợi nhuận gộp:**

\[
\text{Gross margin \%}
=\frac{\text{Revenue}-\text{COGS}}{\text{Revenue}}\times100\%.
\]

Điều kiện: Revenue và COGS cùng **organizational scope**, currency, period, treatment của returns và cost allocation; không kết luận biên lợi nhuận từng SKU chính xác nếu COGS chỉ có ở cấp plant/month và chưa phân bổ hợp lệ về SKU.

**Chênh lệch kế hoạch lượng:**

\[
\Delta Q = Q_{\text{Actual}}-Q_{\text{Plan}},
\qquad
\Delta Q\%=\frac{Q_{\text{Actual}}-Q_{\text{Plan}}}{Q_{\text{Plan}}}\times100\%.
\]

Khi \(Q_{\text{Plan}}=0\), không chia cho 0; theo quy tắc nghiệp vụ hiển thị **N/A hoặc ngoại lệ**, không tự coi variance 0%.

### 7.3. Phép tổng hợp đặc biệt trong SAC

Tùy loại model/nguồn, phép tính có thể thực hiện ở **CDS/BW/Datasphere**, tầng import model, SAC model hoặc story. **Calculated measures**, **restricted measures**, **aggregation/exception aggregation**, **formulas** và **account formulas** có khả năng và ràng buộc khác nhau giữa kiểu model.

Để tránh báo cáo sai: ưu tiên khai báo **quy tắc aggregation tại tầng sở hữu ngữ nghĩa KPI** và kiểm chứng cách tầng dưới đẩy giá trị lên tầng trên. Khi dùng live connection, SAC có thể dựa vào semantics của analytic query ở nguồn; việc sửa chart visualization không tự chữa lỗi fan-out trong CDS/BW query. Không giả định luôn có tùy chọn “Last value by time” giống nhau trong mọi loại SAC model: phải chọn giải pháp source/model được hỗ trợ và kiểm tra với dữ liệu mẫu.

## 8. Ví dụ A: join billing item với warehouse task làm nhân đôi doanh thu

### 8.1. Dữ liệu gốc đã được chấp nhận

Giả định KPI là **Net Billed Revenue** chưa thuế, cùng company code, một currency **VND**, cùng tháng, không có credit memo/cancellation, mỗi billing item được ghi **một lần**:

| Billing document | Item | Material | Billed qty | Net value |
|---|---|---|---:|---:|
| **B-001** | 10 | FG-100 | 10 EA | **12.000.000 VND** |
| **B-001** | 20 | FG-200 | 5 EA | **8.000.000 VND** |
| **B-002** | 10 | FG-100 | 6 EA | **7.200.000 VND** |
| **Tổng đúng** | | | **21 EA** | **27.200.000 VND** |

Ba billing items là ba khóa fact khác nhau. Giả định riêng trong hệ thống kho có các **warehouse task** tham chiếu đến delivery item liên quan: B-001/10 có **2 WT**, B-001/20 có **1 WT**, B-002/10 có **3 WT**. Đây là **quan hệ một-nhiều**, dù sau đó có thể có bước mapping từ billing item sang delivery item.

### 8.2. Kết quả nếu join sai

Một phép nối trực tiếp từ billing item qua delivery reference tới WT có thể tạo các dòng:

| Billing item | Số WT liên quan | Net value bị lặp sau join |
|---|---:|---:|
| B-001/10 | 2 | 12.000.000 × 2 = **24.000.000 VND** |
| B-001/20 | 1 | 8.000.000 × 1 = **8.000.000 VND** |
| B-002/10 | 3 | 7.200.000 × 3 = **21.600.000 VND** |
| **Tổng sai** | **6 bản ghi sau join** | **53.600.000 VND** |

\[
\Delta_{\text{fan-out}}
=53.600.000-27.200.000
=\boxed{26.400.000\ \text{VND}}.
\]

Không có hóa đơn mới hoặc doanh thu kinh tế mới; chỉ có **bản sao của billing item do cardinality**. Nếu chart phân tích theo warehouse task, doanh thu tổng còn sai nặng hơn khi mỗi WT qua nhiều bước được tạo theo process-oriented storage control.

### 8.3. Vì sao các “mẹo” thường không chữa được?

- **SUM(DISTINCT net value)** không đúng: hai billing item hoàn toàn hợp lệ có thể cùng net value; loại trùng **theo giá trị** sẽ xóa nhầm doanh thu thật.
- **COUNT DISTINCT billing document** sửa được một KPI đếm chứng từ nhưng **không sửa** measure doanh thu hoặc lượng bán bị nhân.
- **Chỉ hiển thị trên chart cấp tháng** không xóa dòng trùng; tổng tháng có thể vẫn là 53,6 triệu.
- **Lọc riêng các WT confirmed** không bảo đảm 1:1; một delivery có thể có nhiều WT confirmed hợp lệ.
- **Chia mỗi doanh thu cho số WT** chỉ có thể dùng khi thiết kế chủ ý **phân bổ** theo một quy tắc được duyệt. Nó không tương đương “doanh thu thực tế của WT”, có thể sai khi WT thay đổi, bị hủy hoặc có nhiều bước.

### 8.4. Các phương án thiết kế đúng

**Phương án 1 — Tách hai fact:** Giữ **Billing Fact** ở grain billing item và **Warehouse Task Fact** ở grain WT. Tạo dimensions đồng nhất (material, plant, date, delivery reference khi hợp lệ), rồi hiển thị **hai measure riêng**. Không join raw fact theo khóa chung không duy nhất rồi cộng revenue.

**Phương án 2 — Tổng hợp WT trước khi nối:** Nếu muốn chỉ báo “**số WT đã xử lý trên mỗi billing item**”, tính một bảng kết quả **đúng một dòng/billing item** từ WT và mapping, sau đó nối với Billing Fact. Kiểm tra một billing item có thể tham chiếu **nhiều delivery item** hoặc **partial deliveries**; mapping phải đúng ngữ nghĩa, không được suy đơn giản delivery = billing.

**Phương án 3 — Allocation có chủ đích:** Nếu nghiệp vụ thật sự cần phân bổ doanh thu tới WT/chuỗi thực thi, định nghĩa **bridge allocation** có trọng số theo lượng hoặc rule được duyệt. Với mỗi billing item, tổng tỷ lệ phân bổ trên các chi tiết liên quan cần bằng **1** và không tính lặp các WT trung gian. Phải ghi nhãn measure là **allocated revenue**, không thay thế Net Billed Revenue.

**Phương án 4 — Không nối nếu KPI không yêu cầu:** Dashboard doanh thu theo material/tháng không cần WT; bỏ join thừa thường là cách an toàn và đơn giản nhất.

### 8.5. Kiểm thử tối thiểu sau sửa

| Kiểm tra | Giá trị mong đợi |
|---|---:|
| Billing items hợp lệ | **3** |
| Số billing documents duy nhất | **2** |
| Tổng billed quantity | **21 EA** |
| Doanh thu FG-100 | **19.200.000 VND** |
| Doanh thu FG-200 | **8.000.000 VND** |
| Tổng doanh thu | **27.200.000 VND** |

Thử thêm hierarchy nhóm FG và filter theo warehouse, material, date; nếu một filter kho vốn không áp dụng trực tiếp cho billing item, phải quyết định ý nghĩa và cách phân bổ trước khi cho phép filter đó điều khiển doanh thu.

## 9. Ví dụ B: header amount, snapshot và giá bình quân

### 9.1. Header amount lặp theo item

Hóa đơn **B-001** có tổng giá trị ở header **20.000.000 VND**, gồm hai item 12 triệu và 8 triệu. Nếu join header với hai item rồi **SUM(header_amount)**, báo cáo ghi **40.000.000 VND** chỉ cho B-001. Nguyên tắc:

- Số tiền ở **header grain**: dùng làm KPI header hoặc soát với tổng item, **không cộng theo item**.
- Số tiền ở **item grain**: cộng 12 + 8 = **20.000.000 VND**, rồi nhóm lên customer/period.
- Nếu header có phí/discount chưa được phân bổ, phải xác định rule phân bổ được duyệt hoặc giữ một chỉ tiêu header riêng. Không tự mặc định item net value cộng luôn bằng header total gồm mọi loại thuế/phí.

### 9.2. Snapshot tồn kho cuối tháng

Một material FG-100 tại VN01 có stock snapshot cuối tháng **01 = 100 EA**, cuối tháng **02 = 120 EA**, cuối tháng **03 = 90 EA**. Nếu hỏi:

| KPI | Kết quả đúng | Vì sao |
|---|---:|---|
| Tồn cuối tháng 03 | **90 EA** | Chọn snapshot 31/03 |
| Thay đổi tồn từ cuối tháng 01 đến cuối tháng 03 | **−10 EA** | 90 − 100 |
| Tổng “tồn ba tháng” bằng SUM snapshots | **Không có ý nghĩa tồn cuối kỳ** | 100 + 120 + 90 = 310 EA là tổng của ba ảnh chụp, không phải stock hiện hữu |
| Tồn bình quân theo ba snapshot (nếu KPI được định nghĩa vậy) | **103,33 EA** | (100 + 120 + 90)/3; chỉ là bình quân điểm chụp, không là bình quân theo ngày |

Với quarterly stock measure, chọn **closing snapshot cuối tháng 03** thay vì cộng ba tháng. Với báo cáo bình quân tồn theo ngày, cần daily stock hoặc phương pháp bình quân có trọng số thời gian; không tráo bằng bình quân ba điểm tháng.

### 9.3. Giá bán bình quân theo lượng

Hai item bán: 10 EA × 1.200.000 = **12.000.000 VND**, 5 EA × 1.600.000 = **8.000.000 VND**. Giá bình quân trên 15 EA:

\[
\frac{12.000.000+8.000.000}{10+5}
=1.333.333{,}33\ \text{VND/EA}.
\]

Trung bình đơn giản của hai unit price là \((1.200.000+1.600.000)/2=1.400.000\) VND/EA, **sai KPI weighted average** vì lượng 10 và 5 khác nhau.

## 10. Thiết kế planning model: Version, Date và grain phải nhất quán

### 10.1. Chọn grain kế hoạch theo cách người dùng lập kế hoạch

Một planning model cho demand/production có thể dùng những dimensions:

| Dimension | Ví dụ member | Vì sao cần |
|---|---|---|
| **Version** | Actual, Budget2027, Forecast_2027_01 | Không gộp dữ liệu các kịch bản như cùng một sự kiện |
| **Date/Time** | 2027-01, 2027-02; có thể Day hoặc Week | Phải cùng granularity khi so actual và plan |
| **Product** | FG-100, FG-200 | Kế hoạch theo SKU hoặc nhóm sản phẩm |
| **Plant/Organization** | VN01, VN02 | Không tính trùng kế hoạch ở plant và region |
| **Account / Measure** | DemandQty, ProductionQty, Revenue, Cost | Phân biệt lượng, tiền và từng chỉ tiêu |
| **Currency hoặc Unit** | VND, USD, EA, KG | Cộng đúng theo tiền tệ/đơn vị đã chuẩn hóa |
| **Planning attributes** | Channel, scenario, customer group nếu thật sự cần | Tăng granularity và dung lượng; phải có chủ sở hữu |

Mỗi ô kế hoạch là một tổ hợp **leaf member** theo các dimensions được chọn. Ví dụ: **Forecast_2027_01 / 2027-03 / FG-100 / VN01 / DemandQty / EA = 120**. Khi thêm customer segment vào grain, không được đồng thời giữ một bản ghi 120 EA ở “All segments” và ba dòng segment tổng 120 EA như bốn bản ghi thật; phải chọn **aggregate parent hoặc leaf allocations**, hoặc dùng hierarchy tổng hợp.

### 10.2. Ví dụ Actual–Plan độc lập với billing

| Version | Tháng | Product | Plant | DemandQty |
|---|---|---|---|---:|
| Budget2027 | 2027-03 | FG-100 | VN01 | **100 EA** |
| Forecast_2027_01 | 2027-03 | FG-100 | VN01 | **120 EA** |
| Actual | 2027-03 | FG-100 | VN01 | **90 EA** |

Nếu chọn Forecast_2027_01 làm baseline:

\[
\Delta Q = 90-120=-30\ \text{EA};
\qquad
\Delta Q\%=-30/120=-25\%.
\]

Nếu so Actual với Budget2027 thì khác: **90 − 100 = −10 EA (−10%)**. **Tổng 100 + 120 + 90 = 310 EA không phải demand thực tế hoặc plan duy nhất**; đây là ba kịch bản khác nhau. Version phải là dimension hoặc một tiêu chí chọn rõ ràng khi tạo measure **Actual**, **Budget** và **Forecast**.

### 10.3. Phân bổ từ parent sang leaf

Giả sử kế hoạch 120 EA cho **hai SKU** trong nhóm FG, tỷ lệ phân bổ được duyệt **60% cho FG-100** và **40% cho FG-200**:

| Level | Số lượng | Vai trò |
|---|---:|---|
| Parent FG | 120 EA | Input tổng/hạn mức để phân bổ |
| Leaf FG-100 | 72 EA | 120 × 60% |
| Leaf FG-200 | 48 EA | 120 × 40% |
| Parent sau khi roll-up từ leaf | **120 EA** | 72 + 48 |

Nếu model tiếp tục coi **120 ở parent là một fact độc lập** *cộng cùng 72 và 48*, dashboard sẽ báo **240 EA**. Cần cấu hình hoặc quy trình data action/allocate sao cho bản ghi parent là **giá trị dẫn xuất** hoặc được xử lý theo semantics của planning model, không nhập trùng vào cùng phép tổng hợp.

**Phân bổ nhiều chiều:** Khi phân bổ tiếp theo plant hoặc tháng, xác nhận tỷ trọng theo từng chiều và làm tròn ở leaf; tổng số lượng sau làm tròn phải được điều chỉnh về **120 EA**, không tạo sai lệch +1/−1 EA do rounding. Nếu plan nhập ở mức tháng và muốn hiển thị ngày, phải có **disaggregation** được phê duyệt; không chia đều 120/31 ngày khi calendar, ngày làm việc hoặc nhu cầu không phù hợp.

### 10.4. Ngữ nghĩa actual, plan, forecast và workflow

Một model planning được thiết kế đúng về tổng hợp vẫn có thể sai về **quy trình** nếu người dùng nhập đè Actual, sửa phiên bản Forecast đã phê duyệt hoặc nhập tại node cha trong khi data action tạo allocations chưa chạy xong. Quy định:

- Ai được sửa **Version** nào, kỳ nào, sản phẩm/plant nào? Dùng **data access control, planning lock, workflow/calendar và quy tắc version** theo chức năng được hỗ trợ.
- **Actual** phải có nguồn thống nhất và cơ chế cập nhật tránh ghi trùng (import append so với replace, snapshot vs transaction).
- **Budget/Forecast** phải ghi rõ chủ sở hữu, lần khóa kế hoạch và cách xử lý version copy.
- **Data action/advanced formula** cần scope rõ, tránh chạy nhiều lần làm nhân giá trị hoặc bỏ qua member chưa gán.
- **Publish** sau planning action không tự chứng minh actual–plan khớp; chạy kiểm tra tổng leaf, phiên bản và quyền trước/sau thay đổi.

Không khẳng định tất cả live models hỗ trợ lập kế hoạch ghi ngược hoặc mọi model đều hỗ trợ advanced formula như nhau. Đánh giá năng lực planning với **loại model và nguồn kết nối cụ thể**.

## 11. Chọn kiến trúc dữ liệu: acquired, live và semantic layer

### 11.1. Nguyên tắc thiết kế theo nguồn

| Lựa chọn | Phù hợp khi | Rủi ro cần kiểm soát |
|---|---|---|
| **Acquired/import model** | Cần tích hợp dữ liệu theo lịch tải, làm giàu hoặc planning phù hợp tính năng | Lặp dữ liệu do append, incremental keys sai, tải lịch sử và snapshot không nhất quán |
| **Live model/query** | Cần đọc dữ liệu theo quyền nguồn với semantics của analytic source | Lỗi join, formula, currency hoặc aggregation trong CDS/BW/Datasphere được đưa tới SAC |
| **Semantic layer upstream (CDS/BW/Datasphere...)** | Nguồn cần join, aggregate, mapping và kiểm thử trước khi SAC tiêu thụ | Fact fan-out, thiếu cardinality thực, sai join date/condition, duplicate keys |
| **Data blending/multi-model story** | Các KPI từ nguồn khác nhau cần so sánh trên dimension chung | Linked dimensions chưa thực sự tương đương, granularity khác, filter propagation gây hiểu nhầm |

**Phân định ownership:** Logic kế toán như dấu số tiền, posting period, ledger/currency và trường hợp hủy/đảo phải có **ngữ nghĩa nguồn được thống nhất**. SAC dùng để trình bày và tính thêm các KPI phù hợp, nhưng không nên tự tạo một phép sum “sửa sai” chỉ để đưa tổng về bằng dashboard khác. Với dữ liệu nhạy cảm, phải đảm bảo **phân quyền xem dimension/member** giữa SAC và hệ thống nguồn.

### 11.2. Đừng trộn các loại date vì chúng có tên giống nhau

Ví dụ doanh thu invoice SD có thể phân tích theo **billing date**; chi phí kế toán FI theo **posting date**, tồn kho theo **snapshot date**, kế hoạch theo **planning month**. Nếu dashboard dùng tháng 03 cho mọi measure mà không công bố date semantics, doanh thu, COGS và tồn kho có thể “không khớp” dù mỗi nguồn đều đúng.

Khi KPI so Actual với Plan, ánh xạ nguồn actual về **cùng planning period** bằng calendar/fiscal variant được duyệt. Các nhà máy có lịch fiscal, time zone, ngày giao nhận khác nhau cần conversion rõ. Một measure theo ngày không trở thành measure tháng chỉ vì story đặt trục “Month”.

### 11.3. Dữ liệu kế toán: ledger, currency type và sign

Một dòng FI có thể có nhiều loại currency amount tương ứng **transaction, company code, group currency** và nhiều ledger/accounting principles. Khi thiết kế measure:

1. Xác định **source amount field** tương ứng currency type và ledger.
2. Chỉ cộng các dòng **cùng currency/valuation basis** hoặc đã chuyển đổi về currency báo cáo theo quy tắc được duyệt.
3. Lọc đúng **posting date/fiscal year, company code, ledger, document status, account/cost element, debit-credit sign**.
4. Tránh join các dòng FI với **billing item hoặc material document** theo tham chiếu không duy nhất: một nghiệp vụ có thể phát sinh nhiều G/L line items, **không phải mỗi G/L line là một doanh thu billing mới**.
5. Khi đối chiếu AP/AR, hiểu rõ **open-item snapshot, FX valuation, reversal** và adjustment account; không tự cộng cả số dư gốc và số dư đã quy đổi như hai giá trị độc lập.

Ở tầng SAC, nếu model lưu **Revenue_VND** và **Revenue_USD** như hai measures, đó là **hai cách định giá** của cùng sự kiện, không phải hai revenue streams. Tài liệu cần ghi rõ loại currency của từng measure và giới hạn phép tổng hợp.

## 12. Quy trình tạo, kiểm tra và triển khai model SAC

### 12.1. Từ nhu cầu đến nghiệm thu

```mermaid
flowchart TD
    A["M0: Chốt KPI và định nghĩa nghiệp vụ"] --> B["M1: Khảo sát nguồn + fact grain"]
    B --> C["M2: Kiểm tra keys, mapping và cardinality"]
    C --> D["M3: Thiết kế dimension + hierarchy + measure"]
    D --> E["M4: Mô hình hóa trên nguồn hoặc trong SAC"]
    E --> F["M5: Kiểm thử đơn dòng → detail → subtotal → grand total"]
    F --> G{"Khớp số liệu chuẩn và không fan-out?"}
    G -->|Không| H["Phân loại root cause; sửa nguồn/join/aggregation"]
    H --> C
    G -->|Có| I["M6: UAT, phân quyền, hiệu năng, version control"]
    I --> J["M7: Publish và giám sát refresh/reconciliation"]
```

### 12.2. Thứ tự triển khai gợi ý

**M0 — Định nghĩa KPI.** Ghi nguyên tắc như “doanh thu thuần theo billing item đã post, currency VND, tháng billing, loại trừ canceled items” và “tồn cuối tháng là snapshot ngày cuối cùng đã chốt”. Business owner ký duyệt ngay trước khi dựng dashboard.

**M1 — Data profiling.** Kiểm tra hàng gốc, số dòng, khóa, null, số tiền, UoM, document status, date và source release. Xác định liệu dữ liệu đang ở **transaction fact** hay **pre-aggregated cube**; không cộng thêm bản ghi tổng parent với item leaf.

**M2 — Kiểm soát join.** Với từng relation, ghi **from-grain, to-grain, join key, expected cardinality, valid-from/to, filter language/organization**, và số dòng **trước/sau join**. Một lookup tên material chứa hai languages phải được lọc về đúng một member mô tả tại key date, nếu không join có thể tăng dòng.

**M3 — Dimension và hierarchy.** Dùng stable member IDs, giữ “unassigned” minh bạch, kiểm tra **parent sum = sum children** ở đúng measure. Thử phân tích qua cả current và historic organizational view nếu người dùng có yêu cầu lịch sử.

**M4 — Measure semantics.** Chọn SUM cho lượng/tiền giao dịch cùng đơn vị, tính tỷ lệ từ tổng tử/mẫu, xử lý distinct count và end-of-period balance ở tầng được hỗ trợ. Với financial hierarchy có dấu ngược cần kiểm tra ngay account sign.

**M5 — UAT drill-down.** Chọn một chứng từ có nhiều items, một item với nhiều movement/tasks, một item điều chỉnh/hủy, một customer không có nhóm, hai tháng stock snapshots, một version forecast/budget. So source → grain → dimension → hierarchy → KPI grand total.

**M6 — Phân quyền và hiệu năng.** Kiểm tra kết quả theo ít nhất hai vai trò với data access khác nhau; xác định security filtering có làm sai cảm nhận về subtotal hay không. Đánh giá data volume, cardinality, incremental import và thời gian refresh; **không giảm số dòng bằng cách xóa dữ liệu nghiệp vụ hợp lệ**.

**M7 — Vận hành.** Ghi **model version, source view version, refresh timestamp, data load mode, KPI baseline và owner**, theo dõi warning load, missing dimension member, số dư lệch, tập dữ liệu bị duplicate và thay đổi hierarchy. Nếu nguồn kế toán sửa/hủy chứng từ sau refresh, có quy trình đồng bộ và đối chiếu lại.

### 12.3. Các phép kiểm thử quyết định

| Test ID | Mục tiêu | Cách thử | Tiêu chí |
|---|---|---|---|
| **T01** | Khóa fact duy nhất | Group by full grain key, count rows | Không có duplicate ngoài thiết kế |
| **T02** | Join cardinality | So số dòng/key và SUM trước–sau join | Không tăng fact cardinality/amount ngoài phân bổ rõ ràng |
| **T03** | Mô tả đa ngôn ngữ | Join product description một ngôn ngữ được chọn | Không nhân dòng theo language |
| **T04** | Hierarchy subtotal | Sum leaf và so parent, grand total | Parent chỉ đóng góp một lần, không bỏ sót unassigned |
| **T05** | Distinct count | Một invoice nhiều item, một customer nhiều order | Không tăng invoice/customer count do số dòng |
| **T06** | Weighted average | Hai item lượng khác nhau | Giá = tổng doanh thu / tổng lượng |
| **T07** | Snapshot thời gian | Tồn cuối 3 tháng | Quarter end bằng snapshot cuối tháng 3, không sum ba snapshots |
| **T08** | Actual–Plan Version | Ba versions cùng ô tháng/product/plant | Delta đúng baseline, không cộng versions |
| **T09** | Currency/UoM | Dữ liệu nhiều loại tiền/đơn vị | Không cộng trực tiếp khác currency/UoM |
| **T10** | Credit/reversal | Một invoice canceled hoặc credit memo | Tổng phù hợp định nghĩa doanh thu và sign |
| **T11** | FI multiple ledger | Cùng document ở 0L và ledger khác | Một ledger không bị đếm hai lần |
| **T12** | Planning allocation | Parent 120, leaf 72 và 48 | Grand total = 120, không phải 240 |
| **T13** | Refresh/update | Sửa một source document và chạy đồng bộ lại | Không append duplicate, không giữ snapshot cũ sai |
| **T14** | Permission scope | So totals của vai trò đầy đủ và vai trò giới hạn | Khác biệt khớp quyền, không bị coi là lỗi tính toán |

Với UAT theo vai trò, đừng kỳ vọng grand total **giống nhau ở mọi người dùng** khi quyền truy cập dimension/member khác nhau; cần kiểm tra **tổng theo phạm vi mà từng người dùng được phép xem**.

## 13. Ma trận điều tra khi SAC hiển thị tổng lớn hoặc nhỏ bất thường

| Triệu chứng | Giả thuyết ban đầu | Bằng chứng để phân biệt | Hành động đúng |
|---|---|---|---|
| Doanh thu tăng gấp đôi sau thêm dimension kho | Join billing item với nhiều WT hoặc delivery segments | Số dòng và fact key trước/sau join | Tách fact, pre-aggregate hoặc bridge được thiết kế |
| Tổng bằng hai lần sau nhập hierarchy | Parent subtotal và leaf values được nhập cùng fact | Dòng raw fact theo parent/leaf | Chỉ giữ leaf hoặc dùng roll-up đúng |
| Một material xuất hiện nhiều lần, cùng amount | Product description nhiều languages hoặc bản ghi hiệu lực chồng | Member key + language + valid date | Lọc/enforce dimension one-row-per-key |
| Tổng theo product khớp, theo customer sai | Customer role sai, nhiều BP sales area, hierarchy nhóm chồng | Source item customer assignment vs joined dimension | Dùng đúng role/key-date, chỉnh hierarchy/mapping |
| Count invoice tăng khi kéo item | Đếm dòng thay vì distinct billing document | Document ID trùng qua items | COUNT DISTINCT với grain đúng |
| Stock quý lớn bất thường | SUM monthly stock snapshots | Date granularity và end-of-period snapshot | Last valid snapshot hoặc định nghĩa balance theo nguồn |
| Giá trung bình sai khi drill-up | AVG prices thay vì weighted | Quantity/revenue ở leaf | Tính tổng revenue / tổng quantity sau aggregation |
| Actual + Budget + Forecast thành “Total” | Không lọc Version | Version members được đưa vào tổng | Restricted measures/chọn baseline rõ ràng |
| Kế hoạch cha 120 nhưng tổng leaf 240 | Dữ liệu parent và leaf cùng được cộng | Planning writeback/allocations, base records | Thiết kế ghi kế hoạch ở một cấp, xóa trùng theo quyền |
| VND và USD gộp ra một số | Currency attribute bị bỏ, thiếu conversion | Currency field/rate type trên từng bản ghi | Chuyển đổi có phê duyệt hoặc tách measures |
| SAC và GL sai khác dù source keys giống nhau | Sai ledger, posting date, sign hoặc reversed doc | FI line items, source view definition và filters | Đồng nhất scope, không sửa bằng scalar fudge factor |
| Dashboard khác sau hierarchy update | Sử dụng current hierarchy cho lịch sử | Effective dates, source history | Cần as-was model hoặc ghi chú báo cáo current view |
| Import tải lại làm doanh thu tăng | Append toàn bộ thay vì upsert/replace theo full key | Load run IDs, count per grain key | Dùng load strategy đúng, loại bản trùng có chứng cứ |
| Tất cả test đúng nhưng một user thiếu dữ liệu | Data access control, story filter hoặc hierarchy unassigned | Kết quả theo role và filter conditions | Xác minh phân quyền, không nhân rộng dữ liệu để bù |

### 13.1. Phân loại root cause theo ngôn ngữ SAP Functional

- **SOURCE / MASTER DATA:** dimension member không duy nhất, hierarchy không hợp lệ, product group assignment sai, UoM conversion sai hoặc thiếu.
- **MODEL / CONFIG:** chọn sai grain, join cardinality, currency measure, sign, account hierarchy, aggregation, version/hierarchy mapping.
- **TRANSACTION / DATA LOAD:** chứng từ canceled vẫn tính, import append lặp, refresh chưa xong, snapshot sai date, data action chạy lặp, partial upload.
- **REPORTING / FILTER / AUTH:** story filter, version selection, quyền xem member, key date và currency display không đúng.
- **BUSINESS DEFINITION:** hai nguồn cùng đúng nhưng đo **KPI khác nhau** (billing vs GI; FI posting vs billing date; book vs available stock). Trước khi sửa model, thống nhất định nghĩa.

Không dán nhãn **CONFIG** chỉ vì có lỗi trong chart; phải chứng minh **chính xác phép join/aggregation/semantic rule nào** làm sai tổng. Một chỉ tiêu đã nhân lên 2× có thể do duplicate import, không phải do measure formula.

## 14. Thiết kế bộ đối chiếu sản phẩm hoàn chỉnh

### 14.1. Mẫu bảng khai báo ngữ nghĩa (semantic contract)

| Thuộc tính | Ví dụ: KPI Net Billed Revenue |
|---|---|
| KPI_ID | K_SALES_NET_VND |
| Business owner | Sales controlling / FI |
| Source system | SAP S/4HANA được duyệt |
| Source object | Billing item analytics view đã chuẩn hóa |
| Full grain key | System + client + billing document + item |
| Status scope | Item hợp lệ và chưa canceled theo quy tắc nguồn |
| Date semantics | Billing date → fiscal month được xác định |
| Measure | Net value trước thuế, sign cho returns/credit memo |
| Currency | VND hoặc converted reporting currency theo rate policy |
| Aggregation | SUM tại item grain; không cộng header total |
| Dimensions | Product ID, Sold-To customer, Sales Org, Month |
| Hierarchy | Product group → product, leaf contribution duy nhất |
| Excluded joins | Raw warehouse task, raw pricing condition có nhiều records |
| Reconciliation baseline | Billing item report cùng kỳ, company, status, currency |
| Tolerance | 0 VND cho ví dụ nguyên; production tùy rounding/conversion được phê duyệt |
| Test cases | One invoice with 2 items; one item with 3 WT; credit memo; hierarchy |
| Approval | Chủ sở hữu KPI và người kiểm thử xác nhận |

Model có nhiều KPI cần **một hợp đồng tương tự cho mỗi measure**, bởi **quantity** và **inventory balance** có thể xuất phát cùng material dimension nhưng không cùng khả năng cộng theo thời gian.

### 14.2. Mẫu log kiểm thử chống nhân đôi

| Checkpoint | Source count | Model count | Source sum | Model sum | Nhận định |
|---|---:|---:|---:|---:|---|
| Billing item input | 3 | 3 | 27.200.000 | 27.200.000 | PASS |
| Sau join raw WT sai | 3 | 6 | 27.200.000 | 53.600.000 | FAIL: fan-out |
| Sau sửa tách fact | 3 | 3 | 27.200.000 | 27.200.000 | PASS |
| Drill-up nhóm FG | 3 leaf items | 3 leaf items | 27.200.000 | 27.200.000 | PASS |

Đơn vị ở hai cột số tiền là **VND**, counts tương ứng **billing item grain**. Chỉ so count khi biết một dòng source tương đương một dòng model; với model được aggregate có chủ đích, số dòng có thể giảm mà KPI vẫn đúng — khi đó đối chiếu **distinct full key ở tầng nguồn, tổng theo grouping và phép biến đổi đã phê duyệt**.

### 14.3. Hồ sơ nghiệm thu tối thiểu

1. **KPI definition và grain contract** được duyệt, gồm status, currency, UoM, date, ledger/version.
2. **Sơ đồ nguồn → transformation → model → story** và bản thiết kế relationship/cardinality.
3. **Danh sách dimensions**, member keys, language, validity và hierarchy rules.
4. **Measure register**: additive/semi-/non-additive, sign, formula, aggregation, restricted/version scope.
5. **Evidence kiểm thử**: source totals, unique-key check, parent–leaf sums, fan-out example, snapshot/time, Actual–Plan, currency, security.
6. **Model/version/refresh log** và owner của lỗi còn mở; xác nhận tài liệu đã kiểm thử trên release phù hợp.

SAC dashboard chỉ được xem là nghiệm thu khi **tổng hợp đúng và giải thích được qua drill-down**. Việc grand total tình cờ bằng báo cáo ERP nhưng giá trị theo plant/customer sai vẫn là lỗi model.

## 15. Luyện tập

Các bài sau là **tình huống độc lập**. Hãy ghi **grain, công thức đúng, phép nối/roll-up, kết quả và hướng sửa** trước khi xem đáp án.

### Đề A — Join nhân đôi doanh thu

Hai billing items hợp lệ: **INV-10/10 = 9.000.000 VND**, **INV-10/20 = 6.000.000 VND**. Item 10 nối với **3 WT**, item 20 nối với **2 WT**. Nếu raw join rồi SUM(net_value), tổng là bao nhiêu? Tổng đúng là bao nhiêu và phải sửa ở đâu?

### Đề B — Hierarchy chứa subtotal

Nhóm hàng **G** có leaf **P1 = 14.000.000 VND**, **P2 = 11.000.000 VND**. Một dòng import thứ ba là **G = 25.000.000 VND**. Nếu SUM cả ba dòng, grand total sai bằng bao nhiêu? Hãy giải thích cần biểu diễn G thế nào.

### Đề C — Stock cuối quý

Tồn cuối tháng 01, 02, 03 lần lượt **150 EA, 130 EA, 170 EA**. Cho biết tồn cuối quý, biến động từ cuối tháng 01 đến cuối tháng 03 và lý do không sử dụng SUM ba snapshot.

### Đề D — Weighted average

Hai billing items có lượng và doanh thu: **4 EA / 6.000.000 VND** và **16 EA / 16.000.000 VND**. Tính average selling price theo lượng và so với trung bình đơn giản của hai unit price.

### Đề E — Hai phiên bản kế hoạch

Product FG-500 / plant VN01 / tháng 04: **Budget = 200 EA, Forecast = 240 EA, Actual = 210 EA**. Tính Actual–Forecast và Actual–Budget, phần trăm chênh lệch tương ứng. Có được SUM 200 + 240 + 210 thành demand tháng 04 không?

### Đề F — Key lịch sử của dimension

Một material **M1** có hai bản gán nhóm: **Group A từ 01/01 đến 31/03**, **Group B từ 01/04 trở đi**. Fact tháng 02 cho M1 doanh thu **5.000.000 VND**. Nếu nối material chỉ qua ID M1 vào bảng lịch sử chứa hai dòng, điều gì xảy ra? Cần gì để báo cáo tháng 02 theo cấu trúc lịch sử?

### Đề G — Trộn nhiều ledger và currency

Cùng accounting document có giá trị **100 USD trong transaction currency**, **2.500.000 VND ở company code currency** và bút toán hiện diện trong **hai ledger** phục vụ hai accounting principles. Người dựng model lấy toàn bộ amount fields và ledger rồi SUM thành “Revenue”. Vì sao sai? Nêu tối thiểu bốn trường cần chốt.

### Đề H — Input parent và allocation

Planning user nhập **500 EA tại parent**, data action phân bổ xuống hai leaf **300 EA và 200 EA**; báo cáo SUM raw inputs cả parent và leaf ra 1.000 EA. Thiết kế lại dữ liệu để tổng đúng là 500 EA và nêu cách kiểm thử sau một lần chạy lại data action.

## 16. Đáp án tự đối chiếu

**A — Join fan-out:** Tổng sai = 9.000.000 × 3 + 6.000.000 × 2 = **39.000.000 VND**. Tổng kinh tế đúng = 9.000.000 + 6.000.000 = **15.000.000 VND**. Delta do nhân dòng **24.000.000 VND**. Giữ billing fact ở grain item; tách WT fact, pre-aggregate về đúng khóa hoặc dùng bridge được thiết kế; không dùng SUM(DISTINCT amount) để che lỗi.

**B — Parent subtotal:** SUM cả ba = **50.000.000 VND**, trong khi grand total đúng **25.000.000 VND**. G là **node tổng hợp** của P1 và P2; không lưu giá trị G cùng phép cộng với leaf.

**C — Stock:** Tồn cuối quý **170 EA**; thay đổi từ cuối tháng 01 đến cuối tháng 03 là **+20 EA**. Tổng snapshots **450 EA** không phải tồn cuối quý, vì các snapshot là các lần đo **cùng một stock qua thời gian**.

**D — Weighted price:** Tổng doanh thu **22.000.000 VND**, lượng **20 EA**, giá bình quân **1.100.000 VND/EA**. Giá từng line là **1.500.000** và **1.000.000 VND/EA**; trung bình đơn giản **1.250.000 VND/EA**, không phản ánh lượng 4/16.

**E — Actual–Plan:** Actual–Forecast = **210 − 240 = −30 EA**, **−12,5%**; Actual–Budget = **210 − 200 = +10 EA**, **+5%**. Không cộng ba version thành **650 EA**. KPI phải chọn baseline; grain có Version hoặc restricted measures riêng.

**F — History join:** Fact 5 triệu tháng 02 có thể join thành **hai dòng** và doanh thu bị tính **10 triệu** hoặc bị phân loại đồng thời A/B. Cần join theo **material ID + hiệu lực tại ngày phân tích**, một assignment hợp lệ vào tháng 02; báo cáo **as-was** sẽ gán 5 triệu cho **Group A**. Với current hierarchy, phải công bố rõ cách phân nhóm.

**G — Ledger/currency:** Đây là các **biểu diễn khác nhau của cùng bút toán**, lại có hai accounting principles, nên SUM tất cả tạo một con số không có ý nghĩa và có nguy cơ nhân đôi. Phải chốt ít nhất **company code, ledger/accounting principle, currency type, posting period/date, G/L/sign và KPI source amount field**; convert hoặc tách measures theo currency.

**H — Planning allocation:** Duy trì **500 EA ở cấp tổng như một giá trị dẫn xuất/đầu vào phân bổ**, không đồng thời cộng vào fact leaf; leaf đúng là **300 + 200 = 500 EA**. Khi chạy lại data action, kiểm tra không append thêm hai dòng 300/200 hoặc tạo parent 500 như fact thứ ba; số lượng trên leaf, parent roll-up và tổng phiên bản đều **500 EA**.

## 17. Tài liệu tham khảo và thuật ngữ

Khi triển khai, đối chiếu hướng dẫn **SAP Analytics Cloud Help Portal** theo model type và release hiện dùng, đồng thời kiểm tra semantic layer nguồn:

- **SAP Analytics Cloud — Models, Dimensions, Measures and Calculations:** cách biểu diễn dimensions, attributes, account/measure semantics, formulas, restricted measures và aggregation.
- **SAP Analytics Cloud — Hierarchies and Planning Models:** member/level hierarchy, parent-child, version/time, allocation, data actions và planning permissions khi được hỗ trợ.
- **SAP Analytics Cloud — Data Import and Live Connections:** khác biệt capabilities giữa acquired và live, refresh, source query semantics, model ownership và security.
- **SAP BW / SAP Datasphere / SAP S/4HANA CDS Analytical Queries:** business keys, join cardinality, exception aggregation, semantics tài chính, currency/UoM, hierarchy và key date.
- **SAP S/4HANA SD/MM/PP/FI/CO:** nguồn chứng từ gốc để kiểm tra billing item, material document, production confirmation, FI line items, ledger, version kế hoạch và dấu nghiệp vụ.

**Từ khóa:** **SAC** = SAP Analytics Cloud; **fact** = dữ kiện đo đếm; **grain** = cấp chi tiết duy nhất của một dòng fact; **dimension** = chiều phân tích; **attribute** = thuộc tính; **measure** = chỉ tiêu đo; **hierarchy** = cây tổng hợp; **fan-out** = nhân bản fact do join một-nhiều/nhiều-nhiều; **additive** = cộng được theo các chiều phù hợp; **semi-additive** = chỉ cộng được theo một số chiều; **non-additive** = không cộng trực tiếp; **snapshot** = ảnh chụp trạng thái tại một thời điểm; **Version** = kịch bản kế hoạch/actual; **allocation** = phân bổ có quy tắc; **as-was** = phân loại theo cấu trúc lịch sử; **as-is** = phân loại theo cấu trúc hiện tại.

**Điểm quyết định:** Một SAC model chỉ tránh được nhân đôi khi **fact giữ đúng grain**, **dimension có key/cardinality hợp lệ**, **hierarchy không nhập subtotal như leaf**, **measure dùng phép tổng hợp phù hợp** và **Actual/Plan, ledger, currency, unit, time được chọn nhất quán**. Kiểm tra không dừng ở grand total: phải truy được **từng chứng từ nguồn → khóa fact → kết quả join → leaf → parent → KPI dashboard** với các số liệu có thể đối chiếu.
