# Kiểm chứng goods receipt, goods issue và transfer posting

## 1. PASS cần chứng minh kết quả nghiệp vụ

Một thông báo “posted” chỉ cho biết hệ thống đã xử lý một yêu cầu tới mức tương ứng. Nó chưa chứng minh receipt vào đúng stock type, issue charge đúng cost center hoặc transfer đến đúng storage location.

Kiểm chứng trong SAP Functional cần nối bốn nhóm bằng chứng:

~~~text
Dữ liệu trước
→ Yêu cầu và reference được nhập
→ Chứng từ thực tế tạo ra
→ Quantity/value/status và đối tượng liên quan sau xử lý
~~~

Với goods receipt (GR), goods issue (GI) và transfer posting, người kiểm chứng phải biết stock bucket nào thay đổi, giá trị có được cập nhật không và reference nghiệp vụ nào phải được giữ.

SAP áp document principle: goods movement được post tạo material document; accounting document được tạo khi movement liên quan FI/update G/L. Một material document không luôn tương ứng đúng một accounting document. Nguồn: [SAP Help – The Document Concept](https://help.sap.com/docs/SAP_S4HANA_CLOUD/32da8359c8ee4e8b8e8c5e15cacba5aa/b19bce0a4e5f4256b101ed2be62fa94b.html?q=route+determination+Stock+Transport+Order).

### 1.1. Mục tiêu học tập

Sau bài, người học cần có thể:

- Chuẩn bị dữ liệu, controls và expected results trước khi post.
- Kiểm chứng GR với PO/item, stock category và valuation phù hợp.
- Kiểm chứng GI với source stock, reference, account assignment và consumption.
- Kiểm chứng transfer ở cả source và target, không chỉ tổng plant.
- Đọc material document, accounting document và các follow-on.
- Thực hiện negative/reversal/retest theo một kịch bản có kiểm soát.
- Phân biệt PASS, FAIL, BLOCKED và chưa kiểm chứng.
- Ghi bằng chứng để đồng nghiệp tái hiện kết quả.

### 1.2. Phạm vi và giả định

Bài dùng standard stock trong SAP Inventory Management (MM-IM) làm nền. Quy trình thực tế có thể liên quan QM, WM/EWM, PP, FI/CO, special stock hoặc integration; các nhánh đó phải bổ sung tiêu chí theo đúng thiết kế.

Tên app và feature scope phụ thuộc edition/release. Bài không mặc định mọi Fiori app có cùng capabilities với Post Goods Movement (MIGO).

Tất cả dữ liệu thực hành, document aliases và snapshot trong bài là giả định. Không có thao tác trên SAP thật, không có chứng từ thực tế được tạo. Các bảng “expected” mô tả điều cần kiểm tra; “observed” chỉ được điền sau khi có bằng chứng.

### 1.3. Ba nghiệp vụ, ba câu hỏi khác nhau

| Nghiệp vụ | Câu hỏi chính |
|---|---|
| GR | Đã nhận đúng hàng, quantity, reference và stock category chưa? |
| GI | Đã xuất đúng source stock, purpose và cost object chưa? |
| Transfer posting/stock transfer | Quantity/key/category đã chuyển đúng từ nguồn sang đích chưa? |

Một transfer cùng plant có thể không tạo FI posting trong baseline. Vì vậy tiêu chí “phải có accounting document cho mọi test” sẽ làm test sai ngay từ expected result.

Ngược lại, một valuated GI thiếu accounting effect expected cần được điều tra. Không lấy việc stock quantity đã giảm làm bằng chứng duy nhất.

## 2. Thiết kế bằng chứng trước khi chạy

### 2.1. Cố định bộ khóa

Mẫu đầu mỗi test:

~~~text
Test ID và requirement:
System/client hoặc tenant:
Edition/release:
App/transaction/API:
User/role:
Posting date và document date:
As-of snapshot:

Material:
Plant / storage location:
Batch/serial nếu có:
Stock type:
Special stock và object key nếu có:
Valuation type nếu có:
Base UoM / entry UoM / conversion:
Price control, price unit, currency:

Reference:
PO/item, reservation/item, order, delivery hoặc material document:
Source / target:
Account assignment:
~~~

Không điền “same as previous test” cho các bộ khóa quan trọng nếu kết quả cần review độc lập. Có thể dẫn một data-set ID, nhưng data set ấy phải rõ version và nội dung.

### 2.2. Chốt expected ở ba lớp

| Lớp | Ví dụ expected |
|---|---|
| Logistics | Source/target quantity, stock type và reference |
| Accounting/controlling | Inventory/offsetting amount, currency, cost object hoặc không có FI theo baseline |
| Process | PO history, reservation withdrawal, warehouse/quality follow-on và cancellation link |

Expected phải được tính từ requirement, dữ liệu và controls đã xác nhận. Không đợi hệ trả kết quả rồi chỉnh expected cho giống observed.

Ví dụ receipt PO vào QI:

~~~text
Expected quantity:
QI tăng 20 EA, unrestricted không tăng ở bước GR

Expected value:
Inventory tăng theo valuation của ca nếu GR valuated

Expected reference:
Material document gắn đúng PO/item

Expected process:
PO history ghi nhận receipt đúng item
Quality follow-on theo setup, nếu có
~~~

Nếu receipt thẳng vào consumption, expected phải khác. Không sao chép expected stock receipt cho PO có account assignment trực tiếp.

### 2.3. Chọn kênh thực hiện phù hợp

SAP có các app cho receipt PO, inbound delivery, production order, other receipt, stock management và transfers. Bảng so sánh feature của từng app là điểm tra cứu scope, không nên suy từ app này sang app khác. Nguồn: [SAP Help – Feature Comparison for Goods Movement](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/91b21005dded4984bcccf4a69ae1300c/de29287f0c0840caacbbc6f79c8d6242.html).

Ví dụ công cụ có thể dùng theo release:

| Mục tiêu | Điểm bắt đầu thường gặp |
|---|---|
| GR có reference PO | Post Goods Receipt for Purchasing Document hoặc MIGO |
| GI/transfer theo nghiệp vụ hỗ trợ | MIGO hoặc app chuyên dụng phù hợp |
| Xem movement đã post | Material Documents Overview/material document display |
| Xem stock trước/sau | Stock – Single Material hoặc stock overview phù hợp |
| Xem FI/CO effect | Accounting document/journal/cost object display |
| Xem reference status | PO history, reservation, order hoặc delivery |
| Warehouse/quality follow-on | App của quy trình tích hợp tương ứng |

SAP mô tả Post Goods Movement hỗ trợ nhiều nhóm nghiệp vụ, gồm receipt, issue, transfer, return và một số adjustments. Tuy vậy vẫn phải kiểm tra feature scope và authorization của môi trường cụ thể. Nguồn: [SAP Help – Post Goods Movement](https://help.sap.com/docs/SAP_S4HANA_CLOUD/32da8359c8ee4e8b8e8c5e15cacba5aa/38b1ba53422bb54ce10000000a174cb4.html?q=batch+management).

### 2.4. Dữ liệu trước phải đủ chi tiết

Ghi stock theo từng bucket liên quan:

| Material | Plant | SLoc | Stock type | Batch/special stock | Quantity | UoM |
|---|---|---|---|---|---:|---|
| Theo test | Theo test | Source | Unrestricted/QI/blocked | Theo scope | Giá trị trước | Unit |
| Theo test | Theo test | Target | Loại đích | Theo scope | Giá trị trước | Unit |

Nếu chỉ ghi tổng plant, test transfer có thể bỏ sót nguồn–đích bị đảo. Nếu chỉ ghi unrestricted, test GR vào QI có thể bị báo thiếu nhầm.

Value snapshot cần có valuation scope, currency và thời điểm. Không lấy một báo cáo value của kỳ trước ghép với quantity hiện tại.

### 2.5. Quản lý dữ liệu dùng chung và test chạy đồng thời

Khi nhiều người dùng cùng material/stock bucket, biến động ngoài test có thể làm before/after không khớp.

Cần một trong các cách phù hợp:

- Dùng data set được phân công riêng.
- Đặt khoảng thời gian kiểm chứng và đối chiếu toàn bộ movements trong khoảng ấy.
- Ghi các posting xen giữa và tính vào reconciliation.
- Dùng batch/object key riêng khi thiết kế cho phép.

Không tự xóa hoặc reverse posting của người khác để đưa test data về số mong muốn.

Nếu không tách được biến động ngoài test, ghi BLOCKED hoặc giới hạn của kết luận; không tuyên bố FAIL của chức năng chỉ từ subtotal khác expected.

## 3. Chuẩn bị preconditions

### 3.1. Material và tổ chức

Xác nhận:

- Material tồn tại và mở rộng đúng plant/SLoc theo setup.
- UoM/conversion đúng.
- Batch/serial profile và dữ liệu liên quan đã sẵn sàng nếu dùng.
- Stock type/special stock/valuation type phù hợp.
- Material có quantity/value update đúng phạm vi.
- Price control/price unit và accounting data phù hợp.
- Company code/plant/valuation area được hiểu đúng.

Nếu hệ cho tự tạo SLoc data trong một số luồng, không mặc định mọi test đều phải tạo thủ công. Điều cần kiểm chứng là precondition thực tế đủ cho transaction và cập nhật đúng.

### 3.2. Reference nghiệp vụ

| Reference | Các điểm cần xác nhận |
|---|---|
| PO/item | Đúng material, plant, quantity/open quantity, GR controls, delivery status |
| Reservation/item | Movement allowed, source, required/withdrawn quantity, account assignment |
| Production/process order | Trạng thái cho phép, component/reservation, backflush và cost assignment |
| Delivery | Đúng delivery/item, goods movement status, warehouse process |
| Material document | Đúng original/year/item và cancellation/follow-on status |

Không chỉ xác nhận số chứng từ tồn tại. Reference có thể thuộc item khác hoặc đã được xử lý đủ/hủy.

### 3.3. Tài chính, CO và kỳ posting

Kiểm tra các điều kiện liên quan:

- Posting period phù hợp cho MM/FI và ngày dùng trong test.
- Automatic account determination có mapping cần thiết.
- G/L và account assignment object tồn tại, hợp lệ theo luồng.
- Cost center/order/project thuộc scope hợp lệ.
- Authorization đọc/post/cancel tương ứng.
- Currency và valuation assumptions đã ghi.

Nếu test bị chặn vì period đóng hoặc thiếu role, đó có thể là precondition chưa đạt. Muốn phân loại là defect của chức năng phải đối chiếu requirement và setup được kỳ vọng.

### 3.4. Stock và kiểm soát negative stock

Khi test thiếu stock, ghi rõ hệ/case có cho phép negative stock hay không, ở các cấp và loại stock nào liên quan.

Một expected “GI vượt stock phải bị từ chối” chỉ đúng khi controls của test yêu cầu như vậy. Nếu dữ liệu cho phép negative stock, observed khác không tự chứng minh chương trình sai.

Không bật negative stock để vượt một test bị thiếu dữ liệu. Nếu cần khảo sát nhánh negative stock, tạo một test case riêng có requirement và expected valuation rõ ràng.

### 3.5. Phạm vi tích hợp

Trước khi post, xác định có kỳ vọng:

~~~text
Inspection lot / usage decision?
Warehouse request/task/delivery?
Reservation/order update?
PO history update?
Accounting/CO postings?
Output/slip/label?
Event hoặc callback sang hệ khác?
~~~

Chỉ kiểm các follow-on thực sự thuộc setup. Không đánh FAIL vì không có inspection lot nếu ca không kích hoạt QM; cũng không bỏ qua warehouse evidence nếu requirement là putaway hoàn tất.


## 4. Kiểm chứng goods receipt

### 4.1. Trước khi post GR

Với PO stock receipt, đọc PO/item và đối chiếu hàng nhận:

~~~text
Đúng supplier/reference?
Đúng item/material/plant?
Quantity nhận lần này là bao nhiêu, UoM nào?
Receipt vào SLoc/stock type nào?
Có batch/serial/shelf-life data cần nhập không?
GR valuated hay non-valuated?
Có account assignment trực tiếp không?
Có receipt/reversal đã tồn tại cho lần nhận này chưa?
~~~

Không nhận toàn bộ quantity hệ đề xuất nếu hàng thực tế mới giao một phần. Đề xuất từ open quantity là dữ liệu hỗ trợ, không thay chứng từ giao nhận.

### 4.2. Chọn đúng quantity, item và target

Khi reference PO có nhiều item, chỉ nhận các item thuộc phạm vi giao nhận/test. Nếu một item cần split quantity sang nhiều SLoc/batch, expected phải ghi từng phần và tổng.

Ví dụ độc lập:

~~~text
PO item 10: còn nhận 30 EA
Lần này thực tế nhận 20 EA

Expected:
Receipt lần này = 20 EA
Không tự post 30 EA chỉ vì hệ đề xuất 30
Phần còn lại được theo dõi theo PO controls/status
~~~

Nếu dùng BOX và base EA, phải ghi conversion. Quantity của material document ở entry unit và base unit đều cần khớp với expected.

### 4.3. Kiểm tra trước posting và ghi khóa chứng từ

Thực hiện kiểm tra dữ liệu theo chức năng app. Phân biệt:

- Error chặn nghiệp vụ.
- Warning cho phép tiếp tục nhưng cần có expected handling.
- Thông tin xác nhận kiểm tra.
- Thông báo đã post kèm document key.

Sau khi post, lưu material document number, year và item. Nếu có nhiều item hoặc nhiều follow-on, ghi đủ khóa liên quan.

Không coi bước Check/Validate là đã có posted stock. Ngược lại, nếu Post bị timeout mà chưa rõ kết quả, phải tìm chứng từ trước khi gửi lại để tránh duplicate.

### 4.4. Đọc lại material document

Kiểm tra ít nhất:

| Thuộc tính | Expected |
|---|---|
| Movement/reference | Đúng nghiệp vụ và PO/item |
| Material/plant/SLoc | Đúng target |
| Stock type | Unrestricted/QI/blocked đúng ca |
| Quantity/UoM | Đúng amount đã nhận, conversion đúng |
| Batch/serial | Đúng bộ dữ liệu yêu cầu |
| Posting date | Đúng kỳ/ngày test |
| Account assignment | Đúng nếu item thuộc luồng trực tiếp |
| Cancellation | Chưa bị hủy ngoài kế hoạch |

Không dừng ở success message. Một posting thành công vào sai SLoc vẫn là FAIL về business result.

### 4.5. Kiểm stock và PO history

SAP hướng dẫn đối chiếu stock trước/sau GR, mở material document/process flow và kiểm PO reference; với valuated GR còn có accounting document. PO history được cập nhật theo receipt của item. Nguồn: [SAP Learning – Posting a Goods Receipt for Stock Material](https://learning.sap.com/courses/business-processes-in-sap-s-4hana-sourcing-and-procurement/posting-a-goods-receipt-for-stock-material_ed2c23f1-b874-4f21-8b87-f6063bde0dd4).

Trong kiểm chứng:

~~~text
Delta stock bucket đích
= Quantity sau − Quantity trước
= Net receipt vào bucket trong cùng khoảng thời gian
~~~

Với partial receipt, đọc remaining delivery quantity cùng current PO quantity và completion indicators. Không dùng một cờ hoàn tất làm bằng chứng số học rằng nhận đủ.

Nếu stock không tăng trong bucket dự kiến, tìm bucket thực tế và account assignment trước khi post thêm.

### 4.6. Kiểm value theo luồng

Với baseline valuated stock, cùng giá/currency:

~~~text
Expected:
Dr Inventory
    Cr GR/IR
~~~

Cần xác nhận amount/account thực tế theo valuation. Với standard price khác PO price có thể có price difference; với V cần xét stock value/MAP và các điều kiện. Không mặc định quantity × PO price luôn bằng inventory account amount.

Nếu receipt non-valuated hoặc direct consumption, expected FI/stock phải theo controls ấy. Việc không có stock account posting có thể là đúng đối với nhánh được thiết kế.

### 4.7. Kết luận GR có giới hạn

Một GR PASS có thể kết luận:

~~~text
Receipt đã post đúng PO/item, quantity, target và valuation
theo requirement; các updates trong scope đã được đối chiếu.
~~~

Nó không tự chứng minh:

- Invoice đã post.
- GR/IR đã cleared.
- Supplier đã được thanh toán.
- Hàng đã hoàn tất quality/putaway.
- Mọi item khác của PO đã hoàn tất.

Nếu requirement bao gồm quality hoặc warehouse completion, phải bổ sung bằng chứng tương ứng.

## 5. Kiểm chứng goods issue

### 5.1. Xác định planned, unplanned hay tự động

Trước khi issue, biết nguồn tạo nhu cầu:

| Nhánh | Reference cần theo dõi |
|---|---|
| Planned GI | Reservation/delivery/order theo quy trình |
| Unplanned GI | Purpose và account assignment rõ ràng |
| Backflush | Confirmation/process tạo GI và movement tự động |
| GI từ special stock | Owner/object key và valuation riêng |

Đừng kiểm quantity đã giảm mà bỏ qua requirement cập nhật reservation hoặc charge order.

### 5.2. Planned GI với reservation

SAP mô tả GI có reference reservation giúp đề xuất dữ liệu và cập nhật withdrawn quantity; reservation item phải có Movement Allowed. Final Issue cũng cần đọc theo việc đã xuất đủ hoặc không còn kỳ vọng phần còn lại. Nguồn: [SAP Learning – Posting Goods Issue with Reference](https://learning.sap.com/courses/inventory-management-in-sap-cloud-erp/posting-goods-issue-with-reference-1), [SAP Learning – Creating Manual Reservations](https://learning.sap.com/courses/inventory-management-and-physical-inventory-in-sap-s-4hana/creating-manual-reservations).

Expected cho partial GI:

~~~text
Reservation yêu cầu: 12 EA
Withdrawn trước: 0
GI test: 8 EA

Expected withdrawn: 8 EA
Expected remaining theo nhu cầu: 4 EA nếu còn cần
Final Issue không được đặt ngoài ý định
~~~

Nếu post một unplanned GI 8 EA thay vì reference reservation, stock/CO có thể thay đổi nhưng reservation vẫn chưa phản ánh như requirement. Test đó không PASS chỉ vì quantity giảm đúng.

### 5.3. GI cho order và backflush

SAP phân biệt planned GI với dependent reservation, unplanned GI cần order account assignment và backflush được ghi khi confirmation theo setup. Nguồn: [SAP Learning – Posting a Goods Issue with Reference](https://learning.sap.com/courses/inventory-management-and-physical-inventory-in-sap-s-4hana/posting-a-goods-issue-with-reference).

Nếu component đã backflush qua confirmation, không post manual GI lần nữa cho cùng consumption mà chưa xác nhận có thiếu thực sự.

Kiểm chứng nên đọc:

- Component/reservation đúng.
- Goods movement đã tạo tự động hay chưa.
- Có failed movement/reprocessing nào trong scope.
- Quantity và cost đã charge đúng order.
- Trạng thái confirmation và reversal liên quan.

Một confirmation thành công ở lớp PP chưa đủ để bỏ qua việc kiểm GI expected, nhất là khi có cơ chế xử lý lỗi follow-on.

### 5.4. Source stock phải đúng bucket

Xác nhận plant/SLoc, batch, stock type, special stock và available quantity theo control test. Hàng ở SLoc khác hoặc đang QI không tự đáp ứng source unrestricted của test.

Ví dụ:

~~~text
SLoc B unrestricted = 4 EA
Plant tổng = 80 EA
GI yêu cầu từ B = 5 EA
~~~

Nếu negative stock bị cấm trong scope và không có cơ chế sourcing khác, expected là không post thành công từ bucket B. Tổng plant 80 EA không tự cho phép lấy 5 EA từ B.

Nếu hệ có stock determination hoặc batch determination, ghi actual source mà hệ chọn và đối chiếu đúng requirement. Đừng chỉ kiểm source mà người dùng dự kiến nhập.

### 5.5. Kiểm material document, FI và cost object

| Lớp | Kiểm chứng |
|---|---|
| Logistics | Source quantity giảm đúng, UoM và movement/reference đúng |
| FI | Inventory credit/offsetting debit đúng theo valuation và account determination |
| CO/account assignment | Cost center/order/project đúng, amount đúng |
| Process | Reservation/order/delivery status cập nhật theo luồng |
| Reversal | Nếu có, giữ reference và net effect đúng |

Với own valuated GI cho cost center trong mô hình đơn giản:

~~~text
Dr Consumption Expense, gắn cost center
    Cr Inventory
~~~

Đúng amount nhưng sai cost center vẫn là FAIL. Đúng cost center nhưng chọn movement type có ý nghĩa scrapping thay cho consumption cũng là FAIL nghiệp vụ.

### 5.6. Không lấy physical issue làm bằng chứng posting

Hàng được đưa ra khỏi kho không chứng minh đã post GI. Ngược lại, GI đã post không chứng minh hàng thật đã được giao đúng.

Kiểm chứng functional cần gắn chứng từ/logistics evidence theo scope. Nếu bài test chỉ xác minh hệ thống, ghi rõ giới hạn ấy; đừng kết luận kiểm kê vật lý đã khớp khi chưa có bằng chứng đếm/giao nhận.

## 6. Kiểm chứng transfer posting và stock transfer

### 6.1. Phải có cả source và target

Với transfer, ghi trước/sau cho cả hai đầu:

~~~text
Source before:
Target before:
Source after:
Target after:
Stock type/key trước và sau:
Total ở cấp tổng hợp liên quan:
~~~

Công thức baseline:

~~~text
Delta source = −Q
Delta target = +Q
Delta tổng source+target = 0
~~~

Đây là cho cùng material/UoM và transfer đơn giản. Chuyển material, plant, valuation type hoặc ownership cần bổ sung conversion/valuation tương ứng.

### 6.2. 311 cùng plant: quantity đúng ở từng SLoc

Giả định cùng material/valuation type, own stock, không thay đổi giá trị:

~~~text
Trước: A = 30 EA, B = 10 EA
311: chuyển 8 EA A → B
Sau: A = 22 EA, B = 18 EA
Tổng = 40 EA, không đổi
~~~

Nếu observed A = 38, B = 2 thì tổng vẫn 40 nhưng nguồn–đích bị đảo. Chỉ kiểm total plant sẽ bỏ sót lỗi.

SAP mô tả transfer cùng plant giữa SLoc thường không đổi value; nếu split valuation và đổi valuation type, accounting effect có thể xuất hiện. Nguồn: [SAP Help – Stock Transfers From Storage Location to Storage Location](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/91b21005dded4984bcccf4a69ae1300c/a464bd534f22b44ce10000000a174cb4.html?q=stock%252520transfer).

Expected “không có FI” phải gắn với baseline này, không dùng như quy tắc tuyệt đối cho mọi transfer.

### 6.3. 321: category đổi, receipt mới không tăng

Ví dụ chuyển 12 EA QI sang unrestricted:

~~~text
QI giảm 12
Unrestricted tăng 12
Total quantity không đổi
Total value không đổi trong baseline cùng valuation
~~~

Mã 321 có nghĩa release từ quality inspection stock; cần thực hiện qua cơ chế chất lượng phù hợp nếu material/process yêu cầu. Nguồn: [SAP Help – The Movement Type Concept](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/91b21005dded4984bcccf4a69ae1300c/1663bd534f22b44ce10000000a174cb4.html).

Không đếm dòng chuyển category như thêm 12 EA mua mới. Cũng không đánh FAIL chỉ vì không có vendor/PO invoice mới cho bước ấy.

### 6.4. Transfer hai bước

Nếu thủ tục có stock trung gian, phải kiểm cả giai đoạn chưa hoàn tất:

~~~text
Removal đã post
→ source giảm
→ quantity ở stock in transfer/transit theo luồng
→ putaway/receipt target
→ quantity trung gian giảm, target usable bucket tăng
~~~

Không mặc định removal và receipt diễn ra cùng thời điểm. Nếu mới hoàn tất một phần, expected phải giữ quantity còn lại ở bucket trung gian.

Không dùng báo cáo chỉ hiển thị unrestricted để kết luận mất stock. Cũng không tự post receipt thứ hai nếu follow-on đã tồn tại nhưng chưa refresh/integrate.

### 6.5. Khác plant, material hoặc ownership

Khi scope thay đổi:

- Plant transfer: đọc valuation areas, source/target price và FI.
- Material-to-material: đọc hai material keys và conversion.
- Valuation-type transfer: đọc source/target valuation type.
- Consignment → own stock: đọc owner, liability và valuation.
- Subcontracting provision: đọc stock ở supplier, không nhầm với consumption.

Đây là các nhánh test riêng. Không sửa data set chuẩn cùng plant rồi giữ nguyên expected “quantity/value tổng không đổi” cho mọi trường hợp.

### 6.6. Kiểm traceability của transfer

Bộ bằng chứng cần có:

~~~text
Material document/year/item
Transaction/movement type
Source material/plant/SLoc/category
Target material/plant/SLoc/category
Quantity/UoM và conversion
Batch/special stock/valuation type
Accounting document nếu expected
Reference tới bước removal/receipt/cancellation nếu có
~~~

Nếu UI hiển thị nhiều dòng source/target, tính net theo bucket. Không cộng quantity tuyệt đối của cả hai đầu rồi báo lượng đã chuyển gấp đôi.

## 7. Negative test và cancellation

### 7.1. Negative test cần expected “không có tác động”

Một test bị hệ từ chối chỉ PASS khi từ chối đúng điều kiện và không để lại business effect ngoài expected.

Ví dụ:

| Ca | Setup/điều kiện | Expected |
|---|---|---|
| GI vượt source stock | Negative stock không cho phép trong scope | Error/rejection phù hợp, không có posted GI |
| Thiếu account assignment bắt buộc | GI yêu cầu cost center/order | Không post khi chưa đủ dữ liệu |
| Reservation không Movement Allowed | Planned GI theo reservation | Không xử lý như reservation hợp lệ |
| GR vượt tolerance | PO/tolerance đã xác định | Hành vi đúng policy, không suy từ con số mặc định |
| Batch/serial thiếu hoặc sai | Material yêu cầu dữ liệu tương ứng | Xử lý đúng control |
| Period không cho post | Ngày test nằm ngoài kỳ được phép | Không tạo posting trái expected |
| User thiếu quyền | Role test có scope rõ | Không thực hiện action ngoài quyền |
| Wrong reference | PO/item/order không phù hợp | Error hoặc result đúng validation đã thiết kế |

Không cần chạy mọi dòng nếu không liên quan requirement. Chọn negative tests có khả năng làm sai quantity/value/reference thật.

### 7.2. Ghi lỗi đủ để chẩn đoán

Lưu:

- Input đã dùng.
- Message class/number hoặc mã lỗi khi có.
- Message text và field/item liên quan.
- Thời điểm, user và app/interface.
- Business document đã tạo hay chưa.
- Stock/value trước và sau.
- Reference trạng thái sau lỗi.
- Expected reason và observed reason.

Nếu test mục tiêu “thiếu stock” nhưng bị chặn trước vì thiếu quyền, kết quả là BLOCKED cho test thiếu stock. Không đánh PASS chỉ vì “không post được”.

### 7.3. Cảnh báo không phải lỗi chặn

Một warning có thể vẫn cho phép post. Expected cần nói rõ người kiểm chứng phải làm gì và kết quả nào được phép.

Không đổi message severity để test chạy qua nếu không có requirement thay đổi control. Nếu hệ cảnh báo khác dự đoán, ghi observed và điều tra cấu hình.

Cũng không kết luận warning là không có business effect: nếu người dùng tiếp tục Post, có thể đã tạo chứng từ hợp lệ.

### 7.4. Cancellation cần original key

SAP khuyến nghị cancellation có reference tới material document gốc khi có thể; reversal nhập tay không reference có thể xác định lại value theo điều kiện hiện tại. Nguồn: [SAP Help – Cancelling a Material Document](https://help.sap.com/docs/SAP_ERP_SPV/96bf9ad642cf4b26a29595e3d573fb8c/4963bd534f22b44ce10000000a174cb4.html).

Test cancellation cần kiểm:

~~~text
Đúng original/year/item
Đúng quantity/phạm vi bị hủy
Cancellation document được tạo
Original–cancellation link
Quantity net và value/accounting net
Reference status sau cancellation
Follow-on constraints
~~~

Không chỉ post một movement ngược có cùng quantity rồi gọi là đã hủy đúng chứng từ.

### 7.5. Reversal và retest là hai hành động khác nhau

Ví dụ issue nhập nhầm 6 EA thay vì 4:

~~~text
Original GI 6
→ cancellation đúng original, đảo 6
→ posting mới đúng 4

Net consumption = 6 − 6 + 4 = 4
~~~

Retest không có nghĩa gửi lại original request 6 EA. Nó cần sửa đúng input và dùng current baseline sau cancellation.

Nếu đã có follow-on khiến cancellation không được phép theo luồng, ghi BLOCKED/FAIL phù hợp và xử lý reference theo quy trình. Không tạo receipt bù tùy ý để “reset” test data.

### 7.6. Không hủy lịch sử để reset

Bài kiểm chứng có thể cần hoàn nguyên tác động, nhưng mọi action phải giữ traceability. Một data set sau reversal không giống “chưa từng có posting” về lịch sử.

Khi chạy lại test:

- Dùng test execution ID mới.
- Ghi stock/reference baseline mới.
- Giữ document keys của lần cũ.
- Chỉ reverse các chứng từ thuộc phạm vi được giao.
- Đối chiếu net effect sau cleanup.

Không dùng initial entry hoặc manual journal để làm số dư giống đầu ca mà bỏ qua original documents.


## 8. Ca kiểm chứng tổng hợp VER-GIT-01

### 8.1. Dữ kiện độc lập

Ca mô phỏng này tạo bộ dữ liệu riêng để người học lập expected và yêu cầu evidence. Nó không lấy trạng thái từ một ca khác.

| Thuộc tính | Giá trị giả định |
|---|---|
| Company code / plant | C710 / P710 |
| Material | MAT-VERIFY-71 |
| Storage locations | A710 và B710 |
| UoM | EA, entry = base, không conversion trong ca chính |
| Price control | S |
| Standard price | 80.000 VND/EA, price unit 1 EA |
| Special stock / split valuation | Không |
| PO/item | 4500077100 / 10 |
| PO quantity/price | 30 EA × 80.000 VND/EA |
| PO ordered goods value | 2.400.000 VND |
| Receipt | Valuated stock receipt, cho phép partial receipt |
| Cost center | CC7101, hợp lệ cho ca |
| Negative stock | Không được phép ở source bucket của GI test |
| Posting period/user | Đủ điều kiện cho positive tests |
| Tax/freight/FX | Bỏ qua |
| Price change/invoice/closing postings | Không có trong scope |
| Warehouse integration | Không có follow-on ngoài IM trong ca |
| Quality | QI stock được quản lý trong IM; không có inspection lot/QM process bắt buộc trong ca |

Tất cả quyết định nhận hàng, đổi stock category và xuất dùng trong ca được giả định có bằng chứng nghiệp vụ phù hợp. Trong hệ có QM/EWM thật, phải thay giả định bằng controls và bằng chứng của quy trình tương ứng.

### 8.2. Snapshot T0

| Bucket | Quantity |
|---|---:|
| A710 unrestricted | 50 EA |
| B710 unrestricted | 0 EA |
| A710 QI | 0 EA |
| Blocked/special stock khác | 0 EA |
| Tổng own valuated stock | 50 EA |

~~~text
Expected opening stock value = 50 × 80.000 = 4.000.000 VND
PO receipt trước test = 0 EA
PO còn giao theo dữ kiện đầu = 30 EA
Cost center consumption trong execution này = 0
~~~

Trước khi chạy thật, phải lưu observed T0. Nếu observed không đúng data set và chưa giải thích được, không tiếp tục dùng các con số expected như thể baseline đã đạt.

### 8.3. Chuỗi test

| Test | Hành động theo mô hình | Mục tiêu |
|---|---|---|
| T1 | GR 101, 20 EA từ PO vào QI tại A710 | Partial receipt, target category, PO/FI linkage |
| T2 | Transfer 321, 15 EA QI → unrestricted tại A710 | Category delta, total không tăng |
| T3 | Transfer 311, 10 EA unrestricted A710 → B710 | Source/target và không FI trong baseline |
| T4 | GI 201, 6 EA từ B710 cho CC7101 | Stock decrease và cost assignment |
| T5 | Negative test: thử GI 5 EA từ B710 khi chỉ còn 4 EA | Không cho source âm, không tạo posted GI |
| T6 | GR 101, 10 EA còn lại vào unrestricted A710 | Receipt phần còn lại, PO net receipt đủ |
| T7 | Cancel toàn bộ GI T4 bằng reference gốc | Reversal link, quantity/value đảo |
| T8 | GI đúng thay thế, 4 EA từ B710 cho CC7101 | Retest/correction và net consumption |

T4 cố ý dùng quantity sai so với dữ kiện nghiệp vụ cuối được xác nhận: actual consumption cần ghi nhận chỉ 4 EA. T7/T8 là nhánh correction trong môi trường dữ liệu học tập.

T5 là negative test, không biểu đạt một nhu cầu xuất vật lý mới. Expected là không tạo tác động stock/cost. Nếu nó post được ngoài expected, phải dừng chuỗi và xử lý trạng thái thực tế; không tiếp tục bảng còn lại như thể T5 bị từ chối.

### 8.4. Expected balances

| Sau test | A unrestricted | B unrestricted | QI tại A | Total EA | Stock value VND |
|---|---:|---:|---:|---:|---:|
| T0 | 50 | 0 | 0 | 50 | 4.000.000 |
| T1 | 50 | 0 | 20 | 70 | 5.600.000 |
| T2 | 65 | 0 | 5 | 70 | 5.600.000 |
| T3 | 55 | 10 | 5 | 70 | 5.600.000 |
| T4 | 55 | 4 | 5 | 64 | 5.120.000 |
| T5 | 55 | 4 | 5 | 64 | 5.120.000 |
| T6 | 65 | 4 | 5 | 74 | 5.920.000 |
| T7 | 65 | 10 | 5 | 80 | 6.400.000 |
| T8 | 65 | 6 | 5 | 76 | 6.080.000 |

Stock value dùng standard price cố định theo giả định, không thay accounting/valuation readback thực tế.

### 8.5. T1: kiểm GR 20 EA vào QI

Trước: T0 đạt.

Expected:

~~~text
PO/item reference = 4500077100 / 10
Receipt quantity = 20 EA
Target = P710 / A710 / QI
Unrestricted giữ 50 EA
QI tăng 20 EA
Total tăng từ 50 lên 70 EA

Expected goods value = 1.600.000 VND
Dr Inventory 1.600.000
    Cr GR/IR 1.600.000

PO history receipt net = 20 EA
Phần chưa giao theo dữ kiện = 10 EA
~~~

Observed cần thu:

| Evidence | Nội dung phải đối chiếu |
|---|---|
| Material document | Number/year/item, 101, PO/item, 20 EA, QI, A710 |
| Stock snapshot | QI 20, unrestricted 50, total 70 |
| Accounting document | Inventory/GRIR đúng amount/currency |
| PO history | Đúng item và receipt reference |
| User/date | Đúng execution và posting period |

Nếu GR vào unrestricted thay vì QI, total/value có thể vẫn đúng nhưng T1 FAIL về target category. Không đánh PASS rồi dùng 322 để sửa mà không ghi defect/correction.

### 8.6. T2: category transfer 15 EA

Expected:

~~~text
QI: 20 → 5 EA
A unrestricted: 50 → 65 EA
Total: 70 EA, không đổi
Value: 5.600.000 VND, không đổi trong baseline
Không có receipt mới từ supplier
Không có FI posting mới theo baseline
~~~

Observed cần chứng minh source QI và target unrestricted trong material document/stock buckets. Nếu chỉ nhìn unrestricted tăng 15 mà không kiểm QI giảm, test chưa đủ.

Nếu hệ đích thực tế có QM-managed process, phải dùng luồng stock posting chất lượng phù hợp. Không sử dụng giả định “không QM” của ca để bypass control thật.

### 8.7. T3: SLoc transfer 10 EA

Expected:

~~~text
A unrestricted: 65 → 55 EA
B unrestricted: 0 → 10 EA
QI tại A giữ 5 EA
Plant total giữ 70 EA
Value giữ 5.600.000 VND
~~~

Kiểm cả hai SLoc và material document source/target. Test không PASS chỉ vì plant total vẫn 70.

Không kỳ vọng accounting document trong baseline cùng material/valuation type. Nếu observed có FI effect, đọc lại valuation dimensions hoặc control trước khi gọi là lỗi.

### 8.8. T4: GI 6 EA cho CC7101

Expected:

~~~text
Source = B710 unrestricted
Quantity = 6 EA
B: 10 → 4 EA
Total: 70 → 64 EA
Issue value = 6 × 80.000 = 480.000 VND

Dr Consumption Expense, CC7101 480.000
    Cr Inventory 480.000
~~~

Lưu original material document/year/item và accounting document để dùng cho T7. Không chỉ ghi alias T4 nếu thực hiện trên hệ thật.

Sai cost center hoặc source SLoc là FAIL dù quantity/value tổng đúng.

### 8.9. T5: GI 5 EA khi source chỉ còn 4

Precondition đặc biệt:

~~~text
B710 unrestricted observed phải là 4 EA
Negative stock không được phép cho bucket này
Không có sourcing/stock determination chuyển sang bucket khác
Không có movement đồng thời làm thay đổi baseline
~~~

Expected:

- Giao dịch bị chặn theo control thiếu stock.
- Không có posted material document cho yêu cầu T5.
- Không có accounting/cost posting của T5.
- B vẫn 4 EA, total vẫn 64 EA và stock value giữ nguyên.

Lưu message và kiểm chứng không có side effect. Nếu message là lỗi quyền hoặc period, T5 BLOCKED đối với mục tiêu thiếu stock.

Nếu app/API timeout, chưa được kết luận T5 bị từ chối. Phải tìm chứng từ và stock delta theo execution key trước khi retry.

### 8.10. T6: nhận 10 EA còn lại

Expected:

~~~text
Target = A710 unrestricted
Quantity = 10 EA
A: 55 → 65 EA
QI giữ 5 EA
Total: 64 → 74 EA
Inventory tăng 800.000 VND
PO net receipt = 20 + 10 = 30 EA
~~~

Kiểm PO history có hai receipt còn hiệu lực tương ứng. Không đếm transfer T2/T3 là receipt thêm của PO.

PO nhận đủ trong scope không chứng minh invoice/payment đã xong. Expected GR/IR trong mô hình còn phản ánh receipt khi chưa có invoice.

### 8.11. T7/T8: hủy và post lại đúng quantity

T7:

~~~text
Reference chính xác original T4
Reverse 6 EA vào B710
B: 4 → 10 EA
Total: 74 → 80 EA
Inventory tăng lại 480.000 VND
Consumption CC7101 giảm lại 480.000 VND
~~~

T8:

~~~text
GI đúng 4 EA từ B710 cho CC7101
B: 10 → 6 EA
Total: 80 → 76 EA
Inventory giảm 320.000 VND
Consumption CC7101 tăng 320.000 VND
~~~

Net consumption:

~~~text
6 − 6 + 4 = 4 EA
480.000 − 480.000 + 320.000 = 320.000 VND
~~~

Không cộng T4 và T8 thành 10 EA tiêu thụ, vì T4 đã bị T7 hủy đầy đủ.

### 8.12. Reconciliation cuối ca

Quantity:

~~~text
Opening = 50 EA
Net GR = 20 + 10 = 30 EA
Net GI = 6 − 6 + 4 = 4 EA
Transfer category/location net tại plant = 0
Negative T5 = 0

Closing = 50 + 30 − 4 = 76 EA
~~~

Bucket cuối:

~~~text
A unrestricted = 65 EA
B unrestricted = 6 EA
QI tại A = 5 EA
Tổng = 76 EA
~~~

Value:

~~~text
Opening inventory = 4.000.000
GR inventory tăng = 2.400.000
Net GI = 320.000
Closing inventory = 6.080.000 VND
~~~

Expected scope kế toán:

- Inventory cuối 6.080.000 theo mô hình.
- Net consumption CC7101 là 320.000.
- GR/IR có receipt credits tổng 2.400.000 nếu chưa có posting khác.
- Chưa có invoice/payment trong dữ kiện.

Các số FI là expected. Khi chạy thật phải đọc accounting/valuation scope, không điền observed bằng phép tính.

### 8.13. Mẫu kết quả execution

| Test | Expected chính | Observed/evidence | Kết quả |
|---|---|---|---|
| T1 | QI +20, PO reference, value +1,6 triệu | Chưa chạy | NOT RUN |
| T2 | QI −15, unrestricted +15, total/value giữ | Chưa chạy | NOT RUN |
| T3 | A −10, B +10, total/value giữ | Chưa chạy | NOT RUN |
| T4 | GI 6, CC7101, value −480.000 | Chưa chạy | NOT RUN |
| T5 | Từ chối đúng control, không side effect | Chưa chạy | NOT RUN |
| T6 | GR 10, PO receipt net 30 | Chưa chạy | NOT RUN |
| T7 | Hủy T4, quantity/value đảo đúng | Chưa chạy | NOT RUN |
| T8 | GI đúng 4, net cuối 76 EA | Chưa chạy | NOT RUN |

Bảng cố ý để NOT RUN vì đây là tài liệu học tập. Không có bằng chứng tenant để tuyên bố PASS thực tế.


## 9. Khi kiểm chứng qua API hoặc hệ tích hợp

### 9.1. Giữ cùng business assertions cho các kênh

Dù post qua app, mobile, API hay interface, vẫn cần kiểm:

~~~text
Đúng business purpose/reference
Đúng material và source/target
Đúng quantity/UoM/stock category
Đúng valuation/account assignment
Đúng document và lifecycle
Không tạo duplicate ngoài ý định
~~~

Kênh nhập thay đổi không làm mất yêu cầu đối chiếu backend result.

Một UI field được nhập đúng chưa chứng minh payload interface đúng. Một payload nhìn đúng cũng chưa chứng minh backend đã post đúng. Cần liên kết input, response và document đọc lại.

### 9.2. GoodsMovementCode khác GoodsMovementType

Trong Material Documents API, GoodsMovementCode biểu đạt nhóm transaction như GR PO, GI hoặc transfer; GoodsMovementType là movement type ở item. Không gán hai trường như thể cùng một mã.

Ví dụ các tổ hợp minh họa theo nghiệp vụ được hỗ trợ:

| Mục đích | GoodsMovementCode | Item movement type minh họa |
|---|---|---|
| GR PO | 01 | 101 |
| GI | 03 | 201 trong ca cost center |
| Transfer posting | 04 | Movement type phù hợp với transfer |

Tài liệu API nêu tính bắt buộc/khả dụng của fields còn phụ thuộc code, movement type và reference type. Nguồn: [SAP Help – Create Material Documents](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/eb2a39dd0c124fed8252f684002d55e1/8bb0d08295044ee3af444b4f2a6e4457.html).

Không dùng mapping “03 = 201 cho mọi GI”; GI cho order, special stock hoặc mục đích khác cần movement/reference/data phù hợp.

### 9.3. Kiểm contract và response object

Trước khi test API:

- Xác định API/version và availability trong edition/release.
- Chọn operation/action đúng.
- Xác định required header/item/reference fields.
- Xác nhận authorization và communication setup.
- Biết request tạo material document hay follow-on object khác trong nhánh warehouse tương ứng.
- Xác định cách đọc lại object và status.

Tài liệu Create Material Documents có nhánh EWM control mà kết quả tạo delivery thay vì material document theo tham số/ngữ cảnh được mô tả. Vì vậy expected response object phải theo contract thực tế. Nguồn: [SAP Help – Create Material Documents](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/eb2a39dd0c124fed8252f684002d55e1/8bb0d08295044ee3af444b4f2a6e4457.html).

Một response không có material document chưa tự là FAIL nếu test đang đúng nhánh tạo delivery. Ngược lại, có delivery chưa chứng minh stock posting đã hoàn tất.

### 9.4. Timeout và retry

Tình huống:

~~~text
Request gửi thành công
Backend đã post
Client mất kết nối trước khi nhận response
Người dùng gửi lại cùng request
~~~

Nếu không kiểm trạng thái, có thể tạo duplicate receipt hoặc issue.

Thiết kế kiểm chứng retry cần:

1. Correlation/external reference và execution ID rõ.
2. Tìm request/backend result bằng cơ chế được hỗ trợ.
3. Đọc document/status và stock delta.
4. Xác định request cũ đã có tác động chưa.
5. Chỉ retry theo contract/idempotency design đã xác nhận.
6. Kiểm không có hai business postings cho một sự kiện.

Không tự cho rằng delivery note hoặc một text field là unique idempotency key nếu interface không bảo đảm điều đó.

### 9.5. Đồng bộ và warehouse completion

Có thể có các mốc:

~~~text
Request accepted
→ document được tạo
→ goods movement post
→ warehouse/quality follow-on
→ trạng thái được phản ánh về hệ gọi
~~~

Các mốc không phải lúc nào cũng đồng thời hoặc có cùng một document key.

Với EWM/warehouse flow, cần xác định evidence của receipt, putaway, bin/stock type và integration status theo requirement. Một ví dụ SAP Best Practices cho thấy hàng có thể ở stock type “unrestricted in putaway” và chưa available cho sale tới khi task putaway hoàn tất trong setup cụ thể. Nguồn: [SAP Help – Create Inbound Delivery for Production Order](https://help.sap.com/docs/s4hana-cloud-best-practices/produce-and-sell-standard-products-warehouse-managed-54v-br/create-inbound-delivery-for-production-order).

Không lấy một IM stock total làm bằng chứng mọi warehouse execution đã hoàn tất. Cũng không tạo thêm IM posting chỉ để trạng thái ở hệ gọi thay đổi nhanh hơn.

### 9.6. Đối soát hai phía

| Nguồn gọi | Backend | Cách kết luận |
|---|---|---|
| Success | Document/stock đúng | Có thể PASS nếu các assertions khác đạt |
| Error/timeout | Backend đã post | Kết quả giao tiếp cần xử lý; tránh retry tạo trùng |
| Success | Chỉ có delivery/chưa goods movement theo flow | Kiểm tiếp expected lifecycle |
| Pending | Backend chưa có tác động | Theo dõi queue/process trong thời gian đã quy định |
| Failed | Không có tác động, đúng lý do expected | Negative test có thể PASS |
| Success | Sai reference/cost object | FAIL nghiệp vụ dù transport/API thành công |

Cần phân biệt transport success, application acceptance và business completion trong báo cáo.

## 10. Mở rộng bộ test theo requirement thực tế

### 10.1. Các biến thể có ý nghĩa

| Biến thể | Vì sao cần test riêng |
|---|---|
| Standard price khác PO price | Inventory amount và price difference khác mô hình cùng giá |
| Moving average price | Stock value/MAP và stock coverage ảnh hưởng amount |
| Non-valuated GR | Không áp expected FI/stock valuation của valuated receipt |
| Direct consumption PO | Charge cost object thay vì tăng stock như ca stock purchase |
| Batch/serial | Cần đúng identification và traceability |
| Special stock | Owner/object key và valuation khác |
| Split valuation | Source/target valuation type có thể làm FI khác |
| Plant/company transfer | Scope accounting và state trung gian khác |
| QM-managed receipt | Inspection/usage decision và stock posting cần bằng chứng riêng |
| Warehouse integration | Delivery/task/bin và integration status |
| Cross-period correction | Posting dates/period/value handling cần kiểm tra |
| Custom movement/logic | Update control và downstream reporting/integration |

Không chạy lại nhiều quantity tương tự rồi gọi là bao phủ các biến thể trên. Chọn dữ liệu khiến logic khác nhau thật.

SAP mô tả S và V khác cách xử lý price variances; moving average displayed price còn có rounding. Expected amount cần theo valuation thực tế và tolerance làm tròn hợp lý. Nguồn: [SAP Help – Price Control](https://help.sap.com/docs/SAP_S4HANA_CLOUD_PE/af9ef57f504840d2b81be8667206d485/6a5eb6531de6b64ce10000000a174cb4.html).

### 10.2. UoM test phải có entry và base quantities

Ví dụ riêng:

~~~text
Entry UoM = BOX
Base UoM = EA
1 BOX = 10 EA
Input = 2 BOX

Expected:
Entry quantity = 2 BOX
Base quantity delta = 20 EA
~~~

Nếu observed stock tăng 2 EA, test FAIL về conversion/mapping dù quantity input ở UI là 2.

Nếu interface nhận base quantity còn UI nhận entry quantity, không so trực tiếp hai số 2 và 20 mà bỏ unit.

### 10.3. Multi-item và partial posting

Khi một request/document có nhiều item, cần expected theo từng item và expected behavior khi một item lỗi.

Không mặc định mọi app/API đều có cùng atomicity hoặc partial-processing behavior. Đọc contract và test cụ thể:

~~~text
Item 1 hợp lệ
Item 2 sai reference/thiếu field
Expected theo interface:
- Cả request bị từ chối?
- Hay có cơ chế xử lý từng phần?
Bằng chứng: document/items thực tế và errors trả về
~~~

Nếu chỉ một phần được post, retest phần lỗi phải tránh post lại phần đã thành công. Không kết luận “request fail” đồng nghĩa mọi item đều chưa có tác động.

### 10.4. Test concurrency

Ví dụ hai người cùng nhìn stock 10 EA rồi mỗi người issue 7 EA. Cần kiểm behavior thực tế theo locking/availability/negative-stock controls, không chỉ precheck trên màn hình.

Expected phải xác định trạng thái cuối hợp lệ và các document được tạo, cùng error/locking message. Không yêu cầu hệ dùng một trình tự cụ thể nếu requirement chỉ quy định không được âm và không mất tính nhất quán.

Trước khi thực hiện loại test này trên môi trường chung, dùng data set/phạm vi đã được phân công để kết quả có thể đối soát. Nó là test riêng, không trộn vào positive execution đang cần baseline ổn định.

### 10.5. Tách thay đổi hệ thống khỏi thay đổi dữ liệu

Nếu hôm qua PASS, hôm nay FAIL, kiểm:

- Cấu hình/code/transport nào đổi?
- Material/price/accounting data đổi?
- PO/reservation/order status đổi?
- User role hoặc organizational assignment đổi?
- Stock bị người khác dùng?
- Posting period khác?
- API/app version hoặc integration route khác?

Regression test cần gắn version của các dependency. “Cùng material” chưa đủ chứng minh cùng preconditions.

## 11. Ghi kết quả và xử lý sai lệch

### 11.1. Định nghĩa trạng thái rõ

| Trạng thái | Nghĩa |
|---|---|
| PASS | Expected trong scope đã được observed evidence chứng minh |
| FAIL | Đã chạy tới mục tiêu test và observed khác requirement/expected hợp lệ |
| BLOCKED | Chưa thể kiểm mục tiêu vì precondition/phụ thuộc khác chưa đạt |
| NOT RUN | Chưa chạy |
| INCONCLUSIVE | Có dữ liệu nhưng chưa đủ tách tác động hoặc chưa rõ trạng thái theo quy ước dự án |

Nếu dự án chỉ dùng bốn trạng thái đầu, diễn giải tình huống chưa đủ bằng chứng ở phần note/BLOCKED theo quy ước. Không dùng PASS với ghi chú “chưa kiểm accounting” khi accounting là acceptance criterion.

### 11.2. Phiếu test execution

~~~text
Execution ID:
Test ID / requirement:
System/tenant, edition/release:
App/API/version:
User/role:
Test data set/version:
As-of trước/sau:

Preconditions observed:
Input/reference:
Expected quantity/source/target:
Expected value/account assignment:
Expected process/follow-on:

Observed response/message:
Material document/year/item:
Accounting document(s):
Reference status:
Stock before/after:
Value/CO before/after:
Warehouse/quality evidence nếu áp dụng:

Result:
Deviation:
Defect/reference:
Correction/retest plan:
Observed result sau retest:
~~~

Một screenshot có thể hỗ trợ, nhưng không thay các key và data cần tái hiện. Nếu ảnh chỉ có success message không có item/reference, người review vẫn chưa đủ cơ sở.

### 11.3. Viết defect bằng expected và observed cụ thể

Ví dụ giả định, không phải defect thật:

~~~text
Test: GI cho CC7101 từ B710
Expected: source giảm 6 EA, amount 480.000 VND charge CC7101
Observed giả định: quantity/amount đúng, accounting line charge CC7102
Impact: stock reconciliation đúng nhưng cost center sai
Evidence cần đính kèm: input, material document và accounting line
~~~

Không chỉ ghi “GI không đúng” hoặc “SAP lỗi”. Nêu trigger, dữ liệu, field sai, phạm vi tác động và evidence.

Nếu nguyên nhân là input sai cost center, phân loại theo thực tế; không mở defect chương trình khi hệ đã thực hiện đúng input và không có validation requirement bị vi phạm.

### 11.4. Trình tự điều tra

~~~mermaid
flowchart TD
    A["Observed khác expected"] --> B["Xác nhận cùng snapshot và bộ khóa"]
    B --> C["Kiểm input và reference thực tế"]
    C --> D["Mở material document và follow-on"]
    D --> E{"Quantity/category sai?"}
    E -->|"Có"| F["Kiểm source-target, UoM, stock controls và reversal"]
    E -->|"Không"| G["Kiểm valuation, account determination và cost object"]
    F --> H["Tách data/config/code/integration issue"]
    G --> H
    H --> I["Sửa đúng nguyên nhân theo phạm vi"]
    I --> J["Retest trên baseline hiện tại và ghi evidence"]
~~~

Nếu input sai, correction vẫn phải giữ reference/document trail. Nếu expected sai vì thiếu giả định, điều chỉnh thiết kế test có giải thích và chạy lại; không sửa kết quả cũ thành PASS mà không ghi nhận.

### 11.5. Reconciliation cuối đợt

Đối chiếu:

~~~text
Closing quantity
= Opening quantity
+ Net receipt
− Net issue
+ Net transfers vào scope
− Net transfers ra scope
+ Các điều chỉnh quantity được xác định
~~~

Không cộng transfer nội bộ hai lần. Không đưa value-only adjustments vào quantity.

Với value, cần scope riêng:

~~~text
Opening value
+ Receipt valuation
− Issue valuation
+/- Transfer/revaluation/price/invoice/closing effects trong scope
= Closing value được đối chiếu
~~~

Quantity khớp không thay value reconciliation. Value khớp không chứng minh đúng stock category hoặc cost center.

### 11.6. Bàn giao kết quả đủ để tiếp tục

Một báo cáo ngắn cần nêu:

- Những requirements đã được kiểm và evidence.
- Ca FAIL/BLOCKED cùng nguyên nhân hoặc hướng điều tra.
- Document/reference nào đã tạo/hủy/post lại.
- Dữ liệu hiện tại sau correction/cleanup.
- Các nhánh chưa chạy, như special stock/QM/EWM.
- Giới hạn của kết luận.

“Đã test GR/GI/transfer” quá rộng nếu mới chạy một standard stock scenario. Ghi đúng scope giúp người sau biết còn gì cần kiểm.


## 12. Bài tự thực hành

### 12.1. Đề A — Lập expected trước khi đọc kết quả

Ca độc lập **VER-EX-02**:

~~~text
Material MAT-EX-84, plant P840
SLoc A840 và B840
Own valuated stock, không special stock/split valuation
Standard price 70.000 VND/EA, price unit 1
Entry unit = base unit = EA
Không thuế/freight/FX/price change hoặc posting khác

Opening:
A unrestricted 20 EA
B unrestricted 0 EA
QI tại A 0 EA

PO/item: 40 EA × 70.000 VND/EA
Chưa có GR
Không completion indicator làm đóng thiếu
~~~

Chuỗi test:

| Step | Hành động mô phỏng |
|---|---|
| E1 | GR 30 EA từ PO vào QI tại A |
| E2 | Chuyển 20 EA QI → unrestricted tại A theo luồng được phép |
| E3 | Chuyển 10 EA unrestricted A → B |
| E4 | GI 4 EA từ B cho CC8401 |

Yêu cầu:

1. Lập quantity từng bucket sau mỗi bước.
2. Tính total quantity/value cuối.
3. Tính PO receipt net và phần chưa giao theo dữ kiện.
4. Nêu expected accounting của E1/E4.
5. Với E2/E3, có bắt buộc accounting document trong baseline không?
6. Liệt kê bằng chứng tối thiểu để đánh PASS E4.
7. Nếu observed quantity/value đúng nhưng charge CC8402, E4 có PASS không?

### 12.2. Đề B — Phân loại kết quả

Mỗi dòng là test độc lập; những assertions không được nêu là đã đủ bằng chứng chỉ khi dữ kiện nói rõ.

| Ca | Mục tiêu và observed mô phỏng |
|---|---|
| B1 | Negative GI thiếu stock; giao dịch bị chặn vì user thiếu quyền trước khi kiểm stock |
| B2 | GR expected vào QI; hệ post thành công nhưng stock vào unrestricted |
| B3 | Transfer cùng valuation expected không FI; source/target/reference/quantity đều đúng, total/value giữ nguyên, không có FI |
| B4 | GI valuated expected charge cost center; mới có success message, chưa xem document/accounting |
| B5 | Negative GI thiếu stock bị từ chối đúng lý do; không có document/stock/value side effect trong phạm vi đã kiểm |
| B6 | API timeout; chưa tìm backend document và chưa kiểm stock; người dùng định gửi lại ngay |

Yêu cầu:

- Chọn PASS, FAIL, BLOCKED hoặc chưa đủ bằng chứng theo quy ước đã giải thích.
- Nêu bước kiểm tra kế tiếp.
- Chỉ ra trường hợp có nguy cơ tạo duplicate.

### 12.3. Đề C — Snapshot khác thời điểm

Một tester ghi:

~~~text
09:00: Opening stock 100 EA
10:00: Test GR +20 EA
11:00: Đồng nghiệp GI −7 EA cùng bucket
16:00: Closing stock 113 EA
~~~

Không có movement khác.

Yêu cầu:

1. Closing có mâu thuẫn với GR +20 không?
2. Delta riêng test GR là bao nhiêu?
3. Cần ghi bằng chứng nào để kết luận?
4. Nếu không có dữ kiện GI −7, có được kết luận ngay receipt sai không?

### 12.4. Đề D — Correction và quantity ròng

Một GI 9 EA đã post. Sau đó cancellation có reference hủy đầy đủ 9 EA và posting đúng thay thế là 6 EA.

Yêu cầu:

1. Net consumption quantity là bao nhiêu?
2. Nếu giá valuation cố định 45.000 VND/EA trong toàn ca đơn giản, net value là bao nhiêu?
3. Cần giữ những document keys nào?
4. Vì sao chỉ nhìn hai GI dương sẽ sai?
5. Nếu reversal không reference và price đã đổi, có thể dùng phép tính amount giống ca cố định mà không đọc FI không?

Tự làm trước khi đọc phần đối chiếu.

## 13. Kết quả tự đối chiếu

### 13.1. Đề A

| Sau bước | A unrestricted | B unrestricted | QI tại A | Total EA |
|---|---:|---:|---:|---:|
| Opening | 20 | 0 | 0 | 20 |
| E1 | 20 | 0 | 30 | 50 |
| E2 | 40 | 0 | 10 | 50 |
| E3 | 30 | 10 | 10 | 50 |
| E4 | 30 | 6 | 10 | 46 |

~~~text
Opening value = 20 × 70.000 = 1.400.000
GR value = 30 × 70.000 = 2.100.000
GI value = 4 × 70.000 = 280.000
Closing value = 1.400.000 + 2.100.000 − 280.000
              = 3.220.000 VND
~~~

PO net receipt là 30 EA; phần chưa giao theo số học và controls của đề là 10 EA. E2/E3 không tăng receipt net của PO.

Expected accounting:

~~~text
E1:
Dr Inventory 2.100.000
    Cr GR/IR 2.100.000

E4:
Dr Consumption Expense, CC8401 280.000
    Cr Inventory 280.000
~~~

E2/E3 không bắt buộc có accounting document theo baseline cùng valuation. Cần chứng minh category/source-target và value không đổi.

Để PASS E4 cần material document đúng source/movement/quantity, stock delta đúng, accounting amount/currency đúng, cost center CC8401 đúng và các process/reference assertions trong scope đạt.

Nếu charge CC8402, E4 FAIL về account assignment dù quantity/value tổng khớp. Cần xác định input sai, mapping sai hay validation/configuration issue trước correction.

### 13.2. Đề B

| Ca | Kết luận |
|---|---|
| B1 | BLOCKED cho mục tiêu thiếu stock; khắc phục precondition quyền trong phạm vi test rồi chạy lại |
| B2 | FAIL về target stock category; mở document để xác định input/config/process và correction |
| B3 | PASS trong scope đã nêu; không có FI là expected của baseline |
| B4 | Chưa đủ bằng chứng/BLOCKED theo quy ước báo cáo; mở material/accounting/cost assignment |
| B5 | PASS của negative test vì đúng lý do và đã xác nhận không side effect |
| B6 | Chưa rõ kết quả; phải tra backend state/document và stock trước retry |

B6 có nguy cơ duplicate nếu backend đã post nhưng response bị mất. B4 cũng không được Post lần nữa chỉ vì chưa đọc lại chứng từ.

### 13.3. Đề C

~~~text
100 + 20 − 7 = 113 EA
~~~

Closing không mâu thuẫn với GR. Delta riêng GR là +20 EA; tổng delta trong khoảng là +13 EA.

Cần lưu receipt document +20, GI document −7, bộ khóa và thời điểm; sau đó reconcile cả khoảng. Nếu chưa biết GI −7, tìm các movements xen giữa và chuẩn hóa scope trước khi kết luận chức năng receipt sai.

Không “sửa” GR thành +13 để khớp opening/closing. Đó là nhầm delta toàn khoảng với quantity của một transaction.

### 13.4. Đề D

~~~text
Net consumption = 9 − 9 + 6 = 6 EA
Net value trong ca cố định = 6 × 45.000 = 270.000 VND
~~~

Giữ original GI number/year/item, cancellation key/reference, replacement GI key và accounting documents tương ứng.

Chỉ cộng hai GI dương sẽ ra 15 EA, bỏ qua cancellation. Nếu reversal không reference và giá đã đổi, phải đọc valuation/accounting thực tế; không mặc định amount đảo giống ca giá cố định.

## 14. Checklist dùng ở cuối một execution

- Đã kiểm đúng system, release, app/interface và user chưa?
- Before/after có cùng scope và thời điểm đủ để đối chiếu không?
- Material, plant, SLoc, stock type, batch/special stock/valuation type đã rõ chưa?
- Entry/base UoM và conversion có đúng không?
- Reference có đúng item và trạng thái không?
- Posted document đã được mở lại và còn hiệu lực không?
- GR đã kiểm target/PO history chưa?
- GI đã kiểm source, reference và cost object chưa?
- Transfer đã kiểm cả source và target chưa?
- Expected FI hoặc expected không-FI có gắn đúng assumptions không?
- Negative test đã bị chặn đúng lý do và không side effect chưa?
- Reversal/replacement đã được tính ròng và giữ link chưa?
- Warehouse/quality/integration follow-on trong scope đã đủ chưa?
- Có điều gì mới là expected mà chưa có observed evidence không?
- Result và giới hạn của kết luận đã được ghi rõ chưa?

Một execution đủ bằng chứng cho phép người khác mở lại đúng chứng từ, tính lại quantity/value và hiểu vì sao test đạt hoặc chưa đạt. Nó cũng giúp xác định bước sửa đúng nguyên nhân mà không tạo thêm receipt, issue hoặc transfer trùng.
