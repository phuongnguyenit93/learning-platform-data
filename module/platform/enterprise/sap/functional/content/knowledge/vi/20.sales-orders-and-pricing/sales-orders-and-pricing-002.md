# Sales document type, item category và schedule line category

## 1. Ba cấp điều khiển cần đọc cùng nhau

Một sales order có thể lưu thành công nhưng không tạo delivery; một item có quantity nhưng không có schedule line; một dòng hàng miễn phí vẫn có thể cần xuất kho và kế hoạch cung ứng. Những hiện tượng này không thể giải thích chỉ bằng tên order type.

SAP Sales dùng ba cấp điều khiển liên quan:

- **Sales document type:** định hướng quy trình ở cấp header, chẳng hạn inquiry, quotation, order, returns hoặc yêu cầu điều chỉnh.
- **Item category:** xác định vai trò và cách xử lý từng item trong chứng từ.
- **Schedule line category:** điều khiển các dòng thời gian/số lượng và các tác động logistics của item khi có schedule lines.

SAP mô tả ba đối tượng này cùng ảnh hưởng đến dữ liệu được nhập, kiểm tra tự động và quy trình tiếp theo. [SAP — How Sales Documents are Controlled](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/c264b65334e6b54ce10000000a174cb4.html?locale=en-US)

Mục tiêu bài là đọc được chuỗi **đầu vào → xác định category → chức năng được phép → kết quả chứng từ**, rồi tìm đúng lớp khi một hành vi không như mong đợi. Người học cần chứng minh bằng dữ liệu master, determination và chứng từ thực tế, không chỉ nhớ các mã OR, TAN hoặc CP.

Sau bài học, có thể:

1. Phân biệt sales document type với SD document category và các loại chứng từ follow-on.
2. Giải thích bốn đầu vào xác định item category.
3. Giải thích cách item category và MRP type xác định schedule line category.
4. Phân biệt quantity yêu cầu, quantity xác nhận và quantity đã giao.
5. Kiểm tra liên quan pricing, billing, delivery, availability, requirements và procurement ở đúng cấp.
6. Lập bộ tình huống và evidence để kiểm chứng một thay đổi cấu hình.

Phạm vi là SAP S/4HANA Sales ở mức functional. Tên app, transaction và quyền cấu hình phụ thuộc edition, release và scope. Các mã Z trong bài là giả định đào tạo, không phải yêu cầu tạo chúng trên production.

## 2. Cấu trúc chứng từ: header, item và schedule line

### 2.1. Ba cấp dữ liệu

| Cấp | Ví dụ dữ liệu | Câu hỏi nghiệp vụ |
|---|---|---|
| Header | Document type, sales area, sold-to, currency, customer reference | Đây là giao dịch gì, bán cho ai và theo tổ chức nào? |
| Item | Material/service/text, item category, quantity, plant, pricing/billing relevance | Dòng này làm gì trong giao dịch? |
| Schedule line | Schedule category, các ngày và quantity liên quan, xác nhận, procurement references khi có | Lượng này được yêu cầu/xác nhận vào thời điểm nào và đi theo luồng logistics nào? |

Không phải mọi item đều có schedule lines. Việc cho phép schedule lines là một thuộc tính phải xem ở item category và quy trình; một credit memo request hoặc dòng text có thể không cần lịch giao hàng vật lý.

Một item có thể có nhiều schedule lines. Nhiều dòng thời gian không biến nó thành nhiều sales order items có giá trị thương mại độc lập. Khi báo cáo, không nhân item net value theo số schedule lines.

### 2.2. Ví dụ cấu trúc

```text
Sales document SO-TRAIN-01
Header: ZOR — đơn bán hàng tiêu chuẩn của bộ đào tạo
  Item10: MAT-A, 100EA, item categoryZSTD
    Schedule lines: phân bổ ngày/quantity theo kết quả hệ thống
  Item20: MAT-A, 10EA, item categoryZFRE, higher-level item10
    Schedule lines: phục vụ hàng tặng vật lý
  Item30: text, item categoryZTXT
    Không có schedule line trong cấu hình bài
```

Ví dụ chỉ mô tả cấu trúc, chưa nói toàn bộ 110 EA đã được xác nhận hoặc xuất kho. Các ký hiệu ZSTD/ZFRE được định nghĩa đầy đủ ở phần tình huống.

### 2.3. Tách quantity theo ý nghĩa

| Quantity | Không được nhầm với |
|---|---|
| Order/requested quantity | Không tự là confirmed quantity |
| Confirmed quantity theo ngày | Không tự là quantity đã giao |
| Delivery quantity | Không tự chứng minh đã post goods issue |
| Goods issue quantity | Không tự là billed quantity hoặc tiền đã thu |
| Billing quantity | Phụ thuộc billing relevance và dữ liệu follow-on phù hợp |

Schedule line có quantity/date không phải bằng chứng receipt, goods issue hoặc accounting posting đã có. Sales order trong luồng bán từ kho của bài chưa tự ghi giảm tồn kho; cần follow-on goods movement thực tế.

## 3. Sales document type: quy trình ở cấp header

### 3.1. Type khác document category

**Sales document type** là mã cấu hình cụ thể được chọn hoặc xác định để tạo chứng từ. **SD document category** là phân loại quy trình rộng hơn gắn với nó. Một doanh nghiệp có thể có nhiều types phục vụ các biến thể trong cùng một category.

Không đặt tên một type là “Returns” rồi mặc định nó có đầy đủ hành vi returns. Phải xem category, controls, determination và chuỗi follow-on đã cấu hình. Tên mô tả hoặc tiền tố Z chỉ là định danh.

Các mã tiêu chuẩn như OR, IN, AG được dùng trong nhiều tài liệu làm ví dụ; cách hiển thị, mã sử dụng và nội dung triển khai cần kiểm tra tại hệ thống thực. Cũng không suy từ hai ký tự đầu của một item category rằng nó luôn thuộc duy nhất một order type.

### 3.2. Những nhóm kiểm soát thường xem

| Nhóm | Điều cần xác minh |
|---|---|
| Phân loại quy trình | SD document category và transaction flow phù hợp |
| Number assignment | Internal/external number range và quy tắc đánh số |
| Reference | Có bắt buộc tạo với chứng từ trước không; các kiểm tra liên quan |
| Defaults | Requested date, pricing date, các giá trị đề xuất được hỗ trợ |
| Blocks | Delivery/billing hoặc document block mặc định theo thiết kế |
| Follow-on | Loại delivery hoặc billing đề xuất, nếu thuộc luồng đó |
| Incompletion | Dữ liệu thiếu nào được kiểm tra và ảnh hưởng gì |
| Pricing context | Document pricing procedure và quan hệ với xác định pricing procedure |
| Tổ chức/quyền | Type được sử dụng trong sales area, scope, role và kênh tạo nào |

Danh sách là các nhóm cần khảo sát, không có nghĩa mọi field tồn tại hoặc sửa được ở mọi edition. Kiểm tra app/configuration activity và tài liệu đúng release.

SAP Learning mô tả sales document type chứa các controls như category, blocks và loại chứng từ tiếp theo, cùng defaults và checks. Khi thiết kế một type mới, cần xem các entries phụ thuộc thay vì chỉ tạo mã header. [SAP — Configuring a Sales Document Type](https://learning.sap.com/courses/fundamental-customizing-in-sap-s-4hana-sales/configuring-a-sales-document-type_fcec7730-297c-4fe2-accd-ecb0968e2ee9)

### 3.3. Type không tự quyết định toàn bộ giá hoặc giao hàng

Một type có document pricing procedure phù hợp vẫn cần customer pricing procedure, sales area và pricing settings/records để tính đúng giá. Một type có delivery type đề xuất vẫn chưa bảo đảm mọi item được delivery: còn item/schedule category, confirmed/due quantity, shipping data, blocks, statuses và copy control.

Không thay order type chỉ để chữa một item sai category nếu nguyên nhân là master data hoặc item usage. Order type có thể tác động rộng tới cả header và các items còn lại.

### 3.4. Copy type là điểm bắt đầu, không phải kiểm chứng hoàn tất

Trong môi trường cho phép customization, copy một type đã được kiểm thử có thể giữ các dependent entries phù hợp hơn tạo từ trắng. Nhưng phải đánh giá từng phần được copy:

- Item category determination và permitted alternatives.
- Copy control/reference paths.
- Number ranges và tổ chức áp dụng.
- Blocks, incompletion, pricing và follow-on defaults.
- Workflow, output và integration khi có.
- Các quy trình đặc thù đã được hoặc chưa được hỗ trợ.

Không copy cả chuỗi rồi chỉ đổi description và báo “đã cấu hình xong”. Cũng không chỉnh type dùng chung để phục vụ một ngoại lệ đơn lẻ mà chưa đánh giá ảnh hưởng.

## 4. Item category: vai trò của từng dòng

### 4.1. Những hành vi item category có thể điều khiển

| Thuộc tính | Ý nghĩa kiểm chứng |
|---|---|
| Pricing relevance | Dòng có tham gia xác định giá theo cách nào? |
| Billing relevance | Có được bill không, theo order hay delivery hoặc cơ sở khác? |
| Schedule lines allowed | Có cho phép dữ liệu schedule ở item không? |
| Item type/role | Material, service, text hoặc vai trò đặc thù |
| Business data | Dữ liệu item có thể khác header theo thiết kế không? |
| Incompletion | Dữ liệu thiếu nào cần được kiểm tra ở item? |
| Returns/special stock/costing | Controls bổ sung cần xem cho đúng quy trình |
| Hierarchy | Dòng cha/con, BOM, free goods hoặc cấu trúc liên quan |

Item category không phải material type. Một material có thể được xử lý khác nhau ở inquiry, order, free-of-charge hoặc returns tùy context và determination. Cũng không phải mọi material NORM đều phải TAN trong mọi sales document type.

Một điểm dễ nhầm: delivery-relevance indicator ở item category áp dụng cho items **không có schedule lines** trong ngữ cảnh được SAP Learning mô tả. Với goods có schedule lines, phải xem delivery relevance của schedule category. [SAP — Configuring an Item Category](https://learning.sap.com/courses/fundamental-customizing-in-sap-s-4hana-sales/configuring-an-item-category_b4cc6eef-5a3a-463e-89e3-6f5decbb493a)

### 4.2. Bốn đầu vào của determination thông thường

```text
Sales document type
+ Material item category group
+ Item usage
+ Higher-level item category
→ Default item category
  và các alternative categories được phép theo cấu hình
```

| Đầu vào | Nguồn cần xem | Sai lầm thường gặp |
|---|---|---|
| Document type | Header/context tạo chứng từ | Chỉ nhìn tên description |
| Item category group | Material/product sales data của đúng tổ chức và context | Nhầm với material type hoặc MRP type |
| Item usage | Context do quy trình/chương trình xác định khi liên quan | Cho rằng luôn trống hoặc tự nhập bất kỳ |
| Higher-level item category | Category của item cha thực tế | Dùng số item cha làm giá trị category |

SAP nêu determination dựa trên đủ bốn inputs này. Không chỉ kiểm một cặp order type + group khi đang phân tích sub-item. [SAP — Determining Sales Document Item Categories](https://help.sap.com/docs/SAP_ERP/a428aae377ba4a1199c3ecc8b7f5f33d/dc89c95360267214e10000000a174cb4.html?version=6.17.latest)

### 4.3. Item category group không đồng nhất với general group

Môi trường có thể hiển thị general item category group và dữ liệu group ở sales views. Cần xác định trường/context mà quy trình determination thực dùng, cùng sales organization/distribution channel liên quan.

Đừng sửa general field chỉ vì một sales-area-specific group đang khác mong đợi. Ghi field label/technical source theo quyền, material ID và tổ chức. Sau đó kiểm tra giá trị thực được đưa vào determination.

### 4.4. Usage và higher-level item

Một free-goods sub-item có thể được phân loại nhờ usage và category cha. Nếu bỏ parent link, item có thể không còn được xử lý như sub-item mặc dù material/quantity không đổi.

Ví dụ:

```text
Item10: categoryZSTD
Item20: higher-level item=10
Determination input cho item20:
  higher-level item category=ZSTD
```

Giá trị “10” là số dòng cha, không phải mã category cha. Khi parent category đổi, phải đánh giá lại kết quả ở sub-item và các hành vi tiếp theo.

Usage có thể được chương trình xác định trong quy trình cụ thể. Tài liệu SAP Learning nêu TEXT trong các trường hợp text inquiry/quotation và FREE cho free goods; không biến ví dụ đó thành khẳng định mọi dòng mô tả ở mọi API/order đều tự có TEXT. [SAP — Assigning an Item Category](https://learning.sap.com/courses/fundamental-customizing-in-sap-s-4hana-sales/assigning-an-item-category_cbea24c9-2ff9-41df-8eda-c293a3cf96ad)

### 4.5. Default và alternative khác nhau

Default là kết quả đề xuất của determination. Alternative là category được phép chọn thay trong context tương ứng. Hệ thống cho phép đổi không đồng nghĩa người dùng được phép đổi bản chất thương mại tùy ý.

Đổi một item tính tiền sang miễn phí có thể ảnh hưởng doanh thu, pricing, delivery và phê duyệt. Phải có lý do và quyền nghiệp vụ. Không giải quyết lỗi thiếu giá bằng cách đổi item sang loại không pricing.

Nếu actual category khác default, kiểm tra thao tác manual, copy/reference, business rule hoặc extension được hỗ trợ. Đừng kết luận bảng determination sai chỉ từ một chứng từ đã được người dùng sửa.

### 4.6. Flexible determination phải được đưa vào phạm vi khi có

Một số S/4HANA Cloud scenarios hỗ trợ business rules cho flexible item category determination. Khi feature đã được bật, cần xem rule context/version và giá trị đầu vào bổ sung; công thức bốn inputs thông thường vẫn là kiến thức nền, nhưng chưa chắc giải thích toàn bộ actual result.

SAP có tài liệu riêng về flexible determination và custom fields trong condition context. Không tự tạo rule hoặc bật feature chỉ để làm một testcase ra category mong muốn. [SAP — Flexible Item Category Determination Extensibility](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/4f7e724378f54539bffe9f3b4bfd0304.html)


## 5. Schedule line category: thời gian, lượng và logistics

### 5.1. Các nhóm kiểm soát

| Nhóm | Câu hỏi cần trả lời |
|---|---|
| Delivery relevance | Schedule line có được đưa vào giao hàng vật lý không? |
| Inventory movement | Nếu có stock movement, loại movement nào áp dụng cho luồng đó? |
| Availability | Có thực hiện availability check trong context này không? |
| Transfer of requirements | Có chuyển nhu cầu cho planning không? |
| Procurement | Có dữ liệu phục vụ tạo purchase requisition trong quy trình thích hợp không? |
| Blocks | Có delivery block đề xuất ở schedule line không? |
| Incompletion | Dữ liệu thời gian/quantity/procurement nào còn thiếu? |
| Returns | Đây có phải dòng nhận hàng trả lại theo quy trình tương ứng không? |

Schedule line category không phải ATP result. Nó chứa controls; quantity/date xác nhận còn phụ thuộc cung/cầu, checking logic, master data và thiết kế ATP.

SAP Learning mô tả schedule category điều khiển delivery relevance, movement, requirements/availability và các tham số procurement. Goods movement chỉ diễn ra khi quy trình tiếp theo được thực hiện, không phải lúc category được xác định. [SAP — Configuring Schedule Line Categories](https://learning.sap.com/courses/fundamental-customizing-in-sap-s-4hana-sales/configuring-schedule-line-categories_a38ba773-4720-4977-9179-22aa54376b57)

### 5.2. Determination và fallback

```text
Item category + MRP type
→ tìm assignment chính xác

Nếu không tìm thấy:
Item category + MRP type để trống
→ tìm assignment fallback

Kết quả:
default schedule line category
và những manual alternatives được phép trong context
```

MRP type lấy từ dữ liệu material theo plant/context liên quan, không phải trực tiếp từ material type hoặc item category group. Một material ở hai plants có thể có dữ liệu planning khác; hãy xem plant thực ở item trước khi kiểm tra master.

SAP Learning nêu rõ hai bước tìm: item category + MRP type trước, rồi item category/no MRP type nếu không có kết quả. [SAP — Assigning Schedule Line Categories](https://learning.sap.com/courses/fundamental-customizing-in-sap-s-4hana-sales/assigning-schedule-line-categories_a701211d-98dd-481e-9d05-92230d373f9b)

Entry MRP type trống trong assignment không có nghĩa master của mọi material trống. Nó có thể là fallback cho một actual MRP type chưa có entry riêng. Nếu category fallback sai chức năng, không chữa bằng cách xóa MRP type khỏi material.

### 5.3. Điều kiện trước: item có cho schedule lines không?

Đi theo thứ tự:

1. Đã xác định đúng item category chưa?
2. Item category có cho schedule lines trong quy trình này không?
3. Item có plant/MRP context phù hợp không?
4. Có assignment chính xác hoặc fallback không?
5. Category được chọn có delivery/planning/procurement controls đúng không?
6. Actual schedule lines, quantity/date và follow-on có đúng không?

Một item không cho schedule lines không được sửa bằng cách thêm hàng loạt schedule assignments. Có thể sự thiếu schedule là đúng đối với text hoặc request không giao hàng.

### 5.4. ATP và transfer of requirements không do một checkbox duy nhất

Trong thiết kế availability/requirements truyền thống, còn có requirements type/class, checking group/rule, plant và scope of check. Schedule category là một lớp điều khiển chi tiết. Một flag ở schedule không vượt qua mọi control ở requirements class.

SAP mô tả quan hệ giữa requirements class, schedule category và các prerequisites của availability check. Khi áp dụng aATP hoặc chức năng nâng cao, kiểm tra tài liệu và scope tương ứng thay vì suy từ một setup cổ điển. [SAP — Controlling the Availability Check in SD](https://help.sap.com/doc/862eb853dcfcb44ce10000000a174cb4/700_SFIN3E%20006/en-US/3c7bbb53707db44ce10000000a174cb4.html)

Với transfer of requirements, cũng phải xác minh các prerequisites và requirements class, không chỉ thấy schedule flag đã bật. [SAP — Controlling the Transfer of Requirements](https://help.sap.com/docs/SAP_ERP/3d9b4e6529de433bac82328613bca800/717bbb53707db44ce10000000a174cb4.html)

Không nhìn confirmed quantity bằng 0 rồi kết luận schedule category sai. Nếu controls đúng nhưng không có supply phù hợp, 0 hoặc xác nhận muộn có thể là kết quả đúng. Ngược lại, xác nhận toàn quantity không tự chứng minh hệ thống đã thực hiện check đúng; có thể check đã bị tắt hoặc cách xác nhận khác.

### 5.5. Movement type và thời điểm tác động tồn kho

Movement type được dùng trong goods-movement context thích hợp. Bài không yêu cầu nhớ một số movement cho tất cả trường hợp.

- Bán từ kho, returns, consignment và stock transfer có logic movement khác nhau.
- Một schedule category có movement được cấu hình chưa tự post goods issue.
- Một dòng không có inventory movement có thể đúng với service hoặc third-party direct shipment.
- Dòng returns cần chiều nhận và quy trình returns phù hợp, không sao chép tùy tiện movement xuất bán.

Nếu thực hành với một standard sell-from-stock scenario có goods issue 601, phải kiểm tra đó là movement thật được cấu hình và phát sinh tại hệ thống, không đặt 601 cho mọi category để “có xuất kho”.

### 5.6. Schedule lines không phải billing plan

Schedule line quản lý thời gian/quantity/logistics của sales item. Billing plan quản lý lịch và cơ sở billing trong quy trình dùng billing plan. Một service item có order-related billing không có nghĩa cần một schedule line hàng vật lý.

Không gọi ngày billing dự kiến là ngày ATP confirmation. Không thêm schedule line chỉ để có một ngày xuất hóa đơn.


### 5.7. Một chuỗi quyết định có hai bước xác định và nhiều bước thực thi

```mermaid
flowchart TD
    A["Sales document type ở header"] --> C["Xác định item category"]
    B["Material item category group<br/>usage + category item cha"] --> C
    C --> D{"Item cho schedule lines?"}
    D -- "Không" --> E["Kiểm pricing/billing/text/service<br/>theo chức năng item"]
    D -- "Có" --> F["Item category + MRP type<br/>exact rồi fallback blank"]
    F --> G["Schedule line category"]
    G --> H["Kiểm delivery relevance<br/>ATP/requirements/procurement"]
    H --> I["Quantity/date xác nhận<br/>blocks và trạng thái"]
    I --> J["Follow-on phù hợp<br/>delivery/PR/billing và kiểm chứng"]
```

Sơ đồ chỉ mô tả đường suy luận của bài. Các hình thoi không tạo một chương trình có thể chạy và không thay thế rule/copy logic của hệ thống. Nếu bước determination đã đúng, hãy tiếp tục kiểm tra prerequisites và execution thay vì quay lại sửa mã category theo kết quả muốn có.

## 6. Bộ cấu hình đào tạo để tự xác định kết quả

### 6.1. Phạm vi giả định

Các bảng sau là **đặc tả giả lập**, không phải danh sách SAP standard bắt buộc. Chúng cho đủ dữ kiện để người học giải bài mà không tự suy mã:

- Sales area: S100/D10/00; plant PL10.
- Customer C100; currency VND.
- Chứng từ tạo mới không tham chiếu, không manual override và không flexible rule, trừ bài tập nêu khác.
- Mọi material/sales/plant data đã có theo bảng.
- Controls ngoài ba nhóm category cần cho quy trình được giả định phù hợp, trừ case chẩn đoán.
- Không có tax, freight, FX hoặc discount trong phép tính.
- Mã Z là tên đào tạo; phải map sang mã thực nếu thực hành.
- Các ca returns/credit request riêng không cộng vào đơn SO-TRAIN-01.

### 6.2. Document types

| Type giả lập | Ý nghĩa | Chính sách trong bộ bài |
|---|---|---|
| ZOR | Sales order thông thường | Có thể có stock, service và third-party items đúng assignment |
| ZFO | Đơn giao hàng miễn phí | Hàng vật lý không thu tiền, vẫn kiểm tra logistics theo category |
| ZCR | Credit memo request | Đề nghị điều chỉnh tài chính, chưa phải credit billing hoặc FI posting |
| ZRE | Returns order | Dòng trả hàng theo quy trình được thiết kế, cần follow-on và kiểm tra riêng |

Không giả định cùng một sales document chứa mọi type; type nằm ở header. Bảng chỉ định nghĩa các chứng từ khác nhau dùng trong tình huống.

### 6.3. Master data

| Material | Vai trò | Item category group | MRP type tại PL10 | Đơn vị của bài |
|---|---|---|---|---|
| MAT-A | Hàng tồn kho bán thông thường | ZNOR | PD | EA |
| MAT-B | Hàng tồn kho cho ca fallback | ZNOR | ND | EA |
| MAT-S | Dịch vụ tính theo ngày trong ca đơn giản | ZSER | Không dùng determination schedule vì item không có schedule | DAY |
| MAT-C | Hàng supplier giao trực tiếp trong ca third-party | Z3PY | PD | EA |
| Text line | Chỉ mô tả, không material trong ca | Trống | Không áp dụng | Không áp dụng |

Với text line, dữ kiện bài đã xác định usage TEXT. Không yêu cầu hệ thống thực tự tạo usage như vậy từ mọi cách nhập/API.

### 6.4. Item category determination

Ô “trống” nghĩa đúng blank trong dữ kiện. Higher-level category là category cha, không phải số item.

| Document type | Item category group | Usage | Higher-level category | Default item category | Alternative trong bài |
|---|---|---|---|---|---|
| ZOR | ZNOR | Trống | Trống | ZSTD | ZFRE, chỉ khi có lý do/phê duyệt nghiệp vụ phù hợp |
| ZOR | ZNOR | FREE | ZSTD | ZFRE | Không có |
| ZOR | ZSER | Trống | Trống | ZSRV | Không có |
| ZOR | Z3PY | Trống | Trống | Z3PT | Không có |
| ZOR | Trống | TEXT | Trống | ZTXT | Không có |
| ZFO | ZNOR | Trống | Trống | ZFRE | Không có |
| ZCR | ZNOR | Trống | Trống | ZCMI | Không có |
| ZRE | ZNOR | Trống | Trống | ZRTN | Không có |

Nếu một tổ hợp không có trong bảng, bài không cho phép tự suy một kết quả khác. Ghi missing assignment/context và nêu việc cần xác minh. Điều này áp dụng cho bài giả lập, không thay thế các business rules/copy semantics của môi trường khác.

### 6.5. Chức năng item categories

| Category | Pricing/billing trong bài | Schedule lines | Logistics hoặc mục đích |
|---|---|---|---|
| ZSTD | Có pricing; delivery-related billing | Có | Hàng stock thu tiền |
| ZFRE | Không thu tiền; không billing thương mại trong ca | Có | Hàng tặng/giao miễn phí vật lý |
| ZSRV | Có pricing; order-related billing | Không | Dịch vụ đơn giản, không giao hàng stock |
| Z3PT | Có pricing; order-related billing theo điều kiện quy trình mua đã xác định | Có | Third-party, cần procurement link; không delivery từ kho công ty trong ca |
| ZTXT | Không pricing/billing | Không | Text; ca này không yêu cầu copy sang delivery |
| ZCMI | Dữ liệu giá trị cho credit request; chưa phải FI credit | Không | Đề nghị điều chỉnh không giao hàng |
| ZRTN | Dữ liệu giá trị/returns theo thiết kế; không tự post credit | Có | Hàng trả lại, follow-on returns riêng |

“Không billing thương mại” của ZFRE là chính sách của bài, không khẳng định mọi free-goods configuration đều không xuất hiện trên mọi billing document. Cần kiểm tra pricing/statistical/billing semantics thực tế của category.

### 6.6. Schedule line assignment

| Item category | MRP type trong assignment | Default schedule category | Manual alternative |
|---|---|---|---|
| ZSTD | PD | ZP | ZN, cần quyền và lý do phù hợp |
| ZSTD | Trống | ZN | Không có |
| ZFRE | PD | ZP | Không có |
| ZFRE | Trống | ZN | Không có |
| Z3PT | Trống | ZT | Không có |
| ZRTN | Trống | ZR | Không có |

ZSRV, ZTXT và ZCMI không có schedule lines theo đặc tả; không cần ép chúng tìm một schedule category.

### 6.7. Chức năng schedule categories

| Category | Delivery vật lý từ công ty trong ca | ATP/requirements trong đặc tả | Inventory/procurement |
|---|---|---|---|
| ZP | Có, nếu đủ điều kiện due/confirmed và không bị chặn | Có check/requirements khi các prerequisites khác phù hợp | Luồng xuất stock; movement theo cấu hình đã kiểm thử |
| ZN | Có liên quan delivery | Không ATP/requirements theo chính sách ca | Vẫn có thể là luồng stock; tắt planning không đồng nghĩa tắt delivery |
| ZT | Không delivery từ stock công ty | Không dùng ATP stock công ty của ca | Có dữ liệu tạo PR cho third-party theo các prerequisites mua hàng |
| ZR | Returns delivery theo thiết kế | Không suy logic xác nhận như bán thường | Luồng nhận hàng trả; movement/returns process riêng |

Bảng chủ ý cho ZN delivery-relevant dù không ATP/requirements, để tránh nhầm ba controls. ZP và ZN là các mã giả lập, không phải cách đọc bắt buộc của mã tiêu chuẩn có chữ P/N.

## 7. Giải tình huống SO-TRAIN-01

### 7.1. Đầu vào của các items

Header: ZOR, sales area S100/D10/00, customer C100, plant PL10 theo từng item vật tư. Requested date của hàng stock chính: 15/07/2026.

| Item | Dữ liệu | Usage/parent | Giá của bài |
|---|---|---|---|
| 10 | MAT-A, 100 EA | Usage trống; không cha | 200.000 VND/EA |
| 20 | MAT-A, 10 EA hàng tặng thêm | Usage FREE; parent item10 | 0 theo ZFRE |
| 30 | Text mô tả | Usage TEXT; không cha | Không có |
| 40 | MAT-S, 2 DAY | Usage trống; không cha | 1.500.000 VND/DAY |
| 50 | MAT-C, 5 EA | Usage trống; không cha | 400.000 VND/EA |

Đây là free goods **tặng thêm** trong dữ kiện: khách đặt 100 EA có thu tiền và nhận thêm 10 EA. Không đổi thành inclusive free goods 90 +10 nếu chưa có dữ kiện.

### 7.2. Xác định item category

| Item | Bốn đầu vào | Kết quả |
|---|---|---|
| 10 | ZOR + ZNOR + blank + blank | ZSTD |
| 20 | ZOR + ZNOR + FREE + ZSTD | ZFRE |
| 30 | ZOR + blank + TEXT + blank | ZTXT |
| 40 | ZOR + ZSER + blank + blank | ZSRV |
| 50 | ZOR + Z3PY + blank + blank | Z3PT |

Item20 tham chiếu parent item10, nên higher-level category là ZSTD. Không đưa số10 vào cột category. Không lấy pricing group hoặc MRP type thay item category group.

### 7.3. Xác định schedule category

| Item | Category item và MRP context | Kết quả | Căn cứ |
|---|---|---|---|
| 10 | ZSTD + PD | ZP | Entry chính xác |
| 20 | ZFRE + PD | ZP | Entry chính xác, free goods vẫn có logistics |
| 30 | ZTXT | Không có | Item không cho schedule lines |
| 40 | ZSRV | Không có | Service đơn giản không stock delivery trong bài |
| 50 | Z3PT + PD | ZT | Không có entry PD, dùng Z3PT + blank fallback |

Kết quả item50 không có nghĩa MRP type của MAT-C trống. Actual master là PD, nhưng assignment blank được dùng làm fallback.

### 7.4. Quantity xác nhận minh họa

Giả sử kết quả check/confirmation hợp lệ của MAT-A là:

- Item10: 70 EA xác nhận cho 15/07 và 30 EA cho 20/07.
- Item20: 10 EA xác nhận cho 15/07.
- Các prerequisites ngoài category đã được đáp ứng trong giả định.

Bảng dưới là **phân bổ nghiệp vụ theo ngày**, không phải lời khẳng định mọi app/API biểu diễn raw schedule fields theo cùng layout:

| Item | Ngày xác nhận | Confirmed quantity |
|---|---|---:|
| 10 | 15/07/2026 | 70 EA |
| 10 | 20/07/2026 | 30 EA |
| 20 | 15/07/2026 | 10 EA |

Requested quantity item10 là100 EA; tổng confirmed là100 EA. Không cộng requested100 với confirmed70+30 thành200 EA. Một số biểu diễn kỹ thuật có thể giữ request ở một dòng và confirmation ở các dòng/date fields khác; cần xem semantics nguồn trước khi cộng.

Đối với cùng MAT-A và cùng đơn vị EA trong bài:

- Có thể xác nhận 80 EA tổng hàng có thu tiền + hàng tặng cho15/07.
- Đến20/07 tổng xác nhận vật lý là110 EA.
- Quantity có thu tiền của item10 vẫn100 EA.
- 10 EA free không biến thành10 EA doanh thu.

Không cộng2 DAY dịch vụ vào tổng EA. MAT-C dù cùng EA vẫn là vật tư/luồng khác; chỉ gộp khi chỉ tiêu báo cáo được định nghĩa rõ, không dùng một tổng quantity tùy tiện để kiểm soát tồn MAT-A.

### 7.5. Giá trị đơn hàng trước thuế

```text
Item10: 100EA × 200.000 = 20.000.000 VND
Item20: 10EA free = 0 VND theo đặc tả
Item30: text = 0
Item40: 2DAY × 1.500.000 = 3.000.000 VND
Item50: 5EA × 400.000 = 2.000.000 VND
Tổng thương mại giả lập = 25.000.000 VND
```

25 triệu là net order value trong phạm vi giả lập, không phải AR đã post. Delivery, goods issue, billing và FI chưa tự xảy ra từ phép tính này.

Nếu chỉ xét delivery-related billing của item10, cần delivery/follow-on đủ điều kiện. Item40 và50 có cơ sở order-related riêng theo đặc tả. Không đợi schedule line stock của service vốn không có để quyết định tất cả billing.

### 7.6. Kết quả follow-on cần kiểm chứng

| Item | Bằng chứng mong đợi trong phạm vi quy trình |
|---|---|
| 10 | Schedule quantities/dates; requirements/check theo thiết kế; delivery/PGI/billing sau khi thực hiện đúng quyền |
| 20 | Có lịch và giao hàng vật lý khi đủ điều kiện; không thu tiền theo ZFRE |
| 30 | Giữ text ở nơi yêu cầu; không có schedule/stock movement trong ca |
| 40 | Dữ liệu order-related billing và acceptance/controls của dịch vụ nếu thiết kế yêu cầu; không stock delivery |
| 50 | Procurement link/PR theo prerequisites; không ép tạo delivery từ kho công ty |
| Toàn đơn | Không có blocks/incompletion ngoài dữ kiện; document flow và totals giữ được từng luồng |

Một PR không tự là PO; PO không tự là supplier đã giao; billing relevance không tự là billing document đã tạo. Phải theo dấu chứng từ tiếp theo theo từng case, không chỉ nhìn category.


## 8. Chẩn đoán khi actual category hoặc hành vi khác kỳ vọng

### 8.1. Checklist theo thứ tự

Khi người dùng báo “category sai”, không bắt đầu bằng việc sửa bảng determination. Thu thập:

1. Sales document number, item và schedule line cụ thể.
2. Document type thực tế ở header, không chỉ description.
3. Material/product, sales-area data, plant và item category group.
4. Usage thực tế và higher-level item category.
5. MRP type của đúng material/plant.
6. Default category, manual alternative và thao tác change history.
7. Flexible rule/extension/copy/reference nếu có.
8. Schedule assignment chính xác và fallback.
9. Category fields: pricing, billing, delivery, schedule allowed, requirements/availability/procurement.
10. Incompletion, blocks, confirmed quantities và document flow.

Giữ cả **expected determination** và **observed actual**. Nếu người dùng đổi category bằng tay sau khi tạo, observed khác default có thể đúng theo quyền. Cần biết việc đổi được phép hay là ngoại lệ.

### 8.2. Bảng chẩn đoán

| Triệu chứng | Điểm kiểm tra đầu tiên | Không nên kết luận ngay |
|---|---|---|
| Item category không được xác định | Document type, material group, usage, parent category, entry VOV4/assignment | “Material bị hỏng” chỉ vì material khác cùng tên |
| Category đúng nhưng không có schedule | Schedule allowed, plant/MRP, assignment exact/fallback | “Không có ATP” là do schedule category |
| Schedule category đúng nhưng không confirmed | Requirement/availability prerequisites, supply, dates, blocks | “Flag availability luôn có hiệu lực” |
| Có schedule nhưng không tạo delivery | Delivery relevance, confirmed/due quantity, shipping data, blocks, item flow | “Có schedule = delivery đã tạo” |
| Có delivery nhưng không có PGI | Picking/packing, stock, delivery status, movement context | “Category đã post inventory” |
| Service bị yêu cầu schedule | Item category/billing design và scope service | Ép service vào stock schedule |
| Third-party không tạo PR | Z3PT/ZT, procurement prerequisites, supplier/source and incompletion | Đổi thành stock item để che lỗi |
| Free item bị tính tiền | ZFRE pricing/billing semantics và parent link | Chỉ sửa condition amount |
| Item con có category lạ | Higher-level category/usage/parent link | Dùng item number làm category |
| Chỉ sai ở một plant | MRP/plant master, assignment and shipping data | Sửa global category cho mọi plant |

### 8.3. Default, manual change và copy control

Nếu document được tạo bằng reference, copy control có thể mang dữ liệu hoặc category từ preceding document theo thiết kế. Nếu người dùng tạo mới rồi đổi category, determination table không phải nguồn duy nhất của observed result.

Lưu:

- Giá trị sau determination ban đầu nếu log/UI cho thấy.
- User/time và field change nếu change log được hỗ trợ.
- Source/predecessor và copying rule.
- Category mặc định và category cuối.
- Tác động tới schedule lines đã tồn tại.

Không thay category trên item đã có follow-on delivery/billing/PR mà chưa đánh giá hậu quả. Có thể cần correction document hoặc quy trình reversal, không phải overwrite field.

### 8.4. Missing fallback không phải lỗi MRP

Nếu ZSTD + MRP type không có exact entry nhưng có ZSTD + blank fallback, hệ thống có thể dùng ZN. Nếu không muốn fallback, đó là quyết định configuration/governance cần phê duyệt. Không xóa actual MRP type khỏi material để ép fallback.

Nếu không có exact và fallback, kết quả “missing schedule category” có thể đúng theo configuration. Ghi thiếu assignment, material/plant và owner thay vì gán một mã đoán.

### 8.5. Phân biệt delivery relevance và delivery status

Có ít nhất bốn câu hỏi khác nhau:

1. Category có cho item/schedule line liên quan delivery không?
2. Schedule line có confirmed/due quantity dương không?
3. Shipping data, block và incompletion có cho phép tạo delivery không?
4. Delivery đã được tạo, picked, PGI hay billed chưa?

Một schedule category ZN trong bài có delivery relevance nhưng không ATP/requirements; quantity/date vẫn cần logistics xử lý. Một category có delivery flag nhưng quantity chưa confirmed có thể chưa tạo delivery.

### 8.6. Phân biệt requirement, ATP và MRP

- **Availability check:** câu hỏi về khả năng xác nhận theo checking scope.
- **Transfer of requirements:** chuyển nhu cầu cho planning.
- **MRP type:** đầu vào determination schedule category và logic planning của material.
- **Requirement class/type:** điều khiển các chính sách planning/ATP ở tầng khác.
- **Schedule line:** nơi áp dụng một số controls ở sales transaction.

Bật requirements không đảm bảo ATP được bật. Bật ATP không đảm bảo MRP proposal được tạo. Có MRP type không đảm bảo assignment exact. Ghi từng control trong evidence matrix.

### 8.7. Service và third-party

Service item category có thể billing order-related và không cần schedule line stock. Third-party item có thể tạo procurement link và nhà cung cấp giao thẳng cho khách, không phải goods issue từ kho công ty. Nếu site triển khai quy trình khác, dùng design thực tế.

Không áp standard CS, TAS hoặc mã tương tự cho mọi third-party mà không kiểm assignment, procurement category, PR data và release. Các ví dụ SAP standard chỉ là mẫu tham khảo; ZT trong bài định nghĩa riêng.

## 9. Kiểm chứng trong môi trường SAP

### 9.1. Chuẩn bị evidence

Manifest tối thiểu:

| Nhóm | Trường |
|---|---|
| Document | Sales document, type/category, item, schedule line, creation/change times |
| Org | Sales org/channel/division, plant, customer và material |
| Determination | Item category group, usage, higher-level category, default/actual item category |
| Schedule | MRP type, exact/fallback assignment, category, requested/confirmed dates/quantities |
| Controls | Pricing/billing/delivery relevance, availability/requirements, movement/procurement fields |
| Status | Incompletion, blocks, delivery/PGI/billing/PR/PO status |
| Pricing | Conditions, pricing procedure/context và item net value |
| History | Manual changes, reference/copy source, rule/extension nếu được phép xem |
| Scope | Release/edition, app/transaction, role, configuration version và extraction time |

Khi không có quyền xem configuration, ghi **chưa chứng minh được** thay vì lấy actual category làm bằng chứng bảng determination đúng.

### 9.2. Quy trình kiểm tra

1. Chốt ca và expected result theo bảng bài.
2. Mở sales document và ghi header type/category, item, parent link, plant, quantity/date.
3. Kiểm tra material sales data, item category group, MRP type và unit.
4. Dựng bốn input item determination.
5. Đối chiếu default/alternative assignment.
6. Kiểm tra item category functions.
7. Dựng item category + MRP type cho schedule determination.
8. Kiểm exact entry rồi fallback.
9. Đọc schedule lines, requested/confirmed data và status.
10. Kiểm delivery, PR/PO, PGI, billing hoặc service acceptance theo item.
11. So expected–observed và ghi layer đầu tiên khác.
12. Retest một ca dưới cùng phiên bản sau correction được duyệt.

Không coi screenshot của header là đủ evidence. Lưu item/schedule details và source fields ở cùng thời điểm.

### 9.3. Các công cụ có thể gặp

Tên công cụ phụ thuộc hệ thống:

- Display/change sales order hoặc Manage Sales Orders.
- Material/product master display trong sales/plant views.
- Configuration activities cho sales document types, item categories, assignments và schedule lines.
- Document flow/status overview.
- Availability/requirements display và downstream delivery/PR/PO/billing views.
- CDS/analytical views được release để truy vấn determination.

Không cam kết transaction code hoặc app cụ thể có mặt ở mọi S/4HANA. Nếu dùng SAP GUI on-premise/private edition, nhiều dự án tham chiếu VOV4/VOV5/VOV6/VOV7/VOV8; hãy xác nhận cấu hình thực và quyền. Public Cloud có configuration environment/business rules khác.

### 9.4. So sánh expected và observed

| Thành phần | Expected | Observed | Kết luận |
|---|---|---|---|
| Header type | ZOR | ZOR | Pass ở cấp type |
| Item10 category | ZSTD | ZSTD | Tiếp tục kiểm schedule |
| Item10 schedule | ZP | ZN | Kiểm MRP/assignment/manual |
| Item10 confirmed | 100 split 70/30 | 70 only | Kiểm ATP/supply/date, không sửa category vội |
| Item20 parent | ZSTD | ZSTD | Free category hợp lệ |
| Item50 procurement | Z3PT + ZT | ZSTD + ZP | Có thể material group/copy/manual/category sai; kiểm downstream |
| Item40 | ZSRV, no schedule | ZSRV, schedule created | Kiểm item category version/rule hoặc actual document khác |

“Pass” ở một cột không pass cả transaction. Ghi exception theo layer; không thay item category để giải quyết confirmed quantity thiếu khi nguồn là supply.

### 9.5. Không bỏ qua version và effective date

Flexible rule, configuration change hoặc master data có thể có thời điểm áp dụng khác nhau. Giữ:

- System/client/release.
- Config/rule version hoặc validity nếu có.
- Material change date và sales document creation/change date.
- User/session nếu manual override.
- Ngày pricing/availability nếu ảnh hưởng.
- App/report selection và extraction time.

Một kết quả actual của sales order cũ có thể đúng theo configuration tại thời điểm tạo, dù config hiện tại đã khác. Không back-test current table rồi gọi document lịch sử sai mà không xem change history.

## 10. Thiết kế correction theo đúng lớp

### 10.1. Bảng phân công nguyên nhân

| Lớp sai | Ví dụ | Owner phối hợp |
|---|---|---|
| Business process | Chọn nhầm sales type hoặc muốn free/third-party nhưng chưa định nghĩa | SD process owner |
| Material/customer master | Item category group hoặc MRP type sai | Master data/MM/SD |
| Determination | Thiếu/nhầm entry default/alternative/fallback | SD functional/configuration |
| Item category definition | Pricing/billing/schedule allowed/delivery flag sai | SD configuration |
| Schedule definition | ATP/requirements/movement/procurement control sai | SD + logistics/MM |
| Flexible rule/extension | Rule thêm context hoặc override result | Key user/technical owner |
| Manual document change | User đổi category/schedule/block | Operational SD + authorization |
| Downstream execution | Delivery/PGI/PR/PO/billing chưa thực hiện hoặc lỗi | Logistics/MM/FI |
| Reporting | Join/field interpretation sai | Data/report owner |

Không giao “SAP team” chung chung. Một owner phải điều phối và xác nhận tiêu chí đóng.

### 10.2. Correction nguyên tắc

- Sửa master data chỉ khi giá trị master thực sự sai và có phê duyệt.
- Sửa determination/config khi business process và category behavior đã rõ.
- Sửa chứng từ hiện có theo chức năng được hỗ trợ; không tự ghi trực tiếp database.
- Nếu đã có delivery/PGI/billing/PR, đánh giá chứng từ follow-on trước khi đổi category.
- Nếu manual override là hợp lệ, ghi lý do và không sửa bảng determination để loại bỏ mọi override.
- Retest cả default và alternative, cùng material/plant/document type.
- Kiểm document mới và document lịch sử theo effective date.

### 10.3. Không chữa bằng cách đổi downstream

Đổi delivery date, confirmed quantity hoặc pricing condition trên order để “đúng tổng” có thể che category/supply problem. Tạo delivery thủ công không chứng minh schedule category đúng. Tạo PR bằng tay không chứng minh third-party determination đúng.

Mỗi correction cần một expected behavior mới, người duyệt, evidence trước/sau và kiểm tra không ảnh hưởng item khác.

## 11. Ma trận kiểm thử

| Test | Thay đổi độc lập | Kỳ vọng |
|---|---|---|
| T01 | ZOR + MAT-A (ZNOR) | ZSTD |
| T02 | ZOR + MAT-A + FREE + parent ZSTD | ZFRE |
| T03 | ZOR + ZSER | ZSRV, không schedule |
| T04 | ZOR + Z3PY | Z3PT |
| T05 | ZOR + blank group + TEXT | ZTXT |
| T06 | ZSTD + PD | ZP |
| T07 | ZSTD + MRP không có exact nhưng fallback blank | ZN |
| T08 | Z3PT + PD, chỉ có blank fallback | ZT |
| T09 | Item không cho schedule | Không tạo schedule |
| T10 | ZP với supply đủ | Confirmed quantity theo ATP/requirements của ca |
| T11 | ZN với quantity/date | Delivery relevance có thể còn, ATP/requirements không tự bật |
| T12 | ZFRE item | Giao vật lý, không thu tiền theo ca |
| T13 | ZSRV item | Billing/order process theo ca, không stock delivery |
| T14 | Z3PT item | Procurement link theo prerequisites, không stock GI của công ty |
| T15 | Parent category đổi | Sub-item determination được đánh giá lại |
| T16 | Manual alternative được phép | Observed category khác default nhưng có evidence |
| T17 | Không có exact/fallback | Missing assignment, không đoán mã |
| T18 | Delivery block ở schedule | Không tạo/tiến delivery theo trạng thái block |
| T19 | User bỏ plant | Kiểm availability/schedule/prerequisites trước khi gán lỗi category |
| T20 | Config đổi sau khi order tạo | So version/effective date, không back-apply vô căn cứ |

Nếu môi trường không hỗ trợ ca, ghi **N/A — ngoài scope/release** cùng căn cứ. Không báo pass chức năng chưa test.

## 12. Bài tập thực hành

Không cần quyền cấu hình để giải phần số liệu và determination. Dùng bảng Z ở mục 6–7, không tự thêm entry.

### Bài 1 — Ba cấp kiểm soát

Viết bảng phân biệt sales document type, item category và schedule line category. Với mỗi cấp, nêu hai controls và một điều nó không tự chứng minh.

### Bài 2 — Bốn input

Từ item20: ZOR, group ZNOR, usage FREE, parent item category ZSTD, xác định category. Vì sao higher-level item value là ZSTD chứ không phải số dòng10?

### Bài 3 — Text item

Item text trong ZOR có usage TEXT và group trống. Category nào? Có pricing, billing và schedule theo đặc tả không? Không suy điều này cho mọi text nhập qua API.

### Bài 4 — Fallback schedule

ZSTD + MAT-B MRP ND nhưng assignment chỉ có ZSTD + blank fallback ZN. Xác định schedule category và giải thích vì sao không xóa MRP ND khỏi material.

### Bài 5 — Service item

MAT-S thuộc ZSER, item category ZSRV. Có schedule line không? Giá trị 2 DAY ×1.500.000 đóng góp bao nhiêu vào tổng ca? Bằng chứng downstream nào cần xem?

### Bài 6 — Free goods

Item10 100 EA có thu tiền, item20 10 EA FREE parent ZSTD. Tính quantity vật lý tổng và value thương mại của hai item. Vì sao không đổi thành 90 EA bán +10 EA free?

### Bài 7 — Schedule quantity

Item10 requested100, confirmed70 ngày15/07 và30 ngày20/07. Tổng confirmed bao nhiêu? Có cộng requested vào confirmed thành200 không? Delivery quantity đã là bao nhiêu?

### Bài 8 — Third-party

MAT-C Z3PY với MRP PD, assignment chỉ blank fallback. Xác định Z3PT và ZT. Nêu ba bằng chứng procurement cần xem để kết luận luồng third-party đã hoạt động.

### Bài 9 — Item category sai

Actual item10 là ZFRE nhưng expected ZSTD; user nói đã chọn alternative. Nêu bốn dữ liệu cần xem trước khi sửa configuration.

### Bài 10 — Schedule category sai

Expected ZP, observed ZN, material MRP PD. Bảng assignment có exact ZSTD+PD→ZP. Nêu các nguyên nhân còn khả dĩ ngoài “bảng sai”.

### Bài 11 — Delivery relevance

Category có schedule line nhưng confirmed quantity bằng0. Có thể kết luận delivery relevance không? Nêu bốn kiểm tra tiếp theo.

### Bài 12 — ATP và TOR

Schedule category bật availability, nhưng requirements class tắt transfer. Có nên kết luận cả ATP và TOR đều chắc chắn chạy không? Giải thích tầng kiểm soát.

### Bài 13 — Movement type

Schedule category có movement type trong cấu hình. Khi nào mới kết luận tồn kho đã thay đổi? Nêu chứng từ/sự kiện cần tìm.

### Bài 14 — Parent category

Item20 higher-level field bị để trống, dù là free item. Dự đoán rủi ro determination và evidence cần xem. Không tự chọn ZFRE nếu bảng không có input phù hợp.

### Bài 15 — Đơn hàng hỗn hợp

Từ SO-TRAIN-01, xác định category và schedule của 5 items. Tính tổng thương mại25 triệu và phân loại quantity không được cộng chung.

### Bài 16 — Missing assignment

Một material có item category ZABC, MRP type X1, nhưng không có exact hoặc fallback. Bảng trả về gì trong bài? Hành động bàn giao là gì?

### Bài 17 — Manual alternative

Default ZSTD, alternative ZFRE được phép; actual ZFRE có evidence phê duyệt. Có phải determination fail không? Các follow-on nào cần kiểm tra lại?

### Bài 18 — Config version

Order tạo01/06 khi MRP ND; ngày15/06 master đổi PD, ngày20/06 người kiểm tra thấy assignment ZSTD+PD→ZP. Có thể đánh giá order cũ theo table hiện tại mà không xem lịch sử không?

### Bài 19 — Correction sau follow-on

Item10 đã có delivery và PGI, sau đó phát hiện item category sai. Vì sao không overwrite category ngay? Nêu owner và quy trình cần đánh giá.

### Bài 20 — Hồ sơ đối chiếu

Lập report cho SO-TRAIN-01 gồm header/type, từng item/category, schedule, quantity/date, pricing/billing/delivery relevance, expected/observed, evidence, owner và giới hạn. Nêu ít nhất ba điều dữ liệu bài chưa chứng minh về hệ thống thật.

## 13. Gợi ý đáp án

### Đáp án 1

Document type định hướng quy trình/header, controls như document category, blocks, references, defaults và follow-on; không tự xác định từng item category hoặc confirmed quantity.

Item category định nghĩa vai trò item, pricing/billing, schedule allowed, incompletion/hierarchy; không tự là ATP result hay goods issue đã post.

Schedule category chứa ngày/quantity và controls delivery, movement, ATP/requirements/procurement theo thiết kế; không tự tạo delivery, PGI hoặc billing.

### Đáp án 2

ZOR + ZNOR + FREE + ZSTD → ZFRE. Higher-level item category là mã category của item cha ZSTD; số10 chỉ là item number tham chiếu. Nếu parent category hoặc usage khác, kết quả có thể khác.

### Đáp án 3

ZTXT; theo đặc tả không pricing, billing hoặc schedule. Không áp kết luận cho mọi API/text item vì usage determination và configuration có thể khác.

### Đáp án 4

ZSTD + MRP ND không có exact; dùng entry ZSTD + blank → ZN. Blank là fallback assignment, không phải yêu cầu sửa MRP master. Xóa ND để ép fallback có thể làm hỏng planning và các quy trình khác.

### Đáp án 5

ZSRV không có schedule theo đặc tả. Giá trị = 2 ×1.500.000 = 3.000.000 VND. Xem order-related billing/acceptance/service evidence, không chờ goods delivery stock.

### Đáp án 6

Quantity vật lý = 100 +10 =110 EA; value thương mại =20.000.000 +0 =20.000.000 VND. Đây là free goods exclusive theo dữ kiện; 90+10 là free goods inclusive, cần dữ kiện khác và thay đổi quantity tính tiền.

### Đáp án 7

Confirmed =70+30=100 EA. Không cộng requested100 thành200. Delivery quantity chưa được cung cấp; confirmation không phải delivery/PGI.

### Đáp án 8

Z3PT + PD không có exact; dùng blank fallback → ZT. Kiểm PR/procurement document reference, schedule/quantity và supplier/source data; kiểm PO follow-on hoặc trạng thái sourcing; xác nhận không có delivery/PGI stock của công ty. PR/PO tồn tại một mình chưa đủ chứng minh supplier giao.

### Đáp án 9

Xem actual document type/group/usage/parent; log manual change/alternative; category assignment và default/alternatives; source/reference/copy/flexible rule/extension; trạng thái sau thay đổi. Nếu alternative được phê duyệt, không sửa determination vì observed khác default.

### Đáp án 10

Kiểm material/plant MRP thực và thời điểm; exact/fallback assignment đúng version; category có bị manual override; reference/copy/flexible rule; document item/plant context; đọc schedule line actual và change log. Đừng sửa giá để chữa category.

### Đáp án 11

Không. Kiểm confirmed quantity/supply/date; delivery block/incompletion; shipping point/plant and due status; item/schedule category delivery relevance; document flow. Category có thể đúng nhưng chưa đủ điều kiện tạo delivery.

### Đáp án 12

Không. Requirements class/type, checking group/rule, plant và schedule controls cùng ảnh hưởng. Availability và TOR có quan hệ nhưng có thể bật/tắt ở tầng khác; xem configuration thực tế và kết quả requirement/ATP.

### Đáp án 13

Chỉ khi có follow-on goods movement/PGI hoặc inventory document thực tế với đúng movement. Category chứa movement control không tự post tồn kho khi tạo order.

### Đáp án 14

Thiếu parent category làm input determination sai/không có entry phù hợp; item có thể rơi vào default khác hoặc incomplete. Xem higher-level field, parent actual category, usage, assignment và item change history; không đoán ZFRE.

### Đáp án 15

Item10 ZSTD/ZP; item20 ZFRE/ZP; item30 ZTXT/no schedule; item40 ZSRV/no schedule; item50 Z3PT/ZT. Tổng =20m +0 +0 +3m +2m =25m.

Không cộng EA của service DAY hoặc MAT-C vào quantity MAT-A; item10 100 EA có thu tiền, item20 10 EA free là một nhóm logistics riêng.

### Đáp án 16

Kết quả là missing assignment, không tự trả ZABC/ZP. Bàn giao material/plant, document type, group, MRP, usage/parent, config version và owner SD/master để bổ sung hoặc xác nhận quy trình.

### Đáp án 17

Không nhất thiết fail; alternative được phép và evidence approval làm observed category hợp lệ trong phạm vi. Kiểm lại pricing/billing/delivery, schedule/ATP, document flow và downstream vì category đã đổi hành vi.

### Đáp án 18

Không. Order cũ cần được đánh giá theo effective date/config/master tại thời điểm determination, cùng history/manual changes. Table hiện tại chỉ giải thích order mới hoặc là một dữ kiện khác.

### Đáp án 19

Delivery/PGI có thể đã tạo chứng từ và thay tồn kho; đổi category có thể làm lệch document flow, billing, revenue, requirements và accounting. Owner SD process cùng logistics/FI/MM đánh giá correction/reversal và quyền; không overwrite database/field tùy ý.

### Đáp án 20

Báo cáo cần nêu ZOR, S100/D10/00, PL10; identity 5 items; category/schedule theo bảng; quantity/date/confirmed của item10/20; service/procurement distinctions; total25m; expected/observed và evidence cho determination/master/document flow.

Giới hạn: mã Z chưa phải config thật; ATP/requirements/blocks/PGI/billing chỉ giả định; chưa có app/role/snapshot/master history thật; giá chưa có tax/FX/discount; PR/PO và delivery chưa chứng minh bằng IDs. Tổng đúng không thay kiểm chứng hệ thống.

## 14. Tài liệu SAP tham khảo

| Nguồn | Nội dung sử dụng |
|---|---|
| [How Sales Documents Are Controlled](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/c264b65334e6b54ce10000000a174cb4.html?locale=en-US) | Vai trò ba cấp type/item/schedule |
| [Configuring a Sales Document Type](https://learning.sap.com/courses/fundamental-customizing-in-sap-s-4hana-sales/configuring-a-sales-document-type_fcec7730-297c-4fe2-accd-ecb0968e2ee9) | Controls và dependent entries ở header |
| [Configuring an Item Category](https://learning.sap.com/courses/fundamental-customizing-in-sap-s-4hana-sales/configuring-an-item-category_b4cc6eef-5a3a-463e-89e3-6f5decbb493a) | Vai trò pricing/billing/schedule/hierarchy |
| [Assigning an Item Category](https://learning.sap.com/courses/fundamental-customizing-in-sap-s-4hana-sales/assigning-an-item-category_cbea24c9-2ff9-41df-8eda-c293a3cf96ad) | Determination và input item category |
| [Determining Sales Document Item Categories](https://help.sap.com/docs/SAP_ERP/a428aae377ba4a1199c3ecc8b7f5f33d/dc89c95360267214e10000000a174cb4.html?version=6.17.latest) | Bốn input và higher-level item |
| [Configuring Schedule Line Categories](https://learning.sap.com/courses/fundamental-customizing-in-sap-s-4hana-sales/configuring-schedule-line-categories_a38ba773-4720-4977-9179-22aa54376b57) | Delivery, movement, requirements/availability, procurement |
| [Assigning Schedule Line Categories](https://learning.sap.com/courses/fundamental-customizing-in-sap-s-4hana-sales/assigning-schedule-line-categories_a701211d-98dd-481e-9d05-92230d373f9b) | Exact và fallback theo item category/MRP type |
| [Schedule Line Categories](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/7340a09096454b7abf4379f926a21567/cb64b65334e6b64ce10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=2025.001) | MRP type, delivery/availability/returns controls |
| [Controlling Availability Check](https://help.sap.com/doc/862eb853dcfcb44ce10000000a174cb4/700_SFIN3E%20006/en-US/3c7bbb53707db44ce10000000a174cb4.html) | Prerequisites và tầng control của ATP |
| [Controlling Transfer of Requirements](https://help.sap.com/docs/SAP_ERP/3d9b4e6529de433bac82328613bca800/717bbb53707db44ce10000000a174cb4.html) | Requirements class/type và schedule controls |
| [Flexible Item Category Determination](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/4f7e724378f54539bffe9f3b4bfd0304.html) | Business rules/custom fields khi feature được bật |
| [Item Category Determination CDS View](https://help.sap.com/docs/SAP_S4HANA_CLOUD/c0c54048d35849128be8e872df5bea6d/d9a7a572dde048e88f1d41a14cb9b1cc.html) | Truy vấn assignment theo combination |

Các mã Z, quantities, prices, owner, tolerance và status trong bài là quy ước đào tạo. Trước khi cấu hình hoặc sửa chứng từ thực, đối chiếu release, scope, role, master data, rules, document flow và phê duyệt của tổ chức.
