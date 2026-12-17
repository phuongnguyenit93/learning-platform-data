# Ánh xạ phiên bản, kỳ kế hoạch, đơn vị đo và đối tượng trao đổi giữa IBP với hệ thống thực thi

## 1. Bối cảnh và mục tiêu

SAP Integrated Business Planning (SAP IBP) hỗ trợ lập kế hoạch nhu cầu, tồn kho và cung ứng. SAP S/4HANA hoặc SAP ERP/ECC thường giữ dữ liệu thực thi như đơn bán hàng, tồn kho, đơn mua, lệnh sản xuất và chứng từ giao nhận. Hai hệ thống dùng các đối tượng, mức tổng hợp và quy tắc thời gian khác nhau. Bởi vậy, một con số kế hoạch hợp lệ trong IBP **chưa chắc** có thể chuyển thẳng thành chứng từ thực thi.

Bài này thuộc chủ đề **Kế hoạch cung cầu** trong phạm vi SAP Functional: cấu hình và kiểm chứng quy trình tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics; đối chiếu dữ liệu chủ, chứng từ và bút toán liên phân hệ để tìm sai lệch. Mục tiêu là biết thiết kế, đọc và kiểm chứng bốn nhóm ánh xạ:

1. **Phiên bản kế hoạch:** chọn đúng kết quả được phép công bố; không vô tình gửi kịch bản mô phỏng vào hệ thống thực thi.
2. **Kỳ kế hoạch:** bảo toàn mốc ngày, lịch, múi giờ và mức tổng hợp khi chuyển tháng/tuần/ngày.
3. **Đơn vị đo:** đổi đúng đơn vị theo từng vật tư, giữ độ chính xác và quy tắc làm tròn.
4. **Đối tượng trao đổi:** nhận diện đúng khóa nghiệp vụ, chiều dữ liệu và loại chứng từ đích.

> **Phạm vi kỹ thuật:** IBP có các mô hình lập kế hoạch theo chuỗi thời gian (*time-series*) và theo đơn hàng (*order-based planning*). Cấu trúc dữ liệu, đối tượng có thể tích hợp, giao diện và cơ chế ghi nhận chứng từ phụ thuộc mô hình, phiên bản sản phẩm và kịch bản triển khai. Các bản ghi trong bài là **mẫu hợp đồng tích hợp mang tính minh họa**, không phải cấu trúc API tiêu chuẩn của SAP.

## 2. Đặt “hợp đồng dữ liệu” trước khi ánh xạ

Đối với mỗi luồng trao đổi, cần ghi rõ: hệ thống nguồn, hệ thống đích, chủ sở hữu dữ liệu, chiều đi, loại đối tượng, khóa nghiệp vụ, độ hạt, phiên bản, khoảng thời gian, đơn vị đo, quy tắc thay thế bản ghi, xử lý lỗi và thời điểm chốt dữ liệu.

Ví dụ, bản ghi “dự báo 100 thùng của sản phẩm A trong tháng 01/2027” còn thiếu thông tin để thực thi: sản phẩm A trong hệ thống đích mang mã gì, thùng chứa bao nhiêu đơn vị cơ sở, 100 thùng thuộc nhà máy nào, có phải phiên bản đã duyệt không, và đích cần **nhu cầu độc lập**, **đề xuất cung ứng** hay một loại dữ liệu khác?

| Trục | Trong IBP | Trong hệ thống thực thi | Điều kiện kiểm chứng |
|---|---|---|---|
| Phiên bản | Baseline, phiên bản được duyệt, kịch bản mô phỏng | Kế hoạch vận hành hoặc chứng từ nghiệp vụ đích | Chỉ phiên bản/horizon được phê duyệt mới được xuất |
| Thời gian | Planning bucket theo ngày, tuần, tháng; time profile | Ngày yêu cầu, ngày giao/nhận, kỳ MRP hoặc ngày chứng từ | Cùng lịch, ranh giới kỳ và ngữ nghĩa thời gian |
| Số lượng | Key figure với đơn vị quy ước | Số lượng theo đơn vị của đối tượng nhận | Có hệ số quy đổi hợp lệ theo vật tư và quy tắc làm tròn |
| Định danh | Product, Location, Customer, Resource và khóa kết hợp | Material, Plant, Customer, Supplier, Work Center, Order… | Ánh xạ đủ tổ chức, vai trò và hiệu lực |
| Trạng thái | Kế hoạch tính toán, phê duyệt, phát hành | Đề xuất, chứng từ dự kiến, chứng từ đã xác nhận | Không nhầm “đã tính” với “đã cam kết” |

Luồng phổ biến là **ERP/S/4HANA → IBP** để nạp dữ liệu chủ, tồn kho, đơn hàng và trạng thái thực thi; sau đó **IBP → ERP/S/4HANA** chỉ đối với kết quả kế hoạch được phép công bố qua giao diện phù hợp. Có thể dùng SAP Cloud Integration for data services, SAP Cloud Integration/Integration Suite hoặc tích hợp thời gian thực trong những kịch bản được hỗ trợ. Chọn công nghệ sau khi xác định **đối tượng nghiệp vụ và contract**, vì công cụ tích hợp không tự giải quyết sai lệch ngữ nghĩa.

~~~mermaid
flowchart LR
    A["ERP/S/4HANA: master data, orders, stock"] --> B["Kiểm tra & ánh xạ inbound"]
    B --> C["IBP: lập kế hoạch cung cầu"]
    C --> D{"Phiên bản và kỳ đã duyệt?"}
    D -->|Chưa| E["Giữ để mô phỏng/so sánh"]
    D -->|Có| F["Ánh xạ thời gian, UoM, khóa, loại đối tượng"]
    F --> G{"Dữ liệu hợp lệ?"}
    G -->|Không| H["Cách ly, giải thích lỗi, sửa và chạy lại"]
    G -->|Có| I["Giao diện đối tượng thực thi được hỗ trợ"]
    I --> A
~~~

## 3. Ánh xạ phiên bản: từ “kịch bản” đến “được phép thực thi”

Trong IBP, người lập kế hoạch có thể so sánh phương án cơ sở với các phương án thay đổi nhu cầu, năng lực hay nguồn cung. Các tên dưới đây là **quy ước minh họa của dự án**, không phải tên phiên bản mặc định của mọi hệ thống IBP:

| Phiên bản IBP | Ý nghĩa | Chính sách outbound |
|---|---|---|
| **BASE_APPROVED** | Phương án cơ sở đã qua bước phê duyệt | Được xét phát hành trong kỳ và đối tượng được phép |
| **SIM_CAPACITY** | Mô phỏng tăng năng lực nhà máy | Không xuất chứng từ thực thi |
| **SIM_DEMAND** | Mô phỏng nhu cầu tăng | Không xuất chứng từ thực thi |
| **SNAPSHOT_2026_12** | Ảnh chụp kế hoạch để đối chiếu | Chỉ xem/báo cáo, trừ khi có quy trình phát hành riêng |

Một bản ghi nên có tối thiểu **planning area hoặc nguồn mô hình**, **version ID**, **lần chạy/lần sửa đổi**, **trạng thái phê duyệt**, **kỳ được phép phát hành** và **thời điểm chốt**. Nếu hệ thống thực thi không có trường tương đương phiên bản IBP, bộ tích hợp dùng phiên bản để **lọc** và **ghi dấu vết**, không được tự chế một mã phiên bản trên chứng từ đích.

Quy trình kiểm soát:

1. Chỉ rõ ai được phê duyệt và quy tắc “phiên bản nào là nguồn sự thật để xuất”.
2. Kiểm tra đồng thời phiên bản, trạng thái phê duyệt, kỳ phát hành và loại đối tượng.
3. Đóng băng phạm vi đã gửi hoặc quản lý revision để lần gửi sau là **cập nhật có kiểm soát**, không tạo bản sao mới.
4. Gắn ID của lần phát hành với thông điệp và chứng từ đích để đối chiếu, hoàn tác hoặc điều tra.

**Lỗi điển hình:** người dùng chạy lại SIM_DEMAND, số dự báo tăng và giao diện tự động đẩy số mới sang S/4HANA vì chỉ kiểm tra ngày chạy mới nhất. Kiểm soát đúng là lọc **phê duyệt theo phiên bản và kỳ**, không lọc theo “bản ghi mới nhất”.

## 4. Ánh xạ kỳ kế hoạch: tháng/tuần/ngày và lịch nghiệp vụ

Một giá trị chuỗi thời gian có thể là tổng trong một *bucket*, trong khi hệ thống đích có thể yêu cầu một ngày cần hàng hoặc ngày khả dụng. Phải thống nhất **đầu kỳ bao gồm, cuối kỳ loại trừ** để tránh đếm trùng:

| Thuộc tính | Ví dụ | Quy tắc |
|---|---|---|
| Bucket của IBP | Tháng 01/2027 | Khoảng [01/01/2027, 01/02/2027) |
| Time profile | Năm → tháng → tuần → ngày | Phải biết tuần bắt đầu ngày nào và tuần giao tháng xử lý ra sao |
| Lịch | Lịch dương và lịch làm việc nhà máy VN01 | Không đồng nhất ngày lịch với ngày làm việc |
| Múi giờ | Asia/Ho_Chi_Minh | Khai báo cách hiểu timestamp nguồn/đích; không dịch ngày khi trường chỉ mang kiểu date |
| Ý nghĩa ngày | Ngày nhu cầu, ngày nhận hàng, ngày bắt đầu sản xuất | Không thay một loại ngày bằng loại khác |
| Kỳ cố định (*frozen horizon*) | Các kỳ không được chỉnh | Không phát hành đề xuất sửa kỳ đã khóa |

Các nguyên tắc quan trọng:

- **Tổng hợp từ ngày lên tháng:** gộp theo ngày nghiệp vụ đã chuẩn hóa và ranh giới bucket. Khi một tuần nằm trên hai tháng, không gán cả tuần vào một tháng nếu chưa có quy tắc phân bổ.
- **Phân rã từ tháng xuống ngày:** tháng có tổng 720 EA **không xác định** được ngày nào nhận hàng. Cần phân bổ theo lịch nhận, ngày yêu cầu, tỷ trọng nhu cầu, năng lực và lead time đã được phê duyệt; thiếu quy tắc thì dừng phát hành đối tượng cần ngày.
- **Lịch làm việc:** một ngày giao rơi vào ngày nghỉ có thể phải dịch theo lịch nhà máy hoặc lịch vận tải, đồng thời kiểm tra ràng buộc năng lực và ngày chốt.
- **Timestamp và time zone:** quy đổi các mốc thời gian có giờ về múi giờ thống nhất trước khi gộp; phân biệt timestamp với ngày nghiệp vụ. Đặc biệt kiểm tra DST ở khu vực có đổi giờ, dù lịch Việt Nam không áp dụng DST.
- **Granularity khác nhau:** đối tượng lập kế hoạch theo đơn hàng có ngày và ID chứng từ riêng; không ép mọi đơn hàng vào một record key figure theo tháng rồi mất tính truy nguyên.

Một kiểm tra bảo toàn bắt buộc khi phân bổ là **tổng số lượng các bucket đích = số lượng bucket nguồn** sau quy đổi đơn vị và làm tròn có kiểm soát. Tuy nhiên, bảo toàn tổng tháng **chưa đủ** để chứng minh kế hoạch khả thi về ngày.

## 5. Ánh xạ đơn vị đo (UoM): quy đổi theo sản phẩm

IBP có thể lập kế hoạch theo thùng (CS), pallet (PAL) hoặc đơn vị cơ sở (EA), trong khi vật tư trên S/4HANA dùng đơn vị cơ sở và đơn vị thay thế theo master data. Hệ số phải **gắn với vật tư và thời điểm có hiệu lực**. Không thể mặc định một “thùng” của mọi sản phẩm đều giống nhau.

Ví dụ với **MAT-100**:

| Trường | Giá trị | Ý nghĩa |
|---|---:|---|
| Đơn vị cơ sở ERP | EA | Mỗi chiếc |
| Đơn vị kế hoạch IBP | CS | Thùng |
| Quy đổi của MAT-100 | 1 CS = 12 EA | Áp dụng riêng cho MAT-100 |
| Nhu cầu IBP | 100 CS | Trong tháng 01/2027 |
| Nhu cầu sau ánh xạ | 1.200 EA | 100 × 12 |
| Nhu cầu ròng minh họa | 720 EA = 60 CS | Sau khi trừ tồn và receipt hợp lệ |

Thực hành kiểm tra UoM:

1. Đọc đơn vị cơ sở và đơn vị thay thế của **đúng vật tư** từ nguồn dữ liệu chủ được quản trị; kiểm tra mã đơn vị thống nhất giữa hệ thống (kể cả mã kỹ thuật và mã hiển thị).
2. Chuyển về một đơn vị tính chuẩn trước khi cộng/trừ; không cộng 100 CS với 180 EA.
3. Kiểm tra hiệu lực hệ số, độ chính xác thập phân và quy tắc làm tròn theo loại đối tượng. Ví dụ số lượng đặt mua phải tuân thủ bội số lô hoặc quy cách đóng gói nếu nghiệp vụ quy định.
4. Với khối lượng/thể tích, không dùng hệ số vật lý phụ thuộc mật độ, độ ẩm hay quy cách như một phép đổi hằng số nếu dữ kiện chưa đủ.
5. Kiểm tra round-trip khi có thể: 100 CS → 1.200 EA → 100 CS; các sai lệch do làm tròn phải nằm trong ngưỡng đã duyệt.

**Không nhầm đơn vị với tiền tệ.** Nếu trao đổi giá trị doanh thu/chi phí kế hoạch, còn phải ánh xạ loại tiền, tỷ giá, ngày tỷ giá và phạm vi định giá. Một key figure “1.200” không thể được diễn giải là số lượng, giá trị tiền hay capacity chỉ bằng tên trường. Bút toán FI/CO phát sinh theo chứng từ thực thi và cấu hình liên quan; việc chuyển số liệu kế hoạch IBP không tự tạo bút toán kế toán.

## 6. Ánh xạ đối tượng và khóa nghiệp vụ

### 6.1. Dữ liệu chủ

| Đối tượng phục vụ lập kế hoạch | Đối tượng/hệ thống thực thi tương ứng | Điểm cần xác nhận |
|---|---|---|
| **Product** | Material | Mã vật tư, hiệu lực, trạng thái sử dụng, đơn vị cơ sở |
| **Location** | Plant, distribution center hoặc địa điểm logistics được mô hình hóa | Loại địa điểm; không mặc định mọi storage location là một IBP Location |
| **Product–Location** | Cặp Material–Plant, kèm tổ chức/chi tiết nếu cần | Khóa ghép; dữ liệu tồn kho, lead time, chính sách cung ứng |
| **Customer / customer-location** | Sold-to, ship-to, hoặc customer master | Vai trò đối tác, khu vực bán hàng, cấp tổng hợp |
| **Supplier / source of supply** | Supplier/vendor và nguồn cung | Mã nhà cung cấp, điều kiện hiệu lực, tuyến và thời gian cung ứng |
| **Resource, production source, transportation lane** | Work center/capacity, BOM/routing/production-version hoặc tuyến vận tải theo mô hình tích hợp | Năng lực, thời gian, định mức và đối tượng được hệ thống/kiểu lập kế hoạch hỗ trợ |

Ví dụ *crosswalk* do dự án quản trị:

| Khóa nguồn | Khóa trong IBP | Khóa đích thực thi | Chú ý |
|---|---|---|---|
| Material = MAT-100 | Product = PROD-MAT-100 | Material = MAT-100 | Cùng một vật tư nghiệp vụ |
| Plant = VN01 | Location = LOC-VN01 | Plant = VN01 | Nhà máy sản xuất |
| MAT-100 + VN01 | PROD-MAT-100 + LOC-VN01 | MAT-100 + VN01 | Không bỏ chiều Location |
| Supplier = SUP-01 | Supplier = SUP-01 | Supplier = SUP-01 | Phải xét mã theo hệ thống/nguồn, không dựa vào chuỗi trùng nhau |

Trong dữ liệu nhiều công ty, cùng chuỗi “1000” có thể đại diện các thực thể khác nhau. Khóa ánh xạ nên bao gồm **source system + object type + ID + phạm vi tổ chức/role (nếu cần) + valid-from/valid-to**. Trường hợp nhiều khóa nguồn gộp thành một khóa IBP hoặc một khóa IBP tách ra nhiều đích phải có quy tắc hợp lệ và kiểm tra không đếm trùng.

### 6.2. Đối tượng giao dịch và kết quả kế hoạch

| Chiều | Nhóm đối tượng | Ý nghĩa và lưu ý |
|---|---|---|
| ERP/S/4 → IBP | Sales orders, forecast consumption, tồn kho, open purchase orders, production orders, in-transit và xác nhận thực tế | Giữ ID nguồn, trạng thái, ngày, quantity và UoM để cập nhật đúng; loại trừ hủy/đảo khi nghiệp vụ yêu cầu |
| ERP/S/4 → IBP | Material, plant, customer, supplier, BOM/routing, nguồn cung và năng lực | Được chuẩn hóa theo mô hình IBP đang sử dụng; không phải mọi đối tượng đều có mapping trực tiếp 1:1 |
| IBP → ERP/S/4 | Dự báo nhu cầu được phê duyệt | Có thể chuyển sang **planned independent requirements (PIR)** trong kịch bản và giao diện được hỗ trợ; PIR khác sales order |
| IBP → ERP/S/4 | Đề xuất cung ứng/đơn hàng kế hoạch | Chỉ phát hành thành đối tượng như planned order hoặc đề xuất mua theo quy trình tích hợp cụ thể; không tự coi là PO/production order đã được xác nhận |
| Hai chiều/đối soát | Thay đổi, hủy, xác nhận và thực tế thực hiện | Có khóa tham chiếu, phiên bản xử lý, thời điểm và trạng thái để tránh vòng lặp phản hồi |

**Nhận diện đối tượng trước khi gọi giao diện:** demand forecast không phải customer order; supply proposal không phải purchase order; projected stock không phải stock thực tế; capacity plan không phải phiếu xác nhận sản xuất. Với mua hàng, sản xuất, bán hàng và logistics, việc chuyển từ đề xuất sang chứng từ có hiệu lực phụ thuộc workflow, MRP và cấu hình nghiệp vụ bên thực thi.

## 7. Tình huống xuyên suốt: từ nhu cầu IBP đến bản ghi sẵn sàng phát hành

Giả sử dự án có dữ liệu đào tạo sau, không liên quan đến dữ liệu thật:

| Thuộc tính | Giá trị |
|---|---|
| Vật tư và nhà máy | MAT-100 tại VN01 |
| IBP Product–Location | PROD-MAT-100 tại LOC-VN01 |
| Phiên bản được phép xuất | BASE_APPROVED |
| Phiên bản mô phỏng cần chặn | SIM_DEMAND |
| Kỳ kế hoạch | Tháng 01/2027, [01/01/2027, 01/02/2027) |
| Nhu cầu đã duyệt | 100 CS |
| Quy đổi vật tư | 1 CS = 12 EA |
| Tồn khả dụng đầu kỳ (giả định) | 180 EA |
| Lượng nhận chắc chắn trong kỳ (giả định) | 300 EA |
| Giả định tính ròng | Không tồn kho an toàn, không thay đổi nguồn cung khác, số liệu cùng phạm vi nhà máy/kỳ |

**Bước 1 — Chọn phiên bản:** bản ghi BASE_APPROVED được xét xử lý; cùng dữ liệu từ SIM_DEMAND bị loại khỏi outbound dù có timestamp mới hơn.

**Bước 2 — Chuẩn hóa khóa:** ánh xạ PROD-MAT-100 → MAT-100 và LOC-VN01 → VN01. Tra cứu cặp Material–Plant hợp lệ; không sử dụng bản ghi nếu khóa hoặc hiệu lực bị thiếu.

**Bước 3 — Chuẩn hóa kỳ và UoM:** “01/2027” thành khoảng ngày rõ ràng; 100 CS × 12 = **1.200 EA**. Phải ghi rõ 1.200 EA là **demand forecast** của kỳ, không phải đơn đặt hàng đã nhận.

**Bước 4 — Đối chiếu cung cầu minh họa:**

~~~text
Nhu cầu tháng 01/2027               = 100 CS x 12 = 1.200 EA
Tồn khả dụng đầu kỳ                 =                180 EA
Lượng nhận chắc chắn trong kỳ       =                300 EA
Thiếu hụt ròng theo tổng tháng      = 1.200 - 180 - 300 = 720 EA
Tương đương                         = 720 / 12 = 60 CS
~~~

Đây là phép cân đối **theo tổng tháng**, chưa kiểm tra ngày phát sinh nhu cầu so với ngày nhận 300 EA. Nếu receipt đến cuối tháng còn demand đến đầu tháng, 720 EA không đủ để kết luận khả thi. Cần chạy kiểm tra thời gian, năng lực, lead time, tồn kho an toàn và các ràng buộc của mô hình trước khi phát hành kế hoạch cung ứng.

**Bước 5 — Chọn đúng loại outbound:**

- Nếu nghiệp vụ là **đồng bộ dự báo** và S/4HANA hỗ trợ tiếp nhận PIR cho vật tư/nhà máy theo chiến lược hoạch định đã cấu hình, giá trị ứng viên là **1.200 EA nhu cầu tháng 01/2027**.
- Nếu nghiệp vụ là **phát hành đề xuất cung ứng**, giá trị tính ròng sơ bộ **720 EA** chỉ là đầu vào kiểm tra. Muốn tạo chứng từ theo ngày phải chọn đối tượng đích được hỗ trợ và có ngày, quy tắc lô, nguồn cung, lịch và phê duyệt cụ thể.
- Không được tự lấy 720 EA thành một purchase order, hoặc đồng thời gửi 1.200 EA như nhu cầu và như cung ứng. Mỗi interface cần định nghĩa ý nghĩa nghiệp vụ riêng.

Ví dụ bản ghi trung gian sau **không phải payload API SAP**; nó minh họa bản ghi demand đã vượt qua kiểm tra version, khóa, kỳ và UoM:

~~~yaml
sourceSystem: SAP_IBP
sourceVersionForAudit: BASE_APPROVED
businessObject: APPROVED_DEMAND_FORECAST
targetObjectCandidate: PIR
material: MAT-100
plant: VN01
periodStart: 2027-01-01
periodEndExclusive: 2027-02-01
quantity: 1200
unit: EA
approvalState: APPROVED
~~~

Một bản ghi SIM_DEMAND có cùng material, plant và kỳ phải trả về trạng thái **NOT_RELEASED_VERSION** trong kết quả kiểm tra, tuyệt đối không tạo hoặc sửa chứng từ thực thi. Với bản ghi được duyệt, vẫn phải xác định giao diện đích có hỗ trợ *targetObjectCandidate* và quy tắc ngày/nhu cầu tương ứng trước khi gửi.

Nếu công ty duyệt quy tắc chia **720 EA** cung ứng thành 240 EA cần nhận ngày 11/01/2027 và 480 EA ngày 25/01/2027, tổng vẫn bằng 720 EA. Đây chỉ là ví dụ **phân bổ do nghiệp vụ bổ sung**, không suy ra được từ bucket tháng hay từ hệ số UoM. Phải kiểm tra lịch làm việc và khả năng đáp ứng hai ngày đó.

## 8. Thiết kế tích hợp và đối soát

Một cấu hình trao đổi đủ tin cậy thường có các bước sau:

1. **Lập danh mục luồng:** chỉ rõ từng inbound/outbound, loại đối tượng, điều kiện kích hoạt, chủ sở hữu và hệ thống nguồn sự thật. Chốt mô hình time-series hay order-based và giao diện SAP thực tế được hỗ trợ.
2. **Định nghĩa khóa tự nhiên:** loại đối tượng + hệ thống nguồn + material + plant/location + khách hàng/nhà cung cấp nếu có + khoảng kỳ/ngày + đối tượng gốc; chọn thêm version và revision phù hợp. Với chứng từ đã có ID, giữ external reference để update/cancel đúng bản ghi.
3. **Tách ba lớp xử lý:** dữ liệu nhận nguyên bản → bản ghi đã chuẩn hóa, được kiểm tra → yêu cầu phát hành được phê duyệt. Giữ log chuyển đổi, không chỉ lưu số lượng cuối.
4. **Kiểm tra trước gửi:** version, hiệu lực master, khóa ghép, lịch, UoM, độ chính xác, trạng thái, hạn mức thời gian, đối tượng đích. Thiếu một điều kiện bắt buộc thì cách ly với mã lỗi.
5. **Gửi và nhận phản hồi:** dùng cơ chế retry/idempotency của giao diện tích hợp; phân biệt lỗi kết nối, lỗi validate, lỗi nghiệp vụ và đích đã nhận nhưng chưa xử lý xong. Không tự coi HTTP/transport success là chứng từ được hạch toán hoặc chấp nhận.
6. **Đối soát sau gửi:** nguồn IBP ↔ staging ↔ ID/trạng thái đích, số lượng, UoM, ngày, material–plant, phiên bản được duyệt và revision. Có cơ chế phát hiện bản ghi thiếu, trùng, bị hủy và sai lệch số.

Ví dụ một khóa phục vụ **nhận biết bản ghi nguồn** có thể ghép source-system, object-type, product, location, period, version và revision. Khi gửi lại cùng request đã được chấp nhận, lớp tích hợp phải phát hiện retry để không tạo trùng. Khi revision mới thực sự thay thế nhu cầu cũ, cần chính sách **update/replace** và tham chiếu chứng từ đích; không mặc định cứ thêm bản ghi mới.

Khi chuyển dữ liệu giữa các phân hệ, cần phân biệt số kế hoạch và số thực tế: dự báo bán hàng, yêu cầu cung ứng, tồn kho và capacity có thể tạo các số khác nhau tại cùng material–plant–kỳ mà **không phải lỗi**. Chỉ so sánh sau khi đồng nhất định nghĩa key figure, nguồn, thời điểm chụp, trạng thái chứng từ và đơn vị. Với FI/CO, đối chiếu các giá trị kế hoạch chi phí (nếu triển khai) với phát sinh thực tế theo kỳ/tài khoản/cost object tương ứng, không kết luận số tiền phải khớp trực tiếp với một số lượng IBP.

### Ma trận kiểm thử tối thiểu

| Tình huống | Đầu vào/điều kiện | Kết quả mong đợi |
|---|---|---|
| Phiên bản chưa duyệt | SIM_DEMAND, số mới nhất | Chặn outbound, không tạo/update chứng từ |
| Phiên bản đã duyệt | BASE_APPROVED, kỳ nằm trong phạm vi phát hành | Cho qua kiểm tra version và tiếp tục kiểm tra khác |
| Quy đổi hợp lệ | MAT-100, 100 CS, 1 CS = 12 EA | 1.200 EA |
| Thiếu tỷ lệ quy đổi | MAT-200 không có UoM mapping | Cách ly, yêu cầu sửa master; không tự đoán |
| Sai khóa tổ chức | Product có nhưng không có Product–Location VN01 | Cách ly, không gửi sang plant khác |
| Tuần giao hai tháng | Weekly bucket chồng ranh giới tháng | Phân bổ theo dữ liệu ngày/quy tắc được duyệt, không đếm trùng |
| Chỉ có tổng tháng nhưng đích đòi ngày | 720 EA của tháng, chưa có ngày nhận | Không tự tạo ngày; chờ quy tắc/phương án supply chi tiết |
| Gửi lại do lỗi mạng | Cùng external key và revision | Không tạo bản ghi đích trùng; tra cứu trạng thái xử lý |
| Gửi revision mới | Kế hoạch được duyệt đã thay đổi | Update/replace theo hợp đồng, có dấu vết trước–sau |
| Chứng từ đích bị từ chối | Lỗi chiến lược MRP, lịch, UoM hay master | Có mã lỗi và object ID để sửa, retry và đối soát |

## 9. Tự kiểm tra tình huống

**Câu 1.** IBP chứa BASE_APPROVED = 100 CS và SIM_DEMAND = 130 CS cho MAT-100/VN01, tháng 01/2027. Chỉ BASE_APPROVED được duyệt. Số lượng dự báo đủ điều kiện xuất theo đơn vị EA là bao nhiêu?

**Câu 2.** Từ số lượng ròng 720 EA của tháng 01/2027, có thể tự tạo một planned order vào ngày 01/01/2027 không? Cần kiểm tra thông tin gì?

**Câu 3.** Khi đối soát thấy IBP là 100 CS, ERP là 1.200 EA và một giao dịch khác là 100 EA, có thể kết luận dòng nào sai ngay không?

<details>
<summary>Đáp án tự đối chiếu</summary>

1. **1.200 EA** (100 × 12). SIM_DEMAND bị chặn dù tương đương 1.560 EA; điều kiện phát hành là phiên bản được duyệt.
2. **Không.** Tổng tháng không suy ra ngày. Phải xác định loại chứng từ và giao diện hỗ trợ, lịch nhà máy, ngày nhu cầu, lead time, nguồn cung, lot size, frozen horizon và phê duyệt phát hành.
3. **Chưa thể.** 100 CS và 1.200 EA có thể tương đương với MAT-100, còn 100 EA có thể là một phần khác của nghiệp vụ. Cần so object type, ngày, plant, status, UoM, key figure và ID nguồn trước khi kết luận.

</details>

## 10. Ghi nhớ khi kiểm chứng SAP Functional

Một bản ghi “đủ để thực thi” phải trả lời đồng thời: **phiên bản nào được duyệt**, **kỳ/ngày nào**, **bao nhiêu theo đơn vị nào**, **của vật tư–địa điểm nào**, **trở thành đối tượng nghiệp vụ nào** và **được cập nhật/đối soát ra sao**. Cách kiểm chứng hiệu quả là theo dõi một bản ghi qua toàn bộ chuỗi: nguồn IBP → ánh xạ version/time/UoM/key → giao diện → object ID/status trong S/4HANA → phản hồi cho kế hoạch kỳ tiếp theo. Mọi khác biệt phải được giải thích bằng quy tắc kinh doanh có thể kiểm tra, thay vì chỉ làm cho hai con số nhìn giống nhau.
