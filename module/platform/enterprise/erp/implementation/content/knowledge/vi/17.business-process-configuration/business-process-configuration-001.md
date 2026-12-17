# Tham số mua hàng, bán hàng, kho và tài chính theo quy trình đích

> **Chương:** Cấu hình nghiệp vụ  
> **Học phần:** ERP_IMPLEMENTATION — Lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Chuyển quy trình TO-BE thành các nhóm tham số ERP có mục đích, phạm vi áp dụng, chủ sở hữu và giá trị được phê duyệt.
2. Xác định tham số cốt lõi cho mua hàng (P2P), bán hàng (O2C), kho (Inventory/Warehouse) và tài chính (R2R/AP/AR/GL).
3. Phân biệt tham số toàn cục, tham số theo pháp nhân/đơn vị/kho, tham số theo loại giao dịch và dữ liệu chủ.
4. Phân tích ảnh hưởng phụ thuộc giữa các phân hệ để xác định đúng thứ tự cấu hình và kiểm thử xuyên quy trình.
5. Xây dựng parameter register, ghi nhận quyết định cấu hình, kiểm soát thay đổi và chuẩn bị bằng chứng SIT/UAT, cutover và vận hành.

## 2. Tham số nghiệp vụ trong ERP là gì?

**Tham số nghiệp vụ** là giá trị hoặc quy tắc có thể cấu hình để hệ thống xử lý giao dịch theo chính sách và quy trình đã duyệt. Ví dụ: ngưỡng duyệt PO, số ngày thanh toán, dung sai đối chiếu hóa đơn, quy tắc xuất kho theo lô, ngưỡng cảnh báo tín dụng hoặc lịch khóa kỳ.

Một tham số tốt phải trả lời được:

- Hệ thống cần điều khiển hành vi nào?
- Quy trình hoặc yêu cầu nào làm căn cứ cho giá trị này?
- Áp dụng cho toàn tập đoàn, pháp nhân, business unit, kho, nhóm hàng hay loại giao dịch nào?
- Ai sở hữu và ai có quyền thay đổi?
- Giá trị có ngày hiệu lực từ khi nào đến khi nào?
- Khi giá trị thay đổi, giao dịch đang mở có bị ảnh hưởng không?
- Kiểm thử nào chứng minh tham số hoạt động đúng?

**Cấu hình nghiệp vụ không đồng nghĩa nhập giá trị tùy ý vào màn hình quản trị.** Mỗi giá trị phải có lý do, nguồn phê duyệt và bằng chứng kiểm tra. Nếu doanh nghiệp chưa thống nhất chính sách, không nên để nhóm kỹ thuật tự chọn một con số rồi coi đó là quy trình đích.

### 2.1. Phân biệt tham số, dữ liệu chủ và giao dịch

| Đối tượng | Ý nghĩa | Ví dụ |
|---|---|---|
| **Tham số/quy tắc** | Điều khiển cách hệ thống xử lý | Ngưỡng duyệt 100 triệu; dung sai giá 1% |
| **Dữ liệu chủ (master data)** | Đối tượng được sử dụng trong giao dịch | Nhà cung cấp, khách hàng, mặt hàng, kho |
| **Dữ liệu tham chiếu (reference data)** | Danh mục mã hoặc tập giá trị dùng chung | Tiền tệ, đơn vị tính, điều khoản thanh toán, tax code |
| **Dữ liệu giao dịch** | Sự kiện phát sinh khi vận hành | PR, PO, GR, invoice, sales order, payment |
| **Quyền truy cập** | Người dùng được làm gì trên phạm vi nào | Buyer tạo PO; approver duyệt theo hạn mức |

Ví dụ, điều khoản thanh toán NET30 là dữ liệu tham chiếu hoặc cấu hình điều khoản; việc gán NET30 cho một nhà cung cấp là thuộc tính dữ liệu chủ; số ngày đến hạn của một hóa đơn cụ thể là dữ liệu giao dịch được xác định theo điều khoản và ngày chứng từ. Không nhầm lẫn ba lớp này khi thiết kế hoặc chuyển dữ liệu.

### 2.2. Nguyên tắc thiết kế

1. **Bắt đầu từ TO-BE:** cấu hình phản ánh luồng đã được process owner phê duyệt.
2. **Ưu tiên chuẩn:** dùng chức năng và tham số chuẩn của ERP trước khi phát triển mở rộng.
3. **Đúng phạm vi:** chỉ khác giá trị ở pháp nhân/kho khi có lý do rõ.
4. **Tối thiểu và có kiểm soát:** không tạo nhiều biến thể hoặc tham số trùng mục đích.
5. **Có hiệu lực thời gian:** lưu ngày bắt đầu/kết thúc khi chính sách thay đổi.
6. **Truy vết được:** giá trị, nguồn quyết định, người sửa và kết quả test phải tra cứu được.
7. **Kiểm thử theo biên:** thử dưới ngưỡng, đúng ngưỡng, vượt ngưỡng và các ngoại lệ.
8. **Đánh giá liên phân hệ:** một tham số mua hàng có thể tác động kho, AP, GL và dòng tiền.

## 3. Xác định phạm vi áp dụng và thứ tự ưu tiên tham số

### 3.1. Các cấp phạm vi phổ biến

| Cấp | Ví dụ | Câu hỏi thiết kế |
|---|---|---|
| **Global/group** | Group chart, mã tiền tệ, quy tắc kiểm soát tập đoàn | Có áp dụng cho mọi pháp nhân không? |
| **Legal entity/company** | Kỳ kế toán, tài khoản ngân hàng, thuế, local chart | Pháp nhân nào chịu trách nhiệm ghi nhận và kê khai? |
| **Business unit** | Nhóm mua, nhóm bán, hạn mức ngân sách | Đơn vị nào sở hữu giao dịch? |
| **Site/warehouse** | Kho, subinventory, bin, lịch làm việc | Giao dịch phát sinh ở địa điểm nào? |
| **Transaction type** | PO nguyên vật liệu, PO dịch vụ, đơn bán nội địa | Loại nghiệp vụ nào quyết định quy tắc? |
| **Item/customer/supplier class** | Hàng có quản lý lô, khách hàng cần kiểm tra tín dụng | Thuộc tính đối tượng nào làm thay đổi cách xử lý? |
| **User/role** | Người được duyệt theo cấp và phạm vi | Ai có quyền thao tác hoặc phê duyệt? |

Không phải ERP nào cũng có đúng các cấp hoặc cơ chế kế thừa giống nhau. Cần đối chiếu khả năng sản phẩm đã chọn, xác định nơi cấu hình thực tế và ghi lại quy tắc khi hai cấp có giá trị khác nhau.

### 3.2. Quy tắc ưu tiên khi nhiều cấp cùng có giá trị

Một mô hình tham khảo:

~~~text
Global policy
    -> Legal entity policy
        -> Business unit / site policy
            -> Transaction type / category
                -> Approved exception
~~~

Đây là **mô hình quản trị**, không phải thứ tự ghi đè mặc định của mọi ERP. Thứ tự thực tế phải được xác minh bằng tài liệu nền tảng và thử nghiệm cấu hình. Các chính sách trọng yếu như SoD, kiểm soát pháp lý hoặc hạn mức tối thiểu có thể không cho phép cấp dưới ghi đè. Ngoại lệ phải được phê duyệt, có phạm vi và thời hạn.

### 3.3. Khi nào nên dùng một giá trị chung?

Dùng một giá trị toàn cục khi:

- Chính sách tập đoàn bắt buộc thống nhất.
- Ý nghĩa nghiệp vụ và cách tính giống nhau.
- Dữ liệu cần so sánh/hợp nhất theo cùng định nghĩa.
- Khác biệt địa phương chỉ là thói quen, không có căn cứ pháp lý hay vận hành.

Cho phép giá trị địa phương khi:

- Luật, thuế, tiền tệ, ngân hàng hoặc lịch làm việc yêu cầu.
- Mô hình nhà máy/kho/đơn vị kinh doanh khác nhau có căn cứ.
- Hạn mức và trách nhiệm quản lý được phê duyệt theo pháp nhân.
- Sự khác biệt không phá vỡ kiểm soát, báo cáo và khả năng hỗ trợ chung.

Không tạo tham số riêng cho từng người chỉ để xử lý yêu cầu cá nhân. Nếu cần ngoại lệ theo giao dịch, nên dùng workflow/approval exception có log thay vì thay đổi cấu hình nền.

## 4. Cấu hình quy trình mua hàng (Procure-to-Pay — P2P)

P2P bắt đầu từ nhu cầu mua, qua phê duyệt, đặt hàng, nhận hàng/dịch vụ, nhận hóa đơn, đối chiếu, ghi công nợ và thanh toán. Tham số phải hỗ trợ cả **mua hàng hóa**, **mua dịch vụ**, mua nội bộ, mua khẩn cấp và các loại giao dịch thuộc phạm vi.

### 4.1. Nhóm tham số yêu cầu mua (Purchase Requisition)

| Tham số | Ý nghĩa | Câu hỏi cần chốt |
|---|---|---|
| PR document type | Phân loại đề nghị mua | Hàng hóa, dịch vụ, CAPEX, OPEX hay mua khẩn cấp? |
| Requesting BU/cost center | Đơn vị và nơi chịu chi phí | Người dùng chọn hay lấy theo hồ sơ nhân sự? |
| Required-by date | Ngày cần hàng/dịch vụ | Có kiểm tra ngày quá khứ, ngày nghỉ hoặc lead time không? |
| Catalog/non-catalog | Mua theo catalog hay nhập tự do | Mặt hàng ngoài danh mục cần ai duyệt? |
| Budget check | Kiểm tra ngân sách | Cảnh báo, chặn hay chuyển duyệt vượt ngân sách? |
| Attachment/justification | Hồ sơ và lý do mua | Loại mua nào bắt buộc đính kèm báo giá/đề xuất? |
| Auto sourcing | Chuyển PR thành RFQ/PO hoặc gom nhu cầu | Điều kiện gom theo mặt hàng, nhà cung cấp, ngày cần? |

**Ví dụ:** PR mua dịch vụ tư vấn không có phiếu nhận kho. Quy trình cần một bước xác nhận nghiệm thu dịch vụ trước khi AP ghi hóa đơn. Nếu áp dụng quy tắc bắt buộc GR vật lý cho mọi PO, giao dịch dịch vụ sẽ bị tắc. Cần phân loại loại PO và định nghĩa chứng từ xác nhận tương đương theo chính sách.

### 4.2. Nhóm tham số phê duyệt PR/PO

| Tham số | Mô tả | Rủi ro nếu cấu hình sai |
|---|---|---|
| Approval hierarchy | Cấp duyệt theo tổ chức/hạn mức | Giao dịch đi sai người hoặc thiếu cấp duyệt |
| Amount threshold | Ngưỡng tiền theo tiền tệ/pháp nhân | Vượt thẩm quyền hoặc duyệt quá nhiều cấp |
| Budget owner | Người chịu trách nhiệm ngân sách | Không gắn đúng cost center |
| Approval rule by category | Quy tắc theo nhóm hàng/loại mua | Mua CAPEX bị áp luồng OPEX |
| Self-approval restriction | Ngăn người tạo tự duyệt khi chính sách cấm | Mất phân tách nhiệm vụ |
| Delegation | Ủy quyền theo thời gian/phạm vi | Quyền tạm tồn tại hoặc vượt thẩm quyền |
| Change-after-approval | Thay đổi giá, số lượng, nhà cung cấp có yêu cầu duyệt lại không | Sửa PO sau duyệt để né kiểm soát |
| Escalation/SLA | Nhắc việc và chuyển cấp khi quá hạn | PO chờ lâu, không ai chịu trách nhiệm |

Các ngưỡng phải xác định rõ tiền tệ, cơ sở tính (trước/sau thuế, tổng PO hay từng dòng), tỷ giá quy đổi, ngày hiệu lực và cách xử lý PO sửa đổi. Không chỉ kiểm thử một giao dịch dưới ngưỡng.

### 4.3. Nhóm tham số PO, nhà cung cấp và nhận hàng

| Nhóm | Tham số cần xem xét |
|---|---|
| Purchase order | Document type, numbering, buyer group, payment terms, currency, validity, change order |
| Supplier | Supplier status, approved supplier/category, site, tax/bank data, block status |
| Receiving | Over/under-receipt tolerance, partial receipt, inspection requirement, receipt routing |
| Service acceptance | Người xác nhận, biên bản nghiệm thu, milestone, điều kiện ghi nhận |
| Returns | Return reason, approval, disposition, debit memo/credit memo linkage |
| Delivery | Ship-to location, receiving calendar, lead time, carrier/transport reference |

Phải phân biệt **tolerance nhận hàng** với **tolerance đối chiếu hóa đơn**. Cho phép nhận dư 2% không có nghĩa tự động cho phép hóa đơn lệch giá 2%. Mỗi quy tắc có mục đích và owner riêng.

### 4.4. Nhóm tham số đối chiếu hóa đơn và AP

| Tham số | Mục đích | Kiểm thử quan trọng |
|---|---|---|
| Match policy | Đối chiếu 2 chiều hoặc 3 chiều theo loại giao dịch | PO–Invoice hoặc PO–GR–Invoice |
| Price tolerance | Dung sai đơn giá | Dưới, bằng và vượt ngưỡng |
| Quantity tolerance | Dung sai số lượng hóa đơn/nhận | Hóa đơn trước khi nhận đủ, hóa đơn vượt nhận |
| Duplicate invoice check | Kiểm tra số hóa đơn/nhà cung cấp/ngày/tiền | Gửi lại cùng hóa đơn và biến thể gần giống |
| Tax validation | Kiểm tra mã thuế, cơ sở tính, thuế suất | Loại giao dịch và pháp nhân khác nhau |
| Payment terms | Ngày đến hạn, chiết khấu thanh toán | Ngày chứng từ, ngày nhận và lịch nghỉ |
| Payment hold | Giữ thanh toán khi có tranh chấp/lỗi | Không tạo lệnh chi khi còn hold |
| AP posting rule | Điều kiện ghi nhận công nợ | Kỳ mở, tài khoản, thuế và đối soát hợp lệ |

Quy tắc đối chiếu phải mô tả rõ hành vi: **chặn**, **đưa vào hàng đợi ngoại lệ**, **cảnh báo nhưng cho tiếp tục** hay **yêu cầu phê duyệt**. Câu “hệ thống kiểm tra chênh lệch” chưa đủ để cấu hình và nghiệm thu.

## 5. Cấu hình quy trình bán hàng (Order-to-Cash — O2C)

O2C đi từ quản lý khách hàng và báo giá/đơn hàng qua kiểm tra tín dụng, phân bổ tồn, giao hàng, lập hóa đơn, ghi nhận AR và thu tiền. Tham số phải kết nối chính sách bán, tồn kho, thuế, vận chuyển và kế toán.

### 5.1. Nhóm tham số khách hàng và đơn hàng

| Tham số | Ý nghĩa | Câu hỏi cần chốt |
|---|---|---|
| Customer type/class | Phân nhóm khách hàng | Nội địa, xuất khẩu, nội bộ, đại lý hay bán lẻ? |
| Customer site/address | Địa chỉ giao và hóa đơn | Có tách nhiều site theo pháp nhân/kênh không? |
| Credit limit | Hạn mức tín dụng | Theo khách hàng, nhóm liên kết hay pháp nhân? |
| Credit check | Cách kiểm tra hạn mức | Cảnh báo, hold đơn hay yêu cầu duyệt? |
| Order type | Phân loại đơn bán | Bán thường, bán dự án, xuất khẩu, hàng mẫu, nội bộ? |
| Pricing/discount | Bảng giá, chiết khấu và hiệu lực | Ai duyệt giá dưới sàn hoặc chiết khấu vượt mức? |
| Payment terms | Điều khoản thanh toán | Theo hợp đồng, khách hàng hay loại đơn? |
| Order hold | Điều kiện giữ đơn | Nợ quá hạn, thiếu hồ sơ, giá bất thường hoặc tồn không đủ? |

Không dùng một credit limit toàn tập đoàn nếu mỗi pháp nhân chịu trách nhiệm thu tiền và rủi ro riêng mà chưa có chính sách hợp nhất hạn mức. Cần xác định cơ sở số dư, đơn hàng chưa giao, hóa đơn chưa thu, tiền nhận trước và cách xử lý giao dịch nội bộ.

### 5.2. Nhóm tham số phân bổ, giao hàng và hóa đơn

| Nhóm | Tham số cần xem xét |
|---|---|
| ATP/availability | Quy tắc kiểm tra tồn khả dụng, hàng giữ chỗ, hàng đang về |
| Allocation | Ưu tiên khách hàng/kênh, kho xuất, lô và ngày cần |
| Fulfillment | Partial shipment, backorder, picking/packing, shipment confirmation |
| Delivery | Carrier, route, delivery terms, proof of delivery |
| Invoicing | Invoice timing, grouping, tax determination, numbering |
| Returns/credit | Return authorization, reason code, inspection, credit memo |
| Collections | Dunning level, reminder interval, dispute reason, collector |
| Cash application | Matching theo invoice/reference, xử lý thanh toán thiếu/thừa |

Ví dụ, cho phép giao từng phần cần xác định **một đơn hàng có thể sinh nhiều shipment và nhiều invoice hay không**, cách phân bổ phí vận chuyển/thuế và cách xử lý hàng trả. Nếu chỉ kiểm thử đơn hàng giao đủ một lần, chưa chứng minh được luồng backorder.

### 5.3. Kiểm soát doanh thu và công nợ phải thu

Cần chốt:

- Điều kiện tạo hóa đơn và thời điểm ghi nhận doanh thu theo chính sách kế toán được phê duyệt.
- Tài khoản AR, doanh thu, giảm trừ, thuế và doanh thu chưa thực hiện nếu có.
- Quy tắc credit hold, release hold và quyền ngoại lệ.
- Quy trình thu tiền, phân bổ tiền, xử lý thanh toán không tham chiếu.
- Quy tắc khóa kỳ, điều chỉnh, credit memo và audit trail.

Không cấu hình thời điểm ghi nhận doanh thu chỉ theo ngày tạo đơn hoặc ngày lập hóa đơn nếu chính sách kế toán yêu cầu điều kiện khác. Finance/Controller phải xác nhận sự kiện ghi nhận và cách kiểm thử.

## 6. Cấu hình quản lý kho và tồn kho (Inventory/Warehouse)

Kho là điểm giao nhau giữa mua hàng, sản xuất, bán hàng và tài chính. Tham số kho quyết định hàng được nhận ở đâu, lưu tại vị trí nào, trạng thái nào được phép xuất, cách định giá và thời điểm cập nhật sổ.

### 6.1. Cấu trúc tổ chức kho

| Đối tượng | Ý nghĩa | Quyết định cần chốt |
|---|---|---|
| Inventory organization/site | Đơn vị quản lý tồn hoặc địa điểm vận hành theo mô hình ERP | Kho thuộc pháp nhân nào? Có dùng chung cho nhiều đơn vị không? |
| Warehouse | Kho vật lý hoặc kho logic | Mã kho, owner, địa chỉ, lịch hoạt động |
| Subinventory/area | Khu vực hoặc nhóm lưu trữ trong kho | Nguyên liệu, thành phẩm, hàng lỗi, hàng chờ kiểm tra |
| Locator/bin | Vị trí chi tiết | Có bắt buộc định vị khi nhận/xuất không? |
| Inventory status | Trạng thái hàng | Available, inspection, hold, damaged, quarantine |
| Ownership/consignment | Chủ sở hữu hàng | Hàng ký gửi, hàng của khách, hàng đang vận chuyển |
| In-transit location | Hàng đang chuyển giữa kho/đơn vị | Khi nào trừ kho nguồn và cộng kho đích? |

Không đồng nhất **địa điểm vật lý**, **pháp nhân sở hữu hàng** và **đơn vị quản lý tồn**. Một kho thuê ngoài có thể giữ hàng thuộc pháp nhân A; một kho nội bộ có thể phục vụ nhiều business unit. Cần chốt quyền sở hữu, trách nhiệm kiểm kê, hạch toán và dữ liệu truy vết.

### 6.2. Thuộc tính kiểm soát theo mặt hàng

| Tham số/thuộc tính | Ý nghĩa | Kiểm thử |
|---|---|---|
| Inventory item flag | Mặt hàng có được quản lý tồn không | Dịch vụ không tạo tồn vật lý |
| UoM/base UoM | Đơn vị cơ sở và quy đổi | Mua thùng, lưu cái, bán hộp |
| Lot control | Quản lý theo lô | Nhận lô, xuất đúng lô, truy xuất ngược |
| Serial control | Quản lý số serial | Không nhận/trùng serial, theo dõi từng đơn vị |
| Expiry/shelf life | Hạn sử dụng và thời gian còn lại | Không xuất hàng hết hạn hoặc không đủ shelf life |
| Item status | Trạng thái hoạt động, mua, bán, ngừng | Ngăn giao dịch mới với mã bị khóa |
| ABC/classification | Nhóm kiểm soát và kiểm kê | Tần suất kiểm kê theo giá trị/rủi ro |
| Valuation/costing method | Cách tính giá tồn | FIFO, bình quân hoặc phương pháp được ERP hỗ trợ và chính sách duyệt |
| Negative inventory | Cho phép tồn âm hay không | Chặn hoặc xử lý ngoại lệ theo chính sách |

Các phương pháp costing và chức năng lot/serial phụ thuộc ERP, module, edition và cấu hình đã chọn. Không coi một phương pháp là phù hợp chỉ vì hệ thống có lựa chọn đó; Finance và Supply Chain phải thống nhất chính sách định giá và cách đối soát.

### 6.3. Nhóm tham số nhập, xuất và điều chuyển

| Quy trình | Tham số cần xác định |
|---|---|
| Receiving | Cho phép nhận từng phần, nhận dư, nhận không có PO, inspection, put-away |
| Picking | Quy tắc ưu tiên kho/vị trí, lot/serial, FIFO/FEFO nếu áp dụng |
| Issue | Lý do xuất, tài khoản chi phí, quyền xác nhận và trạng thái hàng |
| Transfer | Kho nguồn/đích, trạng thái in-transit, thời gian xác nhận, người nhận |
| Return | Lý do trả, điều kiện kiểm tra chất lượng, nhập lại available hay quarantine |
| Adjustment | Reason code, ngưỡng duyệt, người kiểm kê và người phê duyệt |
| Cycle count | Phạm vi, tần suất, dung sai, cách xử lý chênh lệch |
| Reservation | Hàng giữ chỗ cho đơn bán, sản xuất hoặc dự án |

Ví dụ, điều chuyển 25 đơn vị từ WH-A sang WH-B: khi xác nhận xuất, hệ thống có thể giảm tồn khả dụng ở WH-A và tăng lượng in-transit; chỉ khi kho B xác nhận nhận thì mới tăng tồn khả dụng tại WH-B. Nếu quy trình chỉ ghi giảm kho nguồn và tăng kho đích trong một bước, phải xác nhận điều đó phù hợp vận hành và kiểm soát thực tế.

### 6.4. Tái cung ứng và kế hoạch tồn

Các tham số có thể gồm:

- Minimum/maximum stock, reorder point và safety stock.
- Lead time mua hàng/sản xuất và lịch cung ứng.
- Lot size, fixed order quantity, minimum order quantity.
- Demand forecast, reservation horizon và replenishment calendar.
- Tồn khả dụng, tồn bị giữ, tồn chất lượng, hàng đang về và hàng đang chuyển.

Không nhập min/max chỉ theo cảm tính. Cần dữ liệu nhu cầu, lead time, biến động, mức độ quan trọng và chi phí lưu kho. Thử kịch bản mùa cao điểm, nhà cung cấp giao trễ và mặt hàng ngừng kinh doanh trước khi bật đề xuất tự động.

## 7. Cấu hình tài chính và kế toán (R2R, AP, AR, GL)

Tài chính là nơi tổng hợp tác động từ P2P, O2C, kho, tài sản và ngân hàng. Tham số phải bảo đảm giao dịch được phân loại, ghi nhận, đối soát và khóa sổ theo chính sách kế toán của từng pháp nhân và báo cáo tập đoàn.

### 7.1. Cấu trúc tài khoản và sổ kế toán

| Tham số | Ý nghĩa | Câu hỏi cần chốt |
|---|---|---|
| Chart of accounts | Hệ thống tài khoản | Có group chart và local chart không? Mapping thế nào? |
| Ledger/book | Sổ kế toán theo phạm vi | Một hay nhiều sổ; nguyên tắc ghi nhận nào áp dụng? |
| Legal entity | Pháp nhân ghi nhận | Ai sở hữu giao dịch và nghĩa vụ kê khai? |
| Balancing segment | Thành phần cân đối theo pháp nhân/đơn vị | Bút toán có cân đối theo từng pháp nhân không? |
| Cost/profit center | Theo dõi chi phí/lợi nhuận | Lấy từ PR, PO, item, bộ phận hay rule phân bổ? |
| Journal source/category | Nguồn và loại bút toán | Phân biệt AP, AR, Inventory, Payroll, Manual? |
| Posting rule | Điều kiện và tài khoản ghi sổ | Tài khoản debit/credit, thuế, accrual và rounding |
| Period calendar | Kỳ kế toán | Kỳ mở/đóng, kỳ điều chỉnh, lịch năm tài chính |

Phải kiểm thử mapping tài khoản ở cả giao dịch bình thường và điều chỉnh, hoàn trả, hủy, chênh lệch tỷ giá. Thay đổi group chart hoặc mapping có thể ảnh hưởng báo cáo lịch sử, do đó cần ngày hiệu lực và phê duyệt Controller.

### 7.2. Tiền tệ và tỷ giá

Phân biệt:

- **Transaction currency:** đồng tiền trên PO, invoice hoặc thanh toán.
- **Functional/accounting currency:** đồng tiền chức năng của pháp nhân.
- **Reporting/group currency:** đồng tiền báo cáo tập đoàn.
- **Rate type/source/date:** loại tỷ giá, nguồn và ngày tỷ giá áp dụng.
- **Realized/unrealized FX:** chênh lệch đã thực hiện và đánh giá lại cuối kỳ.

Tham số cần chốt nguồn tỷ giá, thời điểm lấy, cách xử lý ngày nghỉ, tỷ giá thủ công có được phép không, ai duyệt và cách điều chỉnh. Kiểm thử cùng một giao dịch bằng ngoại tệ, thanh toán một phần, tỷ giá khác ngày và đánh giá lại cuối kỳ.

### 7.3. Kỳ kế toán và khóa sổ

| Tham số | Quy tắc cần định nghĩa |
|---|---|
| Period open/close | Ai được mở/đóng kỳ, thời điểm và điều kiện |
| Subledger close | AP, AR, Inventory và Fixed Assets đóng theo thứ tự nào |
| Posting cutoff | Thời điểm cuối cùng nhận giao dịch vào kỳ |
| Adjustment period | Kỳ điều chỉnh và quyền ghi bút toán |
| Backdated transaction | Có cho ghi hồi tố không, cần phê duyệt nào |
| Reopen period | Lý do, quyền, người duyệt và audit trail |
| Reconciliation | Tài khoản kiểm soát, báo cáo phụ trợ và người xác nhận |

Không chỉ kiểm thử đóng kỳ thành công. Cần thử người không có quyền ghi bút toán vào kỳ đã đóng, hóa đơn đến muộn, giao dịch kho ghi hồi tố và mở lại kỳ theo ngoại lệ.

### 7.4. Tham số thuế và hóa đơn

Mỗi pháp nhân cần xác nhận tax regime, tax code, tax rate, tax determination, loại giao dịch chịu thuế/không chịu thuế, cơ sở tính, thời điểm ghi nhận và chứng từ cần lưu. Cần xác định hệ thống nào là nguồn chuẩn cho mã thuế, cách cập nhật khi luật thay đổi và ai xác nhận.

Không dùng một bộ mã thuế chung cho mọi quốc gia hoặc mọi pháp nhân nếu luật và giao dịch khác nhau. Yêu cầu pháp lý phải có nguồn quy định, ngày hiệu lực và người phụ trách chuyên môn xác nhận. Chưa đủ căn cứ thì trạng thái là OPEN, không tự điền thuế suất theo suy đoán.

### 7.5. AP, AR, cash và đối soát

| Phân hệ | Tham số trọng yếu |
|---|---|
| **AP** | Invoice matching, duplicate check, payment terms, hold, payment method, liability account |
| **AR** | Credit limit, dunning, receipt method, cash application, dispute, receivable account |
| **Cash Management** | Bank account, statement format, reconciliation rule, tolerance, approval |
| **GL** | Journal approval, posting, suspense account, period control, allocation |
| **Fixed Assets** | Asset category, useful life, depreciation method, capitalization threshold, disposal |
| **Intercompany** | Partner, due-to/due-from account, transaction type, currency, reconciliation |

Đối soát phải nêu rõ hai phía so sánh, mức chi tiết, dung sai, tần suất, owner và cách xử lý lệch. Không coi số tổng bằng nhau là đủ nếu các chứng từ nguồn không khớp.

## 8. Phụ thuộc giữa các phân hệ và thứ tự cấu hình

Một tham số ở phân hệ đầu nguồn có thể tạo dữ liệu hoặc trạng thái mà phân hệ sau sử dụng. Vì vậy cấu hình phải theo **luồng nghiệp vụ đầu cuối**, không theo thứ tự menu màn hình.

### 8.1. Bản đồ phụ thuộc P2P

~~~text
Organization / Legal Entity / Business Unit
       |
       +--> User / Role / Approval Authority
       |
       +--> Supplier / Item / UoM / Tax / Payment Terms
                       |
                       v
              Purchase Requisition
                       |
                 Budget / Approval
                       |
                       v
                Purchase Order
                       |
                       v
             Receiving / Inspection
                       |
                       v
                Goods Receipt
                       |
                       v
            AP Invoice / 2-way or 3-way match
                       |
                 Exception approval
                       |
                       v
               AP Posting / GL
                       |
                       v
             Payment / Bank Reconciliation
~~~

Ví dụ: nếu supplier site chưa gắn đúng pháp nhân hoặc payment terms, hóa đơn AP có thể đến sai tài khoản hoặc sai hạn thanh toán. Nếu kho chưa được thiết lập, PO có thể không nhận được hàng. Nếu role/approval chưa sẵn sàng, giao dịch có thể bị kẹt dù các tham số mua hàng đã đúng.

### 8.2. Bản đồ phụ thuộc O2C

~~~text
Customer / Customer Site / Credit Profile / Price List
                      |
                      v
                  Sales Order
                      |
          Credit Check / Order Hold
                      |
           Inventory Availability
                      |
              Allocation / Picking
                      |
               Shipment / Delivery
                      |
                Proof of Delivery
                      |
                Customer Invoice
                      |
                  AR / Tax
                      |
                Cash Receipt
                      |
            Cash Application / GL
~~~

Nếu credit rule được bật trước khi dữ liệu số dư đầu kỳ và hạn mức khách hàng được nạp, đơn bán có thể bị giữ sai. Nếu invoice rule chạy trước khi xác nhận shipment hoặc điều kiện ghi nhận, doanh thu và AR có thể không chính xác.

### 8.3. Ma trận phụ thuộc liên phân hệ

| Cấu hình đầu vào | Phân hệ bị ảnh hưởng | Rủi ro nếu thiếu/sai |
|---|---|---|
| Legal entity, BU, ledger | P2P, O2C, Inventory, GL | Giao dịch gắn sai pháp nhân hoặc sổ |
| Item, UoM, category | Procurement, Inventory, Sales, Costing | Sai số lượng, giá, định giá tồn |
| Supplier/site, tax, payment terms | Procurement, AP, Cash | Sai hóa đơn, thuế hoặc thanh toán |
| Customer/site, credit, price list | Sales, AR, Inventory | Đơn bị hold sai, giá và công nợ sai |
| Warehouse, locator, status | Receiving, Picking, Costing, GL | Sai tồn khả dụng, xuất nhầm kho |
| Approval hierarchy, role, SoD | PR, PO, invoice, payment, adjustment | Bỏ qua kiểm soát hoặc tắc giao dịch |
| Chart/account mapping | AP, AR, Inventory, Assets, GL | Sai tài khoản và báo cáo |
| Currency/rate/calendar | PO, invoice, AR, payment, GL | Sai hạn, tỷ giá hoặc kỳ |
| Tax setup | AP, AR, GL, e-invoice integration | Sai nghĩa vụ thuế và chứng từ |
| Interface mapping | WMS, CRM, bank, tax service, ERP | Mất/trùng/sai trạng thái dữ liệu |

### 8.4. Trình tự cấu hình tham khảo

1. Chốt cấu trúc tổ chức, pháp nhân, ledger, lịch kỳ và tiền tệ.
2. Chốt chart of accounts, mapping, tax framework và quy tắc kiểm soát.
3. Thiết lập role, data scope, approval hierarchy và SoD.
4. Chuẩn hóa reference/master data: item, UoM, supplier, customer, kho, payment terms.
5. Cấu hình quy trình kho và tồn, sau đó kiểm tra luồng nhận/xuất/điều chuyển.
6. Cấu hình P2P và O2C theo dữ liệu, quyền và phụ thuộc kho.
7. Cấu hình AP/AR/cash/GL posting, đối soát và báo cáo.
8. Thiết lập tích hợp, job, notification, retry và monitoring.
9. Chạy kiểm thử xuyên phân hệ, migration rehearsal và đối soát.

Đây là trình tự logic để lập kế hoạch. Một số ERP yêu cầu thứ tự kỹ thuật khác; phải tuân theo dependency thực tế của nền tảng và package, đồng thời giữ các cổng kiểm soát nghiệp vụ.

## 9. Parameter register — sổ đăng ký tham số

### 9.1. Các trường tối thiểu

| Trường | Nội dung |
|---|---|
| **Parameter ID** | Mã duy nhất, ví dụ P2P-APP-THRESH-01 |
| **Process/module** | P2P, O2C, Inventory, AP, AR, GL |
| **Parameter name** | Tên tham số trong nghiệp vụ và tên trường ERP nếu đã xác minh |
| **Business purpose** | Mục tiêu hoặc kiểm soát cần đạt |
| **Value/type/unit** | Giá trị, kiểu dữ liệu, đơn vị tiền, phần trăm, ngày hoặc boolean |
| **Scope** | Global, legal entity, BU, site, warehouse, transaction type |
| **Effective date** | Ngày bắt đầu/kết thúc hiệu lực |
| **Source/decision** | Chính sách, requirement ID, biên bản phê duyệt |
| **Owner/approver** | Chủ sở hữu và người phê duyệt |
| **Dependency** | Master data, role, module, API, parameter liên quan |
| **Environment values** | DEV, SIT, UAT, PRE-PROD, PROD |
| **Test cases/evidence** | Case dưới ngưỡng, biên, vượt ngưỡng, kết quả |
| **Change history** | Version, ngày, người sửa, lý do và ticket |

### 9.2. Ví dụ register tham số

| Parameter ID | Tham số | Giá trị minh họa | Scope | Owner | Bằng chứng cần có |
|---|---|---:|---|---|---|
| P2P-APP-01 | Ngưỡng PO cần cấp quản lý duyệt | 100.000.000 VND | Pháp nhân C01 | Procurement Owner | Approval matrix, UAT dưới/bằng/trên ngưỡng |
| P2P-MATCH-02 | Dung sai đơn giá hóa đơn | 1% | Loại PO hàng hóa C01 | AP Owner | Invoice match test và policy |
| O2C-CREDIT-01 | Hạn mức tín dụng khách hàng mẫu | 500.000.000 VND | Customer class B2B C01 | Credit Controller | Test đơn trong/vượt hạn mức |
| INV-REC-01 | Dung sai nhận hàng | 2% | Nhóm nguyên vật liệu | Warehouse Owner | Test nhận thiếu/đủ/dư |
| INV-NEG-01 | Cho phép tồn âm | Không | Tất cả kho C01 | Inventory Controller | Test xuất vượt tồn khả dụng |
| FIN-PER-01 | Kỳ GL cho phép ghi | Theo lịch kỳ được duyệt | Ledger C01 | Controller | Test kỳ mở/đóng/mở lại |
| FIN-FX-01 | Nguồn tỷ giá | Nguồn được Finance phê duyệt | Ledger C01 | Treasury/Controller | Test giao dịch ngoại tệ và đánh giá lại |

Các giá trị trong bảng là **giả định phục vụ học tập**, không phải khuyến nghị áp dụng cho mọi doanh nghiệp. Đơn vị tiền, cơ sở tính và chính sách phải được xác nhận trước khi đưa vào hệ thống thật.

### 9.3. Ghi quyết định cấu hình

Mỗi quyết định cần có:

- Vấn đề và yêu cầu gốc.
- Các phương án đã xem xét, bao gồm tác động nếu không cấu hình.
- Giá trị được chọn và lý do.
- Phạm vi áp dụng và trường hợp ngoại lệ.
- Người đề xuất, người phê duyệt, ngày hiệu lực.
- Các module, role, báo cáo và tích hợp bị ảnh hưởng.
- Kịch bản test, kết quả, defect và quyết định còn mở.

Không chỉ lưu ảnh màn hình cấu hình. Ảnh có thể giúp nhận diện giao diện nhưng không đủ chứng minh toàn bộ phạm vi, ngày hiệu lực, dependency và lịch sử thay đổi.

## 10. Governance, phân quyền và quản lý thay đổi tham số

### 10.1. Phân công trách nhiệm

| Vai trò | Trách nhiệm |
|---|---|
| **Global Process Owner** | Chuẩn quy trình, chính sách, KPI và tham số global |
| **Local Process Owner** | Tham số theo pháp nhân/địa điểm, ngoại lệ hợp lệ và mức sẵn sàng |
| **Finance/Controller** | Chart, posting, period, currency, tax mapping và đối soát |
| **Procurement/Sales/Warehouse Owner** | Tham số quy trình chuyên môn, master data và tiêu chí nghiệp vụ |
| **Data Owner/Steward** | Định nghĩa, chất lượng, nguồn chuẩn và hiệu lực dữ liệu |
| **Security/IT** | Role, data access, SoD, môi trường, migration và audit |
| **Solution Architect** | Dependency, khả năng sản phẩm, kiến trúc và tác động nâng cấp |
| **Configuration Lead** | Thực hiện cấu hình theo quyết định đã duyệt, quản lý baseline và compare |
| **Test Lead/Key User** | Kịch bản, dữ liệu, SIT/UAT, evidence và xác nhận |
| **Change Authority** | Phê duyệt thay đổi ảnh hưởng baseline, rủi ro và release |

Người cấu hình không nên tự quyết định chính sách nghiệp vụ. Người đề xuất thay đổi tham số kiểm soát trọng yếu không được tự phê duyệt nếu nguyên tắc SoD yêu cầu độc lập.

### 10.2. Quy trình thay đổi tham số

~~~mermaid
flowchart TD
    A[Đề xuất thay đổi parameter] --> B[Kiểm tra requirement, policy và phạm vi]
    B --> C[Phân tích tác động liên phân hệ, dữ liệu và quyền]
    C --> D{Thay đổi có thẩm quyền và hợp lệ?}
    D -->|Không| E[Trả lại hoặc chuyển cấp phê duyệt]
    D -->|Có| F[Phê duyệt CR và ngày hiệu lực]
    F --> G[Cấu hình DEV và ghi baseline]
    G --> H[SIT: luồng chuẩn, biên và ngoại lệ]
    H --> I[UAT: owner xác nhận]
    I --> J[Promote theo release gate]
    J --> K[So sánh PROD, smoke test và theo dõi]
    K --> L[Cập nhật register, release note và tài liệu]
~~~

Thay đổi khẩn cấp có thể đi theo quy trình emergency change, nhưng vẫn phải có người phê duyệt, phạm vi, log và hậu kiểm. Không sửa trực tiếp PROD mà không ghi nhận rồi quên cập nhật baseline.

### 10.3. Phân quyền thay đổi

Phải tách:

- Quyền xem cấu hình.
- Quyền đề xuất thay đổi.
- Quyền thực hiện cấu hình.
- Quyền phê duyệt thay đổi.
- Quyền triển khai lên PROD.
- Quyền rà soát/audit độc lập.

Các quyền này có thể được kết hợp theo quy mô và mô hình kiểm soát, nhưng phải đánh giá SoD. Tài khoản kỹ thuật và service account chỉ được quyền cần thiết cho đúng giao diện, không mặc nhiên có quyền thay đổi workflow hoặc dữ liệu tài chính.

## 11. Kiểm thử tham số theo quy trình

### 11.1. Từ giá trị cấu hình đến tiêu chí chấp nhận

Mỗi tham số trọng yếu cần có ít nhất:

- **Positive test:** giao dịch hợp lệ được xử lý đúng.
- **Negative test:** giao dịch không hợp lệ bị chặn hoặc chuyển đúng hàng đợi ngoại lệ.
- **Boundary test:** giá trị dưới, bằng và trên ngưỡng.
- **Scope test:** giá trị chỉ áp dụng cho đúng pháp nhân, kho, loại giao dịch hoặc nhóm đối tượng.
- **Effective-date test:** thay đổi chỉ có hiệu lực trong khoảng thời gian được duyệt.
- **Role test:** người có quyền và người không có quyền có hành vi khác nhau đúng thiết kế.
- **Integration test:** thông điệp đến/đi giữ đúng mapping, retry và đối soát.

Một kết quả PASS phải có dữ liệu đầu vào, tài khoản/role, môi trường, version cấu hình, kết quả thực tế, expected result và bằng chứng. Chỉ nhìn giá trị tham số trong màn hình chưa chứng minh rule hoạt động.

### 11.2. Bộ kiểm thử P2P

| Test ID | Kịch bản | Kết quả mong đợi |
|---|---|---|
| P2P-01 | PR thuộc BU hợp lệ, ngân sách đủ | Tạo PR và đi đúng workflow |
| P2P-02 | PR vượt ngân sách hoặc thiếu cost center bắt buộc | Bị chặn/cảnh báo/chuyển duyệt theo policy |
| P2P-03 | PO dưới, bằng và trên ngưỡng phê duyệt | Đúng cấp duyệt ở từng biên |
| P2P-04 | Người tạo PO thử tự duyệt | Bị chặn nếu chính sách cấm |
| P2P-05 | Sửa giá hoặc số lượng sau khi PO đã duyệt | Kích hoạt duyệt lại theo điều kiện |
| P2P-06 | Nhận hàng từng phần và nhận dư trong dung sai | Số lượng còn mở và trạng thái đúng |
| P2P-07 | Hóa đơn lệch giá dưới/bằng/trên tolerance | Đạt, cảnh báo hoặc exception đúng policy |
| P2P-08 | Gửi lại cùng số hóa đơn/nhà cung cấp | Phát hiện trùng theo quy tắc |
| P2P-09 | Hóa đơn dịch vụ không có GR kho | Dùng chứng từ nghiệm thu dịch vụ được duyệt |
| P2P-10 | Nhà cung cấp bị block hoặc hết hiệu lực | Không tạo giao dịch mới trái chính sách |

### 11.3. Bộ kiểm thử O2C

| Test ID | Kịch bản | Kết quả mong đợi |
|---|---|---|
| O2C-01 | Đơn bán trong hạn mức tín dụng | Cho xử lý theo luồng |
| O2C-02 | Đơn bán vượt hạn mức hoặc khách hàng quá hạn | Hold hoặc chuyển duyệt theo policy |
| O2C-03 | Giá/chiết khấu đúng bảng giá và hiệu lực | Tính giá đúng |
| O2C-04 | Chiết khấu vượt mức được phép | Yêu cầu duyệt, không tự phát hành |
| O2C-05 | Tồn không đủ, cho phép giao từng phần | Tạo backorder/partial shipment đúng |
| O2C-06 | Xuất hàng sai kho hoặc sai lot | Bị chặn theo scope/lot rule |
| O2C-07 | Hàng trả và credit memo | Liên kết chứng từ gốc, cập nhật tồn/AR đúng |
| O2C-08 | Nhận tiền thiếu/thừa hoặc không có reference | Vào hàng đợi xử lý cash application |

### 11.4. Bộ kiểm thử Inventory và Finance

| Test ID | Kịch bản | Kết quả mong đợi |
|---|---|---|
| INV-01 | Nhận hàng vào kho/vị trí hợp lệ | Tồn tăng đúng kho và trạng thái |
| INV-02 | Nhận vào kho không thuộc phạm vi người dùng | Bị chặn |
| INV-03 | Xuất vượt tồn khi negative inventory bị cấm | Bị chặn hoặc đưa ngoại lệ được duyệt |
| INV-04 | Hàng lot/serial/expiry | Không trùng serial, truy xuất lô và hạn đúng |
| INV-05 | Điều chuyển hai kho | In-transit, xuất nguồn và nhận đích đúng |
| INV-06 | Điều chỉnh tồn vượt ngưỡng | Cần phê duyệt độc lập |
| FIN-01 | Ghi AP/AR vào kỳ đang mở | Posting đúng tài khoản và kỳ |
| FIN-02 | Ghi giao dịch vào kỳ đã khóa | Bị chặn hoặc theo quy trình ngoại lệ |
| FIN-03 | Giao dịch ngoại tệ và thanh toán khác ngày | Tỷ giá/chênh lệch theo policy |
| FIN-04 | Thay đổi tax code có ngày hiệu lực | Giao dịch trước/sau ngày hiệu lực dùng đúng mã |
| FIN-05 | Đóng AP/AR và đối chiếu GL | Số dư phụ trợ khớp tài khoản kiểm soát |
| FIN-06 | Mở lại kỳ theo ngoại lệ | Chỉ người có quyền, có lý do và audit |

### 11.5. Kiểm thử tích hợp xuyên quy trình

Không chỉ chạy test riêng từng phân hệ. Tối thiểu phải có:

- PR được duyệt → PO phát hành → nhận hàng → AP invoice → match → posting → payment.
- Sales order → credit check → allocation → picking/shipment → invoice → AR → cash receipt.
- Điều chuyển kho → trạng thái in-transit → xác nhận kho đích → đối soát tồn.
- Giao dịch AP/AR/Inventory → subledger → GL → báo cáo và khóa kỳ.
- Retry API sau timeout, message duplicate, message out-of-order và xử lý lỗi.

Đối với từng luồng, kiểm tra **một giao dịch đầu nguồn có thể truy vết tới chứng từ cuối và bút toán tương ứng**. Nếu giao dịch được chia nhiều đợt, phải đối soát số lượng/giá trị từng phần và tổng cuối.

## 12. Cấu hình theo môi trường, migration và cutover

### 12.1. Tách business parameter và environment setting

| Loại | Ví dụ | Quy tắc |
|---|---|---|
| Business parameter | Ngưỡng duyệt, tolerance, credit rule, costing policy | Theo baseline được duyệt; khác biệt local phải có owner |
| Environment setting | URL API, queue, mailbox, tenant endpoint | Khác theo DEV/SIT/UAT/PROD, không hard-code vào package |
| Secret/credential | API token, password, private key | Quản lý bằng vault/secret manager, không lưu rõ trong register |
| Operational setting | Retry limit, timeout, log level, lịch batch | Phê duyệt và kiểm thử theo SLA/môi trường |

Không sao chép nguyên cấu hình từ UAT sang PROD nếu trong đó có endpoint thử nghiệm, email sandbox, user giả hoặc giá trị không phù hợp. Cũng không thay business parameter trong PROD bằng tay mà không có change record.

### 12.2. Migration tham số và dữ liệu tham chiếu

Khi chuyển từ hệ thống cũ hoặc triển khai thêm pháp nhân:

1. Trích xuất danh mục tham số hiện tại và xác định owner.
2. Phân loại giá trị global, local, obsolete, duplicate và chưa rõ nguồn.
3. Mapping mã cũ sang mã chuẩn; kiểm tra đơn vị tính, tiền tệ, tax code và trạng thái.
4. Chốt ngày hiệu lực và xử lý giao dịch đang mở khi tham số thay đổi.
5. Nạp vào môi trường thử theo template/version đã duyệt.
6. Đối soát số lượng, giá trị, phạm vi, quyền và kết quả nghiệp vụ.
7. Lấy sign-off trước khi đưa baseline sang PROD.

Không nạp mọi giá trị AS-IS vào ERP mới. Tham số cũ có thể là workaround hoặc đã hết hiệu lực. Mỗi giá trị cần được đánh giá theo TO-BE và chính sách hiện hành.

### 12.3. Điều kiện cutover

- Parameter register đã có trạng thái approved và version.
- Tất cả tham số trọng yếu có owner, ngày hiệu lực và test evidence.
- Role, approval hierarchy, scope dữ liệu và SoD đã đối soát.
- Master/reference data và mapping đã nạp thử, không có lỗi trọng yếu chưa xử lý.
- SIT/UAT xuyên phân hệ đạt; các ngoại lệ và test âm tính đã chạy.
- Endpoint, secret reference, queue và batch schedule đúng môi trường.
- Có baseline trước cutover, backup/checkpoint và runbook phục hồi.
- Có người trực nghiệp vụ, IT, Finance, kho, mua hàng và bán hàng.

Sau go-live, cần đối chiếu cấu hình PROD với baseline, xác nhận giao dịch đầu tiên ở từng quy trình và theo dõi queue lỗi, posting, tồn, công nợ, hạn mức và kỳ kế toán.

## 13. Tình huống tích hợp: doanh nghiệp phân phối hai kho

> **Tình huống giả định:** Công ty Minh Phát có một pháp nhân C01, hai kho WH-HN và WH-BD, nhóm mua hàng, bán hàng và tài chính. Mẫu dữ liệu sau chỉ để luyện thiết kế; mọi giá trị cần được chủ quy trình và Controller phê duyệt trước khi dùng thật.

### 13.1. Chính sách TO-BE mẫu

| Nội dung | Giá trị giả định | Phạm vi |
|---|---:|---|
| Ngưỡng PO cần cấp quản lý duyệt | 100.000.000 VND | C01 |
| Dung sai nhận hàng so với PO | 2% | Nhóm nguyên vật liệu |
| Dung sai đơn giá invoice | 1% | PO hàng hóa C01 |
| Hạn mức tín dụng khách hàng B2B mẫu | 500.000.000 VND | Customer class B2B |
| Tồn âm | Không cho phép | WH-HN, WH-BD |
| Người duyệt điều chỉnh tồn lớn | Controller hoặc người được ủy quyền độc lập | C01 |
| Kỳ GL | Kỳ tháng theo lịch Finance duyệt | Ledger C01 |
| Hóa đơn dịch vụ | Cần xác nhận nghiệm thu dịch vụ | PO dịch vụ |

### 13.2. Ví dụ P2P

PO-001 mua 100 đơn vị, đơn giá 125.000 VND/đơn vị, tổng giá trị trước thuế **12.500.000 VND**. Kho nhận 60 đơn vị tại WH-HN và 40 đơn vị tại WH-BD. Hóa đơn BILL-001 có 100 đơn vị, đơn giá 127.000 VND, tổng **12.700.000 VND**.

Chênh lệch đơn giá:

\[
\frac{127.000-125.000}{125.000}\times100\%=1,6\%
\]

Dung sai giá giả định là 1%, do đó hóa đơn phải vào luồng exception/approval theo chính sách. Hệ thống không được tự động ghi AP như trường hợp khớp. Cần kiểm thử:

- Hai GR liên kết cùng PO, tổng nhận bằng 100.
- Hóa đơn có cùng số lượng nhưng giá lệch 1,6%.
- Người nhập hóa đơn không thể tự duyệt ngoại lệ nếu SoD yêu cầu độc lập.
- Sau phê duyệt, AP posting và GL account đúng mapping.

### 13.3. Ví dụ O2C và tín dụng

Khách hàng CUST-100 có hạn mức tín dụng giả định 500.000.000 VND. Số dư AR chưa thu là 420.000.000 VND; đơn hàng mới là 120.000.000 VND.

Tổng exposure đơn giản:

\[
420.000.000+120.000.000=540.000.000\ \mathrm{VND}
\]

Exposure vượt hạn mức 40.000.000 VND. Nếu chính sách tính cả đơn hàng mới vào exposure, đơn phải được hold hoặc chuyển duyệt. Cần xác nhận cách tính có bao gồm đơn chưa giao, hóa đơn chưa đến hạn, tiền nhận trước và giao dịch liên kết hay không. Không tự giả định mọi ERP tính credit exposure giống nhau.

### 13.4. Ví dụ điều chuyển kho

Trước điều chuyển, WH-HN có 60 đơn vị và WH-BD có 40 đơn vị. Điều chuyển 25 đơn vị từ WH-HN sang WH-BD:

| Trạng thái | WH-HN khả dụng | In-transit | WH-BD khả dụng | Tổng vật lý/đang chuyển |
|---|---:|---:|---:|---:|
| Trước điều chuyển | 60 | 0 | 40 | 100 |
| Sau khi xuất kho nguồn | 35 | 25 | 40 | 100 |
| Sau khi kho đích xác nhận | 35 | 0 | 65 | 100 |

Nếu giao dịch bị treo ở trạng thái in-transit, không được coi 25 đơn vị đã sẵn sàng để bán tại kho đích. Cần có báo cáo hàng đang chuyển, owner xử lý và SLA xác nhận nhận.

### 13.5. Ví dụ ghi nhận tài chính

Khi AP invoice được duyệt và ghi sổ, cần xác nhận:

- Pháp nhân C01 và ledger đúng.
- Kỳ kế toán đang mở.
- Tài khoản AP, tài khoản chi phí/tồn kho và tax account đúng theo loại PO.
- Số lượng/giá trị đã đối chiếu với PO và GR.
- Hạn thanh toán lấy từ payment terms đã duyệt.
- Giao dịch xuất hiện đúng trong subledger và GL.
- Khi thanh toán, bank reconciliation đối chiếu được số tiền, ngày, currency và reference.

Không tự điền số tài khoản hoặc thuế suất trong ví dụ. Các giá trị này phụ thuộc chart of accounts, tax policy và quy định của pháp nhân.

## 14. Quản lý tham số trong vận hành sau go-live

### 14.1. Theo dõi chỉ số và cảnh báo

Sau go-live, theo dõi không chỉ việc tham số có giá trị đúng mà cả **hành vi giao dịch** do tham số tạo ra.

| Chỉ số | Cách theo dõi | Dấu hiệu cần điều tra |
|---|---|---|
| PR/PO chờ duyệt | Số lượng và tuổi hàng đợi theo cấp duyệt | Tắc ở một cấp, sai routing hoặc thiếu người thay thế |
| PO thay đổi sau duyệt | Số lần/giá trị thay đổi và tỷ lệ duyệt lại | Người dùng sửa để né hạn mức |
| Receipt variance | Số lượng nhận thiếu/dư theo nhà cung cấp/kho | Tolerance quá rộng hoặc dữ liệu PO sai |
| Invoice match exception | Tỷ lệ và giá trị invoice lệch | Giá mua sai, mapping thuế, nhận hàng hoặc tolerance |
| Duplicate invoice | Số cảnh báo trùng và kết quả xử lý | Khả năng thanh toán trùng hoặc false positive |
| Credit hold | Đơn bị hold, thời gian chờ và lý do | Hạn mức/credit exposure chưa phù hợp hoặc dữ liệu AR sai |
| Inventory adjustment | Số lượng/giá trị điều chỉnh theo kho và người duyệt | Sai quy trình, sai UoM hoặc thiếu kiểm kê |
| Negative/blocked stock | Lần thử xuất vượt tồn hoặc lỗi trạng thái | Reservation, timing tích hợp hoặc dữ liệu tồn không khớp |
| AP/AR to GL reconciliation | Chênh lệch và thời gian đóng | Posting rule, kỳ, mapping hoặc giao dịch lỗi |
| Period reopen/backdate | Số lần và lý do | Kiểm soát kỳ yếu hoặc dữ liệu đầu vào trễ |

Không tự động nới tolerance chỉ vì hàng đợi exception nhiều. Cần phân tích nguyên nhân gốc: dữ liệu chủ, chất lượng nhà cung cấp, quy trình, giao diện, người dùng hay chính sách chưa phù hợp.

### 14.2. Rà soát tham số định kỳ

Một lịch rà soát tham khảo:

- **Hằng ngày:** queue lỗi, giao dịch bị hold, tích hợp, posting và tồn bất thường.
- **Hằng tuần:** PO quá hạn, invoice exception, credit hold, điều chỉnh kho và quyền tạm.
- **Hằng tháng:** đối soát AP/AR/Inventory–GL, kỳ kế toán, tax mapping và báo cáo.
- **Theo quý hoặc khi chính sách đổi:** hạn mức, approval matrix, payment terms, credit policy và SoD.
- **Khi có thay đổi luật/địa điểm/sản phẩm:** localization, tax setup, currency, calendar và báo cáo pháp định.

Tần suất thực tế tùy mức rủi ro và quy định nội bộ. Các tham số ảnh hưởng thanh toán, thuế, quyền hoặc khóa kỳ cần owner và lịch rà soát rõ ràng.

### 14.3. Điều chỉnh tham số có hiệu lực trong tương lai

Khi đổi ngưỡng duyệt từ 100 triệu lên 150 triệu:

1. Xác nhận chính sách mới và ngày hiệu lực.
2. Xác định giao dịch tạo trước ngày hiệu lực nhưng chưa duyệt xong sẽ dùng ngưỡng nào.
3. Xác định có cần duyệt lại PO đang mở hay không.
4. Cấu hình trên môi trường thử, kiểm tra dưới/bằng/trên ngưỡng.
5. Phê duyệt và promote theo release.
6. Lưu snapshot baseline trước/sau, thông báo người dùng và theo dõi giao dịch đầu tiên.

Không ghi đè giá trị cũ mà không biết lịch sử giao dịch có được đánh giá theo chính sách tại thời điểm phát sinh hay không. Cần dùng effective dating hoặc quy trình chuyển đổi được ERP hỗ trợ.

## 15. Bài tập thực hành

### Đề bài

Dựa trên tình huống Minh Phát ở mục 13:

1. Tính tổng giá trị PO-001 và hóa đơn BILL-001; tính tỷ lệ chênh lệch giá và xác định nhánh xử lý theo tolerance 1%.
2. Tính tổng exposure của khách hàng CUST-100, phần vượt hạn mức và trạng thái đơn hàng cần kiểm thử.
3. Sau khi điều chuyển 25 đơn vị từ WH-HN sang WH-BD, tính tồn tại hai kho khi giao dịch hoàn tất. Nếu kho đích chưa xác nhận, 25 đơn vị thuộc trạng thái nào?
4. Nêu ít nhất năm tham số liên quan để chạy P2P từ PR tới thanh toán, và chỉ ra owner phù hợp.
5. Nêu ba kiểm thử âm tính cho quyền/phạm vi hoặc tham số.
6. Nếu Finance đổi ngưỡng PO từ 100 triệu lên 150 triệu từ ngày đầu tháng sau, cần làm rõ những gì với PO đang mở?

### Gợi ý tự đối chiếu

1. PO = 100 × 125.000 = **12.500.000 VND**. Invoice = 100 × 127.000 = **12.700.000 VND**. Chênh lệch = 200.000 VND; tỷ lệ = (127.000 − 125.000) / 125.000 × 100% = **1,6%**. Vì vượt tolerance 1%, invoice phải vào exception/approval theo policy, không tự động ghi AP.
2. Exposure giả định = 420.000.000 + 120.000.000 = **540.000.000 VND**; vượt hạn mức **40.000.000 VND**. Nếu policy tính đơn hàng mới vào exposure, đơn phải hold hoặc chuyển duyệt. Cần kiểm tra công thức credit exposure thật.
3. Sau khi kho đích xác nhận: WH-HN = **35**, WH-BD = **65**, tổng = **100**. Trước khi xác nhận nhận, 25 đơn vị vẫn là **in-transit**, không phải tồn khả dụng tại WH-BD.
4. Ví dụ: approval threshold (Procurement Owner), receiving tolerance (Warehouse Owner), invoice match tolerance (AP Owner), supplier/payment terms (Procurement + AP), AP posting/period (Controller), payment approval (Treasury/Finance). Mỗi tham số cần scope, ngày hiệu lực và test.
5. Người tạo PO tự duyệt; thủ kho WH-HN nhận vào WH-BD; AP ghi invoice vào kỳ đã khóa; người bán vượt credit limit nhưng vẫn release đơn; người dùng xuất hàng vượt tồn khi negative inventory bị cấm.
6. Xác định thời điểm policy có hiệu lực, timezone, giao dịch tạo trước nhưng chưa duyệt, PO sửa sau ngày hiệu lực, trường hợp PO nhiều dòng/vượt ngưỡng tổng, cách xử lý ủy quyền, quyền và workflow, test biên và thông báo tới buyer/approver. Không tự áp ngưỡng mới cho giao dịch cũ nếu policy không quy định.

## 16. Sai lầm thường gặp khi cấu hình tham số

| Sai lầm | Hệ quả | Cách phòng tránh |
|---|---|---|
| Cấu hình trước khi chốt TO-BE | Tham số phản ánh thói quen cũ hoặc mâu thuẫn quy trình | Chốt process owner, policy và exception trước |
| Dùng một giá trị cho mọi pháp nhân | Sai thuế, tiền tệ, kỳ, hạn mức hoặc quyền | Xác định scope và local requirement |
| Không ghi đơn vị/cơ sở tính | 1% tính trên đơn giá hay tổng PO không rõ | Ghi type, unit, basis và rounding |
| Nhầm receiving tolerance với invoice tolerance | Nhận dư hợp lệ nhưng invoice bị xử lý sai hoặc ngược lại | Tách parameter theo mục đích |
| Bật credit check trước khi nạp số dư | Hold sai đơn hoặc cho vượt hạn mức | Migration rehearsal và reconciliation |
| Coi dữ liệu chủ là tham số | Không kiểm soát owner, ngày hiệu lực và chất lượng | Tách master/reference/parameter |
| Không kiểm thử sát ngưỡng | Rule sai ở giá trị bằng ngưỡng hoặc tiền tệ khác | Boundary test dưới/bằng/trên |
| Chỉ test UI | API/import/report vẫn vượt quyền hoặc dùng rule khác | Test mọi kênh thuộc kiến trúc |
| Sửa trực tiếp PROD | Mất baseline và không tái tạo được lỗi | Change control, promote và audit |
| Không quản lý ngày hiệu lực | Giao dịch mở bị áp dụng sai chính sách | Effective date và migration policy |
| Chỉ test từng module | Không phát hiện lỗi liên phân hệ | E2E test P2P, O2C, Inventory và Finance |
| Không theo dõi sau go-live | Tolerance/approval sai kéo dài | KPI, exception monitoring và review định kỳ |

## 17. Checklist bàn giao cấu hình nghiệp vụ

- [ ] Quy trình TO-BE và ngoại lệ đã được process owner phê duyệt.
- [ ] Danh mục tham số được phân loại khỏi master data, reference data và transaction data.
- [ ] Mỗi tham số có ID, mục đích, kiểu/đơn vị/cơ sở tính và scope.
- [ ] Giá trị global/local có căn cứ và không tạo biến thể không cần thiết.
- [ ] Approval, tolerance, credit, inventory status và posting rule có boundary test.
- [ ] Thuế, tiền tệ, kỳ kế toán và chứng từ có Finance/Tax/Legal xác nhận phù hợp.
- [ ] Role, data scope, SoD, ủy quyền và quyền thay đổi tham số được kiểm thử.
- [ ] Phụ thuộc giữa P2P, O2C, Inventory, AP, AR, Cash và GL đã được lập bản đồ.
- [ ] Parameter register có owner, approver, ngày hiệu lực, version và change history.
- [ ] Cấu hình được promote qua môi trường theo baseline; endpoint và secret tách riêng.
- [ ] SIT/UAT có positive, negative, boundary, scope, effective-date và E2E test.
- [ ] Migration tham số/reference data đã đối soát và có sign-off.
- [ ] Cutover có snapshot, runbook, người trực và phương án phục hồi.
- [ ] Sau go-live có dashboard/monitoring cho queue, exception, posting, tồn và đối soát.
- [ ] Lịch rà soát tham số, owner và cơ chế emergency change đã được bàn giao vận hành.

**Điểm cốt lõi:** Cấu hình tham số mua hàng, bán hàng, kho và tài chính là cách chuyển chính sách và quy trình TO-BE thành hành vi cụ thể của ERP. Mỗi tham số phải có **mục đích, phạm vi, giá trị được duyệt, owner, dependency, ngày hiệu lực và bài kiểm thử**. Khi các tham số được thiết kế theo luồng đầu cuối và kiểm soát xuyên phân hệ, hệ thống mới có thể vận hành nhất quán, đối soát được và hỗ trợ đúng mục tiêu nghiệp vụ.
