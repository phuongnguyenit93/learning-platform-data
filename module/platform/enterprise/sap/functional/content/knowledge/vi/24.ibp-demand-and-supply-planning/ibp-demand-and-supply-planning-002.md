# Thiết lập planning area, planning level, key figure, time profile và master data theo mô hình IBP được chọn

## 1. Mục tiêu và phạm vi

Trong SAP Integrated Business Planning (SAP IBP), một kế hoạch cung – cầu chỉ đáng tin khi **mô hình dữ liệu**, **chu kỳ thời gian**, **cấp độ lập kế hoạch**, **chỉ tiêu** và **dữ liệu chủ** khớp với nhau. Ví dụ: nhu cầu được dự báo theo khách hàng và sản phẩm, còn tồn kho được quản lý theo sản phẩm và địa điểm. Nếu cấu hình không thể nối hai góc nhìn này, kết quả có thể trống hoặc sai dù dữ liệu đầu vào trông hợp lệ.

Bài học thuộc mảng **SAP_FUNCTIONAL**: cấu hình và kiểm chứng quy trình nghiệp vụ trên SAP, đối chiếu dữ liệu chủ và chứng từ xuyên các phân hệ. Ở đây, trọng tâm là mô hình **time-series-based demand and supply planning** trong SAP IBP và cách đối chiếu với dữ liệu bán hàng, mua hàng, sản xuất, kho và logistics từ SAP S/4HANA hoặc hệ thống nguồn. SAP IBP tạo kế hoạch; việc phát sinh đơn mua hàng, lệnh sản xuất, xuất nhập kho hay bút toán FI/CO là các bước nghiệp vụ riêng tại hệ thống thực thi.

Sau bài học, người học có thể:

1. Chọn mô hình SAP IBP phù hợp, sao chép planning area mẫu mà vẫn giữ các phụ thuộc cần thiết.
2. Thiết kế time profile, master data type (MDT), planning area, planning level và key figure có quan hệ rõ ràng.
3. Nạp một bộ dữ liệu mẫu, kích hoạt mô hình, kiểm tra planning object và đối chiếu giá trị ở nhiều cấp độ.
4. Phân biệt lỗi cấu hình với lỗi dữ liệu nguồn và ghi lại bằng chứng kiểm thử.

**Phạm vi thực hành:** sử dụng bản sao mô hình `SAPIBP1` (Unified Planning Area), chọn phần **Demand Planning** và **Sales and Operations Planning and Supply Planning**. Đây là bài thực hành **lập kế hoạch cung ứng dựa trên chuỗi thời gian**, không phải cấu hình Order-Based Planning (OBP). Tên đối tượng `Z...`, mã sản phẩm và số liệu trong bài chỉ là dữ liệu giả định; kiểm tra ID trùng trước khi tạo trên tenant.

## 2. Mô hình nghiệp vụ được chọn

Giả sử một doanh nghiệp phân phối thành phẩm `FG-100` từ nhà máy `PLANT-BD` đến trung tâm phân phối `DC-HCM` để phục vụ khách hàng `CUST-HCM`. Nhà máy dùng nguyên liệu `RM-010` để sản xuất `FG-100`. Nhóm lập kế hoạch dự báo lượng cầu theo **Customer × Product × Week**, sau đó đánh giá nguồn cung, tồn kho và khả năng sản xuất theo **Product × Location × Week**.

```mermaid
flowchart LR
    S4["Dữ liệu nguồn: vật tư, khách hàng, nhà máy, BOM, kho, doanh số"]
    MDT["Master data: Product, Location, Customer, nguồn cung"]
    TP["Time profile: technical week / month / quarter"]
    PA["Planning area: ZIBPDS"]
    PL["Planning levels: Customer–Product; Product–Location"]
    KF["Key figures: nhu cầu, nhập, sản xuất, tồn kho"]
    RUN["Demand & Supply planning"]
    CHECK["Đối chiếu năng lực, nhu cầu, tồn kho, dữ liệu nguồn"]
    S4 --> MDT
    MDT --> PA
    TP --> PA
    PA --> PL --> KF --> RUN --> CHECK
```

Các lớp của mô hình có vai trò khác nhau:

| Lớp | Câu hỏi nghiệp vụ trả lời | Đầu ra cấu hình |
|---|---|---|
| Time profile | Lập kế hoạch theo ngày, tuần, tháng nào? Các kỳ liên hệ ra sao? | Cấu trúc kỳ, ngày bắt đầu/kết thúc và thời gian kế hoạch. |
| Master data type / attribute | Sản phẩm, khách hàng, địa điểm, tuyến cung ứng, nguồn sản xuất là gì? | Khóa định danh và quan hệ dữ liệu chủ. |
| Planning area | Tập dữ liệu, phạm vi ứng dụng và phiên bản nào cùng tham gia kế hoạch? | Mô hình lập kế hoạch được kích hoạt. |
| Planning level | Một giá trị được xác định duy nhất bởi tổ hợp chiều nào? | Các **root attributes** và thuộc tính suy dẫn. |
| Key figure | Đo hoặc tính gì? Lưu ở cấp độ nào? Gộp/phân bổ ra sao? | Chỉ tiêu lưu trữ, tính toán, đầu vào/đầu ra thuật toán. |
| Planning object | Có tổ hợp khóa hợp lệ nào để gắn các giá trị kế hoạch? | Ví dụ `FG-100 × DC-HCM` cho tồn kho hoặc `FG-100 × CUST-HCM` cho nhu cầu. |

Một **planning object** được xác định bằng tổ hợp root attributes của planning level (không kể kỳ khi nói về đối tượng). Có dữ liệu chủ hợp lệ **chưa chắc** đã có planning object cho mọi tổ hợp. Cần kiểm tra cách đối tượng được tạo khi nạp key figure, tạo thủ công hay từ quy trình lập kế hoạch.

## 3. Chuẩn bị môi trường và quy ước

**Điều kiện tiên quyết:**

- Có tenant SAP IBP cho cấu hình/thực hành và quyền thích hợp đối với các ứng dụng `Sample Model Entities`, `Planning Areas`, `Time Profiles`, `Master Data Types`, `Data Integration Jobs`, `Application Jobs`; người kiểm chứng cần quyền xem hoặc chỉnh sửa planning view.
- Chọn một phạm vi thử nghiệm tách khỏi kế hoạch sản xuất thực tế, xác định đơn vị đo `EA` (cái), múi giờ và lịch làm việc.
- Biết dữ liệu tham chiếu ở S/4HANA: material/product ID, plant/storage-location mapping, customer, BOM/routing, lead time, nguồn mua/cung ứng, on-hand inventory. Không giả định các hệ thống dùng chung mã nếu chưa có quy tắc mapping.
- Xác định kỳ dự báo, phạm vi lịch sử và kỳ chạy supply planning trước khi mở rộng dữ liệu.

| Thành phần thử nghiệm | Giá trị minh họa | Ghi chú |
|---|---|---|
| Planning area đích | `ZIBPDS` | ID minh họa, giữ riêng với `SAPIBP1` mẫu. |
| Planning area nguồn | `SAPIBP1` | Bản mẫu tích hợp Demand và Supply của SAP. |
| Time profile đích | `9001001` | ID số minh họa; chọn ID chưa dùng trên tenant. |
| Prefix MDT sao chép | `ZD` | Ví dụ về tiền tố riêng cho đối tượng copy. |
| Phạm vi thời gian kiểm thử | 2027-W01 đến 2027-W04 | Bốn tuần ISO bắt đầu từ 04/01/2027. |
| Đơn vị đo cơ sở | `EA` | Cần khai báo/chuyển đổi nếu nguồn dùng thùng, hộp, kg… |
| Phiên bản | Phiên bản thử nghiệm có sẵn trong bản sao | Kiểm tra tên phiên bản thực tế, không tự suy đoán ID. |

**Lựa chọn SAPIBP1:** bản mẫu này chứa đối tượng hỗ trợ Demand Planning và time-series-based Supply Planning. Trong `Sample Model Entities`, nên dùng **Create New by Partial Copy** nếu tenant cung cấp, chọn đúng các nhóm ứng dụng cần thiết để hạn chế mô hình dư thừa. `Create New with Dependencies` là phương án sao chép đầy đủ khi thực sự cần. Với thuật toán Supply Planning của SAP, **không đổi tùy tiện technical ID của key figure, attribute hoặc quan hệ bắt buộc**; các thuật toán kỳ vọng những định danh kỹ thuật cụ thể.

## 4. Thiết lập time profile

### 4.1. Thiết kế các mức thời gian

Trong `Time Profiles`, xem time profile được sao chép cùng `ZIBPDS`. Giữ cấu trúc tương thích với mẫu, thường gồm ngày, **technical week**, tháng, quý, năm và các mức tuần lịch nếu cần cho báo cáo hoặc thuật toán. Technical week giúp ánh xạ giữa tuần lịch và tháng khi một tuần kéo qua hai tháng. Không tự dựng quan hệ đơn giản `calendar week → month` nếu một tuần cắt qua ranh giới tháng.

| Mức | Mục đích | Ví dụ sử dụng |
|---|---|---|
| Day | Chi tiết lịch và các quy tắc tính trọng số ngày. | Quy đổi working days, thời gian giao hàng. |
| Technical week | Mức lưu trữ chi tiết theo mô hình mẫu ở nhiều supply key figures. | Phân bổ nhu cầu khi ranh giới tháng chia cắt tuần. |
| Calendar week | Mức có thể chọn khi chạy và xem kế hoạch theo tuần. | Demand/Supply review từng tuần. |
| Month | Tổng hợp cân đối trong cuộc họp S&OP. | Tổng lượng cầu, sản xuất, thiếu hụt theo tháng. |
| Quarter / Year | Theo dõi mục tiêu trung và dài hạn. | Tổng hợp S&OP và ngân sách công suất. |

Bộ kỳ kiểm thử minh họa, tất cả đều thuộc tháng 01/2027:

| Tuần ISO | Bắt đầu | Kết thúc | Nhãn thực hành |
|---|---|---|---|
| 2027-W01 | 04/01/2027 | 10/01/2027 | `W01` |
| 2027-W02 | 11/01/2027 | 17/01/2027 | `W02` |
| 2027-W03 | 18/01/2027 | 24/01/2027 | `W03` |
| 2027-W04 | 25/01/2027 | 31/01/2027 | `W04` |

### 4.2. Thao tác cấu hình

1. Mở `Sample Model Entities` và sao chép planning area nguồn, chọn ID time profile đích khi tạo bản sao. Xác nhận time profile mới hiện trong `Time Profiles`.
2. Trong `Time Profiles`, đối chiếu cấp thời gian, kiểu kỳ, quan hệ cha–con, khoảng thời gian hiệu lực; sửa chỉ khi có yêu cầu nghiệp vụ được xác nhận. Giữ đủ kỳ quá khứ phục vụ lịch sử bán và đủ kỳ tương lai cho forecast, lead time, supply.
3. Chạy kiểm tra và **Activate** time profile nếu chưa hoạt động; xử lý lỗi về hierarchy, loại kỳ hoặc khoảng thời gian.
4. Tạo **time periods** bằng job `Create Time Periods for Time Profiles` trong `Application Jobs`, hoặc lấy template và nạp qua `Data Integration Jobs` nếu tenant yêu cầu. Kích hoạt time profile **không tự bảo đảm** các bản ghi period đã được tạo.
5. Kiểm tra W01–W04 tồn tại, ngày đầu/cuối đúng và có mapping hợp lệ lên tháng 01/2027. Xác nhận khoảng thời gian của planning area bao phủ các kỳ.

**Lưu ý:** storage level, display level và run level của key figure có thể khác nhau. Ví dụ dữ liệu lưu ở technical week, planner xem ở month, thuật toán chạy ở calendar week. Hệ thống phải tổng hợp/phân bổ giữa các mức này; lead time và offset được diễn giải theo mức thời gian dùng khi chạy thuật toán.

## 5. Thiết lập master data và quan hệ cung ứng

### 5.1. Xác định master data type, attribute và khóa

MDT **simple** lưu đối tượng cơ bản; MDT **compound** mô tả kết hợp/quan hệ các đối tượng; một số trường hợp dùng reference hoặc external MDT theo cấu hình. Khi dùng bản sao SAPIBP1, ưu tiên các MDT và attribute có sẵn. Bảng dưới đây dùng **tên nghiệp vụ** để thiết kế, không phải khẳng định technical ID trong mọi bản sao.

| MDT / nhóm nghiệp vụ | Khóa chính hoặc tổ hợp khóa | Dữ liệu mẫu và ý nghĩa |
|---|---|---|
| Product | Product ID | `FG-100` (thành phẩm), `RM-010` (nguyên liệu); có mô tả và base UoM. |
| Location | Location ID | `PLANT-BD` (nhà máy), `DC-HCM` (trung tâm phân phối). |
| Customer | Customer ID | `CUST-HCM` (khách hàng/nhóm khách hàng). |
| Location Product | Product ID + Location ID | `FG-100@PLANT-BD`, `FG-100@DC-HCM`, `RM-010@PLANT-BD`. |
| Customer Source / Source Customer | Product, Customer và thuộc tính nguồn theo MDT mẫu | Khách `CUST-HCM` được phục vụ `FG-100` từ `DC-HCM`. |
| Transport Source / Source Location | Product, nơi gửi, nơi nhận, source ID (theo mẫu) | `FG-100` chuyển `PLANT-BD → DC-HCM`. |
| Production Source | Location, output product, source ID | Nguồn sản xuất `FG-100` tại `PLANT-BD`. |
| Production Source Item | Production source, component product | `RM-010` dùng 1 EA cho mỗi 1 EA `FG-100`. |
| Resource / Production Resource | Resource ID, Location và production source theo mẫu | `LINE-01` tại `PLANT-BD`; dùng 1 giờ/EA thành phẩm. |

Cấu hình các khóa tương ứng trong `Master Data Types`, đánh dấu **key attributes**, thuộc tính bắt buộc, mô tả và kiểm tra tham chiếu khi cần. Quan hệ compound phải trỏ đến bản ghi simple tương ứng. Ví dụ, không thể nạp `FG-100@DC-HCM` trước khi `FG-100` và `DC-HCM` tồn tại nếu MDT có ràng buộc tham chiếu tương ứng.

Những thuộc tính thường cần đối chiếu:

- `PRDID`, `LOCID`, `CUSTID`: mã sản phẩm, địa điểm, khách hàng;
- `PRDFAMILY`, `REGION`: chiều phân tích suy ra từ Product/Location;
- `SOURCEID`, `RESID` và mã thành phần: dùng khi mô hình có sản xuất, nguồn cung, công suất;
- `UOM`, loại quy đổi UoM, lead time, validity dates, tỷ trọng nguồn, hiệu suất và lịch năng lực: tùy đối tượng SAPIBP1 được sao chép.

Tên attribute trong tenant có thể mang prefix và cách định danh riêng. **Lấy technical ID thật từ cấu hình SAPIBP1 bản sao**, không đổi tên hay tạo attribute “gần giống” rồi kỳ vọng supply algorithm tự nhận diện.

### 5.2. Bộ dữ liệu master mẫu

| Đối tượng | Giá trị thiết kế |
|---|---|
| Product | `FG-100`: Thành phẩm A, `EA`; `RM-010`: Nguyên liệu B, `EA`. |
| Location | `PLANT-BD`: Plant Bình Dương; `DC-HCM`: DC TP.HCM. |
| Customer | `CUST-HCM`: Khách hàng khu vực TP.HCM. |
| Location Product | `FG-100` tại plant và DC; `RM-010` tại plant. |
| Customer source | `FG-100` của `CUST-HCM` lấy từ `DC-HCM`, tỷ lệ phân bổ 100% trong kỳ thử. |
| Transport lane | `FG-100`: `PLANT-BD → DC-HCM`; lead time đặt **0 kỳ cho bài kiểm thử cô lập**. |
| Production source | `FG-100` tại `PLANT-BD`; sản lượng tối đa minh họa 200 EA/tuần khi không có ràng buộc khác. |
| BOM / component | 1 EA `RM-010`/1 EA `FG-100`; không có hao hụt trong bài. |
| Resource | `LINE-01`: 200 giờ/tuần, giả định 1 giờ/EA; đủ công suất với các kỳ ví dụ. |
| Validity | Quan hệ sourcing và sản xuất có hiệu lực đủ 04/01–31/01/2027. |

Giả định lead time bằng 0 chỉ nhằm làm phép thử số học dễ kiểm chứng. Khi triển khai thực tế phải lấy lead time vận chuyển, sản xuất, mua hàng, lịch nghỉ và định mức BOM/routing đã phê duyệt từ nguồn; đổi lead time có thể làm kế hoạch nhận hàng dịch sang kỳ khác. Nếu chưa cấu hình nguyên liệu, BOM hoặc resource, chỉ thử bài toán **một cấp** với nguồn cung không ràng buộc, và ghi rõ phạm vi; không coi đó là kiểm thử đầy đủ năng lực sản xuất.

### 5.3. Chuẩn hóa và đối chiếu dữ liệu chủ

Đối chiếu bản ghi ở S/4HANA hoặc nguồn:

| Trường nguồn điển hình | Trường/đối tượng SAP IBP | Quy tắc kiểm chứng |
|---|---|---|
| Material / Product | Product ID, base UoM | Không mất zero ở đầu mã; đồng nhất loại và đơn vị đo. |
| Plant / Distribution Center | Location ID | Có mapping duy nhất, phân biệt plant với DC. |
| Business Partner / Customer | Customer ID | Mapping mã khách hàng hoặc nhóm khách hàng có chủ đích. |
| BOM, production version/routing | Production Source, Item, Resource | Đúng hiệu lực, component quantity, sản lượng, công suất. |
| Stock on hand | Tồn đầu kỳ theo Product–Location | Loại stock (khả dụng, blocked, quality) được xác định nhất quán. |
| Purchasing / stock transport sourcing | Source / Lane và lead time | Đúng điểm gửi/nhận, ưu tiên nguồn, đơn vị thời gian, hiệu lực. |
| Sales orders / history / forecast | Key figures về nhu cầu | Tránh tính trùng cùng một nhu cầu giữa order và forecast. |

Sai lệch đơn vị đo hoặc chuyển đổi địa điểm khiến số lượng hợp lý ở đơn vị này trở thành sai hoàn toàn ở đơn vị khác. Nếu doanh nghiệp kế hoạch theo tiền tệ hay giá thành, cần thêm quy đổi tiền tệ và phương pháp tính giá riêng; không lấy tổng số lượng làm giá trị tài chính.

## 6. Tạo planning area và planning level

### 6.1. Sao chép và kiểm tra planning area

1. Mở `Sample Model Entities`, chọn `SAPIBP1`, thực hiện **Create New by Partial Copy** nếu được hỗ trợ.
2. Chọn hai nhóm **Demand Planning** và **Sales and Operations Planning and Supply Planning**; nhập planning area `ZIBPDS`, time profile `9001001` và prefix MDT `ZD` (hoặc mã hợp lệ khác không trùng).
3. Trong `Planning Areas`, kiểm tra đối tượng sao chép: time profile, master data types, attributes, key figures, planning levels, versions và các profile/operator liên quan. Xem tùy chọn **Time-Series-Based Supply Planning** có được bật theo mô hình đã chọn.
4. Kiểm tra phạm vi thời gian, horizon, unit of measure và ý nghĩa input/output của các key figure liên quan đến supply. Không đổi tên những technical ID bắt buộc của operator.
5. Chỉ tạo mới đối tượng bổ sung nếu mô hình mẫu thiếu yêu cầu cụ thể; với thay đổi tới root attributes hoặc key figure đang có dữ liệu, đánh giá ảnh hưởng trước khi kích hoạt lại.

### 6.2. Root và non-root attributes

**Planning level** quy định độ hạt. Root attributes cùng time attribute tạo nên khóa của ô dữ liệu; non-root attributes là thông tin mô tả được suy ra từ master data để lọc/tổng hợp.

| Planning level minh họa | Root attributes | Non-root có thể suy ra | Key figure dùng |
|---|---|---|---|
| `WKPRODCUST` | Time period mức tuần + `PRDID` + `CUSTID` | Product family từ `PRDID` | `CONSENSUSDEMAND` (nhu cầu khách hàng). |
| `WKPRODLOC` | Time period mức tuần + `PRDID` + `LOCID` | Product family; vùng của Location | `INDEPENDENTDEMAND` nếu dùng nhu cầu độc lập theo location; `PROJECTEDINVENTORY`, các chỉ tiêu supply tương ứng mẫu. |
| Level nguồn vận chuyển | Time period + product + ship-from/ship-to hoặc source ID theo mẫu | Mô tả nguồn, vùng | Luồng cung ứng/vận chuyển theo cấu hình thuật toán. |
| Level resource | Time period + resource/location theo mẫu | Nhóm nguồn lực | Công suất khả dụng và tiêu thụ công suất. |

Tên các level có thể thay đổi theo bản mẫu/phiên bản; `WKPRODCUST` và `WKPRODLOC` ở đây dùng để minh họa các chiều quen thuộc trong SAPIBP1. Khi tạo level mới, chọn chính xác **time profile level** làm root thay vì sao chép nguyên chữ “Week”. Với stored key figure phụ thuộc thời gian, base planning level thường phải có **đúng một** root time level và ít nhất một root không phải thời gian; không dùng non-root attribute như một dimension khóa khi dữ liệu thực sự cần tách theo thuộc tính đó.

**Ví dụ khác biệt:**

- `CONSENSUSDEMAND` cho `FG-100 × CUST-HCM × W01` = **120 EA**, chưa gắn một location cụ thể. Source Customer giúp thuật toán biết khách hàng được phục vụ từ đâu.
- Tồn kho `PROJECTEDINVENTORY` cho `FG-100 × DC-HCM × W01` = **20 EA** ở cuối tuần. Không gắn customer vào tồn kho vì cùng một lượng tồn có thể phục vụ nhiều khách hàng.
- `PRDFAMILY` có thể hiển thị ở cả hai góc nhìn nhưng thường không phải root, vì đã suy ra từ `PRDID`.

Nếu cần phân biệt hai hợp đồng của cùng khách hàng/sản phẩm, mô hình hiện tại chưa có chiều hợp đồng; phải đánh giá thêm root attribute phù hợp và cách xử lý dữ liệu nguồn, không dùng non-root để phân biệt hai bản ghi có cùng khóa.

## 7. Cấu hình key figure và phép tổng hợp

### 7.1. Vai trò key figure

| Chỉ tiêu | Loại nghiệp vụ | Độ hạt điển hình | Quy tắc cần kiểm tra |
|---|---|---|---|
| Historical Sales / Statistical Forecast | Đầu vào hoặc kết quả demand planning, tên theo bản sao | Thường Customer–Product–Time hoặc mức forecast đã thiết kế | Mã chiều, đơn vị và kỳ lịch sử khớp; phân loại actual/forecast rõ ràng. |
| `CONSENSUSDEMAND` | Input customer demand cho supply | Customer–Product–Time | **SUM** qua khách hàng/sản phẩm; phân bổ theo thời gian đúng trọng số. |
| `INDEPENDENTDEMAND` | Input independent demand tại location | Product–Location–Time | Dùng cho nhu cầu độc lập, không tính lại cùng nhu cầu đã có ở Customer Demand. |
| `PRODUCTION` | Kết quả sản xuất theo thuật toán/mô hình supply | Phụ thuộc level cấu hình từ mẫu | Kiểm tra nguồn sản xuất, năng lực và thành phần. |
| `RECEIPT` | Kết quả nhận hàng/cung ứng | Phụ thuộc level cấu hình từ mẫu | Đối chiếu lane, lead time và lượng vào kho. |
| `PROJECTEDINVENTORY` | Kết quả tồn kho dự kiến | Product–Location–Time | Giá trị **tồn cuối kỳ**; không cộng dồn như một luồng lượng. |

Stored key figure có **base planning level** để ghi giá trị; calculated key figure lấy giá trị từ biểu thức/chuỗi tính. Một key figure có thể kết hợp hành vi stored và calculated theo cấu hình. Xem trong `Planning Areas → Key Figures`: ID, base planning level, type, editability, input/output đối với supply, aggregation mode, disaggregation mode, UoM và calculation graph.

### 7.2. SUM, thời điểm cuối kỳ và disaggregation

Phân biệt hai loại số đo:

- **Flow (lượng trong kỳ):** nhu cầu, nhận hàng, sản xuất. Cộng nhu cầu 4 tuần thành 1 tháng bằng phép **SUM** khi các tuần được ánh xạ đúng.
- **Stock (số dư tại một thời điểm):** tồn kho cuối tuần. Tồn kho cuối tháng phải dựa trên **kỳ cuối cùng** theo thiết kế tính toán SAP IBP (ví dụ phép last-period aggregation trong sample), không lấy tổng tồn cuối của các tuần.

Công thức nghiệp vụ để tự kiểm chứng, **không phải cú pháp để dán trực tiếp vào trường calculation**:

```text
NhuCau_Thang = Tong(NhuCau_CacKyThuocThang)
TonCuoiKy[t] = TonCuoiKy[t-1] + NhanHang[t] - NhuCauDuocGiao[t]
TonCuoiThang = TonCuoiKy[ky_cuoi_cung_cua_thang]
```

Khi chuyển từ month xuống technical week, cấu hình **disaggregation** và **period weight factor** quyết định phân bổ. Đối với nhiều key figure lượng của supply operator, SAP dùng policy `PeriodWeight`; việc chọn aggregation/disaggregation trong cấu hình phải phù hợp với chính sách của operator. Không áp dụng chung tỷ lệ phân bổ cho chỉ tiêu giá, tỷ lệ phần trăm, tồn kho hoặc lead time.

**Quy tắc tránh đếm trùng:** bài thực hành chính dùng `CONSENSUSDEMAND` của `CUST-HCM` cho `FG-100`, có Source Customer phục vụ từ DC. `INDEPENDENTDEMAND` là một **phương án thay thế** cho bài thử không phân rã theo khách hàng; không nạp lại 120 EA tại DC thành independent demand nếu nó biểu diễn cùng nhu cầu 120 EA đã nạp ở customer.

### 7.3. Kiểm tra logic khi thêm key figure

Trước khi tạo hoặc sửa một key figure, trả lời đủ sáu câu hỏi: chỉ tiêu có mang đơn vị gì, base level là đâu, có được ghi trực tiếp không, cần SUM/AVG/LAST khi tổng hợp không, cần phân bổ thế nào khi người dùng chỉnh ở mức tháng, và operator có yêu cầu technical ID/cấu trúc riêng không?

Ví dụ nhu cầu thực tế theo `Product × Customer × Week` phải tồn tại ở đúng base level trước khi hiển thị lên nhóm Product Family. Không cố dùng biểu thức hiển thị `@REQUEST` để “sửa” lỗi dữ liệu không tồn tại ở level lưu trữ.

## 8. Thứ tự kích hoạt và nạp dữ liệu

### 8.1. Kích hoạt cấu hình

1. Chạy **Check / Check with Dependencies** và xem `Application Logs`; giải quyết lỗi ở time profile, MDT, planning level, key figure và công thức.
2. Kích hoạt theo thứ tự **Time Profiles → Master Data Types → Planning Areas**; hoặc Activate planning area **with dependencies** nếu tình huống cho phép.
3. Theo dõi job ở `Application Jobs` tới khi hoàn tất thành công. Nếu cấu hình planning area thay đổi sau khi đã kích hoạt, cần kích hoạt lại phiên bản cấu hình có thay đổi.
4. Nếu có thay đổi tới nguồn dữ liệu, phân quyền hoặc planning operator profile, kiểm tra các điều kiện phụ thuộc tương ứng trước khi thử chạy.
5. Sau khi kích hoạt, bảo đảm time periods đã có thật. Kích hoạt metadata và tải dữ liệu là hai việc khác nhau.

### 8.2. Nạp dữ liệu theo thứ tự

Trong `Data Integration Jobs` tải **template CSV từ chính tenant** cho từng MDT và key figure. Tên cột bên dưới chỉ thể hiện logic; CSV upload thực tế phải dùng technical headers và định dạng kỳ mà SAP trả về.

```text
01. Time periods (nếu chưa tạo bằng Application Job)
02. Simple master: Product, Location, Customer, Resource
03. Compound/reference master: Location Product, Customer Source,
    Transport Source, Production Source, Source Item, Resource assignment
04. Key figure input: demand, tồn đầu kỳ, năng lực/các điều kiện cần thiết
05. Planning objects: kiểm tra hoặc tạo các tổ hợp chưa xuất hiện
06. Demand/Supply planning operator: chạy có kiểm soát, xem output
```

Với bài thử nhỏ, dùng chế độ nạp thêm/cập nhật phù hợp; chỉ dùng replace/delete khi đã hiểu phạm vi dữ liệu và có quyền được giao. Sau mỗi job, xem trạng thái **Processed**, số bản ghi đọc/ghi, số bản ghi bị từ chối và tải lỗi chi tiết. Không chỉ nhìn job “đã chạy” mà bỏ qua các dòng rejected.

Ví dụ trình bày dữ liệu key figure đầu vào:

| Product | Customer | Kỳ ISO | `CONSENSUSDEMAND` (EA) |
|---|---|---|---:|
| FG-100 | CUST-HCM | 2027-W01 | 120 |
| FG-100 | CUST-HCM | 2027-W02 | 130 |
| FG-100 | CUST-HCM | 2027-W03 | 140 |
| FG-100 | CUST-HCM | 2027-W04 | 150 |
| **Tổng** | | | **540** |

Nếu cần thử `INDEPENDENTDEMAND` thay thế, dùng một bản thử **riêng**, nhập nhu cầu tương đương theo `FG-100 × DC-HCM × Week` và không giữ lại `CONSENSUSDEMAND` đại diện cho cùng nhu cầu trong lần chạy đó.

## 9. Bài thực hành: cấu hình và kiểm chứng bốn tuần

### 9.1. Đề bài

Một đội lập kế hoạch cần chứng minh planning area `ZIBPDS` xử lý nhu cầu 540 EA cho `FG-100` trong tháng 01/2027. Dữ liệu được giả định:

- Khách hàng `CUST-HCM` phát sinh nhu cầu lần lượt **120, 130, 140, 150 EA** ở `W01–W04`.
- `FG-100` được giao từ `DC-HCM`. Tồn khả dụng đầu W01 tại DC là **80 EA**, giả định không có hàng hỏng/giữ riêng, không có nhu cầu khác.
- Để kiểm chứng phép cân đối độc lập với thuật toán, bộ **lượng nhận hàng dự kiến** ở DC là **60, 110, 140, 150 EA** theo bốn tuần.
- Tuyến vận chuyển và sản xuất trong bài có lead time **0 kỳ**. Nhà máy có năng lực minh họa **200 EA/tuần**; dùng `RM-010` theo tỷ lệ 1:1 và giả sử nguyên liệu khả dụng đủ tối thiểu **460 EA** cho cả bốn tuần.
- Chỉ dùng `CONSENSUSDEMAND` làm nhu cầu cần giao, được gắn tới DC qua Customer Source. Không nạp independent demand trùng.

**Yêu cầu người học:**

1. Sao chép SAPIBP1 có nhóm Demand và Supply, đặt ID đích và kiểm tra từng đối tượng phụ thuộc.
2. Kích hoạt time profile, tạo bốn tuần, kiểm tra mapping lên tháng 01/2027.
3. Tải/kiểm tra master data cùng quan hệ customer sourcing, transport lane, production source, component và resource trong phạm vi hệ thống hỗ trợ.
4. Chỉ ra root attributes của level lưu demand và level lưu inventory; cấu hình/kiểm tra key figure tương ứng.
5. Nạp demand ở đúng base level, xác nhận planning objects hợp lệ; xem tổng demand ở cấp tuần và tháng.
6. Tính cân đối tồn kho **bằng tay**, sau đó chạy supply operator được cấu hình phù hợp trên tenant (nếu có) để đối chiếu. Ghi rõ khác biệt giữa số minh họa và output thực chạy.
7. Ghi bằng chứng từ `Planning Areas`, `Application Jobs`, dữ liệu nạp và planning view trong Excel add-in hoặc Planner Workspaces.

### 9.2. Tự đối chiếu đáp án

Theo công thức cân đối đơn giản với các **receipt giả định đã cho**, bảng kỳ vọng là:

| Tuần | Tồn đầu (EA) | Nhận (EA) | Nhu cầu (EA) | Tồn cuối (EA) |
|---|---:|---:|---:|---:|
| W01 | 80 | 60 | 120 | **20** |
| W02 | 20 | 110 | 130 | **0** |
| W03 | 0 | 140 | 140 | **0** |
| W04 | 0 | 150 | 150 | **0** |
| **Tổng luồng** | | **460** | **540** | **Tồn cuối tháng: 0** |

Kiểm tra bảo toàn số lượng: **80 + 460 − 540 = 0 EA**. Tổng nhu cầu tháng là **540 EA**; tổng lượng nhận là **460 EA**; **tồn cuối tháng là 0 EA**, không phải tổng bốn số tồn cuối tuần. Sản lượng nhận giả định ở mỗi tuần không vượt 200 EA/tuần nếu mọi receipt đều do nhà máy cung cấp và bỏ qua các ràng buộc khác. Nhu cầu nguyên liệu 460 EA là **lượng tiêu thụ giả định cho kế hoạch 460 EA thành phẩm**, chưa phải bằng chứng thuật toán đã tạo lệnh sản xuất.

**Phân biệt hai loại kết quả:**

- Bảng trên là **kiểm tra số học** dựa trên receipts định trước, dùng để phát hiện sai lệch dữ liệu và phép tổng hợp.
- Output thực của supply heuristic/optimizer có thể khác vì thuật toán tính lại receipts/production theo tồn đầu, sourcing, năng lực, time fence, lead time, mức ưu tiên và giới hạn. Khi chạy thực, so sánh `CONSENSUSDEMAND`, các key figure output của operator, stock balance và log; không ép hệ thống phải sinh đúng 60/110/140/150 EA nếu chưa đưa các lượng đó vào như ràng buộc hợp lệ.

### 9.3. Điều kiện đạt

| Hạng mục | Bằng chứng chấp nhận |
|---|---|
| Planning area | `ZIBPDS` xuất hiện, kích hoạt thành công, bao gồm Demand và Supply cần thiết. |
| Time profile | Có đủ W01–W04/2027, mapping tháng chính xác, horizon bao phủ các kỳ. |
| Master data | Các khóa Product/Location/Customer và các quan hệ sourcing dùng trong thử nghiệm hợp lệ; không có lỗi tham chiếu. |
| Planning level | Demand có chiều Customer–Product–Time; tồn kho có Product–Location–Time; thuộc tính mô tả không làm phát sinh bản ghi trùng khóa. |
| Key figure | `CONSENSUSDEMAND` hiển thị lần lượt 120/130/140/150 EA; khi gộp tháng ra **540 EA**. |
| Integration | Job data load `Processed` và **0 dòng bị từ chối** đối với các file thử. |
| Supply | Operator chạy thành công trong phạm vi đã cấu hình; đọc được output và giải thích được mọi khác biệt so với bảng cân đối giả định. |
| Đối chiếu hệ nguồn | Có bảng mapping nguồn–đích cho Product, Location, Customer, UoM, BOM và inventory. |

## 10. Lỗi thường gặp và cách khoanh vùng

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra/sửa |
|---|---|---|
| `Activation failed` dù cấu hình trông đầy đủ | Chưa có time profile/MDT active, level thiếu root, công thức key figure không hợp lệ hoặc technical ID không phù hợp operator. | Mở Check with Dependencies, Application Logs; sửa đối tượng được báo trước rồi Activate lại. |
| Không thấy kỳ W01–W04 | Time profile đã active nhưng chưa tạo period; horizon không bao phủ hoặc mapping sai. | Xem Time Profiles, Application Job tạo period và kiểm tra ngày đầu/cuối. |
| Nạp master thành công một phần | Thiếu Product/Location tham chiếu, sai key hoặc validity. | Nạp simple trước compound; đối chiếu các dòng rejected và technical headers từ template. |
| Key figure trống trong view | Sai base level, không có planning object, filter/authorization hoặc kỳ không tồn tại. | Kiểm tra root attributes, actual period, version, planning object và quyền đọc. |
| Tổng tháng lớn hơn tổng tuần | Cộng dữ liệu trùng, mapping tuần/tháng sai hoặc demand bị nạp cả Customer Demand và Independent Demand. | So từng tổ hợp khóa, source demand và quy tắc aggregation/disaggregation. |
| Tồn kho tháng không hợp lý | Cộng tồn cuối tuần thay vì lấy giá trị ở cuối kỳ, hoặc không xử lý đúng split period. | So calculation của `PROJECTEDINVENTORY` trong sample và chính sách last-period aggregation. |
| Supply chạy nhưng không tạo receipts/production | Thiếu source customer, lane, production source, resource, validity, nguồn nguyên liệu hoặc operator profile. | Kiểm tra network, capacity, time fence, log và các key figure đầu vào. |
| Tổng lượng đúng nhưng sai địa điểm | Mapping plant/DC, `LOCFR/LOCTO`, Source Customer hoặc UoM sai. | Đối chiếu theo Product × Location × Period, hướng tuyến và hệ số quy đổi. |
| Giá trị theo tháng chia tuần bất thường | Disaggregation không phù hợp PeriodWeight hoặc lịch tuần/tháng bị chia kỳ. | Xem time split policy, period weight, run/storage/display level của key figure. |

**Gợi ý khoanh vùng:** xác minh lần lượt **kỳ → master key → planning object → base level → key figure → operator**. Nếu lỗi đã xuất hiện ở đầu vào, chưa nên suy đoán nguyên nhân ở supply algorithm.

## 11. Kết nối với các phân hệ SAP và kiểm soát vận hành

Mô hình SAP IBP hợp lệ về mặt kỹ thuật chỉ là điều kiện cần. Trong triển khai SAP Functional, phải làm rõ thời điểm dữ liệu được lấy từ hệ nguồn, ai sở hữu dữ liệu và cách kiểm chứng kết quả:

- **SD (Sales and Distribution):** xác định doanh số thực tế, đơn hàng mở, forecast và cut-off; tránh đếm trùng sales order với independent/customer demand.
- **MM (Materials Management):** kiểm tra mã vật tư, đơn vị đo, nguồn mua, dự kiến nhận hàng, lead time và lượng hàng khả dụng.
- **PP (Production Planning):** đối chiếu BOM, routing, production version, nguồn lực, calendar, capacity và số lượng đầu vào/đầu ra.
- **EWM/WM, logistics:** đối chiếu tồn khả dụng theo plant/DC, thời gian vận chuyển và hướng tuyến; không dùng stock chưa được phép xuất để bù cầu.
- **FI/CO:** nếu quy trình mở rộng sang chi phí tối ưu hoặc S&OP theo tiền tệ, cần quy tắc cost rate/currency conversion, giá chuẩn/giá thực tế và kỳ kế toán; số liệu IBP không tự là bút toán kế toán.

Nên lưu ít nhất **một bộ bằng chứng thử nghiệm**: ảnh hoặc bản xuất cấu hình time profile/planning level, danh sách MDT/keys, ảnh trạng thái activation, dữ liệu nguồn–đích, báo cáo rejected records, planning view đầu vào và đầu ra theo tuần/tháng. Ghi phiên bản cấu hình, thời điểm nạp, kỳ kế hoạch và người xác nhận dữ liệu để kết quả có thể tái lập.

## 12. Câu hỏi ôn tập

1. Vì sao `CONSENSUSDEMAND` theo Customer–Product không thể được coi là tồn kho theo Product–Location?
2. Khi nạp demand 120 EA ở Customer–Product–W01, điều gì giúp supply algorithm xác định location phải phục vụ khách hàng?
3. Vì sao planning area active vẫn có thể chưa xem được dữ liệu tuần W01?
4. Tại sao tổng tồn cuối của bốn tuần không phải là tồn cuối tháng?
5. Nếu kết quả tháng cao gấp đôi mong đợi, bạn sẽ kiểm tra những lớp nào trước?

**Gợi ý trả lời:** (1) khác chiều nghiệp vụ và khác bản chất flow/stock; (2) Customer Source cùng network/source validity; (3) thiếu time periods, planning object hoặc dữ liệu key figure; (4) stock là số dư tại thời điểm cuối kỳ; (5) kiểm tra trùng demand, root keys, periods, data load và aggregation trước khi chỉnh operator.

## 13. Tài liệu tham khảo SAP

Các liên kết sau là tài liệu SAP Help Portal dùng để tra cứu chi tiết theo phiên bản tenant. Giao diện và danh mục kỹ thuật có thể được SAP cập nhật; luôn so với mô hình đã sao chép và hướng dẫn dành cho phiên bản đang sử dụng.

- [Model Configuration Guide — tạo bản sao planning area và dependencies](https://help.sap.com/docs/SAP_INTEGRATED_BUSINESS_PLANNING/bf99e931b8d44aafb4e306ec3602cbdd/a9d57b57307f9627e10000000a441470.html)
- [Time Profiles and Time Periods](https://help.sap.com/docs/SAP_INTEGRATED_BUSINESS_PLANNING/bf99e931b8d44aafb4e306ec3602cbdd/92ee1055fa36733ce10000000a174cb4.html)
- [Planning Levels — kiểm tra root attributes và time level](https://help.sap.com/docs/SAP_INTEGRATED_BUSINESS_PLANNING/bf99e931b8d44aafb4e306ec3602cbdd/255f3821e856430a91f381594efe3c4c.html)
- [Planning Objects — quan hệ giữa master data và tổ hợp planning](https://help.sap.com/docs/SAP_INTEGRATED_BUSINESS_PLANNING/feae3cea3cc549aaa9d9de7d363a83e6/bb7c51dd09bb42b8963c4f0b7692c239.html)
- [Key Figures for Time-Series-Based Supply Planning](https://help.sap.com/docs/SAP_INTEGRATED_BUSINESS_PLANNING/feae3cea3cc549aaa9d9de7d363a83e6/28369155bb43292de10000000a44147b.html)
- [Aggregation and Disaggregation Across Different Time Levels](https://help.sap.com/docs/SAP_INTEGRATED_BUSINESS_PLANNING/feae3cea3cc549aaa9d9de7d363a83e6/a204aa5766700322e10000000a44147b.html)
- [Activating Planning Areas](https://help.sap.com/docs/SAP_INTEGRATED_BUSINESS_PLANNING/bf99e931b8d44aafb4e306ec3602cbdd/e51d2857248ddd7ae10000000a4450e5.html)
- [Data Integration Jobs — nạp time periods, master data và key figures](https://help.sap.com/docs/SAP_INTEGRATED_BUSINESS_PLANNING/685fbd2d5f8f4ca2aacfc35f1938d1c1/563b9657443f6b10e10000000a441470.html)
