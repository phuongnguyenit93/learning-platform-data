# Đối chiếu kế hoạch công bố với nhu cầu hoặc đề xuất cung ứng nhận tại S/4HANA theo mô hình thời gian hoặc đơn hàng

## 1. Mục tiêu và bối cảnh nghiệp vụ

Trong **SAP Integrated Business Planning for Supply Chain (SAP IBP)**, người lập kế hoạch cân đối nhu cầu, tồn kho, năng lực sản xuất và nguồn cung. Khi phương án được phê duyệt và **công bố (publish/transfer)** về **SAP S/4HANA**, bộ phận vận hành sử dụng dữ liệu để chạy MRP, chuẩn bị mua hàng, sản xuất và điều chuyển. Một kế hoạch hiển thị đúng trên IBP chưa có nghĩa là dữ liệu đã được tạo thành công, đúng số lượng và thời điểm trong S/4HANA.

Đây là nhiệm vụ của tư vấn **SAP Functional** trong chủ đề **Kế hoạch cung cầu**: cấu hình và kiểm chứng quy trình nghiệp vụ xuyên các phân hệ PP, MM, SD, logistics; kiểm tra dữ liệu chủ, nhu cầu vật tư, đề xuất cung ứng và chứng từ liên quan; xác định sai lệch trước khi kế hoạch không phù hợp dẫn đến mua hàng, sản xuất hoặc chi phí ngoài dự kiến. Đối chiếu cần trả lời ba câu hỏi:

1. **IBP đã dự định gửi gì?** Kế hoạch/phiên bản nào, sản phẩm/địa điểm nào, kỳ hoặc đơn hàng nào, số lượng và ngày nào?
2. **Quá trình tích hợp đã thực sự xử lý gì?** Bản ghi nào xuất đi, đến vùng nhận, được ghi thành công, bị từ chối hoặc đang chờ?
3. **S/4HANA đang ghi nhận gì?** Nhu cầu độc lập dự kiến (*planned independent requirements – PIR*) hoặc chứng từ đề xuất cung ứng nào tồn tại, với số lượng, ngày, trạng thái và mối liên hệ nguồn tương ứng?

Sau bài học, người học có thể chọn cấp hạt đối chiếu cho mô hình **time-series-based planning** và **order-based planning (OBP)**; thiết lập khóa và mốc dữ liệu; tính sai lệch có thể kiểm toán; phân biệt chênh lệch kỹ thuật với khác biệt nghiệp vụ hợp lệ; và điều tra đúng checkpoint.

> **Phạm vi:** Ví dụ trong bài dùng dữ liệu giả định. Tên chương trình, ứng dụng, API và cơ chế tích hợp có thể khác nhau theo phiên bản, mô hình triển khai S/4HANA (on-premise, Private Edition, Public Edition), planning area và gói tích hợp. Luôn xác nhận cấu hình của hệ thống thực tế trước khi thao tác.

## 2. Phân biệt đúng đối tượng đối chiếu

### 2.1. Kế hoạch theo chuỗi thời gian: nhu cầu/PIR

Mô hình **time-series** lưu các *key figure* theo cấp như sản phẩm–địa điểm–tuần hoặc sản phẩm–địa điểm–ngày. Khi công bố **kế hoạch nhu cầu** về S/4HANA theo luồng được cấu hình, kết quả có thể trở thành **PIR** để MRP xem xét. PIR thể hiện nhu cầu dự kiến độc lập với đơn bán hàng; nó không phải sales order, purchase order hay production order.

Ví dụ: IBP công bố nhu cầu vật tư **FG-100**, nhà máy **VN01**, tuần **18–24/01/2027**, tổng **140 EA**. Theo quy tắc phân bổ đã thống nhất, S/4HANA được kỳ vọng nhận hai dòng PIR: **100 EA ngày 18/01** và **40 EA ngày 21/01**. Khi đối chiếu, phải cộng các dòng PIR thuộc tuần về mức **140 EA**; không so một dòng ngày với lượng toàn tuần.

Các lựa chọn tích hợp PIR được SAP hỗ trợ có thể gồm **SAP Cloud Integration** và **SAP Cloud Integration for data services**, tùy kiến trúc/phiên bản. Chọn đúng *key figure xuất*, kỳ, cấp tổng hợp và cách chuyển kỳ sang ngày là điều kiện quyết định.

### 2.2. Kế hoạch theo đơn hàng: đề xuất cung ứng OBP

**OBP** tổ chức kế hoạch quanh các phần tử nhu cầu/cung ứng và quan hệ giữa chúng: đơn bán, giao hàng, tồn kho, đơn mua, đơn sản xuất, yêu cầu mua và các đề xuất mới do planning run tạo. Theo luồng tích hợp phù hợp, IBP có thể chuyển về S/4HANA các **planned order**, **purchase requisition (PR)** và **stock transfer requisition (STR)**. Các phần tử khác có thể được hỗ trợ tùy tính năng, nhưng không suy ra rằng tất cả loại phần tử đều được publish trong mọi hệ thống.

Một đề xuất OBP có **mã nguồn IBP** nhưng được S/4HANA cấp **số chứng từ khác**. Muốn đối chiếu phải có bảng liên kết nguồn–đích hoặc khóa tương quan từ log/tích hợp; không dò bằng cách giả định hai số chứng từ giống nhau. **Đã gửi**, **đã nhận vào staging**, **đã tạo chứng từ** và **đã xác nhận lại trạng thái sau đồng bộ** là các mốc khác nhau.

| Khía cạnh | Time-series: nhu cầu/PIR | Order-based: đề xuất cung ứng |
|---|---|---|
| Dữ liệu chuẩn để so | Key figure theo sản phẩm, địa điểm, kỳ và phiên bản | Phần tử kế hoạch theo nguồn, loại chứng từ, sản phẩm, địa điểm, ngày và lượng |
| Đích thường gặp ở S/4HANA | PIR cho MRP | Planned order, PR, STR, theo luồng tích hợp |
| Khóa đối chiếu | Product, plant/MRP area, version, requirements type, bucket, UoM | Source order ID ↔ target document ID, item, category, product, plant |
| Quy đổi thời gian | Tuần/tháng → ngày; lịch, ranh giới kỳ | Ngày yêu cầu, ngày sẵn có, ngày giao/nhận; lead time và lịch |
| Chênh lệch đặc trưng | Chia/gộp kỳ, tiêu thụ PIR, sai key figure, thiếu một phần nhu cầu | Chưa tạo chứng từ, thiếu dòng, đổi ngày/lượng, hủy/thay thế |
| Nguy cơ đối chiếu sai | Dùng MD04 sau tiêu thụ PIR như PIR gốc | So số nguồn với số chứng từ đích; cộng khác vật tư/UoM |

**Không trộn hai luồng:** Nếu IBP gửi **forecast/PIR**, không kỳ vọng tìm đúng bấy nhiêu planned order hay PR; MRP tại S/4HANA còn xét tồn kho, BOM, lot size và nguồn cung. Nếu IBP gửi **đề xuất cung ứng OBP**, không lấy tổng PIR làm chứng cứ mọi đề xuất đã được tạo.

## 3. Dấu vết đầu cuối của một lần công bố

```mermaid
flowchart LR
    A["IBP: bản kế hoạch đã chốt"] --> B["Tập dữ liệu được chọn để công bố"]
    B --> C["Job tích hợp: ánh xạ và truyền dữ liệu"]
    C --> D["S/4HANA: staging / inbound"]
    D --> E{"Ghi nhận thành công?"}
    E -->|Có| F["PIR hoặc chứng từ đề xuất"]
    E -->|Không| G["Lỗi, chờ hoặc bản ghi bị từ chối"]
    F --> H["MRP, mua hàng, sản xuất và logistics"]
    F --> I["Ảnh chụp dữ liệu đích"]
    B --> J["Ảnh chụp dữ liệu nguồn"]
    J --> K["Đối chiếu khóa, lượng, ngày và trạng thái"]
    I --> K
    G --> K
```

Nên đặt các **checkpoint** có dấu thời gian và mã lần chạy:

- **C0 – Kế hoạch được duyệt:** phiên bản, thời điểm chốt và số lượng trên IBP.
- **C1 – Tập dữ liệu phát hành:** bản ghi thực sự được chọn để publish, bao gồm filter và horizon.
- **C2 – Giao tiếp tích hợp:** số dòng thành công/lỗi/bỏ qua, số lần retry, *job/message ID*.
- **C3 – S/4HANA nhận và xử lý:** bản ghi đến staging/inbound, kết quả ánh xạ và tạo PIR/chứng từ.
- **C4 – Đối tượng ở thời điểm đối chiếu:** dữ liệu đã lưu trong S/4HANA; kiểm tra MRP, người dùng hoặc luồng khác có thay đổi nó chưa.
- **C5 – Phản hồi về IBP, nếu có:** đồng bộ thông tin chứng từ/khóa đích; đặc biệt quan trọng với OBP để tránh hiểu nhầm đối tượng cũ và mới.

Khi C0 và C1 khác nhau, kiểm tra **bộ lọc công bố**, planning version, time horizon, location và key figure trước khi tìm lỗi ở S/4HANA.

## 4. Chuẩn bị dữ liệu để so sánh công bằng

### 4.1. Chốt phạm vi, mốc thời gian và bằng chứng

Trước khi chạy báo cáo, lập **biên bản đối chiếu** tối thiểu:

| Trường | Ý nghĩa |
|---|---|
| System/tenant/client | Nguồn IBP, đích S/4HANA, môi trường và client |
| Model & flow | Time-series → PIR hay OBP → đề xuất; tên iFlow/task/API hoặc job |
| Publish run ID | ID công bố, thời gian bắt đầu/kết thúc, trạng thái hoàn tất |
| Planning version & snapshot | Version/scenario được duyệt và thời điểm trích xuất |
| Scope | Product, plant, MRP area, location, loại phần tử, bộ lọc, kỳ |
| Date definition | Múi giờ, lịch, bucket, loại ngày so sánh; thời điểm lấy dữ liệu đích |
| Unit of measure | Đơn vị gốc, đơn vị chuẩn, hệ số quy đổi đã xác thực |
| Integration result | Số bản ghi gửi/nhận/ghi thành công/thất bại và log tham chiếu |
| Exception owner | Planning, master data, integration, PP/MM hoặc vận hành |

Không so ảnh chụp IBP lúc **08:00** với dữ liệu S/4HANA lúc **16:00** mà bỏ qua thay đổi giữa hai thời điểm. Ưu tiên giữ dữ liệu **trước và ngay sau publish**, rồi phân loại các thao tác về sau (MRP, tiêu thụ PIR, thay đổi đơn, hủy/chuyển đổi).

### 4.2. Chuẩn hóa các trục dữ liệu

1. **Sản phẩm/vật tư:** nối mã product IBP với material S/4HANA, bao gồm alias, các số 0 đầu mã, định danh theo hệ thống và trạng thái hiệu lực.
2. **Địa điểm:** ánh xạ IBP location → plant, receiving/supplying plant hoặc MRP area; tách nguồn/đích điều chuyển nội bộ.
3. **Đơn vị:** dùng master data để đổi UoM (ví dụ 1 BOX = 12 EA), không nhân chia theo suy đoán. Lưu cả lượng gốc và lượng chuẩn.
4. **Thời gian:** quy ước bắt đầu tuần, cách phân bổ theo ngày, múi giờ, ngày nghỉ, *availability date*, *goods receipt date* và ngày yêu cầu.
5. **Loại dữ liệu:** PIR khác sales order; PR khác purchase order; planned order khác production order. Nếu chứng từ đã chuyển đổi, lưu quan hệ trước–sau.
6. **Phiên bản/vòng đời:** chỉ so kết quả của **đúng lần chạy** và đúng scenario; phân biệt bổ sung, cập nhật, xóa, hủy và bản ghi bị loại khỏi publish.
7. **Quy tắc cập nhật:** biết luồng dùng **replace** hay **delta/upsert**, cách xóa dữ liệu cũ, bản ghi 0 và retry.

Ví dụ, **10 BOX** trong IBP và **120 EA** trong S/4HANA chỉ bằng nhau nếu material master xác nhận 1 BOX = 12 EA; nếu thiếu hệ số, đánh dấu **chưa đủ dữ kiện**, không kết luận khớp.

### 4.3. Nguồn chứng cứ cần thu thập

| Nơi kiểm tra | Bằng chứng nên giữ |
|---|---|
| IBP | Key figure/horizon bản đã chốt hoặc danh sách planning elements; publish filter; run ID; thời điểm |
| Tích hợp | Task/iFlow/message ID, payload hoặc bảng trung gian được phép truy cập, mapping, số dòng thành công/lỗi |
| S/4HANA inbound | Staging, số bản ghi nhận, lỗi kiểm tra dữ liệu và lỗi tạo chứng từ |
| S/4HANA nghiệp vụ | PIR gốc hoặc planned order/PR/STR; số chứng từ/item, ngày, lượng, UoM, trạng thái |
| Hậu kiểm | Log chỉnh sửa, lịch sử MRP/điều chuyển, chứng từ thay thế, lần đồng bộ về IBP |

Ví dụ hệ thống phù hợp có thể kiểm tra PIR bằng **MD63**, tình hình cung–cầu bằng **MD04**. Tuy nhiên MD04 là ảnh chụp vận hành có thể đã thay đổi do tiêu thụ PIR hoặc MRP; không mặc định coi mọi dòng MD04 là payload PIR nguyên gốc. Dùng giao dịch, Fiori app hoặc API/CDS được cấp quyền và có trong phiên bản thực tế.

## 5. Quy trình đối chiếu nhu cầu time-series → PIR

### Bước 1 — Xác định key figure và cấp lập kế hoạch

Chỉ định key figure **thực sự công bố** (chẳng hạn consensus/final demand quantity trong cấu hình tương ứng), thay vì lấy một key figure forecast gần giống. Ghi product, plant, version, period, UoM và release horizon. Kiểm tra kỳ có bị khóa (*frozen*), cắt bởi horizon hoặc chứa nhu cầu bằng 0 cần xuất không.

### Bước 2 — Xác định phép đổi kỳ sang PIR

Nếu IBP phát hành **tuần** nhưng S/4HANA ghi PIR theo **ngày**, hợp đồng ánh xạ phải nêu ngày chia kỳ, làm tròn và *requirements type/version* nếu có. So sánh sau khi đưa về cùng **plant/MRP area, material, UoM, time bucket** và loại các PIR ngoài scope. Không giả định mọi lượng của tuần dồn vào thứ Hai khi tích hợp thực tế chia nhiều ngày.

### Bước 3 — Tổng hợp lượng thực nhận và tính sai lệch

Với khóa \(\;k=(\text{material},\text{plant/MRP area},\text{version},\text{period},\text{requirements type})\):

\[
Q_{\text{publish}}(k)=\text{lượng IBP được chọn để gửi tại khóa }k
\]
\[
Q_{\text{received}}(k)=\sum_{\text{PIR đích thuộc }k}Q_{\text{PIR, chuẩn hóa}}
\]
\[
\Delta Q(k)=Q_{\text{received}}(k)-Q_{\text{publish}}(k)
\]

**Delta âm** nghĩa là đích thiếu so với công bố; **delta dương** nghĩa là đích nhiều hơn. Tỷ lệ sai lệch là \(100\times\Delta Q/Q_{\text{publish}}\) khi \(Q_{\text{publish}}\ne 0\). Khi nguồn bằng 0, ghi **N/A** và xem riêng lượng phát sinh tại đích, không chia cho 0.

### Bước 4 — Ví dụ số liệu

Giả định IBP công bố **FG-100/VN01/EA**, version **APPROVED-01**, cho hai tuần tháng 01/2027. Quy tắc ánh xạ phân bổ theo các ngày dưới đây; chưa có điều chỉnh nghiệp vụ sau khi nhận.

| Tuần IBP | Lượng công bố | PIR dự kiến | PIR thực nhận ở S/4HANA | Tổng nhận | Δ (nhận − gửi) |
|---|---:|---|---|---:|---:|
| 18–24/01/2027 | 140 EA | 18/01: 100; 21/01: 40 | 18/01: 100; 21/01: 30 | 130 EA | −10 EA |
| 25–31/01/2027 | 90 EA | 25/01: 50; 28/01: 40 | 25/01: 50; 28/01: 40 | 90 EA | 0 EA |
| **Cộng hai tuần** | **230 EA** | **230 EA** | **220 EA** | **220 EA** | **−10 EA** |

Tuần đầu **thiếu 10 EA** tại đích, nhưng chưa thể khẳng định nguyên nhân: C1 có thể chỉ chọn 130 EA (filter), outbound/inbound bị từ chối một phần, quy tắc chia kỳ sai hoặc dữ liệu PIR đã bị sửa. Phải truy từ **C1 → C2 → C3 → C4** theo đúng lần chạy.

Phép cộng tổng hai tuần hợp lệ vì cùng material/plant/UoM. Không cộng lượng của vật tư khác nhau hay đơn vị chưa chuẩn hóa để che giấu chênh lệch bù trừ.

### Bước 5 — Tách lỗi tích hợp khỏi biến động nghiệp vụ

Một PIR 140 EA lúc nhận có thể không còn thể hiện 140 EA trong danh sách tồn kho/nhu cầu sau khi chiến lược lập kế hoạch đã **tiêu thụ PIR bằng sales order**, hoặc sau chỉnh sửa. Cần kiểm tra PIR và lịch sử thay đổi tại thời điểm phù hợp:

- **Sai lệch tích hợp:** khác ngay khi inbound tạo đối tượng, trước các thao tác nghiệp vụ sau nhận.
- **Sai lệch diễn tiến nghiệp vụ:** tạo đúng lúc đầu, sau đó bị tiêu thụ, sửa, xóa hoặc lập kế hoạch lại.
- **Sai lệch biểu diễn:** lượng tương đương nhưng hiển thị khác do bucket, UoM, ngày hoặc phép làm tròn.

Nếu S/4HANA chạy MRP và sinh planned order/PR từ PIR cùng các yếu tố khác, điều đó không đổi đối tượng kiểm chứng ban đầu: kiểm tra **publish demand** phải đối chiếu **PIR**, không suy từ số planned order MRP tạo.

## 6. Quy trình đối chiếu đề xuất cung ứng theo đơn hàng (OBP)

### Bước 1 — Chốt danh sách phần tử thực sự publish

Trích xuất những phần tử IBP **được chọn để chuyển về S/4HANA**, không dùng toàn bộ phần tử xuất hiện trên màn hình OBP. Với mỗi phần tử, giữ:

| Trường dữ liệu | Mục đích |
|---|---|
| Source element ID & publish run ID | Nhận diện đề xuất thuộc đúng lần publish |
| Element category | Planned order, PR, STR; xác định đối tượng S/4HANA tương ứng |
| Product, location, source/destination | Đối chiếu vật tư và địa điểm; STR có cả hai đầu |
| Quantity & UoM | So sánh lượng trong đơn vị chuẩn |
| Requested, availability, receipt dates | Phân biệt ngày phát sinh nhu cầu, ngày sẵn có và ngày hàng đến |
| Supply source/production version | Xác minh nguồn mua, sản xuất hoặc điều chuyển khi cần |
| Outbound status & target reference | Phân biệt đã gửi, đã nhận, đã tạo và đã liên kết chứng từ |

Với **planned order**, ngày kết thúc sản xuất và **availability date** có thể khác vì *goods receipt processing time*. Với đề xuất mua/chuyển kho, lead time, lịch làm việc, ngày hàng có thể sử dụng và cấu hình nguồn cung cũng ảnh hưởng ngày. Do đó cần so **cùng ý nghĩa ngày** và theo quy tắc chuyển đổi đã phê duyệt, thay vì kết luận lệch chỉ vì hai màn hình hiển thị hai trường ngày khác nhau.

### Bước 2 — Tìm chứng từ S/4HANA và liên kết nguồn–đích

Tra kết quả theo inbound và chứng từ nghiệp vụ. Trong kiến trúc dùng **SAP S/4HANA supply chain integration add-on** cho OBP, tài liệu SAP mô tả giao dịch **/IBP/ECC_INB_ORD** để xử lý đơn inbound, **/IBP/ECC_INB_ORD_MON** để theo dõi lỗi và **SLG1**, object **/IBP/ECC_INT**, subobject **ORDER_INBOUND** cho application log. Đây là công cụ trong cấu hình có add-on phù hợp, **không phải mặc định ở mọi phiên bản S/4HANA Cloud**.

Khóa ánh xạ cần có dạng:

\[
\text{IBP source element + publish run}
\longleftrightarrow
\text{integration correlation ID}
\longleftrightarrow
\text{S/4HANA document + item}
\]

Một đề xuất có thể bị **từ chối**, **thay thế**, **hủy**, **chuyển đổi** hoặc công bố lại. Xử lý quan hệ một–nhiều nếu cấu hình cho phép tách dòng; không mặc định một đề xuất chỉ gắn một số chứng từ trong suốt vòng đời.

### Bước 3 — So khớp ở cấp phần tử

Tối thiểu phải so: loại đề xuất, mã vật tư, plant (và supplying plant đối với STR), lượng theo UoM, ngày đúng nghĩa, trạng thái, reference nguồn/đích và phiên bản/lần publish. Với phần tử \(i\) đã có chứng từ đích hợp lệ:

\[
\Delta Q_i=Q_{\text{đích đã chuẩn hóa},i}-Q_{\text{IBP publish},i}
\]

Nếu **không tìm thấy chứng từ** sau khi inbound hoàn tất, đánh dấu **MISSING** rồi tra log; không mặc nhiên coi là 0 khi tác vụ còn chờ hoặc dữ liệu thiếu quyền truy cập. Nếu **nhiều dòng đích cùng source ID**, kiểm tra logic tách dòng, tổng phần hợp lệ và khả năng tạo trùng do retry.

### Bước 4 — Ví dụ ba loại đề xuất OBP

Giả định IBP công bố ba đề xuất trong lần chạy **OBP-RUN-027**; trạng thái S/4HANA được quan sát ngay sau xử lý inbound:

| Nguồn IBP | Loại/vật tư/địa điểm | Công bố | Kết quả S/4HANA | Đánh giá |
|---|---|---|---|---|
| OBP-001 | Planned order, FG-100, VN01 | 80 EA, ngày khả dụng 02/02/2027 | Planned order 810001, 80 EA, ngày khả dụng 02/02 | **MATCH** |
| OBP-002 | PR, RM-200, VN01 | 60 KG, ngày cần 03/02/2027 | PR 100001/10, 55 KG, ngày cần 03/02 | **QTY_MISMATCH: −5 KG** |
| OBP-003 | STR, FG-300, VN01 → VN02 | 40 EA, ngày cần tại VN02: 04/02/2027 | Không có chứng từ đích; inbound báo lỗi kiểm tra nguồn cung | **FAILED_INBOUND / MISSING** |

Phân tích:

1. **OBP-001** khớp lượng, loại và ngày. Giữ mapping **OBP-001 ↔ 810001**.
2. **OBP-002** thiếu **5 KG** tại đích. Kiểm tra payload xuất là 60 hay 55 KG, cấu hình quy đổi và lịch sử sửa PR; chỉ kết luận lỗi truyền khi có bằng chứng chênh lệch xuất hiện trong tích hợp.
3. **OBP-003** chưa được tạo thành công: điều tra lỗi inbound, dữ liệu chủ tuyến điều chuyển, plant nhận/cấp và tùy chọn tạo chứng từ; khắc phục rồi reprocess theo quy trình.

**Không tính “180 đơn vị gửi, 135 đơn vị nhận”:** 80 EA, 60 KG và 40 EA thuộc **vật tư khác nhau**, UoM cũng khác; phép cộng này không có ý nghĩa. Báo **3 đề xuất gửi → 1 MATCH, 1 QTY_MISMATCH, 1 FAILED_INBOUND** hoặc tổng hợp riêng theo khóa/nhóm tương thích.

### Bước 5 — Đối chiếu sau đồng bộ ngược

Sau khi chứng từ được tạo, nhiều quy trình OBP cần **tích hợp lại về IBP** để hoàn thiện khóa liên kết và tránh không nhất quán giữa phần tử kế hoạch với chứng từ S/4HANA. Kiểm tra chính sách đồng bộ sau publish, nhất là khi S/4HANA cấp số chứng từ mới hoặc điều chỉnh lượng/ngày trong xử lý inbound.

**Không chạy publish lại một cách mù quáng** khi chưa thấy chứng từ: lần đầu có thể đã tạo nhưng chưa phản hồi về IBP, dẫn đến tạo trùng hoặc lỗi tùy cơ chế chống trùng. Trước khi retry/reprocess, tra C3/C4 và correlation ID của lần gửi trước.

## 7. Cách ghép dữ liệu và phân loại ngoại lệ

### 7.1. Hai bộ khóa dùng cho báo cáo

**Time-series → PIR:**

```text
GROUP KEY = material_normalized
          + plant_or_mrp_area
          + planning_or_requirements_version
          + requirements_type (nếu áp dụng)
          + agreed_time_bucket

Q_IBP = SUM(published_key_figure_in_base_uom)
Q_S4  = SUM(received_PIR_in_base_uom_mapped_to_bucket)
DELTA = Q_S4 - Q_IBP
```

**OBP → đề xuất cung ứng:**

```text
JOIN KEY = publish_run_id
         + source_element_id
         + element_type
         + integration_correlation_id / source-reference mapping

VALIDATE = material, plant(s), normalized quantity,
           date meaning, target doc/item, inbound status
```

Đây là **quy tắc logic** để thiết kế báo cáo, không phải câu SQL chạy trực tiếp. Nếu nguồn hoặc đích không lưu rõ version/source reference, cần thống nhất truy vết bằng integration log; **không nối bằng trường thiếu tính duy nhất** như chỉ material + ngày.

### 7.2. Danh mục ngoại lệ

| Mã ngoại lệ | Dấu hiệu | Hướng truy nguyên |
|---|---|---|
| **NOT_PUBLISHED** | Có kế hoạch duyệt ở C0, không có bản ghi ở C1 | Filter, version, planning horizon, key figure |
| **TRANSMISSION_ERROR** | C1 có bản ghi, C2 lỗi hoặc chưa hoàn tất | Job/iFlow, kết nối, payload, retry, trạng thái message |
| **INBOUND_REJECTED** | Bản ghi đến C3 nhưng bị từ chối | Material/plant, nguồn cung, business validation, error log |
| **MISSING_TARGET** | Inbound báo thành công nhưng không tìm được đối tượng ở C4 | Mapping, số chứng từ, ghi đè, thay thế, xóa, quyền truy cập |
| **QTY_MISMATCH** | Cùng khóa/đối tượng nhưng khác lượng | UoM, rounding, lot size, sửa thủ công, mapping |
| **DATE_MISMATCH** | Khác kỳ/ngày dù đã so cùng ý nghĩa thời gian | Bucket, timezone, calendar, lead time, goods receipt processing |
| **DUPLICATE** | Một đề xuất xuất hiện nhiều lần ngoài quy tắc tách dòng | Retry, cơ chế chống trùng, correlation ID, vòng đời |
| **POST_RECEIPT_CHANGE** | C3 khớp nhưng C4 khác sau vận hành | PIR consumption, MRP, conversion, user change, rescheduling |
| **UNTRACEABLE** | Không có đủ chứng cứ nối nguồn/đích | Bổ sung log/snapshot/mapping; chưa kết luận lượng |

Đánh giá **IN_PROGRESS** riêng cho tác vụ chưa hoàn tất: không tính là lỗi đã xác nhận và cũng không công nhận là đã khớp.

### 7.3. Chỉ số kiểm soát

Với lần publish đã kết thúc, có thể báo:

\[
\text{Tỷ lệ tạo thành công (\%)}=
\frac{\text{số phần tử nguồn có đối tượng đích hợp lệ}}
{\text{số phần tử thực sự công bố}}\times100
\]

\[
\text{Tỷ lệ khớp hoàn toàn (\%)}=
\frac{\text{số khóa/phần tử khớp lượng, ngày, loại, trạng thái}}
{\text{số khóa/phần tử cần đối chiếu}}\times100
\]

Mẫu số phải **đồng nhất cấp hạt** (cùng là dòng publish, khóa PIR hoặc phần tử OBP); nêu rõ phần tử ngoài scope, không coi bản ghi chờ là thành công. Báo thêm delta theo nhóm tương thích, số ngoại lệ mở, độ tuổi lỗi và số trường hợp thiếu chứng cứ; tỷ lệ tổng không thay thế đối chiếu từng dòng.

## 8. Xử lý chênh lệch từ đầu đến cuối

Giả sử phát hiện **FG-100/VN01, tuần 18–24/01/2027 thiếu 10 EA**:

1. **Khóa bằng chứng:** lưu bản được duyệt, run ID; chụp C1, C2, C3, C4. Xác nhận UoM **EA**, bucket và ngày chụp.
2. **Kiểm tra C0 → C1:** nếu C0 140 EA nhưng C1 chỉ 130 EA, xem filter/version/horizon/key figure; sửa cơ chế chọn bản công bố.
3. **Kiểm tra C1 → C2/C3:** nếu C1 140 EA nhưng inbound 130 EA, tìm dòng lỗi, quy tắc chia 100 + 40, log truyền và mapping.
4. **Kiểm tra C3 → C4:** nếu inbound đủ 140 EA nhưng PIR gốc 130 EA, xem log tạo, ghi đè, điều chỉnh và thời điểm; xác nhận có tiêu thụ PIR/MRP hay chưa.
5. **Sửa theo nguyên nhân:** chỉnh mapping/key figure, dữ liệu chủ hoặc reprocess **chỉ** bản ghi lỗi theo quy trình kiểm soát; sửa chứng từ nghiệp vụ theo phân quyền/phê duyệt.
6. **Retest và đóng ngoại lệ:** đối chiếu C1 → C4 bằng cùng khóa/mốc thời gian; lưu kết quả trước–sau, ID tác vụ khắc phục, người phụ trách và thời điểm xác nhận.

Với **OBP-003**, thay việc so bucket bằng truy vết **OBP-003 → correlation ID → inbound error → chứng từ đích**. Khi sửa lỗi nguồn cung điều chuyển, kiểm tra sau reprocess có **chính xác một** STR hợp lệ được tạo và thông tin liên kết được đồng bộ về IBP nếu quy trình yêu cầu.

### Nhật ký ngoại lệ mẫu

| Trường | Ví dụ |
|---|---|
| Reconciliation ID | REC-20270118-001 |
| Source run / snapshot | DEMAND-RUN-027 / 18/01/2027 08:00 |
| Business key | FG-100 / VN01 / tuần 18–24/01/2027 / EA |
| Expected vs actual | IBP publish 140 EA; S/4HANA 130 EA |
| Delta / classification | −10 EA / QTY_MISMATCH, đang điều tra |
| Evidence | Message ID, inbound log, PIR snapshot, mapping version |
| Suspected / confirmed root cause | Chỉ điền **confirmed** khi tìm được checkpoint gây khác |
| Owner / action / deadline | Planning + Integration; kiểm tra phân bổ PIR |
| Retest result | Delta 0 EA sau xử lý; run ID; thời điểm xác nhận |

Trách nhiệm chức năng thường được phân như sau: **Planning** xác nhận phiên bản và logic phân bổ; **Master Data** xác nhận vật tư, plant, nguồn cung và UoM; **Integration** xác nhận luồng giao tiếp; **PP/MM/SD** xác nhận kết quả vận hành. Nếu sửa đổi làm đổi lượng mua, sản xuất, điều chuyển hoặc chi phí, bộ phận nghiệp vụ cần phê duyệt ảnh hưởng trước khi chỉnh dữ liệu thật.

## 9. Lỗi thường gặp và tiêu chí nghiệm thu

Những lỗi cần tránh:

- So bản **draft** trên IBP với dữ liệu **approved/published** ở S/4HANA.
- So lượng theo **tuần** với **một ngày** trên S/4HANA; bỏ sót PIR chia nhiều ngày.
- So **BOX** với **EA/KG** không xác minh hệ số; cộng vật tư khác nhau thành một tổng.
- Xem số liệu **MD04 sau MRP/consumption** là bằng chứng PIR gốc nhận sai.
- Xem mọi planned order/PR do **MRP tại S/4HANA** tạo là đề xuất **IBP OBP** gửi.
- Coi outbound thành công đồng nghĩa target document đã được tạo, bỏ qua inbound.
- Ghép chứng từ bằng số nguồn và số đích như khóa chung, bỏ qua correlation ID/tách dòng.
- Công bố lại khi thiếu chứng từ mà không xác minh lần trước đã xử lý đến đâu.
- Nhầm **requested date, goods receipt date, availability date** hoặc bỏ qua lịch/lead time.

**Nghiệm thu một lần đối chiếu** khi scope và snapshot nguồn–đích rõ ràng; có chứng cứ so lượng, ngày, loại ở cùng cấp hạt; mỗi bản ghi được phân loại MATCH, ngoại lệ có owner/nguyên nhân hoặc IN_PROGRESS có lý do; thao tác khắc phục đã retest; và có lưu vết run/message ID. Dung sai (ví dụ lượng được làm tròn 0,01 theo UoM) do nghiệp vụ xác định, không mặc định một ngưỡng cho tất cả vật tư.

## 10. Bài luyện tập và tự đối chiếu

**A — Time-series/PIR:** IBP công bố **240 EA** của **FG-500/VN01**, tuần **01–07/03/2027**. Quy tắc ánh xạ chia **140 EA ngày 01/03**, **100 EA ngày 04/03**. PIR tại S/4HANA ngay sau inbound có **140 EA ngày 01/03**, **80 EA ngày 04/03**. Chưa có thao tác nghiệp vụ sau nhận. Tính tổng nhận, delta và nêu các checkpoint cần kiểm tra.

**B — OBP:** IBP phát hành **PR nguồn P-77** cho **RM-88/VN02**, **6 BOX**, ngày cần **05/03/2027**. Master data xác nhận **1 BOX = 10 EA**. S/4HANA tạo PR **60 EA** đúng ngày; inbound thành công và có log nối nguồn–đích. Có lệch lượng không? Cần giữ bằng chứng nào?

**C — Diễn tiến nghiệp vụ:** IBP publish PIR **100 EA** và log xác nhận S/4HANA tạo đủ **100 EA**. Ngày hôm sau, MD04 cho thấy nhu cầu dự kiến còn **35 EA** vì sales order đã tiêu thụ PIR theo chiến lược hợp lệ. Có thể kết luận tích hợp thiếu **65 EA** hay không?

### Đáp án tự đối chiếu

- **A:** S/4HANA nhận **220 EA**, delta \(220-240=-20\) EA. Kiểm tra **C1** để biết lượng thực gửi cho ngày 04/03, tiếp theo **C2/C3** để xác định bị loại/sửa/từ chối ở đâu; nếu C3 từng đủ 240 EA, tra lịch sử C4.
- **B:** **Không lệch lượng**, do 6 BOX × 10 EA/BOX = **60 EA**, nếu đúng vật tư/plant/ngày và liên kết chứng từ. Bằng chứng gồm master data UoM, payload nguồn, inbound result và mapping **P-77 ↔ PR đích**.
- **C:** **Không**. MD04 sau tiêu thụ phản ánh nhu cầu tại thời điểm xem, không chứng minh PIR nhận ban đầu chỉ có 35 EA. Cần PIR/snapshot lúc inbound, lịch sử tiêu thụ và sales order.

## 11. Tài liệu SAP tham khảo

Đối chiếu với hướng dẫn đúng phiên bản và deployment đang dùng:

1. [SAP Help – Integrating Planned Independent Requirements from SAP IBP to SAP S/4HANA](https://help.sap.com/docs/SAP_S_4HANA_SUPPLYCHAIN_INTEGRATION_ADDON_FOR_SAP_INTEGRATED_BUSINESS_PLANNING/ce74cb613bb44bc1925126c84b191ad9/58168cde144d4dfb8894b4cf197b610a.html): PIR, nhu cầu chuyển vào MRP và các lựa chọn tích hợp.
2. [SAP Help – Integrating Transactional Data from IBP Order-Based Planning to SAP S/4HANA](https://help.sap.com/docs/SAP_S_4HANA_SUPPLYCHAIN_INTEGRATION_ADDON_FOR_SAP_INTEGRATED_BUSINESS_PLANNING/ce74cb613bb44bc1925126c84b191ad9/18b7773b81394ab79e0fd47189c68d98.html): planned order, PR, STR và giám sát inbound trong kiến trúc có add-on.
3. [SAP Help – SAP S/4HANA, supply chain integration add-on for SAP IBP](https://help.sap.com/docs/SAP_S_4HANA_SUPPLYCHAIN_INTEGRATION_ADDON_FOR_SAP_INTEGRATED_BUSINESS_PLANNING/ce74cb613bb44bc1925126c84b191ad9/b9517b4a6d294e158e369b0045d8b0d6.html): master data, transactional data, OpenAPI và tích hợp tổng quan.
4. [SAP Help – Integration with SAP S/4HANA Cloud Public Edition](https://help.sap.com/docs/SAP_INTEGRATED_BUSINESS_PLANNING/da797ae2bf6246d58abd417f24915d55/1a7b8b7f4cec41b080abe5ab219ded15.html): phạm vi các luồng tích hợp dành cho Public Edition.

**Nguyên tắc cốt lõi:** Công bố thành công cần được kiểm chứng ở **đúng đối tượng đích** (PIR cho nhu cầu theo thời gian, chứng từ đề xuất cho OBP), trên **đúng bản kế hoạch, kỳ, UoM và lần chạy**. Khi truy đủ dấu vết nguồn → tích hợp → đích mới có căn cứ xác định nguyên nhân và xử lý sai lệch.
