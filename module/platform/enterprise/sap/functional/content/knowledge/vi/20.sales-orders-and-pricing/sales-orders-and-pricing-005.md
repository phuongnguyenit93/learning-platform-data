# Kiểm tra điều kiện giá thủ công, tự động, chiết khấu và phụ phí

## 1. Mục tiêu và phạm vi kiểm tra

Một sales order có net value đúng chưa chắc đã dùng đúng giá, đúng chiết khấu hoặc đúng nguồn điều kiện. Hai sai lệch có thể bù nhau: thiếu discount 100.000 VND nhưng thiếu freight cùng số tiền làm tổng cuối cùng không đổi. Vì vậy kiểm tra pricing phải đi từ dữ liệu đầu vào, cách xác định từng condition đến tác động thực tế của từng dòng.

Trong SAP S/4HANA Sales, automatic pricing có thể lấy giá trị từ condition master data; khả năng sửa trực tiếp trong sales document phụ thuộc pricing settings và authorization. Nguồn: [SAP Learning – Maintaining Condition Master Data for Pricing](https://learning.sap.com/courses/exploring-sap-s-4hana-sales-essentials/maintaining-condition-master-data-for-pricing_c35ddebd-11e2-4d89-a71d-339e56403cac).

Bài học tập trung vào câu hỏi:

> Tại sao điều kiện này có rate, base, value và trạng thái như đang thấy, và nó có làm thay đổi giá trị đơn bán theo đúng chính sách không?

### 1.1. Kết quả cần đạt

Sau bài học, người học cần có thể:

- Phân biệt condition type, condition record và condition trong chứng từ.
- Xác định một dòng được tìm tự động, nhập thủ công, sửa thủ công hay được copy.
- Đọc pricing analysis để giải thích record được tìm hoặc không được dùng.
- Kiểm calculation type, sign, currency, pricing unit và unit of measure.
- Tính discount/surcharge từ đúng base.
- Phân biệt item condition, header condition, group condition và header total.
- Giải thích inactive, statistical, exclusion và manual priority.
- Kiểm lại kết quả sau quantity/date change hoặc repricing.
- Lập evidence và kết luận chỉ ra đúng owner của sai lệch.

### 1.2. Giới hạn của bài

Phạm vi là pricing trong sales documents thuộc SAP SD/SAP S/4HANA Sales. Các tên màn hình, app và khả năng cấu hình thay đổi theo edition, release, scope và quyền. Không suy quy trình của SAP Sales Cloud Version 2, SAP CRM hoặc MM Purchasing thành quy trình chung của đơn bán SD.

Bài không hướng dẫn thiết kế toàn bộ pricing procedure, xây routine ABAP, cấu hình thuế địa phương, settlement rebate, condition contract hoặc revenue account determination. Khi cần nối đến billing/FI, mục tiêu là biết chứng từ sau có thể có pricing khác và cần kiểm actual documents.

Không dùng bài này để thay đổi chính sách giá hoặc cấp quyền chiết khấu. Một trường sửa được về mặt kỹ thuật vẫn cần đáp ứng điều kiện nghiệp vụ và phạm vi được giao.

### 1.3. Dữ liệu thực hành

Không có bộ dữ liệu thực hành chung được cung cấp cho bài. Các order IDs, materials, customers và mã bắt đầu bằng Z trong ví dụ là giả định độc lập. Chúng không phải configuration được SAP giao sẵn và không bảo đảm đã tồn tại trên tenant.

Mọi kết quả số là expected result tính từ giả định đã nêu. Bài chưa thực hiện tạo/sửa sales order, condition record hoặc pricing procedure trên hệ thống; execution status là NOT RUN.

Khi thực hành trên tenant, thay mã minh họa bằng condition types thực tế sau khi đọc cấu hình. Không tạo hàng loạt condition records chỉ để làm màn hình giống ví dụ.

## 2. Đọc một condition theo nhiều trục

### 2.1. Ba đối tượng thường bị gọi chung là “điều kiện giá”

| Đối tượng | Ý nghĩa | Ví dụ minh họa |
|---|---|---|
| Condition type | Quy định một thành phần pricing và các thuộc tính xử lý | ZBAS cho base price, ZDISC cho discount |
| Condition record | Master data lưu rate và các tiêu chí áp dụng | Giá cho sales area/customer/material trong khoảng ngày |
| Document condition | Kết quả condition nằm trong order/item cụ thể | Discount 10%, base 4.000.000, value -400.000 |

Thấy ZDISC trong configuration chưa có nghĩa đã có record cho customer đang kiểm. Có record hợp lệ chưa có nghĩa document hiện tại đã lấy record đó. Có dòng trong document chưa có nghĩa dòng đang active và tác động net value.

SAP mô tả price elements trong chứng từ có thể là một price condition hoặc một subtotal; origin và inactive status là thông tin của kết quả document pricing. Nguồn: [SAP Help – Pricing and Conditions](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/f340785101c548c9beeda9284efd18a0/5e49b753128eb44ce10000000a174cb4.html?locale=en-US).

### 2.2. Tự động/thủ công là trục nguồn gốc, không phải trục cộng/trừ

| Trục | Các câu hỏi |
|---|---|
| Nguồn | Tìm từ master data, nhập mới, sửa một dòng tự động, copy từ reference hay nguồn khác? |
| Vai trò | Base price, discount, surcharge, freight, tax, cost hoặc subtotal? |
| Cấp áp dụng | Item, header, hay tổng hợp từ item? |
| Tác động | Active/non-statistical, inactive, statistical, hay subtotal? |
| Cách tính | Percentage, quantity-based, fixed amount hoặc formula? |

Một surcharge có thể tự động hoặc thủ công. Một discount có thể tự động hoặc thủ công. Không gọi mọi manual condition là discount và không coi mọi automatic condition là giá niêm yết.

### 2.3. Rate, base và value khác nhau

Ví dụ một dòng discount:

~~~text
Rate: 10%
Condition base: 4.000.000 VND
Signed condition value: -400.000 VND
~~~

Rate 10% không phải số tiền 10 VND. Base 4.000.000 không nhất thiết là final net value. Value -400.000 là tác động của dòng trong ví dụ, nếu dòng active và không chỉ mang tính thống kê.

Với quantity-based price:

~~~text
Rate: 1.800.000 VND / 100 EA
Quantity expressed in condition UoM: 250 EA
Condition value: 1.800.000 × 250 / 100 = 4.500.000 VND
~~~

Không nhân 1.800.000 trực tiếp với 250 mà bỏ pricing unit 100.

### 2.4. Dòng xuất hiện chưa đủ để cộng vào tổng

Khi lập bảng reconcile, mỗi dòng cần có ít nhất:

| Trường | Tác dụng kiểm |
|---|---|
| Item + pricing step + counter | Phân biệt các dòng cùng condition type |
| Condition type | Xác định thành phần |
| Origin/manual-change information | Giải thích nguồn và các lần can thiệp |
| Rate + currency/unit | Đọc đúng đơn giá hoặc tỷ lệ |
| Base | Xác định cơ sở tính |
| Signed value | Lượng tác động |
| Active/inactive reason | Biết có được dùng hay bị loại |
| Statistical indicator | Biết có làm thay đổi net value hay không |
| Relevant subtotal | Tránh cộng thêm một tổng đã chứa các dòng con |

API pricing elements của SAP sử dụng step và counter trong định danh, vì một condition type có thể xuất hiện ở nhiều dòng. Nguồn: [SAP Help – Item Pricing Elements](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/19d48293097f4a2589433856b034dfa5/36deb0f9d2bd4095a1aa3efb90862c27.html).

Người dùng nghiệp vụ không bắt buộc đọc API để kiểm giá. Ý nghĩa thực hành là không dùng riêng condition type làm khóa duy nhất cho mọi dòng.

## 3. Nối policy với condition technique

### 3.1. Chuỗi cần kiểm

~~~text
Document context
  → Pricing procedure được xác định
  → Các bước/condition types của procedure
  → Requirements và manual/statistical controls
  → Access sequence, condition tables và input keys
  → Condition record + validity + scale
  → Calculation: rate, base, unit, currency, formula
  → Priority/exclusion và active status
  → Item net value và document total
~~~

Chuỗi này giúp xác định lỗi ở đâu. Không phải mọi lỗi pricing đều sửa bằng cách tạo thêm record.

### 3.2. Kiểm procedure trước khi tìm rate

SAP Learning nêu pricing procedure được xác định từ sales area, document pricing procedure và customer pricing procedure của sold-to party. Procedure chứa các bước và controls như requirements, manual-only, mandatory hoặc statistical. Nguồn: [SAP Learning – Introducing the Condition Technique](https://learning.sap.com/courses/configuring-pricing-in-sap-s-4hana-sales/introducing-the-condition-technique_dce0f313-dee6-470e-8851-3f1773cb5d45).

Khi hai orders cùng material có pricing khác nhau, so sánh:

- Sales organization.
- Distribution channel.
- Division.
- Sold-to và customer pricing procedure liên quan.
- Sales document type và document pricing procedure.
- Actual determined pricing procedure.
- Item category và pricing relevance khi cần.
- Reference document/copy context.

Không chỉ so material và quantity rồi kết luận hệ thống chọn giá ngẫu nhiên.

### 3.3. Condition table quy định key, access sequence quy định cách tìm

Condition records được tạo theo key của condition table. Access sequence xác định thứ tự các accesses; source field cho access có thể là sold-to/ship-to, material/pricing material hoặc các fields khác theo cấu hình. Nguồn: [SAP Learning – Configuring Pricing](https://learning.sap.com/courses/configuring-pricing-in-sap-s-4hana-sales/configuring-pricing_fc4a4de7-9298-4fd0-9fc1-9f7b0269c795).

Ví dụ giả định:

| Access | Key | Record giả định |
|---|---|---|
| 10 | Sales org + channel + customer + material | Giá thỏa thuận 190.000 VND/EA |
| 20 | Sales org + channel + price list + material | Giá theo price list 200.000 VND/EA |
| 30 | Sales org + channel + material | Giá chung 210.000 VND/EA |

Không mặc định hệ thống sẽ lấy mức thấp nhất trong ba record. Phải kiểm access sequence, requirements, exclusivity và các rules liên quan. Một access ưu tiên có thể dừng tìm tiếp khi được cấu hình như vậy.

Cũng không mặc định “có customer” trong tên condition type nghĩa key chắc chắn dùng sold-to. Cần đọc actual access fields.

### 3.4. Requirement là điều kiện chạy, không phải record thiếu

Một step có thể không chạy vì requirement không được đáp ứng. Một access có thể bị bỏ qua dù record có tồn tại. Nếu pricing analysis ghi requirement not fulfilled, tạo thêm record cùng key không giải quyết nguyên nhân đó.

Hồ sơ nên tách các tình trạng:

1. Condition type không thuộc actual procedure.
2. Step là manual-only.
3. Requirement của step/access không đạt.
4. Access chạy nhưng key không tìm được record hợp lệ.
5. Record được tìm nhưng condition bị inactive.
6. Condition active nhưng base/value không như kỳ vọng.

Mỗi tình trạng cần evidence khác nhau.

### 3.5. Configuration type và document type không phải một khái niệm

“Condition type cho phép nhập tay” và “sales document type là standard order” là hai cấp cấu hình khác nhau. Cần kiểm cả condition properties và step trong pricing procedure.

Ví dụ giả định ZMDC là discount manual-only tại step 40. Việc ZMDC có access sequence trong condition-type configuration chưa chứng minh procedure sẽ tìm tự động; manual-only flag của step có thể làm access sequence không được dùng.

Không xóa manual flag hoặc đổi procedure chỉ để một order thử nghiệm tự tìm được rate. Trước hết xác minh thiết kế và policy.

### 3.6. Requirements, formulas và custom fields cần owner giải thích

Pricing có thể được mở rộng bằng fields, requirements và formulas. Những mở rộng này có thể thay đổi dữ liệu truy cập, base hoặc value. Nguồn: [SAP Learning – Identifying Further Options for Pricing Control](https://learning.sap.com/courses/configuring-pricing-in-sap-s-4hana-sales/identifying-further-options-for-pricing-control_c9daec6a-cc34-4955-a39c-ebaef5c053c7).

Nếu condition dùng custom routine, bảng tính rate × base thông thường chỉ là phép kiểm ban đầu. Cần mô tả logic đã được triển khai và output evidence, không tự gán mọi chênh lệch cho rounding.

Trong tài liệu thực hành, ghi UNKNOWN cùng owner nếu chưa có mô tả routine. Không bịa số routine để làm hồ sơ có vẻ đầy đủ.

## 4. Kiểm điều kiện được xác định tự động

### 4.1. Chuẩn bị input snapshot

Trước khi nhấn update pricing hoặc thay master data, lưu dữ liệu của order hiện tại:

~~~text
System/client:
Sales order/item:
Sales area:
Sold-to/ship-to:
Document type:
Pricing procedure:
Material/pricing material:
Sales quantity and sales UoM:
Pricing date at relevant level:
Document currency:
Relevant customer/material pricing attributes:
Reference document:
Current conditions and statuses:
~~~

Input snapshot là cơ sở tái lập. Nếu thay quantity, date và customer cùng lúc, sẽ khó biết biến nào làm rate đổi.

### 4.2. Dùng pricing analysis

SAP Help mô tả pricing analysis theo các cấp procedure, condition type, access và record tìm được. Có thể kiểm vì sao access không chạy, fields dùng cho access và điều hướng tới condition record. Nguồn: [SAP Help – Pricing Analysis](https://help.sap.com/docs/SAP_ERP_SPV/3d9b4e6529de433bac82328613bca800/c3f683533035ff4fe10000000a44176d.html?locale=en-US).

Trên UI được cấp, mở item pricing và chức năng analysis tương ứng. Tên nút và bố cục có thể khác. Không cần giả định mọi Fiori app có đủ cùng chức năng như SAP GUI.

Với mỗi condition cần kiểm, ghi:

| Checkpoint | Evidence cần lưu |
|---|---|
| Có trong procedure? | Actual procedure/step |
| Step/access có chạy? | Analysis message |
| Input keys là gì? | Actual field values |
| Record nào được tìm? | Record reference/key |
| Date/validity? | Pricing date và validity interval |
| Scale nào được chọn? | Scale base và scale line |
| Kết quả active? | Status và reason |
| Giá trị cuối? | Rate/base/value/currency/unit |

### 4.3. Kiểm record bằng đầy đủ key

Một record đúng material nhưng sai sales organization hoặc customer không phải record hợp lệ cho case đang kiểm.

Ví dụ pricing date 15/12/2026, actual access dùng:

~~~text
Sales organization S810
Distribution channel 10
Customer CUST-81
Material MAT-81
~~~

Record của S820 hoặc CUST-82 không giải thích giá cho key trên. Nếu condition table không chứa division, không tự thêm division vào key khi báo lỗi; nếu field có mặt thì phải kiểm đúng giá trị.

Nên chụp cả technical field names khi business labels dễ gây nhầm.

### 4.4. Validity và pricing date

So sánh record với pricing date thực sự dùng cho condition/document item. Đừng lấy ngày người dùng mở order làm ngày xác định giá.

Ví dụ giả định:

| Record | Valid from | Valid to | Rate |
|---|---|---|---:|
| REC-OLD | 01/12/2026 | 14/12/2026 | 200.000/EA |
| REC-NEW | 15/12/2026 | 31/12/2026 | 210.000/EA |

Nếu order vẫn có pricing date 14/12, việc mở order ngày 15/12 không đủ để mong rate 210.000. Nếu muốn kiểm boundary, tạo hai test inputs được kiểm soát hoặc dùng môi trường thử phù hợp; không sửa ngày của chứng từ kinh doanh mà không có căn cứ.

### 4.5. Record hiện tại khác document đã lưu

Master data hiện tại cho biết kết quả có thể được tìm với input hiện tại. Document đang lưu còn cần đọc nguồn, lịch sử thay đổi, copy context và lần repricing.

Không kết luận document sai chỉ vì rate khác record đang xem. Có thể:

- Pricing date khác.
- Record đã đổi sau khi order được định giá.
- Order đã được override thủ công.
- Có scale hoặc unit khác.
- Conditions được copy hoặc giữ lại theo pricing type.
- Actual key dùng record khác.

Cần chứng minh đường đi của rate trong document đang kiểm.

### 4.6. Quản lý condition records theo UI phù hợp

SAP cung cấp app Manage Prices – Sales, App ID F4111, để tìm và quản lý condition records, bao gồm scales và approval khi áp dụng. Nguồn: [SAP Help – Manage Prices – Sales](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/7b24a64d9d0941bda1afa753263d9e39/b2a4b6024aa54e30af5a523ff62f43bc.html).

Trong hệ thống có SAP GUI và quyền tương ứng, các giao dịch display/change condition records có thể được sử dụng theo hướng dẫn tại chỗ. Không xem khả năng mở app là quyền được sửa mọi record.

Khi điều tra, ưu tiên display/readback. Nếu phải sửa master data, ghi đúng key, validity, rate/unit, approval và population có thể chịu ảnh hưởng. Sửa một condition record dùng chung có thể ảnh hưởng nhiều orders tương lai.

SAP Learning nêu change documents là công cụ theo dõi thay đổi condition records. Nguồn: [SAP Learning – Using Condition Records](https://learning.sap.com/courses/configuring-pricing-in-sap-s-4hana-sales/using-condition-records_ef2d603b-232f-4100-90b4-da7b4f75ade2).

### 4.7. Checklist automatic condition

~~~text
[ ] Actual pricing procedure đúng phạm vi
[ ] Condition type/step đúng
[ ] Step không bị manual-only ngoài dự kiến
[ ] Requirements được đọc và giải thích
[ ] Access keys khớp input thực tế
[ ] Record validity phù hợp pricing date
[ ] Record status/release/deletion được kiểm khi áp dụng
[ ] Scale và unit được kiểm
[ ] Origin/copy/manual modification được đọc
[ ] Active/inactive/statistical được đọc
[ ] Rate/base/value được tính độc lập
~~~

Một condition tự động chỉ được coi là kiểm xong khi xác định được cả nguồn và tác động; finding “record exists” mới là một checkpoint.

## 5. Kiểm điều kiện thủ công và manual override

### 5.1. Ba thao tác khác nhau

Phân biệt:

1. Thêm một manual condition mới.
2. Sửa rate/value được phép của một condition đã có.
3. Thay thế kết quả automatic bằng một manual result theo rules của hệ thống.

Chúng có thể có origin, status và hành vi repricing khác nhau. Không chỉ ghi “user sửa giá”.

SAP Help nêu khả năng manual processing có thể bao gồm đổi amount, xóa pricing element hoặc thêm pricing element; mức cho phép và priority giữa manual/automatic phụ thuộc condition type. Nguồn: [SAP Help – Manual Pricing](https://help.sap.com/docs/help/7c970ac43a804ff8a58625379ad0bd4c/23abb853dcfcb44ce10000000a174cb4.html).

### 5.2. Kiểm hai lớp quyền sửa

Lớp kỹ thuật:

- Condition type có cho manual entry không?
- Step có là manual-only không?
- Rate, value, base hoặc quan hệ quantity nào được phép sửa?
- Item/header applicability thế nào?
- Có limit hoặc validation liên quan không?
- User có authorization và document có ở trạng thái được sửa không?

Lớp nghiệp vụ:

- Người yêu cầu có quyền cấp discount/surcharge đó không?
- Lý do là thỏa thuận đặc biệt, price correction hay exception?
- Có approval theo policy không?
- Chỉ áp dụng order này hay cần sửa master data?
- Có hiệu lực trên items nào?

Không dùng “trường không bị khóa” làm bằng chứng phê duyệt chiết khấu.

### 5.3. Manual priority cần đọc theo actual setting

Khi cùng condition type có automatic và manual result, không mặc định chúng sẽ cộng dồn. Có thể manual được ưu tiên, automatic được ưu tiên, manual bị cấm hoặc có cách xử lý khác theo thiết kế.

Pricing Condition Type của SAP có thuộc tính manual entries indicator để điều khiển priority giữa condition entered manually và condition automatically determined. Nguồn: [SAP Help – Pricing Condition Type](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0f69f8fb28ac4bf48d2b57b9637e81fa/e21794bff4bd4d37b4ec65d1a99c743e.html).

Ví dụ giả định:

| Dòng | Rate | Value | Actual status của test |
|---|---:|---:|---|
| ZBAS automatic | 200.000/EA | 2.000.000 | Inactive do manual replacement |
| ZBAS manual | 190.000/EA | 1.900.000 | Active |

Expected base price trong test là 1.900.000, không phải 3.900.000.

Nếu test khác có automatic priority, kết quả có thể ngược lại. Cần lưu reason/status thực tế của cả hai dòng, không chỉ chụp dòng manual.

### 5.4. Condition khác loại có thể cộng, nhưng không chắc được phép cộng

Ví dụ:

- Automatic customer discount ZACD: 10%.
- Manual goodwill discount ZMDC: 5%.

Hai mã khác nhau không có nghĩa chắc chắn đều được áp dụng. Procedure, requirements, exclusion và policy có thể giới hạn việc dùng cùng nhau.

Nếu cả hai được áp dụng, vẫn phải kiểm base:

~~~text
Base price = 1.000.000
ZACD = -10% × 1.000.000 = -100.000
Subtotal = 900.000
ZMDC = -5% × 900.000 = -45.000
Net before other elements = 855.000
~~~

Tổng discount hiệu dụng là 14,5% của giá đầu, không phải 15%.

Nếu ZMDC cũng dùng original base 1.000.000 thì value của nó là -50.000 và net là 850.000. Cùng rates nhưng khác base làm kết quả khác nhau.

### 5.5. Manual rate limit khác tổng giá trị discount

Một limit 5% cho một condition không tự bảo đảm tổng discount của order không quá 5%.

Ví dụ automatic discount 10% cộng manual 5% sau automatic như trên tạo effective discount 14,5%. Cần kiểm chính sách giới hạn áp dụng trên một rate, một dòng, một item hay toàn order.

SAP có các properties thể hiện upper/lower limits của condition rate trong condition records. Ý nghĩa và khả năng thực thi cần đối chiếu với interface/configuration đang dùng. Nguồn: [SAP Help – SalesPricingConditionRecord](https://help.sap.com/docs/SAP_S4HANA_CLOUD/03c04db2a7434731b7fe21dca77440da/c83d6141ad61454694c6e8ebb63279c3.html).

Không tự suy mọi vượt policy đều phát sinh error tiêu chuẩn. Một hệ thống có thể cần workflow hoặc validation đã cấu hình riêng.

### 5.6. Sửa document khác sửa master data

Manual exception cho một order cần được trace ngay trong order đó. Nó không thay thế việc quản lý bảng giá chung.

Cần ghi:

~~~text
Manual action:
Condition type and item/header:
Old rate/base/value:
New rate/base/value:
Reason:
Requested by:
Approved by or approval reference:
Time:
Expected duration/scope:
Expected behavior on repricing:
Readback:
~~~

Nếu mục tiêu là sửa giá niêm yết dùng cho nhiều khách hàng, không xử lý bằng override lặp lại trên từng order mà bỏ qua master-data owner. Ngược lại, một exception duy nhất không đủ căn cứ để hạ giá record dùng chung.

### 5.7. Kiểm sau save

Không dừng ở ảnh trước khi lưu. Đọc lại order đã lưu để xác minh:

- Manual condition còn tồn tại.
- Rate và signed value đúng.
- Dòng automatic cạnh tranh có status đúng.
- Other conditions đã được tính lại đúng base.
- Header total khớp item total.
- Messages, incompletion hoặc approval block được ghi nhận.
- Reference và lý do vẫn có thể truy.

Nếu save không thành công hoặc order còn draft, ghi đúng trạng thái đó. Không báo kết quả “đã áp dụng” chỉ vì đã nhập được vào field.

## 6. Tính độc lập rate, base, unit và sign

### 6.1. Công thức chỉ có giá trị trong phạm vi đã xác định

Với các điều kiện thông thường, phép kiểm có thể viết:

~~~text
Quantity-based value
= Rate × Quantity in condition UoM / Pricing unit

Percentage value
= Relevant monetary base × Percentage / 100
  sau đó áp sign và rounding theo cấu hình

Fixed amount
= Amount theo scope đã xác định
  không tự nhân quantity nếu điều kiện là fixed amount cho item/order
~~~

Nếu condition có formula hoặc một calculation type đặc thù, không ép nó vào các công thức trên. Chúng là công cụ kiểm cho những giả định đơn giản, không thay thế pricing engine.

### 6.2. Condition rate khác giá trên một sales unit

Ví dụ giả định:

- Sales order: 2 BOX.
- Conversion được xác nhận: 1 BOX = 12 EA.
- Condition UoM: EA.
- Rate: 1.800.000 VND/100 EA.
- Không FX, scale hoặc rounding difference.

Tính:

~~~text
2 BOX = 24 EA
Value = 1.800.000 × 24 / 100 = 432.000 VND
Equivalent rate per BOX = 216.000 VND
~~~

Nếu bảng kiểm chỉ ghi 1.800.000/BOX, dữ liệu mô tả đã sai dù màn hình SAP có value đúng.

Khi có conversion, lưu tỷ lệ thực sự dùng trong document/material và context liên quan. Không mặc định mọi material cùng dùng 12 EA/BOX.

### 6.3. Currency của rate khác document currency

Với condition currency khác document currency, kiểm riêng:

1. Rate và currency gốc.
2. Pricing unit/UoM.
3. Quantity hoặc monetary base.
4. Relevant conversion rate/date theo setup.
5. Value sau conversion.
6. Rounding.

Không nhân một discount theo USD vào base VND mà chưa xác định quy đổi.

Ví dụ giả định hoàn toàn:

~~~text
Rate = 8 USD/EA
Quantity = 10 EA
Original value = 80 USD
Exercise conversion = 25.000 VND/USD
Document value = 2.000.000 VND
~~~

Tỷ giá ở ví dụ là dữ kiện toán học, không phải tỷ giá hiện hành hoặc cách xác định tỷ giá mặc định của SAP.

### 6.4. Dấu cộng/trừ phải kiểm ở value

Discount thường giảm giá trị, surcharge thường tăng giá trị; nhưng cách nhập/hiển thị rate và sign controls cần đọc trên actual condition.

Trong bảng tính bài học:

- Discount values ghi số âm.
- Surcharge/freight charged values ghi số dương.
- Rates có thể trình bày là “10% discount” để tránh nhầm thao tác nhập dấu.

Không nhập thêm dấu âm vào field chỉ vì bảng có signed value âm. Đọc UI và configuration; một sign rule có thể đã tự xử lý dấu.

Đối với returns/credit/debit processes, còn cần xem quantity/sign và document context. Không suy kết quả dấu của standard order sang mọi document type.

### 6.5. Base của phần trăm phải nhìn được

Ví dụ cùng surcharge 2%:

| Base được chỉ định | Base | Surcharge |
|---|---:|---:|
| Gross goods value | 4.000.000 | 80.000 |
| Goods sau discount 10% | 3.600.000 | 72.000 |
| Goods sau discount và gồm freight 200.000 | 3.800.000 | 76.000 |

Không nói “2% tính sai” trước khi xác định policy muốn dùng base nào và procedure đang dùng base nào.

Cần phân biệt:

- Base để chọn scale.
- Base để tính condition value.
- Base để phân bổ header condition.
- Subtotal hiển thị.

Chúng có thể cùng số trong một case đơn giản nhưng không phải cùng khái niệm.

### 6.6. Subtotal không phải một khoản phí mới

Bảng giả định:

| Dòng | Value |
|---|---:|
| Base price | 1.000.000 |
| Discount | -100.000 |
| Subtotal after discount | 900.000 |
| Freight | 50.000 |
| Net value | 950.000 |

Không cộng tất cả năm dòng để tìm order value. Subtotal và net value là tổng trung gian/kết quả, đã chứa các thành phần trước.

Trong hồ sơ reconcile, đánh dấu dòng thuộc loại condition tác động, subtotal hay header aggregation.

### 6.7. Fixed amount cần scope

“Phụ phí 50.000” chưa đủ dữ kiện để tính order.

| Thiết kế giả định | Hai items | Tổng phụ phí |
|---|---|---:|
| Fixed 50.000 cho mỗi item | Mỗi item một khoản 50.000 | 100.000 |
| Header amount 50.000 được phân bổ | Hai items chia chung 50.000 | 50.000 |
| Rate 50.000/EA | Item quantities 2 và 3 EA | 250.000 |

Trước khi báo duplicate freight, kiểm phụ phí là per item, per unit hay whole document.

### 6.8. Rounding theo currency và calculation path

Không dùng rounding để giải thích mọi variance. Lần lượt kiểm rate, base, unit, conversion, scale, active status và scope trước.

Ví dụ giả định currency có hai chữ số thập phân:

- Header discount 1,00.
- Ba eligible items có equal distribution basis.
- Phân bổ toán học mỗi item 0,333333...
- Sau rounding, các phần phải được xử lý sao cho reconcile với total theo rules của hệ thống.

Không tự quy định item cuối luôn nhận chênh lệch 0,01. Đọc actual rounding difference và distribution behavior. Nếu tolerance của bài thực hành là 0,01, cần nêu currency và phạm vi; không dùng cùng tolerance cho mọi currency hoặc mọi quantity.

## 7. Chiết khấu, phụ phí, scales và header conditions

### 7.1. Viết policy trước khi viết expected result

Một policy kiểm được phải nói rõ:

~~~text
Condition role:
Automatic or manual:
Eligible customers/materials/items:
Effective dates:
Rate and currency/UoM:
Calculation base:
Scale basis and scale type:
Can combine with other discounts:
Header/item/group scope:
Manual limits/approval:
Rounding:
Expected behavior on quantity/date change and repricing:
~~~

“Khách hàng được giảm 10%” còn thiếu base, thời gian, population và khả năng cộng với campaign. Khi thiếu dữ kiện đó, không tự chọn cách tính thuận tiện nhất.

### 7.2. Discount cộng song song hay liên tiếp

Ví dụ hai discounts 10% và 5%:

~~~text
Parallel, both on 1.000.000:
Discounts = 100.000 + 50.000
Net = 850.000

Sequential, second on 900.000:
Discounts = 100.000 + 45.000
Net = 855.000
~~~

Không quyết định theo thứ tự nhìn thấy hai rate trong email thương mại. Cần chính sách và actual procedure bases.

Nếu procedure được thiết kế sequential nhưng policy yêu cầu parallel, đây là configuration/policy alignment issue. Không sửa rate 5% thành một số khác chỉ để net bằng 850.000 mà che sai base.

### 7.3. Scale có thể dựa trên nhiều đại lượng

SAP Help mô tả pricing scales có thể dựa trên quantity, value, gross/net weight, volume hoặc formula. Scale type xác định cách diễn giải như From-scale hay To-scale. Nguồn: [SAP Help – Pricing Scales](https://help.sap.com/docs/SAP_ERP_SPV/967e1c2a6a8c4183b7e07d28e7574445/42f5b9537cceb44ce10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=6.18.24).

Khi rate không như dự kiến, ghi cả:

- Scale basis.
- Scale base thực tế.
- Unit/currency của scale.
- Thresholds và inclusivity.
- Selected scale line.
- Condition value calculation sau khi chọn line.

Không lấy order quantity trên sales unit để so trực tiếp threshold trên KG khi chưa conversion.

### 7.4. Normal scale và graduated scale khác nhau

Normal scale thường chọn một rate theo mức đạt được và áp rate đó cho toàn quantity thuộc phạm vi. Graduated scale tính các phần theo từng khoảng. SAP có tài liệu riêng mô tả sự khác biệt này. Nguồn: [SAP Help – Pricing with Graduated Scales](https://help.sap.com/docs/SAP_ERP/967e1c2a6a8c4183b7e07d28e7574445/45f5b9537cceb44ce10000000a174cb4.html).

Ví dụ giả định, không dùng chung một configuration cho hai cách:

~~~text
Quantity = 120 EA

Case N — normal scale:
From 1 EA: 100.000/EA
From 100 EA: 90.000/EA
Value = 120 × 90.000 = 10.800.000

Case G — graduated, defined intervals:
First 100 EA: 100.000/EA
Next 20 EA: 90.000/EA
Value = 100 × 100.000 + 20 × 90.000 = 11.800.000
~~~

Không khẳng định mọi edition/release hỗ trợ mọi kết hợp graduated/group condition giống nhau. SAP có thay đổi hỗ trợ graduated scales cho group conditions ở SAP S/4HANA 2025 FPS02; phải đối chiếu release và setup thực tế. Nguồn: [SAP Help – Pricing with Graduated Scales, 2025 FPS02](https://help.sap.com/docs/PRODUCTS/f5d3e1005efd4e86acf9a65abf428082/22d0734ed47541d5a1cc97633948dd3c.html).

Trong bài thực hành cơ bản, chọn một loại đã xác nhận và viết rõ, không chỉ ghi “scale”.

### 7.5. Kiểm boundary của scale

Với From-scale giả định:

| Quantity | Rate |
|---|---:|
| Từ 1 đến dưới 100 EA | 100.000/EA |
| Từ 100 EA | 90.000/EA |

Expected:

| Quantity | Rate dùng | Value |
|---|---:|---:|
| 99 | 100.000 | 9.900.000 |
| 100 | 90.000 | 9.000.000 |
| 101 | 90.000 | 9.090.000 |

Total có thể giảm khi quantity tăng tới threshold trong loại scale này; đó chưa đủ bằng chứng lỗi tính toán. Cần kiểm policy có thực sự muốn normal scale hay graduated scale.

Boundary tests nên giữ nguyên customer, date, material và currency. Nếu đổi cả key cùng quantity, sẽ không xác định được nguyên nhân rate đổi.

### 7.6. Group condition và item scale độc lập khác nhau

Group condition có thể sử dụng quantity/value tích lũy từ nhiều items để xác định scale; population và routine quyết định items nào được gom. Nguồn: [SAP Learning – Applying Special Pricing Functions](https://learning.sap.com/courses/configuring-pricing-in-sap-s-4hana-sales/applying-special-pricing-functions_d3aff5cb-a5ef-4bba-9385-6c0e2ed90e9b).

Ví dụ giả định:

- Hai eligible items, mỗi item 60 EA.
- Cùng group condition và accumulation unit.
- Normal scale: dưới 100 EA là 100.000/EA; từ 100 EA là 90.000/EA.
- Group scale base = 60 + 60 = 120 EA.

Expected group pricing:

~~~text
Item 10 = 60 × 90.000 = 5.400.000
Item 20 = 60 × 90.000 = 5.400.000
Total = 10.800.000
~~~

Nếu mỗi item chọn scale độc lập, mỗi item chỉ có 60 EA và total sẽ là 12.000.000. Sự khác biệt đến từ scale population, không phải rate record sai.

Không cộng các units khác nhau hoặc các item không thuộc group. Không tự gom toàn order chỉ vì condition có chữ “group” trong mô tả.

### 7.7. Header condition không đồng nghĩa header total

Header screen có thể trình bày tổng các condition item. Đây không nhất thiết là một condition được nhập tại header.

Khi thấy discount 300.000 ở header, kiểm:

- Có header-origin condition thực sự không?
- Hay 300.000 là tổng discount từ các items?
- Có item-level distribution tương ứng?
- Có đang tính lại cả header tổng và các item values không?

Nếu bảng reconcile cộng header discount aggregate thêm một lần sau khi đã cộng các item discounts, net sẽ bị giảm trùng.

### 7.8. Absolute header amount: phân bổ hay lặp lại

SAP Help SD mô tả absolute header condition có thể được phân bổ giữa items hoặc được đưa toàn bộ amount vào từng item, tùy control của condition type. Percentage header condition áp dụng tỷ lệ theo các items liên quan. Nguồn: [SAP Help – Distribution Between Header and Items](https://help.sap.com/docs/SAP_ERP_SPV/04ed152d92884a6da49c778a13aecb21/dc8dc95360267214e10000000a174cb4.html?version=6.17.30).

Vì vậy “header discount 100.000” không tự chứng minh order total chỉ giảm 100.000.

Ví dụ hai cases độc lập:

| Case | Basis item 10 | Basis item 20 | Header entry | Item distribution | Total effect |
|---|---:|---:|---:|---|---:|
| H-DIST | 600.000 | 400.000 | -100.000 | -60.000 và -40.000 | -100.000 |
| H-EACH | Không dùng phân bổ tỷ lệ | Không dùng phân bổ tỷ lệ | -100.000 | -100.000 mỗi item | -200.000 |

Đây là dữ kiện configuration giả định. Cần đọc actual condition controls, không chọn case theo mong muốn của người nhập.

### 7.9. Phân bổ theo value không phải theo quantity

Với header amount -140.000 và value bases 800.000/600.000:

~~~text
Total basis = 1.400.000
Item 10 share = 800.000 / 1.400.000 = 4/7
Item 20 share = 600.000 / 1.400.000 = 3/7
Discount 10 = -80.000
Discount 20 = -60.000
~~~

Nếu quantities là 1 EA và 3 EA, không dùng tỷ lệ 1:3 khi policy và configuration đã xác nhận value-based distribution. Muốn phân bổ theo weight/volume hoặc formula khác thì expected result phải dùng đúng basis tương ứng.

### 7.10. Freight/surcharge cần kiểm charge và cost riêng

Một freight condition có thể là khoản thu khách hàng, statistical cost hoặc accrual-related condition theo thiết kế. Không suy vai trò từ text “Freight”.

Khi yêu cầu là “khách phải trả thêm bao nhiêu”, tập trung vào active conditions tác động customer net value. Khi yêu cầu là “chi phí vận chuyển ghi nhận ở đâu”, phải kiểm thêm costing/accrual/FI scope.

Không coi condition statistical là dữ liệu vô dụng. Nó có thể có vai trò báo cáo hoặc kế toán riêng dù không làm thay đổi net value của order.

## 8. Active, inactive, statistical và exclusion

### 8.1. Bốn dòng cùng xuất hiện, bốn ý nghĩa khác nhau

| Dòng giả định | Status | Tác động net trong case |
|---|---|---:|
| Base price active | Active, non-statistical | Cộng base price |
| Discount bị thay thế | Inactive | Không cộng discount đó |
| Estimated cost | Statistical | Không thay đổi customer net |
| Subtotal | Tổng trung gian | Không cộng thêm như condition mới |

SAP Help cho app Manage Billing Documents mô tả indicator cho inactive, statistical và manually changed pricing elements; statistical surcharge/discount không làm thay đổi net value. Nguồn: [SAP Help – Manage Billing Documents](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/d2185b549a8c8e4ce10000000a4450e5.html?locale=en-US&q=Schedule+Sales+Document+Output).

Khi kiểm sales order, dùng các indicators tương ứng trên UI được triển khai; không giả định mọi màn hình có cùng cột hoặc cùng chữ viết tắt.

### 8.2. Record found nhưng inactive không phải record not found

Một analysis có thể cho thấy condition record đã được tìm đúng nhưng dòng bị inactive vì rule tiếp theo.

Cần viết:

> Record X được tìm bằng access Y, nhưng condition không tham gia net value vì inactive reason Z.

Không viết:

> Hệ thống không tìm thấy giá.

Hai chẩn đoán dẫn đến hai cách xử lý khác nhau. Tạo thêm record để chữa inactive do exclusion thường chỉ làm dữ liệu rối hơn.

### 8.3. Condition exclusion không phải luôn chọn rẻ nhất

SAP dùng exclusion groups và exclusion procedures để so sánh hoặc loại các conditions. Rules có thể chọn điều kiện phù hợp nhất hoặc loại một nhóm khi nhóm khác tồn tại; condition bị loại thường được inactivate, không nhất thiết biến mất khỏi màn hình. Nguồn: [SAP Help – Condition Exclusion](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/718dc95360267214e10000000a174cb4.html).

Phải kiểm:

- Các condition types nào thuộc group.
- Group được gán cho procedure nào.
- Selected exclusion method.
- Comparison basis và actual condition values.
- Zero-value treatment nếu có.
- Manual conditions có nằm trong phạm vi rule không.

Không mặc định mọi discount tự động đều cộng với nhau và không mặc định mọi exclusion đều chọn rate phần trăm lớn nhất.

### 8.4. So sánh value khi bases khác nhau

Ví dụ:

| Discount | Rate | Base | Absolute discount |
|---|---:|---:|---:|
| D1 | 10% | 1.000.000 | 100.000 |
| D2 | 12% | 700.000 | 84.000 |

Nếu rule của case là chọn discount amount có lợi hơn cho customer giữa hai dòng này, D1 là 100.000 dù rate thấp hơn.

Không tự dùng ví dụ này để suy mọi exclusion method sẽ xử lý bases khác nhau cùng một cách. Trong hệ thống, kiểm actual comparison logic.

### 8.5. Exclusion indicator và group comparison cần phân biệt

Có thiết kế dùng condition exclusion indicator kết hợp requirement; cũng có thiết kế so sánh các condition types/groups. Không gộp chúng thành một “nút tắt discount”.

Khi root cause nằm ở requirement logic, cần đọc field/indicator và step liên quan. Khi root cause nằm ở exclusion group, cần đọc group membership và assigned procedure.

Nếu thiếu quyền configuration, yêu cầu owner cung cấp evidence cấu hình cần thiết, thay vì xóa condition khỏi order để ép net value.

### 8.6. Zero value không tự chứng minh “miễn phí được chọn”

Một condition có value 0 có thể được xử lý khác trong exclusion tùy setup. Tài liệu SAP nêu zero-value conditions mặc định có thể không được xem xét trong condition exclusion và có control cho trường hợp cần xem xét. Nguồn: [SAP Help – Condition Exclusion, Conditions with Value Zero](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/718dc95360267214e10000000a174cb4.html).

Nếu muốn test “freight miễn phí phải thắng freight 50.000”, phải xác nhận zero treatment. Đừng chỉ so 0 < 50.000 rồi báo pricing engine sai.

### 8.7. Statistical không đồng nghĩa không bao giờ liên quan FI

Trong phạm vi net-value check, statistical condition không được cộng như một customer charge. Tuy nhiên SAP có properties cho accrual-relevant conditions, có thể hiển thị statistical trong document nhưng phục vụ accrual posting. Nguồn: [SAP Help – Item Pricing Elements, Accrual Relevance](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/19d48293097f4a2589433856b034dfa5/36deb0f9d2bd4095a1aa3efb90862c27.html).

Vì vậy kết luận nên là “không tác động net value trong document đang kiểm”, không phải “không có ảnh hưởng kế toán nào”.

### 8.8. Không sửa status bằng giả định

Inactive/statistical có thể là kết quả thiết kế đúng. Trước khi thay flag hoặc config, cần có policy và owner xác nhận expected behavior.

Ví dụ customer được special price đã bao gồm ưu đãi, generic discount bị loại là hợp lý nếu policy cấm cộng thêm. Không bật generic discount chỉ vì người kiểm muốn thấy mọi condition active.

## 9. Ca chính: kiểm từ automatic pricing đến manual discount và header discount

### 9.1. Baseline độc lập

Đây là một tình huống học tập mới, không dùng dữ liệu của ví dụ trước.

~~~text
Sales order label: SO-PRICE-A
Sales organization: S810
Distribution channel: 10
Division: 00
Sold-to: CUST-A81
Document currency: VND
Pricing date: 15/12/2026
Items:
  10 — MAT-A10, 20 EA
  20 — MAT-A20, 10 EA
Execution: NOT RUN
~~~

Giả định:

- Sales area/customer/document context đã xác định procedure ZP-A.
- Các mã Z bên dưới là mã minh họa, không khẳng định đã tồn tại trên SAP.
- Tất cả amounts dùng VND, không currency conversion.
- Pricing UoM là EA, pricing unit là 1 EA.
- Không scales, tax, free goods, rebate settlement, credit memo hoặc cash discount.
- “Gross goods value” nghĩa là base-price value trước các discounts, không phải total gồm VAT.
- Cả hai items eligible cho mọi condition được nêu.
- Không condition exclusion giữa các discounts của ca này.
- Manual entries đã được phê duyệt trong phạm vi bài tập.
- Các conditions tác động net đều active, non-statistical, trừ ZCST được ghi rõ.
- Header discount được phân bổ theo value sau item discounts, không lặp nguyên amount cho mỗi item.
- Surcharge 2% tính trên goods sau mọi discounts, trước freight.
- Freight không được đưa vào base surcharge.
- Không có rounding difference trong số liệu được chọn.

### 9.2. Policy và các condition types minh họa

| Step | Condition | Nguồn/scope | Cách tính |
|---|---|---|---|
| 10 | ZBAS | Automatic, item | Base price theo material |
| 20 | ZACD | Automatic, item | Discount 10% trên ZBAS value |
| 30 | Subtotal A | Subtotal | Goods sau automatic discount |
| 40 | ZMDC | Manual, item | Additional discount 5% trên Subtotal A |
| 50 | Subtotal B | Subtotal | Goods sau item discounts |
| 60 | ZHDC | Manual, header/group distribution | Whole-order discount 210.000, phân bổ theo Subtotal B |
| 70 | Subtotal C | Subtotal | Goods sau toàn bộ discounts |
| 80 | ZSUR | Automatic, item | Surcharge 2% trên Subtotal C |
| 90 | ZFRT | Automatic, item | 10.000 VND/EA |
| 100 | Net value | Kết quả | Subtotal C + ZSUR + ZFRT |
| 110 | ZCST | Statistical, item | Cost thông tin; không tác động net trong ca này |

Các step numbers chỉ giúp đọc mô hình. Khi chạy trên tenant, phải thay bằng actual procedure và đọc actual bases/formulas.

### 9.3. Automatic records cần có trong dữ kiện

| Condition | Key/scope giả định | Rate |
|---|---|---:|
| ZBAS | S810/10/CUST-A81/MAT-A10 | 200.000 VND/EA |
| ZBAS | S810/10/CUST-A81/MAT-A20 | 300.000 VND/EA |
| ZACD | Eligible customer/material scope của cả hai items | 10% discount |
| ZSUR | Eligible scope của cả hai items | 2% surcharge |
| ZFRT | Eligible scope của cả hai items | 10.000 VND/EA |
| ZCST | MAT-A10 | 150.000 VND/EA, statistical |
| ZCST | MAT-A20 | 240.000 VND/EA, statistical |

Giả định các records hợp lệ tại pricing date và được actual accesses tìm đúng. Không tạo record cho ZMDC/ZHDC để mô phỏng phần nhập tay của ca này.

### 9.4. T0 — Chưa nhập manual discounts

Tại T0:

- Chưa có ZMDC.
- Chưa có ZHDC.
- Các automatic conditions được giả định đã tính.
- Subtotal C bằng goods sau automatic discount.

| Thành phần | Item 10 | Item 20 | Tổng |
|---|---:|---:|---:|
| Quantity EA | 20 | 10 | 30 |
| ZBAS value | 4.000.000 | 3.000.000 | 7.000.000 |
| ZACD 10% | -400.000 | -300.000 | -700.000 |
| Goods sau automatic discount | 3.600.000 | 2.700.000 | 6.300.000 |
| ZSUR 2% | 72.000 | 54.000 | 126.000 |
| ZFRT | 200.000 | 100.000 | 300.000 |
| Net T0 | 3.872.000 | 2.854.000 | 6.726.000 |

Tính độc lập:

~~~text
Item 10:
20 × 200.000 = 4.000.000
4.000.000 - 400.000 = 3.600.000
3.600.000 × 2% = 72.000
Net = 3.600.000 + 72.000 + 200.000 = 3.872.000

Item 20:
10 × 300.000 = 3.000.000
3.000.000 - 300.000 = 2.700.000
2.700.000 × 2% = 54.000
Net = 2.700.000 + 54.000 + 100.000 = 2.854.000
~~~

Evidence T0 cần chứng minh các rates đến từ đúng records; bảng expected value một mình chưa xác nhận nguồn.

### 9.5. T1 — Nhập additional manual discount 5% cho từng item

ZMDC dùng Subtotal A:

~~~text
Item 10: 3.600.000 × 5% = 180.000 discount
Item 20: 2.700.000 × 5% = 135.000 discount
Total manual item discount = 315.000
~~~

Sau nhập ZMDC nhưng chưa có ZHDC:

| Thành phần | Item 10 | Item 20 | Tổng |
|---|---:|---:|---:|
| Goods sau automatic discount | 3.600.000 | 2.700.000 | 6.300.000 |
| ZMDC 5% | -180.000 | -135.000 | -315.000 |
| Goods sau item discounts | 3.420.000 | 2.565.000 | 5.985.000 |
| ZSUR 2% | 68.400 | 51.300 | 119.700 |
| ZFRT | 200.000 | 100.000 | 300.000 |
| Net T1 | 3.688.400 | 2.716.300 | 6.404.700 |

T1 giảm so với T0:

~~~text
6.726.000 - 6.404.700 = 321.300
= 315.000 manual item discount
+ 6.300 reduction of surcharge base × 2%
~~~

Nếu người kiểm chỉ mong order giảm 315.000, họ đã bỏ qua sự thay đổi của ZSUR.

### 9.6. T2 — Nhập whole-order header discount 210.000

Distribution basis:

~~~text
Item 10 basis = 3.420.000
Item 20 basis = 2.565.000
Total basis = 5.985.000

Item 10 share = 3.420.000 / 5.985.000 = 4/7
Item 20 share = 2.565.000 / 5.985.000 = 3/7

Item 10 ZHDC = -210.000 × 4/7 = -120.000
Item 20 ZHDC = -210.000 × 3/7 = -90.000
~~~

Không dùng quantity ratio 20:10, vì policy của ca là value-based. Không đưa -210.000 vào từng item vì điều kiện đã được xác định là phân bổ một amount chung.

### 9.7. T2 — Bảng điều kiện cuối

| Thành phần | Item 10 | Item 20 | Tổng |
|---|---:|---:|---:|
| ZBAS | 4.000.000 | 3.000.000 | 7.000.000 |
| ZACD | -400.000 | -300.000 | -700.000 |
| ZMDC | -180.000 | -135.000 | -315.000 |
| Subtotal B | 3.420.000 | 2.565.000 | 5.985.000 |
| ZHDC distributed | -120.000 | -90.000 | -210.000 |
| Subtotal C | 3.300.000 | 2.475.000 | 5.775.000 |
| ZSUR 2% | 66.000 | 49.500 | 115.500 |
| ZFRT | 200.000 | 100.000 | 300.000 |
| Net T2 | 3.566.000 | 2.624.500 | 6.190.500 |
| ZCST statistical | 3.000.000 | 2.400.000 | 5.400.000 |

ZCST không cộng hoặc trừ vào customer net value của ca này. Subtotal B, Subtotal C và Net là tổng trung gian/kết quả, không cộng lại với components.

### 9.8. Phép kiểm tổng

~~~text
Gross goods                         7.000.000
Automatic discount                  -700.000
Manual item discount                -315.000
Manual header discount              -210.000
Goods after all discounts          5.775.000
Surcharge                            115.500
Freight                              300.000
Net value                          6.190.500
~~~

Đối chiếu items:

~~~text
3.566.000 + 2.624.500 = 6.190.500
~~~

Đối chiếu total discount:

~~~text
700.000 + 315.000 + 210.000 = 1.225.000
7.000.000 - 1.225.000 = 5.775.000
~~~

Đối chiếu surcharge:

~~~text
5.775.000 × 2% = 115.500
66.000 + 49.500 = 115.500
~~~

### 9.9. So sánh T0, T1 và T2

| Mốc | Manual item discount | Header discount | Surcharge | Net |
|---|---:|---:|---:|---:|
| T0 | 0 | 0 | 126.000 | 6.726.000 |
| T1 | 315.000 | 0 | 119.700 | 6.404.700 |
| T2 | 315.000 | 210.000 | 115.500 | 6.190.500 |

T2 so với T1:

~~~text
6.404.700 - 6.190.500 = 214.200
= 210.000 header discount + 4.200 surcharge reduction
~~~

T2 so với T0:

~~~text
6.726.000 - 6.190.500 = 535.500
= 315.000 + 210.000 + (126.000 - 115.500)
~~~

Trong bài nộp, giải thích biến động theo components. Không chỉ ghi “net giảm vì thêm discount”.

### 9.10. Evidence cần có khi thực thi

| Nhánh | Evidence |
|---|---|
| Automatic | Analysis và record/key/validity cho ZBAS/ZACD/ZSUR/ZFRT |
| Manual item | Origin/change, 5%, base đúng, approval/reason |
| Header | Header entry 210.000, distribution basis và item shares |
| Active/statistical | Status từng dòng; ZCST statistical |
| Reconciliation | Item values, subtotals, header net |
| Persistence | Order đã save, mở lại và đọc được cùng kết quả |
| Scope | Không tax/FX/scales theo baseline đã xác nhận |

Nếu tenant không có đúng condition types, dùng equivalent setup được trainer/owner xác nhận và ghi mapping giữa mã ví dụ với mã thật. Nếu logic không tương đương, không dùng expected numbers này như chuẩn bắt buộc.

### 9.11. Nhận diện lỗi cố ý: manual discount lấy sai base

Giả sử ZMDC 5% bị tính trên ZBAS thay vì Subtotal A:

~~~text
Wrong manual discount:
Item 10 = 4.000.000 × 5% = 200.000
Item 20 = 3.000.000 × 5% = 150.000
Total = 350.000, nhiều hơn expected 35.000
~~~

Giữ các giả định khác, header distribution vẫn là 120.000/90.000 vì bases của hai items vẫn có tỷ lệ 4:3.

~~~text
Wrong goods after discounts:
Item 10 = 4.000.000 - 400.000 - 200.000 - 120.000 = 3.280.000
Item 20 = 3.000.000 - 300.000 - 150.000 - 90.000 = 2.460.000

Wrong surcharge = 2% × 5.740.000 = 114.800
Wrong net = 5.740.000 + 114.800 + 300.000 = 6.154.800
Variance = 6.154.800 - 6.190.500 = -35.700
~~~

Variance không chỉ là -35.000 vì surcharge giảm thêm 700. Root cause là base của ZMDC, không phải ZSUR rate.

### 9.12. Nhận diện lỗi cố ý: header amount bị lặp

Giả sử người cấu hình/người dùng thực tế chọn behavior lặp -210.000 cho mỗi item, trái policy của ca:

~~~text
Total header effect = -420.000, expected -210.000
Wrong goods = 5.985.000 - 420.000 = 5.565.000
Wrong surcharge = 111.300
Wrong net = 5.565.000 + 111.300 + 300.000 = 5.976.300
Variance = -214.200
~~~

Cần kiểm header/group distribution controls. Không sửa header entry thành 105.000 để hai items tình cờ tạo đúng total 210.000; khi số items đổi, cách chữa đó không còn đúng policy.

### 9.13. Nhận diện lỗi cố ý: cộng statistical cost

Nếu cộng ZCST 5.400.000 thêm vào net T2:

~~~text
6.190.500 + 5.400.000 = 11.590.500
~~~

Đây là lỗi reconcile vì statistical cost không phải customer charge trong baseline. Nếu report xuất dữ liệu trộn condition values và subtotals, người kiểm phải phân loại trước khi SUM.

### 9.14. Kết luận practice cho ca chính

> Theo baseline giả định, net value sau automatic discount 10%, manual item discount 5%, header discount phân bổ 210.000, surcharge 2% trên goods sau discounts và freight 10.000/EA là 6.190.500 VND. Item 10 là 3.566.000; item 20 là 2.624.500. Kết quả này chưa phải actual SAP execution; cần analysis, status và saved-document readback để xác nhận trên tenant.

Không viết “SAP tính đúng” chỉ từ bảng expected results. Cần so expected với actual và giải thích mọi variance.

## 10. Ca độc lập: record được tìm nhưng discount bị loại trừ

### 10.1. Dữ kiện

~~~text
Order label: SO-EXCL-B
Quantity: 50 EA
Base price: 100.000 VND/EA
Gross goods: 5.000.000 VND
Discount D-CUST: 6% trên gross goods
Discount D-CAMP: 8% trên gross goods
Freight: 100.000 VND fixed cho item
Tax/FX/scales: Không có
Execution: NOT RUN
~~~

Giả định configuration của ca:

- D-CUST và D-CAMP cùng nằm trong một exclusion rule.
- Rule chọn một discount có lợi hơn theo actual discount amount.
- Hai discounts không được cộng dồn.
- Freight nằm ngoài comparison và vẫn active.
- Không manual discount khác.

### 10.2. Expected condition statuses

| Condition | Value trước exclusion | Status expected | Value tác động net |
|---|---:|---|---:|
| Base | 5.000.000 | Active | 5.000.000 |
| D-CUST 6% | -300.000 | Inactive do rule của ca | 0 |
| D-CAMP 8% | -400.000 | Active | -400.000 |
| Freight | 100.000 | Active | 100.000 |

~~~text
Expected net = 5.000.000 - 400.000 + 100.000 = 4.700.000
~~~

D-CUST có thể vẫn xuất hiện và pricing analysis vẫn tìm thấy record. Điều đó không mâu thuẫn với expected net 4.700.000.

### 10.3. Các kết luận cần tránh

Sai:

> Hai records đều hợp lệ nên phải áp cả hai.

Sai:

> Discount 6% inactive nên cần tạo lại record.

Sai:

> Chỉ cần xóa dòng 6% để hệ thống đúng.

Hợp lý:

> Cả hai discount candidates được tìm. Exclusion rule trong baseline chọn D-CAMP -400.000 và inactivate D-CUST -300.000. Net dùng một discount và freight là 4.700.000.

### 10.4. Nếu actual net là 4.400.000

~~~text
5.000.000 - 300.000 - 400.000 + 100.000 = 4.400.000
~~~

Đây là dấu hiệu cả hai discounts đang tác động theo dữ kiện đơn giản. Cần kiểm actual procedure, assigned exclusion rule, membership và status; chưa được khẳng định lỗi nằm trong record rate.

Nếu actual rule cho phép cộng hai discounts thì configuration có thể đang hoạt động theo thiết kế khác. Trước khi sửa, xác nhận policy của tình huống kinh doanh thật.

## 11. Kiểm lại sau quantity, date change và repricing

### 11.1. Vì sao cần kiểm lại

Một kết quả đúng ở lần nhập đầu không chứng minh mọi thay đổi sau đó đều giữ đúng logic. Quantity có thể đổi scale, date có thể đổi record, thay reference có thể thay nguồn/copy behavior.

Trước repricing, ghi rõ mục tiêu:

- Cập nhật scale?
- Xác định lại automatic records?
- Giữ manual exception?
- Copy nguyên pricing?
- Xác định lại freight hoặc tax?
- Chỉ kiểm thử trong môi trường được giao?

Không dùng update pricing như thao tác thử ngẫu nhiên rồi quên ghi trạng thái ban đầu.

### 11.2. Pricing type quyết định phạm vi cập nhật

SAP mô tả các pricing types, ví dụ B thực hiện pricing mới và C copy manual pricing elements rồi xác định lại phần còn lại. Khi tạo billing, pricing type được điều khiển bởi copying control liên quan. Nguồn: [SAP Help – Pricing, Pricing Types](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/25de5f7eadc94d688aa3ce34de0cd09b/e86fb6535fe6b74ce10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=2025.002).

Không chọn code chỉ theo chữ cái được nhớ từ dự án khác. Đọc mô tả tại UI/configuration và xác nhận custom behavior. Cần kiểm scope item/header và manual conditions thực tế được giữ hoặc xác định lại như thế nào.

### 11.3. Test date change độc lập

Dữ kiện giả định SO-REPRICE-C:

- Quantity 10 EA.
- Pricing date ban đầu 14/12/2026.
- Automatic base price cũ 220.000 VND/EA.
- Automatic base price mới từ 15/12/2026 là 240.000 VND/EA.
- Automatic discount 5% trên base-price value.
- Manual fixed item discount 50.000 VND.
- Automatic freight fixed 30.000 VND cho item.
- Không tax/FX/scales/exclusion.
- Manual discount không thay base của một surcharge khác vì ca này không có surcharge.
- Execution NOT RUN.

Tại date cũ:

~~~text
Base = 10 × 220.000 = 2.200.000
Automatic discount = -110.000
Manual fixed discount = -50.000
Freight = +30.000
Net = 2.070.000
~~~

### 11.4. Nhánh giữ manual và redetermine automatic

Giả định test được giao dùng behavior tương đương copy manual condition rồi xác định lại automatic conditions, với pricing date mới 15/12/2026.

~~~text
Base = 10 × 240.000 = 2.400.000
Automatic discount = -120.000
Manual fixed discount retained = -50.000
Freight = +30.000
Expected net = 2.260.000
~~~

Cần xác minh actual record mới, manual origin và retained amount. Không chỉ nhìn net 2.260.000 rồi kết luận mọi conditions giữ đúng.

### 11.5. Nhánh full new pricing không nhập lại manual

Giả định một nhánh test độc lập dùng full new pricing; manual discount 50.000 không được giữ và người dùng không nhập lại.

~~~text
Base = 2.400.000
Automatic discount = -120.000
Manual fixed discount = 0
Freight = +30.000
Expected net = 2.310.000
~~~

Chênh lệch giữa hai nhánh là 50.000. Khi actual order mất discount sau repricing, phải kiểm pricing type và history trước khi nói condition record discount bị xóa.

Đây là expected behavior của hai nhánh được định nghĩa trong bài. Actual tenant có routines hoặc constraints cần được kiểm thêm.

### 11.6. Chỉ đổi master data chưa đủ để kết luận order đã đổi

Lập rõ các mốc:

| Mốc | Evidence |
|---|---|
| Tạo/sửa record | Key, validity, rate, approval/change history |
| Order trước update | Stored conditions và pricing date |
| Chọn action | Pricing type, scope và user |
| Order sau update | Actual source/status/rate/base/value |
| Save/readback | Saved document và các messages |

Không báo “đã cập nhật đơn” chỉ vì record mới đã được lưu. Cũng không báo “record không có tác dụng” nếu order chưa thực hiện action cần thiết theo quy trình.

### 11.7. Quantity change phải kiểm cả fixed và variable components

Với condition quantity-based, expected value thay theo quantity; với fixed item/header amount, amount không tự tăng theo cùng tỷ lệ.

Ví dụ độc lập:

~~~text
Old quantity 10 EA
Base 100.000/EA
Freight 5.000/EA
Manual fixed item discount 50.000
Old net = 1.000.000 + 50.000 - 50.000 = 1.000.000

New quantity 20 EA, no scale change:
Base = 2.000.000
Freight = 100.000
Manual fixed discount retained = 50.000
New net = 2.050.000
~~~

Net không bằng old net × 2 vì discount là fixed amount. Trước khi test, xác nhận manual amount có được giữ và quantity change có kích hoạt repricing nào.

### 11.8. Order và billing có thể khác pricing

Khi tạo billing, không mặc định conditions được copy nguyên từ sales order. SAP cho phép các pricing types khác nhau như copy pricing, new pricing hoặc giữ manual và xác định lại phần còn lại. Nguồn: [SAP Help – Pricing in Billing Documents](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/e86fb6535fe6b74ce10000000a174cb4.html?advAll=Returns+and+CBAR+Process+).

Nếu phạm vi là kiểm đến billing:

- Nối đúng order/item và billing/item.
- Kiểm billed quantity và relevant pricing date.
- Đọc copying control/pricing type.
- Đọc conditions actual của billing.
- Reconcile differences theo quantity, rate, base, tax, freight, manual retention hoặc rounding.

Không sửa order để ép một invoice đã có kết quả khác mà chưa kiểm document status và quy trình correction phù hợp.

### 11.9. Sales order net value không phải FI posting evidence

Sales order pricing là dữ liệu đầu nguồn của quá trình bán. Khi cần kiểm accounting, phải đi tiếp tới relevant billing/accounting documents và actual account determination.

Bài này chỉ kết luận các thành phần giá có tác động net value đúng hay không. Không dùng một dòng active trong order để khẳng định doanh thu hoặc khoản phải thu đã được ghi sổ.

## 12. Chẩn đoán sai lệch theo evidence

### 12.1. Không có base price

Không bắt đầu bằng manual price để làm order hết lỗi. Xác định:

1. Item có pricing relevance phù hợp không?
2. Actual procedure có base-price condition cần dùng không?
3. Requirement có chạy không?
4. Step có bị manual-only không?
5. Access key có đủ fields không?
6. Record có hợp lệ tại pricing date không?
7. Record/status/release/deletion có làm record không được dùng không?
8. Có copy hoặc enhancement làm thay input không?

Pricing information/analysis của SAP giúp xem condition types đã được dùng, được tìm hoặc không được tìm. Nguồn: [SAP Help – Pricing Information and Analysis](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/4dd8cb7b1c484b4b93af84d00f60fdb8/918dc95360267214e10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=2025.001).

Nếu business cho phép manual fallback, vẫn phải ghi lý do, approval và trạng thái source issue. Manual fallback không chứng minh automatic determination đã được sửa.

### 12.2. Rate đúng nhưng value sai

Ưu tiên kiểm:

- Condition base.
- Calculation type.
- Pricing unit.
- Condition UoM và conversion.
- Quantity.
- Currency conversion.
- Formula.
- Rounding.

Ví dụ rate 20.000/100 EA, quantity 500 EA thì value là 100.000, không phải 10.000.000. Một rate đúng về số nhưng sai pricing unit là dữ liệu sai về ý nghĩa.

### 12.3. Discount không làm net giảm

Kiểm:

- Condition có inactive không?
- Có statistical không?
- Value bằng 0 vì base bằng 0 không?
- Manual entry có bị automatic priority thay thế không?
- Exclusion có đang chọn condition khác không?
- Người kiểm có nhìn header aggregate thay vì item condition không?
- Net value đang được đọc ở thời điểm/document nào?

Không xóa và nhập lại nhiều lần trước khi đọc reason. Việc tạo nhiều dòng cùng type có thể làm khó trace.

### 12.4. Discount giảm nhiều hơn dự kiến

Kiểm:

- Hai discounts có cùng active ngoài policy không?
- Header amount có lặp cho mỗi item không?
- Có cộng header aggregate lần nữa trong bảng tính không?
- Rate là percent hay amount?
- Fixed amount có bị hiểu thành per unit không?
- Currency/UoM/pricing unit có sai không?
- Base có bao gồm cả freight hoặc phần không eligible không?
- Surcharge phụ thuộc base sau discount có giảm theo không?

Trong SO-PRICE-A, header discount 210.000 làm net giảm 214.200 vì surcharge giảm 4.200. Sự giảm thêm này đúng với baseline; không phải duplicate discount.

### 12.5. Surcharge/freight cao bất thường

Phân biệt:

- Rate nhập sai.
- Pricing unit sai.
- Quantity/UoM conversion sai.
- Weight/volume master data sai.
- Scale base hoặc threshold sai.
- Header amount lặp.
- Có nhiều active surcharge types được phép hoặc không được phép cộng.
- Freight charge bị nhầm với freight cost/statistical amount.

Nếu freight dựa trên weight, evidence cần bao gồm relevant weight và UoM. Không chỉ chụp order quantity.

### 12.6. Manual condition mất sau update

Kiểm:

1. Người dùng thực hiện action gì?
2. Pricing type nào và scope nào?
3. Dòng trước update là manual entry, manual change hay copy?
4. Procedure mới/cũ có khác không?
5. Document/item context có đổi không?
6. Có routine hoặc validation nào không?
7. Order đã save hay chỉ đang ở edit state?

Không tự khôi phục manual rate nếu policy đã hết hiệu lực hoặc repricing có chủ đích loại bỏ exception. Xác nhận expected business behavior trước.

### 12.7. Saved order khác bảng giá hiện tại

Tạo hai cột evidence:

| Stored document | Current master data |
|---|---|
| Pricing date tại lần kiểm | Validity hiện hành |
| Rate/base/value đang lưu | Rate/scales hiện có |
| Manual/copy indicators | Record source/key |
| Change history nếu có | Record change history |
| Last pricing action | Approval/status của record |

Sau đó mới quyết định có cần repricing hoặc correction. Không tự động “đồng bộ về giá mới” trên mọi order đã cam kết với khách hàng.

### 12.8. Bảng owner và điểm xử lý

| Root cause được chứng minh | Owner thường cần tham gia | Expected next evidence |
|---|---|---|
| Key/rate/validity của record sai | Pricing master-data owner | Record đúng và change/approval reference |
| Actual document context sai | Sales order owner/master-data owner | Input đúng, approved correction |
| Procedure/access/requirement sai thiết kế | SD pricing configuration owner | Configuration decision và test |
| Formula/custom field sai | Functional owner + development owner | Logic và controlled test output |
| Manual exception thiếu căn cứ | Sales approver/order owner | Approval hoặc bỏ exception theo quy trình |
| Header/group distribution sai | Pricing configuration owner | Scope/basis và item distribution đúng |
| Repricing/copy behavior không phù hợp | SD pricing/billing owner | Pricing type decision và actual result |
| Chỉ bảng reconcile cộng sai | Người phân tích | Bảng phân loại lại active/statistical/subtotals |

Các vai trò là gợi ý trách nhiệm, không thay thế phân quyền của doanh nghiệp. Một case có thể cần nhiều owner khi dữ liệu nguồn và configuration cùng sai.

## 13. Trình tự thực hành có thể lặp lại

### 13.1. Bước 1 — Xác nhận môi trường và phạm vi

Ghi đúng system/client, document type và quyền được giao. Chọn một case độc lập; không thay đổi chứng từ production chỉ để thực hành.

Xác định mục tiêu kiểm:

- Read-only diagnosis.
- Manual exception được giao.
- Master-data correction được giao.
- Configuration test trong môi trường thử.
- Repricing comparison.

Nếu chỉ được giao diagnosis, hoàn thành trace và đề xuất owner/action; không cần mutation để tạo bằng chứng.

### 13.2. Bước 2 — Đọc policy và actual context

Viết policy thành các dòng kiểm được theo phần 7.1. Nếu thiếu base, scope hoặc khả năng cộng discounts, ghi thiếu thông tin và tìm xác nhận từ owner được chỉ định.

Đồng thời đọc actual order context. Không sửa record vì policy nói CUST-A trong khi order thực tế là CUST-B mà chưa kiểm input.

### 13.3. Bước 3 — Chụp baseline conditions

Thu thập tại item và header:

- Condition type, step/counter.
- Origin và manual change indicators.
- Rate/currency/UoM/pricing unit.
- Base và signed value.
- Active/inactive reason.
- Statistical indicator.
- Relevant subtotals.
- Net value.
- Messages và save state.

Đặt evidence IDs như E01, E02 trong bài nộp; không cần đổi tên hoặc tạo file trên hệ thống để thực hiện cách đánh số này.

### 13.4. Bước 4 — Truy automatic sources

Dùng analysis và condition-record display để nối actual values đến actual keys. Lưu access không chạy hoặc không tìm thấy nếu nó giải thích fallback.

Không chỉ lưu record được mong đợi. Nếu system dùng record khác, phải lưu cả record thực sự đã dùng và lý do record mong đợi không được dùng.

### 13.5. Bước 5 — Tính expected độc lập

Dùng đúng assumptions đã xác nhận:

~~~text
Normalize quantity/UoM
→ Calculate base price value
→ Apply active discounts using each relevant base
→ Allocate eligible header amount using actual basis
→ Calculate surcharge/freight
→ Exclude inactive/statistical/subtotal duplication
→ Reconcile item net to header net
~~~

Nếu actual có formula, nêu rõ phần bảng tính đã kiểm được và phần cần formula output. Không đánh dấu toàn bộ PASS chỉ vì tổng cuối bằng nhau.

### 13.6. Bước 6 — Thực hiện một thay đổi được giao

Ví dụ khi test manual discount:

- Giữ nguyên quantity/date/customer/currency.
- Thêm hoặc sửa đúng condition được cho phép.
- Ghi old/new values và reason.
- Đọc các dòng phụ thuộc base.
- Ghi messages/approval.
- Save và mở lại nếu scope cho phép.

Nếu không lưu do đang làm simulation, ghi SIMULATION/NOT SAVED. Không mô tả như đã cập nhật business document.

### 13.7. Bước 7 — Thử boundary liên quan

Không cần chạy mọi tổ hợp có thể. Chọn các boundary có khả năng chứng minh logic đang kiểm:

| Logic | Boundary hữu ích |
|---|---|
| Validity | Trước ngày bắt đầu, tại ngày bắt đầu, ngày cuối, sau ngày cuối |
| Quantity scale | Ngay dưới, đúng, ngay trên threshold |
| Manual limit | Trong limit, đúng limit, vượt limit theo test scope |
| Header distribution | Một item; nhiều eligible items; item không eligible nếu rule có |
| Exclusion | Một candidate; hai candidates; zero nếu policy cần |
| Repricing | Giữ manual; full new pricing theo behavior được giao |
| UoM | Sales UoM khác condition UoM với conversion đã biết |

Test vượt limit là để quan sát control trong môi trường test, không phải tìm cách lách approval. Nếu authorization hoặc setup không cho phép chạy, ghi BLOCKED và evidence thay vì thay condition type để bỏ control.

### 13.8. Bước 8 — Readback và kết luận

Mở lại đúng saved order/item sau action. So sánh từng relevant line, không chỉ net total.

Mỗi variance cần có:

~~~text
Expected:
Actual:
Signed difference:
Affected condition/item:
Evidence:
Proven cause or remaining hypothesis:
Owner:
Next action:
Retest criterion:
~~~

Nếu mới có giả thuyết, dùng từ “cần kiểm” thay vì khẳng định root cause. Nếu đã có analysis chứng minh requirement không chạy, ghi chính xác event đó.

### 13.9. Acceptance matrix

| Kiểm tra | Điều kiện đạt | Trạng thái trong tài liệu |
|---|---|---|
| Automatic source | Actual key/record/validity nối đúng document | NOT RUN |
| Manual entry | Được phép, đúng scope, reason/approval có evidence | NOT RUN |
| Manual priority | Active result đúng thiết kế; dòng bị thay thế có reason | NOT RUN |
| Percentage base | Base/value đúng policy và procedure | NOT RUN |
| Quantity/unit | Pricing unit và conversion đúng | NOT RUN |
| Scales | Selected line và population đúng | NOT RUN |
| Header distribution | Item shares reconcile với intended total effect | NOT RUN |
| Exclusion | Candidates/statuses đúng rule | NOT RUN |
| Statistical | Không cộng sai vào customer net | NOT RUN |
| Repricing | Actual retained/redetermined components đúng test branch | NOT RUN |
| Save/readback | Saved result khớp actual test result | NOT RUN |
| Header/item totals | Tổng các item và relevant header values khớp | NOT RUN |

Expected result không thay thế execution evidence. Nếu chỉ làm trên dữ liệu giả định, nộp phân tích và kế hoạch kiểm chứng.

### 13.10. Tiêu chí so sánh

Không đặt một tolerance tiền tệ chung cho mọi trường.

- Document identity, key, currency và status phải đúng đối tượng.
- Quantity/UoM phải đúng basis; không chấp nhận “gần đúng” do bỏ conversion.
- Rates phải đúng định dạng và scale line đã xác nhận.
- Monetary rounding theo currency và actual calculation rules.
- Header allocation phải reconcile với intended total.
- Main case SO-PRICE-A không có rounding difference; mọi amount expected là số VND nguyên.
- Source khác nhưng net tình cờ bằng nhau vẫn là variance về nguồn.

Một check về amount PASS không làm check về source hoặc authorization tự động PASS.

## 14. Bài tập tự thực hành

Làm phần đề trước khi đọc phần tự đối chiếu. Mỗi bài là một case độc lập, không cộng số liệu giữa các bài.

### 14.1. Bài 1 — Pricing unit và discount liên tiếp

Dữ kiện SO-P1:

- Quantity 75 EA.
- Base rate 2.400.000 VND/100 EA.
- Automatic discount 8% trên base-price value.
- Manual discount 5% trên goods sau automatic discount.
- Surcharge 3% trên goods sau cả hai discounts.
- Freight 1.500 VND/EA.
- Tất cả conditions active/non-statistical.
- Không tax, FX, scale, header condition hoặc exclusion.

Yêu cầu:

1. Tính base-price value.
2. Tính hai discounts.
3. Tính surcharge và freight.
4. Tính net value.
5. Giải thích vì sao tổng discount rate không đơn giản là 13%.
6. Nêu hai lỗi có thể làm rate đúng nhưng value sai.

### 14.2. Bài 2 — Sales UoM khác condition UoM

Dữ kiện SO-P2:

- Quantity 3 BOX.
- Conversion đã xác nhận: 1 BOX = 8 EA.
- Base rate 125.000 VND/5 EA.
- Discount 10% trên base-price value.
- Freight fixed 30.000 VND cho cả item.
- Không scale, FX, tax hoặc conditions khác.

Yêu cầu:

1. Tính quantity trên condition UoM.
2. Tính base, discount và net.
3. Nếu freight bị tính 30.000 cho mỗi EA thì sai lệch net là bao nhiêu?
4. Liệt kê fields phải lưu để người khác tái lập phép tính.

### 14.3. Bài 3 — Header amount theo value

Dữ kiện SO-P3:

- Goods basis sau item discounts: item 10 là 900.000; item 20 là 600.000 VND.
- Một header discount 150.000 được phân bổ theo các value bases trên.
- Surcharge 2% trên goods sau header discount.
- Freight fixed 40.000 cho mỗi item.
- Không tax, scale, FX, exclusion hoặc rounding difference.

Yêu cầu:

1. Phân bổ header discount.
2. Tính surcharge từng item.
3. Tính item net và order net.
4. Nếu header discount bị lặp 150.000 mỗi item, order net sẽ là bao nhiêu?
5. Giải thích vì sao không chữa bằng cách nhập header amount bằng một nửa khi policy yêu cầu whole-order amount.

### 14.4. Bài 4 — Found, inactive và statistical

Dữ kiện SO-P4:

- Gross goods 2.400.000 VND.
- Discount D5: 5% trên gross.
- Discount D7: 7% trên gross.
- Rule của bài chỉ chọn một discount có lợi hơn theo absolute amount.
- D5 được tìm nhưng inactive; D7 active.
- Freight active 60.000.
- Cost statistical 1.500.000.
- Không conditions khác.

Yêu cầu:

1. Tính net value.
2. Tính kết quả sai nếu cộng cả hai discounts.
3. Có cần tạo lại D5 record vì inactive không?
4. Cost statistical có được cộng vào customer net không?
5. Viết kết luận phân biệt record finding với net effect.

### 14.5. Bài 5 — Group scale

Dữ kiện SO-P5:

- Item 10: 40 EA; item 20: 70 EA.
- Cả hai eligible cho cùng group condition.
- Accumulation unit EA; group routine của bài gom hai items.
- Normal From-scale: dưới 100 EA là 80.000/EA; từ 100 EA là 75.000/EA.
- Cùng rate schedule cho cả hai items.
- Không discounts, freight, tax, FX hoặc rounding.

Yêu cầu:

1. Tính group scale base và selected rate.
2. Tính item values và total.
3. Tính total nếu scale được chọn riêng cho từng item.
4. Giải thích evidence nào phân biệt hai behaviors.
5. Có được dùng phép tính graduated scale cho dữ kiện này không?

### 14.6. Bài 6 — Repricing và manual retention

Dữ kiện SO-P6:

- Quantity 10 EA.
- Old automatic price 170.000 VND/EA.
- New automatic price 180.000 VND/EA, hợp lệ tại pricing date mới.
- Automatic discount 10% trên base-price value.
- Manual fixed discount 40.000 VND.
- Automatic freight fixed 20.000 VND cho item.
- Policy của case yêu cầu giữ manual exception khi cập nhật automatic price.
- Không tax, FX, scale hoặc exclusion.
- Chưa thực hiện update.

Yêu cầu:

1. Tính old net.
2. Tính expected net khi giữ manual và redetermine automatic.
3. Tính net nếu full new pricing không giữ manual và không nhập lại.
4. Chọn behavior phù hợp policy, không chỉ nêu chữ cái pricing type.
5. Nêu evidence sau update và trạng thái execution hiện tại.

## 15. Tự đối chiếu bài tập

### 15.1. Đáp án bài 1

~~~text
Base = 2.400.000 × 75 / 100 = 1.800.000

Automatic discount = 1.800.000 × 8% = 144.000
Goods after automatic = 1.656.000

Manual discount = 1.656.000 × 5% = 82.800
Goods after both = 1.573.200

Surcharge = 1.573.200 × 3% = 47.196
Freight = 75 × 1.500 = 112.500

Net = 1.573.200 + 47.196 + 112.500 = 1.732.896 VND
~~~

Total discount = 226.800, bằng 12,6% của base 1.800.000. Cách tính là sequential, nên không dùng 13% trên original base.

Các lỗi có thể gồm bỏ pricing unit 100, dùng sai base cho manual discount hoặc dùng sales quantity chưa đổi UoM. Bài này đã cùng EA nên không phát sinh conversion.

### 15.2. Đáp án bài 2

~~~text
Condition quantity = 3 × 8 = 24 EA
Base = 125.000 × 24 / 5 = 600.000
Discount = -60.000
Freight = +30.000
Net = 570.000 VND
~~~

Nếu freight bị tính 30.000/EA:

~~~text
Wrong freight = 24 × 30.000 = 720.000
Wrong net = 600.000 - 60.000 + 720.000 = 1.260.000
Variance = 1.260.000 - 570.000 = +690.000
~~~

Fields cần lưu: sales quantity/UoM, conversion, condition quantity/UoM, pricing unit, rate/currency, calculation type, base, signed values, status và freight scope.

### 15.3. Đáp án bài 3

~~~text
Total basis = 900.000 + 600.000 = 1.500.000
Item 10 share = 60%; discount = 90.000
Item 20 share = 40%; discount = 60.000

Item 10 goods = 810.000
Item 20 goods = 540.000
Surcharge 10 = 16.200
Surcharge 20 = 10.800

Net 10 = 810.000 + 16.200 + 40.000 = 866.200
Net 20 = 540.000 + 10.800 + 40.000 = 590.800
Order net = 1.457.000 VND
~~~

Nếu -150.000 lặp cho mỗi item:

~~~text
Goods total = 1.500.000 - 300.000 = 1.200.000
Surcharge = 24.000
Freight = 80.000
Wrong order net = 1.304.000
Variance = -153.000
~~~

Không nhập header amount bằng một nửa để che sai distribution behavior. Khi số items, eligibility hoặc basis đổi, cách nhập đó không còn thể hiện whole-order policy. Cần sửa đúng thiết kế/scope hoặc chọn đúng condition được triển khai.

### 15.4. Đáp án bài 4

~~~text
D5 candidate = -120.000, inactive
D7 active = -168.000
Net = 2.400.000 - 168.000 + 60.000 = 2.292.000
~~~

Nếu cộng cả hai discounts:

~~~text
Wrong net = 2.400.000 - 120.000 - 168.000 + 60.000
          = 2.172.000
Variance = -120.000
~~~

Không cần tạo lại D5 chỉ vì inactive; dữ kiện cho biết record đã được tìm và bị rule loại. Cost statistical 1.500.000 không được cộng vào customer net của ca.

Kết luận:

> D5 và D7 đều là candidates được tìm. Rule chọn D7 và inactivate D5; chỉ D7 làm giảm net. Freight active được cộng, cost statistical chỉ là thông tin trong phạm vi bài. Expected net 2.292.000 VND.

### 15.5. Đáp án bài 5

~~~text
Group scale base = 40 + 70 = 110 EA
Selected normal-scale rate = 75.000/EA

Item 10 = 40 × 75.000 = 3.000.000
Item 20 = 70 × 75.000 = 5.250.000
Total = 8.250.000 VND
~~~

Nếu chọn scale riêng:

~~~text
Item 10 = 40 × 80.000 = 3.200.000
Item 20 = 70 × 80.000 = 5.600.000
Total = 8.800.000
Difference = 550.000
~~~

Evidence cần có group setting/routine, eligible population, accumulation unit, actual scale base và selected scale line. Rate bằng 75.000 trên cả hai items chưa tự chứng minh toàn bộ group logic đúng nếu không có input evidence.

Không dùng graduated calculation vì đề đã chỉ rõ normal From-scale.

### 15.6. Đáp án bài 6

Old net:

~~~text
Base = 10 × 170.000 = 1.700.000
Automatic discount = -170.000
Manual discount = -40.000
Freight = +20.000
Old net = 1.510.000
~~~

Giữ manual và redetermine automatic:

~~~text
Base = 1.800.000
Automatic discount = -180.000
Manual discount retained = -40.000
Freight = +20.000
Expected net = 1.600.000
~~~

Full new pricing không giữ manual:

~~~text
1.800.000 - 180.000 + 20.000 = 1.640.000
~~~

Policy yêu cầu giữ manual exception, nên behavior phù hợp là giữ manual pricing element và xác định lại automatic components. Nếu dùng code C theo standard meaning trên hệ thống được giao, vẫn phải kiểm mô tả, scope và actual result.

Evidence sau update gồm selected pricing type/action, pricing date mới, new record/key, manual condition còn đúng amount/origin, bases/values, totals, messages và saved readback. Execution trước update là NOT RUN.

## 16. Mẫu báo cáo kiểm tra pricing

~~~text
Document:
System/client:
Order/item:
Sales area/customer/material:
Pricing date:
Currency/UoM:
Actual pricing procedure:
Scope of review:

Policy:
- Base price source:
- Automatic discounts:
- Manual exceptions:
- Surcharge/freight:
- Header/group behavior:
- Combination/exclusion rules:
- Rounding and special formulas:

Evidence:
- E01 Document context:
- E02 Pricing conditions:
- E03 Analysis/access keys:
- E04 Condition records/scales:
- E05 Manual reason/approval:
- E06 Status/exclusion/statistical:
- E07 Repricing action if used:
- E08 Save/readback:

Reconciliation:
- Base:
- Active discounts:
- Header allocation:
- Surcharge/freight:
- Statistical and inactive rows excluded from net:
- Item totals:
- Header total:
- Expected/actual/variance:

Conclusion:
- Source correctness:
- Calculation correctness:
- Manual authorization/scope:
- Status and combination correctness:
- Remaining issue:
- Owner and next action:
- Execution: NOT RUN / SIMULATION / RUN WITH EVIDENCE
~~~

Một kết luận đủ dùng cần nêu cả nguồn và tác động. Ví dụ:

> Item 10 dùng base-price record đúng key và validity; automatic discount 10% active. Manual discount 5% có reason/approval và tính trên subtotal sau automatic discount. Header amount được phân bổ đúng basis, surcharge dùng goods sau discounts, freight theo quantity. Net expected/actual khớp và saved readback đã có evidence.

Chỉ sử dụng câu kết luận trên sau khi các evidence thực tế đã được thu thập. Trong các ca giả định của bài, kết quả là expected calculations và kế hoạch kiểm chứng.

Kiểm pricing kết thúc khi người khác có thể lần từ document context tới record hoặc manual action, từ rate/base/unit tới signed value, rồi từ các active components tới item/header net. Một tổng bằng nhau là cần thiết, nhưng chưa thay thế việc kiểm đúng nguồn, đúng scope và đúng rules.
