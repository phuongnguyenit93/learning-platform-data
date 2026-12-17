# Tổ chức demand review, supply review và phê duyệt phiên bản S&OP với các kịch bản thiếu cung hoặc năng lực

## 1. Bối cảnh và mục tiêu

Trong **SAP Integrated Business Planning (SAP IBP)**, Sales and Operations Planning (S&OP) là chu trình phối hợp giữa kinh doanh, kế hoạch, mua hàng, sản xuất, logistics và tài chính để chốt **một phương án cung – cầu có thể thực thi** trong một kỳ kế hoạch. Một dự báo bán hàng được thống nhất nhưng không kiểm tra khả năng cung ứng có thể dẫn đến cam kết giao hàng vượt công suất; ngược lại, một phương án sản xuất tối ưu về số lượng có thể làm tăng tồn kho, chi phí hoặc không phục vụ đúng khách hàng ưu tiên.

Bài học này thuộc phạm vi **SAP_FUNCTIONAL**: cấu hình và kiểm chứng quy trình nghiệp vụ SAP liên quan tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics; đối chiếu dữ liệu chủ, chứng từ và bút toán giữa các phân hệ để phát hiện sai lệch. Trọng tâm là **quy trình chức năng và kiểm soát quyết định**. Tên ứng dụng, chỉ số kế hoạch, thuật toán hoặc luồng phê duyệt cụ thể trong SAP IBP phụ thuộc planning area, các thành phần đã triển khai, quyền người dùng và tích hợp của từng doanh nghiệp.

Sau bài này, người học có thể:

1. Chuẩn bị đầu vào, điều phối phiên **demand review** và chốt nhu cầu đồng thuận (consensus demand).
2. Tổ chức **supply review**, phân biệt thiếu nguyên vật liệu, thiếu năng lực và mất cân đối tồn kho.
3. Lập và so sánh các kịch bản S&OP về mức đáp ứng, tồn kho, chi phí tăng thêm và rủi ro thực thi.
4. Thiết kế điểm kiểm soát để phê duyệt, đóng băng và phát hành phiên bản S&OP đúng thẩm quyền.
5. Đối soát kế hoạch SAP IBP với dữ liệu và chứng từ vận hành trong SAP S/4HANA hoặc hệ thống ERP tương ứng.

## 2. Hiểu đúng đối tượng được phê duyệt

| Khái niệm | Ý nghĩa trong chu trình S&OP | Điểm cần kiểm chứng |
|---|---|---|
| **Statistical forecast** | Dự báo cơ sở từ lịch sử và mô hình dự báo | Chất lượng lịch sử, đơn vị tính, dữ liệu ngoại lệ |
| **Consensus demand** | Nhu cầu được kinh doanh, marketing và kế hoạch thống nhất | Các điều chỉnh có lý do, người chịu trách nhiệm và thời điểm |
| **Unconstrained demand** | Nhu cầu thị trường dự kiến, chưa giới hạn bởi công suất hoặc vật tư | Không tự ý hạ dự báo chỉ vì nhà máy thiếu khả năng cung cấp |
| **Constrained supply plan** | Kế hoạch cung ứng xét các ràng buộc được mô hình hóa | Kết quả chạy thuật toán và giả định công suất, lead time, tồn kho |
| **Shortage / unmet demand** | Lượng nhu cầu không được đáp ứng theo chính sách phân bổ của kỳ | Phân biệt mất doanh số, giao trễ và backorder |
| **Baseline** | Phương án tham chiếu có cùng bộ đầu vào được kiểm soát | Ngày chốt dữ liệu, kỳ kế hoạch, phương án đã chạy |
| **Scenario** | Phương án giả định để đánh giá lựa chọn | Chỉ rõ dữ liệu/giả định thay đổi so với baseline |
| **Approved S&OP plan** | Phương án đã được lãnh đạo có thẩm quyền chấp thuận | Bằng chứng phê duyệt, mã phiên bản, phạm vi, ngoại lệ và người phát hành |

**Lưu ý về phiên bản và kịch bản:** SAP IBP hỗ trợ các cơ chế lập kế hoạch theo version/scenario tùy cấu hình. Một *scenario* dùng thử phương án không mặc nhiên là *version* chính thức, và việc lưu một phương án chưa đồng nghĩa với phê duyệt. Doanh nghiệp phải quy định rõ cách ánh xạ bản nháp, bản mô phỏng và bản được phê duyệt vào các đối tượng SAP IBP hoặc kho lưu hồ sơ của mình. Các mã phiên bản trong bài chỉ là **quy ước minh họa**, không phải mã hay trạng thái chuẩn bắt buộc của SAP.

### 2.1. Ranh giới kế hoạch và thực thi

S&OP thường làm việc ở mức tổng hợp theo **product family / product / location / market**, với time bucket theo tuần hoặc tháng. Một phương án tháng đã được duyệt cần được phân rã thành kế hoạch thực thi phù hợp: nhu cầu thành phẩm, kế hoạch sản xuất, cung cấp nguyên liệu, tồn kho mục tiêu, mua hàng và vận chuyển. Việc phê duyệt S&OP **không tự động tạo** đơn mua hàng (PO), lệnh sản xuất, chứng từ giao hàng hay bút toán FI/CO; những tác động đó chỉ phát sinh theo quy trình thực thi và tích hợp đã cấu hình.

Không được cộng trực tiếp số liệu có đơn vị khác nhau: 1 thùng, 1 chiếc và 1 pallet cần quy đổi qua **unit of measure** hợp lệ; kế hoạch theo tháng phải nhất quán với lịch sản xuất, ngày nghỉ, ngày chuyển hàng và **lead time**.

## 3. Thiết kế chu trình review và trách nhiệm

Một chu trình S&OP điển hình là **demand review → supply review → pre-S&OP / reconciliation → executive S&OP → phát hành và theo dõi thực hiện**. Với doanh nghiệp họp theo tháng, lịch dưới đây là **ví dụ**, có thể thay đổi theo thời điểm khóa sổ:

| Mốc tham khảo | Hoạt động | Đầu ra bắt buộc |
|---|---|---|
| D−8 đến D−7 | Chốt dữ liệu bán hàng, tồn kho, đơn hàng, dự báo cơ sở; kiểm tra tích hợp | Snapshot dữ liệu đầu vào, log lỗi dữ liệu |
| D−6 | Demand review | Consensus demand, giải thích forecast override, danh sách rủi ro |
| D−4 | Supply review | Constrained supply, danh sách điểm nghẽn, kịch bản khắc phục |
| D−2 | Pre-S&OP với tài chính và các chủ quy trình | Bảng chênh lệch cung – cầu, chi phí, lợi nhuận và đề xuất |
| D0 | Executive S&OP | Quyết định phê duyệt hoặc yêu cầu chạy lại |
| D+1 | Đóng băng và phát hành | Phiên bản được duyệt, biên bản quyết định, hướng dẫn triển khai |

D là ngày họp điều hành. Nếu đầu vào đã đổi sau thời điểm chốt, người điều phối phải đánh giá tác động và xác định có cần **một vòng phê duyệt mới** hay không.

| Vai trò | Trách nhiệm chính | Bằng chứng nên lưu |
|---|---|---|
| **Demand planner** | Tổng hợp dự báo cơ sở, số liệu thực tế, kiểm soát override | Bảng bridge từ forecast gốc sang consensus demand |
| **Sales / Marketing** | Xác nhận chương trình bán, thị trường, khách hàng, thời điểm | Giải trình tăng/giảm nhu cầu có chủ sở hữu |
| **Supply planner** | Chạy và kiểm tra phương án đáp ứng có ràng buộc | Báo cáo shortage, utilization, projected stock |
| **Purchasing / Production / Logistics** | Xác nhận vật tư, công suất, thầu phụ, vận chuyển, lead time | Năng lực khả dụng, xác nhận nhà cung cấp, phương án thực thi |
| **Finance / Controlling** | Đánh giá chi phí tăng thêm, doanh thu và biên đóng góp rủi ro | Báo cáo tác động tài chính và giả định tính toán |
| **S&OP owner / PMO** | Điều phối lịch họp, khóa phiên bản, lưu decision log | Phiên bản, biên bản, tình trạng từng quyết định |
| **Người phê duyệt có thẩm quyền** | Chọn kịch bản, chấp nhận ngoại lệ hoặc trả về điều chỉnh | Quyết định ký duyệt rõ phạm vi và điều kiện |

Một cá nhân có thể kiêm vai trò trong doanh nghiệp nhỏ, nhưng **người nhập số liệu, người đề xuất và người phê duyệt** cần được phân quyền phù hợp. Trong trường hợp không tách được người, quy trình cần kiểm soát bù trừ bằng nhật ký thay đổi và kiểm tra độc lập.

## 4. Chuẩn bị và đối soát dữ liệu trước cuộc họp

Chất lượng cuộc họp phụ thuộc dữ liệu đã được xác nhận. Một chênh lệch 1.000 chiếc có thể là thiếu cung thực tế, cũng có thể do đơn vị tính sai hoặc một PO được ghi nhận hai lần.

| Nhóm dữ liệu | Nguồn nghiệp vụ cần đối soát | Câu hỏi kiểm tra |
|---|---|---|
| Sản phẩm, địa điểm, lịch | Product/location master, lịch làm việc, đơn vị tính | Sản phẩm còn hiệu lực? Có trùng mã hoặc thiếu quy đổi UoM? |
| Nhu cầu | Lịch sử giao hàng/tiêu thụ, đơn bán hàng, chương trình bán, forecast | Đơn hàng xác nhận đã nằm trong forecast chưa; tránh tính trùng? |
| Tồn kho | Số tồn khả dụng, blocked stock, quality inspection, tồn trên đường | Stock khả dụng trong IBP có khớp stock nghiệp vụ tại mốc cut-off? |
| Mua hàng | PO còn mở, schedule lines, xác nhận nhà cung cấp, hàng nhận | Ngày đến và lượng dự kiến đã trừ hàng nhận một phần chưa? |
| Sản xuất | Production orders, định mức/BOM, routing, nguồn lực, lịch máy | Số lượng sản xuất dự kiến và công suất khả dụng có cùng kỳ không? |
| Logistics | Tuyến vận chuyển, lead time, lịch giao, hạn chế kho | Hàng chuyển giữa hai kho có bị đếm ở cả nguồn và đích không? |
| Tài chính | Chi phí nguyên liệu, gia công, tăng ca, vận tải, contribution margin | Cost assumptions có cùng tiền tệ, đơn vị và kỳ hiệu lực không? |

Đối với doanh nghiệp dùng SAP S/4HANA làm ERP thực thi, cần thiết kế đối soát theo **chứng từ và trạng thái nghiệp vụ** của SD (đơn bán/giao hàng), MM (PO/nhập hàng/tồn kho), PP (lệnh sản xuất), và CO/FI (chi phí, ghi nhận thực tế). Đây là điểm kiểm chứng liên phân hệ; **kế hoạch IBP không phải sổ cái**. Số tiền "doanh thu rủi ro" trong S&OP chỉ là ước tính quản trị, không phải bút toán kế toán tự phát sinh.

Checklist dữ liệu trước khóa đầu vào:

1. Ghi **timestamp**, múi giờ, kỳ thời gian và phiên bản của từng nguồn dữ liệu; xác nhận job tích hợp hoàn tất.
2. So khớp product, location, UoM, currency và quy tắc quy đổi; kiểm tra sản phẩm mới/ngừng kinh doanh.
3. Loại ghi nhận trùng giữa dự báo và đơn hàng; tách **firm order**, forecast và backorder theo chính sách.
4. Đối chiếu tồn kho đầu kỳ với thực tế; tách tồn **restricted / blocked** nếu không được dùng để đáp ứng.
5. Kiểm tra công suất theo **giờ nguồn lực** và lịch khả dụng, không suy đơn giản từ tổng sản lượng danh nghĩa.
6. Gắn nhãn các dữ liệu chưa được xác nhận và điều kiện khiến kết quả kịch bản mất hiệu lực.

## 5. Tổ chức demand review

### 5.1. Nội dung đầu vào

Demand review trả lời: **"Doanh nghiệp dự kiến thị trường cần bao nhiêu, ở đâu và khi nào, trước khi xét khả năng cung ứng?"**.

Demand planner chuẩn bị một planning view trong SAP IBP hoặc báo cáo tương đương cho từng nhóm sản phẩm/địa điểm/kỳ. Tối thiểu cần có số thực tế kỳ trước, dự báo cơ sở, đơn hàng chắc chắn, các chương trình bán, ngoại lệ bất thường, forecast override và mức nhu cầu đề xuất. Commercial giải trình thay đổi có chứng cứ, chẳng hạn hợp đồng mới, mở kênh, khuyến mại hoặc thay đổi giá.

Ví dụ giả định cho sản phẩm P:

| Khoản mục | Tháng M1 | Tháng M2 |
|---|---:|---:|
| Dự báo cơ sở (chiếc) | 950 | 1.170 |
| Tác động chương trình bán đã xác nhận | +80 | +60 |
| Điều chỉnh giảm vì hủy chương trình/nhu cầu | −30 | −30 |
| **Consensus demand (chiếc)** | **1.000** | **1.200** |

Các khoản điều chỉnh phải là **phần chênh chưa được phản ánh trong dự báo cơ sở**. Nếu chương trình bán đã nằm trong dữ liệu đầu vào mô hình, cộng thêm một lần nữa sẽ làm phồng demand.

### 5.2. Điều hành phiên họp

1. **Kiểm tra chất lượng dự báo:** xem WAPE, bias, outlier và sản phẩm có dự báo liên tục lệch.
2. **Xét các thay đổi có căn cứ:** người đề xuất nêu lượng, kỳ, địa điểm, nguồn thông tin và độ tin cậy; demand planner lưu override.
3. **Thảo luận ngoại lệ trước:** ưu tiên biến động lớn, sản phẩm có biên lợi nhuận cao, sản phẩm thay thế và cam kết khách hàng.
4. **Thống nhất demand theo đúng mức chi tiết:** bản tổng hợp family phải đối chiếu được xuống các product/location để supply review sử dụng.
5. **Khóa đầu ra demand review:** lưu số chốt, người xác nhận, ngày chốt và các giả định chưa chắc chắn.

Hai chỉ số tham khảo:

~~~text
WAPE = SUM(ABS(Forecast_i - Actual_i)) / SUM(Actual_i) × 100%
Bias = SUM(Forecast_i - Actual_i) / SUM(Actual_i) × 100%
~~~

Tính trên các quan sát có lượng thực tế dương và theo cùng phạm vi/kỳ; nếu tổng Actual bằng 0, không áp dụng trực tiếp công thức trên. Bias dương theo quy ước này nghĩa là dự báo thiên cao. WAPE càng thấp thì sai số tuyệt đối theo lượng càng nhỏ, nhưng không cho biết **chiều** sai lệch. Ví dụ một kỳ forecast 990 và actual 900 cho WAPE = 10%, bias = +10%.

**Đầu ra chấp nhận được:** bảng consensus demand đã ký xác nhận, danh sách assumptions, phần sai lệch so với kỳ review trước và các mục phải escalated. Không "sửa" nhu cầu từ 1.200 xuống 1.000 chỉ để làm báo cáo cân đối; thiếu cung phải được thể hiện ở bước supply review và đưa ra quyết định có trách nhiệm.

## 6. Tổ chức supply review

Supply review trả lời: **"Với các ràng buộc đã xác nhận, thực tế có thể đáp ứng bao nhiêu, điểm nghẽn ở đâu và có những lựa chọn khả thi nào?"**

### 6.1. Rà soát ràng buộc

| Điểm nghẽn | Dấu hiệu | Xác minh trước khi chọn giải pháp |
|---|---|---|
| **Thiếu nguyên vật liệu** | PO đến muộn, component receipt thấp hơn nhu cầu, BOM không đủ | Tồn dùng được, xác nhận NCC, lead time thay thế, khả năng chuyển kho |
| **Thiếu năng lực** | Resource load vượt giờ khả dụng, lịch sản xuất đầy | Số ca, hiệu suất, downtime, năng lực tăng ca/thầu phụ |
| **Giới hạn logistics** | Hàng đã sản xuất nhưng không kịp đến location cần bán | Kho trung chuyển, tuyến, thời gian vận chuyển, lịch xe/tàu |
| **Ràng buộc tồn kho** | Projected stock âm hoặc thấp hơn safety stock | Tồn khả dụng thực tế, chính sách safety stock, mức chấp nhận rủi ro |
| **Sai lệch master data** | Thiếu cung không khớp thực tế nhà máy | BOM, sourcing ratio, lot size, lead time, calendar, UoM |

Tùy giải pháp SAP IBP đã triển khai, supply planner có thể dùng planning view, các key figure về demand/supply/stock/capacity và chạy heuristic hoặc optimizer có ràng buộc. Cần lưu **run ID / thời điểm chạy / parameter set / dữ liệu đầu vào** để so sánh tái lập. Không coi kết quả tối ưu là thực tế nếu các nguồn lực, vật tư hoặc luật phân bổ chưa được mô hình hóa.

Một công thức kiểm tra mức tổng hợp theo kỳ:

~~~text
Tồn cuối kỳ = Tồn đầu kỳ + Sản xuất khả dụng
             + Nhập thành phẩm khả dụng - Lượng giao dự kiến

Lượng giao tối đa nếu phải giữ tồn an toàn =
  MAX(0, Tồn đầu kỳ + Sản xuất + Nhập - Safety stock mục tiêu)

Thiếu đáp ứng = MAX(0, Consensus demand - Lượng giao được xác nhận)
~~~

Đây là mô hình kiểm chứng đơn giản. Trong hệ thống thực tế cần xét cả phân bố theo ngày/tuần, vận chuyển, hàng bị chặn, lot size, đơn hàng ưu tiên và quy tắc backorder. **Không thể dùng tồn cuối tháng dương để kết luận mọi đơn hàng trong tháng được giao đúng hạn.**

### 6.2. Đầu ra supply review

Supply planner phải trình ít nhất: (a) baseline có ràng buộc, (b) mức thiếu theo product/location/time bucket, (c) nguyên nhân gốc, (d) một hoặc nhiều phương án cải thiện kèm người xác minh khả thi, (e) tác động tồn kho và chi phí. Finance và vận hành cùng xác nhận phép so sánh trước pre-S&OP.

## 7. Ví dụ xuyên suốt: thiếu năng lực sản xuất

**Tất cả số liệu dưới đây là giả định học tập**, không phải số liệu một hệ thống SAP cụ thể. Doanh nghiệp lập S&OP cho sản phẩm P tại kho A trong hai tháng M1 và M2, đơn vị là chiếc:

- Consensus demand: **M1 = 1.000**, **M2 = 1.200**.
- Tồn thành phẩm khả dụng đầu M1: **150** chiếc.
- Thành phẩm mua/nhận từ nguồn độc lập đã xác nhận đến đúng hạn: **100 chiếc/tháng**; không trùng với lượng nhà máy sản xuất.
- Công suất sản xuất thông thường, đã xét lịch làm việc: **M1 = 800**, **M2 = 900** chiếc.
- Chính sách duy trì safety stock cuối mỗi tháng: **100** chiếc.
- Giả định cơ sở: nguyên vật liệu đủ cho sản lượng thông thường; không có tồn bị chặn, hao hụt hay backorder chuyển tháng. Đơn vị không giao được được tính là **lost demand trong kỳ**.
- Nếu tăng ca có thể sản xuất thêm hàng trước hạn giao, chi phí tăng thêm **80.000 VND/chiếc**. Nếu mua gia công ngoài thành phẩm giao đúng hạn, chi phí tăng thêm **120.000 VND/chiếc**. Hai mức giá này **chỉ** là chênh lệch so với chi phí đã có trong baseline.
- Biên đóng góp ước tính của một chiếc không bán được: **200.000 VND/chiếc**; dùng để minh họa **rủi ro kinh tế**, không được ghi nhận như chi phí kế toán chắc chắn.

### 7.1. Baseline: giữ nguyên năng lực và safety stock

| Chỉ số (chiếc) | M1 | M2 |
|---|---:|---:|
| Consensus demand | 1.000 | 1.200 |
| Tồn đầu kỳ | 150 | 100 |
| Sản xuất thông thường | 800 | 900 |
| Nhập thành phẩm độc lập | 100 | 100 |
| Tổng khả dụng trước giao hàng | 1.050 | 1.100 |
| Safety stock cuối kỳ cần giữ | 100 | 100 |
| **Giao hàng khả thi** | **950** | **1.000** |
| **Thiếu đáp ứng** | **50** | **200** |
| Tồn cuối kỳ | 100 | 100 |

Kiểm tra M1: 150 + 800 + 100 − 950 = **100** tồn cuối kỳ; 1.000 − 950 = **50** thiếu. M2 bắt đầu với 100 chiếc, không dùng lại 150 chiếc tồn đầu M1; 100 + 900 + 100 − 1.000 = **100**, thiếu **200**.

Trong hai tháng, khả năng đáp ứng là (950 + 1.000) / (1.000 + 1.200) = **88,6%** (làm tròn một chữ số thập phân). Tổng thiếu **250 chiếc**; nếu toàn bộ là lost sales, giá trị biên đóng góp có nguy cơ mất là 250 × 200.000 = **50.000.000 VND**. Nếu thực tế giao bù vào kỳ sau, đánh giá này phải đổi thành tác động trễ giao và chi phí phục hồi, không mặc nhiên là mất doanh thu.

### 7.2. Kịch bản A: tăng ca có kiểm soát

Đề xuất thêm **100 chiếc ở M1** và **150 chiếc ở M2**, với điều kiện production, purchasing và logistics xác nhận đủ giờ tăng ca, vật tư và lịch giao:

| Chỉ số (chiếc) | M1 | M2 |
|---|---:|---:|
| Sản xuất thường + tăng ca | 800 + 100 = 900 | 900 + 150 = 1.050 |
| Nhập thành phẩm độc lập | 100 | 100 |
| Tồn đầu kỳ | 150 | 150 |
| Giao hàng theo consensus demand | 1.000 | 1.200 |
| **Tồn cuối kỳ** | **150** | **100** |
| **Thiếu đáp ứng** | **0** | **0** |

Điểm cần chú ý: **50 chiếc tồn thêm ở cuối M1 được chuyển sang M2**. Vì vậy chỉ cần tăng ca 150 chiếc trong M2 thay vì nhìn riêng M2 rồi yêu cầu 200 chiếc. Tổng tăng ca là 250 chiếc, chi phí tăng thêm **20.000.000 VND**. Kịch bản đạt mức đáp ứng 100% và giữ safety stock, nhưng chỉ hợp lệ khi toàn bộ vật tư và nguồn lực tăng thêm đã được xác nhận.

### 7.3. Kịch bản B: gia công ngoài / mua bổ sung thành phẩm

Giữ sản xuất thông thường, bổ sung **50 chiếc ở M1** và **200 chiếc ở M2** dưới dạng thành phẩm từ nguồn khác đã kiểm định chất lượng và lead time:

| Chỉ số (chiếc) | M1 | M2 |
|---|---:|---:|
| Sản xuất thông thường | 800 | 900 |
| Nhập thành phẩm đã có | 100 | 100 |
| Nhập thêm từ gia công ngoài | 50 | 200 |
| Tồn đầu kỳ | 150 | 100 |
| Giao hàng | 1.000 | 1.200 |
| **Tồn cuối kỳ** | **100** | **100** |
| **Thiếu đáp ứng** | **0** | **0** |

Chi phí tăng thêm: 250 × 120.000 = **30.000.000 VND**. Kịch bản này cần xác minh năng lực NCC, chi phí vận chuyển/kiểm hàng nếu chưa tính trong mức chênh và chứng nhận đáp ứng tiêu chuẩn sản phẩm.

### 7.4. So sánh và đề xuất ở pre-S&OP

| Tiêu chí | Baseline | A — tăng ca | B — gia công ngoài |
|---|---:|---:|---:|
| Tổng nhu cầu (chiếc) | 2.200 | 2.200 | 2.200 |
| Tổng đáp ứng (chiếc) | 1.950 | 2.200 | 2.200 |
| Tổng thiếu (chiếc) | 250 | 0 | 0 |
| Mức đáp ứng | 88,6% | 100% | 100% |
| Chi phí tăng thêm giả định | 0 VND | 20 triệu VND | 30 triệu VND |
| Rủi ro chính | Mất khách/không đáp ứng | Giờ công, vật tư, chất lượng khi tăng ca | Thời gian giao và chất lượng NCC |

**Đề xuất có điều kiện:** chọn **A** nếu trưởng sản xuất xác nhận công suất tăng ca thực tế, mua hàng xác nhận đủ nguyên liệu và logistics xác nhận giao đúng kỳ. Nếu thiếu một xác nhận, giữ A ở trạng thái *pending feasibility*, chuyển sang B hoặc chạy phương án hỗn hợp rồi trình duyệt lại. So sánh 20 triệu VND với 30 triệu VND chỉ có ý nghĩa khi hai kịch bản có **cùng nhu cầu, mức dịch vụ và phạm vi chi phí**. Không đánh đồng chi phí tăng thêm với tổng giá thành.

### 7.5. Nếu xuất hiện thiếu nguyên liệu: phải chạy lại giả định

Xét **một biến thể độc lập** của baseline trên: ở M2, nguồn cung nguyên liệu chỉ đủ để sản xuất **700 chiếc**, thay vì 900 chiếc công suất thông thường. Các giả định khác giữ nguyên, tính lại từ baseline:

- M1 vẫn giao 950, tồn cuối 100, thiếu 50.
- M2 chỉ có 100 đầu kỳ + 700 sản xuất + 100 nhập thành phẩm − 100 safety stock = **800 chiếc có thể giao**; thiếu **400**.
- So với baseline chỉ thiếu năng lực, biến thể thiếu nguyên liệu gây thiếu thêm **200 chiếc ở M2**.

Nếu mua khẩn 200 bộ nguyên liệu đủ dùng và đến kịp, M2 có thể sản xuất lại **900 chiếc** theo công suất thường; thiếu M2 giảm từ 400 xuống **200**, **chưa hết thiếu**. Muốn đáp ứng 1.200 chiếc còn cần phương án bổ sung năng lực, chuyển hàng hoặc điều chỉnh tồn kho/chính sách dịch vụ. Không được gọi biện pháp mua khẩn 200 bộ là "giải quyết toàn bộ shortage".

Nếu so sánh một phương án phối hợp vừa tăng ca vừa đẩy nhanh nguyên liệu, phải tạo **scenario mới** với định mức, số lượng vật tư, lịch đến, chi phí và khả năng sản xuất tương ứng. Không cộng tự động tiền mua khẩn của biến thể này vào kịch bản A ở bảng trên: **hai bảng đang dùng bộ giả định nguồn nguyên liệu khác nhau**.

## 8. Kiểm soát phiên bản, kịch bản và phê duyệt S&OP

### 8.1. Chuẩn hóa đối tượng và vết thay đổi

Có thể dùng bộ mã **minh họa**:

| Đối tượng quản trị | Ví dụ mã quy ước | Trạng thái nghiệp vụ |
|---|---|---|
| Snapshot đầu vào | INPUT_2027M01_01 | Đã chốt dữ liệu nguồn |
| Baseline review | SOP_2027M01_V01 | DRAFT |
| Kịch bản tăng ca | SCN_2027M01_OT | REVIEWED |
| Kịch bản gia công ngoài | SCN_2027M01_SUB | REVIEWED |
| Phương án được duyệt | SOP_2027M01_V02 | APPROVED |
| Phiên bản thay thế do điều chỉnh sau duyệt | SOP_2027M01_V03 | DRAFT → APPROVED nếu được ký lại |

Tên và trạng thái ở bảng là **metadata quản trị đề xuất**, không khẳng định đây là các trường chuẩn sẵn có trong SAP IBP. Tùy giải pháp, có thể thực hiện bằng các chức năng version/scenario, process management, ứng dụng công việc, kho lưu quyết định hoặc tích hợp workflow được cấp phép.

Mỗi hồ sơ phương án tối thiểu lưu: ID chu kỳ; owner; product/location; khoảng thời gian; ngày khóa dữ liệu; source snapshot; quy tắc demand và supply; tham số chạy; giả định thay đổi; bảng delta so với baseline; ảnh hưởng service/stock/cost; người kiểm tra tính khả thi; người phê duyệt; thời điểm phê duyệt; link tới biên bản.

**Nguyên tắc:** một phiên bản đã phê duyệt phải đọc lại được và tái lập được ở mức đủ cho kiểm toán nghiệp vụ. Khi dữ liệu hoặc quyết định quan trọng thay đổi, tạo revision mới có quan hệ với phiên bản cũ; không sửa âm thầm số trên bản đã chốt.

### 8.2. Luồng trạng thái và các cổng kiểm soát

~~~mermaid
flowchart TD
    A[Chốt dữ liệu và baseline] --> B[Demand review]
    B --> C[Supply review]
    C --> D[Lập và so sánh scenario]
    D --> E[Pre-S&OP xác nhận vận hành và tài chính]
    E --> F{Executive S&OP phê duyệt?}
    F -->|Không| G[Ghi lý do, cập nhật giả định]
    G --> C
    F -->|Có| H[Đóng băng phiên bản và decision log]
    H --> I[Phát hành sang kế hoạch thực thi]
    I --> J[Theo dõi chênh lệch và ngoại lệ]
    J -->|Thay đổi trọng yếu| A
~~~

Các cổng phê duyệt cần đáp ứng:

1. **Gate D — Demand accepted:** Sales/Marketing chịu trách nhiệm các điều chỉnh, demand planner xác nhận số tổng và số chi tiết khớp.
2. **Gate S — Supply feasible:** vận hành xác nhận ràng buộc, giả định, lead time và các ngoại lệ chưa giải quyết; supply planner chứng minh tính nhất quán số lượng/tồn kho.
3. **Gate F — Financially reviewed:** Finance kiểm tra phần chênh chi phí, biên đóng góp rủi ro và logic tính, kể cả chi phí vận chuyển/phạt giao trễ nếu áp dụng.
4. **Gate E — Executive approved:** người có thẩm quyền quyết định **mã phiên bản, kịch bản được chọn, điều kiện, thời gian hiệu lực và mức rủi ro chấp nhận**.
5. **Gate R — Released:** S&OP owner khóa dữ liệu/đánh dấu phiên bản, truyền thông cho chức năng thực thi, kiểm tra việc nhận đúng phương án.

Nếu tài liệu ghi "đã duyệt" nhưng chưa có xác nhận vật tư hoặc công suất mang tính quyết định, phải ghi rõ **phê duyệt có điều kiện** với owner và hạn xác nhận, không mô tả là kế hoạch đã chắc chắn khả thi.

### 8.3. Mẫu biên bản quyết định

~~~text
Cycle: SOP 2027-01        Snapshot: INPUT_2027M01_01
Scope: Product P / Location A / M1-M2
Demand accepted: M1=1.000; M2=1.200 (chiếc)
Baseline shortage: M1=50; M2=200
Scenario selected: SCN_2027M01_OT
Incremental production: M1=100; M2=150
Incremental cost: 20.000.000 VND (theo giả định)
Expected service: 100%; closing stock: M1=150, M2=100
Conditions: đủ vật tư, giờ tăng ca, vận chuyển đúng hạn
Owner of conditions: Production / Purchasing / Logistics
Decision: APPROVED khi các điều kiện được xác nhận
Approved plan version: SOP_2027M01_V02
Approver / timestamp / evidence link: [ghi tại hệ thống thực tế]
~~~

Không ghi tên người phê duyệt, link chứng cứ hoặc timestamp giả định thành thông tin thật. Khi triển khai, lấy từ workflow hoặc biên bản hợp lệ.

## 9. Phát hành, đối soát thực thi và xử lý ngoại lệ

Sau khi duyệt, các nhóm chức năng nhận những phần kế hoạch tương ứng. Đội sản xuất chuyển nhu cầu công suất thành kế hoạch ngắn hạn/lệnh sản xuất theo quy trình PP; mua hàng kiểm tra đề nghị mua, PO và lịch giao theo MM; bán hàng xác nhận giao hàng với khách theo SD; logistics chuẩn bị vận chuyển và kho. Finance đối chiếu chi phí tăng ca, thầu phụ, vận tải thực tế với chi phí đã dự kiến, sau khi chứng từ liên quan được ghi nhận theo quy trình CO/FI.

**Ba lớp đối soát không thể bỏ qua:**

| Lớp | So sánh | Dấu hiệu sai lệch |
|---|---|---|
| **Plan ↔ Plan** | Consensus demand ↔ constrained supply ↔ inventory projection | Không bảo toàn lượng, tồn kho cuối kỳ không nối được sang đầu kỳ sau |
| **Plan ↔ Execution** | Sản lượng/nhập hàng/giao hàng đã duyệt ↔ PO, order, receipt, delivery thực tế | PO đến chậm, production order không đủ lượng, giao sai địa điểm |
| **Execution ↔ Finance** | Sản lượng và hoạt động phát sinh ↔ chi phí hạch toán thực tế | Chi phí tăng ca/gia công/vận tải lệch giả định, kỳ ghi nhận khác kỳ kế hoạch |

Trong hệ thống có nhiều công cụ, đối chiếu theo **cùng product, location, UoM, kỳ, timestamp và định nghĩa chỉ số**. Ví dụ planned receipts có thể gồm hàng chưa xác nhận, trong khi goods receipt là lượng đã nhập thực; không so hai số như cùng một loại chứng từ.

Đặt các **ngưỡng cảnh báo minh họa** để chủ động escalated (phải được tổ chức phê chuẩn trước khi áp dụng): shortage vượt 2% consensus demand, resource load vượt 100% năng lực thường mà chưa có phê duyệt tăng ca, tồn dự kiến dưới safety stock, dữ liệu nguồn quá thời hạn làm mới hoặc biến động biên đóng góp dự kiến vượt ngưỡng tài chính. Với mỗi ngoại lệ cần có **owner, hành động, deadline và tác động tới phiên bản**.

Ví dụ lỗi thường gặp và hướng truy nguyên:

| Hiện tượng | Nguyên nhân nên kiểm tra đầu tiên | Biện pháp |
|---|---|---|
| Forecast và đơn hàng cộng lên cao bất thường | Đếm trùng firm orders trong demand, sai time bucket | Kiểm tra định nghĩa key figure và quy tắc consume forecast |
| M1 cân bằng nhưng M2 lại thiếu vô lý | Không chuyển đúng ending stock M1 sang beginning stock M2 | Kiểm tra chuỗi tồn kho và thứ tự period |
| Kịch bản tăng ca đủ hàng trên báo cáo nhưng thực tế không làm được | Chưa gắn resource hours, calendar hoặc material constraints | Xác nhận ràng buộc và chạy lại supply plan |
| Kế hoạch đã duyệt thay số sau khi phát hành | Quyền sửa rộng, thiếu version lock và nhật ký | Khôi phục bản duyệt, tạo revision qua approval mới |
| Chi phí scenario thấp bất thường | Chưa tính phí vận tải, tăng ca, premium procurement, đổi UoM/currency | Đối soát cost assumptions cùng scope |
| Cùng một shortage nhưng sales và supply báo khác | Một bên coi backorder, bên kia coi lost demand | Thống nhất định nghĩa và cách ghi nhận chưa đáp ứng |

## 10. Bài thực hành tự kiểm tra

Từ ví dụ ở mục 7, giữ nguyên toàn bộ đầu vào và giới hạn tăng ca tối đa **100 chiếc ở M1, 150 chiếc ở M2**. Sales thông báo M2 tăng thêm **50 chiếc** nhu cầu, lên **1.250 chiếc**, được demand review chấp nhận; M1 vẫn là 1.000. Gia công ngoài có thể bổ sung đúng hạn và chi phí tăng thêm vẫn là 120.000 VND/chiếc.

**Yêu cầu:**

1. Nếu chỉ sử dụng kịch bản tăng ca A cũ, M2 thiếu bao nhiêu chiếc khi vẫn giữ safety stock 100?
2. Muốn đạt mức đáp ứng 100% bằng cách bổ sung gia công ngoài phần còn thiếu, cần mua thêm bao nhiêu và tổng chi phí tăng thêm cho cả hai tháng là bao nhiêu?
3. Phiên bản S&OP cũ đã duyệt có được thay trực tiếp số demand M2 lên 1.250 rồi giữ nguyên trạng thái APPROVED không? Nêu các bước xử lý.

<details>
<summary>Gợi ý đáp án và cách tự đối chiếu</summary>

1. Theo A cũ, cuối M1 còn 150. Khả dụng M2 = 150 + 1.050 + 100 = **1.300**; giữ safety stock 100 thì giao tối đa **1.200**. Thiếu **50 chiếc** so với 1.250.
2. Cần gia công ngoài thêm **50 chiếc M2**; phí tăng thêm là 50 × 120.000 = **6.000.000 VND**. Kịch bản kết hợp gồm tăng ca 250 chiếc (20 triệu VND) và gia công ngoài 50 chiếc (6 triệu VND), tổng **26.000.000 VND** trên giả định chi phí của bài. Tồn cuối M2 = 150 + 1.050 + 100 + 50 − 1.250 = **100**.
3. **Không.** Phải lưu demand mới và lý do điều chỉnh, chạy lại supply scenario, xác minh gia công ngoài, đánh giá tài chính, tạo revision liên kết bản đã duyệt, xin phê duyệt có thẩm quyền rồi mới phát hành bản thay thế.

</details>

## 11. Checklist kết thúc một chu kỳ S&OP

- [ ] Demand review đã chốt **một bộ consensus demand**, giải thích được mọi override trọng yếu.
- [ ] Supply review chỉ rõ thiếu cung do **vật tư, năng lực, vận chuyển hay tồn kho**, có bằng chứng kiểm tra.
- [ ] Mọi scenario dùng cùng phạm vi, thời gian, UoM và có **delta giả định** so với baseline.
- [ ] Tổng sản lượng, nhập hàng, giao hàng, tồn đầu/cuối và shortage **cân đối qua các kỳ**.
- [ ] Các giải pháp tăng ca/gia công/mua khẩn đã được chủ nguồn lực xác nhận tính khả thi.
- [ ] Finance đã rà soát chi phí tăng thêm, biên đóng góp rủi ro và các giả định tiền tệ.
- [ ] Quyết định ghi đúng **phiên bản, người duyệt, ngày duyệt, điều kiện, phạm vi và bằng chứng**.
- [ ] Bản được phát hành đã được đội thực thi nhận đúng; các thay đổi hậu phê duyệt đi theo revision mới.
- [ ] Có người theo dõi sai lệch giữa **IBP plan ↔ SAP execution ↔ FI/CO actuals** sau khi phát hành.

Một cuộc S&OP có chất lượng kết thúc bằng **quyết định có thể thực thi, giải thích được và truy vết được**. Khi nhu cầu vượt nguồn cung hoặc năng lực, người làm SAP Functional phải làm rõ bản chất ràng buộc, duy trì tính nhất quán của dữ liệu giữa các phân hệ, lượng hóa các phương án và bảo đảm chỉ **phương án được phê duyệt có điều kiện rõ ràng** mới được dùng làm căn cứ cho thực thi.
