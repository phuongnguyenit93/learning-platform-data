# Nghiệm thu KPI bằng kịch bản vượt ngưỡng và thiếu dữ liệu

> **Trọng tâm bài học:** nghiệm thu một KPI Fiori bằng chứng từ tạo ra con số, biên cảnh báo và trạng thái dữ liệu đi kèm, thay vì chỉ nhìn con số và màu. **Nguyên tắc cốt lõi:** chỉ so ngưỡng sau khi đã chứng minh dữ liệu đầy đủ, hợp lệ, đúng quyền và đủ mới; một ô xanh do thay dữ liệu thiếu bằng 0 vẫn sai dù công thức so ngưỡng chạy đúng.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Chuyển định nghĩa KPI, chiều tốt và ngưỡng cảnh báo thành kết quả mong đợi có thể tính độc lập.
2. Thiết kế ca đúng biên, sát biên và vượt biên mà không bị số đã làm tròn đánh lừa.
3. Phân biệt giá trị 0 hợp lệ với tập kết quả rỗng, giá trị thiếu, mẫu số 0, dữ liệu trễ và lỗi truy cập.
4. Đối chiếu tile, báo cáo chi tiết và dòng nguồn dưới cùng ngày chốt, bộ lọc, quyền và mốc dữ liệu.
5. Lập hồ sơ nghiệm thu đủ để người khác chạy lại và xác định được lớp gây sai lệch.

## 1. Nghiệm thu điều gì khi người dùng nói “KPI phải chuyển đỏ”?

Một phát biểu như “nợ quá hạn trên 30% thì đỏ” chưa đủ để kiểm thử. Cần biết 30% của đại lượng nào, đo theo ngày nào, với các công ty nào và sau khi xử lý dữ liệu thiếu ra sao. Ngoài ra, đúng bằng 30% thuộc vùng nào? Giá trị 30,0001% nhưng chỉ hiển thị 30,0% phải được phân loại theo số nào?

Nghiệm thu gồm bốn lớp liên quan nhưng không thay thế nhau:

| Lớp | Câu hỏi nghiệm thu | Bằng chứng phù hợp |
|---|---|---|
| Định nghĩa | Measure, phép tổng hợp và phạm vi có đúng câu hỏi nghiệp vụ không? | Hợp đồng KPI và tập chứng từ đã chốt |
| Tính toán | Tử số, mẫu số, tỷ lệ và đơn vị có đúng không? | Phép tính độc lập từ dòng nguồn |
| Diễn giải | Ngưỡng, chiều tốt, biên và trạng thái thiếu dữ liệu có đúng không? | Bảng quyết định, kết quả thô và trạng thái |
| Trải nghiệm | Tile, drill-down, bộ lọc, thời điểm và thông báo có nhất quán không? | Kết quả runtime theo tài khoản thử nghiệm |

Một giá trị nghiệp vụ bất lợi không đồng nghĩa với lỗi kiểm thử. Nếu nguồn xác nhận 44%, ngưỡng quy định trên 30% là nghiêm trọng và tile hiện 44% cùng trạng thái nghiêm trọng, ca kiểm thử **PASS**. Ngược lại, màu xanh rất đẹp nhưng dùng sai mẫu số phải **FAIL**.

Trong mô hình được SAP Learning mô tả, KPI kết hợp một measure từ CDS với ngữ cảnh, Goal Type và các ngưỡng; Report hỗ trợ đi sâu vào chi tiết. Đây là căn cứ để nghiệm thu cả ngữ nghĩa lẫn đường giải thích con số, không chỉ kiểm tra giao diện. Tên ứng dụng và cách cấu hình cụ thể phải đối chiếu edition/release đang triển khai. [SAP Learning — Creating KPIs and Reports](https://learning.sap.com/courses/discovering-sap-s-4hana-embedded-analytics/creating-kpis-and-reports_e34092fc-ea11-48ac-b3e3-4813e159832f)

Bài dùng dữ liệu học tập tự thiết kế. Các mã trường, mã trạng thái và số liệu bên dưới **không phải** tên CDS, API hay bộ trạng thái chuẩn áp dụng cho mọi hệ thống SAP. Không cần tạo bút toán thật để chạy ca vượt ngưỡng; dùng môi trường kiểm thử và dữ liệu giả lập được phép.

## 2. Chốt hợp đồng KPI trước khi lập ca kiểm thử

### 2.1. Hợp đồng của tình huống

Doanh nghiệp muốn nghiệm thu KPI **Tỷ lệ giá trị phải thu quá hạn**, chiều **giảm là tốt**. Phạm vi đơn giản hóa chỉ gồm các khoản phải thu dương bằng VND. Phiếu nghiệm thu có các điều kiện sau:

| Thành phần | Quy ước học tập cần giữ nguyên |
|---|---|
| Đối tượng | Các khoản phải thu đã ghi sổ, còn mở tại ngày chốt |
| Grain dòng | Một khoản mục được nhận diện bằng công ty + năm tài chính + chứng từ + dòng |
| Ngày chốt nghiệp vụ | 14/12/2026, không tự thay bằng ngày máy người thử |
| Điều kiện quá hạn | `NetDueDate < 2026-12-14`; đến hạn đúng 14/12 chưa thuộc tử số |
| Tử số N | Tổng số tiền còn mở tại ngày chốt của các khoản quá hạn |
| Mẫu số D | Tổng số tiền còn mở tại ngày chốt trong toàn bộ phạm vi hợp lệ |
| Giá trị gốc | `r = N / D`, lưu dưới dạng tỷ lệ 0–1 khi D > 0 |
| Hiển thị | `100 × r`, một chữ số thập phân và dấu % |
| Ngưỡng W | 0,20, tức 20% |
| Ngưỡng C | 0,30, tức 30% |
| Quy tắc biên | Tốt nếu r ≤ W; cảnh báo nếu W < r ≤ C; nghiêm trọng nếu r > C |
| Độ mới | Watermark dữ liệu nguồn không cũ quá 15 phút tại lúc đánh giá |
| Mốc đánh giá chuẩn | 15/12/2026 09:15:00, UTC+07:00 |
| Snapshot chuẩn | 15/12/2026 09:10:00, UTC+07:00; tuổi dữ liệu 5 phút |
| Điều kiện đủ dữ liệu | Tập nguồn đúng phạm vi, tải hoàn tất, đủ trường bắt buộc và không nhân bản khóa |

Ngày chốt và watermark trả lời hai câu hỏi khác nhau. Ngày chốt xác định trạng thái nghiệp vụ của khoản phải thu; watermark cho biết bản dữ liệu dùng để trả lời câu hỏi đó mới đến đâu. Dữ liệu mới nhận lúc 09:14 vẫn có thể phản ánh thiếu chứng từ nếu đợt tải chưa hoàn tất.

`OpenAmountAtKeyDate` trong bộ dữ liệu học tập đã là số dư tại ngày chốt. Khi áp dụng thực tế, phải xác định nguồn và logic số dư lịch sử tương ứng. Không lấy số dư còn mở hôm nay rồi coi đó là số dư của một ngày trước.

Phạm vi này chưa mô hình hóa credit memo, dư âm, đa tiền tệ và chuyển đổi tỷ giá. Nếu dữ liệu nghiệm thu thực tế có các trường hợp đó, phải bổ sung định nghĩa trước khi ký kết quả; không âm thầm lấy trị tuyệt đối, bỏ dòng hay cộng các đồng tiền khác nhau.

### 2.2. Oracle: kết quả mong đợi độc lập

“Oracle” ở đây là quy tắc dùng để tự tính kết quả đúng. Không lấy màu đang hiển thị trên tile làm đáp án chuẩn cho chính tile đó.

Với dữ liệu đầy đủ và hợp lệ:

```text
N = tổng OpenAmountAtKeyDate của các dòng có NetDueDate < KeyDate
D = tổng OpenAmountAtKeyDate của mọi dòng thuộc cùng phạm vi
r = N / D

r <= 0.20         -> GOOD
0.20 < r <= 0.30  -> WARNING
r > 0.30         -> CRITICAL
```

Đây là **hợp đồng biên của tình huống**, không phải tuyên bố rằng mọi công cụ KPI SAP dùng cùng dấu bằng. Khi cấu hình Goal Type và threshold trên hệ thống đích, phải chứng minh cấu hình thực hiện được hợp đồng này. Nếu công cụ hoặc nội dung chuẩn xử lý biên khác, ghi nhận chênh lệch và thống nhất giải pháp; không sửa đáp án chuẩn chỉ để ca kiểm thử chuyển xanh.

Trong Manage KPIs and Reports của SAP S/4HANA Cloud Public Edition, cấu hình KPI có Goal Type, tham số, bộ lọc và ngưỡng. Tài liệu SAP cũng phân biệt nguồn ngưỡng. Vì vậy hồ sơ cần ghi ngưỡng là hằng số hay measure, không chỉ chụp hai ô nhập 20 và 30. [SAP Help — Creating a KPI](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a630d57fc5004c6383e7a81efee7a8bb/fd638ce2b59c4a1bba87750183e658cf.html?version=2608.500)

Với ngưỡng động, phải giữ lại giá trị ngưỡng **đã giải quyết tại runtime**, cùng bộ lọc và kỳ của nó. Một ngưỡng lấy từ kế hoạch cả năm không tự trở thành ngưỡng đúng cho một tháng hoặc một công ty.

## 3. Phân loại chất lượng dữ liệu trước khi so ngưỡng

### 3.1. Không gom mọi trường hợp thành số 0

Bảng sau quy định hành vi nghiệm thu cho tình huống. Các tên viết hoa là nhãn logic của bài, không phải enum SAP bắt buộc.

| Trường hợp | Nhãn logic | Giá trị/ngữ nghĩa mong đợi |
|---|---|---|
| Tải chưa xong | LOADING | Chưa kết luận hiệu quả; không trình bày số cũ như kết quả mới |
| Dịch vụ trả lỗi hoặc hết thời gian chờ | ERROR | Có thông báo lỗi; không biến lỗi thành 0% tốt |
| Dịch vụ xác nhận từ chối truy cập | ACCESS_DENIED | Thông báo theo chính sách; không lộ số liệu ngoài quyền |
| Yêu cầu thành công nhưng không có bản ghi kết quả và chưa có bằng chứng xác nhận N, D | NO_DATA | Không có giá trị KPI để phân loại; không tự suy thành 0 |
| Có dữ liệu nhưng thiếu số tiền/ngày đến hạn, thiếu một phần tải hoặc trùng khóa chưa xử lý | INCOMPLETE hoặc INVALID_DATA | Không công bố kết quả như KPI hợp lệ |
| Có bằng chứng đủ phạm vi, N = 0 và D = 0 được xác nhận độc lập | NOT_APPLICABLE | Không có cơ sở chia tỷ lệ; không hiện 0% như thành tích tốt |
| D > 0, N = 0, dữ liệu hợp lệ và đầy đủ | VALID + GOOD | Tỷ lệ thật là 0%; đây không phải “không có dữ liệu” |
| N hoặc D thiếu, không phải số | INCOMPLETE | Không lấy giá trị mặc định để so ngưỡng |
| N < 0, D < 0 hoặc N > D trong phạm vi dương đã chốt | INVALID_DATA | Vi phạm bất biến của tình huống; cần điều tra |
| Giá trị hợp lệ nhưng watermark quá hạn | STALE | Gắn trạng thái trễ; không trình bày như số hiện tại đáng tin cậy |
| Giá trị hợp lệ nhưng ngưỡng bắt buộc thiếu/sai đơn vị/sai thứ tự | CONFIG_ERROR | Có thể giữ số với chú thích, nhưng không tự suy trạng thái tốt |
| D > 0 và mọi điều kiện đạt | VALID + trạng thái nghiệp vụ | Tính r rồi dùng bảng biên |

Phân biệt **NO_DATA** và **NOT_APPLICABLE** dựa trên bằng chứng, không chỉ dựa trên việc dịch vụ trả một dòng tổng hợp hay mảng rỗng. Một dòng `{N: 0, D: 0}` do mặc định kỹ thuật chưa chứng minh toàn bộ phạm vi thực sự không có dư nợ. Muốn kết luận NOT_APPLICABLE phải có kiểm tra nguồn hoặc thông tin kiểm soát đáng tin cậy xác nhận số 0 đó.

Một tập trả về rỗng cũng không đủ để kết luận “người này không có quyền”. CDS access control có thể giới hạn tập dòng. Tài liệu ABAP CDS nêu rằng khi đọc qua ABAP SQL, ứng dụng không phân biệt được dữ liệu không tồn tại với dữ liệu không được phép đọc chỉ từ việc không nhận được dòng. Chỉ hiện ACCESS_DENIED khi có bằng chứng từ cơ chế quyền/dịch vụ phù hợp; không suy đoán và không tiết lộ sự tồn tại của dữ liệu ngoài quyền. [SAP Help — ABAP CDS Access Control](https://help.sap.com/docs/abap-cloud/abap-keywords-standard-abap/abap-cds-access-control?version=classic_2025)

### 3.2. Hai trục: tình trạng dữ liệu và hiệu quả nghiệp vụ

Một thiết kế rõ ràng giữ riêng:

- **Tình trạng dữ liệu:** hợp lệ, đang tải, lỗi, thiếu, trễ, không áp dụng.
- **Hiệu quả nghiệp vụ:** tốt, cảnh báo, nghiêm trọng, hoặc chưa được đánh giá.

Ví dụ: giá trị lịch sử gần nhất là 18%, nhưng hiện nguồn đã trễ. Có thể cho người dùng xem 18% như thông tin lịch sử, kèm mốc dữ liệu và cảnh báo trễ rõ ràng. Không được để màu xanh đơn độc tạo cảm giác đây là kết quả vừa được xác nhận.

Nếu giao diện chuẩn không biểu diễn mọi trạng thái như mong muốn, cần chốt cách thể hiện tương đương trong phạm vi sản phẩm: thông báo, chú thích, thời điểm, trạng thái tải/lỗi hoặc báo cáo chi tiết. Không khẳng định một tùy chọn đổi màu đơn lẻ xử lý được toàn bộ chất lượng dữ liệu.

Một ví dụ kỹ thuật cho thấy cần kiểm tra lớp hiển thị: tài liệu `sap.m.NumericContent` của **SAPUI5 1.38.65** mô tả `nullifyValue=true` có thể đặt thuộc tính giá trị bị bỏ qua thành 0. Đây là hành vi có phiên bản, không phải bằng chứng mọi tile hiện hành đều làm vậy. Khi nghiệm thu, kiểm tra binding/formatter/control thực tế của ứng dụng; không đánh đồng giá trị bỏ qua với mọi dạng `null` của backend. [SAPUI5 API — NumericContent 1.38.65](https://ui5.sap.com/1.38.65/docs/api/symbols/sap.m.NumericContent.html)

### 3.3. Luồng quyết định nghiệm thu

```mermaid
flowchart TD
    A["Chốt tài khoản và ngữ cảnh"] --> B["Đọc phản hồi cùng bằng chứng nguồn"]
    B --> C{"Tải thành công?"}
    C -->|Chưa xong hoặc lỗi| D["Không phân loại hiệu quả"]
    C -->|Có| E{"Đủ và hợp lệ?"}
    E -->|Không| F["Ghi trạng thái thiếu hoặc sai dữ liệu"]
    E -->|Có| G{"D bằng 0 đã được xác nhận?"}
    G -->|Có| H["Không áp dụng tỷ lệ"]
    G -->|Không| I{"Đủ mới và ngưỡng hợp lệ?"}
    I -->|Không| J["Ghi trễ hoặc lỗi cấu hình"]
    I -->|Có| K["Tính N chia D từ giá trị gốc"]
    K --> L["So biên rồi đối chiếu tile và chi tiết"]
```

Đây là sơ đồ bao quát. Ca có nhiều lỗi phải ghi đủ lỗi quan sát được; quy ước ưu tiên hiển thị cần chốt riêng. Không thử phép chia trước khi kiểm tra mẫu số và tính hợp lệ của dữ liệu.

## 4. Ví dụ hoàn chỉnh: nghiệm thu KPI vượt ngưỡng từ chứng từ tới tile

### 4.1. Dữ liệu gốc tự chứa

Mọi dòng dưới đây thuộc năm tài chính 2026, đã ghi sổ trước hoặc trong ngày 14/12/2026, còn mở tại ngày chốt và dùng VND. `Line` là dòng khoản mục; các khóa đầy đủ không trùng. Snapshot chuẩn đầy đủ có watermark 09:10 ngày 15/12/2026 UTC+07:00.

| Công ty | Chứng từ | Line | Ngày đến hạn | Số tiền còn mở tại ngày chốt, VND | Quá hạn tại 14/12? |
|---|---|---|---|---:|---|
| A | A100 | 001 | 10/12/2026 | 120.000 | Có |
| A | A101 | 001 | 14/12/2026 | 80.000 | Không |
| A | A102 | 001 | 12/12/2026 | 100.000 | Có |
| A | A103 | 001 | 20/12/2026 | 200.000 | Không |
| B | B100 | 001 | 10/12/2026 | 50.000 | Có |
| B | B101 | 001 | 20/12/2026 | 950.000 | Không |

Kết quả độc lập:

| Phạm vi | N, VND | D, VND | r gốc | Hiển thị | Trạng thái đúng |
|---|---:|---:|---:|---:|---|
| A | 220.000 | 500.000 | 0,44 | 44,0% | CRITICAL |
| B | 50.000 | 1.000.000 | 0,05 | 5,0% | GOOD |
| A+B | 270.000 | 1.500.000 | 0,18 | 18,0% | GOOD |

Không lấy trung bình 44% và 5% để ra tổng. Trung bình không trọng số là 24,5%, khác tỷ lệ đúng 18% vì hai mẫu số không bằng nhau.

### 4.2. Tài khoản và phạm vi quyền

- `U_A` chỉ được đọc A. Dù bỏ bộ lọc công ty trên giao diện, không được thấy chứng từ hoặc tổng của B.
- `U_B` chỉ được đọc B.
- `U_AB` được đọc A và B; khi không lọc công ty, xem A+B.

Các tài khoản là nhân vật kiểm thử. Phải cấp quyền qua quy trình của môi trường thử nghiệm; không mở rộng quyền thật để tiện so sánh. Kiểm tra tổng và dòng nguồn bằng người có quyền phù hợp, không gửi tập A+B cho `U_A` để họ tự đối chiếu.

Quyền truy cập dữ liệu cần được kiểm tra tại tuyến dữ liệu thực tế. Ẩn bộ lọc B hoặc ẩn tile không chứng minh backend chặn đọc B. SAP mô tả CDS access control là cơ chế giới hạn quyền đọc dữ liệu CDS trong phạm vi áp dụng; mô hình và đường truy cập cụ thể phải được kiểm tra tương ứng, không giả định quyền của một lớp tự bảo vệ mọi lớp bọc. [SAP Help — Access Control](https://help.sap.com/docs/abap-cloud/abap-data-models/cds-authorization-concept)

### 4.3. Ca đầu-cuối: công ty A có tỷ lệ 44%

**Given** `U_A`, ngày chốt 14/12/2026, snapshot chuẩn, ngưỡng W = 0,20 và C = 0,30, mọi điều kiện chất lượng đều đạt.

**When** mở tile rồi đi vào báo cáo chi tiết.

**Then** đồng thời xác nhận:

1. Tile thể hiện 44,0% với ý nghĩa nghiêm trọng; không nhầm dấu giảm là tốt thành tăng là tốt.
2. Giá trị gốc dùng so ngưỡng là 0,44, không phải chuỗi “44,0%”.
3. Báo cáo hiển thị đúng phạm vi A, ngày chốt và mốc dữ liệu; bốn khóa A100–A103 giải thích D = 500.000.
4. Hai dòng A100 và A102 giải thích N = 220.000. A101 đến hạn đúng ngày chốt nên không thuộc tử số.
5. Không có B100/B101 trong danh sách, tải xuống hoặc tổng mà `U_A` có thể truy cập.
6. Khi một đường điều hướng không truyền được ngày chốt, kết quả không được coi là khớp chỉ vì vô tình vẫn là 44%.

Bốn quyết định thiết kế cần ghi trong hồ sơ:

- **So trên tỷ lệ gốc** để không đổi trạng thái vì định dạng hiển thị.
- **Tính N và D trên cùng tập quyền** để mẫu số ngoài quyền không làm tỷ lệ A giảm giả tạo.
- **Giữ ngày chốt và watermark riêng** để tránh nhầm thay đổi nghiệp vụ với dữ liệu vừa tải thêm.
- **Lưu khóa dòng và hai tổng** để truy vết lỗi chọn dòng, không chỉ biết một số tổng bị lệch.

**Nhánh ngoại lệ:** giả sử nguồn có bốn dòng A nhưng `OpenAmountAtKeyDate` của A102 thiếu. Không bỏ A102 rồi công bố `120.000 / 400.000 = 30%` màu cảnh báo. N và D đều thiếu cơ sở; kết quả phải thể hiện chưa đủ dữ liệu, và hồ sơ chỉ ra khóa A102 cần xử lý.

Nếu tải bị thiếu nguyên dòng A102, phép tổng từ dữ liệu nhận được cũng ra 30%. Vì vậy kiểm tra các trường không rỗng chưa đủ: cần bằng chứng tải hoàn tất hoặc kiểm soát tập dòng phù hợp. Dữ liệu trả nhanh và có tổng hợp không chứng minh dữ liệu đầy đủ.

### 4.4. Sản phẩm bàn giao và quyết định của kịch bản

Bộ bàn giao gồm hợp đồng ở mục 2, sáu khóa nguồn và tổng ở mục 4.1, ma trận quyền ở mục 4.2, tiêu chí đầu-cuối ở mục 4.3, bộ ca độc lập ở mục 5 và phiếu bằng chứng điền đủ tại mục 6.3. Người nhận có thể chạy lại từ dữ liệu gốc, không cần suy ngược đáp án từ màu tile. Các quan sát sau là **giả lập để minh họa cách kết luận**, không phải tuyên bố đã chạy trên hệ thống SAP.

| Ca trong hồ sơ | Given và When | Quan sát giả lập | Quyết định có căn cứ |
|---|---|---|---|
| T-A-44 | U_A mở tile rồi drill-down với snapshot chuẩn và ngày chốt 14/12 | Bốn khóa A; N = 220.000, D = 500.000 VND; 44,0% nghiêm trọng; không có số/dòng B | PASS cho ca này: con số, diễn giải, ngữ cảnh và quyền cùng khớp |
| B05 và B06, chạy riêng | Mỗi ca dùng D = 1.000.000; N lần lượt 300.000 và 300.001 VND | Cùng hiển thị 30,0% nhưng lần lượt cảnh báo và nghiêm trọng | PASS hai ca biên nếu bằng chứng giữ được giá trị gốc; không gộp fixture |
| M03 | U_A đọc fixture A102 thiếu số tiền | Hiện chưa đủ dữ liệu, không công bố tỷ lệ 30% như giá trị hợp lệ; chỉ ra A102 trong hồ sơ được phép xem | PASS hành vi xử lý ngoại lệ; bộ dữ liệu này vẫn chưa được công bố KPI chính thức |
| Sai ngữ cảnh | Tile giữ ngày chốt 14/12, chi tiết dùng 15/12 dù cùng số | Quan sát thấy hai ngày chốt khác nhau | FAIL yêu cầu cùng ngữ cảnh; sửa truyền tham số và chạy lại, không ký chỉ vì tổng khớp |

Kết luận bàn giao phải chỉ rõ phạm vi: một ca T-A-44 đạt chưa chứng minh toàn bộ KPI đạt. Chỉ ký phạm vi nghiệm thu đã thống nhất sau khi các ca bắt buộc đều có bằng chứng và không còn FAIL hoặc BLOCKED; ca xử lý thiếu dữ liệu đạt cũng không biến dữ liệu thiếu thành dữ liệu đủ. Nếu chưa có runtime SAP, hồ sơ học tập chỉ xác nhận oracle và thiết kế bộ thử, chưa xác nhận cấu hình triển khai.

## 5. Thiết kế ma trận sát biên và thiếu dữ liệu

### 5.1. Sáu ca sát biên phải tách riêng

Mỗi dòng bảng này là **một fixture độc lập**. Không cộng các dòng vào một tập nguồn. Mọi ca có D = 1.000.000 VND, dữ liệu đầy đủ, đúng quyền, đủ mới và cùng cấu hình ngưỡng. Có thể tạo hai khoản mục học tập cho mỗi ca: một khoản quá hạn N và một khoản chưa quá hạn D − N.

| Ca | N, VND | r gốc | Phần trăm thật | Hiển thị 1 chữ số | Kết quả đúng |
|---|---:|---:|---:|---:|---|
| B01 | 199.999 | 0,199999 | 19,9999% | 20,0% | GOOD |
| B02 | 200.000 | 0,200000 | 20,0000% | 20,0% | GOOD |
| B03 | 200.001 | 0,200001 | 20,0001% | 20,0% | WARNING |
| B04 | 299.999 | 0,299999 | 29,9999% | 30,0% | WARNING |
| B05 | 300.000 | 0,300000 | 30,0000% | 30,0% | WARNING |
| B06 | 300.001 | 0,300001 | 30,0001% | 30,0% | CRITICAL |

B01 và B03 nhìn giống nhau nếu chỉ đọc số đã định dạng. Điều đó không làm hai trạng thái khác nhau trở thành lỗi. Muốn đánh giá phải xem r gốc, quy tắc biên và cấu hình thực thi.

Nếu hệ thống chỉ cung cấp tỷ lệ đã làm tròn đến mức không phân biệt được hai phía biên, chưa thể kết luận đã nghiệm thu chính xác hợp đồng trên. Cần điều chỉnh độ chính xác hoặc nguồn so sánh trong phạm vi hỗ trợ, rồi chạy lại; không dùng một sai số tùy ý để cho cả hai ca PASS.

### 5.2. Ma trận dữ liệu bất thường

Các ca sau cũng độc lập. Trừ thay đổi được nêu, giữ ngữ cảnh chuẩn. Với ca không có giá trị hợp lệ, cột kỳ vọng không yêu cầu một màu nghiệp vụ.

| Ca | Dữ kiện thay đổi | Kết quả mong đợi và điều cần kiểm chứng |
|---|---|---|
| M01 | Yêu cầu thành công, không có bản ghi kết quả; không có bằng chứng xác nhận tổng nguồn bằng 0 | NO_DATA; không thay bằng 0% GOOD |
| M02 | Hai khoản hợp lệ, chưa quá hạn, số tiền 300.000 và 200.000 VND | N = 0, D = 500.000, r = 0; VALID + GOOD |
| M03 | Có bốn khóa A, nhưng số tiền A102 là `null` | INCOMPLETE; không bỏ dòng và tính 30% |
| M04 | Kiểm soát nguồn xác nhận đầy đủ phạm vi và N = D = 0 | NOT_APPLICABLE; không chia 0 và không suy 0% tốt |
| M05 | Phản hồi có N = 10.000, D = 0 | INVALID_DATA; không che vi phạm N ≤ D bằng nhãn “không áp dụng” |
| M06 | Một khóa A100 xuất hiện hai lần sau phép join | INVALID_DATA hoặc bằng chứng khử trùng đúng mô hình; không chấp nhận tổng bị nhân |
| M07 | N, D đúng của A, nhưng C thiếu | CONFIG_ERROR; không mặc định ngưỡng vô hạn để hiện tốt |
| M08 | N, D đúng nhưng watermark là 08:59:59 tại lúc 09:15:00 | STALE; tuổi 15 phút 1 giây, vượt hợp đồng |
| M09 | Watermark là 09:00:00 tại lúc 09:15:00 | Đạt đúng biên độ mới 15 phút; vẫn phải qua các kiểm tra khác |
| M10 | HTTP/dịch vụ lỗi sau lần trước trả 18% | ERROR; 18% không được giả làm kết quả mới vừa tải xong |
| M11 | Dịch vụ trả lỗi quyền rõ ràng | ACCESS_DENIED theo chính sách; không hiện số trong cache của người khác |
| M12 | Bỏ mất A102 trong đợt tải, nhưng có ba dòng A còn lại | Chưa được kết luận 30% hợp lệ; kiểm tra độ đầy đủ phát hiện thiếu |
| M13 | Đổi tài khoản từ U_AB sang U_A | Không giữ 18%/chứng từ B của phiên trước; kết quả hợp lệ của U_A là 44% |
| M14 | Cấu hình nhập W = 20 và C = 30 trong khi nguồn trả tỷ lệ 0–1 | FAIL đơn vị cấu hình; số 0,44 không được hiểu là dưới 20% |
| M15 | N = 600.000, D = 500.000 trong phạm vi chỉ có khoản dương | INVALID_DATA; không chấp nhận 120% như ca vượt ngưỡng thông thường |
| M16 | Một phản hồi cũ A+B đến sau phản hồi mới lọc A | Giữ kết quả của ngữ cảnh A đang hiệu lực; không đổi lại 18% |

M06 không có nghĩa mọi dòng trùng nhìn bằng mắt đều sai. Hai khoản có cùng số tiền nhưng khác khóa đầy đủ có thể đều hợp lệ. Nghiệm thu grain và tập khóa, không dùng `DISTINCT Amount` để chữa nhân bản.

M08 cần watermark phản ánh dữ liệu, không phải thời điểm trình duyệt nhận phản hồi. Tải lại trang lúc 09:15 không tự làm dữ liệu 08:59:59 trở nên mới.

### 5.3. Kiểm tra cả đường chuyển trạng thái

Một ứng dụng có thể đúng khi mở lần đầu nhưng sai khi người dùng đổi bộ lọc hoặc khi dịch vụ phục hồi. Ít nhất chạy các chuỗi sau:

1. **GOOD → CRITICAL:** `U_AB` xem A+B được 18%, sau đó lọc A được 44%. Nhãn phạm vi, con số, màu và chi tiết phải đổi cùng ngữ cảnh.
2. **CRITICAL → NO_DATA → CRITICAL:** đang xem A hợp lệ, chuyển sang fixture không có kết quả, rồi trở về snapshot chuẩn. Ở giữa không được giữ 44% như dữ liệu hiện tại hoặc đổi thành 0% xanh.
3. **GOOD → ERROR → GOOD:** nguồn trả B hợp lệ, lỗi ở lần tiếp, rồi phục hồi. Phải có bằng chứng phục hồi thật, không chỉ xóa thông báo lỗi.
4. **VALID → STALE:** giữ nguyên phản hồi và để mốc đánh giá vượt hạn. Một phản hồi HTTP cũ thành công không đảm bảo dữ liệu còn mới.

Không bắt buộc mọi sản phẩm tự đếm thời gian giống nhau trên tile. Điều cần nghiệm thu là người dùng không bị dẫn đến kết luận sai về độ mới theo hợp đồng đã chốt. Cách cập nhật và trình bày phải được ghi rõ trong phạm vi triển khai.

## 6. Chạy trên SAP và lập hồ sơ kết quả

### 6.1. Chuẩn bị có kiểm soát

Ghi trước khi chạy:

- Edition, release, ứng dụng KPI/Report và phiên bản liên quan của giao diện.
- ID KPI, evaluation/report/tile nếu mô hình triển khai có những đối tượng đó; không giả định các sản phẩm dùng chung màn hình.
- Phiên bản nguồn analytical query/CDS, measure và ngữ nghĩa đơn vị.
- Người dùng thử nghiệm, quyền công ty, bộ lọc mặc định và bộ lọc hiệu lực.
- Ngày chốt, múi giờ, snapshot, watermark và bằng chứng đủ dữ liệu.
- Goal Type, nguồn ngưỡng, W, C, quy tắc biên và độ chính xác.
- Fixture được sử dụng, kết quả mong đợi và cách khôi phục môi trường thử.

Với SAP Smart Business, evaluation kết hợp tham số, bộ lọc, ngưỡng và các thiết lập ngữ cảnh; tài liệu cũng mô tả nguồn ngưỡng cố định, theo measure hoặc tương đối với target. Cần ghi đúng biến thể đang dùng để người chạy lại không thử trên một evaluation khác. Không áp nguyên mọi giới hạn của tài liệu Smart Business cho Manage KPIs and Reports ở edition khác. [SAP Help — Create Evaluation](https://help.sap.com/docs/smart-business-service/smart-business-service-modeler-apps/create-evaluation)

### 6.2. Quy trình một ca nghiệm thu

1. **Xác nhận tiền điều kiện:** đúng tài khoản, fixture và phiên bản cấu hình; không có phản hồi chưa kết thúc từ ca trước gây nhầm.
2. **Tính oracle:** tính N, D, r và trạng thái bằng dữ liệu đã chốt, trước khi nhìn màu thực tế.
3. **Mở ứng dụng:** ghi lại ngữ cảnh hiệu lực, không chỉ giá trị bộ lọc người thử nhớ đã nhập.
4. **Ghi kết quả runtime:** giá trị gốc nếu được phép xem, số hiển thị, trạng thái dữ liệu, ý nghĩa nghiệp vụ và thời điểm.
5. **Đi xuống chi tiết:** xác nhận cùng phạm vi, ngày chốt, quyền và mốc dữ liệu hoặc giải thích rõ độ lệch mốc.
6. **Đối chiếu dòng:** kiểm tra khóa và các tổng; với tỷ lệ phải đối chiếu cả tử và mẫu.
7. **Chạy nhánh ngoại lệ:** không chỉ kiểm tra đường thành công; chọn lỗi dữ liệu/quyền/độ mới của ca.
8. **Kết luận:** PASS khi toàn bộ điều kiện bắt buộc khớp; FAIL nếu sai; BLOCKED nếu thiếu tiền điều kiện hoặc bằng chứng để kết luận.

Không tự đổi bộ lọc nguồn cho đến khi “ra cùng số” rồi bỏ qua sự khác nhau. Hai tổng bằng nhau có thể được tạo từ hai tập dòng khác nhau.

### 6.3. Mẫu bằng chứng hoàn chỉnh cho ca A

Phiếu sau điền theo quan sát giả lập của mục 4.4; khi chạy thật phải thay bằng quan sát thực tế và bằng chứng truy vết, không sao chép sẵn nhãn PASS.

```text
Case: T-A-44
Definition: AR_OVERDUE_RATIO / revision 1, dữ liệu học tập
User: U_A
Company scope effective: A
Key date: 2026-12-14
Evaluation time: 2026-12-15T09:15:00+07:00
Source watermark: 2026-12-15T09:10:00+07:00
Source completeness: confirmed
Source keys: A/2026/A100/001, A/2026/A101/001,
             A/2026/A102/001, A/2026/A103/001
N: 220000 VND
D: 500000 VND
Raw ratio: 0.44
Display: 44.0%
Thresholds: W=0.20, C=0.30; lower is better
Expected: VALID + CRITICAL
Observed: VALID + CRITICAL
Drill-down: same context and source totals; no B data
Result: PASS
```

Trong hồ sơ thực tế, điền ID yêu cầu hoặc bản ghi có thể tra cứu trong phạm vi được phép, ảnh giao diện và phiên bản cấu hình. Không lưu mật khẩu, token, dữ liệu nhạy cảm không cần thiết hoặc dữ liệu ngoài quyền vào ảnh/báo cáo chia sẻ.

### 6.4. Tiêu chí dừng ký nghiệm thu

Không ký “đạt” nếu có một trong các điều sau:

- Chưa xác định được 20% là 0,20 hay 20 trong tuyến dữ liệu thực tế.
- Không phân biệt được giá trị thô hai phía biên bắt buộc kiểm tra.
- Thiếu dữ liệu vẫn hiện trạng thái tốt mà không cảnh báo tương đương.
- Tile và chi tiết không tái hiện được cùng ngữ cảnh.
- Không chứng minh được số tổng và tập dòng nằm trong quyền người dùng.
- Kết quả chỉ khớp sau khi đổi oracle theo hành vi đang sai của ứng dụng.

Lỗi nghiệp vụ nghiêm trọng nhưng được thể hiện đúng là một kết quả kiểm thử thành công. Lỗi chất lượng dữ liệu được thông báo đúng cũng có thể làm ca M03 PASS, nhưng không làm bộ dữ liệu đó đủ điều kiện công bố KPI chính thức.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hậu quả | Cách sửa trong nghiệm thu |
|---|---|---|
| Chỉ chụp tile đỏ để chứng minh vượt ngưỡng | Không biết công thức, đơn vị hay dữ liệu có đúng không | Giữ N, D, r, ngưỡng và khóa dòng nguồn |
| So ngưỡng sau khi làm tròn | B03/B06 bị gán sai vùng | So trên giá trị đủ độ chính xác; định dạng là bước sau |
| Trộn tỷ lệ 0–1 với số phần trăm 0–100 | Hầu hết giá trị bị đánh giá sai | Ghi đơn vị mỗi tầng và thử một ca 44% rõ ràng |
| Dùng 0 thay mọi trường thiếu | Nguồn hỏng biến thành thành tích tốt | Tách trạng thái dữ liệu và giá trị; kiểm tra M01–M05 |
| Cộng hoặc lấy trung bình các tỷ lệ công ty | Tổng sai khi mẫu số khác nhau | Tổng N, tổng D rồi chia theo định nghĩa |
| Nới quyền người dùng để đối chiếu tiện hơn | Kết quả thử không đại diện quyền thật | Dùng tài khoản có phạm vi đã chốt và người đối chiếu phù hợp |
| Lấy giờ nhận phản hồi làm watermark nguồn | Dữ liệu cũ được coi như mới | Giữ mốc nguồn có ý nghĩa và bằng chứng tải hoàn tất |
| Chỉ so tổng, không so khóa | Dòng thiếu và dòng thừa có thể bù nhau | Đối chiếu tập khóa và tổng ở grain đã định |
| Chữa join trùng bằng loại số tiền giống nhau | Xóa giao dịch hợp lệ có cùng giá trị | Kiểm tra khóa và quan hệ join, không DISTINCT theo tiền |
| Chạy toàn bộ fixture biên trong một lần rồi cộng | Không còn ca nào nằm đúng biên thiết kế | Tách ca độc lập, khôi phục dữ liệu giữa các lần |

## Bài thực hành

Các bài độc lập. Dùng quy tắc W = 0,20; C = 0,30; chiều giảm tốt; r ≤ W tốt, W < r ≤ C cảnh báo, r > C nghiêm trọng, trừ khi đề nói khác. Dữ liệu hợp lệ, đầy đủ và đủ mới nếu đề không nêu ngoại lệ.

### Bài 1 — Cùng số hiển thị, khác trạng thái

Ba ca có D = 1.000.000 VND và N lần lượt là 299.999; 300.000; 300.001 VND. Mỗi ca hiển thị phần trăm với một chữ số thập phân.

1. Tính r, số hiển thị và trạng thái từng ca.
2. Vì sao chỉ chụp phần số không đủ để xác minh ca thứ ba?
3. Viết một tiêu chí Given/When/Then bảo vệ việc so ngưỡng trước làm tròn.

### Bài 2 — Số 0 nào được chấp nhận?

Đánh giá bốn phản hồi độc lập:

- P: hai khoản hợp lệ chưa quá hạn, số tiền 40.000 và 60.000 VND.
- Q: dịch vụ thành công nhưng không trả bản ghi KPI; không có bằng chứng số dư nguồn.
- R: kiểm soát nguồn xác nhận đầy đủ phạm vi, N = 0 và D = 0.
- S: N bị thiếu, D = 100.000 VND; giao diện hiện 0,0% xanh.

Nêu trạng thái đúng, có được công bố 0% GOOD hay không và bằng chứng cần giữ.

### Bài 3 — Quyền và tổng hợp

Dùng sáu khoản mục ở phần 4. `U_A` mở tile không lọc công ty, tile hiện 18,0% GOOD, trong khi chi tiết chỉ có bốn dòng A.

1. Tính kết quả đúng của `U_A` và của `U_AB` không lọc công ty.
2. Chỉ ra vì sao “chi tiết đã ẩn B” chưa đủ để nghiệm thu quyền.
3. Nêu hai điều phải kiểm tra để phân biệt lỗi phạm vi tổng hợp với lỗi dữ liệu mới/cũ.

### Bài 4 — Dữ liệu trễ và thiếu khoản mục

Mốc đánh giá là 15/12/2026 09:15:00 UTC+07:00. Một phản hồi nhận lúc 09:14:59 có watermark nguồn 08:59:59. Tập A nhận được chỉ có A100, A101, A103, không có bằng chứng đợt tải hoàn tất.

1. Tính tỷ lệ từ tập nhận được và đối chiếu snapshot chuẩn.
2. Tại sao không được kết luận KPI A đã cải thiện?
3. Đề xuất bằng chứng và trạng thái cần có trước khi công bố lại kết quả chính thức.

### Bài 5 — Viết quyết định nghiệm thu

Một lần chạy có đầy đủ dòng A, N = 220.000 và D = 500.000 VND; tile hiện 44,0% CRITICAL, chi tiết khớp số, nhưng ngày chốt trên chi tiết là 15/12 thay vì 14/12. Snapshot đều mới và quyền đều đúng.

Viết kết luận PASS/FAIL/BLOCKED cho yêu cầu “tile và chi tiết cùng ngữ cảnh”, giải thích vì sao cùng số chưa đủ, và chỉ rõ cần chạy lại điều gì.

## Câu hỏi tự kiểm tra

1. Ca nghiệp vụ đỏ có nhất thiết là ca kiểm thử FAIL không?
2. Vì sao N = 0, D > 0 khác bản ghi KPI rỗng?
3. Tại sao không được gán ACCESS_DENIED chỉ từ kết quả CDS không có dòng?
4. Khi tổng tỷ lệ A+B sai, vì sao cần giữ cả tử số và mẫu số của từng phạm vi?
5. Watermark đúng hạn có tự chứng minh tập dữ liệu đầy đủ không?

## Gợi ý đáp án và cách tự đối chiếu

<details>
<summary>Đáp án các bài thực hành</summary>

**Bài 1.** Các r lần lượt là 0,299999; 0,300000; 0,300001. Phần trăm thật là 29,9999%; 30%; 30,0001%; cả ba hiển thị 30,0%. Trạng thái lần lượt WARNING, WARNING, CRITICAL. Ảnh chỉ có số hiển thị không phân biệt được ba đầu vào. Tiêu chí mẫu: **Given** D = 1.000.000, N = 300.001 và điều kiện chất lượng đạt; **When** KPI tính và định dạng phần trăm; **Then** hiển thị 30,0% nhưng ý nghĩa là nghiêm trọng vì giá trị gốc lớn hơn 0,30.

**Bài 2.** P có N = 0, D = 100.000 nên 0% GOOD hợp lệ; giữ hai khóa, ngày đến hạn và bằng chứng đầy đủ. Q là NO_DATA, không tự suy số 0; giữ phản hồi và ngữ cảnh yêu cầu. R là NOT_APPLICABLE vì tỷ lệ không có mẫu số dương; giữ kiểm soát nguồn xác nhận N = D = 0. S là INCOMPLETE và cách hiển thị đã FAIL; thiếu tử số không chứng minh tử số bằng 0. Giữ payload thiếu trường hoặc giá trị thiếu cùng ảnh sai để tái hiện.

**Bài 3.** `U_A` đúng là 220.000/500.000 = 44% CRITICAL; `U_AB` xem A+B đúng là 270.000/1.500.000 = 18% GOOD. Tổng 18% của tile `U_A` không giải thích được bằng tập dòng hợp lệ của họ. Việc chi tiết ẩn B không ngăn tổng bị tính sai phạm vi hoặc tiết lộ thông tin qua tổng. Kiểm tra tuyến tổng hợp, danh tính và phạm vi hiệu lực của yêu cầu tile so với chi tiết; đồng thời so ngày chốt, snapshot/watermark và phiên bản measure để loại khác mốc dữ liệu. Không cấp thêm quyền B cho `U_A` để chữa ca.

**Bài 4.** Tập nhận được có N = 120.000, D = 400.000 nên r = 30%, WARNING nếu chỉ xét số. Snapshot đầy đủ của A là 44% CRITICAL. Không có bằng chứng đầy đủ, lại có watermark cũ 15 phút 1 giây; phản hồi HTTP mới không sửa hai vấn đề đó. Ghi nhận thiếu bằng chứng hoàn tất/thiếu A102 và trạng thái trễ; chưa công bố tỷ lệ nhận được như KPI hợp lệ. Cần xác nhận tải hoàn tất, kiểm tra tập khóa/tổng nguồn, watermark trong hạn và chạy lại tile cùng chi tiết trên ngữ cảnh chuẩn.

**Bài 5.** FAIL đối với yêu cầu cùng ngữ cảnh vì đã quan sát ngày chốt khác nhau, dù số bằng nhau và các tiền điều kiện khác đạt. Có thể dữ liệu giữa hai ngày tình cờ chưa đổi, nên tổng bằng nhau không chứng minh điều hướng đúng. Sửa hoặc cấu hình lại đường truyền ngữ cảnh trong phạm vi hỗ trợ, rồi chạy lại với ngày chốt 14/12, kiểm tra bộ lọc hiệu lực và dùng thêm fixture có khoản đến hạn giữa hai ngày để phát hiện lỗi không bị che.

</details>

<details>
<summary>Đáp án câu hỏi tự kiểm tra</summary>

1. Không. Đỏ có thể là kết quả đúng của dữ liệu bất lợi; ca PASS nếu khớp toàn bộ kỳ vọng.
2. Trường hợp đầu có mẫu số và bằng chứng tính tỷ lệ; trường hợp sau chưa có giá trị để phân loại.
3. Kết quả không có dòng có thể do dữ liệu không tồn tại hoặc bị giới hạn quyền; phải dựa vào bằng chứng cơ chế truy cập, không suy đoán hay làm lộ dữ liệu.
4. Tỷ lệ tổng là tổng N chia tổng D theo hợp đồng, không phải trung bình các tỷ lệ; giữ hai tổng giúp tìm lỗi lọc, quyền và phép tổng hợp.
5. Không. Watermark mới vẫn có thể đi cùng đợt tải dở dang, dòng bị thiếu, trùng khóa hoặc thiếu trường bắt buộc.

</details>

## Checklist nghiệm thu

- [ ] Định nghĩa measure, grain, điều kiện chọn dòng và ngày chốt đã chốt.
- [ ] N và D cùng đơn vị, cùng phạm vi, cùng quyền và cùng mốc dữ liệu.
- [ ] Có oracle tính độc lập từ chứng từ hoặc fixture có nguồn gốc rõ ràng.
- [ ] Goal Type, nguồn ngưỡng, W/C và dấu bằng tại mỗi biên đã được kiểm chứng.
- [ ] Đã chạy dưới biên, đúng biên và trên biên ở độ chính xác cần thiết.
- [ ] So sánh không dựa vào chuỗi phần trăm đã định dạng.
- [ ] Giá trị 0 hợp lệ được phân biệt với NO_DATA, thiếu trường và mẫu số 0.
- [ ] Có kiểm tra bất biến và độ đầy đủ, không chỉ kiểm tra trường không rỗng.
- [ ] Đã thử dữ liệu trễ, lỗi nguồn, từ chối quyền và phục hồi.
- [ ] Đổi bộ lọc/tài khoản không giữ nhầm kết quả từ ngữ cảnh trước.
- [ ] Tile, chi tiết và nguồn khớp cả số, tập khóa và ngữ cảnh hiệu lực.
- [ ] Người dùng không thấy số/dòng ngoài quyền; bằng chứng chia sẻ không làm lộ thông tin.
- [ ] Kết luận tách PASS/FAIL/BLOCKED của ca thử khỏi tốt/xấu của hiệu quả nghiệp vụ.
- [ ] Hồ sơ lưu phiên bản cấu hình, fixture, thời điểm và bước chạy lại.

## Tài liệu tham khảo

Các nguồn chính thức dưới đây hỗ trợ xác minh khả năng và ngữ nghĩa sản phẩm. Bộ chứng từ, ngưỡng, nhãn chất lượng và ma trận ca trong bài là thiết kế học tập riêng. Khi áp dụng, chọn đúng edition, release và tuyến truy cập thực tế; tài liệu SAPUI5 cũ chỉ dùng làm ví dụ có phiên bản.

1. [SAP Learning — Creating KPIs and Reports](https://learning.sap.com/courses/discovering-sap-s-4hana-embedded-analytics/creating-kpis-and-reports_e34092fc-ea11-48ac-b3e3-4813e159832f): measure, Goal Type, ngưỡng, Report và tile.
2. [SAP Help — Creating a KPI, SAP S/4HANA Cloud Public Edition](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a630d57fc5004c6383e7a81efee7a8bb/fd638ce2b59c4a1bba87750183e658cf.html?version=2608.500): thành phần cấu hình KPI và nguồn ngưỡng trong phạm vi tài liệu.
3. [SAP Help — Create Evaluation, SAP Smart Business Service](https://help.sap.com/docs/smart-business-service/smart-business-service-modeler-apps/create-evaluation): ngữ cảnh evaluation, bộ lọc, tham số và các dạng ngưỡng.
4. [SAPUI5 API — sap.m.NumericContent, 1.38.65](https://ui5.sap.com/1.38.65/docs/api/symbols/sap.m.NumericContent.html): thuộc tính hiển thị và hành vi `nullifyValue` trong phiên bản được chỉ rõ.
5. [SAP Help — ABAP CDS Access Control](https://help.sap.com/docs/abap-cloud/abap-keywords-standard-abap/abap-cds-access-control?version=classic_2025): giới hạn tập dữ liệu và lưu ý khi suy nguyên nhân kết quả không có dòng.
6. [SAP Help — Access Control, ABAP Data Models](https://help.sap.com/docs/abap-cloud/abap-data-models/cds-authorization-concept): quyền đọc CDS và phạm vi áp dụng của access control.
