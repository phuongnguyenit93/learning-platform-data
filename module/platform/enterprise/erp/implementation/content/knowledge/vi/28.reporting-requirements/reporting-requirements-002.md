# Định nghĩa chỉ tiêu, công thức và nguồn dữ liệu thống nhất

## 1. Vì sao dự án ERP phải thống nhất chỉ tiêu và nguồn dữ liệu?

Trong dịch vụ **ERP_IMPLEMENTATION**, doanh nghiệp lựa chọn giải pháp ERP, khảo sát chênh lệch, thiết kế quy trình, tích hợp hệ thống, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban, nghiệm thu, chuyển đổi và hỗ trợ vận hành. Báo cáo là lớp biến dữ liệu vận hành và tài chính thành thông tin phục vụ điều hành. Nếu mỗi phòng ban hiểu cùng một chỉ tiêu theo cách khác nhau, ERP có thể ghi nhận giao dịch đúng nhưng báo cáo vẫn đưa ra những con số mâu thuẫn.

Ví dụ, doanh thu tháng có thể được tính theo ngày đơn hàng, ngày giao hàng, ngày hóa đơn hoặc ngày ghi sổ. Một báo cáo dùng ngày hóa đơn, báo cáo khác dùng ngày ghi sổ; cả hai đều có thể cộng đúng dữ liệu đầu vào nhưng kết quả khác nhau. Tương tự, tồn kho có thể là số lượng vật lý, số lượng khả dụng, số lượng đã giữ chỗ hoặc giá trị tồn theo giá vốn. Nếu không định nghĩa rõ, người dùng dễ so sánh những đại lượng khác bản chất.

Vì vậy, yêu cầu báo cáo phải xác định đồng thời:
- **Chỉ tiêu:** tên, ý nghĩa nghiệp vụ, mục đích và người sử dụng.
- **Công thức:** tử số, mẫu số, điều kiện lọc, cách xử lý null/zero, quy tắc làm tròn.
- **Grain:** một dòng dữ liệu đại diện cho đối tượng hoặc sự kiện nào.
- **Nguồn dữ liệu:** hệ thống chủ, đối tượng, trường dữ liệu, trạng thái và thời điểm cập nhật.
- **Chiều phân tích:** pháp nhân, đơn vị, sản phẩm, khách hàng, tài khoản, kỳ và các dimension khác.
- **Quy tắc thời gian và tiền tệ:** ngày nào, múi giờ nào, currency nào, tỷ giá nào.
- **Quản trị:** owner, quyền truy cập, lịch refresh, SLA và quy trình thay đổi.

Sau bài này, người học có thể xây dựng từ điển chỉ tiêu, đặc tả nguồn dữ liệu, kiểm tra công thức, thiết kế semantic layer, tổ chức đối soát và nghiệm thu báo cáo trong dự án ERP.

## 2. Phân biệt KPI, metric, dimension và report

Các khái niệm liên quan nhưng không đồng nghĩa.

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Metric/Measure** | Giá trị được đo lường hoặc tổng hợp. | Số lượng giao, doanh thu thuần, số dư phải thu. |
| **KPI** | Chỉ tiêu trọng yếu gắn với mục tiêu, ngưỡng hoặc trách nhiệm quản trị. | Tỷ lệ giao hàng đúng hạn, DSO, tỷ lệ lỗi đơn hàng. |
| **Dimension** | Chiều dùng để phân nhóm hoặc lọc measure. | Pháp nhân, nhà máy, khách hàng, nhóm sản phẩm. |
| **Attribute** | Thuộc tính mô tả một dimension hoặc record. | Nhóm khách hàng, khu vực, loại đơn hàng. |
| **Grain** | Cấp độ chi tiết của một dòng dữ liệu. | Một dòng hóa đơn, một dòng giao hàng, một snapshot tồn kho/ngày. |
| **Report** | Cách trình bày một hoặc nhiều metric theo dimension và bộ lọc. | Báo cáo doanh thu theo tháng và vùng. |
| **Dashboard** | Tập hợp các KPI/metric, xu hướng và cảnh báo cho một vai trò. | Dashboard điều hành bán hàng. |

Một report có thể dùng metric không phải KPI. Một KPI có thể xuất hiện trong nhiều report, nhưng định nghĩa và công thức phải thống nhất. Không tạo một bản sao KPI riêng cho mỗi dashboard nếu nghiệp vụ thực chất là cùng một phép đo.

## 3. Bắt đầu từ quyết định nghiệp vụ

Không bắt đầu đặc tả bằng câu hỏi “bảng nào có dữ liệu?”. Hãy xác định người dùng cần đưa ra quyết định gì, ở thời điểm nào và dựa trên tín hiệu nào.

Trong workshop yêu cầu báo cáo, cần hỏi:
1. Ai sử dụng báo cáo và ai chịu trách nhiệm về kết quả?
2. Quyết định nào sẽ được đưa ra dựa trên chỉ tiêu?
3. Đối tượng được đo là đơn hàng, dòng đơn hàng, hóa đơn, khách hàng, SKU, chuyến giao hay kỳ kế toán?
4. Chỉ tiêu cần xem tại thời điểm hiện tại hay theo lịch sử?
5. Cần phân tích theo những dimension nào?
6. Có những trường hợp ngoại lệ nào cần loại trừ hoặc hiển thị riêng?
7. Dữ liệu cần mới đến mức nào?
8. Ai xác nhận định nghĩa, công thức và kết quả?

Ví dụ, Trưởng bán hàng muốn theo dõi giao hàng đúng hạn. Cần xác định “đúng hạn” dựa trên ngày hẹn ban đầu hay ngày hẹn đã được khách duyệt gần nhất; tính theo đơn hàng, dòng đơn hàng hay chuyến giao; một đơn giao nhiều lần thì đánh giá như thế nào. Nếu chưa chốt các câu hỏi này, công thức phần trăm chưa có ý nghĩa.

## 4. Từ yêu cầu đến KPI Dictionary

KPI Dictionary (từ điển chỉ tiêu) là danh mục có kiểm soát các metric và KPI được dùng trong doanh nghiệp. Đây là tài liệu tham chiếu cho thiết kế báo cáo, tích hợp dữ liệu, semantic layer, kiểm thử và đào tạo người dùng.

### 4.1. Trường thông tin tối thiểu

| Trường | Nội dung |
|---|---|
| KPI/Metric ID | Mã ổn định, không phụ thuộc tên hiển thị. |
| Business name | Tên tiếng Việt và tên chuẩn nếu cần. |
| Definition | Định nghĩa nghiệp vụ, phạm vi và ý nghĩa. |
| Business purpose | Quyết định hoặc mục tiêu hỗ trợ. |
| Formula | Công thức, tử số, mẫu số và quy tắc tính. |
| Grain | Cấp độ chi tiết của dữ liệu đầu vào. |
| Dimensions | Các chiều phân tích được hỗ trợ. |
| Filters/exclusions | Điều kiện bao gồm và loại trừ. |
| Source of truth | Hệ thống chủ và đối tượng nguồn. |
| Source fields | Trường dữ liệu, trạng thái và khóa liên kết. |
| Time basis | Posting date, document date, event time hoặc as-of date. |
| Currency/UOM | Currency, đơn vị đo và quy tắc quy đổi. |
| Refresh/SLA | Tần suất cập nhật và thời hạn dữ liệu mới. |
| Owner/steward | Người chịu trách nhiệm nghiệp vụ và quản lý dữ liệu. |
| Security | Vai trò, phạm vi pháp nhân và mức nhạy cảm. |
| Version/effective date | Phiên bản định nghĩa và ngày hiệu lực. |
| Acceptance tests | Bộ dữ liệu chuẩn và kết quả mong đợi. |

### 4.2. Mẫu từ điển rút gọn

| ID | Chỉ tiêu | Định nghĩa rút gọn | Nguồn chủ |
|---|---|---|---|
| FIN-REV-001 | Doanh thu thuần | Giá trị hóa đơn bán hàng đã ghi sổ trừ credit note đủ điều kiện. | ERP AR/SD và GL theo thiết kế. |
| FIN-AR-002 | Phải thu quá hạn | Số dư open item có due date trước ngày báo cáo. | ERP AR. |
| INV-QTY-001 | Tồn khả dụng | Tồn thuộc quyền sở hữu trừ lượng bị giữ/blocked theo policy. | ERP Inventory/WMS được chỉ định. |
| SCM-OTIF-001 | Giao đúng hạn và đủ | Dòng giao đáp ứng đủ lượng và mốc hẹn đã duyệt. | ERP delivery + POD/WMS/TMS theo nguồn chủ. |
| PROC-LEAD-001 | Thời gian mua hàng | Khoảng từ PR được duyệt đến PO phát hành. | ERP Procurement workflow. |

Tên mã chỉ là ví dụ. Dự án phải có quy tắc đặt ID, chủ sở hữu và quy trình phê duyệt định nghĩa.

## 5. Định nghĩa grain trước khi viết công thức

Grain là cấp độ chi tiết mà mỗi dòng dữ liệu đại diện. Đây là quyết định kiến trúc dữ liệu có ảnh hưởng trực tiếp tới tổng hợp.

Ví dụ:
- Invoice header: một dòng cho một hóa đơn.
- Invoice line: một dòng cho một dòng hàng trên hóa đơn.
- Delivery line: một dòng cho một dòng giao hàng.
- Payment instruction: một dòng cho một lệnh thanh toán.
- Inventory snapshot: một dòng cho một SKU–location–lot–status tại một thời điểm.
- GL journal line: một dòng cho một dòng bút toán.

### 5.1. Vì sao sai grain gây nhân đôi?

Một hóa đơn có 3 dòng hàng và 2 lần giao. Nếu join invoice header với delivery line rồi cộng tổng hóa đơn trên từng dòng giao, giá trị header có thể bị nhân lên nhiều lần. Tương tự, join một customer record với nhiều contact rồi tổng hợp AR có thể làm số dư phải thu bị lặp.

Trước khi join, cần biết quan hệ một-một, một-nhiều hoặc nhiều-nhiều. Tổng hợp measure ở grain phù hợp trước khi nối với bảng có cardinality lớn hơn, hoặc dùng bridge table và quy tắc phân bổ được duyệt.

### 5.2. Chốt grain trong đặc tả

Mỗi metric cần nêu:
- Grain của nguồn.
- Grain của metric sau tổng hợp.
- Khóa nghiệp vụ duy nhất.
- Quan hệ join và cardinality dự kiến.
- Quy tắc phân bổ nếu một giá trị thuộc nhiều dimension.
- Cách phát hiện duplicate.

Không dùng DISTINCT như cách chữa chung cho dữ liệu bị nhân đôi. Cần xác định nguyên nhân join và sửa mô hình.

## 6. Measure cộng được, cộng một phần và không cộng được

Không phải mọi measure đều có thể SUM qua mọi chiều.

| Loại measure | Đặc điểm | Ví dụ | Cách tổng hợp |
|---|---|---|---|
| **Additive** | Có thể cộng qua các dimension phù hợp. | Doanh thu dòng hóa đơn, số lượng xuất. | SUM. |
| **Semi-additive** | Cộng được theo một số dimension nhưng không cộng qua thời gian. | Số dư tiền, tồn kho cuối ngày. | SUM theo đơn vị tại cùng một snapshot; chọn last/as-of khi tổng hợp thời gian. |
| **Non-additive** | Không cộng trực tiếp. | Tỷ lệ, phần trăm, đơn giá, DSO. | Tính lại từ numerator/denominator hoặc công thức gốc. |

Ví dụ, không cộng tỷ lệ OTIF tháng 1 và tháng 2 để tạo tỷ lệ quý. Phải cộng số dòng giao đúng hạn và đủ của hai tháng, cộng tổng dòng đến hạn rồi chia lại. Không cộng tồn kho cuối ngày của 30 ngày để ra tồn kho tháng; cần lấy snapshot cuối kỳ hoặc average inventory theo định nghĩa.

Đối với average, ratio và rate, lưu các thành phần tử số/mẫu số để có thể tính đúng khi drill-down và tổng hợp.

## 7. Xác định nguồn dữ liệu chủ (System of Record)

Mỗi trường hoặc đối tượng cần có nguồn chủ được chỉ định. Một quy trình có thể đi qua nhiều hệ thống; không nhất thiết một hệ thống là nguồn chủ cho mọi trường.

| Miền | Nguồn chủ có thể được chỉ định | Trường/ý nghĩa |
|---|---|---|
| GL và kỳ kế toán | ERP Finance | Account, ledger, posting period, debit/credit. |
| AR/AP open items | ERP Finance | Customer/vendor, document, due date, open amount, clearing status. |
| Sales order/invoice | ERP SD/AR hoặc hệ thống được chỉ định | Order, delivery, invoice, billing status. |
| Physical warehouse event | WMS | Bin, lot, scan time, pick/putaway/dispatch. |
| Transport/POD | TMS hoặc kênh xác nhận giao nhận | Actual delivery time, proof of delivery. |
| Customer lead/opportunity | CRM | Pipeline stage, probability, owner. |
| Bank settlement | Bank statement/channel được xác thực | Bank transaction ID, value date, debit/credit. |
| Employee | HRIS/ERP HR được chỉ định | Employee, organization, effective date. |

Đây là ví dụ kiến trúc. Dự án phải quyết định hệ thống chủ theo hợp đồng dữ liệu, quy trình và năng lực sản phẩm cụ thể. Một báo cáo BI, file Excel hoặc bản sao dữ liệu không tự trở thành nguồn chủ chỉ vì dễ truy cập.

### 7.1. Source of Record ở cấp trường

Có trường cần lấy từ ERP, trường khác từ WMS. Ví dụ, đơn giao hàng có thể lấy promised date đã duyệt từ ERP, actual delivery timestamp từ TMS/POD và quantity dispatched từ WMS. Đặc tả phải ghi rõ nguồn cho từng trường, cách nối khóa và ưu tiên khi các hệ thống mâu thuẫn.

### 7.2. Không dùng nhiều nguồn thay thế tùy tiện

Nếu hai nguồn mâu thuẫn, cần quy tắc ưu tiên đã được phê duyệt và ghi nhận nguồn được chọn. Không tự lấy giá trị mới nhất trong hai nguồn nếu timestamp, trạng thái hoặc độ tin cậy khác nhau.

## 8. Source-to-report lineage

Data lineage mô tả đường đi từ dữ liệu nguồn tới chỉ tiêu và báo cáo cuối.

Một lineage hữu ích thể hiện:
- Source system và business object.
- Table/view/API/event hoặc file được phép dùng.
- Khóa join và điều kiện lọc.
- Transformation và mapping.
- Fact/dimension hoặc semantic model.
- Metric ID và formula version.
- Report/dashboard sử dụng.
- Thời điểm cập nhật, owner và trạng thái kiểm tra.

~~~mermaid
flowchart LR
    A["ERP / WMS / CRM / Bank"] --> B["Governed extraction"]
    B --> C["Landing / staging"]
    C --> D["Validation and transformation"]
    D --> E["Conformed facts and dimensions"]
    E --> F["Semantic metrics / KPI Dictionary"]
    F --> G["Reports and dashboards"]
    G --> H["Business decision"]
~~~

Dùng API, integration view, replication hoặc data platform được kiến trúc phê duyệt. Tránh phụ thuộc trực tiếp vào bảng nội bộ không được nhà cung cấp hỗ trợ nếu việc đó gây rủi ro khi nâng cấp hoặc thay đổi cấu trúc.

## 9. Chuẩn hóa dimension và master data

Cùng một đối tượng có thể có nhiều mã ở các hệ thống. Cần chuẩn hóa dimension dùng chung:
- Legal Entity/Company Code.
- Business Unit, Department, Cost Center.
- Customer, Vendor, Product/Item.
- Plant, Warehouse, Storage Location.
- Chart of Accounts, Account Group.
- Sales Organization, Channel, Region.
- Project, Contract, Employee (theo quyền).

Dùng master data management hoặc cross-reference mapping để nối mã nguồn với mã chuẩn. Bảng mapping cần source key, canonical key, target key, effective date, trạng thái và lịch sử thay đổi.

### 9.1. Thay đổi thuộc tính theo thời gian

Một khách hàng có thể đổi nhóm, khu vực hoặc nhân viên phụ trách. Báo cáo lịch sử cần quyết định dùng:
- Thuộc tính hiện tại để phân tích lại lịch sử theo cơ cấu hiện tại; hoặc
- Thuộc tính có hiệu lực tại thời điểm giao dịch để phản ánh bối cảnh lúc phát sinh.

Không trộn hai cách trong cùng một KPI mà không ghi rõ. Với dimension cần lịch sử, dùng effective-from/effective-to hoặc mô hình slowly changing dimension phù hợp.

### 9.2. Unknown và unmapped

Không tự gán mọi mã không tìm thấy vào một khách hàng hoặc cost center mặc định rồi coi dữ liệu sạch. Ghi nhận Unknown/Unmapped riêng, đếm số dòng và giá trị bị ảnh hưởng, mở exception và có owner xử lý.

## 10. Chuẩn hóa thời gian và kỳ báo cáo

Một giao dịch thường có nhiều mốc thời gian:
- Document date.
- Posting date.
- Order date.
- Delivery/event timestamp.
- Due date.
- Bank value date.
- Created/updated timestamp.
- Snapshot/as-of timestamp.

Mỗi metric phải chọn mốc phù hợp. Báo cáo doanh thu kế toán thường cần posting date theo kỳ đã ghi sổ; báo cáo tốc độ xử lý đơn hàng có thể dùng event timestamps; báo cáo tuổi nợ dùng due date và as-of date.

### 10.1. Timezone và ngày cắt

Lưu timestamp theo chuẩn hệ thống tích hợp và quy định rõ timezone trình bày. Với công ty hoạt động nhiều quốc gia, cùng một event UTC có thể thuộc hai ngày địa phương khác nhau. Chốt kỳ phải ghi timezone và quy tắc chuyển đổi.

### 10.2. Late-arriving data và backdated posting

WMS có thể gửi phiếu xuất muộn; kế toán có thể post backdate; ngân hàng có thể gửi sao kê trễ. Cần quyết định báo cáo:
- Cập nhật lại kỳ lịch sử khi có dữ liệu đến muộn; hoặc
- Giữ snapshot đã phát hành và tạo adjustment/restatement có version.

Báo cáo đã phát hành phải lưu thời điểm dữ liệu và version để người dùng hiểu vì sao số kỳ trước thay đổi.

## 11. Chuẩn hóa currency, UOM và rounding

### 11.1. Currency

Không cộng trực tiếp các amount khác currency. Với báo cáo đa tiền tệ, xác định:
- Transaction currency.
- Company code/local currency.
- Group/reporting currency.
- Exchange rate type và nguồn tỷ giá.
- Ngày tỷ giá: posting date, document date hoặc ngày khác theo policy.
- Quy tắc rounding và chênh lệch quy đổi.

Không lấy một tỷ giá hiện tại để quy đổi toàn bộ giao dịch lịch sử nếu policy yêu cầu tỷ giá tại ngày ghi nhận. Báo cáo phải hiển thị currency và basis rõ ràng.

### 11.2. Unit of Measure

Quy đổi chiếc, thùng, kg, lít hoặc pallet cần conversion factor có hiệu lực. Phải phân biệt base UOM và sales/purchase UOM. Nếu conversion factor thay đổi theo sản phẩm/lô, không dùng một hệ số chung.

### 11.3. Rounding

Tính toán nên giữ độ chính xác ở mức nguồn được phép; làm tròn ở bước trình bày hoặc theo rule kế toán đã duyệt. Tổng các dòng đã làm tròn có thể khác tổng được tính từ giá trị chưa làm tròn. Đặc tả phải nói rõ phương pháp và cấp độ rounding.

## 12. Định nghĩa trạng thái và điều kiện lọc

Các trạng thái có thể có ý nghĩa khác nhau giữa hệ thống:
- Draft, submitted, approved, released.
- Open, partially cleared, cleared.
- Picked, packed, dispatched, delivered.
- Accepted, rejected, pending, reversed.
- Active, blocked, obsolete, deleted.

Không suy luận trạng thái nghiệp vụ từ một cờ kỹ thuật nếu không có mapping đã phê duyệt. Ví dụ, đơn hàng đã giao một phần không thể được tính là hoàn tất chỉ vì có delivery document.

Mỗi KPI phải nêu trạng thái được bao gồm/bị loại trừ, trạng thái chưa rõ, quy tắc partial completion, reversal/cancellation/credit note và mốc thời gian trạng thái có hiệu lực. Khi trạng thái nguồn thay đổi, cần quyết định metric là current-state hay event-based. Báo cáo backlog hiện tại thường dùng trạng thái hiện tại; báo cáo lịch sử hiệu suất cần lưu event/state history.

## 13. Định nghĩa công thức một cách kiểm thử được

Một công thức chỉ có ý nghĩa khi có đủ các thành phần:
1. Numerator: tập giá trị ở tử số.
2. Denominator: tập đối tượng ở mẫu số.
3. Population: phạm vi đối tượng đủ điều kiện.
4. Filters/exclusions: điều kiện bao gồm/loại trừ.
5. Time window: kỳ và mốc thời gian.
6. Aggregation: SUM, COUNT, DISTINCT COUNT, AVG, last value hoặc phép tính khác.
7. Null/zero behavior: thiếu dữ liệu và mẫu số bằng 0 xử lý thế nào.
8. Rounding: độ chính xác và nơi làm tròn.
9. Currency/UOM: đơn vị đo.
10. Grain: cấp độ tính trước khi tổng hợp.

Ví dụ công thức tỷ lệ:

\[
\text{Tỷ lệ} = \frac{\text{Số đối tượng đạt tiêu chí}}{\text{Tổng đối tượng đủ điều kiện}} \times 100\%
\]

Cần định nghĩa “đối tượng đạt”, “đủ điều kiện”, ngày chốt, trường hợp hủy và đối tượng thiếu dữ liệu. Nếu mẫu số bằng 0, trả N/A/Undefined theo quy ước, không tự trả 0% vì 0% có nghĩa đã đo và không có đối tượng nào đạt.

## 14. Ví dụ KPI tài chính

### 14.1. Doanh thu thuần đã ghi sổ

Một định nghĩa mẫu:
- **Population:** hóa đơn bán hàng và credit note đủ điều kiện đã post trong ledger và kỳ được chọn.
- **Numerator:** tổng giá trị dòng hóa đơn thuần chưa gồm thuế, trừ credit note tương ứng theo policy.
- **Time basis:** posting date.
- **Currency:** local/reporting currency theo tỷ giá được phê duyệt.
- **Exclusion:** hóa đơn draft, void hoặc chưa post; thuế và freight được xử lý theo định nghĩa riêng.
- **Grain:** invoice line hoặc billing line; tránh nhân đôi khi nối delivery.

\[
\text{Net Revenue} = \sum \text{Posted Invoice Net Amount} - \sum \text{Eligible Credit Note Net Amount}
\]

Đây là ví dụ cần được Finance Owner phê duyệt. Có doanh nghiệp ghi nhận doanh thu theo điều kiện giao hàng hoặc chuẩn mực khác; không dùng công thức này nếu chưa thống nhất chính sách ghi nhận.

### 14.2. Gross margin

\[
\text{Gross Margin} = \text{Net Revenue} - \text{Cost of Goods Sold}
\]

\[
\text{Gross Margin \%} =
\frac{\text{Net Revenue} - \text{COGS}}{\text{Net Revenue}} \times 100\%
\]

Cần xác định COGS theo posting, standard/actual cost, hàng trả lại, phân bổ landed cost và kỳ. Khi Net Revenue bằng 0, tỷ lệ không xác định; không tự hiển thị 0%.

### 14.3. Phải thu quá hạn

Với ngày báo cáo \(D\):

\[
\text{Overdue AR}(D) =
\sum \text{Open Amount}_i \quad \text{where Due Date}_i < D
\]

Cần xác định có bao gồm khoản dispute, collection hold, credit balance, payment in transit hoặc khoản đã clear sau ngày chốt hay không. Aging bucket có thể là chưa đến hạn, 1–30, 31–60, 61–90 và trên 90 ngày; các ngưỡng phải được doanh nghiệp duyệt.

### 14.4. Days Sales Outstanding (DSO)

Một cách tính phổ biến:

\[
\text{DSO} =
\frac{\text{Average Trade AR}}{\text{Net Credit Sales in Period}}
\times \text{Days in Period}
\]

Phải xác định Average Trade AR dùng trung bình đầu-cuối kỳ hay daily average, Net Credit Sales có loại VAT/credit note không, số ngày theo calendar hay business days, và phạm vi customer/ledger. Không so sánh hai báo cáo DSO nếu một báo cáo dùng AR cuối kỳ còn báo cáo kia dùng AR bình quân mà không ghi rõ.

## 15. Ví dụ KPI mua hàng và vận hành

### 15.1. Procurement cycle time

\[
\text{PR-to-PO Cycle Time} =
\text{PO Issued Timestamp} - \text{PR Approved Timestamp}
\]

Đặc tả phải chọn giờ làm việc hay giờ lịch, ngày nghỉ, timezone, PR bị hủy, sửa đổi, chia thành nhiều PO và trường hợp PO phát hành một phần. Nếu báo cáo trung bình, cần nêu dùng mean, median hay percentile; median thường ít bị một số trường hợp kéo dài bất thường chi phối.

### 15.2. On-time delivery

Một định nghĩa mẫu ở grain delivery line:

\[
\text{On-time Rate} =
\frac{\text{Delivery lines received by approved promised time}}
{\text{Eligible delivery lines due in period}} \times 100\%
\]

Chọn timestamp giao thực tế từ POD/TMS hoặc nguồn được phê duyệt. Mốc hẹn dùng latest approved promised date, lưu lịch sử thay đổi. Không thay mốc hẹn bằng ngày cập nhật gần nhất nếu không có phê duyệt khách hàng.

### 15.3. OTIF (On Time In Full)

\[
\text{OTIF} =
\frac{\text{Eligible delivery lines both on time and in full}}
{\text{Eligible delivery lines due in period}} \times 100\%
\]

Cần xác định “in full” theo số lượng dòng, số lượng đơn hàng hay tỷ lệ tolerance; xử lý giao nhiều lần, backorder, hàng thay thế và khách thay đổi lịch. Nếu đánh giá ở order line, một phần giao đúng hạn nhưng phần còn lại đến muộn có thể khiến cả line không đạt; tiêu chí phải được chốt với Sales/Operations.

### 15.4. Inventory turnover

\[
\text{Inventory Turnover} =
\frac{\text{COGS in Period}}{\text{Average Inventory at Cost}}
\]

Average inventory có thể là trung bình đầu-cuối kỳ hoặc trung bình daily/monthly snapshot. Không dùng quantity làm mẫu số khi COGS là giá trị tiền. Không cộng snapshot cuối mỗi ngày; tồn là semi-additive theo thời gian.

## 16. Ví dụ KPI chất lượng dữ liệu

Báo cáo quản trị cần đo chất lượng nguồn để người dùng biết số liệu đáng tin cậy đến đâu.

### 16.1. Completeness

\[
\text{Completeness \%} =
\frac{\text{Số trường bắt buộc có giá trị hợp lệ}}
{\text{Tổng trường bắt buộc cần có}} \times 100\%
\]

Đếm theo schema và population đã định nghĩa. Chuỗi rỗng, giá trị mặc định hoặc mã Unknown không nên tự động coi là đầy đủ.

### 16.2. Uniqueness/duplicate rate

\[
\text{Duplicate Rate} =
\frac{\text{Số khóa nghiệp vụ bị trùng}}
{\text{Tổng khóa nghiệp vụ được kiểm tra}} \times 100\%
\]

Phải xác định khóa nghiệp vụ, phạm vi pháp nhân và kỳ. Hai dòng cùng số tiền không nhất thiết là duplicate; khóa phải dựa vào bản chất đối tượng.

### 16.3. Data freshness

\[
\text{Data Age} = \text{Report Refresh Time} - \text{Latest Source Event Time}
\]

Freshness có thể đo theo thời gian kể từ event mới nhất hoặc thời điểm nguồn hoàn tất đồng bộ. Báo cáo cần hiển thị last successful refresh, source watermark và số dòng đang chờ đồng bộ. Không dùng thời gian refresh thành công để che việc nguồn chưa gửi dữ liệu mới.

## 17. Semantic layer và metric dùng chung

Semantic layer là lớp định nghĩa logic nghiệp vụ ở giữa mô hình dữ liệu và báo cáo. Nó cung cấp tên metric, công thức, dimension, filter, security rule và cách tổng hợp nhất quán.

Một semantic metric nên có:
- Metric ID và version.
- Formula expression.
- Numerator/denominator nếu là ratio.
- Base grain và aggregation behavior.
- Dimension compatibility.
- Default filter và time basis.
- Currency/UOM handling.
- Null/zero behavior.
- Row-level/column-level security.
- Owner và effective date.

Ví dụ, FIN-REV-001 Net Revenue được định nghĩa một lần và dùng trong dashboard CFO, báo cáo bán hàng và báo cáo theo vùng. Các báo cáo có thể có bộ lọc khác nhau nhưng không được thay đổi định nghĩa ngầm. Nếu cần một cách tính khác, tạo metric mới hoặc version mới có tên/ý nghĩa rõ ràng.

## 18. Thiết kế mô hình dữ liệu cho báo cáo

Mô hình phổ biến là fact và dimension, nhưng lựa chọn cụ thể phụ thuộc nền tảng dữ liệu.

### 18.1. Fact table

Fact lưu sự kiện hoặc số đo ở grain đã xác định, ví dụ:
- Fact sales invoice line.
- Fact delivery line.
- Fact payment instruction.
- Fact inventory movement.
- Fact inventory snapshot.
- Fact GL journal line.

Mỗi fact cần khóa nghiệp vụ, khóa dimension, date keys, measure và source lineage.

### 18.2. Dimension table

Dimension mô tả customer, product, entity, account, location, calendar và các đối tượng khác. Cần quy tắc key, mapping, effective date và lịch sử thay đổi.

### 18.3. Snapshot và event

- Event/movement ghi từng thay đổi phát sinh.
- Snapshot ghi trạng thái tại một thời điểm.
- Opening balance là snapshot tại ngày chốt.
- Closing balance có thể được tính từ opening + movement hoặc lấy snapshot đã đối soát.

Không cộng movement với snapshot nếu chúng cùng phản ánh một biến động. Cần phân biệt dữ liệu trạng thái và dữ liệu sự kiện.

## 19. Báo cáo near-real-time và báo cáo kỳ

Không phải mọi báo cáo cần cùng độ mới.

| Loại báo cáo | Đặc điểm | Kiểm soát |
|---|---|---|
| Operational/near-real-time | Phục vụ xử lý đơn, kho, queue, cảnh báo. | Hiển thị độ trễ, watermark và trạng thái đồng bộ. |
| Daily snapshot | Theo dõi tồn, backlog, công nợ theo ngày. | Chốt giờ, timezone và snapshot ID. |
| Periodic/financial | Báo cáo tháng/quý/năm theo kỳ kế toán. | Posting period, close status, restatement và sign-off. |
| Historical/analytical | Phân tích xu hướng nhiều kỳ. | Dimension history, version định nghĩa và late data. |

SLA refresh phải dựa trên quyết định nghiệp vụ. Ví dụ, dashboard điều phối kho có thể cần cập nhật mỗi vài phút, trong khi báo cáo tài chính chỉ phát hành sau khi khóa kỳ và hoàn tất đối soát. Không gọi báo cáo real-time nếu dữ liệu thực tế được batch theo giờ.

## 20. Yêu cầu báo cáo và đặc tả đầu ra

Một reporting requirement nên có:
- Report ID, tên, mục tiêu và owner.
- User persona, vai trò và quyết định hỗ trợ.
- KPI/metric ID được sử dụng.
- Dimension, hierarchy và filter.
- Grain, drill-down và drill-through.
- Kỳ, time basis, timezone và as-of date.
- Currency, UOM, precision và rounding.
- Layout, biểu đồ, sort, subtotal và total.
- Refresh frequency, SLA, lịch phát hành.
- Export, subscription và notification nếu áp dụng.
- Security scope, masking và retention.
- Error/empty state, warning và data quality indicator.
- Acceptance criteria và người ký.

### 20.1. Drill-down và drill-through

Drill-down chuyển từ tổng hợp sang mức dimension chi tiết hơn, ví dụ năm → quý → tháng hoặc vùng → khách hàng. Drill-through mở bản ghi nguồn hoặc chứng từ được phép. Cần phân biệt hai thao tác và kiểm soát quyền ở cả cấp báo cáo lẫn chứng từ nguồn.

### 20.2. Hiển thị trạng thái dữ liệu

Report nên cho biết last refresh, kỳ dữ liệu, nguồn, currency, đơn vị đo, trạng thái close và cảnh báo dữ liệu chưa đầy đủ. Nếu nguồn lỗi hoặc chưa đồng bộ, hiển thị trạng thái rõ thay vì đưa ra một con số có vẻ chính xác nhưng thiếu dữ liệu.

## 21. Bảo mật và quyền truy cập báo cáo

Báo cáo tập trung có thể làm lộ dữ liệu mà người dùng không được phép xem. Cần áp dụng:
- Role-based access theo chức năng.
- Row-level security theo pháp nhân, đơn vị, customer/vendor portfolio.
- Column-level security cho trường nhạy cảm.
- Masking hoặc aggregation khi không cần định danh cá nhân.
- Kiểm soát export/download và chia sẻ.
- Audit truy cập và thay đổi quyền.
- Tách quyền tạo report, publish, approve và administer.

Không chỉ ẩn cột trên giao diện. Quyền phải được áp dụng ở semantic/data layer hoặc dịch vụ truy vấn để người dùng không thể lấy dữ liệu qua export/API khác.

## 22. Đối soát báo cáo với nguồn nghiệp vụ

Một báo cáo cần chứng minh số liệu có thể tái tạo từ nguồn.

Các lớp kiểm tra:
1. **Source completeness:** đã nhận đủ dữ liệu và kỳ chưa?
2. **Transformation:** mapping, filter và join có đúng không?
3. **Control total:** count, quantity và amount có khớp không?
4. **Record-level:** khóa và đối tượng có khớp không?
5. **Aggregation:** subtotal, total và ratio có tính đúng không?
6. **Temporal:** posting date, event time và as-of date có đúng không?
7. **Currency/UOM:** conversion và rounding có nhất quán không?
8. **Security:** user thấy đúng phạm vi được phép không?

Với báo cáo tài chính, đối chiếu tới GL/trial balance theo account, ledger, currency và posting period. Với inventory, đối chiếu quantity/value theo item, plant, location, lot/status. Với AR/AP, đối chiếu từng open item theo partner, document, due date và open amount.

Nếu báo cáo tổng hợp từ data warehouse, cần lưu reconciliation report, snapshot/version, source watermark và exception. Không chỉnh số trực tiếp trong report để ép khớp; phải sửa ở nguồn hoặc transformation có phê duyệt.

## 23. Kiểm thử công thức và báo cáo

Dùng bộ dữ liệu kiểm thử có kết quả kỳ vọng được Finance/Process Owner xác nhận. Không chỉ kiểm thử một bộ dữ liệu đẹp.

| Nhóm test | Kịch bản | Kết quả mong đợi |
|---|---|---|
| Formula | Giá trị mẫu có thể tính thủ công. | Metric đúng theo công thức đã duyệt. |
| Grain/join | Một invoice có nhiều line và delivery. | Không nhân đôi amount. |
| Ratio | Mẫu số bằng 0. | Trả N/A/Undefined theo quy ước. |
| Null | Thiếu due date hoặc partner. | Đưa vào bucket/exceptions đã định nghĩa. |
| Timezone | Event sát nửa đêm ở hai timezone. | Thuộc đúng ngày theo quy tắc. |
| Backdated posting | Giao dịch post vào kỳ đã phát hành. | Xử lý restatement/version theo policy. |
| Currency | Giao dịch đa tiền tệ. | Dùng đúng rate type/date và reporting currency. |
| UOM | Đơn hàng theo thùng, tồn theo chiếc. | Quy đổi đúng factor có hiệu lực. |
| State | Đơn giao một phần hoặc bị hủy. | Được phân loại theo rule đã duyệt. |
| Duplicate | Một event đến lặp. | Không nhân đôi measure. |
| Security | User pháp nhân A truy vấn B. | Dữ liệu B bị chặn. |
| Refresh | Một nguồn chưa đồng bộ. | Hiển thị watermark/cảnh báo, không giả lập số đầy đủ. |
| Drill-through | User mở chứng từ ngoài quyền. | Access denied theo server-side security. |
| Regression | Metric definition đổi version. | Report dùng version đúng và thay đổi được kiểm soát. |

## 24. UAT và tiêu chí nghiệm thu

Báo cáo chỉ sẵn sàng khi:
- Business Owner ký định nghĩa KPI và formula.
- Data Owner ký source of truth, field mapping và quality rule.
- Data/Integration team chứng minh lineage và refresh.
- Finance xác nhận số liệu tài chính với GL/subledger.
- Người dùng xác nhận filter, drill-down, layout và cách diễn giải.
- Security/IAM xác nhận role, row-level/column-level access.
- Test case đạt, exception được phê duyệt và có owner/deadline.
- SLA, lịch refresh, hỗ trợ và runbook sẵn sàng.
- Version KPI Dictionary và report specification được lưu.

Một số tiêu chí nghiệm thu định lượng có thể gồm 100% KPI trọng yếu có owner/công thức/source; 100% tổng số tài chính trong phạm vi đối chiếu đạt tolerance; không có lỗi critical về quyền hoặc nhân đôi; tất cả ngoại lệ được xử lý hoặc phê duyệt. Ngưỡng cụ thể phải được dự án thống nhất trước UAT.

## 25. Quản trị thay đổi định nghĩa và dữ liệu

KPI không nên thay đổi âm thầm khi đổi cấu hình ERP, mapping, chart of accounts hoặc quy trình.

Mọi thay đổi cần:
1. Change request nêu lý do và chỉ tiêu bị ảnh hưởng.
2. Phân tích tác động tới source, formula, historical comparability và reports.
3. Business Owner/Data Owner review.
4. Cập nhật version, effective date và release note.
5. Kiểm thử dữ liệu chuẩn, kỳ lịch sử và report phụ thuộc.
6. Phê duyệt trước khi publish.
7. Theo dõi và có phương án rollback nếu số liệu sai.

Nếu thay đổi định nghĩa làm số liệu lịch sử không còn so sánh trực tiếp, hiển thị break in series hoặc restate lịch sử theo quyết định đã duyệt. Không nối hai công thức khác nhau vào cùng một đường xu hướng mà không chú thích.

## 26. Ví dụ xuyên suốt: một KPI được định nghĩa và triển khai

Giả sử doanh nghiệp muốn đo OTIF theo dòng giao hàng.

**Bước 1 — Chốt câu hỏi nghiệp vụ:** Trong kỳ, tỷ lệ dòng giao đến khách đúng thời điểm đã duyệt và đủ số lượng là bao nhiêu?

**Bước 2 — Chốt grain:** Một dòng delivery line đủ điều kiện có due date trong kỳ.

**Bước 3 — Chốt nguồn:**
- Delivery line ID, order line và quantity: ERP/WMS theo hợp đồng dữ liệu.
- Latest approved promised timestamp: ERP order schedule và approval history.
- Actual receipt timestamp: POD/TMS hoặc nguồn giao nhận được chỉ định.
- Customer, product, legal entity: master data đã chuẩn hóa.

**Bước 4 — Chốt công thức:**

\[
\text{OTIF \%} =
\frac{\text{Số delivery line vừa đủ lượng vừa đúng hạn}}
{\text{Tổng delivery line đủ điều kiện đến hạn trong kỳ}} \times 100\%
\]

Một dòng đạt khi actual receipt timestamp không muộn hơn latest approved promised timestamp và delivered quantity đạt ordered/confirmed quantity theo tolerance đã duyệt. Nếu đơn giao nhiều chuyến, phải xác định line chỉ đạt khi tổng lượng đã nhận đủ trước mốc hẹn.

**Bước 5 — Chốt ngoại lệ:** Hủy trước khi đến hạn, khách thay đổi lịch, hàng thay thế, thiếu POD, partial delivery và sự kiện đồng bộ muộn được phân loại riêng.

**Bước 6 — Chốt chiều phân tích:** Pháp nhân, khách hàng, vùng, sản phẩm, kho và tháng. Dimension phải dùng khóa chuẩn và thuộc tính có hiệu lực đúng thời điểm.

**Bước 7 — Chốt refresh:** Dashboard điều phối có thể cập nhật gần thời gian thực; báo cáo KPI tháng được khóa sau khi hoàn tất đối soát. Hai report hiển thị timestamp và trạng thái dữ liệu.

**Bước 8 — Kiểm thử:** Tạo một dòng giao đúng hạn đủ lượng, một dòng trễ, một dòng đúng hạn nhưng thiếu lượng, một dòng hủy, một dòng thiếu POD và một dòng giao nhiều chuyến. Finance/Operations ký kết quả mong đợi trước khi chạy UAT.

Kết quả: KPI có định nghĩa, grain, formula, source, dimension, time basis, exception và test rõ ràng. Dashboard chỉ là cách trình bày metric đã được quản trị.

## 27. Checklist đặc tả và nghiệm thu KPI

- [ ] KPI/Metric ID duy nhất, tên và định nghĩa nghiệp vụ rõ.
- [ ] Business purpose, user persona và owner được xác định.
- [ ] Numerator, denominator, population và exclusions được mô tả.
- [ ] Grain và khóa nghiệp vụ duy nhất được xác định.
- [ ] Additive/semi-additive/non-additive được phân loại.
- [ ] Source of truth được xác định ở cấp đối tượng/trường.
- [ ] Source fields, join keys, lineage và mapping có thể truy vết.
- [ ] Dimension, hierarchy và lịch sử thuộc tính được thống nhất.
- [ ] Time basis, timezone, as-of date và cut-off được xác định.
- [ ] Currency, FX rate, UOM và rounding được phê duyệt.
- [ ] State, cancellation, reversal, partial completion và late data có rule.
- [ ] Null, zero, duplicate và unknown/unmapped có cách xử lý.
- [ ] Refresh frequency, watermark, SLA và report version được công bố.
- [ ] Semantic metric dùng chung, không có công thức ẩn theo từng dashboard.
- [ ] Row-level/column-level security và export được kiểm thử.
- [ ] Reconciliation với GL/subledger hoặc nguồn vận hành đạt.
- [ ] Bộ dữ liệu chuẩn và expected results được owner phê duyệt.
- [ ] UAT có chữ ký Business Owner, Data Owner, Finance/Operations và Security theo phạm vi.
- [ ] Thay đổi KPI có version, effective date và impact assessment.
- [ ] Runbook, hỗ trợ và giám sát refresh sẵn sàng.

**Kết luận:** báo cáo ERP đáng tin cậy khi mỗi chỉ tiêu có một định nghĩa nghiệp vụ được phê duyệt, một công thức kiểm thử được, một grain rõ ràng và nguồn dữ liệu có thể truy vết. Cần thống nhất cả dimension, thời gian, currency, UOM, trạng thái, cách tổng hợp và quyền truy cập. KPI Dictionary cùng semantic layer giúp các báo cáo dùng chung một cách hiểu; lineage, đối soát và UAT chứng minh con số được tính đúng từ nguồn. Khi các quy tắc này được quản trị xuyên suốt thiết kế, migration, tích hợp và vận hành, doanh nghiệp có thể so sánh báo cáo giữa phòng ban mà không phải tranh luận lại mỗi lần về ý nghĩa của cùng một chỉ tiêu.
