# Kiểm thử đơn bán thường, giao thẳng hoặc các biến thể phù hợp phạm vi triển khai

## 1. Mục tiêu kiểm thử

Kiểm thử đơn bán không kết thúc ở việc lưu được một sales order. Kết quả cần chứng minh đúng cách đáp ứng nhu cầu khách hàng, đúng nguồn hàng, đúng số lượng được giao/lập hóa đơn và đúng tác động đến tồn kho, phải thu, phải trả và chi phí trong phạm vi được giao.

Một order có thể dùng cùng loại chứng từ header nhưng có các items xử lý khác nhau. Một item bán từ kho cần logistics và goods issue của doanh nghiệp. Một item giao thẳng có thể sinh nhu cầu mua, nhà cung cấp giao cho khách và doanh nghiệp lập hóa đơn theo điều kiện của biến thể đã triển khai.

SAP mô tả third-party order processing là doanh nghiệp chuyển yêu cầu tới nhà cung cấp, thay vì tự giao sản phẩm; sales order có thể sinh purchase requisition để chuyển thành purchase order. Tài liệu phân biệt các scope items có/không shipping notification và các biến thể khác. Nguồn: [SAP Help – Third-Party Order Processing](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/6f66b65334e6b54ce10000000a174cb4.html?locale=en-US).

### 1.1. Kết quả cần đạt

Người học cần có thể:

- Xác định các process variants thực sự nằm trong phạm vi triển khai.
- Chuẩn bị master data và configuration evidence cho từng nhánh.
- Kiểm document type, item category và schedule line category.
- Truy sales order tới logistics hoặc procurement tương ứng.
- Phân biệt order quantity, confirmed quantity, giao thực, receipt/invoice quantity và billed quantity.
- Kiểm partial processing, phần còn mở và thay đổi sau khi đã có chứng từ sau.
- Đối chiếu giá bán với billing và giá mua với AP/cost.
- Xác minh actual postings thay vì suy từ status hoặc thông báo thành công.
- Kiểm lỗi, retries và việc không tạo trùng economic effect.
- Viết kết luận PASS/FAIL/BLOCKED/NOT RUN có bằng chứng.

### 1.2. Phạm vi sản phẩm và cách dùng thuật ngữ

Bài tập trung vào SAP SD/SAP S/4HANA Sales kết hợp MM Procurement và FI theo process được triển khai. Không dùng behavior của SAP Business ByDesign, SAP Business One, SAP CRM/APO/SPM hoặc một ngành đặc thù làm quy tắc chung cho tất cả tenants.

Trong bài:

- **Bán từ kho**: doanh nghiệp giao hàng từ stock của mình trong baseline sell-from-stock.
- **Giao thẳng**: nhà cung cấp giao trực tiếp tới ship-to của khách trong baseline third-party direct delivery.
- **Mua theo đơn rồi tự giao**: hàng được mua riêng cho yêu cầu bán nhưng về plant/stock được quản lý của doanh nghiệp, sau đó doanh nghiệp giao khách.
- **Biến thể**: một nhánh có controls và event sequence xác định, không chỉ khác tên order.

“Giao trực tiếp” trong giao tiếp nghiệp vụ đôi khi chỉ nghĩa giao tới khách không qua đại lý. Cần xác định physical route và accounting/document route, không suy third-party process từ cách gọi đó.

### 1.3. Trạng thái thực hành

Không có PRACTICE_CONTEXT trong lượt giao bài này. Các company codes, customer/supplier/material IDs và số liệu dưới đây là tình huống giả định độc lập, tự chứa. Không dùng dữ liệu của bài khác.

Chưa chạy SAP. Mọi document labels như SO-S1, PO-T1 hoặc INV-T1A chỉ là nhãn bài tập; không phải số chứng từ thật. Expected values được tính từ assumptions và phải so với actual evidence khi thực thi.

Không tạo screenshots, logs hoặc FI document numbers giả để hoàn thành báo cáo.

### 1.4. Chọn chiều sâu theo scope

Nếu dự án chỉ triển khai bán từ kho, cần kiểm đầy đủ nhánh đó và ghi third-party N/A kèm căn cứ scope. Nếu có giao thẳng, cần test đúng biến thể đã bật. Không tạo configuration hoặc master data cho tất cả scope items chỉ vì bài có nhắc tới.

Scope matrix cần ghi:

~~~text
Product/edition/release:
System/client:
Activated scope:
Sales channels/integration:
Standard sell-from-stock: IN SCOPE / N/A
Third-party without shipping notification: IN SCOPE / N/A
Third-party with shipping notification: IN SCOPE / N/A
Order-specific procurement to own plant: IN SCOPE / N/A
Other variants:
Evidence for each scope decision:
Responsible owner:
~~~

N/A là một kết luận có căn cứ. Nó không được dùng để bỏ qua một nhánh dự án đã cam kết nhưng chưa có dữ liệu hoặc quyền để chạy; trường hợp đó là BLOCKED/NOT RUN.

## 2. Phân biệt các luồng trước khi lập test case

### 2.1. Bản đồ luồng điển hình

| Nhánh | Physical route trong baseline | Nhánh chứng từ cần kiểm | Event tạo billing eligibility |
|---|---|---|---|
| Sell from stock | Kho doanh nghiệp → khách | SO → outbound delivery → PGI → billing → FI | Delivery/PGI theo cấu hình của nhánh |
| Third-party không shipping notification | Supplier → khách | SO → PR → PO → supplier invoice → customer billing | Supplier invoice receipt theo baseline đã xác nhận |
| Third-party có shipping notification | Supplier → khách | SO → PR → PO → notification/statistical GR → billing; supplier invoice riêng | Quantity/event theo configuration của nhánh |
| Order-specific procurement về doanh nghiệp | Supplier → plant/stock được quản lý → khách | SO → PR/PO → GR → outbound delivery/PGI → billing | Theo delivery/billing controls của nhánh |
| Other variants | Phải mô tả cụ thể | Actual process design | Actual billing relevance/copying control |

Đây là bảng phân loại phục vụ kiểm thử. Không dùng nó để thay thế actual configuration hoặc quy trình đặc thù.

### 2.2. Thiếu tồn không tự biến item thành giao thẳng

Một standard stock item thiếu ATP có thể:

- Chờ bổ sung.
- Được xác nhận một phần.
- Được hẹn ngày khác.
- Được sourcing theo chức năng đã cấu hình.
- Được xử lý bằng một biến thể được phê duyệt.

Không mặc định thiếu stock sẽ tự tạo third-party PR hoặc được phép đổi item category bằng tay. Cần actual design và alternatives được cấu hình.

Nếu đổi từ tự giao sang supplier direct delivery, cần kiểm cả procurement, ship-to address, billing trigger, cost và các downstream documents đã tồn tại.

### 2.3. Mua riêng cho đơn chưa chắc là giao thẳng

SAP mô tả Sales of Non-Stock Item with Order-Specific Procurement (BDN) có purchase requisition/purchase order, goods receipt vào customer/special stock, rồi delivery và customer invoice. Nguồn: [SAP Help – Sales of Non-Stock Item with Order-Specific Procurement, Purpose](https://help.sap.com/doc/d06b05c7c33205efd512a45d1c3193d5/2608/en-US/BDN_S4CLD2608_BPD_EN_OM.pdf#page=4).

Vì vậy có PR/PO theo sales order chưa đủ xác định hàng không vào doanh nghiệp. Kiểm địa chỉ giao của PO, stock indicator/account assignment, actual GR và outbound process.

Bài chỉ lấy BDN làm nhánh so sánh phạm vi; không áp bản địa hóa Oman hoặc sample organizational data trong tài liệu vào tenant của người học.

### 2.4. Shipping notification không đồng nghĩa own-stock receipt

Trong third-party direct delivery, một notification hoặc statistical/pseudo GR có thể dùng để ghi nhận/kiểm chứng supplier đã giao khách, trong khi own inventory quantity không tăng.

SAP Learning nêu third-party direct delivery không tác động inventory management stock của doanh nghiệp; có thể dùng một pseudo goods receipt để xác nhận delivery tới khách theo cấu hình. Nguồn: [SAP Learning – Posting the Goods Receipt for a Third-Party Purchase Order](https://learning.sap.com/courses/configuring-cross-application-processes-in-sap-s-4hana-sales-and-procurement/posting-the-goods-receipt-for-a-third-party-purchase-order_ec4064d4-44c3-4d20-b994-09e649c874ea).

Không kết luận mọi GR đều làm tăng stock tại warehouse. Cũng không kết luận mọi third-party variant đều không có material document. Phải đọc loại event và actual effects.

### 2.5. Supplier delivery, customer acceptance và supplier invoice khác nhau

| Evidence | Điều nó chứng minh trong phạm vi |
|---|---|
| Supplier confirmation | Cam kết/response của supplier theo nội dung |
| Shipping notification | Thông tin hàng đã/đang được gửi theo message |
| Customer receipt/POD | Khách xác nhận nhận theo dữ liệu được cung cấp |
| Statistical GR | Event được hệ thống ghi theo variant/setup |
| Supplier invoice | Nghĩa vụ thanh toán/quantity được supplier lập và doanh nghiệp xử lý |
| Customer billing | Amount/quantity doanh nghiệp lập hóa đơn khách |

Một supplier invoice không tự chứng minh mọi chi tiết giao hàng đúng. Một shipping notification không phải bằng chứng supplier đã được trả tiền. Test phải kiểm đúng lớp mà requirement hỏi.

### 2.6. Cùng order type, khác item flow

Một standard order type có thể chứa item bán từ kho hoặc third-party tùy determination. SAP kiểm soát sales documents bằng document type, item category và schedule line category; chúng ảnh hưởng checks, delivery/billing relevance và subsequent processes. Nguồn: [SAP Help – How Sales Documents are Controlled](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/c264b65334e6b54ce10000000a174cb4.html?locale=en-US).

Không ghi expected result chỉ là “order type OR”. Phải kiểm actual item/schedule behavior.

## 3. Chuẩn bị scope, master data và điều kiện chạy

### 3.1. Environment sheet

~~~text
Test ID and objective:
Product/edition/release:
System/client:
Business configuration content version if relevant:
Company code/sales area:
Plant/storage location/warehouse:
Purchasing organization/group:
Test customer and partner functions:
Test supplier:
Material and units:
Process variant:
Apps/interfaces:
Tester roles:
Posting dates and open periods:
Currency/tax assumptions:
Expected reset or cleanup approach:
~~~

Nếu tài liệu SAP của một release khác với tenant, dùng nó để hiểu khái niệm; actual test steps phải theo scope/configuration phù hợp.

SAP Best Practices lưu ý trong 3-system landscape, software và business configuration có thể được áp dụng độc lập và cần quản lý đồng bộ nội dung trước testing. Nguồn: [SAP Help – Third-Party with Shipping Notification, Prerequisites](https://help.sap.com/docs/s4hana-cloud-best-practices/sales-processing-using-third-party-with-shipping-notification-bd3-bg/prerequisites).

### 3.2. Customer và partner roles

Kiểm:

- Sold-to.
- Ship-to và actual delivery address.
- Bill-to.
- Payer.
- Sales-area data.
- Payment terms/currency.
- Credit account/segment nếu check nằm trong scope.
- Blocks và completeness.

Trong giao thẳng, ship-to address truyền sang procurement là điểm kiểm trọng yếu. PO gửi supplier nhưng delivery address có thể là khách, không phải supplier address hoặc plant mặc định.

Không nhập địa chỉ người nhận vào free text rồi mặc định supplier process sẽ dùng nó. Đọc actual PO delivery-address fields/output.

### 3.3. Material data

| Nhóm dữ liệu | Vai trò kiểm |
|---|---|
| Sales views/item category group | Hỗ trợ determination của item flow |
| Base/sales/purchasing UoM | Giữ quantity và conversion nhất quán |
| Plant/MRP data | Hỗ trợ schedule/procurement logic |
| Availability settings | Standard stock confirmation theo actual setup |
| Purchasing data/source | Supplier determination và PO |
| Valuation/accounting | Tác động stock/cost theo nhánh |
| Batch/serial/special stock | Chỉ kiểm khi actual process yêu cầu |

Không sao chép material của stock sale sang third-party rồi chỉ đổi description. Expected item determination cần dựa trên dữ liệu thực và configuration.

### 3.4. Supplier và procurement data

Cho nhánh third-party:

- Supplier được phép và không có blocks liên quan.
- Purchasing organization/plant đúng.
- Source/purchasing info/contract data theo scope.
- Purchase price, currency, UoM và pricing unit.
- Lead time/confirmation requirements.
- Account assignment và sales-order item linkage.
- GR/IR indicators phù hợp.
- Approval/release/output controls.

SAP mô tả purchasing item category Third-party dùng cho hàng giao trực tiếp cho bên thứ ba; account assignment và invoice receipt là thành phần quan trọng của nhánh đó. Nguồn: [SAP Learning – Using Document Types in Purchasing](https://learning.sap.com/courses/cross-functional-customizing-in-sap-s-4hana-materials-management/using-document-types-in-purchasing).

Không nhập PO stock item thông thường rồi điền customer address để coi như đã kiểm third-party integration. Cần đúng item/category/account assignment behavior.

### 3.5. Pricing, tax và currency

Phải có expected values theo từng nhánh:

~~~text
Customer sales price:
Automatic/manual discounts/surcharges:
Pricing unit and UoM:
Tax basis/rate in test:
Document/local currencies:
FX basis if any:
Supplier purchase price:
Freight or additional cost:
Rounding:
Expected customer net/total:
Expected supplier liability:
~~~

Các ca chính dưới đây giả định tax/discount/FX/freight bằng 0 để tập trung quantity/document flow. Đây là giả định học tập, không phải cấu hình thuế hoặc chính sách kế toán thực tế.

Không dùng giá mua làm customer billing rate chỉ vì invoice receipt quantity là billing basis. Quantity source và pricing source là hai câu hỏi khác nhau.

### 3.6. Roles và approval gates

| Vai trò | Nhánh thường tham gia |
|---|---|
| Sales representative | Sales order, partner/pricing/requested dates |
| Credit controller | Credit hold/release nếu áp dụng |
| Purchaser | PR/source/PO và changes |
| Purchasing approver | PO approval khi rule yêu cầu |
| Warehouse/shipping | Delivery, picking, PGI hoặc authorized statistical event |
| AP accountant | Supplier invoice và liability |
| Billing clerk | Customer billing eligibility/quantity |
| FI/CO owner | Account assignment/posting reconciliation |
| Integration owner | Messages/retries/correlation |

Không dùng user có mọi quyền làm bằng chứng separation of duties. Khi quyền không đủ, ghi BLOCKED với action/owner; không thay process type để bỏ approval.

### 3.7. Stock baseline

Bán từ kho cần chụp:

- Physical/book quantity.
- Stock type và availability.
- Plant/storage location.
- Batch/serial/special stock khi có.
- Existing reservations/confirmed demands.
- Valuation basis và expected unit cost trong test.

Third-party direct delivery cần biết own-stock baseline để chứng minh không bị tăng/giảm do chính nhánh đó. Không kiểm chỉ một màn hình stock total nếu cùng material có transactions khác ngoài test.

Tốt nhất dùng material/document scope riêng hoặc cô lập data theo kế hoạch được duyệt.

### 3.8. Test references và tránh trùng

Mỗi request nên có business test reference rõ ràng. Lưu actual document keys ngay khi tạo:

~~~text
Business test reference:
Sales order/item/schedule line:
PR/item:
PO/item:
Supplier notification/reference:
Goods movement key if applicable:
Supplier invoice/company/fiscal year:
Customer billing/item:
Accounting document/company/fiscal year:
Payment/clearing references if in scope:
Message/correlation IDs:
~~~

Không mặc định customer reference text tự chặn duplicate sales orders. Actual duplicate-control behavior phải được xác minh theo interface/application.

Không tái chạy creation toàn bộ chain khi chỉ một output/message bị lỗi.

## 4. Kiểm determination của đơn bán

### 4.1. Header không đủ để xác định luồng

Sau khi nhập order, đọc actual item category và schedule line category trước khi tạo downstream documents.

Expected behavior cần nêu:

| Check | Stock baseline | Third-party direct baseline |
|---|---|---|
| Item/schedule | Relevance cho own outbound process | Relevance cho procurement/direct route |
| Procurement follow-on | Không sinh third-party PR do chính item trong case | Sinh PR theo relevant schedule lines |
| Own delivery | Có trong stock flow | Không có cho direct third-party item của baseline |
| Own-stock quantity | Giảm khi actual PGI | Không đổi do direct supplier shipment |
| Billing reference/basis | Delivery-related theo case | Order-related/event quantity theo selected variant |

Không dùng thiếu outbound delivery để báo third-party failure; trong direct baseline đó có thể là behavior đúng.

### 4.2. Không đóng đinh một mã item category cho mọi hệ thống

Tài liệu truyền thống có thể dùng TAS. SAP Best Practices Public Edition mới có ví dụ CB1 cho third-party có shipping notification và CB2 cho nhánh không notification. Nguồn: [SAP Help – Create Third-Party Sales Order, BD3](https://help.sap.com/docs/SAP_S4HANA_CLOUD_BEST_PRACTICES/d4c6bfd613582d5e3af38521219cbbc8/a207209d651b4f0cbba6aa3e10a33d29.html?locale=en-US&state=PRODUCTION&version=2608), [SAP Help – Create Sales Order, BDK](https://help.sap.com/docs/s4hana-cloud-best-practices/sales-processing-using-third-party-without-shipping-notification-bdk-pl/create-sales-order?locale=en-US&state=PRODUCTION&version=2608).

Các mã chỉ là điểm tham chiếu có phạm vi. Trong test, ghi mã actual và controls được owner xác nhận. Không đổi category sang TAS/CB1/CB2 chỉ vì thấy mã đó trong bài.

### 4.3. Schedule lines và quantity/date

Một item có thể có nhiều schedule lines. Kiểm:

- Requested quantity/date.
- Confirmed quantity/date nếu process có confirmation.
- Relevant schedule categories.
- Procurement reference cho từng schedule line khi áp dụng.
- Delivery relevance.
- Remaining quantity.

Không dùng một confirmed date ở header để kết luận mọi items được supplier xác nhận đúng ngày.

### 4.4. Item change phải theo status

Nếu order đã sinh PR/PO hoặc delivery, không giả định thay quantity/date ở SO sẽ sửa tất cả downstream data.

Cần test:

1. Before-state của source và related documents.
2. Status cho phép thay đổi.
3. Actual fields đã truyền.
4. Messages/approval/output mới nếu có.
5. Remaining open/committed quantities.
6. Supplier/customer communication theo scope.

Nếu configuration cho phép manual alternate item category, chỉ đổi khi approved design cho phép và downstream status được xử lý đúng. Không biến một active stock item thành giao thẳng sau PGI bằng một thao tác đổi category.

### 4.5. App và UI phù hợp

Manage Sales Orders F1873 là worklist có navigation tới chi tiết/process flow; Manage Sales Orders – Version 2 F3893 cho phép tạo/đổi/xem single orders trong app theo khả năng được cung cấp. Nguồn: [SAP Help – Manage Sales Orders](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/ce158e56ba281e5ee10000000a4450e5.html), [SAP Help – Manage Sales Orders – Version 2](https://help.sap.com/docs/SAP_S4HANA_CLOUD/ee9ee0ca4c3942068ea584d2f929b5b1/ae4138d6a804446faa0a249f3a7e18d8.html?locale=en-US&state=PRODUCTION&version=2608.00).

Nếu tính năng cần kiểm không có trên app đang dùng, dùng related app được cấp hoặc ghi blocker; không kết luận process không hỗ trợ chỉ từ thiếu một field trên UI.

Khi dùng VA01/VA02/VA03 hoặc các app khác, ghi actual navigation trong test record, không biến đường dẫn ví dụ thành điều kiện bắt buộc của mọi tenant.

## 5. Nguyên tắc bằng chứng và số kiểm soát

### 5.1. Trace theo item và quan hệ, không theo số tiền giống nhau

Hai invoices cùng amount chưa chắc thuộc cùng order. Một PO có thể có nhiều items, một sales item có nhiều procurement/billing events.

Mỗi quan hệ cần source reference:

~~~text
SO item/schedule → PR item
PR item → PO item
PO item → supplier invoice item
Relevant billing source → billing item
Billing → FI document
Delivery/PGI → material/FI documents when applicable
~~~

Process flow là điểm vào, không phải lý do bỏ qua PO history hoặc FI line items khi cần đối chiếu.

### 5.2. Không cộng requested, confirmed, delivered và billed quantity

Chúng là các measurements của cùng process ở các bước khác nhau.

Ví dụ:

~~~text
Order 30 EA
Confirmed 30 EA
Delivered 18 EA
Billed 18 EA
~~~

Không phải tổng99 EA. Expected remaining to deliver là12 EA trong baseline đơn giản; billing open quantity phụ thuộc actual eligibility và billed portions.

### 5.3. Cumulative và delta

Trong partial test, luôn ghi:

| Event | Quantity của event | Cumulative eligible | Previously billed | Newly billable |
|---|---:|---:|---:|---:|
| Lần đầu | Q1 | Q1 | 0 | Q1 |
| Lần hai | Q2 | Q1+Q2 | Q1 | Q2 |

Không lập hóa đơn lại Q1+Q2 ở lần hai nếu Q1 đã billed và rule là cumulative eligible less already billed.

Khi có cancellation/credit memo, phải đọc actual signed quantities/status; không dùng phép trừ đơn giản mà bỏ reversal history.

### 5.4. Giữ riêng các trạng thái

Một case cần phân biệt:

- Document created.
- Document approved/released.
- Output generated/sent.
- Goods/process event posted.
- Billing eligible.
- Billing created.
- Billing posted to accounting.
- AR/AP open.
- Payment/clearing completed nếu trong scope.

“Đơn đã lưu” không nghĩa “supplier đã nhận PO”. “Invoice đã tạo” không tự chứng minh FI posting success.

### 5.5. Kết quả cần có bằng chứng hiện tại

Sau mỗi mutation quan trọng, đọc lại đúng saved document. Nếu thao tác timeout, kiểm actual state trước retry.

Nếu chỉ phân tích tài liệu hoặc simulation:

~~~text
Execution = NOT RUN hoặc SIMULATION
Expected result = đã tính/đã mô tả
Actual result = chưa có evidence
~~~

Không đánh dấu PASS cho logistics/accounting bằng một bảng expected.

### 5.6. Phạm vi kế toán

Các accounting models trong bài là control models đơn giản, không quy định account numbers hay mọi timing của SAP.

Khi thực thi, đọc actual journal entries:

- Company code/document/year.
- Amount/currency.
- Debit/credit.
- Account/partner.
- Sales-order/PO/delivery/billing references.
- Cost object/profitability assignment nếu cần.
- Reversal/correction.
- Open/cleared state.

Không dùng sales margin statistical condition làm bằng chứng duy nhất cho actual cost posting.

## 6. Ca S1: đơn bán thường từ kho, giao hai đợt

### 6.1. Baseline độc lập

~~~text
Test label: S1-STOCK
Company code label: L980
Plant label: P980
Storage location label: S001
Customer: CUST-S1
Material: MAT-S1
Base/sales UoM: EA
Opening stock: 50 EA
Exercise unit cost: 100.000 VND/EA
Sales order label: SO-S1
Ordered quantity: 30 EA
Sales price: 160.000 VND/EA
Currency: VND
Execution: NOT RUN
~~~

Giả định:

- Stock50 EA đều unrestricted/available cho test.
- Không existing demands, negative stock, batches, serials hoặc conversion.
- Credit và các gates ngoài mục tiêu đã đủ điều kiện.
- Không tax/discount/FX/freight.
- Unit cost giữ100.000 xuyên suốt test, không price differences.
- Item dùng own outbound delivery và delivery-related billing phù hợp.
- Hai đợt giao18 EA và12 EA.
- Mỗi đợt được billed một lần sau relevant PGI.
- Không thu tiền trong phạm vi test.
- Không có receipts/issues khác của MAT-S1.

Không tự tạo opening stock bằng posting không có căn cứ. Trainer/owner phải chuẩn bị baseline hoặc cấp quy trình test data hợp lệ.

### 6.2. Expected process chain

~~~text
SO-S1 / item10 / 30 EA
  ├─ DEL-S1A / 18 EA
  │    ├─ PGI-S1A / 18 EA
  │    └─ BILL-S1A / 18 EA → FI-AR-S1A
  └─ DEL-S1B / 12 EA
       ├─ PGI-S1B / 12 EA
       └─ BILL-S1B / 12 EA → FI-AR-S1B
~~~

PGI labels là events/material-document references cần thay bằng actual keys khi thực thi. Không coi PGI là một sales invoice.

SAP Learning mô tả sell-from-stock theo các bước order, delivery, goods issue và billing; PGI ghi nhận lượng hàng xuất và cost, billing tạo revenue/receivables postings trong process. Nguồn: [SAP Learning – Understanding the Sell from Stock Process](https://learning.sap.com/courses/implementing-sap-s-4hana-cloud-public-edition-sales-fundamental-business-processes/understanding-the-sell-from-stock-process_f487b5b8-429f-4f14-bacf-39d063789bad).

### 6.3. S1-01 — Tạo và đọc lại order

Nhập đúng customer/material/30 EA và dữ liệu tổ chức được giao. Kiểm:

- Actual partners và ship-to.
- Actual item/schedule categories.
- Pricing160.000/EA, pricing unit1 EA.
- Net order value4.800.000.
- Requested/confirmed quantities and dates.
- Incompletion và relevant blocks.
- Saved SO key.
- Không sinh third-party PR do item này trong baseline.

~~~text
Order net = 30 × 160.000 = 4.800.000 VND
~~~

Sales order không tự làm stock giảm từ50 xuống20. Nó cũng không phải actual FI revenue posting. SAP Learning phân biệt sales order với shipping/billing postings trong SD/FI integration. Nguồn: [SAP Learning – Understanding Sales and Distribution Integration](https://learning.sap.com/courses/configuring-additional-settings-in-financial-accounting-in-sap-s-4hana/understanding-sales-and-distribution-integration).

### 6.4. S1-02 — Delivery đợt đầu18 EA

Tạo delivery đúng source item với18 EA theo test plan. Không đổi original order30 thành18 chỉ để giao một phần.

Kiểm:

- Reference SO-S1/item10.
- Delivery quantity18.
- Plant/storage location/shipping data.
- Picking requirement/status theo actual setup.
- Remaining order quantity12 trong baseline.
- Không có second delivery trùng cho cùng intended portion.
- Delivery status trước PGI.

Nếu app đề xuất30, người dùng phải điều chỉnh hợp lệ theo test case. Lưu actual messages và constraints về partial delivery; không override complete-delivery requirement nếu chưa được cấu hình cho case.

### 6.5. S1-03 — Picking và PGI đầu

Xác nhận picking đúng18 EA theo process warehouse được triển khai. Đọc stock và document status trước/after PGI.

Expected:

~~~text
Opening stock50
Less first PGI18
Stock after first PGI32 EA

First cost = 18 × 100.000 = 1.800.000
Stock value after first PGI = 32 × 100.000 = 3.200.000
~~~

Control model:

| Side | Nội dung | Amount |
|---|---|---:|
| Dr | Cost of goods sold theo setup | 1.800.000 |
| Cr | Inventory | 1.800.000 |

Cần actual material document và journal evidence. Nếu stock chỉ chuyển vị trí do picking nhưng chưa PGI, không dùng nó như completed goods issue.

Delivery relevance của normal items được kiểm ở schedule line; movement type của schedule category liên kết inventory management trong flow được cấu hình. Nguồn: [SAP Learning – Controlling Delivery Documents](https://learning.sap.com/courses/configuring-delivery-processing-in-sap-s-4hana-sales/controlling-delivery-documents_ad69c188-e863-4751-a07d-fc1508f7b72b).

### 6.6. S1-04 — Billing18 EA

Trước billing, kiểm relevant delivery/PGI eligibility và actual billing due item. Expected billing quantity18, không phải original30.

~~~text
First customer billing = 18 × 160.000 = 2.880.000 VND
~~~

Kiểm:

- Correct source delivery/item.
- Quantity18.
- Price/rate/currency.
- Net2.880.000, tax0 theo bài.
- Actual pricing/copy behavior không tạo variance.
- Billing status và accounting-transfer status.
- FI customer open item2.880.000 nếu posting thành công.

Control model:

| Side | Nội dung | Amount |
|---|---|---:|
| Dr | Customer receivable | 2.880.000 |
| Cr | Sales revenue theo setup | 2.880.000 |

BILL-S1A được tạo nhưng FI transfer error thì scope “AR posted” chưa PASS. Không lập một customer invoice khác để thay cho việc sửa transfer của billing đã tồn tại.

### 6.7. S1-05 — Trạng thái sau đợt đầu

| Chỉ tiêu | Expected |
|---|---:|
| Order quantity | 30 EA |
| Delivered/PGI cumulative | 18 EA |
| Remaining to deliver | 12 EA |
| Customer billed cumulative | 18 EA |
| Unfulfilled business quantity | 12 EA |
| Own stock | 32 EA |
| Stock value | 3.200.000 |
| Cost cumulative | 1.800.000 |
| Revenue/AR cumulative | 2.880.000 |

Nếu UI có status label khác cách diễn đạt trên, đọc semantics và actual item status. Không đòi header phải “Completed” khi12 EA còn mở.

### 6.8. S1-06 — Delivery/PGI đợt hai12 EA

Tạo tiếp từ phần open của SO-S1. Kiểm source và previous processing trước action.

Expected:

~~~text
Second PGI12 EA
Ending stock = 32 - 12 = 20 EA

Second cost = 12 × 100.000 = 1.200.000
Total cost = 1.800.000 + 1.200.000 = 3.000.000
Ending stock value = 2.000.000
~~~

Không tạo delivery30 EA ở đợt hai rồi dựa vào billing quantity để sửa. Logistics quantities phải đúng ngay theo source/open portion.

### 6.9. S1-07 — Billing đợt hai12 EA

~~~text
Second billing = 12 × 160.000 = 1.920.000
Total billing = 2.880.000 + 1.920.000 = 4.800.000
~~~

Kiểm không xuất hiện billed quantity48 do cộng lại đợt đầu. Relevant billing-due quantity phải chỉ gồm phần đủ điều kiện chưa billed theo actual rules.

Sau posting thành công, AR cumulative4.800.000 vẫn open vì chưa có customer payment trong test.

### 6.10. S1-08 — Tổng hợp cuối ca

| Chỉ tiêu | Expected |
|---|---:|
| Ordered | 30 EA |
| PGI total | 30 EA |
| Billed total | 30 EA |
| Open delivery quantity | 0 |
| Opening stock | 50 EA |
| Ending stock | 20 EA |
| Opening stock value | 5.000.000 |
| Ending stock value | 2.000.000 |
| Cost of goods sold | 3.000.000 |
| Revenue | 4.800.000 |
| Simplified margin | 1.800.000 |
| Customer AR open | 4.800.000 |
| Supplier AP created by this sales-only case | 0 |

Phép kiểm stock:

~~~text
50 = 18 + 12 + 20
5.000.000 = 1.800.000 + 1.200.000 + 2.000.000
~~~

Phép kiểm sales:

~~~text
4.800.000 = 2.880.000 + 1.920.000
Margin = 4.800.000 - 3.000.000 = 1.800.000
~~~

Không cộng “supplier AP=0” để suy doanh nghiệp không có suppliers. Nó chỉ nói case S1 không tạo procurement transactions.

### 6.11. Tiêu chí PASS của S1

S1 chỉ PASS khi:

- Determination đúng stock flow.
- Hai deliveries/PGIs nối đúng source.
- Quantities18+12, không thiếu/trùng.
- Stock20 EA và value2.000.000 theo assumptions.
- Billing18+12, đúng rate và total4.800.000.
- Actual postings/statuses khớp scope.
- No unintended PR/PO/own-stock movements outside the defined flow.
- Saved readback và references đủ để người khác trace.

Khi chỉ làm trên giấy, ghi “expected calculated; execution NOT RUN”.

## 7. Ca T1: giao thẳng không shipping notification, billing theo supplier invoice

### 7.1. Baseline độc lập

~~~text
Test label: T1-DIRECT-NOASN
Company code label: L981
Customer: CUST-T1
Supplier: SUP-T1
Material: MAT-T1
Sales order label: SO-T1
Quantity: 12 EA
Sales price: 1.200.000 VND/EA
Purchase price: 780.000 VND/EA
Currency: VND
Own-stock quantity for this material at start: 0
Execution: NOT RUN
~~~

Giả định của case:

- Supplier giao trực tiếp tới customer ship-to.
- Material/item/schedule được cấu hình cho direct third-party không shipping notification.
- Không own outbound delivery/PGI cho third-party item này.
- Không GR/statistical GR trong baseline T1.
- Có một relevant item và một schedule line để đơn giản hóa expected PR.
- Sales save tạo một linked PR item12 EA; purchaser chuyển thành một linked PO item12 EA.
- Supplier invoice receipt là billing trigger và billed quantity dựa trên cumulative invoice-receipt quantity chưa billed.
- Supplier invoice quantities8 EA rồi4 EA, không overinvoice.
- Giá bán và giá mua cố định, pricing unit1 EA.
- Không tax, discount, FX, freight, rebates hoặc payment.
- Tất cả invoice/accounting periods hợp lệ.
- Cost/liability mapping của môi trường test được xác nhận; control amounts phải reconcile.
- Không transactions khác của MAT-T1.

Case chọn một behavior tương ứng nhánh without-shipping-notification; không áp nó cho mọi third-party implementation.

### 7.2. Cơ sở của nhánh

SAP Learning mô tả BDK: sales order sinh purchase requisition theo relevant schedule lines; purchasing item không yêu cầu goods receipt nhưng yêu cầu invoice receipt. Supplier invoice được post làm order đủ điều kiện billing; quantity mới được bill tính theo invoice-receipt quantity trừ phần đã bill. Nguồn: [SAP Learning – Sales Processing Using Third-Party Without Shipping Notification (BDK)](https://learning.sap.com/courses/implementing-sap-s-4hana-cloud-public-edition-sales-advanced-business-processes/sales-processing-using-third-party-without-shipping-notification-bdk-_ce594455-eee0-4a50-9978-1526f0edb380).

Trong test, xác minh actual controls thay vì chỉ nhận dạng tên BDK. Nếu project dùng custom item category với trigger khác, viết expected result theo thiết kế được phê duyệt.

### 7.3. Expected process chain

~~~text
SO-T1 / item10 / 12 EA
  → PR-T1 / linked item / 12 EA
  → PO-T1 / third-party direct item / 12 EA
       ├─ IR-T1A / 8 EA
       │    └─ BILL-T1A / newly billable8 EA → FI-AR-T1A
       └─ IR-T1B / 4 EA
            └─ BILL-T1B / newly billable4 EA → FI-AR-T1B

Physical route:
SUP-T1 → ship-to of CUST-T1

Not part of T1 baseline:
Own-stock GR, own outbound delivery, own PGI
~~~

Supplier invoice và customer invoice có parties, rates và amounts khác nhau. Không nối hai invoice chỉ bằng equal amount; case này cố ý có giá mua780.000 và giá bán1.200.000.

### 7.4. T1-01 — Sales order và procurement trigger

Sau save SO-T1, đọc lại:

- Customer/ship-to.
- Item category và schedule line category actual.
- Sales quantity12 EA.
- Sales value14.400.000.
- Relevant procurement controls.
- PR reference.
- Linked item/schedule.
- Không có unintended standard-stock delivery relevance trong baseline.

~~~text
Sales order net = 12 × 1.200.000 = 14.400.000 VND
~~~

Expected PR trong case là một linked item12 EA vì baseline có một relevant schedule line. Nếu actual design tạo nhiều PR items do split schedules, đánh giá theo từng linkage và total; không coi mọi số lượng PR khác1 là lỗi.

### 7.5. T1-02 — Kiểm PR linkage và dữ liệu chuyển

Đối chiếu:

| Field/control | Expected trong case |
|---|---|
| Source SO/item | SO-T1/item10 |
| Material/description | MAT-T1 |
| Quantity/UoM | 12 EA |
| Requested date | Theo approved sales/procurement timing |
| Purchasing category | Third-party theo setup |
| Account assignment | Linked đúng sales requirement |
| Delivery address | Customer ship-to |
| Processing status | Cho phép chuyển sang PO |
| Source/supplier | SUP-T1 hoặc source được owner xác nhận |

Không dùng một PR tạo thủ công không liên kết SO-T1 để đánh dấu integration PASS.

Nếu PR thiếu, kiểm incompletion, determination, schedule line, save result và processing errors trước khi tạo bù.

### 7.6. T1-03 — Chuyển PR thành PO

Purchaser chọn đúng linked PR, tạo PO-T1 và thực hiện approval/output theo phạm vi test.

Expected purchase value:

~~~text
12 × 780.000 = 9.360.000 VND
~~~

Kiểm:

- PR source và SO-item assignment còn đúng.
- Supplier SUP-T1.
- Quantity12 EA và purchase rate780.000/EA.
- Delivery address là customer ship-to.
- No own-stock receipt requirement trong baseline.
- IR control đúng.
- PO approval/release status.
- Output recipient/content/status nếu việc gửi supplier nằm trong scope.

PO tạo thành công chưa chứng minh đã được approved hoặc supplier đã nhận. Không gửi real external communication khi chỉ đang viết/tính test; trong execution dùng test output channel được giao.

### 7.7. T1-04 — Supplier giao8 EA, chưa có supplier invoice

Dữ kiện test giả định supplier đã giao8 EA và business evidence đã được thu theo quy trình, nhưng chưa có invoice receipt posted.

Expected hệ thống T1:

- Own stock vẫn0.
- Không own PGI.
- Chưa có invoice-triggered customer billing quantity từ8 EA vì trigger chưa xảy ra.
- PO/supplier fulfillment evidence có thể được theo dõi ở lớp riêng.
- Không tự đổi ordered quantity12 thành8.

Một email supplier báo giao không tự thay điều kiện billing của T1. Nếu policy thực tế cần bill theo notification/receipt, case phải dùng đúng configured variant, không bypass bằng manual invoice không có source.

### 7.8. T1-05 — Supplier invoice đầu8 EA

Post/đọc supplier invoice IR-T1A theo quyền và quy trình được giao:

~~~text
Invoice quantity8 EA
Purchase rate780.000/EA
Supplier invoice net = 6.240.000 VND
~~~

Kiểm:

- Correct supplier/reference.
- Correct PO/item.
- Quantity8.
- Unit/price/currency.
- Account assignment/linkage.
- Invoice posted state, not merely draft/parked.
- AP/accounting effect6.240.000 theo actual mapping.
- No duplicate invoice or overquantity in case.

Nếu invoice bị blocked for payment nhưng đã posted, phân biệt invoice-posting/billing trigger với payment block. Không mặc định mọi AP payment block ngăn customer billing; đọc exact control của variant.

### 7.9. T1-06 — Customer billing đầu8 EA

Expected eligibility theo T1:

~~~text
Cumulative supplier invoice-receipt quantity = 8
Previously customer-billed = 0
Newly billable = 8 - 0 = 8 EA
~~~

Expected customer billing:

~~~text
8 × 1.200.000 = 9.600.000 VND
~~~

Kiểm actual billing source, quantity, rate và FI transfer. Không lấy purchase rate780.000 để bill khách.

Control models cho amounts:

| Posting scope | Debit/control | Credit/control | Amount |
|---|---|---|---:|
| Supplier invoice | Procured-goods cost/expense or relevant clearing theo setup | Supplier liability | 6.240.000 |
| Customer billing after accounting transfer | Customer receivable | Sales revenue theo setup | 9.600.000 |

Actual accounts và timing/cost treatment phải theo configured process. Bảng không quy định dùng một G/L account cố định hoặc bỏ qua GR/IR nếu setup có các flows khác.

### 7.10. T1-07 — Đọc phần còn mở sau lần đầu

| Chỉ tiêu | Expected |
|---|---:|
| SO quantity | 12 EA |
| PO quantity | 12 EA |
| Supplier invoice receipt cumulative | 8 EA |
| Customer billed cumulative | 8 EA |
| Newly billable ngay sau lần bill đầu | 0 |
| Remaining business quantity | 4 EA |
| Own-stock quantity | 0 |
| AP cumulative | 6.240.000 |
| AR/revenue cumulative | 9.600.000 |

Một status “fully billed” tại mốc này có thể chỉ mô tả phần invoice-receipt basis hiện có. Phải giữ separate business remainder4 EA và biết còn supplier invoice tiếp theo.

Không kết luận order hoàn tất end-to-end từ một billing status khi supplier/customer obligations còn mở.

### 7.11. T1-08 — Supplier invoice tiếp4 EA

Giả định supplier giao nốt4 EA và invoice IR-T1B được post hợp lệ.

~~~text
Second supplier invoice = 4 × 780.000 = 3.120.000
Cumulative supplier invoice quantity = 8 + 4 = 12 EA
Cumulative supplier invoice amount = 9.360.000
~~~

Expected newly billable:

~~~text
12 cumulative eligible - 8 previously billed = 4 EA
~~~

Không bill12 EA thêm lần nữa. Đợt2 quantity là4, không phải cumulative12.

### 7.12. T1-09 — Customer billing tiếp4 EA

~~~text
Second customer billing = 4 × 1.200.000 = 4.800.000
Total customer billing = 9.600.000 + 4.800.000 = 14.400.000
~~~

Sau saved/posted readback:

- Customer billed total12 EA.
- Relevant invoice-receipt basis used hết.
- Remaining business quantity0 theo case.
- AP9.360.000 open, AR14.400.000 open vì chưa có payments.
- Own-stock quantity vẫn0.
- Không own PGI của MAT-T1.
- No duplicate business/invoice effect.

### 7.13. Tổng kiểm soát T1

| Chỉ tiêu | Expected |
|---|---:|
| SO/PO quantity | 12 EA |
| Supplier invoice quantities | 8 + 4 = 12 EA |
| Customer billing quantities | 8 + 4 = 12 EA |
| Sales net/revenue control | 14.400.000 |
| Supplier liability/cost control | 9.360.000 |
| Simplified margin | 5.040.000 |
| Own-stock increase/decrease | 0 |
| AR open | 14.400.000 |
| AP open | 9.360.000 |
| Payments in this test | 0 |

~~~text
Margin first portion = 9.600.000 - 6.240.000 = 3.360.000
Margin second portion = 4.800.000 - 3.120.000 = 1.680.000
Total = 5.040.000
~~~

Margin là phép đối chiếu giản lược, không thay actual profitability/ledger reconciliation. Không suy legal revenue-recognition policy chỉ từ physical route giao thẳng.

### 7.14. Billing relevance và copying control là hai checkpoint

SAP Learning mô tả trong third-party processing, billing relevance có thể dùng order quantity hoặc invoice quantity, còn copying control quyết định quantity transferred như invoice-receipt quantity less already invoiced. Nguồn: [SAP Learning – Billing the Customer in Third-Party Order Processing](https://learning.sap.com/courses/configuring-cross-application-processes-in-sap-s-4hana-sales-and-procurement/billing-the-customer-in-third-party-order-processing_bc5dda8c-5cc9-4b21-983a-0adfb94227f9).

Vì vậy khi actual billing sai:

1. Đọc item billing relevance.
2. Đọc source-to-billing copying control/quantity logic.
3. Kiểm event quantities.
4. Kiểm previous billings/cancellations.
5. Kiểm billing block/dates/due-list filters.
6. Chỉ sau đó chọn correction owner.

Không thay item category để làm due list hiện dòng mà chưa biết tác động.

### 7.15. T1-10 — Không lập thêm hóa đơn sau khi hết eligible

Sau billing đủ12 EA, một lần tìm billing due tiếp theo phải được giải thích bằng actual open basis. Nếu không có new event/correction, case không có newly billable quantity.

Expected result có thể là không còn due item hoặc không cho tạo thêm billing hợp lệ theo controls của system. Kiểm actual source/status; không gọi billing creation bằng một nguồn khác để cố tạo duplicate.

### 7.16. Tiêu chí PASS của T1

T1 cần evidence:

- Correct direct third-party determination.
- Linked PR/PO, right supplier and customer address.
- No own-stock/logistics effects trái baseline.
- Two posted supplier invoices8/4 và amounts6.240.000/3.120.000.
- Two customer billing portions8/4 dùng sales rate đúng.
- Cumulative12, remainder0, no duplicate.
- Actual AR/AP/cost/status readback trong scope.
- Supplier/customer fulfillment evidence không bị thay bằng invoice assumption.
- Approval/output/integration checkpoints được phân biệt.

Không đánh dấu PASS của T1 bằng việc S1 chạy đúng; hai nhánh có dependencies khác nhau.

## 8. Biến thể có shipping notification và các nhánh tùy scope

### 8.1. Ca H1 — Một baseline có notification

Chỉ chạy khi nhánh có shipping notification/statistical GR nằm trong scope và owner xác nhận trigger/billing quantity tương đương assumptions.

Dữ kiện độc lập:

~~~text
Test label: H1-DIRECT-ASN
SO quantity: 10 EA
Sales rate: 950.000 VND/EA
Purchase rate: 650.000 VND/EA
Own-stock opening quantity: 0
Supplier direct to customer
Notification/statistical-GR quantities: 6 EA then4 EA
No tax/discount/FX/freight
No payment
Execution: NOT RUN
~~~

Giả định riêng H1:

- PR/PO linked đúng10 EA.
- Approved configuration cho customer billing theo confirmed statistical-GR quantity chưa billed.
- Supplier invoice vẫn được theo dõi riêng cho AP/cost.
- Own-stock quantity không tăng.
- Không own outbound delivery/PGI cho direct item.
- Không có reversals hoặc duplicate events.

Đây là case được định nghĩa để kiểm một behavior có notification. Không dùng tên BD3 một mình làm bằng chứng mọi tenant đều có cùng timing/billing controls.

### 8.2. Kiểm event6 EA đầu

Expected sequence H1:

1. Đọc notification source/PO item/customer.
2. Xác minh event quantity6 EA.
3. Ghi statistical GR bằng supported process.
4. Đọc actual material document/history/status và accounting effects.
5. Kiểm eligible quantity6.
6. Bill6 một lần theo approved configuration.
7. Giữ remaining business quantity4.

SAP Best Practices BD3 có bước Post Statistical Goods Receipt sau supplier notification và ghi nhận material document. Nguồn: [SAP Help – Post Statistical Goods Receipt, BD3](https://help.sap.com/docs/s4hana-cloud-best-practices/sales-processing-using-third-party-with-shipping-notification-bd3-lu/post-statistical-goods-receipt?locale=en-US&state=PRODUCTION&version=2608).

Không dùng “có material document” để suy stock tại kho tăng6. Cần actual stock readback và movement/account-assignment context.

### 8.3. Statistical không có nghĩa luôn không FI

Tài liệu bước statistical GR của một SAP Best Practices localization còn trình bày financial posting giữa cost-related account và GR/IR. Vì vậy không được đặt expected “không có FI document” chỉ từ chữ statistical. Nguồn: [SAP Help – BD3 Statistical Goods Receipt, Financial Postings](https://help.sap.com/docs/s4hana-cloud-best-practices/sales-processing-using-third-party-with-shipping-notification-bd3-lu/post-statistical-goods-receipt?locale=en-US&state=PRODUCTION&version=2608).

Trong H1:

- Stock quantity expectation là0 own-stock change.
- Financial expectation phải được owner xác nhận theo setup.
- Nếu có cost/GRIR tại event, reconcile tiếp supplier invoice clearing.
- Nếu timing/mapping khác, ghi actual supported design.
- Không ghi cùng một cost hai lần ở GR và IR mà bỏ clearing/differences.

Không sao chép account numbers của localization vào company code khác chỉ để match bảng.

### 8.4. Customer quantity6 rồi4

Expected theo H1 đã định nghĩa:

~~~text
First:
Eligible6 - previously billed0 = 6
Billing = 6 × 950.000 = 5.700.000

Second:
Cumulative eligible10 - previously billed6 = 4
Billing = 4 × 950.000 = 3.800.000

Total billing = 9.500.000
~~~

Nếu supplier invoice10 EA đến trước event4 còn lại, không tự tăng eligible theo invoice nếu H1 được cấu hình billing basis là statistical GR. Kiểm actual controls; không gộp H1 với T1.

### 8.5. Event gửi lại

Gửi lại cùng notification/reference trong test integration phải được đánh giá theo duplicate controls đã triển khai.

Expected economic control:

- Không tăng cumulative accepted receipt từ6 lên12 chỉ vì cùng event được gửi lại.
- Không lập thêm customer billing cho cùng6.
- History có thể có message retries nhưng accepted business event chỉ một tác động.
- Nếu system/interface không có duplicate prevention tiêu chuẩn cho source đó, test phải ghi gap và control thay thế được dự án quyết định.

Không mặc định nhập lại cùng PO/quantity trong MIGO sẽ tự bị chặn như một message replay. Manual repeat posting và duplicate external event là hai test types khác nhau.

### 8.6. Tổng H1

Sau hai accepted events và supplier invoices hợp lệ đủ10:

| Chỉ tiêu | Expected cuối |
|---|---:|
| Accepted notification/statistical-GR quantity | 10 EA |
| Customer billed quantity | 10 EA |
| Sales amount | 9.500.000 |
| Supplier amount | 6.500.000 |
| Simplified margin | 3.000.000 |
| Own-stock quantity change | 0 |
| AR/AP paid trong case | 0 |

Actual cost/clearing timing phải reconcile theo event sequence được triển khai; total purchase amount6.500.000 không tự chứng minh AP đã posted trước supplier invoice.

### 8.7. Ca D1 — Mua theo đơn về plant rồi tự giao

Đây là nhánh độc lập khác, chỉ chạy khi scope có order-specific procurement về doanh nghiệp.

~~~text
Test label: D1-PROCURE-THEN-DELIVER
Ordered quantity: 5 EA
Purchase price: 420.000 VND/EA
Sales price: 650.000 VND/EA
Opening stock for assigned requirement: 0
No tax/discount/FX/freight
Execution: NOT RUN
~~~

Expected physical route:

~~~text
Supplier → own plant/assigned stock → customer
~~~

Expected checkpoints:

- SO linked PR/PO.
- PO delivery address là own receiving location theo design.
- GR5 vào đúng special/assigned stock.
- Không lấy stock assigned cho order khác.
- Outbound delivery/picking/PGI5 đúng source.
- Customer billing5 theo relevant delivery controls.
- Supplier invoice và accounting theo purchasing design.

Số kiểm soát:

~~~text
Purchase value = 5 × 420.000 = 2.100.000
Sales value = 5 × 650.000 = 3.250.000
Simplified margin = 1.150.000
Assigned quantity after full receipt5, before issue = 5 EA
After full issue = 0 EA
~~~

Không dùng expected own-stock unchanged của T1/H1 cho D1. Nhánh này có receipt và issue của doanh nghiệp.

### 8.8. Other variants cần test riêng

| Biến thể | Điểm bổ sung tối thiểu |
|---|---|
| Configurable material | Configuration validity và truyền characteristics đúng |
| Free-of-charge | Pricing/billing relevance và cost effects đúng thiết kế |
| Down payment | Request/receipt/settlement và billing controls riêng |
| One-time customer | Partner/address/payment data của giao dịch |
| Consignment | Ownership/special stock và event tạo nghĩa vụ |
| Intercompany | Hai pháp nhân, intercompany pricing/AR/AP và reconciliation |
| aATP alternate sourcing | Main/subitem, selected source và remaining quantities |
| Returns | Physical return route, credit, procurement corrections |

Không biến các hàng này thành mandatory scope. Khi in scope, cần tài liệu và test case cụ thể; khi out of scope, ghi N/A có owner/reference.

SAP có third-party variant configuration scope mô tả hai nhánh có/không shipping notification. Nó cho thấy variant configuration là dependency bổ sung, không chỉ đổi material number trong T1. Nguồn: [SAP Help – Third-Party with Variant Configuration, Purpose](https://help.sap.com/docs/s4hana-cloud-best-practices/sales-processing-using-third-party-with-variant-configuration-4r6-lu/purpose?locale=en-US).

### 8.9. Mixed order

Một order có thể có item stock và third-party. Khi đó:

- Header net là tổng nhiều flows.
- Chỉ stock item đi vào own delivery của baseline.
- Chỉ third-party item tạo relevant procurement.
- Billing eligibility có thể đến ở các thời điểm khác nhau.
- Billing split/combination phụ thuộc actual controls.
- Header completion phải đọc cùng item remainders.

Không yêu cầu một delivery chứa mọi item của order nếu một item không relevant cho own delivery.

Trong test mixed order, trace từng item trước khi tổng hợp. Một header status “partially processed” không chỉ ra item nào đang chờ procurement hoặc PGI.

## 9. Quantity/date changes, lỗi và kiểm thử lại

### 9.1. Chọn điểm cắt trước mutation

Trước thay đổi, ghi source và downstream state:

| Stage | Điều phải biết |
|---|---|
| Chưa save | Có draft hay chưa có persistent document? |
| Có PR, chưa PO | PR còn cho update không? |
| Có PO, chưa supplier fulfill | PO/approval/output đã ở trạng thái nào? |
| Supplier đã giao một phần | Portion nào đã thực hiện? |
| Có supplier invoice | Quantity/value nào đã posted? |
| Có customer billing | Portion nào đã billed/posted? |
| Có payment | Cần clearing/correction scope nào? |

Không viết một expected “change SO tự cập nhật PO” cho mọi stages.

### 9.2. Change trước procurement commitment

Ví dụ test độc lập:

- Third-party SO10 EA.
- PR10 linked, chưa chuyển PO.
- Customer yêu cầu8 EA.
- PR processing status cho phép supported update.

Expected:

- SO8.
- Linked PR8 theo actual supported design.
- Không PR mới10 cộng thêm PR8.
- Sales net và requested dates được recalculated/review.
- History ghi change10→8.

Nếu status không cho propagation, ghi message và approved correction path. Không sửa database hoặc tạo duplicate PR để làm case đi tiếp.

### 9.3. Change sau PO

Nếu SO/PR/PO đã tồn tại:

- Đọc actual propagation behavior của implementation.
- Kiểm old/new quantities ở cả source và target.
- Kiểm PO approval có bị reset/restart không.
- Kiểm output/amendment tới supplier.
- Kiểm supplier confirmation/date.
- Xác định phần đã executed không còn sửa như open quantity.

SAP Best Practices có optional change-order-quantity step cho BD3; actual readback của SO và procurement vẫn là điều kiện kiểm. Nguồn: [SAP Help – Change Order Quantity, BD3](https://help.sap.com/docs/SAP_S4HANA_CLOUD_BEST_PRACTICES/1f1e3a09766cf401819a743b89c0ba28/ade3725217924fb0a5d57d341bf18991.html?locale=en-US&state=PRODUCTION&version=2608).

Không kết luận propagation toàn diện từ một sample step nếu project có custom interfaces hoặc document statuses khác.

### 9.4. Giảm quantity sau fulfillment một phần

Ví dụ độc lập:

- SO12.
- Supplier đã giao/IR/bill8 theo variant.
- Customer hủy phần còn4, không trả lại8 đã nhận.

Expected economic result:

- Executed/billed8 được giữ history.
- Open4 được hủy/đóng bằng supported process và approval.
- Procurement remainder4 được xử lý, không còn supplier order mở ngoài ý định.
- Không credit customer cho8 nếu không có return/price correction.
- Final business fulfillment8 theo amended agreement.

Không đổi original quantity thành0 rồi coi invoice8 là “lỗi cần xóa”. Trace phải giữ executed portion.

### 9.5. Delivery shortage trong stock flow

Test độc lập:

- Request10 EA.
- Chỉ7 EA được picking/PGI theo approved partial-delivery policy.
-3 EA còn mở.
- Sales price200.000/EA, no tax/charges.

Expected:

~~~text
PGI7
First billing7 × 200.000 = 1.400.000
Remaining3
~~~

Không bill2.000.000 chỉ vì order10. Nếu complete-delivery policy không cho partial, expected gate phải phản ánh policy; không sửa quantity ngầm để vượt nó.

### 9.6. Supplier invoice thiếu hoặc vượt

T1 dùng IR-based billing. Với invoice thiếu, newly billable phản ánh only posted eligible quantity. Với invoice vượt, cần quantity/price tolerance và approval behavior của MM invoice verification.

Không đặt một universal rule “invoice13 cho PO12 luôn bị chặn” nếu chưa biết tolerance/configuration. Test plan phải nêu expected tolerance, message, posting/payment-block state và owner.

Nếu bài thử muốn zero tolerance, ghi rõ đó là configured test assumption và reset data sau. Không áp zero tolerance của một dự án khác.

### 9.7. Sai ship-to address

Trong direct third-party:

1. Chụp SO ship-to và delivery address.
2. Đọc PR/PO address.
3. Kiểm output content tới supplier.
4. Xác định approved destination.
5. Kiểm change propagation và supplier amendment.
6. Xác minh không giao nhầm/đã xử lý nếu actual shipment đã diễn ra.

Không sửa free-text note để làm address field còn sai nhưng màn hình có thêm địa chỉ đúng. Expected là đúng field/content được process sử dụng.

### 9.8. Pricing sai giữa PO và billing

Trước khi báo lỗi:

- Customer billing dùng sales pricing/copy control.
- Supplier invoice dùng purchase pricing/reference.
- Quantity source có thể từ supplier event nhưng rate không tự bằng purchase rate.
- Currency/UoM/pricing unit có thể khác.
- Tax/charges có thể tạo additional amounts nếu in scope.

Trong T1:

~~~text
8 EA × 1.200.000 = 9.600.000 customer billing
8 EA × 780.000 = 6.240.000 supplier invoice
~~~

Hai amounts khác nhau là đúng baseline. Không “sửa cho bằng nhau” để reconcile.

### 9.9. Credit, delivery và billing blocks

Test mỗi gate theo một case riêng hoặc reset đúng state:

| Gate | Expected check |
|---|---|
| Credit block | Relevant step bị giữ; authorized decision required |
| Delivery block | Không own delivery theo configured scope |
| Billing block | Không tạo billing khi block có hiệu lực |
| PO approval | Không coi PO draft/unreleased là supplier commitment completed |
| Incompletion | Missing required data được phát hiện đúng |
| Posting period/account determination | Financial posting failure được phân biệt với billing creation |

Một block ở sales không nhất thiết tự hủy PR/PO đã tạo. Cần đọc actual implementation và procurement status.

### 9.10. Timeout và message replay

Nếu action mất phản hồi:

1. Không lặp toàn chain ngay.
2. Tìm actual document bằng business key/reference.
3. Đọc status và source linkage.
4. Kiểm message/correlation.
5. Xác định missing step là create, post, output hay feedback.
6. Dùng supported retry ở đúng lớp.
7. Kiểm một intended economic effect.

Ví dụ PO đã save nhưng output failed: xử lý output không phải tạo PO2 cho cùng12 EA.

Ví dụ billing đã save nhưng FI transfer failed: sửa/post lại existing billing theo process, không tạo customer invoice mới cùng quantity chỉ để có AR.

### 9.11. Reversal/return không phải reset bằng xóa

Nếu phải cleanup test:

- Xác định toàn bộ document flow.
- Dùng reversal/cancellation/return đúng stage.
- Kiểm accounting và inventory offsets.
- Giữ audit trail.
- Không delete history hoặc đổi database trực tiếp.
- Reset theo kế hoạch test environment, không tùy ý trên dữ liệu thật.

Bài không đưa một universal reversal sequence cho mọi third-party return. Supplier-to-customer physical return route và customer credit có thể cần quy trình riêng.

## 10. Reconcile xuyên SD, MM, kho và FI

### 10.1. Bảng đối chiếu quantity

| Dimension | S1 stock | T1 direct IR-based | H1 notification-based theo assumptions |
|---|---|---|---|
| Sales ordered | 30 | 12 | 10 |
| Procurement ordered | Không phát sinh trong case | 12 | 10 |
| Own PGI | 30 | 0 | 0 |
| Supplier event basis | Không áp dụng | IR8+4 | Accepted statistical GR6+4 |
| Customer billed | 30 | 12 | 10 |
| Own-stock ending | 20 | 0 | 0 |

Không cộng tổng units giữa ba cases để báo một doanh nghiệp, vì chúng độc lập và dùng materials khác.

### 10.2. Bảng đối chiếu amount

| Case | Sales control | Cost/purchase control | Simplified margin |
|---|---:|---:|---:|
| S1 | 4.800.000 | 3.000.000 cost issued | 1.800.000 |
| T1 | 14.400.000 | 9.360.000 purchase/cost control | 5.040.000 |
| H1 | 9.500.000 | 6.500.000 purchase control | 3.000.000 |

Không cộng các margins thành kết quả kỳ. Accounting timing và actual cost treatment phải được xác minh riêng.

### 10.3. AR, AP và payment khác nhau

T1 có AR14.400.000 và AP9.360.000 cuối test; không tự bù trừ hai balances vì different partners và different obligations.

Không báo “net customer receivable5.040.000” chỉ vì sales less purchase bằng margin. Customer vẫn nợ14.400.000; doanh nghiệp vẫn nợ supplier9.360.000 theo baseline.

Payment nếu test mở rộng cần actual payment/clearing references. Billing/IR posted không tự nghĩa đã thu/đã trả.

### 10.4. Billing created khác accounting posted

SAP Create Billing Documents cho phép settings về automatic posting và temporary billing review trước khi lưu thành persistent billing. Nguồn: [SAP Help – Create Billing Documents](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/7dc3125477a98c24e10000000a4450e5.html?locale=en-US).

Test cần ghi:

~~~text
Temporary or persistent:
Billing number:
Billing quantity/value:
Posting to accounting:
FI document if successful:
Error/log if failed:
Output status if in scope:
~~~

Một temporary preview không phải actual receivable. Một persistent billing có posting error cũng chưa chứng minh AR đã được tạo.

### 10.5. Output không thay posting

Invoice PDF được preview/generated không đủ chứng minh FI posting. PO output có thể generated nhưng chưa sent/accepted theo channel.

Nếu scope gồm output, kiểm recipient, channel, content và actual status theo triển khai. Nếu scope chỉ là internal process test, ghi output simulated/not sent để không nhầm với external execution.

### 10.6. Document flow không bảo đảm mọi dữ liệu ở một màn hình

SAP process flow hỗ trợ nhìn connected steps và navigation sau khi save sales document. Nguồn: [SAP Help – Functional Details: Manage Sales Orders – Version 2, Process Flow](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/e7f14402cf5846b4b3d0d677c15414b1.html?locale=en-US).

Nếu PO history hoặc FI document không xuất hiện trong cùng graphical view, dùng related app/readable references. “Không hiển thị trong flow của user” khác “chứng từ không tồn tại”.

Ghi authorization và filters khi báo không tìm thấy.

### 10.7. Không đếm trùng main/subitems

Với aATP hoặc structured processes, source item có thể có main/subitems, nhưng chỉ một số levels relevant cho pricing/delivery.

SAP mô tả alternate-based confirmation có thể tạo subitems cho third-party direct hoặc bought-in items, với relevance riêng. Nguồn: [SAP Help – Alternative-Based Confirmation in Sales Orders](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/0b55697274b740fabef298b0216bd3ad.html).

Không SUM quantity/value của parent và child mà chưa đọc semantics. Nếu scope không dùng aATP split, ghi N/A thay vì thêm main/subitems giả vào S1/T1.

### 10.8. Key dates và business dates

Lưu riêng:

- Requested delivery date.
- Supplier confirmed date.
- Actual ship/receipt date.
- System entry timestamp.
- Goods movement posting date.
- Supplier invoice posting date.
- Billing date.
- Accounting posting date.

Thông báo về trễ không làm actual ship date thành message arrival date. Cuối kỳ, kiểm open quantities/liabilities theo đúng cutoff. Không backdate để làm báo cáo khớp khi chưa có căn cứ.

## 11. Bộ kiểm thử theo phạm vi được triển khai

### 11.1. Test case phải có expected business effect

Một test case tốt có:

~~~text
Test ID:
Requirement:
Variant and item scope:
Preconditions:
Baseline data:
Action:
Expected document links:
Expected quantities:
Expected amounts:
Expected statuses/gates:
Expected inventory effect:
Expected accounting effect:
Negative/duplicate control:
Evidence:
Actual result:
Pass/fail/blocker:
Owner and next action:
~~~

“Create sales order” chưa đủ expected result. Cần biết order phải tạo procurement hay logistics nào và phần nào không được phát sinh.

### 11.2. Bộ happy-path tối thiểu

| ID | Case | Điều cần chứng minh |
|---|---|---|
| ST-01 | Stock order | Determination/pricing/confirmation đúng |
| ST-02 | Partial delivery/PGI | Chỉ stock quantity đã issue bị giảm |
| ST-03 | Delivery-related billing | Billing đúng eligible quantity, FI status rõ |
| TP-01 | Direct order | Linked procurement, đúng ship-to |
| TP-02 | PO | Source/quantity/price/approval/output đúng |
| TP-03 | Chosen fulfillment event | IR hoặc notification/statistical GR theo variant |
| TP-04 | Partial customer billing | Cumulative basis less already billed đúng |
| TP-05 | Final reconciliation | No duplicate, own-stock effect đúng |
| OS-01 nếu in scope | Procure to own plant | GR/assigned stock/own delivery rõ |
| MX-01 nếu in scope | Mixed order | Mỗi item giữ đúng flow |

Nếu một nhánh N/A, ghi scope evidence. Không chạy happy-path cho biến thể chưa được triển khai rồi đánh dấu failure sản phẩm.

### 11.3. Bộ negative/boundary tối thiểu

| ID | Trigger | Expected control |
|---|---|---|
| NG-01 | Missing required partner/data | Incompletion/message đúng, không tạo downstream sai |
| NG-02 | Stock shortage | Confirmation/partial policy đúng, no unsupported PGI |
| NG-03 | Credit/delivery block | Relevant gate được giữ |
| NG-04 | Missing source/supplier | Procurement issue có owner, không tạo PO sai |
| NG-05 | Wrong PO ship-to | Được phát hiện trước output/fulfillment |
| NG-06 | Invoice partial | Chỉ portion eligible được billed |
| NG-07 | Overquantity/price variance | Tolerance/action theo configured test |
| NG-08 | Billing block/date/filter | Due-list behavior giải thích được |
| NG-09 | Existing billing FI error | Không lập duplicate billing để tạo AR |
| NG-10 | Replay/timeout | Một intended business/economic effect |
| NG-11 | Quantity/date amendment | Source/target consistency theo status |
| NG-12 | Out-of-scope variant | Ghi N/A hoặc requirement gap, không tự triển khai |

Không cần gom tất cả vào cùng một order. Dùng độc lập hoặc reset để nguyên nhân từng test rõ.

### 11.4. Test quantity zero và invalid units

Với data-entry/interface validation, xác định expected policy cho quantity0, negative quantity hoặc unknown UoM. Không giả định mọi document type phải reject negative quantity giống standard order; returns/corrections có semantics khác.

Trong S1/T1, ordered quantities là positive EA. Nếu interface gửi sai UoM:

- Kiểm error hoặc supported conversion.
- Không tự diễn giải thành EA.
- Không để sales quantity12EA thành purchasing12BOX mà không xác định conversion.
- Lưu payload/value mapping cần thiết theo quyền.

### 11.5. Test complete/partial delivery policies

Trước khi kỳ vọng18+12, xác nhận partial-delivery policy của S1 cho phép. Nếu customer yêu cầu complete delivery và configuration enforce, một partial attempt có thể phải bị giữ.

Expected phải viết rõ:

~~~text
Policy:
Allowed number/extent of partial deliveries:
Confirmed quantity/date:
Attempted delivery quantity:
Expected message/status:
Remaining quantity:
~~~

Không đổi policy khi actual test fail mà không ghi change; nếu setup sai với requirement, đó là defect cần owner xử lý.

### 11.6. Test nhiều schedule lines

Mở rộng T1 độc lập nếu in scope:

- Sales item tổng12EA.
- Hai relevant schedules8EA và4EA.
- Procurement link có thể theo từng schedule.
- Supplier PO split hoặc consolidation theo actual design.

Kiểm total12 và từng source assignment. Không yêu cầu một PR item duy nhất như case T1 đơn giản nếu input đã khác.

Billing eligibility vẫn phải dựa vào actual selected variant và previous billing, không theo số lượng procurement documents.

### 11.7. Test change address/date

Test nên có hai thời điểm:

1. Trước PO output/supplier commitment.
2. Sau khi PO đã released/output.

So actual source/target fields, approval/output amendments và supplier/customer evidence. Không chỉ đổi SO rồi kiểm text trên header.

Nếu hệ thống không tự truyền sau một status, expected là message/process handoff được thiết kế, không phải im lặng bỏ thay đổi. Ghi owner của manual synchronization nếu đó là approved process.

### 11.8. Test accounting failure

Dùng controlled setup/test data do owner chuẩn bị; không làm hỏng cấu hình dùng chung để tạo lỗi.

Ví dụ requirement:

> Billing đã được lưu, nhưng account-determination issue làm chưa post FI. Người xử lý tìm đúng billing, sửa underlying issue theo owner và post existing billing; không tạo thêm customer invoice.

Evidence:

- Persistent billing key/amount.
- Error/log.
- No FI tại baseline đã xác minh.
- Correction reference.
- Existing billing FI success sau retry.
- One AR effect, không trùng.

Nếu target FI đã tồn tại và chỉ feedback thiếu, baseline khác; đọc existing target trước action.

### 11.9. Test kết hợp billing/split

Không đặt expected “một invoice duy nhất cho mọi deliveries” nếu chưa có controls/split criteria.

Một mixed order hoặc hai deliveries có thể:

- Gộp được khi header/partner/data phù hợp.
- Tách do billing settings hoặc split criteria.
- Được lập theo phần thời điểm khác nhau.

Kiểm invoice count cùng explanation, total quantity/value và source linkage. Invoice count khác1 không tự là failure; đúng count theo approved design mới là điều cần chứng minh.

### 11.10. Test authorization và output

Kiểm người tạo PO không tự hoàn thành approval ngoài quyền được giao; billing/accounting actions đúng roles. Output recipients là test endpoints, không thông tin thật nếu môi trường thử dùng mock.

Một test writing-only không có nghĩa được gửi purchase order hoặc invoice tới đối tác thật. Khi execution trong dự án được ủy quyền, theo output scope đã được phê duyệt.

### 11.11. Acceptance matrix tổng

| Check | S1 | T1 | H1/D1/other |
|---|---|---|---|
| Environment/scope/data baseline | Bắt buộc | Bắt buộc | Nếu in scope |
| Item/schedule determination | Stock controls | Direct procurement controls | Variant-specific |
| Pricing/UoM/currency | Sales | Sales + purchase | Variant-specific |
| Document linkage | SO-delivery-PGI-billing-FI | SO-PR-PO-IR-billing-FI | Actual design |
| Stock effect |50→32→20 |0→0 | H1 unchanged; D1 receipt/issue |
| Partial quantities |18+12 |8+4 | Theo case |
| Eligibility event |Delivery/PGI |Supplier IR | Confirmed design |
| No duplicates |Bắt buộc |Bắt buộc | Bắt buộc |
| Accounting readback |Cost/AR |AP/cost/AR | Actual timing/mapping |
| Role/approval/output |Theo scope |Theo scope | Theo scope |
| Business remainder |0 cuối case |0 cuối case | Theo case |
| Execution evidence |NOT RUN trong bài |NOT RUN trong bài |NOT RUN/N/A theo scope |

Các amounts/quantities của S1/T1 được định nghĩa trong bài, không phải tenant results. Khi chạy, điền actual evidence và đánh giá từng row.

## 12. Báo cáo lỗi và retest

### 12.1. Mô tả defect theo trigger và effect

Mẫu:

~~~text
Title:
Variant/environment:
Business test reference:
Source and target document keys:
Preconditions:
Exact action/input:
Expected:
Actual:
Signed quantity/amount variance:
Status/message/log:
Evidence:
Impact:
Suspected or proven cause:
Owner:
Retest steps:
~~~

Ví dụ:

> T1: sau IR-T1B4EA, billing proposal đưa12EA dù8EA đã billed trước đó. Expected newly billable4; actual12. Nếu posted theo proposal sẽ tạo billed total20 cho SO12. Cần kiểm quantity-copy logic và previous-billing recognition.

Không ghi “third-party lỗi” khi chưa chỉ ra failed checkpoint.

### 12.2. Phân biệt proven cause với hypothesis

Có evidence actual invoice-receipt cumulative12 và previous billed8, nhưng chưa đọc copying control:

- Proven: expected model yêu cầu4; actual proposal12.
- Hypothesis: copying-control/previous-billing logic cần kiểm.
- Chưa proven: một routine cụ thể bị lỗi.

Không ghi technical root cause chắc chắn nếu chưa có configuration/log evidence.

### 12.3. Sửa đúng lớp

| Variance | Owner/lớp cần kiểm |
|---|---|
| Sai customer/ship-to | Sales/master-data/partner determination |
| Sai item/schedule category | SD configuration/material data |
| Không linked PR | Procurement trigger/incompletion/integration |
| PO sai quantity/price | Purchasing data/process |
| Own stock thay đổi trong T1 | Wrong process/category/movement/account assignment |
| Billing quantity sai | Event source/billing relevance/copying control/history |
| Sales rate bằng purchase rate ngoài ý định | Pricing/copy mapping |
| Supplier AP posted sai | MM invoice/FI assignment |
| Billing created nhưng no AR | Accounting transfer/account determination |
| Repeated business effect | Interface duplicate/correlation/retry controls |
| Status không đóng dù quantities đúng | Completion/status criteria, remaining events |

Trước correction, đọc existing target. Không biến một feedback issue thành duplicate create/post.

### 12.4. Retest có giới hạn nhưng đủ chứng minh

Sau fix, chạy lại failed checkpoint và dependencies thực sự chịu ảnh hưởng:

- Nếu fix address mapping, kiểm SO→PR/PO/output relevant cases.
- Nếu fix quantity-copy logic, kiểm first/second partial billing và no-remaining.
- Nếu fix item determination, kiểm stock và third-party inputs liên quan.
- Nếu fix account mapping, kiểm correct FI lines và one economic effect.
- Nếu fix duplicate handling, test original event và replay với same identity.

Không chạy lại mọi transaction không liên quan chỉ để tăng số tests. Cũng không bỏ partial/replay case nếu chính logic đó vừa được sửa.

### 12.5. Closure

Defect chỉ đóng khi actual retest evidence:

- Đúng scope/version.
- Expected và actual khớp.
- No unexplained residual quantities/amounts.
- Source/target linkage đúng.
- No duplicate stock/cost/AR/AP effects.
- Status/save/readback đúng.
- Remaining limitation được ghi nếu ngoài scope.

Nếu fix mới được thiết kế/chưa deploy test, ghi RESOLVED PENDING RETEST hoặc trạng thái tương ứng của dự án, không PASS giả.

## 13. Bài tập độc lập

Làm phần đề trước khi đọc đáp án. Mỗi bài độc lập, không cộng vào S1/T1/H1/D1 hoặc cộng giữa các bài. Tất cả dùng VND, không tax/discount/FX/freight trừ khoản được nêu rõ.

### 13.1. Bài1 — Stock partial delivery

Dữ kiện:

- Opening stock40EA.
- Unit cost90.000/EA.
- Order25EA, sales rate150.000/EA.
- First PGI15EA và customer billing15.
- Second PGI10EA và customer billing10.
- Không other movements/payments.

Yêu cầu:

1. Stock/value sau mỗi PGI.
2. Cost và billing amount từng đợt.
3. Total revenue/cost/margin.
4. AR open cuối test.
5. Document evidence cần chứng minh không trùng.

### 13.2. Bài2 — Direct IR-based partial billing

Dữ kiện:

- SO9EA, customer sales rate800.000/EA.
- Linked PO9EA, purchase rate520.000/EA.
- Supplier direct to customer.
- No own GR/delivery/PGI trong baseline.
- Customer billing theo cumulative posted supplier-IR quantity minus previously billed.
- First IR5EA đã billed5.
- Second IR4EA vừa post.
- No payments.

Yêu cầu:

1. Newly billable sau IR lần2.
2. Sales/purchase amounts mỗi đợt và tổng.
3. AR/AP balances cuối test sau billing đủ.
4. Own-stock effect.
5. Wrong billed total/value nếu lần2 bill cumulative9 thay vì remaining4.

### 13.3. Bài3 — Mua theo đơn về kho hay giao thẳng?

Dữ kiện:

- Supplier giao6EA tới plant doanh nghiệp.
- GR6 vào stock assigned cho order.
- Kho doanh nghiệp picking và PGI6 tới khách.
- SO có linked PR/PO.
- Purchase rate300.000, sales rate470.000/EA.

Yêu cầu:

1. Phân loại physical route.
2. Vì sao có PR/PO không đủ gọi direct third-party?
3. Expected stock quantity theo ba mốc trước GR/sau GR/sau PGI.
4. Sales/purchase control amounts và simplified margin.
5. Có dùng expected “own stock không đổi” của T1 không?

### 13.4. Bài4 — Notification-based event replay

Dữ kiện:

- SO10EA.
- Approved test design dùng accepted statistical-GR quantity làm billing basis.
- First accepted event6EA đã billed6.
- Cùng external event/reference6EA được gửi lại.
- Later event khác4EA hợp lệ.
- Sales rate700.000/EA.
- Integration requirement: repeated event không tạo thêm economic effect.

Yêu cầu:

1. Cumulative accepted quantity sau replay.
2. Newly billable ngay sau replay.
3. Newly billable sau later4EA.
4. Total billing amount cuối.
5. Phân biệt external replay với manual repeat posting cùng PO.

### 13.5. Bài5 — Cancel open remainder

Dữ kiện:

- Direct order12EA.
- Supplier đã giao/IR/billed8.
- Customer hủy phần còn4.
- Purchase rate600.000, sales rate900.000/EA.
- Cancellation đúng process không trả lại8 đã nhận.
- No payment, no other changes.

Yêu cầu:

1. Final executed/billed quantities.
2. Open procurement/customer remainder sau cancellation hoàn tất.
3. Revenue/purchase control amounts và margin.
4. Có cần customer credit cho8 chỉ vì hủy4 còn lại không?
5. Evidence cần để đóng remainder, không chỉ sửa SO.

### 13.6. Bài6 — Đã có billing, FI transfer failure

Dữ kiện:

- Persistent billing INV-P6 đã tạo cho7EA, rate400.000/EA.
- Accounting transfer failed.
- Target search đúng phạm vi xác nhận chưa có FI posting cho billing này.
- User định tạo INV-P6B cùng7EA để có receivable.
- Không có cancellation của INV-P6.

Yêu cầu:

1. Billing amount.
2. Vì sao action tạo invoice mới có rủi ro trùng?
3. Supported correction plan ở mức nghiệp vụ.
4. Evidence sau retry.
5. Nếu phát hiện target FI đã tồn tại, baseline/action phải đổi thế nào?

## 14. Tự đối chiếu

### 14.1. Đáp án bài1

~~~text
Opening stock40EA, value3.600.000

After first PGI15:
Stock25EA, value2.250.000
Cost15 × 90.000 = 1.350.000
Billing15 × 150.000 = 2.250.000

After second PGI10:
Stock15EA, value1.350.000
Cost10 × 90.000 = 900.000
Billing10 × 150.000 = 1.500.000

Totals:
Issued/billed25EA
Cost2.250.000
Revenue3.750.000
Margin1.500.000
AR open3.750.000
~~~

Cần source delivery/item links, material documents/PGI quantities, billing items, FI keys/status, saved readback và stock movements trong population. Không dùng tổng cuối một mình để chứng minh no duplicates.

### 14.2. Đáp án bài2

~~~text
Cumulative IR9 - previously billed5 = newly billable4EA

First sales = 5 × 800.000 = 4.000.000
Second sales = 4 × 800.000 = 3.200.000
Total sales/AR = 7.200.000

First purchase = 5 × 520.000 = 2.600.000
Second purchase = 4 × 520.000 = 2.080.000
Total purchase/AP = 4.680.000

Simplified margin = 2.520.000
Own-stock effect = 0
~~~

Nếu lần2 bill9:

~~~text
Billed total = 5 + 9 = 14EA
Wrong sales = 14 × 800.000 = 11.200.000
Excess billed quantity5EA
Excess amount4.000.000
~~~

AP không tự tăng theo customer overbilling. Phải kiểm source/billing logic và correction, không làm supplier invoice thêm5 để “khớp”.

### 14.3. Đáp án bài3

Đây là procure-to-own-plant rồi doanh nghiệp tự giao, không phải direct supplier-to-customer route trong T1.

~~~text
Assigned stock:
Before GR0
After GR6
After PGI0

Purchase = 6 × 300.000 = 1.800.000
Sales = 6 × 470.000 = 2.820.000
Simplified margin = 1.020.000
~~~

Có PR/PO chỉ chứng minh procurement link; địa chỉ nhận, stock assignment và own outbound process xác định route. Không dùng own-stock-unchanged expectation của T1 cho case này.

### 14.4. Đáp án bài4

~~~text
After replay:
Accepted cumulative remains6EA
Previously billed6
Newly billable0

After later event4:
Cumulative10
Previously billed6
Newly billable4

Total billing10 × 700.000 = 7.000.000
~~~

Requirement của interface là nhận diện same external event để không tạo thêm effect. Manual repeat posting có thể là một action/business event khác nếu system không kiểm reference giống interface; cần test/control riêng. Không suy same PO/quantity tự đủ làm duplicate key.

### 14.5. Đáp án bài5

~~~text
Executed/billed8EA
Canceled open portion4EA
Final open remainder0 sau supported cancellation hoàn tất

Sales8 × 900.000 = 7.200.000
Purchase8 × 600.000 = 4.800.000
Simplified margin2.400.000
~~~

Không credit8 chỉ vì hủy4 chưa thực hiện. Cần evidence customer amendment, SO open portion, PO remainder/supplier agreement, approval/output changes và final source/target readback. Chỉ sửa SO không đủ nếu PO vẫn mở4 với supplier.

### 14.6. Đáp án bài6

~~~text
Billing amount7 × 400.000 = 2.800.000 VND
~~~

INV-P6 đã persistent và chưa canceled. Tạo INV-P6B có thể tạo thêm customer charge/source consumption ngoài ý định, dù INV-P6 hiện chưa post FI.

Plan:

1. Định danh exact INV-P6 và source.
2. Đọc accounting-transfer error.
3. Giữ target-search evidence không có FI trong baseline.
4. FI/configuration owner sửa nguyên nhân.
5. Dùng supported action để post/release existing billing.
6. Đọc actual FI và status.
7. Xác minh one AR effect2.800.000 và không có duplicate billing.

Nếu target FI đã tồn tại, không dùng baseline no-FI. Match existing journal với INV-P6 và xác định feedback/status issue trước retry; không full-post thêm.

## 15. Mẫu hồ sơ test và kết luận

### 15.1. Hồ sơ một nhánh

~~~text
Scope:
- Test ID:
- Requirement:
- Variant:
- In-scope evidence:
- Environment/product/release:
- Roles and authorization:
- Data-reset/isolation:

Baseline:
- Customer/supplier/material:
- Organizational data:
- Quantity/UoM/conversions:
- Sales and purchase prices:
- Tax/currency/rounding:
- Opening stock/value:
- Existing documents/demands:
- Configuration controls:

Execution:
- Actual SO/item/schedule:
- Actual PR/PO items if relevant:
- Supplier events/history:
- Own delivery/PGI if relevant:
- Supplier invoice:
- Customer billing:
- FI/CO documents:
- Approval/output/messages:
- Saved readback:

Reconciliation:
- Ordered:
- Confirmed:
- Fulfilled:
- Eligible:
- Previously billed:
- Newly billed:
- Open/canceled remainder:
- Own-stock effect:
- Sales/cost/purchase:
- AR/AP/open/cleared:
- Duplicates or unexplained differences:

Conclusion:
- Expected versus actual:
- PASS/FAIL/BLOCKED/NOT RUN/N/A:
- Evidence references:
- Defect or limitation:
- Owner/next action:
- Retest criterion:
~~~

### 15.2. Mẫu kết luận bán từ kho

> Theo baseline S1, order30EA được xử lý bằng own delivery/PGI18 rồi12. Expected stock cuối20EA, cost3.000.000 và billing/AR4.800.000. Khi execution có đủ source/material/billing/FI readback, so actual với các số này và giải thích mọi variance. Trong tài liệu hiện tại, execution là NOT RUN.

### 15.3. Mẫu kết luận giao thẳng

> Theo baseline T1, supplier giao trực tiếp cho khách; linked PR/PO12EA và posted supplier invoices8+4 tạo billing basis tương ứng. Expected customer billing12EA/14.400.000, supplier amount9.360.000, own-stock change0. Actual completion cần evidence từng link và no-duplicate checks; không suy từ một header status.

### 15.4. Kết luận theo phạm vi triển khai

Một dự án chỉ bán từ kho có thể hoàn tất lesson bằng test coverage đúng nhánh và N/A có căn cứ cho giao thẳng. Một dự án có giao thẳng chưa được coi là hoàn tất nếu chỉ chứng minh tạo được sales order mà chưa kiểm procurement/billing dependencies.

Điểm quyết định là đúng process variant và đúng economic effect: từ kho thì chứng minh own-stock issue; giao thẳng thì chứng minh supplier route và event basis đã chọn; mua về rồi tự giao thì chứng minh cả receipt và own outbound flow. Mỗi nhánh phải giữ đúng identities, quantities, amounts, statuses và evidence của chính nó.
