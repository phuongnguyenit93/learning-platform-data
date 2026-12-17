# Kiểm thử giao từng phần, giao thừa thiếu và đóng số lượng còn mở

## 1. Không dùng một trạng thái “đã đóng” cho cả quy trình mua hàng

Một PO đặt 100 chiếc có thể nhận 40 chiếc hôm nay, 35 chiếc tuần sau và 25 chiếc cuối tháng. Một PO khác chỉ nhận 92 chiếc rồi bên mua đồng ý không nhận tám chiếc còn lại. Cả hai có thể không còn lượng kỳ vọng nhận, nhưng lịch sử và ý nghĩa nghiệp vụ khác nhau.

Kiểm thử phải trả lời riêng:

- Đã nhận thực tế bao nhiêu, gồm các receipts, returns và reversals nào?
- Còn kỳ vọng supplier giao bao nhiêu?
- Có chấp nhận shortage hay overdelivery không, theo phê duyệt nào?
- Hệ thống có cho post giao dịch vượt tolerance hoặc sau khi complete không?
- Đã invoice bao nhiêu và GR/IR còn gì?
- Trạng thái đã được cập nhật trên PO item, lịch giao và báo cáo nào?

Một checkbox không thay các câu trả lời đó. Open quantity bằng 0 không chứng minh đã nhận đủ original quantity. Delivery Completed không tự làm Final Invoice. Final Invoice không tự xóa GR/IR difference hoặc chứng minh supplier đã được thanh toán.

Bài này hướng dẫn thiết kế và chạy test từ yêu cầu nghiệp vụ tới readback logistics, purchasing và accounting. Không có practice context riêng được giao. Mọi mã PO-PART, PO-SHORT, supplier NCC-EX và số liệu dưới đây là giả lập của bài, không phải dữ liệu thật hoặc policy chuẩn SAP.

## 2. Chọn đúng nền tảng và quy trình trước khi tính lượng mở

### 2.1. Phạm vi chuẩn của các ví dụ

Các ví dụ chính dùng ordinary external-procurement PO cho material có số lượng, không phải stock transport order, scheduling agreement, return PO, service limit item hoặc consignment. Receipt có reference PO item; các branches thử được khôi phục độc lập.

Trong triển khai, ghi:

| Context | Cần xác nhận |
|---|---|
| Deployment và release | Public Edition, Private Edition hoặc on-premise; version thật |
| Document | PO category/type và item category |
| Material/unit | Base unit, order unit, conversions và decimal rules |
| Receipt path | Direct GR, inbound delivery, warehouse integration hoặc API |
| Value flow | Valuated/non-valuated, stock/direct consumption |
| Invoice basis | PO-based hay GR-based theo setup |
| Delivery controls | Under/over tolerance, unlimited indicator, completion settings |
| Additional logic | Messages, extensions, validation và integrations đang active |
| Reporting | Open quantity theo item, schedule, due date hay trạng thái khác |

Không áp behavior của SAP Business Network order confirmation, SAP SNC hoặc Business ByDesign vào MM-IM goods receipt của S/4HANA chỉ vì tên trường giống nhau. Supplier confirmed quantity, ASN quantity và posted GR quantity là những lớp khác nhau.

### 2.2. Các kênh nhận có thể kiểm khác nhau

Một PO có overdelivery tolerance không chứng minh outbound/inbound delivery creation, EWM task và ERP GR đều kiểm cùng điểm, cùng message và cùng quantity basis. Cần test đường giao dịch thật.

Nếu scope dùng API, kiểm response và PO history sau request. HTTP success, message accepted hoặc warehouse task confirmed chưa tự là ERP GR đã post. Nếu scope chỉ dùng một app cụ thể, ghi giới hạn đó thay vì kết luận mọi channel đã được kiểm.

### 2.3. Chứng từ theo item

Tolerance và completion thường cần đọc ở PO item. Một header có nhiều items không được coi toàn bộ đã xong chỉ vì item đầu complete.

Bộ khóa gồm PO number, item, schedule line khi liên quan, inbound delivery/item và material document/year/item. Không nối theo material number duy nhất vì cùng material có thể xuất hiện nhiều items với dates hoặc tolerances khác nhau.

## 3. Định nghĩa các loại quantity

### 3.1. Một bảng thuật ngữ chung

| Quantity | Ý nghĩa |
|---|---|
| Ordered quantity | Số lượng trên PO phiên bản đang có hiệu lực |
| Scheduled quantity | Số lượng của từng mốc/lịch giao |
| Confirmed quantity | Supplier xác nhận sẽ giao theo record tương ứng |
| Advised/shipped quantity | Thông báo giao hoặc shipping information, chưa tự là received |
| Gross receipt quantity | Tổng receipts trước khi net returns/reversals |
| Net received quantity | Receipts và giảm nhận tương ứng trong scope được chọn |
| Physical stock | Lượng tại kho sau tất cả movements, có thể khác net PO receipt |
| Usable/available stock | Lượng được phép sử dụng theo stock/quality/planning scope |
| Arithmetic short quantity | Ordered trừ net received khi dương |
| Operational open quantity | Lượng hệ thống còn kỳ vọng theo status và logic report |
| Uninvoiced receipt quantity | Receipt chưa được matching invoice theo basis đã chọn |

Không cộng confirmed + ASN + GR thành total received. Chúng có thể mô tả cùng lô hàng đi qua nhiều giai đoạn.

### 3.2. Phép tính cho ordinary positive receipt branch

Trong trường hợp đơn giản không có các special movements:

~~~text
Net received = Tổng GR active − returns/reversals làm giảm nhận

Arithmetic shortage = max(Ordered − Net received, 0)

Overdelivered = max(Net received − Ordered, 0)
~~~

Các công thức là cách đối chiếu của bài, không thay logic mọi report. Phải đọc dấu, movement category, unit và cancellations. Không lấy mọi history rows có quantity rồi cộng cùng dấu.

### 3.3. Open quantity không luôn bằng shortage

Nếu PO 100, net GR 92 và bên mua chấp thuận đóng delivery:
- Arithmetic shortage vẫn 8.
- Net received vẫn 92.
- Operational open có thể được đặt về 0 do Delivery Completed.
- Tồn vật lý không tự tăng thêm tám.
- Invoice quantity không tự thành 100.

Vì vậy report cần giữ riêng “accepted short-close quantity” hoặc một bridge giải thích shortage đã được chấp nhận. Đừng đổi received quantity thành 100 để làm số mở bằng 0.

### 3.4. Inventory không phải PO history

PO đã nhận 100 rồi xuất 60 cho sản xuất thì stock chỉ còn 40, nhưng không vì vậy supplier còn nợ 60. Goods issue sử dụng nội bộ không tự giảm delivered-to-date của PO.

Return-to-supplier hoặc reversal receipt có thể tác động khác. Cần chọn đúng business process, không dùng một ordinary consumption GI để thay return delivery.

## 4. Tolerance: giới hạn theo PO, không phải hạn mức cho từng chuyến

### 4.1. Policy giả lập TOL-EX

Các branches thử dùng một PO item:
- Ordered quantity Q = 100 EA.
- Underdelivery tolerance = 5%.
- Overdelivery tolerance = 10%.
- Unlimited overdelivery = không chọn.
- Giá 50.000 VND/EA khi bài tính value.
- Không tax, freight, exchange differences hoặc price variance.
- Mỗi branch bắt đầu từ trạng thái được chỉ rõ.

Phép tính giới hạn:

~~~text
Mốc shortage trong tolerance = 100 × (1 − 5%) = 95 EA
Mức nhận tối đa theo over tolerance = 100 × (1 + 10%) = 110 EA
~~~

95 và 110 là cumulative quantities trong ví dụ. Chúng không có nghĩa mỗi xe phải giao ít nhất 95 hoặc mỗi xe được giao thêm 10 EA.

### 4.2. Partial delivery không tự vi phạm underdelivery tolerance

Nhận 40 EA trong chuyến đầu là partial receipt bình thường nếu business còn chờ những chuyến tiếp. Không vì 40 < 95 mà kết luận phải từ chối tất cả partial receipts.

Underdelivery tolerance có vai trò khi đánh giá mức thiếu chấp nhận được và automatic completion theo setup. Nó không tự là “minimum quantity của mọi receipt”. Cần đọc warning/error và context chứ không đặt expected sai.

SAP mô tả tolerance cùng việc hệ thống kiểm quantities và có thể cấu hình automatic Delivery Completed khi cumulative delivery nằm trong giới hạn phù hợp. Việc hoàn tất tự động là setting cần được kiểm, không được suy chỉ từ một giá trị tolerance. [SAP – Underdeliveries, Overdeliveries, and Final Deliveries](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/9905622a5c1f49ba84e9076fc83a9c2c/af63bd534f22b44ce10000000a174cb4.html?version=2025.002)

### 4.3. Overdelivery kiểm cumulative receipt

Sau khi đã nhận 80, còn 30 trong mức tối đa 110:

~~~text
80 + 30 = 110: tại biên tolerance
80 + 31 = 111: vượt biên
~~~

Không cho thêm 31 chỉ vì mỗi chuyến 31 nhỏ hơn 100. Không áp 10% lên remaining 20 để đổi mức tối đa thành 102 nếu design đang dùng tolerance theo order quantity như ví dụ.

Expected của test overdelivery phải dựa actual setup. Với branch được thiết kế hard-stop over tolerance, giao dịch 111 phải không post; nếu thực tế chỉ warning hoặc path khác, ghi exception và xác định control cần thiết.

### 4.4. Unlimited overdelivery

Unlimited indicator có thể làm giới hạn phần trăm không còn kiểm như finite tolerance. Không bật nó để giải quyết một chuyến vượt 110 mà chưa có decision về amount, demand, capacity và approval.

Một overdelivery được business chấp nhận có thể cần đổi PO/tolerance theo quy trình hoặc một giải pháp exception phù hợp. Thay đổi đó phải có reference và reapproval nếu policy yêu cầu, không làm trực tiếp rồi dùng dữ liệu mới để che test cũ.

### 4.5. Boundary và units

Với EA không nhận fractional trong policy ví dụ:
- 94: ngoài vùng under tolerance để kết luận final shortage theo 5%.
- 95: đúng biên.
- 100: đủ order.
- 110: đúng biên over tolerance.
- 111: vượt.

Nếu PO dùng KG với decimals, cần cases ngay dưới/đúng/trên biên theo precision được hỗ trợ. Không dùng một rounding rule của EA cho mọi unit.

## 5. Delivery Completed: không còn kỳ vọng giao, không phải bằng chứng đủ lượng

### 5.1. Ý nghĩa nghiệp vụ và report

Delivery Completed cho biết item được coi đã hoàn tất về giao hàng, không còn kỳ vọng receipt thêm. Trong logic chuẩn được SAP mô tả, open PO quantity có thể về 0 dù net received thấp hơn ordered quantity.

Không:
- Tăng received quantity.
- Tạo material document bù shortage.
- Tự sửa order quantity.
- Tự tạo invoice/credit memo.
- Tự xóa GR/IR differences.
- Chứng minh physical stock đều usable.
- Chứng minh mọi loại posting sau đó bị khóa.

SAP cũng mô tả ordinary behavior vẫn có thể nhận thêm hàng sau khi indicator được đặt. Do đó checkbox riêng lẻ không đủ chứng minh hard-stop. [SAP – Underdeliveries, Overdeliveries, and Final Deliveries](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/9905622a5c1f49ba84e9076fc83a9c2c/af63bd534f22b44ce10000000a174cb4.html?version=2025.002)

### 5.2. Automatic và manual completion

Có thể có configuration tự đặt indicator khi đạt đủ hoặc nằm trong tolerance. Cũng có thể có lựa chọn completion ở GR hoặc sửa PO bằng chức năng được phép.

Test phải ghi:
- Indicator trước receipt.
- Cumulative quantity sau receipt.
- Indicator sau receipt.
- Automatic hay manual action.
- Actor/time/reference khi manual.
- Open quantity và due receipts sau update.

Đừng cho người test tự chọn Delivery Completed ở receipt rồi dùng result để kết luận auto completion đã hoạt động.

### 5.3. Short close ngoài tolerance

PO 100 nhận 92, shortage 8% vượt 5%. Nếu bên mua quyết định không nhận thêm và được phê duyệt, có thể manual completion bằng path được hỗ trợ theo thiết kế.

Hệ thống cho phép đặt indicator không tự chứng minh business đã chấp nhận shortage. Evidence phải có supplier/buyer agreement, nhu cầu còn lại xử lý thế nào và approval người có thẩm quyền.

Không sửa actual GR 92 thành 100. Không chọn final invoice để thay delivery completion.

### 5.4. Chặn receipt sau completion theo release/configuration

Một số releases hiện có chức năng thông điệp có thể cấu hình để ngăn GR khi Delivery Completed đã set. Tài liệu SAP S/4HANA 2025 FPS02 mô tả message M7 506 với mức Error để dừng posting trong phạm vi chức năng; mặc định được tài liệu nêu là No Message. Tính năng có các exclusions như returns/reversals và stock transfer scenarios. [SAP – Prevent GR for Delivery-Completed PO Items](https://help.sap.com/docs/PRODUCT_ID/91b21005dded4984bcccf4a69ae1300c/e93338afc7994f04816c220551048c27.html)

Vì vậy không dạy hai quy tắc tuyệt đối “completion luôn chặn” hoặc “completion không bao giờ chặn”. Cần xác minh release, message/configuration, scope và channel.

Nếu policy yêu cầu hard-stop mà system không có capability này, phải đánh giá supported validation/extension hoặc control phù hợp. Ghi rõ gap và evidence, không tuyên bố indicator đã giải quyết.

### 5.5. Reopen

Nếu quyết định mới là nhận phần còn lại, cần authorization, approval và supported way để reopen hoặc điều chỉnh item. Ghi old/new indicator, expected quantity và ảnh hưởng planning.

Không xóa lịch sử manual close. Không nhận lén dưới một PO khác chỉ để tránh kiểm một item đã đóng.

## 6. Final Invoice và GR/IR là hai lớp riêng

### 6.1. Final Invoice không thay final delivery

Final Invoice nói không còn kỳ vọng invoice cho item theo ý nghĩa của chỉ báo. Nó không tự chứng minh đã nhận đủ hàng, đã thanh toán, hoặc chặn mọi invoice tiếp theo.

SAP mô tả Final Invoice có thể clear commitment liên quan theo chức năng nhưng không ngăn additional invoices và không thay GR/IR maintenance khi receipt/invoice quantities khác nhau. Cần kiểm report commitments của đúng solution, không suy một amount commitment chung cho mọi loại item. [SAP – Final Invoice Indicator](https://help.sap.com/docs/BI_CONTENT_747/45e4eda3753c458ead20c81f77c55921/726f88537cb83d58e10000000a174cb4.html)

Nếu business yêu cầu cấm invoice mới, phải có control cụ thể được hỗ trợ và test. Không lấy một flag kỳ vọng làm accounting authorization.

### 6.2. Ba lượng có thể khác

PO 100, net receipt 92, invoice 80:
- Arithmetic shortage 8.
- Còn invoice cho 12 received units theo giả định matched quantities.
- Delivery open có thể 0 sau short close.
- GR/IR vẫn phản ánh received-not-invoiced value tương ứng, tùy flow.
- Final invoice không nên được dùng như cách xóa nghĩa vụ chưa được giải thích.

Một flag không tự điều chỉnh những quantities đó. Invoice verification và financial closing phải đọc actual postings.

### 6.3. Hoàn tất delivery, invoice và payment

| Lớp | Bằng chứng |
|---|---|
| Không còn chờ giao | Delivery completion decision và open-receipt readback |
| Không còn chờ invoice | Expected invoice scope, invoice history và final-invoice state khi dùng |
| GR/IR đã reconcile | Receipt/invoice value/quantity và clearing/maintenance documents |
| AP đã ghi đúng | Supplier accounting documents |
| Đã thanh toán | Payment/bank evidence riêng |

Không dùng “PO closed” thay tất cả năm lớp. Nếu chỉ task kiểm open quantity, vẫn cần ghi những financial checks còn chờ thay vì báo toàn procure-to-pay xong.

## 7. Thiết kế dữ liệu kiểm thử có thể lặp lại

### 7.1. Một baseline, nhiều bản sao

Dùng cùng dữ liệu baseline của TOL-EX nhưng tạo branches riêng:

| Branch | Mục đích |
|---|---|
| PART | Giao 40 + 35 + 25, đủ 100 |
| UNDER-IN | Final cumulative 97, nằm trong 5% |
| SHORT | Cumulative 92, approved short close ngoài 5% |
| OVER-LIMIT | Cumulative đạt 110 hoặc thử 111 |
| AFTER-CLOSE | Receipt mới sau Delivery Completed |
| RETURN | Nhận 100, trả 10, có/không replacement |
| REVERSE | Đảo receipt sai rồi ghi đúng |
| FINANCE | Delivery closed nhưng GR/IR còn difference |

Không chạy nối các branches trên cùng stock/history mà không restore baseline hoặc xác định reference mới. Nếu receipt PART 100 đã có rồi lại test UNDER 97 trên cùng item, kết quả không còn là branch 97.

Trong test plan, ghi trạng thái trước mỗi case: order quantity, net receipts, invoices, completion flags và relevant stock. Không chỉ nói “PO mới” mà bỏ defaults.

### 7.2. Actor và quyền

Người nhận hàng nhập actual receipt. Purchasing owner quyết định short close hoặc thay quantity/tolerance theo authority. AP xử lý invoice và GR/IR theo responsibility. Một configuration user không tự thay thế mọi vai trò business.

Negative tests cần actor không có quyền đóng, thay tolerance hoặc đổi PO critical data theo policy. Nếu một hệ thống không kiểm một yêu cầu authority bằng chuẩn, ghi đúng control đã thiết kế và gap.

Không dùng shared admin account cho mọi action rồi kết luận segregation đã kiểm.

### 7.3. Hành vi mong muốn và actual behavior

Test specification phải có ba cột:
1. Business requirement.
2. Supported/configured behavior dự kiến.
3. Actual observed result.

Ví dụ: business muốn cấm receipt sau close; release không có M7 506 hoặc path nằm ngoài scope tính năng. Đây là capability/design gap, không được ghi actual PASS chỉ vì flag có X.

Ngược lại, system cho receipt40 thành công không phải bug của under tolerance5%; expected “mọi receipt phải ≥95” đã sai từ test design.

## 8. Case PART: giao từng phần 40 + 35 + 25

### 8.1. PO-PART/10

PO 100 EA, 50.000/EA, total 5.000.000. Có ba planned dates cho 40, 35 và 25. Branch test không cho phép automatic completion sớm ở 95–99 vì case này yêu cầu tiếp tục tới đủ100; actual setting phải được xác nhận.

Schedule lines thể hiện mốc giao, không tự là ba PO items. Giữ exact line references và due dates trong hệ thống. Cách phân bổ receipts vào schedule lines tùy report/algorithm, không tự nối mỗi GR tới một schedule line chỉ vì quantity trùng.

### 8.2. Chuỗi receipt

| Bước | Receipt mới | Cumulative net GR | Arithmetic shortage | Operational expectation trong case |
|---|---:|---:|---:|---|
| Ban đầu | 0 | 0 | 100 | Chờ 100 |
| GR-P1 | 40 | 40 | 60 | Chờ 60 |
| GR-P2 | 35 | 75 | 25 | Chờ 25 |
| GR-P3 | 25 | 100 | 0 | Không chờ thêm |

Ở bước GR-P1, user phải sửa proposed quantity theo actual 40 nếu app đang đề xuất100. Không post100 rồi sửa stock bằng một GI60 không liên quan. Lịch sử receipt phải phản ánh supplier giao gì.

Ở GR-P2, đọc remaining proposal và nhập actual35; không nhầm cumulative75 là receipt mới75. Lỗi đó sẽ làm cumulative115 và có thể vi phạm tolerance.

### 8.3. Không đặt completion ở chuyến đầu

Một supplier có delivery note ghi “final for this truck” không có nghĩa final PO delivery. Nếu user đặt Delivery Completed khi nhận40, operational open có thể về0 trong khi arithmetic shortage60 và business vẫn chờ thêm.

Test nên cố ý giữ một bản sao có accidental completion để thấy backlog/report và next GR proposal thay đổi ra sao. Sau đó sửa theo quyền và reference rõ, không dùng bản sai làm baseline cho happy path.

### 8.4. Receipt history và stock

Không có issue/returns ngoài các GR:
- Stock sau P1:40.
- Sau P2:75.
- Sau P3:100.

Nếu test environment có stock đầu khác0, stock total không bằng receipt quantity; phải lấy delta theo item/material scope. PO history giải thích delivered-to-date, stock report giải thích physical stock.

Cùng một material document có thể chứa nhiều PO items. Giữ year/item; không cộng header quantity không có unit.

### 8.5. Invoices từng đợt

Giả định invoice matched đúng từng GR:
- IV-P1:40 ×50.000 =2.000.000.
- IV-P2:35 ×50.000 =1.750.000.
- IV-P3:25 ×50.000 =1.250.000.

Tổng invoice5.000.000. Có thể dùng một invoice hợp lệ cho nhiều receipts nếu process/billing arrangement cho phép; không bắt buộc một GR luôn một invoice. Phải giữ matching references.

Nếu branch dùng GR-based invoice verification, invoices được gắn với deliveries/GR references. SAP mô tả cách tiếp cận này hữu ích khi có nhiều partial deliveries và yêu cầu GR trước invoice trong flow tương ứng. [SAP – Goods-Receipt-Based Invoice Verification](https://help.sap.com/docs/SAP_ERP/7de135920d6b44298b1d498e57882cf6/a97eb65334e6b54ce10000000a174cb4.html?version=6.18.latest)

Không kết luận goods issue hay payment đã xong chỉ vì delivery quantity và invoice quantity đều100.

## 9. Case UNDER-IN: nhận97 và hoàn tất trong tolerance

### 9.1. Cumulative so với order

Branch độc lập nhận40 rồi57:

~~~text
Cumulative =40 +57 =97
Shortage =100 −97 =3
Shortage rate =3/100 ×100% =3%
~~~

97 nằm trên mốc95, trong under tolerance5%. Tuy vậy phải xác định business còn chờ ba units hay chấp nhận kết thúc. Tolerance là khả năng kỹ thuật/được chấp nhận theo settings, không thay thông tin supplier và requirement.

### 9.2. Test automatic completion

Nếu configuration dự kiến auto completion trong tolerance:
1. Đọc flag trước final receipt.
2. Không tự chọn manual complete ở app.
3. Post actual57.
4. Đọc cumulative97.
5. Đọc Delivery Completed và open quantities.
6. Kiểm backlog/planning report relevant.

Nếu completion tự set và open0, ghi đúng result. Nếu không tự set, điều tra configuration/scenario trước khi báo lỗi tolerance. Đạt97 không đủ tự chứng minh auto setting đang bật.

### 9.3. Trường hợp business vẫn cần100

Nếu business còn kỳ vọng supplier giao3, không chấp nhận một thiết kế auto-close làm mất việc theo dõi mà không có control khác. Cần điều chỉnh design/setting hoặc vận hành completion phù hợp, giữ approval nếu change liên quan policy.

Đừng mở rộng tolerated shortage chỉ để mọi PO dễ complete. Cần xem tác động planning và supplier performance. Một report shortage statistics cũng phải giữ original100 và actual97 thay vì gọi là giao đủ100.

### 9.4. Value theo actual

Nếu invoice đúng97, price50.000:
- GR/accepted purchase value4.850.000.
- Không invoice cho missing3 là150.000.
- Completion flag không tạo receipt/inventory/expense150.000 đó.

Không cộng original PO5.000.000 với actual4.850.000. Original commitment/planned amount và actual value là measures khác nhau.

## 10. Case SHORT: nhận92 rồi chấp thuận đóng8 còn lại

### 10.1. Outside tolerance không tự là receipt phải bị từ chối

Branch nhận60 rồi32, cumulative92. Đó có thể là hai partial receipts hợp lệ khi vẫn còn chờ8. Shortage8% vượt under5%; việc kết thúc cần manual decision theo case.

Không xóa hoặc đảo32 chỉ vì cumulative chưa đạt95. Receipt thật vẫn phải được ghi đúng. Câu hỏi là còn chờ hàng hay đồng ý kết thúc, không phải biến92 thành một con số trong tolerance bằng cách sửa history.

### 10.2. Quyết định short close

Giả định supplier xác nhận không giao thêm, requirement owner đồng ý và buyer có authority phê duyệt close. Record CL-SHORT nêu:
- PO-SHORT/10, ordered100.
- Net received92.
- Missing8 không còn expected.
- Không tự tạo replacement PO trong case.
- Commercial invoice scope92.
- Người quyết định và thời điểm.
- Cách xử lý nhu cầu còn lại đã được chốt.

Nếu nhu cầu vẫn cần8, một quyết định đóng PO cũ chưa hoàn thành việc cung ứng. Có thể cần source mới hoặc reschedule theo quy trình; chỉ tạo khi scope business đã giao, không ghi như system tự bù hàng.

### 10.3. Readback sau completion

| Chỉ tiêu | Trước close | Sau close |
|---|---:|---:|
| Ordered | 100 | 100, nếu không đổi PO quantity |
| Net GR | 92 | 92 |
| Arithmetic shortage | 8 | 8 |
| Operational open delivery | 8 theo branch | 0 theo completion logic đã xác nhận |
| Inventory quantity từ receipts | 92 | 92 |
| Invoice actual quantity nếu full matched92 | 92 | 92 |

Đóng lượng mở không phải một material movement. Không được có receipt8 hoặc accounting debit400.000 chỉ vì CL-SHORT được ghi.

### 10.4. Đổi PO quantity là một phương án khác

Một doanh nghiệp có thể yêu cầu sửa ordered quantity từ100 xuống92 bằng change process thay vì chỉ completion flag, nếu solution và policy cho phép. Hai phương án không giống nhau:
- Manual completion giữ original ordered100 và accepted shortage8.
- Quantity change làm current order quantity92, cần giữ original100 trong change history và reporting nếu cần.

Không thực hiện cả hai tùy ý rồi mất căn cứ audit. Đổi quantity có thể ảnh hưởng workflows, confirmations, schedule lines, invoice checks hoặc integrations; cần impact/readback.

Bài SHORT chính dùng giữ order100 và close expected remainder. Branch sửa quantity chỉ là phương án cần thiết kế riêng, không cộng vào results chính.

### 10.5. Financial matched branch

Giả định valuated stock receipt và invoice92, cùng price50.000, no other differences:

~~~text
GR value =92 ×50.000 =4.600.000
Invoice =92 ×50.000 =4.600.000
Unreceived not-invoiced part =8 ×50.000 =400.000
~~~

4.600.000 inventory/receipt value và AP4.600.000 theo flow matched. 400.000 chỉ là original ordered value không thực hiện trong branch, không một khoản expense cần tạo để cân PO5.000.000.

GR/IR giữa92 received và92 invoiced có thể reconcile về0 trong assumptions. Không cần giả lập invoice100 rồi credit8 nếu invoice thực tế chỉ92. Nếu invoice thực tế khác, xử lý actual evidence thay vì sửa received quantity để khớp.

## 11. Case OVER: nhận tới biên và vượt biên

### 11.1. Hai attempts từ baseline80

Bản sao A đã nhận80, thử thêm30:
- Cumulative110.
- Overdelivery10%.
- Tại giới hạn allowed finite tolerance của case.

Bản sao B cũng đã nhận80, thử thêm31:
- Cumulative111.
- Overdelivery11%.
- Vượt giới hạn10%.

Không dùng bản A đã post110 rồi thử thêm31 và gọi đó là case111; lúc đó cumulative141. Ghi pre-state chính xác trước mỗi attempt.

### 11.2. Expected của hard-stop test

Trong baseline được thiết kế từ chối over tolerance:
- Attempt31 không được tạo material receipt111.
- Không có accounting entry tương ứng với rejected attempt.
- Net GR vẫn80.
- Open/status giữ theo pre-state và kết quả xử lý thật.
- Error/message và technical response được lưu.

Không giả định hệ thống tự post30 rồi reject1. Nếu business muốn nhận30 và không nhận1, user/process phải ghi actual accepted30 bằng một thao tác hợp lệ sau khi xử lý quyết định giao thừa.

Một failed request cũng cần đọc lại để chắc không có partial business effect, nhất là integrated path có nhiều bước. Không chỉ tin client timeout hoặc button báo đỏ.

### 11.3. Khi supplier thực sự chở31

Physical arrival111 không tự cho phép ERP nhận111. Cần chốt:
- Chấp nhận toàn bộ theo change được duyệt.
- Chỉ nhận phần được phép và trả/không nhận phần dư theo evidence.
- Chờ xử lý commercial/quality trước posting phù hợp.

Không post110 trong ERP nhưng thực tế giữ111 mà không có record phần còn lại. Quantity tại dock, accepted receipt và ownership phải được giải thích.

Nếu tăng PO quantity hoặc tolerance được duyệt, cần đọc new baseline, workflow/release status và integration update. Test lại theo new quantity; không dùng result dưới config mới để bảo original attempt111 đã đúng.

### 11.4. Value overdelivery

Nếu chấp nhận110 và invoice110 theo price50.000 trong nhánh giả lập:
- Actual receipt5.500.000.
- Invoice5.500.000.
- Over original quantity10 và over original value500.000.

PO net value header có thể vẫn phản ánh ordered100 ×price theo cách report của nó. Không ép actual receipt phải bằng5.000.000 bằng cách giảm unit price xuống45.454,54. Số lượng vượt và commercial amount phải được ghi đúng.

Một allowed overreceipt không tự là authority cho mọi invoice price/amount. Invoice tolerances và approvals vẫn cần kiểm.

## 12. Đơn vị đo, price unit và làm tròn

### 12.1. Test conversion

Một branch dùng order100 EA, conversion cố định1 BOX =10 EA. Supplier giao11 BOX:
- Receipt base quantity110 EA.
- Đúng biên over tolerance10%.

Supplier giao12 BOX:
- Base120 EA.
- Vượt biên.

Nếu app cho nhập alternate unit, kiểm conversion runtime chứ không chỉ text delivery note. Không so12 BOX với100 EA như cùng unit rồi kết luận chưa đủ order.

### 12.2. Không nhầm price unit với quantity unit

Price50.000/EA có thể được lưu dưới dạng5.000.000 cho price unit100 EA. Đây là cách biểu diễn giá, không làm order quantity thành100 BOX.

Evidence cần order unit, entry unit, base unit, conversion, price unit và quantity/value đã post. Một sai số10 hoặc100 lần thường cần kiểm units trước khi sửa tolerance.

### 12.3. Materials với variable conversion

Các industries có catch weight, parallel units hoặc batch-dependent conversions có logic khác. Bài không áp conversion cố định BOX/EA cho chúng. Cần kiểm capability và quantity basis của tolerance trong đúng process.

Nếu rounding làm quantity nằm sát biên, dùng precision authoritative của system và policy được xác định. Không tăng tolerance để che một conversion sai.

## 13. Receipt sau khi đã hoàn tất

### 13.1. Bản sao AFTER-CLOSE

Bắt đầu từ SHORT:
- Ordered100.
- Net GR92.
- Approved short close8.
- Delivery Completed đã set.
- Operational open delivery0.

Supplier sau đó gửi thêm5. Đây là một business event mới, không phải một cách xóa quyết định close cũ.

Test hai câu hỏi:
1. System behavior hiện tại có cho GR5 không?
2. Policy của doanh nghiệp muốn xử lý event đó thế nào?

Nếu indicator không có hard-stop control trong path này, receipt có thể được post theo behavior nền tảng. Khi đó net GR97 và tồn tăng5 nhưng open delivery có thể vẫn0. Không thể dùng open0 để kết luận receipt chưa xảy ra.

### 13.2. Case policy yêu cầu chặn

Nếu môi trường hỗ trợ message/validation được cấu hình Error cho scope này, expected attempt5 bị chặn, net GR vẫn92 và không có value posting5.

Kiểm đúng app/API và đúng business process. Một chức năng có exclusions cho returns, reversals hoặc stock transfer không thể dùng làm bằng chứng mọi goods movement liên quan PO đều bị chặn.

Ghi actual message, category và config reference. Nếu chỉ Warning và user có thể tiếp tục, không báo hard-stop PASS.

### 13.3. Business exception nhận lại

Nếu buyer quyết định nhận5 theo authority:
- Kiểm có phải reopen flag hoặc sửa PO theo supported process không.
- Xác nhận requirement/supplier agreement.
- Kiểm release/workflow impact của change.
- Ghi receipt mới và expected closing state.
- Xem lại invoice scope.
- Giữ original short-close reference.

Không xóa CL-SHORT khỏi audit để làm như chưa từng có shortage. Decision mới bổ sung lịch sử thay vì viết lại thực tế92 trước đó.

### 13.4. Khác biệt giữa khóa, completion và deletion

Delivery Completed, block và deletion indicators có ý nghĩa/capability riêng. Không chọn một deletion flag như “hard close tuyệt đối” mà không đọc allowed follow-on movements, invoice/reversal constraints và effects của scenario.

Deletion không xóa PO history. Nếu business muốn ngừng đặt mới hoặc ngừng nhận, chọn control đúng và test. Một trường bị ẩn ở UI không thay backend authorization hoặc validation.

Không dùng trực tiếp database update để đặt flags hàng loạt. Cần supported app/API, authorization, selection rules và readback.

## 14. Return delivery và replacement

### 14.1. Return khác reversal

Return delivery nói hàng đã nhận thật và nay được trả supplier, ví dụ không đạt chất lượng. Reversal receipt sửa/hủy receipt đã ghi, ví dụ nhập sai quantity hoặc reference.

Cả hai có thể làm giảm quantity trong một số balances, nhưng lý do, references và business state khác nhau. Không dùng một ordinary GI cho cost center để thay return. Không dùng một reversal receipt giả để che vật tư đã tiêu hao.

SAP khuyến nghị reference PO hoặc material document khi return để giữ delivered-to-date và link tới invoice; subsequent replacement cần giữ liên hệ với return trong flow tương ứng. [SAP – Return Delivery](https://help.sap.com/docs/SAP_ERP_SPV/96bf9ad642cf4b26a29595e3d573fb8c/e263bd534f22b44ce10000000a174cb4.html)

### 14.2. Branch RETURN-REP: còn chờ10 thay thế

PO100, nhận100 rồi return10 trước invoice. Không có giao dịch khác:

~~~text
Gross GR =100
Return =10
Net received =90
Physical stock từ chuỗi =90
Arithmetic shortage =10
~~~

Nếu còn chờ replacement, operational expectation phải thể hiện10 bằng logic PO/return/replacement được design. Kiểm Delivery Completed trước/sau return; trong ordinary standard scenario được tài liệu mô tả, return/reversal xuống dưới under threshold có thể reset automatic completion. Cách đặt manual completion trước đó và extensions có thể ảnh hưởng, nên cần actual readback.

Không kết luận expected10 đã xuất hiện chỉ vì phép tính100−90. Report có thể còn flag complete hoặc dùng scope khác. Đây là điểm test phải phát hiện.

### 14.3. Receipt replacement

Sau khi nhận10 replacement bằng supported linked process:
- Net received100.
- Stock100 nếu không có movements khác.
- Return10 và replacement10 vẫn còn trong history.
- Invoice matching giữ đúng references.
- Delivery expectation về0 theo completion design.

Không cộng gross100 +replacement10 thành “supplier đáp ứng110 trên order100” mà bỏ return10. Gross inbound110 là metric có thể dùng cho workload, nhưng net commercial/receipt coverage là100 trong branch.

Không đảo material document return một cách tùy ý chỉ vì muốn stock tăng; sử dụng chức năng subsequent delivery/replacement của flow khi nó áp dụng.

### 14.4. Branch RETURN-NOREP: không nhận thay thế

Một bản sao khác nhận100, return10 và buyer chấp nhận không replacement. Close decision cho net90 phải ghi rõ, vì shortage10% ngoài under5%.

Nếu invoice chưa có và supplier invoice90 ×50.000 =4.500.000, value chain matched theo assumptions:
- Gross GR5.000.000.
- Return giảm500.000.
- Net receipt4.500.000.
- Invoice4.500.000.
- Inventory90 và AP4.500.000 trong branch valuated matched.

Không invoice100 rồi tự thêm debit expense500.000 để “đủ PO” khi commercial agreement chỉ90. Nếu invoice100 đã có thật, cần credit/correction của invoice và accounting riêng; không coi return logistics tự xóa payable.

### 14.5. Chất lượng không tự giảm net GR

Nhận100 vào quality inspection,92 đạt và8 reject nhưng chưa return/disposal:
- Received quantity có thể vẫn100.
- Usable92.
-8 nằm trong quality/blocked status theo thực tế.
- Không tự kết luận PO còn open8.

Nếu return8 được post và replacement/no-replacement được chốt, mới kiểm tác động PO history và closing state theo flow. Không nhập lại92 receipt khi đã có100 chỉ để usable quantity bằng GR; sẽ tạo duplicate.

Tương tự, GR blocked stock và quality inspection stock không phải một khái niệm. Loại movement và valuation quyết định updates. Bài chính dùng ordinary valuated GR; các flows blocked stock cần case riêng.

## 15. Đảo receipt sai rồi ghi đúng

### 15.1. Branch REVERSE

Thực nhận30, user đã post40 vào đúng PO item. Cần sửa receipt, không sửa ordered quantity xuống90 hoặc tạo consumption GI10 không reference.

Một supported correction branch có thể:
1. Reference original GR40 và đảo đúng theo flow được cho phép.
2. Readback reversal, net receipt từ40 về0.
3. Ghi đúng GR30.
4. Readback net receipt30 và operational expectation70 theo baseline.
5. Đối chiếu accounting/stock net.

Nếu environment hỗ trợ partial cancellation/correction phù hợp, có thể có path khác. Chọn path theo app/movement và follow-on conditions, không bắt buộc mọi case phải dùng cùng transaction code.

### 15.2. History gross và net

| Record | Signed receipt quantity trong bridge |
|---|---:|
| Original receipt | +40 |
| Reversal liên hệ original | −40 |
| Correct receipt | +30 |
| Net | 30 |

Không cộng absolute quantities40 +40 +30 =110 để báo overdelivery. Không chỉ bỏ original40 nhưng giữ reversal−40 vì “record bị cancel không đọc” rồi tính net−10.

Report cần xác định có đọc original/reversal theo dấu hay lọc các paired cancellations theo semantics supported. Đừng dùng một rule lọc text như “có chữ reverse” vì dễ mất dấu hoặc khác event types.

### 15.3. Invoice đã có

Nếu original receipt đã được invoice, correction có thêm prerequisites và matching effects. Cần đọc invoice, GR-based relationship, credit/reversal conditions và configuration. Không chắc chắn rằng goods receipt có thể đảo độc lập trong mọi trường hợp.

Sau correction, receipt/invoice scopes phải lại reconcile. Không tạo một invoice mới để bù lượng nếu invoice cũ chưa được xử lý.

### 15.4. Completion flag sau reversal

Nếu original GR đã làm completion set, reversal có thể thay đổi net quantity và completion. Kiểm flag thực tế cùng open report sau từng bước.

Không giữ flag theo snapshot trước correction hoặc reset bằng tay không evidence. Nếu business không muốn nhận thêm sau correction, cần một close decision hợp lệ cho net quantity mới.

## 16. Schedule lines, ngày giao và overdue

### 16.1. Total open khác overdue open

PO100 gồm lịch40 ngày10,35 ngày20 và25 ngày30. Nếu ngày15 đã nhận40:
- Total expected còn60.
- Chưa thể gọi cả60 overdue vì hai dates còn tương lai.
- Open/due hôm nay phụ thuộc definition/report.
- Confirmation hoặc inbound notification có thể cho biết supply đang trên đường, nhưng chưa là GR.

Nếu ngày22 chỉ cumulative60, cần biết receipt allocation/report logic để xác định phần còn overdue theo schedules. Không tự phân GR theo thứ tự dates trong một extract nếu hệ thống có allocation semantics khác.

### 16.2. Một GR không luôn có schedule-line link trực tiếp như mong muốn

Có reports/data sources xây allocation từ PO schedule, movement creation/posting dates hoặc các thuật toán xác định. Dữ liệu schedule và actual history có grain khác nhau.

Trong test:
- Giữ schedule number/date/quantity.
- Giữ receipt posting date và creation timestamp.
- Đọc report item/schedule expected.
- Giải thích cơ chế assignment nếu cần analytics.
- Không nhân một item-level GR amount qua mọi schedule rows.

Không dùng một source của scheduling agreement làm bằng chứng ordinary PO schedule logic. Hai objects có thể có controls/cumulative-quantity features riêng.

### 16.3. Reschedule không nhận hàng thay supplier

Sửa delivery date làm requirement mới cần được kiểm, nhưng không đổi received quantity. Một overdue item không hết shortage vật lý chỉ vì đổi date sang tương lai.

Change cần reason và supplier agreement theo policy. Test notification/output hoặc integration update nếu nằm trong scope. Đừng dùng reschedule để xóa KPI lateness khỏi history ngoài cách đo được duyệt.

### 16.4. Close item và nhu cầu MRP

Close expected receipts có thể làm planning không còn coi remainder là supply trong model tương ứng. Nếu nhu cầu còn, planning có thể cần source khác theo design. Cần test relevant planning/backlog report thay vì giả định mọi hệ thống tự tạo PR mới.

Bài chỉ yêu cầu chứng minh status/open quantity. Không tạo purchase document bổ sung trong môi trường thật khi chưa có business authorization.

## 17. Giao hàng tolerance khác invoice tolerance

### 17.1. Hai phép kiểm khác basis

Overdelivery tolerance10% nói về quantity receipt theo item. Invoice variance controls nói về quantity/value/price invoice so PO/GR basis theo setup.

Một GR110 allowed không tự có nghĩa invoice price60.000 allowed. Một invoice blocked không tự reverse GR. Một underdelivery short close không cho phép invoice100 khi chỉ có92 và agreement92.

SAP mô tả invoice quantity/price discrepancies có thể dẫn tới payment block, trong khi posting hard-stop phụ thuộc cấu hình thông điệp và scenario. Do đó test phải ghi actual invoice state thay vì luôn kỳ vọng “không lưu được”. [SAP Learning – Supplier Invoice Tolerance and Blocked Invoices](https://learning.sap.com/courses/leveraging-artificial-intelligence-in-sourcing-and-procurement/using-business-ai-for-sourcing-and-procurement_da908832-d9bd-4965-925a-cf82215ee86d)

### 17.2. GR-based invoice matching

Với nhiều receipts, invoice có thể reference deliveries/GRs trong GR-based flow. Cần kiểm quantity đã invoiced trên từng reference, không chỉ total item.

Hai GR40 và35 có thể được invoice theo một arrangement hợp lệ, nhưng không dùng receipt40 lần hai để invoice thêm40 chỉ vì item còn ordered100.

PO history cần cho reviewer nối invoice tới đúng receipt scope. Nếu report không chứa reference item/year, bổ sung data source được hỗ trợ thay vì match theo amount.

### 17.3. Branch FINANCE: received80, invoiced75

PO100 ×50.000, valuated GR80:
- Receipt4.000.000.
- Invoice75 ×50.000 =3.750.000.
- Received-not-invoiced5 EA tương ứng250.000 trong assumptions.

Buyer quyết định không chờ20 remaining deliveries và đặt Delivery Completed:
- Delivery open về0 theo setup.
- Net GR vẫn80.
- Invoice vẫn75.
- GR/IR credit250.000 vẫn cần được giải thích.
- Inventory không tự giảm5 vì chưa invoice.

Nếu Final Invoice được đặt, không tự xóa250.000. Cần xác định còn invoice5, có correction hay một approved GR/IR maintenance/adjustment theo supported closing process. Không tạo invoice hoặc write-off vô căn cứ.

### 17.4. Bút toán matched-price của branch

GR80:

~~~text
Nợ inventory                  4.000.000
Có GR/IR                      4.000.000
~~~

IR75:

~~~text
Nợ GR/IR                      3.750.000
Có supplier payable           3.750.000
~~~

Remaining GR/IR credit250.000. Delivery completion không có bút toán xóa nó. Payment chưa được giả định; AP3.750.000 khác inventory4.000.000 vì receipt chưa invoice đủ.

Nếu branch direct consumption hoặc non-valuated GR, timing/accounting khác; không dùng journal inventory này cho mọi item category.

### 17.5. Final invoice chỉ sau quyết định invoice scope

Cần nêu invoices nào đã có, còn dự kiến gì, điều kiện finality và buyer/AP approval. Đừng set final invoice hàng loạt chỉ vì delivery open0.

Một receipt đầy đủ100 có thể còn invoice100 chưa tới. Một short-closed92 có thể invoice92 matched xong. Status logistics không đủ quyết định financial completion.

## 18. Bằng chứng kỹ thuật và chống gửi lặp

### 18.1. Business key và transport key

Một receipt event RC-EX-01 của supplier/dock được ERP xử lý thành GR document. Retry với message ID mới vẫn có thể là cùng receipt business event. Cần interface contract về unique reference, version và correction.

Không deduplicate chỉ bằng PO/quantity/date vì hai chuyến hợp lệ có thể cùng quantity và ngày. Không coi mọi retry là receipt mới.

Test expected:
- Một physical/business receipt tạo đúng một quantity/value effect.
- Duplicate attempt không tăng cumulative receipt.
- Response/readback nối đúng original document.
- Timeout không dẫn tới post thêm vì người dùng tưởng thất bại.

### 18.2. Khi kết quả không rõ

Trước retry, tra business reference, message state, PO history, material document và accounting effect. Một request timeout có thể đã commit ở ERP.

Nếu không xác định chắc, ghi exception và xử lý theo monitoring/recovery được hỗ trợ. Không đổi delivery note/reference để ép nhận mới vì sẽ phá duplicate protection.

### 18.3. Readback cần cả quantity và status

Bộ dữ liệu:
- Ordered quantity, units và active PO version.
- Tolerances và unlimited flag ở item.
- Delivery Completed/Final Invoice.
- Gross receipts, returns/reversals và net.
- Operational open và definition/report source.
- Material document/year/item, movement category, signs.
- Invoice references, quantities và values.
- Posting date, document date và creation time khi cần cutoff.
- Actor, authority/change reference và actual messages.

SAP cung cấp PO History view để truy các events theo item, với technical references, category, movement, debit/credit và các fields liên quan. Chọn released view/API và capability phù hợp release; không coi mọi history record là GR. [SAP – Purchase Order History](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/ee6ff9b281d8448f96b4fe6c89f2bdc8/1c5ef1f414f74b1bba6967346c59c1d6.html)

### 18.4. Không chỉ dựa một change table

Completion có thể được cập nhật theo business process và không phải mọi thay đổi tự tính đều xuất hiện như một manual PO edit trong cùng nguồn change-log. Cần kết hợp material document, PO history, current state và relevant audit.

Nếu thiếu một record trong extract change log, không kết luận user chưa set hoặc hệ thống chưa update khi evidence business khác còn tồn tại. Ngược lại, current flag không cho biết toàn bộ lý do lịch sử; cần reference decision khi short close.

## 19. Quy trình chạy một ca kiểm thử

### Bước 1 — Khóa định nghĩa expected

Chốt ordered quantity, units, tolerances, receipt path, automatic-completion setting và policy khi không giao tiếp. Viết rõ yêu cầu sau completion là chỉ không còn expected supply hay phải hard-stop receipt.

Xác định loại result mong muốn cho từng case: allowed posting, warning, hard error, automatic status hoặc manual decision. Không gọi chung tất cả là “system reject”.

### Bước 2 — Chuẩn bị baseline

Tạo hoặc chọn PO test trong phạm vi được phép. Đọc lại item quantity, price, tolerances, unlimited indicator, schedules, GR/IR settings và release/workflow status.

Một default từ master có thể đã được đổi ở PO. Test runtime phải dựa item đang thực sự dùng, không chỉ đọc material hoặc purchasing info record.

Ghi scenario/run ID và pre-state quantities. Khôi phục đúng trước branch khác. Nếu không thể restore cùng dữ liệu, dùng document test riêng và giữ mapping giữa cases.

### Bước 3 — Kiểm quyền của actor

Dùng user nhận hàng cho receipt, user purchasing được phép cho short close/change và user AP cho invoice. Ghi quyền/scope thật.

Nếu người test có quyền admin rộng, kết quả có thể không chứng minh restriction của business role. Không tự cắt quyền môi trường đang dùng; chuẩn bị accounts test phù hợp cùng owner theo quy trình.

### Bước 4 — Thực hiện đúng actual quantity

Nhập quantity của chuyến, không cumulative quantity. Kiểm entry unit và conversion trước post. Đọc warnings hoặc errors đầy đủ, không tiếp tục theo thói quen.

Nếu attempt bị chặn, tra lại PO history và stock để chắc quantity không tăng. Nếu được post, giữ material/accounting documents và response.

### Bước 5 — Đọc lại status và lượng mở

Sau mỗi action, ghi ordered, net GR, arithmetic shortage, Delivery Completed và operational open. Nếu report có refresh hoặc background processing, ghi thời điểm và source để biết trạng thái đã cập nhật chưa.

Đừng coi giá trị trong ô nhập trước save là readback. Sau actual posting/change cần đọc lại từ chứng từ hoặc report/API phù hợp.

### Bước 6 — Đối chiếu inventory và invoice khi có

Đọc stock delta theo material/plant/stock segment. Với valuated branch, kiểm amount và accounting effect. Khi có invoice, nối đúng receipt/PO basis và GR/IR.

Không tạo invoice/payment ngoài scope chỉ để làm case hoàn chỉnh. Nếu ca chỉ kiểm receipt tolerance, có thể ghi financial readback chưa áp dụng hoặc chưa thực hiện.

### Bước 7 — Kiểm business decision khi close

Manual short close cần agreement và authority, không chỉ field được set. Ghi shortage chấp nhận, nhu cầu còn lại xử lý ra sao và invoice scope dự kiến.

Sau close, test hậu quả cụ thể: backlog, next receipt proposal, hard-stop nếu policy yêu cầu, và các channels thực sự trong scope. Một open quantity bằng 0 là một kết quả, không phải tất cả.

### Bước 8 — Lưu actual và xử lý exceptions

Mỗi mismatch có expected, actual, message, reference, nguyên nhân và owner. Sửa đúng lớp rồi chạy lại case bị ảnh hưởng.

Nếu chỉ thay một value tolerance, không cần chạy mọi business process của nhà máy. Nhưng phải kiểm boundaries, cumulative logic và đường giao dịch liên quan. Nếu thay receipt-after-close control, kiểm exclusions/returns/reversals trong scope để không gây chặn ngoài ý định.

## 20. Ma trận kiểm thử giao hàng

### 20.1. Partial và tolerance

| Case | Pre-state | Action | Expected trọng tâm |
|---|---|---|---|
| P01 | PO 100, net 0 | GR 40 | Net 40, còn kỳ vọng 60 theo PART |
| P02 | Net 40 | GR 35 | Net 75, còn 25 |
| P03 | Net 75 | GR 25 | Net 100, không chờ thêm |
| P04 | Net 40 | Replay cùng receipt | Không tăng net hoặc value lần hai |
| U01 | PO 100, tolerance 5% | Final cumulative 94 | Ngoài under tolerance; không tự coi đủ điều kiện 5% |
| U02 | Cùng baseline | Final cumulative 95 | Đúng biên; completion theo setting đã định |
| U03 | Cùng baseline | Final cumulative 97 | Trong tolerance; kiểm automatic hay manual |
| U04 | Net 92, không còn supplier delivery | Approved manual close | Net vẫn 92, shortage 8, operational open 0 |
| O01 | Net 80, over 10% | GR 30 | Cumulative 110 trong finite limit |
| O02 | Bản sao net 80 | Attempt GR 31 | Cumulative 111 không được post trong hard-stop design |
| O03 | Unlimited flag bật trong bản sao riêng | Quantity trên 110 | Behavior theo unlimited design, không dùng làm bằng chứng finite limit |
| Q01 | Order unit EA, 1 BOX = 10 EA | 11 BOX | 110 EA, tại biên |
| Q02 | Cùng conversion | 12 BOX | 120 EA, vượt biên |

U01 không có nghĩa receipt 94 luôn bị từ chối. Expected là mức shortage 6% không đạt tiêu chí final-completion trong tolerance 5%. Nếu còn chờ thêm, đó có thể là partial delivery hợp lệ.

Không tạo test data có fractional EA nếu business rule đã quy định số nguyên. Với KG hoặc đơn vị khác, thêm precision cases theo scope.

### 20.2. Close và post-close

| Case | Điều kiện | Expected |
|---|---|---|
| C01 | Net 92, chưa close | Đọc open | 8 theo branch chưa hoàn tất |
| C02 | Approved short close | Set completion bằng supported action | Open 0; no material/value posting bù 8 |
| C03 | Automatic-completion test | User không tự chọn manual complete | Actual flag chứng minh configuration, không lẫn manual action |
| C04 | Completed 92, policy không có hard-stop | Attempt thêm 5 | Ghi đúng behavior nền tảng; không tuyên bố indicator luôn chặn |
| C05 | Completed 92, Error control có hiệu lực | Attempt thêm 5 | Không có GR/value; net vẫn 92 trong supported scope |
| C06 | Reopen được duyệt | Nhận thêm theo decision mới | History giữ close/reopen; quantity và status cập nhật đúng |
| C07 | Người không có quyền close/change | Thử action trong scope test | Từ chối theo security/control design |
| C08 | Item 10 complete, item 20 còn mở | Đọc header/report | Không giấu open quantity của item 20 |
| C09 | Full receipt 100 nhưng flag chưa X | Đọc completed/open semantics | Không kết luận còn thiếu chỉ từ flag trống |
| C10 | Final Invoice X, Delivery Completed không X | Đọc delivery expectation | Không dùng invoice flag để đóng logistics |

Hard-stop case chỉ áp dụng khi release, configuration, channel và business process nằm trong capability hỗ trợ. Nếu system không đáp ứng, đó là finding cần xử lý, không sửa expected để ghi PASS.

### 20.3. Returns và corrections

| Case | Chuỗi | Expected |
|---|---|---|
| R01 | GR 100, return 10, chờ thay | Net 90; kỳ vọng 10 được phản ánh theo design |
| R02 | R01 + replacement 10 | Net 100; link return/replacement giữ đúng |
| R03 | GR 100, return 10, không thay | Approved close cho net 90; không tạo GR 10 giả |
| R04 | GR 100 vào quality, 8 reject chưa return | Usable có thể 92 nhưng net GR không tự thành 92 |
| R05 | GR 40 sai, reversal 40, GR 30 đúng | Net 30, không cộng absolute 110 |
| R06 | Return/reversal sau completion | Đọc lại flag/open và actual messages |
| R07 | Replay return business event | Không trừ quantity/value lần hai |
| R08 | Receipt có invoice follow-on | Correction theo conditions/matching của solution, không giả định reverse tự do |

Return và reversal cases phải giữ stock type và source reference đúng. Một case received-to-stock không thể được trả như receipt-to-consumption chỉ vì cùng quantity.

### 20.4. Financial và reporting

| Case | Dữ kiện | Expected |
|---|---|---|
| F01 | PART nhận/invoice 40 + 35 + 25 | Quantity/value khớp từng basis; tổng 100/5.000.000 |
| F02 | SHORT nhận/invoice 92 | Value 4.600.000; unreceived 8 không tạo cost 400.000 |
| F03 | Received 80, invoiced 75 | GR/IR difference 5/250.000 trong valuated matched-price branch |
| F04 | F03 đặt Delivery Completed | Không tự xóa GR/IR 250.000 |
| F05 | F03 đặt Final Invoice theo case | Không tự điều chỉnh GR/IR hoặc chứng minh payment |
| F06 | Invoice vượt receipt | Actual error/block/exception được ghi theo configuration |
| F07 | Schedules tương lai | Total open khác overdue open đúng definition |
| F08 | Original/reversal history | Net và gross metrics được đặt tên rõ |
| F09 | Receipt và invoice amounts | Không cộng hai stages thành expense gấp đôi |
| F10 | Late posting/cutoff | Posting date và creation time được giữ, không dùng current snapshot như lịch sử |

Bộ matrix cần evidence đủ cho conclusion, không chỉ nhiều rows PASS.

## 21. Chẩn đoán các lỗi thường gặp

### 21.1. Receipt đầu 40 bị báo “underdelivery”

Đọc message type và ngữ cảnh. Partial receipt 40 có thể hợp lệ dù final under threshold là 95. Nếu test expected hard rejection chỉ vì 40 < 95, cần sửa test specification.

Nếu system thật sự chặn, kiểm custom logic, receiving control và business requirement. Không tăng under tolerance lên 60% chỉ để nhận chuyến đầu mà chưa hiểu nguyên nhân.

### 21.2. PO 250 nhận thành 500 trên báo cáo

Kiểm report có cộng order confirmation, ASN và GR như cùng receipt metric không. Cũng kiểm cumulative quantities được nhập như receipt mới hoặc join lặp các schedule rows.

Không đảo GR thật chỉ vì một analytical report cộng trùng. Truy source quantities và technical references trước.

### 21.3. Giao 111 vẫn post được khi over tolerance 10%

Kiểm actual PO quantity, item tolerance, unlimited flag, order/base units, pre-state net receipts, path đang dùng và message behavior. Có thể người kiểm đang đọc master default khác PO item.

Nếu app/integration tạo inbound record rồi bước GR có kiểm sau, phân biệt giai đoạn đã tạo với actual posting. Không coi inbound document được save là ERP đã nhận 111.

Nếu hard-stop business requirement chưa được hiện thực, ghi gap và cấu hình/control cần sửa. Không nâng tolerance để expected tự khớp actual.

### 21.4. Open quantity 0 nhưng supplier mới giao 92

Kiểm Delivery Completed, PO quantity đã bị đổi, item deletion/block semantics và report definition. Open 0 có thể là approved short close, không phải quantity data sai.

Giữ original requirement và accepted shortage trong explanation. Đừng thêm GR 8 để report đủ100.

### 21.5. GR thêm sau completion vẫn thành công

Có thể đây là standard behavior khi không có prevention control. Kiểm release có chức năng message Error tương ứng không, cấu hình active ở đâu và business process có nằm ngoài scope không.

Không báo “SAP bỏ qua tất cả controls” từ một indicator vốn chỉ biểu thị expectation. Cũng không báo policy đạt nếu doanh nghiệp yêu cầu hard-stop mà result vẫn allowed.

### 21.6. Return 10 nhưng backlog vẫn 0

Kiểm completion flag nguồn automatic/manual, return reference, net history, supported reopening behavior và report refresh. Physical return không đủ một mình để biết replacement có được kỳ vọng hay không.

Nếu business không nhận replacement, open 0 có thể đúng sau approved close. Nếu vẫn chờ10 mà report0, cần xử lý status/design theo evidence.

### 21.7. Stock chỉ 90 nhưng PO delivered-to-date100

Có thể đã issue10 cho sử dụng nội bộ thay vì return supplier, hoặc đang nhìn available stock sau quality block. PO history và stock có scope khác nhau.

Truy movements. Không trừ mọi GI của material khỏi PO delivered quantity; ordinary consumption không thay commercial delivery của supplier.

### 21.8. Final Invoice X mà GR/IR vẫn có credit

Đây có thể là expected difference chưa được reconcile. Trong F03, received80/invoiced75 để lại250.000. Flag không là clearing posting.

Cần AP/buyer xác nhận invoice scope và xử lý GR/IR theo supported process. Không zero một account bằng một journal không source chỉ để report sạch.

### 21.9. Reversal làm received report âm

Kiểm signs và filtering original/cancellation pairs. Nếu giữ reversal−40 nhưng bỏ original+40 và thêm corrected30, report sẽ ra−10 thay net30.

Không sửa sign bằng absolute cho mọi lines; điều đó biến gross40+40+30 thành110. Cần history semantics đúng.

### 21.10. Đã “save” nhưng không có PO history

Có thể mới draft, inbound document, warehouse task hoặc API accepted chứ chưa material posting. Kiểm actual status và generated document references.

Một approval hoặc task completion không tự là GR. Đọc business result theo receiving path thực tế.

### 21.11. Completion flag không xuất hiện trong change-log extract

Kiểm thay đổi do business event và nguồn audit có bao phủ auto updates không. Material document/PO history/current state có thể chứng minh một update không nằm trong cùng manual-change extract.

Không xóa finding chỉ vì current flag X; vẫn cần giải thích nguyên nhân và quyết định manual close khi relevant. Một source đơn lẻ không nên được dùng làm toàn bộ audit.

### 21.12. Tất cả branches cộng vào stock tổng quá lớn

Kiểm scenario isolation. PART100, UNDER97, SHORT92, OVER110 và RETURN cases là test copies, không một purchase chain. Một workbook không có scenario key có thể cộng chúng thành kết quả vô nghĩa.

Khi tạo test data mới trên cùng material, stock report total có thể chứa mọi test documents. Dùng document/PO scope và controlled baseline; không tự xóa stock để làm bảng đẹp.

## 22. Quản trị việc đóng hàng loạt và điều chỉnh

### 22.1. Không chọn bằng tuổi PO duy nhất

Một PO cũ chưa giao có thể vẫn cần hàng; một PO mới có thể đã có approved cancellation. Selection đóng hàng loạt cần business criteria, owners và preview cụ thể.

Bảng candidate nên có ordered/net received, arithmetic remainder, dates, confirmations/inbound shipments, invoice state, quality/returns, buyer và close reason. Không chỉ lọc “hơn 90 ngày” rồi set tất cả flags.

Nếu task chỉ là kiểm thử, không thực hiện mass change production. Chuẩn bị candidate list/test result đủ review trước action có tác động.

### 22.2. Không suy close từ stock tồn thấp

Stock có thể đã dùng hết nhưng PO hoàn tất giao lâu rồi. Ngược lại, stock còn nhiều không chứng minh supplier không cần giao phần còn lại. Requirement và purchase agreement mới là cơ sở quyết định.

Các measures stock, open supply và consumption cần giữ riêng trong báo cáo.

### 22.3. Chỉnh tolerance sau một failed attempt

Nếu business chấp nhận delivery vượt110, cần change reference và authority. Test sau sửa phải ghi new setting, old/new PO version và any workflow/release impact.

Không thay config chung toàn plant để giải một PO exception nếu chỉ cần sửa item được phép. Phân tích blast radius của thay đổi settings dùng chung và chạy checks liên quan.

### 22.4. Reopen một item đã đóng

Cần chốt expected additional quantity, supplier agreement, dates và financial scope. Đọc lại confirmations/inbound delivery nếu có, vì thông tin cũ có thể không phản ánh quyết định mới.

Không tạo một PO duplicate chỉ để tránh reopen mà chưa được business quyết định. Nếu source mới thực sự cần PO mới, giữ cross-reference để requirement không bị double order.

### 22.5. Không mở rộng administrative controls ngoài phạm vi

Cấm mọi receipt sau completion có thể không phù hợp returns/reversals hoặc đặc thù logistics. Dùng capability theo scope và các exclusions thật, test correction flows cần tiếp tục hoạt động.

Một control chỉ tốt khi bảo vệ yêu cầu đúng mà không làm mất khả năng sửa source hợp lệ. Nếu cần exceptions, chúng phải có owner và audit, không là quyền bypass vô thời hạn.

## 23. Hồ sơ kiểm thử và tiêu chí hoàn thành

### 23.1. Evidence pack

| Nhóm | Nội dung |
|---|---|
| Scope | Deployment/release, app/API, PO/item category, stock/value model |
| Policy | Partial, finite tolerances, close authority và post-close requirement |
| Baseline | Ordered/unit, pre-state GR/IR, flags, schedules |
| Configuration | PO tolerances, unlimited, completion/message controls và extensions |
| Transactions | GR/return/reversal/replacement refs và signed quantities |
| Accounting | Values, journals, GR/IR và invoice refs khi trong scope |
| Status | Completion/final invoice/open readback trước và sau |
| Decision | Approved shortage, quantity/tolerance change và reopen references |
| Negative evidence | Error/warning, actor, no business posting khi expected |
| Integration | Business event key, attempts và duplicate handling |
| Reporting | Definitions total/due/gross/net, scenario và time snapshot |
| Limits | Các channels hoặc closing steps chưa test |

Tên file screenshot có thể hỗ trợ tra cứu nhưng không thay technical keys trong nội dung. Nếu report bỏ year/item, ghi nguồn bổ sung để xác định đúng document.

### 23.2. Mẫu bảng thực thi

| Case | Pre-state | Action/actor/time | Expected | Actual | Evidence | Kết luận |
|---|---|---|---|---|---|---|
| O02 | Net80, max110 | Thử31 bằng receiving user | Không post | Điền từ hệ thống | Message + history readback | PASS/exception |
| U04 | Net92, approved close8 | Purchasing action | Open0, net92 | Điền | Decision + PO/history | |
| R01 | GR100, complete trước return | Return10 | Replacement expectation theo design | Điền | Original/return/status | |
| F03 | GR80, IR75 | Delivery close | GR/IR250.000 vẫn được giải thích | Điền | Journal/history | |

Đừng sao expected sang actual khi chưa chạy. Nếu chỉ làm bài giấy, gọi bảng là expected test script. Technical PASS cần observed result.

### 23.3. Mẫu kết luận đủ phạm vi

Sau khi có actual evidence, có thể viết:

> Đã kiểm partial receipts theo PO item và quantity lũy kế. Nhánh PART nhận40,35,25 tạo net100; duplicate event không tăng quantity. Under5% và over10% được kiểm đúng biên95/110, cùng case vượt111 trong receiving path ghi ở hồ sơ. Nhánh SHORT giữ ordered100, net92 và accepted shortage8; Delivery Completed đưa expected open về0 mà không tạo receipt hoặc value cho tám units thiếu. Post-close behavior được báo riêng theo release/configuration. Return/reversal và invoice/GR/IR được đối chiếu theo references; delivery completion không được dùng thay financial clearing.

Đây là mẫu expected conclusion của bài học, không phải xác nhận một tenant SAP thật đã được thao tác trong lúc đọc tài liệu.

### 23.4. Tách các mức hoàn thành

| Kết quả | Bằng chứng cần |
|---|---|
| Test design sẵn sàng | Policy, baseline, expected và cases |
| Receipt posted | Material document và relevant accounting effect |
| Không còn kỳ vọng giao | Close decision/status và open readback |
| Hard-stop đạt | Negative attempt, message severity và không có posting trong scope |
| Invoice matched | Matching references, quantities/value và actual state |
| GR/IR reconciled | Accounting/maintenance evidence, không chỉ flags |
| Payment complete | Payment/bank references riêng |
| Exception closed | Root cause/correction và readback |

Một job hoặc work item “completed” không tự đạt tất cả các mức trên.

## 24. Bài tập thực hành

Tự giải trước khi đọc mục25. Mỗi branch độc lập, quantity EA và VND theo TOL-EX. Không thêm tax hoặc transactions ngoài câu hỏi.

### Bài 1 — Quantity definitions

PO100, GR60, xuất nội bộ20, không return. Stock còn bao nhiêu? Net PO received bao nhiêu? Supplier còn kỳ vọng giao bao nhiêu nếu chưa close? Vì sao không lấy stock40 làm delivered-to-date?

### Bài 2 — Partial receipts

PO-PART nhận40,35,25. Viết cumulative và open sau từng bước theo branch không complete sớm. Nếu user nhập75 như GR thứ hai thay35, cumulative sẽ bao nhiêu? Với over10%, attempt đó có nằm trong max110 không?

### Bài 3 — Under tolerance

PO100 under5%. Tính threshold. Nhận97 thiếu bao nhiêu phần trăm? Nhận40 chuyến đầu có tự phải bị cấm vì dưới95 không? Muốn chứng minh automatic completion ở97 cần evidence gì?

### Bài 4 — Approved short close

PO-SHORT net92, buyer phê duyệt không nhận thêm8. Nếu giữ ordered100, nêu ordered/net/shortage/open sau completion. Price50.000, invoice92 matched: actual value và original value không thực hiện là bao nhiêu? Có cần tạo GR8 hoặc expense400.000 để cân không?

### Bài 5 — Overdelivery và units

Pre-state net80, over10%. So attempts30 và31 trên hai copies. Một failed attempt31 có tự nghĩa system đã nhận30 không? Nếu 1 BOX =10 EA,11 BOX và12 BOX so với order100 nằm ở đâu?

### Bài 6 — Completion và hard-stop

Item net92 đã Delivery Completed. Supplier giao thêm5. Tại sao không thể chỉ nhìn indicator để kết luận system phải từ chối? Cần kiểm release/config/message/channel nào theo phạm vi tài liệu? Nếu policy yêu cầu hard-stop mà actual chỉ Warning, có đạt không?

### Bài 7 — Return và replacement

PO100 nhận100, return10. Tính gross/net và shortage. Branch có replacement10 thì kết quả cuối gì? Branch không replacement cần decision nào? Nếu100 nhận vào quality,8 reject nhưng chưa return, net GR có tự là92 không?

### Bài 8 — Reversal

Actual delivery30 nhưng receipt post40. Sau reversal40 và receipt30, net bằng bao nhiêu? Một report cộng absolute40+40+30 cho110 sai vì sao? Nếu invoice đã có, có tự do reverse receipt độc lập không?

### Bài 9 — Invoice và GR/IR

PO100, valuated GR80, invoice75, price50.000. Tính received value, invoiced value và GR/IR remainder. Đặt Delivery Completed hoặc Final Invoice có tự xóa remainder không? Có chứng minh supplier đã paid không?

### Bài 10 — Reporting và duplicate

Supplier confirmed100, ASN100, actual GR40. Report cộng240 “đã nhận” có đúng không? Receipt retry có message ID mới nhưng cùng business reference; cần kiểm gì trước tạo lại? Tolerance ở network confirmation có tự chứng minh ERP GR path đã kiểm giống hệt không?

## 25. Đáp án và giải thích

### Bài 1

~~~text
Stock =60 received −20 issued =40 EA
Net PO received =60 EA
Arithmetic remainder =100 −60 =40 EA
Operational expected =40 trong branch chưa close
~~~

Ordinary internal issue20 là việc dùng hàng đã nhận, không trả supplier. Nó không làm supplier còn nợ thêm20. Stock snapshot và purchase delivery history có scope khác nhau.

### Bài 2

| Bước | Receipt mới | Cumulative | Open expected |
|---|---:|---:|---:|
| P1 | 40 | 40 | 60 |
| P2 | 35 | 75 | 25 |
| P3 | 25 | 100 | 0 |

Nếu nhập GR thứ hai75 sau đã có40, cumulative115, vượt max110.75 là cumulative intended, không phải quantity chuyến mới. Cần ghi actual35, không post115 rồi sửa bằng một GI khác.

### Bài 3

~~~text
Threshold =100 ×95% =95
Shortage ở97 =3
Shortage rate =3%
~~~

Receipt40 có thể là partial hợp lệ, không bị cấm chỉ vì dưới95. Threshold dùng trong việc đánh giá shortage/completion theo setup, không mặc định minimum cho mỗi chuyến.

Automatic completion test cần actual setting, pre-flag, user không manual-select complete, GR document/cumulative97, post-flag và open/report readback. Chỉ thấy97 hoặc flag X chưa đủ chứng minh nguyên nhân automatic.

### Bài 4

~~~text
Ordered100; net92; arithmetic shortage8
Operational open0 sau supported completion trong branch

Actual received/invoiced value =92 ×50.000 =4.600.000
Original ordered part không thực hiện =8 ×50.000 =400.000
~~~

Không tạo receipt/expense cho missing8. Closing không làm received100. Cần approved decision và xử lý requirement còn lại theo scope. Nếu sửa ordered quantity thay vì chỉ completion, đó là branch khác cần change history.

### Bài 5

~~~text
80 +30 =110: đúng biên over10%
80 +31 =111: vượt giới hạn
~~~

Hard-stop failed attempt31 không tự tạo partial30. Phải readback net vẫn80 và không có posting, trừ khi một process thật có các business steps riêng đã được mô tả rõ.

11 BOX =110 EA, tại biên;12 BOX =120 EA, vượt. Kiểm conversion thật và entry/base/order units.

### Bài 6

Delivery Completed chủ yếu biểu thị không còn kỳ vọng receipt và ảnh hưởng open quantity. Ordinary behavior có thể vẫn cho receipt; releases/configurations có prevention control riêng.

Kiểm đúng release/capability, message/validation severity, configured scope, receiving channel và exclusions. Tài liệu SAP S/4HANA2025 FPS02 mô tả M7 506 Error có thể chặn trong scope, không áp tuyệt đối cho mọi release/process.

Nếu policy yêu cầu hard-stop mà user vẫn có thể continue qua Warning và post, chưa đạt. Ghi gap và phương án control supported, không báo PASS chỉ vì message xuất hiện.

### Bài 7

~~~text
Gross receipt100
Return10
Net received90
Arithmetic shortage10
~~~

Có replacement10: net100, stock100 nếu không movements khác, giữ original/return/replacement links. Không replacement: cần approved close cho net90 và status/open readback; shortage10% ngoài under5% của case.

Quality reject8 chưa return không tự giảm net GR100. Usable có thể92, còn8 ở stock/status khác. Cần actual movement để biết tác động delivered-to-date.

### Bài 8

~~~text
+40 original −40 reversal +30 correction =30 net
~~~

Absolute summation110 đo gross events theo cách sai mục đích, không phải net delivery. Nếu report bỏ original nhưng giữ reversal, cũng sai. Cần signed events hoặc supported cancellation semantics.

Nếu invoice đã có, correction phụ thuộc matching, settings và follow-on conditions. Không tự reverse độc lập theo giả định case trước invoice. Truy đúng original và xử lý financial links.

### Bài 9

~~~text
GR value =80 ×50.000 =4.000.000
Invoice =75 ×50.000 =3.750.000
GR/IR remainder =5 ×50.000 =250.000 credit trong branch
~~~

Delivery Completed không có clearing posting250.000. Final Invoice cũng không tự xóa difference hoặc chặn mọi future invoice. Cần quyết định invoice scope và supported GR/IR reconciliation/maintenance khi cần.

Invoice posted chưa chứng minh payment. Payment/bank là evidence riêng.

### Bài 10

Report240 sai metric: confirmed100, ASN100 và GR40 có thể cùng supply chain stages. Actual posted receipt mới40 trong dữ kiện.

Trước retry, tra business reference, message state, PO history/material document và accounting result; timeout có thể đã post. Message ID mới không tự là receipt mới. Không deduplicate chỉ bằng quantity/date vì hai deliveries hợp lệ có thể giống nhau.

Network confirmation tolerance không tự chứng minh ERP GR path giống hệt. Cần test từng layer trong integration scope và giữ actual references.

## 26. Những câu hỏi trước khi xác nhận kiểm thử

Trước khi ký kết quả, reviewer cần trả lời:

- Quantity đang nói tới ordered, confirmed, ASN, GR, stock hay usable?
- Những receipts/returns/reversals nào đã được net, theo unit và dấu nào?
- Tolerance áp cumulative item basis nào và settings runtime thực sự là gì?
- Short close có decision hợp lệ mà không sửa received history không?
- Operational open0 có được giải thích bằng completion hoặc đủ lượng không?
- Policy cần hard-stop hay chỉ không còn expected supply, và actual control có đúng khả năng release không?
- Return/replacement/correction có giữ đủ references và status readback chưa?
- Invoice completion, GR/IR và payment đã được tách khỏi delivery completion chưa?
- Test branches và reports có cùng scope/date/context không?

Một phép kiểm tốt không cố làm mọi quantity bằng100. Nó giữ đúng thực tế nhận hàng, giải thích phần thiếu/thừa, chứng minh trạng thái kỳ vọng và các controls trên nền tảng đang dùng.
