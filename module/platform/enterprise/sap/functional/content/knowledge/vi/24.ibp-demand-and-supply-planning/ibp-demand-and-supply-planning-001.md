# Phân định SAP IBP và chu kỳ S&OP với MRP hoặc thực thi giao dịch tại SAP S/4HANA

> **Chương:** Kế hoạch cung cầu  
> **Phạm vi:** SAP Functional — cấu hình và kiểm chứng quy trình tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics; đối chiếu dữ liệu chủ, chứng từ và bút toán giữa các phân hệ để tìm sai lệch.

## 1. Kết quả học tập và nguyên tắc phân định

Sau bài này, người học có thể:

1. Phân biệt **S&OP** (quy trình ra quyết định liên phòng ban), **SAP Integrated Business Planning — SAP IBP** (nền tảng lập kế hoạch chuỗi cung ứng), **MRP** trong SAP S/4HANA (tính nhu cầu nguyên vật liệu và đề xuất cung ứng) và **thực thi giao dịch** trên SAP S/4HANA.
2. Chỉ ra đầu vào, độ chi tiết, đầu ra, người chịu trách nhiệm và điểm bàn giao giữa các lớp.
3. Lần theo một quyết định cung cầu được phê duyệt từ kịch bản kế hoạch đến đơn đề xuất, đơn thực thi, biến động tồn kho và bút toán thực tế.
4. Chẩn đoán các trường hợp số liệu IBP khác S/4HANA mà không vội kết luận hệ thống nào sai.

**Nguyên tắc cốt lõi:** Câu hỏi “*Nên cân bằng nhu cầu, năng lực, tồn kho và mục tiêu tài chính thế nào?*” thuộc quyết định S&OP, thường được hỗ trợ bởi SAP IBP. Câu hỏi “*Đối với vật tư cụ thể, ở nhà máy cụ thể, cần mua hoặc sản xuất bao nhiêu và vào ngày nào?*” thường thuộc MRP/hoạch định tác nghiệp. Câu hỏi “*Đơn nào đã được phát hành, hàng nào đã chuyển, doanh thu/chi phí nào đã hạch toán?*” thuộc chứng từ và giao dịch thực tế trong S/4HANA.

Ba lớp này **liên kết nhưng không đồng nhất**. Đặc biệt, MRP là một hoạt động *lập kế hoạch* nằm trong S/4HANA; chạy MRP không tự động có nghĩa là đã mua hàng, nhập kho hay ghi nhận chi phí thực tế.

## 2. Bốn khái niệm cần gọi đúng tên

### 2.1. S&OP là chu kỳ quản trị và phê duyệt

**Sales and Operations Planning (S&OP)** là quy trình định kỳ để kinh doanh, marketing, cung ứng, sản xuất, tài chính và lãnh đạo thống nhất một phương án cân bằng cầu–cung. Các bên so sánh dự báo, chương trình khuyến mại, năng lực, nguyên vật liệu, tồn kho, chi phí và mức phục vụ; sau đó chốt các giả định và quyết định xử lý chênh lệch.

Một chu kỳ S&OP thường diễn ra **hằng tháng**, có thể cập nhật ngoại lệ theo tuần hoặc khi xảy ra biến động lớn. Tầm nhìn có thể trải nhiều tháng, nhưng không có một độ dài bắt buộc áp dụng cho mọi doanh nghiệp. S&OP tạo ra **quyết định kinh doanh đã thống nhất**: kịch bản được duyệt, mục tiêu tồn kho, phân bổ năng lực, ưu tiên khách hàng/sản phẩm và các hành động cần làm. Bản thân cuộc họp S&OP không phải một giao dịch mua hàng hay xuất kho.

### 2.2. SAP IBP là nền tảng hỗ trợ lập kế hoạch chuỗi cung ứng

**SAP Integrated Business Planning (SAP IBP)** là giải pháp đám mây hỗ trợ các năng lực như dự báo nhu cầu, kế hoạch cung ứng, S&OP, tối ưu tồn kho, giám sát ngoại lệ, phân tích và mô phỏng tình huống. Doanh nghiệp sử dụng những khả năng nào phụ thuộc vào phạm vi triển khai, giấy phép, mô hình dữ liệu và cấu hình.

Hai kiểu lập kế hoạch cần phân biệt:

- **Time-series-based planning:** hoạch định trên các kỳ thời gian (ngày/tuần/tháng tùy mô hình) với các chỉ tiêu như nhu cầu dự báo, cung dự kiến, tồn kho mục tiêu, năng lực và chỉ số tài chính; phù hợp nhiều hoạt động S&OP và lập kế hoạch tổng hợp.
- **Order-based planning (OBP):** làm việc với các phần tử cầu/cung và ràng buộc ở mức đơn, ngày và địa điểm chi tiết hơn; có thể tạo đề xuất đơn và trao đổi dữ liệu với hệ thống thực thi khi tích hợp được cấu hình.

Do đó, không được phát biểu rằng **“IBP chỉ lập kế hoạch tổng hợp, không bao giờ xử lý đơn”**. IBP có khả năng hoạch định theo đơn; đồng thời không phải mọi triển khai IBP đều dùng OBP.

Kết quả mô phỏng trên IBP như “tăng sản xuất tuần 1 thêm 1.000 sản phẩm” vẫn là **kế hoạch/kịch bản** cho đến khi qua bước phê duyệt và bàn giao phù hợp. Việc có phát sinh đơn đề xuất ở S/4HANA hay không phụ thuộc luồng tích hợp thực tế.

### 2.3. MRP trong SAP S/4HANA là hoạch định nhu cầu vật tư

**Material Requirements Planning (MRP)** đối chiếu nhu cầu (ví dụ sales order, planned independent requirements — **PIR**, nhu cầu phụ thuộc từ BOM, reservation) với tồn khả dụng và các khoản nhận dự kiến. Hệ thống xét thời điểm, lô đặt hàng, thời gian cung ứng và các tham số vật tư để xác định thiếu hụt.

Tùy tình huống và cấu hình, MRP có thể tạo **planned order** (lệnh kế hoạch), **purchase requisition — PR** (yêu cầu mua hàng) hoặc các đề xuất cung ứng khác. Một planned order có thể được chuyển thành production order; một PR có thể được chuyển thành purchase order — PO. **Planned order/PR chưa có nghĩa là vật tư đã được sản xuất hay đã nhập kho.**

Trong S/4HANA, **MRP Live** có thể chạy qua giao dịch **MD01N** ở môi trường hỗ trợ; tính khả dụng và cơ chế xử lý chi tiết phụ thuộc phiên bản/triển khai. MRP giúp bảo đảm nhu cầu vật tư đúng lượng và đúng hạn; kiểm tra năng lực chi tiết, lập lịch nâng cao và xử lý ràng buộc phức tạp có thể cần cơ chế hoạch định bổ sung như PP/DS hoặc các công cụ khác, tùy kiến trúc.

### 2.4. SAP S/4HANA thực thi và ghi nhận sự kiện nghiệp vụ

SAP S/4HANA là hệ thống vận hành các quy trình và chứng từ cụ thể, chẳng hạn:

- **SD:** đơn bán hàng, giao hàng, lập hóa đơn.
- **MM/Purchasing:** yêu cầu mua, đơn mua, nhận hàng từ nhà cung cấp.
- **PP:** lệnh sản xuất, xác nhận sản lượng/giờ công, xuất nguyên liệu, nhập thành phẩm.
- **Inventory Management/EWM:** chuyển động kho, trạng thái tồn, vận hành kho.
- **FI/CO:** bút toán kế toán và tập hợp/phân tích chi phí phát sinh theo các giao dịch liên quan.

Ví dụ, khi nhận thành phẩm từ production order, giao dịch nhập kho cập nhật tồn và có thể tạo chứng từ vật tư cùng chứng từ kế toán theo quy tắc định giá và cấu hình. **Một ô “Projected Inventory” trên IBP không phải tồn kho đã ghi sổ và không tự tạo bút toán FI.**

## 3. Bảng đối chiếu theo quyết định và bằng chứng

| Tiêu chí | S&OP (quy trình) | SAP IBP (công cụ lập kế hoạch) | MRP trong S/4HANA | Thực thi S/4HANA |
|---|---|---|---|---|
| Câu hỏi chính | Phương án cân bằng cung–cầu nào được duyệt? | Với dữ liệu/giả định đã cho, kịch bản nào phù hợp mục tiêu? | Vật tư nào thiếu, số lượng và ngày cần nhận là bao nhiêu? | Chứng từ nào đã được tạo/phát hành/ghi nhận? |
| Góc nhìn | Liên phòng ban, sản phẩm/thị trường/năng lực/tài chính | Mạng lưới sản phẩm–địa điểm–thời gian; có thể chi tiết theo đơn | Vật tư–plant/MRP area–ngày và phần tử cung/cầu | Đơn, dòng chứng từ, lô, kho, đối tượng chi phí |
| Nhịp xử lý thường gặp | Chu kỳ quản trị tháng; xử lý ngoại lệ khi cần | Theo kỳ, lần chạy kế hoạch hoặc sự kiện tùy thiết kế | Lặp theo lịch vận hành hoặc khi có thay đổi | Liên tục theo sự kiện nghiệp vụ |
| Đầu vào tiêu biểu | Mục tiêu dịch vụ, dự báo, năng lực, ngân sách | Dữ liệu chủ, dự báo, tồn, đơn và ràng buộc đã đồng bộ | Material master, BOM, PIR/sales order, tồn, receipt | Đơn đã duyệt, hàng thực nhận/xuất, xác nhận sản xuất |
| Đầu ra | Kịch bản và quyết định được phê duyệt | Key figure, cảnh báo, phương án cung/cầu; có thể có order proposal | Planned order, PR, đề xuất điều độ/cung ứng | PO, production order, delivery, material document, accounting document… |
| Mức “sự thật” | Cam kết điều hành/giả định được chốt | Mô hình và phiên bản kế hoạch | Đề xuất tác nghiệp có thể điều chỉnh | Trạng thái chứng từ và số liệu thực tế ghi nhận |
| Người chịu trách nhiệm | Lãnh đạo và chủ quy trình S&OP | Demand/supply planner, model owner | MRP controller, planner, buyer | Buyer, sản xuất, kho, bán hàng, kế toán |
| Rủi ro khi nhầm | Tưởng dự báo đã được duyệt | Tưởng kịch bản đã tạo đơn thật | Tưởng PR là PO hoặc planned order là sản xuất xong | Đọc số thực tế như thể còn là kế hoạch |

**Ghi nhớ:** S&OP là *cách tổ chức ra quyết định*; IBP là *nền tảng hỗ trợ quyết định và lập kế hoạch*; MRP là *logic tính toán nhu cầu và đề xuất vật tư*; S/4HANA còn là *hệ thống thực thi và ghi nhận*. Chúng không phải bốn tên gọi khác nhau của cùng một chức năng.

## 4. Một luồng nghiệp vụ xuyên hệ thống

~~~mermaid
flowchart TD
    A["S/4HANA và nguồn khác<br/>Dữ liệu chủ, tồn, đơn, năng lực, lịch sử"] --> B["SAP IBP<br/>Dự báo, cân bằng cung–cầu, mô phỏng"]
    B --> C["Chu kỳ S&OP<br/>Đối chiếu và phê duyệt kịch bản"]
    C --> D["Bàn giao kế hoạch được duyệt<br/>Theo giao diện và quy tắc của dự án"]
    D --> E["MRP / hoạch định tác nghiệp S/4HANA<br/>Chi tiết vật tư, ngày, số lượng"]
    E --> F["PR / planned order<br/>Đề xuất cung ứng"]
    F --> G["PO / production order<br/>Thực thi đã được tạo/phát hành"]
    G --> H["Goods movement / delivery / billing<br/>Chứng từ thực tế, FI/CO liên quan"]
    H --> I["Actuals và ngoại lệ<br/>Đối chiếu, cập nhật kỳ kế hoạch sau"]
    I --> A
~~~

Sơ đồ minh họa **một mẫu triển khai**, không phải lệnh bắt buộc trong mọi hệ thống. Cần thiết kế rõ ai phê duyệt, phiên bản nào được xuất, trường dữ liệu nào được gửi, tần suất đồng bộ và bên nào chịu trách nhiệm tạo đề xuất.

Có hai nhánh bàn giao đáng chú ý:

1. **Kế hoạch dạng chuỗi thời gian:** một mức cầu/cung đã thống nhất có thể được chuyển thành chỉ tiêu kế hoạch, ví dụ PIR trong S/4HANA, nếu có giao diện và quy tắc chuyển đổi tương ứng. MRP sau đó phân rã yêu cầu qua BOM và tính nhu cầu vật tư theo cấu hình.
2. **Kế hoạch theo đơn:** khi dùng IBP order-based planning cùng luồng tích hợp hỗ trợ, đề xuất như planned order, purchase requisition hoặc stock transfer requisition có thể được đưa về S/4HANA. Cần kiểm tra đối tượng hỗ trợ theo phiên bản và cách xử lý phần tử đã được firm/fixed; tránh để MRP tạo trùng hoặc ghi đè không chủ ý.

Không được mặc định cả hai nhánh đều hoạt động hoặc cho phép **hai hệ thống đồng thời sở hữu cùng một tập đề xuất**. Quyền sở hữu kế hoạch chi tiết và quy tắc xử lý khi đồng bộ lại phải được thiết kế rõ.

## 5. Chu kỳ S&OP vận hành thế nào và IBP tham gia ở đâu?

Tên cuộc họp có thể khác nhau giữa doanh nghiệp. Một chu trình tham chiếu gồm:

| Giai đoạn | Câu hỏi quyết định | Dữ liệu/hoạt động IBP có thể hỗ trợ | Đầu ra để bàn giao |
|---|---|---|---|
| Product/portfolio review | Sản phẩm mới, ngừng bán, chiến dịch nào đổi nhu cầu? | Giả định vòng đời sản phẩm, sự kiện, phân đoạn | Danh mục và giả định đã thống nhất |
| Demand review | Nhu cầu cơ sở và chương trình kinh doanh có đáng tin? | Forecast, lịch sử bán, demand sensing, so sánh forecast với actual | Một bản cầu được xét duyệt |
| Supply & inventory review | Có đáp ứng được cầu theo năng lực, vật tư, tồn không? | Heuristic/optimizer, ràng buộc cung, projected inventory, alerts | Chênh lệch cung–cầu và các kịch bản |
| Reconciliation / pre-S&OP | Nên ưu tiên lợi nhuận, dịch vụ, tồn hay chi phí nào? | So sánh kịch bản và KPI, tính tác động theo giả định | Khuyến nghị kèm đánh đổi và ngoại lệ |
| Executive S&OP | Kịch bản nào được lãnh đạo chấp thuận? | Bản kế hoạch nhất quán, báo cáo và các quyết định mở | Phiên bản approved, owner, thời hạn triển khai |

Một cuộc họp S&OP có thể phê duyệt tăng ca, mua ngoài, chuyển tồn giữa kho hoặc chấp nhận thiếu hàng một nhóm khách hàng. **IBP cung cấp khả năng nhìn thấy hệ quả; con người hoặc cơ chế phê duyệt đã thiết kế chịu trách nhiệm quyết định.** Sau duyệt, đội vận hành mới chuyển thành kế hoạch tác nghiệp, đơn và hành động cụ thể.

Khi triển khai cần đặt tên và kiểm soát ít nhất ba loại số liệu: **baseline/forecast**, **scenario/proposal** và **approved plan**; đồng thời quy định rõ actual lấy từ hệ thống nào và tại mốc thời gian nào. Nếu một phòng ban sửa phiên bản giả định sau lúc phê duyệt, việc đối chiếu với kế hoạch cũ có thể mất ý nghĩa.

## 6. Ca tính toán: nhu cầu tăng đột biến có cần mở lệnh sản xuất ngay?

### 6.1. Dữ kiện giả lập

Nhà máy **P100** sản xuất thành phẩm **FG-X**. Phòng kinh doanh báo chương trình khuyến mại ở tuần 2–3. Đơn vị trong bảng là **nghìn sản phẩm**:

| Chỉ tiêu | Tuần 1 | Tuần 2 | Tuần 3 | Tuần 4 |
|---|---:|---:|---:|---:|
| Dự báo nhu cầu đã đề xuất | 8 | 16 | 14 | 10 |
| Năng lực sản xuất tối đa/tuần | 12 | 12 | 12 | 12 |
| Sản lượng theo phương án gốc | 10 | 12 | 12 | 12 |

Giả định bổ sung: tồn đầu tuần 1 bằng **5 nghìn**, tồn cuối mỗi tuần cần **ít nhất 2 nghìn**, không có nguồn nhận khác và nguyên liệu đủ cho hai phương án. Để tập trung vào phân định hệ thống, giả sử sản phẩm làm trong tuần có thể đáp ứng nhu cầu của chính tuần đó; thực tế phải kiểm tra ngày hoàn thành và lịch giao. Đây là ví dụ tổng hợp, chưa có BOM hoặc đơn hàng thật.

Phương trình tồn dự kiến:

**Tồn cuối tuần = Tồn đầu tuần + Sản lượng hoàn thành trong tuần − Nhu cầu tuần.**

### 6.2. So sánh hai kịch bản trong IBP

| Diễn giải (nghìn sản phẩm) | Tuần 1 | Tuần 2 | Tuần 3 | Tuần 4 |
|---|---:|---:|---:|---:|
| Nhu cầu | 8 | 16 | 14 | 10 |
| Kịch bản A — sản xuất | 10 | 12 | 12 | 12 |
| A — tồn cuối tuần | **7** | **3** | **1** | **3** |
| Kịch bản B — sản xuất | 11 | 12 | 12 | 12 |
| B — tồn cuối tuần | **8** | **4** | **2** | **4** |
| Tồn tối thiểu | 2 | 2 | 2 | 2 |

Kiểm tra số học:

- Kịch bản A: tuần 1 là 5 + 10 − 8 = **7**; tuần 2 là 7 + 12 − 16 = **3**; tuần 3 là 3 + 12 − 14 = **1**, **thấp hơn mức tối thiểu 1 nghìn**.
- Kịch bản B: chuyển thêm **1 nghìn** sản phẩm vào sản xuất tuần 1, vẫn thấp hơn năng lực 12 nghìn/tuần; tồn cuối các tuần lần lượt là **8, 4, 2, 4**, đạt mức tối thiểu.
- Tổng cầu bốn tuần = **48 nghìn**; tổng sản xuất A = **46 nghìn**, B = **47 nghìn**. Tồn cuối tuần 4 lần lượt là 5 + 46 − 48 = **3 nghìn** và 5 + 47 − 48 = **4 nghìn**.

**Quyết định thuộc S&OP:** Có chấp nhận tăng sản xuất tuần 1 lên 11 nghìn để giữ tồn an toàn trước chiến dịch không? Có đủ chi phí, không gian kho, nhân lực và nguyên liệu không? Kịch bản B khả thi theo **ràng buộc đơn giản đang xét**, chưa chứng minh khả thi tại từng ca máy hoặc từng ngày.

**Vai trò IBP:** mô phỏng A/B, cảnh báo tuần 3 thủng ngưỡng tồn, thể hiện chênh lệch dịch vụ và tồn kho; ghi nhận phiên bản được chọn theo quy trình.

**Vai trò MRP trong S/4HANA sau bàn giao:** nhận đúng nhu cầu/kế hoạch đã phát hành theo thiết kế tích hợp; xem xét FG-X tại P100 và nguyên liệu theo BOM, số lượng lô, ngày cung ứng, stock/receipts đang có. Nếu cần, MRP đề xuất planned orders và PR. Kết quả có thể khác mức 11 nghìn của kế hoạch tuần do lot size, lead time, ngày làm việc, dữ liệu mới hoặc nhu cầu đã firm.

**Vai trò thực thi S/4HANA:** người có thẩm quyền chuyển/phát hành production order hoặc PO, xác nhận công đoạn, xuất nguyên liệu, nhập thành phẩm và giao hàng. Chỉ các giao dịch đã được ghi nhận mới cập nhật chứng từ và số liệu actual tương ứng.

Điểm dễ nhầm: thấy “Sản lượng B = 11” trong bản IBP không đồng nghĩa **đã tạo production order 11.000**, càng không đồng nghĩa **đã nhập kho 11.000**. Nếu số 11.000 không xuất hiện trong tác nghiệp, cần kiểm tra phiên bản được duyệt và luồng bàn giao trước khi kiểm tra lỗi MRP.

### 6.3. Nếu nguyên liệu không đủ thì sao?

Giả sử BOM cho FG-X cần hai đơn vị nguyên liệu RM-A trên một thành phẩm, trong khi nguyên liệu cho tuần 1 không đủ để sản xuất thêm 1.000 FG-X. Khi phân rã nhu cầu, riêng phần tăng thêm đòi hỏi **2.000 RM-A**. MRP có thể phát hiện thiếu, tính ngày cần và đề xuất mua/sản xuất RM-A; **không có nghĩa nhà cung cấp sẽ giao kịp**. Supply planner phải đưa thông tin thời gian giao và hạn chế mua vào xem lại phương án S&OP, hoặc chọn nguồn thay thế phù hợp. Trường hợp này minh họa vòng phản hồi từ hoạch định tác nghiệp về kế hoạch cấp cao.

## 7. Dữ liệu nào cần khớp khi nối SAP IBP và SAP S/4HANA?

Trong triển khai phổ biến, S/4HANA cung cấp một phần dữ liệu chủ/giao dịch để IBP lập kế hoạch, rồi nhận lại kết quả đã được chấp thuận. Tùy mô hình có thể có nguồn khác; **không mặc định mọi dữ liệu chủ luôn có một nguồn duy nhất**.

| Nhóm dữ liệu | Ví dụ thực tế | Câu hỏi kiểm chứng |
|---|---|---|
| Định danh và tổ chức | Product/material, plant, location, supplier, customer, MRP area | FG-X/P100 trong hai hệ thống có cùng mã ánh xạ và phạm vi tồn không? |
| Đơn vị và lịch | EA, BOX, KG, tỷ lệ quy đổi; calendar, múi giờ, ngày làm việc | 11.000 EA có bị chuyển thành 11.000 BOX? Nhu cầu tuần được chốt vào ngày nào? |
| Nhu cầu | Forecast, PIR, sales order, khuyến mại, nhu cầu phụ thuộc | Forecast đã xuất thành PIR có tiếp tục được cộng với cùng nhu cầu đơn bán? |
| Cung và tồn | Stock, blocked/quality stock, purchase order, production order, planned receipt | Hai bên có cùng quy tắc nhận diện tồn khả dụng, hàng đi đường và nguồn nhận đã firm không? |
| Tham số cung ứng | BOM, nguồn cung, lead time, lot size, năng lực, lịch máy | IBP giả định năng lực 12.000/tuần nhưng S/4HANA có ngày bảo trì hoặc giới hạn lô khác không? |
| Phiên bản và thời gian | Baseline, approved, simulation, lần cập nhật, thời điểm trích xuất | Người vận hành đang so approved plan với actual ở cùng cut-off hay hai mốc khác nhau? |
| Đối tượng đầu ra | PIR, planned order, PR, stock transfer requisition, PO | Giao diện dự án có thực sự tạo đối tượng này hay chỉ chuyển key figure để tham khảo? |

Các công cụ tích hợp có thể khác nhau cho **time-series-based planning** và **order-based planning**; SAP cung cấp các lựa chọn tích hợp như Cloud Integration for data services, SAP Cloud Integration, OpenAPI/SDI và integration add-on tùy trường hợp. Không được suy ra từ tên SAP IBP rằng tích hợp hai chiều đã kích hoạt. Cần xem thiết kế luồng, đối tượng đích, lịch đồng bộ, mapping và nhật ký lỗi của **môi trường cụ thể**.

### Điểm kiểm soát bắt buộc ở ranh giới hệ thống

1. **Nguồn cầu duy nhất cho từng mục đích:** thống nhất forecast/PIR/sales order nào được tiêu thụ (consumption) hoặc loại trừ để tránh cộng đôi.
2. **Quyền sở hữu đề xuất:** xác định phần tử nào IBP tạo, MRP được tạo lại, phần tử nào đã firm/fixed và quy tắc xử lý khi chạy lại.
3. **Vùng thời gian đóng băng:** thống nhất frozen horizon, thời điểm khóa đơn và mức độ được phép sửa kế hoạch ngắn hạn.
4. **Đồng nhất thời điểm đối chiếu:** ghi rõ mốc tải dữ liệu, múi giờ, phiên bản, kỳ ngày/tuần/tháng và thời điểm giao hàng hoàn thành.
5. **Khớp đơn vị và master data:** kiểm tra quy đổi, plant/location, trạng thái vật tư, lead time và lịch làm việc trước khi kết luận thuật toán sai.
6. **Theo dõi kết quả giao diện:** ghi số đối tượng gửi, nhận, từ chối, xử lý trùng và sửa lỗi. Bản kế hoạch “đã phát hành” trên IBP chưa chứng minh phía S/4HANA đã nhận thành công.

## 8. Phân biệt kế hoạch với chứng từ tài chính và kiểm soát chi phí

Một quyết định tăng sản xuất có thể được nhìn dưới ba góc:

| Mốc | Nghiệp vụ/chứng cứ | Tác động cần hiểu |
|---|---|---|
| IBP/S&OP | Chọn kịch bản B tăng kế hoạch tuần 1 thêm 1.000 FG-X | Có thể làm thay đổi KPI tồn mục tiêu, dịch vụ, doanh thu/chi phí dự kiến; **chưa phải chi phí actual** |
| S/4HANA hoạch định | MRP đề xuất vật tư; tạo planned order hoặc PR | Có phần tử kế hoạch và đề xuất đặt hàng/sản xuất; chưa suy ra đã nhận hàng hay phát sinh bút toán ghi sổ |
| S/4HANA thực thi | PO/production order được xử lý, xuất/nhập kho, giao hàng, hóa đơn | Trạng thái chứng từ, tồn thực tế và các bút toán FI/CO liên quan phát sinh theo nghiệp vụ và cấu hình |

Ví dụ đối chiếu chi phí: S&OP giả định tăng sản xuất gây chi phí lưu kho; kế toán không được ghi ngay chi phí thực tế chỉ vì con số dự báo tăng. Khi sản xuất và nhập kho diễn ra, nghiệp vụ xuất nguyên vật liệu, nhập thành phẩm, tính giá/định giá và kết chuyển chênh lệch theo cấu hình mới tạo dữ liệu để đối chiếu kế hoạch với thực tế. Cách định giá chuẩn hoặc bình quân di động, loại tài khoản và thời điểm ghi nhận có thể khác nhau; phải xem cấu hình kế toán của hệ thống.

## 9. Chẩn đoán sai lệch giữa IBP và S/4HANA

**Tình huống:** IBP hiển thị tồn dự kiến tuần 3 của FG-X tại P100 là 2.000, trong khi danh sách stock/requirements trên S/4HANA dự báo thiếu. Một quy trình điều tra có thể dùng:

1. **Xác nhận so cùng đối tượng:** product/material, plant, MRP area, loại tồn, đơn vị, tuần/ngày và múi giờ. Nếu IBP ở cấp plant còn MRP ở storage-location MRP area, kết quả có thể khác dù cùng mã vật tư.
2. **Đối chiếu cut-off và phiên bản:** IBP là scenario B hay approved version? Dữ liệu đơn mới trong S/4HANA có được đồng bộ sau lần chạy IBP không?
3. **Tách nhu cầu:** so forecast, sales order, PIR, dependent requirements và consumption rule. Kiểm tra trường hợp nhân đôi nhu cầu khuyến mại.
4. **Tách cung:** so opening stock, stock bị chặn/quality, goods receipt đã ghi, PO xác nhận, production order và planned receipts. Không cộng vừa planned order vừa production order phát sinh sau chuyển đổi như hai nguồn nhận độc lập.
5. **Kiểm tra quy tắc khả thi:** lot size, BOM, routing, lead time, lịch máy, năng lực, thời gian vận chuyển, safety stock và freeze horizon.
6. **Kiểm tra bàn giao:** job/interface log, số lượng bản ghi thành công/lỗi, mapping ngày và đối tượng, lỗi trùng hoặc cập nhật chưa hoàn tất.
7. **Tái lập chênh lệch bằng số:** lập bảng “opening + receipts − requirements = projected closing” theo cùng ngày/đơn vị, tìm **phần tử đầu tiên** làm hai kết quả khác nhau.
8. **Xác định owner xử lý:** sửa master data, điều chỉnh nguồn cầu, chạy lại tích hợp, xem lại kịch bản S&OP hay xử lý đơn thực thi; ghi lại quyết định và bằng chứng.

Không nên chữa một chênh lệch thời điểm bằng cách tăng tay safety stock ở cả hai hệ thống: thao tác đó có thể che lỗi mapping và đẩy tồn dư thừa sang kỳ sau.

### Những phát biểu sai thường gặp

- **“IBP đã duyệt thì kho phải có hàng.”** Sai: duyệt kế hoạch không thay thế sản xuất, mua, vận chuyển và ghi nhận hàng thực tế.
- **“MRP chỉ có trong IBP.”** Sai: SAP S/4HANA có chức năng MRP riêng; SAP IBP có các thuật toán lập kế hoạch cung ứng của mình.
- **“Chạy MRP là phát hành PO.”** Sai: PR và planned order là phần tử đề xuất; bước chuyển đổi/phê duyệt/phát hành có cơ chế riêng.
- **“SAP IBP không thể tạo đề xuất theo đơn.”** Sai: IBP order-based planning hỗ trợ trường hợp này khi triển khai phù hợp.
- **“Cứ số IBP khác MD04 là lỗi phần mềm.”** Sai: có thể khác do granularities, thời điểm, scope tồn, tham số hoặc phiên bản.
- **“Chỉ cần khớp số cuối tháng.”** Chưa đủ: lệch ngày nhận hàng có thể gây thiếu hàng giữa tháng dù số dư cuối tháng bằng nhau.

## 10. Bài thực hành tự kiểm tra

### Bài A — Chọn đúng lớp chịu trách nhiệm

Với mỗi tình huống, xác định **quy trình/công cụ chính** và **đầu ra có thể kiểm chứng**:

| Tình huống | Tự trả lời |
|---|---|
| 1. Kinh doanh muốn tăng forecast 20% và tài chính yêu cầu đánh giá tồn, lợi nhuận trước khi duyệt. | … |
| 2. Planner so ba kịch bản cung cầu, tìm tuần vượt năng lực và xem cảnh báo tồn. | … |
| 3. Nhà máy phát hiện thiếu RM-A theo BOM, cần biết ngày đặt và lượng đề xuất. | … |
| 4. Buyer chuyển PR đã được duyệt thành PO gửi nhà cung cấp. | … |
| 5. Kho ghi nhận thực nhận 900 FG-X từ một production order. | … |
| 6. Controller đối chiếu chênh lệch giữa chi phí dự kiến và chi phí sản xuất đã hạch toán. | … |

### Bài B — Kiểm tra lập luận

Với dữ kiện ở mục 6, hãy tự tính tồn cuối tuần 3 của A/B. Sau đó trả lời:

1. Kịch bản nào đáp ứng mức tồn cuối tuần tối thiểu **2.000 FG-X**?
2. Vì sao “IBP B đạt 2.000 cuối tuần 3” **không chứng minh** sẽ giao đủ vào từng ngày của tuần đó?
3. Nếu cần thêm 1.000 FG-X, theo BOM giả lập 2 RM-A/FG-X thì yêu cầu bổ sung nguyên liệu là bao nhiêu?
4. Nếu planned order 11.000 FG-X được tạo nhưng production order mới xác nhận hoàn thành 9.000, số nào phải dùng làm actual đã sản xuất?

<details>
<summary><strong>Đáp án và giải thích để tự đối chiếu</strong></summary>

**Bài A**

1. **S&OP**, với dữ liệu/kịch bản có thể được đánh giá trên **IBP**; đầu ra là phương án/giả định được duyệt, không phải PO.
2. **SAP IBP** ở vai trò phân tích và mô phỏng; đầu ra là kịch bản, cảnh báo và KPI tương ứng.
3. **MRP/hoạch định tác nghiệp S/4HANA**; đầu ra có thể là planned order, PR cùng lượng/ngày đề xuất.
4. **S/4HANA MM Purchasing**; đầu ra là PO có trạng thái và quy trình phê duyệt/phát hành tương ứng.
5. **S/4HANA Inventory Management/PP** (có thể kết hợp EWM); bằng chứng là goods receipt và các chứng từ liên quan.
6. **S/4HANA FI/CO** kết hợp dữ liệu kế hoạch từ IBP/S&OP; phải xác định cơ sở so sánh và kỳ kế toán.

**Bài B**

1. Tồn cuối tuần 3 của A = **1.000**, B = **2.000**; chỉ B đạt mức tối thiểu ở cả bốn tuần trong giả định đã cho.
2. Mô hình tuần không cho biết chính xác thời điểm hoàn tất sản xuất, nhịp bán và lịch giao trong tuần; cần kiểm tra kế hoạch ngày/đơn thực tế.
3. Bổ sung **2.000 RM-A**.
4. Dùng dữ liệu xác nhận/goods receipt phù hợp mục đích báo cáo, không dùng số 11.000 của planned order làm actual. Cần phân biệt **xác nhận sản xuất 9.000** với **số đã nhập kho** nếu hai sự kiện chưa cùng thời điểm.

</details>

## 11. Checklist triển khai cho SAP Functional

Khi kiểm thử một luồng IBP → S/4HANA, nhóm chức năng nên lưu bằng chứng theo chuỗi:

1. **Đầu vào:** mã product–location, UoM, BOM/lead time, forecast và actual stock được chụp tại một cut-off xác định.
2. **Kế hoạch:** số IBP của kịch bản được duyệt, kỳ thời gian, thuật toán/giả định năng lực và người phê duyệt.
3. **Bàn giao:** loại đối tượng truyền, mapping, thời điểm job/interface, nhật ký thành công/lỗi.
4. **MRP:** đầu vào/đầu ra S/4HANA, phần tử được tạo hoặc thay đổi, lý do sai khác (lot size, ngày, stock, demand).
5. **Thực thi:** liên kết PR → PO hoặc planned order → production order, giao nhận và chứng từ xuất/nhập.
6. **Kiểm soát tài chính:** bút toán, đối tượng chi phí và kỳ ghi nhận của actual; nguyên tắc so với KPI/kịch bản ngân sách.
7. **Kết luận:** sai lệch do dữ liệu, tích hợp, cấu hình, thời điểm hay quyết định nghiệp vụ; owner và hành động đóng lỗi.

Điểm nghiệm thu là **truy vết được từ giả định đến chứng từ và giải thích được mọi chênh lệch trọng yếu**, thay vì yêu cầu số liệu ở mọi lớp luôn giống hệt nhau.

## 12. Tài liệu SAP tham khảo

- [SAP IBP — trang tài liệu sản phẩm và phạm vi năng lực](https://help.sap.com/docs/r/product/SAP_INTEGRATED_BUSINESS_PLANNING/latest/en-US): bao gồm S&OP, demand, supply, inventory, mô phỏng và phân tích.
- [SAP IBP — Process Management](https://help.sap.com/docs/SAP_INTEGRATED_BUSINESS_PLANNING/feae3cea3cc549aaa9d9de7d363a83e6/6f0cd25414239221e10000000a44176d.html): ví dụ chu kỳ monthly S&OP, các giai đoạn demand/supply review và executive meeting.
- [SAP IBP — End-to-End Data Integration and Extensibility](https://help.sap.com/docs/SAP_INTEGRATED_BUSINESS_PLANNING/feae3cea3cc549aaa9d9de7d363a83e6/f854e1ed77ae4060bfa43e031757cec5.html): phân biệt hướng tích hợp cho time-series và order-based planning.
- [SAP S/4HANA — Net Requirements Calculation for MRP](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/fe39e10a9a864a8f8dc9537704f0fa13/46abce5314894208e10000000a174cb4.html): nguồn nhu cầu, tồn và nguồn nhận dự kiến trong tính toán thiếu hụt.
- [SAP S/4HANA — Determining the Procurement Proposal](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/fe39e10a9a864a8f8dc9537704f0fa13/7cbbb853dcfcb44ce10000000a174cb4.html): phân biệt planned order, purchase requisition và bước chuyển đổi.
- [SAP S/4HANA Supply Chain Integration Add-On for SAP IBP](https://help.sap.com/docs/SAP_S_4HANA_SUPPLYCHAIN_INTEGRATION_ADDON_FOR_SAP_INTEGRATED_BUSINESS_PLANNING/ce74cb613bb44bc1925126c84b191ad9/b9517b4a6d294e158e369b0045d8b0d6.html): phạm vi dữ liệu và đối tượng tích hợp theo triển khai.
- [SAP S/4HANA — Quantity and Value Flow in Make-to-Stock Production](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/e2c7d8530439414de10000000a174cb4.html): quan hệ giữa sản xuất, nhập kho và hạch toán.

**Lưu ý khi áp dụng:** Tên ứng dụng, đối tượng tích hợp và phạm vi tính năng có thể thay đổi theo bản phát hành SAP IBP/S/4HANA, edition và cấu hình của doanh nghiệp. Luôn đối chiếu tài liệu đúng phiên bản đang triển khai trước khi thiết kế giao diện hoặc viết kịch bản kiểm thử.
