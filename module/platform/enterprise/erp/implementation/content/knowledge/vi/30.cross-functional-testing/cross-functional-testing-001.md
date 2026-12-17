# Đơn bán đến giao hàng, hóa đơn, thu tiền và ghi nhận sổ cái

## 1. Mục tiêu và phạm vi

Trong dịch vụ **ERP_IMPLEMENTATION**, doanh nghiệp lựa chọn giải pháp ERP, khảo sát chênh lệch, thiết kế quy trình, tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban, nghiệm thu, chuyển đổi hệ thống và hỗ trợ vận hành. Luồng Order-to-Cash (O2C) kết nối hoạt động bán hàng với kho, vận tải, lập hóa đơn, công nợ phải thu, thu tiền và kế toán tổng hợp. Một giao dịch chỉ được xem là hoàn tất khi dữ liệu và trạng thái xuyên suốt các bước khớp với nhau.

Bài học này hướng dẫn kiểm thử luồng từ lúc tạo đơn bán đến khi giao hàng, lập hóa đơn, xử lý trả hàng, thu tiền và ghi nhận sổ cái. Trọng tâm là xác định người thực hiện, người xác nhận và môi trường phù hợp cho từng bước; chuẩn bị dữ liệu đầu vào; kiểm tra bàn giao giữa các bộ phận; đối chiếu số lượng, giá trị và chứng từ; xử lý giao dịch lặp hoặc đến muộn; và nghiệm thu kết quả cuối.

Sau bài này, người học có thể:
- Vẽ được luồng O2C và các điểm tích hợp giữa ERP, WMS, TMS/POD, ngân hàng và hệ thống báo cáo.
- Phân công người tạo, người xử lý, người kiểm tra và người phê duyệt theo từng bước.
- Thiết kế test case cho đơn hàng, giữ chỗ, xuất kho, giao nhận, hóa đơn, trả hàng, thu tiền và GL.
- Phân biệt ngày giao thực tế với thời điểm ERP nhận thông điệp.
- Phát hiện duplicate, partial delivery, late event và sai lệch công nợ.
- Xác nhận kết quả theo từng chứng từ và số dư cuối kỳ.
- Chọn môi trường DEV, SIT, UAT, Pre-production và Production đúng mục đích.

**Phạm vi:** ví dụ dùng dữ liệu giả lập ở môi trường thử. Tên trạng thái, cách ghi nhận doanh thu, giá vốn, thuế, thời điểm chuyển quyền kiểm soát và tài khoản GL phải được xác nhận theo cấu hình ERP, chính sách kế toán và quy trình của doanh nghiệp.

## 2. Luồng Order-to-Cash tổng thể

O2C bắt đầu từ nhu cầu bán hàng và kết thúc khi khoản phải thu được thu, đối chiếu và phản ánh đúng trên sổ cái.

~~~mermaid
flowchart LR
    A["Sales order"] --> B["Credit and availability check"]
    B --> C["Reserve / allocate stock"]
    C --> D["Pick and dispatch"]
    D --> E["Transport and proof of delivery"]
    E --> F["Billing / AR invoice"]
    F --> G["Return / credit memo if applicable"]
    G --> H["Cash receipt / application"]
    H --> I["AR clearing and GL posting"]
    I --> J["Reconciliation and reporting"]
~~~

Một quy trình có thể đi qua nhiều hệ thống:
- ERP Sales quản lý khách hàng, đơn bán, giá, hạn mức tín dụng và billing.
- ERP Inventory/WMS quản lý tồn, giữ chỗ, picking, packing, xuất kho và hàng trả.
- TMS hoặc đơn vị vận tải ghi nhận chuyến, giờ giao và proof of delivery (POD).
- ERP AR quản lý hóa đơn, credit memo, open item và thu tiền.
- Bank channel hoặc sao kê xác nhận khoản tiền vào.
- ERP GL ghi nhận doanh thu, giá vốn, tồn kho, phải thu và tiền.
- Data platform/reporting tổng hợp KPI sau khi dữ liệu được xác nhận.

Không giả định một hệ thống là nguồn chủ cho tất cả trường. Đặc tả phải xác định nguồn cho order date, approved promised date, actual receipt time, shipped quantity, invoice amount, bank value date và posting date.

## 3. Mục tiêu kiểm thử và tiêu chí thành công

Kiểm thử O2C cần chứng minh đồng thời bốn lớp:

1. **Nghiệp vụ:** đơn được duyệt, giao đúng đối tượng, hóa đơn đúng và khoản thu được phân bổ đúng.
2. **Vận hành:** kho xuất đúng số lượng, vận tải cập nhật đúng chuyến, trả hàng đi đúng luồng.
3. **Dữ liệu:** khóa đơn, dòng đơn, delivery, invoice, return, receipt và GL có thể truy vết.
4. **Tài chính:** doanh thu, giảm trừ, giá vốn, tồn kho, AR, tiền và số dư GL được ghi nhận đúng.

Không chỉ kiểm tra trạng thái cuối là Closed. Phải kiểm tra từng chứng từ trung gian, các quantity/value, ngày hiệu lực, người thực hiện, người duyệt và bằng chứng nguồn.

## 4. Vai trò tham gia luồng O2C

| Vai trò | Trách nhiệm trong O2C |
|---|---|
| Sales Representative / Order Entry | Tạo đơn, kiểm tra khách hàng, sản phẩm, giá và điều kiện giao. |
| Credit Controller | Kiểm tra hạn mức, dư nợ, khoản giữ chỗ và phê duyệt giải phóng tín dụng. |
| Sales Process Owner | Xác nhận chính sách bán hàng, giá, điều kiện và kết quả đơn bán. |
| Warehouse Picker / Receiver | Giữ chỗ, lấy hàng, xác nhận số lượng, đóng kiện và xử lý hàng trả. |
| Warehouse Supervisor / Inventory Owner | Xác nhận tồn, vị trí, lot, xuất/nhập kho và kiểm kê. |
| Dispatcher / TMS Operator | Lập chuyến, cập nhật vận tải và truyền trạng thái giao nhận. |
| Transport Owner | Xác nhận lịch giao, POD, phí vận tải và ngoại lệ giao hàng. |
| Billing Clerk | Tạo hóa đơn theo chứng từ giao đủ điều kiện. |
| AR Clerk / Cash Application Clerk | Quản lý open item, credit memo, nhận và phân bổ tiền. |
| AR Owner | Xác nhận hóa đơn, giảm trừ, tuổi nợ và số dư phải thu. |
| Finance Controller / GL Owner | Xác nhận bút toán, kỳ kế toán và đối chiếu GL. |
| Integration Lead | Kiểm tra message, mapping, retry, duplicate và interface. |
| Test Lead | Điều phối test, coverage, defect và bằng chứng. |
| Environment Owner | Cấp phát, refresh, kết nối và bảo vệ môi trường. |
| Business Process Owner | Chấp nhận kết quả O2C xuyên phòng ban. |

Tên chức danh có thể khác nhau. Dự án cần gán người/nhóm cụ thể và người thay thế; không chỉ ghi chung “Sales”, “Kho” hoặc “Finance”.

## 5. Phân biệt người thực hiện và người xác nhận

- **Executor:** trực tiếp tạo đơn, xử lý giao dịch, chạy test hoặc tạo dữ liệu.
- **Reviewer/Validator:** kiểm tra bằng chứng, số lượng, trạng thái, phép tính và hậu điều kiện.
- **Business Approver:** phê duyệt ngoại lệ hoặc chấp nhận kết quả nghiệp vụ theo thẩm quyền.
- **Test Lead:** bảo đảm test case, môi trường, dữ liệu và bằng chứng được quản lý.
- **Process Owner:** chịu trách nhiệm cuối cùng về quy trình trong phạm vi được giao.

Người tạo đơn không tự phê duyệt hạn mức tín dụng của chính đơn đó nếu policy yêu cầu độc lập. Người nhập kho không tự xác nhận kiểm kê của mình. Người lập credit memo không tự duyệt điều chỉnh trọng yếu. Người phát triển interface không tự ký chấp nhận toàn bộ kết quả nghiệp vụ.

Với dự án nhỏ, có thể dùng kiểm soát bù đắp như reviewer độc lập, phê duyệt hai cấp hoặc log không thể sửa. Phải ghi rõ ai chấp nhận rủi ro còn lại.

## 6. RACI tham chiếu cho O2C

| Hoạt động | Executor (R) | Accountable (A) | Consulted (C) |
|---|---|---|---|
| Tạo sales order | Sales Order Entry | Sales Process Owner | Credit, Inventory |
| Credit check/release | Credit Controller | Credit Owner | Sales, Finance |
| Reserve/pick/dispatch | Warehouse User | Warehouse Owner | Sales, Inventory |
| TMS/POD update | Dispatcher/TMS Operator | Transport Owner | Warehouse, Customer Service |
| Billing | Billing Clerk | Billing/AR Owner | Sales, Tax, Finance |
| Return/credit memo | Returns Clerk, AR Clerk | Returns/AR Owner | Warehouse, Sales, Finance |
| Cash application | Cash Application Clerk | AR/Treasury Owner | Bank Integration |
| GL posting/reconciliation | Finance Tester/Accountant | Finance Controller | AR, Inventory, Billing |
| Interface and duplicate test | Integration Tester | Integration Lead | Process Owners |
| UAT sign-off | Key Users | Business Process Owner | Data Owner, Test Lead |

Mỗi hoạt động có một Accountable chính. Các owner khác xác nhận phần trách nhiệm của họ; chữ ký tổng hợp không thay thế chữ ký nghiệp vụ theo miền.

## 7. Phân công người thực hiện theo từng bước

| Bước | Người thực hiện | Người xác nhận |
|---|---|---|
| Kiểm tra customer/master và tạo SO | Sales Key User | Sales Owner |
| Kiểm tra credit exposure | Credit Controller | Credit Owner |
| Giữ chỗ và picking | Warehouse Picker | Warehouse Supervisor |
| Xác nhận xuất kho | Dispatcher/Shipping Clerk | Warehouse Owner |
| Cập nhật chuyến/POD | TMS Operator hoặc carrier sandbox | Transport Owner |
| Lập hóa đơn | Billing Clerk | AR/Billing Owner |
| Nhận hàng trả | Returns Clerk | Warehouse/Returns Owner |
| Lập credit memo | AR Clerk | AR Owner/Finance Controller |
| Nhận và phân bổ tiền | Cash Application Clerk | AR/Treasury Owner |
| Ghi nhận/đối chiếu GL | Finance Accountant | Finance Controller/GL Owner |
| Kiểm tra message và mapping | Integration Tester | Integration Lead |
| Tổng hợp test result | Test Lead | Business Process Owner |

Người xác nhận phải có đủ quyền xem chứng từ và báo cáo cần thiết. Không yêu cầu một người ký thay cho các domain owner mà họ không có thẩm quyền.

## 8. Chiến lược môi trường kiểm thử

| Môi trường | Mục đích O2C | Người dùng chính | Dữ liệu/kết nối |
|---|---|---|---|
| DEV | Kiểm tra rule giá, credit, billing, posting và code. | Developer, configurator. | Synthetic/masked; không nối dịch vụ production. |
| SIT | Chạy luồng ERP–WMS–TMS–AR–GL và message end-to-end. | Integration, functional, QA. | Test data được kiểm soát; endpoint sandbox. |
| UAT | Người dùng nghiệp vụ thực hiện O2C theo vai trò thật. | Sales, Credit, Warehouse, Transport, AR, Finance Key Users. | Dữ liệu đại diện, được duyệt và bảo vệ. |
| Pre-production | Diễn tập cutover, cấu hình, phân quyền và readiness. | Cutover, Operations, domain owners. | Snapshot/masked hoặc synthetic đã duyệt. |
| Production | Vận hành thật và smoke test sau release. | Người dùng được cấp quyền, Support. | Dữ liệu thật theo policy. |
| Training/Sandbox | Đào tạo và luyện quy trình. | Trainer, end users. | Dữ liệu giả lập hoặc ẩn danh. |

Có thể dùng chung hạ tầng nhưng phải tách tenant/client/schema, quyền, dữ liệu, endpoint và lịch refresh. Không để test gửi email cho khách thật, phát hành hóa đơn thật hoặc tạo giao dịch ngân hàng thật.

## 9. DEV: kiểm tra rule và thành phần

DEV dùng để kiểm tra logic nhỏ trước khi tích hợp:
- Kiểm tra giá, chiết khấu, thuế và điều kiện thanh toán.
- Kiểm tra credit limit và credit exposure.
- Kiểm tra quy tắc reserve, partial pick và issue stock.
- Kiểm tra điều kiện tạo billing từ delivery.
- Kiểm tra công thức credit memo và cash application.
- Unit test account determination và GL posting rule.
- Peer review, build/version và lưu test result.

DEV không phải môi trường ký nghiệm thu quy trình. Cấu hình và code đã test phải được định danh trước khi promote sang SIT.

## 10. SIT: kiểm thử tích hợp xuyên hệ thống

SIT kiểm tra message và dữ liệu qua từng ranh giới:
- ERP Sales gửi order/delivery request tới WMS.
- WMS trả picking, dispatch và goods issue.
- TMS/carrier trả shipment event và POD.
- ERP Billing nhận đủ điều kiện giao để lập invoice.
- AR nhận hóa đơn, credit memo và receipt.
- Bank channel trả statement/cash transaction.
- GL nhận bút toán từ các subledger.
- Data platform nhận dữ liệu báo cáo theo watermark.

SIT phải kiểm tra timeout, retry, duplicate event, event đến sai thứ tự, message bị từ chối, partial delivery và late-arriving data. Mỗi message có correlation ID, source document ID, target document ID và timestamp. Dùng sandbox hoặc simulator cho đối tác ngoài.

## 11. UAT: người dùng xác nhận quy trình

UAT chứng minh người dùng có thể hoàn thành quy trình O2C bằng role dự kiến sử dụng sau go-live.

Key User thực hiện các bước của vai trò mình. Sales Owner xác nhận đơn và giá; Credit Owner xác nhận hạn mức; Warehouse Owner xác nhận số lượng; Transport Owner xác nhận POD; AR Owner xác nhận hóa đơn/thu tiền; Finance Controller xác nhận GL. Consultant hỗ trợ giải thích cấu hình nhưng không làm thay toàn bộ kịch bản rồi yêu cầu người dùng ký.

Expected result phải được Business Owner duyệt trước. Test cần bao gồm tình huống bình thường, ngoại lệ, trả hàng, partial shipment, duplicate và phân quyền.

## 12. Pre-production, cutover và Production

Pre-production dùng release package gần production để diễn tập:
- Chốt dữ liệu và trạng thái đơn hàng đang mở.
- Kiểm tra customer, price, credit limit và inventory.
- Kiểm tra interface, batch và lịch job.
- Diễn tập billing, cash application và reconciliation.
- Kiểm tra quyền, user provisioning và audit.
- Đo thời gian, backup/restore, rollback và support roster.

Production smoke test nên ưu tiên thao tác read-only: đăng nhập bằng role, xem đơn/stock/dashboard được phép, kiểm tra queue và job health. Không tạo đơn, xuất kho, hóa đơn hoặc receipt thật chỉ để test nếu chưa có change approval, kịch bản, quyền và phương án xử lý được duyệt.

## 13. Chuẩn bị dữ liệu kiểm thử

Một test data set O2C cần có:
- Customer master, địa chỉ, payment terms, currency và credit limit.
- Product/SKU, UOM, price list, tax code và trạng thái bán.
- Inventory theo plant, warehouse, location, lot/serial và available quantity.
- Sales order, order line, requested/promised date và trạng thái.
- Delivery, shipment, POD và transport event.
- Invoice, credit memo, open item và due date.
- Bank statement/receipt reference.
- GL account, posting period và dimension.
- Test user/role cho từng bước.

Mỗi test set có ID, owner, trạng thái ban đầu, thời điểm tạo, môi trường và cách reset. Không dùng chung dữ liệu cho hai test độc lập nếu test trước đã thay đổi tồn, hạn mức hoặc công nợ mà không reset.

## 14. Tiền điều kiện và nguồn chủ dữ liệu

| Dữ liệu | Nguồn chủ cần xác định | Người xác nhận |
|---|---|---|
| Customer và credit limit | ERP Customer/Credit hoặc hệ thống được chỉ định | Customer/Credit Owner |
| Giá và điều kiện bán | ERP Pricing/Sales | Sales Owner |
| Stock on hand/available | ERP Inventory hoặc WMS theo thiết kế | Inventory Owner |
| Actual dispatch/receipt | WMS/TMS/POD theo hợp đồng dữ liệu | Warehouse/Transport Owner |
| Invoice và open AR | ERP Billing/AR | AR Owner |
| Bank receipt/value date | Sao kê/kênh ngân hàng được xác thực | Treasury/Finance Owner |
| Revenue/COGS/AR/Bank GL | ERP Finance | Finance Controller |

Nếu hai hệ thống mâu thuẫn, áp dụng quy tắc nguồn chủ và ưu tiên đã phê duyệt. Không tự chọn timestamp mới nhất hoặc số dư dễ khớp hơn.

## 15. Kiểm thử tạo đơn bán và hạn mức tín dụng

Executor Sales tạo đơn theo customer, product, quantity, price, currency, ship-to, requested date và payment terms. Credit Controller xác nhận credit exposure gồm dư nợ hiện tại, đơn đang giữ hạn mức và các khoản theo policy. Sales không tự gỡ credit hold.

Kết quả cần kiểm tra:
- Customer đang active và đủ điều kiện giao dịch.
- Price, UOM, tax và currency đúng.
- Quantity không vượt giới hạn nghiệp vụ.
- Credit exposure được tính theo đúng quy tắc.
- Nếu vượt hạn mức, đơn hoặc giao hàng bị giữ và có reason code.
- Người giải phóng hold có đúng quyền và để lại audit trail.
- Khi invoice được lập, order commitment được thay bằng AR theo rule; không tính cả hai lần.

## 16. Kiểm thử giữ chỗ, picking và xuất kho

Warehouse nhận yêu cầu từ sales order và kiểm tra available stock, reserved stock, blocked stock, lot/serial và vị trí.

Test cần chứng minh:
- Không xuất vượt available quantity.
- Giữ chỗ gắn đúng sales order line.
- Partial pick để lại lượng còn mở.
- Pick, pack và dispatch tạo liên kết chứng từ đúng.
- Goods issue giảm stock đúng một lần.
- Event scanner gửi lặp không giảm stock lần hai.
- Thay đổi quantity trước dispatch được phản ánh có kiểm soát.
- Hàng trả được nhập lại theo trạng thái và vị trí riêng.

Không chỉ kiểm tra tổng tồn kho; phải kiểm tra theo item, warehouse, location, lot/serial và trạng thái.

## 17. Kiểm thử vận tải và Proof of Delivery

TMS/carrier nhận shipment và trả trạng thái pickup, in-transit, delivered hoặc exception. Cần lưu:
- Shipment/trip ID.
- Delivery ID và order line.
- Actual dispatch timestamp.
- Approved promised timestamp mới nhất.
- Actual receipt timestamp/POD.
- Carrier, vehicle, quantity và exception.
- ERP receive timestamp của event.

Để đo giao đúng hạn, so actual receipt với latest approved promised time. ERP receive timestamp chỉ đo độ trễ đồng bộ, không phải giờ khách nhận hàng. Nếu lịch giao thay đổi, lưu lịch ban đầu, lịch đã duyệt và người duyệt; không âm thầm ghi đè lịch cũ.

## 18. Kiểm thử lập hóa đơn và công nợ phải thu

Billing chỉ được lập khi có căn cứ theo chính sách: delivery/goods issue, POD hoặc điều kiện ghi nhận doanh thu được duyệt. Test cần xác nhận:
- Hóa đơn tham chiếu đúng sales order và delivery line.
- Quantity, unit price, discount, tax và currency đúng.
- Một đơn giao nhiều lần có thể lập một hoặc nhiều hóa đơn theo policy.
- Không lập hóa đơn hai lần cho cùng lượng đã billing.
- Posting date và kỳ kế toán đúng.
- AR open item, due date và customer đúng.
- Revenue, tax và AR account determination đúng.

Một hóa đơn có thể bao phủ nhiều lần giao. Khi đó phải kiểm tra phân bổ lượng/giá trị theo từng delivery, không chỉ so tổng invoice.

## 19. Kiểm thử trả hàng và credit memo

Luồng trả hàng cần giữ liên kết với hóa đơn và delivery gốc:
1. Customer Service nhận yêu cầu trả và xác định lý do.
2. Returns Owner phê duyệt điều kiện trả.
3. Warehouse nhận hàng, kiểm tra chất lượng và đưa vào đúng status/location.
4. AR lập credit memo theo lượng/giá trị đủ điều kiện.
5. Finance kiểm tra doanh thu giảm, thuế và giá vốn/stock reversal.
6. Đối chiếu lại open AR.

Kiểm thử gửi lại cùng return ID không tạo phiếu nhập kho, kiện hàng hoặc credit memo lần hai. Hàng trả có thể về available, quality inspection, blocked hoặc scrap; không mặc định tất cả hàng trả đều bán lại được.

## 20. Kiểm thử thu tiền và phân bổ cash receipt

Cash Application nhận tiền theo bank statement, remittance advice hoặc kênh được duyệt. Kiểm tra:
- Customer và invoice reference.
- Amount/currency và bank value date.
- Khoản thu đủ, thiếu, thừa hoặc không rõ đối tượng.
- Một receipt phân bổ nhiều invoice hoặc một invoice thu nhiều lần.
- Phí ngân hàng, FX và chênh lệch nếu có.
- Receipt event/statement line gửi lặp.
- Open AR sau khi phân bổ.

Không tất toán invoice chỉ vì có thông báo nhận file. Cần bằng chứng tiền vào và quy tắc đối chiếu phù hợp. Một statement line chỉ được ghi nhận một lần.

## 21. Kiểm thử ghi nhận sổ cái

O2C ảnh hưởng đến nhiều tài khoản. Tài khoản cụ thể phụ thuộc chart of accounts và cấu hình, nhưng cần kiểm tra bản chất:
- Invoice: debit AR, credit revenue và tax payable nếu có.
- Goods issue: debit COGS, credit inventory.
- Credit memo: giảm AR và doanh thu/contra-revenue; xử lý thuế theo rule.
- Return receipt: tăng inventory hoặc tài sản phù hợp, đồng thời đảo/điều chỉnh COGS theo policy.
- Cash receipt: debit bank/cash, credit AR.
- Discount, bank fee và FX difference được hạch toán theo rule riêng.

Kiểm tra posting date, document date, period, currency, dimension và reversal. Không post journal thủ công để ép subledger bằng GL khi chưa tìm root cause.

## 22. Kịch bản thực hành TM-08: dữ liệu nền O2C

Bộ thực hành **TM-08 · Từ đơn mua đến khóa sổ công ty thương mại** dùng công ty TM01, kho K01, tháng 06/2026, giờ Việt Nam; chốt sổ lúc 23:59 ngày 30/06/2026. Ca chính dùng VND; thuế, chiết khấu và chênh lệch tỷ giá bằng 0. Hàng HH-08 tính theo chiếc. Tồn đầu kỳ, AR và AP đầu kỳ của ca chính bằng 0.

Hàng được chuẩn bị trước cho luồng bán:
- GR-81 nhận 60 chiếc ngày 04/06.
- GR-82 nhận thêm 40 chiếc ngày 07/06.
- Tổng tồn trước khi bán: 100 chiếc.
- Giá mua ban đầu: 100.000 VND/chiếc.
- IN-08 là cước mua 1.000.000 VND, phân bổ theo số lượng cho toàn bộ 100 chiếc, kể cả hàng đã bán; tăng giá thành 10.000 VND/chiếc.
- Giá thành sau phân bổ: 110.000 VND/chiếc.

Phần mua hàng là tiền điều kiện dữ liệu cho bài O2C. Bài tập trung vào đơn bán, giao hàng, hóa đơn, trả hàng, thu tiền và GL; không cộng thêm các nhánh mua hàng hoặc thanh toán nhà cung cấp vào kết quả O2C.

## 23. Thực hành chính: SO-08 đến AR-08

Ngày 09/06, Sales tạo SO-08 bán chịu 75 chiếc HH-08 cho KH-08, giá 160.000 VND/chiếc. Tổng giá trị hàng là 12.000.000 VND. Hạn mức còn lại trước khi bán là 13.000.000 VND nên đơn thuộc phạm vi được phép xử lý theo dữ kiện ca chính.

Kho giao:
- DL-81: 50 chiếc từ A01 ngày 10/06.
- DL-82: 25 chiếc từ A02 ngày 11/06.

Ngày 12/06, sau khi nhận đủ phiếu xuất, Billing lập một hóa đơn AR-08 trị giá 12.000.000 VND cho cả hai lần giao. Người kiểm thử phải chứng minh:
- SO-08 có 75 chiếc và đúng giá.
- DL-81 + DL-82 = 75 chiếc.
- Mỗi delivery chỉ xuất kho một lần.
- AR-08 tham chiếu đúng hai lần giao và lập đúng một lần.
- Customer, currency, due date và posting period chính xác.

## 24. Thực hành trả hàng RT-08 và credit memo CM-08

Ngày 12/06 lúc 10:00, khách trả 5 chiếc lô L8 từ DL-82. Hàng được nhập vào kiện mới HU-RT08 tại A02. RT-08 và CM-08 ghi nhận việc trả hàng, giảm phải thu 800.000 VND.

Kiểm thử cần:
- Liên kết RT-08 với DL-82 và AR-08.
- Nhập lại đúng 5 chiếc vào HU-RT08, giữ trạng thái và vị trí.
- Lập CM-08 đúng 800.000 VND, không vượt giá trị hàng trả.
- Giảm AR đúng một lần.
- Gửi lại RT-08 với cùng mã không tạo kiện, phiếu nhập hoặc credit memo thứ hai.
- Cập nhật giá vốn và tồn theo policy.

Sau giao 75 chiếc và nhận lại 5 chiếc, lượng bán ròng là 70 chiếc. Tồn vật lý cuối kỳ là 30 chiếc, phân bố:
- A01/HU-81: 10 chiếc.
- A02/HU-82: 15 chiếc.
- A02/HU-RT08: 5 chiếc.

## 25. Thực hành thu tiền RC-08 và đối chiếu AR

Ngày 20/06, công ty nhận 8.000.000 VND từ KH-08, tham chiếu AR-08 qua RC-08.

Phép đối chiếu:
- Hóa đơn AR-08: 12.000.000 VND.
- Credit memo CM-08: 800.000 VND.
- Thu tiền RC-08: 8.000.000 VND.
- AR còn mở: **3.200.000 VND**.

Cash Application Clerk thực hiện phân bổ; AR Owner kiểm tra invoice reference, customer, amount, currency và số dư còn mở; Treasury/Finance xác nhận bank receipt. Nếu RC-08 được import hoặc gửi lại cùng reference, hệ thống không tạo lần thu thứ hai.

## 26. Đối chiếu giao nhận FO-81 và FO-82

Dùng giờ nhận thực tế trừ giờ hẹn đã được khách duyệt gần nhất. Số dương là trễ.

| Chuyến | Xuất kho | Hẹn ban đầu | Hẹn đã duyệt | Khách nhận | ERP nhận phiếu xuất |
|---|---|---|---|---|---|
| FO-81 | 10/06 08:00 | 10/06 10:00 | 10/06 10:00 | 10/06 09:50 | 10/06 08:05 |
| FO-82 | 11/06 08:30 | 10/06 11:00 | 11/06 11:00 | 11/06 11:20 | 12/06 07:30 |

Khách duyệt dời lịch FO-82 vào 09:00 ngày 10/06. FO-81 sớm 10 phút; FO-82 trễ 20 phút theo lịch đã duyệt, nhưng trễ 24 giờ 20 phút nếu so lịch gốc. Phiếu xuất DL-82 về ERP sau 23 giờ.

Transport Owner xác nhận mốc hẹn và POD. Integration Lead xác nhận timestamp nhận event. Báo cáo phải tách:
- Hiệu suất giao hàng so với lịch đã duyệt.
- Độ trễ truyền/nhận sự kiện vào ERP.
- Ngày ghi sổ của chứng từ và kỳ báo cáo.

Không dùng ngày ERP nhận phiếu xuất làm giờ khách nhận hàng.

## 27. Kết quả đối chiếu tài chính và tồn kho

Với giá thành 110.000 VND/chiếc:
- Giá vốn 75 chiếc đã giao: 8.250.000 VND.
- Giá vốn 5 chiếc được trả lại: 550.000 VND.
- Giá vốn thuần của 70 chiếc bán ròng: **7.700.000 VND**.
- Tồn cuối kỳ 30 chiếc: **3.300.000 VND**.

Về doanh thu và phải thu:
- Doanh thu hóa đơn AR-08: 12.000.000 VND.
- Giảm trừ CM-08: 800.000 VND.
- Doanh thu thuần: **11.200.000 VND**.
- Tiền thu RC-08: 8.000.000 VND.
- AR còn mở: **3.200.000 VND**.

Theo cách tính đơn giản trong ca chính, lãi gộp là 11.200.000 trừ 7.700.000, bằng **3.500.000 VND**. Cước giao hàng cho khách, nếu có, phải được hạch toán riêng vào chi phí bán hàng theo dữ kiện và policy; không cộng vào giá mua tồn kho.

Đối chiếu riêng cước vận tải bán hàng: FO-81 có cước 600.000 VND và FO-82 có cước 400.000 VND trước phụ phí. VC-02 yêu cầu 1.150.000 VND do lặp một phụ phí 50.000; chỉ chấp nhận **1.100.000 VND** sau điều chỉnh. Khoản này hạch toán riêng vào chi phí bán hàng và còn chưa thanh toán tại ngày chốt. Nếu tính phần còn lại sau cước bán, 3.500.000 trừ 1.100.000 bằng **2.400.000 VND**. Không đưa cước bán vào giá thành HH-08.

Các số này là expected result để đối chiếu test. Tài khoản GL cụ thể và thời điểm ghi nhận phải theo cấu hình và chính sách kế toán đã duyệt.

## 28. Test case độc lập: chặn hạn mức tín dụng

Đây là nhánh thử riêng; reset dữ liệu trước và sau khi chạy, không cộng vào số SO-08/AR-08 ở các mục trên.

- Hạn mức KH-08: 13.000.000 VND.
- Dư nợ cũ: 2.000.000 VND.
- Chưa có đơn giữ hạn mức.
- SO-CR08 trị giá 12.000.000 VND làm tổng dự kiến thành 14.000.000, vượt 1.000.000 VND.
- Hệ thống phải chặn giao và ghi lý do; Sales không được tự gỡ.
- Sau khi đối chiếu khoản thu nợ cũ 1.500.000 VND, Credit Controller kiểm tra lại.
- Trưởng tín dụng phê duyệt REL-08; tổng exposure sau duyệt là 12.500.000, còn 500.000 VND.
- Khi lập hóa đơn, thay phần commitment trên đơn bằng AR tương ứng; không tính cả hai lần.

Executor là Sales Key User và Credit Controller; reviewer là Credit Risk/Finance Tester; approver là Credit Owner. Chạy ở SIT để kiểm tra rule và ở UAT để xác nhận quyền, lý do hold và phê duyệt.

## 29. Ma trận test case, người chạy và môi trường

| Test ID | Kịch bản | Executor | Reviewer/Approver | Môi trường |
|---|---|---|---|---|
| O2C-01 | Tạo SO-08, kiểm tra giá và credit | Sales Tester | Sales/Credit Owner | SIT, UAT |
| O2C-02 | Reserve/pick 50 + 25 chiếc | Warehouse Tester | Inventory Owner | SIT, UAT |
| O2C-03 | DL-82 event gửi lặp | WMS Integration Tester | Integration/Warehouse Owner | SIT |
| O2C-04 | FO-81/FO-82 và POD | TMS Tester | Transport Owner | SIT, UAT |
| O2C-05 | Lập AR-08 từ hai delivery | Billing Tester | AR Owner | SIT, UAT |
| O2C-06 | RT-08 và CM-08 | Returns/AR Tester | Returns/AR Owner | SIT, UAT |
| O2C-07 | RC-08 và cash application | Cash Application Tester | Treasury/AR Owner | SIT, UAT |
| O2C-08 | Revenue/COGS/Inventory/AR/Bank GL | Finance Tester | Finance Controller | SIT, UAT |
| O2C-09 | Credit hold và REL-08 | Sales/Credit Tester | Credit Owner | SIT, UAT |
| O2C-10 | Report và as-of close | BI/Finance Tester | KPI Owner/Finance Controller | UAT, Pre-production |

Mỗi test case cần Requirement ID, test data ID, build/config version, expected/actual, evidence, defect ID và run status. Negative test và nhánh độc lập phải được đánh dấu để không cộng kết quả vào ca chính.

## 30. Quy trình thực hiện một test run

1. Test Lead xác nhận requirement, test case, executor, reviewer, approver và environment.
2. Environment Owner xác nhận build, endpoint, user role, data version và trạng thái kết nối.
3. Data Owner xác nhận dữ liệu đầu vào, số dư, quantity và trạng thái ban đầu.
4. Executor chạy đúng kịch bản, ghi timestamp và document ID ở từng bước.
5. Integration Tester kiểm tra message/correlation ID và target record.
6. Reviewer đối chiếu actual với expected ở cả hệ thống nguồn và đích.
7. Domain Owner xác nhận ý nghĩa nghiệp vụ.
8. Test Lead ghi Pass/Fail/Blocked/Not Run và defect liên quan.
9. Sau khi sửa lỗi, chạy retest và regression có kiểm soát.
10. Lưu bằng chứng và quyết định đóng test.

Không sửa expected result sau khi nhìn thấy actual result để làm cho test pass. Thay đổi tiêu chí phải có change request và phê duyệt.

## 31. Defect, bằng chứng và khả năng truy vết

Defect phải có ID, severity, priority, test case, requirement, environment, build, steps to reproduce, expected/actual, evidence, business impact, owner sửa, target fix, retest và người đóng lỗi.

Bằng chứng O2C tối thiểu:
- Sales order và credit decision.
- Reservation, pick list, goods issue và delivery note.
- TMS shipment event, POD và approved promised time.
- Invoice, credit memo, due date và open item.
- Return receipt, stock status/location và quantity.
- Bank statement/receipt reference.
- GL journal, subledger report và reconciliation.
- Message ID, correlation ID, event sequence, retry count và timestamp.
- Executor, reviewer, approver và role.

Chuỗi truy vết phải đi được từ SO line → delivery line → POD → invoice line → return/credit memo → cash receipt → GL. Nếu thiếu một khóa liên kết hoặc timestamp, mở exception thay vì tự ghép theo mô tả.

## 32. Entry/exit criteria và nghiệm thu

| Giai đoạn | Điều kiện vào | Điều kiện ra |
|---|---|---|
| DEV | Requirement và cấu hình sẵn sàng. | Unit test đạt, peer review xong. |
| SIT | Build, endpoint, test data và user role sẵn sàng. | Luồng ERP–WMS–TMS–AR–GL đạt, duplicate/late event được xử lý. |
| UAT | SIT đạt, expected result được duyệt. | Sales, Credit, Warehouse, Transport, AR và Finance ký đúng phạm vi. |
| Pre-production | UAT sign-off, release package và cutover plan được duyệt. | Rehearsal, reconciliation, restore/rollback và readiness đạt. |
| Production | Change approval, backup, support roster và go/no-go. | Smoke test, monitoring và handover đạt. |

Không chỉ dựa vào tỷ lệ test pass. Phải xử lý defect Critical, đánh giá High theo thẩm quyền, xác nhận số dư trọng yếu và giữ đủ thời gian rollback.

## 33. Chữ ký theo domain và quyết định go/no-go

- Sales Process Owner: đơn, giá, customer và chính sách bán.
- Credit Owner: hạn mức, hold/release và exposure.
- Warehouse/Inventory Owner: số lượng, vị trí, goods issue và return.
- Transport Owner: lịch giao, POD và ngoại lệ vận tải.
- AR Owner: invoice, credit memo, cash application và open AR.
- Finance Controller/GL Owner: revenue, COGS, inventory, AR, cash và kỳ kế toán.
- Integration Lead: interface, retry, duplicate, late event và correlation.
- Test Lead: coverage, defect, evidence và khuyến nghị test.
- Steering Committee/Change Authority: quyết định go/no-go theo governance.

Chỉ xem xét go-live khi các owner ký phần thuộc trách nhiệm, không còn lỗi Critical chưa giải quyết, dữ liệu và GL đối chiếu đạt, phân quyền đúng, interface/monitoring hoạt động, support roster sẵn sàng và cutover rehearsal còn đủ cửa sổ rollback.

## 34. Các lỗi thường gặp

| Lỗi | Hệ quả | Cách phòng ngừa |
|---|---|---|
| Chỉ test tạo đơn và hóa đơn | Bỏ sót kho, vận tải, thu tiền và GL. | Test end-to-end xuyên phòng ban. |
| Dùng ERP receive time làm delivery time | Sai KPI giao đúng hạn. | Dùng POD/actual receipt và approved promised time. |
| Gửi lại DL-82 làm xuất kho lần hai | Tồn kho giảm trùng. | Idempotency theo delivery/event ID. |
| Lập hóa đơn trước khi đủ điều kiện | Sai doanh thu và AR. | Kiểm tra delivery/billing status theo policy. |
| Gửi lại RT-08 tạo credit memo lần hai | Giảm AR và tăng tồn trùng. | Khóa duy nhất cho return reference. |
| Phân bổ thu tiền không đúng invoice | Sai tuổi nợ và open AR. | Đối chiếu customer, invoice, amount và reference. |
| Credit hold bị Sales tự gỡ | Vượt hạn mức và mất kiểm soát. | Tách maker-checker và Credit Owner approval. |
| Chỉ đối chiếu tổng GL | Che sai lệch theo customer/item. | Reconcile record-level và theo dimension. |
| Test dữ liệu không reset | Kết quả các nhánh bị cộng dồn. | Tách test set và trạng thái ban đầu. |
| Dùng dữ liệu thật hoặc endpoint production trong SIT | Phát sinh giao dịch ngoài ý muốn. | Sandbox, synthetic data và endpoint isolation. |

## 35. Checklist nghiệm thu luồng O2C

- [ ] Customer, credit limit, price, tax, UOM và payment terms được xác nhận.
- [ ] Sales order có ID, owner, trạng thái và approved quantity/value.
- [ ] Credit exposure và hold/release có reason, approver và audit.
- [ ] Reservation, pick, dispatch và goods issue khớp theo item/location/lot.
- [ ] Partial delivery và duplicate scan không làm sai tồn.
- [ ] TMS/POD lưu actual receipt và approved promised timestamp.
- [ ] Độ trễ giao hàng được tách khỏi độ trễ tích hợp.
- [ ] Billing tham chiếu đúng delivery và không lập trùng.
- [ ] AR open item, due date, customer và amount đúng.
- [ ] Return/credit memo liên kết chứng từ gốc và không ghi nhận hai lần.
- [ ] Cash receipt được phân bổ đúng invoice và chỉ ghi nhận một lần.
- [ ] Revenue, COGS, inventory, AR, bank và GL đối chiếu được.
- [ ] Test case có executor, reviewer, approver và environment.
- [ ] Test data, reset, build và endpoint được quản lý.
- [ ] SIT/UAT có đủ normal, negative, duplicate, partial và late-event cases.
- [ ] Evidence có document ID, correlation ID, timestamp và user role.
- [ ] Domain owners ký đúng phạm vi; Test Lead tổng hợp coverage và defect.
- [ ] Go/no-go có đủ bằng chứng và cửa sổ rollback.

**Kết luận:** luồng O2C chỉ được nghiệm thu khi đơn bán, giữ chỗ, xuất kho, giao nhận, hóa đơn, trả hàng, thu tiền và bút toán GL liên kết đúng theo từng chứng từ. Người thực hiện phải tạo được bằng chứng ở mỗi bước; người xác nhận phải kiểm tra cả kết quả nghiệp vụ và số liệu xuyên hệ thống. DEV giúp kiểm tra logic, SIT chứng minh tích hợp, UAT xác nhận quy trình thực tế, Pre-production chứng minh khả năng chuyển đổi và Production smoke test xác nhận dịch vụ sau phát hành. Kịch bản TM-08 cho thấy các kiểm soát về giao hàng, event lặp, credit memo và thu tiền cần được kiểm tra cùng nhau để bảo đảm tồn kho, doanh thu, giá vốn và công nợ cuối kỳ khớp và có thể truy vết.
